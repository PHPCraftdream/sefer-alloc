// SINGLE SOURCE OF TRUTH for the per-PR clippy/check/test feature-flag matrix.
//
// R30-5 (task #454): before this file, the feature/check matrix was
// reconstructed BY HAND, independently, in three places — `.github/
// workflows/ci.yml`'s job steps, `scripts/check-all.mjs`'s local pre-push
// steps, and ad-hoc per-task verification — and those three hand-maintained
// lists drifted out of sync with each other. Two concrete Round 29 escapes
// were caused directly by that drift:
//   1. `cargo check --bench perf_gate_iai --features "production
//      bench-internals"` — this is `scripts/iai.mjs`'s own `DEFAULT_FEATURES`
//      and is exercised as the LAST STEP of `npm run check`, yet it was never
//      an independent, always-run, standalone CI row of its own, so a build
//      break under exactly that feature string (R29-16's missing
//      `virgin-zero-skip` stub, 4x E0433) shipped undetected.
//   2. Plain `cargo clippy --features production -- -D warnings` — the
//      actual shipping default most users build with — was in NONE of
//      `ci.yml`'s clippy rows (`""`, `experimental`, `--all-features`,
//      `hardened medium-classes`), so R29-4's ungated dead-code structs
//      (`SegmentStateAccount`/`SegmentStateReconciliation`) shipped
//      undetected under it.
//
// EDIT HERE, NOT IN ci.yml / check-all.mjs DIRECTLY. This module is read by:
//   - scripts/check-all.mjs           (local `npm run check` pre-push gate)
//   - scripts/run-check-matrix.mjs    (the runner both check-all.mjs's
//                                      MATRIX-driven steps and a CI job use)
// `.github/workflows/ci.yml`'s hand-written per-combination job steps
// (`clippy`, `test-core`, `test-xthread`, etc.) are NOT converted to
// manifest-driven codegen by this task — see the header comment in
// `scripts/run-check-matrix.mjs` for why that would be more invasive than
// the value it buys here, and what was done instead (a single new CI step
// that loops this manifest's PER_PR_ROWS via that runner script).
//
// R31-11 (task #475): `ci.yml`'s `clippy` job stays hand-transcribed from
// this manifest's `clippy`-kind rows (kept as named per-step Actions-UI
// entries — see that job's own header comment for the UX rationale), which
// `run-check-matrix.mjs`'s `--kind check --kind test` filter does NOT
// re-verify (it structurally excludes `clippy`-kind rows). The actual
// enforcement that the transcription hasn't drifted is
// `tests/ci_clippy_matrix_consistency.rs`, a plain `cargo test` that reads
// this file's `PER_PR_ROWS` clippy rows and `ci.yml`'s `clippy` job steps as
// text and fails if they disagree in count, order, or feature string.
//
// SCOPE — this manifest intentionally holds a SMALL, curated set of
// high-value combinations, not an attempt at exhaustive feature-powerset
// coverage. CLAUDE.md's "cargo-hack feature-powerset CI" section already
// made a considered decision to run the ~308-invocation powerset sweep
// WEEKLY, not per-PR, because per-PR is the wrong cadence for that volume.
// `PER_PR_ROWS` below must stay small (a handful of entries, not dozens) —
// each entry here is either (a) a pre-existing check `ci.yml`/
// `check-all.mjs` already ran by hand, now just declared once instead of
// twice, or (b) one of the two specific commands Round 29 proved are
// missing. Do not grow this into a second powerset.

/**
 * @typedef {Object} CheckRow
 * @property {string} id           - stable short identifier (used in log
 *                                    output and as a de-dup key)
 * @property {'clippy'|'check'|'test'} kind
 * @property {string} features     - exact `--features` value; '' means no
 *                                    `--features` flag at all (default
 *                                    feature set only)
 * @property {string} [target]     - `--bench NAME` / `--example NAME` /
 *                                    `--test NAME` surface this row scopes
 *                                    to; absent = whole-crate (`--all-targets`
 *                                    for clippy, no target flag for
 *                                    check/test)
 * @property {Object<string,string>} [env] - extra environment variables
 *                                    (merged OVER the inherited env, never
 *                                    replacing it) the row's cargo
 *                                    invocation runs under — e.g.
 *                                    `{ RUSTFLAGS: '-D warnings' }` for a
 *                                    `check`-kind row, since plain `cargo
 *                                    check` (unlike `cargo clippy`) has no
 *                                    `-- -D warnings` passthrough (R1-08:
 *                                    verified `cargo check -- -D warnings`
 *                                    itself errors `unexpected argument
 *                                    '-D' found`). Both `run-check-matrix.mjs`
 *                                    and `check-all.mjs` merge this onto
 *                                    `process.env` before spawning.
 * @property {string[]} [extraArgs] - additional cargo args appended (in
 *                                    order) after the subcommand/target/
 *                                    features flags and before any clippy
 *                                    `--` passthrough. Validated in
 *                                    `rowToCargoArgs`: must be an array of
 *                                    nonempty strings (no special shell
 *                                    quoting — items become literal argv).
 * @property {string} note         - one-line rationale (why this row exists)
 */

