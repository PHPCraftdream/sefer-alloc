// P276 — RP2 owner-phase paired judge reducer.
// Cargo-free, benchmark-free: reads the driver's raw JSONL (one JSON record per
// process launch, each wrapped with `rep`, `launch_order`, `cell_id`) and writes
// `<out>/summary.csv` + `<out>/tables.md`. Never launches anything.
//
// Usage:  node scripts/rp2_owner_phase_report.mjs --input <raw.jsonl> --out <dir> --mode <total|tail>
//         node scripts/rp2_owner_phase_report.mjs --input <raw.jsonl> --out <dir> --mode <total|tail> --check
//   --check compares the two existing output files byte-for-byte and writes nothing.
//
// Exported pure functions (`reduceRows`, `render`) exist so the later node test
// can import them without spawning this CLI.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

// ── fixed shape contract (must match examples/rp2_owner_phase_judge.rs) ──────
const PRODUCERS = 3;
const SEGMENT_BYTES = 4 * 1024 * 1024;
const OCC_NUM = 9;
const OCC_DEN = 10;
const blocksPerSegment = (blockSize) =>
  Math.floor((SEGMENT_BYTES * OCC_NUM) / OCC_DEN / blockSize);
// Allowed workload shapes, EXACTLY: S=4/16/64 at 64 B and S=16 at 1024 B.
const SHAPES = [
  { s: 4, block_size: 64 },
  { s: 16, block_size: 64 },
  { s: 64, block_size: 64 },
  { s: 16, block_size: 1024 },
].map((sh) => ({
  ...sh,
  blocks_per_segment: blocksPerSegment(sh.block_size),
  blocks_total: sh.s * blocksPerSegment(sh.block_size),
  // base shape id; the ARCHIVE cell identity prefixes the timing mode
  // (e.g. `total_S4_B64` / `tail_S4_B64`) — see EXPECTED_CELL_IDS below.
  cell_id: `S${sh.s}_B${sh.block_size}`,
}));
// Timing modes — declared BEFORE EXPECTED_CELL_IDS (which maps over them).
const MODES = ['total', 'tail'];
// One archive is exactly ONE mode, so its cells are the mode-prefixed ids of
// that mode's four shapes; the full expected universe spans both modes.
const EXPECTED_CELL_IDS = MODES.flatMap((m) => SHAPES.map((sh) => `${m}_${sh.cell_id}`));

const assert = (ok, msg) => { if (!ok) throw new Error(`rp2_owner_phase_report: ${msg}`); };
const isSafeNonNegInt = (v) => typeof v === 'number' && Number.isSafeInteger(v) && v >= 0;
const isPosSafeInt = (v) => typeof v === 'number' && Number.isSafeInteger(v) && v > 0;
// u64 identity fields arrive as QUOTED decimal JSON strings (the example emits
// them quoted) because JS Number rounds integers above 2^53 — most u64 values.
// They are validated and compared AS STRINGS, never Number-converted.
const U64_STRING_FIELDS = ['seed', 'input_checksum', 'output_checksum'];
const isDecimalString = (v) => typeof v === 'string' && /^(0|[1-9][0-9]*)$/.test(v);

// ── Student-t two-sided 95% critical values, df 1..30 (paired G1 pattern) ────
const T95 = new Map([
  [1, 12.706], [2, 4.303], [3, 3.182], [4, 2.776], [5, 2.571], [6, 2.447],
  [7, 2.365], [8, 2.306], [9, 2.262], [10, 2.228], [11, 2.201], [12, 2.179],
  [13, 2.160], [14, 2.145], [15, 2.131], [16, 2.120], [17, 2.110], [18, 2.101],
  [19, 2.093], [20, 2.086], [21, 2.080], [22, 2.074], [23, 2.069], [24, 2.064],
  [25, 2.060], [26, 2.056], [27, 2.052], [28, 2.048], [29, 2.045], [30, 2.042],
]);
const tCrit95 = (df) => {
  const v = T95.get(df);
  if (v !== undefined) return { t: v, note: `Student-t df ${df}` };
  // df > 30: normal approximation, flagged in output.
  return { t: 1.959964, note: `normal approx (df ${df} > 30)` };
};

