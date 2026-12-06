#!/usr/bin/env node
// P290: paired result of the Large no-THP lever (measurement-branch build `lever` against `base`, and mimalloc), from raw.jsonl of the paired rotation
// (modes always/madvise, scenarios wild/phase/large/grow64/growmix, 5 repetitions, rotated launch order, one seed). Statistics per (mode, scenario):
// per repetition the ratio of ns/op of two arms, geometric mean over the 5 repetitions with a 95% t interval on the logs (4 degrees of freedom);
// peak RSS as the ratio of medians; AnonHugePages at the peak as medians. usage: node docs/perf/p290/lever_report.mjs [--csv <out.csv>] [--check <report.md>]
import fs from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const here = dirname(fileURLToPath(import.meta.url));
const MiB = 1048576, T95_DF4 = 2.776;
const MODES = ['always', 'madvise'], SCEN = ['wild', 'phase', 'large', 'grow64', 'growmix'], LABELS = ['base', 'lever', 'mi'];
const rows = fs.readFileSync(join(here, 'raw.jsonl'), 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
assert.equal(rows.length, 150);
for (const r of rows) {
  assert.equal(r.rec.scenario, r.scenario);
  assert.equal(r.rec.arm, r.label === 'mi' ? 'mi' : 'sefer');
}
const get = (mode, sc, label, rep) => { const m = rows.filter((r) => r.mode === mode && r.scenario === sc && r.label === label && r.rep === rep); assert.equal(m.length, 1, `${mode} ${sc} ${label} ${rep}`); return m[0].rec; };
for (const mode of MODES) for (const sc of SCEN) for (let rep = 1; rep <= 5; rep++) {
  const c = LABELS.map((l) => get(mode, sc, l, rep).checksum);
  assert(c.every((x) => x === c[0]), `${mode} ${sc} ${rep}: checksum must agree between arms`);
}
const med = (a) => { const s = [...a].sort((x, y) => x - y); const n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };
const f2 = (x) => x.toFixed(2), f3 = (x) => x.toFixed(3);
function paired(mode, sc, num, den) {
  const lr = [1, 2, 3, 4, 5].map((rep) => Math.log(get(mode, sc, num, rep).ns_per_op / get(mode, sc, den, rep).ns_per_op));
  const m = lr.reduce((a, b) => a + b, 0) / 5, sd = Math.sqrt(lr.reduce((a, b) => a + (b - m) ** 2, 0) / 4), half = T95_DF4 * sd / Math.sqrt(5);
  return { gm: Math.exp(m), lo: Math.exp(m - half), hi: Math.exp(m + half) };
}
const cell = (p) => `${f3(p.gm)} [${f3(p.lo)}; ${f3(p.hi)}]`;
const med5 = (mode, sc, label, f) => med([1, 2, 3, 4, 5].map((rep) => f(get(mode, sc, label, rep))));

const md = [];
const csv = ['mode,scenario,lever_over_base_gm,lo,hi,base_over_mi_gm,lever_over_mi_gm,rss_base_bytes,rss_lever_bytes,rss_mi_bytes,anon_huge_base_bytes,anon_huge_lever_bytes'];
md.push('| THP | scenario | time ratio lever / base, paired over 5 repetitions [95% interval] | time ratio base / mimalloc | time ratio lever / mimalloc |', '|---|---|---:|---:|---:|');
for (const mode of MODES) for (const sc of SCEN) {
  const a = paired(mode, sc, 'lever', 'base'), b = paired(mode, sc, 'base', 'mi'), c = paired(mode, sc, 'lever', 'mi');
  md.push(`| ${mode} | ${sc} | ${cell(a)} | ${f3(b.gm)} | ${f3(c.gm)} |`);
  const rss = (l) => med5(mode, sc, l, (r) => r.peak_rss), ah = (l) => med5(mode, sc, l, (r) => r.anon_huge_peak);
  csv.push([mode, sc, a.gm, a.lo, a.hi, b.gm, c.gm, rss('base'), rss('lever'), rss('mi'), ah('base'), ah('lever')].join(','));
}
md.push('');
md.push('| THP | scenario | peak RSS base (MiB, median of 5) | peak RSS lever (MiB) | peak RSS mimalloc (MiB) | lever / base | AnonHugePages at the peak, base (MiB) | AnonHugePages at the peak, lever (MiB) |', '|---|---|---:|---:|---:|---:|---:|---:|');
for (const mode of MODES) for (const sc of SCEN) {
  const rss = (l) => med5(mode, sc, l, (r) => r.peak_rss), ah = (l) => med5(mode, sc, l, (r) => r.anon_huge_peak);
  md.push(`| ${mode} | ${sc} | ${(rss('base') / MiB).toFixed(0)} | ${(rss('lever') / MiB).toFixed(0)} | ${(rss('mi') / MiB).toFixed(0)} | ${f2(rss('lever') / rss('base'))} | ${(ah('base') / MiB).toFixed(0)} | ${(ah('lever') / MiB).toFixed(0)} |`);
}
md.push('');

// per-mapping view: anonymous mappings of the smaps snapshot (repetition 1) by the size of the merged mapping
const bucket = (s) => (s < 2 * MiB ? '< 2 MiB' : s < 4 * MiB ? '2-4 MiB' : s < 8 * MiB ? '4-8 MiB' : s < 64 * MiB ? '8-64 MiB' : '>= 64 MiB');
const ORDER = ['< 2 MiB', '2-4 MiB', '4-8 MiB', '8-64 MiB', '>= 64 MiB'];
function smaps(mode, sc, label) {
  const txt = gunzipSync(fs.readFileSync(join(here, `smaps_${mode}_${sc}_${label}.txt.gz`))).toString();
  const vmas = [];
  let cur = null;
  for (const l of txt.split('\n')) {
    const h = /^([0-9a-f]+)-([0-9a-f]+) (\S+) (\S+) (\S+) (\d+)\s*(.*)$/.exec(l);
    if (h) { cur = { name: h[7] || '', size: 0, rss: 0, huge: 0 }; vmas.push(cur); continue; }
    const m = /^(Size|Rss|AnonHugePages):\s+(\d+) kB/.exec(l);
    if (m && cur) cur[{ Size: 'size', Rss: 'rss', AnonHugePages: 'huge' }[m[1]]] = Number(m[2]) * 1024;
  }
  const huge = vmas.reduce((a, v) => a + v.huge, 0);
  const rec = get(mode, sc, label, 1);
  assert(Math.abs(huge - rec.anon_huge_peak) <= 64 * 1024, `smaps ${mode} ${sc} ${label}: AnonHugePages ${huge} vs record ${rec.anon_huge_peak}`);
  return vmas;
}
md.push('| scenario | build | THP | anonymous mappings by size | mappings | Size (MiB) | Rss (MiB) | AnonHugePages (MiB) | Rss / Size |', '|---|---|---|---|---:|---:|---:|---:|---:|');
for (const sc of ['wild', 'phase']) for (const label of ['base', 'lever']) for (const mode of MODES) {
  const vmas = smaps(mode, sc, label);
  for (const b of ORDER) {
    const vs = vmas.filter((v) => !v.name.startsWith('/') && bucket(v.size) === b);
    if (!vs.length) continue;
    const s = vs.reduce((a, v) => ({ size: a.size + v.size, rss: a.rss + v.rss, huge: a.huge + v.huge }), { size: 0, rss: 0, huge: 0 });
    md.push(`| ${sc} | ${label} | ${mode} | ${b} | ${vs.length} | ${(s.size / MiB).toFixed(0)} | ${(s.rss / MiB).toFixed(0)} | ${(s.huge / MiB).toFixed(0)} | ${s.size ? f2(s.rss / s.size) : '-'} |`);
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
