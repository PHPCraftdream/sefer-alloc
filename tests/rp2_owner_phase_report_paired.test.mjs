// P276 continuation — paired-metric tests for scripts/rp2_owner_phase_report.mjs
// (Node built-ins only: node:test, node:assert/strict; no package dependencies,
// no Cargo). Synthetic raw data ONLY — nothing here is a measurement.
//
// Coverage:
//   (a) independent hand-calculated ratio, Student-t interval, and
//       sefer_faster count for EACH of PAIRED_METRICS
//       (owner_phase_total_ns, full_cycle_ns, wave_ns); the test math is
//       written out longhand and NEVER calls the reducer's helper.
//   (b) counterfactuals: scaling ONE repetition's clean-sefer wave_ns operand
//       x10 changes ONLY the wave paired statistic (owner-phase and full-cycle
//       values stay byte-identical); the analogous counterfactual scales ONE
//       repetition's full_cycle_ns. Operand values are constants chosen so
//       every result is hand-exact (rep 1 ratio 0.4 -> 4.0 wave, 0.5 -> 5.0
//       full cycle; the 8-rep geomean picks up exactly a factor 10^(1/8)).
//   (c) tail mode: NO paired statistic for any metric (paired and
//       paired_by_metric both null) and blank paired CSV columns.
//   (d) total mode: summary.csv paired columns are filled for exactly the
//       three paired-metric rows and match the paired_by_metric entries.
import test from 'node:test';
import assert from 'node:assert/strict';
import { reduceRows, render, PAIRED_METRICS } from '../scripts/rp2_owner_phase_report.mjs';
import { buildDataset, FOUR_CELLS, DEF_TOTALS } from '../scripts/rp2_owner_phase_report_fixture.mjs';

const E6 = 1e6;
const TARGET = 'S4_B64';

// ── per-metric operand tables for the target cell (hand-chosen) ──────────────
// Each entry: [sefer values per rep 1..8, constant mimalloc value]. Constant
// mimalloc operands keep every ratio hand-derivable at a glance.
const OWNER_SEFER = [8, 9, 7, 10, 8, 9, 7, 10].map((v) => v * E6);
const OWNER_MI = 10 * E6;
const WAVE_SEFER = [4, 5, 6, 4, 5, 6, 4, 5].map((v) => v * E6);
const WAVE_MI = 10 * E6;
const FC_SEFER = [200, 220, 240, 260, 200, 220, 240, 260].map((v) => v * E6);
const FC_MI = 400 * E6;
const OPERANDS = {
  owner_phase_total_ns: { sefer: OWNER_SEFER, mi: OWNER_MI },
  wave_ns: { sefer: WAVE_SEFER, mi: WAVE_MI },
  full_cycle_ns: { sefer: FC_SEFER, mi: FC_MI },
};

// Longhand paired statistic (independent of the reducer's helper): geometric
// mean of per-rep ratios, two-sided 95% Student-t interval on the logs (df 7
// → t* = 2.365), and the sefer-faster count.
function handPaired(seferVals, miVal) {
  const logs = seferVals.map((s) => Math.log(s / miVal));
  const n = logs.length;
  const meanLog = logs.reduce((a, b) => a + b, 0) / n;
  const sd = Math.sqrt(logs.reduce((acc, x) => acc + (x - meanLog) ** 2, 0) / (n - 1));
  const t = 2.365; // Student-t df 7, two-sided 95%
  const half = (t * sd) / Math.sqrt(n);
  return {
    geometric_mean_ratio: Math.exp(meanLog),
    ci_low: Math.exp(meanLog - half),
    ci_high: Math.exp(meanLog + half),
    sefer_faster_reps: seferVals.filter((s) => s < miVal).length,
  };
}

// Build a total-mode dataset whose TARGET cell carries the operand tables
// above (override wave_ns / full_cycle_ns on the built records; owner-phase
// totals flow through totalFor). Other cells use the default fixture totals.
function buildPairedDataset() {
  const raw = buildDataset({
    cells: FOUR_CELLS,
    mode: 'total',
    totalFor: (c, rep, arm) =>
      c.id === TARGET
        ? (arm === 'mimalloc' ? OPERANDS.owner_phase_total_ns.mi : OPERANDS.owner_phase_total_ns.sefer[rep - 1])
        : DEF_TOTALS(c, rep, arm),
  });
  return raw.map((line) => {
    const r = JSON.parse(line);
    if (r.cell_id === `total_${TARGET}`) {
      if (r.arm !== 'sefer_oracle') {
        r.wave_ns = r.arm === 'mimalloc' ? OPERANDS.wave_ns.mi : OPERANDS.wave_ns.sefer[r.rep - 1];
        r.full_cycle_ns = r.arm === 'mimalloc' ? OPERANDS.full_cycle_ns.mi : OPERANDS.full_cycle_ns.sefer[r.rep - 1];
      }
      return JSON.stringify(r);
    }
    return line;
  });
}

