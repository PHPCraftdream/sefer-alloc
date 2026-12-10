import assert from 'node:assert/strict';
import { test } from 'node:test';
// node:test suite for scripts/p217_report.mjs (finding 1, review #17 §4):
// verdict-label honesty (no "PARITY" from an interval merely containing 1),
// the independently derived A/B plan validation, and the full MT cell
// registry. No cargo, no network; the mutants are synthetic copies of the
// archive shape built HERE, the committed-real-data checks only read
// docs/perf/p217/ (read-only) and compare numbers against the constants
// already published in docs/perf/P217_ADAPTIVE_PROMOTION.md.
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { classify, loadAb, loadMt, main, AB_SCENARIOS, AB_ARMS, AB_BLOCKS, AB_REPEATS, AB_EXPECTED_ROWS, MT_WORKLOADS, MT_THREADS } from '../scripts/p217_report.mjs';

const REPO = join(import.meta.dirname, '..');
const BLOCKS = 12, REPS = 3;
const T975_11 = 2.201;
// One deterministic "ops per scenario" constant per scenario (synthetic, not a measurement).
const OPS = Object.fromEntries(AB_SCENARIOS.map((sc, i) => [sc, 100000 + i * 7]));

// --- classify: verdict labels ------------------------------------------------

test('classify: WIN/LOSS only when the whole CI establishes direction', () => {
  assert.equal(classify({ r: 0.7, lo: 0.6, hi: 0.8 }), 'WIN');
  assert.equal(classify({ r: 1.3, lo: 1.1, hi: 1.5 }), 'LOSS');
  // An interval that merely contains 1 — on either side — is NOT parity.
  assert.equal(classify({ r: 0.952, lo: 0.803, hi: 1.128 }), 'DIFFERENCE NOT ESTABLISHED');
  assert.equal(classify({ r: 1.001, lo: 0.865, hi: 1.159 }), 'DIFFERENCE NOT ESTABLISHED');
  assert.equal(classify({ r: 1.0, lo: 1.0, hi: 1.0 }), 'DIFFERENCE NOT ESTABLISHED');
});

test('classify: EQUIVALENT only with a band the whole interval fits inside', () => {
  const band = { lo: 0.9, hi: 1.1 };
  assert.equal(classify({ r: 1.0, lo: 0.95, hi: 1.05 }, band), 'EQUIVALENT');
  // Band edge violations, and a WIN interval outside the band, are not EQUIVALENT.
  assert.equal(classify({ r: 1.0, lo: 0.85, hi: 1.05 }, band), 'DIFFERENCE NOT ESTABLISHED');
  assert.equal(classify({ r: 1.0, lo: 0.95, hi: 1.15 }, band), 'DIFFERENCE NOT ESTABLISHED');
  // Without a band EQUIVALENT is unreachable — P217 passes no band.
  assert.equal(classify({ r: 1.0, lo: 0.999, hi: 1.001 }), 'DIFFERENCE NOT ESTABLISHED');
});

// --- synthetic archive fixture ----------------------------------------------

