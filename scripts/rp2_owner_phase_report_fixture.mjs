// P276 — RP2 owner-phase judge reducer test fixtures (Task #276 continuation).
//
// Synthetic raw-record helpers shared by tests/rp2_owner_phase_report.test.mjs.
// Node built-ins only; no package dependencies, no Cargo. Synthetic data ONLY
// — nothing here is a measurement: hand-constructed JSONL-shaped records that
// satisfy the reducer schema contract exactly (geometry 4 MiB * 9/10,
// blocks_per_segment 58982 @64B / 3686 @1024B, producers 3, unique increasing
// launch_order, checksums equal within records and across ALL arms of a rep).
import assert from "node:assert/strict";

// ── fixture helpers ──────────────────────────────────────────────────────────
const SEGMENT_BYTES = 4 * 1024 * 1024;
const BPS = { 64: Math.floor((SEGMENT_BYTES * 9) / 10 / 64), 1024: Math.floor((SEGMENT_BYTES * 9) / 10 / 1024) };
assert.equal(BPS[64], 58982);
assert.equal(BPS[1024], 3686);

// One synthetic raw record, exact schema.
function rec({ cell, s, bs, arm, rep, order, total, seed = '12345', checksum = '987654321',
  publishOk, oracle, reclaim, seferStats, mode = 'tail', minflt }) {
  const isOracle = arm === 'sefer_oracle';
  const blocksTotal = s * BPS[bs];
  const mf = minflt ?? { fill: 1000 + order, wave: 2000 + order, owner: 3000 + order };
  return {
    schema: 'rp2_owner_phase_judge',
    schema_version: 1,
    arm,
    rp2_mimalloc_cfg: arm === 'mimalloc',
    mode,
    S: s,
    block_size: bs,
    producers: 3,
    seed,
    blocks_total: blocksTotal,
    blocks_per_segment: BPS[bs],
    segment_bytes: SEGMENT_BYTES,
    occupancy_num: 9,
    occupancy_den: 10,
    wave_ns: 1000000 + order,
    owner_phase_total_ns: total,
    owner_phase_mean_ns_per_alloc: Math.floor(total / blocksTotal),
    owner_phase_max_ns: mode === 'tail' ? 500 : null,
    owner_phase_p99_ns: mode === 'tail' ? 400 : null,
    full_cycle_ns: total + 1000000 + order,
    input_checksum: checksum,
    output_checksum: checksum, // must equal input_checksum within a record (string)
    foreign_publish_ok_delta: isOracle ? publishOk : null,
    foreign_publish_ratio_vs_frees: isOracle ? publishOk / blocksTotal : null,
    foreign_or_unroutable_frees: isOracle ? 0 : null,
    b4_u31_scan_segments_before_wave: isOracle ? 1 : null,
    b4_u31_scan_segments_after_wave: isOracle ? 2 : null,
    b4_u31_holders_base_owner_end: isOracle ? 3 : null,
    b4_u31_no_pending_owner_end: isOracle ? 4 : null,
    b4_u31_discovery_scans_owner_end: isOracle ? 5 : null,
    sidecar_reclaim_delta: reclaim,
    sidecar_oracle_present: oracle,
    sefer_stats_present: seferStats,
    minflt_fill: mf.fill,
    minflt_wave: mf.wave,
    minflt_owner: mf.owner,
    rep,
    launch_order: order,
    cell_id: cell,
  };
}

// CLEAN sefer row: no bench-internals at all.
function seferRec(opts) {
  return rec({ ...opts, arm: 'sefer', publishOk: null, oracle: false, reclaim: null, seferStats: false });
}
// sefer_oracle row: bench-internals, passes the 95% publication oracle.
function oracleRec(opts) {
  const blocksTotal = opts.s * BPS[opts.bs];
  return rec({ ...opts, arm: 'sefer_oracle', publishOk: Math.ceil((blocksTotal * 95) / 100) + 7,
    oracle: true, reclaim: opts.reclaim ?? 42 + opts.rep, seferStats: true });
}
// Mimalloc row: truthfully no oracle, null reclaim.
function miRec(opts) {
  return rec({ ...opts, arm: 'mimalloc', publishOk: null, oracle: false, reclaim: null, seferStats: false });
}
const ARM_MK = { sefer: seferRec, sefer_oracle: oracleRec, mimalloc: miRec };
const ALL_ARMS = ['sefer', 'sefer_oracle', 'mimalloc'];

// Rotating 3-arm reps: rep odd → (sefer, sefer_oracle, mimalloc); rep even →
// the reverse rotation. Globally unique increasing launch_order.
function buildDataset({ cells, repsPerCell = 8, totalFor, mode = 'tail', minfltFor } = {}) {
  assert.ok(cells && totalFor, 'cells and totalFor are required');
  const rows = [];
  let order = 0;
  for (let rep = 1; rep <= repsPerCell; rep++) {
    for (const c of cells) {
      const rotation = rep % 2 === 1 ? ALL_ARMS : [...ALL_ARMS].reverse();
      for (const arm of rotation) {
        const cell = `${mode}_${c.id}`; // cell_id must be exactly `<mode>_S<s>_B<bs>`
        const mf = minfltFor ? minfltFor(c, rep, arm) : undefined;
        rows.push(ARM_MK[arm]({
          cell, s: c.s, bs: c.bs, rep, order: order++,
          total: totalFor(c, rep, arm), mode, minflt: mf,
        }));
      }
    }
  }
  return rows.map((r) => JSON.stringify(r));
}

const FOUR_CELLS = [
  { id: 'S4_B64', s: 4, bs: 64 },
  { id: 'S16_B64', s: 16, bs: 64 },
  { id: 'S64_B64', s: 64, bs: 64 },
  { id: 'S16_B1024', s: 16, bs: 1024 },
];

const DEF_TOTALS = (c, rep, arm) =>
  arm === 'sefer' ? (1000 + rep) * 1e6
    : arm === 'sefer_oracle' ? (1050 + rep) * 1e6
      : (2000 + rep) * 1e6;

export {
  SEGMENT_BYTES, BPS, rec, seferRec, oracleRec, miRec, ARM_MK, ALL_ARMS,
  buildDataset, FOUR_CELLS, DEF_TOTALS,
};
