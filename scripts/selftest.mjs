// Structure-limit split (post-#420 cleanup): the manifest selftest moved
// verbatim out of `check-matrix.mjs`, which imports `runSelftest` from here
// and keeps the read-only CLI entry point. Behavior unchanged; never invokes
// cargo.
import { ok, deepStrictEqual, throws } from 'node:assert/strict';
import {
  MAX_SHARDS,
  MIN_SHARDS,
  PER_PR_ROWS,
  ROW_COST_MS,
  UNMEASURED_SMALL_COST_MS,
  UNMEASURED_UNTARGETED_TEST_COST_MS,
  cargoArgv,
  distributeShards,
  maxShardCount,
  parseShardSpec,
  rowCostMs,
  rowToCargoArgs,
  selectShardRows,
  selectShards,
  shardableRows,
} from './check-matrix.mjs';

function runSelftest() {
  const rows = shardableRows();
  const max = maxShardCount();
  ok(max >= MIN_SHARDS && max <= MAX_SHARDS, `admissible count ${max}`);
  const known = new Set(rows.map((r) => r.id));
  ok(known.size === rows.length, 'unique shardable row ids');
  for (const [id, v] of Object.entries(ROW_COST_MS)) {
    ok(known.has(id), `weight key is a real row: ${id}`);
    ok(Number.isSafeInteger(v) && v > 0, `positive integer weight: ${id}`);
  }
  for (let n = 1; n <= max; n++) {
    const a = selectShards(n);
    deepStrictEqual(a, selectShards(n), `n=${n} stable across calls`);
    ok(a.length === n, `n=${n} returned exactly ${n} shards`);
    ok(a.every((s) => s.length > 0), `n=${n} no empty shard`);
    const pos = new Map(rows.map((r, i) => [r.id, i]));
    for (const shard of a) {
      for (let i = 1; i < shard.length; i++) {
        ok(
          pos.get(shard[i - 1].id) < pos.get(shard[i].id),
          `n=${n} shard rows follow manifest order`,
        );
      }
    }
    const flat = a.flat().map((r) => r.id);
    deepStrictEqual(
      [...flat].sort(),
      rows.map((r) => r.id).sort(),
      `n=${n} exact partition (set equality, disjoint)`,
    );
    // The shared runner path: same selection, reached via the spec string.
    deepStrictEqual(
      selectShardRows(`${n}/${n}`),
      a[n - 1],
      `n=${n} selectShardRows agrees with selectShards`,
    );
  }
  throws(() => distributeShards([], 1), 'empty row set');
  throws(() => distributeShards([...rows, rows[0]], 1), 'duplicate row id');
  throws(() => distributeShards(rows, 0), 'n below range');
  throws(() => distributeShards(rows, rows.length + 1), 'n above rows');
  throws(() => distributeShards(rows, MAX_SHARDS + 1), 'n above max');
  throws(() => distributeShards(rows, 1.5), 'non-integer n');
  ok(rowCostMs({ id: 'zz', kind: 'test' }) === UNMEASURED_UNTARGETED_TEST_COST_MS, 'untargeted test fallback');
  ok(rowCostMs({ id: 'zz', kind: 'test', target: { flag: '--test', name: 'x' } }) === UNMEASURED_SMALL_COST_MS, 'targeted test fallback');
  ok(rowCostMs({ id: 'zz', kind: 'check' }) === UNMEASURED_SMALL_COST_MS, 'check fallback');
  const bad = ['0/3', '4/3', '2', '01/3', '2/03', '2/0', 'a/b', '2/3/4', '', '2/9'];
  for (const spec of bad) throws(() => parseShardSpec(spec), `malformed spec ${JSON.stringify(spec)}`);
  throws(() => parseShardSpec(`${max + 1}/${max + 1}`), 'total above range');
  deepStrictEqual(parseShardSpec('2/3'), { index: 2, total: 3 }, 'canonical spec parses');

  // #420: the broad carve-first check row must expose a standalone `--tests`
  // (compiles the integration test targets), and NO row's argv may ever
  // contain an undefined-derived value.
  const broad = PER_PR_ROWS.find((r) => r.id === 'check-carve-first-tests');
  ok(broad, 'broad row exists');
  ok(
    cargoArgv(broad).includes('--tests'),
    'broad row argv carries standalone --tests',
  );
  for (const row of PER_PR_ROWS) {
    ok(
      cargoArgv(row).every((a) => typeof a === 'string' && a !== ''),
      `no undefined/non-string arg in ${row.id}`,
    );
  }
  // All rows except the broad one keep their previous argv (extraArgs is a
  // no-op for them): spot-check the exact canonical sequences.
  deepStrictEqual(
    cargoArgv(PER_PR_ROWS.find((r) => r.id === 'test-p388-carve-first-flag')),
    ['test', '--test', 'p388_carve_first_flag', '--features', 'carve-first internals bench-internals'],
    'per-test row argv unchanged',
  );
  deepStrictEqual(
    cargoArgv(PER_PR_ROWS.find((r) => r.id === 'clippy-production')),
    ['clippy', '--lib', '--features', 'production', '--', '-D', 'warnings'],
    'clippy row argv unchanged (-- passthrough last)',
  );
  // extraArgs validation: non-array, non-string, and empty-string members throw.
  throws(() => rowToCargoArgs({ kind: 'check', features: '', extraArgs: '--tests' }), 'extraArgs non-array');
  throws(() => rowToCargoArgs({ kind: 'check', features: '', extraArgs: [42] }), 'extraArgs non-string member');
  throws(() => rowToCargoArgs({ kind: 'check', features: '', extraArgs: [''] }), 'extraArgs empty member');

  console.log(`[check-matrix] selftest OK — shard counts 1..${max} (${rows.length} shardable rows)`);
}

export { runSelftest };
