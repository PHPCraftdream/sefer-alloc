// P282: derive the tables and the summary CSV of the perf-gate (iai-callgrind Ir) rounds of PR 378 from the raw job logs (gzip).
// Statistic: per bench, `Instructions: <head>|<baseline main>` as printed by iai-callgrind; the gate limit is +10 % Ir.
// Rounds 1-3 ran on the branch of the closed PR 378 (heads ac7b6227, 50b521ab, 8e63cec5); round 4 ran on the final sources
// of the replacement PR (head 7978aec9, the same code trees as round 3). Two gate rows each: thin-LTO and no-LTO.
// usage: node docs/perf/p282/iai_gate_report.mjs [--csv <out.csv>]   (prints the Markdown tables)
import fs from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const ROUNDS = [
  { id: 1, run: '47153360160', head: 'ac7b6227' },
  { id: 2, run: '47158359211', head: '50b521ab' },
  { id: 3, run: '47160489398', head: '8e63cec5' },
  { id: 4, run: '47165293332', head: '7978aec9' },
];
const LAST = ROUNDS[ROUNDS.length - 1];
const ROWS = [['thin', 'thin-LTO'], ['nolto', 'no-LTO']];
const LIMIT = 10;
const PAIRS = [
  ['alloc_magazine_prefill_only_16b', 'alloc_magazine_hit_only_16b'],
  ['alloc_zeroed_magazine_prefill_only_16b', 'alloc_zeroed_magazine_hit_only_16b'],
  ['large_cache_prefill_only_4mib', 'large_cache_hit_only_4mib'],
];

function parse(rel) {
  const text = gunzipSync(fs.readFileSync(join(here, rel))).toString();
  const lines = text.split(/\r?\n/).map((l) => l.replace(/\x1b\[[0-9;]*m/g, '').replace(/^\S+Z /, ''));
  const out = new Map();
  let name = null;
  for (const l of lines) {
    let m = l.match(/^(perf_gate_iai::\S+)\s*$/);
    if (m) { name = m[1].split('::').pop(); continue; }
    m = l.match(/^\s*Instructions:\s+(\d+)\|(\d+)\s+\(/);
    if (m && name) {
      if (out.has(name)) throw new Error(`duplicate bench ${name} in ${rel}`);
      out.set(name, { head: Number(m[1]), base: Number(m[2]) });
      name = null;
    }
  }
  return out;
}

const data = {};
for (const r of ROUNDS) for (const [row] of ROWS) {
  const m = parse(`round${r.id}_${row}.log.gz`);
  if (m.size !== 106) throw new Error(`round ${r.id} ${row}: ${m.size} benches, expected 106`);
  data[`${r.id}|${row}`] = m;
}
const pct = (e) => ((e.head - e.base) / e.base) * 100;
const f2 = (x) => x.toFixed(2);
const sign = (x) => (x >= 0 ? `+${x}` : `${x}`);

const md = [];
const csv = [['round', 'run', 'head', 'row', 'bench', 'ir_baseline_main', 'ir_head', 'delta', 'delta_pct']];
md.push('| round | run | head | row | benches | changed | over +10 % | largest increase | lowest change |');
md.push('|---|---|---|---|---|---|---|---|---|');
const over = [];
for (const r of ROUNDS) for (const [row, label] of ROWS) {
  const m = data[`${r.id}|${row}`];
  const es = [...m.entries()];
  const changed = es.filter(([, e]) => e.head !== e.base);
  const bad = es.filter(([, e]) => pct(e) > LIMIT);
  const up = [...changed].sort((a, b) => pct(b[1]) - pct(a[1]))[0];
  const down = [...changed].sort((a, b) => pct(a[1]) - pct(b[1]))[0];
  for (const [n, e] of es) csv.push([r.id, r.run, r.head, label, n, e.base, e.head, e.head - e.base, f2(pct(e))]);
  md.push(`| ${r.id} | ${r.run} | \`${r.head}\` | ${label} | ${m.size} | ${changed.length} | ${bad.length} | ${up[0]} ${f2(pct(up[1]))} % | ${down[0]} ${f2(pct(down[1]))} % |`);
  for (const [n, e] of bad) over.push({ r, label, n, e });
}
md.push('');
md.push('Benches over the +10 % Ir limit, per round and row (Ir main → Ir head):');
md.push('');
md.push('| round | row | bench | main | head | delta | delta % |');
md.push('|---|---|---|---|---|---|---|');
for (const { r, label, n, e } of over) md.push(`| ${r.id} | ${label} | ${n} | ${e.base} | ${e.head} | ${sign(e.head - e.base)} | ${f2(pct(e))} % |`);
md.push('');
md.push(`Final round (${LAST.id}): \`decomp_full_cycle_8x\` and the four benches that moved most in absolute Ir (main → head):`);
md.push('');
md.push('| bench | thin-LTO main | thin-LTO head | delta | no-LTO main | no-LTO head | delta |');
md.push('|---|---|---|---|---|---|---|');
const t3 = data[`${LAST.id}|thin`], n3 = data[`${LAST.id}|nolto`];
const top = [...t3.entries()].filter(([n]) => n !== 'decomp_full_cycle_8x').sort((a, b) => Math.abs(b[1].head - b[1].base) - Math.abs(a[1].head - a[1].base)).slice(0, 4).map(([n]) => n);
for (const n of ['decomp_full_cycle_8x', ...top]) {
  const a = t3.get(n), b = n3.get(n);
  md.push(`| ${n} | ${a.base} | ${a.head} | ${sign(a.head - a.base)} | ${b.base} | ${b.head} | ${sign(b.head - b.base)} |`);
}
md.push('');
md.push('Set-up constant versus timed operation. In each pair the second arm is the first plus one terminal operation, so the difference of the two heads minus the difference of the two baselines is the change of that one operation:');
md.push('');
md.push('| round | pair | row | prefill-only delta | hit-only delta | change of the one operation |');
md.push('|---|---|---|---|---|---|');
for (const r of ROUNDS) for (const [a, b] of PAIRS) for (const [row, label] of ROWS) {
  const m = data[`${r.id}|${row}`];
  const [x, y] = [m.get(a), m.get(b)];
  md.push(`| ${r.id} | ${a} / ${b} | ${label} | ${sign(x.head - x.base)} | ${sign(y.head - y.base)} | ${sign((y.head - x.head) - (y.base - x.base))} |`);
}
// Assertions on the printed arithmetic.
for (const [k, m] of Object.entries(data)) for (const [n, e] of m) if (!Number.isInteger(e.head) || !Number.isInteger(e.base) || e.base <= 0) throw new Error(`bad row ${k} ${n}`);
if (over.some((o) => o.r.id >= 3)) throw new Error('rounds 3 and 4 must have no bench over the limit');
console.log(md.join('\n'));
const i = process.argv.indexOf('--csv');
if (i !== -1) fs.writeFileSync(process.argv[i + 1], csv.map((r) => r.join(',')).join('\n') + '\n');
