#!/usr/bin/env node
// P504 (task #444): reducer + predeclared criteria for the compact-prefix slot.
//
// SELFTEST-ONLY IN THIS CHANGE. It never spawns cargo, a judge, a slot or a
// network call. `--selftest` runs synthetic fixtures and asserts the
// predeclared verdicts; `--input FILE` reduces a real NDJSON capture once a
// slot has been dispatched (none has).
//
// Two binaries of the same judge, same `sefer` arm:
//   b  = arm "sefer"     + compact_prefix.binary_mode "compact-off"  (264 KiB)
//   b2 = arm "sefer_b2"  + "compact-off"  (A/A duplicate; DIAGNOSTIC ONLY)
//   on = arm "sefer"     + "compact-on"                              (8 KiB)
//   mi = arm "mi"
//
// A feature-on binary built in an incompatible profile reports
// `binary_mode:"compact-fallback"` and the full 264 KiB layout; it is
// deliberately unclassifiable here -> INVALID. This slot is release-only.
//
// Record fields consumed (all emitted by the judge/compact module):
//   scenario, arm, rep, ns_per_op, seg_reserved, peak_rss, end_rss,
//   anon_huge_peak, anon_huge_end, thp_req_applies, thp_res, thp_hinted,
//   compact_prefix.{binary_mode, payload_start_bytes,
//   expected_payload_start_bytes, state_byte_region_bytes,
//   seg_reserved_at_fill, thp.{applies,after_segments,hinted_small_segments}}
//
// PRE-DECLARED CRITERIA (only what the user stated; nothing invented):
//   C0 activation/metrics/workload (hard, every row): mode/payload/state-byte
//      match the arm; `ns_per_op`, `seg_reserved`, `peak_rss`, `end_rss`,
//      `anon_huge_peak`, `anon_huge_end`, `thp_hinted` are numeric; every rep
//      uses the predeclared fixed `seed` 10, and `ops`/`checksum` are identical
//      across b/b2/on/mi AND across repetitions. This is a fixed-workload
//      repeated-process design (only process-level variance repeats), so no
//      A/B claim can compare different work or a different mixed-size sequence.
//      `thp_req_applies` is boolean and `thp_res` is numeric iff it is true
//      (otherwise exactly null); `compact_prefix.thp` is present with an
//      explicit `applies` and numeric `after_segments`/`hinted_small_segments`
//      iff true (otherwise explicit false + null). Missing -> INVALID.
//   C1 segment-count oracle (targets only): for the #443 model expectations
//      grow64 b/on = 274/257, growmix b/on = 311/292, regrow b/on = 156/146,
//      every b, b2 and on row's `compact_prefix.seg_reserved_at_fill` must
//      equal the expected value (b2 is the same baseline build/arm). These are
//      MODEL EXPECTATIONS from the #443 report, explicitly to be verified by the slot — not measured facts. `regrow`
//      uses the FIRST-FILL count (`seg_reserved_at_fill`), because the
//      lifetime `seg_reserved` includes the second regrow phase. Controls have
//      NO #443 expected count; their segment counts are diagnostic only.
//      Any mismatch/missing field -> INVALID (fail closed).
//   C2 time: paired 95% upper bound of on/b full-round `ns_per_op` <= 1.00 for
//      EVERY target and control cell.
//   C3 memory: in EVERY target and control cell, NOT (on/mi peak-RSS median
//      ratio > 1.10 AND on-mi median delta > 64 MiB), using unrounded bytes.
//   A/A on b is DIAGNOSTIC ONLY (printed, never a pass/fail tolerance).
//   EXACT REPETITIONS: every scenario cell must contain EXACTLY 10 repetitions
//   (controls and targets alike) for EACH of b, b2, on and mi, with rep ids
//   exactly 0..9. Any truncated/extra/mislabeled dataset is INVALID (never GO
//   or INSUFFICIENT). A wholly missing required scenario is INSUFFICIENT.
//   OVERALL: GO iff all eight cells are present, exactly 10 reps per hand are
//   present, C0/C1 pass, and C2/C3 pass in every cell; NO-GO if a C2/C3 check
//   fails; INVALID if C0/C1 or the exact-repetition requirement fails;
//   INSUFFICIENT if a required scenario is absent.
//
// CLI EXIT CODES (documented, distinct):
//   0  GO
//   1  NO-GO (a VALID collected-data result; the slot must NOT fail for it)
//   2  INVALID (bad/truncated/mismatched data or parse error)
//   3  INSUFFICIENT (a required scenario/artifact is missing)
//   64 usage error
//
// Ratios are paired by `rep`; the point estimate is the geometric mean of the
// per-pair ratio (median printed too), and the interval is a Student-t
// interval on the log ratios.

import assert from 'node:assert/strict';
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

export const EXIT_CODES = Object.freeze({
  GO: 0,
  'NO-GO': 1,
  INVALID: 2,
  INSUFFICIENT: 3,
  USAGE: 64,
});

/** Map a reducer verdict to its documented CLI exit code. */
export function verdictExitCode(verdict) {
  return Object.hasOwn(EXIT_CODES, verdict) ? EXIT_CODES[verdict] : EXIT_CODES.INVALID;
}

