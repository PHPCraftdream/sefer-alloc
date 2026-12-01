// Task #252 lever B: derives the instruction-count, page-fault and paired-time tables of the sidecar slab pool from committed raw
// data only (GitHub Actions perf-gate logs, Callgrind output files and the paired rotation's JSON lines, all gzip). Never launches a benchmark.
// Usage: node scripts/p256_sidecar_slab_report.mjs           (regenerate the CSV and the report's generated blocks)
//        node scripts/p256_sidecar_slab_report.mjs --check   (fail if committed outputs differ from regeneration)
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const perf = new URL('../docs/perf/', import.meta.url);
const REPORT = 'P256_SIDECAR_SLAB.md';
const CSV = 'P256_SIDECAR_SLAB_summary.csv';
const read = (name) => gunzipSync(readFileSync(new URL(name, perf))).toString('utf8');
const assert = (ok, message) => { if (!ok) throw new Error(`p256_sidecar_slab_report: ${message}`); };
const fmt = (n) => n.toLocaleString('en-US');
const signed = (n) => (n > 0 ? `+${fmt(n)}` : fmt(n));
const pct = (n, d) => { assert(d !== 0, 'zero denominator'); return `${(100 * n / d).toFixed(3)}%`; };
const strip = (s) => s.replace(/\x1b\[[0-9;]*[A-Za-z]/g, '');

// ---- identity of the measured data (checked against the logs themselves) ----
const RUNS = {
  base: { id: '46573720273', sha: 'b270adc', log: 'P256_perfgate_base_46573720273.log.gz' },
  head: { id: '46578051106', sha: '2892f7e', log: 'P256_perfgate_head_46578051106.log.gz' },
};
const PAIRED = { id: '46579088490', raw: 'P256_g1_sidecar_paired_46579088490_raw.jsonl.gz' };
// Constant instruction cost of one sidecar registration (the pool entry check), per gate row.
const REG = { lto: 9, nolto: 31 };
const SPAN = 'SmallSidecarBacking>::take_slab_span';
// Callgrind pairs. `expect`: [function, change of exclusive Ir, calls before, calls after]; a name starting with `=` must equal
// the function name exactly. `exact`: the set of moved functions is exactly the listed one; otherwise the listed functions are the
// mechanism and the sum rule is checked on the total only.
const CG = [
  { row: 'nolto', bench: 'dealloc_free_only_16b_n1', total: 31, exact: true, label: 'no-LTO gate `dealloc_free_only_16b_n1`',
    expect: [[SPAN, 22, 0, 1], ['SmallSidecar>::allocate', 9, 1, 1]] },
  { row: 'lto', bench: 'dealloc_free_only_16b_n1', total: 9, exact: true, label: 'thin-LTO gate `dealloc_free_only_16b_n1`',
    expect: [['RouteDirectory>::register_route', 9, 1, 1]] },
  { row: 'nolto', bench: 'large_cache_hit_only_4mib', total: 31, exact: true, label: 'no-LTO gate `large_cache_hit_only_4mib`',
    expect: [[SPAN, 22, 0, 1], ['SmallSidecar>::allocate', 9, 1, 1]] },
  { row: 'lto', bench: 'large_cache_hit_only_4mib', total: 152, exact: true, label: 'thin-LTO gate `large_cache_hit_only_4mib`',
    expect: [['EntryHandle>::free_sidecar', 135, 0, 9], ['RouteDirectory>::register_route', 44, 10, 10], ['RouteRegistration as core::ops::drop::Drop>::drop', -27, 9, 9]] },
  { row: 'nolto', bench: 'decomp_full_cycle_8x', total: 289, exact: false, label: 'no-LTO gate `decomp_full_cycle_8x`',
    expect: [[SPAN, 768, 0, 15], ['api::decommit::try_decommit', 640, 0, 10], ['SmallSidecarBacking>::give_slab_span', 430, 0, 10], ['os::unix::reserve_aligned_raw', -510, 31, 21],
      ['api::reserve::reserve_aligned', -500, 15, 5], ['=mmap', -260, 31, 21], ['=madvise', 66, 11, 22], ['=munmap', -60, 20, 10]] },
  { row: 'lto', bench: 'decomp_full_cycle_8x', total: 143, exact: false, label: 'thin-LTO gate `decomp_full_cycle_8x`',
    expect: [['EntryHandle>::free_sidecar', 850, 0, 10], ['os::unix::reserve_aligned_raw', -500, 31, 21], ['RouteDirectory>::register_route', 417, 15, 15], ['=mmap', -260, 31, 21],
      ['os::unix::release_reservation', -250, 20, 10], ['=madvise', 66, 11, 22], ['=munmap', -60, 20, 10]] },
];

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
const matcher = (spec) => (spec.startsWith('=') ? (k) => k === spec.slice(1) : (k) => k.endsWith(spec));
const keysOf = (cgs, spec) => [...new Set([...cgs.excl.keys(), ...cgs.callsTo.keys()])].filter(matcher(spec));

// ---- derive the instruction counts ----
const logs = {};
for (const [side, r] of Object.entries(RUNS)) {
  logs[side] = read(r.log);
  assert(logs[side].includes(r.sha), `${side}: log does not carry commit ${r.sha}`);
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
const EXPECT_SHAPE = {
  lto: '-4:1 0:33 9:49 18:1 24:6 25:1 27:2 38:4 129:1 136:3 143:1 152:1 257:1 624:1 1280:1',
  nolto: '0:34 31:69 93:2 289:1',
};
for (const job of ['lto', 'nolto']) assert(histShape(job) === EXPECT_SHAPE[job], `${job} delta histogram moved: ${histShape(job)}`);
// no bench of a row is cheaper, none moves by a negative amount except the one the report names
for (const job of ['lto', 'nolto']) {
  for (const [d, names] of hist[job]) if (d < 0) assert(job === 'lto' && d === -4 && names.join() === 'r19_prf01_joined_producer_same_word', `${job}: unexpected negative delta ${d}: ${names.join()}`);
  assert(hist[job].get(REG[job])?.length >= 40, `${job}: fewer than 40 benches carry the constant registration cost ${REG[job]}`);
}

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
// the cost is per registration, not per operation: free-count scaling benches carry the same constant
const SCALING = ['dealloc_free_only_16b_n1', 'dealloc_free_only_16b_n8', 'dealloc_free_only_16b_n9', 'dealloc_free_only_16b_n16', 'dealloc_free_only_16b_n17', 'dealloc_free_only_16b_n32'];
for (const job of ['lto', 'nolto']) for (const b of SCALING) assert(delta(job, b) === REG[job], `${job}: ${b} changed by ${delta(job, b)}, not by the registration constant ${REG[job]}`);
const SC = 'sefer_cold_alloc_free_256x16b'; const MI = 'mimalloc_cold_alloc_free_256x16b';
assert(prod.lto.head.get(SC) - prod.lto.base.get(SC) === 11 && prod.nolto.head.get(SC) - prod.nolto.base.get(SC) === 32, 'production rows moved by other than +11 (thin-LTO) and +32 (no-LTO)');
assert(prod.lto.head.get(SC) < prod.lto.head.get(MI) && prod.nolto.head.get(SC) < prod.nolto.head.get(MI), 'a sefer production row is not below mimalloc');

// ---- Callgrind mechanism ----
const cgRows = [];
for (const c of CG) {
  const m = callgrind(read(`P256_callgrind_${c.row}_base_${c.bench}.out.gz`));
  const b = callgrind(read(`P256_callgrind_${c.row}_head_${c.bench}.out.gz`));
  assert(m.total === gate[c.row].base.get(c.bench) && b.total === gate[c.row].head.get(c.bench), `${c.row}/${c.bench}: callgrind total does not match the logged Ir`);
  assert(b.total - m.total === c.total, `${c.row}/${c.bench}: total change is ${b.total - m.total}, not ${c.total}`);
  const rows = [];
  for (const [spec, d, cb, ca] of c.expect) {
    const ks = keysOf(b, spec).concat(keysOf(m, spec)); const uniq = [...new Set(ks)];
    assert(uniq.length === 1, `${c.row}/${c.bench}: ${spec} matches ${uniq.length} functions`);
    const k = uniq[0];
    assert((b.excl.get(k) ?? 0) - (m.excl.get(k) ?? 0) === d, `${c.row}/${c.bench}: ${spec} changed by ${(b.excl.get(k) ?? 0) - (m.excl.get(k) ?? 0)}, not ${d}`);
    assert((m.callsTo.get(k) ?? 0) === cb && (b.callsTo.get(k) ?? 0) === ca, `${c.row}/${c.bench}: ${spec} calls ${m.callsTo.get(k) ?? 0} -> ${b.callsTo.get(k) ?? 0}, not ${cb} -> ${ca}`);
    rows.push({ k, spec, d, cb, ca });
  }
  if (c.exact) {
    const keys = new Set([...m.excl.keys(), ...b.excl.keys()]);
    const moved = [...keys].filter((k) => (m.excl.get(k) ?? 0) !== (b.excl.get(k) ?? 0));
    assert(moved.length === rows.length && moved.every((k) => rows.some((r) => r.k === k)), `${c.row}/${c.bench}: moved functions differ from the expected set: ${moved.join(', ')}`);
    assert(rows.reduce((a, r) => a + r.d, 0) === c.total, `${c.row}/${c.bench}: listed changes do not sum to the total`);
  }
  cgRows.push({ c, rows, totalBase: m.total, totalHead: b.total });
}
const short = (k) => k.replace(/^<(?:\w+::)*(\w+) as core::ops::drop::Drop>::drop$/, '$1 (Drop)::drop').replace(/^<(?:\w+::)*(\w+)>::/, '').replace(/^(?:\w+::)+(\w+)$/, '$1');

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
const med = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];
const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
const of = (sc, label, key) => REPS.map((rep) => cell(sc, label, rep)[key]);
const faultTable = SCS.map((sc) => {
  const f = Object.fromEntries(LABELS.map((l) => [l, med(of(sc, l, 'faults'))]));
  const k = Object.fromEntries(LABELS.map((l) => [l, mean(of(sc, l, 'kernel_ms'))]));
  const rss = Object.fromEntries(LABELS.map((l) => [l, med(of(sc, l, 'peak_rss')) / 1048576]));
  return { sc, f, k, rss };
});
// the mechanism claim: the head arm takes fewer page faults than the base arm in every scenario, the control arm none fewer than a handful
for (const r of faultTable) {
  assert(r.f.head < r.f.base - 100, `${r.sc}: the head arm does not take at least 100 fewer page faults than the base arm`);
  assert(Math.abs(r.f.ctl - r.f.base) <= 5, `${r.sc}: the control arm differs from the base arm by more than 5 page faults`);
}
const FR = (n) => fmt(n);

// ---- generated blocks ----
const prodRow = (label, job) => {
  const a = prod[job].base.get(SC); const b = prod[job].head.get(SC); const mi = prod[job].head.get(MI);
  return `| ${label} (Ir) | ${fmt(a)} | ${fmt(b)} | ${signed(b - a)} (${pct(b - a, a)} of ${fmt(a)}) | ${fmt(mi)} |`;
};
const summary = [
  `| quantity | before \`${RUNS.base.sha}\` | slab pool \`${RUNS.head.sha}\` | change | mimalloc, same run |`,
  '|---|---:|---:|---|---:|',
  prodRow('production no-LTO, sefer cold_alloc_free_256x16b', 'nolto'),
  prodRow('production thin-LTO, sefer cold_alloc_free_256x16b', 'lto'),
].join('\n');
const histBlock = ['thin-LTO', 'no-LTO'].map((label, i) => {
  const job = i === 0 ? 'lto' : 'nolto';
  const rs = [...hist[job]].sort(([x], [y]) => x - y).map(([d, names]) => `| ${signed(d)} | ${names.length} | ${names.slice(0, 3).map((n) => `\`${n}\``).join(', ')}${names.length > 3 ? ', ...' : ''} |`);
  return `Gate row ${label}, 106 benches, change of the instruction count per bench (slab pool minus before):\n\n| change (Ir) | benches | examples |\n|---|---:|---|\n${rs.join('\n')}`;
}).join('\n\n');
const pairBlock = [
  '| row | difference of two benches that share a prefix | before | slab pool |',
  '|---|---|---:|---:|',
  ...pairRows.map((r) => `| ${r.job === 'lto' ? 'thin-LTO' : 'no-LTO'} | \`${r.full}\` minus \`${r.prefix}\` (Ir) | ${fmt(r.m)} | ${fmt(r.b)} |`),
].join('\n');
const fnBlock = cgRows.map((r) => [
  `${r.c.label}: total ${fmt(r.totalBase)} -> ${fmt(r.totalHead)} (${signed(r.c.total)} Ir, ${r.c.exact ? 'these functions are the only ones that moved' : 'mechanism functions; the listed ones are asserted, others not'}).`,
  '',
  '| function | exclusive Ir change | calls before | calls after |',
  '|---|---:|---:|---:|',
  ...r.rows.map((x) => `| \`${short(x.k)}\` | ${signed(x.d)} | ${fmt(x.cb)} | ${fmt(x.ca)} |`),
].join('\n')).join('\n\n');
const pairedBlock = [
  '| scenario | head/base | ctl/base (noise floor) | base/mi | head/mi | head faster than base in | interval of head/base |',
  '|---|---|---|---|---|---:|---|',
  ...pairedTable.map((r) => `| ${r.sc} | ${fr(r.hb)} | ${fr(r.cb)} | ${fr(r.bm)} | ${fr(r.hm)} | ${r.faster}/${REPS.length} | ${verdict(r.hb)} |`),
].join('\n');
const faultBlock = [
  '| scenario | page faults head / base / ctl / mi (median of 12) | change head - base | kernel_ms head / base / mi (mean of 12) | peak RSS MiB head / base / mi (median of 12) |',
  '|---|---|---:|---|---|',
  ...faultTable.map((r) => `| ${r.sc} | ${FR(r.f.head)} / ${FR(r.f.base)} / ${FR(r.f.ctl)} / ${FR(r.f.mi)} | ${signed(r.f.head - r.f.base)} (${pct(r.f.head - r.f.base, r.f.base)} of ${FR(r.f.base)}) | ${r.k.head.toFixed(1)} / ${r.k.base.toFixed(1)} / ${r.k.mi.toFixed(1)} | ${r.rss.head.toFixed(1)} / ${r.rss.base.toFixed(1)} / ${r.rss.mi.toFixed(1)} |`),
].join('\n');

