// P281: derive the tables and the summary CSV of the RP2 first measurement from the raw archives (gzip, the judge's records verbatim).
// Paired statistic: the committed reducer (scripts/rp2_owner_phase_report.mjs) — per cell the geometric mean over 9 repetitions of the
// per-repetition ratio clean-Sefer / mimalloc, two-sided 95 % Student-t interval on the logs. A ratio above 1 means Sefer is slower.
// Page faults: the judge snapshots getrusage(RUSAGE_SELF).ru_minflt CUMULATIVELY at the end of each phase; per-phase counts are
// differences taken per record, summarised by the upper-middle median sorted[floor(n/2)] over all records of the arm.
// Pass mean: the arithmetic mean of the two per-pass geometric-mean ratios of one variant (two sequential passes in one job).
// usage: node docs/perf/p281/report.mjs [--csv <out.csv>]   (prints the Markdown tables)
import fs from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const { reduceRows } = await import(pathToFileURL(join(here, '..', '..', '..', 'scripts', 'rp2_owner_phase_report.mjs')).href);

const CELLS = [['S4_B64', '4x64'], ['S16_B64', '16x64'], ['S64_B64', '64x64'], ['S16_B1024', '16x1024']];
const METRICS = [['owner_phase_total_ns', 'owner'], ['full_cycle_ns', 'full'], ['wave_ns', 'wave']];
const VARIANTS = [['base', 'main'], ['hp1', '+#377'], ['adapt', '+#378'], ['both', '+#377 +#378']];
const PASSES = ['p1', 'p2'];
const BASE_RUN = '47123347965';
const AB_RUN = '47135856760';

const readRows = (rel) => gunzipSync(fs.readFileSync(join(here, rel))).toString().trim().split(/\r?\n/);
const uMedian = (xs) => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)];
const f2 = (x) => x.toFixed(2);
const f4 = (x) => x.toFixed(4);
const ms = (ns) => (ns / 1e6).toFixed(2);

function analyse(rel, mode) {
  const lines = readRows(rel);
  const red = reduceRows(lines, { expectedMode: mode });
  const recs = lines.map((l) => JSON.parse(l));
  const cells = {};
  for (const [id] of CELLS) {
    const cid = `${mode}_${id}`;
    const c = red.cells.find((x) => x.cell_id === cid);
    if (!c) throw new Error(`missing cell ${cid} in ${rel}`);
    if (c.n !== 9) throw new Error(`${cid}: ${c.n} repetitions in ${rel}, expected 9`);
    cells[id] = { c, rows: (arm) => recs.filter((r) => r.cell_id === cid && r.arm === arm) };
  }
  return cells;
}

function paired(cell, metric) {
  const p = cell.c.paired_by_metric[metric];
  const r = { ratio: p.geometric_mean_ratio, lo: p.ci_low, hi: p.ci_high, n: p.pairs.length };
  if (r.n !== 9 || !(r.lo <= r.ratio && r.ratio <= r.hi)) throw new Error(`interval arithmetic: ${cell.c.cell_id} ${metric}`);
  return r;
}

function faults(rowsOf) {
  const out = {};
  for (const arm of ['sefer', 'mimalloc']) {
    const rs = rowsOf(arm);
    if (!rs.every((r) => [r.minflt_fill, r.minflt_wave, r.minflt_owner].every(Number.isInteger))) throw new Error(`null page-fault field for ${arm}`);
    out[arm] = {
      fill: uMedian(rs.map((r) => r.minflt_fill)),
      wave: uMedian(rs.map((r) => r.minflt_wave - r.minflt_fill)),
      owner: uMedian(rs.map((r) => r.minflt_owner - r.minflt_wave)),
      n: rs.length,
    };
  }
  return out;
}

const csv = [['run', 'variant', 'pass', 'cell', 'metric', 'value', 'ci95_lo', 'ci95_hi', 'n']];
const md = [];
const say = (s = '') => md.push(s);