const mean = (xs) => xs.reduce((a, b) => a + b, 0) / xs.length;
// Repository upper-middle convention: sorted[Math.floor(n/2)].
const upperMedian = (xs) => {
  const s = [...xs].sort((a, b) => a - b);
  return s[Math.floor(s.length / 2)];
};

// ── strict per-record validation (every raw sample) ──────────────────────────
const REQUIRED_FIELDS = [
  'schema', 'schema_version', 'arm', 'rp2_mimalloc_cfg', 'mode', 'S', 'block_size'
,
  'producers', 'seed', 'blocks_total', 'blocks_per_segment', 'segment_bytes',
  'occupancy_num', 'occupancy_den', 'wave_ns', 'owner_phase_total_ns',
  'owner_phase_mean_ns_per_alloc', 'owner_phase_max_ns', 'owner_phase_p99_ns',
  'full_cycle_ns', 'input_checksum', 'output_checksum',
  'foreign_publish_ok_delta', 'foreign_publish_ratio_vs_frees',
  'foreign_or_unroutable_frees',
  'b4_u31_scan_segments_before_wave', 'b4_u31_scan_segments_after_wave',
  'b4_u31_holders_base_owner_end', 'b4_u31_no_pending_owner_end',
  'b4_u31_discovery_scans_owner_end',
  'sidecar_reclaim_delta', 'sidecar_oracle_present', 'sefer_stats_present',
  // driver wrapper fields
  'rep', 'launch_order', 'cell_id',
];
const TIMING_FIELDS = [
  'wave_ns', 'owner_phase_total_ns', 'owner_phase_mean_ns_per_alloc',
  'full_cycle_ns',
];
// Per-call tail timing exists ONLY in tail mode; in total mode these two
// fields are JSON `null` (no per-call timer ran — never zero stubs).
const TAIL_ONLY_TIMING_FIELDS = ['owner_phase_max_ns', 'owner_phase_p99_ns'];
// (MODES is declared above, before EXPECTED_CELL_IDS — no duplicate here.)

const COUNTER_FIELDS = [
  'foreign_publish_ok_delta', 'foreign_or_unroutable_frees',
  'b4_u31_scan_segments_before_wave', 'b4_u31_scan_segments_after_wave',
  'b4_u31_holders_base_owner_end', 'b4_u31_no_pending_owner_end',
  'b4_u31_discovery_scans_owner_end',
];
// Activation observations that exist ONLY in the Sefer arm. The mimalloc
// binary structurally lacks these observers, so its raw rows carry JSON
// `null` for every one of them — never zero stubs, which would masquerade
// as measured observations.
const SEFER_ONLY_FIELDS = new Set([
  'foreign_publish_ok_delta', 'foreign_publish_ratio_vs_frees',
  'foreign_or_unroutable_frees',
  'b4_u31_scan_segments_before_wave', 'b4_u31_scan_segments_after_wave',
  'b4_u31_holders_base_owner_end', 'b4_u31_no_pending_owner_end',
  'b4_u31_discovery_scans_owner_end',
]);

