// ThreadSanitizer sweep via WSL (Linux). Real data-race detection on real
// threads — the dimension neither loom (a bounded model) nor miri (effectively
// single-threaded for our tests) covers.
//
// Usage (from repo root):
//   node scripts/tsan.mjs                 # default cross-thread test set
//   node scripts/tsan.mjs race_repro global_alloc_mt      # explicit tests
//   npm run tsan
//
// Requires: WSL with a nightly toolchain + `rust-src` component (for
// -Zbuild-std). TSan is Linux-only; the Windows MSVC toolchain cannot run it.
//
// The three traps this encapsulates:
//   1. RUSTC_WRAPPER / CARGO_BUILD_RUSTC_WRAPPER are inherited from the Windows
//      environment into WSL and point at `sccache.exe` — a Windows binary that
//      cannot drive the Linux rustc. We `unset` both inside the WSL shell.
//   2. TSan needs an instrumented std, so `-Zbuild-std --target
//      x86_64-unknown-linux-gnu` — which means a from-scratch std build; we use
//      a dedicated `/tmp/sefer-tsan` target dir so it never collides with the
//      Windows `target/` (different object format) or a prior non-TSan build.
//   3. Both RUSTFLAGS and RUSTDOCFLAGS need `-Zsanitizer=thread`.

import { REPO_ROOT, winToWsl, run, verdict } from './lib.mjs';

const DEFAULT_TESTS = [
  'race_repro',
  'race_norecycle',
  'global_alloc_mt',
  // task #204: `heap_cross_thread` was removed along with the `Heap` type it
  // exercised (no faithful HeapCore-facing substitute — see the CI `tsan` job
  // comment). `regression_xthread_large_free_no_leak` is the surviving
  // cross-thread reclaim test (drives a remote free of a Large segment over
  // the current `HeapCore` face) and compiles under this pass's feature set.
  'regression_xthread_large_free_no_leak',
];

const tests = process.argv.slice(2).length
  ? process.argv.slice(2)
  : DEFAULT_TESTS;

const wslRoot = winToWsl(REPO_ROOT);

// R3 (#155): the production feature set (fastbin + decommit) covers the
// magazine layer + the Э5 non-atomic per-heap counters + the #133 cross-heap
// stats() aggregation that the `alloc-*` set alone leaves uninstrumented. These
// two MT tests drive the teardown/recycle handshake and the remote-counter
// read.
const PROD_TESTS = [
  'global_alloc_mt',
  // task #204: `heap_cross_thread` (the `Heap`-face MT test formerly listed
  // here) was removed with no faithful HeapCore-facing substitute; its
  // coverage lives on via the other MT tests in this list (see the CI `tsan`
  // job comment).
  'tls_heap_teardown_ordering_stress',
  'regression_percounter_perheap_aggregation',
  // Actual realloc-to-remote-free and Large descriptor/cache-incarnation
  // regressions exercise terminal publication and owner consumption.
  'regression_realloc_xthread_stamp',
  'regression_xthread_large_free_no_leak',
  // S3 (#168): the concurrent boundary-stress hammer (S1) under TSan — the
  // highest-value race surface (magazine / terminal sidecar / counters under
  // boundary pressure). Its per-thread op budget and thread cap are slashed for
  // the sanitizer via SEFER_STRESS_OPS / SEFER_STRESS_MAX_THREADS (see
  // STRESS_ENV) so the run stays ~sub-second; native behavior is unchanged.
  'stress_concurrent_boundaries',
];

// S3 (#168): env that bounds the S1 stress test under the sanitizer. Unset in a
// native run → the test keeps its full default budget. Harmless to the other
// production TSan tests (they don't read these vars). Applied to the production
// pass only.
const STRESS_ENV = ['SEFER_STRESS_OPS=600', 'SEFER_STRESS_MAX_THREADS=4'];

// P0.2 pilot: this target was merged into the single `regression_merged`
// target (tests/regression_merged.rs). It cannot share one `cargo test`
// command with flat `--test` targets (test-name filters apply to ALL targets
// in one command), so the pass emits a second invocation with
// `--test regression_merged` + a per-module positional filter.
const MERGED_TESTS = [
  'regression_percounter_perheap_aggregation',
];

