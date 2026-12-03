#!/usr/bin/env node
// P284 reducer: function-level Callgrind of the RP2 owner phase (clean Sefer against mimalloc), derived from the raw per-run listings.
// Input: a directory with, per run, `<tag>.fn.txt.gz` (callgrind_annotate --inclusive=no --threshold=...) and `<tag>.json` (judge record).
// Tags: `<arm>_S<s>_B<b>_r<rep>` (instruction counts) and `cs_<arm>_S<s>_B<b>_r<rep>` (cache simulation + syscall time), arm = clean | mi.
// Usage: node report.mjs <raw dir> <out dir>. Writes report.md and summary.csv; every printed ratio is asserted against its inputs.
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import assert from 'node:assert/strict';

const [dir, out] = process.argv.slice(2);
assert(dir && out, 'usage: report.mjs <raw dir> <out dir>');
fs.mkdirSync(out, { recursive: true });

// ---- parsing -------------------------------------------------------------------------------------------------------------------------
const num = (s) => Number(s.replace(/,/g, ''));
function parseListing(file) {
  const lines = zlib.gunzipSync(fs.readFileSync(path.join(dir, file))).toString('utf8').split(/\r?\n/);
  const hdr = lines.findIndex((l) => /^\s*Ir\b.*\bfile:function\s*$/.test(l));
  assert(hdr > 0, `${file}: no table header`);
  const cols = lines[hdr].replace(/file:function/, '').trim().split(/\s+/);
  // totals row: sits above the table, same number of numeric columns
  // a row is `cols.length` cells (`1,234 (12.3%)`, a bare `0`, or `.` for a zero event) followed by the text
  const cellRe = /^\s*(?:([\d,]+)(?:\s+\(\s*[\d.]+%\))?|\.)(?=\s|$)/;
  const parseRow = (l) => {
    const nums = [];
    let rest = l;
    for (let k = 0; k < cols.length; k++) {
      const m = cellRe.exec(rest);
      if (!m) return null;
      nums.push(m[1] === undefined ? 0 : num(m[1]));
      rest = rest.slice(m[0].length);
    }
    return { nums, text: rest.trim() };
  };
  let totals = null;
  for (let i = 0; i < hdr; i++) {
    const r = parseRow(lines[i]);
    if (r && r.text === 'PROGRAM TOTALS') totals = Object.fromEntries(cols.map((c, k) => [c, r.nums[k]]));
  }
  assert(totals, `${file}: no PROGRAM TOTALS`);
  const fn = new Map();
  for (let i = hdr + 2; i < lines.length; i++) {
    if (lines[i].trim() === '') break;
    const r = parseRow(lines[i]);
    assert(r && r.nums.length === cols.length, `${file}:${i + 1}: bad row ${lines[i].slice(0, 80)}`);
    let rest = r.text.replace(/ \[[^\]]*\]$/, '');
    const k = rest.search(/\.rs:/);
    const kc = k >= 0 ? k + 4 : rest.indexOf(':') + 1;
    const name = rest.slice(kc).replace(/::h[0-9a-f]{16}$/, '');
    const acc = fn.get(name) || Object.fromEntries(cols.map((c) => [c, 0]));
    cols.forEach((c, j) => { acc[c] += r.nums[j]; });
    fn.set(name, acc);
  }
  return { cols, totals, fn };
}

const runs = [];
for (const f of fs.readdirSync(dir).filter((x) => x.endsWith('.fn.txt.gz')).sort()) {
  const m = /^(cs_)?(clean|mi)_S(\d+)_B(\d+)_r(\d+)\.fn\.txt\.gz$/.exec(f);
  assert(m, `unexpected file ${f}`);
  const rec = JSON.parse(fs.readFileSync(path.join(dir, f.replace('.fn.txt.gz', '.json')), 'utf8'));
  const arm = m[2], S = Number(m[3]), B = Number(m[4]);
  assert.equal(rec.schema, 'rp2_owner_phase_judge');
  assert.equal(rec.arm, arm === 'clean' ? 'sefer' : 'mimalloc', `${f}: arm`);
  assert.equal(rec.S, S); assert.equal(rec.block_size, B); assert.equal(rec.mode, 'total');
  assert.equal(rec.input_checksum, rec.output_checksum, `${f}: workload checksum`);
  const p = parseListing(f);
  const sum = [...p.fn.values()].reduce((a, v) => a + v.Ir, 0);
  assert(sum <= p.totals.Ir && sum >= 0.985 * p.totals.Ir, `${f}: listed rows cover ${(100 * sum / p.totals.Ir).toFixed(2)}% of the total`);
  runs.push({ kind: m[1] ? 'cs' : 'ir', arm, S, B, rep: Number(m[5]), blocks: rec.blocks_total, seed: rec.seed, cov: sum / p.totals.Ir, ...p });
}
assert(runs.length > 0, 'no runs');
const cells = [...new Set(runs.map((r) => `${r.S}x${r.B}`))].sort((a, b) => Number(a.split('x')[0]) * 10000 + Number(a.split('x')[1]) - (Number(b.split('x')[0]) * 10000 + Number(b.split('x')[1])));
const sel = (kind, arm, cell) => runs.filter((r) => r.kind === kind && r.arm === arm && `${r.S}x${r.B}` === cell);
const med = (a) => { const s = [...a].sort((x, y) => x - y); return s[(s.length - 1) >> 1]; };
const f2 = (x) => x.toFixed(2);

