// P276 — Phase 3 ONLY: synthetic counterfactual test for
// scripts/rp2_owner_phase_report.mjs (Node built-ins only: node:test,
// node:assert/strict; no package dependencies).
//
// Synthetic raw data ONLY — nothing here is a measurement. The fixtures are
// hand-constructed JSONL-shaped records that satisfy the reducer's schema
// contract exactly (geometry 4 MiB * 9/10, blocks_per_segment 58982 @64B /
// 3686 @1024B, producers 3, unique increasing launch_order, checksums equal
// within records and across arms of a rep).
//
// Counterfactual tests (each must go RED if its check is removed from the
// reducer) are named as such in their titles:
//   COUNTERFACTUAL A — arm label swapped against rp2_mimalloc_cfg must throw
//     (two variants: flip arm label only with cfg fixed; flip cfg only with
//      arm label fixed).
//   COUNTERFACTUAL B — one Sefer record below the 95% publication oracle
//     must throw.
//   COUNTERFACTUAL C — sidecar oracle present but reclaim missing/zero must
//     throw.
//   COUNTERFACTUAL D — a misnamed cell_id (not exactly S<s>_B<bs>) or mixed
//     shapes relabelled under one cell_id must throw.
//   COUNTERFACTUAL E — an archive omitting an entire expected shape (whole
//     cell) must throw (incomplete archive).
//   COUNTERFACTUAL F — mutated foreign_publish_ratio_vs_frees that no longer
//     equals foreign_publish_ok_delta / blocks_total must throw.
//   COUNTERFACTUAL G — mutated owner_phase_mean_ns_per_alloc that no longer
//     equals Math.floor(owner_phase_total_ns / blocks_total) must throw.
//   COUNTERFACTUAL H — a mimalloc row with any Sefer-only field populated
//     (even zero) must throw (arm-label mixup).
//   COUNTERFACTUAL I — a Sefer row with foreign_publish_ok_delta null (and
//     ratio null) must throw.
//   COUNTERFACTUAL J — two u64 checksums differing ONLY above 2^53
//     ("9007199254740992" vs "9007199254740993"): a mimalloc record's input
//     AND output checksum are mutated to the second string (per-record
//     equality kept) while the paired Sefer row keeps the first; the reducer
//     must throw the cross-arm checksum pairing error. This proves exact
//     string comparison — a Number-based implementation could collapse the
//     pair (rounding) or mis-order it.
//   COUNTERFACTUAL K — seed strings differing between arms of a rep must
//     throw; and seed/checksum fields that arrive as JSON numbers (even
//     safe ones) must throw (decimal-string contract).
//   COUNTERFACTUAL Q — foreign_publish_ratio_vs_frees exactly at the 1.001
//     inclusive cap is ACCEPTED (the process-wide publication counter may
//     include thread-scope/runtime allocations and exceed workload frees);
//     a coherently-mutated ratio above 1.001 must throw.
// Cell identity: each archive is ONE timing mode and the reducer requires the
// record cell_id to be exactly `<mode>_S<s>_B<bs>` (e.g. `total_S4_B64` /
// `tail_S4_B64`); buildDataset derives it from the fixture mode.
// u64 seed/checksums are decimal STRINGS in fixtures (JSON numeric literals
// would round above 2^53 in JS).
// Plus counterfactuals for per-sample numeric/boolean validation (non-null
// mimalloc stub counters, negative counters, non-boolean oracle flag) and
// timing sanity (p99 > max, full_cycle < wave + owner phase).
// Plus positive tests: plain (non-oracle) mode marks reclaim NOT OBSERVED
// with sidecar_reclaim_delta null and never asserts reclaim, and an exact
// hand-computation test of the paired ratio and upper-middle convention
// computed independently in this file (never from the reducer's own math).
import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, readFileSync, mkdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { reduceRows, render } from '../scripts/rp2_owner_phase_report.mjs';

