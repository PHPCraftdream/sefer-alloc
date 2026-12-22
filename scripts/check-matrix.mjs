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
  // --- P422 (task #391, `large-cache-idle-release`): feature-ON coverage. ---
  //
  // `large-cache-idle-release` is cfg-gated to
  // `all(large-cache-idle-release, not(large-cache-adaptive), not(numa-aware))`
  // (Cargo.toml's feature comment, P422 §3/§8), while `production` implies
  // `large-cache-adaptive` — so NO `production`-based row can ever compile the
  // idle API. Deliberately NO `clippy`-kind rows here: ci.yml's hand-listed
  // clippy job cannot be edited in this task, and
  // `tests/ci_clippy_matrix_consistency.rs` would fail 1:1 count parity; the
  // compiled-out-under-adaptive/numa cfg gate is instead exercised by the
  // existing `clippy-all-features` row (adaptive + numa both ON there) and the
  // explicit `check` row below proves the gate compiles clean (not stale) with
  // the feature ON alongside `numa-aware`.
  //
  // P422 follow-up: explicit feature-ON `check` rows under the
  // production-shaped bundle (below, after the test rows). `production`
  // implies `large-cache-adaptive`, so the cfg-gated idle API itself stays
  // compiled out, but the Cargo feature IS enabled (its non-gated code,
  // subcrate feature mirrors and dependency edges all compile); the rows pin
  // that exact enabled-feature string (plain and `exact-span-large` variants)
  // with warnings denied. They are `check` rows, not `clippy` rows: the
  // hand-listed `clippy` job of ci.yml sits at the structure limit of the
  // workflow file and `tests/ci_clippy_matrix_consistency.rs` pins it 1:1.
  {
    id: 'check-g1-wild-judge-idle-nonadaptive',
    kind: 'check',
    features:
      'alloc-global alloc-xthread alloc-decommit fastbin ' +
      'alloc-segment-directory primordial-lazy-commit small-pool-adaptive ' +
      'large-cache-extended large-cache-idle-release internals bench-internals',
    target: { flag: '--example', name: 'g1_wild_judge' },
    note:
      'P422 (task #422): the judge/example target built with the idle feature ' +
      'ON and large-cache-adaptive OFF — i.e. the production-shaped bundle ' +
      '(global + xthread + decommit + fastbin + directory + primordial lazy ' +
      'commit + small-pool-adaptive) plus `large-cache-extended` and ' +
      '`large-cache-idle-release`, WITHOUT `production` itself (production ' +
      'implies `large-cache-adaptive`, which cfg-excludes the idle API; the ' +
      'follow-up `check-production-idle-release*` rows pin the ' +
      '`production ... large-cache-idle-release` ENABLED-feature string with ' +
      'warnings denied, where the gated API is compiled out anyway). This is ' +
      'the intentional feature-OFF-of-adaptive compile ' +
      'gate for the shipping-shaped consumer.',
  },
  {
    id: 'check-idle-release-cfg-gate-numa',
    kind: 'check',
    features:
      'alloc-core large-cache-extended large-cache-idle-release numa-aware',
    env: { RUSTFLAGS: '-D warnings' },
    note:
      'P422 (task #422): proves the idle cfg gate stays COMPILE-CLEAN (not ' +
      'merely absent) when `large-cache-idle-release` is turned ON together ' +
      'with `numa-aware` — every idle-gated item must cfg-out without leaving ' +
      'an unused-import/dead-code warning, exactly the R1-08 class of escape ' +
      'the `-D warnings` env catches. (`large-cache-adaptive` + idle is the ' +
      'other excluded pairing and needs no row: `clippy-all-features` already ' +
      'builds that pairing via `--all-features`.)',
  },
  {
    id: 'test-large-cache-idle-release-nonadaptive',
    kind: 'test',
    features:
      'alloc-core large-cache-idle-release internals bench-internals ' +
      'lazy-commit-fault-injection',
    target: { flag: '--test', name: 'large_cache_idle_release' },
    note:
      'P422 (task #422): the ONLY row compiling/running the idle-release ' +
      'autotest in its base (non-exact-span) configuration — config-preservation, ' +
      'mode selection, release-count accounting and the zero-interval conflict ' +
      'test, all gated on `all(large-cache-idle-release, not(large-cache-adaptive), ' +
      'not(numa-aware))`, plus the `internals`/`bench-internals`-gated white-box ' +
      'tests. Deliberately minimal (no `exact-span-large`, no adaptive, no numa) ' +
      'so every cfg arm of the file that does not require exact spans runs here. ' +
      '`lazy-commit-fault-injection` (implying `alloc-lazy-commit`) is required ' +
      'IDENTICALLY on both rows of this target: the Linux THP charge-retention ' +
      'arms (`aligned_vmem::fault_injection`) are cfg-gated on it, and the ' +
      'companion success-once charge-return case lives in the same arm.',
  },
  {
    id: 'test-large-cache-idle-release-exact-span',
    kind: 'test',
    features:
      'alloc-core large-cache-extended large-cache-idle-release ' +
      'exact-span-large internals bench-internals ' +
      'lazy-commit-fault-injection',
    target: { flag: '--test', name: 'large_cache_idle_release' },
    note:
      'P422 (task #422): the same autotest target under `exact-span-large` (+' +
      '`large-cache-extended`), covering the file\'s one exact-span-gated arm ' +
      '(released byte delta equals the recorded span). Kept as a separate row ' +
      'rather than folding `exact-span-large` into the row above so the base ' +
      'row stays exactly the non-exact-span configuration the file documents. ' +
      '`lazy-commit-fault-injection` added IDENTICALLY to the base row (no ' +
      'feature difference between the two rows beyond `exact-span-large` + ' +
      '`large-cache-extended`): the Linux THP arms need it.',
  },
  {
    id: 'check-production-idle-release',
    kind: 'check',
    features: 'production large-cache-idle-release internals bench-internals',
    env: { RUSTFLAGS: '-D warnings' },
    note:
      'P422 (task #422): the shipping bundle with `large-cache-idle-release` ' +
      'ENABLED as a Cargo feature. `production` implies ' +
      '`large-cache-adaptive`, so the cfg-gated idle API itself stays ' +
      'compiled out; this row proves the enabled feature (its non-gated code ' +
      'and subcrate mirrors) compiles clean under the production bundle, ' +
      'exactly the string no prior row pinned.',
  },
  {
    id: 'check-production-idle-release-exact-span',
    kind: 'check',
    features:
      'production large-cache-idle-release exact-span-large internals bench-internals',
    env: { RUSTFLAGS: '-D warnings' },
    note:
      'P422 (task #422): the same enabled-feature pin plus ' +
      '`exact-span-large` (biased exact-span Large reservations), mirroring ' +
      'the exact-span variant of the `test-large-cache-idle-release-*` rows ' +
      'above.',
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
      '— the refill contract behind the carve-first MAG refill selection: ' +
      'the outcome enum has FOUR variants (Served / CapacityMiss / ' +
      'PreparedCommitMiss / ResourceFailure) mapped to THREE outward ' +
      'behavior buckets — Served; a clean Stage-0 fallthrough for either ' +
      'CapacityMiss or PreparedCommitMiss into exactly one ordinary legacy ' +
      'refill; and ResourceFailure/prepare refusal returning null ' +
      'immediately. Note that PreparedCommitMiss is NOT a capacity miss ' +
      'internally — it only shares the clean-fallthrough behavior, so the ' +
      'old carved / capacity-miss / resource-failure mapping is stale. ' +
      '`lazy-commit-fault-injection` member: the ' +
      'commit_charge_failure_is_prepared_commit_miss_not_capacity_miss test ' +
      'cfg-gates on it (plus Windows/non-NUMA). ' +
      'On Ubuntu this row therefore ' +
      'does NOT run that fault case; it runs on Windows via the ' +
      'ci-test-windows composite action (task #406), which executes the ' +
      '--exact named fault test and greps its harness line.',
  },
  {
    id: 'test-p419-carve-virgin-zeroed',
    kind: 'test',
    features: 'carve-first internals virgin-zero-skip bench-internals alloc-global lazy-commit-fault-injection',
    target: { flag: '--test', name: 'p419_carve_virgin_zeroed' },
    note:
      '#388/#420: the only row that runs tests/p419_carve_virgin_zeroed.rs — ' +
      'carve-first refilled blocks must satisfy the alloc_zeroed zeroing ' +
      'guarantee even when the virgin-zero-skip fill elision is compiled in. ' +
      '`bench-internals` member: the file crate-level cfg requires it, and ' +
      'the MAG-path test reads dbg_carve_first_readback/counters (both ' +
      'bench-internals-gated) — without it the MAG test is compiled out and ' +
      'the row runs an empty binary. Task #406: `alloc-global` + ' +
      '`lazy-commit-fault-injection` members added because the file\'s MAG ' +
      'commit-fault leg (mag_commit_miss_fallback_serves_zeroed_' +
      'virgin_blocks) is cfg-gated on exactly that conjunction (plus ' +
      'windows + not(numa-aware) + not(miri)) — without them that test is ' +
      'compiled out of the row. This row still runs on Ubuntu, where that ' +
      'Windows-only fault oracle is compiled out and never executed; the ' +
      'Windows ci-test-windows composite action (task #406) runs the exact ' +
      'fault test on windows-latest.',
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
      'commit_miss_outcome_leaves_no_new_issued_blocks test cfg-gates on it ' +
      '(plus Windows), so on Ubuntu this row does NOT run that fault case; ' +
      'it runs on Windows via the ci-test-windows composite action (task ' +
      '#406), which runs the file and greps both named fault tests ' +
      '(commit_miss_outcome_leaves_no_new_issued_blocks and ' +
      'stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place); ' +
      'the Stage-2 partial-prepare coverage is unchanged (partial prepare ' +
      'is still not proven retry-idempotent, no retry).',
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
      'success and resource-failure arms (rollback counted, no retry), plus ' +
      'the commit-miss fault scenarios commit_miss_free_before_bump and ' +
      'commit_miss_no_free_two_failures (Windows-gated fault children). The ' +
      'POSITIVE-PROGRESS rescue-retry arm (retry ONLY on capacity miss after a ' +
      'progress-making rescue drain, exactly once): this p419 row itself ' +
      'covers no positive-progress scenario; the dedicated test is now wired ' +
      'separately as test-p302-positive-rescue-retry, pending its Ubuntu CI ' +
      'receipt (no executed runtime claim yet). This p419 row pins the file ' +
      'compile/run, not that behavior. Features = the file crate-level cfg: ' +
      'carve-first + bench-internals, plus `internals`: the resource_no_retry ' +
      'test cfg-gates on `internals` (alongside ' +
      'lazy-commit-fault-injection + windows + not(miri)), so without this ' +
      'member that test is compiled out of the row. Windows action rows (task ' +
      '#406): the ci-test-windows composite action now runs this file on a ' +
      'windows-latest runner with the full feature string via five separate ' +
      'direct child invocations (never the parent subtest as one all-modes ' +
      'run): for each of the five P419_ORR_MODE values — reserve_fail_rollback, ' +
      'capacity_no_ingress, resource_no_retry, commit_miss_free_before_bump, ' +
      'commit_miss_no_free_two_failures — the parent libtest harness is run ' +
      'once per mode with `--exact p419_outer_rescue_retry_child --show-output` ' +
      'and the mode\'s own `P419_ORR_OK mode=...` marker is grepped — so the ' +
      '`child_resource_no_retry` fault child ' +
      'is exercised on Windows and this row runs on Ubuntu with that case ' +
      'compiled out, as recorded above. This does not change the ' +
      'POSITIVE-PROGRESS boundary: this p419 row itself covers no ' +
      'positive-progress scenario. The dedicated test is now wired separately ' +
      'as test-p302-positive-rescue-retry, pending its Ubuntu CI receipt (no ' +
      'executed runtime claim yet).',
  },
  {
    id: 'test-p302-positive-rescue-retry',
    kind: 'test',
    features: 'carve-first internals bench-internals',
    target: { flag: '--test', name: 'p302_positive_rescue_retry' },
    note:
      '#302 (task #423 test work): the only row that runs ' +
      'tests/p302_positive_rescue_retry.rs — the POSITIVE-PROGRESS rescue-retry ' +
      'arm of the carve-first MAG refill (the arm the p419 outer-rescue row ' +
      'above records as statically reachable but previously untested): a ' +
      'saturated SegmentTable plus pending remote Large ingress at HIGHER ' +
      'table indices than the four lowest-index live blockers, the bounded ' +
      '4-slot hot probe made deterministic by the scalar-only ' +
      '`HeapCore::dbg_set_large_hot_cursor(0)` steering hook (SAFE_MUTATORS ' +
      'row in scripts/dbg-hook-reviewed-surface.mjs), and the full rescue ' +
      'drain retiring the pending set so the single tagged retry serves ' +
      'nonnull (rescue_fallbacks delta == 2, rollbacks delta == 0). Features ' +
      '= the file crate-level cfg: carve-first + internals + bench-internals ' +
      '(carve-first implies fastbin/alloc-global/alloc-decommit, which the ' +
      'hook and the drain wrappers need). Cross-platform by design: the table ' +
      'saturation route is the REAL `table.register` failure (no ' +
      'fault-injection, no Windows-only lazy-commit hook), so no Windows ' +
      'action row is needed; `miri` is excluded by the file cfg (full-heap ' +
      'saturation is far beyond Miri). Runs on Ubuntu in this dedicated row.',
  },
  {
    id: 'test-p481-dense-defaults-off',
    kind: 'test',
    features: 'large-dense-levers internals bench-internals',
    target: { flag: '--test', name: 'p481_dense_defaults_off' },
    note:
      '#427 (P481): the dedicated row that runs tests/p481_dense_defaults_off.rs — with both default-off Large-cache dense handles (prefault_fresh_large, prefer_used_large_prefix) unpublished/false the allocator issues no prefault call, no selector work and no tie-break deviation (zero counters; the first-slot tie-break is unchanged). Features = the file crate-level cfg; miri, carve-first, numa-aware and exact-span-large are excluded by it.',
  },
  {
    id: 'test-p481-prefault-fresh-large',
    kind: 'test',
    features: 'large-dense-levers internals bench-internals',
    target: { flag: '--test', name: 'p481_prefault_fresh_large' },
    note:
      '#427 (P481): the dedicated row that runs tests/p481_prefault_fresh_large.rs — Handle A (MADV_POPULATE_WRITE prefault of the full base pages of a fresh ordinary Large payload): eligible calls == kernel-accepted activations, refusals == 0 on a supported Linux kernel (the counters are the activation oracle).',
  },
  {
    id: 'test-p481-prefer-used-large-prefix',
    kind: 'test',
    features: 'large-dense-levers internals bench-internals',
    target: { flag: '--test', name: 'p481_prefer_used_large_prefix' },
    note:
      '#427 (P481): the dedicated row that runs tests/p481_prefer_used_large_prefix.rs — Handle B (dense-prefix tie-break among equal best-fit Large-cache candidates) on the plain Large cache: the greater payload-prefix slot wins the tie (one hit, one deviation), equal histories keep the first-slot tie.',
  },
  {
    id: 'test-p481-dense-config-first-wins',
    kind: 'test',
    features: 'large-dense-levers internals bench-internals',
    target: { flag: '--test', name: 'p481_dense_config_first_wins' },
    note:
      '#427 (P481): the dedicated row that runs tests/p481_dense_config_first_wins.rs — first-config-wins publication of the two dense handles (default chains settle false via the if-unset helpers without counting; a later conflicting explicit config is absorbed and counted).',
  },
  {
    id: 'test-p481-prefer-used-prefix-production',
    kind: 'test',
    features: 'production large-dense-levers internals bench-internals',
    target: { flag: '--test', name: 'p481_prefer_used_large_prefix' },
    note:
      '#427 (P481): the same Handle B test under `production`, whose large-cache-adaptive implies large-cache-extended: this is the build that scans the extended slot array with the exact-fit early exit, where a selector ON must still consider EVERY slot (the first review of the P481 diff found the scan skipped every slot while ON; this row pins the fix).',
  },
  {
    id: 'test-p481-dense-defaults-off-production',
    kind: 'test',
    features: 'production large-dense-levers internals bench-internals',
    target: { flag: '--test', name: 'p481_dense_defaults_off' },
    note:
      '#427 (P481): the default-off invariance test under `production` + the P481 feature: with both handles false the production scan path (extended slots, adaptive early exit) behaves as before — zero prefault attempts, zero prefix hits, zero deviations.',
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
  {
    id: 'test-p621-conditional-s0',
    kind: 'test',
    features: 'carve-first internals bench-internals',
    extraArgs: ['--test', 'p621_bool_true_unconditional', '--test', 'p621_carve_first_cfg_exclusion',
      '--test', 'p621_conditional_mode_readback', '--test', 'p621_conditional_observe_counters',
      '--test', 'p621_default_no_behavior_change', '--test', 'p621_owner_change_resets_predictor', '--test', 'p621_s0b_refill_coverage'],
    note: 'Task #540 P621 S0/S0b: the only rows that RUN all seven tests/p621_*.rs files, including the new tests/p621_s0b_refill_coverage.rs (Option B: no Cargo.toml [[test]] entries; check-carve-first-tests only check --tests). Features = the minimal conjunction covering all seven file cfgs: carve-first implies alloc-global -> alloc-xthread, alloc-decommit, fastbin; internals+bench-internals cover the dbg hooks/readbacks. No target (one target cannot express 7 files); repeatable --test runs each file as its own process (process-global first-config-wins mode/counters, one #[test] per file).',
  },
  { id: 'test-p611-flush-mix', kind: 'test', features: 'flush-mix internals bench-internals',
    extraArgs: ['--test', 'p611_flush_mix_equivalence'],
    note: 'Task #559 P611 C1: the only row that RUNS tests/p611_flush_mix_equivalence.rs. The file excludes `hardened`, so --all-features compiles it to nothing.' },
  // P504 (task #444): the opt-in compact small-segment prefix is the real
  // Cargo feature `compact-segment-prefix` (OFF by default, NOT in
  // `production`). The feature is an EFFECTIVE-layout gate: in
  // `misuse-checks`/`hardened`/debug-assertion/Miri/Kani configurations the
  // feature is accepted but the original full StateByte layout is selected.
  // The actual compact rows therefore MUST use `--release`; the extra
  // `--fallback` row proves the feature-on debug configuration compiles and
  // still reports the original geometry. The `--off` row is the ordinary
  // feature-absent control.
  {
    id: 'test-p504-compact-prefix-off',
    kind: 'test',
    features: 'production internals bench-internals',
    target: { flag: '--test', name: 'p504_compact_prefix_off' },
    note:
      'P504 (task #444) CONTROL/FALLBACK: tests/p504_compact_prefix_off.rs ' +
      'pins the unchanged 264 KiB payload start and present StateByte record ' +
      'both without the feature and with it requested in an incompatible ' +
      'debug/checks profile. Normal debug profile, no RUSTFLAGS.',
  },
  {
    id: 'check-p504-compact-prefix-fallback',
    kind: 'check',
    features: 'production internals bench-internals compact-segment-prefix',
    target: { flag: '--test', name: 'p504_compact_prefix_off' },
    note:
      'P504 (task #444) FALLBACK compile gate: the Cargo feature is requested ' +
      'in the normal debug profile (debug_assertions present), so the effective ' +
      'layout must remain the original 264 KiB StateByte layout. The off test ' +
      'recognizes that fallback and asserts the original start/record.',
  },
  {
    id: 'check-p504-compact-prefix-on',
    kind: 'check',
    features: 'production internals bench-internals compact-segment-prefix small-segment-lazy-commit',
    target: { flag: '--test', name: 'p504_compact_prefix_on' },
    extraArgs: ['--release'],
    note:
      'P504 (task #444) TARGET compile gate: the ACTUAL compact layout exists ' +
      'only with the Cargo feature `compact-segment-prefix` AND a release ' +
      'profile with no StateByte-reading configuration. This row type-checks ' +
      'the lib plus the target test file under exactly that combination.',
  },
  {
    id: 'test-p504-compact-prefix-on',
    kind: 'test',
    features: 'production internals bench-internals compact-segment-prefix small-segment-lazy-commit',
    target: { flag: '--test', name: 'p504_compact_prefix_on' },
    extraArgs: ['--release'],
    note:
      'P504 (task #444) TARGET: tests/p504_compact_prefix_on.rs pins the 8 KiB ' +
      'payload start, the no-StateByte-record diagnostics answers, mixed-class ' +
      'alloc/free/reuse and the exact retain-decommit segment being recommitted, ' +
      'reissued and writable at both ends of a 64 B block. Release + ' +
      '`small-segment-lazy-commit` retains the initial committed chunk; the ' +
      'lifecycle sentinel detects the counterfactual old unconditional clear. ' +
      'It does not claim survival for decommitted pages.',
  },
];

