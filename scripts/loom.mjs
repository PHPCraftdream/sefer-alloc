// Loom sweep of sidecar terminal publication, owner drain, registry leases,
// and the independent workspace concurrency types. Every root model has an
// exact feature set; cfg loom additionally requires tagged-index-stack/loom in
// EVERY root build (the crate is a cfg(loom) target dependency).
//
// Usage (from repo root):
//   node scripts/loom.mjs
//   node scripts/loom.mjs loom_terminal_owner_drain
//   npm run loom

import { REPO_ROOT, run, verdict } from './lib.mjs';

// Per-test feature sets — MUST mirror the ci.yml `loom` matrix. When editing,
// diff against the `loom-misc` job's composite action,
// .github/actions/ci-loom-misc/action.yml, for the exact feature string —
// this file drifted out of sync with that job once already (fixed by
// 8027d9a) because there was no pointer to the exact line to check.
// Running every model with one blanket `alloc-global,alloc-xthread` set silently compiled the
// experimental-tier models (`loom_sharded`, `loom_epoch`) with ZERO tests (their
// `#![cfg(feature = "experimental")]` gate excluded the whole file → "0 tests"
// that looks like a pass). Each model now builds under the exact features its
// `#![cfg(...)]` gate requires — identical to what CI runs.
// P1.2: the three experimental-tier models moved into the `sefer-concurrent`
// crate. They are `#![cfg(loom)]` shadow models that import no crate code, so
// they run with `-p sefer-concurrent` and no features — flagged by the
// `crate:` prefix (handled specially in the run loop below).
// CRATE-P3: the four in-tree shadow-model harnesses (loom_bootstrap_cas,
// loom_chunk_cas, loom_overflow_sidecar_cas, loom_fallback_init) collapsed into
// ONE suite that model-checks the REAL `once_ptr_cell::OncePtrCell` type (the
// crate aliases its atomics to `loom` under `--cfg loom`). It lives in the
// `once-ptr-cell` crate, not sefer's `tests/`, so it is run with `-p
// once-ptr-cell` and no sefer features — flagged by the `crate:` prefix on its
// feature-map value, handled specially in the run loop below.
const CRATE_PREFIX = 'crate:';

