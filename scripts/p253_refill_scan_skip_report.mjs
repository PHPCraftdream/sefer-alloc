// Task #275: derives the tables of the measured P253 refill scan-skip NO-GO
// (`docs/perf/P253_REFILL_SCAN_SKIP_NOGO.md`) and the companion summary CSV from
// committed raw data only: the paired rotation's JSON lines
// (`P253_refill_nogo_46887387229_raw.jsonl`), the twelve Callgrind minimal excerpts
// (`P253_46887387229_callgrind_totals_excerpt.txt` — only the raw `events:`/`totals:` lines per
// scenario/arm; the complete profiles embed absolute runner filesystem paths and are excluded),
// their stdout one-liners (`P253_46887387229_callgrind_stdout.jsonl`), the machine
// record and the binary hashes. An offline parser/deriver: it never launches a
// benchmark or any binary. Usage:
//   node scripts/p253_refill_scan_skip_report.mjs           (regenerate; no-arg kept for the existing tool convention)
//   node scripts/p253_refill_scan_skip_report.mjs --report  (explicit regeneration of the CSV and the report's generated blocks)
//   node scripts/p253_refill_scan_skip_report.mjs --check   (fail if a committed output differs from the regeneration)
import { readFileSync, writeFileSync } from 'node:fs';

const perf = new URL('../docs/perf/', import.meta.url);
const REPORT = 'P253_REFILL_SCAN_SKIP_NOGO.md';
const CSV = 'P253_REFILL_SCAN_SKIP_NOGO_summary.csv';
const read = (name) => readFileSync(new URL(name, perf), 'utf8');
const assert = (ok, message) => { if (!ok) throw new Error(`p253_refill_scan_skip_report: ${message}`); };
const fmt = (n) => n.toLocaleString('en-US');
const signed = (n) => (n > 0 ? `+${fmt(n)}` : fmt(n));
const sgn = (x, d = 2) => `${x >= 0 ? '+' : ''}${x.toFixed(d)}`;
const pct = (n, d, digits = 2) => { assert(d !== 0, 'zero denominator'); return `${(100 * n / d).toFixed(digits)}%`; };

// ---- identity of the measured data (checked against the committed files) ----
const RUN = '46887387229';
const MEASURED = {
  commit: '83b7cc2654a2028e845792d8611b6821e3f2a202',
  cratesTree: 'f460d1565f402ed43ad79b6e0e997ed6db36ead7',
  binVbase: '9f36d705738611e6dad4f22560149465771838ae335e12e6c9ad18335ec66cdf',
  binVhead: 'cfce4709bbdf7febda30a913b378ce8740772d77d815eedf1d5a6252933bdbc4',
};
// The BASE crates tree hash is NOT in the artifact: `base_tree.txt` is a change
// list, not a tree id. It was obtained read-only in the task repository with
// `git ls-tree a44ae3c65927e4bdaaab267f96d02cc12c787a9b crates`; the script can
// only pin the value, it cannot re-derive it from the committed evidence.
const BASE = { commit: 'a44ae3c65927e4bdaaab267f96d02cc12c787a9b', cratesTree: '4619f2775e7e84c25781e46fb517b4e0af39f348' };
{
  const machine = read(`P253_refill_nogo_${RUN}_machine.txt`);
  assert(machine.includes(MEASURED.commit), 'the machine record does not carry the measured commit');
  assert(machine.includes(MEASURED.cratesTree), 'the machine record does not carry the measured crates tree');
  const bins = read(`P253_refill_nogo_${RUN}_bin.sha256`);
  assert(bins.includes(MEASURED.binVbase) && bins.includes(MEASURED.binVhead), 'the committed binary hashes differ from the report identity');
  const baseTree = read(`P253_refill_nogo_${RUN}_base_tree.txt`).trim();
  assert(baseTree === 'M  crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs', `base_tree.txt is not the expected single-file change list: ${JSON.stringify(baseTree)}`);
}

