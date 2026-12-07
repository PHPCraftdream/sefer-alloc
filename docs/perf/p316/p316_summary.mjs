// P316 cross-run summary: derives the time, resident-set and criteria tables from the committed per-run records.
// Usage: node p316_summary.mjs --dir <docs/perf/p316> [--md <file>] [--csv <file>] [--check <dir>]
// Inputs per run directory runN/: data/machine.txt, p316_summary.csv (written by p316_reducer.py); runs.json lists the runs.
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const opt = (k) => { const i = args.indexOf(k); return i < 0 ? null : args[i + 1]; };
const dir = opt('--dir');
if (!dir) throw new Error('--dir required');
const runs = JSON.parse(fs.readFileSync(path.join(dir, 'runs.json'), 'utf8'));
const MODES = ['madvise', 'always'];
const TARGETS = ['wild', 'phase', 'large'];
const CONTROLS = ['grow64', 'growmix'];
const ARMS = ['sefer_thp2', 'sefer_thp4'];
// preregistered in docs/research/316_thp_min_cost_judge.md section 3
const TIME_GM_MAX = 0.80; const RSS_RATIO_MAX = 1.10; const RSS_DELTA_MAX_MIB = 64;
const MIB = 1048576;

function load(r) {
  const rd = path.join(dir, r.dir);
  const machine = fs.readFileSync(path.join(rd, 'data/machine.txt'), 'utf8');
  const cpu = /^CPU: (.*)$/m.exec(machine)?.[1];
  if (!cpu) throw new Error(`${r.dir}: no CPU line`);
  const time = {}; const rss = {}; const med = {};
  for (const l of fs.readFileSync(path.join(rd, 'p316_summary.csv'), 'utf8').split('\n')) {
    if (!/^(time_ratio|rss_ratio|median),/.test(l)) continue;
    const f = l.replace(/\r$/, '').split(',');
    if (f[0] === 'time_ratio') time[`${f[1]}|${f[2]}|${f[3]}|${f[4]}`] = { gm: +f[6], lo: +f[7], hi: +f[8] };
    else if (f[0] === 'rss_ratio') rss[`${f[1]}|${f[2]}|${f[3]}|${f[4]}`] = +f[6];
    else med[`${f[1]}|${f[2]}|${f[3]}|${f[5]}`] = +f[6];
  }
  const cls = /AMD/i.test(cpu) ? 'AMD' : /INTEL/i.test(cpu) ? 'Intel' : 'other';
  return { ...r, cpu, cls, time, rss, med };
}
const data = runs.map(load);

const f3 = (x) => x.toFixed(3);
const mib = (b) => Math.round(b / MIB);
const out = [];
out.push('All figures are derived by `p316_summary.mjs` from the committed per-run records; ratios are geometric means of eight paired repetitions with a 95% interval, below 1 the first named arm is faster; resident sets are medians of the eight runs in MiB.', '');

out.push('Time per operation, `sefer_thp2` / `sefer` and `sefer_thp4` / `sefer` (the lowered minimum against the shipped 8 MiB):', '');
out.push('| host | THP | scenario | thp2 / sefer | thp4 / sefer |');
out.push('|---|---|---|---:|---:|');
for (const d of data) for (const mode of MODES) for (const sc of [...TARGETS, ...CONTROLS]) {
  const a = d.time[`${mode}|${sc}|sefer_thp2|sefer`]; const b = d.time[`${mode}|${sc}|sefer_thp4|sefer`];
  out.push(`| ${d.cpu} | ${mode} | ${sc} | ${f3(a.gm)} [${f3(a.lo)}; ${f3(a.hi)}] | ${f3(b.gm)} [${f3(b.lo)}; ${f3(b.hi)}] |`);
}

out.push('', 'Peak resident set, `sefer` against the two lowered-minimum arms (MiB, ratio to `sefer` in brackets) and `mi`:', '');
out.push('| host | THP | scenario | sefer | thp2 | thp4 | mi | AnonHugePages at the peak sefer / thp2 / thp4 / mi |');
out.push('|---|---|---|---:|---:|---:|---:|---|');
for (const d of data) for (const mode of MODES) for (const sc of [...TARGETS, ...CONTROLS]) {
  const p = (arm) => d.med[`${mode}|${sc}|${arm}|peak_rss`];
  const an = (arm) => mib(d.med[`${mode}|${sc}|${arm}|anon_huge_peak`]);
  out.push(`| ${d.cpu} | ${mode} | ${sc} | ${mib(p('sefer'))} | ${mib(p('sefer_thp2'))} (${(p('sefer_thp2') / p('sefer')).toFixed(2)}) | ${mib(p('sefer_thp4'))} (${(p('sefer_thp4') / p('sefer')).toFixed(2)}) | ${mib(p('mi'))} | ${an('sefer')} / ${an('sefer_thp2')} / ${an('sefer_thp4')} / ${an('mi')} |`);
}

