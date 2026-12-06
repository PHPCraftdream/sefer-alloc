#!/usr/bin/env node
// P314 cross-run summary: derives side-by-side tables from the three per-run reports (p314_report.md of run1..run3), cargo-free.
// usage: node p314_summary.mjs --dir <docs/perf/p314> [--md out.md --csv out.csv | --check <dir>]
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const RUNS = ['run1', 'run2', 'run3'];
const argv = process.argv.slice(2);
const arg = (n) => { const i = argv.indexOf(n); return i < 0 ? null : argv[i + 1]; };
const dir = arg('--dir');
assert(dir, 'usage: --dir <dir> [--md out.md --csv out.csv | --check <dir>]');

const cells = (line) => line.split('|').slice(1, -1).map((s) => s.trim());
function parse(run) {
  const text = fs.readFileSync(path.join(dir, run, 'p314_report.md'), 'utf8');
  const lines = text.split('\n');
  const cpu = /CPU: ([^,]+?) \(/.exec(text)?.[1];
  assert(cpu, `${run}: CPU line`);
  const probe = new Map(); const gate = new Map(); const phase = new Map();
  let section = '';
  for (const l of lines) {
    if (l.startsWith('| cell | ops |')) section = 'probe';
    else if (l.startsWith('| cell | phase |')) section = 'phase';
    else if (l.startsWith('| gate cell |')) section = 'gate';
    else if (!l.startsWith('|')) { if (l.trim() === '') section = section === 'probe' || section === 'phase' || section === 'gate' ? section : ''; continue; }
    if (/^\|[-|:\s]+\|$/.test(l)) continue;
    const c = cells(l);
    if (section === 'probe' && !l.startsWith('| cell')) probe.set(c[0], c[5]);
    if (section === 'gate' && !l.startsWith('| gate cell')) gate.set(c[0], c[3]);
    if (section === 'phase' && !l.startsWith('| cell') && c[2] !== undefined) phase.set(`${c[0]}|${c[1]}`, c);
  }
  const cross = /paired gate\/probe ratio[^:]*: ([0-9.]+ \[[0-9.]+; [0-9.]+\])/.exec(text)?.[1];
  assert(cross, `${run}: cross-check ratio`);
  assert(probe.size === 6 && gate.size === 12, `${run}: table sizes ${probe.size}/${gate.size}`);
  return { cpu, probe, gate, phase, cross };
}
const data = RUNS.map(parse);
const head = (title) => [`| ${title} | ${RUNS.map((r, i) => `${r} (${data[i].cpu})`).join(' | ')} |`, `|---|${RUNS.map(() => '---:').join('|')}|`];

function build() {
  const md = [];
  const csv = ['table,row,run,cpu,value'];
  const add = (table, row, vals) => {
    md.push(`| ${row} | ${vals.join(' | ')} |`);
    vals.forEach((v, i) => csv.push(`${table},"${row}",${RUNS[i]},"${data[i].cpu}","${v}"`));
  };
  md.push('Probe cells, time ratio Sefer / mimalloc, geometric mean [95% CI] (below 1: Sefer faster):', '', ...head('probe cell'));
  for (const k of data[0].probe.keys()) add('probe_ratio', k, data.map((d) => d.probe.get(k)));
  md.push('', 'Realloc gate on the same host, time ratio Sefer / mimalloc per chain:', '', ...head('gate cell'));
  for (const k of data[0].gate.keys()) add('gate_ratio', k, data.map((d) => d.gate.get(k)));
  md.push('', 'Cross-check, paired gate/probe ratio of the x2 4 MiB copied chain (probe warm cell), geometric mean [95% CI]:', '', ...head('quantity'));
  add('cross_check', 'gate / probe-warm, x2 4 MiB copied', data.map((d) => d.cross));
  md.push('', 'Timed-phase minor faults and `AnonHugePages` at the end of the phase (KiB), Sefer / mimalloc:', '', ...head('cell, phase, quantity'));
  for (const [cell, ph] of [['z1m-warm', 'setup'], ['z1m-warm', 'timed'], ['z1m-fresh', 'timed'], ['realloc-x2-4mib-copied-warm', 'timed']]) {
    const rows = data.map((d) => { const c = d.phase.get(`${cell}|${ph}`); assert(c, `phase row ${cell}|${ph}`); return c; });
    add('phase_minflt', `${cell}, ${ph}, minor faults`, rows.map((c) => c[2]));
    add('phase_anon_huge_end', `${cell}, ${ph}, AnonHugePages end`, rows.map((c) => c[7]));
  }
  return { md: md.join('\n') + '\n', csv: csv.join('\n') + '\n' };
}

const { md, csv } = build();
if (argv.includes('--check')) {
  const cd = arg('--check');
  for (const [name, gen] of [['p314_summary.md', md], ['p314_summary.csv', csv]]) {
    assert(Buffer.from(gen).equals(fs.readFileSync(path.join(cd, name))), `--check: ${name} differs byte-for-byte`);
    console.log(`ok: ${name} byte-identical`);
  }
} else {
  if (argv.includes('--md')) fs.writeFileSync(arg('--md'), md);
  if (argv.includes('--csv')) fs.writeFileSync(arg('--csv'), csv);
  console.log(md);
}