// Minimal CSV row parser (quoted fields may contain locale commas).
function parseCsvLine(line) {
  const out = [];
  let cur = '';
  let q = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (q) {
      if (ch === '"' && line[i + 1] === '"') { cur += '"'; i++; } else if (ch === '"') { q = false; } else { cur += ch; }
    } else if (ch === '"') { q = true; } else if (ch === ',') { out.push(cur); cur = ''; } else { cur += ch; }
  }
  out.push(cur);
  return out;
}

// ── (a) independent hand-computed paired statistic for EACH metric ───────────
test('paired_by_metric: hand-computed ratio, CI, faster count for each of the three paired metrics', () => {
  assert.deepEqual(PAIRED_METRICS, ['owner_phase_total_ns', 'full_cycle_ns', 'wave_ns']);
  const red = reduceRows(buildPairedDataset());
  const cell = red.cells.find((c) => c.cell_id === `total_${TARGET}`);
  assert.ok(cell, 'target cell must be present');
  assert.ok(cell.paired_by_metric !== null, 'total mode must expose paired_by_metric');
  // `paired` is EXACTLY the owner-phase entry of paired_by_metric.
  assert.equal(cell.paired, cell.paired_by_metric.owner_phase_total_ns);
  assert.equal(cell.paired.metric, 'owner_phase_total_ns');
  for (const m of PAIRED_METRICS) {
    const p = cell.paired_by_metric[m];
    assert.equal(p.metric, m);
    const expect = handPaired(OPERANDS[m].sefer, OPERANDS[m].mi);
    assert.ok(expect.ci_low < expect.geometric_mean_ratio && expect.geometric_mean_ratio < expect.ci_high,
      `fixture for ${m} must be non-degenerate`);
    assert.equal(Math.abs(p.geometric_mean_ratio - expect.geometric_mean_ratio), 0,
      `${m}: geomean must equal the independent hand computation`);
    assert.equal(Math.abs(p.ci_low - expect.ci_low), 0, `${m}: CI low must equal the hand computation`);
    assert.equal(Math.abs(p.ci_high - expect.ci_high), 0, `${m}: CI high must equal the hand computation`);
    assert.equal(p.sefer_faster_reps, expect.sefer_faster_reps, `${m}: faster count`);
    // Retained operands are exactly the fixture values.
    for (let i = 0; i < p.pairs.length; i++) {
      assert.equal(p.pairs[i].rep, i + 1);
      assert.equal(p.pairs[i].sefer, OPERANDS[m].sefer[i]);
      assert.equal(p.pairs[i].mimalloc, OPERANDS[m].mi);
    }
  }
  // Markdown renders ONE paired paragraph per paired metric per cell.
  const { md } = render(red);
  for (const m of PAIRED_METRICS) {
    assert.ok(md.includes(`, metric \`${m}\``), `markdown must carry a paired paragraph naming ${m}`);
  }
});

// ── (b) counterfactuals: scale ONE clean-sefer operand, ONLY that metric moves ─
function statSnapshot(cell, metric) {
  const p = cell.paired_by_metric[metric];
  return {
    geometric_mean_ratio: p.geometric_mean_ratio,
    ci_low: p.ci_low,
    ci_high: p.ci_high,
    sefer_faster_reps: p.sefer_faster_reps,
  };
}

