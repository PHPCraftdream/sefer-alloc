// P217: derives every table of docs/perf/P217_ADAPTIVE_PROMOTION.md and its summary CSV from the raw
// files in docs/perf/p217/. Usage: node scripts/p217_report.mjs [--csv <path>]
// Estimator (LM-1 / WILD-1 method): per block the minimum over repeats of ns_per_op per arm, the
// per-block ln ratio, exp of the mean with a 95 % t interval over blocks. Buckets: per block and arm the
// repeat with the smallest wall time, mean difference sefer - mi in ms with a 95 % t interval.
//
// Verdict classes (measure-honesty fix): WIN/LOSS only when the ENTIRE 95 % CI establishes direction
// (hi < 1 / lo > 1); otherwise DIFFERENCE NOT ESTABLISHED — a CI merely containing 1 is never "PARITY".
// EQUIVALENT requires the whole interval inside a practical equivalence band chosen BEFORE seeing data
// (optional `band` argument; no band is selected for P217, so EQUIVALENT is never claimed here).
//
// Validation (finding 1, review #17 §4): the A/B reducer derives the expected plan independently of
// the input — the FIXED experiment invocation (12 blocks × the experiment's 4 scenarios × 3 arms ×
// 3 repeats = 432 rows), never identity.json — and rejects duplicate rep keys, missing/extra cells,
// unknown scenarios/arms/blocks, non-finite or non-positive timings, checksum/ops mismatches across
// arms, any base/x row with a config conflict, and identity.json metadata disagreeing with the fixed
// plan.
// The MT parser checks the FULL expected cell registry (2 workloads × T=1/2/4) in EVERY run, not merely
// cells it happens to encounter: each run holds every cell exactly once with finite positive
// throughput (pattern: scripts/bench-table-paired.mjs:90-119).
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';

const DIR = 'docs/perf/p217';
const T975 = { 11: 2.201 };
// Experiment definition (docs/perf/p217/run_ab.mjs + report §5 invocation:
// `run_ab.mjs --blocks 12 --repeats 3 --scenarios large,wild,regrow,growmix`, arms base/x/mi,
// one process per (block, scenario, arm, rep), seed and scale fixed to 1). The expected plan is FIXED
// HERE — blocks and repeats come from this invocation, never from identity.json or the archive;
// identity.json blocks/repeats (when present) are merely cross-checked against these constants.
export const AB_BLOCKS = 12;
export const AB_REPEATS = 3;
export const AB_SCENARIOS = ['large', 'wild', 'regrow', 'growmix'];
// Display/CSV order kept as the committed report's table order (same set, different presentation).
export const AB_DISPLAY = ['growmix', 'regrow', 'large', 'wild'];
export const AB_ARMS = ['base', 'x', 'mi'];
// MT experiment definition (examples/malloc_macro.rs cells recorded in mt_raw.txt):
export const MT_WORKLOADS = ['larson', 'mstress'];
export const MT_THREADS = [1, 2, 4];
// Expected full A/B row count, from the fixed plan only.
export const AB_EXPECTED_ROWS = AB_BLOCKS * AB_SCENARIOS.length * AB_ARMS.length * AB_REPEATS;

const read = (f) => fs.readFileSync(path.join(DIR_RUNTIME, f), 'utf8').trim().split(/\r?\n/);
let DIR_RUNTIME = DIR; // overridable so tests can point at a fixture dir
const jsonl = (f) => read(f).map((l) => JSON.parse(l));
const mean = (v) => v.reduce((a, b) => a + b, 0) / v.length;
const tci = (v) => {
  const n = v.length, m = mean(v), t = T975[n - 1];
  assert.ok(t, `no t quantile for n=${n}`);
  const h = t * Math.sqrt(v.reduce((a, b) => a + (b - m) ** 2, 0) / (n - 1)) / Math.sqrt(n);
  return { m, lo: m - h, hi: m + h };
};
const ratio = (logs) => { const c = tci(logs); return { r: Math.exp(c.m), lo: Math.exp(c.lo), hi: Math.exp(c.hi), n: logs.length }; };
const med = (a) => { const s = [...a].sort((x, y) => x - y), n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };
const f3 = (v) => v.toFixed(3);
const fr = (x) => `${f3(x.r)} (${f3(x.lo)}–${f3(x.hi)})`;
export const classify = (x, band = null) => {
  if (x.hi < 1) return 'WIN';
  if (x.lo > 1) return 'LOSS';
  if (band && x.lo >= band.lo && x.hi <= band.hi) return 'EQUIVALENT';
  return 'DIFFERENCE NOT ESTABLISHED';
};
const mib = (b) => (b / 1048576).toFixed(0);
const posFinite = (x) => Number.isFinite(x) && x > 0;

