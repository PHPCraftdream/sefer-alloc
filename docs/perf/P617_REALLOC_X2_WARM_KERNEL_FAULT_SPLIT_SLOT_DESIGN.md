# P617 — realloc x2 warm kernel/fault split slot design (design-only: no measurement, no code, no dispatch, no default change)

Task #531 (parent card 165 in `docs/perf/OPEN_ITEMS.md`; follows the P616
readout, `docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md`, PR #629).
Design-only document: it determines whether the residual of the best P609
arm (`sefer_hpbmin1`) against `mi` on `realloc_x2_warm` can be split into
kernel/fault time and user-space time, specifies the measurement plan and the
preregistered P617 slot, freezes the decision criteria and outcome letters
BEFORE any data, and plans the code for a SEPARATE task.

**No measurement was taken here, no code was written, no workflow was
dispatched, no runtime behavior or default changed, `perf(runtime)` is not
used; `Cargo.toml` is untouched; `docs/perf/p6*/**` and the P609-P616
designs/reports are untouched.** Every number quoted below is cited from
P616/P609/P615/P613 documents (or read from source code where marked); no
number is new measurement and none is recomputed by hand. Owner decision
2026-12-20 (by sense, quoted by P613 §"Documentation plan"):
"исследовать и, возможно, вытащить наружу несколько флагов, если есть что
настраивать; 10% — уже хорошая разница; все флаги — с подробной
документацией" — the 10% bar is frozen below on the conservative edge, and
each candidate flag carries a full Documentation plan (§5).

## Allocator layer under test