// Note: fixtures default to timing mode 'tail' (per-call max/p99 populated).
// COUNTERFACTUAL L — missing/bad `mode` field must throw.
// COUNTERFACTUAL M — a total-mode row with non-null owner_phase_max_ns/p99
//   must throw (no per-call timer ran in total mode).
// COUNTERFACTUAL N — a tail-mode row with null max/p99 must throw.
// COUNTERFACTUAL O — an archive mixing total and tail rows must throw.
// COUNTERFACTUAL P — reduceRows with an expectedMode contradicting the
//   archive's actual mode must throw (total archive vs expectedMode 'tail';
//   tail archive vs expectedMode 'total' headline).
// A total-mode happy path asserts max/p99 stay null through reduce+render.
// The paired headline ratio is computed ONLY for total-mode archives: tail
// archives reduce cleanly but carry paired === null and render no ratio.

const SCRIPT_PATH = join(dirname(fileURLToPath(import.meta.url)), '..', 'scripts', 'rp2_owner_phase_report.mjs');

// ── fixture helpers ──────────────────────────────────────────────────────────
const SEGMENT_BYTES = 4 * 1024 * 1024;
const BPS = { 64: Math.floor((SEGMENT_BYTES * 9) / 10 / 64), 1024: Math.floor((SEGMENT_BYTES * 9) / 10 / 1024) };
assert.equal(BPS[64], 58982);
assert.equal(BPS[1024], 3686);

// One synthetic raw record, exact schema.
function rec({ cell, s, bs, arm, rep, order, total, seed = '12345', checksum = '987654321',
  publishOk, oracle, reclaim, mode = 'tail' }) {
  const sefer = arm === 'sefer';
  const blocksTotal = s * BPS[bs];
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
    foreign_publish_ok_delta: sefer ? publishOk : null,
    foreign_publish_ratio_vs_frees: sefer ? publishOk / blocksTotal : null,
    foreign_or_unroutable_frees: sefer ? 0 : null,
    b4_u31_scan_segments_before_wave: sefer ? 1 : null,
    b4_u31_scan_segments_after_wave: sefer ? 2 : null,
    b4_u31_holders_base_owner_end: sefer ? 3 : null,
    b4_u31_no_pending_owner_end: sefer ? 4 : null,
    b4_u31_discovery_scans_owner_end: sefer ? 5 : null,
    sidecar_reclaim_delta: reclaim,
    sidecar_oracle_present: oracle,
    sefer_stats_present: sefer,
    rep,
    launch_order: order,
    cell_id: cell,
  };
}

// Sefer row that passes the 95% publication oracle (delta*100 >= blocks*95).
function seferRec(opts) {
  const blocksTotal = opts.s * BPS[opts.bs];
  return rec({ ...opts, arm: 'sefer', publishOk: Math.ceil((blocksTotal * 95) / 100) + 7,
    oracle: opts.oracle ?? true, reclaim: opts.reclaim ?? 42 + opts.rep });
}
// Mimalloc row: truthfully no oracle, null reclaim.
function miRec(opts) {
  return rec({ ...opts, arm: 'mimalloc', oracle: false, reclaim: null });
}

// Interleaved paired reps: per rep, both arms in alternating order
// (rep even → sefer first; rep odd → mimalloc first), globally unique
// increasing launch_order.
function buildDataset({ cells, repsPerCell = 8, totalFor, mode = 'tail' }) {
  const rows = [];
  let order = 0;
  for (let rep = 1; rep <= repsPerCell; rep++) {
    for (const c of cells) {
      const mk = (arm) => {
        const cell = `${mode}_${c.id}`; // record cell_id must be exactly `<mode>_S<s>_B<bs>`
        return arm === 'sefer'
          ? seferRec({ cell, s: c.s, bs: c.bs, rep, order: order++, total: totalFor(c, rep, arm), mode })
          : miRec({ cell, s: c.s, bs: c.bs, rep, order: order++, total: totalFor(c, rep, arm), mode });
      };
      if (rep % 2 === 1) { rows.push(mk('sefer'), mk('mimalloc')); }
      else { rows.push(mk('mimalloc'), mk('sefer')); }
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

// ── happy path ───────────────────────────────────────────────────────────────
test('reduces 4 cells x 8 interleaved paired reps (64 records) without error', () => {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
    mode: 'total', // paired ratios are defined for total-mode archives only
  });
  assert.equal(rows.length, 4 * 8 * 2);
  const red = reduceRows(rows);
  assert.equal(red.n_samples, 64);
  assert.equal(red.cells.length, 4);
  for (const c of red.cells) {
    assert.equal(c.n, 8);
    assert.equal(c.paired.metric, 'owner_phase_total_ns');
    assert.equal(c.reclaim_observed, true);
  }
  assert.equal(red.plain_mode, false);
});

test('render output carries ratio, statistic label, upper-middle convention, explicit denominators', () => {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
    mode: 'total', // paired ratio exists ONLY in total-mode archives
  });
  const { md, csv } = render(reduceRows(rows));
  assert.match(md, /geometric mean of per-repetition paired ratios exp\(mean\(ln\(sefer\/mimalloc\)\)\)/);
  assert.match(md, /sorted\[Math\.floor\(n\/2\)\]/); // upper-middle convention named
  assert.match(md, /Student-t/);
  assert.match(md, /of 8 paired repetitions/);
  assert.match(md, /denominator: 8 reps/);
  assert.match(md, /\| 8 of 8 \|/); // activation table denominators per arm
  assert.match(csv, /geomean_ratio_sefer_over_mimalloc,ratio_ci95_low,ratio_ci95_high/);
  assert.match(csv, /sefer_faster_reps_of_n/);
});

