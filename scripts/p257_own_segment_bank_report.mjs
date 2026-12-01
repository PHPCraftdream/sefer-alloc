// Task #247: derives the instruction-count, Callgrind, page-fault and paired-time tables of the own-segment bank from committed raw
// data only (GitHub Actions perf-gate logs, Callgrind output files, the paired rotation's JSON lines, a disassembly; all gzip).
// Never launches a benchmark.
// Usage: node scripts/p257_own_segment_bank_report.mjs           (regenerate the CSV and the report's generated blocks)
//        node scripts/p257_own_segment_bank_report.mjs --check   (fail if committed outputs differ from regeneration)
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const perf = new URL('../docs/perf/', import.meta.url);
const REPORT = 'P257_OWN_SEGMENT_BANK.md';
const CSV = 'P257_OWN_SEGMENT_BANK_summary.csv';
const read = (name) => gunzipSync(readFileSync(new URL(name, perf))).toString('utf8');
const readPlain = (name) => readFileSync(new URL(name, perf), 'utf8').replaceAll('\r\n', '\n');
const assert = (ok, message) => { if (!ok) throw new Error(`p257_own_segment_bank_report: ${message}`); };
const fmt = (n) => n.toLocaleString('en-US');
const signed = (n) => (n > 0 ? `+${fmt(n)}` : fmt(n));
const pct = (n, d, digits = 3) => { assert(d !== 0, 'zero denominator'); return `${(100 * n / d).toFixed(digits)}%`; };
const strip = (s) => s.replace(/\x1b\[[0-9;]*[A-Za-z]/g, '');

// ---- identity of the measured data (checked against the logs themselves) ----
const RUNS = {
  base: { id: '46610422312', sha: '0263336', log: 'P257_perfgate_base_46610422312.log.gz' },
  head: { id: '46625254740', sha: 'fbcbe1d', log: 'P257_perfgate_head_46625254740.log.gz' },
};
const PAIRED = { id: '46625181939', raw: 'P257_g1_bank_paired_46625181939_raw.jsonl.gz' };
const SC = 'sefer_cold_alloc_free_256x16b'; const MI = 'mimalloc_cold_alloc_free_256x16b';
const LANE = 'dealloc_fast::';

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

// ---- Callgrind: exclusive Ir per function, calls per callee, total ----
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
  const ev = /^events:\s*(.*)$/m.exec(text)[1].trim().split(/\s+/);
  const tot = /^(?:totals|summary):\s*(.*)$/m.exec(text)[1].trim().split(/\s+/).map(Number)[ev.indexOf('Ir')];
  assert(tot === total, `callgrind total line ${tot} differs from the sum of the exclusive costs ${total}`);
  return { excl, callsTo, total };
}
const ex = (cg, spec) => { const k = [...cg.excl.keys()].filter((x) => x.includes(spec)); assert(k.length <= 1, `${spec} matches ${k.length} functions`); return k.length ? cg.excl.get(k[0]) : 0; };
const calls = (cg, spec) => { const k = [...cg.callsTo.keys()].filter((x) => x.includes(spec)); assert(k.length <= 1, `${spec} matches ${k.length} callees`); return k.length ? cg.callsTo.get(k[0]) : 0; };

// ---- derive the instruction counts of the perf-gate ----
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
  for (const side of ['base', 'head']) for (const b of [SC, MI]) assert(prod[job][side].has(b), `production ${job}/${side}: ${b} missing`);
  assert(prod[job].base.get(MI) === prod[job].head.get(MI), `${job}: mimalloc reference moved between runs`);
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
const EXPECT_SHAPE = { lto: '-188:1 -134:2 -69:1 -68:14 -67:7 -66:6 -65:7 -53:3 -29:1 0:31 7:12 20:7 33:5 111:4 124:1 215:1 265:1 540:1 1073:1', nolto: '-623:1 -156:2 -75:15 -74:7 -73:6 -72:7 -60:3 -36:1 0:31 7:13 21:7 22:1 35:5 126:2 141:1 246:1 288:1 581:1 1196:1' };
for (const job of ['lto', 'nolto']) assert(histShape(job) === EXPECT_SHAPE[job], `${job} delta histogram moved: ${histShape(job)}`);

