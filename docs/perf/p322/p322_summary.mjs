// P322 cross-run summary: derives the loss board from the committed per-run records.
// Usage: node p322_summary.mjs --dir <docs/perf/p322> [--md <file>] [--csv <file>] [--check <dir>]
// Inputs per run directory runN/: data/machine.txt, summary.csv (written by p322_reducer.py); runs.json lists the runs.
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const opt = (k) => { const i = args.indexOf(k); return i < 0 ? null : args[i + 1]; };
const dir = opt('--dir');
if (!dir) throw new Error('--dir required');
const runs = JSON.parse(fs.readFileSync(path.join(dir, 'runs.json'), 'utf8'));
const f3 = (x) => Number(x).toFixed(3);

const rows = [];
for (const r of runs) {
  const rd = path.join(dir, r.dir);
  const machine = fs.readFileSync(path.join(rd, 'data/machine.txt'), 'utf8');
  const cpu = /^cpu: (.*) \(\d+ logical cores\)$/m.exec(machine)?.[1];
  if (!cpu) throw new Error(`${r.dir}: no cpu line`);
  const lines = fs.readFileSync(path.join(rd, 'summary.csv'), 'utf8').split('\n').map((l) => l.replace(/\r$/, '')).filter(Boolean);
  const head = lines[0].split(',');
  for (const l of lines.slice(1)) {
    const f = l.split(',');
    const o = Object.fromEntries(head.map((h, i) => [h, f[i]]));
    rows.push({ run: r.dir, ci: r.ci, cpu, scenario: o.scenario, scale: o.scale, pair: o.pair, gm: +o.ensemble_gm, lo: +o.boot_lo, hi: +o.boot_hi, smin: +o.seed_min, smed: +o.seed_median, smax: +o.seed_max, f103: +o.frac_seed_gt1p03, loss: o.loss === 'LOSS' });
  }
}
const primary = rows.filter((r) => r.pair === 'sefer/mi');
for (const r of primary) {
  const expect = r.gm > 1.03 && r.lo > 1;
  if (expect !== r.loss) throw new Error(`${r.run} ${r.scenario} ${r.scale}: loss flag ${r.loss} != rule ${expect}`);
}
const scaleOrder = (s) => +s;
primary.sort((a, b) => a.scenario.localeCompare(b.scenario) || scaleOrder(b.scale) - scaleOrder(a.scale) || a.cpu.localeCompare(b.cpu) || a.run.localeCompare(b.run));

const out = [];
out.push('All figures are derived by `p322_summary.mjs` from the committed per-run records; ratios are Sefer / mimalloc time per operation, ensembles are geometric means over 16 odd seeds (six paired repetitions per seed) with a seed-cluster bootstrap 95% interval; a cell is a LOSS iff the point is above 1.03 and the lower bound above 1.', '');
out.push('Loss board, `sefer` / `mi`:', '');
out.push('| scenario | scale | host | run | ensemble [95%] | seeds min / median / max | seeds above 1.03 | result |');
out.push('|---|---|---|---|---:|---|---:|---|');
for (const r of primary) out.push(`| ${r.scenario} | ${r.scale} | ${r.cpu} | ${r.run} | ${f3(r.gm)} [${f3(r.lo)}; ${f3(r.hi)}] | ${f3(r.smin)} / ${f3(r.smed)} / ${f3(r.smax)} | ${(r.f103 * 16).toFixed(0)} of 16 | ${r.loss ? 'LOSS' : 'no loss'} |`);
const nLoss = primary.filter((r) => r.loss).length;
const byScale = (s) => primary.filter((r) => r.scale === s);
const lossAt = (s) => byScale(s).filter((r) => r.loss).length;
const seedShare = () => {
  const losses = primary.filter((r) => r.loss);
  const full = losses.filter((r) => r.f103 === 1).length;
  if (full === losses.length) return 'In every LOSS ensemble the share of seeds above 1.03 is all 16 of 16.';
  const low = Math.min(...losses.map((r) => Math.round(r.f103 * 16)));
  return `In ${full} of ${losses.length} LOSS ensembles the share of seeds above 1.03 is 16 of 16; the lowest share in a loss is ${low} of 16.`;
};
out.push('', `Ensembles: ${primary.length}; LOSS ${nLoss}; at scale 1.0: ${lossAt('1.0')} of ${byScale('1.0').length}; at scale 0.25: ${lossAt('0.25')} of ${byScale('0.25').length}. ${seedShare()}`);
out.push('', 'Context, the same cells against `System` (below 1: faster than the system allocator):', '');
out.push('| scenario | scale | host | run | sefer / sys | mi / sys |');
out.push('|---|---|---|---|---:|---:|');
for (const r of primary) {
  const s = rows.find((x) => x.run === r.run && x.scenario === r.scenario && x.scale === r.scale && x.pair === 'sefer/sys');
  const m = rows.find((x) => x.run === r.run && x.scenario === r.scenario && x.scale === r.scale && x.pair === 'mi/sys');
  out.push(`| ${r.scenario} | ${r.scale} | ${r.cpu} | ${r.run} | ${f3(s.gm)} | ${f3(m.gm)} |`);
}
const md = out.join('\n') + '\n';

const csv = ['run,ci_run,host,scenario,scale,pair,ensemble,boot_lo,boot_hi,seed_min,seed_median,seed_max,frac_seeds_gt_1p03,loss'];
for (const r of rows) csv.push([r.run, r.ci, `"${r.cpu}"`, r.scenario, r.scale, r.pair, r.gm, r.lo, r.hi, r.smin, r.smed, r.smax, r.f103, r.loss].join(','));
const csvText = csv.join('\n') + '\n';

const check = opt('--check');
if (check) {
  const wantMd = fs.readFileSync(path.join(check, 'p322_summary_all.md'), 'utf8').replace(/\r\n/g, '\n');
  const wantCsv = fs.readFileSync(path.join(check, 'p322_summary_all.csv'), 'utf8').replace(/\r\n/g, '\n');
  if (wantMd !== md) throw new Error('p322_summary_all.md differs from the regenerated table');
  if (wantCsv !== csvText) throw new Error('p322_summary_all.csv differs from the regenerated table');
  console.log('p322_summary: check ok');
} else {
  if (opt('--md')) fs.writeFileSync(opt('--md'), md);
  if (opt('--csv')) fs.writeFileSync(opt('--csv'), csvText);
  console.log(md);
}