// ── independent hand-computation (never derived from the reducer) ────────────
test('hand-computed paired ratio, CI, and upper-middle match exactly (independent math)', () => {
  // Four cells: S4_B64 gets hand-chosen totals (scaled by 1e6 so the
  // floored mean-per-alloc stays positive; ratios are unchanged by
  // scaling); the other three cells use simple deterministic totals.
  const SCALE = 1e6;
  const seferTotals = [8000, 8800, 8200, 9600, 8400, 9000, 8600, 9200].map((v) => v * SCALE);
  const miTotals = [10000, 11000, 10000, 12000, 10000, 11000, 10000, 11000].map((v) => v * SCALE);
  const rows = buildDataset({
    cells: FOUR_CELLS,
    mode: 'total', // ratio math below is only defined for total-mode archives
    totalFor: (c, rep, arm) => {
      if (c.id !== 'S4_B64') {
        return arm === 'sefer' ? (3000 + rep) * SCALE : (4000 + rep) * SCALE;
      }
      return arm === 'sefer' ? seferTotals[rep - 1] : miTotals[rep - 1];
    },
  });
  const red = reduceRows(rows);
  const cell = red.cells.find((c) => c.cell_id === 'total_S4_B64');
  assert.ok(cell, 'S4_B64 cell must be present in the reduced output');
  const p = cell.paired;

  // Independent hand computation, written out longhand.
  const logs = seferTotals.map((s, i) => Math.log(s / miTotals[i]));
  const n = 8;
  const meanLog = logs.reduce((a, b) => a + b, 0) / n;
  const varSum = logs.reduce((acc, x) => acc + (x - meanLog) ** 2, 0);
  const sd = Math.sqrt(varSum / (n - 1));
  const t = 2.365; // Student-t df 7, two-sided 95% (matches T95 table)
  const half = (t * sd) / Math.sqrt(n);
  assert.ok(sd > 0, 'fixture must produce a non-degenerate CI');
  assert.equal(Math.abs(p.geometric_mean_ratio - Math.exp(meanLog)), 0);
  assert.equal(Math.abs(p.ci_low - Math.exp(meanLog - half)), 0);
  assert.equal(Math.abs(p.ci_high - Math.exp(meanLog + half)), 0);
  // sefer is faster in every rep here (all sefer totals < mimalloc totals).
  assert.equal(p.sefer_faster_reps, 8);

  // Upper-middle convention, hand-listed: n=8 → sorted[Math.floor(8/2)] = sorted[4].
  const upperMiddle = (xs) => [...xs].sort((a, b) => a - b)[4];
  assert.equal(cell.arms.sefer.upper_median.owner_phase_total_ns, upperMiddle(seferTotals));
  assert.equal(cell.arms.mimalloc.upper_median.owner_phase_total_ns, upperMiddle(miTotals));
  // …and rendered into the table with thousands separators.
  const { md } = render(red);
  assert.match(md, new RegExp(String(upperMiddle(seferTotals).toLocaleString('en-US'))));
});

// ── COUNTERFACTUAL A: arm label / rp2_mimalloc_cfg contradiction must throw ──
test('COUNTERFACTUAL A: arm label swapped to mimalloc with rp2_mimalloc_cfg left false must throw', () => {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
  });
  // Take one valid sefer record and flip ONLY its arm label to 'mimalloc'
  // (rp2_mimalloc_cfg stays false, everything else fixed). If the reducer's
  // arm-vs-cfg check is removed, this mutated dataset would reduce silently.
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    assert.equal(r.rp2_mimalloc_cfg, false);
    r.arm = 'mimalloc'; // label flipped ONLY
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /contradicts rp2_mimalloc_cfg/);
});