// Per-scenario paired ln ratios of arm a over arm b; asserts repeats and equal op sequences.
function paired(recs, sc, a, b, repeats) {
  const blocks = [...new Set(recs.filter((x) => x.r.scenario === sc).map((x) => x.block))].sort((p, q) => p - q);
  return blocks.map((blk) => {
    const by = (arm) => recs.filter((x) => x.block === blk && x.arm === arm && x.r.scenario === sc);
    const A = by(a), B = by(b);
    assert.equal(A.length, repeats, `${sc}/${blk}/${a}: repeats`);
    assert.equal(B.length, repeats, `${sc}/${blk}/${b}: repeats`);
    assert.equal(new Set([...A, ...B].map((x) => x.r.checksum)).size, 1, `${sc}/${blk}: same op sequence`);
    const mn = (R) => Math.min(...R.map((x) => x.r.ns_per_op));
    return Math.log(mn(A) / mn(B));
  });
}

// Validate the A/B archive against the independently derived expected plan and return the rows.
export function loadAb(dir) {
  const saved = DIR_RUNTIME;
  DIR_RUNTIME = dir;
  try {
    const id = JSON.parse(fs.readFileSync(path.join(dir, 'identity.json'), 'utf8'));
    // The plan is fixed by the runner invocation; identity metadata may only CONFIRM it, never
    // redefine it (a wrong archive whose identity counts were edited to match stays rejected).
    if ('blocks' in id && id.blocks !== AB_BLOCKS) {
      throw new Error(`ab: identity.json blocks=${id.blocks}, want the fixed ${AB_BLOCKS}`);
    }
    if ('repeats' in id && id.repeats !== AB_REPEATS) {
      throw new Error(`ab: identity.json repeats=${id.repeats}, want the fixed ${AB_REPEATS}`);
    }
    const blocks = AB_BLOCKS, reps = AB_REPEATS;
    const rows = jsonl('ab_raw.jsonl');
    const seen = new Set();
    for (const x of rows) {
      const where = `ab: block=${x.block} rep=${x.rep} arm=${x.arm} scenario=${x.r?.scenario}`;
      if (!AB_SCENARIOS.includes(x.r?.scenario)) throw new Error(`${where}: unknown scenario`);
      if (!AB_ARMS.includes(x.arm)) throw new Error(`${where}: unknown arm`);
      if (!Number.isInteger(x.block) || x.block < 0 || x.block >= blocks) throw new Error(`${where}: block out of plan`);
      if (!Number.isInteger(x.rep) || x.rep < 0 || x.rep >= reps) throw new Error(`${where}: rep out of plan`);
      if (x.r.arm !== (x.arm === 'mi' ? 'mi' : 'sefer')) throw new Error(`${where}: inner r.arm does not match the outer arm`);
      if (x.r.seed !== 1 || x.r.scale !== 1) throw new Error(`${where}: seed/scale differ from the runner invocation (1/1)`);
      for (const k of ['ns_per_op', 'ops']) if (!posFinite(x.r[k])) throw new Error(`${where}: ${k} must be finite and positive (got ${x.r[k]})`);
      for (const k of ['peak_rss', 'end_rss']) if (!Number.isFinite(x.r[k])) throw new Error(`${where}: ${k} must be finite (got ${x.r[k]})`);
      if (!Number.isFinite(x.r.checksum)) throw new Error(`${where}: checksum must be finite`);
      if ((x.arm === 'base' || x.arm === 'x') && x.r.config_conflicts !== 0) {
        throw new Error(`${where}: config_conflicts=${x.r.config_conflicts}, want 0 for the ${x.arm} arm`);
      }
      const key = `${x.block}/${x.r.scenario}/${x.arm}/${x.rep}`;
      if (seen.has(key)) throw new Error(`ab: duplicate rep key ${key}`);
      seen.add(key);
    }
    const want = AB_EXPECTED_ROWS;
    if (seen.size !== want) {
      throw new Error(`ab: ${seen.size} distinct cells, want ${want} (${AB_BLOCKS} blocks × ${AB_SCENARIOS.length} scenarios × ${AB_ARMS.length} arms × ${AB_REPEATS} reps)`);
    }
    for (let b = 0; b < blocks; b++) {
      for (const sc of AB_SCENARIOS) {
        const g = rows.filter((x) => x.block === b && x.r.scenario === sc);
        if (new Set(g.map((x) => x.r.checksum)).size !== 1) throw new Error(`ab: ${sc}/block ${b}: checksum mismatch across arms`);
        if (new Set(g.map((x) => x.r.ops)).size !== 1) throw new Error(`ab: ${sc}/block ${b}: ops mismatch across arms`);
      }
    }
    return rows;
  } finally {
    DIR_RUNTIME = saved;
  }
}