test('COUNTERFACTUAL: ONE clean-sefer wave_ns rep (rep 1) x10 changes ONLY the wave paired statistic', () => {
  const base = reduceRows(buildPairedDataset());
  // Scale ONLY rep 1's clean-sefer wave operand x10: 4e6 -> 40e6 (ratio
  // 0.4 -> 4.0). The record still validates: full_cycle_ns 200e6 >=
  // wave_ns 40e6 + owner_phase_total_ns 8e6.
  const cfRows = buildPairedDataset().map((line) => {
    const r = JSON.parse(line);
    if (r.cell_id === `total_${TARGET}` && r.arm === 'sefer' && r.rep === 1) r.wave_ns *= 10;
    return JSON.stringify(r);
  });
  const cf = reduceRows(cfRows);
  const cb = base.cells.find((c) => c.cell_id === `total_${TARGET}`);
  const cc = cf.cells.find((c) => c.cell_id === `total_${TARGET}`);
  // Rep-1 operand ratio changed exactly x10; every other rep is untouched.
  const pb = cb.paired_by_metric.wave_ns;
  const pc = cc.paired_by_metric.wave_ns;
  assert.equal(pb.pairs[0].sefer, 4 * E6);
  assert.equal(pc.pairs[0].sefer, 40 * E6);
  assert.equal(Math.abs(pc.pairs[0].ratio - pb.pairs[0].ratio * 10), 0);
  for (let i = 1; i < pb.pairs.length; i++) {
    assert.equal(pc.pairs[i].sefer, pb.pairs[i].sefer);
    assert.equal(pc.pairs[i].ratio, pb.pairs[i].ratio);
  }
  // The paired statistic CHANGED, hand-exactly: one of eight log ratios gains
  // ln(10), so the geomean gains exactly a factor 10^(1/8) (to roundoff).
  assert.notDeepEqual(statSnapshot(cc, 'wave_ns'), statSnapshot(cb, 'wave_ns'));
  assert.ok(Math.abs(pc.geometric_mean_ratio -
    pb.geometric_mean_ratio * 10 ** (1 / 8)) <=
    pb.geometric_mean_ratio * 10 ** (1 / 8) * 1e-12);
  // rep 1 is no longer sefer-faster (40e6 > 10e6): faster count drops by one.
  assert.equal(pb.sefer_faster_reps, 8);
  assert.equal(pc.sefer_faster_reps, 7);
  // Controlled metrics are UNCHANGED between the two datasets.
  assert.deepEqual(statSnapshot(cc, 'owner_phase_total_ns'), statSnapshot(cb, 'owner_phase_total_ns'));
  assert.deepEqual(statSnapshot(cc, 'full_cycle_ns'), statSnapshot(cb, 'full_cycle_ns'));
});

test('COUNTERFACTUAL: ONE clean-sefer full_cycle_ns rep (rep 1) x10 changes ONLY the full-cycle paired statistic', () => {
  // Scale ONLY rep 1's clean-sefer full_cycle operand x10: 200e6 -> 2e9
  // (ratio 0.5 -> 5.0). The record still validates: full_cycle_ns 2e9 >=
  // wave_ns 4e6 + owner_phase_total_ns 8e6.
  const baseRows = buildPairedDataset();
  const cfRows = baseRows.map((line) => {
    const r = JSON.parse(line);
    if (r.cell_id === `total_${TARGET}` && r.arm === 'sefer' && r.rep === 1) r.full_cycle_ns *= 10;
    return JSON.stringify(r);
  });
  const base = reduceRows(baseRows);
  const cf = reduceRows(cfRows);
  const cb = base.cells.find((c) => c.cell_id === `total_${TARGET}`);
  const cc = cf.cells.find((c) => c.cell_id === `total_${TARGET}`);
  // Rep-1 operand ratio changed exactly x10; every other rep is untouched.
  const pb = cb.paired_by_metric.full_cycle_ns;
  const pc = cc.paired_by_metric.full_cycle_ns;
  assert.equal(pb.pairs[0].sefer, 200 * E6);
  assert.equal(pc.pairs[0].sefer, 2000 * E6);
  assert.equal(Math.abs(pc.pairs[0].ratio - pb.pairs[0].ratio * 10), 0);
  for (let i = 1; i < pb.pairs.length; i++) {
    assert.equal(pc.pairs[i].sefer, pb.pairs[i].sefer);
    assert.equal(pc.pairs[i].ratio, pb.pairs[i].ratio);
  }
  // The paired statistic CHANGED, hand-exactly: one of eight log ratios gains
  // ln(10), so the geomean gains exactly a factor 10^(1/8) (to roundoff:
  // ln(x*10) vs ln(x)+ln(10) association).
  assert.notDeepEqual(statSnapshot(cc, 'full_cycle_ns'), statSnapshot(cb, 'full_cycle_ns'));
  assert.ok(Math.abs(pc.geometric_mean_ratio -
    pb.geometric_mean_ratio * 10 ** (1 / 8)) <=
    pb.geometric_mean_ratio * 10 ** (1 / 8) * 1e-12);
  // rep 1 is no longer sefer-faster (2e9 > 400e6): faster count drops by one.
  assert.equal(pb.sefer_faster_reps, 8);
  assert.equal(pc.sefer_faster_reps, 7);
  assert.deepEqual(statSnapshot(cc, 'owner_phase_total_ns'), statSnapshot(cb, 'owner_phase_total_ns'));
  assert.deepEqual(statSnapshot(cc, 'wave_ns'), statSnapshot(cb, 'wave_ns'));
});