export const CRITERIA = Object.freeze({
  targets: ['grow64', 'growmix', 'regrow'],
  controls: ['wild', 'phase', 'large', 'large_dense', 'grow1k'],
  // #443 model expectations, to be verified by the slot. b/on.
  expectedSegments: Object.freeze({
    grow64: Object.freeze({ b: 274, on: 257 }),
    growmix: Object.freeze({ b: 311, on: 292 }),
    regrow: Object.freeze({ b: 156, on: 146 }),
  }),
  memoryRatioMax: 1.1,
  memoryDeltaMaxBytes: 64 * 1024 * 1024,
  timeUpperMax: 1.0,
  onPayloadStart: 8 * 1024,
  offPayloadStart: 264 * 1024,
  onStateByteBytes: 0,
  offStateByteBytes: (4 << 20) / 16,
  reps: 10,
  workloadSeed: 10,
  exitCodes: EXIT_CODES,
});

const T95 = [
  12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
  2.201, 2.179, 2.16, 2.145, 2.131, 2.12, 2.11, 2.101, 2.093, 2.086,
  2.08, 2.074, 2.069, 2.064, 2.06, 2.056, 2.052, 2.048, 2.045, 2.042,
];
export function t95(df) {
  assert.ok(Number.isInteger(df) && df >= 1, `bad df ${df}`);
  return df <= 30 ? T95[df - 1] : 1.96;
}
export function median(xs) {
  assert.ok(xs.length > 0, 'median of empty list');
  const s = [...xs].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}
export function pairedRatio(a, b) {
  assert.equal(a.length, b.length, 'paired samples must have equal length');
  assert.ok(a.length >= 2, 'need at least two pairs');
  const logs = a.map((x, i) => {
    assert.ok(x > 0 && b[i] > 0, 'samples must be positive');
    return Math.log(x / b[i]);
  });
  const n = logs.length;
  const mean = logs.reduce((s, v) => s + v, 0) / n;
  const variance = logs.reduce((s, v) => s + (v - mean) ** 2, 0) / (n - 1);
  const se = Math.sqrt(variance / n);
  const t = t95(n - 1);
  const ratio = Math.exp(mean);
  const lo = Math.exp(mean - t * se);
  const hi = Math.exp(mean + t * se);
  assert.ok(Math.abs(Math.log(ratio) - mean) < 1e-12);
  assert.ok(lo <= ratio + 1e-12 && ratio <= hi + 1e-12);
  const med = median(a.map((x, i) => x / b[i]));
  return { ratio, lo, hi, median: med, n };
}

const isNum = (v) => typeof v === 'number' && Number.isFinite(v);
const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);

function group(rows, scenario) {
  const out = { b: new Map(), b2: new Map(), on: new Map(), mi: new Map() };
  const invalid = [];
  for (const r of rows.filter((x) => x.scenario === scenario)) {
    const cp = r.compact_prefix || {};
    const mode = cp.binary_mode;
    let key = null;
    if (r.arm === 'mi') key = 'mi';
    else if (r.arm === 'sefer' && mode === 'compact-off') key = 'b';
    else if (r.arm === 'sefer_b2' && mode === 'compact-off') key = 'b2';
    else if (r.arm === 'sefer' && mode === 'compact-on') key = 'on';
    if (!key) {
      invalid.push(`rep ${r.rep}: unclassifiable arm/mode ${r.arm}/${mode}`);
      continue;
    }
    if (out[key].has(r.rep)) invalid.push(`rep ${r.rep}: duplicate ${key}`);
    out[key].set(r.rep, r);
  }
  return { out, invalid };
}