// hot paths per operation: the cost is a constant of the heap, not of the operation count
const SCALING = ['dealloc_free_only_16b_n8', 'dealloc_free_only_16b_n9', 'dealloc_free_only_16b_n16', 'dealloc_free_only_16b_n17', 'dealloc_free_only_16b_n32'];
const SCALING_BIG = ['dealloc_free_only_1088_16b_n17', 'dealloc_free_only_1088_16b_n32', 'dealloc_free_only_1088_16b_n64', 'dealloc_free_only_1088_16b_n256', 'dealloc_free_only_1088_16b_n1024'];
const scaling = [];
for (const job of ['lto', 'nolto']) {
  for (const [label, set] of [['16 B, 8 to 32 frees', SCALING], ['1088 B, 17 to 1024 frees', SCALING_BIG]]) {
    const ds = set.map((b) => delta(job, b));
    assert(new Set(ds).size === 1, `${job}: ${label}: the change moves with the number of operations (${ds.join(', ')})`);
    scaling.push({ job, label, d: ds[0], n: set.length });
  }
}
const HOT = ['dealloc_own_thread_body_only_16b', 'dealloc_contains_base_probe_only_16b'];
const hot = [];
for (const job of ['lto', 'nolto']) for (const b of HOT) { assert(delta(job, b) === 7, `${job}: ${b} changed by ${delta(job, b)}, not by 7`); hot.push({ job, b, base: gate[job].base.get(b), head: gate[job].head.get(b) }); }
assert(prod.lto.head.get(SC) < prod.lto.head.get(MI) && prod.nolto.head.get(SC) < prod.nolto.head.get(MI), 'a sefer production row is not below mimalloc');
const productionDeltas = { lto: prod.lto.head.get(SC) - prod.lto.base.get(SC), nolto: prod.nolto.head.get(SC) - prod.nolto.base.get(SC) };
assert(productionDeltas.lto === -65 && productionDeltas.nolto === -72, `production rows moved by ${productionDeltas.lto} and ${productionDeltas.nolto}`);

// ---- Callgrind of the six scenarios (final head) ----
const SCS = ['growmix', 'wild', 'regrow', 'grow1k', 'grow64', 'phase'];
const stdout = new Map(read('P257_callgrind_stdout.jsonl.gz').trim().split('\n').map((l) => { const o = JSON.parse(l); return [`${o.scenario}/${o.variant}`, JSON.parse(o.stdout)]; }));
const CGX = {
  growmix: { total: -8059365, ops: 731010, scale: 0.25, moved: [['lane_miss', -19150110, 219468, 0], ['lane_bank_chance', 11093573, 0, 219655]] },
  wild: { total: -1884341, ops: 699371, scale: 0.25, moved: [['lane_miss', -4790622, 55104, 378], ['lane_bank_chance', 3267862, 0, 64450]] },
  regrow: { total: -2789, ops: 274218, scale: 0.125, moved: [['lane_miss', -2094, 24, 0], ['lane_bank_chance', 1212, 0, 24]] },
  grow1k: { total: 282, ops: 262144, scale: 0.125, moved: [] },
  grow64: { total: 762, ops: 4194304, scale: 0.125, moved: [] },
  phase: { total: 154, ops: 5738717, scale: 0.125, moved: [] },
};
const cgRows = [];
for (const sc of SCS) {
  const m = callgrind(read(`P257_callgrind_${sc}_base.out.gz`)); const h = callgrind(read(`P257_callgrind_${sc}_head.out.gz`));
  const x = CGX[sc];
  const so = { base: stdout.get(`${sc}/base`), head: stdout.get(`${sc}/head`) };
  assert(so.base.ops === x.ops && so.head.ops === x.ops && so.base.scale === x.scale && so.head.scale === x.scale && so.base.checksum === so.head.checksum, `${sc}: the two runs did not execute the same operation sequence`);
  assert(h.total - m.total === x.total, `${sc}: total change is ${h.total - m.total}, not ${x.total}`);
  const moved = [];
  for (const [spec, d, cb, ca] of x.moved) {
    assert(ex(h, spec) - ex(m, spec) === d, `${sc}: ${spec} changed by ${ex(h, spec) - ex(m, spec)}, not ${d}`);
    assert(calls(m, spec) === cb && calls(h, spec) === ca, `${sc}: ${spec} calls ${calls(m, spec)} -> ${calls(h, spec)}, not ${cb} -> ${ca}`);
    moved.push({ spec, d, cb, ca });
  }
  cgRows.push({ sc, ops: x.ops, scale: x.scale, base: m.total, head: h.total, d: x.total, moved });
}
// no scenario costs instructions
for (const r of cgRows) assert(r.d <= 1000, `${r.sc}: the head executes ${r.d} more instructions`);

