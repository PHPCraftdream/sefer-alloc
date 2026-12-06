// P318 cross-run summary: derives the host table and the cell table from the committed per-run records.
// Usage: node p318_summary.mjs --dir <docs/perf/p318> [--md <file>] [--csv <file>] [--check <dir>]
// Inputs per run directory runN/: data/machine.txt, data/p313_raw.jsonl.gz, p318_summary.csv (written by p318_reducer.py);
// runs.json lists the runs (dir, CI run id, host label).
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const args = process.argv.slice(2);
const opt = (k) => { const i = args.indexOf(k); return i < 0 ? null : args[i + 1]; };
const dir = opt('--dir');
if (!dir) throw new Error('--dir required');
const runs = JSON.parse(fs.readFileSync(path.join(dir, 'runs.json'), 'utf8'));
const AMD_THRESHOLD = 0.7;
const STEPS = 32;

const med = (xs) => { const t = [...xs].sort((a, b) => a - b); const n = t.length; return n % 2 ? t[(n - 1) / 2] : (t[n / 2 - 1] + t[n / 2]) / 2; };
const num = (s) => (s === '' || s === undefined ? null : Number(s));

function parseCsv(text) {
  const lines = text.split('\n').map((l) => l.replace(/\r$/, '')).filter((l) => l.length);
  const cells = []; const metrics = {};
  let mode = 'cells';
  for (const l of lines) {
    if (l === 'metric,value') { mode = 'metrics'; continue; }
    if (l.startsWith('cell,')) continue;
    const f = l.split(',');
    if (mode === 'cells') cells.push({ cell: f[0], pages: +f[1], touches: +f[2], accepted: +f[3], rejected: +f[4], med_total: num(f[5]), med_cycle: num(f[6]), minflt: +f[7], majflt: +f[8] });
    else metrics[f[0]] = f.slice(1).join(',');
  }
  return { cells, metrics };
}

function chainMedians(file) {
  const out = { cold: { sefer: [], mi: [] }, warm: { sefer: [], mi: [] } };
  for (const line of zlib.gunzipSync(fs.readFileSync(file)).toString('utf8').split('\n')) {
    if (!line.trim()) continue;
    const r = JSON.parse(line);
    if (r.cell !== 'realloc-x1p25-1mib-copied' && r.cell !== 'realloc-x1p25-1mib-copied-warm') continue;
    const k = r.cell.endsWith('warm') ? 'warm' : 'cold';
    out[k][r.arm].push(r.data.ns_per_op * STEPS);
  }
  for (const k of ['cold', 'warm']) for (const a of ['sefer', 'mi']) { if (out[k][a].length !== 9) throw new Error(`${file}: ${k} ${a} has ${out[k][a].length} records, want 9`); }
  return { cold: { sefer: med(out.cold.sefer), mi: med(out.cold.mi) }, warm: { sefer: med(out.warm.sefer), mi: med(out.warm.mi) } };
}

const rows = runs.map((r) => {
  const rd = path.join(dir, r.dir);
  const machine = fs.readFileSync(path.join(rd, 'data/machine.txt'), 'utf8');
  const cpu = /^cpu: (.*) \(\d+ logical cores\)$/m.exec(machine)?.[1];
  if (!cpu) throw new Error(`${r.dir}: no cpu line`);
  const { cells, metrics } = parseCsv(fs.readFileSync(path.join(rd, 'p318_summary.csv'), 'utf8'));
  const get = (c) => cells.find((x) => x.cell === c);
  const a = +metrics.a_minus_c_ns_full_cycle; const b = +metrics.b_minus_c_ns_full_cycle;
  const coldGap = +metrics.p313_gap_cold_ns; const warmGap = +metrics.p313_gap_warm_ns;
  const chains = chainMedians(path.join(rd, 'data/p313_raw.jsonl.gz'));
  const cls = /AMD/i.test(cpu) ? 'AMD' : /INTEL/i.test(cpu) ? 'Intel' : 'other';
  if (metrics.host_class !== cls) throw new Error(`${r.dir}: reducer host class ${metrics.host_class} != ${cls}`);
  const small = get('small143'); const resSmall = get('resident143'); const huge = get('huge1'); const resHuge = get('resident_huge1');
  if (Math.abs((small.med_total - resSmall.med_total) - a) > 1e-6) throw new Error(`${r.dir}: a_minus_c mismatch`);
  if (Math.abs((huge.med_total - resHuge.med_total) - b) > 1e-6) throw new Error(`${r.dir}: b_minus_c mismatch`);
  let met;
  if (cls === 'AMD') met = a >= AMD_THRESHOLD * coldGap; else if (cls === 'Intel') met = b > a; else met = null;
  const reducerMet = metrics.hypothesis1_met;
  if (reducerMet !== '' && String(met) !== reducerMet.toLowerCase()) throw new Error(`${r.dir}: rule outcome ${met} != reducer ${reducerMet}`);
  return { ...r, cpu, cls, cells, a, b, coldGap, warmGap, chains, met, perFault: a / 143, small, huge, resSmall, resHuge };
});