function activationViolations(rows, scenario) {
  const v = [];
  for (const r of rows.filter((x) => x.scenario === scenario)) {
    const cp = r.compact_prefix || {};
    const mode = cp.binary_mode;
    let wantMode = null;
    if (r.arm === 'mi') {
      if (mode === 'compact-off') wantMode = 'off';
      else if (mode === 'compact-on') wantMode = 'on';
      else v.push(`rep ${r.rep} ${r.arm}: missing binary_mode`);
    } else if (r.arm === 'sefer' && mode === 'compact-off') wantMode = 'off';
    else if (r.arm === 'sefer_b2' && mode === 'compact-off') wantMode = 'off';
    else if (r.arm === 'sefer' && mode === 'compact-on') wantMode = 'on';

    if (wantMode) {
      const wantPayload = wantMode === 'on' ? CRITERIA.onPayloadStart : CRITERIA.offPayloadStart;
      const wantState = wantMode === 'on' ? CRITERIA.onStateByteBytes : CRITERIA.offStateByteBytes;
      if (!isNum(cp.payload_start_bytes)) v.push(`rep ${r.rep} ${r.arm}: payload_start missing`);
      else if (cp.payload_start_bytes !== wantPayload)
        v.push(`rep ${r.rep} ${r.arm}: payload_start ${cp.payload_start_bytes} != ${wantPayload}`);
      if (cp.expected_payload_start_bytes !== wantPayload)
        v.push(`rep ${r.rep} ${r.arm}: expected payload_start mismatch`);
      if (cp.state_byte_region_bytes !== wantState)
        v.push(`rep ${r.rep} ${r.arm}: state_byte_region ${cp.state_byte_region_bytes} != ${wantState}`);
    }
    for (const k of ['ns_per_op', 'seg_reserved', 'peak_rss', 'end_rss', 'anon_huge_peak', 'anon_huge_end', 'thp_hinted'])
      if (!isNum(r[k]) || (k === 'ns_per_op' && r[k] <= 0)) v.push(`rep ${r.rep} ${r.arm}: invalid numeric ${k}`);
    if (typeof r.thp_req_applies !== 'boolean') v.push(`rep ${r.rep} ${r.arm}: thp_req_applies not boolean`);
    else if (!has(r, 'thp_res')) v.push(`rep ${r.rep} ${r.arm}: thp_res field absent`);
    else if (r.thp_req_applies && !isNum(r.thp_res))
      v.push(`rep ${r.rep} ${r.arm}: thp_req_applies true but thp_res is not numeric`);
    else if (!r.thp_req_applies && r.thp_res !== null)
      v.push(`rep ${r.rep} ${r.arm}: thp_req_applies false but thp_res is not null`);

    const thp = cp.thp;
    if (!thp || typeof thp !== 'object') v.push(`rep ${r.rep} ${r.arm}: missing compact_prefix.thp`);
    else if (typeof thp.applies !== 'boolean')
      v.push(`rep ${r.rep} ${r.arm}: compact_prefix.thp.applies not boolean`);
    else if (thp.applies) {
      if (!isNum(thp.after_segments)) v.push(`rep ${r.rep} ${r.arm}: THP after_segments missing`);
      if (!isNum(thp.hinted_small_segments)) v.push(`rep ${r.rep} ${r.arm}: THP hinted missing`);
    } else {
      if (thp.after_segments !== null) v.push(`rep ${r.rep} ${r.arm}: THP applies=false but after_segments not null`);
      if (thp.hinted_small_segments !== null) v.push(`rep ${r.rep} ${r.arm}: THP applies=false but hinted not null`);
    }
  }
  return v;
}

function workloadViolations(out) {
  const v = [];
  const fields = ['seed', 'ops', 'checksum'];
  let canonical = null;
  for (const [rep, base] of [...out.b.entries()].sort((a, b) => a[0] - b[0])) {
    if (base.seed !== CRITERIA.workloadSeed)
      v.push(`rep ${rep} b: seed ${base.seed} != fixed workload seed ${CRITERIA.workloadSeed}`);
    for (const field of fields) {
      if (!isNum(base[field])) v.push(`rep ${rep} b: missing numeric ${field}`);
    }
    if (canonical === null) {
      canonical = { rep, seed: base.seed, ops: base.ops, checksum: base.checksum };
    } else {
      for (const field of fields) {
        if (isNum(base[field]) && base[field] !== canonical[field])
          v.push(`rep ${rep} b: ${field} ${base[field]} != rep ${canonical.rep} ${canonical[field]}`);
      }
    }
    for (const key of ['b2', 'on', 'mi']) {
      const r = out[key].get(rep);
      if (!r) continue; // sameReps() turns a missing row into INSUFFICIENT.
      for (const field of fields) {
        if (!isNum(r[field])) v.push(`rep ${rep} ${key}: missing numeric ${field}`);
        else if (isNum(base[field]) && r[field] !== base[field])
          v.push(`rep ${rep} ${key}: ${field} ${r[field]} != b ${base[field]}`);
      }
    }
  }
  return v;
}

function repetitionViolations(out) {
  const v = [];
  const want = Array.from({ length: CRITERIA.reps }, (_, i) => i);
  const wantSet = new Set(want);
  for (const key of ['b', 'b2', 'on', 'mi']) {
    const reps = [...out[key].keys()].sort((a, b) => a - b);
    const missing = want.filter((r) => !out[key].has(r));
    const extra = reps.filter((r) => !wantSet.has(r));
    if (out[key].size !== CRITERIA.reps || missing.length || extra.length) {
      let detail = `got ${out[key].size}`;
      if (missing.length) detail += ` missing [${missing.join(',')}]`;
      if (extra.length) detail += ` unexpected [${extra.join(',')}]`;
      v.push(
        `${key}: expected exactly ${CRITERIA.reps} repetitions ` +
          `(rep ${want[0]}..${want[want.length - 1]}), ${detail}`,
      );
    }
  }
  return v;
}

function expectedSegmentViolations(out, scenario) {
  const exp = CRITERIA.expectedSegments[scenario];
  if (!exp) return [];
  const v = [];
  for (const [key, want] of [['b', exp.b], ['b2', exp.b], ['on', exp.on]]) {
    for (const [rep, r] of [...out[key].entries()].sort((a, b) => a[0] - b[0])) {
      const got = r.compact_prefix?.seg_reserved_at_fill;
      if (!isNum(got))
        v.push(`rep ${rep} ${key}: seg_reserved_at_fill missing (model expected ${want})`);
      else if (got !== want)
        v.push(`rep ${rep} ${key}: seg_reserved_at_fill ${got} != #443 model ${want}`);
    }
  }
  return v;
}

