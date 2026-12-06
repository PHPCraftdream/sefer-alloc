#!/usr/bin/env node
// Task #307 pool-arms reducer. Modeled on docs/perf/p300/decomp_report.mjs.
// Cargo-free and git-free: reads only the supplied raw JSONL (the
// `.github/p307/run_one.py` stream) and prints raw-data-derived markdown
// tables; --csv writes the CSV form; --check verifies a report contains every
// generated table row verbatim and in order; --selftest builds synthetic
// temporary fixtures, runs the whole pipeline on them, and removes them.
// Never invokes cargo, product code or git.
//
// Paired statistics: for every (THP mode, scenario, metric, comparison arm)
// the per-repetition ratio of the comparison arm to the `def` arm in the same
// repetition, then the geometric mean over the 9 repetitions with a 95%
// Student-t interval on the log ratios (8 degrees of freedom). Metrics:
// process_cpu_s (wait4 utime+stime), judge_ns_per_op (judge JSON),
// minflt (wait4 minor faults), maxrss_kib (wait4 peak RSS).
//
// Decision rule (printed by every invocation, evaluated from raw data only):
// the retention lever F is SUPPORTED for a pool arm (`np`, or `hi` when the
// activation oracle fired) iff, for EVERY THP mode (`always` and `madvise`) in
// BOTH `phase` and `wild`, the 95% interval of process CPU and/or minor faults
// (arm/def) lies entirely below 1, and the arm's peak-RSS geometric mean does
// not exceed mimalloc's (its maxrss ratio vs def is <= the mi/def maxrss
// ratio). The verdict is reported explicitly per THP mode.
//
// The evidence pass always carries all three arms (def/np/hi, one single-shot
// row per scenario, 15 rows total) regardless of which arms the native run
// measured. The hi activation oracle — some hi evidence row with
// `p222_reuse_delta > 0` — must agree exactly with the presence of the native
// `hi` arm. When it did not fire, hi evidence rows are still validated and
// shown, but the higher-ceiling arm is reported explicitly as
// identical-to-default and NOT measured; no hi/def statistics are produced.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import url from 'node:url';
import zlib from 'node:zlib';

const SCENARIOS = ['phase', 'wild', 'grow1k', 'regrow', 'large'];
const THP_MODES = ['always', 'madvise'];
const BASE_ARM = 'def';
const POOL_ARMS = ['np', 'hi'];
const FIXED_ARMS = ['def', 'np', 'ctl', 'mi'];
const REPS = 9;
const METRICS = ['process_cpu_s', 'judge_ns_per_op', 'minflt', 'maxrss_kib'];
const COMPARATORS = ['np', 'hi', 'ctl', 'mi'];
const T95_DF8 = 2.306;
const F_SCENARIOS = ['phase', 'wild'];
const argv = process.argv.slice(2);
const arg = (name) => {
  const at = argv.indexOf(name);
  return at < 0 ? null : argv[at + 1];
};

function metricValue(r, metric) {
  switch (metric) {
    case 'process_cpu_s':
      return r.rusage.utime_s + r.rusage.stime_s;
    case 'judge_ns_per_op':
      return r.rec.ns_per_op;
    case 'minflt':
      return r.rusage.minflt;
    case 'maxrss_kib':
      return r.rusage.maxrss_kib;
    default:
      throw new Error(`unknown metric ${metric}`);
  }
}

function activeArms(records) {
  const seen = new Set(records.map((r) => r.arm));
  for (const r of records) {
    assert([...FIXED_ARMS, ...POOL_ARMS].includes(r.arm), `unexpected arm ${r.arm}`);
  }
  const high = seen.has('hi');
  const arms = high ? [...FIXED_ARMS, 'hi'] : FIXED_ARMS;
  return { arms, high };
}

