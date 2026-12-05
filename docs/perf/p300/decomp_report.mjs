#!/usr/bin/env node
// P300 native/Callgrind reducer. Cargo-free: reads only supplied raw JSONL,
// Callgrind raw files/listings and writes the requested CSV; --selftest uses
// synthetic temporary inputs, never invokes cargo/product code/git, then removes them.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import url from 'node:url';
import zlib from 'node:zlib';

const SCENARIOS = ['grow64', 'grow1k', 'growmix', 'regrow', 'wild', 'phase', 'large'];
const THP_MODES = ['always', 'madvise'];
const NATIVE_ARMS = ['base', 'color', 'ctl', 'mi'];
const CG_SCENARIOS = ['growmix', 'grow64', 'wild', 'phase'];
const CG_ARMS = ['base', 'color'];
const MISS_FUNCTIONS = [
  'find_segment_with_free_impl',
  'flush_class_internal',
  'lane_second_chance',
  'lane_bank_chance',
];
const REPS = 9;
const LL_BYTES = 33554432;
const LL_WAYS = 16;
const LINE_BYTES = 64;
const T95_DF8 = 2.306;
const argv = process.argv.slice(2);
const arg = (name) => {
  const at = argv.indexOf(name);
  return at < 0 ? null : argv[at + 1];
};

function parseNative(text) {
  const records = text.split(/\r?\n/).filter(Boolean).map((line, i) => {
    try { return JSON.parse(line); } catch (error) { throw new Error(`native JSONL line ${i + 1}: ${error.message}`); }
  });
  const expected = THP_MODES.length * REPS * SCENARIOS.length * NATIVE_ARMS.length;
  assert.equal(records.length, expected, `native row count (expected ${expected})`);
  const byKey = new Map();
  const keys = new Set();
  for (const r of records) {
    assert(THP_MODES.includes(r.thp_mode), `unexpected THP mode ${r.thp_mode}`);
    assert(SCENARIOS.includes(r.scenario), `unexpected native scenario ${r.scenario}`);
    assert(NATIVE_ARMS.includes(r.arm), `unexpected native arm ${r.arm}`);
    assert.equal(r.label, r.arm, 'logical label/arm');
    assert.equal(r.scale, 1, 'native scale');
    assert(Number.isInteger(r.rep) && r.rep >= 1 && r.rep <= REPS, 'native repetition');
    assert(Number.isInteger(r.position) && r.position >= 0 && r.position < 4, 'native arm position');
    assert.equal(r.seed, 1, 'native seed');
    assert.equal(r.judge_arm, r.arm === 'mi' ? 'mi' : 'sefer', 'judge arm for logical arm');
    assert.equal(r.rec?.scenario, r.scenario, 'judge scenario');
    assert.equal(r.rec?.arm, r.judge_arm, 'judge arm');
    assert.equal(r.rec?.scale, 1, 'judge scale');
    assert.equal(r.rec?.seed, 1, 'judge seed');
    assert(Number.isFinite(r.rec?.ns_per_op) && r.rec.ns_per_op > 0, 'positive judge ns_per_op');
    assert(Number.isFinite(r.rec?.ops) && r.rec.ops > 0, 'positive judge ops');
    assert(r.rec.checksum !== undefined && r.rec.checksum !== null, 'judge checksum present');
    assert(Number.isFinite(r.rusage?.utime_s) && r.rusage.utime_s >= 0, 'wait4 user CPU');
    assert(Number.isFinite(r.rusage?.stime_s) && r.rusage.stime_s >= 0, 'wait4 kernel CPU');
    assert(Number.isFinite(r.rusage?.maxrss_kib) && r.rusage.maxrss_kib > 0, 'wait4 peak RSS');
    const key = `${r.thp_mode}|${r.scenario}|${r.rep}|${r.arm}`;
    assert(!keys.has(key), `duplicate native entry ${key}`);
    keys.add(key);
    byKey.set(key, r);
  }
  for (const mode of THP_MODES) for (const scenario of SCENARIOS) {
    const sums = new Set();
    const ops = new Set();
    for (let rep = 1; rep <= REPS; rep++) for (const arm of NATIVE_ARMS) {
      const r = byKey.get(`${mode}|${scenario}|${rep}|${arm}`);
      assert(r, `missing native entry ${mode}/${scenario}/rep${rep}/${arm}`);
      sums.add(String(r.rec.checksum));
      ops.add(String(r.rec.ops));
    }
    assert.equal(sums.size, 1, `${mode}/${scenario}: checksums differ across arms/repetitions`);
    assert.equal(ops.size, 1, `${mode}/${scenario}: operation counts differ across arms/repetitions`);
  }
  return byKey;
}