// Task structure-limit split: the argv-building helpers (`ALL_FEATURES_SENTINEL`,
// `rowToCargoArgs`, `rowLabel`) moved verbatim to `cargo_argv.mjs`; the CI-shard
// cost table and LPT distribution (`ROW_COST_MS`, shard constants, `rowCostMs`,
// `distributeShards`) moved verbatim to `shards.mjs`. The re-exports keep every
// import path (`check-all.mjs`, `run-check-matrix.mjs`, `selftest.mjs`, tests)
// byte-identical. `PER_PR_ROWS` and every row-set-derived shard helper
// (`shardableRows`, `maxShardCount`, `selectShards`, `parseShardSpec`,
// `selectShardRows`) stay HERE: `tests/ci_clippy_matrix_consistency.rs` parses
// this file's `PER_PR_ROWS` array as text, and keeping the row-set helpers here
// avoids a circular import (shards.mjs depends only on its own constants).
export { ALL_FEATURES_SENTINEL, rowLabel, rowToCargoArgs } from './cargo_argv.mjs';
import { ALL_FEATURES_SENTINEL, rowToCargoArgs } from './cargo_argv.mjs';
export {
  MAX_SHARDS,
  MIN_SHARDS,
  ROW_COST_MS,
  SEED_SHARD_1_MS,
  UNMEASURED_SMALL_COST_MS,
  UNMEASURED_UNTARGETED_TEST_COST_MS,
  distributeShards,
  rowCostMs,
} from './shards.mjs';
import { MAX_SHARDS, MIN_SHARDS, distributeShards } from './shards.mjs';

/** Rows eligible for sharding: exactly the check- and test-kind rows. */
export function shardableRows() {
  return PER_PR_ROWS.filter((r) => r.kind === 'check' || r.kind === 'test');
}

/** Highest admissible shard count for the current manifest. */
export function maxShardCount() {
  return Math.min(MAX_SHARDS, shardableRows().length);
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
import { runSelftest } from './selftest.mjs';
import { resolve as pathResolve } from 'node:path';
import { pathToFileURL } from 'node:url';

function isMain() {
  return (
    Boolean(process.argv[1]) &&
    import.meta.url === pathToFileURL(pathResolve(process.argv[1])).href
  );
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