/** @type {CheckRow[]} */
export const PER_PR_ROWS = [
  // --- Pre-existing rows, now declared once instead of duplicated by hand
  // in both ci.yml's `clippy` job and check-all.mjs's step list. ---
  {
    id: 'clippy-default',
    kind: 'clippy',
    features: '',
    note: 'default feature set (CI matrix entry 1)',
  },
  {
    id: 'clippy-experimental',
    kind: 'clippy',
    features: 'experimental',
    note: 'CI matrix entry 2',
  },
  {
    id: 'clippy-all-features',
    kind: 'clippy',
    features: '__all__',
    note: 'CI matrix entry 3 (--all-features)',
  },
  {
    id: 'clippy-hardened-medium-classes',
    kind: 'clippy',
    features: 'hardened medium-classes internals',
    note:
      'R23-5/task #374: the hardened+medium-classes dead-code combination ' +
      'that hid 11 pre-existing lints for 3+ rounds. `internals` added ' +
      '(R34-3/task #522): `hardened` implies `fastbin` implies ' +
      '`alloc-global`, and this row is `--all-targets`, which reaches this ' +
      "repo's own white-box `tests/` suite.",
  },

  // --- R30-5 (task #454): the two rows Round 29 proved are missing. ---
  {
    id: 'clippy-production',
    kind: 'clippy',
    features: 'production',
    // R34-3 (task #522, finding B1): `--lib` (not `--all-targets`) as of
    // this feature's introduction. `alloc_core`/`global`/`registry` moved
    // behind the new `internals` feature (additive over `alloc-core`/
    // `alloc-global`, NOT implied by `production`), and this repo's own
    // white-box `tests/` suite (~106 files reaching those module paths
    // directly — `tests/` files are NOT `[[test]]` Cargo.toml targets, so
    // they cannot carry their own `required-features`) does not compile
    // without it. `--all-targets` would therefore fail this row for a
    // reason unrelated to what it exists to check: whether the LIBRARY
    // itself — the actual artifact a downstream `production`-only consumer
    // builds — compiles clean. See `clippy-production-internals` below for
    // the `--all-targets` coverage of this repo's own dev suite.
    libOnly: true,
    note:
      'R29-4/task #435 escape: SegmentStateAccount/SegmentStateReconciliation ' +
      'were dead code under plain `production` (the actual shipping default) ' +
      'but no per-PR clippy row ever built exactly that feature string — ' +
      'every existing row was either narrower ("") or wider (--all-features, ' +
      'which turns on the bench-internals-gated consumer too).',
  },
  {
    id: 'clippy-production-internals',
    kind: 'clippy',
    features: 'production internals',
    note:
      'R34-3/task #522 (finding B1): once `alloc_core`/`global`/`registry`\'s ' +
      '`pub mod` path moved behind the new `internals` feature (additive ' +
      'over `alloc-core`/`alloc-global`, NOT implied by `production`), this ' +
      "repo's own white-box test/bench/example suite (~106 `tests/` files " +
      'that reach those module paths directly, plus every `required-features' +
      '` bench/example that lists `internals`) needs its own `--all-targets` ' +
      'per-PR row — the plain `clippy-production` row above is `--lib`-only ' +
      'and never turns `internals` on.',
  },
  {
    id: 'clippy-numa-aware-internals',
    kind: 'clippy',
    features: 'numa-aware internals',
    libOnly: true,
    note:
      'R17-API-01/item 107: standalone NUMA shipped E0433 without a per-PR row. ' +
      '--lib keeps the dev suite outside this combination (item 95).',
  },
  {
    id: 'clippy-alloc-global-alloc-xthread',
    kind: 'clippy',
    features: 'alloc-global alloc-xthread',
    libOnly: true,
    note:
      'R6-T43: the minimal production-shaped combination WITHOUT the large ' +
      'cache (no alloc-decommit/internals). Regressed to 7 dead-code and ' +
      'unused-import warnings after R6-T16 moved the blanket lib.rs allows ' +
      'to per-item cfgs; fixed per-item and pinned clean here. --lib: the ' +
      'root tests/benches/examples do not compile under this combination ' +
      '(the sol_f1 negative-boundary probe is a deliberate compile-fail).',
  },
  {
    id: 'check-perf-gate-iai-default',
    kind: 'check',
    features: 'production bench-internals internals',
    target: { flag: '--bench', name: 'perf_gate_iai' },
    note:
      'R29-16/task #447 escape: this is scripts/iai.mjs\'s own ' +
      'DEFAULT_FEATURES and npm run check\'s LAST step, yet was never an ' +
      'independent standalone CI row — a build break here (4x E0433, missing ' +
      'virgin-zero-skip stub) shipped undetected for a full round. ' +
      '`internals` added (R34-3/task #522): `perf_gate_iai.rs` reaches ' +
      'sefer_alloc::registry::bootstrap / HeapCore / HeapRegistry directly.',
  },
  {
    id: 'test-internals-boundary-no-internals',
    kind: 'test',
    features: 'alloc-core alloc-global alloc-decommit',
    target: { flag: '--test', name: 'r34_3_internals_boundary_api' },
    note:
      'R34 review finding F1 (P2, docs/reviews/2026-08-05-round34-readonly-review.md §5): ' +
      '`tests/r34_3_internals_boundary_api.rs` exists to prove the stable ' +
      'crate-root re-exports resolve WITHOUT `internals`, but every other ' +
      'row that satisfies its `#![cfg(all(alloc-core, alloc-global, ' +
      'alloc-decommit))]` also turns `internals` on (where every name ' +
      'resolves regardless). This row runs the file under PLAIN `alloc-core ' +
      'alloc-global alloc-decommit` (NO `internals`) — the exact ' +
      'configuration the guard exists to test.',
  },
  {
    id: 'test-alloc-global-minimal-r5-01',
    kind: 'test',
    features: 'alloc-global',
    target: { flag: '--test', name: 'regression_r5_01_alloc_global_cross_thread' },
    note:
      'R5-01: minimal public GlobalAlloc feature set (no internals) must ' +
      'route cross-thread frees.',
  },
  {
    id: 'check-alloc-core-decommit-internals-warnings',
    kind: 'check',
    features: 'alloc-core alloc-decommit internals',
    env: { RUSTFLAGS: '-D warnings' },
    note:
      'R1-08 (docs/reviews/2026-09-28-005939-src-review-oxx-round-1.md): ' +
      '`alloc-core alloc-decommit internals` (no `alloc-global`/`alloc-xthread`) ' +
      'produced 10 unused_imports/dead_code warnings — under `internals` the ' +
      "externally-visible `pub mod alloc_core` (src/lib.rs) carries no blanket " +
      "`#[allow(dead_code, unused_imports)]` the way its `pub(crate)` " +
      '(non-`internals`) sibling does, so a handful of items/imports whose only ' +
      'real callers live in `registry` (which itself requires `alloc-global`) ' +
      'or in `alloc-xthread`-gated code went unused here. Fixed by precise ' +
      "cfg-gating (`alloc-global`/`alloc-xthread`/`fastbin`) instead of a " +
      'blanket allow, so this row is `-D warnings` clean without hiding a real ' +
      'future warning in this combination. Verified RED pre-fix (`RUSTFLAGS=' +
      '"-D warnings" cargo check --features "alloc-core alloc-decommit ' +
      'internals"` on the pre-fix tree: 10 errors, one per warning).',
  },
  // R8 cutover: actual terminal producer/owner/service behavior across the
  // policy boundaries. bench-internals arms fallback/startup/unwind oracles.
  // Keep these here so local and CI invocations cannot diverge.
  {
    id: 'test-r8-minimal-global',
    kind: 'test',
    features: 'alloc-global internals bench-internals misuse-checks',
    note: 'Terminal global allocation, owner sidecar misses and autonomous maintenance without fastbin/decommit/directory. misuse-checks: the duplicate-record cases need the rejecting guards.',
  },
  {
    id: 'test-r8-fastbin-no-decommit',
    kind: 'test',
    features: 'fastbin internals bench-internals misuse-checks',
    note: 'Magazine terminal publication/consumption and ownerless Large retirement without decommit. misuse-checks: the duplicate-record cases need the rejecting guards.',
  },
  {
    id: 'test-r8-production',
    kind: 'test',
    features: 'production internals bench-internals',
    note: 'Shipping sidecar/owner/service path, including ownerless Small release without any future alloc or claim.',
  },
  {
    id: 'test-production-misuse-checks',
    kind: 'test',
    features: 'production misuse-checks alloc-stats internals bench-internals',
    note: 'The production bundle with the checks that reject a contract violation (off in production since NL-9): runs every test whose subject is a rejection (double free, interior or foreign pointer, oversized old layout), which is gated on misuse-checks and does not run in the rows above.',
  },
  {
    id: 'test-r8-hardened-numa-directory',
    kind: 'test',
    features: 'production hardened numa-aware internals bench-internals',
    note: 'Terminal geometry, owner consumption and maintenance with hardened checks, NUMA and directory routing.',
  },
  {
    id: 'test-r8-large-geometry-policies',
    kind: 'test',
    features: 'production exact-span-large large-reserved-capacity internals bench-internals',
    note: 'Biased Large alignment and retirement with exact spans and reserved-capacity grow/shrink.',
  },
  // P332a (task #332 stage A): the Small/medium → Large promotion origin
  // probe (tests/p332a_medium_promotion_reallocmove.rs) requires
  // `medium-classes` and the ABSENCE of `exact-span-large`/`numa-aware`
  // (that is exactly where `try_promote_to_large` is compiled and called),
  // so no existing row reaches it: `test-r8-large-geometry-policies` is
  // `exact-span-large` (and omits `medium-classes`), and the
  // `ci-test-hardened` clippy row is not a `cargo test` row at all.
  // `production` supplies alloc-global/alloc-xthread/alloc-decommit (plus
  // fastbin/directory) WITHOUT exact-span-large or numa-aware, so this
  // exact string satisfies every `#![cfg]` gate of the promotion test.
  {
    id: 'test-p332a-medium-promotion-reallocmove',
    kind: 'test',
    features: 'production medium-classes internals bench-internals',
    target: { flag: '--test', name: 'p332a_medium_promotion_reallocmove' },
    note: 'P332a/task #332 stage A: the ONLY row that compiles+runs tests/p332a_medium_promotion_reallocmove.rs — the actual HeapCore try_promote_to_large destination must submit exactly one ReallocMove advice attempt (and no Alloc attempt). Deliberately NOT exact-span-large/numa-aware: the promotion leg is compiled out there (medium_promotion_reachable gate); alloc-global/alloc-decommit come via production.',
  },
  {
    id: 'test-r6-t40-sidecar-system-alloc',
    kind: 'test',
    features: 'production internals bench-internals',
    target: { flag: '--test', name: 'r6_t40_sidecar_system_alloc' },
    note: 'B4-R6 A/B v1: System.alloc_zeroed for the 41 KiB sidecar lost to explicit initialization (+245 Ir per registration, glibc malloc+memset); r6_t40 asserts the non-zeroed accounting.',
  },
  {
    id: 'test-r8-large-commit-failure',
    kind: 'test',
    features: 'alloc-core internals lazy-commit-fault-injection',
    target: { flag: '--test', name: 'r8_large_alignment' },
    note: 'Native real commit-failure rollback for biased Large reservations, deliberately without numa-aware: eager NUMA reservation bypasses lazy-commit fault injection.',
  },
  {
    id: 'test-j13b-thp-injected-pre-syscall',
    kind: 'test',
    features: 'production internals bench-internals lazy-commit-fault-injection',
    target: { flag: '--test', name: 'j13b_thp_injected_pre_syscall' },
    note: 'Large THP advice: an injected pre-syscall madvise failure returns the budget charge. Deliberately without numa-aware (the mechanism is compiled out there) and Linux-only.',
  },
  {
    id: 'test-j13b-thp-release-failure-retention',
    kind: 'test',
    features: 'production internals bench-internals lazy-commit-fault-injection',
    target: { flag: '--test', name: 'j13b_thp_release_failure_retains_charge' },
    note: 'Linux native root accounting: a backend-result surrogate release failure retains charge and prevents budget readmission; not kernel-refusal evidence.',
  },
  {
    id: 'test-j13b-control-premise-recovery',
    kind: 'test',
    features: 'production internals bench-internals lazy-commit-fault-injection',
    target: { flag: '--test', name: 'j13b_control_premise_recovery' },
    note: 'The only row exercising the injected no-THP-premise failure/recovery binary (Linux-only body, deliberately without numa-aware, mirroring test-j13b-thp-injected-pre-syscall).',
  },
  {
    id: 'test-j13b-control-sampler-recovery',
    kind: 'test',
    features: 'production internals bench-internals lazy-commit-fault-injection',
    target: { flag: '--test', name: 'j13b_control_sampler_recovery' },
    note: 'The only row exercising the injected-residency-sampler failure/recovery binary (Linux-only body, deliberately without numa-aware, mirroring test-j13b-thp-injected-pre-syscall).',
  },
  {
    id: 'test-j13b-control-concurrent-ordinal',
    kind: 'test',
    features: 'production internals bench-internals',
    target: { flag: '--test', name: 'j13b_control_concurrent_ordinal' },
    note: 'The only row exercising concurrent competing eligible allocations through the process-global ordinal via the installed GlobalAlloc (Linux-only body, deliberately without numa-aware); asserts aligned full-cohort counts and exactly-once observations.',
  },
  {
    id: 'test-j13b-control-reserved-capacity-invalidation',
    kind: 'test',
    features: 'production large-reserved-capacity internals bench-internals',
    target: { flag: '--test', name: 'j13b_control_reserved_capacity_invalidation' },
    note: 'The only row exercising the reserved-capacity + exact-span invalidation boundary (successful in-place reserved grow accounts once; failed grow preserves the token for the moving leg), deliberately without numa-aware.',
  },
  {
    id: 'test-j13b-control-oom-shrink-invalidation',
    kind: 'test',
    features: 'production internals bench-internals lazy-commit-fault-injection',
    target: { flag: '--test', name: 'j13b_control_oom_shrink_invalidation' },
    note: 'The only row exercising the registry OOM-shrink fallback accounting (success and failed-premise tokens consumed exactly once; a truly failed growth realloc preserves telemetry), deliberately without numa-aware.',
  },
  {
    id: 'test-j13b-control-ticket-log-capture-bounds',
    kind: 'test',
    features: 'production internals bench-internals',
    target: { flag: '--test', name: 'j13b_control_ticket_log_capture_bounds' },
    note: 'The only row exercising the diagnostic ticket-log capture bounds (production packer/gate threshold and marker-0 rejection through the pure hooks, plus a real 129-record window rejected as over-cap through the installed GlobalAlloc), deliberately without numa-aware.',
  },
  {
    id: 'test-j13b-learning-cell-native',
    kind: 'test',
    features: 'production internals bench-internals',
    target: { flag: '--test', name: 'loom_thp_learning_cell' },
    note: 'Native actual-source estimator cell: coherent pair, serial math equivalence, group isolation and accepted-update conservation. The separate Loom row executes its interleaving oracle.',
  },
  {
    id: 'test-j13b-learning-contention-bound',
    kind: 'test',
    features: 'production internals bench-internals',
    target: { flag: '--test', name: 'j13b_learning_contention_bound' },
    note: 'Forces the actual cell CAS seam to reject all eight attempts; proves bounded termination, rejection and unchanged estimator state.',
  },
  {
    id: 'test-j13b-learning-runtime',
    kind: 'test',
    features: 'production internals bench-internals',
    target: { flag: '--test', name: 'j13b_learning_runtime' },
    note: 'Actual fresh controls drive the resolved custom gradient through sparse shrink, zero-share suppression, dense recovery and group isolation; asserts real advice activation, not just reported shares.',
  },
  {
    id: 'test-j13b-cadence-pure',
    kind: 'test',
    features: 'production internals bench-internals',
    target: { flag: '--test', name: 'j13b_cadence_pure' },
    note: 'Actual-source pure cadence arithmetic: level-0 identity with the fixed selector, subset and exact-rate properties at every level, gap bound, decorrelation, wrap totality, run/level/agreement transitions.',
  },
  {
    id: 'test-j13b-cadence-cell-native',
    kind: 'test',
    features: 'production internals bench-internals',
    target: { flag: '--test', name: 'loom_thp_cadence_cell' },
    note: 'Native actual-source cadence cell: run/level transitions, saturation, disagreement reset, reserved-bit preservation, bench-internals pin. The separate Loom row executes its interleaving oracles.',
  },
  {
    id: 'test-j13b-cadence-contention-bound',
    kind: 'test',
    features: 'production internals bench-internals',
    target: { flag: '--test', name: 'j13b_cadence_contention_bound' },
    note: 'Forces the actual cadence cell CAS seam to reject all eight attempts; proves a bounded droppable agreement while the disagreement reset still lands (wait-free fetch_and).',
  },
  {
    id: 'test-j13b-cadence-native',
    kind: 'test',
    features: 'production internals bench-internals',
    target: { flag: '--test', name: 'j13b_cadence_native' },
    note: 'Actual Auto controls: the level rises under agreeing dense controls, thins real selections to one per 16 ordinals at level 1 (oracle-checked ticket by ticket) and resets to level 0 on the first disagreeing control; other groups stay untouched.',
  },
  // Task #388/#420 (carve-first flag): the `carve-first`-gated test files
  // compile only under `carve-first` (+ `internals`; + `bench-internals` for
  // the p388/p419 oracle files; + `virgin-zero-skip` for
  // `p419_carve_virgin_zeroed`). No pre-existing row turned the feature on,
  // so without these rows the entire carve-first test set had ZERO per-PR
  // coverage — the exact escape class of R29-16's missing
  // `virgin-zero-skip` stub. All rows are check/test kind on purpose: CI
  // runs the check/test rows via the sharded runner, while `clippy`-kind
  // rows are hand-transcribed into ci.yml and checked by
  // `tests/ci_clippy_matrix_consistency.rs` (the proposed ci.yml clippy row
  // is recorded in docs/perf/P420_CARVE_FIRST_IMPLEMENTATION_NOTES.md §9a).
  {
    id: 'check-carve-first-tests',
    kind: 'check',
    features: 'carve-first internals bench-internals virgin-zero-skip lazy-commit-fault-injection',
    // #420 (follow-up): `--tests` makes this broad row actually COMPILE the
    // integration test targets (not just lib/bins); without it the broad row
    // never reaches tests/p388_carve_first_flag.rs / tests/p419_carve_*.rs.
    extraArgs: ['--tests'],
    note:
      '#388/#420: broad feature-conjunction row — `cargo check --tests` with ' +
      'this feature string checks the lib/bins targets AND compiles the ' +
      'integration test targets (tests/p388_carve_first_flag.rs + ' +
      'tests/p419_carve_*.rs) via the `--tests` extraArg. The explicit ' +
      'per-test `--test <name>` rows below REMAIN: each RUNS its file and ' +
      'carries that file\'s exact cfg conjunction. ' +
      '`virgin-zero-skip` member: p419_carve_virgin_zeroed cfg-gates on it; ' +
      'without a row carrying the exact string, a missing stub/feature edge ' +
      'ships undetected (the R29-16 escape class). ' +
      '`lazy-commit-fault-injection` member: the lazy-commit fault tests in ' +
      'the p419 carve files are cfg-gated on it, so this row must carry it to ' +
      'compile those genuine fault cases where cfg allows.',
  },
  {
    id: 'test-p388-carve-first-flag',
    kind: 'test',
    features: 'carve-first internals bench-internals',
    target: { flag: '--test', name: 'p388_carve_first_flag' },
    note:
      '#388/#420: the only row that runs tests/p388_carve_first_flag.rs — ' +
      'the public-face pin of the process-level first-config-wins ' +
      '`carve_first` switch (SeferAlloc::with_sefer_config + the passive ' +
      'readback/counters diagnostics). One #[test] per file by design ' +
      '(process-global atomics require serialization).',
  },
  {
    id: 'test-p419-carve-result-contract',
    kind: 'test',
    features: 'carve-first internals lazy-commit-fault-injection',
    target: { flag: '--test', name: 'p419_carve_result_contract' },
    note:
      '#388/#420: the only row that runs tests/p419_carve_result_contract.rs ' +
      '— the three-outcome refill contract (carved / capacity-miss / ' +
      'resource-failure) behind the carve-first MAG refill selection. ' +
      '`lazy-commit-fault-injection` member: the ' +
      'commit_charge_failure_is_resource_failure_not_capacity_miss test ' +
      'cfg-gates on it (plus Windows/non-NUMA), so this row must carry it to ' +
      'run that genuine lazy-commit fault case where cfg allows.',
  },
  {
    id: 'test-p419-carve-virgin-zeroed',
    kind: 'test',
    features: 'carve-first internals virgin-zero-skip bench-internals',
    target: { flag: '--test', name: 'p419_carve_virgin_zeroed' },
    note:
      '#388/#420: the only row that runs tests/p419_carve_virgin_zeroed.rs — ' +
      'carve-first refilled blocks must satisfy the alloc_zeroed zeroing ' +
      'guarantee even when the virgin-zero-skip fill elision is compiled in. ' +
      '`bench-internals` member: the file crate-level cfg requires it, and ' +
      'the MAG-path test reads dbg_carve_first_readback/counters (both ' +
      'bench-internals-gated) — without it the MAG test is compiled out and ' +
      'the row runs an empty binary.',
  },
  // Task #388/#420: per-test rows for the four remaining carve-first test
  // files, each matching that file's crate-level `#![cfg(feature = ...)]`
  // conjunction; `bench-internals` is added where a bench-internals-gated
  // test inside the file must NOT be compiled out by its row.
  {
    id: 'test-p419-carve-free-before-bump',
    kind: 'test',
    features: 'carve-first bench-internals',
    target: { flag: '--test', name: 'p419_carve_free_before_bump' },
    note:
      '#388/#420: the only row that runs tests/p419_carve_free_before_bump.rs ' +
      '— free-before-bump order OFF vs ON as a real address postcondition ' +
      'counterfactual (OFF reuses the freed block via discovery; ON serves ' +
      'bump-fresh blocks). Features = the file crate-level cfg: carve-first ' +
      '+ bench-internals.',
  },
  {
    id: 'test-p419-carve-sidecar-prepare-retry',
    kind: 'test',
    features: 'carve-first internals bench-internals lazy-commit-fault-injection',
    target: { flag: '--test', name: 'p419_carve_sidecar_prepare_retry' },
    note:
      '#388/#420: the only row that runs tests/p419_carve_sidecar_prepare_retry.rs ' +
      '— sidecar prepare / retained-leaf acceptance and the no-retry rule ' +
      'after a carve-first attempt (partial prepare is not proven ' +
      'retry-idempotent). Features = the file crate-level cfg (carve-first ' +
      '+ internals) plus `bench-internals`: the Stage-2 MAG-refill ' +
      'instrumented test (dbg_carve_first_counters + the fault hook) is ' +
      'bench-internals-gated and must not be compiled out by its row, and ' +
      '`lazy-commit-fault-injection`: the ' +
      'failure_outcome_leaves_no_new_issued_blocks test cfg-gates on it ' +
      '(plus Windows), so this row runs that genuine lazy-commit fault case ' +
      'where cfg allows.',
  },
  {
    id: 'test-p419-carve-outer-rescue-retry',
    kind: 'test',
    features: 'carve-first internals bench-internals lazy-commit-fault-injection',
    target: { flag: '--test', name: 'p419_carve_outer_rescue_retry' },
    note:
      '#388/#420: the only row that runs tests/p419_carve_outer_rescue_retry.rs ' +
      '— the outer rescue/retry protocol driven to real outcomes through the ' +
      'production GlobalAlloc face. COVERAGE IS PARTIAL, NOT A FULL PIN: what ' +
      'the file covers is the reserve-failure rollback arm (progress-zero / ' +
      'no-progress rescue drains: rollback with no retry) and the no-ingress ' +
      'success and resource-failure arms (rollback counted, no retry). The ' +
      'POSITIVE-PROGRESS rescue-retry arm (retry ONLY on capacity miss after a ' +
      'progress-making rescue drain, exactly once) is NOT exercised by the ' +
      'tests and its reachability is NOT established — this row pins the file ' +
      'compile/run, not that behavior. Features = the file crate-level cfg: ' +
      'carve-first + bench-internals, plus `internals`: the resource_no_retry ' +
      'test cfg-gates on `internals` (alongside ' +
      'lazy-commit-fault-injection + windows + not(miri)), so without this ' +
      'member that test is compiled out of the row. Windows-only fault test ' +
      'caveat: `child_resource_no_retry` is `windows`-gated, so it is NOT ' +
      'exercised when this matrix runs on Ubuntu — running that fault case ' +
      'must be assigned to a Windows runner by the owner.',
  },
  {
    id: 'test-p419-carve-config',
    kind: 'test',
    features: 'carve-first bench-internals',
    target: { flag: '--test', name: 'p419_carve_config' },
    note:
      '#388/#420: the only row that runs tests/p419_carve_config.rs — the ' +
      'Stage-1 `carve_first` config switch: default OFF, true readback ' +
      'through the cold chain, first-config-wins conflict absorption. ' +
      'Features = the file crate-level cfg: carve-first + bench-internals.',
  },
];