// Deterministic synthetic ns_per_op (NOT measurements): base value per arm, jitter per (block, rep).
const NS = { base: 1000, x: 800, mi: 700 };
const jitter = (b, rep) => 1 + ((b * 3 + rep) % 5) * 0.01; // 1.00..1.04
const rowsFor = () => {
  const rows = [];
  for (let b = 0; b < BLOCKS; b++) {
    for (const sc of AB_SCENARIOS) {
      const checksum = 1000 + b, ops = OPS[sc];
      for (const arm of AB_ARMS) {
        for (let rep = 0; rep < REPS; rep++) {
          rows.push({
            block: b, rep, arm,
            r: {
              scenario: sc, arm: arm === 'mi' ? 'mi' : 'sefer', seed: 1, scale: 1, ops,
              ns_per_op: NS[arm] * jitter(b, rep),
              peak_rss: 1000000 + b, end_rss: 900000 + b, checksum,
              seg_reserved: 10, seg_released: arm === 'x' ? 1 : 5, config_conflicts: 0,
              pool_req: 0, pool_res: 0, thp_req: null, thp_res: null, thp_req_applies: false, thp_hinted: 0,
              anon_huge_peak: 0, anon_huge_end: 0, user_ms: 10, kernel_ms: 1, faults: 100,
            },
          });
        }
      }
    }
  }
  return rows;
};
const mtRawFor = (runs, dropCell = null) => {
  const parts = [];
  for (let i = 1; i <= runs; i++) {
    parts.push(`== run ${i}\n== sefer-alloc MT macro-benchmark ==\n`);
    for (const wl of MT_WORKLOADS) {
      parts.push(`--- workload: ${wl}  (mode: unpinned) ---\n  T        SeferAlloc          mimalloc            System\n`);
      for (const t of MT_THREADS) {
        if (dropCell === `${wl} T=${t}`) continue;
        const s = (10 + i) / 10, m = (9 + i) / 10;
        parts.push(`  ${t}           ${s.toFixed(2)} M            ${m.toFixed(2)} M            0.50 M\n`);
      }
    }
    parts.push('(M = million ops/sec.)\n');
  }
  return parts.join('');
};
function writeFixture(dir, abRows, mtRaw) {
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, 'identity.json'), JSON.stringify({
    commit_sha: 'a'.repeat(40), dirty: false, base_sha256: 'b'.repeat(64), x_sha256: 'c'.repeat(64),
    blocks: BLOCKS, repeats: REPS,
  }));
  writeFileSync(join(dir, 'ab_raw.jsonl'), abRows.map((r) => JSON.stringify(r)).join('\n') + '\n');
  writeFileSync(join(dir, 'mt_raw.txt'), mtRaw);
  // lm1/prof are only read by main(); minimal stubs (all 7 LM-1 scenario names, one block shape)
  // keep main() runnable without becoming part of the finding-1 assertions.
  const LM_SCEN = ['grow64', 'grow1k', 'regrow', 'growmix', 'wild', 'phase', 'large'];
  const lm = [];
  for (const sc of LM_SCEN) {
    for (const src of [['sefer', 'base'], ['mi', 'mi']]) {
      for (const x of rowsFor().filter((x) => x.arm === src[1] && x.r.scenario === 'large')) {
        lm.push({ block: x.block, rep: x.rep, arm: src[0], r: { ...x.r, scenario: sc, checksum: 1000 + x.block, peak_rss: 1, end_rss: 1 } });
      }
    }
  }
  writeFileSync(join(dir, 'lm1_judge_raw.jsonl'), lm.map((r) => JSON.stringify(r)).join('\n') + '\n');
  const pr = [];
  for (const arm of ['sefer', 'mi']) {
    for (const x of rowsFor().filter((x) => x.arm === (arm === 'sefer' ? 'base' : 'mi'))) {
      pr.push({ block: x.block, arm, r: { ...x.r, wall_ns: x.r.ns_per_op * 100, kernel_ms: 1, prof: {} } });
    }
  }
  writeFileSync(join(dir, 'prof_raw.jsonl'), pr.map((r) => JSON.stringify(r)).join('\n') + '\n');
}
// Estimator replica (per block min ns_per_op per arm, ln ratio, t CI over blocks) — written here
// independently so expected CSV numbers come from fixture constants, not from the script.
function expectedRatio(rows, sc, a, b) {
  const logs = [];
  for (let blk = 0; blk < BLOCKS; blk++) {
    const mn = (arm) => Math.min(...rows.filter((x) => x.block === blk && x.arm === arm && x.r.scenario === sc).map((x) => x.r.ns_per_op));
    logs.push(Math.log(mn(a) / mn(b)));
  }
  const n = logs.length, m = logs.reduce((x, y) => x + y, 0) / n;
  const h = T975_11 * Math.sqrt(logs.reduce((x, y) => x + (y - m) ** 2, 0) / (n - 1)) / Math.sqrt(n);
  return { r: Math.exp(m), lo: Math.exp(m - h), hi: Math.exp(m + h) };
}
const f3 = (v) => v.toFixed(3);

