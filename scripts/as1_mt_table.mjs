#!/usr/bin/env node
// AS-1 MT control table from malloc_macro raw output (ABBA runs of base and
// as1 builds, each printing SeferAlloc / mimalloc / System M ops/s per
// workload and T). Cell = median over runs of the SeferAlloc column; the
// mimalloc column of the same runs is the in-process control.
// Usage: node scripts/as1_mt_table.mjs <raw.txt> [summary.csv]

import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { dirname, resolve } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const WORKLOADS = Object.freeze(['larson', 'mstress']);
const THREADS = Object.freeze([1, 2, 4]);
const SERIES_RUNS = Object.freeze({ 'g1-as': 15, 'g1-wild': 6, 'g1-r123': 6, 'g1-c1r': 6 });
const HEADER = /^== (\S+) (\d+)$/;
const VALUE = '[+-]?(?:NaN|Infinity|(?:\\d+(?:\\.\\d*)?|\\.\\d+)(?:[eE][+-]?\\d+)?)';
const MEASUREMENT = new RegExp(`^\\s*(\\d+)\\s+(${VALUE})\\s+M\\s+(${VALUE})\\s+M\\s+(${VALUE})\\s+M\\s*$`);

export function parseInput(text) {
  const blocks = [];
  const runCounts = new Map([['g1-base', new Map()]]);
  let block = null;
  for (const [i, line] of text.replace(/\r\n/g, '\n').split('\n').entries()) {
    const header = HEADER.exec(line);
    if (line.startsWith('== ') && line !== '== sefer-alloc MT macro-benchmark ==') {
      assert.ok(header, `line ${i + 1}: malformed or unknown series header: ${line}`);
    }
    if (header) {
      const [, series, rawRun] = header;
      assert.ok(series === 'g1-base' || Object.hasOwn(SERIES_RUNS, series), `line ${i + 1}: unknown series ${series}`);
      if (!runCounts.has(series)) runCounts.set(series, new Map());
      block = { arm: series === 'g1-base' ? 'base' : 'as1', series, run: Number(rawRun), workload: null, rows: [], seen: new Set() };
      assert.ok(Number.isSafeInteger(block.run) && block.run > 0, `line ${i + 1}: invalid run number`);
      // Each numbered run is an ABBA pair: two blocks from each arm.
      const armRuns = runCounts.get(series);
      const runCount = (armRuns.get(block.run) ?? 0) + 1;
      assert.ok(runCount <= 2, `line ${i + 1}: duplicate ${series} run block ${block.run}`);
      armRuns.set(block.run, runCount);
      blocks.push(block);
      continue;
    }
    const workload = /^--- workload: (\S+)/.exec(line);
    if (workload) {
      assert.ok(block, `line ${i + 1}: workload outside a series`);
      assert.ok(WORKLOADS.includes(workload[1]), `line ${i + 1}: unknown workload ${workload[1]}`);
      assert.notEqual(block.workload, workload[1], `line ${i + 1}: duplicate workload ${workload[1]} in one series block`);
      block.workload = workload[1];
      continue;
    }
    if (/^\s*\d+\s/.test(line)) {
      assert.ok(block && block.workload, `line ${i + 1}: measurement outside a series/workload`);
      const match = MEASUREMENT.exec(line);
      assert.ok(match, `line ${i + 1}: malformed measurement row`);
      const [, rawThreads, seferText, miText, systemText] = match;
      const t = Number(rawThreads);
      assert.ok(THREADS.includes(t), `line ${i + 1}: unexpected thread count ${rawThreads}`);
      const values = [seferText, miText, systemText].map(Number);
      assert.ok(values.every(Number.isFinite), `line ${i + 1}: non-finite measurement`);
      assert.ok(values.every((n) => n > 0), `line ${i + 1}: throughput values must be positive`);
      const key = `${block.workload}/${t}`;
      assert.ok(!block.seen.has(key), `line ${i + 1}: duplicate row ${key} in series ${block.arm} run ${block.run}`);
      block.seen.add(key);
      block.rows.push({ arm: block.arm, series: block.series, run: block.run, workload: block.workload, t, sefer: values[0], mi: values[1], system: values[2] });
    }
  }
  assert.ok(blocks.length > 0, 'no series blocks found');
  const variants = [...runCounts.keys()].filter((series) => series !== 'g1-base');
  assert.equal(variants.length, 1, 'exactly one known comparison series is required');
  const variant = variants[0];
  for (const row of blocks) {
    const expected = WORKLOADS.flatMap((workload) => THREADS.map((t) => `${workload}/${t}`)).sort();
    assert.deepEqual([...row.seen].sort(), expected, `${row.arm} run ${row.run}: incomplete workload/thread matrix`);
  }
  const expectedRuns = SERIES_RUNS[variant];
  const runIds = Array.from({ length: expectedRuns }, (_, index) => index + 1);
  for (const series of ['g1-base', variant]) {
    const counts = runCounts.get(series);
    assert.deepEqual([...counts.keys()].sort((a, b) => a - b), runIds,
      `${series}: run IDs must be the complete 1..${expectedRuns} series`);
    assert.ok([...counts.values()].every((count) => count === 2), `${series}: each run ID must have exactly two blocks`);
  }
  assert.deepEqual([...runCounts.get('g1-base')].sort((a, b) => a[0] - b[0]), [...runCounts.get(variant)].sort((a, b) => a[0] - b[0]), 'base/comparison run matrices do not match');
  return blocks.flatMap((entry) => entry.rows);
}

