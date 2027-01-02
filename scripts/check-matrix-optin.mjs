// Rows of `PER_PR_ROWS` (scripts/check-matrix.mjs) for opt-in layouts and lanes.
// Check and test rows only: `clippy` rows stay in that file, where
// tests/ci_clippy_matrix_consistency.rs reads them.

const FREE_PATH_TESTS = [
  '--test', 'free_lane_own_bank', '--test', 'as1_fast_free_lane',
  '--test', 'wild2_lane_second_chance', '--test', 'heapcore_own_free_single_canonical_lookup',
  '--test', 'r6_t33_t05_own_free_kind_and_class', '--test', 'r6_t39_large_own_free_single_lookup',
  '--test', 'r19_large_interior_free', '--test', 'b4_micro_xnull_null_free_noop',
  '--test', 'p590_same_segment_half_flush', '--test', 'p591_flush_lookup_bank_first',
  '--test', 'r6_canonical_root_cache', '--test', 'regression_own_segment_cache_invalidation',
  '--test', 'segment_table_recycle', '--test', 'segment_table_o1',
  '--test', 'segment_table_lookup_diag_counters', '--test', 'flush_lookup_diag_separation',
  '--test', 'heap_cross_segment', '--test', 'global_alloc',
  '--test', 'free_lane_payload_start',
];

// `production` as it was before `free-lane-own-bank` joined it.
const MEMO_LANE_BUNDLE =
  'alloc-global alloc-xthread alloc-decommit fastbin alloc-segment-directory ' +
  'primordial-lazy-commit large-cache-adaptive small-pool-adaptive compact-segment-prefix';

const LARGE_REGION_TESTS = [
  '--test', 'large_region_run_map', '--test', 'large_region_config',
  '--test', 'large_region_heap', '--test', 'large_region_foreign',
  '--test', 'large_region_idle', '--test', 'large_region_gate',
  '--test', 'large_region_layout_pin', '--test', 'large_region_refusals',
  '--test', 'large_region_threads', '--test', 'large_region_address_limit',
];

// The THP tests return early on a host without THP `madvise`: with this they fail.
const NEEDS_THP = { SEFER_REQUIRE_THP_MADVISE: '1' };