test('loadAb + loadMt accept the valid synthetic archive', () => {
  const dir = mkdtempSync(join(tmpdir(), 'p217-valid-'));
  try {
    const rows = rowsFor();
    writeFixture(dir, rows, mtRawFor(2));
    assert.deepEqual(loadAb(dir), rows);
    const mt = loadMt(dir);
    assert.equal(mt.runs, 2);
    assert.equal(Object.keys(mt.cells).length, MT_WORKLOADS.length * MT_THREADS.length);
    for (const c of Object.values(mt.cells)) {
      assert.equal(c.sefer.length, 2);
      assert.equal(c.mi.length, 2);
    }
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

test('main: valid synthetic archive reproduces the expected numeric rows', () => {
  const dir = mkdtempSync(join(tmpdir(), 'p217-num-'));
  const csvPath = join(dir, 'out.csv');
  try {
    const rows = rowsFor();
    writeFixture(dir, rows, mtRawFor(2));
    main({ dir, csvPath, log: () => {} });
    const csv = readFileSync(csvPath, 'utf8').split(/\r?\n/).filter((l) => l && !l.startsWith('#')).map((l) => l.split(','));
    const get = (metric, sc) => csv.find((r) => r[0] === 'ab' && r[1] === sc && r[2] === metric);
    for (const sc of AB_SCENARIOS) {
      for (const [metric, a, b] of [['x_over_base', 'x', 'base'], ['base_over_mi', 'base', 'mi'], ['x_over_mi', 'x', 'mi']]) {
        const e = expectedRatio(rows, sc, a, b);
        const got = get(metric, sc);
        assert.deepEqual(got.slice(3, 7), [f3(e.r), f3(e.lo), f3(e.hi), '12'], `${sc}/${metric}`);
      }
    }
    // MT medians over 2 runs: sefer (1.1, 1.2) → 1.15, mi (1.0, 1.1) → 1.05; time ratio 1.05/1.15.
    const mt = csv.find((r) => r[0] === 'mt' && r[1] === 'larson T=1');
    assert.deepEqual(mt.slice(3), [(1.05 / 1.15).toFixed(3), '', '', '2']);
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

// --- mutants -----------------------------------------------------------------

test('fixed plan constants match the experiment invocation (§5: --blocks 12 --repeats 3)', () => {
  assert.equal(AB_BLOCKS, 12);
  assert.equal(AB_REPEATS, 3);
  assert.equal(AB_SCENARIOS.length, 4);
  assert.equal(AB_ARMS.length, 3);
  assert.equal(AB_EXPECTED_ROWS, 12 * 4 * 3 * 3);
});

test('classify: EQUIVALENT is unreachable without a band, over a sweep of intervals', () => {
  const points = [0.5, 0.9, 0.999, 1.0, 1.001, 1.1, 2.0];
  for (const lo of points) for (const hi of points.map((x) => x + 0.2)) {
    assert.notEqual(classify({ r: (lo + hi) / 2, lo, hi }), 'EQUIVALENT');
  }
});
// writeFixture with an identity.json whose blocks/repeats are edited after the fact.
function writeFixtureIdentity(dir, abRows, mtRaw, identity) {
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, 'identity.json'), JSON.stringify(identity));
  writeFileSync(join(dir, 'ab_raw.jsonl'), abRows.map((r) => JSON.stringify(r)).join('\n') + '\n');
  writeFileSync(join(dir, 'mt_raw.txt'), mtRaw);
}

// The core acceptance property: a WRONG archive whose identity.json counts are edited to match the
// wrongness must stay rejected — the expected plan is fixed, never read from the input.
test('mutant: a truncated archive with identity counts edited to match is still rejected', () => {
  const dir = mkdtempSync(join(tmpdir(), 'p217-idmut-'));
  try {
    // Drop one full cell; pretend the plan only had 11 blocks × 2 reps so the count *sum* would fit.
    const rows = rowsFor().filter((x) => !(x.block === 11 && x.r.scenario === 'large' && x.arm === 'x' && x.rep === 2));
    writeFixtureIdentity(dir, rows, mtRawFor(2), {
      commit_sha: 'a'.repeat(40), dirty: false, base_sha256: 'b'.repeat(64), x_sha256: 'c'.repeat(64),
      blocks: 13, repeats: 4,
    });
    assert.throws(() => loadAb(dir),
      (e) => /identity\.json blocks=13, want the fixed 12/.test(e.message),
      'inflated identity counts must not redefine the plan');
    // Same wrong archive with SHRUNK identity counts: the row-count check still fires against the
    // fixed 432, proving counts are never taken from the input either way.
    writeFixtureIdentity(dir, rows, mtRawFor(2), {
      commit_sha: 'a'.repeat(40), dirty: false, base_sha256: 'b'.repeat(64), x_sha256: 'c'.repeat(64),
      blocks: 11, repeats: 2,
    });
    assert.throws(() => loadAb(dir),
      (e) => /identity\.json blocks=11, want the fixed 12/.test(e.message),
      'shrunk identity counts must not redefine the plan');
    // And with identity REMOVED entirely (fields absent): the fixed constants still police the rows.
    writeFixtureIdentity(dir, rows, mtRawFor(2), {
      commit_sha: 'a'.repeat(40), dirty: false, base_sha256: 'b'.repeat(64), x_sha256: 'c'.repeat(64),
    });
    assert.throws(() => loadAb(dir), (e) => /distinct cells, want 432/.test(e.message));
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

function mutated(name, mutateAb, mutateMt = null) {
  const dir = mkdtempSync(join(tmpdir(), `p217-${name}-`));
  try {
    let rows = rowsFor();
    if (mutateAb) rows = mutateAb(rows);
    writeFixture(dir, rows, mtRawFor(2, mutateMt));
    if (mutateMt) {
      assert.throws(() => loadMt(dir), (e) => new RegExp(name).test(e.message), `mutant ${name} must be rejected`);
    } else {
      assert.throws(() => loadAb(dir), (e) => new RegExp(name).test(e.message), `mutant ${name} must be rejected`);
    }
  } finally { rmSync(dir, { recursive: true, force: true }); }
}

test('mutant: duplicate rep key replacing a missing rep is rejected', () => {
  mutated('duplicate rep key', (rows) => {
    const out = rows.filter((x) => !(x.block === 0 && x.r.scenario === 'large' && x.arm === 'base' && x.rep === 2));
    // Fill the count back up by relabeling rep 0's twin as rep 2: rep 0 appears twice, rep 2 once —
    // the count is 432 again, so ONLY the duplicate-key check can catch this.
    const twin = out.find((x) => x.block === 0 && x.r.scenario === 'large' && x.arm === 'base' && x.rep === 0);
    out.push(JSON.parse(JSON.stringify({ ...twin, rep: 0 })));
    return out;
  });
});

test('mutant: a deleted scenario is rejected (plan count mismatch)', () => {
  mutated('distinct cells, want', (rows) => rows.filter((x) => x.r.scenario !== 'wild'));
});

test('mutant: a deleted MT cell is rejected (registry miss)', () => {
  mutated('missing cell larson T=4', null, 'larson T=4');
});

test('mutant: one row with a config conflict on a relevant arm is rejected', () => {
  mutated('config_conflicts=1', (rows) => {
    const victim = rows.find((x) => x.arm === 'x' && x.block === 3 && x.r.scenario === 'regrow' && x.rep === 1);
    victim.r.config_conflicts = 1;
    return rows;
  });
});

test('mutant: checksum mismatch across arms within a block is rejected', () => {
  mutated('checksum mismatch', (rows) => {
    rows.find((x) => x.block === 1 && x.arm === 'mi' && x.r.scenario === 'growmix' && x.rep === 2).r.checksum = 999;
    return rows;
  });
});

// MT mutants: edit the generated raw text line by line (the fixture rows are `  <T>  <s> M  <m> M  <sys> M`).
function mtCellLine(lines, runIdx, wl, t) {
  const starts = lines.map((l, i) => (/^== run \d/.test(l) ? i : -1)).filter((i) => i >= 0);
  const from = starts[runIdx], to = starts[runIdx + 1] ?? lines.length;
  let cur = null;
  for (let i = from; i < to; i++) {
    const m = lines[i].match(/workload: (\w+)/);
    if (m) { cur = m[1]; continue; }
    if (cur === wl && new RegExp(`^\\s+${t}\\s`).test(lines[i])) return i;
  }
  throw new Error(`fixture cell ${wl} T=${t} not found in run ${runIdx + 1}`);
}
function assertMtRejected(mutate, pattern, label) {
  const dir = mkdtempSync(join(tmpdir(), 'p217-mt-mutant-'));
  try {
    const lines = mtRawFor(2).split('\n');
    writeFixture(dir, rowsFor(), mutate(lines).join('\n'));
    assert.throws(() => loadMt(dir), (e) => pattern.test(e.message), label);
  } finally { rmSync(dir, { recursive: true, force: true }); }
}

test('mutant: a cell duplicated in one run and deleted from another is rejected (totals still match)', () => {
  assertMtRejected((lines) => {
    // Run 1 gets a second `larson T=2` row, run 2 loses its `larson T=2` row: the archive-wide sample
    // count per cell is unchanged, so only the per-run registry check can catch it.
    lines.splice(mtCellLine(lines, 0, 'larson', 2), 0, lines[mtCellLine(lines, 0, 'larson', 2)]);
    lines.splice(mtCellLine(lines, 1, 'larson', 2), 1);
    return lines;
  }, /run 1: duplicate cell larson T=2/, 'duplicate in run 1');
  assertMtRejected((lines) => {
    lines.splice(mtCellLine(lines, 1, 'larson', 2), 1);
    return lines;
  }, /run 2: missing cell larson T=2/, 'missing from run 2 only');
});

test('mutant: a zero or malformed throughput value is rejected', () => {
  assertMtRejected((lines) => {
    const i = mtCellLine(lines, 0, 'mstress', 1);
    lines[i] = lines[i].replace(/\d+\.\d+ M/, '0.00 M');
    return lines;
  }, /mstress T=1: throughput must be finite and positive/, 'zero throughput');
  assertMtRejected((lines) => {
    const i = mtCellLine(lines, 1, 'larson', 4);
    lines[i] = lines[i].replace(/\d+\.\d+ M/, '1..2 M');
    return lines;
  }, /run 2: malformed throughput row/, 'a token that converts to NaN');
});

// --- committed real data ------------------------------------------------------

test('committed archive: the reducer output equals the committed CSV and every table line is in the committed report', () => {
  const dir = join(REPO, 'docs', 'perf', 'p217');
  assert.equal(loadAb(dir).length, BLOCKS * AB_SCENARIOS.length * AB_ARMS.length * REPS); // 432-row plan
  assert.equal(loadMt(dir).runs, 6);
  const tmp = mkdtempSync(join(tmpdir(), 'p217-real-'));
  const csvPath = join(tmp, 'out.csv');
  try {
    const printed = [];
    main({ dir, csvPath, log: (s) => printed.push(...String(s).split('\n')) });
    // The numbers come from the reducer itself, not from a test-local estimator: the regenerated CSV
    // (which carries every number, the section-3 bucket rows included) must be byte-identical to the
    // committed companion, and every table line of sections 1, 2 and 4 that the reducer prints must
    // appear verbatim in the committed report (the report quotes only part of the section-3 buckets).
    assert.equal(readFileSync(csvPath, 'utf8'), readFileSync(join(REPO, 'docs', 'perf', 'P217_ADAPTIVE_PROMOTION_summary.csv'), 'utf8'));
    const report = new Set(readFileSync(join(REPO, 'docs', 'perf', 'P217_ADAPTIVE_PROMOTION.md'), 'utf8').split(/\r?\n/));
    let section = '';
    const table = [];
    for (const l of printed) {
      const m = l.match(/^### (\d)/);
      if (m) section = m[1];
      if (l.startsWith('|') && section !== '3') table.push(l);
    }
    assert.ok(table.length >= 20, `expected the tables of sections 1, 2 and 4, got ${table.length} lines`);
    for (const l of table) assert.ok(report.has(l), `table line missing from the committed report: ${l}`);
  } finally { rmSync(tmp, { recursive: true, force: true }); }
});