const FEATURES = {
  loom_once_ptr_cell: `${CRATE_PREFIX}once-ptr-cell`,
  // CRATE-P7: the extracted `tagged-index-stack` crate ships a real-type loom
  // suite for the ABA-tagged Treiber free-index stack (the crate aliases its
  // atomics to `loom` under `--cfg loom`), run with `-p tagged-index-stack` and
  // no sefer features — flagged by the `crate:` prefix. This REPLACES the
  // in-tree `loom_free_slots_aba` shadow model below: `heap_registry.rs` now
  // binds the crate's `StackHead` through its `StackStorage` impl, so the
  // crate's real-type suite IS
  // the coverage for the shipping code (the shadow model is deleted).
  loom_aba: `${CRATE_PREFIX}tagged-index-stack`,
  loom_sidecar_bitmap_actual: 'alloc-core,alloc-xthread,tagged-index-stack/loom',
  loom_sidecar_summary: 'alloc-core,alloc-xthread,tagged-index-stack/loom',
  loom_route_pin_unlink: 'alloc-core,alloc-xthread,tagged-index-stack/loom',
  // `large-region` for the lookup of a region run by its own root.
  loom_b4_r1_pin_cache: 'alloc-core,alloc-xthread,large-region,tagged-index-stack/loom',
  // Task #256 §6b item 1: the tile-record actual-source model. Full 4 MiB
  // SmallSidecar geometry, TILE classes in its size_classes shim, and the
  // included small_sidecar internals test surfaces (`pending_word_for_test`)
  // need `internals`; alloc-core/alloc-xthread mirror the proven
  // loom_b4_r1_pin_cache row (without `large-region`) — plus `misuse-checks`:
  // the model asserts the exact-start rejection at the source-included
  // `SidecarBitmap::publish` gate, which compiles in only under
  // `misuse-checks` or debug assertions; loom runs `--release`, so the
  // feature is required (CI `loom-misc` mirrors this string exactly).
  loom_class_tile_issue_actual: 'alloc-core,alloc-xthread,internals,misuse-checks,tagged-index-stack/loom',
  // Run words against the publish gate, hence `misuse-checks` (CI `loom-misc`).
  loom_class_run_records: 'alloc-core,alloc-xthread,class-run-records,misuse-checks,tagged-index-stack/loom',
  // N5 (audit 648): alloc-decommit compiles in the begin/finish_large_reuse
  // helpers the model's reuse scenario needs; without it they are cfg'd out.
  loom_terminal_large: 'alloc-core,alloc-xthread,alloc-decommit,tagged-index-stack/loom',
  // J13b thp models: no included production file is feature-gated (the
  // `#[path]` includes bypass mod.rs gating), so the tests themselves need
  // only cfg(loom) + tagged-index-stack/loom — but `thp_advice.rs` names
  // `aligned_vmem` (an alloc-core-gated dependency), so `alloc-core` is
  // required; `alloc-xthread` mirrors the proven-compiling loom_terminal_large
  // row (the CI job's string), keeping the lib build identical.
  loom_thp_tuple_cell: 'alloc-core,alloc-xthread,tagged-index-stack/loom',
  loom_thp_ledger: 'alloc-core,alloc-xthread,tagged-index-stack/loom',
  loom_thp_learning_cell: 'alloc-core,alloc-xthread,tagged-index-stack/loom',
  loom_thp_cadence_cell: 'alloc-core,alloc-xthread,tagged-index-stack/loom',
  loom_thp_policy_bank: 'alloc-core,alloc-xthread,tagged-index-stack/loom',
  // N5: fallback.rs has 13 alloc-decommit + 4 small-lane-batch conditions
  // (incl. in-place heap build); the row previously compiled all of them out.
  loom_fallback_actual: 'alloc-core,alloc-xthread,alloc-decommit,small-lane-batch,tagged-index-stack/loom',
  loom_b4_scan_skip_empty_publish: 'alloc-core,alloc-xthread,tagged-index-stack/loom',
  loom_terminal_owner_drain: 'alloc-core,alloc-xthread,tagged-index-stack/loom',
  loom_g1_ingress_exact: 'alloc-core,alloc-xthread,tagged-index-stack/loom',
  loom_registry_free_slots: 'alloc-global,alloc-xthread,tagged-index-stack/loom',
  loom_r8_maintenance_lease: 'alloc-global,alloc-xthread,internals,tagged-index-stack/loom',
  loom_active_kind_index: 'alloc-global,alloc-xthread,internals,tagged-index-stack/loom',
  loom_r11_registry_claim: 'alloc-global,alloc-xthread,internals,tagged-index-stack/loom',
  loom_r6_selector_model: 'alloc-global,alloc-xthread,internals,tagged-index-stack/loom',
  loom_r19_registry_free_set: 'alloc-global,alloc-xthread,internals,tagged-index-stack/loom',
  loom_r20_heap_reuse_spill: 'alloc-global,alloc-xthread,internals,tagged-index-stack/loom',
  loom_registry_hints_actual: 'alloc-global,alloc-xthread,internals,tagged-index-stack/loom',
  loom_r11_ph4a_heap_lease: 'alloc-global,alloc-xthread,internals,tagged-index-stack/loom',
  loom_depot_recycle_handoff: 'alloc-global,alloc-xthread,internals,tagged-index-stack/loom',
  loom_r11_ph4b_publish_recycle_drain: 'alloc-global,alloc-xthread,internals,tagged-index-stack/loom',
  // internals added for parity with loom_nl3_owner_teardown (same harness family).
  loom_nl3_remote_reclaim: 'alloc-global,alloc-xthread,internals,tagged-index-stack/loom',
  loom_nl3_owner_teardown: 'alloc-global,alloc-xthread,internals,tagged-index-stack/loom',
  loom_sharded: `${CRATE_PREFIX}sefer-concurrent`,
  loom_epoch: `${CRATE_PREFIX}sefer-concurrent`,
  loom_r11_epoch_false_full: `${CRATE_PREFIX}sefer-concurrent`,
};

const ALL = Object.keys(FEATURES);