test('COUNTERFACTUAL A (second variant): rp2_mimalloc_cfg flipped to true with arm label left sefer must throw', () => {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
  });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    r.rp2_mimalloc_cfg = true; // cfg flipped ONLY, arm label fixed
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /contradicts rp2_mimalloc_cfg/);
});

// ── COUNTERFACTUAL B: one Sefer record below the 95% publication oracle ──────
test('COUNTERFACTUAL B: one sefer record with foreign_publish_ok_delta below 95% of blocks_total must throw', () => {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
  });
  // Mutate exactly one sefer record so published = 94% of blocks_total
  // (delta*100 < blocks_total*95); everything else untouched.
  const mutated = rows.map((line, i) => {
    if (i !== 2) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    r.foreign_publish_ok_delta = Math.floor((r.blocks_total * 94) / 100);
    // Keep the ratio field coherent with the mutated delta (ratio must
    // equal delta / blocks_total, or the ratio-arithmetic check would fire
    // before the activation oracle). The counterfactual exercised here is
    // the 95% activation check, not ratio arithmetic.
    r.foreign_publish_ratio_vs_frees = r.foreign_publish_ok_delta / r.blocks_total;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /activation failure/);
});

// ── COUNTERFACTUAL C: oracle present but reclaim missing/zero ────────────────
test('COUNTERFACTUAL C: sefer row with sidecar_oracle_present=true but reclaim delta 0 must throw', () => {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
  });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    assert.equal(r.sidecar_oracle_present, true);
    r.sidecar_reclaim_delta = 0; // oracle claims observation but saw nothing
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /sidecar_reclaim_delta is not > 0/);
});

test('COUNTERFACTUAL C (missing): sefer row with sidecar_oracle_present=true but reclaim delta null must throw', () => {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
  });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.sidecar_reclaim_delta = null;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /sidecar_reclaim_delta is not > 0/);
});

// ── plain mode: reclaim must be marked NOT OBSERVED, never asserted ──────────
test('plain (non-oracle) sefer rows are accepted; reclaim is NOT OBSERVED and no claim is made', () => {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
    // seferRec default is oracle=true; the map below flips every sefer row
    // (identified by arm, not index — order alternates) to plain builds.
  }).map((line) => {
    const r = JSON.parse(line);
    if (r.arm !== 'sefer') return line;
    r.sidecar_oracle_present = false;
    r.sidecar_reclaim_delta = null;
    return JSON.stringify(r);
  });
  const red = reduceRows(rows); // must NOT throw on plain rows
  assert.equal(red.plain_mode, true);
  for (const c of red.cells) {
    assert.equal(c.reclaim_observed, false);
    assert.equal(c.arms.sefer.reclaim_observed_count, 0);
    assert.equal(c.arms.sefer.plain_rows, c.n);
  }
  const { md, csv } = render(red);
  assert.match(md, /Reclaim is \*\*NOT OBSERVED\*\*/);
  assert.match(md, /Reclaim NOT OBSERVED in this cell/);
  // No false reclaim assertion anywhere: reclaim observed is 0 of n in every row.
  assert.match(md, /sidecar reclaim observed \(oracle present AND reclaim delta > 0\) \| 0 of 8 \| 0 of 8 \|/);
  assert.doesNotMatch(md, /reclaim.*\b8 of 8\b/i);
  assert.match(csv, /reclaim_observed_sefer_of_n/);
  for (const line of csv.split('\n').slice(1)) {
    if (line.length === 0) continue;
    assert.match(line, /,0\/8$/, `csv row must report reclaim 0/8, got: ${line}`);
  }
});

test('incomplete pair (sefer without mimalloc for one rep) must throw', () => {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
  });
  const mutated = rows.slice(0, -1); // drop the very last mimalloc record
  assert.throws(() => reduceRows(mutated), /incomplete pair/);
});

test('checksum differing across arms of the same rep must throw', () => {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
  });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'mimalloc');
    r.input_checksum = '987654322'; // different decimal STRING
    r.output_checksum = r.input_checksum; // keep the per-record in/out equality intact
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /input checksum differs between arms/);
});

