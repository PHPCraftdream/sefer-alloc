// Tests for scripts/p679_census.mjs (task #679 Linux VMA map-count census).
//
// Ground truth by construction: synthetic POP-N-REP trees are built in
// mkdtempSync(tmpdir()) (removed in finally) with hand-computed baseline /
// live maps rows and smaps blocks, so the net count (live rows intersecting
// the disjoint fresh raw target union, minus distinct baseline rows fully
// absorbed into those counted rows) is known exactly, including the
// preregistered special cases: extending one baseline row costs zero net
// rows, bridging two costs minus one. Fail-closed behavior is exercised by
// mutating one input at a time. RED counterfactual: corrupting one
// repetition's evidence must flip the cell verdict to incomplete. The
// population verdict uses the per-target MEDIAN, not every sample.
//
// Node >= 20, ESM, zero npm dependencies. No cargo, no network, no writes
// outside os.tmpdir(). Runs via node --test.

import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync, mkdirSync, readFileSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';

import {
  parseDecimal, unionIntervals, intersectUnion, subtractUnion, coveredBy,
  parseMapsLine, parseMaps, parseSmapsFlags, parseRecord, validateTarget,
  analyzeRep, verdictForCell, collectPopulation, renderCsv, renderMd, main,
} from '../scripts/p679_census.mjs';

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const SCRIPT = join(repoRoot, 'scripts', 'p679_census.mjs');

// ---------------------------------------------------------------- fixtures

const PAGE = 0x1000;
const B0 = 0x7f0000000000;

const hx = (n) => n.toString(16);
const mapsRow = (s, e) => `${hx(s)}-${hx(e)} rw-p 00000000 00:00 0 [anon]`;
const smapsBlock = ([s, e, fl]) =>
  `${hx(s)}-${hx(e)} rw-p 00000000 00:00 0 [anon]\n` +
  `Size:               ${Math.ceil((e - s) / 1024)} kB\n` +
  `VmFlags: rd ex${fl.length ? ` ${fl.join(' ')}` : ''} mr mw me\n`;

/**
 * One valid repetition with disjoint fresh targets: each target [s, e)
 * contributes a plain head row [s, s+PAGE) and an advised row
 * [s+PAGE, e); baseline holds only the margins and inter-target gaps, so
 * counted = 2N, absorbed = 0, net = 2N, per-target = 2.0 exactly.
 * `hook(dir, ctx)` may mutate targets/live/baseline/rec before the files
 * are written; ctx.breakSmaps drops target 0's live smaps block.
 */
