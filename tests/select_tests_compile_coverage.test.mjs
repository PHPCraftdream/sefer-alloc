import assert from 'node:assert/strict';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';

import { effectiveWorkflow } from '../scripts/ci/effective-workflow.mjs';
import { select, selectFromMaps } from '../scripts/select-tests.mjs';

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const ownersWithExistingCrateRows = [
  'aligned-vmem', 'numa-shim', 'sefer-region', 'once-ptr-cell',
  'size-classes', 'globalalloc-model', 'tagged-index-stack', 'proc-memstat',
];

const expectedSha = 'a'.repeat(40);
const targets = [
  { name: 'a', path: 'tests/a.rs', requiredFeatures: [] },
  { name: 'b', path: 'tests/b.rs', requiredFeatures: [] },
];
const sources = { 'tests/a.rs': '', 'tests/b.rs': '' };
const productionMap = {
  version: 1,
  sha: expectedSha,
  row: { features: 'production internals' },
  tests: { 'tests/a.rs': ['src/a.rs'] },
  unmapped: {},
};
const allMap = {
  version: 1,
  sha: expectedSha,
  row: { features: 'all' },
  tests: { 'tests/b.rs': ['src/b.rs'] },
  unmapped: {},
};
const selectionOptions = maps => ({
  files: ['src/a.rs'], maps, targets, sources, full: false, expectedSha,
});

test('test-workspace retains all-targets clippy coverage for benchmark/example owners', () => {
  const { text, origins } = effectiveWorkflow(repoRoot);
  const lines = text.split('\n');
  const mallocCommand = 'cargo clippy -p malloc-bench-rs --all-targets -- -D warnings';
  const mallocIndex = lines.findIndex((line) => line.trim() === `- run: ${mallocCommand}`);
  assert.notEqual(mallocIndex, -1, 'malloc-bench-rs all-targets clippy row must remain in effective CI');
  assert.equal(origins[mallocIndex].job, 'test-workspace', 'malloc-bench-rs row must be wired through test-workspace');

  for (const owner of ownersWithExistingCrateRows) {
    assert.ok(lines.some((line) => /\bcargo clippy\b/.test(line)
      && new RegExp(`-p ${owner}(?:\\s|$)`).test(line)
      && /--all-targets\b/.test(line)), `${owner} must retain its crate-scoped all-targets clippy row`);
  }
});

test('missing test-impact map configuration forces all instead of the old one-row subset', () => {
  const incomplete = [productionMap];
  assert.equal(select(selectionOptions(incomplete)).mode, 'subset', 'counterfactual: old union logic narrows to one test');
  const result = selectFromMaps(selectionOptions(incomplete));
  assert.equal(result.mode, 'all');
  assert.equal(result.reason, "test-impact map set incomplete: expected exactly one 'production internals' map and one 'all' map");
});

test('wrong test-impact map SHA forces all instead of using stale attribution', () => {
  const staleMaps = [productionMap, { ...allMap, sha: 'b'.repeat(40) }];
  assert.equal(select(selectionOptions(staleMaps)).mode, 'subset', 'counterfactual: old selector ignored embedded SHAs');
  const result = selectFromMaps(selectionOptions(staleMaps));
  assert.equal(result.mode, 'all');
  assert.match(result.reason, /^test-impact map SHA mismatch:/);
});

test('complete configurations matching the selected run preserve existing selection output', () => {
  const maps = [productionMap, allMap];
  assert.deepEqual(selectFromMaps(selectionOptions(maps)), select(selectionOptions(maps)));
  assert.deepEqual(selectFromMaps(selectionOptions(maps)), {
    mode: 'subset',
    reason: 'every changed file is attributed',
    tests: ['tests/a.rs'],
    why: { 'tests/a.rs': 'executes src/a.rs' },
  });
});

test('maps bound to the downloaded run are accepted even when a newer successful run exists', () => {
  // runA was downloaded and its SHA passed as --expected-sha; runB is a newer
  // successful main run the selector never queries. Provenance binds to A only.
  const runA = 'a'.repeat(40);
  const mapsBoundToA = [productionMap, { ...allMap, sha: runA }];
  assert.deepEqual(
    selectFromMaps({ ...selectionOptions(mapsBoundToA), expectedSha: runA }),
    { mode: 'subset', reason: 'every changed file is attributed', tests: ['tests/a.rs'], why: { 'tests/a.rs': 'executes src/a.rs' } },
  );
});

test('maps stamped with a newer run SHA while an older run was downloaded forces all', () => {
  // runA was downloaded (--expected-sha runA) but the maps embed latest run B's SHA.
  const runA = 'a'.repeat(40);
  const runB = 'b'.repeat(40);
  const staleMaps = [productionMap, { ...allMap, sha: runB }];
  assert.equal(selectFromMaps({ ...selectionOptions(staleMaps), expectedSha: runA }).mode, 'all');
  assert.match(
    selectFromMaps({ ...selectionOptions(staleMaps), expectedSha: runA }).reason,
    new RegExp(`test-impact map SHA mismatch: maps must match selected run head SHA ${runA}`),
  );
});

test('missing or invalid expected run SHA fails safely to all with a stated reason', () => {
  const result = selectFromMaps({ ...selectionOptions([productionMap, allMap]), expectedSha: undefined });
  assert.equal(result.mode, 'all');
  assert.equal(result.reason, 'selected test-impact-map run head SHA unavailable');
  const invalid = selectFromMaps({ ...selectionOptions([productionMap, allMap]), expectedSha: 'not-a-sha' });
  assert.equal(invalid.mode, 'all');
  assert.equal(invalid.reason, 'selected test-impact-map run head SHA unavailable');
});