function paired(a, b, key) {
  const xs = [];
  const ys = [];
  for (const [rep, ra] of [...a.entries()].sort((x, y) => x[0] - y[0])) {
    const rb = b.get(rep);
    assert.ok(rb, `missing paired rep ${rep}`);
    xs.push(ra[key]);
    ys.push(rb[key]);
  }
  return [xs, ys];
}

const memBreach = (ratio, delta) =>
  ratio > CRITERIA.memoryRatioMax && delta > CRITERIA.memoryDeltaMaxBytes;

function armMetrics(m) {
  const rows = [...m.values()];
  const med = (k) => {
    const xs = rows.map((r) => r[k]).filter(isNum);
    return xs.length ? median(xs) : null;
  };
  const cp = rows[0]?.compact_prefix;
  return {
    payload_start_bytes: cp?.payload_start_bytes ?? null,
    seg_reserved: med('seg_reserved'),
    seg_reserved_at_fill: cp?.seg_reserved_at_fill ?? null,
    peak_rss: med('peak_rss'),
    end_rss: med('end_rss'),
    anon_huge_peak: med('anon_huge_peak'),
    anon_huge_end: med('anon_huge_end'),
    thp_req_applies: rows[0]?.thp_req_applies ?? null,
    thp_res: rows[0]?.thp_res ?? null,
    thp_hinted: med('thp_hinted'),
    thp: cp?.thp ?? null,
  };
}

export function reduceScenario(rows, scenario, { requireExactReps = true } = {}) {
  const { out, invalid } = group(rows, scenario);
  const violations = [
    ...invalid,
    ...activationViolations(rows, scenario),
    ...expectedSegmentViolations(out, scenario),
    ...workloadViolations(out),
    ...(requireExactReps ? repetitionViolations(out) : []),
  ];
  const counts = { b: out.b.size, b2: out.b2.size, on: out.on.size, mi: out.mi.size };
  const kind = CRITERIA.targets.includes(scenario) ? 'target' : 'control';
  const metrics = {
    b: armMetrics(out.b),
    b2: armMetrics(out.b2),
    on: armMetrics(out.on),
    mi: armMetrics(out.mi),
  };
  const cell = { scenario, kind, counts, violations, metrics };
  if (violations.length) return { ...cell, verdict: 'INVALID', reasons: violations.slice(0, 8) };

  // A/A on b: DIAGNOSTIC ONLY (no arbitrary tolerance).
  const [aaT, aaTb] = paired(out.b2, out.b, 'ns_per_op');
  const [aaP, aaPb] = paired(out.b2, out.b, 'peak_rss');
  const [aaE, aaEb] = paired(out.b2, out.b, 'end_rss');
  const aa = {
    time: pairedRatio(aaT, aaTb),
    peak: median(aaP) / median(aaPb),
    end: median(aaE) / median(aaEb),
  };

  // Time on/b: paired 95% upper <= 1.00, every target and control cell.
  const [onT, bT] = paired(out.on, out.b, 'ns_per_op');
  const time = pairedRatio(onT, bT);
  const timeOk = time.hi <= CRITERIA.timeUpperMax;

  // Memory on/mi: exact rule, unrounded median bytes, every cell.
  const onPeak = median([...out.on.values()].map((r) => r.peak_rss));
  const miPeak = median([...out.mi.values()].map((r) => r.peak_rss));
  const memory = { ratio: onPeak / miPeak, deltaBytes: onPeak - miPeak };
  const memOk = !memBreach(memory.ratio, memory.deltaBytes);

  const verdict = !timeOk || !memOk ? 'NO-GO' : 'GO';
  return {
    ...cell,
    aa,
    time: { onB: time, ok: timeOk },
    memory: { ...memory, ok: memOk },
    verdict,
  };
}

export function reduceAll(rows, options = {}) {
  const scenarios = [...new Set(rows.map((r) => r.scenario))].sort();
  const cells = scenarios.map((s) => reduceScenario(rows, s, options));
  const required = [...CRITERIA.targets, ...CRITERIA.controls];
  const present = required.every((s) => cells.some((c) => c.scenario === s));
  let verdict;
  if (!present) verdict = 'INSUFFICIENT';
  else if (cells.some((c) => c.verdict === 'INVALID')) verdict = 'INVALID';
  else if (cells.some((c) => c.verdict === 'INSUFFICIENT')) verdict = 'INSUFFICIENT';
  else if (cells.some((c) => c.verdict === 'NO-GO')) verdict = 'NO-GO';
  else verdict = 'GO';
  return { verdict, cells };
}

const fmtB = (n) => (isNum(n) ? String(n) : 'null');