function makeRep(dir, { n = 16, pop = 'small', rep = 1, kind = 'hg', hook, post, breakSmaps } = {}) {
  mkdirSync(dir, { recursive: true });
  // The recorded identity follows the directory name, as the judge writes it.
  const cell = /(small|large1|large16)-(\d+)-(\d+)$/.exec(dir);
  if (cell) [pop, rep] = [cell[1], Number(cell[3])];
  const RAW = 0x400000;
  const PITCH = RAW + PAGE;
  const s = (i) => B0 + PAGE + i * PITCH;
  const e = (i) => s(i) + RAW;
  const SPAN = n * PITCH + 2 * PAGE;
  const targets = [];
  const live = [];
  const rec = [
    'status\tok', `population\t${pop}`, `n\t${n}`, `rep\t${rep}`, 'small_after_segments\t0', 'revision\tdeadbeef', 'kernel\t6.6.0', 'page_size\t4096',
    'thp\tmadvise', 'advice_threshold\t1', 'advice_budget\t0',
    'max_map_count\t65530', 'overcommit\t2', 'commit_headroom\t9',
    'rlimit_as\tunlimited',
    `sidecar\t${B0}\t${B0 + PAGE}`,
  ];
  for (let i = 0; i < n; i++) {
    const adv = kind === 'none' ? [0, 0] : [s(i) + PAGE, e(i)];
    targets.push([s(i), e(i), s(i), e(i), adv[0], adv[1]]);
    live.push([s(i), s(i) + PAGE, []]);
    live.push([s(i) + PAGE, e(i), kind === 'none' ? [] : [kind]]);
  }
  const baseline = [[B0, s(0), []]];
  for (let i = 0; i < n - 1; i++) baseline.push([e(i), s(i + 1), []]);
  baseline.push([e(n - 1), B0 + SPAN, []]);
  for (const [a, b] of baseline) live.push([a, b, []]); // margins survive in live
  const ctx = { n, pop, rep, targets, live, baseline, rec, SPAN, RAW, s, e };
  hook?.(dir, ctx);
  writeFileSync(join(dir, 'baseline.maps'), baseline.map((r) => mapsRow(r[0], r[1])).join('\n') + '\n');
  writeFileSync(join(dir, 'baseline.smaps'), baseline.map(smapsBlock).join(''));
  writeFileSync(join(dir, 'record.tsv'),
    rec.concat(targets.map(([rs, re, us, ue, as, ae, outcome = kind === 'none' ? 'skipped' : 'accepted']) =>
      `target\t${rs}\t${re}\t${us}\t${ue}\t1\t${outcome === 'skipped' ? 'none' : kind}\t${as}\t${ae}\t${outcome}`
    )).join('\n') + '\n');
  writeFileSync(join(dir, 'live.maps'), live.map((r) => mapsRow(r[0], r[1])).join('\n') + '\n');
  writeFileSync(join(dir, 'live.smaps'),
    live.filter((r) => !(breakSmaps && r[0] === s(0))).map(smapsBlock).join(''));
  post?.(dir, ctx);
  return ctx;
}

/** Full census tree (3 pops x 3 N x 5 reps), all valid. */
function makeTree(root, opts = {}) {
  const hookOf = opts.hook; // (pop, n, rep) -> hook or undefined
  for (const pop of ['small', 'large1', 'large16']) {
    for (const n of [16, 64, 256]) {
      for (let rep = 1; rep <= 5; rep++) {
        makeRep(join(root, `${pop}-${n}-${rep}`), {
          n, pop, rep, ...opts, ...(hookOf ? { hook: hookOf(pop, n, rep) } : {}),
        });
      }
    }
  }
}

// ------------------------------------------------------------- unit checks

test('parseDecimal: strict decimals only', () => {
  assert.equal(parseDecimal('0'), 0);
  assert.equal(parseDecimal('140737488355328'), 140737488355328);
  assert.equal(parseDecimal('-1'), null);
  assert.equal(parseDecimal('0x10'), null);
  assert.equal(parseDecimal('12a'), null);
  assert.equal(parseDecimal(''), null);
});

test('interval algebra: union, intersect, subtract, coverage', () => {
  assert.deepEqual(unionIntervals([[5, 8], [1, 3], [2, 6], [9, 10]]), [[1, 8], [9, 10]]);
  assert.deepEqual(intersectUnion([2, 7], [[1, 3], [5, 9]]), [[2, 3], [5, 7]]);
  assert.deepEqual(subtractUnion([1, 10], [[2, 4], [7, 8]]), [[1, 2], [4, 7], [8, 10]]);
  assert.equal(coveredBy([2, 8], [[1, 3], [4, 9]]), false); // [3,4) uncovered
  assert.equal(coveredBy([2, 8], [[1, 3], [3, 9]]), true);
});

test('parseMapsLine: fields and refusals', () => {
  const r = parseMapsLine('7f0000000000-7f0000400000 rw-p 00000000 00:00 0 [anon]');
  assert.deepEqual([r.start, r.end, r.perms, r.inode, r.path],
    [0x7f0000000000, 0x7f0000400000, 'rw-p', '0', '[anon]']);
  assert.equal(parseMapsLine('not a maps line'), null);
  assert.equal(parseMapsLine('5-5 rw-p 0 0 0 x'), null); // empty interval
});

