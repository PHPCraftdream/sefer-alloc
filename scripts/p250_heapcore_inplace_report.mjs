// Task #239: derives the in-place HeapCore measurement tables from committed raw data only (GitHub Actions perf-gate
// logs and Callgrind output files, all gzip). Never launches a benchmark.
// Usage: node scripts/p250_heapcore_inplace_report.mjs           (regenerate the CSV and the report's generated blocks)
//        node scripts/p250_heapcore_inplace_report.mjs --check   (fail if committed outputs differ from regeneration)
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const perf = new URL('../docs/perf/', import.meta.url);
const REPORT = 'P250_HEAPCORE_IN_PLACE.md';
const CSV = 'P250_HEAPCORE_IN_PLACE_summary.csv';
const read = (name) => gunzipSync(readFileSync(new URL(name, perf))).toString('utf8');
const assert = (ok, message) => { if (!ok) throw new Error(`p250_heapcore_inplace_report: ${message}`); };
const fmt = (n) => n.toLocaleString('en-US');
const signed = (n) => (n > 0 ? `+${fmt(n)}` : fmt(n));
const pct = (n, d) => { assert(d !== 0, 'zero denominator'); return `${(100 * n / d).toFixed(2)}%`; };
const strip = (s) => s.replace(/\x1b\[[0-9;]*[A-Za-z]/g, '');

// ---- identity of the measured data (checked against the logs themselves) ----
const RUNS = {
  main: { id: '46386174217', sha: '551fae4d', log: 'P250_perfgate_main_46386174217.log.gz' },
  branch: { id: '46399603293', sha: '3b38867e', log: 'P250_perfgate_branch_46399603293.log.gz' },
};
const CG_BENCHES = ['small_churn_16b', 'alloc_magazine_hit_only_16b', 'dealloc_free_only_16b'];
const cgFile = (side, bench) => `P250_callgrind_nolto_${side}_${bench}.out.gz`;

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

// ---- derive everything ----
const logs = {};
for (const [side, r] of Object.entries(RUNS)) {
  logs[side] = read(r.log);
  assert(logs[side].includes(r.sha.slice(0, 7)), `${side}: log does not carry commit ${r.sha}`);
}
const gate = {}; const prod = {};
for (const job of ['lto', 'nolto']) {
  gate[job] = { main: parseGate(logs.main, job), branch: parseGate(logs.branch, job) };
  assert(gate[job].main.size === 106 && gate[job].branch.size === 106, `${job}: expected 106 benches in both logs`);
  for (const k of gate[job].main.keys()) assert(gate[job].branch.has(k), `${job}: bench ${k} missing in the branch log`);
  prod[job] = { main: parseProduction(logs.main, job), branch: parseProduction(logs.branch, job) };
  for (const side of ['main', 'branch']) for (const b of ['sefer_cold_alloc_free_256x16b', 'mimalloc_cold_alloc_free_256x16b']) assert(prod[job][side].has(b), `production ${job}/${side}: ${b} missing`);
  assert(prod[job].main.get('mimalloc_cold_alloc_free_256x16b') === prod[job].branch.get('mimalloc_cold_alloc_free_256x16b'), `${job}: mimalloc reference moved between runs`);
}
const delta = (job, b) => gate[job].branch.get(b) - gate[job].main.get(b);
const hist = {};
for (const job of ['lto', 'nolto']) {
  hist[job] = new Map();
  for (const b of [...gate[job].main.keys()].sort()) {
    const d = delta(job, b);
    if (!hist[job].has(d)) hist[job].set(d, []);
    hist[job].get(d).push(b);
  }
}
const histShape = (job) => [...hist[job]].sort(([x], [y]) => x - y).map(([d, v]) => `${d}:${v.length}`).join(' ');
assert(histShape('lto') === '-157:1 -155:22 -16:30 0:34 8:19', `thin-LTO delta histogram moved: ${histShape('lto')}`);
assert(histShape('nolto') === '-779:1 -777:22 -2:16 0:46 46:3 48:18', `no-LTO delta histogram moved: ${histShape('nolto')}`);

// the per-operation cost is unchanged: differences of paired benches (same shared prefix) are equal in both runs
const PAIRS = [['alloc_magazine_hit_only_16b', 'alloc_magazine_prefill_only_16b'], ['dealloc_free_only_16b', 'dealloc_prealloc_only_16b']];
const pairRows = [];
for (const job of ['lto', 'nolto']) {
  for (const [full, prefix] of PAIRS) {
    const m = gate[job].main.get(full) - gate[job].main.get(prefix);
    const b = gate[job].branch.get(full) - gate[job].branch.get(prefix);
    assert(m === b, `${job}: ${full} minus ${prefix} moved (${m} -> ${b})`);
    pairRows.push({ job, full, prefix, m, b });
  }
}
const ph = { lto: prod.lto, nolto: prod.nolto };
const SC = 'sefer_cold_alloc_free_256x16b';
assert(ph.lto.main.get(SC) === 29562 && ph.lto.branch.get(SC) === 29400, 'thin-LTO production row moved');
assert(ph.nolto.main.get(SC) === 30580 && ph.nolto.branch.get(SC) === 29779, 'no-LTO production row moved');
assert(ph.nolto.main.get('mimalloc_cold_alloc_free_256x16b') === 29997 && ph.lto.main.get('mimalloc_cold_alloc_free_256x16b') === 29996, 'mimalloc reference moved');

const cg = {};
for (const side of ['main', 'branch']) for (const b of CG_BENCHES) {
  cg[`${side}/${b}`] = callgrind(read(cgFile(side, b)));
  assert(cg[`${side}/${b}`].total === gate.nolto[side].get(b), `callgrind total of ${side}/${b} does not match the logged Ir`);
}
const C = (side, b) => cg[`${side}/${b}`];
// mechanism asserts (every claim the report's prose makes)
{
  const m = C('main', 'small_churn_16b'); const b = C('branch', 'small_churn_16b');
  assert(b.excl.get(MEMCPY) - m.excl.get(MEMCPY) === -773, 'small_churn_16b: memcpy delta is not -773');
  assert(find(b.excl, 'HeapCore::init_in_with_config').length === 1 && find(m.excl, 'HeapCore::init_in_with_config').length === 0, 'small_churn_16b: init_in_with_config not branch-only');
  assert(find(m.excl, 'HeapCore::new_with_config').length === 1 && find(b.excl, 'HeapCore::new_with_config').length === 0, 'small_churn_16b: new_with_config not main-only');
  assert(b.total - m.total === -777, 'small_churn_16b: total delta is not -777');
  const mcM = m.callers.get(MEMCPY); const mcB = b.callers.get(MEMCPY);
  const ctorM = mcM.get(find(mcM, 'HeapCore::new_with_config')[0]); const ctorB = mcB.get(find(mcB, 'HeapCore::init_in_with_config')[0]);
  assert(ctorM.calls === 3 && ctorM.ir === 328 && ctorB.calls === 3 && ctorB.ir === 328, 'small_churn_16b: constructor memcpy calls are not 3 calls / 328 Ir in both builds');
  const claimM = mcM.get(find(mcM, 'HeapRegistry::claim_impl::<..>')[0]);
  assert(claimM.calls === 1 && claimM.ir === 773 && find(mcB, 'HeapRegistry::claim_impl::<..>').length === 0, 'small_churn_16b: the claim_impl memcpy is not exactly the removed 773 Ir call');
}
{
  const m = C('main', 'alloc_magazine_hit_only_16b'); const b = C('branch', 'alloc_magazine_hit_only_16b');
  assert(b.total - m.total === 48, 'alloc_magazine_hit_only_16b: total delta is not +48');
  const key = (x) => find(x.callers.get(MEMCPY), 'HeapRegistry::dbg_claim_lease')[0];
  const em = m.callers.get(MEMCPY).get(key(m)); const eb = b.callers.get(MEMCPY).get(key(b));
  assert(em.calls === 2 && eb.calls === 3, 'alloc_magazine_hit_only_16b: dbg_claim_lease memcpy calls are not 2 -> 3');
  assert(em.ir === 922 && eb.ir === 951, 'alloc_magazine_hit_only_16b: dbg_claim_lease memcpy Ir are not 922 -> 951');
  const ac = (x) => x.callers.get(MEMCPY).get(find(x.callers.get(MEMCPY), 'AllocCore::new_with_config_and_owner')[0]);
  assert(ac(m).ir === 380 && ac(b).ir === 404, 'alloc_magazine_hit_only_16b: AllocCore constructor memcpy Ir are not 380 -> 404');
  for (const x of [m, b]) {
    const owner = x.callers.get(find(x.callers, 'AllocCore::new_with_owner')[0]);
    assert(owner && find(owner, 'HeapRegistry::dbg_claim_lease').length === 1, 'alloc_magazine_hit_only_16b: the helper does not call AllocCore::new_with_owner directly');
  }
}
{
  const m = C('main', 'dealloc_free_only_16b'); const b = C('branch', 'dealloc_free_only_16b');
  assert(b.total - m.total === -2, 'dealloc_free_only_16b: total delta is not -2');
}

// ---- generated blocks ----
const SIDE_LABEL = { main: `main \`${RUNS.main.sha}\``, branch: `branch \`${RUNS.branch.sha}\`` };
const prodRow = (label, job) => {
  const a = ph[job].main.get(SC); const b = ph[job].branch.get(SC);
  return `| ${label} (Ir) | ${fmt(a)} | ${fmt(b)} | ${signed(b - a)} (${pct(b - a, a)} of ${fmt(a)}) |`;
};
const summary = [
  `| quantity | ${SIDE_LABEL.main} | ${SIDE_LABEL.branch} | change |`,
  '|---|---:|---:|---|',
  prodRow('production no-LTO, sefer cold_alloc_free_256x16b', 'nolto'),
  prodRow('production thin-LTO, sefer cold_alloc_free_256x16b', 'lto'),
  `| mimalloc cold_alloc_free_256x16b, no-LTO / thin-LTO (Ir) | ${fmt(ph.nolto.main.get('mimalloc_cold_alloc_free_256x16b'))} / ${fmt(ph.lto.main.get('mimalloc_cold_alloc_free_256x16b'))} | same | 0 |`,
  `| no-LTO sefer / mimalloc (Ir ratio, numerator ${fmt(ph.nolto.main.get(SC))} resp. ${fmt(ph.nolto.branch.get(SC))}, denominator 29,997) | ${(ph.nolto.main.get(SC) / 29997).toFixed(3)} | ${(ph.nolto.branch.get(SC) / 29997).toFixed(3)} | |`,
  `| thin-LTO sefer / mimalloc (Ir ratio, numerator ${fmt(ph.lto.main.get(SC))} resp. ${fmt(ph.lto.branch.get(SC))}, denominator 29,996) | ${(ph.lto.main.get(SC) / 29996).toFixed(3)} | ${(ph.lto.branch.get(SC) / 29996).toFixed(3)} | |`,
].join('\n');

const histBlock = ['thin-LTO', 'no-LTO'].map((label, i) => {
  const job = i === 0 ? 'lto' : 'nolto';
  const rows = [...hist[job]].sort(([x], [y]) => x - y).map(([d, names]) => `| ${signed(d)} | ${names.length} | ${names.slice(0, 3).map((n) => `\`${n}\``).join(', ')}${names.length > 3 ? ', ...' : ''} |`);
  return `Gate row ${label}, 106 benches, change of the instruction count per bench (branch minus main):\n\n| change (Ir) | benches | examples |\n|---|---:|---|\n${rows.join('\n')}`;
}).join('\n\n');

const pairBlock = [
  '| row | difference of two benches that share a prefix | main | branch |',
  '|---|---|---:|---:|',
  ...pairRows.map((r) => `| ${r.job === 'lto' ? 'thin-LTO' : 'no-LTO'} | \`${r.full}\` minus \`${r.prefix}\` (Ir) | ${fmt(r.m)} | ${fmt(r.b)} |`),
].join('\n');

