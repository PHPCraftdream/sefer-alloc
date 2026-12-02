// #254 exploratory: join Callgrind per-instruction costs (--dump-instr=yes) with the disassembly of the same binary; per function and call edge:
// executions, frame instructions (push/pop/rsp arithmetic), call overhead, inline candidates.
// Usage: node p375-audit.mjs <audit dir> <scenario> [top]
import { readFileSync, existsSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const [DIR, SC, TOP = '14'] = process.argv.slice(2);
const gz = (f) => gunzipSync(readFileSync(`${DIR}/${f}`)).toString('utf8');

// ---- disassembly: address -> { fn, text } ----
const asm = new Map(); const fnOfAddr = new Map(); const fnStart = new Map();
{
  let cur = null;
  for (const l of gz('g1.objdump.gz').split('\n')) {
    const h = /^([0-9a-f]+) <(.*)>:$/.exec(l);
    if (h) { cur = h[2]; fnStart.set(cur, parseInt(h[1], 16)); continue; }
    const m = /^\s+([0-9a-f]+):\t(.*)$/.exec(l);
    if (m && cur) { const a = parseInt(m[1], 16); asm.set(a, { fn: cur, text: m[2].trim() }); }
  }
}
const isFrame = (t) => /^(push|pop)\s/.test(t) || /^(sub|add)\s+\$0x[0-9a-f]+,%rsp$/.test(t) || /^(lea)\s+-?0x[0-9a-f]+\(%rsp\)/.test(t);
const isCall = (t) => /^call/.test(t);
const isRet = (t) => /^ret/.test(t);

// ---- callgrind ----
function parseCg(text) {
  const names = new Map();
  const nm = (s) => {
    const m = /^\((\d+)\)(?:\s+(.*))?$/.exec(s.trim());
    if (!m) return s.trim();
    if (m[2]) names.set(m[1], m[2]);
    return names.get(m[1]) ?? `#${m[1]}`;
  };
  const cost = new Map(); // fn -> Map(addr -> cost)
  const edges = new Map(); // `${callerFn}\t${site}\t${calleeFn}` -> calls
  let fn = null; let callee = null; let pending = null; let prev = 0; let summary = 0;
  const pos = (tok) => { if (tok === '*') return prev; if (tok.startsWith('0x')) return (prev = parseInt(tok, 16)); if (tok.startsWith('+')) return (prev += Number(tok.slice(1))); if (tok.startsWith('-')) return (prev -= Number(tok.slice(1))); return (prev = Number(tok)); };
  for (const raw of text.split('\n')) {
    if (raw.startsWith('summary:')) { summary = Number(raw.slice(8)); continue; }
    if (raw.startsWith('fn=')) { fn = nm(raw.slice(3)); continue; }
    if (raw.startsWith('cfn=')) { callee = nm(raw.slice(4)); continue; }
    if (raw.startsWith('calls=')) { pending = Number(raw.slice(6).split(' ')[0]); continue; }
    if (!/^(0x[0-9a-f]+|[+\-]\d+|\*)\s/.test(raw)) continue;
    const t = raw.split(/\s+/);
    const a = pos(t[0]);
    const c = Number(t[2]);
    if (pending !== null) { const k = `${fn}\t${a}\t${callee}`; edges.set(k, (edges.get(k) ?? 0) + pending); pending = null; continue; }
    if (!fn) continue;
    if (!cost.has(fn)) cost.set(fn, new Map());
    const m = cost.get(fn); m.set(a, (m.get(a) ?? 0) + c);
  }
  return { cost, edges, summary };
}
const cg = parseCg(gz(`cg-${SC}-sefer.out.gz`));
const ops = JSON.parse(readFileSync(`${DIR}/cg-${SC}-sefer.stdout.txt`, 'utf8').trim().split('\n').pop()).ops;
const mi = parseCg(gz(`cg-${SC}-mi.out.gz`));
const opsMi = JSON.parse(readFileSync(`${DIR}/cg-${SC}-mi.stdout.txt`, 'utf8').trim().split('\n').pop()).ops;
const f2 = (x) => x.toFixed(2);

function summarize(g, nOps, label) {
  const rows = [];
  const callsIn = new Map();
  for (const [k, n] of g.edges) { const callee = k.split('\t')[2]; callsIn.set(callee, (callsIn.get(callee) ?? 0) + n); }
  for (const [fn, m] of g.cost) {
    let excl = 0; let frame = 0; let calls = 0; let rets = 0; let insns = 0;
    for (const [a, c] of m) {
      excl += c; insns++;
      const i = asm.get(a);
      if (!i) continue;
      if (isFrame(i.text)) frame += c;
      if (isCall(i.text)) calls += c;
      if (isRet(i.text)) rets += c;
    }
    rows.push({ fn, excl, frame, calls, rets, insns, callsIn: callsIn.get(fn) ?? 0 });
  }
  rows.sort((a, b) => b.excl - a.excl);
  console.log(`\n=== ${SC} ${label}: total Ir ${g.summary} over ${nOps} ops = ${f2(g.summary / nOps)} Ir/op`);
  console.log('Ir/op | calls/op | Ir/call | frame Ir/op | callIns/op | function');
  for (const r of rows.slice(0, Number(TOP))) {
    console.log(`${f2(r.excl / nOps).padStart(7)} | ${f2(r.callsIn / nOps).padStart(7)} | ${r.callsIn ? f2(r.excl / r.callsIn).padStart(7) : '    n/a'} | ${f2(r.frame / nOps).padStart(6)} | ${f2(r.calls / nOps).padStart(6)} | ${r.fn.slice(0, 110)}`);
  }
  return { rows, callsIn };
}
const S = summarize(cg, ops, 'sefer');

// ---- inline candidates (sefer): call edges whose callee is small and called often ----
const byFn = new Map(S.rows.map((r) => [r.fn, r]));
const cand = [];
for (const [k, n] of cg.edges) {
  const [caller, site, callee] = k.split('\t');
  const r = byFn.get(callee); if (!r || !r.callsIn) continue;
  const perCall = r.excl / r.callsIn;
  const framePerCall = r.frame / r.callsIn;
  // saved per call if inlined: the call and the ret, the callee's frame instructions
  const saved = n * (2 + framePerCall);
  cand.push({ caller, site: Number(site), callee, n, perCall, framePerCall, saved });
}
cand.sort((a, b) => b.saved - a.saved);
console.log('\n--- call edges ranked by call+ret+frame Ir that inlining would remove (ESTIMATE), per op');
console.log('saved/op | calls/op | callee Ir/call | callee frame/call | caller -> callee');
for (const c of cand.slice(0, Number(TOP) + 6)) console.log(`${f2(c.saved / ops).padStart(7)} | ${f2(c.n / ops).padStart(7)} | ${f2(c.perCall).padStart(8)} | ${f2(c.framePerCall).padStart(6)} | ${c.caller.slice(-60)} -> ${c.callee.slice(-70)}`);

// ---- mimalloc hot functions for the same scenario ----
summarize(mi, opsMi, 'mimalloc');

// ---- per-instruction listing of one function (argv[5] = substring of the name), counts per call of the function ----
if (process.argv[5]) {
  const want = process.argv[5];
  const [fnName] = [...cg.cost.keys()].filter((k) => k.includes(want));
  const m = cg.cost.get(fnName);
  const calls = S.callsIn.get(fnName) || 1;
  console.log(`\n--- ${fnName}: ${calls} calls`);
  for (const a of [...m.keys()].sort((x, y) => x - y)) {
    const c = m.get(a);
    console.log(`${(c / calls).toFixed(3).padStart(7)}  ${a.toString(16).padStart(6)}  ${asm.get(a)?.text ?? '?'}`);
  }
}