export function render(rows) {
  const median = (values) => {
    const sorted = [...values].sort((a, b) => a - b);
    const k = sorted.length >> 1;
    return sorted.length % 2 ? sorted[k] : (sorted[k - 1] + sorted[k]) / 2;
  };
  const out = [
    '| Workload | T | runs | sefer before (M ops/s) | sefer after | Δ | sefer/mi before | sefer/mi after |',
    '|---|---:|---:|---:|---:|---:|---:|---:|',
  ];
  const csv = ['workload,threads,runs,sefer_base,sefer_as1,delta,ratio_base,ratio_as1'];
  for (const workload of WORKLOADS) {
    for (const t of THREADS) {
      const base = rows.filter((r) => r.workload === workload && r.t === t && r.arm === 'base');
      const as1 = rows.filter((r) => r.workload === workload && r.t === t && r.arm === 'as1');
      assert.ok(base.length > 0 && as1.length > 0, `missing ${workload}/${t} observations`);
      const sb = median(base.map((r) => r.sefer));
      const sx = median(as1.map((r) => r.sefer));
      const rb = median(base.map((r) => r.sefer / r.mi));
      const rx = median(as1.map((r) => r.sefer / r.mi));
      const delta = sx / sb - 1;
      out.push(`| ${workload} | ${t} | ${base.length}/${as1.length} | ${sb.toFixed(2)} | ${sx.toFixed(2)} | ${delta >= 0 ? '+' : ''}${(delta * 100).toFixed(1)} % | ${rb.toFixed(3)} | ${rx.toFixed(3)} |`);
      csv.push([workload, t, `${base.length}/${as1.length}`, sb, sx, delta.toFixed(4), rb.toFixed(4), rx.toFixed(4)].join(','));
    }
  }
  out.push('', 'Throughput: higher is better; Δ = after/before − 1 of the run medians; sefer/mi > 1 means faster than mimalloc in the same run.');
  return { markdown: out.join('\n'), csv: `${csv.join('\n')}\n` };
}

function selftest() {
  const root = resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const campaigns = [
    ['docs/perf/as1/mt_malloc_macro_raw.txt', 'g1-as', 15],
    ['docs/perf/wj1/mt_malloc_macro_raw.txt', 'g1-wild', 6],
    ['docs/perf/r123/mt_malloc_macro_raw.txt', 'g1-r123', 6],
    ['docs/perf/c1r/mt_malloc_macro_raw.txt', 'g1-c1r', 6],
  ];
  for (const [file, series, runs] of campaigns) {
    const rows = parseInput(fs.readFileSync(resolve(root, file), 'utf8'));
    assert.equal(rows.length, runs * 24, `${file}: rows`);
    assert.equal(render(rows).csv.split('\n').length, 8, `${file}: rendered matrix`);
    assert.ok(rows.some((row) => row.arm === 'as1' && row.series === series), `${file}: comparison label`);
  }
  const block = (arm, run = 1, workloadNames = WORKLOADS) => [`== ${arm} ${run}`, ...workloadNames.flatMap((workload) => [`--- workload: ${workload}  (mode: unpinned) ---`, ...THREADS.map((t) => `  ${t}  10.00 M  8.00 M  4.00 M`)])].join('\n');
  const fixture = Array.from({ length: 15 }, (_, index) => index + 1).flatMap((run) => [block('g1-base', run), block('g1-base', run), block('g1-as', run), block('g1-as', run)]).join('\n');
  assert.equal(parseInput(fixture).length, 15 * 24);
  assert.equal(render(parseInput(fixture)).csv.split('\n').length, 8);
  assert.throws(() => parseInput(fixture.replace('== g1-as 1', '== unknown 1')), /unknown series/);
  const mismatchedRuns = Array.from({ length: 15 }, (_, index) => index + 1).flatMap((run) => [
    block('g1-base', run), block('g1-base', run),
    ...(run === 1 ? [] : [block('g1-as', run), block('g1-as', run)]),
  ]).join('\n');
  assert.throws(() => parseInput(mismatchedRuns), /run IDs must be the complete/);
  assert.throws(() => parseInput([
    block('g1-base'), block('g1-base'), block('g1-base'),
    block('g1-as'), block('g1-as'), block('g1-as'),
  ].join('\n')), /duplicate g1-base run block/);
  assert.throws(() => parseInput(`${fixture}\n== g1-as 16`), /incomplete workload\/thread matrix|run IDs must be the complete/);
  assert.throws(() => parseInput(fixture.replace('  2  10.00 M  8.00 M  4.00 M', '  1  10.00 M  8.00 M  4.00 M')), /duplicate row/);
  assert.throws(() => parseInput(fixture.replace('  1  10.00 M  8.00 M  4.00 M', '  1  NaN M  8.00 M  4.00 M')), /non-finite measurement/);
  assert.throws(() => parseInput(fixture.replace('workload: mstress', 'workload: strange')), /unknown workload/);
  assert.throws(() => parseInput(fixture.replaceAll('== g1-as 1', '== g1-as 2')), /duplicate g1-as run block/);
  assert.throws(() => parseInput(`${fixture}\n== g1-wild 1`), /exactly one known comparison series/);
  console.log('as1_mt_table selftest: 16 checks passed, including all four committed raw inputs');
}

function main(args) {
  if (args.length === 1 && args[0] === '--selftest') return selftest();
  assert.ok(args.length >= 1 && args.length <= 2, 'usage: node scripts/as1_mt_table.mjs <raw.txt> [summary.csv] | --selftest');
  const rows = parseInput(fs.readFileSync(args[0], 'utf8'));
  const result = render(rows);
  console.log(result.markdown);
  if (args[1]) fs.writeFileSync(args[1], result.csv);
}

if (process.argv[1] && fileURLToPath(import.meta.url) === path.resolve(process.argv[1])) main(process.argv.slice(2));
