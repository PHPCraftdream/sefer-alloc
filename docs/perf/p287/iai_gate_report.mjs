// P287: derive the tables and the summary CSV of the perf-gate (iai-callgrind Ir) run of the hot-row mirror S1 candidate (PR 386)
// from the raw job logs (gzip). Statistic: per bench, `Instructions: <head>|<baseline main>` as printed by iai-callgrind; the gate limit is +10 % Ir.
// usage: node docs/perf/p287/iai_gate_report.mjs [--csv <out.csv>] [--check <report.md>]   (prints the Markdown tables)
import fs from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const here = dirname(fileURLToPath(import.meta.url));
const ROWS = [['thin', 'thin-LTO', 'perfgate_thin.log.gz'], ['nolto', 'no-LTO', 'perfgate_nolto.log.gz']];
const LIMIT = 10;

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
      assert(!out.has(name), `duplicate bench ${name} in ${rel}`);
      out.set(name, { head: Number(m[1]), base: Number(m[2]) });
      name = null;
    }
  }
  return out;
}

const pct = (r) => ((r.head - r.base) / r.base) * 100;
const md = [];
const csv = ['row,bench,base_ir,head_ir,delta_ir,delta_pct,over_limit'];
const summary = [];
for (const [key, label, file] of ROWS) {
  const rows = parse(file);
  assert.equal(rows.size, 106, `${label}: expected 106 benches`);
  const changed = [...rows].filter(([, r]) => r.head !== r.base).sort((a, b) => Math.abs(pct(b[1])) - Math.abs(pct(a[1])));
  const over = changed.filter(([, r]) => pct(r) > LIMIT);
  const worst = changed.reduce((m, [n, r]) => (pct(r) > m.p ? { n, p: pct(r) } : m), { n: '', p: -Infinity });
  summary.push({ label, total: rows.size, changed: changed.length, over: over.length, worst });
  for (const [n, r] of rows) csv.push([label, n, r.base, r.head, r.head - r.base, pct(r).toFixed(2), pct(r) > LIMIT ? 'yes' : 'no'].join(','));
  md.push(`**${label}: benches that changed (${changed.length} of ${rows.size}), sorted by relative change; over the +${LIMIT}% limit are marked**\n`);
  md.push('| bench | base Ir | head Ir | delta Ir | delta % (delta / base) | over limit |', '|---|---:|---:|---:|---:|---|');
  for (const [n, r] of changed.slice(0, 20)) md.push(`| ${n} | ${r.base} | ${r.head} | ${r.head - r.base >= 0 ? '+' : ''}${r.head - r.base} | ${pct(r) >= 0 ? '+' : ''}${pct(r).toFixed(2)}% | ${pct(r) > LIMIT ? '**yes**' : 'no'} |`);
  md.push('');
}
md.push('| row | benches | changed (head Ir differs from base) | over the +10% limit | largest increase |', '|---|---:|---:|---:|---|');
for (const s of summary) md.push(`| ${s.label} | ${s.total} | ${s.changed} | ${s.over} | ${s.worst.n} (+${s.worst.p.toFixed(2)}%) |`);
md.push('');

const argv = process.argv.slice(2);
if (argv.includes('--csv')) fs.writeFileSync(argv[argv.indexOf('--csv') + 1], csv.join('\n') + '\n');
if (argv.includes('--check')) {
  const doc = fs.readFileSync(argv[argv.indexOf('--check') + 1], 'utf8').split('\n');
  let at = 0, n = 0;
  for (const r of md.filter((l) => l.startsWith('|'))) {
    const k = doc.indexOf(r, at);
    assert(k >= 0, `table row missing or out of order in the report: ${r.slice(0, 90)}`);
    at = k + 1; n++;
  }
  console.log(`ok: ${n} table rows found verbatim in the report`);
} else {
  console.log(md.join('\n'));
}