// ── COUNTERFACTUAL J: checksums differing only ABOVE 2^53 ───────────────────
test('COUNTERFACTUAL J: checksums 9007199254740992 vs 9007199254740993 (differ only above 2^53) across arms must throw', () => {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
  });
  // The paired sefer row keeps "9007199254740992"; the mimalloc row's input
  // AND output are mutated to "9007199254740993". Per-record equality stays
  // intact; only the CROSS-ARM pairing breaks. A Number-based reducer could
  // not reliably see this difference (both round near 2^53 territory), so
  // this must be caught by exact string comparison.
  const mutated = rows.map((line, i) => {
    const r = JSON.parse(line);
    if (i === 0) {
      assert.equal(r.arm, 'sefer');
      r.input_checksum = '9007199254740992';
      r.output_checksum = '9007199254740992';
      return JSON.stringify(r);
    }
    if (i === 1) {
      assert.equal(r.arm, 'mimalloc');
      r.input_checksum = '9007199254740993';
      r.output_checksum = '9007199254740993'; // per-record equality kept
      return JSON.stringify(r);
    }
    return line;
  });
  assert.throws(() => reduceRows(mutated), /input checksum differs between arms/);
});

// ── COUNTERFACTUAL K: seed identity ────────────────────────────────────────
test('COUNTERFACTUAL K (seed across arms): seed string differing between arms of a rep must throw', () => {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
  });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'mimalloc');
    r.seed = '12346'; // different decimal STRING
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /seed differs between arms/);
});

test('COUNTERFACTUAL K (numeric literal): seed or checksum arriving as a JSON number must throw (decimal-string contract)', () => {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
  });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.seed = 12345; // number — even a "safe" one violates the string contract
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /seed must be a canonical decimal string/);
});

// ── COUNTERFACTUAL D: cell_id misnamed / mixed shapes must throw ────────────
test('COUNTERFACTUAL D (misnamed): one record with a cell_id not derived from its mode+shape must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.cell_id = 'C4x64'; // legacy-style label, not exactly S<s>_B<bs>
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /must be exactly/);
});

test('COUNTERFACTUAL D (mixed): records of two shapes relabelled under one cell_id must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  // Relabel every S16_B1024 record to cell S16_B64: the (S,block_size) shape
  // no longer matches the cell_id label, and two shapes would share a cell.
  const mutated = rows.map((line) => {
    const r = JSON.parse(line);
    if (r.cell_id === 'tail_S16_B1024') r.cell_id = 'tail_S16_B64';
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /must be exactly/);
});

// ── COUNTERFACTUAL E: incomplete archive (whole shape omitted) must throw ────
test('COUNTERFACTUAL E: archive omitting the entire S64_B64 shape must throw', () => {
  const threeCells = FOUR_CELLS.filter((c) => c.id !== 'S64_B64');
  assert.equal(threeCells.length, 3);
  const rows = buildDataset({ cells: threeCells,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  assert.throws(() => reduceRows(rows), /incomplete archive: expected cell tail_S64_B64 is missing/);
});

// ── field-arithmetic mutations must throw ────────────────────────────────────
test('COUNTERFACTUAL F: mutated foreign_publish_ratio_vs_frees (not delta/blocks_total) must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    r.foreign_publish_ratio_vs_frees = r.foreign_publish_ratio_vs_frees + 0.001;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /foreign_publish_ratio_vs_frees/);
});

// ── COUNTERFACTUAL Q: process-wide publication ratio cap (inclusive 1.001) ───
test('COUNTERFACTUAL Q (accepted): foreign_publish_ratio_vs_frees at 1.001 is accepted (process-wide counter may exceed workload frees)', () => {
  const rows = buildDataset({ cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    // Floor keeps the ratio just inside the inclusive 1.001 cap while the
    // ratio stays EXACTLY delta / blocks_total (arithmetic check retained).
    r.foreign_publish_ok_delta = Math.floor(r.blocks_total * 1.001);
    r.foreign_publish_ratio_vs_frees = r.foreign_publish_ok_delta / r.blocks_total;
    assert.ok(r.foreign_publish_ratio_vs_frees <= 1.001);
    return JSON.stringify(r);
  });
  const red = reduceRows(mutated); // must NOT throw at the cap
  assert.equal(red.cells.length, 4);
});

test('COUNTERFACTUAL Q (rejected): foreign_publish_ratio_vs_frees above 1.001 must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    r.foreign_publish_ok_delta = Math.floor(r.blocks_total * 1.002);
    r.foreign_publish_ratio_vs_frees = r.foreign_publish_ok_delta / r.blocks_total;
    assert.ok(r.foreign_publish_ratio_vs_frees > 1.001);
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /foreign_publish_ratio_vs_frees .* > 1\.001/);
});