function armLine(name, m) {
  const thp = m.thp ? `${m.thp.applies}/${fmtB(m.thp.after_segments)}/${fmtB(m.thp.hinted_small_segments)}` : 'missing';
  return (
    `  ${name}: payload_start=${fmtB(m.payload_start_bytes)} seg_reserved=${fmtB(m.seg_reserved)} ` +
    `seg_reserved_at_fill=${fmtB(m.seg_reserved_at_fill)} peak_rss=${fmtB(m.peak_rss)} end_rss=${fmtB(m.end_rss)} ` +
    `anon_huge_peak=${fmtB(m.anon_huge_peak)} anon_huge_end=${fmtB(m.anon_huge_end)} ` +
    `thp_req_applies=${fmtB(m.thp_req_applies)} thp_res=${fmtB(m.thp_res)} thp_hinted=${fmtB(m.thp_hinted)} ` +
    `compact_thp=${thp}`
  );
}

export function format(cell) {
  const lines = [
    `## ${cell.scenario} (${cell.kind}) — ${cell.verdict}`,
    `counts: b=${cell.counts.b} b2=${cell.counts.b2} on=${cell.counts.on} mi=${cell.counts.mi}`,
  ];
  if (cell.violations.length)
    lines.push(`C0/C1 violations: ${cell.violations.length}/${cell.counts.b + cell.counts.b2 + cell.counts.on + cell.counts.mi}`);
  if (cell.metrics) {
    lines.push('per-arm medians (raw bytes/counts):');
    for (const name of ['b', 'b2', 'on', 'mi']) lines.push(armLine(name, cell.metrics[name]));
  }
  if (cell.aa)
    lines.push(
      `A/A on b (DIAGNOSTIC ONLY, no pass/fail tolerance): time median ${cell.aa.time.median.toFixed(4)} CI [${cell.aa.time.lo.toFixed(4)}, ${cell.aa.time.hi.toFixed(4)}] peak ratio ${cell.aa.peak.toFixed(4)} end ratio ${cell.aa.end.toFixed(4)}`,
    );
  if (cell.time)
    lines.push(
      `time on/b: geometric ${cell.time.onB.ratio.toFixed(4)} CI [${cell.time.onB.lo.toFixed(4)}, ${cell.time.onB.hi.toFixed(4)}] median ${cell.time.onB.median.toFixed(4)} upper<=${CRITERIA.timeUpperMax} -> ${cell.time.ok}`,
    );
  if (cell.memory)
    lines.push(
      `memory on/mi: peak ${cell.memory.ratio.toFixed(4)} (delta ${cell.memory.deltaBytes} B, unrounded medians) rule ratio>${CRITERIA.memoryRatioMax} AND delta>${CRITERIA.memoryDeltaMaxBytes}B -> ${cell.memory.ok}`,
    );
  if (cell.kind === 'target') {
    const e = CRITERIA.expectedSegments[cell.scenario];
    lines.push(`segment-count oracle: #443 MODEL expectation b=b2=${e.b} on=${e.on} via seg_reserved_at_fill (regrow = first fill); checked fail-closed`);
  } else {
    lines.push('segment-count: no #443 control expectation available -> diagnostic only');
  }
  return lines.join('\n');
}

// ---------------------------------------------------------------- selftest
const MiB = 1024 * 1024;
const thpObj = { applies: true, after_segments: 1, hinted_small_segments: 3 };
const OFF = { binary_mode: 'compact-off', payload_start_bytes: 264 * 1024, expected_payload_start_bytes: 264 * 1024, state_byte_region_bytes: (4 << 20) / 16, seg_reserved_at_fill: 0, thp: thpObj };
const ON = { binary_mode: 'compact-on', payload_start_bytes: 8 * 1024, expected_payload_start_bytes: 8 * 1024, state_byte_region_bytes: 0, seg_reserved_at_fill: 0, thp: thpObj };
const MI = { binary_mode: 'compact-off', payload_start_bytes: 264 * 1024, expected_payload_start_bytes: 264 * 1024, state_byte_region_bytes: (4 << 20) / 16, seg_reserved_at_fill: 0, thp: thpObj };

function rec(scenario, arm, rep, ns, peak, end, seg, cp) {
  const prefix = { ...cp, thp: { ...cp.thp } };
  return {
    scenario, arm, rep, seed: CRITERIA.workloadSeed, ops: 100_000, checksum: 0x5EED,
    ns_per_op: ns, peak_rss: peak, end_rss: end, seg_reserved: seg,
    anon_huge_peak: peak * 0.1, anon_huge_end: end * 0.1,
    thp_req_applies: false, thp_res: null, thp_hinted: 0,
    compact_prefix: prefix,
  };
}