function parseNative(text) {
  const records = text.split(/\r?\n/).filter(Boolean).map((line, i) => {
    try { return JSON.parse(line); } catch (error) { throw new Error(`native JSONL line ${i + 1}: ${error.message}`); }
  });
  assert(records.length > 0, 'no native records');
  const { arms, high } = activeArms(records);
  const expected = THP_MODES.length * REPS * SCENARIOS.length * arms.length;
  assert.equal(records.length, expected, `native row count (expected ${expected})`);
  const byKey = new Map();
  const keys = new Set();
  for (const r of records) {
    assert(THP_MODES.includes(r.thp_mode), `unexpected THP mode ${r.thp_mode}`);
    assert(SCENARIOS.includes(r.scenario), `unexpected native scenario ${r.scenario}`);
    assert(arms.includes(r.arm), `unexpected native arm ${r.arm}`);
    assert.equal(r.label, r.arm, 'logical label/arm');
    assert.equal(r.scale, 1, 'native scale');
    assert(Number.isInteger(r.rep) && r.rep >= 1 && r.rep <= REPS, 'native repetition');
    assert(Number.isInteger(r.position) && r.position >= 0 && r.position < arms.length, 'native arm position');
    assert.equal(r.seed, 1, 'native seed');
    const expectJudge = r.arm === 'mi' ? 'mi' : r.arm === 'np' || r.arm === 'hi' ? 'sefer_pool' : 'sefer';
    assert.equal(r.judge_arm, expectJudge, 'judge arm for logical arm');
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
    assert(Number.isFinite(r.rusage?.minflt) && r.rusage.minflt >= 0, 'wait4 minor faults');
    const key = `${r.thp_mode}|${r.scenario}|${r.rep}|${r.arm}`;
    assert(!keys.has(key), `duplicate native entry ${key}`);
    keys.add(key);
    byKey.set(key, r);
  }
  for (const mode of THP_MODES) for (const scenario of SCENARIOS) {
    const sums = new Set();
    const ops = new Set();
    for (let rep = 1; rep <= REPS; rep++) for (const arm of arms) {
      const r = byKey.get(`${mode}|${scenario}|${rep}|${arm}`);
      assert(r, `missing native entry ${mode}/${scenario}/rep${rep}/${arm}`);
      sums.add(String(r.rec.checksum));
      ops.add(String(r.rec.ops));
    }
    assert.equal(sums.size, 1, `${mode}/${scenario}: checksums differ across arms/repetitions`);
    assert.equal(ops.size, 1, `${mode}/${scenario}: operation counts differ across arms/repetitions`);
  }
  return { byKey, arms, high };
}