// ---- Table set 1 and 2: the base run (clean Sefer vs mimalloc, one pass) ----
const baseTotal = analyse('base/raw-total.jsonl.gz', 'total');
const baseTail = analyse('base/raw-tail.jsonl.gz', 'tail');
say(`### Run ${BASE_RUN}: clean Sefer / mimalloc, mode total (9 repetitions per cell)`);
say('');
say(`| cell | ${METRICS.map(([, short]) => short).join(' | ')} | oracle/clean wave | oracle/clean owner | oracle reclaim seen |`);
say('|---|---|---|---|---|---|---|');
for (const [id, label] of CELLS) {
  const cell = baseTotal[id];
  const cols = METRICS.map(([m, short]) => {
    const r = paired(cell, m);
    csv.push([BASE_RUN, 'base', 'p1', label, short, f4(r.ratio), f4(r.lo), f4(r.hi), r.n]);
    return `${f2(r.ratio)} [${f2(r.lo)}; ${f2(r.hi)}]`;
  });
  const pert = Object.fromEntries(cell.c.perturbation.entries.map((e) => [e.metric, e.median]));
  const seen = cell.c.arms.sefer_oracle.reclaim_observed_count;
  say(`| ${label} | ${cols.join(' | ')} | ${f2(pert.wave_ns)}x | ${f2(pert.owner_phase_total_ns)}x | ${seen} of ${cell.c.arms.sefer_oracle.n} |`);
  csv.push([BASE_RUN, 'base', 'p1', label, 'oracle_over_clean_wave', f4(pert.wave_ns), '', '', 9]);
  csv.push([BASE_RUN, 'base', 'p1', label, 'oracle_over_clean_owner', f4(pert.owner_phase_total_ns), '', '', 9]);
  csv.push([BASE_RUN, 'base', 'p1', label, 'oracle_reclaim_seen', seen, '', '', cell.c.arms.sefer_oracle.n]);
}
say('');
say(`### Run ${BASE_RUN}: longest single call and p99 of the owner phase, mode tail (upper-middle median over 9 repetitions)`);
say('');
say('| cell | longest call Sefer (ms) | longest call mimalloc (ms) | ratio of medians | p99 Sefer (ns) | p99 mimalloc (ns) | ratio of medians |');
say('|---|---|---|---|---|---|---|');
for (const [id, label] of CELLS) {
  const { rows } = baseTail[id];
  const med = (arm, k) => uMedian(rows(arm).map((r) => r[k]));
  const [maxS, maxM, p99S, p99M] = [med('sefer', 'owner_phase_max_ns'), med('mimalloc', 'owner_phase_max_ns'), med('sefer', 'owner_phase_p99_ns'), med('mimalloc', 'owner_phase_p99_ns')];
  if (![maxS, maxM, p99S, p99M].every((x) => Number.isFinite(x) && x > 0)) throw new Error(`tail fields missing in ${id}`);
  say(`| ${label} | ${ms(maxS)} | ${ms(maxM)} | ${f2(maxS / maxM)}x | ${p99S} | ${p99M} | ${f2(p99S / p99M)}x |`);
  csv.push([BASE_RUN, 'base', 'p1', label, 'tail_max_sefer_ns', maxS, '', '', 9]);
  csv.push([BASE_RUN, 'base', 'p1', label, 'tail_max_mimalloc_ns', maxM, '', '', 9]);
  csv.push([BASE_RUN, 'base', 'p1', label, 'tail_p99_sefer_ns', p99S, '', '', 9]);
  csv.push([BASE_RUN, 'base', 'p1', label, 'tail_p99_mimalloc_ns', p99M, '', '', 9]);
}
say('');
say(`### Run ${BASE_RUN}: minor page faults per phase, mode total (upper-middle median over 9 repetitions)`);
say('');
say('| cell | fill Sefer | fill mimalloc | wave Sefer | wave mimalloc | owner Sefer | owner mimalloc |');
say('|---|---|---|---|---|---|---|');
for (const [id, label] of CELLS) {
  const f = faults(baseTotal[id].rows);
  say(`| ${label} | ${f.sefer.fill} | ${f.mimalloc.fill} | ${f.sefer.wave} | ${f.mimalloc.wave} | ${f.sefer.owner} | ${f.mimalloc.owner} |`);
  for (const arm of ['sefer', 'mimalloc']) for (const ph of ['fill', 'wave', 'owner']) csv.push([BASE_RUN, 'base', 'p1', label, `faults_${ph}_${arm}`, f[arm][ph], '', '', 9]);
}

