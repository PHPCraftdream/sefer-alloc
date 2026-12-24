// P680: the table of docs/perf/P680_RETENTION_BUDGET.md and its CSV from
// docs/perf/_raw_p680_retention_budget.log.
import { readFileSync, writeFileSync } from 'node:fs';
import { strict as assert } from 'node:assert';

const DOC = 'docs/perf/P680_RETENTION_BUDGET.md';
const CSV = 'docs/perf/P680_RETENTION_BUDGET_summary.csv';
const HOSTS = { Windows: ['1', '2', '3', '4'], Linux: ['1', '2'] };
const BUDGETS = ['768', '1152', '1536', '3072'];
const cells = new Map();
for (const line of readFileSync('docs/perf/_raw_p680_retention_budget.log', 'utf8').split('\n')) {
  const m = /^P680 (\w+) (\d) \d (\S+) (\{.*\})$/.exec(line);
  if (!m) continue;
  const r = JSON.parse(m[4]);
  const key = [m[1], m[2], m[3], r.mode, r.threads].join();
  (cells.get(key) ?? cells.set(key, []).get(key)).push(r);
}
const gmean = (v) => Math.exp(v.reduce((s, x) => s + Math.log(x), 0) / v.length);
const get = (os, h, b, mode, t, f) => {
  const v = cells.get([os, h, b, mode, t].join());
  assert.equal(v?.length, 5, `${os} ${h} ${b} ${mode} ${t}`);
  return v.map((r) => r[f]).sort((a, b2) => a - b2)[2];
};
const csv = ['os,host,build,workload,threads,median_wall_us,median_peak_mib'];
const out = ['| system | cell | build | time / budget 3072 | time / mimalloc (each machine) | peak, MiB |', '|---|---|---|--:|--:|--:|'];
const against = {};
for (const os of ['Windows', 'Linux']) for (const [mode, t] of [['large_dense', 4], ['large_dense', 1], ['phase', 4]]) for (const b of [...BUDGETS, 'mi']) {
  const w = HOSTS[os].map((h) => get(os, h, b, mode, t, 'wall_us'));
  const peak = HOSTS[os].map((h) => get(os, h, b, mode, t, 'peak_mib'));
  HOSTS[os].forEach((h, i) => csv.push([os, h, b, mode, t, w[i], peak[i]].join()));
  const ratio = (o) => w.map((x, i) => x / get(os, HOSTS[os][i], o, mode, t, 'wall_us'));
  const top = gmean(ratio('3072'));
  against[[os, mode, t, b]] = top;
  const mi = ratio('mi');
  out.push(`| ${os} | \`${mode}\` ${t} | ${b === 'mi' ? 'mimalloc' : `${b} MiB`} | ${top.toFixed(3)} | ${b === 'mi' ? '1' : `${gmean(mi).toFixed(3)} (${mi.map((x) => x.toFixed(2)).join(' ')})`} | ${Math.round(gmean(peak))} |`);
}
const pick = BUDGETS.find((b) => against[['Windows', 'large_dense', 4, b]] <= 1.02);
out.push('', `Smallest budget within 1.02 of 3072 MiB on Windows, \`large_dense\` 4: **${pick} MiB**.`);
const text = readFileSync(DOC, 'utf8');
const next = text.replace(/(<!-- table -->\n)[\s\S]*?(<!-- \/table -->)/, `$1${out.join('\n')}\n$2`);
const table = `${csv.join('\n')}\n`;
if (process.argv[2] === '--check') {
  assert.equal(next, text, 'the report is stale');
  assert.equal(readFileSync(CSV, 'utf8'), table, 'the CSV is stale');
  console.log('p680: up to date');
} else {
  writeFileSync(DOC, next);
  writeFileSync(CSV, table);
}
