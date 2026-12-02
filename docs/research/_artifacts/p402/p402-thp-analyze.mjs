// #253 H1: paired analysis of the THP system-mode sweep. Usage: node p402-thp-analyze.mjs <raw.jsonl>
// Pairs sefer and mi by (rep, mode, scenario); ratio = sefer ns_per_op / mi ns_per_op; GM and 95 % t-interval of the 12 paired log-ratios.
import { readFileSync } from 'node:fs';
const rows = readFileSync(process.argv[2], 'utf8').trim().split('\n').map(JSON.parse);
const MODES = ['madvise', 'always', 'never'];
const SCS = ['growmix', 'wild', 'regrow', 'grow1k', 'grow64', 'phase'];
const T95 = { 11: 2.201 }; // t(0.975, df=11)
const key = (r) => `${r.rep}|${r.mode}|${r.scenario}|${r.label}`;
const idx = new Map();
for (const r of rows) {
  if (idx.has(key(r))) throw new Error(`duplicate row ${key(r)}`);
  if (!r.readback.includes(`[${r.mode}]`)) throw new Error(`readback ${r.readback} does not match mode ${r.mode} (${key(r)})`);
  if (r.label !== r.arm) throw new Error(`label/arm mismatch ${key(r)}`);
  idx.set(key(r), r);
}
if (rows.length !== 12 * 3 * 6 * 2) throw new Error(`expected 432 rows, got ${rows.length}`);
const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
const med = (a) => { const s = [...a].sort((x, y) => x - y); return (s[5] + s[6]) / 2; };
const out = [];
console.log('mode     scenario  n  GM(sefer/mi)  95% interval        sefer ns/op  mi ns/op   faults sefer/mi (median)   anon_huge_peak MiB sefer/mi (median)   user ms sefer/mi   kernel ms sefer/mi');
for (const mode of MODES) {
  for (const sc of SCS) {
    const lr = []; const sN = []; const mN = []; const sF = []; const mF = []; const sH = []; const mH = []; const sU = []; const mU = []; const sK = []; const mK = [];
    for (let rep = 1; rep <= 12; rep++) {
      const s = idx.get(`${rep}|${mode}|${sc}|sefer`); const m = idx.get(`${rep}|${mode}|${sc}|mi`);
      if (!s || !m) throw new Error(`missing pair rep ${rep} ${mode} ${sc}`);
      lr.push(Math.log(s.ns_per_op / m.ns_per_op)); sN.push(s.ns_per_op); mN.push(m.ns_per_op);
      sF.push(s.faults); mF.push(m.faults); sH.push(s.anon_huge_peak / 1048576); mH.push(m.anon_huge_peak / 1048576);
      sU.push(s.user_ms); mU.push(m.user_ms); sK.push(s.kernel_ms); mK.push(m.kernel_ms);
    }
    const mu = mean(lr); const sd = Math.sqrt(lr.reduce((a, x) => a + (x - mu) ** 2, 0) / 11); const h = T95[11] * sd / Math.sqrt(12);
    const f = (x) => x.toFixed(3);
    const row = { mode, sc, gm: Math.exp(mu), lo: Math.exp(mu - h), hi: Math.exp(mu + h) };
    out.push(row);
    console.log(`${mode.padEnd(8)} ${sc.padEnd(8)} ${lr.length}  ${f(row.gm)}        ${f(row.lo)}-${f(row.hi)}     ${mean(sN).toFixed(1).padStart(8)}   ${mean(mN).toFixed(1).padStart(8)}   ${String(med(sF)).padStart(7)}/${String(med(mF)).padEnd(7)}   ${med(sH).toFixed(0).padStart(6)}/${med(mH).toFixed(0).padEnd(6)}   ${mean(sU).toFixed(0)}/${mean(mU).toFixed(0)}   ${mean(sK).toFixed(0)}/${mean(mK).toFixed(0)}`);
  }
}
// self-check: recompute one ratio independently
const chk = out.find((r) => r.mode === 'always' && r.sc === 'phase');
let s0 = 0; for (let rep = 1; rep <= 12; rep++) s0 += Math.log(idx.get(`${rep}|always|phase|sefer`).ns_per_op / idx.get(`${rep}|always|phase|mi`).ns_per_op);
if (Math.abs(Math.exp(s0 / 12) - chk.gm) > 1e-12) throw new Error('self-check failed');
console.log('self-check ok');