test('COUNTERFACTUAL G: mutated owner_phase_mean_ns_per_alloc (off by one from floored mean) must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.owner_phase_mean_ns_per_alloc = r.owner_phase_mean_ns_per_alloc + 1;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /owner_phase_mean_ns_per_alloc/);
});

// ── per-sample numeric/boolean validation counterfactuals ────────────────────
test('mimalloc Sefer-only fields must be null; any populated (non-null) stub field must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'mimalloc');
    r.b4_u31_scan_segments_before_wave = 3; // leaked non-null counter in a stub row
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /mimalloc arm-label mixup — Sefer-only field b4_u31_scan_segments_before_wave must be null, got 3/);
});

// ── COUNTERFACTUAL H: mimalloc row with Sefer-only fields populated ─────────
test('COUNTERFACTUAL H: mimalloc row with Sefer-only fields populated (zero values) must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'mimalloc');
    // Zero-value stubs masquerading as measured observations must be
    // rejected, not silently accepted as "zero = no activation": null is
    // the ONLY truthful representation for a structurally absent observer.
    r.foreign_publish_ok_delta = 0;
    r.foreign_publish_ratio_vs_frees = 0;
    r.foreign_or_unroutable_frees = 0;
    for (const f of ['b4_u31_scan_segments_before_wave', 'b4_u31_scan_segments_after_wave',
      'b4_u31_holders_base_owner_end', 'b4_u31_no_pending_owner_end',
      'b4_u31_discovery_scans_owner_end']) {
      r[f] = 0;
    }
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /mimalloc arm-label mixup/);
});

// ── COUNTERFACTUAL I: Sefer row with null activation observations ───────────
test('COUNTERFACTUAL I: sefer row with foreign_publish_ok_delta null (and ratio null) must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    r.foreign_publish_ok_delta = null; // activation oracle never ran
    r.foreign_publish_ratio_vs_frees = null;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /sefer foreign_publish_ok_delta must be a finite safe non-negative integer, got null/);
});

test('non-safe / negative / non-integer activation counter must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.foreign_or_unroutable_frees = -1; // negative counter (sefer row)
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /sefer foreign_or_unroutable_frees must be a finite safe non-negative integer/);
});

test('non-boolean sidecar_oracle_present must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.sidecar_oracle_present = 'yes';
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /sidecar_oracle_present must be a boolean/);
});

// ── timing sanity validation counterfactuals ────────────────────────────────
test('owner_phase_p99_ns greater than owner_phase_max_ns must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.owner_phase_p99_ns, 400);
    r.owner_phase_p99_ns = 501; // > max (500)
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /timing order violated/);
});

test('full_cycle_ns smaller than wave_ns + owner_phase_total_ns must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6) });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.full_cycle_ns = r.wave_ns + r.owner_phase_total_ns - 1;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /full_cycle_ns .* < wave_ns \+ owner_phase_total_ns/);
});

// ── timing mode (total | tail) validation ───────────────────────────────────
const TOT = (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6);

test('total-mode archive reduces cleanly; max/p99 stay null and render as total-mode nulls', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT, mode: 'total' });
  const red = reduceRows(rows); // must NOT throw
  assert.equal(red.mode, 'total');
  for (const c of red.cells) {
    for (const arm of ['sefer', 'mimalloc']) {
      assert.equal(c.arms[arm].upper_median.owner_phase_max_ns, null);
      assert.equal(c.arms[arm].upper_median.owner_phase_p99_ns, null);
      assert.equal(typeof c.arms[arm].upper_median.owner_phase_total_ns, 'number');
    }
  }
  const { md, csv } = render(red);
  assert.match(md, /Timing mode: total/);
  assert.match(md, /null \(total mode: no per-call samples\)/);
  assert.match(md, /tens of ns per call/); // tail-mode overhead caveat stated
  // csv per-metric cells stay 'null' in total mode (robust to quoted fields)
  const maxRow = csv
    .split('\n')
    .find((l) => l.startsWith('total_S4_B64,') && l.includes(',owner_phase_max_ns,'));
  assert.ok(maxRow, 'total_S4_B64 owner_phase_max_ns row must exist in csv');
  assert.match(maxRow, /^total_S4_B64,.*,owner_phase_max_ns,null,null,/);
});

