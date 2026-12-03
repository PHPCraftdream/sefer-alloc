// P276 — Phase 3 ONLY: synthetic counterfactual test for
// scripts/rp2_owner_phase_report.mjs (Node built-ins only: node:test,
// node:assert/strict; no package dependencies, no Cargo).
//
// Synthetic raw data ONLY — nothing here is a measurement. The fixtures are
// hand-constructed JSONL-shaped records that satisfy the reducer's schema
// contract exactly (geometry 4 MiB * 9/10, blocks_per_segment 58982 @64B /
// 3686 @1024B, producers 3, unique increasing launch_order, checksums equal
// within records and across ALL arms of a rep).
//
// THREE arms per (cell, rep), rotating launch order per repetition:
//   sefer        — CLEAN build (no bench-internals): every Sefer-only field
//                  null, sidecar_oracle_present false, sefer_stats_present
//                  false, sidecar_reclaim_delta null.
//   sefer_oracle — bench-internals build: counters populated, >= 95%
//                  publication, ratio <= 1.001, oracle present, reclaim > 0.
//   mimalloc     — Sefer-only fields null, no oracle, null reclaim.
//
// Counterfactual tests (each must go RED if its check is removed from the
// reducer) are named as such in their titles:
//   COUNTERFACTUAL A — arm label swapped against rp2_mimalloc_cfg must throw.
//   COUNTERFACTUAL B — one sefer_oracle record below the 95% publication
//     oracle must throw.
//   COUNTERFACTUAL C — sefer_oracle row with sidecar_oracle_present=true but
//     reclaim missing/zero must throw.
//   COUNTERFACTUAL D — a misnamed cell_id or mixed shapes relabelled under
//     one cell_id must throw.
//   COUNTERFACTUAL E — an archive omitting an entire expected shape (whole
//     cell) must throw (incomplete archive).
//   COUNTERFACTUAL F — mutated foreign_publish_ratio_vs_frees must throw.
//   COUNTERFACTUAL G — mutated owner_phase_mean_ns_per_alloc must throw.
//   COUNTERFACTUAL H — a mimalloc row with any Sefer-only field populated
//     (even zero) must throw (arm-label mixup).
//   COUNTERFACTUAL I — a sefer_oracle row with null counters must throw.
//   COUNTERFACTUAL J — checksums differing ONLY above 2^53 across arms of a
//     rep must throw (exact string comparison).
//   COUNTERFACTUAL K — seed strings differing between arms must throw;
//     seed/checksum as JSON numbers must throw (decimal-string contract).
//   COUNTERFACTUAL Q — ratio exactly at the inclusive 1.001 cap accepted;
//     above the cap must throw.
//   COUNTERFACTUAL R — CLEAN sefer row with a non-null Sefer-only field must
//     throw; clean sefer with sidecar_oracle_present true must throw.
//   COUNTERFACTUAL S — sefer_oracle row with a null counter must throw
//     (distinct from I's positive-required check).
//   COUNTERFACTUAL T — arm labels swapped BETWEEN clean sefer and
//     sefer_oracle (fields left untouched) must throw via the field rules.
//   COUNTERFACTUAL U — sefer_stats_present must be true exactly for
//     sefer_oracle (clean sefer or mimalloc with true must throw).
//   COUNTERFACTUAL V — minflt_fill/wave/owner: negative, fractional, and
//     string values must throw; valid values render as per-arm medians.
//   COUNTERFACTUAL W — one arm missing from ONE (cell, rep) must throw
//     (incomplete arm set); each of the three arms exercised.
//   Plus timing-mode counterfactuals L/M/N/O/P as before, and the
//   perturbation table titled "Oracle-versus-clean perturbation (NOT an
//   allocator comparison)" whose rendered ratios are asserted against their
//   fixture operands independently.
import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, readFileSync, mkdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { reduceRows, render, MINFLT_FIELDS } from '../scripts/rp2_owner_phase_report.mjs';
import { ALL_ARMS, buildDataset, FOUR_CELLS, DEF_TOTALS } from '../scripts/rp2_owner_phase_report_fixture.mjs';

const SCRIPT_PATH = join(dirname(fileURLToPath(import.meta.url)), '..', 'scripts', 'rp2_owner_phase_report.mjs');


