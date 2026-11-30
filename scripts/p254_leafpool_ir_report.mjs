// Task #238: derives the leaf-pool instruction-count tables from committed raw data only (GitHub Actions perf-gate logs
// and Callgrind output files, all gzip). Never launches a benchmark.
// Usage: node scripts/p254_leafpool_ir_report.mjs           (regenerate the CSV and the report's generated blocks)
//        node scripts/p254_leafpool_ir_report.mjs --check   (fail if committed outputs differ from regeneration)
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const perf = new URL('../docs/perf/', import.meta.url);
const REPORT = 'P254_LEAFPOOL_IR.md';
const CSV = 'P254_LEAFPOOL_IR_summary.csv';
const read = (name) => gunzipSync(readFileSync(new URL(name, perf))).toString('utf8');
const assert = (ok, message) => { if (!ok) throw new Error(`p254_leafpool_ir_report: ${message}`); };
const fmt = (n) => n.toLocaleString('en-US');
const signed = (n) => (n > 0 ? `+${fmt(n)}` : fmt(n));
const pct = (n, d) => { assert(d !== 0, 'zero denominator'); return `${(100 * n / d).toFixed(3)}%`; };
const strip = (s) => s.replace(/\x1b\[[0-9;]*[A-Za-z]/g, '');

// ---- identity of the measured data (checked against the logs themselves) ----
const RUNS = {
  base: { id: '46413154813', sha: 'e6ee5036', log: 'P251_perfgate_own32_46413154813.log.gz' },
  pool: { id: '46455283643', sha: '519503f4', log: 'P254_perfgate_pool_46455283643.log.gz' },
  ctrl: { id: '46449071457', sha: '8d40dd4f', log: 'P254_perfgate_control_46449071457.log.gz' },
};
const CG = [
  { row: 'nolto', bench: 'small_churn_16b' },
  { row: 'nolto', bench: 'growth16_n' },
  { row: 'nolto', bench: 'multiseg_cold_256k' },
  { row: 'lto', bench: 'growth16_n' },
  { row: 'lto', bench: 'multiseg_cold_256k' },
];
const cgFile = (side, c) => {
  if (c.row === 'nolto' && c.bench === 'small_churn_16b' && side === 'base') return 'P251_callgrind_nolto_own32_small_churn_16b.out.gz';
  return `P254_callgrind_${c.row}_${side}_${c.bench}.out.gz`;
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
const PROMOTE = 'ClassLeaves::promote';
const TAKE = 'leaf_slab::take';
const MALLOCS = ['_int_malloc', '__libc_malloc2', 'malloc'];

// ---- derive everything ----
const logs = {};
for (const [side, r] of Object.entries(RUNS)) {
  logs[side] = read(r.log);
  assert(logs[side].includes(r.sha.slice(0, 7)), `${side}: log does not carry commit ${r.sha}`);
}
const gate = {}; const prod = {};
for (const job of ['lto', 'nolto']) {
  gate[job] = { base: parseGate(logs.base, job), pool: parseGate(logs.pool, job) };
  assert(gate[job].base.size === 106 && gate[job].pool.size === 106, `${job}: expected 106 benches in both logs`);
  for (const k of gate[job].base.keys()) assert(gate[job].pool.has(k), `${job}: bench ${k} missing in the pool log`);
  prod[job] = { base: parseProduction(logs.base, job), pool: parseProduction(logs.pool, job) };
  for (const side of ['base', 'pool']) for (const b of ['sefer_cold_alloc_free_256x16b', 'mimalloc_cold_alloc_free_256x16b']) assert(prod[job][side].has(b), `production ${job}/${side}: ${b} missing`);
  assert(prod[job].base.get('mimalloc_cold_alloc_free_256x16b') === prod[job].pool.get('mimalloc_cold_alloc_free_256x16b'), `${job}: mimalloc reference moved between runs`);
}
const delta = (job, b) => gate[job].pool.get(b) - gate[job].base.get(b);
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
assert(histShape('lto') === '-79:1 -1:1 0:47 1:4 4:1 5:32 10:1 11:2 17:1 23:4 29:7 201:2 295:1 300:1 415:1', `thin-LTO delta histogram moved: ${histShape('lto')}`);
assert(histShape('nolto') === '-2065:1 -699:1 -83:1 0:53 1:32 2:2 3:1 4:4 5:7 34:2 47:1 406:1', `no-LTO delta histogram moved: ${histShape('nolto')}`);
for (const [job, b, d] of [['nolto', 'growth16_4n', -2065], ['nolto', 'growth16_2n', -699], ['nolto', 'growth16_n', -83], ['lto', 'growth16_4n', -79], ['lto', 'growth16_2n', 295], ['lto', 'growth16_n', 415]]) assert(delta(job, b) === d, `${job}: ${b} is not ${d}`);

const PAIRS = [['alloc_magazine_hit_only_16b', 'alloc_magazine_prefill_only_16b'], ['dealloc_free_only_16b', 'dealloc_prealloc_only_16b']];
const pairRows = [];
for (const job of ['lto', 'nolto']) {
  for (const [full, prefix] of PAIRS) {
    const m = gate[job].base.get(full) - gate[job].base.get(prefix);
    const b = gate[job].pool.get(full) - gate[job].pool.get(prefix);
    assert(m === b, `${job}: ${full} minus ${prefix} moved (${m} -> ${b})`);
    pairRows.push({ job, full, prefix, m, b });
  }
}
const SC = 'sefer_cold_alloc_free_256x16b';
assert(prod.lto.base.get(SC) === 29525 && prod.lto.pool.get(SC) === 29532, 'thin-LTO production row moved');
assert(prod.nolto.base.get(SC) === 29981 && prod.nolto.pool.get(SC) === 29982, 'no-LTO production row moved');

// control: the perf-gate run of PR #346 (same production source and tests) against this run, job-exact
const ctrlRows = []; let ctrlCompared = 0;
for (const job of ['lto', 'nolto']) {
  for (const [kind, a, b, base] of [['gate', parseGate(logs.ctrl, job), gate[job].pool, gate[job].base], ['production', parseProduction(logs.ctrl, job), prod[job].pool, prod[job].base]]) {
    assert(a.size === b.size, `${job}/${kind}: bench sets differ between the control and the pool run`);
    for (const [k, v] of a) {
      assert(b.has(k), `${job}/${kind}: ${k} missing in the pool run`);
      ctrlCompared++;
      if (b.get(k) !== v) ctrlRows.push({ job, kind, bench: k, ctrl: v, pool: b.get(k), base: base.get(k) });
    }
  }
}
assert(ctrlCompared === 216, `control compares ${ctrlCompared} values, expected 216`);
assert(ctrlRows.length === 1 && ctrlRows[0].job === 'nolto' && ctrlRows[0].kind === 'gate' && ctrlRows[0].bench === 'mimalloc_bootstrap_proxy'
  && ctrlRows[0].ctrl === 11391 && ctrlRows[0].pool === 11797 && ctrlRows[0].base === 11391, 'control: the two runs differ in something other than the no-LTO mimalloc_bootstrap_proxy');

const cg = {};
for (const c of CG) for (const side of ['base', 'pool']) {
  const key = `${c.row}/${c.bench}/${side}`;
  cg[key] = callgrind(read(cgFile(side, c)));
  assert(cg[key].total === gate[c.row][side].get(c.bench), `callgrind total of ${key} does not match the logged Ir`);
}
const C = (row, bench, side) => cg[`${row}/${bench}/${side}`];
const exclOf = (x, suffix) => { const k = find(x.excl, suffix); assert(k.length === 1, `expected one function ending in ${suffix}, found ${k.length}`); return x.excl.get(k[0]); };
const callsOf = (x, suffix) => { const k = find(x.callers, suffix); assert(k.length === 1, `expected one callee ending in ${suffix}`); return [...x.callers.get(k[0]).values()].reduce((n, e) => n + e.calls, 0); };
const mallocSum = (x) => MALLOCS.reduce((n, f) => n + (x.excl.get(f) ?? 0), 0);
const moved = (m, b) => [...new Set([...m.excl.keys(), ...b.excl.keys()])].filter((k) => !/^0x/.test(k) && (m.excl.get(k) ?? 0) !== (b.excl.get(k) ?? 0));
// mechanism asserts (every claim the report's prose makes)
{
  const m = C('nolto', 'small_churn_16b', 'base'); const b = C('nolto', 'small_churn_16b', 'pool');
  assert(b.total - m.total === 1 && exclOf(b, PROMOTE) - exclOf(m, PROMOTE) === 1 && callsOf(m, PROMOTE) === 1, 'no-LTO small_churn_16b: the whole change is one instruction in one promote call');
  assert(moved(m, b).length === 1, 'no-LTO small_churn_16b: another named function moved');
}
{
  const m = C('nolto', 'multiseg_cold_256k', 'base'); const b = C('nolto', 'multiseg_cold_256k', 'pool');
  assert(callsOf(m, PROMOTE) === 34 && callsOf(b, PROMOTE) === 34, 'no-LTO multiseg_cold_256k: promote is not called 34 times');
  assert(b.total - m.total === 34 && exclOf(b, PROMOTE) - exclOf(m, PROMOTE) === 34, 'no-LTO multiseg_cold_256k: the change is not 1 Ir per promote call');
  assert(moved(m, b).length === 1 && find(b.excl, TAKE).length === 0, 'no-LTO multiseg_cold_256k: the pool is used or another function moved');
}
{
  const m = C('lto', 'multiseg_cold_256k', 'base'); const b = C('lto', 'multiseg_cold_256k', 'pool');
  assert(callsOf(m, PROMOTE) === 34 && callsOf(b, PROMOTE) === 34, 'thin-LTO multiseg_cold_256k: promote is not called 34 times');
  assert(b.total - m.total === 201 && exclOf(b, PROMOTE) - exclOf(m, PROMOTE) === 201, 'thin-LTO multiseg_cold_256k: the change is not all in promote');
  assert(moved(m, b).length === 1, 'thin-LTO multiseg_cold_256k: another named function moved');
}
{
  const m = C('nolto', 'growth16_n', 'base'); const b = C('nolto', 'growth16_n', 'pool');
  assert(find(m.excl, TAKE).length === 0 && exclOf(b, TAKE) === 206, 'no-LTO growth16_n: leaf_slab::take is not pool-only at 206 Ir');
  assert(mallocSum(b) - mallocSum(m) === -560, 'no-LTO growth16_n: the glibc malloc family does not drop by 560 Ir');
  assert(b.total - m.total === -83, 'no-LTO growth16_n: total is not -83');
}
{
  const m = C('lto', 'growth16_n', 'base'); const b = C('lto', 'growth16_n', 'pool');
  assert(find(b.excl, TAKE).length === 0, 'thin-LTO growth16_n: leaf_slab::take is not inlined');
  assert(mallocSum(b) - mallocSum(m) === -560, 'thin-LTO growth16_n: the glibc malloc family does not drop by 560 Ir');
  assert(exclOf(b, PROMOTE) - exclOf(m, PROMOTE) === 893 && b.total - m.total === 415, 'thin-LTO growth16_n: promote is not +893 or total not +415');
}

// ---- generated blocks ----
const prodRow = (label, job) => {
  const a = prod[job].base.get(SC); const b = prod[job].pool.get(SC);
  return `| ${label} (Ir) | ${fmt(a)} | ${fmt(b)} | ${signed(b - a)} (${pct(b - a, a)} of ${fmt(a)}) |`;
};
const summary = [
  `| quantity | before \`${RUNS.base.sha}\` | leaf pool \`${RUNS.pool.sha}\` | change |`,
  '|---|---:|---:|---|',
  prodRow('production no-LTO, sefer cold_alloc_free_256x16b', 'nolto'),
  prodRow('production thin-LTO, sefer cold_alloc_free_256x16b', 'lto'),
].join('\n');

const histBlock = ['thin-LTO', 'no-LTO'].map((label, i) => {
  const job = i === 0 ? 'lto' : 'nolto';
  const rows = [...hist[job]].sort(([x], [y]) => x - y).map(([d, names]) => `| ${signed(d)} | ${names.length} | ${names.slice(0, 3).map((n) => `\`${n}\``).join(', ')}${names.length > 3 ? ', ...' : ''} |`);
  return `Gate row ${label}, 106 benches, change of the instruction count per bench (leaf pool minus before):\n\n| change (Ir) | benches | examples |\n|---|---:|---|\n${rows.join('\n')}`;
}).join('\n\n');

const pairBlock = [
  '| row | difference of two benches that share a prefix | before | leaf pool |',
  '|---|---|---:|---:|',
  ...pairRows.map((r) => `| ${r.job === 'lto' ? 'thin-LTO' : 'no-LTO'} | \`${r.full}\` minus \`${r.prefix}\` (Ir) | ${fmt(r.m)} | ${fmt(r.b)} |`),
].join('\n');

const fnBlock = CG.map((c) => {
  const m = C(c.row, c.bench, 'base'); const b = C(c.row, c.bench, 'pool');
  const keys = new Set([...m.excl.keys(), ...b.excl.keys()]);
  const rows = [...keys].map((k) => ({ k, a: m.excl.get(k) ?? 0, b: b.excl.get(k) ?? 0 })).filter((r) => r.a !== r.b && !/^0x/.test(r.k))
    .sort((x, y) => Math.abs(y.b - y.a) - Math.abs(x.b - x.a) || x.k.localeCompare(y.k));
  const unnamed = [...keys].filter((k) => /^0x/.test(k)).reduce((n, k) => n + (b.excl.get(k) ?? 0) - (m.excl.get(k) ?? 0), 0);
  assert(rows.reduce((n, r) => n + r.b - r.a, 0) + unnamed === b.total - m.total, `${c.bench}: per-function deltas do not sum to the total delta`);
  const tail = unnamed === 0 ? '' : `\n| (unnamed PLT stubs, sum of their moves) | | | ${signed(unnamed)} |`;
  return `#### \`${c.bench}\` (${c.row === 'lto' ? 'thin-LTO' : 'no-LTO'}; total ${fmt(m.total)} -> ${fmt(b.total)}, ${signed(b.total - m.total)})\n\n| function | exclusive Ir before | exclusive Ir leaf pool | change |\n|---|---:|---:|---:|\n${rows.map((r) => `| \`${short(r.k)}\` | ${fmt(r.a)} | ${fmt(r.b)} | ${signed(r.b - r.a)} |`).join('\n')}${tail}`;
}).join('\n\n');


const controlBlock = [
  `Control: the perf-gate run of the previous pull request of this change (#346, run \`${RUNS.ctrl.id}\`, commit \`${RUNS.ctrl.sha}\`, same production source and tests) compared with this run, job-exact over the 106 gate benches and the 2 production benches of each row (${ctrlCompared} values): ${ctrlRows.length} differ.`,
  '',
  '| row | bench | before `' + RUNS.base.sha + '` | control `' + RUNS.ctrl.sha + '` | this run `' + RUNS.pool.sha + '` |',
  '|---|---|---:|---:|---:|',
  ...ctrlRows.map((r) => `| ${r.job === 'lto' ? 'thin-LTO' : 'no-LTO'} ${r.kind} | \`${r.bench}\` | ${fmt(r.base)} | ${fmt(r.ctrl)} | ${fmt(r.pool)} |`),
].join('\n');

const csvRows = ['row,benchmark,before_ir,leaf_pool_ir,delta_ir,delta_pct_denominator_before_ir'];
for (const job of ['lto', 'nolto']) {
  for (const b of [...gate[job].base.keys()].sort()) {
    const a = gate[job].base.get(b); const c = gate[job].pool.get(b);
    csvRows.push(`gate-${job},${b},${a},${c},${c - a},${a === 0 ? 'n/a' : pct(c - a, a)}`);
  }
}
for (const job of ['lto', 'nolto']) {
  for (const b of ['sefer_cold_alloc_free_256x16b', 'mimalloc_cold_alloc_free_256x16b']) {
    const a = prod[job].base.get(b); const c = prod[job].pool.get(b);
    csvRows.push(`production-${job},${b},${a},${c},${c - a},${pct(c - a, a)}`);
  }
}
const csv = `${csvRows.join('\n')}\n`;

const BLOCKS = { summary, hist: histBlock, control: controlBlock, pairs: pairBlock, functions: fnBlock };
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
  console.log('p254_leafpool_ir_report: ok');
} else {
  writeFileSync(new URL(REPORT, perf), mdNew);
  writeFileSync(new URL(CSV, perf), csv);
  console.log(`p254_leafpool_ir_report: wrote ${REPORT} and ${CSV}`);
}