/** Sentinel used in `features` to mean "--all-features" rather than a literal
 * feature-string value (there is no single feature named "__all__"). */
export const ALL_FEATURES_SENTINEL = '__all__';

/**
 * Resolve one row's cargo args for a given `kind`-appropriate subcommand.
 * Centralizes the "how do --features / --bench / target flags get built"
 * logic so `check-all.mjs` and `run-check-matrix.mjs` build byte-identical
 * argv from the same row.
 */
export function rowToCargoArgs(row) {
  const args = [];
  if (row.kind === 'clippy') {
    args.push('clippy');
    if (row.target) {
      args.push(row.target.flag, row.target.name);
    } else if (row.libOnly) {
      // R34-3 (task #522): `--lib` (not `--all-targets`) scopes this row to
      // the actual shipped-library semver surface — used for the plain
      // `production` (no `internals`) row, since `tests/`'s ~106 files that
      // reach `alloc_core`/`global`/`registry` directly cannot compile
      // without `internals` and `--all-targets` would therefore fail for a
      // reason unrelated to what this row exists to check (whether the
      // LIBRARY compiles clean under the actual shipping default).
      args.push('--lib');
    } else {
      args.push('--all-targets');
    }
  } else if (row.kind === 'check') {
    args.push('check');
    if (row.target) {
      args.push(row.target.flag, row.target.name);
    }
  } else if (row.kind === 'test') {
    args.push('test');
    if (row.target) {
      args.push(row.target.flag, row.target.name);
    }
  } else {
    throw new Error(`unknown check kind: ${row.kind}`);
  }

  if (row.features === ALL_FEATURES_SENTINEL) {
    args.push('--all-features');
  } else if (row.features) {
    args.push('--features', row.features);
  }

  // Validated extraArgs (e.g. `--tests` on the broad carve-first check row):
  // appended after the normal subcommand/target/features flags and BEFORE
  // any clippy `--` passthrough. Items must be nonempty strings and become
  // literal argv entries — no shell strings are built here.
  if (row.extraArgs !== undefined) {
    if (
      !Array.isArray(row.extraArgs) ||
      row.extraArgs.some((a) => typeof a !== 'string' || a === '')
    ) {
      throw new Error(
        `extraArgs must be an array of nonempty strings (row ${row.id ?? '?'})`,
      );
    }
    args.push(...row.extraArgs);
  }

  if (row.kind === 'clippy') {
    args.push('--', '-D', 'warnings');
  }

  return args;
}