function validateRecord(r, idx) {
  const where = `record ${idx + 1} (launch_order=${r.launch_order})`;
  assert(r !== null && typeof r === 'object' && !Array.isArray(r), `${where}: not a JSON object`);
  for (const f of REQUIRED_FIELDS) {
    assert(Object.hasOwn(r, f), `${where}: missing field ${f}`);
  }
  assert(r.schema === 'rp2_owner_phase_judge' && r.schema_version === 1,
    `${where}: unexpected schema identity`);
  assert(r.arm === 'sefer' || r.arm === 'mimalloc', `${where}: bad arm`);
  // Timing mode echo: total = one Instant pair (max/p99 null); tail =
  // per-call timers summed (timer overhead of tens of ns per call included
  // in owner_phase_total_ns).
  assert(MODES.includes(r.mode), `${where}: mode must be "total" or "tail", got ${JSON.stringify(r.mode)}`);
  // arm metadata must match the raw build cfg echo.
  assert((r.arm === 'mimalloc') === (r.rp2_mimalloc_cfg === true),
    `${where}: arm "${r.arm}" contradicts rp2_mimalloc_cfg=${r.rp2_mimalloc_cfg}`);
  // The primary protocol never builds mimalloc with the PRF01 oracle cfg.
  assert(!(r.arm === 'mimalloc' && r.sidecar_oracle_present === true),
    `${where}: mimalloc row must not carry the sidecar oracle (r19_sidecar_summary_oracle)`);
  assert(r.sefer_stats_present === (r.arm === 'sefer'),
    `${where}: sefer_stats_present must follow the sefer arm`);

  // exact allowed workload shape + 90% geometry
  const shape = SHAPES.find((sh) => sh.s === r.S && sh.block_size === r.block_size);
  assert(shape !== undefined, `${where}: workload shape S=${r.S} block_size=${r.block_size} not allowed`);
  assert(r.producers === PRODUCERS, `${where}: producers must be ${PRODUCERS}`);
  assert(r.segment_bytes === SEGMENT_BYTES, `${where}: segment_bytes mismatch`);
  assert(r.occupancy_num === OCC_NUM && r.occupancy_den === OCC_DEN,
    `${where}: occupancy fraction must be ${OCC_NUM}/${OCC_DEN}`);
  assert(r.blocks_per_segment === shape.blocks_per_segment,
    `${where}: blocks_per_segment ${r.blocks_per_segment} != ${shape.blocks_per_segment}`);
  assert(r.blocks_total === shape.blocks_total,
    `${where}: blocks_total ${r.blocks_total} != ${shape.blocks_total}`);

  // finite positive timing values (headline fields, present in both modes)
  for (const f of TIMING_FIELDS) {
    const v = r[f];
    assert(typeof v === 'number' && Number.isFinite(v) && v > 0,
      `${where}: ${f} must be finite positive, got ${v}`);
  }
  // Tail timing fields: real per-call observations in tail mode, JSON null
  // in total mode.
  if (r.mode === 'tail') {
    for (const f of TAIL_ONLY_TIMING_FIELDS) {
      const v = r[f];
      assert(typeof v === 'number' && Number.isSafeInteger(v) && v > 0,
        `${where}: tail mode ${f} must be a positive safe integer, got ${v}`);
    }
  } else {
    for (const f of TAIL_ONLY_TIMING_FIELDS) {
      assert(r[f] === null,
        `${where}: total mode ${f} must be JSON null (no per-call timer ran), got ${r[f]}`);
    }
  }

  // u64 seed/checksum identity: canonical decimal STRINGS (no leading zeros,
  // no sign, no whitespace), never JSON numbers. Compared exactly as strings.
  for (const f of U64_STRING_FIELDS) {
    assert(isDecimalString(r[f]),
      `${where}: ${f} must be a canonical decimal string, got ${JSON.stringify(r[f])}`);
  }
  // checksum pairing within the record (exact string equality)
  assert(r.input_checksum === r.output_checksum,
    `${where}: input/output checksum mismatch`);

  // wrapper fields
  assert(Number.isInteger(r.rep) && r.rep >= 1, `${where}: rep must be a positive integer`);
  assert(Number.isInteger(r.launch_order) && r.launch_order >= 0,
    `${where}: launch_order must be a non-negative integer`);
  assert(typeof r.cell_id === 'string' && r.cell_id.length > 0, `${where}: cell_id missing`);
  // cell_id label must be exactly derived from the record's OWN timing mode
  // and shape: `total_S4_B64` / `tail_S4_B64` (mode is part of the cell
  // identity; a bare shape-only label is rejected).
  assert(r.cell_id === `${r.mode}_S${r.S}_B${r.block_size}`,
    `${where}: cell_id "${r.cell_id}" must be exactly "${r.mode}_S${r.S}_B${r.block_size}"`);

  // Arm-conditional activation validation.
  if (r.arm === 'sefer') {
    // Every Sefer-only observation must be a REAL measured value: null is
    // rejected outright (a null here means the activation oracle never ran).
    for (const f of COUNTER_FIELDS) {
      assert(isSafeNonNegInt(r[f]),
        `${where}: sefer ${f} must be a finite safe non-negative integer, got ${r[f]}`);
    }
    // foreign_publish_ok_delta: required positive AND >= 95% of frees.
    assert(isPosSafeInt(r.foreign_publish_ok_delta),
      `${where}: sefer foreign_publish_ok_delta must be a positive safe integer, got ${r.foreign_publish_ok_delta}`);
    assert(r.foreign_publish_ok_delta * 100 >= r.blocks_total * 95,
      `${where}: activation failure — foreign_publish_ok_delta ${r.foreign_publish_ok_delta}` +
      ` < 95% of blocks_total ${r.blocks_total}`);
    // Ratio arithmetic: finite, non-null, exactly delta / blocks_total.
    assert(typeof r.foreign_publish_ratio_vs_frees === 'number' && Number.isFinite(r.foreign_publish_ratio_vs_frees),
      `${where}: sefer foreign_publish_ratio_vs_frees must be a finite number`);
    assert(Math.abs(r.foreign_publish_ratio_vs_frees - r.foreign_publish_ok_delta / r.blocks_total) <= 1e-12,
      `${where}: foreign_publish_ratio_vs_frees ${r.foreign_publish_ratio_vs_frees} != ` +
      `foreign_publish_ok_delta / blocks_total (${r.foreign_publish_ok_delta / r.blocks_total})`);
    // Upper bound: the publication counter is PROCESS-WIDE and may include
    // thread-scope/runtime allocations, so the ratio may exceed 1.0 — but not
    // meaningfully beyond it (inclusive cap 1.001; exact arithmetic retained).
    assert(r.foreign_publish_ratio_vs_frees <= 1.001,
      `${where}: foreign_publish_ratio_vs_frees ${r.foreign_publish_ratio_vs_frees} > 1.001 ` +
      `(allowed inclusive cap; the process-wide publication counter may exceed workload frees but not by this much)`);
    // Failure counters and b4 diagnostics MAY legitimately be zero: a
    // non-null zero is a real observation (zero unroutable frees = healthy;
    // zero b4 scans can genuinely happen), so only finiteness is required.
  } else {
    // mimalloc arm: every Sefer-only numeric field must be JSON null.
    // Reject ANY filled value — including zero — as an arm-label mixup.
    for (const f of SEFER_ONLY_FIELDS) {
      assert(r[f] === null,
        `${where}: mimalloc arm-label mixup — Sefer-only field ${f} must be null, got ${r[f]}`);
    }
  }

  assert(typeof r.sidecar_oracle_present === 'boolean',
    `${where}: sidecar_oracle_present must be a boolean, got ${r.sidecar_oracle_present}`);

  // timing internals: mean is floored total/blocks_total (both modes);
  // tail mode: max >= p99 >= 0; full_cycle covers wave + owner phase.
  assert(r.owner_phase_mean_ns_per_alloc === Math.floor(r.owner_phase_total_ns / r.blocks_total),
    `${where}: owner_phase_mean_ns_per_alloc ${r.owner_phase_mean_ns_per_alloc} != ` +
    `Math.floor(owner_phase_total_ns / blocks_total) = ${Math.floor(r.owner_phase_total_ns / r.blocks_total)}`);
  if (r.mode === 'tail') {
    assert(r.owner_phase_max_ns >= r.owner_phase_p99_ns && r.owner_phase_p99_ns >= 0,
      `${where}: timing order violated (need owner_phase_max_ns >= owner_phase_p99_ns >= 0)`);
  }
  assert(r.full_cycle_ns >= r.wave_ns + r.owner_phase_total_ns,
    `${where}: full_cycle_ns ${r.full_cycle_ns} < wave_ns + owner_phase_total_ns ` +
    `(${r.wave_ns + r.owner_phase_total_ns})`);

  // Sidecar oracle / reclaim policy.
  // The raw record has no explicit build-cfg echo field; the reducer treats a
  // sefer row with sidecar_oracle_present === true as coming from a PRF01-oracle
  // build (the primary protocol), and REQUIRES a positive reclaim delta there.
  // A sefer row with false/null is a truthful plain build: accepted, but reclaim
  // is marked NOT OBSERVED and no direct-reclaim claim is ever emitted.
  if (r.arm === 'sefer' && r.sidecar_oracle_present === true) {
    assert(typeof r.sidecar_reclaim_delta === 'number' && r.sidecar_reclaim_delta > 0,
      `${where}: sidecar oracle present but sidecar_reclaim_delta is not > 0`);
  } else if (r.arm === 'sefer') {
    assert(r.sidecar_reclaim_delta === null || r.sidecar_reclaim_delta === undefined,
      `${where}: plain sefer build must report sidecar_reclaim_delta null`);
  } else {
    assert(r.sidecar_oracle_present === false && r.sidecar_reclaim_delta === null,
      `${where}: mimalloc row must truthfully report no oracle and null reclaim`);
  }
  return r;
}