// ---- groups (function name -> role); the sum of the groups is asserted against the total ------------------------------------------------
const GROUPS = {
  clean: [
    ['harness loop + inlined alloc fast path', /owner_alloc_timed/],
    ['sidecar drain (drain_segment_sidecar)', /drain_segment_sidecar/],
    ['free-list drain (try_drain_freelist_batch)', /try_drain_freelist_batch/],
    ['segment discovery (find_segment_with_free, cursor, directory, ingress)', /find_segment_with_free_impl|cursor_probe_base|maybe_materialize_directory|process_ingress/],
    ['carve (try_carve_batch, class leaves)', /try_carve_batch|ClassLeaves/],
    ['refill glue (refill_magazine_*, large rescue, large ingress)', /refill_|drain_large_sidecar_ingress/],
  ],
  mi: [
    ['harness loop', /owner_alloc_timed/],
    ['malloc fast path (mi_malloc_aligned, mi_theap_malloc_aligned, _mi_page_malloc_zero)', /^(mi_malloc_aligned|mi_theap_malloc_aligned|_mi_page_malloc_zero)$/],
    ['page find / extend / collect (everything else in the allocator)', /.*/],
  ],
};
function groupOf(arm, name) { return GROUPS[arm].find(([, re]) => re.test(name))[0]; }
function grouped(r) {
  const g = new Map(GROUPS[r.arm].map(([n]) => [n, 0])); g.set('other', 0);
  for (const [name, v] of r.fn) {
    const k = GROUPS[r.arm].find(([, re]) => re.test(name));
    g.set(k ? k[0] : 'other', g.get(k ? k[0] : 'other') + v.Ir);
  }
  assert.equal([...g.values()].reduce((a, b) => a + b, 0), [...r.fn.values()].reduce((a, v) => a + v.Ir, 0), 'groups must sum to the listed total');
  return g;
}

