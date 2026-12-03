#!/usr/bin/env node
// P284 run 3 reducer: owner phase of the RP2 judge with and without transparent huge pages, clean Sefer against mimalloc.
// Input: raw.jsonl, one object per process: {label, rep, launch_order, cell_id, rec (judge record), ext (stderr probe line)}.
// Labels: sefer, mi (machine default THP), sefer_off, mi_off (prctl PR_SET_THP_DISABLE before any allocation).
// Usage: node thp_report.mjs <raw.jsonl> <out dir>. Writes report.md and summary.csv; every printed ratio is derived here and asserted.
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';

const [file, out] = process.argv.slice(2);
assert(file && out, 'usage: thp_report.mjs <raw.jsonl> <out dir>');
fs.mkdirSync(out, { recursive: true });
const rows = fs.readFileSync(file, 'utf8').split('\n').filter((l) => l.trim()).map((l) => JSON.parse(l));
const LABELS = ['sefer', 'mi', 'sefer_off', 'mi_off'];
const T95 = { 1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228 };

for (const r of rows) {
  assert(LABELS.includes(r.label), `label ${r.label}`);
  assert.equal(r.rec.schema, 'rp2_owner_phase_judge');
  assert.equal(r.rec.arm, r.label.startsWith('sefer') ? 'sefer' : 'mimalloc', `${r.label}: arm`);
  assert.equal(r.rec.mode, 'total');
  assert.equal(r.cell_id, `total_S${r.rec.S}_B${r.rec.block_size}`);
  assert.equal(r.rec.input_checksum, r.rec.output_checksum, 'workload checksum');
  assert.equal(r.ext.thp_off, r.label.endsWith('_off'), `${r.label}: thp_off flag`);
}
const cells = [...new Set(rows.map((r) => r.cell_id))].sort((a, b) => {
  const k = (c) => c.match(/S(\d+)_B(\d+)/).slice(1).map(Number); const [x, y] = [k(a), k(b)];
  return x[0] * 10000 + x[1] - (y[0] * 10000 + y[1]);
});
const reps = [...new Set(rows.map((r) => r.rep))].sort((a, b) => a - b);
const get = (cell, label, rep) => { const m = rows.filter((r) => r.cell_id === cell && r.label === label && r.rep === rep); assert.equal(m.length, 1, `${cell} ${label} rep ${rep}`); return m[0]; };
for (const c of cells) for (const rep of reps) {
  const seeds = new Set(LABELS.map((l) => get(c, l, rep).rec.seed));
  assert.equal(seeds.size, 1, `${c} rep ${rep}: one seed for all labels`);
}
const med = (a) => { const s = [...a].sort((x, y) => x - y); return s[(s.length - 1) >> 1]; };
const f1 = (x) => x.toFixed(1), f2 = (x) => x.toFixed(2);

// paired geometric mean of numerator/denominator over repetitions, t interval on logs
function paired(cell, num, den, pick) {
  const lr = reps.map((rep) => Math.log(pick(get(cell, num, rep)) / pick(get(cell, den, rep))));
  const n = lr.length, m = lr.reduce((a, b) => a + b, 0) / n;
  const sd = Math.sqrt(lr.reduce((a, b) => a + (b - m) ** 2, 0) / (n - 1));
  const half = T95[n - 1] * sd / Math.sqrt(n);
  return { gm: Math.exp(m), lo: Math.exp(m - half), hi: Math.exp(m + half), n };
}
const ownerNs = (r) => r.rec.owner_phase_total_ns;
const md = [];
const csv = ['cell,metric,label_or_pair,value,lo,hi,reps'];
md.push(`# Owner phase with and without THP (${reps.length} repetitions per cell and label, ${rows.length} processes)\n`);
md.push('## Paired ratios of the owner phase wall time (geometric mean of per-repetition ratios, 95% t interval on the logs)\n');
md.push('| cell | Sefer / mimalloc (THP default) | Sefer / mimalloc (THP off) | Sefer THP default / THP off | mimalloc THP default / THP off |', '|---|---:|---:|---:|---:|');
for (const c of cells) {
  const pairs = [['sefer', 'mi'], ['sefer_off', 'mi_off'], ['sefer', 'sefer_off'], ['mi', 'mi_off']];
  const cs = pairs.map(([a, b]) => { const p = paired(c, a, b, ownerNs); csv.push(`${c},owner_ns_ratio,${a}/${b},${p.gm},${p.lo},${p.hi},${p.n}`); return `${f2(p.gm)} [${f2(p.lo)}; ${f2(p.hi)}]`; });
  md.push(`| ${c} | ${cs.join(' | ')} |`);
}
md.push('');
md.push('## Medians per label (upper-middle median over repetitions)\n');
md.push('| cell | label | owner phase (ms) | user CPU (ms) | system CPU (ms) | minor faults | AnonHugePages before (MiB) | AnonHugePages after (MiB) |', '|---|---|---:|---:|---:|---:|---:|---:|');
for (const c of cells) for (const l of LABELS) {
  const rs = reps.map((rep) => get(c, l, rep));
  const v = {
    ns: med(rs.map(ownerNs)) / 1e6, ut: med(rs.map((r) => r.ext.utime_us_owner)) / 1e3, st: med(rs.map((r) => r.ext.stime_us_owner)) / 1e3,
    flt: med(rs.map((r) => r.ext.minflt_owner)), ahb: med(rs.map((r) => r.ext.anon_huge_kb_before)) / 1024, aha: med(rs.map((r) => r.ext.anon_huge_kb_after)) / 1024,
  };
  md.push(`| ${c} | ${l} | ${f2(v.ns)} | ${f1(v.ut)} | ${f1(v.st)} | ${v.flt} | ${f1(v.ahb)} | ${f1(v.aha)} |`);
  for (const [k, x] of Object.entries(v)) csv.push(`${c},${k},${l},${x},,,${reps.length}`);
}
md.push('');
md.push('User and system CPU are `getrusage(RUSAGE_SELF)` differences around the owner phase. Their sum follows the phase time; on a kernel with tick-based accounting (the machine record of the run lists `CLK_TCK`) the split between the two is sampled per tick and is not a phase-local measurement. The split is listed for completeness and is not used for any conclusion of the report.\n');
fs.writeFileSync(path.join(out, 'report.md'), md.join('\n') + '\n');
fs.writeFileSync(path.join(out, 'summary.csv'), csv.join('\n') + '\n');
console.log(`processes=${rows.length} cells=${cells.length} reps=${reps.length} -> ${out}/report.md, summary.csv`);
