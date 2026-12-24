import { spawnSync } from 'node:child_process';
import { existsSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { REPO_ROOT } from './lib.mjs';

// The allow list of `include` in Cargo.toml, plus what cargo adds itself.
const ALLOWED = [
  /^src\/.+\.rs$/,
  /^(README|CHANGELOG|SECURITY)\.md$/,
  /^LICENSE-(APACHE|MIT)$/,
  /^Cargo\.(toml|toml\.orig|lock)$/,
  /^\.cargo_vcs_info\.json$/,
];
const isForbidden = (file) => !ALLOWED.some((re) => re.test(file));
// crates.io refuses a .crate above 10 MB; this bounds the uncompressed sum.
const MAX_BYTES = 8 * 1024 * 1024;

const result = spawnSync(
  'cargo',
  ['package', '-p', 'sefer-alloc', '--list', '--allow-dirty'],
  {
    cwd: REPO_ROOT,
    encoding: 'utf8',
  },
);

if (result.error || result.status !== 0) {
  console.error(
    `[verify-root-package-list] cargo package --list failed${result.error ? `: ${result.error.message}` : ` (exit ${result.status})`}`,
  );
  if (result.stdout) process.stdout.write(result.stdout);
  if (result.stderr) process.stderr.write(result.stderr);
  process.exit(1);
}

const files = result.stdout
  .split(/\r?\n/)
  .map((line) => line.trim().replaceAll('\\', '/'))
  .filter(Boolean);

if (files.length === 0) {
  console.error('[verify-root-package-list] cargo package --list returned no paths');
  process.exit(1);
}

const leaked = files.filter(isForbidden);
if (leaked.length > 0) {
  console.error('[verify-root-package-list] forbidden root-package paths leaked:');
  for (const file of leaked) console.error(`  - ${file}`);
  process.exit(1);
}

let bytes = 0;
for (const file of files) {
  const path = join(REPO_ROOT, file);
  if (existsSync(path)) bytes += statSync(path).size;
}
if (bytes > MAX_BYTES) {
  console.error(`[verify-root-package-list] the package holds ${bytes} bytes, at most ${MAX_BYTES} allowed`);
  process.exit(1);
}

console.log(
  `[verify-root-package-list] OK — ${files.length} package paths checked; all on the allow list, ${bytes} bytes`,
);