function goodCell(scenario, { onOverB = 0.97, onPeakMiB = 1024, miPeakMiB = 975 } = {}) {
  const n = 10;
  const b = Array.from({ length: n }, (_, i) => 1000 + (i % 3));
  const on = b.map((x) => Math.round(x * onOverB));
  const mi = Array.from({ length: n }, (_, i) => 950 + (i % 2));
  const b2 = b.map((x, i) => x + (i % 2 ? 1 : -1));
  const onPeak = onPeakMiB * MiB;
  const miRss = miPeakMiB * MiB;
  const exp = CRITERIA.expectedSegments[scenario];
  const bSeg = exp ? exp.b : 100;
  const onSeg = exp ? exp.on : 90;
  const rows = [];
  for (let i = 0; i < n; i++) {
    rows.push(rec(scenario, 'sefer', i, b[i], onPeak, onPeak, bSeg, { ...OFF, seg_reserved_at_fill: bSeg }));
    rows.push(rec(scenario, 'sefer_b2', i, b2[i], onPeak, onPeak, bSeg, { ...OFF, seg_reserved_at_fill: bSeg }));
    rows.push(rec(scenario, 'sefer', i, on[i], onPeak, onPeak, onSeg, { ...ON, seg_reserved_at_fill: onSeg }));
    rows.push(rec(scenario, 'mi', i, mi[i], miRss, miRss, 0, { ...MI, seg_reserved_at_fill: 0 }));
  }
  return rows;
}
function allCells(opts = {}) {
  return [...CRITERIA.targets, ...CRITERIA.controls].flatMap((s) => goodCell(s, opts));
}