// ── happy path ───────────────────────────────────────────────────────────────
test('reduces 4 cells x 8 reps x 3 rotating arms (96 records) without error', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS, mode: 'total' });
  assert.equal(rows.length, 4 * 8 * 3);
  const red = reduceRows(rows);
  assert.equal(red.n_samples, 96);
  assert.equal(red.clean_sefer_rows, 32);
  assert.equal(red.oracle_rows, 32);
  assert.equal(red.cells.length, 4);
  for (const c of red.cells) {
    assert.equal(c.n, 8);
    assert.equal(c.paired.metric, 'owner_phase_total_ns');
    assert.equal(c.reclaim_observed, true);
    assert.equal(c.activation.oracle_rows, 8);
    for (const arm of ALL_ARMS) assert.equal(c.arms[arm].n, 8);
  }
});

test('render output carries ratio, statistic label, upper-middle convention, explicit denominators', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS, mode: 'total' });
  const { md, csv } = render(reduceRows(rows));
  assert.match(md, /geometric mean of per-repetition paired ratios exp\(mean\(ln\(sefer\/mimalloc\)\)\)/);
  assert.match(md, /sorted\[Math\.floor\(n\/2\)\]/); // upper-middle convention named
  assert.match(md, /Student-t/);
  assert.match(md, /of 8 paired repetitions/);
  assert.match(md, /denominator: 8 reps/);
  // Perturbation table title must disambiguate a non-allocator comparison.
  assert.match(md, /Oracle-versus-clean perturbation \(NOT an allocator comparison\)/);
  assert.match(md, /must NEVER be read as an allocator comparison/);
  assert.match(csv, /geomean_ratio_sefer_over_mimalloc,ratio_ci95_low,ratio_ci95_high/);
  assert.match(csv, /sefer_faster_reps_of_n/);
  assert.match(csv, /perturb_median_ratio_wave_sefer_oracle_over_sefer/);
  // PRIMARY tables compare clean sefer with mimalloc ONLY: no oracle timing
  // median column anywhere in the primary CSV or Markdown timing table.
  assert.doesNotMatch(csv, /sefer_oracle_upper_median_ns/);
  assert.doesNotMatch(md, /sefer_oracle upper-median \(ns\)/);
  assert.match(md, /\| metric \| sefer upper-median \(ns\) \| mimalloc upper-median \(ns\) \|/);
});

// Paired statistic: retained operands/ratios, asserted from operands.
test('paired ratios are retained and exactly sefer/mimalloc from per-rep operands (total mode)', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS, mode: 'total' });
  const red = reduceRows(rows);
  const fixture = rows.map((l) => JSON.parse(l));
  for (const c of red.cells) {
    const p = c.paired;
    assert.ok(p !== null && Array.isArray(p.pairs) && p.pairs.length === c.n,
      'paired must retain per-rep operands');
    for (let i = 0; i < p.pairs.length; i++) {
      const q = p.pairs[i];
      const rep = i + 1;
      const s = fixture.find((r) => r.cell_id === c.cell_id && r.rep === rep && r.arm === 'sefer').owner_phase_total_ns;
      const m = fixture.find((r) => r.cell_id === c.cell_id && r.rep === rep && r.arm === 'mimalloc').owner_phase_total_ns;
      assert.equal(q.sefer, s);
      assert.equal(q.mimalloc, m);
      assert.ok(Math.abs(q.ratio - q.sefer / q.mimalloc) <= 1e-15,
        'retained ratio must be exactly sefer/mimalloc from operands');
      assert.ok(Math.abs(p.ratios[i] - q.ratio) <= 1e-15);
    }
    const reM = Math.exp(mean(p.pairs.map((q) => Math.log(q.sefer / q.mimalloc))));
    assert.ok(Math.abs(p.geometric_mean_ratio - reM) <= 1e-12,
      'geomean must derive from the retained ratios');
  }
});
const mean = (xs) => xs.reduce((a, b) => a + b, 0) / xs.length;