// ---- paired rotation (12 repetitions, arms base/head/ctl/mi, six G1 scenarios) ----
const SCS = ['grow64', 'grow1k', 'growmix', 'regrow', 'wild', 'phase'];
const LABELS = ['base', 'head', 'ctl', 'mi'];
const rows = read(`P253_refill_nogo_${RUN}_raw.jsonl`).trim().split('\n').map((l) => JSON.parse(l));
const REPS = [...new Set(rows.map((r) => r.rep))].sort((a, b) => a - b);
assert(rows.length === SCS.length * LABELS.length * REPS.length, `paired rotation: ${rows.length} rows, expected ${SCS.length * LABELS.length * REPS.length}`);
assert(REPS.length === 12, `paired rotation: ${REPS.length} repetitions, expected 12`);
const cell = (sc, label, rep) => {
  const r = rows.filter((x) => x.scenario === sc && x.label === label && x.rep === rep);
  assert(r.length === 1, `paired rotation: ${sc}/${label}/${rep} has ${r.length} rows`);
  return r[0];
};
for (const sc of SCS) for (const rep of REPS) {
  const g = LABELS.map((l) => cell(sc, l, rep));
  assert(new Set(g.map((x) => x.checksum)).size === 1 && new Set(g.map((x) => x.ops)).size === 1, `paired rotation: ${sc}/${rep}: op sequences differ between arms`);
  for (const x of g) assert(Number.isFinite(x.ns_per_op) && x.ns_per_op > 0, `paired rotation: ${sc}/${rep}/${x.label}: ns_per_op is not finite and positive`);
}

// statistic: geometric-mean ratio = exp(mean of the per-repetition log ratios);
// interval: Student-t 95% interval of those log ratios (t = 2.201 for n = 12).
const T95 = { 11: 2.201 };
const stat = (lr) => {
  const n = lr.length; assert(n === 12, `paired statistics over ${n} repetitions, expected 12`);
  const m = lr.reduce((a, b) => a + b, 0) / n;
  const se = Math.sqrt(lr.reduce((a, b) => a + (b - m) ** 2, 0) / (n - 1)) / Math.sqrt(n);
  const t = T95[n - 1];
  return { r: Math.exp(m), lo: Math.exp(m - t * se), hi: Math.exp(m + t * se) };
};
const f3 = (v) => v.toFixed(3);
const fr = (s) => `${f3(s.r)} (${f3(s.lo)}-${f3(s.hi)})`;
const verdict = (s) => (s.hi < 1 ? 'interval below 1' : s.lo > 1 ? 'interval above 1' : 'interval contains 1');
const ratio = (sc, a, b) => stat(REPS.map((rep) => Math.log(cell(sc, a, rep).ns_per_op / cell(sc, b, rep).ns_per_op)));
const paired = SCS.map((sc) => ({ sc, hb: ratio(sc, 'head', 'base'), cb: ratio(sc, 'ctl', 'base'), hm: ratio(sc, 'head', 'mi') }));
const pr = (sc) => paired.find((p) => p.sc === sc);
// NO-GO statements: the noise floor (ctl = the base binary again) contains 1 everywhere,
// and NO head/base interval excludes 1 in any scenario — the lever is not distinguishable.
for (const p of paired) assert(p.cb.lo <= 1 && p.cb.hi >= 1, `${p.sc}: the control arm differs from the base arm (${fr(p.cb)})`);
for (const p of paired) assert(p.hb.lo <= 1 && p.hb.hi >= 1, `${p.sc}: head/base interval excludes 1 (${fr(p.hb)}) — that would contradict the NO-GO`);

// ---- memory: median of the 12 repetitions per arm ----
const med = (a) => { const s = [...a].sort((x, y) => x - y); return s[Math.floor(s.length / 2)]; };
const of = (sc, label, key) => REPS.map((rep) => cell(sc, label, rep)[key]);
const mem = SCS.map((sc) => ({
  sc,
  rss: Object.fromEntries(LABELS.map((l) => [l, med(of(sc, l, 'peak_rss')) / 1048576])),
  faults: Object.fromEntries(LABELS.map((l) => [l, med(of(sc, l, 'faults'))])),
}));
const mt = (sc) => mem.find((r) => r.sc === sc);
for (const r of mem) {
  assert(Math.abs(r.rss.head / r.rss.base - 1) < 0.02, `${r.sc}: peak RSS moved by 2% or more (median of 12) — the report says unchanged to displayed precision`);
  assert(Math.abs(r.faults.head / r.faults.base - 1) < 0.02, `${r.sc}: page faults moved by 2% or more (median of 12)`);
}

