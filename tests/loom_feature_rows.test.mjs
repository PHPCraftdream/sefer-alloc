// #683 — loom feature-mapping contract: the local sweep (scripts/loom.mjs,
// run in-process with run/verdict/console mocked; the `import` line is the
// ONLY edit to the real source) and the CI composite actions must agree on
// exact per-target feature sets incl. class-run-records second runs, with
// matching target-specific grep sentinels. Static/mocked checks only —
// these tests execute on CI, never locally here.
import { test } from 'node:test';
import assert from 'node:assert';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => readFileSync(join(ROOT, p), 'utf8');
const SECOND_FEATURES = 'alloc-global,alloc-xthread,internals,class-run-records,tagged-index-stack/loom';
const SECOND_TARGETS = ['loom_b4_scan_skip_empty_publish', 'loom_nl3_owner_teardown', 'loom_nl3_remote_reclaim'];
const featureRows = Object.fromEntries(
  [...read('scripts/loom.mjs').matchAll(/^  (loom_\w+): '([^']*)',$/gm)].map((m) => [m[1], m[2]]),
);
const featuresOf = (args) => (args.includes('--features') ? args[args.indexOf('--features') + 1] : '');
const testsOf = (args) => [...args.join(' ').matchAll(/--test (\S+)/g)].map((m) => m[1]);

// Mocked default / named selection run of the real loom.mjs body (import removed).
async function evalLoom(argv = []) {
  const runs = [];
  const mockRun = async (_bin, args) => {
    runs.push(args);
    return { code: 0, out: 'running 2 tests\ntest result: ok. 2 passed; 0 failed' };
  };
  const fakeProcess = {
    argv: ['node', 'scripts/loom.mjs', ...argv],
    env: {},
    exit: (code) => {
      const err = new Error(`exit ${code}`);
      err.__loomExit = code;
      throw err;
    },
  };
  const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
  await new AsyncFunction('run', 'verdict', 'REPO_ROOT', 'process', 'console', read('scripts/loom.mjs').replace(/^import .*$/m, ''))(
    mockRun, () => true, ROOT, fakeProcess, { log: () => {}, error: () => {} },
  ).catch((err) => assert.strictEqual(err.__loomExit, 0, `loom.mjs exit ${err.__loomExit}`));
  return runs;
}

test('local default sweep: each target runs exactly its FEATURES row; repeated targets run baseline + class-run-records second pass', async () => {
  const runs = await evalLoom();
  for (const [t, row] of Object.entries(featureRows)) {
    const passes = runs.filter((a) => testsOf(a).includes(t) && !a.includes('-p')).map((a) => featuresOf(a)).sort().join('|');
    const expected = SECOND_TARGETS.includes(t) ? [row, SECOND_FEATURES].sort().join('|') : row;
    assert.strictEqual(passes, expected, `${t} local passes must match its FEATURES row (+ second run when repeated)`);
  }
});

test('local named selection: exact per-target sets, single pass; tile internals guard', async () => {
  const named = ['loom_class_tile_issue_actual', 'loom_terminal_large', 'loom_fallback_actual'];
  const runs = await evalLoom(named);
  for (const t of named) {
    const hits = runs.filter((a) => a.includes(t));
    assert.strictEqual(hits.length, 1, `${t} named selection runs exactly once`);
    assert.strictEqual(featuresOf(hits[0]), featureRows[t], `${t} named run uses its exact FEATURES row`);
  }
  const tile = featuresOf(runs.find((a) => a.includes('loom_class_tile_issue_actual'))).split(',');
  for (const f of ['internals', 'misuse-checks']) {
    assert.ok(tile.includes(f), `tile model must carry ${f} (release loom has no debug_assertions)`);
  }
});

test('feature pins: decommit rows carry alloc-decommit; fallback also carries small-lane-batch', () => {
  assert.ok(featureRows.loom_terminal_large.includes('alloc-decommit'), 'loom_terminal_large needs alloc-decommit');
  assert.ok(featureRows.loom_fallback_actual.includes('alloc-decommit'), 'loom_fallback_actual needs alloc-decommit');
  assert.ok(featureRows.loom_fallback_actual.includes('small-lane-batch'), 'loom_fallback_actual needs small-lane-batch');
});

// CI side: only the targeted groups (the repeated class-run targets plus the
// Large / fallback / ingress rows) — each must reproduce its exact row(s).
const ciCommands = () =>
  (read('.github/actions/ci-loom-misc/action.yml') + '\n' + read('.github/actions/ci-loom-xthread/action.yml'))
    .replace(/\\\r?\n/g, ' ')
    .split('\n')
    .map((l) => l.trim())
    .filter((l) => l.startsWith('cargo test '));
const ciFeaturesOf = (cmd) => (cmd.match(/--features "([^"]+)"/)?.[1] ?? '').replace(/ /g, ',');

test('CI commands: targeted rows carry exactly their FEATURES row(s) (baseline + second pass for repeated targets)', () => {
  const cmds = ciCommands();
  for (const t of [...SECOND_TARGETS, 'loom_terminal_large', 'loom_fallback_actual', 'loom_g1_ingress_exact']) {
    const repeats = SECOND_TARGETS.includes(t);
    const sets = cmds
      .filter((c) => testsOf([c]).includes(t))
      .map((c) => ciFeaturesOf(c))
      .sort();
    const expected = repeats
      ? [featureRows[t], SECOND_FEATURES].sort()
      : [featureRows[t]];
    assert.deepStrictEqual(sets, expected, `CI feature passes for ${t} must be its exact row(s)`);
  }
});

// Target-specific grep sentinels, incl. the repeated second-run log.
test('CI grep sentinels point at the target-specific teed logs', () => {
  const all = read('.github/actions/ci-loom-misc/action.yml') + '\n' + read('.github/actions/ci-loom-xthread/action.yml');
  for (const [needle, log] of [
    ['stale_slot_notification_preserves_live_route', 'loom-xthread.log'],
    ['cached_reissue_rejects_late_publication', 'loom-terminal-large.log'],
    ['fallback_init_and_lock_on_production_source', 'loom-fallback.log'],
    ['actual_cut_races_distinct_word_producers_and_reuses_taken_identity', 'loom-class-runs-second.log'],
    ['teardown_credit_survives_cut_then_cross_thread_owner_drains_and_reuses_taken_block', 'loom-class-runs-second.log'],
    ['loom_b4_publish_racing_zero_word_skip_found_by_later_scan', 'loom-class-runs-second.log'],
  ]) {
    assert.ok(all.includes(`grep -F "test ${needle} ... ok" "$RUNNER_TEMP/${log}"`), `sentinel "${needle}" must grep ${log}`);
  }
});