export function selftest() {
  assert.equal(median([1, 2, 3, 4]), 2.5);
  // Documented CLI exit codes: INVALID/INSUFFICIENT are nonzero, and valid
  // NO-GO has its own distinct nonzero code.
  assert.equal(EXIT_CODES.GO, 0);
  assert.equal(EXIT_CODES['NO-GO'], 1);
  assert.equal(EXIT_CODES.INVALID, 2);
  assert.equal(EXIT_CODES.INSUFFICIENT, 3);
  assert.equal(EXIT_CODES.USAGE, 64);
  assert.ok(EXIT_CODES['NO-GO'] !== 0 && EXIT_CODES.INVALID !== 0 && EXIT_CODES.INSUFFICIENT !== 0);
  assert.equal(
    new Set([EXIT_CODES.GO, EXIT_CODES['NO-GO'], EXIT_CODES.INVALID, EXIT_CODES.INSUFFICIENT]).size,
    4,
  );
  assert.equal(verdictExitCode('NO-GO'), EXIT_CODES['NO-GO']);
  assert.equal(verdictExitCode('INVALID'), EXIT_CODES.INVALID);
  assert.equal(verdictExitCode('INSUFFICIENT'), EXIT_CODES.INSUFFICIENT);
  assert.equal(verdictExitCode('GO'), EXIT_CODES.GO);
  assert.equal(median([3]), 3);
  assert.ok(t95(9) > 2.2 && t95(9) < 2.3);
  const pr = pairedRatio([101, 102, 103], [100, 100, 100]);
  assert.ok(pr.lo < pr.ratio && pr.ratio < pr.hi);
  assert.ok(Math.abs(pr.median - 1.02) < 1e-12);

  // All eight cells, all criteria pass -> GO.
  let rows = allCells();
  let r = reduceAll(rows);
  assert.equal(r.cells.find((c) => c.scenario === 'grow64').verdict, 'GO', JSON.stringify(r, null, 2));
  assert.equal(r.cells.find((c) => c.scenario === 'wild').verdict, 'GO');
  assert.equal(r.verdict, 'GO');

  // Missing a control -> INSUFFICIENT.
  rows = allCells().filter((x) => x.scenario !== 'phase');
  assert.equal(reduceAll(rows).verdict, 'INSUFFICIENT');

  // Activation mismatch -> INVALID.
  rows = allCells();
  rows.find((x) => x.arm === 'sefer' && x.compact_prefix.binary_mode === 'compact-on').compact_prefix = { ...ON, payload_start_bytes: 264 * 1024 };
  assert.equal(reduceAll(rows).verdict, 'INVALID');

  // Missing a required cell metric -> INVALID.
  rows = allCells();
  delete rows[0].seg_reserved;
  assert.equal(reduceAll(rows).verdict, 'INVALID');

  // Missing THP request field -> INVALID, but the per-arm metrics are still
  // printed (with explicit nulls) so the failing hand is visible.
  rows = allCells();
  delete rows[0].thp_res;
  assert.equal(reduceAll(rows).verdict, 'INVALID');
  const invalidText = format(reduceScenario(rows, 'grow64'));
  assert.ok(invalidText.includes('per-arm medians'), invalidText);
  assert.ok(invalidText.includes('thp_res=null'), invalidText);

  // Missing compact THP coverage -> INVALID.
  rows = allCells();
  delete rows[0].compact_prefix.thp;
  assert.equal(reduceAll(rows).verdict, 'INVALID');

  // THP applies=false must carry explicit nulls; numeric -> INVALID.
  rows = allCells();
  rows[0].compact_prefix.thp = { applies: false, after_segments: 1, hinted_small_segments: 0 };
  assert.equal(reduceAll(rows).verdict, 'INVALID');

  // A/A drift is DIAGNOSTIC ONLY: still GO.
  rows = allCells();
  for (const x of rows) if (x.arm === 'sefer_b2') x.ns_per_op *= 1.05;
  assert.equal(reduceAll(rows).verdict, 'GO');

  // A feature-on fallback binary must not be accepted as the compact arm.
  rows = allCells();
  rows.find((x) => x.arm === 'sefer' && x.scenario === 'grow64' && x.compact_prefix.binary_mode === 'compact-on').compact_prefix = { ...ON, binary_mode: 'compact-fallback' };
  assert.equal(reduceAll(rows).verdict, 'INVALID');

  // Paired workload mismatch -> INVALID, for every non-b arm.
  rows = allCells();
  rows.find((x) => x.scenario === 'grow64' && x.arm === 'sefer_b2' && x.rep === 0).ops += 1;
  assert.equal(reduceAll(rows).verdict, 'INVALID');
  rows = allCells();
  rows.find((x) => x.scenario === 'grow64' && x.arm === 'sefer' && x.compact_prefix.binary_mode === 'compact-on' && x.rep === 0).checksum += 1;
  assert.equal(reduceAll(rows).verdict, 'INVALID');
  rows = allCells();
  rows.find((x) => x.scenario === 'grow64' && x.arm === 'mi' && x.rep === 0).seed += 1;
  assert.equal(reduceAll(rows).verdict, 'INVALID');

  // Different workload across repetitions -> INVALID (fixed-workload design).
  rows = allCells();
  rows.find((x) => x.scenario === 'grow64' && x.arm === 'sefer' && x.rep === 1).checksum += 1;
  assert.equal(reduceAll(rows).verdict, 'INVALID');

  // Missing paired workload field -> INVALID.
  rows = allCells();
  delete rows.find((x) => x.scenario === 'grow64' && x.arm === 'sefer_b2' && x.rep === 0).ops;
  assert.equal(reduceAll(rows).verdict, 'INVALID');

  // Target model segment mismatch -> INVALID (fail closed).
  rows = allCells();
  rows.find((x) => x.arm === 'sefer' && x.scenario === 'grow64' && x.compact_prefix.binary_mode === 'compact-on').compact_prefix.seg_reserved_at_fill = 999;
  assert.equal(reduceAll(rows).verdict, 'INVALID');

  // b2 is the same baseline build/arm, so its segment expectation is b's.
  rows = allCells();
  rows.find((x) => x.arm === 'sefer_b2' && x.scenario === 'grow64').compact_prefix.seg_reserved_at_fill = 999;
  assert.equal(reduceAll(rows).verdict, 'INVALID');

  // Missing target model segment field -> INVALID (fail closed).
  rows = allCells();
  delete rows.find((x) => x.arm === 'sefer' && x.scenario === 'grow64' && x.compact_prefix.binary_mode === 'compact-on').compact_prefix.seg_reserved_at_fill;
  assert.equal(reduceAll(rows).verdict, 'INVALID');

  // Control segment count is diagnostic only: still GO.
  rows = allCells();
  for (const x of rows) if (x.scenario === 'large' && x.compact_prefix.binary_mode === 'compact-on') x.compact_prefix.seg_reserved_at_fill = 999;
  assert.equal(reduceAll(rows).verdict, 'GO');

  // Target memory breach (ratio > 1.10 AND delta > 64 MiB) -> NO-GO.
  rows = allCells({ onPeakMiB: 1024, miPeakMiB: 850 });
  assert.equal(reduceAll(rows).verdict, 'NO-GO');

  // Target ratio > 1.10 but delta <= 64 MiB: memory passes (both required).
  rows = allCells({ onPeakMiB: 300, miPeakMiB: 261 });
  assert.equal(reduceAll(rows).verdict, 'GO');

  // Target time upper > 1.0 -> NO-GO.
  rows = allCells({ onOverB: 1.02 });
  assert.equal(reduceAll(rows).verdict, 'NO-GO');

  // Control memory breach -> NO-GO.
  rows = allCells({ onPeakMiB: 1024, miPeakMiB: 850 });
  assert.equal(reduceAll(rows).cells.find((c) => c.scenario === 'wild').verdict, 'NO-GO');

  // Control time regression -> NO-GO.
  rows = allCells();
  for (const x of rows) {
    if (x.scenario === 'wild' && x.compact_prefix.binary_mode === 'compact-on')
      x.ns_per_op = Math.round(x.ns_per_op * 1.05 / 0.97);
  }
  assert.equal(reduceAll(rows).cells.find((c) => c.scenario === 'wild').verdict, 'NO-GO');

  // Truncated dataset across ALL EIGHT scenarios: drop rep 9 from every hand
  // of every scenario (9 complete reps everywhere). This must be INVALID, not
  // GO and not INSUFFICIENT. Negative control: the pre-fix >=2/equal-reps gate
  // would have accepted the same 9-rep dataset as a valid complete set, so the
  // new exact-10 check is what turns it red.
  rows = allCells().filter((x) => x.rep < CRITERIA.reps - 1);
  const legacy = reduceAll(rows, { requireExactReps: false });
  assert.equal(legacy.verdict, 'GO', 'actual reducer legacy mode accepts 9 complete repetitions');
  const truncated = reduceAll(rows);
  assert.equal(truncated.verdict, 'INVALID');
  assert.ok(truncated.cells.length === 8, 'all eight scenarios present in the truncated fixture');
  assert.ok(truncated.cells.every((c) => c.verdict === 'INVALID'), JSON.stringify(truncated.cells.map((c) => [c.scenario, c.verdict])));
  assert.ok(
    truncated.cells.every((c) =>
      c.violations.some((m) => m.includes(`expected exactly ${CRITERIA.reps} repetitions`)),
    ),
  );

  // A single missing rep in ONE arm of ONE scenario is also INVALID.
  rows = allCells().filter(
    (x) => !(x.scenario === 'grow64' && x.arm === 'sefer' && x.compact_prefix.binary_mode === 'compact-on' && x.rep === 4),
  );
  assert.equal(reduceAll(rows).verdict, 'INVALID');

  // An extra/mislabeled rep id cannot substitute for the exact 0..9 set.
  rows = allCells();
  const onRep9 = rows.find(
    (x) => x.scenario === 'grow64' && x.arm === 'sefer' && x.compact_prefix.binary_mode === 'compact-on' && x.rep === 9,
  );
  onRep9.rep = 10;
  assert.equal(reduceAll(rows).verdict, 'INVALID');

  // Missing scenario remains INSUFFICIENT; truncated present scenarios INVALID.
  rows = allCells().filter((x) => x.scenario !== 'phase');
  assert.equal(reduceAll(rows).verdict, 'INSUFFICIENT');

  // Invoke the actual CLI entrypoint in subprocesses against isolated files.
  // This verifies exit classification, not only the imported reducer API.
  const tempDir = mkdtempSync(join(tmpdir(), 'p504-reducer-selftest-'));
  try {
    const reducerPath = fileURLToPath(import.meta.url);
    const runCli = (name, data) => {
      const file = join(tempDir, name);
      writeFileSync(file, data.map((x) => JSON.stringify(x)).join('\n') + '\n');
      return spawnSync(process.execPath, [reducerPath, '--input', file], { encoding: 'utf8' });
    };
    const validCliRows = allCells();
    validCliRows[0].ns_per_op = 0;
    const zeroCli = runCli('zero.ndjson', validCliRows);
    assert.equal(zeroCli.status, EXIT_CODES.INVALID, zeroCli.stderr);
    assert.match(zeroCli.stdout, /OVERALL: INVALID/);

    const noGoCli = runCli('no-go.ndjson', allCells({ onOverB: 1.02 }));
    assert.equal(noGoCli.status, EXIT_CODES['NO-GO'], noGoCli.stderr);
    assert.match(noGoCli.stdout, /OVERALL: NO-GO/);

    const exceptionRows = allCells();
    const largeNs = exceptionRows.find((x) => x.scenario === 'grow64' && x.arm === 'sefer' && x.rep === 0 && x.compact_prefix.binary_mode === 'compact-on');
    largeNs.ns_per_op = 1e308;
    const tinyNs = exceptionRows.find((x) => x.scenario === 'grow64' && x.arm === 'sefer' && x.rep === 0 && x.compact_prefix.binary_mode === 'compact-off');
    tinyNs.ns_per_op = 1e-308;
    const exceptionCli = runCli('exception.ndjson', exceptionRows);
    assert.equal(exceptionCli.status, EXIT_CODES.INVALID, exceptionCli.stderr);
    assert.match(exceptionCli.stderr, /p504_reducer: INVALID:/);
  } finally {
    rmSync(tempDir, { recursive: true, force: true });
  }

  const text = format(reduceScenario(allCells(), 'grow64'));
  assert.ok(text.includes('per-arm medians') && text.includes('seg_reserved_at_fill'));
  assert.ok(text.includes('DIAGNOSTIC ONLY'));
  assert.ok(text.includes('#443 MODEL expectation'));
  console.log('p504 reducer selftest: ok (synthetic fixtures only; no slot dispatched, nothing measured)');
}