// ── independent hand-computation (never derived from the reducer) ────────────
test('hand-computed paired ratio, CI, and upper-middle match exactly (independent math)', () => {
  const SCALE = 1e6;
  const seferTotals = [8000, 8800, 8200, 9600, 8400, 9000, 8600, 9200].map((v) => v * SCALE);
  const miTotals = [10000, 11000, 10000, 12000, 10000, 11000, 10000, 11000].map((v) => v * SCALE);
  const rows = buildDataset({
    cells: FOUR_CELLS,
    mode: 'total',
    totalFor: (c, rep, arm) => {
      if (c.id !== 'S4_B64') {
        return arm === 'sefer' ? (3000 + rep) * SCALE
          : arm === 'sefer_oracle' ? (3050 + rep) * SCALE : (4000 + rep) * SCALE;
      }
      if (arm === 'sefer') return seferTotals[rep - 1];
      if (arm === 'mimalloc') return miTotals[rep - 1];
      return seferTotals[rep - 1] * 1.01; // oracle build ~1% slower than clean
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
  assert.equal(p.sefer_faster_reps, 8);

  // Upper-middle convention, hand-listed: n=8 → sorted[Math.floor(8/2)] = sorted[4].
  const upperMiddle = (xs) => [...xs].sort((a, b) => a - b)[4];
  assert.equal(cell.arms.sefer.upper_median.owner_phase_total_ns, upperMiddle(seferTotals));
  assert.equal(cell.arms.mimalloc.upper_median.owner_phase_total_ns, upperMiddle(miTotals));
  const { md } = render(red);
  assert.match(md, new RegExp(String(upperMiddle(seferTotals).toLocaleString('en-US'))));
});

// ── perturbation table: ratios asserted from fixture operands ────────────────
test('perturbation table: per-rep and median sefer_oracle/sefer ratios match fixture operands (total mode)', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS, mode: 'total' });
  const red = reduceRows(rows);
  const { md } = render(red);
  const upperMiddle = (xs) => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)];
  for (const c of red.cells) {
    assert.ok(c.perturbation !== null, 'total mode must carry perturbation data');
    // Independently parse the fixture rows of this cell and recompute ratios.
    const cellRows = rows.map((l) => JSON.parse(l)).filter((r) => r.cell_id === c.cell_id);
    for (const metric of ['wave_ns', 'owner_phase_total_ns']) {
      const entry = c.perturbation.entries.find((e) => e.metric === metric);
      const ratios = [];
      for (let rep = 1; rep <= 8; rep++) {
        const o = cellRows.find((r) => r.rep === rep && r.arm === 'sefer_oracle')[metric];
        const s = cellRows.find((r) => r.rep === rep && r.arm === 'sefer')[metric];
        ratios.push(o / s);
      }
      assert.equal(entry.ratios.length, 8);
      for (let i = 0; i < 8; i++) {
        assert.ok(Math.abs(entry.ratios[i] - ratios[i]) < 1e-12,
          `perturbation ratio must be exactly oracle/clean from operands (${metric} rep ${i + 1})`);
      }
      assert.ok(Math.abs(entry.median - upperMiddle(ratios)) < 1e-12,
        `perturbation median must be the upper-middle of operand ratios (${metric})`);
    }
  }
  // Rendered table must carry the statistic name computed by the reducer.
  assert.match(md, /per-repetition paired ratio sefer_oracle\.wave_ns \/ sefer\.wave_ns/);
  assert.match(md, /per-repetition paired ratio sefer_oracle\.owner_phase_total_ns \/ sefer\.owner_phase_total_ns/);
});

test('perturbation table absent for tail-mode archives (total mode only)', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS }); // tail
  const red = reduceRows(rows);
  for (const c of red.cells) assert.equal(c.perturbation, null);
  const { md } = render(red);
  assert.doesNotMatch(md, /Oracle-versus-clean perturbation/);
});

// ── activation table: computed ONLY from sefer_oracle rows ───────────────────
test('activation table medians come only from sefer_oracle rows and match hand-computed medians', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS, mode: 'total' });
  const red = reduceRows(rows);
  const { md } = render(red);
  // reclaim deltas are 42+rep for rep 1..8 → sorted [43..50], upper-middle sorted[4] = 47.
  const cell = red.cells.find((c) => c.cell_id === 'total_S4_B64');
  assert.equal(cell.activation.median_reclaim_delta, 47);
  assert.equal(cell.activation.median_discovery_scans, 5);
  assert.equal(cell.activation.median_holders, 3);
  assert.match(md, /sefer_oracle rows only \(8 of 8 reps/);
  assert.match(md, /clean sefer and mimalloc rows carry no oracle counters and are excluded here/);
  assert.match(md, /sidecar_reclaim_delta.*\| 47\.00 \|/);
  assert.match(md, /b4_u31_discovery_scans_owner_end.*\| 5\.00 \|/);
  assert.match(md, /b4_u31_holders_base_owner_end.*\| 3\.00 \|/);
});