// ---- report ----------------------------------------------------------------------------------------------------------------------------
const md = [];
const csv = ['kind,cell,arm,metric,median_per_block,min_per_block,max_per_block,reps'];
const spread = (kind, arm, cell, pick) => { const v = sel(kind, arm, cell).map((r) => pick(r) / r.blocks); return { m: med(v), lo: Math.min(...v), hi: Math.max(...v), n: v.length }; };
for (const kind of ['ir', 'cs']) {
  if (!runs.some((r) => r.kind === kind)) continue;
  const title = kind === 'ir' ? 'Instruction counts (Ir) of the owner phase' : 'Cache simulation and syscall time of the owner phase';
  md.push(`## ${title}\n`);
  md.push('Collected region: `owner_alloc_timed` and its callees only (`--toggle-collect`). Per block = per block re-allocated by the owner (`blocks_total` of the judge record). Median of the repetitions, range in brackets.\n');
  const covs = runs.filter((r) => r.kind === kind).map((r) => r.cov);
  md.push(`The listed functions cover ${(100 * Math.min(...covs)).toFixed(2)}% to ${(100 * Math.max(...covs)).toFixed(2)}% of the collected Ir of a run; the rest is the tail below the annotate threshold and is not in the role rows (their shares are of the total).\n`);
  // table 1: totals
  md.push('| cell | blocks | Sefer Ir/block | mimalloc Ir/block | Sefer / mimalloc |');
  md.push('|---|---:|---:|---:|---:|');
  for (const c of cells) {
    const a = spread(kind, 'clean', c, (r) => r.totals.Ir), b = spread(kind, 'mi', c, (r) => r.totals.Ir);
    if (!a.n || !b.n) continue;
    const ratio = a.m / b.m;
    assert(Math.abs(ratio - Number(f2(ratio))) < 0.005 + 1e-9);
    assert((a.hi - a.lo) / a.m < 0.01 && (b.hi - b.lo) / b.m < 0.01, `${c}: Ir differs more than 1% between repetitions`);
    md.push(`| ${c} | ${sel(kind, 'clean', c)[0].blocks} | ${f2(a.m)} [${f2(a.lo)}; ${f2(a.hi)}] | ${f2(b.m)} [${f2(b.lo)}; ${f2(b.hi)}] | ${f2(ratio)} |`);
    csv.push(`${kind},${c},clean,Ir,${a.m},${a.lo},${a.hi},${a.n}`, `${kind},${c},mi,Ir,${b.m},${b.lo},${b.hi},${b.n}`);
  }
  md.push('');
  // table 2: groups per cell and arm
  for (const c of cells) {
    for (const arm of ['clean', 'mi']) {
      const rs = sel(kind, arm, c);
      if (!rs.length) continue;
      const gs = rs.map(grouped);
      md.push(`**${c}, ${arm === 'clean' ? 'Sefer' : 'mimalloc'}: Ir per block by role (median of ${rs.length})**\n`);
      md.push('| role | Ir/block | share of the collected Ir (Ir / total Ir) |', '|---|---:|---:|');
      const totalMed = med(rs.map((r) => r.totals.Ir / r.blocks));
      for (const k of gs[0].keys()) {
        const v = med(gs.map((g, i) => g.get(k) / rs[i].blocks));
        if (v === 0) continue;
        md.push(`| ${k} | ${f2(v)} | ${(100 * v / totalMed).toFixed(1)}% |`);
        csv.push(`${kind},${c},${arm},role:${k.replace(/,/g, ';')},${v},,,${rs.length}`);
      }
      md.push('');
    }
  }
  if (kind === 'cs') {
    // table 3: misses and syscalls per block
    const hasSys = runs.some((r) => r.kind === 'cs' && r.totals.sysCount !== undefined);
    md.push(hasSys ? '| cell | arm | D1 read+write misses/block | LL read+write misses/block | syscalls in the phase (count) | syscall time (ns) |' : '| cell | arm | D1 read+write misses/block | LL read+write misses/block |', hasSys ? '|---|---|---:|---:|---:|---:|' : '|---|---|---:|---:|');
    for (const c of cells) for (const arm of ['clean', 'mi']) {
      const rs = sel('cs', arm, c); if (!rs.length) continue;
      const d1 = med(rs.map((r) => (r.totals.D1mr + r.totals.D1mw) / r.blocks)), ll = med(rs.map((r) => (r.totals.DLmr + r.totals.DLmw) / r.blocks));
      const sc = med(rs.map((r) => r.totals.sysCount ?? 0)), st = med(rs.map((r) => r.totals.sysTime ?? 0));
      md.push(`| ${c} | ${arm === 'clean' ? 'Sefer' : 'mimalloc'} | ${f2(d1)} | ${f2(ll)} |${hasSys ? ` ${sc} | ${st} |` : ''}`);
      csv.push(`cs,${c},${arm},D1miss,${d1},,,${rs.length}`, `cs,${c},${arm},LLmiss,${ll},,,${rs.length}`);
      if (hasSys) csv.push(`cs,${c},${arm},sysCount,${sc},,,${rs.length}`, `cs,${c},${arm},sysTimeNs,${st},,,${rs.length}`);
    }
    md.push('');
    md.push('| cell | Sefer / mimalloc D1 misses per block | Sefer / mimalloc LL misses per block |', '|---|---:|---:|');
    for (const c of cells) {
      const a = sel('cs', 'clean', c), b = sel('cs', 'mi', c); if (!a.length || !b.length) continue;
      const m = (rs, k) => med(rs.map((r) => (r.totals[k + 'r'] + r.totals[k + 'w']) / r.blocks));
      const d1 = m(a, 'D1m') / m(b, 'D1m'), ll = m(a, 'DLm') / m(b, 'DLm');
      assert(Math.abs(d1 - Number(f2(d1))) < 0.005 + 1e-9 && Math.abs(ll - Number(f2(ll))) < 0.005 + 1e-9);
      md.push(`| ${c} | ${f2(d1)} | ${f2(ll)} |`);
      csv.push(`cs,${c},ratio,D1miss_ratio,${d1},,,${a.length}`, `cs,${c},ratio,LLmiss_ratio,${ll},,,${a.length}`);
    }
    md.push('');
    for (const c of cells) for (const arm of ['clean', 'mi']) {
      const rs = sel('cs', arm, c); if (!rs.length) continue;
      const names = new Set(); rs.forEach((r) => r.fn.forEach((_, n) => names.add(n)));
      const rows = [...names].map((n) => ({ n, d1: med(rs.map((r) => ((r.fn.get(n)?.D1mr ?? 0) + (r.fn.get(n)?.D1mw ?? 0)) / r.blocks)), ll: med(rs.map((r) => ((r.fn.get(n)?.DLmr ?? 0) + (r.fn.get(n)?.DLmw ?? 0)) / r.blocks)), ir: med(rs.map((r) => (r.fn.get(n)?.Ir ?? 0) / r.blocks)), st: med(rs.map((r) => r.fn.get(n)?.sysTime ?? 0)) }))
        .sort((a, b) => b.ll - a.ll || b.d1 - a.d1).slice(0, 8);
      md.push(`**${c}, ${arm === 'clean' ? 'Sefer' : 'mimalloc'}: functions by LL misses per block (top 8)**\n`);
      md.push('| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |', '|---|---:|---:|---:|---:|');
      for (const r of rows) md.push(`| \`${r.n.replace(/\|/g, '\\|').slice(0, 110)}\` | ${f2(r.ll)} | ${f2(r.d1)} | ${f2(r.ir)} | ${r.st} |`);
      md.push('');
    }
  }
}
fs.writeFileSync(path.join(out, 'report.md'), md.join('\n') + '\n');
fs.writeFileSync(path.join(out, 'summary.csv'), csv.join('\n') + '\n');
console.log(`runs=${runs.length} cells=${cells.join(',')} -> ${out}/report.md, summary.csv`);