/** Human-readable label for a row, used in log headers. */
export function rowLabel(row) {
  const feat =
    row.features === ALL_FEATURES_SENTINEL
      ? '--all-features'
      : row.features
        ? `--features "${row.features}"`
        : '(default features)';
  const target = row.target ? ` ${row.target.flag} ${row.target.name}` : '';
  const env = row.env
    ? ` [env: ${Object.entries(row.env)
        .map(([k, v]) => `${k}="${v}"`)
        .join(' ')}]`
    : '';
  return `${row.kind}${target} ${feat}${env}`;
}

// --- Shard distribution inputs ---
//
// Measured wall-clock seconds (including cleanup) for the NON-clippy
// PER_PR_ROWS, in manifest order, from CI job 135087709698 (run
// 44385142496), in ms. Clippy rows are hand-run named CI steps (R31-11) and
// are never sharded, so they carry no entry. Looked up via Object.hasOwn /
// Map only — no ordering constraints on this map.
export const ROW_COST_MS = {
  'check-perf-gate-iai-default': 37861,
  'test-internals-boundary-no-internals': 10920,
  'test-alloc-global-minimal-r5-01': 1496,
  'check-alloc-core-decommit-internals-warnings': 704,
  'test-r8-minimal-global': 220549,
  'test-r8-fastbin-no-decommit': 215629,
  'test-r8-production': 256037,
  'test-production-misuse-checks': 260200,
  'test-r8-hardened-numa-directory': 228098,
  'test-r8-large-geometry-policies': 255478,
  'test-r6-t40-sidecar-system-alloc': 175,
  'test-r8-large-commit-failure': 849,
  'test-j13b-thp-injected-pre-syscall': 1694,
  'test-j13b-thp-release-failure-retention': 192,
  'test-j13b-control-premise-recovery': 215,
  'test-j13b-control-sampler-recovery': 200,
  'test-j13b-control-concurrent-ordinal': 225,
  'test-j13b-control-reserved-capacity-invalidation': 304,
  'test-j13b-control-oom-shrink-invalidation': 227,
  'test-j13b-control-ticket-log-capture-bounds': 214,
  'test-j13b-learning-cell-native': 221,
  'test-j13b-learning-contention-bound': 162,
  'test-j13b-learning-runtime': 239,
  'test-j13b-cadence-pure': 280,
  'test-j13b-cadence-cell-native': 256,
  'test-j13b-cadence-contention-bound': 180,
  'test-j13b-cadence-native': 271,
};
export const MIN_SHARDS = 1;
export const MAX_SHARDS = 6;
// Shard 1's CI job also runs the one-time guard scripts, so its greedy
// placement starts with this preloaded cost.
export const SEED_SHARD_1_MS = 4000;
// Conservative fallbacks for rows added after this table was measured: an
// untargeted `test` row compiles and runs the whole `tests/` tree for its
// feature set (minutes); everything else is assumed small. Both positive.
export const UNMEASURED_UNTARGETED_TEST_COST_MS = 260000;
export const UNMEASURED_SMALL_COST_MS = 5000;

