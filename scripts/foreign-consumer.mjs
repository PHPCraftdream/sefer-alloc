#!/usr/bin/env node
// Packs every crate of the workspace, unpacks the archives outside the repository and builds and
// runs a small foreign project that depends on them the way the README says. `cargo publish
// --dry-run` checks one archive with default features against this workspace; this checks the
// archives together, with the features users name, on the Rust version the crates declare.
// CI only (it builds and runs). Usage: node scripts/foreign-consumer.mjs <empty output directory>
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const out = resolve(process.argv[2] ?? '');
assert.ok(process.argv[2] && relative(root, out).startsWith('..'), 'give an output directory outside the repository');
assert.ok(!existsSync(out) || readdirSync(out).length === 0, `${out} is not empty`);
const run = (cwd, ...args) => {
  console.log(`$ cargo ${args.join(' ')}`);
  return execFileSync('cargo', args, { cwd, encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'], maxBuffer: 1 << 28 });
};

const packages = JSON.parse(run(root, 'metadata', '--no-deps', '--locked', '--format-version', '1')).packages
  .filter(p => p.publish === null || p.publish.length > 0);
run(root, 'package', '--workspace', '--locked', '--no-verify');
mkdirSync(join(out, 'crates'), { recursive: true });
for (const { name, version } of packages) {
  const id = `${name}-${version}`;
  execFileSync('tar', ['-xf', join(root, 'target/package', `${id}.crate`), '-C', join(out, 'crates')]);
  const dir = join(out, 'crates', id);
  for (const file of ['README.md', 'CHANGELOG.md', 'LICENSE-MIT', 'LICENSE-APACHE', 'src/lib.rs']) {
    assert.ok(existsSync(join(dir, file)), `${id}: ${file} is not in the archive`);
  }
  // Only targets of the crate itself may have a path; a dependency with one would not resolve for a user.
  const dependencies = readFileSync(join(dir, 'Cargo.toml'), 'utf8').split(/^(?=\[)/m).filter(part => /^\[[^\]]*dependencies/.test(part));
  for (const part of dependencies) assert.doesNotMatch(part, /^path\s*=/m, `${id}: ${part}`);
  console.log(`${id}: packed`);
}

function project(name, rust, source, dependencies) {
  const dir = join(out, name);
  mkdirSync(join(dir, 'src'), { recursive: true });
  copyFileSync(join(root, 'scripts/foreign-consumer', source), join(dir, 'src/main.rs'));
  const patches = packages.map(p => `${p.name} = { path = "../crates/${p.name}-${p.version}" }`);
  writeFileSync(join(dir, 'Cargo.toml'), `[package]
name = "${name}"
version = "0.0.0"
edition = "2021"
rust-version = "${rust}"
resolver = "3"

${dependencies}
[patch.crates-io]
${patches.join('\n')}
`);
  return (...features) => {
    const report = run(dir, `+${rust}`, 'run', '--release', '--features', features.join(' '));
    assert.match(report, /consumer: ok/, `${name} ${features}`);
    console.log(`${name} on Rust ${rust}, features "${features}": ok`);
  };
}

const consumer = project('consumer', '1.93', 'main.rs', `[dependencies]
sefer-alloc = { version = "0.3", default-features = false }

[features]
std = ["sefer-alloc/std"]
allocator = []
production = ["allocator", "std", "sefer-alloc/production"]
production-fast = ["allocator", "std", "sefer-alloc/production-fast"]
production-max = ["allocator", "std", "sefer-alloc/production-max"]
`);
consumer(''); // the handle containers without `std`
consumer('std');
consumer('production');
consumer('production-fast');
consumer('production-max');
const lock = readFileSync(join(out, 'consumer/Cargo.lock'), 'utf8').replaceAll('\r\n', '\n');
for (const [, name, rest] of lock.matchAll(/\[\[package\]\]\nname = "([^"]+)"\n([^[]*)/g)) {
  // Every crate of ours must come from its archive, not from the registry.
  if (packages.some(p => p.name === name)) assert.doesNotMatch(rest, /^source = /m, `${name} came from the registry`);
}
project('adapter', '1.100', 'adapter.rs', `[dependencies]
sefer-alloc-api = "0.1"
`)('');
console.log(`foreign consumer: ${packages.length} archives, all projects ok`);