// ---- history: regrow of the two intermediate heads of this PR ----
const hv = (tag) => ({ m: callgrind(read(`P257_callgrind_regrow_${tag}_base.out.gz`)), h: callgrind(read(`P257_callgrind_regrow_${tag}_head.out.gz`)) });
const v2 = hv('v2'); const v3 = hv('v3');
const LSC = 'lane_second_chance'; const LBC = 'lane_bank_chance';
const hist2 = {
  v2: { total: v2.h.total - v2.m.total, lsc: ex(v2.h, LSC) - ex(v2.m, LSC), callsBase: calls(v2.m, LSC), callsHead: calls(v2.h, LSC), perBase: ex(v2.m, LSC) / calls(v2.m, LSC), perHead: ex(v2.h, LSC) / calls(v2.h, LSC) },
  v3: { total: v3.h.total - v3.m.total, lscPer: ex(v3.h, LSC) / calls(v3.h, LSC), lbcCalls: calls(v3.h, LBC), lscCalls: calls(v3.h, LSC), lbcPer: ex(v3.h, LBC) / calls(v3.h, LBC) },
};
assert(hist2.v2.total === 452248 && hist2.v2.lsc === 367984 && hist2.v2.callsBase === 23103 && hist2.v2.callsHead === 23111, `v2 regrow numbers moved: ${JSON.stringify(hist2.v2)}`);
assert(Math.abs(hist2.v2.perHead - hist2.v2.perBase - 15.9) < 0.1, `v2: Ir per call of the second chance moved by ${hist2.v2.perHead - hist2.v2.perBase}`);
assert(hist2.v3.total === 434161 && hist2.v3.lbcCalls === 23111 && hist2.v3.lscCalls === 23111 && Math.abs(hist2.v3.lscPer - 12) < 0.05, `v3 regrow numbers moved: ${JSON.stringify(hist2.v3)}`);
const asmBase = read('P257_asm_lane_second_chance_base.txt.gz'); const asmV2 = read('P257_asm_lane_second_chance_v2head.txt.gz');
const insns = (t) => t.split('\n').filter((l) => /^\s+[0-9a-f]+:\t/.test(l)).length;
const cnt = (t, re) => (t.match(re) || []).length;
const asmFacts = { baseInsns: insns(asmBase), v2Insns: insns(asmV2), basePush: cnt(asmBase, /\tpush\s+%rbx/g), v2Push: cnt(asmV2, /\tpush\s+%rbx/g), basePop: cnt(asmBase, /\tpop\s+%rbx/g), v2Pop: cnt(asmV2, /\tpop\s+%rbx/g) };
assert(asmFacts.basePush === 0 && asmFacts.basePop === 0 && asmFacts.v2Push === 1 && asmFacts.v2Pop === 3 && asmFacts.v2Insns > asmFacts.baseInsns, `disassembly facts moved: ${JSON.stringify(asmFacts)}`);
const baseTree = readPlain('P257_g1_bank_paired_46625181939_base_tree.txt').trim().split('\n');
assert(baseTree.length > 0 && baseTree.every((l) => /^M  crates\//.test(l)), 'the base checkout of the rotation differs from the head outside crates/');

// ---- paired rotation ----
const rows = read(PAIRED.raw).trim().split('\n').map((l) => JSON.parse(l));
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
for (const r of faultTable) {
  assert(Math.abs(r.f.head - r.f.base) <= 5, `${r.sc}: the head arm differs from the base arm by more than 5 page faults`);
  assert(Math.abs(r.rss.head - r.rss.base) < 0.2, `${r.sc}: peak RSS of the head arm differs from the base arm by 0.2 MiB or more`);
}
// the report states that no time interval excludes 1 and that the time effect of growmix is smaller than its instruction effect
for (const r of pairedTable) assert(r.hb.lo <= 1 && r.hb.hi >= 1, `${r.sc}: the head/base interval excludes 1 (${fr(r.hb)}); the report says it does not`);
{
  const g = cgRows.find((x) => x.sc === 'growmix'); const irRatio = g.head / g.base;
  assert(pairedTable.find((x) => x.sc === 'growmix').hb.r > irRatio, `growmix: the time ratio is below the instruction ratio ${irRatio.toFixed(4)}`);
}
// the report states that the head is still slower than mimalloc in every scenario
for (const r of pairedTable) assert(r.hm.lo > 1, `${r.sc}: head/mi interval reaches 1 (${fr(r.hm)}); the report says the gap to mimalloc remains`);
// the instruction counts of grow64, grow1k and phase are identical (within 1000 of 10^8 and more): a time difference there is layout, not code
const sameIr = ['grow64', 'grow1k', 'phase'];
for (const sc of sameIr) assert(Math.abs(cgRows.find((r) => r.sc === sc).d) <= 1000, `${sc}: instruction count moved`);

// ---- generated blocks ----
const irPerOp = (r, v) => r[v] / r.ops;
const summary = [
  '| scenario | Ir/op before | Ir/op bank | change | time head/base (95% interval) | verdict on time | base/mi | head/mi |',
  '|---|---:|---:|---|---|---|---|---|',
  ...SCS.map((sc) => {
    const r = cgRows.find((x) => x.sc === sc); const p = pairedTable.find((x) => x.sc === sc);
    const dpo = irPerOp(r, 'head') - irPerOp(r, 'base');
    return `| ${sc} | ${irPerOp(r, 'base').toFixed(2)} | ${irPerOp(r, 'head').toFixed(2)} | ${dpo >= 0 ? '+' : ''}${dpo.toFixed(2)} (${pct(dpo, irPerOp(r, 'base'), 2)} of ${irPerOp(r, 'base').toFixed(2)}) | ${fr(p.hb)} | ${verdict(p.hb)} | ${fr(p.bm)} | ${fr(p.hm)} |`;
  }),
].join('\n');
const histBlock = ['thin-LTO', 'no-LTO'].map((label, i) => {
  const job = i === 0 ? 'lto' : 'nolto';
  const rs = [...hist[job]].sort(([x], [y]) => x - y).map(([d, names]) => `| ${signed(d)} | ${names.length} | ${names.slice(0, 3).map((n) => `\`${n}\``).join(', ')}${names.length > 3 ? ', ...' : ''} |`);
  return `Gate row ${label}, 106 benches, change of the instruction count per bench (bank minus before):\n\n| change (Ir) | benches | examples |\n|---|---:|---|\n${rs.join('\n')}`;
}).join('\n\n');
const hotBlock = [
  '| row | bench | before (Ir) | bank (Ir) | change |',
  '|---|---|---:|---:|---:|',
  ...hot.map((r) => `| ${r.job === 'lto' ? 'thin-LTO' : 'no-LTO'} | \`${r.b}\` | ${fmt(r.base)} | ${fmt(r.head)} | ${signed(r.head - r.base)} |`),
  '',
  '| row | set of benches | benches | change of each (identical across the set) |',
  '|---|---|---:|---:|',
  ...scaling.map((r) => `| ${r.job === 'lto' ? 'thin-LTO' : 'no-LTO'} | ${r.label} | ${r.n} | ${signed(r.d)} |`),
  '',
  `Production comparison, sefer \`${SC}\` (Ir): thin-LTO ${fmt(prod.lto.base.get(SC))} -> ${fmt(prod.lto.head.get(SC))} (${signed(productionDeltas.lto)}), no-LTO ${fmt(prod.nolto.base.get(SC))} -> ${fmt(prod.nolto.head.get(SC))} (${signed(productionDeltas.nolto)}); mimalloc, same runs: ${fmt(prod.lto.head.get(MI))} and ${fmt(prod.nolto.head.get(MI))}.`,
].join('\n');
const short = (k) => k;
const fnBlock = [
  '| scenario | scale | operations | total Ir before | total Ir bank | change | change per operation |',
  '|---|---:|---:|---:|---:|---:|---|',
  ...cgRows.map((r) => `| ${r.sc} | ${r.scale} | ${fmt(r.ops)} | ${fmt(r.base)} | ${fmt(r.head)} | ${signed(r.d)} | ${(r.d / r.ops >= 0 ? '+' : '') + (r.d / r.ops).toFixed(3)} (${pct(r.d, r.base, 4)} of ${fmt(r.base)}) |`),
  '',
  'Functions of the lane that moved (exclusive Ir change, calls before and after):',
  '',
  '| scenario | function | exclusive Ir change | calls before | calls after |',
  '|---|---|---:|---:|---:|',
  ...cgRows.flatMap((r) => r.moved.map((x) => `| ${r.sc} | \`${LANE}${short(x.spec)}\` | ${signed(x.d)} | ${fmt(x.cb)} | ${fmt(x.ca)} |`)),
].join('\n');
const historyBlock = [
  '| head of the PR | regrow total Ir change | what the Callgrind of the scenario shows |',
  '|---|---:|---|',
  `| probe inlined into \`probe_arm\` (run 46619508718) | ${signed(hist2.v2.total)} | \`lane_second_chance\`: ${signed(hist2.v2.lsc)} Ir exclusive over ${fmt(hist2.v2.callsBase)} -> ${fmt(hist2.v2.callsHead)} calls, ${hist2.v2.perBase.toFixed(1)} -> ${hist2.v2.perHead.toFixed(1)} Ir per call |`,
  `| probe as the lane's third chance, no own_cache fill (run 46623409736) | ${signed(hist2.v3.total)} | all ${fmt(hist2.v3.lscCalls)} second-chance calls reach \`lane_bank_chance\` (${fmt(hist2.v3.lbcCalls)} calls, ${hist2.v3.lbcPer.toFixed(1)} Ir per call); the miss path of \`lane_second_chance\` costs ${hist2.v3.lscPer.toFixed(1)} Ir per call |`,
  `| a bank hit enters own_cache (final head, run 46625181939) | ${signed(cgRows.find((r) => r.sc === 'regrow').d)} | \`lane_bank_chance\`: ${fmt(cgRows.find((r) => r.sc === 'regrow').moved[1].ca)} calls |`,
  '',
  `Disassembly of \`lane_second_chance\` (run 46621389710), before the bank and with the probe inlined into \`probe_arm\`: ${asmFacts.baseInsns} -> ${asmFacts.v2Insns} instructions; \`push %rbx\` ${asmFacts.basePush} -> ${asmFacts.v2Push}, \`pop %rbx\` ${asmFacts.basePop} -> ${asmFacts.v2Pop} (the own_cache hit path gained a frame and a merged compare of the two cached words).`,
].join('\n');
const pairedBlock = [
  '| scenario | head/base | ctl/base (noise floor) | base/mi | head/mi | head faster than base in | interval of head/base |',
  '|---|---|---|---|---|---:|---|',
  ...pairedTable.map((r) => `| ${r.sc} | ${fr(r.hb)} | ${fr(r.cb)} | ${fr(r.bm)} | ${fr(r.hm)} | ${r.faster}/${REPS.length} | ${verdict(r.hb)} |`),
].join('\n');
const faultBlock = [
  '| scenario | page faults head / base / ctl / mi (median of 12) | change head - base | kernel_ms head / base / mi (mean of 12) | peak RSS MiB head / base / mi (median of 12) |',
  '|---|---|---:|---|---|',
  ...faultTable.map((r) => `| ${r.sc} | ${fmt(r.f.head)} / ${fmt(r.f.base)} / ${fmt(r.f.ctl)} / ${fmt(r.f.mi)} | ${signed(r.f.head - r.f.base)} (${pct(r.f.head - r.f.base, r.f.base)} of ${fmt(r.f.base)}) | ${r.k.head.toFixed(1)} / ${r.k.base.toFixed(1)} / ${r.k.mi.toFixed(1)} | ${r.rss.head.toFixed(1)} / ${r.rss.base.toFixed(1)} / ${r.rss.mi.toFixed(1)} |`),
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
csvRows.push('', 'section,scenario,scale,operations,total_ir_before,total_ir_bank,delta_ir,delta_pct_denominator_before_ir');
for (const r of cgRows) csvRows.push(`callgrind,${r.sc},${r.scale},${r.ops},${r.base},${r.head},${r.d},${pct(r.d, r.base, 4)}`);
csvRows.push('', 'section,scenario,ratio,ci_lo,ci_hi,n');
for (const r of pairedTable) {
  for (const [name, s] of [['head_over_base', r.hb], ['ctl_over_base', r.cb], ['base_over_mi', r.bm], ['head_over_mi', r.hm]]) csvRows.push(`paired-${name},${r.sc},${f3(s.r)},${f3(s.lo)},${f3(s.hi)},${REPS.length}`);
}
csvRows.push('', 'section,scenario,faults_head,faults_base,faults_ctl,faults_mi,kernel_ms_head,kernel_ms_base,kernel_ms_mi,peak_rss_mib_head,peak_rss_mib_base,peak_rss_mib_mi');
for (const r of faultTable) csvRows.push(`faults,${r.sc},${r.f.head},${r.f.base},${r.f.ctl},${r.f.mi},${r.k.head.toFixed(1)},${r.k.base.toFixed(1)},${r.k.mi.toFixed(1)},${r.rss.head.toFixed(1)},${r.rss.base.toFixed(1)},${r.rss.mi.toFixed(1)}`);
const csv = `${csvRows.join('\n')}\n`;

const BLOCKS = { summary, hist: histBlock, hot: hotBlock, functions: fnBlock, history: historyBlock, paired: pairedBlock, faults: faultBlock };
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
  console.log('p257_own_segment_bank_report: ok');
} else {
  writeFileSync(new URL(REPORT, perf), mdNew);
  writeFileSync(new URL(CSV, perf), csv);
  console.log(`p257_own_segment_bank_report: wrote ${REPORT} and ${CSV}`);
}