// Parse and validate the MT archive RUN BY RUN against the full expected cell registry: every run
// must hold every (workload, T) cell exactly once, with finite positive throughput in all three
// columns; a cell duplicated in one run and absent from another cannot cancel out.
export function loadMt(dir) {
  const saved = DIR_RUNTIME;
  DIR_RUNTIME = dir;
  try {
    const registry = MT_WORKLOADS.flatMap((w) => MT_THREADS.map((t) => `${w} T=${t}`));
    const num = '(\\d+(?:\\.\\d+)?)';
    const rowRe = new RegExp(`^\\s+(\\d+)\\s+${num} M\\s+${num} M\\s+${num} M\\s*$`);
    const runList = [];
    let run = null, wl = null;
    for (const l of read('mt_raw.txt')) {
      let m;
      if (/^== run \d/.test(l)) { run = new Map(); runList.push(run); wl = null; continue; }
      if ((m = l.match(/workload: (\w+)/))) { wl = m[1]; continue; }
      if (wl === null || !/^\s+\d+\s/.test(l)) continue;
      const where = `mt: run ${runList.length}`;
      if (!run) throw new Error(`${where}: throughput row before the first run header: ${l.trim()}`);
      if (!(m = l.match(rowRe))) throw new Error(`${where}: malformed throughput row: ${l.trim()}`);
      const key = `${wl} T=${m[1]}`;
      if (run.has(key)) throw new Error(`${where}: duplicate cell ${key}`);
      const v = [m[2], m[3], m[4]].map(Number);
      if (!v.every(posFinite)) throw new Error(`${where}: ${key}: throughput must be finite and positive (got ${l.trim()})`);
      run.set(key, { sefer: v[0], mi: v[1] });
    }
    if (runList.length <= 0) throw new Error('mt: no runs present');
    const cells = {};
    runList.forEach((r, i) => {
      for (const k of r.keys()) {
        if (!registry.includes(k)) throw new Error(`mt: run ${i + 1}: unexpected cell ${k} (not in the expected registry)`);
      }
      for (const k of registry) {
        if (!r.has(k)) throw new Error(`mt: run ${i + 1}: missing cell ${k}`);
      }
    });
    for (const k of registry) {
      cells[k] = { sefer: runList.map((r) => r.get(k).sefer), mi: runList.map((r) => r.get(k).mi) };
    }
    return { cells, runs: runList.length };
  } finally {
    DIR_RUNTIME = saved;
  }
}

