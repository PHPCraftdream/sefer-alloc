// P673: tables and docs/perf/P673_LARGE_HANDOFF_summary.csv from docs/perf/_raw_p673_large_handoff.log.
import { readFileSync, writeFileSync } from 'node:fs';
import { strict as assert } from 'node:assert';

const DOC = 'docs/perf/P673_LARGE_HANDOFF.md';
const cells = new Map();
for (const line of readFileSync('docs/perf/_raw_p673_large_handoff.log', 'utf8').split('\n')) {
  const m = /^P673 (\w+) \d (\S+) (\{.*\})$/.exec(line);
  if (!m) continue;
  const r = JSON.parse(m[3]);
  const key = `${m[1]},${m[2]}`;
  (cells.get(key) ?? cells.set(key, []).get(key)).push(r);
}
const median = (v) => [...v].sort((a, b) => a - b)[Math.floor(v.length / 2)];
const NAMES = { 'old-production': '`production`, before', 'new-production': '`production`, after', 'old-fast': '`production-fast`, before', 'new-fast': '`production-fast`, after', mi: 'mimalloc' };
const csv = ['os,arm,runs,median_ns_per_step,median_peak_mib,live_mib'];
const out = ['| system | build | time per step, ns | peak, MiB (1000 live) |', '|---|---|--:|--:|'];
for (const os of ['Linux', 'Windows']) for (const [arm, name] of Object.entries(NAMES)) {
  const v = cells.get(`${os},${arm}`);
  assert.equal(v?.length, 5, `${os} ${arm}`);
  const [ns, peak] = [median(v.map((r) => r.ns_per_step)), median(v.map((r) => r.peak_mib))];
  csv.push([os, arm, v.length, ns, peak, v[0].live_mib].join(','));
  out.push(`| ${os} | ${name} | ${ns} | ${peak} |`);
}
const text = readFileSync(DOC, 'utf8');
const next = text.replace(/(<!-- table -->\n)[\s\S]*?(<!-- \/table -->)/, `$1${out.join('\n')}\n$2`);
if (process.argv[2] === '--check') { assert.equal(next, text, 'the report is stale'); console.log('p673: up to date'); } else {
  writeFileSync(DOC, next);
  writeFileSync('docs/perf/P673_LARGE_HANDOFF_summary.csv', `${csv.join('\n')}\n`);
}
