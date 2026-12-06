#!/usr/bin/env node
// P315 cross-run summary: side-by-side tables from the per-run reports (p315_report.md) and, for the advised bytes, from the raw
// records of each run (data/raw.jsonl.gz). Cargo-free.
// usage: node p315_summary.mjs --dir <docs/perf/p315> [--md out.md --csv out.csv | --check <dir>]
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const RUNS = ['run1', 'run2', 'run3'];
const argv = process.argv.slice(2);
const arg = (n) => { const i = argv.indexOf(n); return i < 0 ? null : argv[i + 1]; };
const dir = arg('--dir');
assert(dir, 'usage: --dir <dir> [--md out.md --csv out.csv | --check <dir>]');

const cells = (line) => line.split('|').slice(1, -1).map((s) => s.trim());
function parse(run) {
  const text = fs.readFileSync(path.join(dir, run, 'p315_report.md'), 'utf8');
  const cpu = /CPU: ([^,]+?) \(/.exec(text)?.[1];
  assert(cpu, `${run}: CPU line`);
  const thpMi = new Map(); const thpSefer = new Map(); const phase = new Map();
  let section = '';
  for (const l of text.split('\n')) {
    if (l.startsWith('| cell | ops |')) section = 'probe';
    else if (l.startsWith('| cell | phase |')) section = 'phase';
    else if (!l.startsWith('|')) continue;
    if (/^\|[-|:\s]+\|$/.test(l)) continue;
    const c = cells(l);
    if (section === 'probe' && c[0] !== 'cell') { thpMi.set(c[0], c[6]); thpSefer.set(c[0], c[7]); }
    if (section === 'phase' && c[0] !== 'cell') phase.set(`${c[0]}|${c[1]}`, c);
  }
  assert(thpMi.size === 6, `${run}: probe table size ${thpMi.size}`);
  const raw = zlib.gunzipSync(fs.readFileSync(path.join(dir, run, 'data', 'raw.jsonl.gz'))).toString('utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
  const adv = new Map(); const chg = new Map();
  for (const r of raw) {
    const d = r.data ?? JSON.parse(r.stdout);
    if (d.arm !== 'sefer-thp') continue;
    for (const [m, k, v] of [[adv, d.cell, d.thp_config.advised_bytes_delta], [chg, d.cell, d.thp_config.charged_bytes_delta]]) {
      if (!m.has(k)) m.set(k, new Set());
      m.get(k).add(v);
    }
  }
  return { cpu, thpMi, thpSefer, phase, adv, chg };
}
const data = RUNS.map(parse);
const head = (title) => [`| ${title} | ${RUNS.map((r, i) => `${r} (${data[i].cpu})`).join(' | ')} |`, `|---|${RUNS.map(() => '---:').join('|')}|`];

const md = []; const csv = ['table,row,run,cpu,value'];
const add = (table, row, vals) => {
  md.push(`| ${row} | ${vals.join(' | ')} |`);
  vals.forEach((v, i) => csv.push(`${table},"${row}",${RUNS[i]},"${data[i].cpu}","${v}"`));
};
md.push('Time ratio sefer-thp / sefer (default configuration), geometric mean [95% CI] (below 1: the THP arm is faster):', '', ...head('cell'));
for (const k of data[0].thpSefer.keys()) add('thp_over_sefer', k, data.map((d) => d.thpSefer.get(k)));
md.push('', 'Time ratio sefer-thp / mimalloc, geometric mean [95% CI]:', '', ...head('cell'));
for (const k of data[0].thpMi.keys()) add('thp_over_mi', k, data.map((d) => d.thpMi.get(k)));
md.push('', 'Mechanism evidence, sefer-thp launches: distinct values of `advised_bytes_delta` and `charged_bytes_delta` per cell (bytes):', '', ...head('cell'));
for (const k of data[0].thpMi.keys()) {
  add('advised_bytes', k, data.map((d) => [...d.adv.get(k)].sort((a, b) => a - b).join(',')));
}
for (const k of data[0].thpMi.keys()) {
  add('charged_bytes', `${k} (charged)`, data.map((d) => [...d.chg.get(k)].sort((a, b) => a - b).join(',')));
}
md.push('', 'Timed phase, Sefer default / sefer-thp / mimalloc: minor faults, resident-set delta (KiB) and `AnonHugePages` at the end of the phase (KiB):', '', ...head('cell, quantity'));
for (const cell of ['z1m-warm', 'z1m-fresh', 'realloc-x2-4mib-copied', 'realloc-x2-4mib-copied-warm']) {
  const rows = data.map((d) => { const c = d.phase.get(`${cell}|timed`); assert(c, `phase row ${cell}`); return c; });
  add('timed_minflt', `${cell}, minor faults`, rows.map((c) => c[2]));
  add('timed_rss_delta', `${cell}, RSS delta KiB`, rows.map((c) => c[4]));
  add('timed_anon_huge_end', `${cell}, AnonHugePages end KiB`, rows.map((c) => c[6]));
}
const out = { md: md.join('\n') + '\n', csv: csv.join('\n') + '\n' };
if (argv.includes('--check')) {
  const cd = arg('--check');
  for (const [name, gen] of [['p315_summary.md', out.md], ['p315_summary.csv', out.csv]]) {
    assert(Buffer.from(gen).equals(fs.readFileSync(path.join(cd, name))), `--check: ${name} differs byte-for-byte`);
    console.log(`ok: ${name} byte-identical`);
  }
} else {
  if (argv.includes('--md')) fs.writeFileSync(arg('--md'), out.md);
  if (argv.includes('--csv')) fs.writeFileSync(arg('--csv'), out.csv);
  console.log(out.md);
}