function parseEvidence(text) {
  const records = text.split(/\r?\n/).filter(Boolean).map((line, i) => {
    try { return JSON.parse(line); } catch (error) { throw new Error(`evidence JSONL line ${i + 1}: ${error.message}`); }
  });
  // The workflow always emits all three arms (def/np/hi), one single-shot row
  // per scenario — independent of which arms the native pass measured.
  const expectedArms = [BASE_ARM, ...POOL_ARMS];
  const expected = SCENARIOS.length * expectedArms.length;
  assert.equal(records.length, expected, `evidence row count (expected ${expected})`);
  const byKey = new Map();
  for (const r of records) {
    assert.equal(r.rep, 0, 'evidence rows are single-shot (rep 0)');
    assert(expectedArms.includes(r.label), `unexpected evidence arm ${r.label}`);
    assert.equal(r.rec?.scenario, r.scenario, 'evidence judge scenario');
    assert.equal(r.rec?.config_conflicts, 0, `config_conflicts must be 0 (${r.label}/${r.scenario})`);
    assert(Number.isInteger(r.rec?.p222_pool_res), `evidence pool_res integer (${r.label}/${r.scenario})`);
    assert(Number.isInteger(r.rec?.p222_adaptive_ceiling_resolved), `evidence adaptive ceiling integer (${r.label}/${r.scenario})`);
    assert(Number.isInteger(r.rec?.p222_reuse_delta) && r.rec.p222_reuse_delta >= 0, `evidence reuse delta nonnegative integer (${r.label}/${r.scenario})`);
    // The counters build always reports the seg-release oracle total for the
    // single-shot window; reject missing/invalid values outright.
    assert(
      Number.isFinite(r.rec?.p222_seg_released_delta) && r.rec.p222_seg_released_delta >= 0,
      `evidence seg_released_delta finite nonnegative (${r.label}/${r.scenario})`,
    );
    byKey.set(`${r.label}|${r.scenario}`, r);
  }
  for (const scenario of SCENARIOS) {
    const def = byKey.get(`def|${scenario}`);
    assert(def, `evidence missing def/${scenario}`);
    assert.equal(def.rec.p222_pool_res, 4, `def/${scenario}: resolved baseline pool cap must be 4`);
    assert.equal(def.rec.p222_adaptive_ceiling_resolved, 64, `def/${scenario}: resolved adaptive ceiling must be 64 (stock default)`);
    const np = byKey.get(`np|${scenario}`);
    assert(np, `evidence missing np/${scenario}`);
    assert.equal(np.rec.p222_pool_res, 0, `np/${scenario}: resolved pool cap must be 0`);
    assert.equal(np.rec.p222_adaptive_ceiling_resolved, 0, `np/${scenario}: resolved adaptive ceiling must be 0`);
    assert.equal(np.rec.p222_reuse_delta, 0, `np/${scenario}: no pool must not activate (reuse delta must be 0)`);
    // hi config values are validated whenever the workflow emitted hi rows,
    // independently of whether the activation oracle fired.
    const hi = byKey.get(`hi|${scenario}`);
    assert(hi, `evidence missing hi/${scenario}`);
    assert.equal(hi.rec.p222_pool_res, 256, `hi/${scenario}: resolved pool cap must be 256`);
    assert.equal(hi.rec.p222_adaptive_ceiling_resolved, 256, `hi/${scenario}: resolved adaptive ceiling must be 256`);
  }
  // Activation oracle (agrees with the workflow): hi is measured iff
  // `p222_reuse_delta > 0` fires in AT LEAST ONE evidence scenario.
  const high = SCENARIOS.some((scenario) => byKey.get(`hi|${scenario}`).rec.p222_reuse_delta > 0);
  return { byKey, high };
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
function nativeRatios(byKey, arms) {
  const rows = [];
  for (const mode of THP_MODES) for (const scenario of SCENARIOS) {
    for (const comparator of COMPARATORS) {
      if (!arms.includes(comparator)) continue;
      for (const metric of METRICS) {
        const ratios = [];
        for (let rep = 1; rep <= REPS; rep++) {
          const base = byKey.get(`${mode}|${scenario}|${rep}|${BASE_ARM}`);
          const arm = byKey.get(`${mode}|${scenario}|${rep}|${comparator}`);
          const numerator = metricValue(arm, metric);
          const denominator = metricValue(base, metric);
          assert(numerator > 0 && denominator > 0, `${mode}/${scenario}/rep${rep}/${metric}: zero sample`);
          ratios.push(numerator / denominator);
        }
        rows.push({ mode, scenario, comparator, metric, ...logRatioInterval(ratios), ratios });
      }
    }
  }
  return rows;
}

function buildOutput(parsed, evidence, native) {
  const { high } = parsed;
  const csv = [['section', 'thp_mode', 'scenario', 'comparison', 'metric', 'n', 'estimate', 'ci95_low', 'ci95_high', 'per_rep_ratios']];
  const md = ['## Native paired ratios (comparison/def; geometric mean, 95% Student-t interval on log ratios)', '',
    '| THP | scenario | ratio | metric | n | geometric mean | 95% interval |',
    '|---|---|---|---|---:|---:|---|'];
  const mdRows = [];
  const pushRow = (cells) => {
    md.push(cells);
    mdRows.push(cells);
  };
  for (const row of native) {
    const vals = [row.mode, row.scenario, `${row.comparator}/def`, row.metric, REPS,
      row.estimate.toPrecision(10), row.low.toPrecision(10), row.high.toPrecision(10), row.ratios.map((x) => x.toPrecision(10)).join(';')];
    csv.push(['native', ...vals]);
    pushRow(`| ${row.mode} | ${row.scenario} | ${row.comparator}/def | ${row.metric} | ${REPS} | ${row.estimate.toFixed(4)} | [${row.low.toFixed(4)}; ${row.high.toFixed(4)}] |`);
  }
  md.push('', '## Counters evidence (counters build, single shot per arm and scenario)', '',
    '| scenario | arm | pool_res | adaptive_ceiling_resolved | reuse_delta | seg_released_delta | config_conflicts |',
    '|---|---|---:|---:|---:|---:|---:|');
  for (const scenario of SCENARIOS) for (const arm of [BASE_ARM, ...POOL_ARMS]) {
    const r = evidence.get(`${arm}|${scenario}`);
    assert(r, `evidence row ${arm}/${scenario}`);
    const vals = [scenario, arm, r.rec.p222_pool_res, r.rec.p222_adaptive_ceiling_resolved,
      r.rec.p222_reuse_delta, r.rec.p222_seg_released_delta, r.rec.config_conflicts];
    csv.push(['evidence', 'counters-build', scenario, arm, 'pool_res/ceiling/reuse/seg_released_delta/config_conflicts', 1,
      vals.slice(2).join('/'), '', '', '']);
    pushRow(`| ${scenario} | ${arm} | ${r.rec.p222_pool_res} | ${r.rec.p222_adaptive_ceiling_resolved} | ${r.rec.p222_reuse_delta} | ${r.rec.p222_seg_released_delta} | ${r.rec.config_conflicts} |`);
  }
  const verdicts = [];
  for (const comparator of ['np', 'hi']) {
    if (!parsed.arms.includes(comparator)) {
      if (comparator === 'hi') {
        verdicts.push('hi/def: NOT MEASURED — the activation oracle (p222_reuse_delta > 0) did not fire in the counters evidence pass; the higher-ceiling arm is labeled identical-to-default and is not presented as a measured comparison.');
        continue;
      }
      continue;
    }
    const perMode = THP_MODES.map((mode) => {
      const perScenario = F_SCENARIOS.map((scenario) => {
        const cpu = native.find((row) => row.mode === mode && row.comparator === comparator && row.metric === 'process_cpu_s' && row.scenario === scenario);
        const faults = native.find((row) => row.mode === mode && row.comparator === comparator && row.metric === 'minflt' && row.scenario === scenario);
        const mi = native.find((row) => row.mode === mode && row.comparator === 'mi' && row.metric === 'maxrss_kib' && row.scenario === scenario);
        const armRss = native.find((row) => row.mode === mode && row.comparator === comparator && row.metric === 'maxrss_kib' && row.scenario === scenario);
        assert(cpu && faults && mi && armRss, `missing ratio rows for ${mode}/${comparator}/${scenario}`);
        const significant = (interval) => interval.high < 1;
        const rssOk = armRss.estimate <= mi.estimate;
        const verdict = (significant(cpu) || significant(faults)) && rssOk;
        return { scenario, verdict, cpu, faults, rssOk, armRss, mi };
      });
      return { mode, perScenario, supported: perScenario.every((s) => s.verdict) };
    });
    const supported = perMode.every((m) => m.supported);
    verdicts.push(`F criterion for ${comparator}/def: ${supported ? 'SUPPORTED' : 'NOT SUPPORTED'} — ` +
      perMode.map((m) => `[thp=${m.mode}] ` +
        m.perScenario.map((s) => `${s.scenario}: cpu [${s.cpu.low.toFixed(4)}; ${s.cpu.high.toFixed(4)}], ` +
          `minflt [${s.faults.low.toFixed(4)}; ${s.faults.high.toFixed(4)}], ` +
          `maxrss arm ${s.armRss.estimate.toFixed(4)} vs mi ${s.mi.estimate.toFixed(4)} (arm <= mi: ${s.rssOk}) => ${s.verdict ? 'significant improvement without exceeding mimalloc RSS' : 'not supported'}`).join('; ')).join(' | '));
  }
  md.push('', '## Decision rule', '', `F is supported iff, for EVERY THP mode (${THP_MODES.join(', ')}) in BOTH \`phase\` and \`wild\`, process CPU and/or minor faults (arm/def) have a 95% interval entirely below 1, with the arm peak RSS no higher than mimalloc's. The verdict below is reported explicitly per THP mode.`, '');
  for (const v of verdicts) {
    md.push(`- ${v}`, '');
    csv.push(['verdict', '', '', '', '', '', v, '', '', '']);
  }
  return { csvText: `${csv.map((row) => row.map(csvQuote)).map((row) => row.join(',')).join('\n')}\n`, mdText: `${md.join('\n')}\n`, mdRows };
}

function csvQuote(value) {
  const s = String(value);
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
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

function reduce(nativeText, evidenceText) {
  const parsed = parseNative(nativeText);
  const evidence = parseEvidence(evidenceText);
  // The hi native arm must be present iff the evidence activation oracle
  // (some hi row with reuse delta > 0) fired.
  assert.equal(parsed.high, evidence.high,
    'hi native arm presence must match the evidence activation oracle (p222_reuse_delta > 0 in some scenario)');
  const native = nativeRatios(parsed.byKey, parsed.arms);
  return buildOutput(parsed, evidence.byKey, native);
}

function syntheticFixture(root, high) {
  const arms = high ? [...FIXED_ARMS, 'hi'] : FIXED_ARMS;
  const nativeLines = [];
  for (const mode of THP_MODES) for (const scenario of SCENARIOS) {
    for (let rep = 1; rep <= REPS; rep++) for (let pos = 0; pos < arms.length; pos++) {
      const arm = arms[(rep - 1 + SCENARIOS.indexOf(scenario) + pos) % arms.length];
      const factor = arm === 'np' ? 0.9 : arm === 'hi' ? 0.85 : arm === 'ctl' ? 1.01 : arm === 'mi' ? 0.95 : 1;
      const noise = 1 + rep * 0.0005;
      const judgeArm = arm === 'mi' ? 'mi' : arm === 'np' || arm === 'hi' ? 'sefer_pool' : 'sefer';
      const ops = 100000 + SCENARIOS.indexOf(scenario);
      nativeLines.push(JSON.stringify({
        rep, position: pos, label: arm, arm, judge_arm: judgeArm, scenario,
        seed: 1, scale: 1, thp_mode: mode, wall_s: 0.01,
        rusage: { utime_s: (0.1 + SCENARIOS.indexOf(scenario) / 100) * factor * noise, stime_s: 0.01 * factor * noise,
          maxrss_kib: arm === 'mi' ? 800 : arm === 'np' || arm === 'hi' ? 900 : 1000,
          minflt: Math.max(1, Math.round(5000 * factor)), majflt: 0, nvcsw: 0, nivcsw: 0 },
        rec: { scenario, arm: judgeArm, seed: 1, scale: 1, ops, ns_per_op: 10 * factor * noise,
          checksum: `sum-${mode}-${scenario}` },
      }));
    }
  }
  const evidenceLines = [];
  // The workflow always emits all 15 evidence rows (def/np/hi per scenario).
  // When `high` is false the hi activation oracle must not fire (all reuse
  // deltas 0); when true, only SOME scenarios fire (here: phase only) to
  // exercise the "some but not every" oracle semantics.
  const evArms = (scenario) => [['def', 4, 64, 3], ['np', 0, 0, 0], ['hi', 256, 256, high && scenario === SCENARIOS[0] ? 7 : 0]];
  for (const scenario of SCENARIOS) for (const [arm, poolRes, ceiling, reuse] of evArms(scenario)) {
    evidenceLines.push(JSON.stringify({
      rep: 0, position: 0, label: arm, arm,
      judge_arm: arm === 'def' ? 'sefer' : 'sefer_pool', scenario, seed: 1, scale: 1,
      thp_mode: 'static', wall_s: 0.01,
      rusage: { utime_s: 0.1, stime_s: 0.01, maxrss_kib: 1000, minflt: 1, majflt: 0, nvcsw: 0, nivcsw: 0 },
      rec: { scenario, arm: evidenceArmsJudge(arm), seed: 1, scale: 1, ops: 4567, ns_per_op: 10,
        checksum: `ev-${scenario}`, config_conflicts: 0, p222_pool_res: poolRes,
        p222_adaptive_ceiling_resolved: ceiling, p222_reuse_delta: reuse,
        p222_seg_released_delta: 5 },
    }));
  }
  return { nativeText: `${nativeLines.join('\n')}\n`, evidenceText: `${evidenceLines.join('\n')}\n` };
}
function evidenceArmsJudge(arm) {
  return arm === 'def' ? 'sefer' : 'sefer_pool';
}

function selftest() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'p307-reducer-selftest-'));
  try {
    // Active high: evidence fires the oracle in SOME (not every) scenario and
    // the native run includes the hi arm.
    const withHigh = syntheticFixture(root, true);
    const outHigh = reduce(withHigh.nativeText, withHigh.evidenceText);
    assert(outHigh.mdText.includes('| always | phase | np/def | process_cpu_s |'), 'np/def process CPU rows present');
    assert(outHigh.mdText.includes('SUPPORTED') || outHigh.mdText.includes('NOT SUPPORTED'), 'verdict section present');
    assert(outHigh.mdText.includes('F criterion for np/def'), 'np verdict present');
    assert(outHigh.mdText.includes('F criterion for hi/def'), 'hi verdict present when measured');
    assert(outHigh.mdText.includes('[thp=always]') && outHigh.mdText.includes('[thp=madvise]'), 'verdicts are explicit per THP mode');
    const parsed = parseNative(withHigh.nativeText);
    assert.equal(parsed.arms.length, 5, 'hi arm activates the 5-arm grid');
    const parsedEvidence = parseEvidence(withHigh.evidenceText);
    assert.equal(parsedEvidence.high, true, 'evidence oracle fires with some (not every) scenario reuse > 0');
    const checkPath = path.join(root, 'report.md');
    const report = `P307 synthetic report\n\n${outHigh.mdText}`;
    fs.writeFileSync(checkPath, report);
    assert.equal(checkReport(report, outHigh.mdRows), outHigh.mdRows.length, '--check rows all found');

    // Inactive high: native run omits hi, but the workflow still emits all 15
    // evidence rows with hi reuse delta 0 everywhere; hi is allowed as evidence
    // yet reported identical-to-default / NOT MEASURED with no hi statistics.
    const withoutHigh = syntheticFixture(root, false);
    assert.equal(parseEvidence(withoutHigh.evidenceText).high, false, 'evidence oracle does not fire when inactive');
    const outLow = reduce(withoutHigh.nativeText, withoutHigh.evidenceText);
    assert(outLow.mdText.includes('| phase | hi | 256 | 256 | 0 |'), 'hi evidence rows shown even when inactive');
    assert(!outLow.mdText.includes('F criterion for hi/def'), 'no hi statistics when not measured');
    assert(outLow.mdText.includes('hi/def: NOT MEASURED'), 'explicit identical-to-default label when not measured');
    const bad = withoutHigh.nativeText.replace('"scale":1', '"scale":0.25');
    assert.throws(() => parseNative(bad), /native scale/);
    const badChecksum = withoutHigh.nativeText.replace(/"checksum":"sum-always-phase"/, '"checksum":"tampered"');
    assert.throws(() => parseNative(badChecksum), /checksums differ/);
    const badNp = withoutHigh.evidenceText.replace(/"p222_reuse_delta":0/, '"p222_reuse_delta":3');
    assert.throws(() => reduce(withoutHigh.nativeText, badNp), /must not activate/);
    const badConflict = withoutHigh.evidenceText.replace('"config_conflicts":0', '"config_conflicts":2');
    assert.throws(() => parseEvidence(badConflict), /config_conflicts must be 0/);
    const badHiConfig = withoutHigh.evidenceText.replace('"p222_pool_res":256', '"p222_pool_res":128');
    assert.throws(() => parseEvidence(badHiConfig), /resolved pool cap must be 256/);
    const badReleased = withoutHigh.evidenceText.replace('"p222_seg_released_delta":5', '"p222_seg_released_delta":-1');
    assert.throws(() => parseEvidence(badReleased), /seg_released_delta finite nonnegative/);
    const noReleased = withoutHigh.evidenceText.replace(',"p222_seg_released_delta":5', '');
    assert.throws(() => parseEvidence(noReleased), /seg_released_delta finite nonnegative/);
    const nanReleased = withoutHigh.evidenceText.replace('"p222_seg_released_delta":5', '"p222_seg_released_delta":"many"');
    assert.throws(() => parseEvidence(nanReleased), /seg_released_delta finite nonnegative/);
    const missingHiRows = withoutHigh.evidenceText.split('\n').filter((l) => l && !l.includes('"label":"hi"')).join('\n') + '\n';
    assert.throws(() => parseEvidence(missingHiRows), /evidence row count/);
    // Activation/native mismatch in both directions.
    assert.throws(() => reduce(withoutHigh.nativeText, withHigh.evidenceText), /activation oracle/);
    assert.throws(() => reduce(withHigh.nativeText, withoutHigh.evidenceText), /activation oracle/);
    console.log(`ok: synthetic fixture (${parsed.byKey.size} native rows, ${parsed.arms.length} arms, ` +
      `${SCENARIOS.length * 3} evidence rows in both active/inactive passes, checksums/ops, config/pool/activation oracles, seg_released_delta oracle, ` +
      'inactive-high 15-row evidence, some-but-not-every activation, per-THP-mode verdicts, ' +
      'log-t intervals, identical-to-default labeling, report --check)');
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

if (argv.includes('--selftest')) {
  selftest();
} else {
  const here = path.dirname(url.fileURLToPath(import.meta.url));
  const nativePath = arg('--native');
  const evidencePath = arg('--evidence');
  const csvPath = arg('--csv');
  const checkPath = arg('--check');
  assert(nativePath && evidencePath, 'usage: node decomp_report.mjs --native <raw.jsonl[.gz]> --evidence <evidence.jsonl[.gz]> [--csv <out.csv>] [--check <report.md>]');
  const read = (p) => (p.endsWith('.gz') ? zlib.gunzipSync(fs.readFileSync(p)).toString('utf8') : fs.readFileSync(p, 'utf8'));
  const output = reduce(read(nativePath), read(evidencePath));
  if (csvPath) fs.writeFileSync(csvPath, output.csvText);
  if (checkPath) {
    const count = checkReport(fs.readFileSync(checkPath, 'utf8'), output.mdRows);
    console.log(`ok: ${count} raw-derived table rows found verbatim and in order in ${checkPath}`);
  } else {
    process.stdout.write(output.mdText);
  }
}