const mean = (xs) => xs.reduce((sum, x) => sum + x, 0) / xs.length;
function logRatioInterval(ratios) {
  assert.equal(ratios.length, REPS);
  assert(ratios.every((x) => Number.isFinite(x) && x > 0), 'positive finite paired ratios');
  const logs = ratios.map(Math.log);
  const avg = mean(logs);
  const variance = logs.reduce((s, x) => s + (x - avg) ** 2, 0) / (logs.length - 1);
  const half = T95_DF8 * Math.sqrt(variance) / Math.sqrt(logs.length);
  return { estimate: Math.exp(avg), low: Math.exp(avg - half), high: Math.exp(avg + half) };
}
function nativeRatios(byKey) {
  const rows = [];
  let total = null;
  for (const mode of THP_MODES) for (const scenario of SCENARIOS) {
    for (const comparator of ['color', 'ctl', 'mi']) {
      for (const metric of ['process_cpu_s', 'judge_ns_per_op']) {
        const ratios = [];
        for (let rep = 1; rep <= REPS; rep++) {
          const base = byKey.get(`${mode}|${scenario}|${rep}|base`);
          const arm = byKey.get(`${mode}|${scenario}|${rep}|${comparator}`);
          const value = metric === 'process_cpu_s'
            ? (r) => r.rusage.utime_s + r.rusage.stime_s
            : (r) => r.rec.ns_per_op;
          const numerator = value(arm);
          const denominator = value(base);
          assert(numerator > 0 && denominator > 0, `${mode}/${scenario}/rep${rep}/${metric}: zero sample`);
          ratios.push(numerator / denominator);
        }
        rows.push({ mode, scenario, comparator, metric, ...logRatioInterval(ratios), ratios });
      }
    }
  }
  return rows;
}