function main(argv) {
  try {
    if (argv.length === 1 && argv[0] === '--selftest') return selftest(), EXIT_CODES.GO;
    if (argv.length === 1 && argv[0] === '--criteria') {
      console.log(JSON.stringify(CRITERIA, null, 2));
      return EXIT_CODES.GO;
    }
    if (argv.length >= 2 && argv[0] === '--input') {
      const rows = argv
        .slice(1)
        .flatMap((file) => readFileSync(file, 'utf8').split(/\r?\n/).filter((l) => l.trim()))
        .map((l) => JSON.parse(l));
      const r = reduceAll(rows);
      for (const c of r.cells) console.log(format(c));
      console.log(`\nOVERALL: ${r.verdict}`);
      return verdictExitCode(r.verdict);
    }
    console.error(
      'usage: p504_reducer.mjs --selftest | --criteria | --input <ndjson> [<ndjson>...]\n' +
        'exit codes: 0 GO, 1 NO-GO (valid data), 2 INVALID, 3 INSUFFICIENT, 64 usage',
    );
    return EXIT_CODES.USAGE;
  } catch (err) {
    console.error(`p504_reducer: INVALID: ${err?.stack || err}`);
    return EXIT_CODES.INVALID;
  }
}

if (process.argv[1]?.endsWith('p504_reducer.mjs')) process.exit(main(process.argv.slice(2)));