const csvRows = ['section,benchmark,before_ir,after_ir,delta_ir,delta_pct_denominator_before_ir'];
for (const job of ['lto', 'nolto']) {
  for (const b of [...gate[job].base.keys()].sort()) {
    const a = gate[job].base.get(b); const c = gate[job].head.get(b);
    csvRows.push(`gate-${job},${b},${a},${c},${c - a},${a === 0 ? 'n/a' : pct(c - a, a)}`);
  }
}
for (const job of ['lto', 'nolto']) {
  for (const b of [SC, MI]) {
    const a = prod[job].base.get(b); const c = prod[job].head.get(b);
    csvRows.push(`production-${job},${b},${a},${c},${c - a},${pct(c - a, a)}`);
  }
}
csvRows.push('', 'section,scenario,ratio,ci_lo,ci_hi,n');
for (const r of pairedTable) {
  for (const [name, s] of [['head_over_base', r.hb], ['ctl_over_base', r.cb], ['base_over_mi', r.bm], ['head_over_mi', r.hm]]) csvRows.push(`paired-${name},${r.sc},${f3(s.r)},${f3(s.lo)},${f3(s.hi)},${REPS.length}`);
}
csvRows.push('', 'section,scenario,faults_head,faults_base,faults_ctl,faults_mi,kernel_ms_head,kernel_ms_base,kernel_ms_mi,peak_rss_mib_head,peak_rss_mib_base,peak_rss_mib_mi');
for (const r of faultTable) csvRows.push(`faults,${r.sc},${r.f.head},${r.f.base},${r.f.ctl},${r.f.mi},${r.k.head.toFixed(1)},${r.k.base.toFixed(1)},${r.k.mi.toFixed(1)},${r.rss.head.toFixed(1)},${r.rss.base.toFixed(1)},${r.rss.mi.toFixed(1)}`);
const csv = `${csvRows.join('\n')}\n`;

const BLOCKS = { summary, hist: histBlock, pairs: pairBlock, functions: fnBlock, paired: pairedBlock, faults: faultBlock };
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
  console.log('p256_sidecar_slab_report: ok');
} else {
  writeFileSync(new URL(REPORT, perf), mdNew);
  writeFileSync(new URL(CSV, perf), csv);
  console.log(`p256_sidecar_slab_report: wrote ${REPORT} and ${CSV}`);
}