// ── pure reduction ───────────────────────────────────────────────────────────
const METRICS = ['wave_ns', 'owner_phase_total_ns', 'owner_phase_mean_ns_per_alloc',
  'owner_phase_max_ns', 'owner_phase_p99_ns', 'full_cycle_ns'];

function reduceRows(rows, opts = {}) {
  // Caller-declared expected timing mode (optional for the pure API, REQUIRED
  // on the CLI): each raw file comes from exactly ONE mode, so the caller
  // states which one it should be and the reducer rejects any contradiction.
  // The paired headline ratio is computed ONLY for mode 'total' archives
  // (one Instant pair, no per-call timer overhead); tail archives get arm
  // upper medians but NO paired time-ratio claim.
  const expectedMode = opts.expectedMode;
  assert(expectedMode === undefined || MODES.includes(expectedMode),
    `expectedMode must be "total" or "tail", got ${JSON.stringify(expectedMode)}`);
  const parsed = rows.map((line, i) => {
    assert(typeof line === 'string' && line.trim().length > 0, `record ${i + 1}: blank line`);
    let r;
    try { r = JSON.parse(line); } catch (e) { throw new Error(`rp2_owner_phase_report: record ${i + 1}: invalid JSON (${e.message})`); }
    return validateRecord(r, i);
  });
  assert(parsed.length > 0, 'input contains no records');

  // One timing mode per archive: a mix of total and tail rows would put
  // null-backed and measured metrics in the same table. Decided BEFORE the
  // completeness check, because the expected cell ids are mode-qualified.
  const modes = new Set(parsed.map((r) => r.mode));
  assert(modes.size === 1,
    `mixed timing modes in one archive (${[...modes].join(' + ')}); run one mode per archive`);
  const mode = parsed[0].mode;
  if (expectedMode !== undefined) {
    assert(mode === expectedMode,
      `archive timing mode is "${mode}" but the caller expected "${expectedMode}"; ` +
      `run one archive per mode and pass the matching expectedMode/--mode`);
  }

  // Archive completeness: every mode-qualified expected cell id of THIS
  // archive's mode must appear (exact set), and each cell id groups exactly
  // one (mode, shape) pair (already guaranteed per record).
  const modeExpectedIds = SHAPES.map((sh) => `${mode}_${sh.cell_id}`);
  const seenIds = new Set(parsed.map((r) => r.cell_id));
  for (const id of modeExpectedIds) {
    assert(seenIds.has(id), `incomplete archive: expected cell ${id} is missing from the input`);
  }
  assert(seenIds.size === modeExpectedIds.length,
    `unexpected cell ids present: ${[...seenIds].filter((id) => !modeExpectedIds.includes(id)).join(', ')}`);

  // launch_order must be globally increasing and unique.
  const orders = parsed.map((r) => r.launch_order);
  for (let i = 1; i < orders.length; i++) {
    assert(orders[i] > orders[i - 1], `launch_order not globally increasing at record ${i + 1}`);
  }
  // rep positive and unique per (cell_id, arm).
  const seen = new Map();
  for (const r of parsed) {
    const k = `${r.cell_id}|${r.arm}|${r.rep}`;
    assert(!seen.has(k), `duplicate rep ${r.rep} for ${r.cell_id}/${r.arm}`);
    seen.set(k, r);
  }

  // Group into pairs: each (cell_id, rep) must have exactly sefer + mimalloc.
  const cells = new Map();
  for (const r of parsed) {
    if (!cells.has(r.cell_id)) cells.set(r.cell_id, { cell_id: r.cell_id, reps: new Map() });
    const cell = cells.get(r.cell_id);
    if (!cell.reps.has(r.rep)) cell.reps.set(r.rep, {});
    const slot = cell.reps.get(r.rep);
    assert(!(r.arm in slot), `${r.cell_id} rep ${r.rep}: duplicate arm ${r.arm}`);
    slot[r.arm] = r;
  }
  for (const cell of cells.values()) {
    for (const [rep, slot] of cell.reps) {
      assert(slot.sefer && slot.mimalloc, `${cell.cell_id} rep ${rep}: incomplete pair (need sefer + mimalloc)`);
      // Checksums and seed must match across arms within the same rep
      // (same cell) — EXACT string comparison, never numeric conversion.
      assert(slot.sefer.input_checksum === slot.mimalloc.input_checksum,
        `${cell.cell_id} rep ${rep}: input checksum differs between arms`);
      assert(slot.sefer.seed === slot.mimalloc.seed,
        `${cell.cell_id} rep ${rep}: seed differs between arms (string compare)`);
    }
  }

  const label = (cell_id) => {
    const any = parsed.find((r) => r.cell_id === cell_id);
    return `${any.S}x${any.block_size} (cell ${cell_id})`;
  };

  const reduced = { n_samples: parsed.length, mode, cells: [] };
  let plainSeferRows = 0;
  for (const [cell_id, cell] of cells) {
    const reps = [...cell.reps.keys()].sort((a, b) => a - b);
    const n = reps.length;
    assert(n >= 7, `${cell_id}: need >= 7 paired samples, got ${n}`);
    const arms = {};
    for (const armName of ['sefer', 'mimalloc']) {
      const rowsA = reps.map((rep) => cell.reps.get(rep)[armName]);
      const perMetric = {};
      for (const m of METRICS) {
        const vals = rowsA.map((r) => r[m]);
        // total mode: max/p99 are null on every row — keep them null, never
        // fabricate numbers.
        perMetric[m] = vals.every((v) => v === null) ? null : upperMedian(vals);
      }
      arms[armName] = {
        n,
        upper_median: perMetric,
        activation_ok_count: rowsA.filter((r) =>
          typeof r.foreign_publish_ok_delta === 'number' &&
          r.foreign_publish_ok_delta * 100 >= r.blocks_total * 95).length,
        reclaim_observed_count: rowsA.filter((r) => r.sidecar_oracle_present === true && r.sidecar_reclaim_delta > 0).length,
        plain_rows: rowsA.filter((r) => r.sidecar_oracle_present !== true).length,
      };
      plainSeferRows += arms[armName].plain_rows * (armName === 'sefer' ? 1 : 0);
    }
    // Primary paired statistic — mode 'total' ONLY: per-rep log ratios
    // ln(sefer/mimalloc) on owner_phase_total_ns (ONE Instant pair, no
    // per-call timer overhead), geometric-mean ratio, two-sided 95%
    // Student-t CI on logs. Tail archives get NO paired time-ratio claim
    // (per-call totals there include tens of ns/call of timer overhead).
    let paired = null;
    if (mode === 'total') {
      const logs = reps.map((rep) => {
        const s = cell.reps.get(rep).sefer.owner_phase_total_ns;
        const m = cell.reps.get(rep).mimalloc.owner_phase_total_ns;
        return Math.log(s / m);
      });
      const mLog = mean(logs);
      const sd = Math.sqrt(logs.reduce((acc, x) => acc + (x - mLog) ** 2, 0) / (logs.length - 1));
      const { t, note } = tCrit95(logs.length - 1);
      const half = t * sd / Math.sqrt(logs.length);
      const geom = Math.exp(mLog);
      const ciLow = Math.exp(mLog - half);
      const ciHigh = Math.exp(mLog + half);
      // Output-arithmetic self-checks before any rendering.
      assert(Math.abs(geom - Math.exp(mLog)) <= 1e-12, 'ratio arithmetic self-check failed (geometric mean)');
      assert(ciLow <= geom && geom <= ciHigh, 'ratio CI does not contain the point estimate');
      paired = {
        metric: 'owner_phase_total_ns',
        statistic: 'geometric mean of per-repetition paired ratios exp(mean(ln(sefer/mimalloc)))',
        interval: `two-sided 95% Student-t CI on the log ratios (${note}, t*=${t})`,
        geometric_mean_ratio: geom,
        ci_low: ciLow,
        ci_high: ciHigh,
        sefer_faster_reps: reps.filter((rep) =>
          cell.reps.get(rep).sefer.owner_phase_total_ns < cell.reps.get(rep).mimalloc.owner_phase_total_ns).length,
      };
    }
    reduced.cells.push({
      cell_id,
      label: label(cell_id),
      n,
      arms,
      paired,
      reclaim_observed: arms.sefer.reclaim_observed_count === n,
    });
  }
  reduced.plain_mode = plainSeferRows > 0;
  return reduced;
}