// ── (c) tail mode: no paired statistic for ANY metric, blank CSV columns ─────
test('tail mode: paired and paired_by_metric are null and paired CSV columns are blank', () => {
  const rows = buildDataset({ cells: FOUR_CELLS, mode: 'tail', totalFor: DEF_TOTALS });
  const red = reduceRows(rows);
  const { md, csv } = render(red);
  const header = parseCsvLine(csv.split('\n')[0]);
  const gi = header.indexOf('geomean_ratio_sefer_over_mimalloc');
  const lo = header.indexOf('ratio_ci95_low');
  const hi = header.indexOf('ratio_ci95_high');
  const fa = header.indexOf('sefer_faster_reps_of_n');
  const mi = header.indexOf('metric');
  const dataLines = csv.split('\n').slice(1).filter((l) => l.length > 0);
  assert.equal(dataLines.length, FOUR_CELLS.length * 6);
  assert.ok(Array.isArray(red.cells) && red.cells.length > 0, 'reduced cells must be present');
  for (const c of red.cells) {
    assert.equal(c.paired, null, `tail mode cell ${c.label ?? '(unlabeled)'} must have paired === null`);
    assert.equal(c.paired_by_metric, null, `tail mode cell ${c.label ?? '(unlabeled)'} must have paired_by_metric === null`);
  }
  for (const line of dataLines) {
    const cols = parseCsvLine(line);
    assert.equal(cols[gi], '', `tail paired geomean column must be blank (${cols[mi]})`);
    assert.equal(cols[lo], '');
    assert.equal(cols[hi], '');
    assert.equal(cols[fa], '');
  }
  assert.match(md, /NO paired time-ratio is reported/);
  assert.doesNotMatch(md, /Paired ratio \(clean sefer \/ mimalloc\)/);
  assert.doesNotMatch(md, /geometric mean of per-repetition paired ratios/);
});

// ── (d) total mode: paired CSV columns exactly for the three metric rows ─────
test('total mode: CSV paired columns filled exactly for the three paired-metric rows, blank otherwise', () => {
  const red = reduceRows(buildPairedDataset());
  const { csv } = render(red);
  const header = parseCsvLine(csv.split('\n')[0]);
  const gi = header.indexOf('geomean_ratio_sefer_over_mimalloc');
  const lo = header.indexOf('ratio_ci95_low');
  const hi = header.indexOf('ratio_ci95_high');
  const fa = header.indexOf('sefer_faster_reps_of_n');
  const mi = header.indexOf('metric');
  const ci = header.indexOf('cell_id');
  const dataLines = csv.split('\n').slice(1).filter((l) => l.length > 0);
  const byCell = new Map();
  for (const line of dataLines) {
    const cols = parseCsvLine(line);
    if (!byCell.has(cols[ci])) byCell.set(cols[ci], []);
    byCell.get(cols[ci]).push(cols);
  }
  assert.equal(byCell.size, FOUR_CELLS.length);
  const NON_PAIRED = ['owner_phase_mean_ns_per_alloc', 'owner_phase_max_ns', 'owner_phase_p99_ns'];
  for (const [cellId, rowsC] of byCell) {
    const cell = red.cells.find((c) => c.cell_id === cellId);
    assert.equal(rowsC.length, 6);
    for (const cols of rowsC) {
      const m = cols[mi];
      if (NON_PAIRED.includes(m)) {
        for (const i of [gi, lo, hi, fa]) assert.equal(cols[i], '', `non-paired row ${m} must have blank paired columns`);
      } else {
        assert.ok(PAIRED_METRICS.includes(m), `unexpected metric row ${m}`);
        const p = cell.paired_by_metric[m];
        assert.equal(cols[gi], p.geometric_mean_ratio.toFixed(4));
        assert.equal(cols[lo], p.ci_low.toFixed(4));
        assert.equal(cols[hi], p.ci_high.toFixed(4));
        assert.equal(cols[fa], `${p.sefer_faster_reps}/${cell.n}`);
      }
    }
  }
});