// ── minor-fault fields: validation and rendering ────────────────────────────
test('minflt valid values render as per-arm, per-phase medians (upper-middle)', () => {
  // minflt_fill = 100+rep for every arm → values [101..108], n=8 → sorted[4] = 105.
  const rows = buildDataset({
    cells: FOUR_CELLS, totalFor: DEF_TOTALS, mode: 'total',
    minfltFor: (c, rep, arm) => ({ fill: 100 + rep, wave: 200, owner: null }),
  });
  const red = reduceRows(rows);
  const { md, csv } = render(red);
  for (const c of red.cells) {
    for (const arm of ALL_ARMS) {
      assert.equal(c.arms[arm].minflt_median.minflt_fill, 105);
      assert.equal(c.arms[arm].minflt_median.minflt_wave, 200);
      assert.equal(c.arms[arm].minflt_median.minflt_owner, null); // null kept, never fabricated
    }
  }
  assert.match(md, /Minor-fault medians per phase and arm/);
  assert.match(md, /`minflt_fill` \(total_S4_B64\) \| 105\.00 \| 105\.00 \| 105\.00 \|/);
  assert.match(md, /`minflt_owner` \(total_S4_B64\) \| null \| null \| null \|/);
  assert.match(csv, /sefer_minflt_fill_median/);
});

test('COUNTERFACTUAL V: minflt negative value must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.minflt_wave = -5;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /minflt_wave must be JSON null or a non-negative safe integer/);
});

test('COUNTERFACTUAL V: minflt fractional value must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.minflt_owner = 12.5;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /minflt_owner must be JSON null or a non-negative safe integer/);
});

test('COUNTERFACTUAL V: minflt string value must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.minflt_fill = '12';
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /minflt_fill must be JSON null or a non-negative safe integer/);
});

test('COUNTERFACTUAL V: missing minflt field must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    delete r.minflt_fill;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /missing field minflt_fill/);
});

// ── COUNTERFACTUAL R: clean sefer must not carry bench-internals ─────────────
test('COUNTERFACTUAL R: clean sefer row with a non-null Sefer-only field must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    r.b4_u31_discovery_scans_owner_end = 5; // bench-internals leaked into clean build
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated),
    /clean sefer arm-label mixup — Sefer-only field b4_u31_discovery_scans_owner_end must be null on a clean build/);
});

test('COUNTERFACTUAL R (oracle flag): clean sefer row with sidecar_oracle_present=true must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    r.sidecar_oracle_present = true;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /clean sefer row must not carry the sidecar oracle/);
});

test('COUNTERFACTUAL R (reclaim): clean sefer row with a reclaim delta must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    r.sidecar_reclaim_delta = 42;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated),
    /clean sefer build must report sidecar_reclaim_delta null/);
});

// ── COUNTERFACTUAL T: clean/oracle labels swapped, fields untouched ──────────
test('COUNTERFACTUAL T: clean sefer row relabelled sefer_oracle (fields left null) must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    r.arm = 'sefer_oracle'; // label flipped ONLY — counters still null
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated),
    /sefer_stats_present must be true exactly for the sefer_oracle arm/);
});

test('COUNTERFACTUAL T (reverse): sefer_oracle row relabelled sefer (fields left populated) must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  // rep 1 rotation puts sefer_oracle at record index 1.
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer_oracle');
    r.arm = 'sefer'; // label flipped ONLY — counters still populated
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated),
    /clean sefer row must not carry the sidecar oracle/);
});

// ── COUNTERFACTUAL U: sefer_stats_present contract ───────────────────────────
test('COUNTERFACTUAL U: sefer_stats_present true on clean sefer row must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    r.sefer_stats_present = true;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /sefer_stats_present must be true exactly for the sefer_oracle arm/);
});

test('COUNTERFACTUAL U: sefer_stats_present true on mimalloc row must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 2) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'mimalloc');
    r.sefer_stats_present = true;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /sefer_stats_present must be true exactly for the sefer_oracle arm/);
});

test('COUNTERFACTUAL U: sefer_stats_present false on sefer_oracle row must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer_oracle');
    r.sefer_stats_present = false;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /sefer_stats_present must be true exactly for the sefer_oracle arm/);
});