test('parseMaps: throws with label on corrupt line', () => {
  assert.throws(() => parseMaps('7f0-7f1 rw-p 0 0 0 x\ngarbage\n', 'live.maps'),
    /unparseable maps line 2/);
});

test('parseSmapsFlags: harvests hg/nh per block', () => {
  const text = smapsBlock([B0, B0 + PAGE, ['hg']]) + smapsBlock([B0 + PAGE, B0 + 2 * PAGE, ['nh']]);
  const f = parseSmapsFlags(text, 'x');
  assert.equal(f.length, 2);
  assert.equal(f[0].flags.has('hg'), true);
  assert.equal(f[0].flags.has('nh'), false);
  assert.equal(f[1].flags.has('nh'), true);
});

test('parseRecord: target, sidecar and metadata rows', () => {
  const { meta, targets, sidecars } = parseRecord(
    `status\tok\nstatus_extra\tkept\n` +
    `target\t16\t32\t16\t32\t1\thg\t16\t32\taccepted\n` +
    `target\t32\t48\t32\t48\t1\tnone\t0\t0\tskipped\n` +
    `sidecar\t100\t200\n`, 'r');
  assert.equal(meta.get('status'), 'ok');
  assert.equal(meta.get('status_extra'), 'kept');
  assert.equal(targets.length, 2);
  assert.deepEqual(targets[0], { line: 3, rawStart: 16, rawEnd: 32, usableStart: 16,
    usableEnd: 32, ordinary: '1', kind: 'hg', adviceStart: 16, adviceEnd: 32, outcome: 'accepted' });
  assert.deepEqual(sidecars, [{ line: 5, start: 100, end: 200 }]);
});

test('parseRecord: bad field counts fail closed', () => {
  assert.throws(() => parseRecord('target\t1\t2\n', 'r'), /needs 9 value fields/);
  assert.throws(() => parseRecord('sidecar\t1\n', 'r'), /needs 2 value fields/);
  assert.throws(() => parseRecord('target\tx\t2\t2\t2\t1\thg\t0\t0\taccepted\n', 'r'), /decimal/);
  assert.throws(() => parseRecord('key\tv1\tv2\n', 'r'), /single-value/);
});

test('validateTarget: skipped records kind none with 0 0 advice and its reservation', () => {
  const base = { line: 1, rawStart: 100, rawEnd: 200, usableStart: 110, usableEnd: 190,
    ordinary: '1', kind: 'none', adviceStart: 0, adviceEnd: 0, outcome: 'skipped' };
  assert.equal(validateTarget(base), null);
  assert.match(validateTarget({ ...base, kind: 'hg' }), /skipped advice must record kind "none"/);
  assert.match(validateTarget({ ...base, rawStart: 0, rawEnd: 0, usableStart: 0, usableEnd: 0 }),
    /reservation addresses/);
  assert.match(validateTarget({ ...base, rawEnd: 100 }), /raw interval empty/);
  assert.match(validateTarget({ ...base, usableEnd: 110 }), /usable interval empty/);
  assert.match(validateTarget({ ...base, ordinary: '0' }), /ordinary/);
  assert.match(validateTarget({ ...base, adviceStart: 110, adviceEnd: 190 }), /0 0 advice/);
});

test('validateTarget: refused keeps the requested advice range', () => {
  const base = { line: 1, rawStart: 100, rawEnd: 200, usableStart: 110, usableEnd: 190,
    ordinary: '1', kind: 'hg', adviceStart: 110, adviceEnd: 190, outcome: 'refused' };
  assert.equal(validateTarget(base), null); // requested range stays on record
  assert.match(validateTarget({ ...base, adviceStart: 0, adviceEnd: 0 }), /must be present/);
});