const f0 = (x) => Math.round(x).toLocaleString('en-US').replace(/,/g, ' ');
const f1 = (x) => x.toFixed(1);
const f2 = (x) => x.toFixed(2);
const out = [];
out.push('All figures are derived by `p318_summary.mjs` from the committed per-run records; times are medians in ns, gaps are `sefer - mi` per 32-step chain (paired per repetition, mean over nine).', '');
out.push('Host table:', '');
out.push('| run | CI run | host | cold gap sefer-mi (ns) | warm gap (ns) | a-c: 143 first touches (ns) | a-c per touch (ns) | b-c: one huge-page first touch (ns) | a-c / cold gap | rule outcome |');
out.push('|---|---|---|---:|---:|---:|---:|---:|---:|---|');
for (const r of rows) {
  const ratio = r.coldGap > 0 ? f2(r.a / r.coldGap) : 'n/a (gap below 0)';
  const rule = r.cls === 'AMD' ? `${r.met ? 'MET' : 'NOT met'} (a-c >= ${AMD_THRESHOLD} x gap = ${f0(AMD_THRESHOLD * r.coldGap)})` : `${r.met ? 'MET' : 'NOT met'} (b-c > a-c)`;
  out.push(`| ${r.dir} | ${r.ci} | ${r.cpu} | ${f0(r.coldGap)} | ${f0(r.warmGap)} | ${f0(r.a)} | ${f0(r.perFault)} | ${f0(r.b)} | ${ratio} | ${r.cls}: ${rule} |`);
}
out.push('', 'Chain time of the two arms in the same job (x1.25 chain, 32 steps, median of 9 launches, ns per chain):', '');
out.push('| run | host | sefer cold | mi cold | sefer warm | mi warm | a-c as share of the sefer cold chain | calc: sefer cold chain with one huge-page first touch instead of the 143 small ones (cold - a-c + b-c) | calc ratio to mi cold |');
out.push('|---|---|---:|---:|---:|---:|---:|---:|---:|');
for (const r of rows) out.push(`| ${r.dir} | ${r.cpu} | ${f0(r.chains.cold.sefer)} | ${f0(r.chains.cold.mi)} | ${f0(r.chains.warm.sefer)} | ${f0(r.chains.warm.mi)} | ${f2(r.a / r.chains.cold.sefer)} | ${f0(r.chains.cold.sefer - r.a + r.b)} | ${f2((r.chains.cold.sefer - r.a + r.b) / r.chains.cold.mi)} |`);
out.push('', 'Probe cells, median full timed cycle (ns) and minor faults (median), nine repetitions each:', '');
out.push('| run | small143 ns / faults | huge1 ns / faults | resident143 ns / faults | resident_huge1 ns / faults |');
out.push('|---|---|---|---|---|');
for (const r of rows) out.push(`| ${r.dir} | ${f0(r.small.med_total)} / ${r.small.minflt} | ${f0(r.huge.med_total)} / ${r.huge.minflt} | ${f0(r.resSmall.med_total)} / ${r.resSmall.minflt} | ${f0(r.resHuge.med_total)} / ${r.resHuge.minflt} |`);
const md = out.join('\n') + '\n';

const csv = ['run,ci_run,host,class,cold_gap_ns,warm_gap_ns,a_minus_c_ns,a_minus_c_per_touch_ns,b_minus_c_ns,sefer_cold_chain_ns,mi_cold_chain_ns,sefer_warm_chain_ns,mi_warm_chain_ns,rule_met'];
for (const r of rows) csv.push([r.dir, r.ci, `"${r.cpu}"`, r.cls, f1(r.coldGap), f1(r.warmGap), f1(r.a), f1(r.perFault), f1(r.b), f1(r.chains.cold.sefer), f1(r.chains.cold.mi), f1(r.chains.warm.sefer), f1(r.chains.warm.mi), r.met].join(','));
const csvText = csv.join('\n') + '\n';

const mdFile = opt('--md'); const csvFile = opt('--csv'); const check = opt('--check');
if (check) {
  const wantMd = fs.readFileSync(path.join(check, 'p318_summary.md'), 'utf8').replace(/\r\n/g, '\n');
  const wantCsv = fs.readFileSync(path.join(check, 'p318_summary.csv'), 'utf8').replace(/\r\n/g, '\n');
  if (wantMd !== md) throw new Error('p318_summary.md differs from the regenerated table');
  if (wantCsv !== csvText) throw new Error('p318_summary.csv differs from the regenerated table');
  console.log('p318_summary: check ok');
} else {
  if (mdFile) fs.writeFileSync(mdFile, md);
  if (csvFile) fs.writeFileSync(csvFile, csvText);
  console.log(md);
}
