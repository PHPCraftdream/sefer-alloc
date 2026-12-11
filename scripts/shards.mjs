// Structure-limit split (post-#420 cleanup): the CI-shard cost table and the
// deterministic LPT distribution moved verbatim out of `check-matrix.mjs`,
// which re-exports them so every existing import path (`check-all.mjs`,
// `run-check-matrix.mjs`, `selftest.mjs`, tests) stays byte-identical.
// Depends only on its own constants — no import of `PER_PR_ROWS`, so no
// circular module dependency; `check-matrix.mjs` keeps the row-set-derived
// helpers (`shardableRows`, `maxShardCount`, `selectShards`,
// `parseShardSpec`, `selectShardRows`).

// --- Shard distribution inputs ---
//
// Measured wall-clock seconds (including cleanup) for the NON-clippy
// PER_PR_ROWS, in manifest order, from CI job 135087709698 (run
// 44385142496), in ms. Clippy rows are hand-run named CI steps (R31-11) and
// are never sharded, so they carry no entry. Looked up via Object.hasOwn /
// Map only — no ordering constraints on this map.
export const ROW_COST_MS = {
  'check-perf-gate-iai-default': 37861,
  'test-internals-boundary-no-internals': 10920,
  'test-alloc-global-minimal-r5-01': 1496,
  'check-alloc-core-decommit-internals-warnings': 704,
  'test-r8-minimal-global': 220549,
  'test-r8-fastbin-no-decommit': 215629,
  'test-r8-production': 256037,
  'test-production-misuse-checks': 260200,
  'test-r8-hardened-numa-directory': 228098,
  'test-r8-large-geometry-policies': 255478,
  'test-r6-t40-sidecar-system-alloc': 175,
  'test-r8-large-commit-failure': 849,
  'test-j13b-thp-injected-pre-syscall': 1694,
  'test-j13b-thp-release-failure-retention': 192,
  'test-j13b-control-premise-recovery': 215,
  'test-j13b-control-sampler-recovery': 200,
  'test-j13b-control-concurrent-ordinal': 225,
  'test-j13b-control-reserved-capacity-invalidation': 304,
  'test-j13b-control-oom-shrink-invalidation': 227,
  'test-j13b-control-ticket-log-capture-bounds': 214,
  'test-j13b-learning-cell-native': 221,
  'test-j13b-learning-contention-bound': 162,
  'test-j13b-learning-runtime': 239,
  'test-j13b-cadence-pure': 280,
  'test-j13b-cadence-cell-native': 256,
  'test-j13b-cadence-contention-bound': 180,
  'test-j13b-cadence-native': 271,
  // P422 (task #391) rows — PREREGISTERED STATIC ESTIMATES, not measurements
  // (no CI run had executed these rows at the time they were added; the
  // comment contract for this map says "Measured ... from CI job" and these
  // entries deliberately break that contract until a first measured value
  // replaces them). The `check` rows compile one example / the lib only —
  // pinned at the `UNMEASURED_SMALL_COST_MS` conservative default. The
  // `test` rows compile exactly one autotest target each
  // (`tests/large_cache_idle_release.rs`, one #[test] per cfg arm), so they
  // are NOT whole-`tests/`-tree untargeted rows and do NOT warrant
  // `UNMEASURED_UNTARGETED_TEST_COST_MS`; also pinned at the small default.
  'check-g1-wild-judge-idle-nonadaptive': 5000,
  'check-idle-release-cfg-gate-numa': 5000,
  'test-large-cache-idle-release-nonadaptive': 5000,
  'test-large-cache-idle-release-exact-span': 5000,
};
export const MIN_SHARDS = 1;
export const MAX_SHARDS = 6;
// Shard 1's CI job also runs the one-time guard scripts, so its greedy
// placement starts with this preloaded cost.
export const SEED_SHARD_1_MS = 4000;
// Conservative fallbacks for rows added after this table was measured: an
// untargeted `test` row compiles and runs the whole `tests/` tree for its
// feature set (minutes); everything else is assumed small. Both positive.
export const UNMEASURED_UNTARGETED_TEST_COST_MS = 260000;
export const UNMEASURED_SMALL_COST_MS = 5000;

const ROW_COST = new Map(Object.entries(ROW_COST_MS));

/** Measured cost of a row, or its documented positive fallback. */
export function rowCostMs(row) {
  const measured = ROW_COST.get(row.id);
  if (measured !== undefined) {
    if (!Number.isSafeInteger(measured) || measured <= 0) {
      throw new Error(`shard weights: non-positive weight for ${row.id}`);
    }
    return measured;
  }
  return row.kind === 'test' && !row.target
    ? UNMEASURED_UNTARGETED_TEST_COST_MS
    : UNMEASURED_SMALL_COST_MS;
}

/**
 * Deterministic LPT (largest-cost-first) distribution: rows are placed in
 * decreasing cost (ties by manifest order) into the bin with the lowest
 * estimated load (ties by lowest shard index). One safeguard for a future
 * all-tiny row set: an empty bin is forced exactly when the unassigned
 * entries equal the number of still-empty bins, so no shard can end up
 * empty. Each shard's rows are returned in manifest order.
 */
export function distributeShards(rows, n) {
  if (!Array.isArray(rows) || rows.length === 0) {
    throw new Error('shard input: row set is empty');
  }
  const seen = new Set();
  for (const row of rows) {
    if (typeof row?.id !== 'string' || !row.id) {
      throw new Error('shard input: row without a string id');
    }
    if (seen.has(row.id)) {
      throw new Error(`shard input: duplicate row id: ${row.id}`);
    }
    seen.add(row.id);
  }
  const maxN = Math.min(MAX_SHARDS, rows.length);
  if (!Number.isInteger(n) || n < MIN_SHARDS || n > maxN) {
    throw new Error(`shard count ${n} out of range 1..${maxN}`);
  }
  const order = rows
    .map((row, i) => ({ i, cost: rowCostMs(row) }))
    .sort((a, b) => b.cost - a.cost || a.i - b.i);
  const bins = Array.from({ length: n }, () => ({ load: 0, idx: [] }));
  bins[0].load = SEED_SHARD_1_MS;
  let unassigned = order.length;
  for (const e of order) {
    const emptyBins = bins.filter((b) => b.idx.length === 0);
    let best;
    if (emptyBins.length > 0 && unassigned === emptyBins.length) {
      // Only-empty-left safeguard: every remaining entry must seed a bin.
      best = bins.indexOf(emptyBins[0]);
    } else {
      best = 0;
      for (let s = 1; s < n; s++) {
        if (bins[s].load < bins[best].load) best = s;
      }
    }
    bins[best].idx.push(e.i);
    bins[best].load += e.cost;
    unassigned--;
  }
  return bins.map((b) => b.idx.sort((a, z) => a - z).map((i) => rows[i]));
}
