import assert from 'node:assert/strict';
import { test } from 'node:test';
// Synthetic selftest for scripts/p664_report.mjs (task #664). ns values are
// deterministic arithmetic, NOT measurements. Also checks the docs contract
// (prereg + report name the judge, threshold and all five cases).
import { readFileSync } from 'node:fs';
import { parseLine, report, CASES, SLOW_FACTOR, REPS } from '../scripts/p664_report.mjs';

const CASES_OS = (os) => os === 'Windows'
  ? ['exit_trim', 'reuse_trim', 'adaptive_scan']
  : ['leaf_reserve', 'sidecar_reserve', 'reuse_trim', 'adaptive_scan'];
// 5 reps, both arms; hit arm ns = base + rep, control arm ns = base/10 + rep.
const line = (os, c, rep, arm, base) =>
  JSON.stringify({ v: 1, os, case: c, rep, seq: arm === 'h' ? rep : 100 + rep,
    hits: arm === 'h' ? 1 : 0, ns: base + rep, window_ns: 1_000_000 + rep });
const full = () => {
  const out = [];
  for (const os of ['Windows', 'Linux']) for (const c of CASES_OS(os)) for (let rep = 1; rep <= REPS; rep++) {
    out.push(line(os, c, rep, 'h', 600_000));
    out.push(line(os, c, rep, 'c', 100_000));
  }
  return `${out.join('\n')}\n`;
};
const rows = (csv) => csv.trim().split('\n').slice(1).map((l) => l.split(','));
const throws = (fn, re) => assert.throws(fn, (e) => re.test(String(e.message)));
const parseOk = (s) => parseLine(s);
const parseBad = (s, re) => throws(() => parseLine(s), re);

test('report: full synthetic dataset -> 7 cells (3 Windows + 4 Linux), SLOW verdict, exact stats', () => {
  const r = rows(report(full()));
  assert.equal(r.length, 3 + 4);
  assert.deepEqual(r.map((x) => `${x[0]}|${x[1]}`), [
    'Linux|adaptive_scan', 'Linux|leaf_reserve', 'Linux|reuse_trim', 'Linux|sidecar_reserve',
    'Windows|adaptive_scan', 'Windows|exit_trim', 'Windows|reuse_trim',
  ]);
  const leaf = r.find((x) => x[0] === 'Linux' && x[1] === 'leaf_reserve');
  assert.deepEqual(leaf, ['Linux', 'leaf_reserve', '5', 'SLOW', '600003', '600005', '1000003', '6.00']);
});

test(`report: exactly ${SLOW_FACTOR}x per rep is OK, not SLOW`, () => {
  const csv = report(full().trim().split('\n').map((s) => {
    const o = JSON.parse(s);
    if (o.hits > 0) o.ns = SLOW_FACTOR * (100_000 + o.rep);
    return JSON.stringify(o);
  }).join('\n'));
  assert.ok(rows(csv).every((x) => x[3] === 'OK'));
});

test('report: per-rep MAX over several hits — extra smaller hits do not move the median', () => {
  const extra = [2, 3, 4].map((rep) =>
    JSON.stringify({ v: 1, os: 'Linux', case: 'leaf_reserve', rep, seq: 50 + rep,
      hits: 7, ns: 100_000 + rep, window_ns: 1_000_000 + rep })).join('\n');
  const withExtra = `${full().trim()}\n${extra}\n`;
  assert.deepEqual(
    rows(report(withExtra)).find((x) => x[0] === 'Linux' && x[1] === 'leaf_reserve'),
    rows(report(full())).find((x) => x[0] === 'Linux' && x[1] === 'leaf_reserve'));
});

test('parseLine: exact fields; rejects cross-OS cases, unsafe/zero ints, bad hits', () => {
  parseOk(line('Windows', 'exit_trim', 1, 'h', 1));
  parseOk(line('Windows', 'exit_trim', 1, 'h', 1));
  parseOk(line('Linux', 'leaf_reserve', 1, 'h', 1));
  parseBad(`{${line('Linux', 'leaf_reserve', 1, 'h', 1).slice(1, -1)},"x":1}`, /fields/);
  parseBad(line('Linux', 'exit_trim', 1, 'h', 1), /not a Linux case/);
  parseBad(line('Windows', 'leaf_reserve', 1, 'h', 1), /not a Windows case/);
  parseBad(line('Windows', 'sidecar_reserve', 1, 'h', 1), /not a Windows case/);
  parseBad(line('Linux', 'leaf_reserve', 6, 'h', 1), /rep/);
  parseBad(line('Linux', 'leaf_reserve', 1, 'h', 1).replace('"seq":1', '"seq":0'), /seq/);
  parseBad(line('Linux', 'leaf_reserve', 1, 'h', 1).replace('"ns":2', '"ns":0'), /ns/);
  parseBad(line('Linux', 'leaf_reserve', 1, 'h', 1).replace('"hits":1', '"hits":-1'), /hits/);
  parseBad(line('Linux', 'leaf_reserve', 1, 'h', 1).replace('"window_ns":1000001', '"window_ns":1'), /window_ns/);
  parseBad(line('Linux', 'leaf_reserve', 1, 'h', 1_900_000), /window_ns/);
});

test('fail closed: missing rep, missing arm, incomplete cell, duplicate seq', () => {
  throws(() => report(full().split('\n').filter((l) => !l.includes('"os":"Linux","case":"adaptive_scan","rep":3')).join('\n')),
    /missing\/incomplete cell Linux\|adaptive_scan/);
  throws(() => report(full().split('\n').filter((l) => !(/"rep":2,.*"hits":0/).test(l)).join('\n')),
    /no control arm/);
  throws(() => report(full().split('\n').filter((l) => !(/"rep":4,.*"hits":1/).test(l)).join('\n')),
    /no hit arm/);
  throws(() => report(`${full()}${line('Linux', 'leaf_reserve', 1, 'h', 600_000)}\n`), /duplicate seq/);
});

test('docs contract: prereg and report name the judge, the 5x rule and all five cases', () => {
  const prereg = readFileSync(new URL('../docs/perf/p664_prereg.md', import.meta.url), 'utf8');
  const reportMd = readFileSync(new URL('../docs/perf/P664_ACTIVATION_LATENCY.md', import.meta.url), 'utf8');
  for (const doc of [prereg, reportMd]) {
    for (const c of CASES) assert.ok(doc.includes(c), `${doc} lacks ${c}`);
    assert.ok(doc.includes('p664_report.mjs'), `${doc} lacks the judge name`);
  }
  assert.ok(prereg.includes('tls_heap.rs:297'), 'prereg lacks the exit site');
  assert.ok(prereg.includes('> 5 ×') && reportMd.includes('5×'), 'docs lack the SLOW rule');
  assert.ok(prereg.includes('"hits":N'), 'prereg lacks the hits schema field');
});