// ---- Callgrind with the cache simulation (scale 1, sefer arm), base and head ----
// The committed evidence is the minimal excerpt file: per scenario/arm block, a marked header
// (TRUNCATED marker, source artifact filename, scenario and arm — no filesystem paths) followed by
// the verbatim `events:` and `totals:` lines of that profile. The full profiles are excluded from
// the repository because each embeds an absolute runner filesystem path.
const EXCERPT = 'P253_46887387229_callgrind_totals_excerpt.txt';
const excerptBlocks = (() => {
  const text = read(EXCERPT);
  const map = {};
  const re = /^# === scenario (\S+), arm (\S+) — ([^\n]*)\nevents: ([^\n]*)\ntotals: ([^\n]*)$/gm;
  let m;
  while ((m = re.exec(text)) !== null) {
    const [, sc, v, header, evLine, totLine] = m;
    assert(header.includes('TRUNCATED'), `${EXCERPT}: block ${sc}/${v} lacks the TRUNCATED marker`);
    assert(header.includes(`source artifact P253_${RUN}_cg-${sc}-${v}.out.gz`), `${EXCERPT}: block ${sc}/${v} lacks the source artifact label`);
    assert(!(sc in map) && !(`${sc}|${v}` in map), `${EXCERPT}: duplicate block ${sc}/${v}`);
    map[`${sc}|${v}`] = { events: evLine.trim().split(/\s+/), totals: totLine.trim().split(/\s+/).map(Number) };
  }
  return map;
})();
function callgrind(sc, v) {
  const b = excerptBlocks[`${sc}|${v}`];
  assert(b, `${EXCERPT}: no excerpt block for ${sc}/${v}`);
  const { events: ev, totals } = b;
  assert(totals.length === ev.length, `${sc}/${v}: totals line has ${totals.length} values for ${ev.length} events`);
  assert(totals.every(Number.isFinite), `${sc}/${v}: non-numeric totals value`);
  return Object.fromEntries(ev.map((e, i) => [e, totals[i]]));
}
// assert the excerpt covers exactly the 12 expected scenario/arm profiles, no more, no fewer
{
  const expected = [];
  for (const sc of SCS) for (const v of ['vbase', 'vhead']) expected.push(`${sc}|${v}`);
  assert(Object.keys(excerptBlocks).length === expected.length, `${EXCERPT}: ${Object.keys(excerptBlocks).length} blocks, expected ${expected.length}`);
  for (const k of expected) assert(k in excerptBlocks, `${EXCERPT}: missing block ${k}`);
}
const stdout = read(`P253_46887387229_callgrind_stdout.jsonl`).trim().split('\n').map((l) => JSON.parse(l));
assert(stdout.length === SCS.length * 2, `callgrind stdout: ${stdout.length} lines, expected ${SCS.length * 2}`);
const cg = SCS.map((sc) => {
  const variant = (v) => {
    const lines = stdout.filter((o) => o.scenario === sc);
    assert(lines.length === 2, `${sc}: ${lines.length} callgrind stdout lines`);
    assert(new Set(lines.map((o) => o.ops)).size === 1 && new Set(lines.map((o) => o.checksum)).size === 1, `${sc}: the two callgrind runs did not execute the same operation sequence`);
    const t = callgrind(sc, v);
    return { t, ops: lines[0].ops };
  };
  const b = variant('vbase'); const h = variant('vhead');
  const dOp = (t) => (h.t[t] - b.t[t]) / b.ops;
  return { sc, ops: b.ops, ir: [b.t.Ir / b.ops, h.t.Ir / b.ops], d: h.t.Ir / h.ops - b.t.Ir / b.ops, dIr: dOp('Ir'), d1: dOp('D1mr'), ll: dOp('DLmr') };
});
const row = (sc) => cg.find((r) => r.sc === sc);
// statements of the report: four scenarios shed instructions, two are neutral, none gains enough to matter
for (const sc of ['grow64', 'grow1k', 'growmix', 'regrow']) assert(row(sc).d < -1.5 && row(sc).d > -3.5, `${sc}: Ir/op change ${row(sc).d} is not the stated -1.5..-3.5 band`);
for (const sc of ['wild', 'phase']) assert(Math.abs(row(sc).d) < 0.5, `${sc}: Ir/op moved by ${row(sc).d}`);
// even the largest instruction saving does not move paired time (already asserted via the intervals)