// ── rendering ────────────────────────────────────────────────────────────────
const fmt = (v, d = 2) => v.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const fmtMetric = (v) => (v === null ? 'null' : fmt(v));
const fmtMetricMd = (v) => (v === null ? 'null (total mode: no per-call samples)' : fmt(v));
const csvCell = (v) => {
  const s = String(v);
  return /[",\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
};
const csvLine = (cells) => cells.map(csvCell).join(',');

function render(red) {
  // summary.csv
  const csv = [csvLine(['cell_id', 'shape', 'n_paired_reps', 'metric',
    'sefer_upper_median_ns', 'mimalloc_upper_median_ns',
    'geomean_ratio_sefer_over_mimalloc', 'ratio_ci95_low', 'ratio_ci95_high',
    'sefer_faster_reps_of_n', 'reclaim_observed_sefer_of_n'])];
  for (const c of red.cells) {
    for (const m of METRICS) {
      const isPrimary = m === 'owner_phase_total_ns' && c.paired !== null;
      csv.push(csvLine([
        c.cell_id, c.label, c.n, m,
        fmtMetric(c.arms.sefer.upper_median[m]), fmtMetric(c.arms.mimalloc.upper_median[m]),
        isPrimary ? c.paired.geometric_mean_ratio.toFixed(4) : '',
        isPrimary ? c.paired.ci_low.toFixed(4) : '',
        isPrimary ? c.paired.ci_high.toFixed(4) : '',
        isPrimary ? `${c.paired.sefer_faster_reps}/${c.n}` : '',
        `${c.arms.sefer.reclaim_observed_count}/${c.n}`,
      ]));
    }
  }

  // tables.md — deterministic headers, explicit denominators, ratios (not %).
  const md = [];
  md.push('# RP2 owner-phase paired judge — reduced tables');
  md.push('');
  md.push(`Records reduced: ${red.n_samples} across ${red.cells.length} cells. Timing mode: ${red.mode} ` +
    `(total = one Instant pair around the owner loop, max/p99 null; tail = per-call timers, ` +
    `owner_phase_total_ns includes tens of ns per call of timer overhead). ` +
    `The paired Sefer/mimalloc time ratio is computed ONLY from total-mode archives; tail archives carry NO paired ratio claim. ` +
    `Per-arm summary values are the repository upper-middle convention \`sorted[Math.floor(n/2)]\` over per-repetition samples (n >= 7 per cell). ` +
    `The primary Sefer/mimalloc ratio is the geometric mean of per-repetition paired log ratios \`ln(sefer/mimalloc)\` on \`owner_phase_total_ns\`, with a two-sided 95% Student-t interval on the logs. No gate verdict is declared here.`);
  if (red.plain_mode) {
    md.push('');
    md.push('NOTE: plain (non-oracle) Sefer rows are present. Reclaim is **NOT OBSERVED** for those rows: the PRF01 sidecar oracle was not compiled in, so no direct-reclaim claim is made anywhere below.');
  }
  md.push('');
  for (const c of red.cells) {
    md.push(`## Cell ${c.cell_id} — ${c.label}`);
    md.push('');
    md.push('| metric | sefer upper-median (ns) | mimalloc upper-median (ns) |');
    md.push('|---|---:|---:|');
    for (const m of METRICS) {
      md.push(`| ${m} | ${fmtMetricMd(c.arms.sefer.upper_median[m])} | ${fmtMetricMd(c.arms.mimalloc.upper_median[m])} |`);
    }
    md.push('');
    if (c.paired !== null) {
      const p = c.paired;
      md.push(`Paired ratio (sefer / mimalloc), metric \`${p.metric}\`: **${p.geometric_mean_ratio.toFixed(4)}** ` +
        `— statistic: ${p.statistic}; ${p.interval}; 95% CI [${p.ci_low.toFixed(4)}, ${p.ci_high.toFixed(4)}]; ` +
        `sefer faster in ${p.sefer_faster_reps} of ${c.n} paired repetitions (denominator: ${c.n} reps).`);
    } else {
      md.push(`NO paired time-ratio is reported for this cell: this archive is mode \`${red.mode}\` ` +
        `(per-call totals include tens of ns/call of timer overhead), and the headline paired ratio is ` +
        `computed from total-mode archives only.`);
    }
    md.push('');
    // Activation table with explicit denominators.
    md.push('| activation observation (per arm) | sefer | mimalloc |');
    md.push('|---|---:|---:|');
    md.push(`| foreign publish ok >= 95% of blocks_total (published / blocks_total) | ${c.arms.sefer.activation_ok_count} of ${c.n} | ${c.arms.mimalloc.activation_ok_count} of ${c.n} |`);
    md.push(`| sidecar reclaim observed (oracle present AND reclaim delta > 0) | ${c.arms.sefer.reclaim_observed_count} of ${c.n} | ${c.arms.mimalloc.reclaim_observed_count} of ${c.n} |`);
    md.push('');
    if (!c.reclaim_observed) {
      md.push('Reclaim NOT OBSERVED in this cell (oracle absent in at least one Sefer row); no direct-reclaim claim is made.');
      md.push('');
    }
  }
  return { csv: `${csv.join('\n')}\n`, md: `${md.join('\n')}\n` };
}

// ── CLI ──────────────────────────────────────────────────────────────────────
function parseArgs(argv) {
  const get = (flag) => {
    const i = argv.indexOf(flag);
    if (i === -1) return undefined;
    const v = argv[i + 1];
    assert(v !== undefined && !v.startsWith('--'), `${flag} requires a value`);
    return v;
  };
  const input = get('--input');
  const out = get('--out');
  const mode = get('--mode');
  const check = argv.includes('--check');
  const USAGE = 'usage: --input <raw.jsonl> --out <dir> --mode <total|tail> [--check]';
  assert(input !== undefined, `${USAGE} (--input is required)`);
  assert(out !== undefined, `${USAGE} (--out is required)`);
  assert(mode !== undefined, `${USAGE} (--mode is required: each archive is ONE mode)`);
  assert(MODES.includes(mode), `--mode must be "total" or "tail", got ${JSON.stringify(mode)}`);
  const extra = argv.filter((a, i) =>
    !['--input', '--out', '--mode', '--check'].includes(a) &&
    argv[i - 1] !== '--input' && argv[i - 1] !== '--out' && argv[i - 1] !== '--mode');
  assert(extra.length === 0, `unexpected arguments: ${extra.join(' ')}`);
  return { input, out, mode, check };
}

function main() {
  const { input, out, mode, check } = parseArgs(process.argv.slice(2));
  const csvPath = resolve(out, 'summary.csv');
  const mdPath = resolve(out, 'tables.md');
  const rows = readFileSync(input, 'utf8').split('\n').filter((l) => l.trim().length > 0);
  const red = reduceRows(rows, { expectedMode: mode });
  const { csv, md } = render(red);
  if (check) {
    const okCsv = readFileSync(csvPath, 'utf8') === csv;
    const okMd = readFileSync(mdPath, 'utf8') === md;
    assert(okCsv && okMd, `outputs stale or missing: ${!okCsv ? csvPath : ''} ${!okMd ? mdPath : ''} — regenerate without --check`);
    console.log('[rp2_owner_phase_report] --check OK');
  } else {
    mkdirSync(out, { recursive: true });
    writeFileSync(csvPath, csv);
    writeFileSync(mdPath, md);
    console.log(`[rp2_owner_phase_report] wrote ${csvPath} and ${mdPath} (${red.n_samples} records, ${red.cells.length} cells, mode ${red.mode})`);
  }
}

// CLI only: importing this module for tests must not execute main.
const invokedDirectly =
  process.argv[1] !== undefined && import.meta.url === pathToFileURL(resolve(process.argv[1])).href;
if (invokedDirectly) main();
export { reduceRows, render, validateRecord, SHAPES, EXPECTED_CELL_IDS, T95, tCrit95, MODES };
