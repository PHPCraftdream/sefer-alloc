# P426 — growmix/grow64 free-interval Callgrind results (measurement-only: no runtime code and no default changed)

Task #408. This document reports the P426 one-window Callgrind diagnostic slot
(`docs/perf/p426/p426_slot.yml`, manual dispatch only, never referenced by
`.github/`). Measurement-only: no runtime code and no default changed.

## Identity and scope

- **Successful run:** `49034564215` (GitHub Actions, two scenario jobs,
  growmix and grow64). **Canceled first dispatch:** `49034347935`, canceled at
  the Valgrind install step because a stale apt mirror served
  `libc6-dbg` as a 404. The one-shot branch `p426-slot-20261212` copied a
  workflow-only `apt-get update` + retry ahead of the install; this is the
  only confirmed fix, and no other change is claimed to have fixed anything.
  The committed `docs/perf/p426/p426_slot.yml` carries that same install
  step, character for character.
- **Slot commit** `66c2e30bb898a940d3840c2c957f85e275ec9ada`, based on
  `main` `76b4defbefa06b7aad89d19ad6cf9cb46922e097`. Host CPU/valgrind/rustc
  identity is per job, taken from each job's `machine.txt` and the workflow
  (see the generated "Job identities" sections below). `machine.txt` records
  no OS field; Linux is INFERRED from the slot workflow (GitHub Actions
  runner; proc/sys capture) and the exact distro/kernel is NOT recorded.
- **Allocator wiring:** the judge exercises the allocator through its direct
  G1 judge allocator call paths. No Rust global-allocator attribute is
  installed in this slot; the measured sefer and mi binaries are invoked by
  explicit judge calls, not by ambient global dispatch.

## Allocator layer under test: SeferAlloc

This section is direct-call judge evidence at the SeferAlloc layer — the
public allocator object whose API the judge calls explicitly (in
`examples/g1_wild_judge/dispatch.rs`, the sefer arms invoke
`SEFER.alloc` / `SEFER.dealloc`), exercising the internal AllocCore path
behind that API. These direct calls do NOT constitute application-level
`#[global_allocator]` behavior: no global allocator attribute is installed
in this slot, and no real (non-judge) application is covered by this report.

- **Companion CSV:** `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS_summary.csv`
  (machine-readable copy of the generated digest).
- **Two distinct builds per scenario job:** a **clean** build with features
  `production internals` (no `bench-internals`), and a **diagnostic** build
  with features `production internals bench-internals alloc-decommit`, compiled
  with `WJ_PHASE_DIAG=1`. The Callgrind profiles come only from the
  instrumented diagnostic build at scale 0.125; the timed clean series comes
  only from the clean build at scale 1. The instrumented build is neither the
  clean build nor the production default; Ir from it is never compared with
  `ns_per_op` from the clean build as one metric.
- **Hosts:** one host per scenario job, never pooled across jobs. The two
  scenario jobs happen to report the same runner host; only the equal slot
  commit is claimed as a cross-job equality.
- **Generated tables and figures; prose restates some fields.** The tables
  and figures below (between the `BEGIN/END GENERATED P426 RESULTS` markers)
  are sourced from the generated digest block, produced verbatim by
  `docs/perf/p426/p426_results_digest.py` from `docs/perf/p426/results/`; the
  narrative restates some of the generated block's fields and adds no new
  numeric computation and no hand-built result table. Re-verify with
  `python -B -I docs/perf/p426/p426_results_digest.py --check-report P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md`.

## Observations (requested fields only)

Everything below restates, in prose, fields of the generated block; no new number is computed here.

- **Total window Ir (sefer/mi, diagnostic build, scale 0.125).** growmix:
  sefer 57339493 Ir, mi 23714095 Ir (both reps identical). grow64: sefer
  293691835 Ir both reps, mi 182714329 Ir (rep1) and 182714216 Ir (rep2).
  Window-Ir ratios sefer/mi: growmix median 2.417950; grow64 median
  1.607383 (per-rep values in the generated block). These are UNITLESS
  instruction-count ratios, not time ratios.
- **Function self Ir and shares inside the windows.** The generated block
  carries per-cell (object, function) self-Ir tables — ALL observed
  (object, function) rows for each cell, with no top-N truncation and no
  aggregate remainder row, matching the generated block — with redacted object display
  labels, for ALL four cells of BOTH jobs (growmix and grow64); each table
  sums exactly to its cell's collected total Ir. growmix sefer is dominated
  by `AllocCore::flush_class_internal` (22664065 Ir = 39.53%, 22664065 /
  57339493), with the deallocation lanes (`lane_second_chance` 6219082 Ir =
  10.85% (6219082 / 57339493), `lane_bank_chance` 5379414 Ir = 9.38%
  (5379414 / 57339493)), `a_dealloc` (3949656 Ir = 6.89%, 3949656 /
  57339493) and `SegmentTable::hash_find_after_bank_probe_hit` (1743225 Ir =
  3.04% (1743225 / 57339493)) next; `free_magazine_full` (976276 Ir = 1.70%,
  976276 / 57339493) and
  `free_magazine_park` (517348 Ir = 0.90%, 517348 / 57339493) are smaller. growmix mi has
  `a_dealloc` at 1642590 Ir = 6.93% (1642590 / 23714095), with `mi_free`
  (3861344 Ir = 16.28%, 3861344 / 23714095) and many small `_mi_*` functions.
  In grow64 sefer, the `a_dealloc` row
  is the largest at 95684889 Ir = 32.58% (95684889 / 293691835) (not judge-only
  work, see the reading rule below), followed by
  `flush_class_internal` (60340268 Ir = 20.55%, 60340268 / 293691835),
  `free_magazine_full` (11444762 Ir = 3.90%, 11444762 / 293691835),
  `free_magazine_park` (6598564 Ir = 2.25%, 6598564 / 293691835) and
  `free_magazine_full_fast` (2088880 Ir = 0.71%, 2088880 / 293691835); grow64 mi has `a_dealloc`
  at 18874368 Ir = 10.33% (18874368 / 182714329). All values are restated
  from the generated rows and were confirmed against them before use.
  **Reading rule for `a_dealloc`:** it is the judge's dispatch wrapper around
  deallocation, but `SeferAlloc::dealloc` is `#[inline(always)]`, so for the
  sefer arm its self Ir is judge dispatch PLUS the inlined allocator free
  path (and whatever that body inlines further). The mi arm's freeing code is
  the out-of-line `mi_free` family, listed as separate functions. The two
  `a_dealloc` rows are therefore not like-for-like, this profile does not
  split them, and no share of the sefer/mi gap is attributed from them (see
  the NOTE in the generated block).
- **Common judge frame, separate from allocator code, never attribution.**
  The generated block reports a SEPARATE "Judge frame vs allocator code"
  table for EACH job. The growmix frame — marker self
  (`callgrind_free_growmix_interval`), `Run::free`, and `free_all_body` — is
  observed in all four cells with equal values (frame sum 15695904 Ir). The
  grow64 frame table contains only the observed marker self
  (`callgrind_free_grow64_interval`) and `Run::free` (sum 117440559 Ir);
  `free_all_body` is NOT observed in the grow64 window self-Ir tables and is absent from the grow64 frame table — an absence, never a fabricated zero.
  The frame is judge harness scaffolding, not attribution: no share of the
  sefer/mi difference is attributed to it, and no function not observed in a
  window is labeled or inferred.
- **Window slow-path counters and the P395 identity (counts, not Ir, not time).**
  In the validation table of the generated block, all four sefer cells (growmix
  rep1/rep2 and grow64 rep1/rep2) record `find_calls_delta` = 0 and
  `rescue_delta` = 0, and Callgrind shows `cg_impl_calls (window)` = 0 for them,
  so the identity `find_calls_delta + rescue_delta == cg_impl_calls` holds as
  0 + 0 = 0 in each cell. The mi cells record both counters as null and
  `cg_impl_calls` = 0. This says only that the segment-find slow path and its
  forced rescue are not called inside these free windows; it says nothing about
  other paths, and the window cost is therefore not that path.
- **Clean paired ns_per_op series (clean build, scale 1, 20 rotated pairs per
  scenario, same host, never pooled).** Per-rep sefer/mi `ns_per_op` ratios
  for BOTH jobs are tabulated in the generated block; medians/geomeans/
  two-sided 95% Student-t intervals over the log ratios, so each interval
  belongs to the geometric mean, NOT to the median: growmix median 1.168754,
  geomean 1.170369 with interval [1.163831, 1.176944]; grow64 median
  1.217858, geomean 1.217148 with interval [1.190205, 1.244701]. These are
  clean-build time ratios
  on this host; they are not combined with any Ir value.

## Relation to P421 (distinct metrics and campaigns; no conversion)

The P421 diagnostic observed, in the growmix free window (`free_complete`),
a sefer-vs-mi user-time excess of **+55.2 ms** and **+57.3 ms** across its two
diagnostic repetitions (~118–120 ms vs ~60–65 ms user time, with system time
essentially equal). The P426 report above is consistent with investigating
that same window — the Callgrind marker wraps the growmix shuffle + teardown
free interval that P421 timed — but the two are DISTINCT metrics from
DISTINCT campaigns: P421 measured process user CPU time (kernel-accounted,
read with `getrusage(RUSAGE_SELF)` between phase boundaries, about a
millisecond granular, two repetitions per arm) on its diagnostic build, while
P426 measures Ir (instruction count) from Callgrind on the instrumented
diagnostic build at scale 0.125. Ir is instructions, not
time; no conversion between them is stated, no causal or quantitative match
between the P421 millisecond deltas and any P426 Ir value is claimed, and the
P426 localization neither confirms nor refutes the P421 time excess by
itself.

## Limits and non-claims

- Callgrind repeats may be identical because Callgrind is deterministic; the
  2 repetitions per arm are exact repeats, not independent stochastic sampling, and support no inferential statistic.
- One host per job; jobs are never pooled.
- The diagnostic arm is instrumented (`bench-internals`, `alloc-decommit`,
  `WJ_PHASE_DIAG=1`) at scale 0.125, while the clean arm is uninstrumented at scale 1; this feature/scale gap is never bridged by a comparison.
- The smoke profiles and the window/identity/clean-series oracles were
  observed green for these binaries and these profiles only; they prove nothing about other builds or runs.
- No causal claim is made; the item-#362 G1 gap is NOT closed by this report.
- No instrumented clean run and no real (non-judge) application was measured. No default change and no optimization conclusion follows from this report.

## Inherited GO/NO-GO bounds (verbatim; scoped to a future candidate, NOT applied)