// ── COUNTERFACTUAL A: arm label / rp2_mimalloc_cfg contradiction ─────────────
test('COUNTERFACTUAL A: arm label swapped to mimalloc with rp2_mimalloc_cfg left false must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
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
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer');
    r.rp2_mimalloc_cfg = true; // cfg flipped ONLY, arm label fixed
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /contradicts rp2_mimalloc_cfg/);
});

// ── COUNTERFACTUAL B: one sefer_oracle record below the 95% oracle ───────────
test('COUNTERFACTUAL B: one sefer_oracle record below 95% of blocks_total must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer_oracle');
    r.foreign_publish_ok_delta = Math.floor((r.blocks_total * 94) / 100);
    // Keep the ratio coherent so the 95% check itself is what fires.
    r.foreign_publish_ratio_vs_frees = r.foreign_publish_ok_delta / r.blocks_total;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /activation failure/);
});

// ── COUNTERFACTUAL C: oracle present but reclaim missing/zero ────────────────
test('COUNTERFACTUAL C: sefer_oracle row with reclaim delta 0 must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer_oracle');
    assert.equal(r.sidecar_oracle_present, true);
    r.sidecar_reclaim_delta = 0;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /sidecar_reclaim_delta is not > 0/);
});

test('COUNTERFACTUAL C (missing): sefer_oracle row with reclaim delta null must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    r.sidecar_reclaim_delta = null;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /sidecar_reclaim_delta is not > 0/);
});

test('mimalloc row with sidecar_oracle_present true must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 2) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'mimalloc');
    r.sidecar_oracle_present = true;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated),
    /mimalloc row must truthfully report no oracle/);
});

// ── completeness: all 3 arms required for every (cell, rep) ──────────────────
test('COUNTERFACTUAL W: dropping one arm from ONE rep must throw, for each arm', () => {
  for (const arm of ALL_ARMS) {
    const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
    // rep 1 of cell S4_B64 occupies records 0..2 in rotation order.
    const idx = { sefer: 0, sefer_oracle: 1, mimalloc: 2 }[arm];
    const mutated = rows.filter((_, i) => i !== idx);
    assert.throws(() => reduceRows(mutated),
      new RegExp(`incomplete arm set \\(need sefer \\+ sefer_oracle \\+ mimalloc; missing ${arm}\\)`),
      `dropping ${arm} must be rejected`);
  }
});

test('COUNTERFACTUAL W (late rep): dropping the last mimalloc record must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.slice(0, -1); // drop the very last mimalloc record
  assert.throws(() => reduceRows(mutated), /incomplete arm set/);
});

test('checksum differing across arms of the same rep must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 2) return line;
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
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  // rep 1 rotation: index 0 sefer, 1 sefer_oracle, 2 mimalloc. The clean
  // sefer row keeps "…992"; BOTH other arms are mutated to "…993" with
  // per-record equality kept. Only the CROSS-ARM pairing breaks; a
  // Number-based reducer could not reliably see this difference.
  const mutated = rows.map((line, i) => {
    const r = JSON.parse(line);
    if (i === 0) {
      assert.equal(r.arm, 'sefer');
      r.input_checksum = '9007199254740992';
      r.output_checksum = '9007199254740992';
      return JSON.stringify(r);
    }
    if (i === 1 || i === 2) {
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
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 2) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'mimalloc');
    r.seed = '12346'; // different decimal STRING
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /seed differs between arms/);
});

test('COUNTERFACTUAL K (numeric literal): seed arriving as a JSON number must throw (decimal-string contract)', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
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
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.cell_id = 'C4x64'; // legacy-style label
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /must be exactly/);
});

test('COUNTERFACTUAL D (mixed): records of two shapes relabelled under one cell_id must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line) => {
    const r = JSON.parse(line);
    if (r.cell_id === 'tail_S16_B1024') r.cell_id = 'tail_S16_B64';
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /must be exactly/);
});

// ── COUNTERFACTUAL E: incomplete archive (whole shape omitted) ───────────────
test('COUNTERFACTUAL E: archive omitting the entire S64_B64 shape must throw', () => {
  const threeCells = FOUR_CELLS.filter((c) => c.id !== 'S64_B64');
  assert.equal(threeCells.length, 3);
  const rows = buildDataset({ cells: threeCells, totalFor: DEF_TOTALS });
  assert.throws(() => reduceRows(rows), /incomplete archive: expected cell tail_S64_B64 is missing/);
});