const ROW_COST = new Map(Object.entries(ROW_COST_MS));

/** Rows eligible for sharding: exactly the check- and test-kind rows. */
export function shardableRows() {
  return PER_PR_ROWS.filter((r) => r.kind === 'check' || r.kind === 'test');
}

/** Highest admissible shard count for the current manifest. */
export function maxShardCount() {
  return Math.min(MAX_SHARDS, shardableRows().length);
}

/** Measured cost of a row, or its documented positive fallback. */
export function rowCostMs(row) {
  const measured = ROW_COST.get(row.id);
  if (measured !== undefined) {
    if (!Number.isSafeInteger(measured) || measured <= 0) {
      throw new Error(`shard weights: non-positive weight for ${row.id}`);
    }
    return measured;
  }
  return row.kind === 'test' && !row.target
    ? UNMEASURED_UNTARGETED_TEST_COST_MS
    : UNMEASURED_SMALL_COST_MS;
}

/**
 * Deterministic LPT (largest-cost-first) distribution: rows are placed in
 * decreasing cost (ties by manifest order) into the bin with the lowest
 * estimated load (ties by lowest shard index). One safeguard for a future
 * all-tiny row set: an empty bin is forced exactly when the unassigned
 * entries equal the number of still-empty bins, so no shard can end up
 * empty. Each shard's rows are returned in manifest order.
 */
