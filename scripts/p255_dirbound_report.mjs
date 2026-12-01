// Task #229 option 2: derives the instruction-count and paired-time tables of the bounded directory walk from committed raw data only
// (GitHub Actions perf-gate logs, Callgrind output files and the paired rotation's JSON lines, all gzip). Never launches a benchmark.
// Usage: node scripts/p255_dirbound_report.mjs           (regenerate the CSV and the report's generated blocks)
//        node scripts/p255_dirbound_report.mjs --check   (fail if committed outputs differ from regeneration)
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const perf = new URL('../docs/perf/', import.meta.url);
const REPORT = 'P255_DIRBOUND.md';
const CSV = 'P255_DIRBOUND_summary.csv';
const read = (name) => gunzipSync(readFileSync(new URL(name, perf))).toString('utf8');
const assert = (ok, message) => { if (!ok) throw new Error(`p255_dirbound_report: ${message}`); };
const fmt = (n) => n.toLocaleString('en-US');
const signed = (n) => (n > 0 ? `+${fmt(n)}` : fmt(n));
const pct = (n, d) => { assert(d !== 0, 'zero denominator'); return `${(100 * n / d).toFixed(3)}%`; };
const strip = (s) => s.replace(/\x1b\[[0-9;]*[A-Za-z]/g, '');

// ---- identity of the measured data (checked against the logs themselves) ----
const RUNS = {
  base: { id: '46536511846', sha: '607e09a4', log: 'P255_perfgate_base_46536511846.log.gz' },
  head: { id: '46536503771', sha: 'acdcfe85', log: 'P255_perfgate_head_46536503771.log.gz' },
};
const PAIRED = { id: '46538888500', raw: 'P255_g1_dirbound_paired_46538888500_raw.jsonl.gz' };
// Callgrind pairs: [row, bench, kind, file stem]; calls of find_segment_with_free_impl and the per-call change are asserted below.
const CG = [
  { key: 'nolto/cold_alloc_free_256x16b', file: 'nolto_%s_cold_alloc_free_256x16b', calls: 16, per: -4, label: 'no-LTO gate `cold_alloc_free_256x16b`' },
  { key: 'nolto/growth16_n', file: 'nolto_%s_growth16_n', calls: 2048, per: -4, label: 'no-LTO gate `growth16_n`' },
  { key: 'production-nolto/sefer_cold', file: 'production_nolto_%s_sefer_cold_alloc_free_256x16b', calls: 16, per: -4, label: 'no-LTO production `sefer_cold_alloc_free_256x16b`' },
  { key: 'production-lto/sefer_cold', file: 'production_lto_%s_sefer_cold_alloc_free_256x16b', calls: 16, per: 1, label: 'thin-LTO production `sefer_cold_alloc_free_256x16b`' },
];
const FIND = 'AllocCore>::find_segment_with_free_impl';

// ---- perf-gate log parsing (job-exact, per-bench Instructions) ----
const GATE_JOB = { lto: 'instruction-count regression gate', nolto: 'instruction-count regression gate (no-LTO, user-default codegen)' };
const PROD_JOB = { lto: 'production allocator comparison (thin-LTO)', nolto: 'production allocator comparison (no-LTO)' };
function parse(log, jobName, benchRe) {
  const out = new Map();
  let bench = null;
  for (const raw of log.split('\n')) {
    const line = strip(raw);
    if (line.split('\t')[0] !== jobName) continue;
    const b = benchRe.exec(line);
    if (b) { bench = b[1]; continue; }
    const i = /Instructions:\s+(\d+)\|/.exec(line);
    if (i && bench && !out.has(bench)) { out.set(bench, Number(i[1])); bench = null; }
  }
  return out;
}
const parseGate = (log, job) => parse(log, GATE_JOB[job], /perf_gate_iai::perf_gate::(\S+)/);
const parseProduction = (log, job) => parse(log, PROD_JOB[job], /perf_gate_production_iai::gate::production_allocator_comparison::(\S+)/);

// ---- Callgrind: exclusive Ir per function and calls per callee ----
function callgrind(text) {
  const names = new Map();
  const nm = (s) => {
    const m = /^\((\d+)\)(?:\s+(.*))?$/.exec(s.trim());
    if (!m) return s.trim();
    if (m[2]) names.set(m[1], m[2]);
    return names.get(m[1]) ?? `#${m[1]}`;
  };
  const excl = new Map(); const callsTo = new Map();
  let fn = null; let callee = null; let calls = 0; let afterCalls = false; let total = 0;
  for (const raw of text.split(/\r?\n/)) {
    if (raw.startsWith('fn=')) { fn = nm(raw.slice(3)); continue; }
    if (raw.startsWith('cfn=')) { callee = nm(raw.slice(4)); continue; }
    if (raw.startsWith('calls=')) { calls = Number(raw.slice(6).split(' ')[0]); afterCalls = true; continue; }
    const m = /^([+\-]?\d+|\*)\s+(\d+)/.exec(raw);
    if (!m) continue;
    const ir = Number(m[2]);
    if (afterCalls) { afterCalls = false; callsTo.set(callee, (callsTo.get(callee) ?? 0) + calls); continue; }
    if (!fn) continue;
    excl.set(fn, (excl.get(fn) ?? 0) + ir); total += ir;
  }
  return { excl, callsTo, total };
}
const short = (s) => s.replace(/^<(?:\w+::)*(\w+)>::/, '$1::').replace(/::<.*$/s, '::<..>').replace(/<(?:\w+::)*(\w+)>::/g, '$1::');
const findKeys = (map, suffix) => [...map.keys()].filter((k) => k.endsWith(suffix));

// ---- derive the instruction counts ----
const logs = {};
for (const [side, r] of Object.entries(RUNS)) {
  logs[side] = read(r.log);
  assert(logs[side].includes(r.sha.slice(0, 7)), `${side}: log does not carry commit ${r.sha}`);
}
const gate = {}; const prod = {};
for (const job of ['lto', 'nolto']) {
  gate[job] = { base: parseGate(logs.base, job), head: parseGate(logs.head, job) };
  assert(gate[job].base.size === 106 && gate[job].head.size === 106, `${job}: expected 106 benches in both logs`);
  for (const k of gate[job].base.keys()) assert(gate[job].head.has(k), `${job}: bench ${k} missing in the head log`);
  prod[job] = { base: parseProduction(logs.base, job), head: parseProduction(logs.head, job) };
  for (const side of ['base', 'head']) for (const b of ['sefer_cold_alloc_free_256x16b', 'mimalloc_cold_alloc_free_256x16b']) assert(prod[job][side].has(b), `production ${job}/${side}: ${b} missing`);
  assert(prod[job].base.get('mimalloc_cold_alloc_free_256x16b') === prod[job].head.get('mimalloc_cold_alloc_free_256x16b'), `${job}: mimalloc reference moved between runs`);
}
const delta = (job, b) => gate[job].head.get(b) - gate[job].base.get(b);
const hist = {};
for (const job of ['lto', 'nolto']) {
  hist[job] = new Map();
  for (const b of [...gate[job].base.keys()].sort()) {
    const d = delta(job, b);
    if (!hist[job].has(d)) hist[job].set(d, []);
    hist[job].get(d).push(b);
  }
}
const histShape = (job) => [...hist[job]].sort(([x], [y]) => x - y).map(([d, v]) => `${d}:${v.length}`).join(' ');
assert(histShape('lto') === '-6:1 -3:1 -2:1 0:103', `thin-LTO delta histogram moved: ${histShape('lto')}`);
assert(histShape('nolto') === '-32768:1 -16384:1 -8192:1 -272:7 -256:2 -232:1 -214:1 -128:2 -64:6 -48:1 -18:1 -16:12 -8:1 -4:16 0:53', `no-LTO delta histogram moved: ${histShape('nolto')}`);

// hot path per operation: differences of two benches that share a prefix must not move
const PAIRS = [['alloc_magazine_hit_only_16b', 'alloc_magazine_prefill_only_16b'], ['dealloc_free_only_16b', 'dealloc_prealloc_only_16b']];
const pairRows = [];
for (const job of ['lto', 'nolto']) {
  for (const [full, prefix] of PAIRS) {
    const m = gate[job].base.get(full) - gate[job].base.get(prefix);
    const b = gate[job].head.get(full) - gate[job].head.get(prefix);
    assert(m === b, `${job}: ${full} minus ${prefix} moved (${m} -> ${b})`);
    pairRows.push({ job, full, prefix, m, b });
  }
}
const SC = 'sefer_cold_alloc_free_256x16b';
assert(prod.lto.base.get(SC) === 29532 && prod.lto.head.get(SC) === 29548, 'thin-LTO production row moved');
assert(prod.nolto.base.get(SC) === 29982 && prod.nolto.head.get(SC) === 29918, 'no-LTO production row moved');
// numbers quoted in the report's prose (section 4)
{
  const MI = 'mimalloc_cold_alloc_free_256x16b';
  assert(prod.nolto.base.get(MI) - prod.nolto.base.get(SC) === 15 && prod.nolto.head.get(MI) - prod.nolto.head.get(SC) === 79, 'no-LTO: the sefer row is not 15 Ir below mimalloc before and 79 after');
  assert(prod.lto.head.get(MI) - prod.lto.head.get(SC) === 448, 'thin-LTO: the sefer row is not 448 Ir below mimalloc after');
  assert(pct(16, 29532) === '0.054%', 'thin-LTO: +16 Ir is not 0.054 % of the row');
}

// ---- Callgrind mechanism: the whole change is a constant per call of find_segment_with_free_impl ----
const cgRows = [];
for (const c of CG) {
  const m = callgrind(read(`P255_callgrind_${c.file.replace('%s', 'base')}.out.gz`));
  const b = callgrind(read(`P255_callgrind_${c.file.replace('%s', 'head')}.out.gz`));
  const [row, bench] = c.key.split('/');
  const job = row.endsWith('nolto') ? 'nolto' : 'lto';
  const logged = row.startsWith('production')
    ? { base: prod[job].base.get(SC), head: prod[job].head.get(SC) }
    : { base: gate[job].base.get(bench), head: gate[job].head.get(bench) };
  assert(m.total === logged.base && b.total === logged.head, `${c.key}: callgrind total does not match the logged Ir`);
  const keys = new Set([...m.excl.keys(), ...b.excl.keys()]);
  const moved = [...keys].filter((k) => (m.excl.get(k) ?? 0) !== (b.excl.get(k) ?? 0));
  assert(moved.length === 1 && moved[0].endsWith(FIND), `${c.key}: a function other than find_segment_with_free_impl moved: ${moved.join(', ')}`);
  const fk = findKeys(m.callsTo, FIND);
  assert(fk.length === 1 && m.callsTo.get(fk[0]) === c.calls && b.callsTo.get(fk[0]) === c.calls, `${c.key}: call count of find_segment_with_free_impl is not ${c.calls} on both sides`);
  const d = b.excl.get(moved[0]) - m.excl.get(moved[0]);
  assert(d === c.calls * c.per && b.total - m.total === d, `${c.key}: the change is not ${c.per} Ir per call (${d} over ${c.calls} calls)`);
  cgRows.push({ c, fnBase: m.excl.get(moved[0]), fnHead: b.excl.get(moved[0]), d, totalBase: m.total, totalHead: b.total });
}

// ---- paired rotation ----
const rows = read(PAIRED.raw).trim().split('\n').map((l) => JSON.parse(l));
const SCS = ['grow64', 'grow1k', 'growmix', 'regrow', 'wild', 'phase'];
const LABELS = ['base', 'head', 'ctl', 'mi'];
const REPS = [...new Set(rows.map((r) => r.rep))].sort((a, b) => a - b);
assert(rows.length === SCS.length * LABELS.length * REPS.length && REPS.length === 12, `paired rotation: ${rows.length} rows over ${REPS.length} repetitions`);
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
const T975 = { 11: 2.201 };
const stat = (logsRatio) => {
  const n = logsRatio.length; const m = logsRatio.reduce((a, b) => a + b, 0) / n;
  const h = T975[n - 1] * Math.sqrt(logsRatio.reduce((a, b) => a + (b - m) ** 2, 0) / (n - 1)) / Math.sqrt(n);
  return { r: Math.exp(m), lo: Math.exp(m - h), hi: Math.exp(m + h) };
};
const f3 = (v) => v.toFixed(3);
const fr = (s) => `${f3(s.r)} (${f3(s.lo)}-${f3(s.hi)})`;
const ratio = (sc, a, b) => stat(REPS.map((rep) => Math.log(cell(sc, a, rep).ns_per_op / cell(sc, b, rep).ns_per_op)));
const verdict = (s) => (s.hi < 1 ? 'interval below 1' : s.lo > 1 ? 'interval above 1' : 'interval contains 1');
const pairedTable = SCS.map((sc) => {
  const hb = ratio(sc, 'head', 'base'); const cb = ratio(sc, 'ctl', 'base'); const bm = ratio(sc, 'base', 'mi'); const hm = ratio(sc, 'head', 'mi');
  const faster = REPS.filter((rep) => cell(sc, 'head', rep).ns_per_op < cell(sc, 'base', rep).ns_per_op).length;
  return { sc, hb, cb, bm, hm, faster };
});

// ---- generated blocks ----
const prodRow = (label, job) => {
  const a = prod[job].base.get(SC); const b = prod[job].head.get(SC); const mi = prod[job].head.get('mimalloc_cold_alloc_free_256x16b');
  return `| ${label} (Ir) | ${fmt(a)} | ${fmt(b)} | ${signed(b - a)} (${pct(b - a, a)} of ${fmt(a)}) | ${fmt(mi)} |`;
};
const summary = [
  `| quantity | before \`${RUNS.base.sha}\` | bounded walk \`${RUNS.head.sha}\` | change | mimalloc, same run |`,
  '|---|---:|---:|---|---:|',
  prodRow('production no-LTO, sefer cold_alloc_free_256x16b', 'nolto'),
  prodRow('production thin-LTO, sefer cold_alloc_free_256x16b', 'lto'),
].join('\n');
const histBlock = ['thin-LTO', 'no-LTO'].map((label, i) => {
  const job = i === 0 ? 'lto' : 'nolto';
  const rs = [...hist[job]].sort(([x], [y]) => x - y).map(([d, names]) => `| ${signed(d)} | ${names.length} | ${names.slice(0, 3).map((n) => `\`${n}\``).join(', ')}${names.length > 3 ? ', ...' : ''} |`);
  return `Gate row ${label}, 106 benches, change of the instruction count per bench (bounded walk minus before):\n\n| change (Ir) | benches | examples |\n|---|---:|---|\n${rs.join('\n')}`;
}).join('\n\n');
const pairBlock = [
  '| row | difference of two benches that share a prefix | before | bounded walk |',
  '|---|---|---:|---:|',
  ...pairRows.map((r) => `| ${r.job === 'lto' ? 'thin-LTO' : 'no-LTO'} | \`${r.full}\` minus \`${r.prefix}\` (Ir) | ${fmt(r.m)} | ${fmt(r.b)} |`),
].join('\n');
const fnBlock = [
  '| bench and row | calls | `find_segment_with_free_impl` exclusive Ir before | after | change | per call | total Ir before -> after |',
  '|---|---:|---:|---:|---:|---:|---|',
  ...cgRows.map((r) => `| ${r.c.label} | ${fmt(r.c.calls)} | ${fmt(r.fnBase)} | ${fmt(r.fnHead)} | ${signed(r.d)} | ${signed(r.c.per)} | ${fmt(r.totalBase)} -> ${fmt(r.totalHead)} |`),
].join('\n');
const pairedBlock = [
  '| scenario | head/base | ctl/base (noise floor) | base/mi | head/mi | head faster than base in | interval of head/base |',
  '|---|---|---|---|---|---:|---|',
  ...pairedTable.map((r) => `| ${r.sc} | ${fr(r.hb)} | ${fr(r.cb)} | ${fr(r.bm)} | ${fr(r.hm)} | ${r.faster}/${REPS.length} | ${verdict(r.hb)} |`),
].join('\n');

