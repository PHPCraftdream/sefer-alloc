// P276 — RP2 owner-phase paired judge reducer.
// Cargo-free, benchmark-free: reads the driver's raw JSONL (one JSON record per
// process launch, each wrapped with `rep`, `launch_order`, `cell_id`) and writes
// `<out>/summary.csv` + `<out>/tables.md`. Never launches anything.
//
// The paired statistic — geometric mean of per-repetition clean-sefer/mimalloc
// ratios with a two-sided 95% Student-t interval on the logs — is computed in
// TOTAL mode ONLY, on THREE metrics: `owner_phase_total_ns`, `wave_ns` and
// `full_cycle_ns` (PAIRED_METRICS below). Tail archives carry NO paired
// statistic for any metric.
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

// Three arms per (cell, rep):
//   sefer        — CLEAN build: no bench-internals; every Sefer-only counter
//                  field is JSON null, sidecar_oracle_present false,
//                  sefer_stats_present false. Primary comparisons use THIS arm.
//   sefer_oracle — bench-internals (PRF01 oracle) build: all counter fields
//                  populated, sidecar_oracle_present true with a positive
//                  reclaim delta. Used ONLY for the oracle-vs-clean
//                  perturbation table and the activation table.
//   mimalloc     — all Sefer-only fields null.
const ARMS = ['sefer', 'sefer_oracle', 'mimalloc'];
const isSeferFamily = (arm) => arm === 'sefer' || arm === 'sefer_oracle';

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
  // minor-fault counters: REQUIRED but nullable (null or non-negative safe
  // integer in every arm) — getrusage granularity differs per platform.
  'minflt_fill', 'minflt_wave', 'minflt_owner',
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
// Minor-fault counters per phase: nullable in every arm.
const MINFLT_FIELDS = ['minflt_fill', 'minflt_wave', 'minflt_owner'];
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
  assert(r.arm === 'sefer' || r.arm === 'sefer_oracle' || r.arm === 'mimalloc',
    `${where}: arm must be "sefer", "sefer_oracle" or "mimalloc", got ${JSON.stringify(r.arm)}`);
  // Timing mode echo: total = one Instant pair (max/p99 null); tail =
  // per-call timers summed (timer overhead of tens of ns per call included
  // in owner_phase_total_ns).
  assert(MODES.includes(r.mode), `${where}: mode must be "total" or "tail", got ${JSON.stringify(r.mode)}`);
  // arm metadata must match the raw build cfg echo.
  assert((r.arm === 'mimalloc') === (r.rp2_mimalloc_cfg === true),
    `${where}: arm "${r.arm}" contradicts rp2_mimalloc_cfg=${r.rp2_mimalloc_cfg}`);
  // The sefer-family arms never build mimalloc with the PRF01 oracle cfg.
  assert(!(isSeferFamily(r.arm) && r.sidecar_oracle_present === true && r.arm !== 'sefer_oracle'),
    `${where}: clean sefer row must not carry the sidecar oracle (r19_sidecar_summary_oracle)`);
  // sefer_stats_present is true ONLY for the bench-internals oracle build.
  assert(r.sefer_stats_present === (r.arm === 'sefer_oracle'),
    `${where}: sefer_stats_present must be true exactly for the sefer_oracle arm`);

  // Minor-fault counters: null OR a non-negative safe integer, in EVERY arm.
  for (const f of MINFLT_FIELDS) {
    assert(r[f] === null || isSafeNonNegInt(r[f]),
      `${where}: ${f} must be JSON null or a non-negative safe integer, got ${JSON.stringify(r[f])}`);
  }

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
  if (r.arm === 'sefer_oracle') {
    // Every Sefer-only observation must be a REAL measured value: null is
    // rejected outright (a null here means the activation oracle never ran).
    for (const f of COUNTER_FIELDS) {
      assert(isSafeNonNegInt(r[f]),
        `${where}: sefer_oracle ${f} must be a finite safe non-negative integer, got ${r[f]}`);
    }
    // foreign_publish_ok_delta: required positive AND >= 95% of frees.
    assert(isPosSafeInt(r.foreign_publish_ok_delta),
      `${where}: sefer_oracle foreign_publish_ok_delta must be a positive safe integer, got ${r.foreign_publish_ok_delta}`);
    assert(r.foreign_publish_ok_delta * 100 >= r.blocks_total * 95,
      `${where}: activation failure — foreign_publish_ok_delta ${r.foreign_publish_ok_delta}` +
      ` < 95% of blocks_total ${r.blocks_total}`);
    // Ratio arithmetic: finite, non-null, exactly delta / blocks_total.
    assert(typeof r.foreign_publish_ratio_vs_frees === 'number' && Number.isFinite(r.foreign_publish_ratio_vs_frees),
      `${where}: sefer_oracle foreign_publish_ratio_vs_frees must be a finite number`);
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
  } else if (r.arm === 'sefer') {
    // CLEAN sefer build: no bench-internals — every Sefer-only field must be
    // JSON null (reject ANY filled value, including zero, as an arm-label or
    // build-cfg mixup).
    for (const f of SEFER_ONLY_FIELDS) {
      assert(r[f] === null,
        `${where}: clean sefer arm-label mixup — Sefer-only field ${f} must be null on a clean build, got ${r[f]}`);
    }
    assert(r.sidecar_oracle_present === false,
      `${where}: clean sefer row must report sidecar_oracle_present false, got ${r.sidecar_oracle_present}`);
    assert(r.sidecar_reclaim_delta === null,
      `${where}: clean sefer build must report sidecar_reclaim_delta null, got ${r.sidecar_reclaim_delta}`);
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

  // Sidecar oracle / reclaim policy:
  //   sefer_oracle (PRF01-oracle build)  ⇒ oracle present, reclaim delta > 0.
  //   sefer (clean) / mimalloc           ⇒ oracle absent, reclaim delta null.
  if (r.arm === 'sefer_oracle') {
    assert(r.sidecar_oracle_present === true,
      `${where}: sefer_oracle row must report sidecar_oracle_present true, got ${r.sidecar_oracle_present}`);
    assert(typeof r.sidecar_reclaim_delta === 'number' && r.sidecar_reclaim_delta > 0,
      `${where}: sidecar oracle present but sidecar_reclaim_delta is not > 0`);
  } else {
    assert(r.sidecar_oracle_present === false && r.sidecar_reclaim_delta === null,
      `${where}: ${r.arm} row must truthfully report no oracle (sidecar_oracle_present false) and null reclaim`);
  }
  return r;
}