export function distributeShards(rows, n) {
  if (!Array.isArray(rows) || rows.length === 0) {
    throw new Error('shard input: row set is empty');
  }
  const seen = new Set();
  for (const row of rows) {
    if (typeof row?.id !== 'string' || !row.id) {
      throw new Error('shard input: row without a string id');
    }
    if (seen.has(row.id)) {
      throw new Error(`shard input: duplicate row id: ${row.id}`);
    }
    seen.add(row.id);
  }
  const maxN = Math.min(MAX_SHARDS, rows.length);
  if (!Number.isInteger(n) || n < MIN_SHARDS || n > maxN) {
    throw new Error(`shard count ${n} out of range 1..${maxN}`);
  }
  const order = rows
    .map((row, i) => ({ i, cost: rowCostMs(row) }))
    .sort((a, b) => b.cost - a.cost || a.i - b.i);
  const bins = Array.from({ length: n }, () => ({ load: 0, idx: [] }));
  bins[0].load = SEED_SHARD_1_MS;
  let unassigned = order.length;
  for (const e of order) {
    const emptyBins = bins.filter((b) => b.idx.length === 0);
    let best;
    if (emptyBins.length > 0 && unassigned === emptyBins.length) {
      // Only-empty-left safeguard: every remaining entry must seed a bin.
      best = bins.indexOf(emptyBins[0]);
    } else {
      best = 0;
      for (let s = 1; s < n; s++) {
        if (bins[s].load < bins[best].load) best = s;
      }
    }
    bins[best].idx.push(e.i);
    bins[best].load += e.cost;
    unassigned--;
  }
  return bins.map((b) => b.idx.sort((a, z) => a - z).map((i) => rows[i]));
}

