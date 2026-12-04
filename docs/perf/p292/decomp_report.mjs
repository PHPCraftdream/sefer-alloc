#!/usr/bin/env node
// P292: decomposition of the G1 gaps between SeferAlloc (`production`) and mimalloc, derived from raw per-run data.
// Inputs (next to this script, or --dir <data dir>): native.jsonl.gz (one record per judge process: judge record + wait4 usage),
// callgrind/<tag>.fn.txt.gz + <tag>.json with tag = cg<scale>_<cfg>_<arm>_<scenario> (scale: 0p25 or 1; cfg: ll32 = 32 MiB simulated
// last-level cache; only this configuration is committed), machine.txt, bin.sha256.
// usage: node decomp_report.mjs [--dir <data dir>] [--csv <out.csv>] [--check <report.md>]   (prints the Markdown tables)
import fs from 'node:fs';
import zlib from 'node:zlib';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const argv = process.argv.slice(2);
const opt = (k) => { const i = argv.indexOf(k); return i >= 0 ? argv[i + 1] : null; };
const DIR = opt('--dir') ?? path.dirname(fileURLToPath(import.meta.url));
const SC = ['grow64', 'grow1k', 'growmix', 'regrow', 'wild', 'phase', 'large'];
const ARMS = ['sefer', 'mi'];
const SCALES = [{ scale: 1, tag: '1', reps: 15 }, { scale: 0.25, tag: '0p25', reps: 9 }];
const T95 = { 8: 2.306, 14: 2.145 }; // two-sided 95% t quantile by degrees of freedom (reps - 1)
const f2 = (x) => x.toFixed(2), f3 = (x) => x.toFixed(3);
const int = (n) => Math.round(n).toLocaleString('en-US');
const gz = (f) => zlib.gunzipSync(fs.readFileSync(path.join(DIR, f))).toString('utf8');

// ---- native paired runs --------------------------------------------------------------------------------------------------------------
const native = gz('native.jsonl.gz').split('\n').filter(Boolean).map((l) => JSON.parse(l));
assert.equal(native.length, SCALES.reduce((a, s) => a + s.reps * 7 * 4, 0), 'native record count');
const pick = (scale, sc, rep, arm) => native.filter((r) => r.scale === scale && r.scenario === sc && r.rep === rep && r.arm === arm);
for (const { scale, reps } of SCALES) for (const sc of SC) {
  const cks = new Set(), ops = new Set();
  for (let rep = 1; rep <= reps; rep++) for (const arm of ARMS) {
    const rs = pick(scale, sc, rep, arm);
    assert.equal(rs.length, 2, `${scale} ${sc} ${rep} ${arm}: two runs per arm and repetition`);
    for (const r of rs) {
      assert.equal(r.rec.arm, arm); assert.equal(r.rec.scenario, sc); assert.equal(r.rec.scale, scale);
      cks.add(r.rec.checksum); ops.add(r.rec.ops);
    }
  }
  assert.equal(cks.size, 1, `${scale} ${sc}: both arms and every repetition must compute the same checksum`);
  assert.equal(ops.size, 1, `${scale} ${sc}: the same operation count in every run`);
}
const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
const METRICS = {
  'judge ns per op': (r) => r.rec.ns_per_op,
  'process CPU (user + kernel)': (r) => r.rusage.utime_s + r.rusage.stime_s,
  'user CPU': (r) => r.rusage.utime_s,
  'kernel CPU': (r) => r.rusage.stime_s,
  'minor faults': (r) => r.rusage.minflt,
  'peak RSS': (r) => r.rusage.maxrss_kib,
};
function paired(scale, reps, sc, metric) {
  const f = METRICS[metric];
  const lr = [];
  for (let rep = 1; rep <= reps; rep++) {
    const s = mean(pick(scale, sc, rep, 'sefer').map(f)), m = mean(pick(scale, sc, rep, 'mi').map(f));
    if (!(s > 0 && m > 0)) return null; // a tick-sampled CPU split can be zero in a short run
    lr.push(Math.log(s / m));
  }
  const n = lr.length, mu = mean(lr), sd = Math.sqrt(lr.reduce((a, b) => a + (b - mu) ** 2, 0) / (n - 1));
  const h = T95[n - 1] * sd / Math.sqrt(n);
  return { gm: Math.exp(mu), lo: Math.exp(mu - h), hi: Math.exp(mu + h) };
}
const cell = (p) => (p ? `${f3(p.gm)} [${f3(p.lo)}; ${f3(p.hi)}]` : "n/a (a zero sample)");
const md = [];
const csv = ['section,scale_or_cfg,scenario,key,value'];
const row = (...a) => csv.push(a.join(','));
const NATIVE_COLS = ['judge ns per op', 'process CPU (user + kernel)', 'user CPU', 'kernel CPU', 'minor faults', 'peak RSS'];
for (const { scale, reps } of SCALES) {
  md.push(`| scale ${scale}, ${reps} repetitions | ${NATIVE_COLS.map((c) => `${c}, Sefer / mimalloc [95% interval]`).join(' | ')} |`, `|---|${NATIVE_COLS.map(() => '---:').join('|')}|`);
  for (const sc of SC) {
    const cells = NATIVE_COLS.map((m) => { const p = paired(scale, reps, sc, m); row('native_ratio', scale, sc, m, p ? `${p.gm};${p.lo};${p.hi}` : 'na'); return cell(p); });
    md.push(`| ${sc} | ${cells.join(' | ')} |`);
  }
  md.push('');
}