// ---- Table set 3: the four variants on one machine, two passes each ----
const ab = {};
for (const [v] of VARIANTS) for (const p of PASSES) ab[`${v}-${p}`] = { total: analyse(`ab/${v}-${p}/raw-total.jsonl.gz`, 'total'), tail: analyse(`ab/${v}-${p}/raw-tail.jsonl.gz`, 'tail') };
const passVals = (v, id, m) => PASSES.map((p) => {
  const r = paired(ab[`${v}-${p}`].total[id], m);
  return r;
});
const mean = (a) => (a[0] + a[1]) / 2;
const summary = {};
for (const [m, short] of METRICS) {
  say('');
  say(`### Run ${AB_RUN}, ${short}: clean Sefer / mimalloc per variant — pass mean (pass 1; pass 2)`);
  say('');
  say(`| cell | ${VARIANTS.map(([, n]) => n).join(' | ')} |`);
  say(`|---|${VARIANTS.map(() => '---').join('|')}|`);
  for (const [id, label] of CELLS) {
    const cols = VARIANTS.map(([v]) => {
      const ps = passVals(v, id, m);
      const vals = ps.map((r) => r.ratio);
      const mu = mean(vals);
      if (Math.abs(mu - (vals[0] + vals[1]) / 2) > 1e-12 || mu < Math.min(...vals) - 1e-12 || mu > Math.max(...vals) + 1e-12) throw new Error('pass-mean arithmetic');
      PASSES.forEach((p, i) => csv.push([AB_RUN, v, p, label, short, f4(ps[i].ratio), f4(ps[i].lo), f4(ps[i].hi), ps[i].n]));
      csv.push([AB_RUN, v, 'mean', label, short, f4(mu), f4(Math.min(...vals)), f4(Math.max(...vals)), 2]);
      summary[`${v}|${id}|${short}`] = { mu, lo: Math.min(...vals), hi: Math.max(...vals) };
      return `${f2(mu)} (${f2(vals[0])}; ${f2(vals[1])})`;
    });
    say(`| ${label} | ${cols.join(' | ')} |`);
  }
}
say('');
say(`### Run ${AB_RUN}: a variant against main — ratio of pass means, and whether the two pass ranges are disjoint`);
say('');
say('A variant is called lower (▼) or higher (▲) only when its two per-pass ratios both lie below (above) both per-pass ratios of main; otherwise `=` (the pass ranges overlap, no shift is claimed).');
say('');
say(`| cell | metric | ${VARIANTS.slice(1).map(([, n]) => n).join(' | ')} |`);
say(`|---|---|${VARIANTS.slice(1).map(() => '---').join('|')}|`);
for (const [id, label] of CELLS) for (const [, short] of METRICS) {
  const b = summary[`base|${id}|${short}`];
  const cols = VARIANTS.slice(1).map(([v]) => {
    const x = summary[`${v}|${id}|${short}`];
    const verdict = x.hi < b.lo ? '▼' : x.lo > b.hi ? '▲' : '=';
    const q = x.mu / b.mu;
    csv.push([AB_RUN, v, 'vs_base', label, `${short}_ratio_of_pass_means`, f4(q), '', '', 2]);
    return `${f2(q)} ${verdict}`;
  });
  say(`| ${label} | ${short} | ${cols.join(' | ')} |`);
}
say('');
say(`### Run ${AB_RUN}: minor page faults per phase, clean Sefer and mimalloc (upper-middle median over both passes, 18 records)`);
say('');
say(`| cell | phase | mimalloc (main build) | ${VARIANTS.map(([, n]) => `Sefer ${n}`).join(' | ')} |`);
say(`|---|---|---|${VARIANTS.map(() => '---').join('|')}|`);
for (const [id, label] of CELLS) for (const ph of ['fill', 'wave', 'owner']) {
  const per = VARIANTS.map(([v]) => faults((arm) => PASSES.flatMap((p) => ab[`${v}-${p}`].total[id].rows(arm))));
  per.forEach((f, i) => csv.push([AB_RUN, VARIANTS[i][0], 'p1+p2', label, `faults_${ph}_sefer`, f.sefer[ph], '', '', f.sefer.n]));
  csv.push([AB_RUN, 'base', 'p1+p2', label, `faults_${ph}_mimalloc`, per[0].mimalloc[ph], '', '', per[0].mimalloc.n]);
  say(`| ${label} | ${ph} | ${per[0].mimalloc[ph]} | ${per.map((f) => f.sefer[ph]).join(' | ')} |`);
}
say('');
say(`### Run ${AB_RUN}: longest single call of the owner phase, mode tail (upper-middle median over both passes, 18 records)`);
say('');
say(`| cell | mimalloc (main build, ms) | ${VARIANTS.map(([, n]) => `Sefer ${n} (ms)`).join(' | ')} |`);
say(`|---|---|${VARIANTS.map(() => '---').join('|')}|`);
for (const [id, label] of CELLS) {
  const med = (v, arm) => uMedian(PASSES.flatMap((p) => ab[`${v}-${p}`].tail[id].rows(arm)).map((r) => r.owner_phase_max_ns));
  const mi = med('base', 'mimalloc');
  const se = VARIANTS.map(([v]) => med(v, 'sefer'));
  if (![mi, ...se].every((x) => Number.isFinite(x) && x > 0)) throw new Error(`tail max missing in ${id}`);
  csv.push([AB_RUN, 'base', 'p1+p2', label, 'tail_max_mimalloc_ns', mi, '', '', 18]);
  se.forEach((x, i) => csv.push([AB_RUN, VARIANTS[i][0], 'p1+p2', label, 'tail_max_sefer_ns', x, '', '', 18]));
  say(`| ${label} | ${ms(mi)} | ${se.map(ms).join(' | ')} |`);
}

console.log(md.join('\n'));
const i = process.argv.indexOf('--csv');
if (i !== -1) fs.writeFileSync(process.argv[i + 1], csv.map((r) => r.join(',')).join('\n') + '\n');
