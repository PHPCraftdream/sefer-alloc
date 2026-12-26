#!/usr/bin/env node
// Check advisories for every tracked Cargo.lock in independent workspaces. Fetch
// one dedicated RustSec database for this invocation, then pin all checks to its
// observed git HEAD with fetching disabled.
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { lockDirs, trackedFiles } from './license-check-workspaces.mjs';

export function lockFiles(paths) {
  return lockDirs(paths).map((dir) => dir === '.' ? 'Cargo.lock' : `${dir}/Cargo.lock`);
}

/** Advisory classes that deny.toml does not apply to transitive dependencies. */
export function advisoryScopeProblems(deny) {
  const table = /^\[advisories\]\n([\s\S]*?)(?=^\[|(?![\s\S]))/m.exec(deny.replace(/\r\n/g, '\n'))?.[1] ?? '';
  return ['unsound', 'unmaintained']
    .filter((key) => !new RegExp(`^${key}\\s*=\\s*"all"\\s*(#.*)?$`, 'm').test(table))
    .map((key) => `deny.toml: [advisories] must set ${key} = "all"`);
}

export function checkedMessage(lockFile, revision, databaseDate) {
  assert.match(lockFile, /(^|\/)Cargo\.lock$/);
  assert.match(revision, /^[0-9a-f]{40,64}$/);
  assert.match(databaseDate, /^\d{4}-\d{2}-\d{2}$/);
  return `Checked ${lockFile}; RustSec advisory database revision: ${revision} (commit date: ${databaseDate})`;
}

function advisoryDatabaseRoot() {
  const cargoHome = resolve(process.env.CARGO_HOME || join(homedir(), '.cargo'));
  return join(cargoHome, 'advisory-dbs-sefer');
}

function advisoryDatabase(root) {
  const candidates = [];
  function visit(dir, depth = 0) {
    if (depth > 8 || !existsSync(dir)) return;
    if (/^advisory-db(?:-|$)/.test(dir.split(/[\\/]/).at(-1)) && existsSync(join(dir, '.git'))) {
      candidates.push(dir);
      return;
    }
    for (const item of readdirSync(dir, { withFileTypes: true })) {
      if (item.isDirectory()) visit(join(dir, item.name), depth + 1);
    }
  }
  visit(root);
  assert.equal(candidates.length, 1, `expected exactly one RustSec advisory database under ${root}, found ${candidates.length}`);
  return candidates[0];
}

function advisoryDatabaseIdentity(dir) {
  const revision = execFileSync('git', ['-C', dir, 'rev-parse', '--verify', 'HEAD'], { encoding: 'utf8' }).trim();
  const date = execFileSync('git', ['-C', dir, 'show', '-s', '--format=%cs', 'HEAD'], { encoding: 'utf8' }).trim();
  assert.match(revision, /^[0-9a-f]{40,64}$/, 'invalid advisory database git revision');
  assert.match(date, /^\d{4}-\d{2}-\d{2}$/, 'invalid advisory database git date');
  return { revision, date };
}

function selftest() {
  const expected = [
    'Cargo.lock',
    'fuzz/Cargo.lock',
    'tests/compile_fail/a/Cargo.lock',
  ];
  assert.deepEqual(lockFiles(['fuzz/Cargo.lock', 'Cargo.lock', 'tests/compile_fail/a/Cargo.lock']), expected);
  assert.equal(checkedMessage('Cargo.lock', 'a'.repeat(40), '2026-11-29'), 'Checked Cargo.lock; RustSec advisory database revision: ' + 'a'.repeat(40) + ' (commit date: 2026-11-29)');
  assert.throws(() => checkedMessage('Cargo.toml', 'a'.repeat(40), '2026-11-29'));
  assert.throws(() => checkedMessage('Cargo.lock', 'unknown', '2026-11-29'));
  assert.throws(() => checkedMessage('Cargo.lock', 'a'.repeat(40), 'unknown'));
  const check = { manifest: 'fuzz/Cargo.toml', sub: 'check' };
  assert.deepEqual(denyArgs('0.22.1', check), ['deny', '--manifest-path', 'fuzz/Cargo.toml', '--locked', '--offline', '--config', 'deny.toml', 'check', 'advisories']);
  assert.deepEqual(denyArgs('0.19.9', check), ['deny', '--manifest-path', 'fuzz/Cargo.toml', '--locked', 'check', '--config', 'deny.toml', '--disable-fetch', 'advisories']);
  assert.deepEqual(denyArgs('0.22.1', { sub: 'fetch' }), ['deny', '--config', 'deny.toml', 'fetch', 'db']);
  assert.deepEqual(denyArgs('0.19.9', { sub: 'fetch' }), ['deny', 'fetch', 'db']);
  assert.deepEqual(denyArgs('1.0.0', { sub: 'fetch' }), ['deny', '--config', 'deny.toml', 'fetch', 'db']);
  assert.throws(() => denyArgs('unknown', check));
  const scoped = '[advisories]\nunsound = "all"\nunmaintained = "all"\n\n[bans]\n';
  assert.deepEqual(advisoryScopeProblems(scoped), []);
  assert.equal(advisoryScopeProblems(scoped.replace('unsound = "all"\n', '')).length, 1);
  assert.equal(advisoryScopeProblems(scoped.replace('maintained = "all"', 'maintained = "workspace"')).length, 1);
  assert.equal(advisoryScopeProblems('[advisories]\n[bans]\nunsound = "all"\nunmaintained = "all"\n').length, 2);
  assert.deepEqual(advisoryScopeProblems(readFileSync(new URL('../deny.toml', import.meta.url), 'utf8')), []);
  console.log('deny-check-workspaces selftest: 15 checks passed');
}

/** True for cargo-deny >= 0.20, which moved `--config` and friends to the root options. */
export function rootOptions(version) {
  const m = /^(\d+)\.(\d+)\./.exec(version);
  assert.ok(m, `unparsable cargo-deny version: ${version}`);
  return Number(m[1]) > 0 || Number(m[2]) >= 20;
}

/** cargo-deny argv for one DB fetch, or one offline advisories check of `manifest`. */
export function denyArgs(version, { manifest = null, sub }) {
  if (sub === 'fetch') {
    // 0.19 `fetch` reads <cwd>/deny.toml (the repo root here).
    return rootOptions(version) ? ['deny', '--config', 'deny.toml', 'fetch', 'db'] : ['deny', 'fetch', 'db'];
  }
  assert.equal(sub, 'check');
  assert.ok(manifest, 'check needs a manifest');
  const root = ['--manifest-path', manifest, '--locked'];
  // >= 0.20: no `check --disable-fetch`; root `--offline` loads the fetched DB without fetching.
  if (rootOptions(version)) return ['deny', ...root, '--offline', '--config', 'deny.toml', 'check', 'advisories'];
  return ['deny', ...root, 'check', '--config', 'deny.toml', '--disable-fetch', 'advisories'];
}

function denyVersion() {
  const out = execFileSync('cargo', ['deny', '--version'], { encoding: 'utf8' }).trim();
  const m = /(\d+\.\d+\.\d+)/.exec(out);
  assert.ok(m, `cannot read cargo-deny version from: ${out}`);
  return m[1];
}

function runCargo(args) {
  const result = spawnSync('cargo', args, { stdio: 'inherit' });
  if (result.error) console.error(`[deny-check-workspaces] ${result.error.message}`);
  return result.status ?? 1;
}

function main() {
  if (process.argv[2] === '--selftest') return selftest();
  assert.equal(process.argv.length, 2, 'usage: node scripts/deny-check-workspaces.mjs [--selftest]');
  const files = lockFiles(trackedFiles());
  assert.ok(files.length > 0, 'no tracked Cargo.lock files found');
  const dbRoot = advisoryDatabaseRoot();
  const version = denyVersion();
  console.log(`cargo-deny ${version}`);
  const fetchStatus = runCargo(denyArgs(version, { sub: 'fetch' }));
  if (fetchStatus !== 0) {
    console.error(`[deny-check-workspaces] database fetch failed (exit ${fetchStatus}); 0/${files.length} lockfiles checked`);
    process.exitCode = fetchStatus;
    return;
  }
  const dbDir = advisoryDatabase(dbRoot);
  const before = advisoryDatabaseIdentity(dbDir);
  console.log(`RustSec advisory database before checks: ${before.revision} (commit date: ${before.date})`);
  const results = [];
  for (const lockFile of files) {
    const manifest = lockFile === 'Cargo.lock' ? 'Cargo.toml' : `${dirname(lockFile)}/Cargo.toml`;
    // Offline metadata needs the locked sources present: download them (no build).
    const fetched = rootOptions(version) ? runCargo(['fetch', '--locked', '--manifest-path', manifest]) : 0;
    const status = fetched !== 0 ? fetched : runCargo(denyArgs(version, { manifest, sub: 'check' }));
    results.push({ lockFile, status });
    console.log(`${status === 0 ? 'PASS' : `FAIL (exit ${status})`}: ${checkedMessage(lockFile, before.revision, before.date)}`);
  }
  const after = advisoryDatabaseIdentity(dbDir);
  const stable = before.revision === after.revision;
  console.log(`RustSec advisory database after checks: ${after.revision} (commit date: ${after.date})`);
  if (!stable) console.error(`[deny-check-workspaces] advisory database revision changed during checks (${before.revision} -> ${after.revision})`);
  const passed = results.filter(({ status }) => status === 0).length;
  console.log(`[deny-check-workspaces] Summary: ${passed}/${results.length} lockfiles passed; database ${before.revision} (${before.date}); revision ${stable ? 'unchanged' : 'CHANGED'}`);
  if (passed !== results.length || !stable) process.exitCode = results.find(({ status }) => status !== 0)?.status || 1;
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) main();