The three inherited P425 §10 / P380 §7 criterion bullets as quoted in P426
design §8 (parity, RSS guard, rows/host plus flush oracles) are reproduced
**verbatim** inside the generated block below ("Inherited GO/NO-GO bounds
(VERBATIM; later candidate only)"). These three criterion bullets are the
criteria in scope; they apply to a **future runtime candidate ONLY** and are
**not evaluated or applied** by this diagnostic slot. No new thresholds are
introduced by the script or this report.

## Reference-only mapping — window content to P425 §8 variants (no selection)

Within the measured windows, the observed function shares map, for reference
only, to the P425 §8 future-variant taxonomy:

| variant (P425 §8) | what the variant touches | observed quantity in the growmix sefer window (Ir = instruction count) | what this report can say |
|---|---|---|---|
| A — segment sort/grouping in flush | the order of work inside `flush_class_internal` | `flush_class_internal` self Ir 22664065 / 57339493 = 39.53%, the largest single share | location only; no effect of A is measured |
| B — flush batch size | how often the flush is entered (P380 evidence is the motivation) | none: the window measures self Ir, not entries per operation | neither supports nor refutes B |
| C — deferred empty-segment accounting | the `flush_run` tail accounting (sub-live, live-count and decommit bookkeeping) | contained inside the `flush_class_internal` self Ir, not separated | no separate share |
| D — last-owner-segment cache | the flush lookup (`hash_find_after_bank_probe_hit`) | 1743225 / 57339493 = 3.04% self Ir | the only observed quantity related to D |
| E — latency/PMU evidence | needs a latency or PMU counter source | none collected (no PMU counter) | the Ir-versus-time question of E stays open |

This mapping is reference-only: **no variant is selected, ranked, endorsed, or
applied**, and no threshold or criterion from P425 §8/§10 is evaluated here.

## Owner options (neutral)

1. request further windows on another host;
2. request another scenario or profiling configuration;
3. request PMU/latency evidence (variant E) on a capable host; or 4.
   close this diagnostic line with no further action.

As an explicit answer: NO — this Callgrind localization alone does not close
any part of the small-G1 gap to mimalloc (item #362); the owner decides.
No default, promotion, or optimization decision is made or recommended here.

<!-- BEGIN GENERATED P426 RESULTS (docs/perf/p426/p426_results_digest.py, verbatim) -->
Generated by `docs/perf/p426/p426_results_digest.py` (task #408) from `docs/perf/p426/results/` only; re-verify byte-exactly with `python -B -I docs/perf/p426/p426_results_digest.py --check-report docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md`. Stdlib-only, fail-closed: every Callgrind profile passed the independent `check_window` oracle (marker unique with explicit calls=1, self-Ir sum == total, marker inclusive == total, real sanity bound 1e5..1e12), `load_judge` + `check_arm` (13 slow-path + 7 flush counters, exact scope, P421 phase_deltas sequence, sefer same-window identity / mi nulls via `impl_window`), and the shared clean reducer.

UNITS: **Ir = instruction count** (Callgrind, instrumented diag build at scale 0.125 — NEVER time, cycles, cache/TLB), **ns_per_op = nanoseconds per operation** (clean scale-1 timed series). All ratios are UNITLESS with the numerator and denominator named. Ir values and ns_per_op values are NEVER compared as one metric (different build and scale). No GO/NO-GO threshold is computed here.

## Validation summary (fail-closed booleans)

| scenario | cell | window_oracle_ok | identity_ok | find_calls_delta | rescue_delta | cg_impl_calls (window) | clean_series_ok | smoke window_oracle_ok |
|---|---|---|---|---|---|---|---|---|
| growmix | mi rep1 | true | true | null | null | 0 | true | sefer: true, mi: true |
| growmix | mi rep2 | true | true | null | null | 0 | true |  |
| growmix | sefer rep1 | true | true | 0 | 0 | 0 | true |  |
| growmix | sefer rep2 | true | true | 0 | 0 | 0 | true |  |
| grow64 | mi rep1 | true | true | null | null | 0 | true | sefer: true, mi: true |
| grow64 | mi rep2 | true | true | null | null | 0 | true |  |
| grow64 | sefer rep1 | true | true | 0 | 0 | 0 | true |  |
| grow64 | sefer rep2 | true | true | 0 | 0 | 0 | true |  |

Legend: `find_calls_delta` = judge-recorded delta of `slow_find_segment_calls` and `rescue_delta` = judge-recorded delta of `slow_find_impl_forced_rescue_calls` over the free window (both JSON null for the mi arm, which has no such counters); `cg_impl_calls (window)` = Callgrind `calls=` records of `find_segment_with_free_impl` whose caller is the marker or reachable from it (an absent record is 0). Identity (P395 §5.1.1), checked for the sefer cells: `find_calls_delta + rescue_delta == cg_impl_calls`; for mi cells `cg_impl_calls` must be 0. Counts, not Ir and not time.

## Job identities

### Job identity — growmix

- slot git HEAD: `66c2e30bb898a940d3840c2c957f85e275ec9ada` (EQUAL across both scenario jobs — the only cross-job equality claimed; binary hashes are per-scenario builds)
- runner host: `runnervm5g69j`
- cpu: AMD EPYC 7763 64-Core Processor (4 logical cores) (from machine.txt). OS: machine.txt records NO OS field; OS is INFERRED from the slot workflow (GitHub Actions runner; proc/sys capture) as Linux — exact distro/kernel NOT recorded, and machine.txt never recorded it
- rustc: `rustc 1.100.1 (20ddd0171 2026-11-25)`; valgrind: `valgrind-3.26.0`
- Cargo.lock SHA-256: `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`
- clean binary sha256: `2f5a28d593728d73d1defef31814b5886f6614f845d5919ac3f7159ab00f9e89` (build features per slot source: `production internals`)
- diag binary sha256: `11c81064a3ae3eb596f6a5cb5542393aee5585e825e0a7e78288f03666300a88` (build features per slot source: `production internals bench-internals alloc-decommit`; bin.sha256 carries ONLY executable hashes — the feature strings come from the slot source definitions, not from the binaries)
- marker symbol (exactly one in the diag binary): `000000000006e3b0 t _RNvNtNtCsfzRfUzGgns6_13g1_wild_judge7enabled9scenarios31callgrind_free_growmix_interval`
- repetitions: 2 per arm (Callgrind, scale 0.125, diag binary) + 20 clean pairs per scenario (scale 1, clean binary). Callgrind repetitions are deterministic; identical values are exact repeats, NOT independent stochastic sampling.

### Job identity — grow64

- slot git HEAD: `66c2e30bb898a940d3840c2c957f85e275ec9ada` (EQUAL across both scenario jobs — the only cross-job equality claimed; binary hashes are per-scenario builds)
- runner host: `runnervm5g69j`
- cpu: AMD EPYC 7763 64-Core Processor (4 logical cores) (from machine.txt). OS: machine.txt records NO OS field; OS is INFERRED from the slot workflow (GitHub Actions runner; proc/sys capture) as Linux — exact distro/kernel NOT recorded, and machine.txt never recorded it
- rustc: `rustc 1.100.1 (20ddd0171 2026-11-25)`; valgrind: `valgrind-3.26.0`
- Cargo.lock SHA-256: `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`
- clean binary sha256: `e935506f79787738750651149d1c716b7a1ed89e38e5b4f165f80fff061fd086` (build features per slot source: `production internals`)
- diag binary sha256: `6fc98fba535cfa90ad9315e0ececf6902651e69eca5121562dbd27321ee48eba` (build features per slot source: `production internals bench-internals alloc-decommit`; bin.sha256 carries ONLY executable hashes — the feature strings come from the slot source definitions, not from the binaries)
- marker symbol (exactly one in the diag binary): `000000000006e160 t _RNvNtNtCsfzRfUzGgns6_13g1_wild_judge7enabled9scenarios30callgrind_free_grow64_interval`
- repetitions: 2 per arm (Callgrind, scale 0.125, diag binary) + 20 clean pairs per scenario (scale 1, clean binary). Callgrind repetitions are deterministic; identical values are exact repeats, NOT independent stochastic sampling.

## Callgrind results — growmix job (one host, one job, never pooled)

- `sefer` rep1: total window Ir = **57339493 Ir** (instructions; marker `g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval` explicit calls=1, marker self Ir 5475302 Ir, impl window calls 0, window_oracle_ok=true, identity_ok=true); root scenario ops 365020 (CONTEXT ONLY: judge TOTAL scenario alloc/free/realloc op count, NOT a free-window op count, never a normalization denominator)
- `mi` rep1: total window Ir = **23714095 Ir** (instructions; marker `g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval` explicit calls=1, marker self Ir 5475302 Ir, impl window calls 0, window_oracle_ok=true, identity_ok=true); root scenario ops 365020 (CONTEXT ONLY: judge TOTAL scenario alloc/free/realloc op count, NOT a free-window op count, never a normalization denominator)
- `sefer` rep2: total window Ir = **57339493 Ir** (instructions; marker `g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval` explicit calls=1, marker self Ir 5475302 Ir, impl window calls 0, window_oracle_ok=true, identity_ok=true); root scenario ops 365020 (CONTEXT ONLY: judge TOTAL scenario alloc/free/realloc op count, NOT a free-window op count, never a normalization denominator)
- `mi` rep2: total window Ir = **23714095 Ir** (instructions; marker `g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval` explicit calls=1, marker self Ir 5475302 Ir, impl window calls 0, window_oracle_ok=true, identity_ok=true); root scenario ops 365020 (CONTEXT ONLY: judge TOTAL scenario alloc/free/realloc op count, NOT a free-window op count, never a normalization denominator)

- pair rep1: sefer window Ir 57339493 Ir / mi window Ir 23714095 Ir = 2.417950 (UNITLESS; numerator = sefer window Ir, denominator = mi window Ir)
- pair rep2: sefer window Ir 57339493 Ir / mi window Ir 23714095 Ir = 2.417950 (UNITLESS; numerator = sefer window Ir, denominator = mi window Ir)
- **median of the per-rep paired window-Ir ratios sefer/mi = 2.417950** (UNITLESS, 2 pairs; Callgrind is deterministic, so the two reps may coincide — this is NOT independent stochastic sampling)

### Self-Ir by (object, function) — growmix job (diag build, scale 0.125)

Every profile's per-(object, function) table sums EXACTLY to that profile's collected total Ir (asserted). Units: **Ir = instruction count**, NOT time. Object names below are DISPLAY LABELS derived from redacted basenames of the original object keys — absolute machine paths are never rendered; the original object-key identity was preserved for accounting, so objects and functions are never merged. Per P426 design §6, ALL observed (object, function) rows with self Ir are listed for every cell of both jobs — no top-N truncation and no aggregate remainder row. Shares per cell are `self Ir / cell collected total Ir`, with numerator and denominator shown.

#### `growmix` / `sefer` / rep1 — total 57339493 Ir

| (object, function) display label | self Ir | share of cell total |
|---|---|---|
| `vj-diag::<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` | 22664065 | 39.53% (22664065 / 57339493) |
| `vj-diag::<g1_wild_judge::enabled::run::Run>::free` | 8942990 | 15.60% (8942990 / 57339493) |
| `vj-diag::sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance` | 6219082 | 10.85% (6219082 / 57339493) |
| `vj-diag::g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval` | 5475302 | 9.55% (5475302 / 57339493) |
| `vj-diag::sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance` | 5379414 | 9.38% (5379414 / 57339493) |
| `vj-diag::g1_wild_judge::enabled::dispatch::a_dealloc` | 3949656 | 6.89% (3949656 / 57339493) |
| `vj-diag::<sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::hash_find_after_bank_probe_hit` | 1743225 | 3.04% (1743225 / 57339493) |
| `vj-diag::g1_wild_judge::enabled::scenarios::free_all_body` | 1277612 | 2.23% (1277612 / 57339493) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full` | 976276 | 1.70% (976276 / 57339493) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park` | 517348 | 0.90% (517348 / 57339493) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full_fast` | 179824 | 0.31% (179824 / 57339493) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::park_overflow` | 4944 | 0.01% (4944 / 57339493) |
| `vj-diag::g1_wild_judge::enabled::metrics::anon_huge_bytes` | 2698 | 0.00% (2698 / 57339493) |
| `libc.so.6::__strncmp_avx2` | 1418 | 0.00% (1418 / 57339493) |
| `libc.so.6::getenv` | 1172 | 0.00% (1172 / 57339493) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::depot_park` | 703 | 0.00% (703 / 57339493) |
| `vj-diag::<core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>>` | 511 | 0.00% (511 / 57339493) |
| `vj-diag::alloc::io::read::default_read_to_end::<std::fs::File>` | 495 | 0.00% (495 / 57339493) |
| `vj-diag::core::str::converts::from_utf8` | 390 | 0.00% (390 / 57339493) |
| `libc.so.6::realloc` | 365 | 0.00% (365 / 57339493) |
| `vj-diag::<alloc::raw_vec::RawVecInner>::finish_grow` | 271 | 0.00% (271 / 57339493) |
| `libc.so.6::_int_realloc` | 270 | 0.00% (270 / 57339493) |
| `libc.so.6::__syscall_cancel` | 153 | 0.00% (153 / 57339493) |
| `vj-diag::std::fs::read_to_string::inner` | 147 | 0.00% (147 / 57339493) |
| `libc.so.6::_int_malloc` | 141 | 0.00% (141 / 57339493) |
| `vj-diag::std::sys::fs::unix::try_statx` | 114 | 0.00% (114 / 57339493) |
| `???::0x00000000050bd5d0` | 94 | 0.00% (94 / 57339493) |
| `libc.so.6::read` | 84 | 0.00% (84 / 57339493) |
| `vj-diag::g1_wild_judge::enabled::scenarios::sample_smaps` | 68 | 0.00% (68 / 57339493) |
| `vj-diag::<std::sys::fs::unix::File>::open_c` | 63 | 0.00% (63 / 57339493) |
| `vj-diag::alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File>` | 58 | 0.00% (58 / 57339493) |
| `libc.so.6::free` | 53 | 0.00% (53 / 57339493) |
| `vj-diag::aligned_vmem::os::unix::reserve_aligned_raw` | 50 | 0.00% (50 / 57339493) |
| `vj-diag::<core::ffi::c_str::CStr>::from_bytes_with_nul` | 48 | 0.00% (48 / 57339493) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::sub_timespec` | 36 | 0.00% (36 / 57339493) |
| `vj-diag::<alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global>` | 35 | 0.00% (35 / 57339493) |
| `vj-diag::std::sys::env::unix::getenv::{closure#0}` | 35 | 0.00% (35 / 57339493) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::now` | 32 | 0.00% (32 / 57339493) |
| `libc.so.6::munmap_chunk` | 30 | 0.00% (30 / 57339493) |
| `libc.so.6::_int_free_chunk` | 29 | 0.00% (29 / 57339493) |
| `libc.so.6::open` | 29 | 0.00% (29 / 57339493) |
| `libc.so.6::mmap` | 26 | 0.00% (26 / 57339493) |
| `libc.so.6::__libc_malloc2` | 23 | 0.00% (23 / 57339493) |
| `libc.so.6::__memcpy_avx_unaligned_erms` | 23 | 0.00% (23 / 57339493) |
| `libc.so.6::clock_gettime@@GLIBC_2.17` | 22 | 0.00% (22 / 57339493) |
| `libc.so.6::malloc` | 22 | 0.00% (22 / 57339493) |
| `libc.so.6::__strlen_avx2` | 14 | 0.00% (14 / 57339493) |
| `libc.so.6::close` | 14 | 0.00% (14 / 57339493) |
| `libc.so.6::statx` | 11 | 0.00% (11 / 57339493) |
| `libc.so.6::munmap` | 6 | 0.00% (6 / 57339493) |
| `???::0x00000000050bd4e0` | 2 | 0.00% (2 / 57339493) |
| *(cell total)* | *57339493* | *100.00% (57339493 / 57339493)* |

#### `growmix` / `mi` / rep1 — total 23714095 Ir

| (object, function) display label | self Ir | share of cell total |
|---|---|---|
| `vj-diag::<g1_wild_judge::enabled::run::Run>::free` | 8942990 | 37.71% (8942990 / 23714095) |
| `vj-diag::g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval` | 5475302 | 23.09% (5475302 / 23714095) |
| `vj-diag::mi_free` | 3861344 | 16.28% (3861344 / 23714095) |
| `vj-diag::g1_wild_judge::enabled::dispatch::a_dealloc` | 1642590 | 6.93% (1642590 / 23714095) |
| `vj-diag::g1_wild_judge::enabled::scenarios::free_all_body` | 1277612 | 5.39% (1277612 / 23714095) |
| `vj-diag::mi_option_get` | 260304 | 1.10% (260304 / 23714095) |
| `vj-diag::_mi_arenas_free` | 179522 | 0.76% (179522 / 23714095) |
| `vj-diag::mi_bitmap_setN` | 175032 | 0.74% (175032 / 23714095) |
| `vj-diag::mi_bbitmap_setN` | 157208 | 0.66% (157208 / 23714095) |
| `vj-diag::_mi_theap_page_reclaim` | 151110 | 0.64% (151110 / 23714095) |
| `vj-diag::mi_bitmap_clearN` | 148155 | 0.62% (148155 / 23714095) |
| `vj-diag::_mi_arenas_page_free` | 132396 | 0.56% (132396 / 23714095) |
| `vj-diag::_mi_page_free` | 123944 | 0.52% (123944 / 23714095) |
| `vj-diag::mi_abandoned_page_try_reclaim` | 116070 | 0.49% (116070 / 23714095) |
| `vj-diag::_mi_page_free_collect` | 116062 | 0.49% (116062 / 23714095) |
| `vj-diag::_mi_arenas_collect` | 109956 | 0.46% (109956 / 23714095) |
| `vj-diag::mi_bin` | 108261 | 0.46% (108261 / 23714095) |
| `vj-diag::mi_page_map_set_range_prim` | 100980 | 0.43% (100980 / 23714095) |
| `vj-diag::_mi_prim_clock_now` | 94248 | 0.40% (94248 / 23714095) |
| `vj-diag::__mi_stat_decrease` | 73458 | 0.31% (73458 / 23714095) |
| `vj-diag::_mi_page_retire` | 64177 | 0.27% (64177 / 23714095) |
| `vj-diag::_mi_arenas_page_unabandon` | 63510 | 0.27% (63510 / 23714095) |
| `vj-diag::mi_free_try_collect_mt` | 60308 | 0.25% (60308 / 23714095) |
| `vj-diag::_mi_page_map_unregister` | 56100 | 0.24% (56100 / 23714095) |
| `libc.so.6::clock_gettime@@GLIBC_2.17` | 49390 | 0.21% (49390 / 23714095) |
| `vj-diag::_mi_subproc` | 35472 | 0.15% (35472 / 23714095) |
| `vj-diag::mi_heap_main` | 26604 | 0.11% (26604 / 23714095) |
| `vj-diag::_mi_option_get_fast` | 26280 | 0.11% (26280 / 23714095) |
| `vj-diag::_mi_subproc_heap_main` | 22170 | 0.09% (22170 / 23714095) |
| `vj-diag::_mi_page_stats_bin` | 13464 | 0.06% (13464 / 23714095) |
| `vj-diag::_mi_preloading` | 13464 | 0.06% (13464 / 23714095) |
| `vj-diag::_mi_clock_now` | 8976 | 0.04% (8976 / 23714095) |
| `vj-diag::mi_bitmap_clear` | 6732 | 0.03% (6732 / 23714095) |
| `vj-diag::__mi_stat_counter_increase` | 6570 | 0.03% (6570 / 23714095) |
| `vj-diag::_mi_page_free_collect_partly` | 5060 | 0.02% (5060 / 23714095) |
| `vj-diag::g1_wild_judge::enabled::metrics::anon_huge_bytes` | 2698 | 0.01% (2698 / 23714095) |
| `libc.so.6::__strncmp_avx2` | 1418 | 0.01% (1418 / 23714095) |
| `libc.so.6::getenv` | 1172 | 0.00% (1172 / 23714095) |
| `vj-diag::<core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>>` | 511 | 0.00% (511 / 23714095) |
| `vj-diag::alloc::io::read::default_read_to_end::<std::fs::File>` | 495 | 0.00% (495 / 23714095) |
| `vj-diag::core::str::converts::from_utf8` | 390 | 0.00% (390 / 23714095) |
| `libc.so.6::realloc` | 365 | 0.00% (365 / 23714095) |
| `libc.so.6::_int_realloc` | 282 | 0.00% (282 / 23714095) |
| `vj-diag::<alloc::raw_vec::RawVecInner>::finish_grow` | 271 | 0.00% (271 / 23714095) |
| `vj-diag::mi_bitmap_chunkmap_try_clear.isra.0` | 211 | 0.00% (211 / 23714095) |
| `libc.so.6::__syscall_cancel` | 153 | 0.00% (153 / 23714095) |
| `vj-diag::std::fs::read_to_string::inner` | 147 | 0.00% (147 / 23714095) |
| `libc.so.6::_int_malloc` | 122 | 0.00% (122 / 23714095) |
| `vj-diag::std::sys::fs::unix::try_statx` | 114 | 0.00% (114 / 23714095) |
| `???::0x00000000050bd5d0` | 94 | 0.00% (94 / 23714095) |
| `libc.so.6::read` | 84 | 0.00% (84 / 23714095) |
| `libc.so.6::_int_free_merge_chunk` | 76 | 0.00% (76 / 23714095) |
| `vj-diag::g1_wild_judge::enabled::scenarios::sample_smaps` | 68 | 0.00% (68 / 23714095) |
| `vj-diag::<std::sys::fs::unix::File>::open_c` | 63 | 0.00% (63 / 23714095) |
| `vj-diag::alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File>` | 58 | 0.00% (58 / 23714095) |
| `libc.so.6::free` | 53 | 0.00% (53 / 23714095) |
| `vj-diag::<core::ffi::c_str::CStr>::from_bytes_with_nul` | 48 | 0.00% (48 / 23714095) |
| `libc.so.6::_int_free_chunk` | 46 | 0.00% (46 / 23714095) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::sub_timespec` | 36 | 0.00% (36 / 23714095) |
| `libc.so.6::__memcpy_avx_unaligned_erms` | 35 | 0.00% (35 / 23714095) |
| `vj-diag::<alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global>` | 35 | 0.00% (35 / 23714095) |
| `vj-diag::std::sys::env::unix::getenv::{closure#0}` | 35 | 0.00% (35 / 23714095) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::now` | 32 | 0.00% (32 / 23714095) |
| `libc.so.6::malloc` | 30 | 0.00% (30 / 23714095) |
| `libc.so.6::munmap_chunk` | 30 | 0.00% (30 / 23714095) |
| `libc.so.6::open` | 29 | 0.00% (29 / 23714095) |
| `libc.so.6::_int_free_maybe_trim` | 24 | 0.00% (24 / 23714095) |
| `libc.so.6::__strlen_avx2` | 14 | 0.00% (14 / 23714095) |
| `libc.so.6::close` | 14 | 0.00% (14 / 23714095) |
| `libc.so.6::statx` | 11 | 0.00% (11 / 23714095) |
| `libc.so.6::munmap` | 6 | 0.00% (6 / 23714095) |
| `???::0x00000000050bd4e0` | 2 | 0.00% (2 / 23714095) |
| `???::0x00000000050bd680` | 2 | 0.00% (2 / 23714095) |
| *(cell total)* | *23714095* | *100.00% (23714095 / 23714095)* |

#### `growmix` / `sefer` / rep2 — total 57339493 Ir

| (object, function) display label | self Ir | share of cell total |
|---|---|---|
| `vj-diag::<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` | 22664065 | 39.53% (22664065 / 57339493) |
| `vj-diag::<g1_wild_judge::enabled::run::Run>::free` | 8942990 | 15.60% (8942990 / 57339493) |
| `vj-diag::sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance` | 6219082 | 10.85% (6219082 / 57339493) |
| `vj-diag::g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval` | 5475302 | 9.55% (5475302 / 57339493) |
| `vj-diag::sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance` | 5379414 | 9.38% (5379414 / 57339493) |
| `vj-diag::g1_wild_judge::enabled::dispatch::a_dealloc` | 3949656 | 6.89% (3949656 / 57339493) |
| `vj-diag::<sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::hash_find_after_bank_probe_hit` | 1743225 | 3.04% (1743225 / 57339493) |
| `vj-diag::g1_wild_judge::enabled::scenarios::free_all_body` | 1277612 | 2.23% (1277612 / 57339493) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full` | 976276 | 1.70% (976276 / 57339493) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park` | 517348 | 0.90% (517348 / 57339493) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full_fast` | 179824 | 0.31% (179824 / 57339493) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::park_overflow` | 4944 | 0.01% (4944 / 57339493) |
| `vj-diag::g1_wild_judge::enabled::metrics::anon_huge_bytes` | 2698 | 0.00% (2698 / 57339493) |
| `libc.so.6::__strncmp_avx2` | 1418 | 0.00% (1418 / 57339493) |
| `libc.so.6::getenv` | 1172 | 0.00% (1172 / 57339493) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::depot_park` | 703 | 0.00% (703 / 57339493) |
| `vj-diag::<core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>>` | 511 | 0.00% (511 / 57339493) |
| `vj-diag::alloc::io::read::default_read_to_end::<std::fs::File>` | 495 | 0.00% (495 / 57339493) |
| `vj-diag::core::str::converts::from_utf8` | 390 | 0.00% (390 / 57339493) |
| `libc.so.6::realloc` | 365 | 0.00% (365 / 57339493) |
| `vj-diag::<alloc::raw_vec::RawVecInner>::finish_grow` | 271 | 0.00% (271 / 57339493) |
| `libc.so.6::_int_realloc` | 270 | 0.00% (270 / 57339493) |
| `libc.so.6::__syscall_cancel` | 153 | 0.00% (153 / 57339493) |
| `vj-diag::std::fs::read_to_string::inner` | 147 | 0.00% (147 / 57339493) |
| `libc.so.6::_int_malloc` | 141 | 0.00% (141 / 57339493) |
| `vj-diag::std::sys::fs::unix::try_statx` | 114 | 0.00% (114 / 57339493) |
| `???::0x00000000050bd5d0` | 94 | 0.00% (94 / 57339493) |
| `libc.so.6::read` | 84 | 0.00% (84 / 57339493) |
| `vj-diag::g1_wild_judge::enabled::scenarios::sample_smaps` | 68 | 0.00% (68 / 57339493) |
| `vj-diag::<std::sys::fs::unix::File>::open_c` | 63 | 0.00% (63 / 57339493) |
| `vj-diag::alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File>` | 58 | 0.00% (58 / 57339493) |
| `libc.so.6::free` | 53 | 0.00% (53 / 57339493) |
| `vj-diag::aligned_vmem::os::unix::reserve_aligned_raw` | 50 | 0.00% (50 / 57339493) |
| `vj-diag::<core::ffi::c_str::CStr>::from_bytes_with_nul` | 48 | 0.00% (48 / 57339493) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::sub_timespec` | 36 | 0.00% (36 / 57339493) |
| `vj-diag::<alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global>` | 35 | 0.00% (35 / 57339493) |
| `vj-diag::std::sys::env::unix::getenv::{closure#0}` | 35 | 0.00% (35 / 57339493) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::now` | 32 | 0.00% (32 / 57339493) |
| `libc.so.6::munmap_chunk` | 30 | 0.00% (30 / 57339493) |
| `libc.so.6::_int_free_chunk` | 29 | 0.00% (29 / 57339493) |
| `libc.so.6::open` | 29 | 0.00% (29 / 57339493) |
| `libc.so.6::mmap` | 26 | 0.00% (26 / 57339493) |
| `libc.so.6::__libc_malloc2` | 23 | 0.00% (23 / 57339493) |
| `libc.so.6::__memcpy_avx_unaligned_erms` | 23 | 0.00% (23 / 57339493) |
| `libc.so.6::clock_gettime@@GLIBC_2.17` | 22 | 0.00% (22 / 57339493) |
| `libc.so.6::malloc` | 22 | 0.00% (22 / 57339493) |
| `libc.so.6::__strlen_avx2` | 14 | 0.00% (14 / 57339493) |
| `libc.so.6::close` | 14 | 0.00% (14 / 57339493) |
| `libc.so.6::statx` | 11 | 0.00% (11 / 57339493) |
| `libc.so.6::munmap` | 6 | 0.00% (6 / 57339493) |
| `???::0x00000000050bd4e0` | 2 | 0.00% (2 / 57339493) |
| *(cell total)* | *57339493* | *100.00% (57339493 / 57339493)* |

#### `growmix` / `mi` / rep2 — total 23714095 Ir

| (object, function) display label | self Ir | share of cell total |
|---|---|---|
| `vj-diag::<g1_wild_judge::enabled::run::Run>::free` | 8942990 | 37.71% (8942990 / 23714095) |
| `vj-diag::g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval` | 5475302 | 23.09% (5475302 / 23714095) |
| `vj-diag::mi_free` | 3861344 | 16.28% (3861344 / 23714095) |
| `vj-diag::g1_wild_judge::enabled::dispatch::a_dealloc` | 1642590 | 6.93% (1642590 / 23714095) |
| `vj-diag::g1_wild_judge::enabled::scenarios::free_all_body` | 1277612 | 5.39% (1277612 / 23714095) |
| `vj-diag::mi_option_get` | 260304 | 1.10% (260304 / 23714095) |
| `vj-diag::_mi_arenas_free` | 179522 | 0.76% (179522 / 23714095) |
| `vj-diag::mi_bitmap_setN` | 175032 | 0.74% (175032 / 23714095) |
| `vj-diag::mi_bbitmap_setN` | 157208 | 0.66% (157208 / 23714095) |
| `vj-diag::_mi_theap_page_reclaim` | 151110 | 0.64% (151110 / 23714095) |
| `vj-diag::mi_bitmap_clearN` | 148155 | 0.62% (148155 / 23714095) |
| `vj-diag::_mi_arenas_page_free` | 132396 | 0.56% (132396 / 23714095) |
| `vj-diag::_mi_page_free` | 123944 | 0.52% (123944 / 23714095) |
| `vj-diag::mi_abandoned_page_try_reclaim` | 116070 | 0.49% (116070 / 23714095) |
| `vj-diag::_mi_page_free_collect` | 116062 | 0.49% (116062 / 23714095) |
| `vj-diag::_mi_arenas_collect` | 109956 | 0.46% (109956 / 23714095) |
| `vj-diag::mi_bin` | 108261 | 0.46% (108261 / 23714095) |
| `vj-diag::mi_page_map_set_range_prim` | 100980 | 0.43% (100980 / 23714095) |
| `vj-diag::_mi_prim_clock_now` | 94248 | 0.40% (94248 / 23714095) |
| `vj-diag::__mi_stat_decrease` | 73458 | 0.31% (73458 / 23714095) |
| `vj-diag::_mi_page_retire` | 64177 | 0.27% (64177 / 23714095) |
| `vj-diag::_mi_arenas_page_unabandon` | 63510 | 0.27% (63510 / 23714095) |
| `vj-diag::mi_free_try_collect_mt` | 60308 | 0.25% (60308 / 23714095) |
| `vj-diag::_mi_page_map_unregister` | 56100 | 0.24% (56100 / 23714095) |
| `libc.so.6::clock_gettime@@GLIBC_2.17` | 49390 | 0.21% (49390 / 23714095) |
| `vj-diag::_mi_subproc` | 35472 | 0.15% (35472 / 23714095) |
| `vj-diag::mi_heap_main` | 26604 | 0.11% (26604 / 23714095) |
| `vj-diag::_mi_option_get_fast` | 26280 | 0.11% (26280 / 23714095) |
| `vj-diag::_mi_subproc_heap_main` | 22170 | 0.09% (22170 / 23714095) |
| `vj-diag::_mi_page_stats_bin` | 13464 | 0.06% (13464 / 23714095) |
| `vj-diag::_mi_preloading` | 13464 | 0.06% (13464 / 23714095) |
| `vj-diag::_mi_clock_now` | 8976 | 0.04% (8976 / 23714095) |
| `vj-diag::mi_bitmap_clear` | 6732 | 0.03% (6732 / 23714095) |
| `vj-diag::__mi_stat_counter_increase` | 6570 | 0.03% (6570 / 23714095) |
| `vj-diag::_mi_page_free_collect_partly` | 5060 | 0.02% (5060 / 23714095) |
| `vj-diag::g1_wild_judge::enabled::metrics::anon_huge_bytes` | 2698 | 0.01% (2698 / 23714095) |
| `libc.so.6::__strncmp_avx2` | 1418 | 0.01% (1418 / 23714095) |
| `libc.so.6::getenv` | 1172 | 0.00% (1172 / 23714095) |
| `vj-diag::<core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>>` | 511 | 0.00% (511 / 23714095) |
| `vj-diag::alloc::io::read::default_read_to_end::<std::fs::File>` | 495 | 0.00% (495 / 23714095) |
| `vj-diag::core::str::converts::from_utf8` | 390 | 0.00% (390 / 23714095) |
| `libc.so.6::realloc` | 365 | 0.00% (365 / 23714095) |
| `libc.so.6::_int_realloc` | 282 | 0.00% (282 / 23714095) |
| `vj-diag::<alloc::raw_vec::RawVecInner>::finish_grow` | 271 | 0.00% (271 / 23714095) |
| `vj-diag::mi_bitmap_chunkmap_try_clear.isra.0` | 211 | 0.00% (211 / 23714095) |
| `libc.so.6::__syscall_cancel` | 153 | 0.00% (153 / 23714095) |
| `vj-diag::std::fs::read_to_string::inner` | 147 | 0.00% (147 / 23714095) |
| `libc.so.6::_int_malloc` | 122 | 0.00% (122 / 23714095) |
| `vj-diag::std::sys::fs::unix::try_statx` | 114 | 0.00% (114 / 23714095) |
| `???::0x00000000050bd5d0` | 94 | 0.00% (94 / 23714095) |
| `libc.so.6::read` | 84 | 0.00% (84 / 23714095) |
| `libc.so.6::_int_free_merge_chunk` | 76 | 0.00% (76 / 23714095) |
| `vj-diag::g1_wild_judge::enabled::scenarios::sample_smaps` | 68 | 0.00% (68 / 23714095) |
| `vj-diag::<std::sys::fs::unix::File>::open_c` | 63 | 0.00% (63 / 23714095) |
| `vj-diag::alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File>` | 58 | 0.00% (58 / 23714095) |
| `libc.so.6::free` | 53 | 0.00% (53 / 23714095) |
| `vj-diag::<core::ffi::c_str::CStr>::from_bytes_with_nul` | 48 | 0.00% (48 / 23714095) |
| `libc.so.6::_int_free_chunk` | 46 | 0.00% (46 / 23714095) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::sub_timespec` | 36 | 0.00% (36 / 23714095) |
| `libc.so.6::__memcpy_avx_unaligned_erms` | 35 | 0.00% (35 / 23714095) |
| `vj-diag::<alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global>` | 35 | 0.00% (35 / 23714095) |
| `vj-diag::std::sys::env::unix::getenv::{closure#0}` | 35 | 0.00% (35 / 23714095) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::now` | 32 | 0.00% (32 / 23714095) |
| `libc.so.6::malloc` | 30 | 0.00% (30 / 23714095) |
| `libc.so.6::munmap_chunk` | 30 | 0.00% (30 / 23714095) |
| `libc.so.6::open` | 29 | 0.00% (29 / 23714095) |
| `libc.so.6::_int_free_maybe_trim` | 24 | 0.00% (24 / 23714095) |
| `libc.so.6::__strlen_avx2` | 14 | 0.00% (14 / 23714095) |
| `libc.so.6::close` | 14 | 0.00% (14 / 23714095) |
| `libc.so.6::statx` | 11 | 0.00% (11 / 23714095) |
| `libc.so.6::munmap` | 6 | 0.00% (6 / 23714095) |
| `???::0x00000000050bd4e0` | 2 | 0.00% (2 / 23714095) |
| `???::0x00000000050bd680` | 2 | 0.00% (2 / 23714095) |
| *(cell total)* | *23714095* | *100.00% (23714095 / 23714095)* |

### Judge frame vs allocator code — growmix job

The judge frame is the EXACT OBSERVED set of functions carrying the marker itself plus the judge teardown path (`Run::free`, `free_all_body`); every OTHER observed function with self Ir is reported below as allocator/other observed code — functions NOT observed in a window are never labeled or inferred, and no fabricated zero entry is ever emitted for an unobserved function. The frame is SCAFFOLDING only, NOT attribution: it delimits the judge harness inside the window so the remainder can be labeled allocator/other observed code; it assigns no cost to any component.

| function (observed) | sefer1 | mi1 | sefer2 | mi2 |
|---|---|---|---|---|
| `g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval` | 5475302 | 5475302 | 5475302 | 5475302 |
| `<g1_wild_judge::enabled::run::Run>::free` | 8942990 | 8942990 | 8942990 | 8942990 |
| `g1_wild_judge::enabled::scenarios::free_all_body` | 1277612 | 1277612 | 1277612 | 1277612 |
| *judge frame sum (Ir)* (marker + `Run::free` + `free_all_body` where observed) | 15695904 | 15695904 | 15695904 | 15695904 |
| *`a_dealloc` self Ir (Ir; judge dispatch wrapper PLUS, for sefer, the inlined `SeferAlloc::dealloc` body, see NOTE)* | 3949656 | 1642590 | 3949656 | 1642590 |
| *other observed out-of-line functions sum (Ir)* (cell total - judge frame sum - `a_dealloc` self Ir) | 37693933 | 6375601 | 37693933 | 6375601 |

NOTE: `g1_wild_judge::enabled::dispatch::a_dealloc` is the judge's dispatch wrapper around deallocation. It is reported in its own row and is excluded from the judge frame sum and from the out-of-line residual only for accounting. Its SELF Ir is NOT judge-only work: `SeferAlloc::dealloc` (`src/global/sefer_alloc/global_alloc.rs`) is `#[inline(always)]`, so for the sefer arm the instructions of the inlined allocator free path (and whatever that body inlines further) are recorded under the symbol `a_dealloc`. The sefer `a_dealloc` row is therefore judge dispatch PLUS inlined allocator free work, and this profile does not split the two. For the mi arm the freeing code is the out-of-line `mi_free` family, which is listed as its own functions; mi `a_dealloc` is dispatch plus only what its wrapper inlines. The two `a_dealloc` rows are NOT like-for-like and no share of the sefer/mi difference is attributed from them.

Observed shared-frame equality across arms/reps: all observed judge-frame values are EQUAL across the four cells. Callgrind repetitions are deterministic: equal values are exact repeats, NOT independent stochastic sampling.

Smoke profiles (`smoke_callgrind_sefer.out`, `smoke_callgrind_mi.out`) pass the same independent `check_window` oracle: sefer window Ir 57339493 Ir (marker self Ir 5475302 Ir, window_oracle_ok=true); mi window Ir 23714095 Ir (marker self Ir 5475302 Ir, window_oracle_ok=true).

## Callgrind results — grow64 job (one host, one job, never pooled)

- `sefer` rep1: total window Ir = **293691835 Ir** (instructions; marker `g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval` explicit calls=1, marker self Ir 14680111 Ir, impl window calls 0, window_oracle_ok=true, identity_ok=true); root scenario ops 4194304 (CONTEXT ONLY: judge TOTAL scenario alloc/free/realloc op count, NOT a free-window op count, never a normalization denominator)
- `mi` rep1: total window Ir = **182714329 Ir** (instructions; marker `g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval` explicit calls=1, marker self Ir 14680111 Ir, impl window calls 0, window_oracle_ok=true, identity_ok=true); root scenario ops 4194304 (CONTEXT ONLY: judge TOTAL scenario alloc/free/realloc op count, NOT a free-window op count, never a normalization denominator)
- `sefer` rep2: total window Ir = **293691835 Ir** (instructions; marker `g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval` explicit calls=1, marker self Ir 14680111 Ir, impl window calls 0, window_oracle_ok=true, identity_ok=true); root scenario ops 4194304 (CONTEXT ONLY: judge TOTAL scenario alloc/free/realloc op count, NOT a free-window op count, never a normalization denominator)
- `mi` rep2: total window Ir = **182714216 Ir** (instructions; marker `g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval` explicit calls=1, marker self Ir 14680111 Ir, impl window calls 0, window_oracle_ok=true, identity_ok=true); root scenario ops 4194304 (CONTEXT ONLY: judge TOTAL scenario alloc/free/realloc op count, NOT a free-window op count, never a normalization denominator)

- pair rep1: sefer window Ir 293691835 Ir / mi window Ir 182714329 Ir = 1.607383 (UNITLESS; numerator = sefer window Ir, denominator = mi window Ir)
- pair rep2: sefer window Ir 293691835 Ir / mi window Ir 182714216 Ir = 1.607384 (UNITLESS; numerator = sefer window Ir, denominator = mi window Ir)
- **median of the per-rep paired window-Ir ratios sefer/mi = 1.607383** (UNITLESS, 2 pairs; Callgrind is deterministic, so the two reps may coincide — this is NOT independent stochastic sampling)

### Self-Ir by (object, function) — grow64 job (diag build, scale 0.125)

Every profile's per-(object, function) table sums EXACTLY to that profile's collected total Ir (asserted). Units: **Ir = instruction count**, NOT time. Object names below are DISPLAY LABELS derived from redacted basenames of the original object keys — absolute machine paths are never rendered; the original object-key identity was preserved for accounting, so objects and functions are never merged. Per P426 design §6, ALL observed (object, function) rows with self Ir are listed for every cell of both jobs — no top-N truncation and no aggregate remainder row. Shares per cell are `self Ir / cell collected total Ir`, with numerator and denominator shown.

#### `grow64` / `sefer` / rep1 — total 293691835 Ir

| (object, function) display label | self Ir | share of cell total |
|---|---|---|
| `vj-diag::<g1_wild_judge::enabled::run::Run>::free` | 102760448 | 34.99% (102760448 / 293691835) |
| `vj-diag::g1_wild_judge::enabled::dispatch::a_dealloc` | 95684889 | 32.58% (95684889 / 293691835) |
| `vj-diag::<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` | 60340268 | 20.55% (60340268 / 293691835) |
| `vj-diag::g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval` | 14680111 | 5.00% (14680111 / 293691835) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full` | 11444762 | 3.90% (11444762 / 293691835) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park` | 6598564 | 2.25% (6598564 / 293691835) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full_fast` | 2088880 | 0.71% (2088880 / 293691835) |
| `vj-diag::<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves as core::ops::drop::Drop>::drop` | 54834 | 0.02% (54834 / 293691835) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::park_overflow` | 6693 | 0.00% (6693 / 293691835) |
| `vj-diag::<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::release_or_pool_empty_segment` | 4409 | 0.00% (4409 / 293691835) |
| `vj-diag::sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance` | 3225 | 0.00% (3225 / 293691835) |
| `vj-diag::g1_wild_judge::enabled::metrics::anon_huge_bytes` | 2698 | 0.00% (2698 / 293691835) |
| `vj-diag::<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::maybe_decay_small_pool` | 2310 | 0.00% (2310 / 293691835) |
| `libc.so.6::getenv` | 2062 | 0.00% (2062 / 293691835) |
| `libc.so.6::_int_free_merge_chunk` | 1794 | 0.00% (1794 / 293691835) |
| `libc.so.6::__strncmp_avx2` | 1283 | 0.00% (1283 / 293691835) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::sub_timespec` | 1188 | 0.00% (1188 / 293691835) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::depot_decay` | 1150 | 0.00% (1150 / 293691835) |
| `vj-diag::<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::invalidate_class_cursor_for_slot` | 888 | 0.00% (888 / 293691835) |
| `vj-diag::<sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::recycle` | 870 | 0.00% (870 / 293691835) |
| `libc.so.6::free` | 711 | 0.00% (711 / 293691835) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::depot_park` | 665 | 0.00% (665 / 293691835) |
| `vj-diag::<sefer_segment::segment::segment_route::registration::RouteRegistration as core::ops::drop::Drop>::drop` | 617 | 0.00% (617 / 293691835) |
| `libc.so.6::_int_free_maybe_trim` | 576 | 0.00% (576 / 293691835) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::now` | 560 | 0.00% (560 / 293691835) |
| `vj-diag::<sefer_segment::segment::segment_route::directory::route_directory::EntryHandle>::free_sidecar` | 513 | 0.00% (513 / 293691835) |
| `vj-diag::<core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>>` | 511 | 0.00% (511 / 293691835) |
| `vj-diag::alloc::io::read::default_read_to_end::<std::fs::File>` | 495 | 0.00% (495 / 293691835) |
| `vj-diag::<sefer_segment::segment::segment_route::directory::route_directory::Shard>::locate` | 470 | 0.00% (470 / 293691835) |
| `vj-diag::<sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::own_cache_clear` | 466 | 0.00% (466 / 293691835) |
| `vj-diag::sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance` | 420 | 0.00% (420 / 293691835) |
| `libc.so.6::_int_free_chunk` | 408 | 0.00% (408 / 293691835) |
| `libc.so.6::unlink_chunk.isra.0` | 396 | 0.00% (396 / 293691835) |
| `vj-diag::core::str::converts::from_utf8` | 390 | 0.00% (390 / 293691835) |
| `libc.so.6::clock_gettime@@GLIBC_2.17` | 385 | 0.00% (385 / 293691835) |
| `libc.so.6::realloc` | 365 | 0.00% (365 / 293691835) |
| `vj-diag::<sefer_segment::segment::segment_directory::segment_directory_impl::SegmentDirectory>::clear_slot` | 348 | 0.00% (348 / 293691835) |
| `vj-diag::<alloc::raw_vec::RawVecInner>::finish_grow` | 271 | 0.00% (271 / 293691835) |
| `libc.so.6::_int_realloc` | 270 | 0.00% (270 / 293691835) |
| `vj-diag::aligned_vmem::os::unix::release_reservation` | 175 | 0.00% (175 / 293691835) |
| `libc.so.6::__syscall_cancel` | 153 | 0.00% (153 / 293691835) |
| `vj-diag::std::fs::read_to_string::inner` | 147 | 0.00% (147 / 293691835) |
| `libc.so.6::_int_malloc` | 122 | 0.00% (122 / 293691835) |
| `vj-diag::std::sys::fs::unix::try_statx` | 114 | 0.00% (114 / 293691835) |
| `vj-diag::<core::ffi::c_str::CStr>::from_bytes_with_nul` | 107 | 0.00% (107 / 293691835) |
| `???::0x00000000050bd5d0` | 94 | 0.00% (94 / 293691835) |
| `libc.so.6::read` | 84 | 0.00% (84 / 293691835) |
| `vj-diag::std::sys::env::unix::getenv::{closure#0}` | 70 | 0.00% (70 / 293691835) |
| `vj-diag::g1_wild_judge::enabled::scenarios::sample_smaps` | 68 | 0.00% (68 / 293691835) |
| `vj-diag::<std::sys::fs::unix::File>::open_c` | 63 | 0.00% (63 / 293691835) |
| `vj-diag::alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File>` | 58 | 0.00% (58 / 293691835) |
| `vj-diag::aligned_vmem::os::unix::reserve_aligned_raw` | 50 | 0.00% (50 / 293691835) |
| `vj-diag::<std::sys::sync::once::futex::Once>::call` | 49 | 0.00% (49 / 293691835) |
| `libc.so.6::munmap` | 42 | 0.00% (42 / 293691835) |
| `vj-diag::<alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global>` | 35 | 0.00% (35 / 293691835) |
| `libc.so.6::madvise` | 30 | 0.00% (30 / 293691835) |
| `libc.so.6::open` | 29 | 0.00% (29 / 293691835) |
| `libc.so.6::__strlen_avx2` | 28 | 0.00% (28 / 293691835) |
| `libc.so.6::mmap` | 26 | 0.00% (26 / 293691835) |
| `libc.so.6::__libc_malloc2` | 23 | 0.00% (23 / 293691835) |
| `libc.so.6::__memcpy_avx_unaligned_erms` | 23 | 0.00% (23 / 293691835) |
| `libc.so.6::malloc` | 22 | 0.00% (22 / 293691835) |
| `vj-diag::<std::sync::once_lock::OnceLock<std::time::Instant>>::initialize::<<std::sync::once_lock::OnceLock<std::time::Instant>>::get_or_init<<std::time::Instant>::now>::{closure#0}, !>` | 19 | 0.00% (19 / 293691835) |
| `libc.so.6::close` | 14 | 0.00% (14 / 293691835) |
| `vj-diag::<std::sync::once::Once>::call_once_force::<<std::sync::once_lock::OnceLock<std::time::Instant>>::initialize<<std::sync::once_lock::OnceLock<std::time::Instant>>::get_or_init<<std::time::Instant>::now>::{closure#0}, !>::{closure#0}>::{closure#0}` | 12 | 0.00% (12 / 293691835) |
| `libc.so.6::statx` | 11 | 0.00% (11 / 293691835) |
| `???::0x00000000050bd4e0` | 4 | 0.00% (4 / 293691835) |
| *(cell total)* | *293691835* | *100.00% (293691835 / 293691835)* |

#### `grow64` / `mi` / rep1 — total 182714329 Ir

| (object, function) display label | self Ir | share of cell total |
|---|---|---|
| `vj-diag::<g1_wild_judge::enabled::run::Run>::free` | 102760448 | 56.24% (102760448 / 182714329) |
| `vj-diag::mi_free` | 44066822 | 24.12% (44066822 / 182714329) |
| `vj-diag::g1_wild_judge::enabled::dispatch::a_dealloc` | 18874368 | 10.33% (18874368 / 182714329) |
| `vj-diag::g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval` | 14680111 | 8.03% (14680111 / 182714329) |
| `vj-diag::mi_option_get` | 239772 | 0.13% (239772 / 182714329) |
| `vj-diag::mi_bbitmap_setN` | 179809 | 0.10% (179809 / 182714329) |
| `vj-diag::_mi_arenas_free` | 164004 | 0.09% (164004 / 182714329) |
| `vj-diag::mi_bitmap_setN` | 162908 | 0.09% (162908 / 182714329) |
| `vj-diag::_mi_theap_page_reclaim` | 141312 | 0.08% (141312 / 182714329) |
| `vj-diag::mi_bitmap_clearN` | 135396 | 0.07% (135396 / 182714329) |
| `vj-diag::_mi_arenas_page_free` | 120950 | 0.07% (120950 / 182714329) |
| `vj-diag::_mi_page_free` | 112750 | 0.06% (112750 / 182714329) |
| `vj-diag::mi_abandoned_page_try_reclaim` | 108544 | 0.06% (108544 / 182714329) |
| `vj-diag::_mi_arenas_collect` | 103291 | 0.06% (103291 / 182714329) |
| `vj-diag::mi_page_map_set_range_prim` | 92250 | 0.05% (92250 / 182714329) |
| `vj-diag::_mi_page_free_collect` | 88064 | 0.05% (88064 / 182714329) |
| `vj-diag::_mi_prim_clock_now` | 86100 | 0.05% (86100 / 182714329) |
| `vj-diag::mi_bin` | 67639 | 0.04% (67639 / 182714329) |
| `vj-diag::__mi_stat_decrease` | 67628 | 0.04% (67628 / 182714329) |
| `vj-diag::_mi_page_retire` | 61543 | 0.03% (61543 / 182714329) |
| `vj-diag::_mi_arenas_page_unabandon` | 59392 | 0.03% (59392 / 182714329) |
| `vj-diag::mi_free_try_collect_mt` | 53248 | 0.03% (53248 / 182714329) |
| `vj-diag::_mi_page_map_unregister` | 51250 | 0.03% (51250 / 182714329) |
| `libc.so.6::clock_gettime@@GLIBC_2.17` | 45122 | 0.02% (45122 / 182714329) |
| `vj-diag::_mi_subproc` | 33320 | 0.02% (33320 / 182714329) |
| `vj-diag::mi_heap_main` | 24588 | 0.01% (24588 / 182714329) |
| `vj-diag::_mi_option_get_fast` | 24576 | 0.01% (24576 / 182714329) |
| `vj-diag::_mi_subproc_heap_main` | 20490 | 0.01% (20490 / 182714329) |
| `vj-diag::_mi_page_free_collect_partly` | 20480 | 0.01% (20480 / 182714329) |
| `vj-diag::_mi_preloading` | 12396 | 0.01% (12396 / 182714329) |
| `vj-diag::_mi_page_stats_bin` | 12300 | 0.01% (12300 / 182714329) |
| `vj-diag::_mi_clock_now` | 8200 | 0.00% (8200 / 182714329) |
| `vj-diag::mi_bitmap_clear` | 6150 | 0.00% (6150 / 182714329) |
| `vj-diag::__mi_stat_counter_increase` | 6144 | 0.00% (6144 / 182714329) |
| `vj-diag::g1_wild_judge::enabled::metrics::anon_huge_bytes` | 2698 | 0.00% (2698 / 182714329) |
| `vj-diag::_mi_os_purge_ex` | 2688 | 0.00% (2688 / 182714329) |
| `libc.so.6::getenv` | 2062 | 0.00% (2062 / 182714329) |
| `vj-diag::mi_bbitmap_set_chunk_bin` | 1725 | 0.00% (1725 / 182714329) |
| `vj-diag::mi_bbitmap_try_clearNC` | 1568 | 0.00% (1568 / 182714329) |
| `vj-diag::mi_bitmap_chunkmap_try_clear.isra.0` | 1436 | 0.00% (1436 / 182714329) |
| `vj-diag::mi_arena_purge.isra.0` | 1408 | 0.00% (1408 / 182714329) |
| `libc.so.6::__strncmp_avx2` | 1283 | 0.00% (1283 / 182714329) |
| `vj-diag::mi_arena_try_purge_visitor` | 1056 | 0.00% (1056 / 182714329) |
| `vj-diag::_mi_bitmap_forall_setc_ranges` | 1028 | 0.00% (1028 / 182714329) |
| `vj-diag::<core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>>` | 511 | 0.00% (511 / 182714329) |
| `vj-diag::alloc::io::read::default_read_to_end::<std::fs::File>` | 495 | 0.00% (495 / 182714329) |
| `vj-diag::core::str::converts::from_utf8` | 390 | 0.00% (390 / 182714329) |
| `vj-diag::mi_bbitmap_chunkmap_try_clear.isra.0` | 376 | 0.00% (376 / 182714329) |
| `libc.so.6::realloc` | 365 | 0.00% (365 / 182714329) |
| `vj-diag::_mi_prim_decommit` | 352 | 0.00% (352 / 182714329) |
| `libc.so.6::_int_realloc` | 282 | 0.00% (282 / 182714329) |
| `vj-diag::<alloc::raw_vec::RawVecInner>::finish_grow` | 271 | 0.00% (271 / 182714329) |
| `vj-diag::mi_arena_from_index` | 256 | 0.00% (256 / 182714329) |
| `vj-diag::mi_option_is_enabled` | 224 | 0.00% (224 / 182714329) |
| `vj-diag::__mi_stat_counter_increase_mt` | 195 | 0.00% (195 / 182714329) |
| `vj-diag::_mi_os_page_size` | 195 | 0.00% (195 / 182714329) |
| `libc.so.6::madvise` | 192 | 0.00% (192 / 182714329) |
| `vj-diag::mi_arenas_get_count` | 192 | 0.00% (192 / 182714329) |
| `libc.so.6::__syscall_cancel` | 153 | 0.00% (153 / 182714329) |
| `vj-diag::std::fs::read_to_string::inner` | 147 | 0.00% (147 / 182714329) |
| `vj-diag::mi_arena_slice_start` | 128 | 0.00% (128 / 182714329) |
| `libc.so.6::_int_malloc` | 122 | 0.00% (122 / 182714329) |
| `vj-diag::std::sys::fs::unix::try_statx` | 114 | 0.00% (114 / 182714329) |
| `vj-diag::<core::ffi::c_str::CStr>::from_bytes_with_nul` | 107 | 0.00% (107 / 182714329) |
| `???::0x00000000050bd5d0` | 94 | 0.00% (94 / 182714329) |
| `libc.so.6::read` | 84 | 0.00% (84 / 182714329) |
| `libc.so.6::_int_free_merge_chunk` | 76 | 0.00% (76 / 182714329) |
| `vj-diag::std::sys::env::unix::getenv::{closure#0}` | 70 | 0.00% (70 / 182714329) |
| `vj-diag::g1_wild_judge::enabled::scenarios::sample_smaps` | 68 | 0.00% (68 / 182714329) |
| `vj-diag::<std::sys::fs::unix::File>::open_c` | 63 | 0.00% (63 / 182714329) |
| `vj-diag::alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File>` | 58 | 0.00% (58 / 182714329) |
| `vj-diag::__mi_stat_decrease_mt` | 45 | 0.00% (45 / 182714329) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::sub_timespec` | 36 | 0.00% (36 / 182714329) |
| `libc.so.6::__memcpy_avx_unaligned_erms` | 35 | 0.00% (35 / 182714329) |
| `vj-diag::<alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global>` | 35 | 0.00% (35 / 182714329) |
| `libc.so.6::free` | 33 | 0.00% (33 / 182714329) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::now` | 32 | 0.00% (32 / 182714329) |
| `libc.so.6::malloc` | 30 | 0.00% (30 / 182714329) |
| `libc.so.6::open` | 29 | 0.00% (29 / 182714329) |
| `libc.so.6::__strlen_avx2` | 28 | 0.00% (28 / 182714329) |
| `vj-diag::_mi_bitmap_forall_setc_rangesn` | 25 | 0.00% (25 / 182714329) |
| `libc.so.6::_int_free_maybe_trim` | 24 | 0.00% (24 / 182714329) |
| `vj-diag::mi_option_get_size` | 18 | 0.00% (18 / 182714329) |
| `libc.so.6::_int_free_chunk` | 17 | 0.00% (17 / 182714329) |
| `libc.so.6::close` | 14 | 0.00% (14 / 182714329) |
| `vj-diag::_mi_os_minimal_purge_size` | 14 | 0.00% (14 / 182714329) |
| `libc.so.6::statx` | 11 | 0.00% (11 / 182714329) |
| `???::0x00000000050bd4e0` | 4 | 0.00% (4 / 182714329) |
| `???::0x00000000050bd680` | 2 | 0.00% (2 / 182714329) |
| *(cell total)* | *182714329* | *100.00% (182714329 / 182714329)* |

#### `grow64` / `sefer` / rep2 — total 293691835 Ir

| (object, function) display label | self Ir | share of cell total |
|---|---|---|
| `vj-diag::<g1_wild_judge::enabled::run::Run>::free` | 102760448 | 34.99% (102760448 / 293691835) |
| `vj-diag::g1_wild_judge::enabled::dispatch::a_dealloc` | 95684889 | 32.58% (95684889 / 293691835) |
| `vj-diag::<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` | 60340268 | 20.55% (60340268 / 293691835) |
| `vj-diag::g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval` | 14680111 | 5.00% (14680111 / 293691835) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full` | 11444762 | 3.90% (11444762 / 293691835) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park` | 6598564 | 2.25% (6598564 / 293691835) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full_fast` | 2088880 | 0.71% (2088880 / 293691835) |
| `vj-diag::<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves as core::ops::drop::Drop>::drop` | 54834 | 0.02% (54834 / 293691835) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::park_overflow` | 6693 | 0.00% (6693 / 293691835) |
| `vj-diag::<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::release_or_pool_empty_segment` | 4409 | 0.00% (4409 / 293691835) |
| `vj-diag::sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance` | 3225 | 0.00% (3225 / 293691835) |
| `vj-diag::g1_wild_judge::enabled::metrics::anon_huge_bytes` | 2698 | 0.00% (2698 / 293691835) |
| `vj-diag::<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::maybe_decay_small_pool` | 2310 | 0.00% (2310 / 293691835) |
| `libc.so.6::getenv` | 2062 | 0.00% (2062 / 293691835) |
| `libc.so.6::_int_free_merge_chunk` | 1794 | 0.00% (1794 / 293691835) |
| `libc.so.6::__strncmp_avx2` | 1283 | 0.00% (1283 / 293691835) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::sub_timespec` | 1188 | 0.00% (1188 / 293691835) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::depot_decay` | 1150 | 0.00% (1150 / 293691835) |
| `vj-diag::<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::invalidate_class_cursor_for_slot` | 888 | 0.00% (888 / 293691835) |
| `vj-diag::<sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::recycle` | 870 | 0.00% (870 / 293691835) |
| `libc.so.6::free` | 711 | 0.00% (711 / 293691835) |
| `vj-diag::<sefer_registry::registry::heap_core::core::HeapCore>::depot_park` | 665 | 0.00% (665 / 293691835) |
| `vj-diag::<sefer_segment::segment::segment_route::registration::RouteRegistration as core::ops::drop::Drop>::drop` | 617 | 0.00% (617 / 293691835) |
| `libc.so.6::_int_free_maybe_trim` | 576 | 0.00% (576 / 293691835) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::now` | 560 | 0.00% (560 / 293691835) |
| `vj-diag::<sefer_segment::segment::segment_route::directory::route_directory::EntryHandle>::free_sidecar` | 513 | 0.00% (513 / 293691835) |
| `vj-diag::<core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>>` | 511 | 0.00% (511 / 293691835) |
| `vj-diag::alloc::io::read::default_read_to_end::<std::fs::File>` | 495 | 0.00% (495 / 293691835) |
| `vj-diag::<sefer_segment::segment::segment_route::directory::route_directory::Shard>::locate` | 470 | 0.00% (470 / 293691835) |
| `vj-diag::<sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::own_cache_clear` | 466 | 0.00% (466 / 293691835) |
| `vj-diag::sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance` | 420 | 0.00% (420 / 293691835) |
| `libc.so.6::_int_free_chunk` | 408 | 0.00% (408 / 293691835) |
| `libc.so.6::unlink_chunk.isra.0` | 396 | 0.00% (396 / 293691835) |
| `vj-diag::core::str::converts::from_utf8` | 390 | 0.00% (390 / 293691835) |
| `libc.so.6::clock_gettime@@GLIBC_2.17` | 385 | 0.00% (385 / 293691835) |
| `libc.so.6::realloc` | 365 | 0.00% (365 / 293691835) |
| `vj-diag::<sefer_segment::segment::segment_directory::segment_directory_impl::SegmentDirectory>::clear_slot` | 348 | 0.00% (348 / 293691835) |
| `vj-diag::<alloc::raw_vec::RawVecInner>::finish_grow` | 271 | 0.00% (271 / 293691835) |
| `libc.so.6::_int_realloc` | 270 | 0.00% (270 / 293691835) |
| `vj-diag::aligned_vmem::os::unix::release_reservation` | 175 | 0.00% (175 / 293691835) |
| `libc.so.6::__syscall_cancel` | 153 | 0.00% (153 / 293691835) |
| `vj-diag::std::fs::read_to_string::inner` | 147 | 0.00% (147 / 293691835) |
| `libc.so.6::_int_malloc` | 122 | 0.00% (122 / 293691835) |
| `vj-diag::std::sys::fs::unix::try_statx` | 114 | 0.00% (114 / 293691835) |
| `vj-diag::<core::ffi::c_str::CStr>::from_bytes_with_nul` | 107 | 0.00% (107 / 293691835) |
| `???::0x00000000050bd5d0` | 94 | 0.00% (94 / 293691835) |
| `libc.so.6::read` | 84 | 0.00% (84 / 293691835) |
| `vj-diag::std::sys::env::unix::getenv::{closure#0}` | 70 | 0.00% (70 / 293691835) |
| `vj-diag::g1_wild_judge::enabled::scenarios::sample_smaps` | 68 | 0.00% (68 / 293691835) |
| `vj-diag::<std::sys::fs::unix::File>::open_c` | 63 | 0.00% (63 / 293691835) |
| `vj-diag::alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File>` | 58 | 0.00% (58 / 293691835) |
| `vj-diag::aligned_vmem::os::unix::reserve_aligned_raw` | 50 | 0.00% (50 / 293691835) |
| `vj-diag::<std::sys::sync::once::futex::Once>::call` | 49 | 0.00% (49 / 293691835) |
| `libc.so.6::munmap` | 42 | 0.00% (42 / 293691835) |
| `vj-diag::<alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global>` | 35 | 0.00% (35 / 293691835) |
| `libc.so.6::madvise` | 30 | 0.00% (30 / 293691835) |
| `libc.so.6::open` | 29 | 0.00% (29 / 293691835) |
| `libc.so.6::__strlen_avx2` | 28 | 0.00% (28 / 293691835) |
| `libc.so.6::mmap` | 26 | 0.00% (26 / 293691835) |
| `libc.so.6::__libc_malloc2` | 23 | 0.00% (23 / 293691835) |
| `libc.so.6::__memcpy_avx_unaligned_erms` | 23 | 0.00% (23 / 293691835) |
| `libc.so.6::malloc` | 22 | 0.00% (22 / 293691835) |
| `vj-diag::<std::sync::once_lock::OnceLock<std::time::Instant>>::initialize::<<std::sync::once_lock::OnceLock<std::time::Instant>>::get_or_init<<std::time::Instant>::now>::{closure#0}, !>` | 19 | 0.00% (19 / 293691835) |
| `libc.so.6::close` | 14 | 0.00% (14 / 293691835) |
| `vj-diag::<std::sync::once::Once>::call_once_force::<<std::sync::once_lock::OnceLock<std::time::Instant>>::initialize<<std::sync::once_lock::OnceLock<std::time::Instant>>::get_or_init<<std::time::Instant>::now>::{closure#0}, !>::{closure#0}>::{closure#0}` | 12 | 0.00% (12 / 293691835) |
| `libc.so.6::statx` | 11 | 0.00% (11 / 293691835) |
| `???::0x00000000050bd4e0` | 4 | 0.00% (4 / 293691835) |
| *(cell total)* | *293691835* | *100.00% (293691835 / 293691835)* |

#### `grow64` / `mi` / rep2 — total 182714216 Ir

| (object, function) display label | self Ir | share of cell total |
|---|---|---|
| `vj-diag::<g1_wild_judge::enabled::run::Run>::free` | 102760448 | 56.24% (102760448 / 182714216) |
| `vj-diag::mi_free` | 44066822 | 24.12% (44066822 / 182714216) |
| `vj-diag::g1_wild_judge::enabled::dispatch::a_dealloc` | 18874368 | 10.33% (18874368 / 182714216) |
| `vj-diag::g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval` | 14680111 | 8.03% (14680111 / 182714216) |
| `vj-diag::mi_option_get` | 239830 | 0.13% (239830 / 182714216) |
| `vj-diag::mi_bbitmap_setN` | 179935 | 0.10% (179935 / 182714216) |
| `vj-diag::_mi_arenas_free` | 164004 | 0.09% (164004 / 182714216) |
| `vj-diag::mi_bitmap_setN` | 162987 | 0.09% (162987 / 182714216) |
| `vj-diag::_mi_theap_page_reclaim` | 141312 | 0.08% (141312 / 182714216) |
| `vj-diag::mi_bitmap_clearN` | 135396 | 0.07% (135396 / 182714216) |
| `vj-diag::_mi_arenas_page_free` | 120950 | 0.07% (120950 / 182714216) |
| `vj-diag::_mi_page_free` | 112750 | 0.06% (112750 / 182714216) |
| `vj-diag::mi_abandoned_page_try_reclaim` | 108544 | 0.06% (108544 / 182714216) |
| `vj-diag::_mi_arenas_collect` | 102015 | 0.06% (102015 / 182714216) |
| `vj-diag::mi_page_map_set_range_prim` | 92250 | 0.05% (92250 / 182714216) |
| `vj-diag::_mi_page_free_collect` | 88064 | 0.05% (88064 / 182714216) |
| `vj-diag::_mi_prim_clock_now` | 86100 | 0.05% (86100 / 182714216) |
| `vj-diag::mi_bin` | 67639 | 0.04% (67639 / 182714216) |
| `vj-diag::__mi_stat_decrease` | 67628 | 0.04% (67628 / 182714216) |
| `vj-diag::_mi_page_retire` | 61543 | 0.03% (61543 / 182714216) |
| `vj-diag::_mi_arenas_page_unabandon` | 59392 | 0.03% (59392 / 182714216) |
| `vj-diag::mi_free_try_collect_mt` | 53248 | 0.03% (53248 / 182714216) |
| `vj-diag::_mi_page_map_unregister` | 51250 | 0.03% (51250 / 182714216) |
| `libc.so.6::clock_gettime@@GLIBC_2.17` | 45122 | 0.02% (45122 / 182714216) |
| `vj-diag::_mi_subproc` | 33336 | 0.02% (33336 / 182714216) |
| `vj-diag::mi_heap_main` | 24588 | 0.01% (24588 / 182714216) |
| `vj-diag::_mi_option_get_fast` | 24576 | 0.01% (24576 / 182714216) |
| `vj-diag::_mi_subproc_heap_main` | 20490 | 0.01% (20490 / 182714216) |
| `vj-diag::_mi_page_free_collect_partly` | 20480 | 0.01% (20480 / 182714216) |
| `vj-diag::_mi_preloading` | 12399 | 0.01% (12399 / 182714216) |
| `vj-diag::_mi_page_stats_bin` | 12300 | 0.01% (12300 / 182714216) |
| `vj-diag::_mi_clock_now` | 8200 | 0.00% (8200 / 182714216) |
| `vj-diag::mi_bitmap_clear` | 6150 | 0.00% (6150 / 182714216) |
| `vj-diag::__mi_stat_counter_increase` | 6144 | 0.00% (6144 / 182714216) |
| `vj-diag::_mi_os_purge_ex` | 2772 | 0.00% (2772 / 182714216) |
| `vj-diag::g1_wild_judge::enabled::metrics::anon_huge_bytes` | 2698 | 0.00% (2698 / 182714216) |
| `vj-diag::mi_bbitmap_set_chunk_bin` | 2445 | 0.00% (2445 / 182714216) |
| `libc.so.6::getenv` | 2062 | 0.00% (2062 / 182714216) |
| `vj-diag::mi_bbitmap_try_clearNC` | 1613 | 0.00% (1613 / 182714216) |
| `vj-diag::mi_arena_purge.isra.0` | 1452 | 0.00% (1452 / 182714216) |
| `vj-diag::mi_bitmap_chunkmap_try_clear.isra.0` | 1436 | 0.00% (1436 / 182714216) |
| `libc.so.6::__strncmp_avx2` | 1283 | 0.00% (1283 / 182714216) |
| `vj-diag::_mi_bitmap_forall_setc_ranges` | 1146 | 0.00% (1146 / 182714216) |
| `vj-diag::mi_arena_try_purge_visitor` | 1089 | 0.00% (1089 / 182714216) |
| `vj-diag::<core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>>` | 511 | 0.00% (511 / 182714216) |
| `vj-diag::alloc::io::read::default_read_to_end::<std::fs::File>` | 495 | 0.00% (495 / 182714216) |
| `vj-diag::core::str::converts::from_utf8` | 390 | 0.00% (390 / 182714216) |
| `vj-diag::mi_bbitmap_chunkmap_try_clear.isra.0` | 376 | 0.00% (376 / 182714216) |
| `libc.so.6::realloc` | 365 | 0.00% (365 / 182714216) |
| `vj-diag::_mi_prim_decommit` | 363 | 0.00% (363 / 182714216) |
| `libc.so.6::_int_realloc` | 282 | 0.00% (282 / 182714216) |
| `vj-diag::<alloc::raw_vec::RawVecInner>::finish_grow` | 271 | 0.00% (271 / 182714216) |
| `vj-diag::mi_option_is_enabled` | 231 | 0.00% (231 / 182714216) |
| `vj-diag::__mi_stat_counter_increase_mt` | 201 | 0.00% (201 / 182714216) |
| `vj-diag::_mi_os_page_size` | 201 | 0.00% (201 / 182714216) |
| `libc.so.6::madvise` | 198 | 0.00% (198 / 182714216) |
| `libc.so.6::__syscall_cancel` | 153 | 0.00% (153 / 182714216) |
| `vj-diag::std::fs::read_to_string::inner` | 147 | 0.00% (147 / 182714216) |
| `vj-diag::mi_arena_from_index` | 140 | 0.00% (140 / 182714216) |
| `vj-diag::mi_arena_slice_start` | 132 | 0.00% (132 / 182714216) |
| `libc.so.6::_int_malloc` | 122 | 0.00% (122 / 182714216) |
| `vj-diag::std::sys::fs::unix::try_statx` | 114 | 0.00% (114 / 182714216) |
| `vj-diag::<core::ffi::c_str::CStr>::from_bytes_with_nul` | 107 | 0.00% (107 / 182714216) |
| `vj-diag::mi_arenas_get_count` | 105 | 0.00% (105 / 182714216) |
| `???::0x00000000050bd5d0` | 94 | 0.00% (94 / 182714216) |
| `libc.so.6::read` | 84 | 0.00% (84 / 182714216) |
| `libc.so.6::_int_free_merge_chunk` | 76 | 0.00% (76 / 182714216) |
| `vj-diag::std::sys::env::unix::getenv::{closure#0}` | 70 | 0.00% (70 / 182714216) |
| `vj-diag::g1_wild_judge::enabled::scenarios::sample_smaps` | 68 | 0.00% (68 / 182714216) |
| `vj-diag::<std::sys::fs::unix::File>::open_c` | 63 | 0.00% (63 / 182714216) |
| `vj-diag::alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File>` | 58 | 0.00% (58 / 182714216) |
| `vj-diag::__mi_stat_decrease_mt` | 45 | 0.00% (45 / 182714216) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::sub_timespec` | 36 | 0.00% (36 / 182714216) |
| `libc.so.6::__memcpy_avx_unaligned_erms` | 35 | 0.00% (35 / 182714216) |
| `vj-diag::<alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global>` | 35 | 0.00% (35 / 182714216) |
| `libc.so.6::free` | 33 | 0.00% (33 / 182714216) |
| `vj-diag::<std::sys::pal::unix::time::Timespec>::now` | 32 | 0.00% (32 / 182714216) |
| `libc.so.6::malloc` | 30 | 0.00% (30 / 182714216) |
| `libc.so.6::open` | 29 | 0.00% (29 / 182714216) |
| `libc.so.6::__strlen_avx2` | 28 | 0.00% (28 / 182714216) |
| `vj-diag::_mi_bitmap_forall_setc_rangesn` | 25 | 0.00% (25 / 182714216) |
| `libc.so.6::_int_free_maybe_trim` | 24 | 0.00% (24 / 182714216) |
| `vj-diag::mi_option_get_size` | 18 | 0.00% (18 / 182714216) |
| `libc.so.6::_int_free_chunk` | 17 | 0.00% (17 / 182714216) |
| `libc.so.6::close` | 14 | 0.00% (14 / 182714216) |
| `vj-diag::_mi_os_minimal_purge_size` | 14 | 0.00% (14 / 182714216) |
| `libc.so.6::statx` | 11 | 0.00% (11 / 182714216) |
| `???::0x00000000050bd4e0` | 4 | 0.00% (4 / 182714216) |
| `???::0x00000000050bd680` | 2 | 0.00% (2 / 182714216) |
| *(cell total)* | *182714216* | *100.00% (182714216 / 182714216)* |

### Judge frame vs allocator code — grow64 job

The judge frame is the EXACT OBSERVED set of functions carrying the marker itself plus the judge teardown path (`Run::free`, `free_all_body`); every OTHER observed function with self Ir is reported below as allocator/other observed code — functions NOT observed in a window are never labeled or inferred, and no fabricated zero entry is ever emitted for an unobserved function. The frame is SCAFFOLDING only, NOT attribution: it delimits the judge harness inside the window so the remainder can be labeled allocator/other observed code; it assigns no cost to any component.

NOTE: the judge-frame function `g1_wild_judge::enabled::scenarios::free_all_body` is NOT observed in the grow64 window self-Ir tables; it is therefore excluded from the observed frame below (no fabricated 0 entry is emitted for it).

| function (observed) | sefer1 | mi1 | sefer2 | mi2 |
|---|---|---|---|---|
| `g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval` | 14680111 | 14680111 | 14680111 | 14680111 |
| `<g1_wild_judge::enabled::run::Run>::free` | 102760448 | 102760448 | 102760448 | 102760448 |
| *judge frame sum (Ir)* (marker + `Run::free` + `free_all_body` where observed) | 117440559 | 117440559 | 117440559 | 117440559 |
| *`a_dealloc` self Ir (Ir; judge dispatch wrapper PLUS, for sefer, the inlined `SeferAlloc::dealloc` body, see NOTE)* | 95684889 | 18874368 | 95684889 | 18874368 |
| *other observed out-of-line functions sum (Ir)* (cell total - judge frame sum - `a_dealloc` self Ir) | 80566387 | 46399402 | 80566387 | 46399289 |

NOTE: `g1_wild_judge::enabled::dispatch::a_dealloc` is the judge's dispatch wrapper around deallocation. It is reported in its own row and is excluded from the judge frame sum and from the out-of-line residual only for accounting. Its SELF Ir is NOT judge-only work: `SeferAlloc::dealloc` (`src/global/sefer_alloc/global_alloc.rs`) is `#[inline(always)]`, so for the sefer arm the instructions of the inlined allocator free path (and whatever that body inlines further) are recorded under the symbol `a_dealloc`. The sefer `a_dealloc` row is therefore judge dispatch PLUS inlined allocator free work, and this profile does not split the two. For the mi arm the freeing code is the out-of-line `mi_free` family, which is listed as its own functions; mi `a_dealloc` is dispatch plus only what its wrapper inlines. The two `a_dealloc` rows are NOT like-for-like and no share of the sefer/mi difference is attributed from them.

Observed shared-frame equality across arms/reps: all observed judge-frame values are EQUAL across the four cells. Callgrind repetitions are deterministic: equal values are exact repeats, NOT independent stochastic sampling.

Smoke profiles (`smoke_callgrind_sefer.out`, `smoke_callgrind_mi.out`) pass the same independent `check_window` oracle: sefer window Ir 293702886 Ir (marker self Ir 14680111 Ir, window_oracle_ok=true); mi window Ir 182713105 Ir (marker self Ir 14680111 Ir, window_oracle_ok=true).

## Clean paired series — growmix job (20 rotated sefer/mi pairs, scale 1, clean binary only)

Per-rep paired ratio = **sefer ns_per_op / mi ns_per_op** (UNITLESS; numerator = sefer ns_per_op in nanoseconds per operation, denominator = mi ns_per_op in nanoseconds per operation, same rep, same host, never pooled). clean_series_ok=true.

| rep | sefer ns_per_op ratio (sefer / mi) |
|---|---|
| 1 | 1.193362 |
| 2 | 1.177163 |
| 3 | 1.162385 |
| 4 | 1.180790 |
| 5 | 1.153897 |
| 6 | 1.148608 |
| 7 | 1.183345 |
| 8 | 1.170735 |
| 9 | 1.198142 |
| 10 | 1.156230 |
| 11 | 1.179261 |
| 12 | 1.171896 |
| 13 | 1.166743 |
| 14 | 1.166774 |
| 15 | 1.158758 |
| 16 | 1.161651 |
| 17 | 1.190550 |
| 18 | 1.173503 |
| 19 | 1.162625 |
| 20 | 1.152556 |

- median of the 20 paired ratios = 1.168754 (UNITLESS)
- geomean of the 20 paired ratios = 1.170369 (UNITLESS; exp(mean of log ratios))
- two-sided 95% Student-t interval over the log ratios (df = 19, critical t = 2.0930240544082634): [1.163831, 1.176944] (UNITLESS)

## Clean paired series — grow64 job (20 rotated sefer/mi pairs, scale 1, clean binary only)

Per-rep paired ratio = **sefer ns_per_op / mi ns_per_op** (UNITLESS; numerator = sefer ns_per_op in nanoseconds per operation, denominator = mi ns_per_op in nanoseconds per operation, same rep, same host, never pooled). clean_series_ok=true.

| rep | sefer ns_per_op ratio (sefer / mi) |
|---|---|
| 1 | 1.209214 |
| 2 | 1.189404 |
| 3 | 1.189666 |
| 4 | 1.195400 |
| 5 | 1.195666 |
| 6 | 1.181115 |
| 7 | 1.253165 |
| 8 | 1.218245 |
| 9 | 1.217471 |
| 10 | 1.045201 |
| 11 | 1.209385 |
| 12 | 1.364194 |
| 13 | 1.224054 |
| 14 | 1.226580 |
| 15 | 1.240400 |
| 16 | 1.254771 |
| 17 | 1.232099 |
| 18 | 1.258305 |
| 19 | 1.256964 |
| 20 | 1.207753 |

- median of the 20 paired ratios = 1.217858 (UNITLESS)
- geomean of the 20 paired ratios = 1.217148 (UNITLESS; exp(mean of log ratios))
- two-sided 95% Student-t interval over the log ratios (df = 19, critical t = 2.0930240544082634): [1.190205, 1.244701] (UNITLESS)

## Inherited GO/NO-GO bounds (VERBATIM; later candidate only)

The slot declares NO GO/NO-GO of its own; the following is inherited VERBATIM (P426 design §8, P425 §10 / P380 §7) and scopes a **LATER runtime candidate** only — never this Callgrind-only diagnostic profile:

> - **GO (parity), per scenario/host cell:** paired sefer/mi time ratio with the
>   candidate enabled has 95% upper bound ≤ 1.1 (point ≤ 1.1 required), with the
>   `ctl/b` control interval containing 1. Cells: the five small scenarios
>   (`grow64`, `growmix`, `regrow`, `wild`, `phase`), plus `large`/`vecgrow`
>   no-regression controls within control noise.
> - **Peak RSS guard, per cell vs base `b`:** breach only when
>   **ratio > 1.10 AND delta > 64 MiB** (P380 §7 phrased as pass = ratio ≤ +10%
>   OR delta ≤ +64 MiB; the OPEN_ITEMS #387/P419 text uses the breach form).
> - Rows per host, never pooled. Any flush-path candidate additionally needs the
>   L-4 and partial-prepare oracles green (P380 §7).

<!-- END GENERATED P426 RESULTS -->