// ---- Callgrind listings -------------------------------------------------------------------------------------------------------------
const num = (s) => Number(s.replace(/,/g, ''));
const cellRe = /^\s*(?:([\d,]+)(?:\s+\(\s*[\d.]+%\))?|\.)(?=\s|$)/;
function parseListing(file) {
  const lines = gz(file).split(/\r?\n/);
  const hdr = lines.findIndex((l) => /^\s*Ir\b.*\bfile:function\s*$/.test(l));
  assert(hdr > 0, `${file}: no table header`);
  const cols = lines[hdr].replace(/file:function/, '').trim().split(/\s+/);
  const parseRow = (l) => {
    const nums = []; let rest = l;
    for (let k = 0; k < cols.length; k++) { const m = cellRe.exec(rest); if (!m) return null; nums.push(m[1] === undefined ? 0 : num(m[1])); rest = rest.slice(m[0].length); }
    return { nums, text: rest.trim() };
  };
  const llm = lines.map((l) => /^LL cache: (\d+) B, (\d+) B, (\d+)-way/.exec(l)).find(Boolean);
  assert(llm, `${file}: no LL cache header`);
  let totals = null;
  for (let i = 0; i < hdr; i++) { const r = parseRow(lines[i]); if (r && r.text === 'PROGRAM TOTALS') totals = Object.fromEntries(cols.map((c, k) => [c, r.nums[k]])); }
  assert(totals, `${file}: no PROGRAM TOTALS`);
  const rows = [];
  for (let i = hdr + 2; i < lines.length; i++) {
    if (lines[i].trim() === '') break;
    const r = parseRow(lines[i]);
    assert(r, `${file}:${i + 1}: bad row`);
    let text = r.text, obj = '';
    const om = /\s\[([^\]]*)\]$/.exec(text);
    if (om) { obj = om[1]; text = text.slice(0, om.index); }
    const fm = /^(.*?\.(?:rs|c|h|S|cc|cpp|inc)):(.*)$/.exec(text);
    const file_ = fm ? fm[1] : '???', fn = (fm ? fm[2] : text.replace(/^[^:]*:/, '')).replace(/::h[0-9a-f]{16}$/, '');
    rows.push({ v: Object.fromEntries(cols.map((c, k) => [c, r.nums[k]])), file: file_, fn, obj });
  }
  return { cols, totals, rows, ll: Number(llm[1]), llWays: Number(llm[3]) };
}
// who executes the row: the judge harness, the allocator under test, or libc / libm / loader
function category(r, arm) {
  if (/\.so(\.\d+)*$/.test(r.obj) || /\/ld-linux/.test(r.obj)) return 'libc, libm, loader';
  if (/^examples\/g1_wild_judge/.test(r.file)) return 'judge';
  if (arm === 'sefer' && /^(crates|src)\//.test(r.file)) return 'allocator';
  if (arm === 'mi' && /libmimalloc-sys|\/mimalloc\//.test(r.file)) return 'allocator';
  if (/^<rustc>\//.test(r.file)) return /sefer_|sefer-/.test(r.fn) && !/g1_wild_judge/.test(r.fn) ? 'allocator' : 'judge';
  if (/g1_wild_judge/.test(r.fn)) return 'judge';
  return 'libc, libm, loader';
}
const CATS = ['judge', 'allocator', 'libc, libm, loader'];
const cg = new Map();
for (const { tag: st, scale } of SCALES) for (const cfg of ['ll32']) for (const sc of SC) for (const arm of ARMS) {
  const tag = `cg${st}_${cfg}_${arm}_${sc}`;
  const rec = JSON.parse(fs.readFileSync(path.join(DIR, 'callgrind', `${tag}.json`), 'utf8').trim());
  assert.equal(rec.scenario, sc); assert.equal(rec.arm, arm); assert.equal(rec.scale, scale);
  const p = parseListing(`callgrind/${tag}.fn.txt.gz`);
  const cover = p.rows.reduce((a, r) => a + r.v.Ir, 0) / p.totals.Ir;
  assert(cover >= 0.985 && cover <= 1.000001, `${tag}: listed rows cover ${(100 * cover).toFixed(2)}% of Ir`);
  const byCat = Object.fromEntries(CATS.map((c) => [c, Object.fromEntries(p.cols.map((e) => [e, 0]))]));
  for (const r of p.rows) { const c = byCat[category(r, arm)]; for (const e of p.cols) c[e] += r.v[e]; }
  for (const e of p.cols) {
    const sum = CATS.reduce((a, c) => a + byCat[c][e], 0);
    assert(sum <= p.totals[e] && sum >= 0.985 * p.totals[e], `${tag}: categories cover ${e}`);
  }
  cg.set(tag, { rec, ...p, byCat });
}
const get = (st, cfg, arm, sc) => cg.get(`cg${st}_${cfg}_${arm}_${sc}`);
const LL = { ll32: get('1', 'll32', 'sefer', 'grow64').ll };
assert.equal(LL.ll32, 33554432);
for (const { tag: st } of SCALES) for (const cfg of ['ll32']) for (const sc of SC) {
  const a = get(st, cfg, 'sefer', sc), b = get(st, cfg, 'mi', sc);
  assert.equal(a.rec.ops, b.rec.ops, `${st} ${cfg} ${sc}: ops`); assert.equal(a.rec.checksum, b.rec.checksum, `${st} ${cfg} ${sc}: checksum`);
  assert.equal(a.ll, LL[cfg]); assert.equal(b.ll, LL[cfg]);
}
const ARMNAME = { sefer: 'Sefer', mi: 'mimalloc' };

for (const { scale, tag: st, reps } of SCALES) {
  // instructions against CPU time (whole process, same scale)
  md.push(`| scale ${scale} | judge ops | Ir per op, Sefer | Ir per op, mimalloc | Ir ratio, Sefer / mimalloc | process CPU ratio (native, ${reps} repetitions) | CPU per Ir ratio, derived | share of the CPU gap explained by Ir (ln Ir ratio / ln CPU ratio) |`, '|---|---:|---:|---:|---:|---:|---:|---:|');
  for (const sc of SC) {
    const a = get(st, 'll32', 'sefer', sc), b = get(st, 'll32', 'mi', sc);
    const irr = a.totals.Ir / b.totals.Ir;
    const cpu = paired(scale, reps, sc, 'process CPU (user + kernel)');
    const per = cpu.gm / irr;
    const share = cpu.lo <= 1 ? 'no CPU gap (interval contains 1)' : irr <= 1 ? 'none (Ir ratio at or below 1)' : f2(Math.log(irr) / Math.log(cpu.gm));
    row('ir_vs_cpu', scale, sc, 'ir_ratio;cpu_ratio;cpu_per_ir', `${irr};${cpu.gm};${per}`);
    md.push(`| ${sc} | ${int(a.rec.ops)} | ${f2(a.totals.Ir / a.rec.ops)} | ${f2(b.totals.Ir / b.rec.ops)} | ${f3(irr)} | ${f3(cpu.gm)} | ${f3(per)} | ${share} |`);
  }
  md.push('');
  // instructions per operation by who executes them
  md.push(`| scale ${scale} | arm | judge | allocator | libc, libm, loader | total (Ir per op) |`, '|---|---|---:|---:|---:|---:|');
  for (const sc of SC) for (const arm of ARMS) {
    const a = get(st, 'll32', arm, sc);
    const v = CATS.map((c) => a.byCat[c].Ir / a.rec.ops);
    CATS.forEach((c, i) => row('ir_per_op', scale, sc, `${arm}:${c}`, v[i]));
    md.push(`| ${sc} | ${ARMNAME[arm]} | ${v.map(f2).join(' | ')} | ${f2(a.totals.Ir / a.rec.ops)} |`);
  }
  md.push('');
  // simulated cache misses for both LL configurations
  for (const cfg of ['ll32']) {
    md.push(`| scale ${scale}, LL 32 MiB | arm | D1 read misses | LL read misses | LL write misses | LL read misses in allocator code | LL read misses, Sefer / mimalloc | D1 read misses, Sefer / mimalloc |`, '|---|---|---:|---:|---:|---:|---:|---:|');
    for (const sc of SC) for (const arm of ARMS) {
      const a = get(st, cfg, arm, sc), b = get(st, cfg, 'mi', sc), s = get(st, cfg, 'sefer', sc);
      const llr = s.totals.DLmr / b.totals.DLmr, d1r = s.totals.D1mr / b.totals.D1mr;
      ['D1mr', 'DLmr', 'DLmw'].forEach((e) => row('cachesim', `${scale}:${cfg}`, sc, `${arm}:${e}`, a.totals[e]));
      row('cachesim', `${scale}:${cfg}`, sc, `${arm}:DLmr_allocator`, a.byCat.allocator.DLmr);
      md.push(`| ${sc} | ${ARMNAME[arm]} | ${int(a.totals.D1mr)} | ${int(a.totals.DLmr)} | ${int(a.totals.DLmw)} | ${int(a.byCat.allocator.DLmr)} | ${arm === 'sefer' ? f2(llr) : ''} | ${arm === 'sefer' ? f2(d1r) : ''} |`);
    }
    md.push('');
  }
}
// the five largest allocator functions by Ir per arm at scale 1 (grouped by the enclosing function, inlined code included)
const short = (k) => k.replace(/ \(\.llvm[^)]*\)/, '').replace(/<[^<>]*>/g, '').replace(/[<>]/g, '').split('::').slice(-2).join('::').replace(/`/g, '').slice(0, 70);
md.push('| scale 1 | arm | rank | allocator function (enclosing) | Ir per op | LL read misses (32 MiB) | LL write misses (32 MiB) |', '|---|---|---:|---|---:|---:|---:|');
for (const sc of SC) for (const arm of ARMS) {
  const a = get('1', 'll32', arm, sc);
  const m = new Map();
  for (const r of a.rows) if (category(r, arm) === 'allocator') {
    const k = short(r.fn) || r.fn;
    const e = m.get(k) ?? { Ir: 0, DLmr: 0, DLmw: 0 }; e.Ir += r.v.Ir; e.DLmr += r.v.DLmr; e.DLmw += r.v.DLmw; m.set(k, e);
  }
  [...m].sort((x, y) => y[1].Ir - x[1].Ir).slice(0, 5).forEach(([k, e], i) => {
    row('top_fn', '1:ll32', sc, `${arm}:${i + 1}:${k.replace(/,/g, ';')}`, `${e.Ir / a.rec.ops};${e.DLmr};${e.DLmw}`);
    md.push(`| ${sc} | ${ARMNAME[arm]} | ${i + 1} | \`${k}\` | ${f2(e.Ir / a.rec.ops)} | ${int(e.DLmr)} | ${int(e.DLmw)} |`);
  });
}
md.push('');
// the five allocator functions with the most LL read misses per arm at scale 1
md.push('| scale 1 | arm | rank | allocator function (enclosing), by LL read misses | LL read misses (32 MiB) | per judge op |', '|---|---|---:|---|---:|---:|');
for (const sc of SC) for (const arm of ARMS) {
  const a = get('1', 'll32', arm, sc);
  const m = new Map();
  for (const r of a.rows) if (category(r, arm) === 'allocator') {
    const k = short(r.fn) || r.fn;
    m.set(k, (m.get(k) ?? 0) + r.v.DLmr);
  }
  [...m].sort((x, y) => y[1] - x[1]).slice(0, 4).forEach(([k, e], i) => {
    row('top_miss_fn', '1:ll32', sc, `${arm}:${i + 1}:${k.replace(/,/g, ';')}`, e);
    md.push(`| ${sc} | ${ARMNAME[arm]} | ${i + 1} | \`${k}\` | ${int(e)} | ${(e / a.rec.ops).toFixed(3)} |`);
  });
}
md.push('');
md.push(`Simulated last-level cache, from the header of every listing: ${int(LL.ll32)} B, ${get('1', 'll32', 'sefer', 'grow64').llWays}-way, 64 B lines.`);
row('config', 'll_bytes', 'all', 'll32', `${LL.ll32}`);

if (argv.includes('--csv')) fs.writeFileSync(opt('--csv'), csv.join('\n') + '\n');
if (argv.includes('--check')) {
  const doc = fs.readFileSync(opt('--check'), 'utf8').split('\n');
  let at = 0, n = 0;
  for (const r of md.filter((l) => l.startsWith('|'))) {
    const k = doc.indexOf(r, at);
    assert(k >= 0, `table row missing or out of order in the report: ${r.slice(0, 100)}`);
    at = k + 1; n++;
  }
  console.log(`ok: ${n} table rows found verbatim in the report`);
} else console.log(md.join('\n'));