/** Distribute the real manifest's shardable rows into n shards. */
export function selectShards(n) {
  return distributeShards(shardableRows(), n);
}

/**
 * Strict canonical `i/n` shard spec: 1-based, digits without leading
 * zeros, range-validated against the admissible shard count.
 */
export function parseShardSpec(spec) {
  const match = /^([1-9][0-9]*)\/([1-9][0-9]*)$/.exec(spec ?? '');
  if (!match) {
    throw new Error(`--shard must be <index>/<total> (1-based), got: ${spec}`);
  }
  const index = Number(match[1]);
  const total = Number(match[2]);
  const max = maxShardCount();
  if (total < MIN_SHARDS || total > max) {
    throw new Error(`--shard total ${total} out of range 1..${max}`);
  }
  if (index < 1 || index > total) {
    throw new Error(`--shard index ${index} out of range for total ${total}`);
  }
  return { index, total };
}

/** Select one shard's rows from the real manifest. Throws on bad input. */
export function selectShardRows(spec) {
  const { index, total } = parseShardSpec(spec);
  return selectShards(total)[index - 1];
}

/**
 * Single-sourced cargo argv (WITHOUT the leading 'cargo') for a row. The
 * runner's execution path and every --list surface build their args here
 * and only here, so a dry-run list can never drift from what is spawned.
 * `keepGoing` prepends --no-fail-fast to test rows.
 */
export function cargoArgv(row, { keepGoing = false } = {}) {
  const args = rowToCargoArgs(row);
  if (keepGoing && row.kind === 'test') args.splice(1, 0, '--no-fail-fast');
  return args;
}

/** Safe list entry for one row: id, cargo argv, env (always an object). */
export function rowListEntry(row) {
  return { id: row.id, argv: cargoArgv(row), env: row.env ?? {} };
}

// --- Manifest selftest and read-only CLI (--selftest / --list). This module
// is imported by the runner and check-all.mjs, so nothing here runs at
// import time; only when this file is the entry point. Never invokes cargo.
import { ok, deepStrictEqual, throws } from 'node:assert/strict';
import { resolve as pathResolve } from 'node:path';
import { pathToFileURL } from 'node:url';

function isMain() {
  return (
    Boolean(process.argv[1]) &&
    import.meta.url === pathToFileURL(pathResolve(process.argv[1])).href
  );
}