The REAL installed `#[global_allocator]` reached through `std::alloc`
(`std::alloc::realloc` / `__rust_realloc`) — the layer the P609/P454
promotion question applies to, NOT a direct `SeferAlloc`/`HeapCore`/
`AllocCore` handle call (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:26-40`;
`examples/p454_global_allocator_shared/workload.rs:4-7`). Four structurally
separate example binaries, one `#[global_allocator]` static fixed per process
(`SeferAlloc` for the three Sefer binaries, `mimalloc::MiMalloc` for `mi`),
one fresh OS process per (rep, arm): `sefer` (shipped defaults),
`sefer_rmmin1` (`huge_page_realloc_min_bytes(1 << 20)`), `sefer_hpbmin1`
(`huge_page_block_min_bytes(1 << 20)` only), `mi` (a same-shape diagnostic
mimalloc judge rebuilt for this slot — the frozen P454 `mi` binary cannot
emit the split fields). A P617 statement prices this installed-global-allocator
layer only; the direct-`GlobalAlloc` G1 judge layer and a real application's
own allocation mix are NOT measured or claimed.

## 0. Question and frozen facts

One question: which part of the `sefer_hpbmin1`-vs-`mi` warm `realloc_x2_warm`
residual is kernel/fault time and which is user-space code (instructions on
the realloc path, copy work of `ReallocMove`)? P609 froze criteria C1-C5 and
by the preregistered letter no criterion fired (C5 residual,
`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:215-227`); P616
found the P609 record form carries no `user_ms`, `kernel_ms` or `faults`
(0/960 records each) and returned outcome Z — data insufficient
(`docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:252-256,318`).

Frozen facts from the archived P609/P616 numbers (quoted, never recomputed):

- Warm `realloc_x2_warm` ratios: `sefer_hpbmin1/sefer 0.5121 [0.5069; 0.5173]`,
  `sefer_hpbmin1/sefer_rmmin1 0.9762 [0.9658; 0.9868]`,
  `sefer_rmmin1/sefer 0.5246 [0.5200; 0.5291]`, `sefer/mi 2.8516 [2.7625; 2.9435]`,
  `sefer_hpbmin1/mi 1.4602 [1.4139; 1.5081]`
  (`docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:163-168`; the
  same numbers are the P609 report's GENERATED `ratios_realloc_x2_warm`,
  `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`).
- Warm per-arm median window (`wall_ns` over 18 ops) and `ns_per_op`:
  `sefer` 1,212,816 ns / 67,378.7 ns/op; `sefer_rmmin1` 634,691 ns /
  35,260.6; `sefer_hpbmin1` 623,458 ns / 34,636.6; `mi` 418,094 ns /
  23,227.5 (`docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:103-106`).
- Residual component (`sefer_hpbmin1 - mi`, median-of-arm difference):
  `ns_per_op +11409.1 ns/op`, `wall_ns +205364 ns` per rep; over 80 paired
  reps that is ~16.4 ms of wall time in total (`:170-173,185`; the 80-rep
  product is arithmetic on the quoted per-rep difference, not a measurement).
- Path census identical across the three Sefer arms in 80/80 reps; the arms
  differ by +1 fresh-advice attempt per rep and 4096 vs 0 KiB median
  `anon_huge_pages_kib` (`:108-115,268-273`; anon is a coverage proxy read
  after the timed region, never a fault counter,
  `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:305-307`).
- The P609 warm workload window is ONE timed chain: `alloc 64 B`, 16 `realloc`
  steps to 4 MiB, `free` — `ops = 18` (`examples/p454_global_allocator_shared/workload.rs:182-199,368-379`;
  `docs/perf/p609/p609_slot_tools.py:157-158` SCENARIO_OPS); one untimed
  warm-up chain 64 B -> 1 MiB runs before it (`workload.rs:201-215`).

## 1. Can the warm window be split? Sources and limits (answers, with estimates)

### 1.1 Exact `minflt`/`majflt` over the timed window — YES, exact

`/proc/self/stat` fields 10 (`minflt`) and 12 (`majflt`) are exact integer
page-fault counters with no quantization (the same counters `getrusage(2)`
exposes as `ru_minflt`/`ru_majflt`; `docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md:42-43`).
They can be added to the P609 judge in a std-only way (no new dependency,
no `Cargo.toml` edit):

- read the file into a fixed stack buffer through a helper that is called
  once as a discarded warm read before the baseline, so its own buffers and
  stack pages are already resident;
- baseline read immediately AFTER `workload::warmup` and BEFORE
  `workload::run_timed`; post read immediately AFTER `workload::run_timed`
  returns and BEFORE the existing realloc-counter / advice / anon reads —
  all outside the timed region (the P609 rule "no smaps or counters inside
  the timed region", `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md:128`);
  [erratum 2026-12-20, task #542: in the implemented judge this read order
  was corrected — the proc_stats snapshot is taken AFTER the window
  realloc-counter read. The prescribed order put a `Vec<&str>`-growing
  parse inside the counter window (+4 realloc_calls per window); run
  50677777549 fail-closed. Design constants, criteria and outcome letters
  are unchanged.]
- record exact deltas as nonnegative integers (`faults_minor`, `faults_major`)
  and fail closed (exit 2, never a fabricated zero) on Linux read/parse
  failure; JSON `null` off Linux (the `anon_huge_pages_kib` fail-closed
  style, `examples/p609_global_allocator_shared/sefer_judge.rs:180-217,321-324`).

Bracket caveat stated up front: the two reads bracket the timer rather than
the timer itself; between the baseline read and the timer start lie one
function call and `run_timed`'s `chain_sizes` computation (pure integer
arithmetic on the stack, no heap allocation — `workload.rs:153-180,368-373`),
and after the timer stop lie the return and the post read. The delta is
therefore the timed-window faults plus an O(1) reader artifact; the warmed
pre-read makes that artifact small and constant across arms, but a literal
zero artifact is NOT proven from code alone (no measurement here). This is
exact-page-fault mechanism evidence, not a wall-time attribution.

### 1.2 Kernel/user time from `/proc/self/stat` or `getrusage` — NOT usable for the single window

`/proc/self/stat` fields 14/15 (`utime`/`stime`) are counted in `USER_HZ`
ticks (10 ms on Linux; `examples/g1_wild_judge/metrics.rs:86-103`, the G1
judge's `user_ms`/`kernel_ms` fields, `docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:78-80`).
The P609 warm window is 0.418 ms (`mi`) to 1.213 ms (`sefer`) — 4.2% to 12.1%
of ONE 10 ms tick (`:103-106`). A single rep's tick delta is 0 or 1 tick;
the quantization error (10 ms) is 8x to 24x the whole per-rep window
(0.418-1.213 ms). Worse, the entire `sefer_hpbmin1 - mi` residual is
+205,364 ns per rep (~0.205 ms) — about 0.02 tick per rep; across all 80
paired reps it sums to ~16.4 ms, i.e. ~1.64 ticks, still below the 2-tick
difference a split would need to resolve (`:170-173`). **Even pooling all 80
reps of the warm job cannot resolve the kernel/user split of the P609
single-chain window from tick counters.** `getrusage(RUSAGE_THREAD)`
`ru_utime`/`ru_stime` report in microsecond fields but are charged from the
same tick-based scheduler accounting on mainstream kernels (kernel property,
not measured here; P615 reached the same conclusion for the G1 judge,
`docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md:43`: "no finer
kernel-time source available outside per-syscall instrumentation").

### 1.3 Finer sources without new dependencies and without `Cargo.toml` edits

- **`clock_gettime(CLOCK_THREAD_CPUTIME_ID)` / `CLOCK_PROCESS_CPUTIME_ID`** via
  an `unsafe extern "C"` declaration in a Linux-only helper (glibc symbol
  already linked by std; examples already contain `unsafe` for `std::alloc`
  calls, e.g. `examples/p454_global_allocator_shared/workload.rs:89-112`; no
  new crate, no `Cargo.toml` edit): nanosecond-resolution TOTAL CPU time
  (user + kernel). It separates CPU time from wall time (detects blocked /
  steal time) but **does not split user from kernel**.
- **`/proc/self/stat` minflt/majflt** (§1.1): exact faults, no split.
- **Per-syscall / `perf` / `ftrace` instrumentation** would be needed for a
  true user/kernel boundary; it needs host privileges/tooling outside the
  slot constraints (P615 §1(c)) and is NOT proposed.

### 1.4 The only resolvable split: a REPEATED window (a DIFFERENT regime)

To make the 10 ms ticks resolve the split, the timed window must be lengthened
inside one process: call the frozen `workload::run_timed(ReallocX2Warm, seed, scale)`
`R` times inside one outer timer (sum `ops`, fold the deterministic `checksum`),
one warm-up before. Preregistered choice: **`R = 512`** (scenario
`realloc_x2_warm_repeat`). Scaled from the P609 warm medians (`:103-106`),
one rep's window is ~319 ms (`hpbmin1`), ~325 ms (`rmmin1`), ~621 ms (`sefer`)
and ~214 ms (`mi`) — 21 to 62 `USER_HZ` ticks (>= 20 ticks per arm with ~2x
margin); the residual is ~105 ms (~10.5 ticks) per rep, and across 80 paired
reps the tick-quantization noise on a mean paired difference is ~1 ms, i.e.
~1% of the residual — enough to resolve a 50/50 split decision. Frozen
adequacy gate in §3 (window >= 100 ms per arm, bootstrap CI width <= 0.20,
else outcome Z'). These figures are an UPPER-bound extrapolation of the
single-chain window to the repeated regime (the §1.4 item 4 composition keeps a fresh leg in
every chain, so per-chain work should stay close to the single chain's
plus one release), not a measurement; the frozen
>= 100 ms adequacy gate protects against a shorter-than-planned window.

Named facts and risks of the repeated window ("not the same code path/regime"):

1. **Deposit residency and admission/release (verified in code).** A freed
   Large span is deposited with its pages COMMITTED — no decommit on
   deposit (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/mem_impl.rs:588-597`);
   a deposit is admitted while `used + usable_size <= budget` with an
   evict-oldest retry, and a deposit whose `usable_size` ALONE exceeds the
   budget is refused INFEASIBLY — the single-deposit-vs-budget pre-check
   skips the eviction loop entirely (`mem_impl.rs:547-556`, call `:558`;
   `alloc_core_large_cache.rs:439`) — and the refused span is EAGERLY
   RELEASED (munmap) right away (`mem_impl.rs:666-690`; release call
   `:689`). Budget defaults IN THE SLOT BUILD (verified): `production`
   includes `large-cache-adaptive` (`Cargo.toml:561`), which enables
   `large-cache-extended` (`Cargo.toml:467`, feature `:460`); under extended
   `resolved_budget_bytes` (`large_cache_config.rs:849-856`) returns
   `Some(DEFAULT_EXTENDED_BUDGET_BYTES = DEFAULT_HEADROOM_BYTES = 256 MiB)`
   for an unset budget (`:197-198`) — the CONFIGURED default is NOT `None`.
   The budget is EFFECTIVELY unlimited (`None`) only because
   `adaptive_budget = cfg.budget_bytes.is_none()`
   (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/lifecycle.rs:61`)
   makes `large_cache_effective_budget` return `None` while the adaptive
   policy is on (`large_cache_adaptive.rs:263-275`) — the mechanism behind
   `README.md:645`; an explicit `budget_bytes(4 MiB)` sets `adaptive_budget =
   false` → effective `Some(4 MiB)` (`:266-275`). Both (a) and (c)
   conclusions are unchanged: the default admits both deposits, the 4 MiB
   budget rejects the 8 MiB one. Headroom floor 256 MiB (`README.md:644`;
   `large_cache_config.rs:97-99`), decay interval 1000 ms
   (`large_cache_config.rs:101-102`), decay releases nothing at the 12 MiB
   retained here (adaptive gate `alloc_core_large_cache.rs:855-861`);
   `LARGE_CACHE_SIZE_FACTOR = 2`
   (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_impl.rs:153`).
   Consequence: a cache HIT runs no fresh advice (hit branch
   `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs:325-528`
   vs the fresh slow path `:721-728`; P609 design F5/F6,
   `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md:31-32`) and
   first-touches no pages of its own — it copies into the deposited span's
   already-resident pages.
2. **Usable-size rounding (verified).** `needed = hdr_aligned + size`
   (`alloc_core_large.rs:277`) is rounded up to whole SEGMENT units (the
   `not(feature = "exact-span-large")` block
   `alloc_core_large.rs:298-308`; the feature is NOT in `production`), and
   a fresh span stamps `span_usable = usable` (`alloc_core_large.rs:800-813`).
   In this chain: the 256 KiB move leg's usable = 4 MiB; the 4 MiB move
   leg's usable = 8 MiB (the header pushes it past one SEGMENT). The
   intermediate Large destinations 512 KiB / 1 MiB / 2 MiB grow IN PLACE
   inside that 4 MiB usable span (`realloc_fastpath.rs:290-292,433-493`;
   geometry `payload_off + new_eff <= span_usable`, `:445-455`) with no
   allocation; the two move legs are the 256 KiB Small→Large promotion and
   the 2→4 MiB step, which moves because the header pushes `payload_off +
   4 MiB` past the 4 MiB usable span (`:445-455`; move leg
   `mem_impl.rs:923-998`) — the census P609 measured
   (`move_dest_large_realloc_move` 2 + `realloc_inplace` 3 per chain,
   `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:183-191`).
3. **Verified trace of the PLAIN repetition — variant (a), REJECTED.**
   Chain 1 repeats the P609 structure (the 256 KiB leg hits the warm-up
   deposit; the 4 MiB leg goes fresh); at its end TWO spans are deposited:
   the grown warm-up span (4 MiB usable) and the chain's fresh span
   (8 MiB usable). In chains 2..R BOTH Large legs HIT: best-fit accepts a
   cached span when `usable_size >= usable && usable_size <= 2 * usable`
   (`alloc_core_large.rs:327-331`; scan
   `alloc_core_large_cache.rs:118-131`) and picks the SMALLEST qualifying —
   the 4 MiB span serves the 4 MiB-usable leg (4 >= 4 && 4 <= 8) and the
   8 MiB span serves the 8 MiB-usable leg (8 >= 8 && 8 <= 16). Per chain
   from chain 2 on: 0 fresh + 2 hits + 0 mmap/madvise/faults (both spans's
   pages resident since chain 1, item 1; decay releases nothing, item 1).
   Variant (a) therefore collapses the kernel side of every sefer arm BY
   CONSTRUCTION — structurally Y, or a VOID job under the composition
   oracle — and is REJECTED. (Correction of the previous revision: its
   "cache EMPTY at the 4 MiB leg / one fresh per chain" claim ignored the
   header-driven 8 MiB rounding and the second deposit; the P609-archive
   argument said nothing about chains 2+ — a single chain after warm-up is
   exactly P609 design F9's window.)
4. **CHOSEN variant (c): `budget_bytes(4 MiB)` on ALL FOUR sefer-family
   binaries in Job R** (const builder on top of the exact P609 configs;
   the P613 `sefer_cache_off` precedent for const budget knobs). Verified
   per-chain arithmetic (every chain, including chain 1): the 8 MiB deposit
   alone exceeds the 4 MiB budget → refused INFEASIBLY without an eviction
   cascade (item 1) → exactly 1 RELEASE; the 4 MiB deposit passes
   (`0 + 4 MiB <= 4 MiB`). Per chain: 1 HIT (256 KiB leg on the surviving
   4 MiB deposit) + 1 FRESH (4 MiB leg; knob arms exactly 1 positive
   advice, plain `sefer` 0 — pinned) + exactly 1 RELEASE — the SAME
   fresh/hit composition as the P609 window (1 fresh + 1 hit) plus one
   release. The release is ASSUMED arm-independent to first order (the
   released span is the fresh 8 MiB span: THP-advised in the knob arms,
   pinned/non-advised in plain `sefer`), and an arm-independent additive
   kernel event cancels in the paired residual
   (`(hpb + r) - (mi + r) = hpb - mi`); deviations from that assumption
   (release-cost differences of advised vs pinned spans) are second-order
   and a named limit (§6). Named risks: the sefer arms' Job R configs deviate from Job
   W/P609 by the budget knob; `mi` has no such knob and keeps its own
   caching; Job R launches separate `_b4m` binaries (§2.1, §5).
5. **Rejected alternatives.** (b) `budget_bytes(0)`: BOTH deposits are
   infeasible under 0 → 2 fresh + 2 releases per chain — a larger
   distortion than the repetition itself. (e) dropping Job R: would leave
   the split unsolvable with std-only sources (§1.2-1.3) although (c)
   preserves the P609 fresh/hit composition — rejected. No other existing
   const knob sizes cache retention per span (the retention knobs —
   `headroom_bytes`/decay/`mode`/depot/route — control WHEN bytes are
   released, not which deposits are admitted;
   `crates/core/sefer-policy/src/large_cache_config.rs:413-752`).
6. **Oracle honesty.** The frozen composition oracle O2 checks the
   ADVISED-fresh count (== 1 per chain: == 1 per record in Job W, == 512
   per record in Job R; plain `sefer` records 0 — pin, not counted). A
   MISSING HIT leg (the 256 KiB leg going fresh below-minimum) is NOT
   counter-observable — no hit/fresh counter exists (the P609 known gap) —
   and is checked DESCRIPTIVELY via the per-chain fault tables: a fresh
   256 KiB leg adds ~32 first-touch minor faults per chain, a hit adds ~0.
   X/Y verdicts remain scoped to the repeated regime and do NOT transfer
   to the P609 single-chain window without separate justification (§3.2).
7. The repeated window's own ratios are a different regime and are NEVER
   compared to P609's archived ratios.

**What remains NOT resolvable by any source allowed here:** the exact
kernel-vs-user split of the P609 single 16-realloc chain window; the split of
kernel time between page-fault handling and `mmap`/`madvise`/`munmap`; any
mimalloc-internal mechanism (public knowledge only, P609 design F8,
`:34`); and whether the repeated-window split transfers — explicitly out of
scope: X/Y are regime-scoped verdicts (§3.2), never a P609-window claim.

### 1.5 Record form plan (chosen: versioned schema v2 in NEW files; old arms byte-identical)

Choice: a new record schema **`p617-global-allocator-record`, `schema_version: 2`**
emitted by NEW P617 judge files; **ZERO existing P609/P454 example files are
edited**, so the old P609/P454 arm binaries' JSON stays byte-identical by
construction (the P454→P609 copy precedent, `examples/p609_global_allocator_shared/sefer_judge.rs:3-4`).
The alternative (add a compile-time flag inside the existing P609 shared
judge) is rejected: it edits the frozen P609 source and needs a feature/arg
surface to keep v1 bytes exact. Version-in-data is explicit and fail-closed:
P617 tools reject any `p609-global-allocator-record`/v1 or
`p454-global-allocator-record` record.

New v2 top-level keys (existing P609 fields keep their names and semantics):
`schema:"p617-global-allocator-record"`, `schema_version:2`,
`window:{"mode":"single_chain"|"repeated_chain","repeat_chains":1|512,"ops":18|9216,"cache_budget_bytes":null|268435456|4194304}` (the RESOLVED config value: null on `mi`; 268435456 = the extended 256 MiB default on Job W sefer arms — effective budget `None` per §1.4 item 1; 4194304 on Job R sefer arms),
`faults_minor`, `faults_major` (exact integer deltas, §1.1),
`faults_scope:"proc_self_stat_fields_10_12_delta_bracketing_timer"`,
`user_ms`, `kernel_ms` (integer tick deltas x 10 ms, recorded in BOTH jobs
but used for the split ONLY in the repeated job with the §3 adequacy gate;
the single-window values are reported as quantized and excluded),
`user_kernel_source:"proc_self_stat_utime_stime_ticks_user_hz_100"`,
`tick_ms:10`, `thread_cpu_ns`, `process_cpu_ns` (fine total CPU deltas,
§1.3, `null` off Linux / on clock error), `cpu_clock_source:"clock_gettime_CLOCK_THREAD_PROCESS_CPUTIME_ID_via_extern_c"`,
plus the unchanged P609 fields (`seed`, `scale`, `ops`, `wall_ns`,
`ns_per_op`, `peak_rss`, `end_rss`, `anon_huge_pages_kib`, `checksum`,
`process`, `config`, `path_oracle`, `realloc_counters`,
`realloc_advice_attempts`, `realloc_advice_applicable`). The `sefer` binary
accepts arm argument `sefer` OR `sefer_control` (same plain-default config
and static; record `arm` = the argument; `binary` fixed to
`p617_global_allocator_sefer`), the P615/P607 control-anchor idiom
(`docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md:53`;
`docs/perf/p607/p607_slot.yml:95`).

## 2. Arms, jobs, reps and control anchor

### 2.1 Arms (5, exact order; all through the installed `#[global_allocator]`)

| # | arm | binary | config | purpose |
|---|-----|--------|--------|---------|
| 1 | `sefer` | `p617_global_allocator_sefer` | shipped defaults | base |
| 2 | `sefer_control` | same `sefer` binary, arm label `sefer_control` | identical plain defaults | in-run control anchor (§2.4) |
| 3 | `sefer_rmmin1` | `p617_global_allocator_sefer_rmmin1` | `huge_page_realloc_min_bytes(1 << 20)` | P609/P454 lever, control |
| 4 | `sefer_hpbmin1` | `p617_global_allocator_sefer_hpbmin1` | `huge_page_block_min_bytes(1 << 20)` only | the comparison arm under test |
| 5 | `mi` | `p617_global_allocator_mimalloc` | mimalloc default | rebuilt same-shape diagnostic reference (v2 fields) |

Job R launches the SAME five arm labels on the `_b4m` sefer-family
binaries: `p617_global_allocator_sefer_b4m` (also the `sefer_control`
label), `p617_global_allocator_sefer_rmmin1_b4m`,
`p617_global_allocator_sefer_hpbmin1_b4m` — each is the exact P609 config
plus `budget_bytes(4 MiB)` (§1.4 item 4); `mi` and all Job W launches use
the plain binaries. The record's `binary` field names the actual binary
and `window.cache_budget_bytes` carries the resolved budget (§1.5): null
on `mi`, 268435456 on Job W sefer arms (effective budget `None` per §1.4
item 1), 4194304 on Job R sefer arms.

**CAND-1/2/3 are NOT arms of this slot.** Checked against the code, none is
a constant of the existing public API (all need a library code change, so
they belong to a separate slot/design after outcome X, not to the split
question):

- **CAND-1 `realloc_advise_on_cache_hit`** — the cache-hit path returns the
  cached slot without any advice call (`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs:325-528`);
  `advise_fresh_large` is reached only on the fresh slow path (`:721-728`).
  No existing `LargeCacheConfig`/`ThpTuple` field selects advice on a cache
  hit (`crates/core/sefer-policy/src/large_cache_config/thp.rs:42-141`;
  README states reuse of a mapping does not reapply policy, `README.md:2669`).
- **CAND-2 `thp_below_min_pin`** — the below-minimum branch calls
  `disable_thp_best_effort(segment)` unconditionally when no minimum-eligible
  span/reserved capacity can serve the request
  (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs:180-195`);
  no existing field selects `LeaveUnchanged`. The origin filter
  (`:132-145`) only suppresses the whole origin (including positive advice),
  which is NOT the candidate's semantics.
- **CAND-3 `realloc_move_span_segments`** — a fresh Large span is rounded to
  whole `SEGMENT` units (`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs:297-302` —
  the `not(feature = "exact-span-large")` arm; the feature only narrows
  reservations to page-rounded exact sizes and adds no sizing knob, so the
  conclusion holds);
  no existing config field adds extra segments to a `ReallocMove`
  destination (`thp.rs` fields concern THP only; cache `budget_bytes`/
  `headroom_bytes`/`mode`/decay/depot/route knobs control retention, not
  reservation size, `crates/core/sefer-policy/src/large_cache_config.rs:413-752`).

Existing public handles (`huge_page_block_min_bytes`,
`huge_page_realloc_min_bytes`) already cover the P609 knob arms; no new flag
is justified by the archived data (P616:287-291).

### 2.2 Jobs, scenarios, rounds

- **Two one-host jobs, both warm**, same hand of arms:
  1. **Job W (primary, exact P609 window)**: scenario `realloc_x2_warm`,
     `window.mode=single_chain`, `repeat_chains=1`, `ops=18`; re-measures
     the P609 arms in THIS run with v2 fields.
  2. **Job R (split job)**: scenario `realloc_x2_warm_repeat`,
     `window.mode=repeated_chain`, `repeat_chains=512`, `ops=18*512=9216`
     (§1.4); the sefer-family launches use the `_b4m` binaries
     (`budget_bytes(4 MiB)`, §2.1 and §1.4 item 4); per-chain composition
     expectation and its frozen oracle in §1.4 items 4 and 6 and §2.3 O2;
     provides the kernel/user split under the §3.1 regime-SHAPE gate and
     the §3.2 regime scoping.
- **Cold/x1p25 are NOT rerun**: the question is the warm residual; P609
  measured both controls; P609's do-not-repeat forbids rerunning the same
  4-arm x 3-scenario matrix as a standalone question
  (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:351-356`).
- **Reps**: 80 paired reps per arm per job (P609 pairing), seed
  `rep * 7 + 3` identical across arms and jobs; one fresh OS process per
  (rep, arm); rotating arm order `(rep + job_index + k) % 5` (the P609
  rotation generalized to 5 arms, `docs/perf/p609/p609_slot.yml:177-227`).
  Total 5 x 80 = **400 records per job, 800 records for the two jobs**.
  80 reps preserve P609's narrow intervals (half-widths ~1-5% relative on the
  warm ratios, `docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:163-168`)
  so a 10% lower-bound effect is well inside power; the repeated window adds
  21-62 ticks per rep (upper-bound extrapolation, §1.4). The ONLY derived
  expectation for the split is the §1.4
  tick-quantization bound (~1 ms of mean paired-difference noise against a
  ~105 ms per-rep residual); no CI width is predicted here — adequacy is
  decided by the frozen width gate of §3.1 (<= 0.20), not by an expectation.
- **Fault/advice composition tables (descriptive, BOTH jobs)**: exact
  `faults_minor`/`faults_major` and fresh-advice attempts per arm, per rep
  (Job W) and per chain = total/512 (Job R), are printed in the report as
  DESCRIPTIVE mechanism tables — the empirical check of the §1.4 items 4 and 6
  composition expectation; they are never time evidence.
- One host per job; hosts and jobs are NEVER pooled; absolute times are
  never compared across jobs. Job W and Job R compare only their own
  within-job paired series.

### 2.3 Oracles (fail-closed per record before any decision)

- **O1 config (R26-4)** unchanged from P609: requested == resolved ==
  process tuple, `config_conflicts_delta == 0`, `tuple_conflicts_delta == 0`
  for every Sefer arm; `sefer_hpbmin1` resolved `min_bytes == 1048576`,
  `huge_page_realloc_min_bytes == null`; `sefer_control` carries the plain
  `sefer` tuple (`docs/perf/p609/p609_slot_tools.py:247-299`). Budget
  readback (R26-4): `window.cache_budget_bytes` == 4194304 in every Job R
  Sefer record (`_b4m` binaries), == 268435456 in every Job W Sefer record
  (the resolved extended default; effective budget `None` per §1.4 item 1),
  null on `mi` (resolved from the const config
  `LargeCacheConfig::resolved_budget_bytes`,
  `crates/core/sefer-policy/src/large_cache_config.rs:849-856`).
- **O2 activation (frozen, per §1.4 items 4 and 6)**: knob arms
  (`sefer_rmmin1`, `sefer_hpbmin1`) fresh-advice attempts == 1 per chain —
  == 1 per record in Job W and == 512 per record in Job R (the P609
  archived counts were exactly 1 [1..1] in 80/80 warm records per knob arm,
  `docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:104-105`); plain
  `sefer` arms record 0 (their fresh 4 MiB leg is below the 8 MiB minimum
  and pinned — the observer counts positive advice only), recorded, not
  gated. A count of 0 would mean NO advised fresh leg at all — the §1.4
  item 3 (a)-trace failure mode — and VOIDs the job, never a silent Y. A
  MISSING HIT leg is NOT counter-observable (no hit/fresh counter;
  §1.4 item 6) and is checked descriptively via the per-chain fault
  tables (a fresh 256 KiB leg adds ~32 minor faults per chain, a hit ~0).
- **O3 path census** derived from `chain_sizes`, never hardcoded
  (`docs/perf/p609/p609_slot_tools.py:126-224`): `realloc_calls == 16 * R`
  (16 for job W, 8192 for job R), `inplace + move_dest_large_realloc_move ==
  5 * R`, and move-destination identity; per-chain consistency is checked by
  the §3.1 regime-SHAPE gate.
- **O4 v2 field oracles** (new, fail-closed): schema `p617-global-allocator-record`
  v2 only; `window.mode/repeat_chains/ops` match the job scenario; Linux
  `faults_minor`/`faults_major` are integers >= 0 (non-Linux: null);
  `user_ms`/`kernel_ms` integers >= 0; `tick_ms == 10`; `thread_cpu_ns` /
  `process_cpu_ns` integers >= 0; deterministic same-rep `seed`/`ops`/
  `checksum` pairing across all 5 arms; `window.cache_budget_bytes` matches
  the job: 268435456 in Job W Sefer records, 4194304 in Job R Sefer
  records (`_b4m`), null on `mi` — never any other value.
- **Identity (post-dispatch VOID)**: `bin.sha256` parsed by BASENAME (the
  fixed P609 identity check — path-form `sha256sum` output accepted, exactly
  the four binaries, no duplicates/extra/missing, hex digests;
  `docs/perf/p609/p609_slot_tools.py:661` and its `--selftest`).

### 2.4 Control anchor procedure (P615 §3 / P607 §8(a))

Within each job the `sefer_control/sefer` paired 95% interval must lie in
[0.98, 1.02] (the P607/P615 anchor window,
`docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md:69`,
`docs/perf/p615/p615_slot.yml:50-51,55-58`). If it leaves the window: re-dispatch
THIS SAME slot definition up to two additional repeats (same commit, same
arm list) as separate runs; if the anchor still fails, that job's time
verdict is UNKNOWN (job W) and the split verdict is Z' (job R, §3). Arms are
never added after dispatch; no host is pooled.

## 3. Preregistered criteria and outcome letters (frozen BEFORE any data)

### 3.1 Frozen estimators and thresholds

- **Paired time ratios**: within one job only, paired per-rep log-ratio
  geometric mean with Student-t 95% interval (df = 79), the frozen
  P454/P609 machinery imported by path (never copied;
  `docs/perf/p609/p609_slot_tools.py:100-130,556-652`).
- **Substantial difference** (owner's 10% bar, conservative edge — P615
  lesson: for an arm/base ratio < 1 is faster, the conservative claim is the
  UPPER bound): `UPPER <= 0.90`; a gap "still substantial" is `UPPER > 1.10`;
  parity with `mi` is `UPPER <= 1.10` (`docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md:68-70`).
- **Job W reprotection of P609** (control of reproducibility, NOT a repeat
  claim): compare the in-run `sefer_hpbmin1/sefer`, `sefer_hpbmin1/mi` and
  `sefer/mi` intervals against the P609 archived values `0.5121 [0.5069; 0.5173]`,
  `1.4602 [1.4139; 1.5081]`, `2.8516 [2.7625; 2.9435]`
  (`docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:163-168`).
- **Job W D trigger (in-run contradiction with P609)**: D fires if, in
  job W, ANY of (i) `sefer_hpbmin1/sefer` upper > 0.90 (P609's 0.5173 was
  substantial); (ii) `sefer_hpbmin1/mi` upper <= 1.10 (P609's 1.5081 was
  substantial); (iii) `sefer/mi` upper <= 1.10 (P609's 2.9435 was
  substantial); (iv) `sefer_control/sefer` interval outside [0.98, 1.02]
  after the §2.4 repeats (reported as UNKNOWN/D per P615, not as "breakage").
  Pre-registered caveat: P609 ran on three different host classes
  (AMD EPYC 9V74, AMD EPYC 7763, Intel Xeon Platinum 8573C;
  `docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:23-25`); on a
  different host class the magnitudes may legitimately differ, so D is a
  contradiction flag for the owner to re-scope, NOT a defect conclusion;
  in-run verdicts are still computed and reported alongside D.
- **Job R split statistic** (preregistered, paired by rep i = 1..80):
  `wt_i = wall_ns(sefer_hpbmin1)_i - wall_ns(mi)_i` (ns, repeated window);
  `kt_i = stime_ticks(sefer_hpbmin1)_i - stime_ticks(mi)_i` (integer ticks,
  `/proc/self/stat` field 15, multiplied by 10 ms); kernel-time share of the
  residual `S = 10 ms * SUM(kt_i) / SUM(wt_i)` (numerator = paired kernel-time
  difference, denominator = paired wall difference, same repeated window).
  Deterministic paired bootstrap (10,000 resamples of the 80 pairs, fixed
  seed 617) gives the percentile 95% interval `[S_lo, S_hi]`.
- **Letter priority (frozen)**: D is evaluated FIRST and SUPPRESSES the
  split letters — when D fires, NO X/Y/Z' letter is issued (§3.2); the
  prerequisites below are read only when D did not fire.
- **Job R prerequisites for issuing X or Y** (all frozen; read only when D
  did not fire, per the letter priority above):
  1. job R control anchor PASS (§2.4; after repeats);
  2. resolution gate: every arm's median repeated-window wall >= 100 ms
     (>= 10 ticks) AND bootstrap CI width `S_hi - S_lo <= 0.20`;
  3. regime-SHAPE gate: per-chain (`total / 512`) medians of
     `realloc_inplace`, `realloc_move_dest_large_realloc_move` and
     `realloc_move_dest_small` in job R EQUAL the job W per-rep medians for
     every Sefer arm — the realloc branch census is what the repeated
     regime is NOT expected to change (the §1.4 item 4 composition — one
     hit + one advised-fresh leg + one release per chain — keeps both move
     legs as move-leg `alloc_large` calls with the same OPT-G in-place
     geometry). The per-chain composition is frozen SEPARATELY as oracle
     O2 (§2.3: a vanished advised-fresh leg VOIDs the job; a vanished hit
     leg is descriptive-only via the fault tables), so a divergent regime
     cannot silently shift the share. A shape-gate failure means the
     repeated window changed realloc branch decisions -> Z';
  4. the in-run repeated-window `sefer_hpbmin1/mi` time ratio upper > 1.10
     (the residual direction reproduces in the repeated regime; otherwise
     Z' — the repeated window does not carry the residual).

### 3.2 Outcome letters (frozen)

- **X — kernel/fault path dominates.** All §3.1 prerequisites hold AND
  `S_lo >= 0.50` (the kernel-time difference accounts for at least half of
  the `sefer_hpbmin1 - mi` wall residual even at the conservative lower edge;
  the lower edge of the kernel share is the conservative one). X is a
  verdict about the REPEATED window's residual (per-chain composition per
  §1.4 item 4: one fresh + one reuse leg — the same structure P609
  measured per rep — plus one arm-independent release that cancels in the
  paired residual to first order); it is NOT, by
  itself, a verdict about the archived P609 single-chain residual (whose
  kernel/user split is not computable, §1.2) — a P618 lever decision may
  cite it only as regime-scoped evidence, and applicability to the P609
  window is an explicit owner question recorded with the outcome. Next step: a
  NEW preregistered slot/design **P618** with the candidate flags CAND-1/2/3
  (separate implementation/design task, each with the §5 Documentation plan)
  and/or the existing handles as experimental arms; NO default change is
  authorized by this outcome.
- **Y — user-space code dominates.** All prerequisites hold AND
  `S_hi < 0.50` (kernel share below half even at the optimistic upper edge:
  user-space instructions on the realloc path, `ReallocMove` copy work, or
  in-place-vs-move geometry dominate). Y is likewise scoped to the repeated
  regime (the same non-transfer rule as X). Next step: a different lever class —
  a separate design; this slot does not name a flag.
- **Z' — the split is still not computable.** Any prerequisite of §3.1
  fails (control anchor fails after repeats; ticks/window adequacy fails;
  bootstrap interval covers 0.50; regime-SHAPE gate fails; repeated-window
  residual not reproduced; job invalid). By the letter priority above, D
  supersedes: when D fires, Z' is not issued either. What next: the
  single-window split stays uncomputable
  with std-only/no-dependency sources (§1.2-1.3); report the exact-fault and
  total-CPU tables as mechanism evidence and hand the options to the owner —
  either accept exact faults as the mechanism answer without a kernel-time
  split, or authorize per-syscall instrumentation (perf/ftrace) as a new
  tooling question outside this slot's constraints. NO flag is ordered.
- **D — in-run contradiction with P609** (§3.1 Job W trigger). The report
  records the contradiction and still prints all in-run Job W/Job R tables;
  no X/Y/Z' letter is issued on top of D; the owner re-scopes before any
  next slot.
- No outcome changes any default, threshold, shipped behavior, `Cargo.toml`
  feature, or knob default; both THP minimum handles stay opt-in (P454 owner
  decision quoted from the `### Measurement: P454/P410 installed
  #[global_allocator] slot results (rmmin1 criterion MET on warm x2, NOT
  MET on phase), task #500 (2026-12-18)` entry — heading `CHANGELOG.md:96`,
  decision sentence `:98`).

## 4. What "substantial" means for future levers, and documentation of flags

Frozen owner bar: >= 10% difference for a lever, judged on the conservative
UPPER bound of the paired 95% interval ratio (`UPPER <= 0.90` for a faster
arm/base; `UPPER > 1.10` for a still-substantial remaining gap), consistent
with P615 §3 (`docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md:66-70`).
Documentation plan below applies to EVERY candidate from P616 (CAND-1
`realloc_advise_on_cache_hit`, CAND-2 `thp_below_min_pin`, CAND-3
`realloc_move_span_segments`; P616:275-300) — the same content as P616's
"Documentation plan" plus the P615 §4 list, pre-committed so a flag cannot
ship undocumented:

- **rustdoc on the public API field / setter / enum**:
  - CAND-1: `Option<bool>`/bool, default `false` (= today: no advice on a
    cache-hit `ReallocMove` destination); mechanism name and OS call
    (`madvise(MADV_HUGEPAGE)`/current `LargeThpMode` policy applied on the
    cache-hit destination path); accepted values/range (bool, no clamp);
    when to enable (only after a P617-style split shows the repeated-regime
    residual is kernel/fault-dominated); measured trade-off quoting P616's GENERATED
    numbers verbatim (`sefer_hpbmin1/sefer 0.5121 [0.5069; 0.5173]`,
    `sefer_hpbmin1/mi 1.4602 [1.4139; 1.5081]`, `sefer_hpbmin1 - mi`
    `ns_per_op` median-of-arm difference `+11409.1`, `anon_huge_pages_kib`
    4096 vs 0 KiB, `move_bytes 2.35923e+06`) marked one-host archived
    evidence; risks named by P616 (`madvise` on already-mapped/partly-touched
    spans, origin filter, advised-byte budget ledger and below-minimum pin,
    `Off` pin semantics); interactions with `huge_page_mode`/`_extent`/
    `_origins`/`_budget_bytes`/`huge_page_block_min_bytes`/
    `huge_page_realloc_min_bytes`.
  - CAND-2: enum `PinNoHugepage` (today: permanent Linux-only
    `MADV_NOHUGEPAGE` pin on a below-minimum fresh mapping when neither a
    cache-compatible minimum geometry nor reserved capacity can serve it,
    `advise_fresh_large.rs:180-195`) vs `LeaveUnchanged`; default =
    `PinNoHugepage`; mechanism, units, range, when to enable, measured
    trade-off and risks from P616:290; interaction with the origin filter
    and the THP tuple fields.
  - CAND-3: integer `segments >= 1` (clamp to a documented range, default
    `1` = today's whole-`SEGMENT` rounding — the `not(feature = "exact-span-large")`
    arm of `alloc_core_large.rs:297-302`; the feature only narrows spans and
    adds no sizing knob);
    hypothesis (reserving an extra segment for a Large `ReallocMove`
    destination lets OPT-G grow in place, `realloc_fastpath.rs:433-455`),
    direction not measured; measured trade-off quoted as above; risks
    (+4 MiB reserved/committed span per destination, REST budget/headroom,
    `exact-span-large`, `large-reserved-capacity`) from P616:291.
  - **First-config-wins and conflict accounting** (all three): the THP
    tuple conflict counter is `ThpRuntime::conflicts()` /
    `AllocCore::dbg_thp_tuple_conflicts()` — a DIFFERENT counter from the
    per-heap `config_conflicts_total()` (`docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:295,304-308`).
- **README**: a row in the parameters/settings table, a parameters row, and
  a "when to use" paragraph (and, for the existing THP knobs a new flag must
  cross-reference, the known README gaps are listed in P616:305 — unclosed
  bold rows `README.md:652,706`; not changed by this design task).
- **CHANGELOG**: entry under the current month block when the flag lands.
- **Tests in `tests/`**: (a) default behavior unchanged (resolved readback
  equals today's); (b) boundary values (bool true/false; enum variants;
  segment 0/1/min/max clamp); (c) config-conflict test on a second differing
  publication asserting the conflict counter, WITH a counterfactual (without
  the second publication the counter must stay 0; pattern
  `tests/j13b_thp_publish_first_wins.rs:31-107`, P616:298).
- **Acceptance checklist ("flag documentation is ready")**: rustdoc names
  units + range + default + trade-off with cited measured numbers; README
  row + "when to use"; CHANGELOG entry; the three tests exist and fail
  without the flag implementation (counterfactual); no default change;
  first-config-wins and the conflict counter documented; a row in
  `docs/USER_FLAGS_AUDIT.md` (the existing missing row for
  `huge_page_realloc_min_bytes` is a separate documentation gap, P616:308);
  **opt-in ONLY** (`production` unchanged).
- **EV-1 price (feature vs field)**: if a candidate is implemented behind a
  NEW cargo feature, the `Cargo.toml` feature edit is one heavy EV-1
  evidence-registry re-verification cycle (P615 §7,
  `docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md:107-109`;
  P616:300). Implementing it as a plain `alloc-decommit`-gated
  `LargeCacheConfig` field (like the existing THP knobs) avoids the feature
  edit but still pays the full docs/tests work and a public-field
  source-break note (field-complete literals, `README.md:2667`; additive
  wrapper/`#[non_exhaustive]` shape per P613 §3.5 if needed).

## 5. Code plan (a SEPARATE task; NOT this PR)

No `Cargo.toml` edit, no new `[[example]]` (auto-discovery of
`examples/*/main.rs` per `Cargo.toml:1440`; the P609 arm dirs are likewise
not listed in `Cargo.toml`), no library change, no default change.

- **Examples — ZERO edits to existing P609/P454 files** (so old arms' JSON
  stays byte-identical): `examples/p609_global_allocator_shared/sefer_judge.rs`,
  `examples/p609_global_allocator_{sefer,sefer_rmmin1,sefer_hpbmin1}/main.rs`,
  and `examples/p454_global_allocator_shared/{sefer_judge,mimalloc_judge,workload}.rs`
  are untouched; the frozen `workload.rs` is reused unchanged via `#[path]`.
  New files:
  - `examples/p617_global_allocator_shared/sefer_judge.rs` (copy of the P609
    shared judge + v2 fields/bracket reads from §1.1/1.5; <= 1000 lines);
  - `examples/p617_global_allocator_shared/proc_stats.rs` (std-only
    `/proc/self/stat` minflt/majflt/utime/stime reader with warmed stack
    buffer, plus Linux `#[cfg(target_os = "linux")]` `clock_gettime`
    `extern "C"` wrappers for `CLOCK_THREAD_CPUTIME_ID`/
    `CLOCK_PROCESS_CPUTIME_ID`; off Linux `null` fail-closed paths);
  - `examples/p617_global_allocator_shared/mimalloc_judge.rs` (copy of the
    frozen P454 mimalloc judge + v2 fields, `mi` arm);
  - new auto-discovered example roots (same cfg-stub conjunction as P609:
    `all(feature="alloc-global", feature="alloc-decommit", feature="internals",
    feature="bench-internals", not(feature="numa-aware"))`, with a fail-closed
    exit-2 fallback `main`):
    `examples/p617_global_allocator_sefer/main.rs` (accepts arm `sefer` or
    `sefer_control`), `examples/p617_global_allocator_sefer_rmmin1/main.rs`,
    `examples/p617_global_allocator_sefer_hpbmin1/main.rs` — the Job W
    binaries with the exact P609 configs — and the Job R `_b4m` twins
    `examples/p617_global_allocator_sefer_b4m/main.rs` (arm `sefer` or
    `sefer_control`),
    `examples/p617_global_allocator_sefer_rmmin1_b4m/main.rs`,
    `examples/p617_global_allocator_sefer_hpbmin1_b4m/main.rs`, each the
    P609 config plus `budget_bytes(4 MiB)` (§1.4 item 4), plus
    `examples/p617_global_allocator_mimalloc/main.rs` (cfg gate
    `feature="alloc-global"`, using the existing `mimalloc`
    dev-dependency; reused by BOTH jobs — `mi` has no budget knob).
  - Repeated job: the judge calls public
    `workload::run_timed(Scenario::ReallocX2Warm, seed, scale)` R=512 times
    inside one outer `Instant` timer, sums `ops` and folds `checksum`; one
    `workload::warmup` before; `window.repeat_chains = 512`; the v2 record's
    `wall_ns` covers the outer timer; fault/CPU bracket reads surround the
    outer timer exactly as in §1.1; the judge stamps
    `window.cache_budget_bytes` from `CONFIG.resolved_budget_bytes()`
    (268435456 on Job W sefer binaries, 4194304 on the `_b4m` binaries,
    null on `mi`; `LargeCacheConfig::resolved_budget_bytes`,
    `crates/core/sefer-policy/src/large_cache_config.rs:849-856`).
  - The implementing task must regenerate the test-target classification
    inventory if the new example targets are inventoried by
    `node scripts/classify-tests.mjs --check` (redirect, LF, no CR) and pass
    every gate; that is outside this design PR.
- **Package `docs/perf/p617/`** modeled on `docs/perf/p609/` and
  `docs/perf/p615/` (frozen imports, never copied):
  - `p617_slot.yml` — docs-tree-only manual-dispatch workflow; inputs
    `runner` and `seed` (P615 shape, `docs/perf/p615/p615_slot.yml:61-71`);
    one job per scenario (`warm_exact`: `realloc_x2_warm`; `warm_repeat`:
    `realloc_x2_warm_repeat`), `runs-on: ${{ inputs.runner }}`, one host per
    job; source identity + host + THP record; build the seven arm binaries
    once (`cargo build --release --example <arm> --features "production
    internals bench-internals"`, separate `CARGO_TARGET_DIR` outside `OUT`,
    the P609/P615 machinery); 80 reps x 5 arms per job, per-rep seed
    `rep * 7 + 3`, rotation `(rep + job_index + k) % 5`; every launch writes
    a raw `.stdout` holding zero or more `RESULT key=value` preamble lines
    followed by EXACTLY ONE final JSON record, plus `.status`, and an
    `order.txt` line per launch with series/rep/BLOCK-LOCAL position 1..5/label;
    fail-closed `collect` (P610 `parse_raw` contract), validate, reduce,
    identity-by-basename, `--selftest`, upload artifact always.
  - `p617_slot_tools.py` — stdlib-only; imports the frozen
    `p609_slot_tools.py` (strict JSON, tcrit, paired ratio CI, chain and
    size-class derivation) and the frozen `p610_slot_tools.py` `parse_raw`
    (raw-file contract) by path; frozen constants: 5 arms, 80 reps,
    `REPEAT_CHAINS = 512`, `WIN_UPPER = 0.90`, `GAP_UPPER = 1.10`,
    control window `[0.98, 1.02]`, kernel-share 0.50, bootstrap 10,000/seed
    617, adequacy 100 ms / CI width 0.20, P609 reference triple, O2
    per-chain counts (Job W == 1, Job R == 512), Job R cache budget
    4194304; validate
    v2 schema fail-closed (reject v1 schemas), reduce prints ratio,
    fault/CPU, oracle, control-anchor, D, split-S, per-chain
    fault/advice-composition (Job W per rep, Job R per chain) and X/Y/Z'
    tables;
    identity by basename (the fixed P609 checker, accepting `sha256sum`
    path form or bare names, fail-closed on duplicates/missing/extra/non-hex);
    `gen-fixtures`; `--selftest`; `--emul` invokes the emulator by path
    (`python -B -I -X utf8`, sys.path insertion, CWD-independent).
  - `fixtures/` + `fixtures/README.md` — deterministic synthetic records
    (NOT data) for X, Y, Z'-coverage, Z'-coarse, Z'-transfer, D, control
    fail, v1-schema rejection, fault-decrease rejection; byte-equality drift
    guard in `--selftest` like `docs/perf/p615/fixtures/README.md:1-10`.
  - `p617_slot_shell_emul.py` — extracts the REAL `run: |` blocks from
    `p617_slot.yml` and runs them under bash against a cargo-free stub judge
    in a sandbox outside the repo (the `p615_slot_shell_emul.py` pattern,
    `docs/perf/p615/p615_slot_shell_emul.py:1-31,120-284`), covering both
    jobs/scenarios, the zero-or-more RESULT preamble lines + one final JSON
    contract, block-local positions 1..5, `order.txt` arm order per block,
    identity by basename, and negative cases (malformed RESULT line, second
    JSON line, corrupted order.txt block journal); runs `reduce` rc=0 after
    collection; reachable as `p617_slot_tools.py --emul`.
  - `p617_results_digest.py` and `docs/perf/p617/results/` are the later
    results task's deliverables (p609 digest/archive pattern), not this PR.
- No new card is filed: P617 stays under card 165 (`docs/perf/OPEN_ITEMS.md`),
  which receives this task's Update line.

## 6. Risks, confounds and boundaries

- **Entry point**: installed `#[global_allocator]` via `std::alloc` only
  (§"Allocator layer under test"); no claim about direct-handle calls, the
  G1 judge layer, or real applications.
- **One host per job**: two jobs on possibly different hosts; never pooled;
  absolute times never compared across jobs; Job W vs Job R comparisons are
  within-job only (each job re-measures all arms, including `sefer_control`
  and `mi`).
- **THP state**: recorded per job from `/sys/kernel/mm/transparent_hugepage/`
  (P609 hosts ran `THP enabled: always [madvise] never`; THP=`always` hosts
  and other kernel classes are out of scope and a prime suspect for D;
  `docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:23-25`).
- **mimalloc internals** are unobservable in this repo (`libmimalloc-sys`
  from crates.io, not vendored; P609 design F8, `:34`); `mi` is a fixed
  reference arm with the rebuilt diagnostic judge, not an explained
  mechanism.
- **Diagnostics are mechanism evidence**: exact fault counts, fine total CPU
  time and tick kernel/user times explain a split; the time percentages in
  the substantial/parity rules come from the clean paired-time series; the
  job W D rule uses the same ratio estimator as P609.
- **Quantization**: 10 ms `USER_HZ` ticks make the single-window user/kernel
  split uncomputable (§1.2); the repeated window's adequacy gate guards
  against too-coarse data; faults are exact.
- **Repeated-window regime risk**: Job R measures the kernel/user split of
  the repeated-window regime under the §1.4 item 4 composition (one hit +
  one advised-fresh leg + one release per chain) on the `_b4m` binaries;
  it does NOT measure the split of the P609 single-chain window (whose
  kernel/user split is uncomputable, §1.2). Named: the sefer arms' Job R
  configs deviate from Job W/P609 by the budget knob; `mi` keeps its own
  caching (no knob); a vanished HIT leg is descriptive-only via the
  per-chain fault tables (§1.4 item 6). Assumptions, NOT measured: (i) the
  release is arm-independent to first order — knob arms release a
  THP-advised 8 MiB span, plain `sefer` a pinned/non-advised one — so
  deviations from its cancellation are second-order; (ii) chain-1
  composition relies on the untimed `workload::warmup` before the Job R
  window (without its deposit chain 1 would be 2 fresh + 1 release); (iii)
  the fresh 4 MiB leg in EVERY chain pays first-touch minor faults (~513
  base pages: the 2 MiB copy plus the last byte of the 4 MiB block, at
  4 KiB pages) — a kernel-side component NOT computed here. The
  regime-SHAPE gate (§3.1 prerequisite 3) and O2 make a divergent regime a
  VOID job instead of a silent letter; X/Y letters stay scoped to the
  repeated regime; repeated-window ratios are never compared with P609's.
- **Bracket/reader artifact**: faults/CPU snapshots bracket rather than
  instrument the timer; the warmed-read mitigation is documented and not
  claimed to be exactly zero; this is a bounded O(1) artifact.
- **Do not repeat / revisit trigger**: do NOT re-run P609's exact 4-arm x
  3-scenario matrix as a standalone question; do NOT re-run P454's exact
  3-arm config; do NOT rerun `phase`; do NOT pool hosts/jobs; do NOT add
  arms after dispatch; do NOT sample smaps/
  counters inside the timed region (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:351-365`;
  `docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:339-344`). Revisit
  when the realloc path, either THP knob's decision logic, the judge
  workload, the record form, or the host class changes, or when the owner
  accepts a new preregistration; the CAND flags are NOT implemented here
  and are ordered only by a future outcome X (P616 preregistration, `:315`).

## 7. What this design does NOT establish / does NOT authorize

- No measurement of the split, no fault counts, no kernel/user times: all
  thresholds are frozen for a future slot.
- No claim that the repeated window's split equals the single window's
  (regime-SHAPE gate, O2 composition oracle, the named `budget_bytes(4 MiB)`
  Job R config deviation and §3.2 scoping required) and no claim that the
  single window is split-able
  with std-only/no-dep sources other than exact faults and total CPU time.
- No claim about mimalloc internals; no claim about THP=`always` hosts or
  real applications.
- No default change, no new flag, no `Cargo.toml`/feature change, no code
  change, no dispatch, no verdict letter yet.