// ── pure reduction ───────────────────────────────────────────────────────────
const METRICS = ['wave_ns', 'owner_phase_total_ns', 'owner_phase_mean_ns_per_alloc',
  'owner_phase_max_ns', 'owner_phase_p99_ns', 'full_cycle_ns'];
// Perturbation metrics: oracle-versus-clean paired ratios (total mode only).
const PERT_METRICS = ['wave_ns', 'owner_phase_total_ns'];
// Headline paired metrics: clean-sefer/mimalloc paired statistic, total mode
// ONLY. The first entry is the primary (owner phase) metric.
const PAIRED_METRICS = ['owner_phase_total_ns', 'full_cycle_ns', 'wave_ns'];

// One metric-parameterized paired-statistic helper (no duplicated
// computation): per-rep operands AND computed ratios are RETAINED so every
// later consumer (renderer, tests) can re-derive and re-assert each ratio
// from its operands and the summary from those retained ratios.
function pairedStatistic(cell, reps, cell_id, metric) {
  const pairs = reps.map((rep) => {
    const s = cell.reps.get(rep).sefer[metric];
    const m = cell.reps.get(rep).mimalloc[metric];
    assert(Number.isFinite(s) && s > 0 && Number.isFinite(m) && m > 0,
      `${cell_id} rep ${rep}: paired operands for ${metric} must be finite positive`);
    return { rep, sefer: s, mimalloc: m, ratio: s / m };
  });
  for (const p of pairs) {
    assert(Math.abs(p.ratio - p.sefer / p.mimalloc) <= 1e-15,
      `${cell_id}: paired ratio arithmetic self-check failed for ${metric} (rep ${p.rep})`);
  }
  const logs = pairs.map((p) => Math.log(p.ratio));
  const mLog = mean(logs);
  const sd = Math.sqrt(logs.reduce((acc, x) => acc + (x - mLog) ** 2, 0) / (logs.length - 1));
  const { t, note } = tCrit95(logs.length - 1);
  const half = t * sd / Math.sqrt(logs.length);
  const geom = Math.exp(mLog);
  const ciLow = Math.exp(mLog - half);
  const ciHigh = Math.exp(mLog + half);
  // Output-arithmetic self-checks before any rendering: recompute the
  // geomean and interval STRICTLY from the retained operand values (not
  // from the already-computed summary), then compare exactly.
  const chkLogs = pairs.map((p) => Math.log(p.sefer / p.mimalloc));
  const chkM = mean(chkLogs);
  const chkSd = Math.sqrt(chkLogs.reduce((acc, x) => acc + (x - chkM) ** 2, 0) / (chkLogs.length - 1));
  const chkHalf = t * chkSd / Math.sqrt(chkLogs.length);
  assert(Math.abs(geom - Math.exp(chkM)) <= 1e-12, 'ratio arithmetic self-check failed (geometric mean)');
  assert(Math.abs(ciLow - Math.exp(chkM - chkHalf)) <= 1e-12 &&
    Math.abs(ciHigh - Math.exp(chkM + chkHalf)) <= 1e-12,
    'ratio arithmetic self-check failed (Student-t interval)');
  assert(ciLow <= geom && geom <= ciHigh, 'ratio CI does not contain the point estimate');
  return {
    metric,
    statistic: 'geometric mean of per-repetition paired ratios exp(mean(ln(sefer/mimalloc)))',
    interval: `two-sided 95% Student-t CI on the log ratios (${note}, t*=${t})`,
    pairs,
    ratios: pairs.map((p) => p.ratio),
    geometric_mean_ratio: geom,
    ci_low: ciLow,
    ci_high: ciHigh,
    sefer_faster_reps: pairs.filter((p) => p.sefer < p.mimalloc).length,
  };
}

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

  // Group into triples: each (cell_id, rep) must have exactly
  // sefer + sefer_oracle + mimalloc (ALL 3 arms — any missing arm for any
  // (cell, rep) makes the archive incomplete and is rejected).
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
      for (const a of ARMS) {
        assert(slot[a], `${cell.cell_id} rep ${rep}: incomplete arm set (need sefer + sefer_oracle + mimalloc; missing ${a})`);
      }
      // Checksums and seed must match across ALL arms within the same rep
      // (same cell) — EXACT string comparison, never numeric conversion.
      assert(slot.sefer.input_checksum === slot.sefer_oracle.input_checksum &&
        slot.sefer.input_checksum === slot.mimalloc.input_checksum,
        `${cell.cell_id} rep ${rep}: input checksum differs between arms`);
      assert(slot.sefer.seed === slot.sefer_oracle.seed && slot.sefer.seed === slot.mimalloc.seed,
        `${cell.cell_id} rep ${rep}: seed differs between arms (string compare)`);
    }
  }

  const label = (cell_id) => {
    const any = parsed.find((r) => r.cell_id === cell_id);
    return `${any.S}x${any.block_size} (cell ${cell_id})`;
  };

  const reduced = { n_samples: parsed.length, mode, cells: [] };
  for (const [cell_id, cell] of cells) {
    const reps = [...cell.reps.keys()].sort((a, b) => a - b);
    const n = reps.length;
    assert(n >= 7, `${cell_id}: need >= 7 paired samples per arm, got ${n}`);
    const arms = {};
    for (const armName of ARMS) {
      const rowsA = reps.map((rep) => cell.reps.get(rep)[armName]);
      const perMetric = {};
      for (const m of METRICS) {
        const vals = rowsA.map((r) => r[m]);
        // total mode: max/p99 are null on every row — keep them null, never
        // fabricate numbers.
        perMetric[m] = vals.every((v) => v === null) ? null : upperMedian(vals);
      }
      // Minor-fault medians per phase: null only when EVERY row is null.
      const minfltMedian = {};
      for (const f of MINFLT_FIELDS) {
        const vals = rowsA.map((r) => r[f]);
        minfltMedian[f] = vals.every((v) => v === null) ? null : upperMedian(vals);
      }
      arms[armName] = {
        n,
        upper_median: perMetric,
        minflt_median: minfltMedian,
        activation_ok_count: rowsA.filter((r) =>
          typeof r.foreign_publish_ok_delta === 'number' &&
          r.foreign_publish_ok_delta * 100 >= r.blocks_total * 95).length,
        reclaim_observed_count: rowsA.filter((r) => r.sidecar_oracle_present === true && r.sidecar_reclaim_delta > 0).length,
      };
    }
    // Activation statistics — computed ONLY from the sefer_oracle rows
    // (clean sefer and mimalloc carry no oracle counters). Operand arrays
    // are retained so rendering can re-derive (and assert) every median.
    const oracleRowsA = reps.map((rep) => cell.reps.get(rep).sefer_oracle);
    const actOperand = (f) => oracleRowsA.map((r) => r[f]);
    const activation = {
      oracle_rows: oracleRowsA.length,
      operand_publish_ratio: actOperand('foreign_publish_ratio_vs_frees'),
      operand_reclaim_delta: actOperand('sidecar_reclaim_delta'),
      operand_discovery_scans: actOperand('b4_u31_discovery_scans_owner_end'),
      operand_holders: actOperand('b4_u31_holders_base_owner_end'),
    };
    activation.median_publish_ratio = upperMedian(activation.operand_publish_ratio);
    activation.median_reclaim_delta = upperMedian(activation.operand_reclaim_delta);
    activation.median_discovery_scans = upperMedian(activation.operand_discovery_scans);
    activation.median_holders = upperMedian(activation.operand_holders);

    // Perturbation — oracle-versus-clean paired ratios (sefer_oracle / sefer)
    // on wave_ns and owner_phase_total_ns, total mode ONLY. NOT an allocator
    // comparison: both numerator and denominator are the same allocator,
    // differing only in bench-internals instrumentation.
    let perturbation = null;
    if (mode === 'total') {
      perturbation = {
        title: 'Oracle-versus-clean perturbation (NOT an allocator comparison)',
        entries: PERT_METRICS.map((m) => {
          const pairs = reps.map((rep) => {
            const oracle = cell.reps.get(rep).sefer_oracle[m];
            const clean = cell.reps.get(rep).sefer[m];
            assert(Number.isFinite(oracle) && Number.isFinite(clean) && clean > 0,
              `${cell_id} rep ${rep}: perturbation operands for ${m} must be finite positive`);
            return { oracle, clean, ratio: oracle / clean };
          });
          for (const p of pairs) {
            assert(Math.abs(p.ratio - p.oracle / p.clean) <= 1e-15,
              `${cell_id}: perturbation ratio arithmetic self-check failed for ${m}`);
          }
          const ratios = pairs.map((p) => p.ratio);
          // Non-vacuous median self-check: recompute from the retained
          // per-rep operands (oracle/clean), not from `ratios` itself.
          const median = upperMedian(pairs.map((p) => p.oracle / p.clean));
          assert(Math.abs(median - upperMedian(ratios)) === 0,
            `${cell_id}: perturbation median self-check failed for ${m}`);
          return {
            metric: m,
            statistic: `per-repetition paired ratio sefer_oracle.${m} / sefer.${m}; ` +
              `cell summary = upper-middle median (sorted[Math.floor(n/2)]) of those ratios`,
            pairs,
            ratios,
            median,
          };
        }),
      };
    }

    // Primary paired statistic — CLEAN sefer vs mimalloc, mode 'total' ONLY:
    // per-rep log ratios ln(sefer/mimalloc) on EACH of PAIRED_METRICS (ONE
    // Instant pair, no per-call timer overhead), geometric-mean ratio,
    // two-sided 95% Student-t CI on logs. Tail archives get NO paired
    // time-ratio claim (per-call totals there include tens of ns/call of
    // timer overhead). `paired` is the primary (owner-phase) entry and is
    // EXACTLY the same object as paired_by_metric.owner_phase_total_ns.
    const pairedByMetric = {};
    if (mode === 'total') {
      for (const metric of PAIRED_METRICS) {
        pairedByMetric[metric] = pairedStatistic(cell, reps, cell_id, metric);
      }
    }
    const paired = mode === 'total' ? pairedByMetric.owner_phase_total_ns : null;
    reduced.cells.push({
      cell_id,
      label: label(cell_id),
      n,
      arms,
      activation,
      perturbation,
      paired,
      paired_by_metric: mode === 'total'
        ? Object.fromEntries(PAIRED_METRICS.map((m) => [m, pairedByMetric[m]]))
        : null,
      reclaim_observed: arms.sefer_oracle.reclaim_observed_count === n,
    });
  }
  reduced.oracle_rows = parsed.filter((r) => r.arm === 'sefer_oracle').length;
  reduced.clean_sefer_rows = parsed.filter((r) => r.arm === 'sefer').length;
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
  // summary.csv — primary columns compare CLEAN sefer vs mimalloc ONLY
  // (no oracle timing medians here); the sefer_oracle perturbation ratios
  // (total mode) and minor-fault medians per arm are separate columns.
  const minfltCols = MINFLT_FIELDS.flatMap((f) =>
    ARMS.map((a) => `${a}_${f}_median`));
  const csv = [csvLine(['cell_id', 'shape', 'n_paired_reps', 'metric',
    'sefer_upper_median_ns', 'mimalloc_upper_median_ns',
    'geomean_ratio_sefer_over_mimalloc', 'ratio_ci95_low', 'ratio_ci95_high',
    'sefer_faster_reps_of_n', 'reclaim_observed_sefer_oracle_of_n',
    'perturb_median_ratio_wave_sefer_oracle_over_sefer',
    'perturb_median_ratio_owner_phase_total_sefer_oracle_over_sefer',
    ...minfltCols])];
  for (const c of red.cells) {
    const pertMed = (m) => {
      if (c.perturbation === null) return '';
      const e = c.perturbation.entries.find((x) => x.metric === m);
      // Assert the rendered median against its operands before formatting.
      assert(Math.abs(e.median - upperMedian(e.pairs.map((p) => p.oracle / p.clean))) === 0,
        `${c.cell_id}: rendered perturbation median does not match its operands (${m})`);
      return e.median.toFixed(4);
    };
    for (const m of METRICS) {
      const pm = c.paired_by_metric !== null ? c.paired_by_metric[m] : null;
      csv.push(csvLine([
        c.cell_id, c.label, c.n, m,
        fmtMetric(c.arms.sefer.upper_median[m]),
        fmtMetric(c.arms.mimalloc.upper_median[m]),
        pm ? pm.geometric_mean_ratio.toFixed(4) : '',
        pm ? pm.ci_low.toFixed(4) : '',
        pm ? pm.ci_high.toFixed(4) : '',
        pm ? `${pm.sefer_faster_reps}/${c.n}` : '',
        `${c.arms.sefer_oracle.reclaim_observed_count}/${c.n}`,
        pertMed('wave_ns'),
        pertMed('owner_phase_total_ns'),
        ...MINFLT_FIELDS.flatMap((f) => ARMS.map((a) => fmtMetric(c.arms[a].minflt_median[f]))),
      ]));
    }
  }

  // tables.md — deterministic headers, explicit denominators, ratios (not %).
  const md = [];
  md.push('# RP2 owner-phase paired judge — reduced tables');
  md.push('');
  md.push(`Records reduced: ${red.n_samples} across ${red.cells.length} cells ` +
    `(${red.clean_sefer_rows} clean sefer rows, ${red.oracle_rows} sefer_oracle rows, ` +
    `${red.n_samples - red.clean_sefer_rows - red.oracle_rows} mimalloc rows; 3 arms per repetition). Timing mode: ${red.mode} ` +
    `(total = one Instant pair around the owner loop, max/p99 null; tail = per-call timers, ` +
    `owner_phase_total_ns includes tens of ns per call of timer overhead). ` +
    `The primary paired CLEAN-sefer/mimalloc ratios (on \`owner_phase_total_ns\`, \`wave_ns\` and \`full_cycle_ns\`) ` +
    `are computed ONLY from total-mode archives; tail archives carry NO paired ratio claim. ` +
    `Per-arm summary values are the repository upper-middle convention \`sorted[Math.floor(n/2)]\` over per-repetition samples (n >= 7 per cell per arm). ` +
    `Each paired Sefer/mimalloc ratio is the geometric mean of per-repetition paired log ratios \`ln(sefer/mimalloc)\` ` +
    `(clean sefer over mimalloc) on \`owner_phase_total_ns\`, \`wave_ns\` and \`full_cycle_ns\`, with a two-sided 95% Student-t interval on the logs. No gate verdict is declared here.`);
  md.push('');
  for (const c of red.cells) {
    md.push(`## Cell ${c.cell_id} — ${c.label}`);
    md.push('');
    md.push('| metric | sefer upper-median (ns) | mimalloc upper-median (ns) |');
    md.push('|---|---:|---:|');
    for (const m of METRICS) {
      md.push(`| ${m} | ${fmtMetricMd(c.arms.sefer.upper_median[m])} | ` +
        `${fmtMetricMd(c.arms.mimalloc.upper_median[m])} |`);
    }
    md.push('');
    if (c.paired_by_metric !== null) {
      for (const m of PAIRED_METRICS) {
        const p = c.paired_by_metric[m];
        // Re-derive EVERY printed paired quantity from the retained operands
        // before printing (statistic names come from the computing code).
        const reLogs = p.pairs.map((q) => {
          assert(Math.abs(q.ratio - q.sefer / q.mimalloc) <= 1e-15,
            `${c.cell_id}: rendered paired ratio does not match its operands (${m}, rep ${q.rep})`);
          return Math.log(q.sefer / q.mimalloc);
        });
        const reM = mean(reLogs);
        const reSd = Math.sqrt(reLogs.reduce((acc, x) => acc + (x - reM) ** 2, 0) / (reLogs.length - 1));
        assert(Math.abs(p.geometric_mean_ratio - Math.exp(reM)) <= 1e-12,
          `${c.cell_id}: rendered paired geomean does not match its operands (${m})`);
        assert(Math.abs(p.ratios[p.ratios.length - 1] -
          p.pairs[p.pairs.length - 1].sefer / p.pairs[p.pairs.length - 1].mimalloc) <= 1e-15,
          `${c.cell_id}: stored paired ratios diverge from operands (${m})`);
        const fastRe = p.pairs.filter((q) => q.sefer < q.mimalloc).length;
        assert(fastRe === p.sefer_faster_reps,
          `${c.cell_id}: rendered sefer_faster_reps does not match its operands (${m})`);
        const tAgain = p.interval.match(/t\*=([0-9.]+)/);
        assert(tAgain !== null && Number(tAgain[1]) === tCrit95(reLogs.length - 1).t,
          `${c.cell_id}: rendered t* does not match the Student-t computing code (${m})`);
        const halfAgain = tCrit95(reLogs.length - 1).t * reSd / Math.sqrt(reLogs.length);
        assert(Math.abs(p.ci_low - Math.exp(reM - halfAgain)) <= 1e-12 &&
          Math.abs(p.ci_high - Math.exp(reM + halfAgain)) <= 1e-12,
          `${c.cell_id}: rendered paired CI does not match its operands (${m})`);
        md.push(`Paired ratio (sefer / mimalloc), metric \`${p.metric}\`: **${p.geometric_mean_ratio.toFixed(4)}** ` +
          `— statistic: ${p.statistic}; ${p.interval}; 95% CI [${p.ci_low.toFixed(4)}, ${p.ci_high.toFixed(4)}]; ` +
          `sefer faster in ${p.sefer_faster_reps} of ${c.n} paired repetitions (denominator: ${c.n} reps).`);
      }
    } else {
      md.push(`NO paired time-ratio is reported for this cell: this archive is mode \`${red.mode}\` ` +
        `(per-call totals include tens of ns/call of timer overhead), and the headline paired ratio is ` +
        `computed from total-mode archives only.`);
    }
    md.push('');
    // Activation table — sefer_oracle rows ONLY. Medians are re-derived from
    // the retained operand arrays and asserted before rendering.
    const act = c.activation;
    const actMedian = (medians, operands) => {
      assert(Math.abs(medians - upperMedian(operands)) === 0,
        `${c.cell_id}: rendered activation median does not match its operands`);
      return fmt(medians);
    };
    md.push(`Activation observations — sefer_oracle rows only (${act.oracle_rows} of ${c.n} reps; ` +
      `clean sefer and mimalloc rows carry no oracle counters and are excluded here):`);
    md.push('');
    md.push('| activation observation (sefer_oracle rows) | median |');
    md.push('|---|---:|');
    md.push(`| foreign publish ratio \`foreign_publish_ratio_vs_frees\` | ${actMedian(act.median_publish_ratio, act.operand_publish_ratio)} |`);
    md.push(`| sidecar reclaim delta \`sidecar_reclaim_delta\` | ${actMedian(act.median_reclaim_delta, act.operand_reclaim_delta)} |`);
    md.push(`| discovery scans \`b4_u31_discovery_scans_owner_end\` | ${actMedian(act.median_discovery_scans, act.operand_discovery_scans)} |`);
    md.push(`| holders \`b4_u31_holders_base_owner_end\` | ${actMedian(act.median_holders, act.operand_holders)} |`);
    md.push('');
    if (!c.reclaim_observed) {
      md.push('Reclaim NOT OBSERVED in this cell (oracle absent or reclaim delta <= 0 in at least one sefer_oracle row); no direct-reclaim claim is made.');
      md.push('');
    }
  }
  // Perturbation section — title explicitly disambiguates this from an
  // allocator comparison. Ratios are asserted against their operands.
  if (red.cells.some((c) => c.perturbation !== null)) {
    md.push(`## Oracle-versus-clean perturbation (NOT an allocator comparison)`);
    md.push('');
    md.push('Both operands are the SAME allocator (Sefer): `sefer_oracle` is the bench-internals (PRF01 oracle) build and `sefer` is the clean build. These ratios measure ONLY the measurement overhead of the instrumentation — they must NEVER be read as an allocator comparison. Total mode only; per-repetition paired ratios and the upper-middle median of them.');
    md.push('');
    md.push('| cell | metric | per-repetition ratios sefer_oracle/sefer | upper-median ratio | statistic |');
    md.push('|---|---|---|---:|---|');
    for (const c of red.cells) {
      if (c.perturbation === null) continue;
      for (const e of c.perturbation.entries) {
        const recomputed = e.pairs.map((p) => {
          const r = p.oracle / p.clean;
          assert(Math.abs(r - p.ratio) <= 1e-15,
            `${c.cell_id}: rendered perturbation ratio ${r} does not match its operands ${p.oracle}/${p.clean}`);
          return r;
        });
        assert(recomputed.length === e.ratios.length &&
          recomputed.every((r, i) => Math.abs(r - e.ratios[i]) <= 1e-15),
          `${c.cell_id}: stored perturbation ratios diverge from operands (${e.metric})`);
        assert(Math.abs(e.median - upperMedian(recomputed)) === 0,
          `${c.cell_id}: rendered perturbation median does not match its operands (${e.metric})`);
        md.push(`| ${c.cell_id} | \`${e.metric}\` | ${recomputed.map((r) => r.toFixed(4)).join(', ')} | ` +
          `${e.median.toFixed(4)} | ${e.statistic} |`);
      }
    }
    md.push('');
  }
  // Minor-fault table — median per phase and arm (upper-middle convention).
  md.push('## Minor-fault medians per phase and arm (upper-middle convention; `null` when every raw row is null)');
  md.push('');
  md.push('| minor-fault phase | sefer | sefer_oracle | mimalloc |');
  md.push('|---|---:|---:|---:|');
  for (const c of red.cells) {
    for (const f of MINFLT_FIELDS) {
      md.push(`| \`${f}\` (${c.cell_id}) | ${fmtMetric(c.arms.sefer.minflt_median[f])} | ` +
        `${fmtMetric(c.arms.sefer_oracle.minflt_median[f])} | ` +
        `${fmtMetric(c.arms.mimalloc.minflt_median[f])} |`);
    }
  }
  md.push('');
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
export { reduceRows, render, validateRecord, SHAPES, EXPECTED_CELL_IDS, T95, tCrit95, MODES, ARMS, MINFLT_FIELDS, PERT_METRICS, PAIRED_METRICS };
