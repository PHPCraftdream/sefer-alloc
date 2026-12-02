// Per-category sums (judge, allocator, std/libc, other) of Ir, D1 misses, LL misses, branch mispredicts per op, from the function tables of callgrind_annotate.
import { readFileSync } from 'node:fs';
const dir = process.argv[2];
const scs = process.argv[3] ? process.argv[3].split(',') : ['grow64', 'grow1k', 'growmix', 'regrow', 'wild', 'phase'];
const EV = ['Ir', 'Dr', 'Dw', 'I1mr', 'D1mr', 'D1mw', 'ILmr', 'DLmr', 'DLmw', 'Bc', 'Bcm', 'Bi', 'Bim'];
const ops = (sc, arm) => JSON.parse(readFileSync(`${dir}/${sc}-${arm}.stdout.txt`, 'utf8').trim().split('\n').pop()).ops;
function funcs(sc, arm) {
  const out = []; let inTable = false;
  for (const raw of readFileSync(`${dir}/${sc}-${arm}.annotate.txt`, 'utf8').split('\n')) {
    if (raw.includes('file:function')) { inTable = true; continue; }
    if (inTable && raw.startsWith('---') && out.length) break;
    if (!inTable || raw.startsWith('---')) continue;
    const s = raw.replace(/\(\s*[\d.]+%\)/g, '').trim();
    const tok = s.split(/\s+/);
    if (tok.length < 14) continue;
    const vals = tok.slice(0, 13).map((x) => (x === '.' ? 0 : Number(x.replace(/,/g, ''))));
    if (vals.some((v) => Number.isNaN(v))) continue;
    const name = tok.slice(13).join(' ');
    out.push({ name, ...Object.fromEntries(EV.map((e, i) => [e, vals[i]])) });
  }
  return out;
}
const cat = (n) => (n.includes('examples/g1_wild_judge') ? 'judge' : /crates\/|sefer_|sefer-/.test(n) ? 'sefer' : /mimalloc|mi_|_mi_|libmimalloc/i.test(n) ? 'mimalloc' : /\/rustc\/|libc|memset|memcpy|memmove|\.so/.test(n) ? 'std/libc' : 'other');
const f = (x) => x.toFixed(x < 10 ? 3 : 1);
console.log('scenario | arm | category | Ir/op | D1 miss/op | LL miss/op | branch mispred/op');
for (const sc of scs) for (const arm of ['sefer', 'mi']) {
  const n = ops(sc, arm); const fs = funcs(sc, arm); const agg = {};
  for (const x of fs) { const c = cat(x.name); const a = (agg[c] ??= { ir: 0, d1: 0, ll: 0, bcm: 0 }); a.ir += x.Ir; a.d1 += x.D1mr + x.D1mw; a.ll += x.DLmr + x.DLmw; a.bcm += x.Bcm; }
  for (const [c, a] of Object.entries(agg).sort()) console.log(`${sc} | ${arm} | ${c} | ${f(a.ir / n)} | ${f(a.d1 / n)} | ${f(a.ll / n)} | ${f(a.bcm / n)}`);
}
