// tests/p679_workflow.test.mjs — contract for .github/workflows/p679.yml
// (task #679). Structural checks only: triggers, build, sweep, smoke, derive, upload.
//
// Node >= 20, ESM, zero dependencies.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join, dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const text = readFileSync(join(repoRoot, '.github', 'workflows', 'p679.yml'), 'utf8').replace(/\r\n/g, '\n');
const triggerBlock = text.slice(text.search(/^on:/m), text.search(/^jobs:/m));
const runStart = text.search(/^      - name: run census \(45 processes\)$/m);
const smokeStart = text.search(/^      - name: verify judge smoke records \(one Small and two Large samples\)$/m);
const deriveStart = text.search(/^      - name: derive report and summary$/m);
const runBlock = text.slice(runStart, smokeStart);
const smokeBlock = text.slice(smokeStart, deriveStart);

test('triggers are workflow_dispatch plus push to p679-* only', () => {
  assert.equal(triggerBlock, "on:\n  workflow_dispatch:\n  push:\n    branches: ['p679-*']\n");
});

test('build is locked release rustc of the example with production + internals + bench-internals', () => {
  assert.match(text, /cargo rustc --locked --release --features "production internals bench-internals" \\\n {12}--example p679_census \\\n {12}-- -C link-arg=-Wl,--wrap=mmap -C link-arg=-Wl,--wrap=madvise/);
  assert.match(text, /toolchain: stable/);
});

test('sweep runs the 45 cells as POP N REP REV OUTDIR with pre-created dirs', () => {
  assert.match(runBlock, /^( {10})for pop in small large1 large16; do\n\1  for n in 16 64 256; do\n\1    for rep in 1 2 3 4 5; do$/m);
  assert.match(runBlock, /^ {16}out="\$ROOT\/\$pop-\$n-\$rep"\n {16}mkdir -p "\$out"\n {16}echo .*\n {16}"\$BIN" "\$pop" "\$n" "\$rep" "\$REV" "\$out" \\$/m);
  assert.equal(text.match(/"\$BIN"/g)?.length, 1);
});

test('process failures do not abort the sweep', () => {
  assert.doesNotMatch(runBlock, /set -euo?\b/);
  assert.match(runBlock, /set -uo pipefail/);
  assert.match(runBlock, /\|\| echo .*FAILED/);
});

test('smoke fails separately after the sweep, on one Small and two Large samples', () => {
  assert.ok(runStart >= 0 && runStart < smokeStart && smokeStart < deriveStart);
  assert.match(runBlock, /\|\| echo .*FAILED[^\n]*\n {14}done\n {12}done\n {10}done\n$/);
  assert.match(smokeBlock, /^      - name: verify judge smoke records \(one Small and two Large samples\)\n        run: \|\n/);
  assert.doesNotMatch(text, /^\s*continue-on-error:/m);
  assert.ok(smokeBlock.includes('for smoke in "$ROOT/small-16-1" "$ROOT/large1-16-1" "$ROOT/large16-16-1"; do'));
  assert.ok(smokeBlock.includes('END { exit !(statuses == 1 && ok == 1 && targets == 16 && ordinary == 16) }'));
  assert.match(smokeBlock, /for snapshot in baseline\.maps baseline\.smaps live\.maps live\.smaps; do\n +if \[\[ ! -s "\$smoke\/\$snapshot" \]\]; then\n +echo .*\n +exit 1\n +fi\n +done/);
  assert.doesNotMatch(smokeBlock, /p679_census|"\$BIN"/);
});

test('derivation and both uploads run even when smoke fails', () => {
  assert.match(text, /^      - name: derive report and summary\n        if: always\(\)\n        run: \|\n          set -euo pipefail\n          node scripts\/p679_census\.mjs "\$ROOT"$/m);
  assert.equal(text.split('actions/upload-artifact@').length - 1, 2);
  for (const [step, artifact] of [
    ['upload raw census trees', 'p679-census-raw'],
    ['upload derived report and summary', 'p679-census-derived'],
  ]) {
    assert.ok(text.includes(`      - name: ${step}\n        if: always()\n        uses: actions/upload-artifact@`));
    assert.ok(text.includes(`          name: ${artifact}\n`));
  }
  assert.match(text, /p679-census\/report\.md/);
  assert.match(text, /p679-census\/summary\.csv/);
});

test('pre-data amendment links the runner, census judge and reconciler', () => {
  const docDir = join(repoRoot, 'docs', 'perf');
  const doc = readFileSync(join(docDir, 'P679_LINUX_VMA_MAPCOUNT_PREREGISTERED.md'), 'utf8');
  const [, amendment] = doc.split(/^## Pre-data amendment:.*$/m);
  assert.ok(amendment, 'missing pre-data amendment');
  const links = Array.from(amendment.matchAll(/\[[^\]]+\]\(([^)]+)\)/g),
    ([, target]) => resolve(docDir, target));
  for (const path of ['.github/workflows/p679.yml', 'examples/p679_census.rs', 'scripts/p679_census.mjs']) {
    assert.ok(links.includes(join(repoRoot, path)), `amendment must link ${path}`);
  }
});

// /proc/sys rejects one read of 4 MiB or more (ENOMEM): the first census run
// recorded `incomplete_read` for every sample with an 8 MiB read.
test('the census judge reads proc files in bounded chunks', () => {
  const judge = readFileSync(new URL('../examples/p679_census.rs', import.meta.url), 'utf8');
  assert.match(judge, /const READ_CHUNK: usize = 64 \* 1024;/);
  assert.match(judge, /f\.read\(&mut buf\[n\.\.end\]\)/);
  assert.doesNotMatch(judge, /f\.read\(&mut buf\[n\.\.\]\)/);
});