// ── field-arithmetic mutations must throw ────────────────────────────────────
test('COUNTERFACTUAL F: mutated foreign_publish_ratio_vs_frees (not delta/blocks_total) must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer_oracle');
    r.foreign_publish_ratio_vs_frees = r.foreign_publish_ratio_vs_frees + 0.001;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /foreign_publish_ratio_vs_frees/);
});

// ── COUNTERFACTUAL Q: ratio cap (inclusive 1.001) ────────────────────────────
test('COUNTERFACTUAL Q (accepted): ratio at 1.001 is accepted (process-wide counter may exceed workload frees)', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer_oracle');
    r.foreign_publish_ok_delta = Math.floor(r.blocks_total * 1.001);
    r.foreign_publish_ratio_vs_frees = r.foreign_publish_ok_delta / r.blocks_total;
    assert.ok(r.foreign_publish_ratio_vs_frees <= 1.001);
    return JSON.stringify(r);
  });
  const red = reduceRows(mutated); // must NOT throw at the cap
  assert.equal(red.cells.length, 4);
});

test('COUNTERFACTUAL Q (rejected): ratio above 1.001 must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer_oracle');
    r.foreign_publish_ok_delta = Math.floor(r.blocks_total * 1.002);
    r.foreign_publish_ratio_vs_frees = r.foreign_publish_ok_delta / r.blocks_total;
    assert.ok(r.foreign_publish_ratio_vs_frees > 1.001);
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /foreign_publish_ratio_vs_frees .* > 1\.001/);
});

test('COUNTERFACTUAL G: mutated owner_phase_mean_ns_per_alloc (off by one) must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.owner_phase_mean_ns_per_alloc = r.owner_phase_mean_ns_per_alloc + 1;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /owner_phase_mean_ns_per_alloc/);
});

// ── per-sample numeric/boolean validation counterfactuals ────────────────────
test('mimalloc Sefer-only fields must be null; any populated stub field must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 2) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'mimalloc');
    r.b4_u31_scan_segments_before_wave = 3; // leaked non-null counter in a stub row
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated),
    /mimalloc arm-label mixup — Sefer-only field b4_u31_scan_segments_before_wave must be null, got 3/);
});

test('COUNTERFACTUAL H: mimalloc row with Sefer-only fields populated (zero values) must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 2) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'mimalloc');
    // Zero-value stubs masquerading as measured observations must be
    // rejected: null is the ONLY truthful representation for a structurally
    // absent observer.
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

test('COUNTERFACTUAL I: sefer_oracle row with null counters must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer_oracle');
    r.foreign_publish_ok_delta = null; // activation oracle never ran
    r.foreign_publish_ratio_vs_frees = null;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated),
    /sefer_oracle foreign_publish_ok_delta must be a finite safe non-negative integer, got null/);
});

test('COUNTERFACTUAL S: sefer_oracle row with a null diagnostic counter must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer_oracle');
    r.b4_u31_discovery_scans_owner_end = null; // oracle row cannot have null counters
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated),
    /sefer_oracle b4_u31_discovery_scans_owner_end must be a finite safe non-negative integer, got null/);
});

test('non-safe / negative / non-integer activation counter must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 1) return line;
    const r = JSON.parse(line);
    assert.equal(r.arm, 'sefer_oracle');
    r.foreign_or_unroutable_frees = -1; // negative counter
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated),
    /sefer_oracle foreign_or_unroutable_frees must be a finite safe non-negative integer/);
});

test('non-boolean sidecar_oracle_present must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 2) return line; // mimalloc row: the boolean typeof check fires first
    const r = JSON.parse(line);
    assert.equal(r.arm, 'mimalloc');
    r.sidecar_oracle_present = 'yes';
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /sidecar_oracle_present must be a boolean/);
});

// ── timing sanity validation counterfactuals ────────────────────────────────
test('owner_phase_p99_ns greater than owner_phase_max_ns must throw', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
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
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS });
  const mutated = rows.map((line, i) => {
    if (i !== 0) return line;
    const r = JSON.parse(line);
    r.full_cycle_ns = r.wave_ns + r.owner_phase_total_ns - 1;
    return JSON.stringify(r);
  });
  assert.throws(() => reduceRows(mutated), /full_cycle_ns .* < wave_ns \+ owner_phase_total_ns/);
});

// ── timing mode (total | tail) validation ───────────────────────────────────
const TOT = DEF_TOTALS;