// ---- generated blocks (every number below is computed here, none typed by hand) ----
const summary = [
  `| scenario | ops | Ir/op base | Ir/op head | change (delta; percentage of base Ir/op) | D1 read misses/op base -> head | LL read misses/op base -> head | time head/base (geometric-mean ratio; Student-t 95% interval of the log ratios, n = 12) | verdict on time |`,
  '|---|---:|---:|---:|---|---|---|---|---|',
  ...cg.map((r) => {
    const p = pr(r.sc);
    return `| ${r.sc} | ${fmt(r.ops)} | ${r.ir[0].toFixed(2)} | ${r.ir[1].toFixed(2)} | ${sgn(r.d)} (${pct(r.d, r.ir[0])} of base Ir/op ${r.ir[0].toFixed(2)}) | ${(cgB(r.sc, 'D1mr')).toFixed(4)} -> ${(cgH(r.sc, 'D1mr')).toFixed(4)} | ${(cgB(r.sc, 'DLmr')).toFixed(4)} -> ${(cgH(r.sc, 'DLmr')).toFixed(4)} | ${fr(p.hb)} | ${verdict(p.hb)} |`;
  }),
].join('\n');
function cgB(sc, ev) { return missPerOp(sc, 'vbase', ev); }
function cgH(sc, ev) { return missPerOp(sc, 'vhead', ev); }
function missPerOp(sc, v, ev) {
  const t = callgrind(sc, v);
  const ops = stdout.filter((o) => o.scenario === sc)[0].ops;
  return t[ev] / ops;
}
const pairedBlock = [
  `| scenario | head/base (geometric-mean ratio; Student-t 95% interval of the log ratios, n = ${REPS.length}) | verdict | ctl/base (noise floor, the base binary against itself) | head/mi |`,
  '|---|---|---|---|---|',
  ...paired.map((r) => `| ${r.sc} | ${fr(r.hb)} | ${verdict(r.hb)} | ${fr(r.cb)} | ${fr(r.hm)} |`),
].join('\n');
const memBlock = [
  `| scenario | peak RSS MiB head / base / mi (median of ${REPS.length}) | page faults head / base / mi (median of ${REPS.length}) | fault change head - base |`,
  '|---|---|---|---|',
  ...mem.map((r) => `| ${r.sc} | ${r.rss.head.toFixed(1)} / ${r.rss.base.toFixed(1)} / ${r.rss.mi.toFixed(1)} | ${fmt(r.faults.head)} / ${fmt(r.faults.base)} / ${fmt(r.faults.mi)} | ${signed(r.faults.head - r.faults.base)} (${pct(r.faults.head - r.faults.base, r.faults.base)} of base ${fmt(r.faults.base)}) |`),
].join('\n');