test('COUNTERFACTUAL L: missing mode field must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    delete r.mode;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /missing field mode/);
});

test('COUNTERFACTUAL L (bad value): mode "headline" must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.mode = 'headline';
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /mode must be "total" or "tail"/);
});

test('COUNTERFACTUAL M: total-mode row with non-null owner_phase_max_ns must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT, mode: 'total' });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.mode, 'total');
    r.owner_phase_max_ns = 500; // fabricated: no per-call timer ran
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /total mode owner_phase_max_ns must be JSON null/);
});

test('COUNTERFACTUAL N: tail-mode row with null owner_phase_p99_ns must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.mode, 'tail');
    r.owner_phase_p99_ns = null;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /tail mode owner_phase_p99_ns must be a positive safe integer/);
});

test('COUNTERFACTUAL O: archive mixing total and tail rows must throw', () => {
  const totalRows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT, mode: 'total' });
  // Replace one rep's records with tail-mode rows (same cells/arms/orders).
  const tailRows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT });
  const mixed = totalRows.map((line, i) => (i < 4 ? tailRows[i] : line));
  assert.throws(() => reduceRows(mixed), /mixed timing modes/);
});

// ── COUNTERFACTUAL P + expectedMode API ─────────────────────────────────────
test('reduceRows accepts a total archive when the caller declares expectedMode "total"', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT, mode: 'total' });
  const red = reduceRows(rows, { expectedMode: 'total' }); // must NOT throw
  assert.equal(red.mode, 'total');
  for (const c of red.cells) {
    assert.notEqual(c.paired, null);
    assert.equal(typeof c.paired.geometric_mean_ratio, 'number');
  }
});

test('COUNTERFACTUAL P: expectedMode "tail" rejects a total-mode archive', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT, mode: 'total' });
  assert.throws(() => reduceRows(rows, { expectedMode: 'tail' }),
    /archive timing mode is "total" but the caller expected "tail"/);
});

test('COUNTERFACTUAL P (headline): expectedMode "total" rejects a tail-mode archive', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT }); // default tail
  assert.throws(() => reduceRows(rows, { expectedMode: 'total' }),
    /archive timing mode is "tail" but the caller expected "total"/);
});

test('an invalid expectedMode value must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT });
  assert.throws(() => reduceRows(rows, { expectedMode: 'headline' }),
    /expectedMode must be "total" or "tail"/);
});

test('tail archive: arm upper medians for total/mean/max/p99 but paired ratio is null and not rendered', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT }); // default tail
  const red = reduceRows(rows);
  assert.equal(red.mode, 'tail');
  for (const c of red.cells) {
    assert.equal(c.paired, null); // NO paired time-ratio claim from tail
    for (const arm of ['sefer', 'mimalloc']) {
      const um = c.arms[arm].upper_median;
      for (const m of ['owner_phase_total_ns', 'owner_phase_mean_ns_per_alloc',
        'owner_phase_max_ns', 'owner_phase_p99_ns']) {
        assert.equal(typeof um[m], 'number', `${c.cell_id}/${arm}/${m} must be a number in tail mode`);
      }
    }
  }
  const { md, csv } = render(red);
  assert.match(md, /NO paired time-ratio is reported/);
  assert.match(md, /computed from total-mode archives only/);
  assert.doesNotMatch(md, /geometric mean of per-repetition paired ratios/);
  // ratio columns exist in the header but stay empty for every tail-mode row
  // ratio columns exist in the header but stay empty for every tail-mode row;
  // parse with quote awareness (thousands separators are quoted commas)
  const parseCsvLine = (line) => {
    const out = [];
    let cur = '';
    let inQ = false;
    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (inQ) {
        if (ch === '"') {
          if (line[i + 1] === '"') { cur += '"'; i++; }
          else inQ = false;
        } else cur += ch;
      } else if (ch === '"') inQ = true;
      else if (ch === ',') { out.push(cur); cur = ''; }
      else cur += ch;
    }
    out.push(cur);
    return out;
  };
  const dataLines = csv.split('\n').slice(1).filter((l) => l.length > 0);
  for (const line of dataLines) {
    const cols = parseCsvLine(line);
    assert.equal(cols[6], '', `tail-mode ratio column must be empty, got: ${line}`);
  }
});