/** @type {import('./check-matrix.mjs').CheckRow[]} */
export const OPTIN_ROWS = [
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
  // `dense-large-huge` (task #592). `--all-features` turns `numa-aware` on,
  // which leaves the gate inert, so only these rows run it.
  {
    id: 'test-dense-large-huge',
    kind: 'test',
    env: NEEDS_THP,
    features: 'production dense-large-huge internals bench-internals',
    extraArgs: [
      '--test', 'dense_large_gate_logic', '--test', 'dense_large_gate_heap',
      '--test', 'dense_large_gate_explicit', '--test', 'dense_large_gate_runtime_policy',
      '--test', 'dense_large_gate_thread',
    ],
    note:
      'The gate: what opens and closes it, what it advises, explicit settings, ' +
      'thread exit. The heap cases need a Linux host with THP `madvise`.',
  },
  {
    id: 'test-dense-large-huge-production-fast',
    kind: 'test',
    env: NEEDS_THP,
    features: 'production-fast dense-large-huge internals bench-internals',
    extraArgs: [
      '--test', 'dense_large_gate_heap', '--test', 'dense_large_gate_thread',
      '--test', 'r34_18_heap_core_stack_pressure_pin', '--test', 'peak_retention',
    ],
    note: 'The bundle the feature is meant to join.',
  },
  // `windows-large-64k-pages` (task #595). Its own cases are in the Windows
  // job; here the Linux gate.
  {
    id: 'test-windows-large-64k-pages',
    kind: 'test',
    env: NEEDS_THP,
    features: 'production windows-large-64k-pages internals bench-internals',
    extraArgs: ['--test', 'dense_large_gate_logic', '--test', 'dense_large_gate_heap'],
    note: 'Without the bundle: the Linux gate is unchanged.',
  },
  // `large-region` (task #589). `--all-features` turns `numa-aware` and
  // `hardened` on, under which regions are to stay off, so these rows run it.
  {
    id: 'test-large-region',
    kind: 'test',
    env: NEEDS_THP,
    features: 'production large-region internals bench-internals lazy-commit-fault-injection',
    extraArgs: LARGE_REGION_TESTS,
    note: 'The run map against its model, the config resolution and the heap.',
  },
  {
    id: 'test-large-region-production-fast',
    kind: 'test',
    env: NEEDS_THP,
    features: 'production-fast internals bench-internals',
    extraArgs: [...LARGE_REGION_TESTS, '--test', 'r34_18_heap_core_stack_pressure_pin'],
    note: 'In the bundle, with the layout pin (compiled out under `alloc-stats`).',
  },
  {
    id: 'test-large-region-medium-classes',
    kind: 'test',
    env: NEEDS_THP,
    features: 'production-fast medium-classes internals bench-internals',
    extraArgs: ['--test', 'large_region_gate'],
    note: 'Blocks up to 1 MiB are Small here: the gate sees only larger ones.',
  },
  // `production` without `free-lane-own-bank` (in the bundle since task #623):
  // the memo-first own-free lane. Every `production` row runs the bank-only
  // lane, so the bundle is spelled out here.
  {
    id: 'test-memo-lane',
    kind: 'test',
    features: MEMO_LANE_BUNDLE + ' internals bench-internals',
    note: 'The whole test suite with the memo-first lane and the pair-encoded bank.',
  },
  {
    id: 'test-memo-lane-misuse-checks',
    kind: 'test',
    features: MEMO_LANE_BUNDLE + ' misuse-checks internals bench-internals',
    extraArgs: FREE_PATH_TESTS,
    note:
      'The free-path tests with the bump and state-byte checks in the lane: ' +
      'runs the rejection cases that are gated on misuse-checks.',
  },
  // A `check` row, not a `clippy` row: ci.yml, where clippy rows are
  // transcribed, is at its line limit.
  {
    id: 'check-memo-lane-warnings',
    kind: 'check',
    features: MEMO_LANE_BUNDLE + ' internals',
    extraArgs: ['--all-targets'],
    env: { RUSTFLAGS: '-D warnings' },
    note:
      'Every target compiles warning-free with the memo-first lane.',
  },
  {
    id: 'test-memo-lane-flush-lookup',
    kind: 'test',
    features: MEMO_LANE_BUNDLE + ' internals',
    target: { flag: '--test', name: 'p591_flush_lookup_bank_first' },
    note:
      'Without bench-internals the flush lookup reads the pair-encoded bank; ' +
      'with it (the rows above) it is hash-only.',
  },
  // `--all-targets` rows also turn `internals` on, which uses items that a
  // plain build of these sets does not.
  {
    id: 'check-lib-stats-virgin-warnings',
    kind: 'check',
    features: 'production alloc-stats virgin-zero-skip',
    extraArgs: ['--lib'],
    env: { RUSTFLAGS: '-D warnings' },
    note: 'The library alone has no unused code with `alloc-stats` and `virgin-zero-skip`.',
  },
  {
    id: 'check-aligned-medium-classes-layout',
    kind: 'check',
    features: 'production-fast aligned-medium-classes internals bench-internals',
    extraArgs: ['--test', 'large_region_layout_pin'],
    note: 'Task #713: off Windows the feature leaves the pinned heap layout alone.',
  },
  // `small-lane-batch` (grouped free-list links, magazine of up to 128 slots, issue
  // prefetch on top of `free-lane-own-bank`). `--all-features` turns
  // `hardened` on, which compiles the bundle out, so only these rows run it.
  {
    id: 'test-small-lane-batch',
    kind: 'test',
    features: 'production-fast internals bench-internals',
    extraArgs: ['--test', 'small_lane_batch', '--test', 'large_region_layout_pin', ...FREE_PATH_TESTS],
    note:
      'The bundle itself (tests/small_lane_batch.rs) and the free-path tests ' +
      'with the deep magazine (up to 128 slots).',
  },
  {
    id: 'test-small-lane-batch-misuse-checks',
    kind: 'test',
    features: 'production-fast misuse-checks internals bench-internals',
    target: { flag: '--test', name: 'small_lane_batch' },
    extraArgs: ['--test', 'g1_k7_depot_overflow', '--test', 'heap_core_depot', '--test', 'state_byte_heap_magazine'],
    note:
      'With the state-byte guards: a run with a rejected entry must stay ' +
      'ungrouped.',
  },
  {
    id: 'test-small-lane-batch-virgin',
    kind: 'test',
    features: 'production-fast virgin-zero-skip internals bench-internals',
    target: { flag: '--test', name: 'small_lane_batch' },
    extraArgs: ['--test', 'tcache_heads', '--test', 'g1_k7_depot_overflow', '--test', 'heap_core_depot'],
    note: 'The u64 virgin mask: zeroed allocation after recycling, and the tcache heads published on the store path.',
  },
  {
    id: 'test-small-lane-batch-commit-faults',
    kind: 'test',
    features: 'production-fast internals bench-internals lazy-commit-fault-injection',
    target: { flag: '--test', name: 'g1_k7_depot_overflow_faults' },
    note: 'Refused commits of the overflow ring with 512 B records.',
  },
  {
    id: 'test-production-fast',
    kind: 'test',
    features: 'production-fast alloc-stats bench-internals internals',
    note:
      'The whole test suite with `production-fast`: a test or a check that ' +
      'assumes the 16-slot magazine or plain free-list links fails only here.',
  },
  {
    id: 'test-production-max',
    kind: 'test',
    env: NEEDS_THP,
    features: 'production-max internals bench-internals batch-api alloc-stats',
    note: 'Task #716: full suite under the opt-in production-max composition.',
  },
  {
    id: 'test-production-max-shipped',
    kind: 'test',
    features: 'production-max',
    target: { flag: '--test', name: 'global_alloc' },
    extraArgs: ['--test', 'global_alloc_mt', '--test', 'global_alloc_installed', '--test', 'large_varying_sizes_bounded', '--release'],
    note: 'Task #722: the bundle as users build it, optimized and without test features.',
  },
  {
    id: 'test-production-shipped',
    kind: 'test',
    features: 'production',
    target: { flag: '--test', name: 'global_alloc' },
    extraArgs: ['--test', 'global_alloc_mt', '--test', 'global_alloc_installed', '--test', 'large_varying_sizes_bounded', '--release'],
    note: 'Task #734: the same for `production`.',
  },
  {
    id: 'test-production-fast-shipped',
    kind: 'test',
    features: 'production-fast',
    target: { flag: '--test', name: 'global_alloc' },
    extraArgs: ['--test', 'global_alloc_mt', '--test', 'global_alloc_installed', '--test', 'large_varying_sizes_bounded', '--release'],
    note: 'Task #734: the same for `production-fast`.',
  },
  {
    id: 'check-bundles-without-test-features',
    kind: 'check',
    features: 'production-max',
    extraArgs: ['--lib', '--tests'],
    env: { RUSTFLAGS: '-D warnings' },
    note: 'Task #722: the library and the tests under the bundle alone.',
  },
  // A `check` row for the same reason as the memo-lane one above.
  {
    id: 'check-small-lane-batch-warnings',
    kind: 'check',
    features: 'production-fast internals',
    extraArgs: ['--all-targets'],
    env: { RUSTFLAGS: '-D warnings' },
    note:
      'Every target compiles warning-free with the bundle.',
  },
  // The 128-slot magazine of `small-lane-batch`. `--all-features` compiles it
  // out through `hardened`.
  {
    id: 'test-deep-magazine',
    kind: 'test',
    features: 'production-fast internals bench-internals',
    target: { flag: '--test', name: 'deep_magazine' },
    extraArgs: [
      '--test', 'deep_magazine_untouched', '--test', 'r34_18_heap_core_stack_pressure_pin',
      '--test', 'global_alloc', '--test', 'small_lane_batch', '--test', 'heap_core_depot',
      '--test', 'state_byte_heap_magazine', '--test', 'wb3_depot_fast_lane_model',
      '--test', 'g1_k7_depot_overflow', '--test', 'g1_k7_depot_overflow_order',
      '--test', 'g1_k7_depot_overflow_hint', '--test', 'r6_t39_free_park_cap_equals_refill',
    ],
    note: 'Capacity, issue order, double free, teardown and the model test.',
  },
  {
    id: 'test-deep-magazine-virgin',
    kind: 'test',
    features: 'production-fast virgin-zero-skip misuse-checks internals bench-internals',
    target: { flag: '--test', name: 'deep_magazine' },
    extraArgs: [
      '--test', 'r34_18_heap_core_stack_pressure_pin', '--test', 'heap_core_depot',
      '--test', 'state_byte_heap_magazine', '--test', 'g1_k7_depot_overflow',
    ],
    note: 'Slots past the u64 virgin mask, and the lane with the state-byte checks.',
  },
  // `windows-64k-pages`. `--all-features` turns `numa-aware` and the lazy
  // small-segment commit on, which compile the call site out. A `check` row:
  // the behaviour tests are Windows-only and run in ci-test-windows.
  {
    id: 'check-windows-64k-pages-warnings',
    kind: 'check',
    features: 'production windows-64k-pages internals bench-internals',
    extraArgs: ['--all-targets'],
    env: { RUSTFLAGS: '-D warnings' },
    note:
      'Every target compiles warning-free with 64 KiB pages for small ' +
      'segments.',
  },
  // `windows-large-spans`. `--all-features` turns `exact-span-large` on, which
  // overrides it. The Windows behaviour tests run in ci-test-windows; the
  // rounding tests run here too.
  {
    id: 'check-windows-large-spans-warnings',
    kind: 'check',
    features: 'production windows-large-spans internals bench-internals',
    extraArgs: ['--all-targets'],
    env: { RUSTFLAGS: '-D warnings' },
    note:
      'Every target compiles warning-free with the Windows Large span ' +
      'rounding.',
  },
  {
    id: 'test-windows-large-spans-rounding',
    kind: 'test',
    features: 'production windows-large-spans internals bench-internals',
    target: { flag: '--test', name: 'windows_large_spans' },
    note: 'The pure Large span rounding, on any target.',
  },
  // The shipped segment layout: without debug assertions the state bytes are
  // compiled out and the payload starts 256 KiB earlier. Every other whole-suite
  // row is a debug build. `bench-user` is `release` without LTO, which would
  // link each of the 600 test programs on its own.
  {
    id: 'test-production-fast-release',
    kind: 'test',
    features: 'production-fast internals bench-internals',
    extraArgs: ['--profile', 'bench-user'],
    env: NEEDS_THP,
    note: 'The whole test suite as it is shipped.',
  },
  {
    id: 'test-production-release',
    kind: 'test',
    features: 'production internals bench-internals',
    extraArgs: ['--profile', 'bench-user'],
    env: NEEDS_THP,
    note: 'The whole test suite as it is shipped with `production`.',
  },
  {
    id: 'test-production-fast-hardened-regions-disabled',
    kind: 'test',
    features: 'production-fast hardened internals bench-internals',
    target: { flag: '--test', name: 'large_region_disabled' },
    extraArgs: [
      '--test', 'global_alloc', '--test', 'global_alloc_mt',
      '--test', 'global_alloc_installed',
      '--test', 'nl7_safe_large_realloc_integrity',
    ],
    note: 'Regions stay disabled under `hardened`; the installed GlobalAlloc and the Large realloc integrity still hold.',
  },
  {
    id: 'test-production-fast-numa-regions-disabled',
    kind: 'test',
    features: 'production-fast numa-aware internals bench-internals',
    target: { flag: '--test', name: 'large_region_disabled' },
    extraArgs: [
      '--test', 'global_alloc', '--test', 'global_alloc_mt',
      '--test', 'global_alloc_installed',
      '--test', 'nl7_safe_large_realloc_integrity',
    ],
    note: 'Regions stay disabled under `numa-aware`; the installed GlobalAlloc and the Large realloc integrity still hold.',
  },
  {
    id: 'test-t701-large-realloc-growth-room',
    kind: 'test',
    features: 'production internals large-realloc-growth-room bench-internals',
    env: NEEDS_THP,
    target: { flag: '--test', name: 't701_large_realloc_growth_room' },
    note:
      'Task #701: tests/t701_large_realloc_growth_room.rs — under production the 64 B->2 MiB ' +
      'doubling chain (moves allowed) then the ONLY in-place leg, 2 MiB->4 MiB, keeps the ' +
      'pointer with segments_reserved_total frozen while span_usable grows 4 MiB->8 MiB into ' +
      'the reserved room; marker and shrink checked. Linux-only body.',
  },
  {
    id: 'test-t701-large-realloc-growth-room-hardened',
    kind: 'test',
    features: 'production internals hardened large-realloc-growth-room bench-internals',
    env: NEEDS_THP,
    target: { flag: '--test', name: 't701_large_realloc_growth_room' },
    note:
      'Task #701 hardened companion: runs the same target with `hardened` so the 2->4 MiB ' +
      'in-place growth-room leg and the shrink stay correct under the rejecting checks too.',
  },
  {
    id: 'test-t701-large-realloc-growth-room-exact-span',
    kind: 'test',
    features: 'production internals exact-span-large large-realloc-growth-room bench-internals',
    env: NEEDS_THP,
    target: { flag: '--test', name: 't701_large_realloc_growth_room' },
    note:
      'Task #701 with `exact-span-large` enabled INDEPENDENTLY: ordinary spans are PAGE-exact, ' +
      'so every ordinary-geometry expectation is measured at runtime from fresh control ' +
      'allocations instead of fixed sizes, while growth-room reservations stay SEGMENT-rounded; ' +
      'cache/adaptive warm reuse, shrink and refusal fallbacks (ordinary geometry, no injection ' +
      'retry) and the remote free all hold in this regime too.',
  },
  {
    id: 'test-advice-capture-native',
    kind: 'test',
    features: 'production alloc-stats internals bench-internals lazy-commit-fault-injection',
    target: { flag: '--test', name: 'advice_capture_native' },
    env: NEEDS_THP,
    note: 'The recorded advice and release events against real kernel calls, one child process per mode or injected failure. Linux-only body.',
  },
  // `class-run-records` (opt-in class record per carved run). `--all-features`
  // compiles it only under `hardened`, without the lane batch.
  {
    id: 'test-class-run-records-misuse-checks',
    kind: 'test',
    features: 'production-fast class-run-records misuse-checks alloc-stats internals bench-internals',
    target: { flag: '--test', name: 'class_run_records_bad_free' },
    extraArgs: [
      '--test', 'r12_01_foreign_free_of_unissued_granule', '--test', 'r6_u21_foreign_free_interior_granule',
      '--test', 'class_run_records_real', '--test', 'class_run_records_core', '--test', 'class_code_tile_records',
    ],
    note: 'Never-issued addresses are dropped by the producer, not published.',
  },
  {
    id: 'test-class-run-records-release',
    kind: 'test',
    features: 'production-fast class-run-records internals bench-internals',
    target: { flag: '--test', name: 'class_run_records_real' },
    extraArgs: ['--test', 'class_run_records_bad_free', '--test', 'class_run_records_core', '--release'],
    note:
      'Release: successful publication is consumed by the owner, which drops ' +
      'the detached zero-class record without reclaiming it.',
  },
  // A `check` row for the same reason as the memo-lane one above.
  {
    id: 'check-class-run-records-warnings',
    kind: 'check',
    features: 'production-fast internals bench-internals',
    extraArgs: ['--all-targets'],
    env: { RUSTFLAGS: '-D warnings' },
    note: 'Every target compiles warning-free with run records and the bench hooks.',
  },
  // Tests whose cfg no other row satisfies (scripts/verify-test-ci-rows.mjs).
  {
    id: 'test-production-fast-batch-api',
    kind: 'test',
    features: 'production-fast batch-api internals bench-internals',
    target: { flag: '--test', name: 'batch_tcache' },
    extraArgs: [
      '--test', 'r24_8_dealloc_batch_multi_flush', '--test', 'r25_4_dealloc_batch_multi_flush_oracle',
      '--test', 'r26_5_dealloc_batch_per_block_partition',
      '--test', 'oxx_r2_03_dealloc_batch_current_for_dealloc',
    ],
    note: 'Batch frees into the 128-slot magazine; `--all-features` compiles it out.',
  },
  {
    id: 'test-active-kind-no-directory',
    kind: 'test',
    features: 'alloc-global alloc-xthread alloc-stats internals bench-internals',
    target: { flag: '--test', name: 'r10_active_kind_no_directory' },
    note: 'The small search without `alloc-segment-directory`.',
  },
  {
    id: 'test-fixed-small-pool',
    kind: 'test',
    features: 'alloc-global alloc-decommit internals bench-internals',
    target: { flag: '--test', name: 'small_pool_fixed_pool_off' },
    extraArgs: ['--test', 'segment_state_reconciliation_dual_enumeration'],
    note: 'The pool without `small-pool-adaptive`; the eagerly committed primordial segment.',
  },
  {
    id: 'test-batch-promoted-large',
    kind: 'test',
    features: 'alloc-global fastbin batch-api medium-classes internals',
    target: { flag: '--test', name: 'regression_dealloc_batch_promoted_large_free' },
    note: 'A batch free of a promoted Large block without `alloc-decommit`.',
  },
  {
    id: 'test-foreign-realloc-bounds',
    kind: 'test',
    features: 'production misuse-checks large-reserved-capacity internals bench-internals',
    target: { flag: '--test', name: 'r6_t50_foreign_realloc_committed_span' },
    note: 'A foreign `realloc` with a forged layout is refused before the copy.',
  },
  {
    id: 'test-t701-thp-off-legacy-reserved-capacity',
    kind: 'test',
    features: 'production misuse-checks large-reserved-capacity internals bench-internals',
    env: NEEDS_THP,
    target: { flag: '--test', name: 'large_reserved_capacity' },
    note:
      'Task #701 narrowed THP policy, legacy regime: under `large-reserved-capacity` the ' +
      'growth-room widening is compiled out, so publishing the nondefault THP `Off` tuple ' +
      'leaves the legacy reserved-capacity mechanism intact — `reserved_capacity > ' +
      'span_usable`, a within-capacity growth stays in place with data preserved — and the ' +
      'Off policy pins `nh` (never `hg`) on the fresh mapping (Linux-only body).',
  },
  {
    id: 'test-t748-reserved-capacity-accounting',
    kind: 'test',
    features: 'production large-reserved-capacity internals bench-internals lazy-commit-fault-injection',
    target: { flag: '--test', name: 'large_reserved_capacity' },
    note: 'Task #748: injected commit refusal must preserve large reserved-capacity accounting.',
  },
  // `bounded-ingress-sweep` (tasks #704/#706): these three configurations
  // run both integration suites. Slice counters measure bounded work, not
  // completion; the T706 suite checks resume and route re-arming.
  {
    id: 'test-ingress-sweep-bounded',
    kind: 'test',
    features: 'production bounded-ingress-sweep internals bench-internals alloc-stats',
    target: { flag: '--test', name: 't704_bounded_ingress_sweep' },
    extraArgs: ['--test', 't706_bounded_ingress_sweep_resume'],
    note:
      'The task #704 suite with bounded ordinary-Small discovery: one sidecar ' +
      'slice per allocation or refill (up to 512 bitmap words / 32,768 records); ' +
      'a partial segment resumes before a new segment is taken, and completion ' +
      'rotates discovery. Refusal, post-reclamation, rescue and teardown paths ' +
      'are exempt.',
  },
  {
    id: 'test-ingress-sweep-bounded-hardened',
    kind: 'test',
    features: 'production bounded-ingress-sweep internals bench-internals alloc-stats hardened',
    target: { flag: '--test', name: 't704_bounded_ingress_sweep' },
    extraArgs: ['--test', 't706_bounded_ingress_sweep_resume'],
    note:
      'The same task #704 suite under `hardened`: the bounded budget must ' +
      'hold with the interior-free guards and misuse-checks compiled in; the ' +
      'budget limits each pass to one sidecar slice, with resumed work preserved.',
  },
  // The standalone control: the same suite WITHOUT `production` — the
  // feature's own dependency set (`bounded-ingress-sweep` implies
  // `alloc-global`, `alloc-xthread` and `alloc-segment-directory` itself)
  // must be enough to run it.
  {
    id: 'test-ingress-sweep-bounded-standalone',
    kind: 'test',
    features: 'bounded-ingress-sweep internals bench-internals',
    target: { flag: '--test', name: 't704_bounded_ingress_sweep' },
    extraArgs: ['--test', 't706_bounded_ingress_sweep_resume'],
    note:
      'The task #704 suite WITHOUT `production` and WITHOUT `alloc-stats` ' +
      '(r16_perf83_activation requires alloc-stats to pair with fastbin, so ' +
      'this row stays genuinely standalone): the bounded sweep stands on its ' +
      'own dependency set (`bounded-ingress-sweep` implies `alloc-global`, ' +
      '`alloc-xthread` and `alloc-segment-directory` itself); the rescue ' +
      'counter assert is alloc-stats-gated in the test.',
  },
];