const csvRows = ['section,benchmark,before_ir,after_ir,delta_ir,delta_pct_denominator_before_ir'];
for (const job of ['lto', 'nolto']) {
  for (const b of [...gate[job].base.keys()].sort()) {
    const a = gate[job].base.get(b); const c = gate[job].head.get(b);
    csvRows.push(`gate-${job},${b},${a},${c},${c - a},${a === 0 ? 'n/a' : pct(c - a, a)}`);
  }
}
for (const job of ['lto', 'nolto']) {
  for (const b of ['sefer_cold_alloc_free_256x16b', 'mimalloc_cold_alloc_free_256x16b']) {
    const a = prod[job].base.get(b); const c = prod[job].head.get(b);
    csvRows.push(`production-${job},${b},${a},${c},${c - a},${pct(c - a, a)}`);
  }
}
csvRows.push('', 'section,scenario,ratio,ci_lo,ci_hi,n');
for (const r of pairedTable) {
  for (const [name, s] of [['head_over_base', r.hb], ['ctl_over_base', r.cb], ['base_over_mi', r.bm], ['head_over_mi', r.hm]]) csvRows.push(`paired-${name},${r.sc},${f3(s.r)},${f3(s.lo)},${f3(s.hi)},${REPS.length}`);
}
const csv = `${csvRows.join('\n')}\n`;

const BLOCKS = { summary, hist: histBlock, pairs: pairBlock, functions: fnBlock, paired: pairedBlock };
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
  console.log('p255_dirbound_report: ok');
} else {
  writeFileSync(new URL(REPORT, perf), mdNew);
  writeFileSync(new URL(CSV, perf), csv);
  console.log(`p255_dirbound_report: wrote ${REPORT} and ${CSV}`);
}
