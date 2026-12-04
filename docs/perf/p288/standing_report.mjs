#!/usr/bin/env node
// P288: derive the standing G1 comparison (clean Sefer against mimalloc, hosted Linux) from the raw per-run records of `g1-wild-judge` (gzip) and
// check it against the judge's own summary.csv. Per scenario: 14 runs per arm, 7 rounds of ABBA (two runs per arm per round).
// Statistics: (a) the judge's headline, ratio of the minimum ns/op over all runs of each arm; (b) paired: per round the ratio of the arm means
// of the two runs, geometric mean over the 7 rounds, 95% t interval on the logs (6 degrees of freedom); (c) peak RSS, ratio of medians.
// usage: node docs/perf/p288/standing_report.mjs [--csv <out.csv>] [--check <report.md>]
import fs from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const here = dirname(fileURLToPath(import.meta.url));
const T95_DF6 = 2.447;
const ORDER = ['grow64', 'grow1k', 'growmix', 'regrow', 'large', 'wild', 'phase'];
const rows = gunzipSync(fs.readFileSync(join(here, 'raw.jsonl.gz'))).toString().split('\n').filter(Boolean).map((l) => JSON.parse(l));
const judge = new Map(fs.readFileSync(join(here, 'summary.csv'), 'utf8').trim().split('\n').slice(1).map((l) => { const c = l.split(','); return [c[0], c]; }));

const med = (a) => { const s = [...a].sort((x, y) => x - y); const n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };
const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
const f3 = (x) => x.toFixed(3);

const md = ['| scenario | ops | Sefer ns/op (min of 14) | mimalloc ns/op (min of 14) | time ratio, judge headline (min / min) | time ratio, paired over 7 rounds [95% interval] | Sefer peak RSS (MiB, median) | mimalloc peak RSS (MiB, median) | RSS ratio |',
  '|---|---:|---:|---:|---:|---:|---:|---:|---:|'];
const csv = ['scenario,ops,sefer_ns_min,mi_ns_min,ratio_min,ratio_paired_gm,ratio_paired_lo,ratio_paired_hi,sefer_rss_median_bytes,mi_rss_median_bytes,rss_ratio'];
for (const s of ORDER) {
  const rs = rows.filter((r) => r.scenario === s);
  const a = rs.filter((r) => r.arm === 'sefer'), b = rs.filter((r) => r.arm === 'mi');
  assert.equal(a.length, 14, `${s}: sefer runs`); assert.equal(b.length, 14, `${s}: mi runs`);
  assert(a.every((r) => r.ops === a[0].ops) && b.every((r) => r.ops === a[0].ops), `${s}: ops`);
  assert.equal(a[0].checksum, b[0].checksum, `${s}: checksum must agree between arms`);
  const amin = Math.min(...a.map((r) => r.ns_per_op)), bmin = Math.min(...b.map((r) => r.ns_per_op));
  const rounds = [...new Set(rs.map((r) => r.round))].sort((x, y) => x - y);
  assert.equal(rounds.length, 7, `${s}: rounds`);
  const lr = rounds.map((k) => {
    const x = a.filter((r) => r.round === k).map((r) => r.ns_per_op), y = b.filter((r) => r.round === k).map((r) => r.ns_per_op);
    assert.equal(x.length, 2); assert.equal(y.length, 2);
    return Math.log(mean(x) / mean(y));
  });
  const m = mean(lr), sd = Math.sqrt(lr.reduce((u, v) => u + (v - m) ** 2, 0) / 6), half = T95_DF6 * sd / Math.sqrt(7);
  const gm = Math.exp(m), lo = Math.exp(m - half), hi = Math.exp(m + half);
  const arss = med(a.map((r) => r.peak_rss)), brss = med(b.map((r) => r.peak_rss));
  const ratioMin = amin / bmin, rssRatio = arss / brss;
  // the judge's own summary must agree with the raw records
  const j = judge.get(s);
  assert.equal(Number(ratioMin.toFixed(4)), Number(j[5]), `${s}: judge ns_ratio`);
  assert.equal(Number(rssRatio.toFixed(4)), Number(j[8]), `${s}: judge rss_ratio`);
  md.push(`| ${s} | ${a[0].ops} | ${amin.toFixed(2)} | ${bmin.toFixed(2)} | ${f3(ratioMin)} | ${f3(gm)} [${f3(lo)}; ${f3(hi)}] | ${(arss / 1048576).toFixed(0)} | ${(brss / 1048576).toFixed(0)} | ${f3(rssRatio)} |`);
  csv.push([s, a[0].ops, amin, bmin, ratioMin, gm, lo, hi, arss, brss, rssRatio].join(','));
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
