// Task #235: derives the no-LTO const-tables measurement tables from committed raw data only
// (GitHub Actions perf-gate logs and Callgrind output files, all gzip). Never launches a benchmark.
// Usage: node scripts/p235_nolto_report.mjs           (regenerate the CSVs and the report's generated blocks)
//        node scripts/p235_nolto_report.mjs --check   (fail if committed outputs differ from regeneration)
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { fileURLToPath } from 'node:url';

const perf = new URL('../docs/perf/', import.meta.url);
const read = (name) => gunzipSync(readFileSync(new URL(name, perf))).toString('utf8');
const assert = (ok, message) => { if (!ok) throw new Error(`p235_nolto_report: ${message}`); };
const fmt = (n) => n.toLocaleString('en-US');
const signed = (n) => (n > 0 ? `+${fmt(n)}` : fmt(n));
const pct = (n, d) => { assert(d !== 0, 'zero denominator'); return `${(100 * n / d).toFixed(2)}%`; };
const strip = (s) => s.replace(/\x1b\[[0-9;]*[A-Za-z]/g, '');

// ---- identity of the measured data (checked against the logs themselves where they carry it) ----
const RUNS = {
  main: { id: '46306160013', sha: 'e432e0df3d5d92227d45e15dfdf30b7447e8dd69', log: 'P235_perfgate_main_46306160013.log.gz' },
  pr322: { id: '46314547134', sha: '9fd9a912', log: 'P235_perfgate_pr322_46314547134.log.gz' },
};
const CG = {
  before_lto: 'P235_callgrind_before_lto_46306155578.out.gz',
  before_nolto: 'P235_callgrind_before_nolto_46306155578.out.gz',
  after_lto: 'P235_callgrind_after_lto_46310217685.out.gz',
  after_nolto: 'P235_callgrind_after_nolto_46310217685.out.gz',
};

// ---- perf-gate log parsing (job-exact, per-bench Instructions) ----
const GATE_JOB = { lto: 'instruction-count regression gate', nolto: 'instruction-count regression gate (no-LTO, user-default codegen)' };
function parseGate(log, job) {
  const out = new Map();
  let bench = null;
  for (const raw of log.split('\n')) {
    const line = strip(raw);
    if (line.split('\t')[0] !== GATE_JOB[job]) continue;
    const b = /perf_gate_iai::perf_gate::(\S+)/.exec(line);
    if (b) { bench = b[1]; continue; }
    const i = /Instructions:\s+(\d+)\|/.exec(line);
    if (i && bench && !out.has(bench)) { out.set(bench, Number(i[1])); bench = null; }
  }
  return out;
}
const PROD_JOB = { lto: 'production allocator comparison (thin-LTO)', nolto: 'production allocator comparison (no-LTO)' };
function parseProduction(log, job) {
  const out = new Map();
  let bench = null;
  for (const raw of log.split('\n')) {
    const line = strip(raw);
    if (line.split('\t')[0] !== PROD_JOB[job]) continue;
    const b = /perf_gate_production_iai::gate::production_allocator_comparison::(\S+)/.exec(line);
    if (b) { bench = b[1]; continue; }
    const i = /Instructions:\s+(\d+)\|/.exec(line);
    if (i && bench && !out.has(bench)) { out.set(bench, Number(i[1])); bench = null; }
  }
  return out;
}

// ---- Callgrind: exclusive Ir per function and per source line of one function ----
function callgrind(text, wantFn) {
  const names = { fl: new Map(), fn: new Map() };
  const nm = (kind, s) => {
    const m = /^\((\d+)\)(?:\s+(.*))?$/.exec(s.trim());
    if (!m) return s.trim();
    if (m[2]) names[kind].set(m[1], m[2]);
    return names[kind].get(m[1]) ?? `#${m[1]}`;
  };
  const fnExcl = new Map(); const lines = new Map();
  let fn = null; let file = null; let line = 0; let afterCalls = false; let total = 0;
  for (const raw of text.split(/\r?\n/)) {
    if (raw.startsWith('fl=') || raw.startsWith('fi=') || raw.startsWith('fe=')) { file = nm('fl', raw.slice(3)); continue; }
    if (raw.startsWith('fn=')) { fn = nm('fn', raw.slice(3)); continue; }
    if (raw.startsWith('cfi=') || raw.startsWith('cfl=')) { nm('fl', raw.slice(4)); continue; }
    if (raw.startsWith('cfn=')) { nm('fn', raw.slice(4)); continue; }
    if (raw.startsWith('calls=')) { afterCalls = true; continue; }
    const m = /^([+\-]?\d+|\*)\s+(\d+)/.exec(raw);
    if (!m) continue;
    const p = m[1];
    if (p !== '*') line = (p[0] === '+' || p[0] === '-') ? line + Number(p) : Number(p);
    const ir = Number(m[2]);
    if (afterCalls) { afterCalls = false; continue; }
    if (!fn) continue;
    fnExcl.set(fn, (fnExcl.get(fn) ?? 0) + ir); total += ir;
    if (fn.includes(wantFn)) {
      const key = `${(file ?? '?').replace(/^.*?(crates\/|src\/|benches\/|library\/)/, '$1')}:${line}`;
      lines.set(key, (lines.get(key) ?? 0) + ir);
    }
  }
  return { fnExcl, lines, total };
}
const sumMatching = (m, sub) => [...m].filter(([k]) => k.includes(sub)).reduce((n, [, v]) => n + v, 0);

// ---- derive everything ----
const logs = { main: read(RUNS.main.log), pr322: read(RUNS.pr322.log) };
const gate = {};
for (const job of ['lto', 'nolto']) {
  gate[job] = { main: parseGate(logs.main, job), pr322: parseGate(logs.pr322, job) };
  assert(gate[job].main.size === 106 && gate[job].pr322.size === 106, `${job}: expected 106 benches in both logs, got ${gate[job].main.size}/${gate[job].pr322.size}`);
  for (const k of gate[job].main.keys()) assert(gate[job].pr322.has(k), `${job}: bench ${k} missing in the PR log`);
}
const prod = {};
for (const job of ['lto', 'nolto']) {
  prod[job] = { main: parseProduction(logs.main, job), pr322: parseProduction(logs.pr322, job) };
  for (const side of ['main', 'pr322']) for (const b of ['sefer_cold_alloc_free_256x16b', 'mimalloc_cold_alloc_free_256x16b']) assert(prod[job][side].has(b), `production ${job}/${side}: ${b} missing`);
}
const counts = {};
const csvRows = ['row,benchmark,main_ir,pr322_ir,delta_ir,delta_pct_denominator_main_ir'];
for (const job of ['lto', 'nolto']) {
  let lower = 0; let equal = 0; let higher = 0; const higherNames = [];
  for (const [bench, base] of [...gate[job].main].sort(([a], [b]) => a.localeCompare(b))) {
    const now = gate[job].pr322.get(bench);
    const d = now - base;
    if (d < 0) lower++; else if (d === 0) equal++; else { higher++; higherNames.push(`${bench} ${signed(d)}`); }
    csvRows.push(`gate-${job},${bench},${base},${now},${d},${base === 0 ? 'n/a' : pct(d, base)}`);
  }
  counts[job] = { lower, equal, higher, higherNames };
}
for (const job of ['lto', 'nolto']) {
  for (const b of ['sefer_cold_alloc_free_256x16b', 'mimalloc_cold_alloc_free_256x16b']) {
    const base = prod[job].main.get(b); const now = prod[job].pr322.get(b);
    csvRows.push(`production-${job},${b},${base},${now},${now - base},${pct(now - base, base)}`);
  }
}
const cg = {}; const cgText = {};
for (const [k, f] of Object.entries(CG)) cg[k] = callgrind(read(f), 'gate::alloc_free');
const allocFree = (k) => sumMatching(cg[k].fnExcl, 'gate::alloc_free');
// every printed headline is asserted against the data, not typed
const H = {
  noltoBefore: prod.nolto.main.get('sefer_cold_alloc_free_256x16b'),
  noltoAfter: prod.nolto.pr322.get('sefer_cold_alloc_free_256x16b'),
  ltoBefore: prod.lto.main.get('sefer_cold_alloc_free_256x16b'),
  ltoAfter: prod.lto.pr322.get('sefer_cold_alloc_free_256x16b'),
  miNolto: prod.nolto.main.get('mimalloc_cold_alloc_free_256x16b'),
  miLto: prod.lto.main.get('mimalloc_cold_alloc_free_256x16b'),
};
assert(H.noltoBefore === 34295 && H.noltoAfter === 30580, 'no-LTO production headline moved');
assert(H.ltoBefore === 29562 && H.ltoAfter === 29562, 'thin-LTO production headline moved');
assert(prod.nolto.pr322.get('mimalloc_cold_alloc_free_256x16b') === H.miNolto && prod.lto.pr322.get('mimalloc_cold_alloc_free_256x16b') === H.miLto, 'mimalloc reference moved between runs');
assert(cg.before_nolto.total === H.noltoBefore && cg.before_lto.total === H.ltoBefore, 'callgrind totals do not match the logged Ir (before)');
assert(cg.after_nolto.total === H.noltoAfter && cg.after_lto.total === H.ltoAfter, 'callgrind totals do not match the logged Ir (after)');
assert(allocFree('before_nolto') - allocFree('before_lto') === H.noltoBefore - H.noltoAfter, 'alloc_free delta must equal the whole row delta');
assert(allocFree('after_nolto') === allocFree('after_lto'), 'after the change alloc_free must be equal in both builds');
assert(counts.lto.lower === 0 && counts.lto.higher === 0, 'thin-LTO gate row changed');

const ratio = (a, b) => (a / b).toFixed(3);
const summary = [
  '| quantity | main | PR #322 |',
  '|---|---:|---:|',
  `| production no-LTO sefer cold_alloc_free_256x16b (Ir) | ${fmt(H.noltoBefore)} | ${fmt(H.noltoAfter)} |`,
  `| production thin-LTO sefer cold_alloc_free_256x16b (Ir) | ${fmt(H.ltoBefore)} | ${fmt(H.ltoAfter)} |`,
  `| mimalloc cold_alloc_free_256x16b, no-LTO / thin-LTO (Ir) | ${fmt(H.miNolto)} / ${fmt(H.miLto)} | ${fmt(prod.nolto.pr322.get('mimalloc_cold_alloc_free_256x16b'))} / ${fmt(prod.lto.pr322.get('mimalloc_cold_alloc_free_256x16b'))} |`,
  `| no-LTO sefer / mimalloc (Ir ratio, numerator ${fmt(H.noltoBefore)} resp. ${fmt(H.noltoAfter)}, denominator ${fmt(H.miNolto)}) | ${ratio(H.noltoBefore, H.miNolto)} | ${ratio(H.noltoAfter, H.miNolto)} |`,
  `| no-LTO change of the production row (Ir, % of ${fmt(H.noltoBefore)}) | | ${signed(H.noltoAfter - H.noltoBefore)} (${pct(H.noltoAfter - H.noltoBefore, H.noltoBefore)}) |`,
  `| no-LTO minus thin-LTO, sefer production row (Ir) | ${fmt(H.noltoBefore - H.ltoBefore)} | ${fmt(H.noltoAfter - H.ltoAfter)} |`,
  `| gate row thin-LTO, ${gate.lto.main.size} benches: lower / equal / higher | | ${counts.lto.lower} / ${counts.lto.equal} / ${counts.lto.higher} |`,
  `| gate row no-LTO, ${gate.nolto.main.size} benches: lower / equal / higher | | ${counts.nolto.lower} / ${counts.nolto.equal} / ${counts.nolto.higher}${counts.nolto.higherNames.length ? ` (${counts.nolto.higherNames.join('; ')})` : ''} |`,
].join('\n');

const keys = new Set([...cg.before_lto.lines.keys(), ...cg.before_nolto.lines.keys(), ...cg.after_nolto.lines.keys()]);
const lineRows = [...keys].map((k) => ({ k, l: cg.before_lto.lines.get(k) ?? 0, b: cg.before_nolto.lines.get(k) ?? 0, a: cg.after_nolto.lines.get(k) ?? 0, al: cg.after_lto.lines.get(k) ?? 0 }))
  .filter((r) => r.b !== r.l || r.a !== r.al).sort((x, y) => (y.b - y.l) - (x.b - x.l));
const lineCsv = ['source_line,thin_lto_ir,no_lto_before_ir,delta_before_ir,no_lto_after_ir,thin_lto_after_ir,delta_after_ir',
  ...lineRows.map((r) => `${r.k},${r.l},${r.b},${r.b - r.l},${r.a},${r.al},${r.a - r.al}`)];
const lineTable = [
  `Exclusive Ir inside the bench function \`gate::alloc_free\` (256 alloc + 256 free), per source line, for the lines whose no-LTO count differs from thin-LTO.`,
  `Totals of that function: thin-LTO ${fmt(allocFree('before_lto'))}, no-LTO before ${fmt(allocFree('before_nolto'))} (${signed(allocFree('before_nolto') - allocFree('before_lto'))}), no-LTO after ${fmt(allocFree('after_nolto'))} (thin-LTO after ${fmt(allocFree('after_lto'))}).`,
  '',
  '| source line | thin-LTO | no-LTO before | delta | no-LTO after |',
  '|---|---:|---:|---:|---:|',
  ...lineRows.map((r) => `| \`${r.k}\` | ${fmt(r.l)} | ${fmt(r.b)} | ${signed(r.b - r.l)} | ${fmt(r.a)} |`),
].join('\n');

const reportPath = new URL('P235_NOLTO_CONST_TABLES.md', perf);
const csvPath = new URL('P235_NOLTO_CONST_TABLES_summary.csv', perf);
const linePath = new URL('P235_NOLTO_LINE_ATTRIBUTION_summary.csv', perf);
const block = (name, body) => `<!-- GENERATED:${name} -->\n${body}\n<!-- /GENERATED:${name} -->`;
function inject(text, name, body) {
  const re = new RegExp(`<!-- GENERATED:${name} -->[\\s\\S]*?<!-- /GENERATED:${name} -->`);
  assert(re.test(text), `report lacks the ${name} block markers`);
  return text.replace(re, () => block(name, body));
}
const wantReport = inject(inject(readFileSync(reportPath, 'utf8'), 'summary', summary), 'lines', lineTable);
const wantCsv = `${csvRows.join('\n')}\n`;
const wantLineCsv = `${lineCsv.join('\n')}\n`;
if (process.argv.includes('--check')) {
  assert(readFileSync(reportPath, 'utf8') === wantReport, 'report generated blocks are stale; run without --check');
  assert(readFileSync(csvPath, 'utf8') === wantCsv, 'summary CSV is stale; run without --check');
  assert(readFileSync(linePath, 'utf8') === wantLineCsv, 'line-attribution CSV is stale; run without --check');
  console.log(`[p235_nolto_report] --check OK (${fileURLToPath(reportPath).split(/[\\/]/).pop()}, 2 CSVs)`);
} else {
  writeFileSync(reportPath, wantReport); writeFileSync(csvPath, wantCsv); writeFileSync(linePath, wantLineCsv);
  console.log(`[p235_nolto_report] wrote report blocks and 2 CSVs; headline ${fmt(H.noltoBefore)} -> ${fmt(H.noltoAfter)} Ir`);
}
