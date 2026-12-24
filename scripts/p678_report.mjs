// P678: tables of docs/perf/P678_LARGE_DENSE_THREADS.md and its CSV from
// docs/perf/_raw_p678_large_dense_threads.log.gz.
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { strict as assert } from 'node:assert';

const DOC = 'docs/perf/P678_LARGE_DENSE_THREADS.md';
const CSV = 'docs/perf/P678_LARGE_DENSE_THREADS_summary.csv';
const HOSTS = ['1', '2', '3'];
const CELLS = { one1024: [1, 5000], four256: [4, 1250], one256: [1, 1250], one256warm: [1, 5000], four256warm: [4, 5000], proc4: [4, 1250], proc4warm: [4, 5000] };
const BUILDS = ['production', 'production-fast', 'budget', 'mi'];
const rows = new Map();
const diag = [];
let host;
for (const line of gunzipSync(readFileSync('docs/perf/_raw_p678_large_dense_threads.log.gz')).toString().split('\n')) {
  const h = /^# job threads_\(\w+-latest,_(\d)\)/.exec(line);
  if (h) { host = h[1]; continue; }
  const m = /^P678 (\w+) (\d) (\S+) (\S+) \d (\{.*\})$/.exec(line);
  if (!m) continue;
  const r = JSON.parse(m[5]);
  if (m[3] === 'diag') { diag.push({ os: m[1], host, cell: m[4], ...r }); continue; }
  const key = [m[1], host, m[3], m[4], m[2]].join();
  (rows.get(key) ?? rows.set(key, []).get(key)).push(r);
}
const mean = (v) => v.reduce((a, b) => a + b, 0) / v.length;
const median = (v) => [...v].sort((a, b) => a - b)[2];
const gmean = (v) => Math.exp(mean(v.map(Math.log)));
// Median of the five rounds; a round of proc4* is the mean of its processes.
const value = (os, h, b, cell, f) => median([1, 2, 3, 4, 5].map((rep) => {
  const v = rows.get([os, h, b, cell, rep].join());
  assert.equal(v?.length, cell.startsWith('proc') ? 4 : 1, `${os} ${h} ${b} ${cell} ${rep}`);
  return mean(v.map(f));
}));
const time = (cell) => (cell.endsWith('warm') ? (r) => r.churn[0] : (r) => r.wall_us);
const csv = ['os,cell,build,host,time_us,peak_mib,churn_us,churn_user_ms,churn_kernel_ms,churn_faults,fill_faults'];
const tables = [];
const X = {};
for (const os of ['Linux', 'Windows']) {
  tables.push('', `**${os}**, time against mimalloc (mean over the machines, then each machine)`, '',
    '| cell | `production` | `production-fast` | the same, budget 3 GiB | peak MiB: fast, 3 GiB, mimalloc | churn faults per replacement: the same |', '|---|--:|--:|--:|--:|--:|');
  for (const [cell, [threads, ops]] of Object.entries(CELLS)) {
    for (const b of BUILDS) for (const h of HOSTS) {
      csv.push([os, cell, b, h, ...[time(cell), (r) => r.peak_mib, ...[0, 1, 2, 3].map((i) => (r) => r.churn[i]), (r) => r.fill[3]].map((f) => Math.round(value(os, h, b, cell, f)))].join());
    }
    const ratio = BUILDS.slice(0, 3).map((b) => {
      const v = HOSTS.map((h) => value(os, h, b, cell, time(cell)) / value(os, h, 'mi', cell, time(cell)));
      X[[os, b, cell]] = gmean(v);
      return `${gmean(v).toFixed(3)} (${v.map((x) => x.toFixed(2)).join(' ')})`;
    });
    const per = (f, d) => BUILDS.slice(1).map((b) => (gmean(HOSTS.map((h) => Math.max(value(os, h, b, cell, f), 0.5))) / d));
    const total = cell.startsWith('proc') ? ops : threads * ops;
    tables.push(`| \`${cell}\` | ${ratio.join(' | ')} | ${per((r) => r.peak_mib, 1).map(Math.round).join(', ')} | ${per((r) => r.churn[3], total).map((x) => x.toFixed(1)).join(', ')} |`);
  }
}
const rules = ['', '| quantity | Linux | Windows |', '|---|--:|--:|'];
const x = (os, cell, b = 'production-fast') => X[[os, b, cell]];
for (const [name, f] of [
  ['`X(four256) - X(one1024)`', (o) => x(o, 'four256') - x(o, 'one1024')],
  ['`S`', (o) => x(o, 'one256') / x(o, 'one1024')],
  ['`L`', (o) => x(o, 'four256') / x(o, 'one256')],
  ['`Lw`', (o) => x(o, 'four256warm') / x(o, 'one256warm')],
  ['`Lp`', (o) => x(o, 'proc4') / x(o, 'one256')],
  ['`Lpw`', (o) => x(o, 'proc4warm') / x(o, 'one256warm')],
  ['budget / fast, `four256`', (o) => x(o, 'four256', 'budget') / x(o, 'four256')],
  ['budget / fast, `one256`', (o) => x(o, 'one256', 'budget') / x(o, 'one256')],
  ['budget / fast, `four256warm`', (o) => x(o, 'four256warm', 'budget') / x(o, 'four256warm')],
]) rules.push(`| ${name} | ${f('Linux').toFixed(3)} | ${f('Windows').toFixed(3)} |`);
const gates = diag.filter((r) => 'gate_open' in r);
assert.ok(gates.length && gates.every((r) => r.gate_opened === 1 && r.gate_closed === 0));
const shares = HOSTS.map((h) => gates.filter((r) => r.os === 'Windows' && r.host === h && r.cell === 'four256').reduce((s, r) => s + r.cache_share_mib, 0));
rules.push('', `Diagnostic build: the gate opened once and stayed open in all ${gates.length} heaps. Windows, \`four256\`: the four heaps together held ${shares.join(', ')} MiB of the 768 MiB budget (machines 1 to 3).`);
const block = [...tables, ...rules].join('\n').trim();
const text = readFileSync(DOC, 'utf8');
const next = text.replace(/(<!-- table -->\n)[\s\S]*?(<!-- \/table -->)/, `$1${block}\n$2`);
if (process.argv[2] === '--check') {
  assert.equal(next, text, 'the report is stale');
  assert.equal(readFileSync(CSV, 'utf8'), `${csv.join('\n')}\n`, 'the CSV is stale');
  console.log('p678: up to date');
} else {
  writeFileSync(DOC, next);
  writeFileSync(CSV, `${csv.join('\n')}\n`);
}
