// scripts/run-check-matrix.mjs says OK only about a row that passed. A stand-in replaces cargo.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { chmodSync, copyFileSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { delimiter, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { PER_PR_ROWS } from '../scripts/check-matrix.mjs';

const ROOT = fileURLToPath(new URL('..', import.meta.url));

test('with --keep-going every row gets exactly one verdict, the right one', (t) => {
  const dir = mkdtempSync(join(tmpdir(), 'check-matrix-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  // A copy of node named `cargo`; the preloaded hook ends it at once with the verdict of the row.
  const fake = join(dir, process.platform === 'win32' ? 'cargo.exe' : 'cargo');
  copyFileSync(process.execPath, fake);
  chmodSync(fake, 0o755);
  const rows = PER_PR_ROWS.filter((r) => r.kind === 'check');
  const bad = rows.length > 2 ? rows[1] : assert.fail('three check rows needed');
  const hook = join(dir, 'verdict.cjs');
  writeFileSync(hook, `const { basename } = require('node:path');
if (/^cargo/.test(basename(process.execPath))) process.exit(process.argv.join(' ').includes(process.env.BAD_ROW) ? 1 : 0);
`);
  const args = ['--features', bad.features].filter(Boolean).join(' ');
  const env = { ...process.env, BAD_ROW: args, NODE_OPTIONS: `--require "${hook.replaceAll('\\', '/')}"` };
  for (const key of Object.keys(env)) if (key.toUpperCase() === 'PATH') env[key] = `${dir}${delimiter}${env[key]}`;
  const { stdout, status } = spawnSync(process.execPath, ['scripts/run-check-matrix.mjs', '--kind', 'check', '--keep-going'], { cwd: ROOT, env, encoding: 'utf8' });
  const ids = (re) => [...stdout.matchAll(re)].map((m) => m[1]);
  const failed = ids(/^\[check-matrix\] FAIL at row: (\S+)/gm);
  const ok = ids(/^\[check-matrix\] OK: (\S+)/gm);
  assert.equal(status, 1, stdout.slice(-2000));
  assert.ok(failed.includes(bad.id), stdout.slice(-2000));
  assert.ok(ok.length > 0, 'some rows pass');
  assert.deepEqual([...failed, ...ok].sort(), rows.map((r) => r.id).sort(), 'one verdict per row');
});