const cellRe = /^\s*(?:([\d,]+)(?:\s+\(\s*[\d.]+%\))?|\.)(?=\s|$)/;
const toNumber = (s) => Number(s.replace(/,/g, ''));
function listingRows(text, name) {
  const lines = text.split(/\r?\n/);
  const ll = lines.map((line) => /^LL cache:\s*([\d,]+) B,\s*([\d,]+) B,\s*([\d,]+)-way associative$/.exec(line)).find(Boolean);
  assert(ll, `${name}: LL cache header absent or unrecognized`);
  assert.equal(toNumber(ll[1]), LL_BYTES, `${name}: LL byte capacity`);
  assert.equal(toNumber(ll[2]), LINE_BYTES, `${name}: LL line size`);
  assert.equal(toNumber(ll[3]), LL_WAYS, `${name}: LL associativity`);
  assert(lines.some((line) => /^Events recorded:.*\bIr\b/.test(line)), `${name}: IR events not present in the listing`);
  const header = lines.findIndex((line) => /^\s*Ir\b.*\bfile:function\s*$/.test(line));
  assert(header >= 0, `${name}: Callgrind function table header absent`);
  const columns = lines[header].replace(/file:function/, '').trim().split(/\s+/);
  for (const col of ['DLmr']) assert(columns.includes(col), `${name}: missing ${col} column`);
  const parse = (line) => {
    let rest = line;
    const nums = [];
    for (let i = 0; i < columns.length; i++) {
      const match = cellRe.exec(rest);
      if (!match) return null;
      nums.push(match[1] === undefined ? 0 : toNumber(match[1]));
      rest = rest.slice(match[0].length);
    }
    return { values: Object.fromEntries(columns.map((c, i) => [c, nums[i]])), name: rest.trim() };
  };
  let total = null;
  for (let i = 0; i < header; i++) {
    const row = parse(lines[i]);
    if (row?.name === 'PROGRAM TOTALS') total = row.values;
  }
  assert(total, `${name}: PROGRAM TOTALS missing`);
  const rows = [];
  for (let i = header + 2; i < lines.length; i++) {
    if (lines[i].trim() === '') break;
    const row = parse(lines[i]);
    assert(row, `${name}:${i + 1}: malformed annotation row`);
    rows.push(row);
  }
  assert(rows.length > 0, `${name}: empty function listing`);
  return { rows, total };
}
function functionMisses(rows, fn, name) {
  const found = rows.filter((row) => {
    const label = row.name.replace(/\s+\[[^\]]*\]$/, '').replace(/::h[0-9a-f]{16}$/, '');
    return label.endsWith(`::${fn}`);
  });
  assert(found.length > 0, `${name}: required function ${fn} not present in listing`);
  return found.reduce((sum, row) => sum + row.values.DLmr, 0);
}
function loadCallgrind(dir) {
  const files = new Set(fs.readdirSync(dir));
  const pairs = new Map();
  const expected = new Set();
  for (const scenario of CG_SCENARIOS) for (const arm of CG_ARMS) {
    const tag = `${arm}.${scenario}`;
    for (const ext of ['.out.gz', '.json', '.fn.txt.gz']) expected.add(`${tag}${ext}`);
    const rawPath = path.join(dir, `${tag}.out.gz`);
    const jsonPath = path.join(dir, `${tag}.json`);
    const listingPath = path.join(dir, `${tag}.fn.txt.gz`);
    for (const f of [rawPath, jsonPath, listingPath]) {
      assert(fs.existsSync(f) && fs.statSync(f).size > 0, `missing/empty Callgrind evidence ${f}`);
    }
    const rawText = zlib.gunzipSync(fs.readFileSync(rawPath)).toString('utf8');
    assert(/^(# callgrind format\r?\n)?version: /.test(rawText), `${tag}: Callgrind raw profile header`);
    assert(rawText.split(/\r?\n/).some((line) => line.startsWith('events: ')), `${tag}: raw profile events header`);
    const jsonLines = fs.readFileSync(jsonPath, 'utf8').split(/\r?\n/).filter((line) => line.startsWith('{'));
    assert.equal(jsonLines.length, 1, `${tag}: expected one judge JSON record`);
    const rec = JSON.parse(jsonLines[0]);
    assert.equal(rec.scenario, scenario, `${tag}: scenario`);
    assert.equal(rec.arm, 'sefer', `${tag}: Callgrind judge arm`);
    assert.equal(rec.scale, 1, `${tag}: scale`);
    assert(Number.isFinite(rec.ops) && rec.ops > 0, `${tag}: positive ops`);
    assert(rec.checksum !== undefined && rec.checksum !== null, `${tag}: checksum`);
    const listing = listingRows(zlib.gunzipSync(fs.readFileSync(listingPath)).toString('utf8'), tag);
    const misses = Object.fromEntries(MISS_FUNCTIONS.map((fn) => [fn, functionMisses(listing.rows, fn, tag)]));
    const total = listing.total;
    assert(total && Number.isFinite(total.DLmr), `${tag}: PROGRAM TOTALS/DLmr missing`);
    const sumFunctionMisses = Object.values(misses).reduce((sum, n) => sum + n, 0);
    assert(sumFunctionMisses <= total.DLmr, `${tag}: selected-function LL read misses exceed PROGRAM TOTALS`);
    pairs.set(`${scenario}|${arm}`, { rec, misses, totalDlmr: total.DLmr });
  }
  for (const f of files) {
    if (/^(base|color)\.(growmix|grow64|wild|phase)\.(out\.gz|json|fn\.txt\.gz)$/.test(f)) {
      assert(expected.has(f), `unexpected Callgrind entry ${f}`);
    }
  }
  for (const scenario of CG_SCENARIOS) {
    const base = pairs.get(`${scenario}|base`);
    const color = pairs.get(`${scenario}|color`);
    assert(base && color, `${scenario}: both Callgrind arms required`);
    assert.equal(base.rec.ops, color.rec.ops, `${scenario}: Callgrind ops differ`);
    assert.equal(String(base.rec.checksum), String(color.rec.checksum), `${scenario}: Callgrind checksums differ`);
  }
  return pairs;
}

function csvQuote(value) {
  const s = String(value);
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}
function buildOutput(native, callgrind) {
  const csv = [['section', 'thp_mode', 'scenario', 'comparison', 'metric', 'n', 'estimate', 'ci95_low', 'ci95_high', 'per_rep_ratios']];
  const md = ['## Native paired ratios (comparison/base; geometric mean, 95% Student-t interval on log ratios)', '',
    '| THP | scenario | ratio | metric | n | geometric mean | 95% interval |',
    '|---|---|---|---|---:|---:|---|'];
  for (const row of native) {
    const vals = [row.mode, row.scenario, `${row.comparator}/base`, row.metric, REPS,
      row.estimate.toPrecision(10), row.low.toPrecision(10), row.high.toPrecision(10), row.ratios.map((x) => x.toPrecision(10)).join(';')];
    csv.push(['native', ...vals]);
    md.push(`| ${row.mode} | ${row.scenario} | ${row.comparator}/base | ${row.metric} | ${REPS} | ${row.estimate.toFixed(4)} | [${row.low.toFixed(4)}; ${row.high.toFixed(4)}] |`);
  }
  md.push('', '## Callgrind simulated LL read misses (color/base; single deterministic run per arm)', '',
    '| scenario | function | base DLmr | color DLmr | color/base |',
    '|---|---|---:|---:|---:|');
  for (const scenario of CG_SCENARIOS) {
    const base = callgrind.get(`${scenario}|base`);
    const color = callgrind.get(`${scenario}|color`);
    for (const fn of MISS_FUNCTIONS) {
      const b = base.misses[fn];
      const c = color.misses[fn];
      assert(b > 0 && c >= 0, `${scenario}/${fn}: baseline LL read misses must be positive and color misses non-negative`);
      const ratio = c / b;
      csv.push(['callgrind', 'scale=1;LL=33554432,16,64', scenario, 'color/base', fn, 1,
        ratio.toPrecision(10), '', '', `base=${b};color=${c}`]);
      md.push(`| ${scenario} | \`${fn}\` | ${b} | ${c} | ${ratio.toFixed(4)} |`);
    }
  }
  return { csvText: `${csv.map((row) => row.map(csvQuote).join(',')).join('\n')}\n`, mdText: `${md.join('\n')}\n`, mdRows: md.filter((line) => line.startsWith('|')) };
}
function checkReport(reportText, mdRows) {
  const doc = reportText.split(/\r?\n/);
  let cursor = 0;
  for (const row of mdRows) {
    const at = doc.indexOf(row, cursor);
    assert(at >= 0, `report table row missing or out of order: ${row}`);
    cursor = at + 1;
  }
  return mdRows.length;
}
function reduce(nativeText, callgrindDir) {
  const native = nativeRatios(parseNative(nativeText));
  const callgrind = loadCallgrind(callgrindDir);
  return buildOutput(native, callgrind);
}

function fixtureListing(scenario, arm) {
  const lines = [
    'Profile data file synthetic',
    'Callgrind annotation fixture',
    'LL cache: 33554432 B, 64 B, 16-way associative',
    'Events recorded: Ir Dr Dw D1mr D1mw DLmr DLmw',
    'Events shown: Ir Dr Dw D1mr D1mw DLmr DLmw',
    '1,000,000 (100.0%) 10 20 30 40 50000 60 PROGRAM TOTALS',
    'Ir Dr Dw D1mr D1mw DLmr DLmw file:function',
    '-----------------------',
  ];
  for (const [i, fn] of MISS_FUNCTIONS.entries()) {
    const misses = i === 0 && arm === 'color' ? 0 : (scenario.length * 10 + i + 1) * (arm === 'color' ? 2 : 5);
    lines.push(`  ${1000 + i} 1 2 3 4 ${misses} 6 crates/core/alloc.rs:crate::${fn} [fixture]`);
  }
  lines.push('');
  return `${lines.join('\n')}\n`;
}
function syntheticFixture(root) {
  const nativeLines = [];
  const checksums = new Map();
  for (const mode of THP_MODES) for (const scenario of SCENARIOS) {
    const checksum = `sum-${mode}-${scenario}`;
    checksums.set(`${mode}|${scenario}`, checksum);
    for (let rep = 1; rep <= REPS; rep++) for (let pos = 0; pos < NATIVE_ARMS.length; pos++) {
      const arm = NATIVE_ARMS[(rep - 1 + SCENARIOS.indexOf(scenario) + pos) % NATIVE_ARMS.length];
      const factor = arm === 'color' ? 0.90 : arm === 'ctl' ? 1.01 : arm === 'mi' ? 0.95 : 1;
      const noise = 1 + rep * 0.0005;
      const judgeArm = arm === 'mi' ? 'mi' : 'sefer';
      const ops = 100000 + SCENARIOS.indexOf(scenario);
      nativeLines.push(JSON.stringify({
        rep, position: pos, label: arm, arm, judge_arm: judgeArm, scenario,
        seed: 1, scale: 1, thp_mode: mode, wall_s: 0.01,
        rusage: { utime_s: (0.1 + SCENARIOS.indexOf(scenario) / 100) * factor * noise, stime_s: 0.01 * factor * noise,
          maxrss_kib: 1000, minflt: 1, majflt: 0, nvcsw: 0, nivcsw: 0 },
        rec: { scenario, arm: judgeArm, seed: 1, scale: 1, ops, ns_per_op: 10 * factor * noise,
          checksum: checksum },
      }));
    }
  }
  const callgrindDir = path.join(root, 'callgrind');
  fs.mkdirSync(callgrindDir);
  for (const scenario of CG_SCENARIOS) for (const arm of CG_ARMS) {
    const tag = `${arm}.${scenario}`;
    fs.writeFileSync(path.join(callgrindDir, `${tag}.out.gz`), zlib.gzipSync(Buffer.from(`version: 1\ncreator: callgrind-3.26.0\nevents: Ir Dr Dw D1mr D1mw DLmr DLmw\nsynthetic raw profile ${tag}\n`)));
    fs.writeFileSync(path.join(callgrindDir, `${tag}.json`), `${JSON.stringify({ scenario, arm: 'sefer', scale: 1, ops: 4567, checksum: `cg-${scenario}` })}\n`);
    fs.writeFileSync(path.join(callgrindDir, `${tag}.fn.txt.gz`), zlib.gzipSync(Buffer.from(fixtureListing(scenario, arm))));
  }
  return { nativeText: `${nativeLines.join('\n')}\n`, callgrindDir };
}
function selftest() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'p300-reducer-selftest-'));
  try {
    const fixture = syntheticFixture(root);
    const output = reduce(fixture.nativeText, fixture.callgrindDir);
    assert(output.mdText.includes('| growmix | `find_segment_with_free_impl` | 355 | 0 | 0.0000 |'), 'complete colored LL-miss elimination produces a zero ratio');
    assert.equal(output.mdRows.length, 2 + 2 * SCENARIOS.length * 3 * 2 + 2 + CG_SCENARIOS.length * MISS_FUNCTIONS.length);
    const report = `P300 synthetic report\n\n${output.mdText}`;
    assert.equal(checkReport(report, output.mdRows), output.mdRows.length);
    const parsed = parseNative(fixture.nativeText);
    const color = parsed.get('always|wild|1|color');
    const base = parsed.get('always|wild|1|base');
    assert(Math.abs((color.rusage.utime_s + color.rusage.stime_s) / (base.rusage.utime_s + base.rusage.stime_s) - 0.9) < 0.002);
    const bad = fixture.nativeText.replace('"scale":1', '"scale":0.25');
    assert.throws(() => parseNative(bad), /native scale/);
    console.log(`ok: synthetic fixture (${parsed.size} native rows, ${CG_SCENARIOS.length * CG_ARMS.length} Callgrind pairs, checksums/ops, LL32 metadata, log-t intervals, report --check)`);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

if (argv.includes('--selftest')) {
  selftest();
} else {
  const here = path.dirname(url.fileURLToPath(import.meta.url));
  const nativePath = arg('--native') || path.join(here, 'native.jsonl.gz');
  const callgrindDir = arg('--callgrind-dir') || path.join(here, 'callgrind');
  const csvPath = arg('--csv');
  const checkPath = arg('--check');
  assert(nativePath && callgrindDir, 'usage: node decomp_report.mjs [--native <raw.jsonl[.gz]>] [--callgrind-dir <dir>] [--csv <out.csv>] [--check <report.md>]');
  const nativeBytes = fs.readFileSync(nativePath);
  const output = reduce((nativePath.endsWith('.gz') ? zlib.gunzipSync(nativeBytes) : nativeBytes).toString('utf8'), callgrindDir);
  if (csvPath) fs.writeFileSync(csvPath, output.csvText);
  if (checkPath) {
    const count = checkReport(fs.readFileSync(checkPath, 'utf8'), output.mdRows);
    console.log(`ok: ${count} raw-derived table rows found verbatim and in order in ${checkPath}`);
  } else {
    process.stdout.write(output.mdText);
  }
}