function runSelftest() {
  const rows = shardableRows();
  const max = maxShardCount();
  ok(max >= MIN_SHARDS && max <= MAX_SHARDS, `admissible count ${max}`);
  const known = new Set(rows.map((r) => r.id));
  ok(known.size === rows.length, 'unique shardable row ids');
  for (const [id, v] of Object.entries(ROW_COST_MS)) {
    ok(known.has(id), `weight key is a real row: ${id}`);
    ok(Number.isSafeInteger(v) && v > 0, `positive integer weight: ${id}`);
  }
  for (let n = 1; n <= max; n++) {
    const a = selectShards(n);
    deepStrictEqual(a, selectShards(n), `n=${n} stable across calls`);
    ok(a.length === n, `n=${n} returned exactly ${n} shards`);
    ok(a.every((s) => s.length > 0), `n=${n} no empty shard`);
    const pos = new Map(rows.map((r, i) => [r.id, i]));
    for (const shard of a) {
      for (let i = 1; i < shard.length; i++) {
        ok(
          pos.get(shard[i - 1].id) < pos.get(shard[i].id),
          `n=${n} shard rows follow manifest order`,
        );
      }
    }
    const flat = a.flat().map((r) => r.id);
    deepStrictEqual(
      [...flat].sort(),
      rows.map((r) => r.id).sort(),
      `n=${n} exact partition (set equality, disjoint)`,
    );
    // The shared runner path: same selection, reached via the spec string.
    deepStrictEqual(
      selectShardRows(`${n}/${n}`),
      a[n - 1],
      `n=${n} selectShardRows agrees with selectShards`,
    );
  }
  throws(() => distributeShards([], 1), 'empty row set');
  throws(() => distributeShards([...rows, rows[0]], 1), 'duplicate row id');
  throws(() => distributeShards(rows, 0), 'n below range');
  throws(() => distributeShards(rows, rows.length + 1), 'n above rows');
  throws(() => distributeShards(rows, MAX_SHARDS + 1), 'n above max');
  throws(() => distributeShards(rows, 1.5), 'non-integer n');
  ok(rowCostMs({ id: 'zz', kind: 'test' }) === UNMEASURED_UNTARGETED_TEST_COST_MS, 'untargeted test fallback');
  ok(rowCostMs({ id: 'zz', kind: 'test', target: { flag: '--test', name: 'x' } }) === UNMEASURED_SMALL_COST_MS, 'targeted test fallback');
  ok(rowCostMs({ id: 'zz', kind: 'check' }) === UNMEASURED_SMALL_COST_MS, 'check fallback');
  const bad = ['0/3', '4/3', '2', '01/3', '2/03', '2/0', 'a/b', '2/3/4', '', '2/9'];
  for (const spec of bad) throws(() => parseShardSpec(spec), `malformed spec ${JSON.stringify(spec)}`);
  throws(() => parseShardSpec(`${max + 1}/${max + 1}`), 'total above range');
  deepStrictEqual(parseShardSpec('2/3'), { index: 2, total: 3 }, 'canonical spec parses');

  // #420: the broad carve-first check row must expose a standalone `--tests`
  // (compiles the integration test targets), and NO row's argv may ever
  // contain an undefined-derived value.
  const broad = PER_PR_ROWS.find((r) => r.id === 'check-carve-first-tests');
  ok(broad, 'broad row exists');
  ok(
    cargoArgv(broad).includes('--tests'),
    'broad row argv carries standalone --tests',
  );
  for (const row of PER_PR_ROWS) {
    ok(
      cargoArgv(row).every((a) => typeof a === 'string' && a !== ''),
      `no undefined/non-string arg in ${row.id}`,
    );
  }
  // All rows except the broad one keep their previous argv (extraArgs is a
  // no-op for them): spot-check the exact canonical sequences.
  deepStrictEqual(
    cargoArgv(PER_PR_ROWS.find((r) => r.id === 'test-p388-carve-first-flag')),
    ['test', '--test', 'p388_carve_first_flag', '--features', 'carve-first internals bench-internals'],
    'per-test row argv unchanged',
  );
  deepStrictEqual(
    cargoArgv(PER_PR_ROWS.find((r) => r.id === 'clippy-production')),
    ['clippy', '--lib', '--features', 'production', '--', '-D', 'warnings'],
    'clippy row argv unchanged (-- passthrough last)',
  );
  // extraArgs validation: non-array, non-string, and empty-string members throw.
  throws(() => rowToCargoArgs({ kind: 'check', features: '', extraArgs: '--tests' }), 'extraArgs non-array');
  throws(() => rowToCargoArgs({ kind: 'check', features: '', extraArgs: [42] }), 'extraArgs non-string member');
  throws(() => rowToCargoArgs({ kind: 'check', features: '', extraArgs: [''] }), 'extraArgs empty member');

  console.log(`[check-matrix] selftest OK — shard counts 1..${max} (${rows.length} shardable rows)`);
}

function main(argvRest) {
  // Exact accepted shapes — anything else is a usage error (exit 2):
  //   [--selftest]
  //   [--list]
  //   --list --shard <i>/<n>
  if (argvRest.length === 1 && argvRest[0] === '--selftest') {
    return runSelftest();
  }
  if (
    argvRest.length === 1 &&
    argvRest[0] === '--list'
  ) {
    console.log(JSON.stringify(shardableRows().map(rowListEntry), null, 2));
    return;
  }
  if (
    argvRest.length === 3 &&
    argvRest[0] === '--list' &&
    argvRest[1] === '--shard'
  ) {
    const rows = selectShardRows(argvRest[2]);
    console.log(JSON.stringify(rows.map(rowListEntry), null, 2));
    return;
  }
  console.error(
    'usage: node scripts/check-matrix.mjs [--selftest] | [--list [--shard i/n]]',
  );
  process.exit(2);
}

if (isMain()) {
  try {
    main(process.argv.slice(2));
  } catch (err) {
    console.error(`[check-matrix] ${err.message}`);
    process.exit(2);
  }
}