test('validateTarget: accepted contract cases', () => {
  const base = { line: 1, rawStart: 100, rawEnd: 200, usableStart: 110, usableEnd: 190,
    ordinary: '1', kind: 'hg', adviceStart: 110, adviceEnd: 190, outcome: 'accepted' };
  assert.equal(validateTarget(base), null);
  assert.match(validateTarget({ ...base, kind: 'none', adviceStart: 0, adviceEnd: 0 }), /requires hg or nh/);
  assert.match(validateTarget({ ...base, adviceEnd: 200 }), /escapes usable/);
  assert.match(validateTarget({ ...base, ordinary: '0' }), /ordinary/);
  assert.match(validateTarget({ ...base, usableEnd: 250 }), /escapes raw/);
  assert.match(validateTarget({ ...base, adviceEnd: 250 }), /escapes usable/);
  assert.match(validateTarget({ ...base, kind: 'none' }), /requires hg or nh/);
  assert.match(validateTarget({ ...base, adviceStart: 0, adviceEnd: 0 }), /must be present/);
  assert.match(validateTarget({ ...base, adviceStart: 190, adviceEnd: 110 }), /reversed/);
  assert.match(validateTarget({ ...base, kind: 'weird' }), /unknown/);
  assert.match(validateTarget({ ...base, outcome: 'maybe' }), /unknown/);
});

// ------------------------------------------------------------ derivation