out.push('', `Preregistered criteria (candidate GO needs, in every target scenario: time ratio at most ${TIME_GM_MAX} with the upper interval bound below 1, and peak resident set growth at most ${RSS_RATIO_MAX} of \`sefer\` and at most ${RSS_DELTA_MAX_MIB} MiB absolute):`, '');
out.push('| host | THP | scenario | arm | time ratio | time criterion | peak RSS delta (MiB) | peak RSS ratio | memory criterion | cell |');
out.push('|---|---|---|---|---:|---|---:|---:|---|---|');
const verdicts = [];
for (const d of data) for (const mode of MODES) for (const sc of TARGETS) for (const arm of ARMS) {
  const t = d.time[`${mode}|${sc}|${arm}|sefer`];
  const base = d.med[`${mode}|${sc}|sefer|peak_rss`]; const cur = d.med[`${mode}|${sc}|${arm}|peak_rss`];
  const timeOk = t.gm <= TIME_GM_MAX && t.hi < 1;
  const ratio = cur / base; const delta = (cur - base) / MIB;
  const memOk = ratio <= RSS_RATIO_MAX && delta <= RSS_DELTA_MAX_MIB;
  const cell = timeOk && memOk ? 'pass' : 'REJECT';
  verdicts.push({ d: d.cpu, mode, sc, arm, timeOk, memOk, cell });
  out.push(`| ${d.cpu} | ${mode} | ${sc} | ${arm} | ${f3(t.gm)} [${f3(t.lo)}; ${f3(t.hi)}] | ${timeOk ? 'met' : 'not met'} | ${delta.toFixed(0)} | ${ratio.toFixed(2)} | ${memOk ? 'met' : 'not met'} | ${cell} |`);
}
const nPass = verdicts.filter((v) => v.cell === 'pass').length;
const nTime = verdicts.filter((v) => v.timeOk).length;
const nMem = verdicts.filter((v) => !v.memOk).length;
out.push('', `Cells: ${verdicts.length}; time criterion met in ${nTime}; memory criterion violated in ${nMem}; passing cells ${nPass}. Candidate GO needs every cell to pass: ${nPass === verdicts.length ? 'GO' : 'REJECT'}.`);
const md = out.join('\n') + '\n';

const csv = ['host,class,mode,scenario,arm,time_gm,time_lo,time_hi,peak_rss_sefer_b,peak_rss_arm_b,time_criterion,memory_criterion,cell'];
for (const d of data) for (const mode of MODES) for (const sc of TARGETS) for (const arm of ARMS) {
  const t = d.time[`${mode}|${sc}|${arm}|sefer`]; const v = verdicts.find((x) => x.d === d.cpu && x.mode === mode && x.sc === sc && x.arm === arm);
  csv.push([`"${d.cpu}"`, d.cls, mode, sc, arm, t.gm, t.lo, t.hi, d.med[`${mode}|${sc}|sefer|peak_rss`], d.med[`${mode}|${sc}|${arm}|peak_rss`], v.timeOk, v.memOk, v.cell].join(','));
}
const csvText = csv.join('\n') + '\n';

const check = opt('--check');
if (check) {
  const wantMd = fs.readFileSync(path.join(check, 'p316_summary_all.md'), 'utf8').replace(/\r\n/g, '\n');
  const wantCsv = fs.readFileSync(path.join(check, 'p316_summary_all.csv'), 'utf8').replace(/\r\n/g, '\n');
  if (wantMd !== md) throw new Error('p316_summary_all.md differs from the regenerated table');
  if (wantCsv !== csvText) throw new Error('p316_summary_all.csv differs from the regenerated table');
  console.log('p316_summary: check ok');
} else {
  if (opt('--md')) fs.writeFileSync(opt('--md'), md);
  if (opt('--csv')) fs.writeFileSync(opt('--csv'), csvText);
  console.log(md);
}