test('total-mode archive reduces cleanly; max/p99 stay null and render as total-mode nulls', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT, mode: 'total' });
  const red = reduceRows(rows);
  assert.equal(red.mode, 'total');
  for (const c of red.cells) {
    for (const arm of ALL_ARMS) {
      assert.equal(c.arms[arm].upper_median.owner_phase_max_ns, null);
      assert.equal(c.arms[arm].upper_median.owner_phase_p99_ns, null);
      assert.equal(typeof c.arms[arm].upper_median.owner_phase_total_ns, 'number');
    }
  }
  const { md, csv } = render(red);
  assert.match(md, /Timing mode: total/);
  assert.match(md, /null \(total mode: no per-call samples\)/);
  assert.match(md, /tens of ns per call/);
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
  const tailRows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT });
  const mixed = totalRows.map((line, i) => (i < 6 ? tailRows[i] : line));
  assert.throws(() => reduceRows(mixed), /mixed timing modes/);
});

// ── COUNTERFACTUAL P + expectedMode API ─────────────────────────────────────
test('reduceRows accepts a total archive when the caller declares expectedMode "total"', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT, mode: 'total' });
  const red = reduceRows(rows, { expectedMode: 'total' });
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

test('tail archive: arm upper medians (all 3 arms) but paired ratio is null and not rendered', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: TOT }); // default tail
  const red = reduceRows(rows);
  assert.equal(red.mode, 'tail');
  for (const c of red.cells) {
    assert.equal(c.paired, null); // NO paired time-ratio claim from tail
    for (const arm of ALL_ARMS) {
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
  const HEADER_COLS = parseCsvLine(csv.split('\n')[0]);
  const ratioCol = HEADER_COLS.indexOf('geomean_ratio_sefer_over_mimalloc');
  const pertCols = ['perturb_median_ratio_wave_sefer_oracle_over_sefer',
    'perturb_median_ratio_owner_phase_total_sefer_oracle_over_sefer']
    .map((n) => HEADER_COLS.indexOf(n));
  assert.ok(ratioCol > 0 && pertCols.every((i) => i > 0), 'csv header must expose ratio columns');
  for (const line of dataLines) {
    const cols = parseCsvLine(line);
    assert.equal(cols[ratioCol], '', `tail-mode ratio column must be empty, got: ${line}`);
    for (const pc of pertCols) assert.equal(cols[pc], '', 'tail-mode perturbation column must be empty');
  }
});

test('exported MINFLT_FIELDS match the reducer contract', () => {
  assert.deepEqual([...MINFLT_FIELDS].sort(), ['minflt_fill', 'minflt_owner', 'minflt_wave']);
});

// ── CLI --check behavior (end-to-end via spawnSync, synthetic fixtures) ──────
function makeTempDir() {
  return mkdtempSync(join(tmpdir(), 'rp2-report-test-'));
}

// Synthetic THREE-arm archive via the shared helpers.
function writeSyntheticArchive(dir) {
  const rows = buildDataset({ cells: FOUR_CELLS, totalFor: DEF_TOTALS, mode: 'total' });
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
      [SCRIPT_PATH, '--input', rawPath, '--out', outDir, '--mode', 'total', '--check'],
      { encoding: 'utf8' });
    assert.equal(okRun.status, 0, `expected exit 0, stderr: ${okRun.stderr}`);
    assert.equal(readFileSync(csvPath, 'utf8'), csv);
    assert.equal(readFileSync(mdPath, 'utf8'), md);
    assert.match(okRun.stdout, /--check OK/);

    // Mutate tables.md: --check must exit nonzero and NOT rewrite the file.
    const mutatedMd = md + '\n<!-- tampered -->\n';
    writeFileSync(mdPath, mutatedMd);
    const badRun = spawnSync(process.execPath,
      [SCRIPT_PATH, '--input', rawPath, '--out', outDir, '--mode', 'total', '--check'],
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
      [SCRIPT_PATH, '--out', outDir, '--mode', 'total', '--check'], { encoding: 'utf8' });
    assert.notEqual(noInput.status, 0);
    assert.match(String(noInput.stderr), /usage: --input/);

    // Argument parsing: --check without --out must exit nonzero too.
    const noOut = spawnSync(process.execPath,
      [SCRIPT_PATH, '--input', rawPath, '--mode', 'total', '--check'], { encoding: 'utf8' });
    assert.notEqual(noOut.status, 0);
    assert.match(String(noOut.stderr), /usage: --input/);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