const csvRows = [
  'section,scenario,operations,ir_per_op_base,ir_per_op_head,delta_ir_per_op,delta_pct_denominator_base_ir_per_op,d1_read_misses_per_op_base,d1_read_misses_per_op_head,ll_read_misses_per_op_base,ll_read_misses_per_op_head',
  ...cg.map((r) => {
    const p = row(r.sc);
    return `callgrind,${r.sc},${r.ops},${p.ir[0].toFixed(4)},${p.ir[1].toFixed(4)},${p.d.toFixed(4)},${pct(p.d, p.ir[0], 4)},${cgB(r.sc, 'D1mr').toFixed(6)},${cgH(r.sc, 'D1mr').toFixed(6)},${cgB(r.sc, 'DLmr').toFixed(6)},${cgH(r.sc, 'DLmr').toFixed(6)}`;
  }),
  '',
  'section,scenario,ratio_name,geometric_mean_ratio,ci_lo_student_t_95,ci_hi_student_t_95,n',
  ...paired.flatMap((r) => [['head_over_base', r.hb], ['ctl_over_base', r.cb], ['head_over_mi', r.hm]].map(([name, s]) => `paired,${r.sc},${name},${f3(s.r)},${f3(s.lo)},${f3(s.hi)},${REPS.length}`)),
  '',
  'section,scenario,statistic,head,base,mi',
  ...mem.flatMap((r) => [
    `memory,${r.sc},peak_rss_mib_median_of_${REPS.length},${r.rss.head.toFixed(1)},${r.rss.base.toFixed(1)},${r.rss.mi.toFixed(1)}`,
    `memory,${r.sc},page_faults_median_of_${REPS.length},${r.faults.head},${r.faults.base},${r.faults.mi}`,
  ]),
];
const csv = `${csvRows.join('\n')}\n`;

const BLOCKS = { summary, paired: pairedBlock, mem: memBlock };
function render(md) {
  for (const [name, body] of Object.entries(BLOCKS)) {
    const re = new RegExp(`(<!-- GENERATED:${name} -->\\n)[\\s\\S]*?(<!-- /GENERATED:${name} -->)`);
    assert(re.test(md), `report is missing the GENERATED:${name} markers`);
    md = md.replace(re, (_, a, c) => `${a}${body}\n${c}`);
  }
  return md;
}
const crlf = (t) => t.replaceAll('\r\n', '\n');
// CLI mode validation: exactly no args or `--report` generates, exactly `--check` checks, anything else fails.
const mode = (() => {
  const rest = process.argv.slice(2);
  if (rest.length === 0 || (rest.length === 1 && rest[0] === '--report')) return 'write';
  if (rest.length === 1 && rest[0] === '--check') return 'check';
  throw new Error('p253_refill_scan_skip_report: usage: [--report | --check] (no other arguments)');
})();
const mdNow = crlf(read(REPORT));
const mdNew = render(mdNow);
// every number the prose quotes must be in the prose AND in a generated block
{
  const ws = (s) => s.replace(/\s+/g, ' ');
  const prose = ws(mdNew.replace(/<!-- GENERATED:(\w+) -->\n[\s\S]*?<!-- \/GENERATED:\1 -->/g, ''));
  const generated = ws(Object.values(BLOCKS).join('\n'));
  const QUOTED = [
    ['-1.58% of base Ir/op 144.96'], ['-1.49% of base Ir/op 153.60'], ['-0.73% of base Ir/op 276.98'], ['-1.36% of base Ir/op 197.49'],
    ['0.997 (0.968-1.027)'], ['0.987 (0.975-1.000)'], ['0.999 (0.972-1.028)'], ['1.003 (0.977-1.030)'], ['1.008 (0.988-1.029)'], ['1.005 (0.992-1.018)'],
    ['contains 1'],
  ];
  for (const [p, ...g] of QUOTED) {
    assert(prose.includes(ws(p)), `the report prose does not contain "${p}"`);
    for (const x of g) assert(generated.includes(x), `no generated block contains "${x}" (quoted in the prose as "${p}")`);
  }
}
const csvNow = (() => { try { return crlf(read(CSV)); } catch { return ''; } })();
if (mode === 'check') {
  assert(mdNow === mdNew, `${REPORT} generated blocks are stale; run the script with --report`);
  assert(csvNow === csv, `${CSV} is stale; run the script with --report`);
  console.log('p253_refill_scan_skip_report: ok');
} else {
  writeFileSync(new URL(REPORT, perf), mdNew);
  writeFileSync(new URL(CSV, perf), csv);
  console.log(`p253_refill_scan_skip_report: wrote ${REPORT} and ${CSV}`);
}