function cargoCmd(features, testList) {
  const featureArgs = `--features '${features}'`;
  const flat = testList.filter((t) => !MERGED_TESTS.includes(t));
  const merged = testList.filter((t) => MERGED_TESTS.includes(t));
  const cmds = [];
  if (flat.length) {
    cmds.push([
      'cargo +nightly test -Zbuild-std --target x86_64-unknown-linux-gnu',
      '--release',
      featureArgs,
      flat.map((t) => `--test ${t}`).join(' '),
    ].join(' '));
  }
  if (merged.length) {
    cmds.push([
      'cargo +nightly test -Zbuild-std --target x86_64-unknown-linux-gnu',
      '--release',
      featureArgs,
      '--test regression_merged',
      merged.map((t) => `${t}::`).join(' '),
    ].join(' '));
  }
  return cmds;
}

function bashCmd(features, testList, extraEnv = []) {
  const cmds = cargoCmd(features, testList);
  // One bash -lc line so the env scrubbing + cargo invocations share a shell;
  // the flat-target and regression_merged invocations are chained with `&&`.
  return [
    `cd ${wslRoot}`,
    'unset RUSTC_WRAPPER CARGO_BUILD_RUSTC_WRAPPER',
    [
      ...extraEnv,
      // `unset` alone is not enough: WSL interop re-injects the Windows
      // RUSTC_WRAPPER (sccache.exe) into child processes, and a `bash -lc`
      // login shell may re-source it. Setting both to empty STRINGS directly on
      // the cargo process is what actually disables the wrapper (cargo treats an
      // empty RUSTC_WRAPPER as "no wrapper"); sccache.exe is a Windows binary
      // that cannot drive the Linux rustc.
      'RUSTC_WRAPPER=',
      'CARGO_BUILD_RUSTC_WRAPPER=',
      "RUSTFLAGS='-Zsanitizer=thread'",
      "RUSTDOCFLAGS='-Zsanitizer=thread'",
      'CARGO_TARGET_DIR=/tmp/sefer-tsan',
      cmds.join(' && '),
    ].join(' '),
  ].join(' && ');
}

// Pass 1: the cross-thread set (explicit args override the default set).
// Passes 2 and 3 (only when running the default set): the production config over
// the MT tests, so `npm run tsan` mirrors the CI `tsan` job's three steps.
// Each pass is [features, testList, extraEnv]. The production pass carries the
// S1 stress-budget env (STRESS_ENV); the cross-thread pass needs none.
//
// R34-5-followup (task #524): `internals` added to both default feature
// strings — `regression_xthread_large_free_no_leak` (both passes),
// `regression_realloc_xthread_stamp` and
// `regression_percounter_perheap_aggregation` (production pass; the latter
// is merged: tests/regression_merged/regression_percounter_perheap_aggregation.rs)
// all gate on
// `#![cfg(..., feature = "internals")]` (added by R34-3/task #522), so
// without it their `--test` binaries compiled with the whole module `#[cfg]`d
// out — a silent "0 tests, PASS" that validated no TSan coverage for those
// three tests since R34-3 landed (same class of bug fixed in
// scripts/miri.mjs by this same follow-up; discovered auditing the sibling
// Custom test names use the same cross-thread feature set as the default pass.
const passes = process.argv.slice(2).length
  ? [['alloc-global alloc-xthread alloc-decommit internals bench-internals', tests, []]]
  : [
      ['alloc-global alloc-xthread alloc-decommit internals bench-internals', tests, []],
      ['production internals bench-internals', PROD_TESTS, STRESS_ENV],
      // Card 187: halt_on_error keeps the abort scenarios from hiding a report.
      ['production internals bench-internals', ['r8_autonomous_maintenance'], ['TSAN_OPTIONS=halt_on_error=1']],
    ];

console.log(`[tsan] wsl: ${wslRoot}\n`);

let allOk = true;
for (const [features, testList, extraEnv] of passes) {
  console.log(`[tsan] features: ${features} | tests: ${testList.join(', ')}`);
  const { code, out } = await run('wsl', [
    'bash',
    '-lc',
    bashCmd(features, testList, extraEnv),
  ]);
  // TSan reports races as warnings that do NOT fail the process exit code by
  // default, so scan for its markers explicitly.
  const ok = verdict(`tsan:${features}`, code, out, [
    'WARNING: ThreadSanitizer',
    'data race',
  ]);
  allOk = ok && allOk;
}
process.exit(allOk ? 0 : 1);