// N5 (audit 648): each of these baseline models ALSO runs a second time on
// the production class-run-records run-word encoding — the SAME test target
// re-entered under a different feature set, so no sibling test file exists or
// is needed. The baseline rows keep their own feature sets. Selecting a
// target by name (default sweep or argv) always runs both passes.
const CLASS_RUN_SECOND_RUN_FEATURES =
  'alloc-global,alloc-xthread,internals,class-run-records,tagged-index-stack/loom';
const CLASS_RUN_SECOND_RUN_TARGETS = new Set([
  'loom_nl3_remote_reclaim',
  'loom_nl3_owner_teardown',
  'loom_b4_scan_skip_empty_publish',
]);

// Dedup named selections so a twice-named target runs once per pass.
const tests = [...new Set(process.argv.slice(2).length ? process.argv.slice(2) : ALL)];

// Group tests that share a feature set into one cargo invocation (fewer
// rebuilds), preserving each test's correct gate. A second-run target is
// re-entered under its own feature key, so the two passes become two cargo
// invocations and neither pass is dropped or duplicated.
const byFeature = new Map();
const secondRuns = [];
for (const t of tests) {
  // Use membership, not truthiness: an empty feature set is valid.
  if (!Object.prototype.hasOwnProperty.call(FEATURES, t)) {
    console.error(`[loom] unknown test "${t}" — not in the feature map`);
    process.exit(2);
  }
  const f = FEATURES[t];
  if (!byFeature.has(f)) byFeature.set(f, []);
  byFeature.get(f).push(t);
  if (CLASS_RUN_SECOND_RUN_TARGETS.has(t)) secondRuns.push(t);
}
if (secondRuns.length) {
  if (!byFeature.has(CLASS_RUN_SECOND_RUN_FEATURES)) {
    byFeature.set(CLASS_RUN_SECOND_RUN_FEATURES, []);
  }
  byFeature.get(CLASS_RUN_SECOND_RUN_FEATURES).push(...secondRuns);
}

console.log(
  `[loom] tests: ${tests.join(', ')}${secondRuns.length ? ` (+ class-run-records second runs of: ${secondRuns.join(', ')})` : ''}\n`,
);

// Reject an empty selected group before launching Cargo.
for (const [features, group] of byFeature) {
  const label = features === '' ? '(no features)' : `--features ${features}`;
  console.log(`[loom] ${label}: ${group.length} test(s) selected — ${group.join(', ')}`);
  if (group.length === 0) {
    console.error(`[loom] FAIL: 0 tests selected for ${label} — stale/empty feature mapping`);
    process.exit(2);
  }
}
console.log('');

let allOk = true;
for (const [features, group] of byFeature) {
  const isCrate = features.startsWith(CRATE_PREFIX);
  const crateName = isCrate ? features.slice(CRATE_PREFIX.length) : null;
  const label = isCrate
    ? `-p ${crateName}`
    : features === ''
      ? '(no features)'
      : `--features ${features}`;
  console.log(`\n[loom] ${label}: ${group.join(', ')}`);
  const testArgs = group.flatMap((t) => ['--test', t]);
  // Workspace suites are crate-scoped. tagged-index-stack needs its optional
  // loom dependency feature as well as cfg loom; root models forward that
  // feature explicitly in every FEATURES entry.
  const scopeArgs = isCrate
    ? crateName === 'tagged-index-stack'
      ? ['-p', crateName, '--features', 'loom']
      : ['-p', crateName]
    : features === ''
      ? []
      : ['--features', features];
  const { code, out } = await run(
    'cargo',
    ['test', '--release', ...scopeArgs, ...testArgs],
    {
      cwd: REPO_ROOT,
      env: { ...process.env, RUSTFLAGS: `${process.env.RUSTFLAGS ?? ''} --cfg loom`.trim() },
    },
  );
  // Guard against the silent "0 tests" trap: a feature-gated-out file reports
  // "running 0 tests" and exit 0. If NO test binary actually ran a test, treat
  // the group as a failure so a mis-mapped feature set can never look green.
  const ranSomething = /running [1-9]\d* test/.test(out) || /test result: ok\. [1-9]/.test(out);
  const ok = verdict(`loom ${label}`, code, out) && ranSomething;
  if (!ranSomething) {
    console.log(`[loom ${label}] FAIL (0 tests ran — feature gate excluded the model)`);
  }
  allOk = allOk && ok;
}

process.exit(allOk ? 0 : 1);
