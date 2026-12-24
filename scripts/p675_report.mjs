// P675: the table of docs/perf/P675_THREADS.md and its CSV from docs/perf/_raw_p675_threads.log.
import { readFileSync, writeFileSync } from 'node:fs';
import { strict as assert } from 'node:assert';

const DOC = 'docs/perf/P675_THREADS.md';
const CSV = 'docs/perf/P675_THREADS_summary.csv';
const cells = new Map();
for (const line of readFileSync('docs/perf/_raw_p675_threads.log', 'utf8').split('\n')) {
  const m = /^P675 (\w+) (\d) \d (\S+) (\{.*\})$/.exec(line);
  if (!m) continue;
  const r = JSON.parse(m[4]);
  const key = [m[1], r.mode, r.threads, m[3], m[2]].join();
  (cells.get(key) ?? cells.set(key, []).get(key)).push(r);
}
const median = (v) => [...v].sort((a, b) => a - b)[Math.floor(v.length / 2)];
const gmean = (v) => Math.exp(v.reduce((s, x) => s + Math.log(x), 0) / v.length);
const HOSTS = [1, 2, 3];
const get = (os, mode, threads, arm, field) => HOSTS.map((h) => {
  const v = cells.get([os, mode, threads, arm, h].join());
  assert.equal(v?.length, 5, `${os} ${mode} ${threads} ${arm} host ${h}`);
  return median(v.map((r) => r[field]));
});
const csv = ['os,mode,threads,build,metric,host1,host2,host3'];
const save = (os, mode, t, arm, field) => {
  const v = get(os, mode, t, arm, field);
  csv.push([os, mode, t, arm, field, ...v].join(','));
  return v;
};
const f = (v) => `${gmean(v).toFixed(3)} (${v.map((x) => x.toFixed(2)).join(' ')})`;
const time = ['| system | workload | threads | `production` / mimalloc, time | `production-fast` / mimalloc, time | peak MiB: `production`, `production-fast`, mimalloc |', '|---|---|--:|--:|--:|--:|'];
const idle = ['| system | threads | build | after the frees, MiB | 5 s later, MiB |', '|---|--:|---|--:|--:|'];
for (const os of ['Linux', 'Windows']) {
  for (const mode of ['wild', 'phase', 'large_dense']) for (const t of [1, 4]) {
    const [p, q, m] = ['production', 'production-fast', 'mi'].map((a) => save(os, mode, t, a, 'wall_us'));
    const peaks = ['production', 'production-fast', 'mi'].map((a) => Math.round(gmean(save(os, mode, t, a, 'peak_mib'))));
    time.push(`| ${os} | ${mode} | ${t} | ${f(p.map((x, i) => x / m[i]))} | ${f(q.map((x, i) => x / m[i]))} | ${peaks.join(', ')} |`);
  }
  for (const t of [1, 4, 16]) for (const arm of ['production', 'production-fast', 'mi']) {
    const [a, b] = ['idle_start_mib', 'idle_end_mib'].map((x) => save(os, 'idle', t, arm, x).join(' '));
    idle.push(`| ${os} | ${t} | ${arm === 'mi' ? 'mimalloc' : `\`${arm}\``} | ${a} | ${b} |`);
  }
}
const block = `${time.join('\n')}\n\n${idle.join('\n')}`;
const text = readFileSync(DOC, 'utf8');
const next = text.replace(/(<!-- table -->\n)[\s\S]*?(<!-- \/table -->)/, `$1${block}\n$2`);
const table = `${csv.join('\n')}\n`;
if (process.argv[2] === '--check') {
  assert.equal(next, text, 'the report is stale');
  assert.equal(readFileSync(CSV, 'utf8'), table, 'the CSV is stale');
  console.log('p675: up to date');
} else {
  writeFileSync(DOC, next);
  writeFileSync(CSV, table);
}
