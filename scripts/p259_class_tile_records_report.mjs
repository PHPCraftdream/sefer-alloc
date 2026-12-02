// Task #256: derives the Callgrind, paired-time, page-fault, disassembly and perf-gate tables of the class-code tile records
// from committed raw data only (a paired rotation's JSON lines, Callgrind files with the cache simulation, a disassembly
// excerpt, GitHub Actions perf-gate logs; all gzip or plain text). Never launches a benchmark.
// Usage: node scripts/p259_class_tile_records_report.mjs           (regenerate the CSV and the report's generated blocks)
//        node scripts/p259_class_tile_records_report.mjs --check   (fail if committed outputs differ from regeneration)
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const perf = new URL('../docs/perf/', import.meta.url);
const REPORT = 'P259_CLASS_TILE_RECORDS.md';
const CSV = 'P259_CLASS_TILE_RECORDS_summary.csv';
const read = (name) => gunzipSync(readFileSync(new URL(name, perf))).toString('utf8');
const assert = (ok, message) => { if (!ok) throw new Error(`p259_class_tile_records_report: ${message}`); };
const fmt = (n) => n.toLocaleString('en-US');
const signed = (n) => (n > 0 ? `+${fmt(n)}` : fmt(n));
const sgn = (x, d = 2) => `${x >= 0 ? '+' : ''}${x.toFixed(d)}`;
const pct = (n, d, digits = 2) => { assert(d !== 0, 'zero denominator'); return `${(100 * n / d).toFixed(digits)}%`; };
const strip = (s) => s.replace(/\x1b\[[0-9;]*[A-Za-z]/g, '');

// ---- identity of the measured data (checked against the files themselves) ----
const RUNS = {
  base: { id: '46805549784', log: 'P259_perfgate_base_46805549784.log.gz', sha: 'b69145f4' },
  first: { id: '46805544743', log: 'P259_perfgate_first_46805544743.log.gz', sha: 'a160dbdd' },
  head: { id: '46810638191', log: 'P259_perfgate_head_46810638191.log.gz', sha: '1e0ef7b5' },
};
const PAIRED = { id: '46784739228', raw: 'P259_g1_tile_paired_46784739228_raw.jsonl.gz', crates: 'a1da87a35d425edc72627f6c3eddbcb054952f0b' };
const SCS = ['grow1k', 'regrow', 'growmix', 'wild', 'phase', 'grow64'];
{
  const machine = readFileSync(new URL('P259_g1_tile_paired_46784739228_machine.txt', perf), 'utf8');
  assert(machine.includes(PAIRED.crates), 'the machine record of the paired run does not carry the measured crates tree');
  const aud = readFileSync(new URL('P259_aud_46799740505_machine.txt', perf), 'utf8');
  assert(aud.includes(PAIRED.crates), 'the audit run was built from another crates tree than the paired run');
}

// ---- Callgrind: exclusive Ir per function, calls per callee, totals of every event ----
function callgrind(text) {
  const names = new Map();
  const nm = (s) => {
    const m = /^\((\d+)\)(?:\s+(.*))?$/.exec(s.trim());
    if (!m) return s.trim();
    if (m[2]) names.set(m[1], m[2]);
    return names.get(m[1]) ?? `#${m[1]}`;
  };
  const excl = new Map(); const callsTo = new Map(); const exclAll = new Map();
  let fn = null; let callee = null; let calls = 0; let afterCalls = false; let irSum = 0;
  const ev = /^events:\s*(.*)$/m.exec(text)[1].trim().split(/\s+/);
  for (const raw of text.split(/\r?\n/)) {
    if (raw.startsWith('fn=')) { fn = nm(raw.slice(3)); continue; }
    if (raw.startsWith('cfn=')) { callee = nm(raw.slice(4)); continue; }
    if (raw.startsWith('calls=')) { calls = Number(raw.slice(6).split(' ')[0]); afterCalls = true; continue; }
    const m = /^([+\-]?\d+|\*)\s+(\d+(?:\s+\d+)*)\s*$/.exec(raw);
    if (!m) continue;
    const costs = m[2].split(/\s+/).map(Number);
    const ir = costs[0];
    if (afterCalls) { afterCalls = false; callsTo.set(callee, (callsTo.get(callee) ?? 0) + calls); continue; }
    if (!fn) continue;
    excl.set(fn, (excl.get(fn) ?? 0) + ir); irSum += ir;
    const acc = exclAll.get(fn) ?? new Array(ev.length).fill(0);
    for (let i = 0; i < ev.length && i < costs.length; i++) acc[i] += costs[i];
    exclAll.set(fn, acc);
  }
  const totals = (/^totals:\s*(.*)$/m.exec(text) ?? /^summary:\s*(.*)$/m.exec(text))[1].trim().split(/\s+/).map(Number);
  const t = Object.fromEntries(ev.map((e, i) => [e, totals[i]]));
  assert(t.Ir === irSum, `callgrind totals line ${t.Ir} differs from the sum of the exclusive costs ${irSum}`);
  const llOf = (spec) => { const k = [...exclAll.keys()].filter((x) => x.includes(spec)); assert(k.length <= 1, `${spec} matches ${k.length} functions`); if (!k.length) return 0; const a = exclAll.get(k[0]); return (a[ev.indexOf('ILmr')] ?? 0) + (a[ev.indexOf('DLmr')] ?? 0) + (a[ev.indexOf('DLmw')] ?? 0); };
  return { excl, callsTo, t, llOf };
}
const ex = (cg, spec) => { const k = [...cg.excl.keys()].filter((x) => x.includes(spec)); assert(k.length === 1, `${spec} matches ${k.length} functions`); return cg.excl.get(k[0]); };
const calls = (cg, spec) => { const k = [...cg.callsTo.keys()].filter((x) => x.includes(spec)); assert(k.length === 1, `${spec} matches ${k.length} callees`); return cg.callsTo.get(k[0]); };

// ---- Callgrind of the six scenarios, base and head (cache simulation, scale 1) ----
const stdout = new Map(read('P259_callgrind_stdout.jsonl.gz').trim().split('\n').map((l) => { const o = JSON.parse(l); return [`${o.scenario}/${o.variant}`, JSON.parse(o.stdout)]; }));
const cgs = {};
const cgRows = SCS.map((sc) => {
  const b = callgrind(read(`P259_callgrind_${sc}_base.out.gz`)); const h = callgrind(read(`P259_callgrind_${sc}_head.out.gz`));
  cgs[sc] = { b, h };
  const so = { b: stdout.get(`${sc}/base`), h: stdout.get(`${sc}/head`) };
  assert(so.b.ops === so.h.ops && so.b.checksum === so.h.checksum && so.b.scale === 1 && so.h.scale === 1, `${sc}: the two binaries did not execute the same operation sequence at scale 1`);
  const d1 = (t) => t.D1mr + t.D1mw; const ll = (t) => t.ILmr + t.DLmr + t.DLmw;
  return { sc, ops: so.b.ops, ir: [b.t.Ir, h.t.Ir], d1: [d1(b.t), d1(h.t)], ll: [ll(b.t), ll(h.t)] };
});
const row = (sc) => cgRows.find((r) => r.sc === sc);
const perOp = (r, k, i) => r[k][i] / r.ops;
const dOp = (r, k) => (r[k][1] - r[k][0]) / r.ops;
// statements of the report: three scenarios gain on instructions and last-level misses, two are neutral, grow64 costs
for (const sc of ['grow1k', 'regrow', 'growmix']) assert(dOp(row(sc), 'ir') < -4 && dOp(row(sc), 'll') < -0.18, `${sc}: the instruction or last-level effect is not the stated gain`);
for (const sc of ['wild', 'phase']) assert(Math.abs(dOp(row(sc), 'ir')) < 1, `${sc}: the instruction count moved by one or more per operation`);
assert(Math.abs(dOp(row('grow64'), 'ir') - 1.5625) < 0.01, `grow64: ${dOp(row('grow64'), 'ir')} Ir per operation, not +1.5625`);

// ---- the mechanism: leaf promotions (each is one fresh 64-byte class line plus a 256-byte zero fill) ----
const PROMOTE = 'ClassLeaves>::promote';
const zeroOr = (m, spec, get) => { const k = [...m.keys()].filter((x) => x.includes(spec)); assert(k.length <= 1, `${spec} matches ${k.length} entries`); return k.length ? get(k[0]) : 0; };
const promo = SCS.map((sc) => {
  const { b, h } = cgs[sc];
  const llTot = (c) => c.t.ILmr + c.t.DLmr + c.t.DLmw;
  return { sc, cb: zeroOr(b.callsTo, PROMOTE, (k) => b.callsTo.get(k)), ch: zeroOr(h.callsTo, PROMOTE, (k) => h.callsTo.get(k)), ib: zeroOr(b.excl, PROMOTE, (k) => b.excl.get(k)), ih: zeroOr(h.excl, PROMOTE, (k) => h.excl.get(k)), lb: b.llOf(PROMOTE), lh: h.llOf(PROMOTE), tb: llTot(b), th: llTot(h) };
});
const pm = (sc) => promo.find((p) => p.sc === sc);
assert(pm('grow1k').cb === 262144 && pm('grow1k').ch === 0, `grow1k: promotions ${pm('grow1k').cb} -> ${pm('grow1k').ch}, not 262144 -> 0`);
for (const sc of ['regrow', 'growmix', 'wild']) assert(pm(sc).ch < pm(sc).cb, `${sc}: the number of leaf promotions did not fall`);
assert(pm('grow64').cb === pm('grow64').ch, 'grow64: the number of leaf promotions moved');
assert(Math.abs(pm('grow1k').lb / pm('grow1k').cb - 4) < 0.05, 'grow1k: a promotion no longer costs four last-level misses');
assert(pm('grow1k').cb * 256 === 64 * 1024 * 1024, 'grow1k: the promoted leaves are not 64 MiB of class codes');
// the last-level misses that the three gaining scenarios shed are shed inside the promotion (the share is printed, not rounded up)
for (const sc of ['grow1k', 'regrow', 'growmix']) {
  const p = pm(sc); const shed = (p.lb - p.lh) / (p.tb - p.th);
  assert(shed > 0.9 && shed < 1.1, `${sc}: ${(100 * shed).toFixed(1)}% of the shed last-level misses are inside promote`);
}
const promoBlock = [
  '| scenario | `ClassLeaves::promote` calls base -> head | exclusive Ir base -> head | change | last-level misses in `promote` base -> head | last-level misses of the binary base -> head | misses shed in `promote` / misses shed in total |',
  '|---|---:|---:|---:|---:|---:|---|',
  ...promo.map((p) => `| ${p.sc} | ${fmt(p.cb)} -> ${fmt(p.ch)} | ${fmt(p.ib)} -> ${fmt(p.ih)} | ${signed(p.ih - p.ib)} | ${fmt(p.lb)} -> ${fmt(p.lh)} | ${fmt(p.tb)} -> ${fmt(p.th)} | ${p.tb === p.th ? 'n/a' : `${fmt(p.lb - p.lh)} / ${fmt(p.tb - p.th)} (${pct(p.lb - p.lh, p.tb - p.th, 1)})`} |`),
].join('\n');

// ---- grow64: where the residual comes from, and the history of the grouped hot loop ----
const TCB = 'AllocCore>::try_carve_batch'; const PREP = 'ClassLeaves>::prepare';
const g64 = cgs.grow64;
const tcb = { cb: calls(g64.b, TCB), ch: calls(g64.h, TCB), ib: ex(g64.b, TCB), ih: ex(g64.h, TCB) };
assert(tcb.cb === tcb.ch, 'grow64: the number of carve batches moved');
assert(Math.abs((tcb.ih - tcb.ib) / tcb.ch - 34) < 0.05, `grow64: try_carve_batch moved by ${(tcb.ih - tcb.ib) / tcb.ch} Ir per call, not 34`);
const prepare = { callsHead: calls(g64.h, PREP), irHead: ex(g64.h, PREP), callsBase: g64.b.callsTo.get([...g64.b.callsTo.keys()].find((k) => k.includes(PREP))) ?? 0 };
assert(prepare.callsBase === 0 && prepare.callsHead === 1048576 && prepare.irHead === 16 * 1048576, `grow64: ClassLeaves::prepare numbers moved: ${JSON.stringify(prepare)}`);
const residual = (tcb.ih - tcb.ib) + prepare.irHead;
const g64Total = row('grow64').ir[1] - row('grow64').ir[0];
assert(Math.abs(g64Total - residual) < 100000, `grow64: the two named functions explain ${residual} of ${g64Total} Ir`);
const v1 = callgrind(read('P259_callgrind_grow64_head_before_hotloop.out.gz'));
const v1ops = stdout.get('grow64/head_before_hotloop').ops;
assert(v1ops === row('grow64').ops, 'grow64: the first-head run executed another operation count');
const hot1 = { perOp: v1.t.Ir / v1ops, tcbPerCall: ex(v1, TCB) / calls(v1, TCB) };
assert(hot1.perOp > perOp(row('grow64'), 'ir', 1) + 4, 'grow64: the head before the grouped hot-loop fix is not clearly more expensive than the final head');
assert(Math.abs(hot1.perOp - perOp(row('grow64'), 'ir', 0) - 6.9) < 0.05 && Math.abs(hot1.perOp - perOp(row('grow64'), 'ir', 1) - 5.3) < 0.05, 'grow64: the hot-loop fix is not 5.3 of 6.9 Ir/op');

// ---- disassembly of try_carve_batch ----
const asm = {};
for (const v of ['base', 'head']) {
  const t = read(`P259_asm_try_carve_batch_${v}.txt.gz`).split('\n');
  assert(t[0].startsWith('# TRUNCATED'), `${v}: excerpt lacks the truncation marker`);
  const insns = t.filter((l) => /^\s+[0-9a-f]+:\t/.test(l));
  const frame = insns.map((l) => /\tsub\s+\$0x([0-9a-f]+),%rsp/.exec(l)).find(Boolean);
  assert(frame, `${v}: no stack frame adjustment found`);
  asm[v] = { insns: insns.length, frame: parseInt(frame[1], 16), push: insns.filter((l) => /\tpush\s/.test(l)).length };
}
assert(asm.head.frame === asm.base.frame + 16 && asm.head.insns > asm.base.insns && asm.head.push === asm.base.push, `disassembly facts moved: ${JSON.stringify(asm)}`);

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
const stat = (lr) => {
  const n = lr.length; const m = lr.reduce((a, b) => a + b, 0) / n;
  const h = T975[n - 1] * Math.sqrt(lr.reduce((a, b) => a + (b - m) ** 2, 0) / (n - 1)) / Math.sqrt(n);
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
const pr = (sc) => pairedTable.find((p) => p.sc === sc);
// the noise floor (the base binary against itself) contains 1 everywhere, so an interval of head/base that excludes 1 is an effect
for (const p of pairedTable) assert(p.cb.lo <= 1 && p.cb.hi >= 1, `${p.sc}: the control arm differs from the base arm (${fr(p.cb)})`);
for (const sc of ['grow1k', 'regrow', 'wild']) assert(pr(sc).hb.hi < 1, `${sc}: head/base interval does not lie below 1`);
for (const sc of ['growmix', 'phase']) assert(pr(sc).hb.lo <= 1 && pr(sc).hb.hi >= 1, `${sc}: head/base interval excludes 1`);
assert(pr('grow64').hb.lo > 1 && pr('grow64').hb.hi < 1.02, 'grow64: head/base interval is not the small slowdown the report states');
for (const sc of SCS.filter((s) => s !== 'wild')) assert(pr(sc).hm.lo > 1, `${sc}: head/mi interval reaches 1; the report says the gap to mimalloc remains`);
assert(pr('wild').hm.lo <= 1 && pr('wild').hm.hi >= 1, 'wild: head/mi interval excludes 1');
const med = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];
const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
const of = (sc, label, key) => REPS.map((rep) => cell(sc, label, rep)[key]);
const faultTable = SCS.map((sc) => {
  const f = Object.fromEntries(LABELS.map((l) => [l, med(of(sc, l, 'faults'))]));
  const k = Object.fromEntries(LABELS.map((l) => [l, mean(of(sc, l, 'kernel_ms'))]));
  const rss = Object.fromEntries(LABELS.map((l) => [l, med(of(sc, l, 'peak_rss')) / 1048576]));
  return { sc, f, k, rss };
});
const ft = (sc) => faultTable.find((r) => r.sc === sc);
assert(ft('grow1k').f.head / ft('grow1k').f.base < 0.9 && ft('grow1k').rss.head / ft('grow1k').rss.base < 0.96, 'grow1k: the fault or RSS reduction is smaller than the report states');
for (const sc of ['regrow', 'growmix', 'wild', 'phase', 'grow64']) assert(Math.abs(ft(sc).f.head / ft(sc).f.base - 1) < 0.04, `${sc}: page faults moved by 4% or more`);
// peak RSS: the three gaining scenarios shed memory (fewer leaves), the others move by less than 2%
const rssRatio = (sc) => ft(sc).rss.head / ft(sc).rss.base;
assert(rssRatio('grow1k') < 0.955 && rssRatio('regrow') < 0.975 && rssRatio('growmix') < 0.975, 'the RSS reduction of grow1k, regrow or growmix is smaller than the report states');
for (const sc of ['wild', 'phase', 'grow64']) assert(Math.abs(rssRatio(sc) - 1) < 0.02, `${sc}: peak RSS moved by 2% or more`);
{
  const saved = ft('grow1k').rss.base - ft('grow1k').rss.head;
  assert(saved > 55 && saved < 70, `grow1k: the head saves ${saved.toFixed(1)} MiB, not about the 64 MiB of the leaves that are never created`);
}

// ---- perf-gate logs (job-exact, per-bench Instructions) ----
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
const logs = {};
for (const [side, r] of Object.entries(RUNS)) {
  logs[side] = read(r.log);
  assert(strip(logs[side]).includes(r.sha), `${side}: log does not carry commit ${r.sha}`);
}
const gate = {}; const prod = {};
const SC = 'sefer_cold_alloc_free_256x16b'; const MI = 'mimalloc_cold_alloc_free_256x16b';
for (const job of ['lto', 'nolto']) {
  const g = (log) => parse(log, GATE_JOB[job], /perf_gate_iai::perf_gate::(\S+)/);
  const p = (log) => parse(log, PROD_JOB[job], /perf_gate_production_iai::gate::production_allocator_comparison::(\S+)/);
  gate[job] = { base: g(logs.base), head: g(logs.head) };
  assert(gate[job].base.size === 106 && gate[job].head.size === 106, `${job}: expected 106 benches in both logs`);
  for (const k of gate[job].base.keys()) assert(gate[job].head.has(k), `${job}: bench ${k} missing in the head log`);
  prod[job] = { base: p(logs.base), head: p(logs.head) };
  for (const side of ['base', 'head']) for (const b of [SC, MI]) assert(prod[job][side].has(b), `production ${job}/${side}: ${b} missing`);
  assert(prod[job].base.get(MI) === prod[job].head.get(MI), `${job}: the mimalloc reference moved between runs`);
}
const delta = (job, b) => gate[job].head.get(b) - gate[job].base.get(b);
const rowLabel = (job) => (job === 'lto' ? 'thin-LTO' : 'no-LTO');
// the gate: no bench of either row rises by 10% (the regression limit of the job)
const worst = {};
for (const job of ['lto', 'nolto']) {
  const rel = [...gate[job].base.keys()].map((b) => [b, delta(job, b) / gate[job].base.get(b)]).sort((x, y) => y[1] - x[1]);
  worst[job] = { bench: rel[0][0], rel: rel[0][1], best: rel[rel.length - 1] };
  assert(worst[job].rel < 0.04, `${job}: ${worst[job].bench} rises by ${(100 * worst[job].rel).toFixed(2)}%; the report says below 4% (the gate limit is 10%)`);
}
const R19 = 'r19_prf01_publication';
assert(delta('nolto', R19) < 0 && delta('lto', R19) > 0 && delta('lto', R19) < 500, 'the drain-path bench moved differently from the statement of the report');
// hot paths per operation: the cost is a constant of the heap setup, not of the operation count
const SCALING = [['16 B, 8 to 32 frees', ['dealloc_free_only_16b_n8', 'dealloc_free_only_16b_n9', 'dealloc_free_only_16b_n16', 'dealloc_free_only_16b_n17', 'dealloc_free_only_16b_n32']],
  ['1088 B, 17 to 1024 frees', ['dealloc_free_only_1088_16b_n17', 'dealloc_free_only_1088_16b_n32', 'dealloc_free_only_1088_16b_n64', 'dealloc_free_only_1088_16b_n256', 'dealloc_free_only_1088_16b_n1024']]];
const scaling = [];
for (const job of ['lto', 'nolto']) for (const [label, set] of SCALING) {
  const ds = set.map((b) => delta(job, b));
  assert(new Set(ds).size === 1, `${job}: ${label}: the change moves with the number of operations (${ds.join(', ')})`);
  scaling.push({ job, label, d: ds[0], n: set.length });
}
// growth benches: the change is the carve-call cost times the number of carve calls (thin-LTO and no-LTO rows each constant per block)
const GROWTH = ['growth16_n', 'growth16_2n', 'growth16_4n'];
for (const job of ['lto', 'nolto']) assert(delta(job, GROWTH[1]) === 2 * delta(job, GROWTH[0]) && delta(job, GROWTH[2]) === 4 * delta(job, GROWTH[0]), `${job}: the growth16 change does not scale with the block count`);
// the production comparison against mimalloc: the cold 256 x 16 B micro crosses mimalloc upward in both rows
for (const job of ['lto', 'nolto']) assert(prod[job].base.get(SC) < prod[job].base.get(MI) && prod[job].head.get(SC) > prod[job].head.get(MI), `${job}: the cold alloc/free comparison against mimalloc did not cross upward`);

// ---- the first run of the gate on the PR code: r19_prf01_publication in the no-LTO row, and why ----
const firstLog = logs.first;
assert(strip(firstLog).includes('Regressed') && strip(firstLog).includes('+20.1366%'), 'the first gate log does not carry the +20.1366% regression of the no-LTO row');
const firstGate = parse(firstLog, GATE_JOB.nolto, /perf_gate_iai::perf_gate::(\S+)/);
assert(firstGate.size === 106, 'first gate log: expected 106 benches in the no-LTO row');
const POP_R = 'RouteCut>::pop'; const POP_B = 'BitmapCut>::pop';
const pops = {};
for (const [tag, file] of [['main', 'P259_r19_callgrind_nolto_main.out.gz'], ['first', 'P259_r19_callgrind_nolto_first.out.gz'], ['fixed', 'P259_r19_callgrind_nolto_fixed.out.gz']]) pops[tag] = callgrind(read(file));
assert(pops.main.t.Ir === gate.nolto.base.get(R19) && pops.first.t.Ir === firstGate.get(R19) && pops.fixed.t.Ir === gate.nolto.head.get(R19), 'the r19 Callgrind totals differ from the gate logs');
const popCalls = calls(pops.main, POP_R);
assert(popCalls === calls(pops.first, POP_R) && popCalls === 9226, `r19: number of drained records moved (${popCalls})`);
const popIr = { main: ex(pops.main, POP_R), first: ex(pops.first, POP_R) + ex(pops.first, POP_B) };
assert(![...pops.main.excl.keys()].some((k) => k.includes(POP_B)), 'r19: BitmapCut::pop is out of line on main');
assert(![...pops.fixed.excl.keys()].some((k) => k.includes(POP_B) || k.includes(POP_R)), 'r19: a pop function is still out of line with the inline hints');
assert(pops.first.t.Ir - pops.main.t.Ir === popIr.first - popIr.main, 'r19: the first-run increase is not entirely on the pop path');
const firstLto = parse(firstLog, GATE_JOB.lto, /perf_gate_iai::perf_gate::(\S+)/);
assert(firstLto.size === 106, 'first gate log: expected 106 benches in the thin-LTO row');
const ltoFirstDelta = firstLto.get(R19) - gate.lto.base.get(R19);
assert(ltoFirstDelta === 238 && delta('lto', R19) === 251, `the thin-LTO row of r19 moved by ${ltoFirstDelta} (first run) and ${delta('lto', R19)} (head), not by 238 and 251`);
const r19Block = [
  '| run | commit | `r19_prf01_publication` no-LTO (Ir) | pop path (Ir over ' + fmt(popCalls) + ' drained records) | Ir per record |',
  '|---|---|---:|---:|---:|',
  `| main (dispatch ${RUNS.base.id}) | ${RUNS.base.sha} | ${fmt(pops.main.t.Ir)} | ${fmt(popIr.main)} (\`BitmapCut::pop\` inlined into \`RouteCut::pop\`) | ${(popIr.main / popCalls).toFixed(1)} |`,
  `| first PR run (${RUNS.first.id}, no inline hints) | ${RUNS.first.sha} | ${fmt(pops.first.t.Ir)} (${signed(pops.first.t.Ir - pops.main.t.Ir)}, ${pct(pops.first.t.Ir - pops.main.t.Ir, pops.main.t.Ir)}) | ${fmt(popIr.first)} (both functions out of line) | ${(popIr.first / popCalls).toFixed(1)} |`,
  `| PR head with the inline hints (${RUNS.head.id}) | ${RUNS.head.sha} | ${fmt(pops.fixed.t.Ir)} (${signed(pops.fixed.t.Ir - pops.main.t.Ir)}, ${pct(pops.fixed.t.Ir - pops.main.t.Ir, pops.main.t.Ir)}) | no pop function left out of line | n/a |`,
  '',
  `Thin-LTO row of the same bench (everything is inlined there): first PR run ${signed(ltoFirstDelta)} Ir, PR head ${signed(delta('lto', R19))} Ir against main's ${fmt(gate.lto.base.get(R19))}.`,
].join('\n');

// ---- generated blocks ----
const summary = [
  '| scenario | Ir/op base | Ir/op head | change | D1 misses/op change | LL misses/op change | time head/base (95% interval) | verdict on time | head/mi |',
  '|---|---:|---:|---|---:|---:|---|---|---|',
  ...SCS.map((sc) => {
    const r = row(sc); const p = pr(sc);
    return `| ${sc} | ${perOp(r, 'ir', 0).toFixed(2)} | ${perOp(r, 'ir', 1).toFixed(2)} | ${sgn(dOp(r, 'ir'))} (${pct(dOp(r, 'ir'), perOp(r, 'ir', 0))} of ${perOp(r, 'ir', 0).toFixed(2)}) | ${sgn(dOp(r, 'd1'), 3)} | ${sgn(dOp(r, 'll'), 3)} | ${fr(p.hb)} | ${verdict(p.hb)} | ${fr(p.hm)} |`;
  }),
].join('\n');
const growBlock = [
  '| item | value |',
  '|---|---|',
  `| grow64 change per operation | ${sgn(dOp(row('grow64'), 'ir'), 4)} Ir (${fmt(g64Total)} Ir over ${fmt(row('grow64').ops)} operations) |`,
  `| \`try_carve_batch\` | ${fmt(tcb.ch)} calls in both binaries; exclusive Ir ${fmt(tcb.ib)} -> ${fmt(tcb.ih)} (${signed(tcb.ih - tcb.ib)}), ${(tcb.ib / tcb.ch).toFixed(2)} -> ${(tcb.ih / tcb.ch).toFixed(2)} Ir per call (${sgn((tcb.ih - tcb.ib) / tcb.ch)}) |`,
  `| \`ClassLeaves::prepare\` | ${fmt(prepare.callsBase)} -> ${fmt(prepare.callsHead)} calls; exclusive Ir ${signed(prepare.irHead)}, ${(prepare.irHead / prepare.callsHead).toFixed(1)} Ir per call |`,
  `| the two functions together | ${signed(residual)} Ir, ${pct(residual, g64Total, 2)} of the grow64 change (${signed(g64Total)}) |`,
  `| disassembly of \`try_carve_batch\` (audit run 46799740505, same crates tree) | ${asm.base.insns} -> ${asm.head.insns} instructions, frame \`sub $0x${asm.base.frame.toString(16)},%rsp\` -> \`sub $0x${asm.head.frame.toString(16)},%rsp\`, ${asm.base.push} pushes in both |`,
  `| the head before the grouped hot-loop fix (first compare run 46774662766) | grow64 ${hot1.perOp.toFixed(2)} Ir/op (${sgn(hot1.perOp - perOp(row('grow64'), 'ir', 0))} against the base); \`try_carve_batch\` ${hot1.tcbPerCall.toFixed(1)} Ir per call |`,
].join('\n');
const gateHist = ['lto', 'nolto'].map((job) => {
  const h = new Map();
  for (const b of [...gate[job].base.keys()].sort()) { const d = delta(job, b); if (!h.has(d)) h.set(d, []); h.get(d).push(b); }
  const rs = [...h].sort(([x], [y]) => x - y).map(([d, names]) => `| ${signed(d)} | ${names.length} | ${names.slice(0, 3).map((n) => `\`${n}\``).join(', ')}${names.length > 3 ? ', ...' : ''} |`);
  const zero = h.get(0)?.length ?? 0;
  return `Gate row ${rowLabel(job)}, 106 benches (${zero} unchanged), change of the instruction count per bench (head minus base); largest rise ${pct(delta(job, worst[job].bench), gate[job].base.get(worst[job].bench))} (\`${worst[job].bench}\`), largest fall ${pct(worst[job].best[1] * gate[job].base.get(worst[job].best[0]), gate[job].base.get(worst[job].best[0]))} (\`${worst[job].best[0]}\`):\n\n| change (Ir) | benches | examples |\n|---|---:|---|\n${rs.join('\n')}`;
}).join('\n\n');
const gateFocus = [
  '| row | bench | base (Ir) | head (Ir) | change |',
  '|---|---|---:|---:|---:|',
  ...['nolto', 'lto'].flatMap((job) => [R19, 'growth16_n', 'small_churn_16b', 'dealloc_free_only_16b'].map((b) => `| ${rowLabel(job)} | \`${b}\` | ${fmt(gate[job].base.get(b))} | ${fmt(gate[job].head.get(b))} | ${signed(delta(job, b))} (${pct(delta(job, b), gate[job].base.get(b))}) |`)),
  '',
  '| row | set of benches | benches | change of each (identical across the set) |',
  '|---|---|---:|---:|',
  ...scaling.map((r) => `| ${rowLabel(r.job)} | ${r.label} | ${r.n} | ${signed(r.d)} |`),
  '',
  ...['lto', 'nolto'].map((job) => `Production comparison, \`${SC}\` against mimalloc (Ir), ${rowLabel(job)}: sefer ${fmt(prod[job].base.get(SC))} -> ${fmt(prod[job].head.get(SC))} (${signed(prod[job].head.get(SC) - prod[job].base.get(SC))}), mimalloc ${fmt(prod[job].head.get(MI))} in both runs; sefer / mimalloc ${(prod[job].base.get(SC) / prod[job].base.get(MI)).toFixed(3)} -> ${(prod[job].head.get(SC) / prod[job].head.get(MI)).toFixed(3)}.`),
].join('\n');
const pairedBlock = [
  '| scenario | head/base | ctl/base (noise floor) | base/mi | head/mi | head faster than base in | interval of head/base |',
  '|---|---|---|---|---|---:|---|',
  ...pairedTable.map((r) => `| ${r.sc} | ${fr(r.hb)} | ${fr(r.cb)} | ${fr(r.bm)} | ${fr(r.hm)} | ${r.faster}/${REPS.length} | ${verdict(r.hb)} |`),
].join('\n');
const faultBlock = [
  '| scenario | page faults head / base / mi (median of 12) | change head - base | kernel_ms head / base / mi (mean of 12) | peak RSS MiB head / base / mi (median of 12) | RSS change head - base |',
  '|---|---|---:|---|---|---:|',
  ...faultTable.map((r) => `| ${r.sc} | ${fmt(r.f.head)} / ${fmt(r.f.base)} / ${fmt(r.f.mi)} | ${signed(r.f.head - r.f.base)} (${pct(r.f.head - r.f.base, r.f.base)} of ${fmt(r.f.base)}) | ${r.k.head.toFixed(1)} / ${r.k.base.toFixed(1)} / ${r.k.mi.toFixed(1)} | ${r.rss.head.toFixed(1)} / ${r.rss.base.toFixed(1)} / ${r.rss.mi.toFixed(1)} | ${sgn(r.rss.head - r.rss.base, 1)} MiB (${pct(r.rss.head - r.rss.base, r.rss.base)}) |`),
].join('\n');

const csvRows = ['section,benchmark,base_ir,head_ir,delta_ir,delta_pct_denominator_base_ir'];
for (const job of ['lto', 'nolto']) for (const b of [...gate[job].base.keys()].sort()) {
  const a = gate[job].base.get(b); const c = gate[job].head.get(b);
  csvRows.push(`gate-${job},${b},${a},${c},${c - a},${a === 0 ? 'n/a' : pct(c - a, a, 4)}`);
}
for (const job of ['lto', 'nolto']) for (const b of [SC, MI]) {
  const a = prod[job].base.get(b); const c = prod[job].head.get(b);
  csvRows.push(`production-${job},${b},${a},${c},${c - a},${pct(c - a, a, 4)}`);
}
csvRows.push('', 'section,scenario,operations,ir_base,ir_head,d1_misses_base,d1_misses_head,ll_misses_base,ll_misses_head');
for (const r of cgRows) csvRows.push(`callgrind,${r.sc},${r.ops},${r.ir[0]},${r.ir[1]},${r.d1[0]},${r.d1[1]},${r.ll[0]},${r.ll[1]}`);
csvRows.push('', 'section,scenario,ratio,ci_lo,ci_hi,n');
for (const r of pairedTable) for (const [name, s] of [['head_over_base', r.hb], ['ctl_over_base', r.cb], ['base_over_mi', r.bm], ['head_over_mi', r.hm]]) csvRows.push(`paired-${name},${r.sc},${f3(s.r)},${f3(s.lo)},${f3(s.hi)},${REPS.length}`);
csvRows.push('', 'section,scenario,faults_head,faults_base,faults_mi,kernel_ms_head,kernel_ms_base,kernel_ms_mi,peak_rss_mib_head,peak_rss_mib_base,peak_rss_mib_mi');
for (const r of faultTable) csvRows.push(`faults,${r.sc},${r.f.head},${r.f.base},${r.f.mi},${r.k.head.toFixed(1)},${r.k.base.toFixed(1)},${r.k.mi.toFixed(1)},${r.rss.head.toFixed(1)},${r.rss.base.toFixed(1)},${r.rss.mi.toFixed(1)}`);
const csv = `${csvRows.join('\n')}\n`;

const BLOCKS = { summary, promote: promoBlock, grow64: growBlock, gatehist: gateHist, gatefocus: gateFocus, r19: r19Block, paired: pairedBlock, faults: faultBlock };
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
// every number the prose quotes must be in the prose AND in a generated block (a typo in either fails here)
{
  const ws = (s) => s.replace(/\s+/g, ' ');
  const prose = ws(mdNew.replace(/<!-- GENERATED:(\w+) -->\n[\s\S]*?<!-- \/GENERATED:\1 -->/g, ''));
  const generated = ws(Object.values(BLOCKS).join('\n'));
  const QUOTED = [
    ['0.930 and 0.970', '0.930', '0.970'], ['1.001-1.010', '1.001-1.010'], ['+1.56 Ir/op (+1.09%)', '+1.56', '(1.09% of'],
    ['0.983 -> 1.011', '0.983 -> 1.011'], ['0.996 -> 1.013', '0.996 -> 1.013'], ['from 1.116 to 1.038', '1.116', '1.038'],
    ['falls by 12.4%', '-12.41%'], ['+251 Ir with the hints against +238 without', '+251', '+238'], ['22.1 Ir per record against 9.1', '22.1', '9.1'],
    ['(grow1k: 4.0 misses per promotion)'], ['5.3 Ir/op of the 6.9 Ir/op'], ['+20.1366%'],
  ];
  for (const [p, ...g] of QUOTED) {
    assert(prose.includes(ws(p)), `the report prose does not contain "${p}"`);
    for (const x of g) assert(generated.includes(x), `no generated block contains "${x}" (quoted in the prose as "${p}")`);
  }
}
const csvNow = (() => { try { return crlf(readFileSync(new URL(CSV, perf), 'utf8')); } catch { return ''; } })();
if (process.argv.includes('--check')) {
  assert(mdNow === mdNew, `${REPORT} generated blocks are stale; run the script without --check`);
  assert(csvNow === csv, `${CSV} is stale; run the script without --check`);
  console.log('p259_class_tile_records_report: ok');
} else {
  writeFileSync(new URL(REPORT, perf), mdNew);
  writeFileSync(new URL(CSV, perf), csv);
  console.log(`p259_class_tile_records_report: wrote ${REPORT} and ${CSV}`);
}