// ── CLI --check behavior (end-to-end via spawnSync, synthetic fixtures) ──────
function makeTempDir() {
  return mkdtempSync(join(tmpdir(), 'rp2-report-test-'));
}

function writeSyntheticArchive(dir) {
  const rows = buildDataset({
    cells: FOUR_CELLS,
    totalFor: (c, rep, arm) => (arm === 'sefer' ? (1000 + rep) * 1e6 : (2000 + rep) * 1e6),
  });
  const rawPath = join(dir, 'raw.jsonl');
  writeFileSync(rawPath, rows.join('\n') + '\n');
  return { rawPath, rows };
}

test('--check CLI: exits 0 on fresh outputs, writes nothing, detects mutation, and requires --input/--out', () => {
  const dir = makeTempDir();
  try {
    const { rawPath, rows } = writeSyntheticArchive(dir);
    const outDir = join(dir, 'out');
    mkdirSync(outDir, { recursive: true });
    const csvPath = join(outDir, 'summary.csv');
    const mdPath = join(outDir, 'tables.md');

    // Generate the expected outputs from the exported pure functions.
    const { csv, md } = render(reduceRows(rows));
    writeFileSync(csvPath, csv);
    writeFileSync(mdPath, md);

    // --check on fresh outputs: exit 0, files byte-identical.
    const okRun = spawnSync(process.execPath,
      [SCRIPT_PATH, '--input', rawPath, '--out', outDir, '--mode', 'tail', '--check'],
      { encoding: 'utf8' });
    assert.equal(okRun.status, 0, `expected exit 0, stderr: ${okRun.stderr}`);
    assert.equal(readFileSync(csvPath, 'utf8'), csv);
    assert.equal(readFileSync(mdPath, 'utf8'), md);
    assert.match(okRun.stdout, /--check OK/);

    // Mutate tables.md: --check must exit nonzero and NOT rewrite the file.
    const mutatedMd = md + '\n<!-- tampered -->\n';
    writeFileSync(mdPath, mutatedMd);
    const badRun = spawnSync(process.execPath,
      [SCRIPT_PATH, '--input', rawPath, '--out', outDir, '--mode', 'tail', '--check'],
      { encoding: 'utf8' });
    assert.notEqual(badRun.status, 0);
    assert.match(String(badRun.stderr), /outputs stale or missing/);
    assert.equal(readFileSync(mdPath, 'utf8'), mutatedMd); // untouched

    // Argument parsing: --check without --mode must exit nonzero with usage.
    const noMode = spawnSync(process.execPath,
      [SCRIPT_PATH, '--input', rawPath, '--out', outDir, '--check'], { encoding: 'utf8' });
    assert.notEqual(noMode.status, 0);
    assert.match(String(noMode.stderr), /--mode is required/);

    // Argument parsing: a bad --mode value must exit nonzero with usage.
    const badMode = spawnSync(process.execPath,
      [SCRIPT_PATH, '--input', rawPath, '--out', outDir, '--mode', 'headline'], { encoding: 'utf8' });
    assert.notEqual(badMode.status, 0);
    assert.match(String(badMode.stderr), /--mode must be "total" or "tail"/);

    // Argument parsing: --check without --input must exit nonzero with usage.
    const noInput = spawnSync(process.execPath,
      [SCRIPT_PATH, '--out', outDir, '--mode', 'tail', '--check'], { encoding: 'utf8' });
    assert.notEqual(noInput.status, 0);
    assert.match(String(noInput.stderr), /usage: --input/);

    // Argument parsing: --check without --out must exit nonzero too.
    const noOut = spawnSync(process.execPath,
      [SCRIPT_PATH, '--input', rawPath, '--mode', 'tail', '--check'], { encoding: 'utf8' });
    assert.notEqual(noOut.status, 0);
    assert.match(String(noOut.stderr), /usage: --input/);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
