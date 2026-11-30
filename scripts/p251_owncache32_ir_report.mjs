// Task #229: derives the own_cache 16 -> 32 instruction-count tables from committed raw data only (GitHub Actions
// perf-gate logs and Callgrind output files, all gzip). Never launches a benchmark.
// Usage: node scripts/p251_owncache32_ir_report.mjs           (regenerate the CSV and the report's generated blocks)
//        node scripts/p251_owncache32_ir_report.mjs --check   (fail if committed outputs differ from regeneration)
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const perf = new URL('../docs/perf/', import.meta.url);
const REPORT = 'P251_OWNCACHE32_IR.md';
const CSV = 'P251_OWNCACHE32_IR_summary.csv';
const read = (name) => gunzipSync(readFileSync(new URL(name, perf))).toString('utf8');
const assert = (ok, message) => { if (!ok) throw new Error(`p251_owncache32_ir_report: ${message}`); };
const fmt = (n) => n.toLocaleString('en-US');
const signed = (n) => (n > 0 ? `+${fmt(n)}` : fmt(n));
const pct = (n, d) => { assert(d !== 0, 'zero denominator'); return `${(100 * n / d).toFixed(2)}%`; };
const strip = (s) => s.replace(/\x1b\[[0-9;]*[A-Za-z]/g, '');

// ---- identity of the measured data (checked against the logs themselves) ----
const RUNS = {
  base: { id: '46399603293', sha: '3b38867e', log: 'P250_perfgate_branch_46399603293.log.gz' },
  own32: { id: '46413154813', sha: 'e6ee5036', log: 'P251_perfgate_own32_46413154813.log.gz' },
};
const CG_BENCHES = ['small_churn_16b', 'alloc_magazine_hit_only_16b', 'dealloc_free_only_16b', 'large_cache_eviction_hit_only_41x4mib'];
const cgFile = (side, bench) => {
  if (side === 'own32') return `P251_callgrind_nolto_own32_${bench}.out.gz`;
  return bench === 'large_cache_eviction_hit_only_41x4mib' ? `P251_callgrind_nolto_base_${bench}.out.gz` : `P250_callgrind_nolto_branch_${bench}.out.gz`;
};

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

// ---- Callgrind: exclusive Ir per function and callers per callee ----
function callgrind(text) {
  const names = new Map();
  const nm = (s) => {
    const m = /^\((\d+)\)(?:\s+(.*))?$/.exec(s.trim());
    if (!m) return s.trim();
    if (m[2]) names.set(m[1], m[2]);
    return names.get(m[1]) ?? `#${m[1]}`;
  };
  const excl = new Map(); const callers = new Map();
  let fn = null; let callee = null; let calls = 0; let afterCalls = false; let total = 0;
  for (const raw of text.split(/\r?\n/)) {
    if (raw.startsWith('fn=')) { fn = nm(raw.slice(3)); continue; }
    if (raw.startsWith('cfn=')) { callee = nm(raw.slice(4)); continue; }
    if (raw.startsWith('calls=')) { calls = Number(raw.slice(6).split(' ')[0]); afterCalls = true; continue; }
    const m = /^([+\-]?\d+|\*)\s+(\d+)/.exec(raw);
    if (!m) continue;
    const ir = Number(m[2]);
    if (afterCalls) {
      afterCalls = false;
      const byCaller = callers.get(callee) ?? new Map();
      const e = byCaller.get(fn) ?? { calls: 0, ir: 0 };
      e.calls += calls; e.ir += ir;
      byCaller.set(fn, e); callers.set(callee, byCaller);
      continue;
    }
    if (!fn) continue;
    excl.set(fn, (excl.get(fn) ?? 0) + ir); total += ir;
  }
  return { excl, callers, total };
}
const short = (s) => s.replace(/^<(?:\w+::)*(\w+)>::/, '$1::').replace(/::<.*$/s, '::<..>').replace(/<(?:\w+::)*(\w+)>::/g, '$1::');
const find = (map, suffix) => [...map.keys()].filter((k) => short(k).endsWith(suffix));
const MEMCPY = '__memcpy_avx_unaligned_erms';
const PRIMORDIAL = 'bootstrap::primordial';
const CLEAR = 'SegmentTable::own_cache_clear';

// ---- derive everything ----
const logs = {};
for (const [side, r] of Object.entries(RUNS)) {
  logs[side] = read(r.log);
  assert(logs[side].includes(r.sha.slice(0, 7)), `${side}: log does not carry commit ${r.sha}`);
}
const gate = {}; const prod = {};
for (const job of ['lto', 'nolto']) {
  gate[job] = { base: parseGate(logs.base, job), own32: parseGate(logs.own32, job) };
  assert(gate[job].base.size === 106 && gate[job].own32.size === 106, `${job}: expected 106 benches in both logs`);
  for (const k of gate[job].base.keys()) assert(gate[job].own32.has(k), `${job}: bench ${k} missing in the own32 log`);
  prod[job] = { base: parseProduction(logs.base, job), own32: parseProduction(logs.own32, job) };
  for (const side of ['base', 'own32']) for (const b of ['sefer_cold_alloc_free_256x16b', 'mimalloc_cold_alloc_free_256x16b']) assert(prod[job][side].has(b), `production ${job}/${side}: ${b} missing`);
  assert(prod[job].base.get('mimalloc_cold_alloc_free_256x16b') === prod[job].own32.get('mimalloc_cold_alloc_free_256x16b'), `${job}: mimalloc reference moved between runs`);
}
const delta = (job, b) => gate[job].own32.get(b) - gate[job].base.get(b);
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
assert(histShape('lto') === '0:32 106:2 111:4 113:2 123:1 125:10 127:19 135:6 137:6 139:3 143:1 157:6 179:1 189:4 381:4 413:1 445:1 637:1 1437:1 2749:1', `thin-LTO delta histogram moved: ${histShape('lto')}`);
assert(histShape('nolto') === '0:32 150:1 152:15 154:7 156:3 164:2 186:3 188:6 190:4 192:16 218:4 220:4 222:1 252:1 410:1 442:1 446:1 510:1 702:1 1466:1 2814:1', `no-LTO delta histogram moved: ${histShape('nolto')}`);
for (const job of ['lto', 'nolto']) for (const [d] of hist[job]) assert(d >= 0, `${job}: a bench got cheaper (${d})`);

// the per-operation cost is unchanged: differences of paired benches (same shared prefix) are equal in both runs
const PAIRS = [['alloc_magazine_hit_only_16b', 'alloc_magazine_prefill_only_16b'], ['dealloc_free_only_16b', 'dealloc_prealloc_only_16b']];
const pairRows = [];
for (const job of ['lto', 'nolto']) {
  for (const [full, prefix] of PAIRS) {
    const m = gate[job].base.get(full) - gate[job].base.get(prefix);
    const b = gate[job].own32.get(full) - gate[job].own32.get(prefix);
    assert(m === b, `${job}: ${full} minus ${prefix} moved (${m} -> ${b})`);
    pairRows.push({ job, full, prefix, m, b });
  }
}
const SC = 'sefer_cold_alloc_free_256x16b';
assert(prod.lto.base.get(SC) === 29400 && prod.lto.own32.get(SC) === 29525, 'thin-LTO production row moved');
assert(prod.nolto.base.get(SC) === 29779 && prod.nolto.own32.get(SC) === 29981, 'no-LTO production row moved');
assert(prod.nolto.base.get('mimalloc_cold_alloc_free_256x16b') === 29997 && prod.lto.base.get('mimalloc_cold_alloc_free_256x16b') === 29996, 'mimalloc reference moved');

const cg = {};
for (const side of ['base', 'own32']) for (const b of CG_BENCHES) {
  cg[`${side}/${b}`] = callgrind(read(cgFile(side, b)));
  assert(cg[`${side}/${b}`].total === gate.nolto[side].get(b), `callgrind total of ${side}/${b} does not match the logged Ir`);
}
const C = (side, b) => cg[`${side}/${b}`];
const exclOf = (x, suffix) => { const k = find(x.excl, suffix); assert(k.length === 1, `expected one function ending in ${suffix}, found ${k.length}`); return x.excl.get(k[0]); };
const callsOf = (x, suffix) => { const k = find(x.callers, suffix); assert(k.length === 1, `expected one callee ending in ${suffix}`); return [...x.callers.get(k[0]).values()].reduce((n, e) => n + e.calls, 0); };
// mechanism asserts (every claim the report's prose makes)
{
  const m = C('base', 'small_churn_16b'); const b = C('own32', 'small_churn_16b');
  assert(b.excl.get(MEMCPY) - m.excl.get(MEMCPY) === 156, 'small_churn_16b: memcpy delta is not +156');
  assert(exclOf(b, PRIMORDIAL) - exclOf(m, PRIMORDIAL) === 32, 'small_churn_16b: primordial delta is not +32');
  assert(b.total - m.total === 188, 'small_churn_16b: total delta is not +188');
  const rest = [...new Set([...m.excl.keys(), ...b.excl.keys()])].filter((k) => k !== MEMCPY && !short(k).endsWith(PRIMORDIAL) && !/^0x/.test(k));
  assert(rest.every((k) => (m.excl.get(k) ?? 0) === (b.excl.get(k) ?? 0)), 'small_churn_16b: another named function moved');
}
{
  const m = C('base', 'large_cache_eviction_hit_only_41x4mib'); const b = C('own32', 'large_cache_eviction_hit_only_41x4mib');
  const n = callsOf(m, CLEAR);
  assert(n === callsOf(b, CLEAR) && n === 82, `own_cache_clear call count is not 82 in both builds (${n} / ${callsOf(b, CLEAR)})`);
  assert(exclOf(b, CLEAR) - exclOf(m, CLEAR) === 32 * n, 'own_cache_clear delta is not 32 Ir per call');
  assert(b.total - m.total === 2814, 'large_cache_eviction_hit_only_41x4mib: total delta is not +2,814');
}
for (const bench of ['alloc_magazine_hit_only_16b', 'dealloc_free_only_16b']) {
  // the extra instructions of the bench-support heap start are copies and the primordial initialisation, not an operation
  const m = C('base', bench); const b = C('own32', bench);
  const moved = [...new Set([...m.excl.keys(), ...b.excl.keys()])].filter((k) => !/^0x/.test(k) && (m.excl.get(k) ?? 0) !== (b.excl.get(k) ?? 0)).map((k) => short(k));
  assert(moved.every((k) => k === MEMCPY || k.endsWith(PRIMORDIAL) || k.endsWith('::dbg_claim_lease')), `${bench}: a function other than memcpy / primordial / dbg_claim_lease moved: ${moved.join(', ')}`);
}

// ---- generated blocks ----
const SIDE_LABEL = { base: `before \`${RUNS.base.sha}\``, own32: `own_cache 32 \`${RUNS.own32.sha}\`` };
const prodRow = (label, job) => {
  const a = prod[job].base.get(SC); const b = prod[job].own32.get(SC);
  return `| ${label} (Ir) | ${fmt(a)} | ${fmt(b)} | ${signed(b - a)} (${pct(b - a, a)} of ${fmt(a)}) |`;
};
const summary = [
  `| quantity | ${SIDE_LABEL.base} | ${SIDE_LABEL.own32} | change |`,
  '|---|---:|---:|---|',
  prodRow('production no-LTO, sefer cold_alloc_free_256x16b', 'nolto'),
  prodRow('production thin-LTO, sefer cold_alloc_free_256x16b', 'lto'),
  `| mimalloc cold_alloc_free_256x16b, no-LTO / thin-LTO (Ir) | ${fmt(prod.nolto.base.get('mimalloc_cold_alloc_free_256x16b'))} / ${fmt(prod.lto.base.get('mimalloc_cold_alloc_free_256x16b'))} | same | 0 |`,
  `| no-LTO sefer / mimalloc (Ir ratio, numerator ${fmt(prod.nolto.base.get(SC))} resp. ${fmt(prod.nolto.own32.get(SC))}, denominator 29,997) | ${(prod.nolto.base.get(SC) / 29997).toFixed(4)} | ${(prod.nolto.own32.get(SC) / 29997).toFixed(4)} | |`,
  `| thin-LTO sefer / mimalloc (Ir ratio, numerator ${fmt(prod.lto.base.get(SC))} resp. ${fmt(prod.lto.own32.get(SC))}, denominator 29,996) | ${(prod.lto.base.get(SC) / 29996).toFixed(4)} | ${(prod.lto.own32.get(SC) / 29996).toFixed(4)} | |`,
].join('\n');

const histBlock = ['thin-LTO', 'no-LTO'].map((label, i) => {
  const job = i === 0 ? 'lto' : 'nolto';
  const rows = [...hist[job]].sort(([x], [y]) => x - y).map(([d, names]) => `| ${signed(d)} | ${names.length} | ${names.slice(0, 3).map((n) => `\`${n}\``).join(', ')}${names.length > 3 ? ', ...' : ''} |`);
  return `Gate row ${label}, 106 benches, change of the instruction count per bench (own_cache 32 minus before):\n\n| change (Ir) | benches | examples |\n|---|---:|---|\n${rows.join('\n')}`;
}).join('\n\n');

const pairBlock = [
  '| row | difference of two benches that share a prefix | before | own_cache 32 |',
  '|---|---|---:|---:|',
  ...pairRows.map((r) => `| ${r.job === 'lto' ? 'thin-LTO' : 'no-LTO'} | \`${r.full}\` minus \`${r.prefix}\` (Ir) | ${fmt(r.m)} | ${fmt(r.b)} |`),
].join('\n');