test('valid rep: disjoint fresh targets, counted = 2N, absorbed = 0, net = 2N', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-valid-'));
  try {
    makeRep(join(root, 'small-16-1'), { n: 16 });
    const r = analyzeRep(root, 'small', 16, 1);
    assert.equal(r.valid, true, r.reason);
    assert.equal(r.countedRows, 32);
    assert.equal(r.absorbedBaseline, 0);
    assert.equal(r.net, 32);
    assert.equal(r.perTarget, 2.0);
    assert.equal(r.status, 'ok');
    assert.equal(r.sidecarRows, 1); // the recorded sidecar interval hits the head filler
    assert.equal(r.wholeDelta, 32);
    assert.ok(r.flagFindings.length === 0);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('extending one baseline row costs zero net rows', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-extend-'));
  try {
    makeRep(join(root, 'small-16-1'), { n: 16, hook: (_d, { targets, live, baseline, s, e }) => {
      // Contiguous fresh targets; the kernel extends the single pre-existing
      // head mapping across the whole reservation: one counted row that
      // fully absorbs exactly one baseline row (net 0).
      const R = e(0) - s(0);
      const T0 = s(0), T1 = s(0) + 16 * R;
      baseline.length = 0;
      baseline.push([B0, T0, []]);
      live.length = 0;
      live.push([B0, T1, ['hg']]);
      targets.length = 0;
      for (let i = 0; i < 16; i++) {
        targets.push([T0 + i * R, T0 + (i + 1) * R, T0 + i * R, T0 + (i + 1) * R,
          T0 + i * R + PAGE, T0 + (i + 1) * R]);
      }
    } });
    const r = analyzeRep(root, 'small', 16, 1);
    assert.equal(r.valid, true, r.reason);
    assert.equal(r.countedRows, 1);
    assert.equal(r.absorbedBaseline, 1);
    assert.equal(r.net, 0);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('bridging two baseline rows with one costs minus one', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-bridge-'));
  try {
    makeRep(join(root, 'large1-16-1'), { n: 16, hook: (_d, { targets, live, baseline, s, e, SPAN }) => {
      // Contiguous fresh targets; two baseline rows touch the margins and
      // one live row bridges both (net -1).
      const R = e(0) - s(0);
      const T0 = s(0), T1 = s(0) + 16 * R;
      baseline.length = 0;
      baseline.push([B0, T0, []], [T1, B0 + SPAN, []]);
      live.length = 0;
      live.push([B0, B0 + SPAN, ['hg']]);
      targets.length = 0;
      for (let i = 0; i < 16; i++) {
        targets.push([T0 + i * R, T0 + (i + 1) * R, T0 + i * R, T0 + (i + 1) * R,
          T0 + i * R + PAGE, T0 + (i + 1) * R]);
      }
    } });
    const r = analyzeRep(root, 'large1', 16, 1);
    assert.equal(r.valid, true, r.reason);
    assert.equal(r.countedRows, 1);
    assert.equal(r.absorbedBaseline, 2);
    assert.equal(r.net, -1);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('overlapping targets fail closed (disjoint required)', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-disjoint-'));
  try {
    makeRep(join(root, 'small-16-1'), { n: 16, hook: (_d, { targets, s, e }) => {
      targets[1] = [s(0) + PAGE, e(1), s(0) + PAGE, e(1), s(0) + 2 * PAGE, e(1)];
    } });
    const r = analyzeRep(root, 'small', 16, 1);
    assert.equal(r.valid, false);
    assert.match(r.reason, /targets must be disjoint/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('targets intersecting a baseline row fail closed (fresh required)', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-fresh-'));
  try {
    makeRep(join(root, 'small-16-1'), { n: 16, hook: (_d, { baseline, s, e }) => {
      baseline.push([s(0) + PAGE, e(0), []]); // pre-existing row over target 0
    } });
    const r = analyzeRep(root, 'small', 16, 1);
    assert.equal(r.valid, false);
    assert.match(r.reason, /targets must be fresh/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

// ------------------------------------------------------------ fail closed

test('a misfiled sample does not count for its directory', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-misfiled-'));
  try {
    for (const [key, value] of [['population', 'large1'], ['n', '64'], ['rep', '2']]) {
      const dir = join(root, 'small-16-1');
      makeRep(dir, { post: (d) => {
        const path = join(d, 'record.tsv');
        writeFileSync(path, readFileSync(path, 'utf8').replace(new RegExp(`^${key}\t.*$`, 'm'), `${key}\t${value}`));
      } });
      assert.match(analyzeRep(root, 'small', 16, 1).reason, new RegExp(`record ${key} does not match directory`));
    }
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('status is read first: stop/failure beats missing snapshots; missing record.tsv fails', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-fail1-'));
  try {
    const stopped = join(root, 'small-16-1');
    mkdirSync(stopped);
    writeFileSync(join(stopped, 'record.tsv'), 'status\tstop\n');
    assert.match(analyzeRep(root, 'small', 16, 1).reason, /status is stop/);
    // A stopped run legitimately owes no live snapshots: status is still the
    // reported reason, not a missing-file error.
    makeRep(join(root, 'small-16-2'), { post: (dir) => {
      writeFileSync(join(dir, 'record.tsv'),
        readFileSync(join(dir, 'record.tsv'), 'utf8').replace('status\tok', 'status\tallocation_failure'));
      rmSync(join(dir, 'live.smaps'), { force: true });
      rmSync(join(dir, 'live.maps'), { force: true });
    } });
    assert.match(analyzeRep(root, 'small', 16, 2).reason, /status is allocation_failure/);
    makeRep(join(root, 'small-16-3'), { post: (dir) => rmSync(join(dir, 'record.tsv'), { force: true }) });
    assert.match(analyzeRep(root, 'small', 16, 3).reason, /missing record\.tsv/);
    makeRep(join(root, 'small-16-4'), { post: (dir) => rmSync(join(dir, 'live.smaps'), { force: true }) });
    assert.match(analyzeRep(root, 'small', 16, 4).reason, /missing live\.smaps/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('required metadata cannot be absent, empty or whitespace-only', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-meta-'));
  try {
    makeRep(join(root, 'small-16-1'), { post: (dir) => {
      writeFileSync(join(dir, 'record.tsv'),
        readFileSync(join(dir, 'record.tsv'), 'utf8').replace('kernel\t6.6.0', 'kernel\t'));
    } });
    const r = analyzeRep(root, 'small', 16, 1);
    assert.equal(r.valid, false);
    assert.match(r.reason, /missing or empty metadata: kernel/);
    makeRep(join(root, 'small-16-2'), { hook: (_, { rec }) => {
      rec.splice(rec.indexOf('revision\tdeadbeef'), 1);
    } });
    assert.match(analyzeRep(root, 'small', 16, 2).reason, /missing or empty metadata: revision/);
    makeRep(join(root, 'small-16-3'), { hook: (_, { rec }) => {
      rec[rec.indexOf('advice_budget\t0')] = 'advice_budget\t   ';
    } });
    assert.match(analyzeRep(root, 'small', 16, 3).reason, /missing or empty metadata: advice_budget/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('maps and smaps must match one-for-one', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-smaps-'));
  try {
    makeRep(join(root, 'small-16-1'), { n: 16, breakSmaps: true });
    assert.match(analyzeRep(root, 'small', 16, 1).reason, /smaps blocks vs .* maps rows/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('refused advice or skipped advice on a valid reservation does NOT disqualify', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-fail2-'));
  try {
    // One target's advice syscall refused; the reservation and its rows stay,
    // so the rep remains valid and the net count is unchanged.
    makeRep(join(root, 'small-16-1'), { hook: (_, { targets, live }) => {
      targets[0].push('refused');
      live[1][2] = [];
    } });
    const r = analyzeRep(root, 'small', 16, 1);
    assert.equal(r.valid, true, r.reason);
    assert.equal(r.targetsAccepted, 15);
    assert.equal(r.targetsRefused, 1);
    assert.equal(r.targetsSkipped, 0);
    assert.equal(r.countedRows, 32);
    assert.equal(r.net, 32);
    assert.equal(r.perTarget, 2.0);

    // One target's advice skipped: kind none, 0 0 advice, reservation kept.
    makeRep(join(root, 'small-16-2'), { hook: (_, { targets, live }) => {
      targets[0].splice(4, 2, 0, 0, 'skipped');
      live[1][2] = [];
    } });
    const r2 = analyzeRep(root, 'small', 16, 2);
    assert.equal(r2.valid, true, r2.reason);
    assert.equal(r2.targetsAccepted, 15);
    assert.equal(r2.targetsSkipped, 1);
    assert.equal(r2.net, 32);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('corrupt maps line and non-ordinary route fail closed', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-fail3-'));
  try {
    makeRep(join(root, 'small-16-1'), { post: (dir) => {
      writeFileSync(join(dir, 'live.maps'),
        readFileSync(join(dir, 'live.maps'), 'utf8') + 'garbage\n');
    } });
    assert.match(analyzeRep(root, 'small', 16, 1).reason, /unparseable maps line/);
    makeRep(join(root, 'small-16-2'), { post: (dir) => {
      const lines = readFileSync(join(dir, 'record.tsv'), 'utf8').split('\n');
      const i = lines.findIndex((l) => l.startsWith('target\t'));
      const f = lines[i].split('\t');
      f[5] = '0'; // biased/NUMA route recorded
      lines[i] = f.join('\t');
      writeFileSync(join(dir, 'record.tsv'), lines.join('\n'));
    } });
    assert.match(analyzeRep(root, 'small', 16, 2).reason, /not ordinary/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('incomplete coverage, unattributable bytes, partial absorption', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-fail4-'));
  try {
    // Drop one advised live row (maps + smaps): a target sub-span loses coverage.
    makeRep(join(root, 'small-16-1'), { n: 16, hook: (_d, { live, s }) => {
      live.splice(live.findIndex((r) => r[0] === s(0) + PAGE), 1);
    } });
    assert.match(analyzeRep(root, 'small', 16, 1).reason, /not covered by any live row/);

    // A counted row reaches into fresh address space with no baseline there.
    makeRep(join(root, 'small-16-2'), { n: 16, hook: (_d, { live, s, SPAN }) => {
      const advised = live.find((r) => r[0] === s(15) + PAGE);
      advised[1] = B0 + SPAN + PAGE; // extends past every baseline row
    } });
    assert.match(analyzeRep(root, 'small', 16, 2).reason, /not attributable to any absorbed baseline row/);

    // The tail baseline row is only partially carried into a counted row.
    makeRep(join(root, 'small-16-3'), { n: 16, hook: (_d, { live, s, SPAN }) => {
      live.pop(); // drop the tail filler
      const advised = live.find((r) => r[0] === s(15) + PAGE); // last advised row
      advised[1] = B0 + SPAN - PAGE; // absorbs the tail row but drops its final page
    } });
    assert.match(analyzeRep(root, 'small', 16, 3).reason, /does not survive in full outside T/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('every accepted-advice smaps block must carry the flag; missing/partial rejected', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-flags-'));
  try {
    // Accepted hg advice but the smaps blocks carry nh.
    makeRep(join(root, 'small-16-1'), { post: (dir) => {
      writeFileSync(join(dir, 'live.smaps'),
        readFileSync(join(dir, 'live.smaps'), 'utf8').replaceAll('VmFlags: rd ex hg', 'VmFlags: rd ex nh'));
    } });
    assert.match(analyzeRep(root, 'small', 16, 1).reason, /accepted hg advice but smaps block .* lacks the hg flag/);

    // hg and nh in one block.
    makeRep(join(root, 'small-16-2'), { post: (dir) => {
      writeFileSync(join(dir, 'live.smaps'),
        readFileSync(join(dir, 'live.smaps'), 'utf8').replace('VmFlags: rd ex hg', 'VmFlags: rd ex hg nh'));
    } });
    assert.match(analyzeRep(root, 'small', 16, 2).reason, /both hg and nh/);

    // One accepted range spans two blocks. The first flag alone is insufficient.
    const split = (flags) => (_, { live, s, e }) => {
      const mid = s(0) + 2 * PAGE;
      live.splice(1, 1, [s(0) + PAGE, mid, ['nh']], [mid, e(0), flags]);
    };
    makeRep(join(root, 'small-16-3'), { kind: 'nh', hook: split([]) });
    assert.match(analyzeRep(root, 'small', 16, 3).reason, /lacks the nh flag/);
    makeRep(join(root, 'small-16-5'), { kind: 'nh', hook: split(['nh']) });
    const complete = analyzeRep(root, 'small', 16, 5);
    assert.equal(complete.valid, true, complete.reason);
    assert.equal(complete.net, 33);

    // Accepted hg advice with no hg flag anywhere: rejected, not annotated.
    makeRep(join(root, 'small-16-4'), { post: (dir) => {
      writeFileSync(join(dir, 'live.smaps'),
        readFileSync(join(dir, 'live.smaps'), 'utf8').replaceAll(' hg', ''));
    } });
    const r = analyzeRep(root, 'small', 16, 4);
    assert.equal(r.valid, false);
    assert.match(r.reason, /lacks the hg flag/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

// ---------------------------------------------------------- aggregation/CLI

test('verdictForCell: MEDIAN in band, not every sample', () => {
  const mk = (valid, perTarget) => ({ valid, perTarget });
  // Samples spread [1.0, 3.0] but the median is 1.9: consistent.
  assert.equal(verdictForCell([1.0, 1.8, 1.9, 2.0, 3.0].map((v) => mk(true, v))), 'consistent');
  // Median 2.5 outside the band: divergent even though one sample is in band.
  assert.equal(verdictForCell([2.1, 2.4, 2.5, 2.6, 1.9].map((v) => mk(true, v))), 'divergent');
  assert.equal(verdictForCell([1.9, 1.9, 1.9, 1.9, 1.9].map((v) => mk(true, v))), 'consistent');
  assert.equal(verdictForCell([1, 2, 3, 4, 5].map((i) => mk(i < 4, 1.9))), 'incomplete');
});

test('full tree: population verdicts, summary.csv, report.md, no metadata gaps', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-tree-'));
  try {
    makeTree(root);
    const { cells, problems } = collectPopulation(root);
    assert.equal(cells.length, 9);
    assert.equal(problems.length, 0);
    for (const c of cells) {
      assert.equal(c.verdict, 'consistent');
      assert.equal(c.popVerdict, 'consistent');
      assert.equal(c.reps.every((r) => r.valid), true);
    }
    const csv = renderCsv(cells);
    assert.match(csv, /^pop,n,reps_total,reps_valid,verdict_cell,verdict_pop/);
    assert.match(csv, /small,16,5,5,consistent,consistent/);
    const md = renderMd(cells, problems);
    assert.match(md, /# P679 Linux VMA map-count census/);
    assert.match(md, /\| small \| consistent \|/);
    assert.match(md, /per-target MEDIAN/);
    assert.ok(!/Metadata gaps/.test(md));
    assert.ok(!/Invalid repetitions/.test(md));
    assert.match(md, /diagnostic only/);
    assert.doesNotMatch(md, new RegExp(root.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))); // no machine paths
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('CLI end-to-end: writes outputs; RED corruption flips verdict to incomplete', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-cli-'));
  try {
    makeTree(root);
    const run = spawnSync(process.execPath, [SCRIPT, root], { encoding: 'utf8' });
    assert.equal(run.status, 0, run.stderr);
    assert.ok(existsSync(join(root, 'summary.csv')));
    assert.ok(existsSync(join(root, 'report.md')));
    assert.match(readFileSync(join(root, 'summary.csv'), 'utf8'), /consistent,consistent/);

    // RED: corrupt one repetition's evidence; the cell must go incomplete.
    const bad = join(root, 'small-16-3');
    writeFileSync(join(bad, 'record.tsv'),
      readFileSync(join(bad, 'record.tsv'), 'utf8').replace('status\tok', 'status\tfailure'));
    const run2 = spawnSync(process.execPath, [SCRIPT, root], { encoding: 'utf8' });
    assert.equal(run2.status, 0, run2.stderr);
    const md = readFileSync(join(root, 'report.md'), 'utf8');
    assert.match(md, /status is failure, not ok/);
    assert.match(md, /\| small \| incomplete \|/);
    assert.match(md, /\| small \| 16 \| 4\/5 \|/);
    assert.match(readFileSync(join(root, 'summary.csv'), 'utf8'), /small,16,5,4,incomplete,incomplete/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('CLI: missing repetition dir writes BOTH reports as incomplete without aborting; bad argv exits 2', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-arg-'));
  try {
    makeTree(root);
    rmSync(join(root, 'small-16-1'), { recursive: true, force: true });
    const r1 = spawnSync(process.execPath, [SCRIPT, root], { encoding: 'utf8' });
    assert.equal(r1.status, 0, r1.stderr);
    assert.ok(existsSync(join(root, 'summary.csv')));
    assert.ok(existsSync(join(root, 'report.md')));
    const md = readFileSync(join(root, 'report.md'), 'utf8');
    assert.match(md, /\| small \| 16 \| 4\/5 \|/);
    assert.match(md, /\| small \| incomplete \|/);
    assert.match(md, /small-16-1: invalid \(missing\) — missing record\.tsv/);
    assert.match(readFileSync(join(root, 'summary.csv'), 'utf8'), /small,16,5,4,incomplete,incomplete/);
    const r2 = spawnSync(process.execPath, [SCRIPT], { encoding: 'utf8' });
    assert.equal(r2.status, 2);
    const r3 = spawnSync(process.execPath, [SCRIPT, join(root, 'nope')], { encoding: 'utf8' });
    assert.equal(r3.status, 1);
    assert.match(r3.stderr, /ROOT not found/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('main() via export matches CLI on a full tree', () => {
  const root = mkdtempSync(join(tmpdir(), 'p679-main-'));
  try {
    makeTree(root, { kind: 'nh' });
    main([root]);
    const md = readFileSync(join(root, 'report.md'), 'utf8');
    assert.match(md, /\| large16 \| consistent \|/);
    const csv = readFileSync(join(root, 'summary.csv'), 'utf8');
    assert.match(csv, /large16,256,5,5,consistent,consistent/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});