const fnBlock = CG_BENCHES.map((bench) => {
  const m = C('main', bench); const b = C('branch', bench);
  const keys = new Set([...m.excl.keys(), ...b.excl.keys()]);
  const rows = [...keys].map((k) => ({ k, a: m.excl.get(k) ?? 0, b: b.excl.get(k) ?? 0 })).filter((r) => r.a !== r.b)
    .sort((x, y) => Math.abs(y.b - y.a) - Math.abs(x.b - x.a) || x.k.localeCompare(y.k));
  assert(rows.reduce((n, r) => n + r.b - r.a, 0) === b.total - m.total, `${bench}: per-function deltas do not sum to the total delta`);
  const memcpy = [...new Set([...(m.callers.get(MEMCPY) ?? new Map()).keys(), ...(b.callers.get(MEMCPY) ?? new Map()).keys()])].sort();
  const callerRows = memcpy.map((k) => {
    const x = m.callers.get(MEMCPY)?.get(k) ?? { calls: 0, ir: 0 }; const y = b.callers.get(MEMCPY)?.get(k) ?? { calls: 0, ir: 0 };
    return `| \`${short(k)}\` | ${x.calls} / ${y.calls} | ${fmt(x.ir)} / ${fmt(y.ir)} |`;
  });
  return `#### \`${bench}\` (no-LTO; total ${fmt(m.total)} -> ${fmt(b.total)}, ${signed(b.total - m.total)})\n\n| function | exclusive Ir main | exclusive Ir branch | change |\n|---|---:|---:|---:|\n${rows.map((r) => `| \`${short(r.k)}\` | ${fmt(r.a)} | ${fmt(r.b)} | ${signed(r.b - r.a)} |`).join('\n')}\n\nCallers of \`${MEMCPY}\` (main / branch):\n\n| caller | calls | inclusive Ir |\n|---|---:|---:|\n${callerRows.join('\n')}`;
}).join('\n\n');

const csvRows = ['row,benchmark,main_ir,branch_ir,delta_ir,delta_pct_denominator_main_ir'];
for (const job of ['lto', 'nolto']) {
  for (const b of [...gate[job].main.keys()].sort()) {
    const a = gate[job].main.get(b); const c = gate[job].branch.get(b);
    csvRows.push(`gate-${job},${b},${a},${c},${c - a},${a === 0 ? 'n/a' : pct(c - a, a)}`);
  }
}
for (const job of ['lto', 'nolto']) {
  for (const b of ['sefer_cold_alloc_free_256x16b', 'mimalloc_cold_alloc_free_256x16b']) {
    const a = prod[job].main.get(b); const c = prod[job].branch.get(b);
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
  console.log('p250_heapcore_inplace_report: ok');
} else {
  writeFileSync(new URL(REPORT, perf), mdNew);
  writeFileSync(new URL(CSV, perf), csv);
  console.log(`p250_heapcore_inplace_report: wrote ${REPORT} and ${CSV}`);
}
