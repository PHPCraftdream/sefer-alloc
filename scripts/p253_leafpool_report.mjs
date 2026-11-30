// Task #238 (source A): derives the leaf-pool paired-rotation tables from committed raw data only (the artifact of
// workflow run 46428072401, gzip). Never launches a benchmark.
// Usage: node scripts/p253_leafpool_report.mjs           (regenerate the CSV and the report's generated blocks)
//        node scripts/p253_leafpool_report.mjs --check   (fail if committed outputs differ from regeneration)
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const perf = new URL('../docs/perf/', import.meta.url);
const REPORT = 'P253_G1_LEAFPOOL_LINUX.md';
const CSV = 'P253_G1_LEAFPOOL_LINUX_summary.csv';
const RAW = 'P253_g1_leafpool_paired_46428072401_raw.jsonl.gz';
const VALUES = 'P253_g1_leafpool_paired_46428072401_values.txt';
const assert = (ok, message) => { if (!ok) throw new Error(`p253_leafpool_report: ${message}`); };
const fmt = (n, d = 0) => n.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const med = (a) => { const s = [...a].sort((x, y) => x - y); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const MIB = 1048576;

const SC = ['grow64', 'grow1k', 'growmix', 'regrow', 'wild', 'phase'];
const L = ['b', 'p16', 'p4', 'ctl', 'mi'];
const GROWTH = ['grow64', 'grow1k', 'growmix', 'regrow'];
const REPS = 9;

const raw = gunzipSync(readFileSync(new URL(RAW, perf))).toString('utf8').split('\n').filter((l) => l.startsWith('{')).map((l) => JSON.parse(l));
assert(raw.length === SC.length * L.length * REPS, `expected ${SC.length * L.length * REPS} runs, got ${raw.length}`);
const values = readFileSync(new URL(VALUES, perf), 'utf8').trim().split('\n');
assert(values.length === 3 && values[0].includes('usize::MAX') && values[1].includes('= 16;') && values[2].includes('= 4;'), 'values file does not name the three thresholds');
const g = (sc, l) => raw.filter((r) => r.scenario === sc && r.label === l).sort((a, b) => a.rep - b.rep);
for (const sc of SC) for (const l of L) {
  const rows = g(sc, l);
  assert(rows.length === REPS && rows.every((r, i) => r.rep === i + 1), `${sc}/${l}: expected ${REPS} repetitions`);
  assert(rows.every((r) => r.checksum === g(sc, 'b')[0].checksum), `${sc}/${l}: checksum differs between arms`);
}

// per scenario and label
const stat = {};
for (const sc of SC) {
  const base = g(sc, 'b'); const mi = med(g(sc, 'mi').map((r) => r.ns_per_op));
  for (const l of L) {
    const rows = g(sc, l);
    const ratios = rows.map((r, i) => r.ns_per_op / base[i].ns_per_op);
    stat[`${sc}/${l}`] = {
      ns: med(rows.map((r) => r.ns_per_op)), ratio: med(ratios), rmin: Math.min(...ratios), rmax: Math.max(...ratios), faster: ratios.filter((x) => x < 1).length,
      vsMi: med(rows.map((r) => r.ns_per_op)) / mi, user: med(rows.map((r) => r.user_ms)), kernel: med(rows.map((r) => r.kernel_ms)),
      faults: med(rows.map((r) => r.faults)), peak: med(rows.map((r) => r.peak_rss)) / MIB, end: med(rows.map((r) => r.end_rss)) / MIB, huge: med(rows.map((r) => r.anon_huge_peak)) / MIB,
    };
  }
}
const S = (sc, l) => stat[`${sc}/${l}`];

// every claim the prose makes
for (const sc of SC) assert(Math.abs(S(sc, 'ctl').ratio - 1) <= 0.01, `${sc}: the control arm is not within 1% of b (${S(sc, 'ctl').ratio.toFixed(3)})`);
for (const sc of GROWTH) {
  assert(S(sc, 'p4').faster === REPS, `${sc}: p4 is not faster than b in every repetition`);
  assert(S(sc, 'p4').ratio < 0.97, `${sc}: p4 gain below 3%`);
  assert(S(sc, 'p4').faults < 0.8 * S(sc, 'b').faults, `${sc}: p4 does not cut page faults by 20%`);
  assert(S(sc, 'p4').ratio <= S(sc, 'p16').ratio, `${sc}: p16 is faster than p4`);
}
for (const sc of ['wild', 'phase']) assert(Math.abs(S(sc, 'p4').ratio - 1) <= 0.01, `${sc}: p4 moves the time by more than 1%`);
for (const sc of SC) {
  assert(Math.abs(S(sc, 'p4').peak - S(sc, 'b').peak) <= 2.0001, `${sc}: peak RSS moves by more than 2 MiB (${S(sc, 'b').peak.toFixed(1)} -> ${S(sc, 'p4').peak.toFixed(1)})`);
  assert(Math.abs(S(sc, 'p4').end - S(sc, 'b').end) <= 2.0001, `${sc}: end RSS moves by more than 2 MiB`);
}
for (const sc of GROWTH) assert(S(sc, 'p4').huge > S(sc, 'b').huge, `${sc}: AnonHugePages does not rise under p4`);

const head = '| arm | runs | median ns/op | ratio to b (median of per-repetition ratios; min-max; faster in) | ns/op over mimalloc | user ms | kernel ms | page faults | peak RSS MiB | end RSS MiB | AnonHuge peak MiB |\n|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|';
const NAME = { b: 'b (pool off)', p16: 'p16', p4: 'p4', ctl: 'ctl (b again)', mi: 'mi (mimalloc)' };
const tables = SC.map((sc) => {
  const rows = L.map((l) => { const s = S(sc, l); return `| ${NAME[l]} | ${REPS} | ${fmt(s.ns, 2)} | ${s.ratio.toFixed(3)} (${s.rmin.toFixed(2)}-${s.rmax.toFixed(2)}; ${s.faster}/${REPS}) | ${s.vsMi.toFixed(3)} | ${fmt(s.user)} | ${fmt(s.kernel)} | ${fmt(s.faults)} | ${fmt(s.peak)} | ${fmt(s.end)} | ${fmt(s.huge)} |`; });
  return `#### \`${sc}\`\n\n${head}\n${rows.join('\n')}`;
}).join('\n\n');

const summary = [
  '| scenario | p4 time / b time (median of ratios; faster in) | p16 time / b time | page faults b -> p4 | ns/op over mimalloc b -> p4 | peak RSS MiB b / p4 |',
  '|---|---|---|---|---|---|',
  ...SC.map((sc) => `| ${sc} | ${S(sc, 'p4').ratio.toFixed(3)} (${S(sc, 'p4').faster}/${REPS}) | ${S(sc, 'p16').ratio.toFixed(3)} (${S(sc, 'p16').faster}/${REPS}) | ${fmt(S(sc, 'b').faults)} -> ${fmt(S(sc, 'p4').faults)} | ${S(sc, 'b').vsMi.toFixed(3)} -> ${S(sc, 'p4').vsMi.toFixed(3)} | ${fmt(S(sc, 'b').peak)} / ${fmt(S(sc, 'p4').peak)} |`),
].join('\n');

const csvRows = ['scenario,arm,runs,median_ns_per_op,ratio_to_b_median,ratio_min,ratio_max,faster_than_b_reps,ns_over_mi,user_ms,kernel_ms,faults,peak_rss_mib,end_rss_mib,anon_huge_peak_mib'];
for (const sc of SC) for (const l of L) { const s = S(sc, l); csvRows.push(`${sc},${l},${REPS},${s.ns.toFixed(3)},${s.ratio.toFixed(4)},${s.rmin.toFixed(4)},${s.rmax.toFixed(4)},${s.faster},${s.vsMi.toFixed(4)},${s.user},${s.kernel},${s.faults},${s.peak.toFixed(1)},${s.end.toFixed(1)},${s.huge.toFixed(1)}`); }
const csv = `${csvRows.join('\n')}\n`;

const BLOCKS = { summary, tables };
function render(md) {
  for (const [name, body] of Object.entries(BLOCKS)) {
    const re = new RegExp(`(<!-- GENERATED:${name} -->\\n)[\\s\\S]*?(<!-- /GENERATED:${name} -->)`);
    assert(re.test(md), `report is missing the GENERATED:${name} markers`);
    md = md.replace(re, (_, a, c) => `${a}${body}\n${c}`);
  }
  return md;
}
const crlf = (t) => t.replaceAll('\r\n', '\n');
const mdNow = crlf(readFileSync(new URL(REPORT, perf), 'utf8'));
const mdNew = render(mdNow);
const csvNow = (() => { try { return crlf(readFileSync(new URL(CSV, perf), 'utf8')); } catch { return ''; } })();
if (process.argv.includes('--check')) {
  assert(mdNow === mdNew, `${REPORT} generated blocks are stale; run the script without --check`);
  assert(csvNow === csv, `${CSV} is stale; run the script without --check`);
  console.log('p253_leafpool_report: ok');
} else {
  writeFileSync(new URL(REPORT, perf), mdNew);
  writeFileSync(new URL(CSV, perf), csv);
  console.log(`p253_leafpool_report: wrote ${REPORT} and ${CSV}`);
}
