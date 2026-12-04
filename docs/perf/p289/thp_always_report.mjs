#!/usr/bin/env node
// P289: attribution of the THP=always regression of the G1 scenarios `wild` and `phase` (clean Sefer against mimalloc) from per-run judge records
// and per-mapping /proc/self/smaps snapshots taken at the largest AnonHugePages peak (two runs per cell, system THP `always` and `madvise`).
// usage: node docs/perf/p289/thp_always_report.mjs [--csv <out.csv>] [--check <report.md>]
import fs from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const here = dirname(fileURLToPath(import.meta.url));
const MiB = 1048576;
const SCEN = ['wild', 'phase'], ARMS = ['sefer', 'mi'], MODES = ['always', 'madvise'];
const med = (a) => { const s = [...a].sort((x, y) => x - y); const n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };
const f2 = (x) => x.toFixed(2), f0 = (x) => x.toFixed(0);

function load(mode, sc, arm, rep) {
  const tag = `${mode}_${sc}_${arm}_r${rep}`;
  const rec = JSON.parse(fs.readFileSync(join(here, `rec_${tag}.json`), 'utf8'));
  assert.equal(rec.scenario, sc); assert.equal(rec.arm, arm);
  const txt = gunzipSync(fs.readFileSync(join(here, `smaps_${tag}.txt.gz`))).toString();
  const vmas = [];
  let cur = null;
  for (const l of txt.split('\n')) {
    const h = /^([0-9a-f]+)-([0-9a-f]+) (\S+) (\S+) (\S+) (\d+)\s*(.*)$/.exec(l);
    if (h) { cur = { name: h[7] || '', size: 0, rss: 0, huge: 0 }; vmas.push(cur); continue; }
    const m = /^(Size|Rss|AnonHugePages):\s+(\d+) kB/.exec(l);
    if (m && cur) cur[{ Size: 'size', Rss: 'rss', AnonHugePages: 'huge' }[m[1]]] = Number(m[2]) * 1024;
  }
  const huge = vmas.reduce((a, v) => a + v.huge, 0);
  // the snapshot is the one of the largest peak: its AnonHugePages is the record's anon_huge_peak (to the kB)
  assert(Math.abs(huge - rec.anon_huge_peak) <= 64 * 1024, `${tag}: smaps AnonHugePages ${huge} vs record ${rec.anon_huge_peak}`);
  return { rec, vmas };
}
const runs = {};
for (const mode of MODES) for (const sc of SCEN) for (const arm of ARMS) runs[`${mode}|${sc}|${arm}`] = [1, 2].map((r) => load(mode, sc, arm, r));
const m = (k, f) => med(runs[k].map((r) => f(r.rec)));

const md = [];
const csv = ['mode,scenario,arm,ns_per_op_median,peak_rss_median_bytes,anon_huge_peak_median_bytes,faults_median'];
md.push('| scenario | arm | THP | ns/op (median of 2) | peak RSS (MiB) | AnonHugePages at the peak (MiB) | minor faults |', '|---|---|---|---:|---:|---:|---:|');
for (const sc of SCEN) for (const arm of ARMS) for (const mode of MODES) {
  const k = `${mode}|${sc}|${arm}`;
  const v = [m(k, (r) => r.ns_per_op), m(k, (r) => r.peak_rss), m(k, (r) => r.anon_huge_peak), m(k, (r) => r.faults)];
  md.push(`| ${sc} | ${arm} | ${mode} | ${f2(v[0])} | ${f0(v[1] / MiB)} | ${f0(v[2] / MiB)} | ${f0(v[3])} |`);
  csv.push([mode, sc, arm, ...v].join(','));
}
md.push('');
md.push('| scenario | Sefer peak RSS always / madvise | Sefer peak RSS / mimalloc, THP always | Sefer ns/op always / madvise | Sefer ns/op / mimalloc ns/op, THP always | mimalloc peak RSS always / madvise |', '|---|---:|---:|---:|---:|---:|');
for (const sc of SCEN) {
  const g = (mode, arm, f) => m(`${mode}|${sc}|${arm}`, f);
  const rss = (r) => r.peak_rss, ns = (r) => r.ns_per_op;
  const x = [g('always', 'sefer', rss) / g('madvise', 'sefer', rss), g('always', 'sefer', rss) / g('always', 'mi', rss), g('always', 'sefer', ns) / g('madvise', 'sefer', ns), g('always', 'sefer', ns) / g('always', 'mi', ns), g('always', 'mi', rss) / g('madvise', 'mi', rss)];
  md.push(`| ${sc} | ${f2(x[0])} | ${f2(x[1])} | ${f2(x[2])} | ${f2(x[3])} | ${f2(x[4])} |`);
  csv.push(`ratios,${sc},,${x.map((y) => y.toFixed(4)).join(';')},,,`);
}
md.push('');

// mapping groups: role (named mapping, file, anonymous) and size bucket of the (merged) VMA
const bucket = (s) => (s < 2 * MiB ? '< 2 MiB' : s < 4 * MiB ? '2-4 MiB' : s < 8 * MiB ? '4-8 MiB' : s < 64 * MiB ? '8-64 MiB' : '>= 64 MiB');
const ORDER = ['< 2 MiB', '2-4 MiB', '4-8 MiB', '8-64 MiB', '>= 64 MiB'];
md.push('| scenario | arm | THP | anonymous mappings by size | mappings | Size (MiB) | Rss (MiB) | AnonHugePages (MiB) | Rss / Size |', '|---|---|---|---|---:|---:|---:|---:|---:|');
for (const sc of SCEN) for (const arm of ARMS) for (const mode of MODES) {
  const r1 = runs[`${mode}|${sc}|${arm}`][0];
  for (const b of ORDER) {
    const vs = r1.vmas.filter((v) => !v.name.startsWith('/') && bucket(v.size) === b);
    const t = vs.reduce((a, v) => ({ size: a.size + v.size, rss: a.rss + v.rss, huge: a.huge + v.huge }), { size: 0, rss: 0, huge: 0 });
    if (!vs.length) continue;
    md.push(`| ${sc} | ${arm} | ${mode} | ${b} | ${vs.length} | ${f0(t.size / MiB)} | ${f0(t.rss / MiB)} | ${f0(t.huge / MiB)} | ${t.size ? f2(t.rss / t.size) : '-'} |`);
  }
}
md.push('');

const argv = process.argv.slice(2);
if (argv.includes('--csv')) fs.writeFileSync(argv[argv.indexOf('--csv') + 1], csv.join('\n') + '\n');
if (argv.includes('--check')) {
  const doc = fs.readFileSync(argv[argv.indexOf('--check') + 1], 'utf8').split('\n');
  let at = 0, n = 0;
  for (const r of md.filter((l) => l.startsWith('|'))) {
    const k = doc.indexOf(r, at);
    assert(k >= 0, `table row missing or out of order in the report: ${r.slice(0, 90)}`);
    at = k + 1; n++;
  }
  console.log(`ok: ${n} table rows found verbatim in the report`);
} else {
  console.log(md.join('\n'));
}