const fnBlock = CG_BENCHES.map((bench) => {
  const m = C('base', bench); const b = C('own32', bench);
  const keys = new Set([...m.excl.keys(), ...b.excl.keys()]);
  const rows = [...keys].map((k) => ({ k, a: m.excl.get(k) ?? 0, b: b.excl.get(k) ?? 0 })).filter((r) => r.a !== r.b && !/^0x/.test(r.k))
    .sort((x, y) => Math.abs(y.b - y.a) - Math.abs(x.b - x.a) || x.k.localeCompare(y.k));
  const unnamed = [...keys].filter((k) => /^0x/.test(k)).reduce((n, k) => n + (b.excl.get(k) ?? 0) - (m.excl.get(k) ?? 0), 0);
  assert(rows.reduce((n, r) => n + r.b - r.a, 0) + unnamed === b.total - m.total, `${bench}: per-function deltas do not sum to the total delta`);
  const tail = unnamed === 0 ? '' : `\n| (unnamed PLT stubs, sum of their moves) | | | ${signed(unnamed)} |`;
  return `#### \`${bench}\` (no-LTO; total ${fmt(m.total)} -> ${fmt(b.total)}, ${signed(b.total - m.total)})\n\n| function | exclusive Ir before | exclusive Ir own_cache 32 | change |\n|---|---:|---:|---:|\n${rows.map((r) => `| \`${short(r.k)}\` | ${fmt(r.a)} | ${fmt(r.b)} | ${signed(r.b - r.a)} |`).join('\n')}${tail}`;
}).join('\n\n');

const csvRows = ['row,benchmark,before_ir,own_cache32_ir,delta_ir,delta_pct_denominator_before_ir'];
for (const job of ['lto', 'nolto']) {
  for (const b of [...gate[job].base.keys()].sort()) {
    const a = gate[job].base.get(b); const c = gate[job].own32.get(b);
    csvRows.push(`gate-${job},${b},${a},${c},${c - a},${a === 0 ? 'n/a' : pct(c - a, a)}`);
  }
}
for (const job of ['lto', 'nolto']) {
  for (const b of ['sefer_cold_alloc_free_256x16b', 'mimalloc_cold_alloc_free_256x16b']) {
    const a = prod[job].base.get(b); const c = prod[job].own32.get(b);
    csvRows.push(`production-${job},${b},${a},${c},${c - a},${pct(c - a, a)}`);
  }
}
const csv = `${csvRows.join('\n')}\n`;

const BLOCKS = { summary, hist: histBlock, pairs: pairBlock, functions: fnBlock };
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
  console.log('p251_owncache32_ir_report: ok');
} else {
  writeFileSync(new URL(REPORT, perf), mdNew);
  writeFileSync(new URL(CSV, perf), csv);
  console.log(`p251_owncache32_ir_report: wrote ${REPORT} and ${CSV}`);
}