export function main({ dir = DIR, csvPath = null, log = console.log } = {}) {
  DIR_RUNTIME = dir;
  const csv = [['section', 'scenario_or_cell', 'metric', 'value', 'ci_lo', 'ci_hi', 'n']];
  const row = (...a) => csv.push(a.map(String));

  // 1. LM-1 loss map on main (sefer vs mi, same binary).
  const lm = jsonl('lm1_judge_raw.jsonl');
  const SCEN = ['grow64', 'grow1k', 'regrow', 'growmix', 'wild', 'phase', 'large'];
  log('### 1. Loss map on main (`g1_wild_judge`, sefer/mi)\n');
  log('| scenario | blocks | sefer/mi (95 % CI) | class | peak RSS MiB sefer/mi | end RSS MiB sefer/mi |');
  log('|---|---:|---|---|---|---|');
  const lmRes = {};
  for (const sc of SCEN) {
    const x = ratio(paired(lm, sc, 'sefer', 'mi', 3));
    lmRes[sc] = x;
    const rss = (arm, k) => mib(med(lm.filter((y) => y.arm === arm && y.r.scenario === sc).map((y) => y.r[k])));
    log(`| ${sc} | ${x.n} | ${fr(x)} | ${classify(x)} | ${rss('sefer', 'peak_rss')}/${rss('mi', 'peak_rss')} | ${rss('sefer', 'end_rss')}/${rss('mi', 'end_rss')} |`);
    row('lm1', sc, 'sefer_over_mi', f3(x.r), f3(x.lo), f3(x.hi), x.n);
  }

  // 2. MT (malloc_macro, 6 runs, median throughput) — full-cell-registry validation.
  const { cells, runs } = loadMt(dir);
  log(`\n### 2. Multi-thread (\`malloc_macro\`, ${runs} runs, medians)\n`);
  log('Legacy worker-window throughput: a block handed to another thread is counted at the sender and again at the receiver only when the receiver drained it inside the worker window; a receipt after join is outside numerator and elapsed time. It is not one alloc+free pair per op.\n');
  log('| cell | sefer Mops | mi Mops | sefer/mi time |');
  log('|---|---:|---:|---:|');
  for (const [key, c] of Object.entries(cells)) {
    const t = med(c.mi) / med(c.sefer);
    log(`| ${key} | ${med(c.sefer).toFixed(2)} | ${med(c.mi).toFixed(2)} | ${f3(t)} |`);
    row('mt', key, 'sefer_over_mi_time', f3(t), '', '', runs);
  }

  // 3. Bucket profile (WJ_PROF=1).
  const pr = jsonl('prof_raw.jsonl');
  const BUCKETS = ['burst_alloc', 'burst_free', 'large_alloc', 'large_free', 'large_realloc', 'small_realloc', 'teardown'];
  log('\n### 3. Where the time goes (`WJ_PROF=1`, sefer − mi, ms)\n');
  for (const sc of [...new Set(pr.map((x) => x.r.scenario))]) {
    const blocks = [...new Set(pr.filter((x) => x.r.scenario === sc).map((x) => x.block))];
    const pick = (b, arm) => pr.filter((x) => x.block === b && x.arm === arm && x.r.scenario === sc).sort((p, q) => p.r.wall_ns - q.r.wall_ns)[0].r;
    const d = {}; const add = (k, v) => (d[k] ??= []).push(v);
    for (const b of blocks) {
      const S = pick(b, 'sefer'), M = pick(b, 'mi');
      assert.equal(S.checksum, M.checksum, `${sc}/${b}: same op sequence`);
      let rs = S.wall_ns, rm = M.wall_ns;
      for (const k of BUCKETS) {
        const s = S.prof[k] ? S.prof[k][0] : 0, m = M.prof[k] ? M.prof[k][0] : 0;
        rs -= s; rm -= m;
        add(k, (s - m) / 1e6); add(`${k}:s`, s / 1e6); add(`${k}:m`, m / 1e6);
      }
      add('rest', (rs - rm) / 1e6); add('rest:s', rs / 1e6); add('rest:m', rm / 1e6);
      add('wall', (S.wall_ns - M.wall_ns) / 1e6); add('wall:s', S.wall_ns / 1e6); add('wall:m', M.wall_ns / 1e6);
      add('kernel', S.kernel_ms - M.kernel_ms);
    }
    // The buckets and the rest partition the wall time.
    const sumDiff = [...BUCKETS, 'rest'].reduce((a, k) => a + mean(d[k]), 0);
    assert.ok(Math.abs(sumDiff - mean(d.wall)) < 1e-6, `${sc}: buckets + rest = wall`);
    log(`**${sc}** (${blocks.length} blocks; kernel-time difference ${mean(d.kernel).toFixed(1)} ms)\n`);
    log('| bucket | sefer ms | mi ms | diff ms (95 % CI) |');
    log('|---|---:|---:|---|');
    for (const k of [...BUCKETS, 'rest', 'wall']) {
      const c = tci(d[k]);
      if (k !== 'wall' && k !== 'rest' && Math.abs(c.m) < 0.05 && med(d[`${k}:s`]) < 0.05) continue;
      log(`| ${k} | ${med(d[`${k}:s`]).toFixed(1)} | ${med(d[`${k}:m`]).toFixed(1)} | ${c.m.toFixed(1)} (${c.lo.toFixed(1)}..${c.hi.toFixed(1)}) |`);
      row('buckets', sc, `${k}_diff_ms`, c.m.toFixed(1), c.lo.toFixed(1), c.hi.toFixed(1), blocks.length);
    }
    row('buckets', sc, 'kernel_diff_ms', mean(d.kernel).toFixed(1), '', '', blocks.length);
    log('');
  }

  // 4. A/B: base (production internals) vs x (+ large-cache-adaptive), mi arm from the base binary.
  const ab = loadAb(dir);
  log('### 4. A/B: `large-cache-adaptive` (x) against `production` (base) and mimalloc\n');
  log('| scenario | x/base | base/mi | x/mi | seg_released base/x (median) | peak RSS MiB base/x/mi | end RSS MiB base/x/mi |');
  log('|---|---|---|---|---|---|---|');
  assert.deepEqual([...AB_DISPLAY].sort(), [...AB_SCENARIOS].sort(), 'display order covers exactly the plan scenarios');
  for (const sc of AB_DISPLAY) {
    const xb = ratio(paired(ab, sc, 'x', 'base', AB_REPEATS)), bm = ratio(paired(ab, sc, 'base', 'mi', AB_REPEATS)), xm = ratio(paired(ab, sc, 'x', 'mi', AB_REPEATS));
    // ln(x/mi) = ln(x/base) + ln(base/mi) per block, so the means add up.
    assert.ok(Math.abs(Math.log(xm.r) - Math.log(xb.r) - Math.log(bm.r)) < 1e-9, `${sc}: ratio chain`);
    const m = (arm, k) => med(ab.filter((y) => y.arm === arm && y.r.scenario === sc).map((y) => y.r[k]));
    log(`| ${sc} | ${fr(xb)} | ${fr(bm)} | ${fr(xm)} | ${m('base', 'seg_released')}/${m('x', 'seg_released')} | ${mib(m('base', 'peak_rss'))}/${mib(m('x', 'peak_rss'))}/${mib(m('mi', 'peak_rss'))} | ${mib(m('base', 'end_rss'))}/${mib(m('x', 'end_rss'))}/${mib(m('mi', 'end_rss'))} |`);
    row('ab', sc, 'x_over_base', f3(xb.r), f3(xb.lo), f3(xb.hi), xb.n);
    row('ab', sc, 'base_over_mi', f3(bm.r), f3(bm.lo), f3(bm.hi), bm.n);
    row('ab', sc, 'x_over_mi', f3(xm.r), f3(xm.lo), f3(xm.hi), xm.n);
    row('ab', sc, 'seg_released_base', m('base', 'seg_released'), '', '', '');
    row('ab', sc, 'seg_released_x', m('x', 'seg_released'), '', '', '');
    row('ab', sc, 'peak_rss_mib_base', mib(m('base', 'peak_rss')), '', '', '');
    row('ab', sc, 'peak_rss_mib_x', mib(m('x', 'peak_rss')), '', '', '');
  }

  const id = JSON.parse(fs.readFileSync(path.join(dir, 'identity.json'), 'utf8'));
  assert.match(id.commit_sha, /^[0-9a-f]{40}$/, 'commit sha');
  for (const k of ['base_sha256', 'x_sha256']) assert.match(id[k], /^[0-9a-f]{64}$/, k);
  const header = Object.entries(id).map(([k, v]) => `# ${k}=${v}`);
  if (csvPath) fs.writeFileSync(csvPath, [...header, ...csv.map((r) => r.join(','))].join('\n') + '\n');
}

if (process.argv[1] && resolveCli() === fileURLToPath(import.meta.url)) {
  const i = process.argv.indexOf('--csv');
  const csvPath = i > 0 ? process.argv[i + 1] : null;
  main({ csvPath });
}
function resolveCli() { try { return path.resolve(process.argv[1]); } catch { return ''; } }
