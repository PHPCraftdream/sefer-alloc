# Configuration: measurements and mechanisms

**Do not start here.** The reference for users is [`CONFIGURATION.md`](CONFIGURATION.md): it says in plain words what
every feature and setting does. This file keeps the long texts that used to stand in the README: how the mechanisms
work inside, which experiments led to the defaults, and their numbers. Names such as `large_dense`, `wild`, `phase` or
`P381` are test programs and task numbers of this project. Where the two files differ, `CONFIGURATION.md` is right.

---

The cached-payload decommit policy is a mandatory explicit choice (`CachedPayloadDecommit`, no default): `CachedPayloadDecommit::Keep` reproduces the previous default behavior byte-for-byte (the cached payload stays committed), while `CachedPayloadDecommit::Release` enables payload decommit at deposit. `SeferAlloc::new(CachedPayloadDecommit::Keep)` uses defaults whose **large-cache** policy is tuned
for throughput (unbounded large-cache, 256 MiB headroom, 1 s decay
interval, 10 % decay rate, event-driven mode); the **small-segment
pool** configuration default (`pool_segments=4, pool_byte_cap=16 MiB`)
is deliberately RSS-conservative, and — since task #282 shipped
`small-pool-adaptive` in `production` — the pool's retention *target*
may additionally grow adaptively up to a 64 segments / 256 MiB ceiling
when a heap actually empties and regrows segments. **Note that the
4 / 16 MiB baseline knobs stay unchanged, but under `small-pool-adaptive`
they do NOT bound the adaptive ceiling:** setting an explicit
`.pool_segments(n)` or `.pool_byte_cap(n)` sets the baseline, which is the
floor of the adaptive target (and raises an unset ceiling that is lower),
but does not bound the adaptive retention — to bound that you must
also set `.adaptive_pool_segments(...)` and/or
`.adaptive_pool_byte_cap(...)`, or set one baseline knob to `0` to
disable the pool entirely — see
[Tuning the small-segment pool](#tuning-the-small-segment-pool-alloc-decommit)
for a latency-oriented opt-in. For RSS-sensitive or container
deployments, see [Configuration](../README.md#configuration) below.

### Memory policy — read this before you deploy `SeferAlloc::new(choice)`

With `dense-large-huge` (opt-in, part of `production-fast`) a heap whose fresh Large blocks turn out densely written gets huge-page advice on its further fresh Large mappings, at any Large size and over the whole usable span. A 2 MiB region of an advised mapping is then resident as a whole once any byte of it is written, so each live or cached mapping can hold up to 2 MiB more than on base pages, and a program that turns sparse keeps that until the gate closes and those mappings are released. Mappings made before the gate opened are not re-advised.

With `windows-large-64k-pages` (opt-in, part of `production-fast`; 64-bit Windows) the same
density gate decides about page size instead of advice: while it is open a fresh
Large mapping is reserved with 64 KiB pages, so touching one byte of it brings in
64 KiB. A live or cached mapping made then keeps those pages until it is
released, also after the program turns sparse. `.windows_64k_pages_after_segments(0)`
or any explicit huge-page setting switches it off.

With `peak-retention` (part of `production-fast`, not of `production`) a heap
also keeps freed memory up to its own recent peak, above the limits described
here. The excess is bounded by 768 MiB for the whole process (set it with
`LargeCacheConfig::peak_retention_bytes`) and returned by
the same event-driven decay, so a silent thread holds its share until it
exits or calls `trim_current_thread()`. Any explicit `budget_bytes` or
small-pool setting, a headroom below 256 MiB, or `Release` switches it off.

With `windows-64k-pages` (part of `production-fast`, not of `production`) resident
memory of an ordinary small segment grows in 64 KiB steps on Windows, starting
at the 33rd such segment the process reserves (set it with
`LargeCacheConfig::windows_64k_pages_after_segments`). The earlier ones, 128 MiB,
and every primordial segment keep 4 KiB pages. Densely written blocks cost up to about 60 KiB more per segment;
blocks that are allocated and only partly written can cost much more, up to
the carved part of the segment.

> **The default large-object cache retains up to 256 MiB *per
> materialized heap/shard*, not 256 MiB for the whole process.** Each
> thread that materializes its own heap (the normal case under
> `alloc-xthread`/`production` — one heap per active thread) gets its
> own independent 256 MiB headroom floor. A server with 32 concurrently
> active threads/heaps that have each touched a large allocation can
> therefore retain on the order of 32 × 256 MiB of committed OS memory
> for those heaps' lifetime, not 256 MiB total.
>
> **Idle alone does not reclaim any of it.** A thread/process that goes
> quiet after a burst of large allocations does not shrink its retained
> large-object cache by inline decay alone: decay runs from the large
> alloc/dealloc slow path, so with no further
> large-object traffic there is nothing to trigger a decay tick. This
> was measured directly: across 36 arms sweeping headroom × thread
> count, a 2-second idle window with zero allocation activity reclaimed
> **exactly 0 KiB** in every arm, including at the 256 MiB default. Only
> genuinely reclaims on (a) a thread exiting (the one unconditional
> path, `HeapCore::trim_for_recycle`, which evicts the entire large
> cache), (b) enough subsequent large-alloc/dealloc traffic to drive
> further decay ticks, or (c) an explicit
> [`SeferAlloc::trim_current_thread()`](design/R30_7_TRIM_SCAVENGE_API_DESIGN.md)
> call — the caller-driven API this exact gap motivated (R31-10, task
> #474): call it once your own code knows a burst/phase has ended, and
> it reclaims immediately instead of waiting for either (a) or (b).
> Measured RSS win: **128.0 MiB during idle** for a representative
> burst→trim→idle→burst sequence
> ([`docs/perf/R31_10_TRIM_CURRENT_THREAD_RSS_GATE.md`](perf/R31_10_TRIM_CURRENT_THREAD_RSS_GATE.md)),
> vs. 0 KiB for the same sequence without the trim call. Explicit,
> fallible `SeferAlloc::start_maintenance()` now offers autonomous
> ownerless sweeps. It is **not** started by allocation, deallocation or
> `SeferAlloc::new(choice)`; callers needing that guarantee must handle
> `MaintenanceStartError` and confirm success. The worker is process-lifetime,
> with no shutdown API. These older RSS numbers predate the terminal-sidecar
> cutover and are not fresh performance evidence for it.

This is a real, measured trade-off, not a defect: the 256 MiB default
genuinely buys a better cache hit rate for large-object churn AT A 64
MiB ROUNDED WORKING SET (see
[Named profiles](#named-profiles-profile-alloc-decommit) below — that
scoping matters: R31-1 found the 64 MiB / 256 MiB tie BREAKS once a
burst genuinely exceeds 64 MiB). If a smaller per-heap floor fits your
deployment better — long-running server with many threads, container
with a tight memory limit — the shipped, one-line answer is a named
profile:

```text
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, Profile, LargeCachePolicy};

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_profile(
    Profile::new().large_cache(LargeCachePolicy::Trimmed64MiB),
    CachedPayloadDecommit::Keep,
);
```

`LargeCachePolicy::Trimmed64MiB` lowers the large-cache headroom to 64
MiB/heap — full hit-rate parity with the 256 MiB default at ~7× less
RSS per heap, but ONLY at a working set that rounds to 64 MiB or less;
beyond that boundary it costs the same real hit-rate loss
`LargeCachePolicy::LowHeadroom` (16 MiB/heap) discloses. See
[Named profiles](#named-profiles-profile-alloc-decommit) below for the
full comparison table, or hand-roll an exact floor via
[`LargeCacheConfig::headroom_bytes`](../README.md#configuration). Note also that
`headroom_bytes` (every value in this section) is a decay FLOOR, not an
admission ceiling — see that section for
[`LargeCacheConfig::budget_bytes`](../README.md#configuration) if you need an actual
RSS cap.

Full measured methodology (36-arm subprocess-isolated sweep, the
238–241 MiB/heap post-drain floor at the 256 MiB default, and why idle
never triggers a decay tick) lives in
[`docs/perf/R29_13_LARGE_CACHE_RETENTION_GATE.md`](perf/R29_13_LARGE_CACHE_RETENTION_GATE.md) —
this section states the headline facts and the practical remedy; that
report is where the full raw numbers and methodology live.

> **Every Large request (allocation above ~253 KiB `SMALL_MAX`) is
> rounded up to a whole number of 4 MiB `SEGMENT`s before the OS
> reserve+commit — so a 260 KiB request reserves and commits 4 MiB
> (~16× commit amplification).** On Windows the span is committed eagerly
> (the commit happens at reservation time, not on first touch; for a fully
> committed Large span this is a released over-reserve probe followed by one
> reserve+commit call of exactly the span at the aligned address, with the
> two-call reserve-then-commit path as the fallback — via `Segment::reserve`'s
> 4 MiB-aligned `vmem::reserve_aligned`), so
> this is real commit charge, not just reserved address space. Combined
> with the 4095-live-Large cap (see the Honest limitations bullet), a
> single-threaded async server holding one 260 KiB buffer per connection
> hits the cap after 4095 connections with up to ~16 GiB committed for
> ~1 GiB requested; the next request returns null →
> `handle_alloc_error` (abort) in a `GlobalAlloc` consumer. The opt-in,
> experimental `exact-span-large` feature sizes the reservation to the
> page-exact request instead (260 KiB → ~264 KiB); see item 28
> (CONDITIONAL-GO, not promoted; known realloc-growth regression) in
> [`docs/perf/OPEN_ITEMS.md`](perf/OPEN_ITEMS.md). Measured on Linux
> (N × 260 KiB live), the address space reserved per object is 8 MiB by
> default and 4.3 MiB with `exact-span-large`: the aligned reservation, not
> the span rounding, dominates there
> ([`docs/perf/R6_T08_LARGE_COMMIT_AMPLIFICATION_PREREG.md`](perf/R6_T08_LARGE_COMMIT_AMPLIFICATION_PREREG.md) §7).

### Named profiles (`Profile`, `alloc-decommit`)

R30-7 (task #456) shipped a single flat `Profile` enum bundling a
small-pool choice with a large-cache choice; R31-9 (task #473) reworked
it into a small builder over **two independent axes** — `Profile` is now
`Profile::new().small_pool(SmallPoolPolicy::…).large_cache(LargeCachePolicy::…)`
— because the two knobs are governed by unrelated evidence (R27-3/R27-4
for the small pool, R30-6/R31-1 for the large cache) and bundling them
meant a caller who wanted only one win had to accept the other axis's
trade as a package deal. `Profile::new()` (== `Profile::DEFAULT`) with
`CachedPayloadDecommit::Keep` is byte-identical to
`SeferAlloc::new(CachedPayloadDecommit::Keep)`; each axis is an explicit,
opt-in alternative, independently settable, and the `CachedPayloadDecommit`
choice is passed explicitly alongside the profile (no default).

```rust
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, Profile, SmallPoolPolicy, LargeCachePolicy};

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_profile(
    Profile::new()
        .small_pool(SmallPoolPolicy::Throughput)
        .large_cache(LargeCachePolicy::Trimmed64MiB),
    CachedPayloadDecommit::Keep,
);
```

**Small-pool axis (`SmallPoolPolicy`):**

| Value | `pool_segments`, `pool_byte_cap` | measured latency | measured cost |
|---|---|---|---|
| `SmallPoolPolicy::Default` | `(4, 16 MiB)` — the fixed config default (baseline 4 segments / 16 MiB); under `production`'s `small-pool-adaptive` (task #282) the pool's adaptive retention target may additionally rise to a 64 segments / 256 MiB ceiling, while these baseline knobs stay 4 / 16 | same as default | without `small-pool-adaptive`: none — no additional retention above what every existing deployment already pays; under `production`'s `small-pool-adaptive`, retention above the 4 / 16 MiB baseline is possible up to the adaptive ceiling |
| `SmallPoolPolicy::Throughput` | `(8, 32 MiB)` — baseline knobs only; under `production`'s `small-pool-adaptive` (task #282) these do NOT cap the adaptive ceiling, which stays independently at 64 segments / 256 MiB unless you set `adaptive_pool_*` explicitly | **~22 % lower elapsed time**, 9→0 decommit syscalls/run — but ONLY measured on a single-threaded, single-shot 1024 B batch-120 churn-with-teardown workload under the historical fixed-cap config (paired t=8.114, sign 19/20 — [`R27_4`](perf/R27_4_REAL_DEFAULT_AB_GATE.md)) | **discloses a cost**: ~+8 MiB/heap non-decaying small-pool retention (~+255 MiB at 32 heaps — [`R27_3`](perf/R27_3_POOL_RETENTION_GATE.md) §0) — a historical result measured under fixed caps; it is not a retention bound under today's `production`, where the adaptive ceiling is 64 / 256 MiB |

Note: profile variants change the small-pool **baseline** knobs only. If you
build with the `small-pool-adaptive` feature (included in `production`),
bound adaptive retention through `SmallSegmentPoolConfig`'s
`adaptive_pool_segments` / `adaptive_pool_byte_cap` (defaults 64 segments /
256 MiB), not through these baseline values. The retention figures above
were measured under fixed caps and are retained as historical measurements,
not as bounds under the adaptive feature.

**Large-cache axis (`LargeCachePolicy`) — every value is a decay FLOOR,
not an RSS bound (see `budget_bytes` above for an actual cap):**

| Value | `headroom_bytes` | measured hit-rate/RSS |
|---|---|---|
| `LargeCachePolicy::LowHeadroom` | `16 MiB` | **discloses a cost**: 12.5-percentage-point large-cache hit-rate loss vs 64/256 MiB (87.5 % vs 100.0 %, exact at 1/8/32 threads — [`R30_6`](perf/R30_6_LARGE_CACHE_HEADROOM_AB_GATE.md) §0.1) |
| `LargeCachePolicy::Trimmed64MiB` | `64 MiB` | full 100.0 % hit-rate parity with the 256 MiB default **at a 64 MiB rounded working set** (~34–37 MiB/heap vs ~238–241 MiB/heap post-drain floor — [`R30_6`](perf/R30_6_LARGE_CACHE_HEADROOM_AB_GATE.md) §0/§8, [`R29_13`](perf/R29_13_LARGE_CACHE_RETENTION_GATE.md) §0) — but **NOT beyond that boundary**: [`R31_1`](perf/R31_1_LARGE_CACHE_HEADROOM_CROSSING_REGIME_GATE.md) measured the tie BREAKING at 128 MiB/288 MiB bursts, paying the SAME 12.5-percentage-point loss as `LowHeadroom` |
| `LargeCachePolicy::Default` | `256 MiB` (`production` default, unchanged) | baseline — the value `SeferAlloc::new(CachedPayloadDecommit::Keep)` already uses |
| `LargeCachePolicy::DiverseTurnover` | `256 MiB` (same floor as `Default`) | no effect of its own — see below |

`LargeCachePolicy::DiverseTurnover` sets the same values as `Default` and
changes nothing. The effect it was named for, more cache slots for programs that
reuse many different Large sizes, comes from Cargo features, and `production`
has it for every profile: the cache grows to at most 256 slots as it learns the
program's reuse. No profile sets a byte ceiling; use
[`LargeCacheConfig::budget_bytes`](../README.md#configuration), which counts per heap.
Evidence: [`R31_3`](perf/R31_3_LARGE_CACHE_EXTENDED_REVERIFICATION_GATE.md).

**P381 Large-cache treatments (judge recipes, not profiles).** `cache512m`,
`cache1g`, and `cache2g` are judge configuration recipes, not added `Profile`
enum values. Each sets budget = headroom to 512 MiB, 1 GiB, or 2 GiB per heap;
`budget_bytes` is the hard per-heap admission ceiling and `headroom_bytes` is
the decay target/floor. Decay is 1000 bp / 1000 ms, reuse is 2, and all other
settings are unchanged. Configure one with
`LargeCacheConfig::new(CachedPayloadDecommit::Keep).budget_bytes(cap).headroom_bytes(cap)` and
`SeferAlloc::with_config(CONFIG)`. This snippet changes only the Large-cache
configuration; it does NOT recreate the P381 judge's Small-pool configuration,
which is separately set in `examples/g1_wild_judge/arm.rs:44-85`. Cache config
composes independently with THP controls; choosing a profile alone does not
change THP settings (see
[How to choose a threshold for your workload](#how-to-choose-a-threshold-for-your-workload)
— a section being added by a
parallel documentation change).

P381 readback: adaptive base `b` had effective budget null, saved budget
256 MiB, resolved headroom 256 MiB, and 56 total slots. Treatment totals were
`cache512m` 56 (8+48), `cache1g` 104 (8+96), and `cache2g` 192 (8+184);
these readbacks are observed in both P381 `large` and `large_dense` records; they are not a universal slot-count guarantee.
For `large_dense` time (n=10), each ratio is treatment ns/op (numerator)
divided by baseline (`b` or `mi`) ns/op (denominator): `cache1g/b` 0.850913
[0.811337, 0.892421], `cache2g/b` 0.800963 [0.755395, 0.849280];
`cache512m/b` was 1.007497 [0.982801, 1.032814], no dense gain. Against
mimalloc, `cache1g/mi` was 2.457663 [2.253461, 2.680370] and `cache2g/mi`
2.313393 [2.126073, 2.517218] — still not parity.

The P381 `large` scenario also showed local timing passes for `cache1g` and
`cache2g`: treatment ns/op (numerator) divided by `b` ns/op (denominator) was
0.882972 and 0.817549, respectively (n=10); these results are scenario-local,
not general (see [`P381_DENSE_LARGE_PARITY_RESULTS.md`](perf/P381_DENSE_LARGE_PARITY_RESULTS.md)).

For `large_dense`, `b` median peak/end RSS was 1944.170/567.670 MiB;
`cache512m` median peak/end RSS was 1908.260/491.861 MiB, lower than `b`:
peak/b ratio = 0.981529 (1908.260/1944.170), delta −35.910 MiB;
end/b ratio = 0.866457 (491.861/567.670), delta −75.809 MiB.
`cache1g` was 1961.498/1012.234 MiB (peak ratio 1.008913 =
1961.498/1944.170, +17.328 MiB; end ratio 1.783139 = 1012.234/567.670,
+444.564 MiB); `cache2g` was 1961.570/1961.570 MiB (peak ratio 1.008950 =
1961.570/1944.170, +17.400 MiB; end ratio 3.455477 =
1961.570/567.670, +1393.900 MiB). Neither breaches the peak rule
(ratio >1.10 AND delta >64 MiB); end RSS is separate retention, not that
peak guard.

Owner perspective, not a P381 causal finding: the biggest time losses can
come from getting memory from the OS and returning it. Retaining an appropriate
cache working set can avoid repeated OS round trips and help repeated dense
Large turnover, at a memory cost; choose the balance for your own program.
P381 is direct-call (not `#[global_allocator]`), Linux hosted, one host per
scenario, scale 1 / seed 1, n=10; it supports no generalization or causal
claims. See [`P381_DENSE_LARGE_PARITY_RESULTS.md`](perf/P381_DENSE_LARGE_PARITY_RESULTS.md)
and its generated tables.

Full evidence trail: `docs/perf/OPEN_ITEMS.md` item 30.

### Dense Large workloads: measured recipes

For dense Large workloads (many fresh Large allocations per heap, measured by the
P601 judge), two opt-in recipes are backed by measured data
([`P601_DENSE_NO_PREFAULT_RESULTS.md`](perf/P601_DENSE_NO_PREFAULT_RESULTS.md)
and its generated tables
[`P601_DENSE_NO_PREFAULT_RESULTS_summary.csv`](perf/P601_DENSE_NO_PREFAULT_RESULTS_summary.csv),
CI run 49927553310, measured 2026-12-17; 20 clean pairs per cell, 95 % CI).
Each scenario ran on its own host (no pooling): `large` and `wild` used the
same CPU model (Intel Xeon 6975P-C) on different VMs (AWS), while `large_dense`
(AMD EPYC 7763, Azure) and `phase` (AMD EPYC 9V45, Azure) are different AMD
models — four different hosts in total, so no cross-scenario comparison is
valid; every ratio below is paired against the `sefer` arm of the same
scenario.

These recipes were confirmed on a second, independent run on a different set of
hosts ([`P601_REPLICATE_RESULTS.md`](perf/P601_REPLICATE_RESULTS.md),
CI run 49977963216, package `docs/perf/p601/results_run2/`): all five dense
≥5 % wins reproduced on Intel Xeon Platinum 8573C after being first measured on
AMD EPYC 7763, and `cache2g` stayed within guard on `large` on both CPU
classes (`wild` and `phase` replicate timings are UNKNOWN — their controls
were out of tolerance — so nothing about their timing is confirmed by the
replicate). Observation from two UNPAIRED single hosts, cause not
established: the direct paired arm/`mi` CI uppers were 1.387735–1.558390 on
Intel Xeon Platinum 8573C (replicate) vs 2.382975–2.859457 on AMD EPYC 7763
(first run); the replicate report's GENERATED `arm_vs_mi` block tabulates the
per-arm ratio of those upper bounds; no parity in either run (the first-run
report also publishes derived context-only bounds 2.430–2.906, a different
quantity).

**Recipe 1 — bigger Large cache (`cache2g`).**
`LargeCacheConfig::new(CachedPayloadDecommit::Keep).budget_bytes(2 << 30).headroom_bytes(2 << 30)` used via
[`SeferAlloc::with_config(CONFIG)`](../README.md#basic-usage) — the same knob pair the P381
section above describes (`budget_bytes` is the hard per-heap admission ceiling,
`headroom_bytes` is the decay target/floor; per-heap, not process-wide).

```rust
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, LargeCacheConfig};

const CONFIG: LargeCacheConfig =
    LargeCacheConfig::new(CachedPayloadDecommit::Keep).budget_bytes(2 << 30).headroom_bytes(2 << 30);

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);
```

On `large_dense` this measured 0.883814 [0.871027, 0.896789] vs `sefer` — a
win at the >=5 % rule. On the `large` guard scenario it measured 0.887269
[0.863562, 0.911627] — within guard (also a win locally, but the scenario is a
guard, not a headline). On `wild` it measured 0.993331 [0.985178, 1.001552] —
the price scenario: essentially neutral, but the upper bound exceeds 1.00 by
0.001552, so it remains a flag, not a default. Memory: no dual-rule breach
(ratio >1.10 AND delta >64 MiB) in any scenario; on `large` peak RSS was far
below `mi`'s (ratio 0.419468 vs `mi`, delta −777512960 bytes). The cost is
retained cache: up to the 2 GiB budget/headroom per heap.

**Recipe 2 — Recipe 1 plus forced THP (`cache2g` + `thp2`, arm
`sefer_thp2_cache2g`).** Add
`.huge_page_mode(LargeThpMode::Always).huge_page_block_min_bytes(2 << 20)`
(see [Huge pages: settings and when to enable them](#huge-pages-settings-and-when-to-enable-them)):

```rust
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, LargeCacheConfig, LargeThpMode};

const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    .budget_bytes(2 << 30)
    .headroom_bytes(2 << 30)
    .huge_page_mode(LargeThpMode::Always)
    .huge_page_block_min_bytes(2 << 20);

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);
```

On `large_dense` this measured 0.749627 [0.739706, 0.759682] vs `sefer` — the
best among the round's arms that carry neither the prefault lever nor the
prefix lever, and better than either lever alone (thp2 alone 0.840339
[0.830791, 0.849997], cache2g alone 0.883814 [0.871027, 0.896789]). The
price: `large` 1.105780 [1.075399, 1.137018] and `wild` 1.028119
[1.018625, 1.037702] — both price cells, so it also remains a flag. No memory breach in any scenario.

Note on fidelity: what the snippet above reproduces is the Large-cache/THP
knobs only. The measured judge arms are not plain `LargeCacheConfig::new(CachedPayloadDecommit::Keep)`
defaults plus these knobs: they are built on the judge's base config, which
pins the P381 small-pool profile (`CACHE_BASE_CONFIG` in
`examples/g1_wild_judge/arm.rs`: `LargeCacheConfig::new(CachedPayloadDecommit::Keep).pool(
SmallSegmentPoolConfig::new().pool_segments(4).pool_byte_cap(4 << 22)
.adaptive_pool_segments(32).adaptive_pool_byte_cap(32 << 22))`; judge compiled
with `production`, `WJ_SMALL_POOL_ADAPTIVE_OFF` unset in the slot), and the
P601 Recipe-2 arm is published via
`with_dense_config`, a wrapper since removed, with both of its handles off:
the same as `with_config` by code reading, NOT measured.

Caveats, all of them:

- These results are for the G1 judge calling `SeferAlloc` directly. They are
  NOT results for the universal `#[global_allocator]` /
  production-default configuration, and they make no default-speedup claim.
- Defaults are unchanged. Both recipes stay opt-in user flags (owner rule
  2026-12-16: a setting that wins one parameter and loses another stays a user
  flag — Recipe 1 is neutral-to-1.0016 on `wild`, Recipe 2 pays `large`
  1.105780 [1.075399, 1.137018] and `wild` 1.028119 [1.018625, 1.037702] on
  the guard/price scenarios).
- The memory cost of Recipe 1 is retained cache up to the 2 GiB per-heap
  budget/headroom (`budget_bytes` = hard per-heap admission ceiling,
  `headroom_bytes` = decay target/floor; per-heap, not process-wide).
- The prefault lever (P600 stacked levers,
  [`P600_STACKED_DENSE_LEVERS_RESULTS.md`](perf/P600_STACKED_DENSE_LEVERS_RESULTS.md))
  is deliberately EXCLUDED from these recipes: in P600 the `large` timing
  control fell outside [0.98, 1.02], so `large` timing conclusions are
  UNKNOWN — no `large` timing claim is made here. The measured timing price
  of the prefault lever is on `wild` (sefer_prefault/sefer 1.391117
  [1.338497, 1.445806]), and the memory dual rule breaches on sparse
  `large` (sefer_prefault: ratio 1.235107, delta +314871808 bytes; stacks
  up to ratio 1.264139).
- In the `phase` scenario the control fell outside [0.98, 1.02], so ALL phase
  timing verdicts are UNKNOWN (phase memory checks stayed valid). There is NO
  mimalloc parity on dense: the derived arm/mi upper bounds are ≈2.43–2.91,
  far above the 1.10 rule — the gap remains for these
  recipes ([`OPEN_ITEMS.md`](perf/OPEN_ITEMS.md) card 162, closed 2026-12-24
  with the opt-in `production-fast` bundle).

**Recommended dense preset — `LargeCacheConfig::large_dense(choice)` (opt-in; takes the mandatory `CachedPayloadDecommit` choice).**
`LargeCacheConfig::large_dense(choice)` is one `const fn` preset that takes the mandatory `CachedPayloadDecommit` choice (no default) and applies it to `decommit_cached_payload` — pass `CachedPayloadDecommit::Keep` for the committed-payload baseline — while reproducing the measured `p606_u256k` configuration (design [`P620`](perf/P620_LARGE_DENSE_PUBLIC_PARAMETER_DESIGN.md)): `budget_bytes(2 << 30)`, `headroom_bytes(2 << 30)`, `huge_page_mode(LargeThpMode::Always)`, `huge_page_block_min_bytes(256 << 10)`, `huge_page_extent(ThpExtent::UsablePrefix)`, and the judge pool pin — baseline `pool_segments(4)` / `pool_byte_cap(4 << 22)` (16 MiB) plus, under `small-pool-adaptive`, `adaptive_pool_segments(32)` / `adaptive_pool_byte_cap(32 << 22)` (128 MiB). install it with `SeferAlloc::with_config(LargeCacheConfig::large_dense(CachedPayloadDecommit::Keep))`. It is **opt-in only**: `LargeCacheConfig::new(choice)`, `Profile` (with its own explicit choice) and `production` are otherwise unchanged, and explicit setters chained after it win (`.large_dense(CachedPayloadDecommit::Keep).budget_bytes(x)` resolves `x`). `Profile` is orthogonal and never yields this preset.

**When to use:** dense Large workloads whose traffic repeats many fresh Large allocations per heap — the G1 `large_dense` scenario. The preset matches the measured arm composition exactly only in a build carrying `small-pool-adaptive` with the judge escape `WJ_SMALL_POOL_ADAPTIVE_OFF` unset (the measured build shape: `examples/g1_wild_judge/thp.rs:202-217`); without `small-pool-adaptive` the adaptive fields are absent (baseline 4 / 16 MiB), and under the judge escape the judge pins 4 / 16 MiB instead, so exact reproduction does not hold in those builds.

**Honest state (judge layer only; one host class per run):** every number is direct `GlobalAlloc` calls on static `SeferAlloc` instances at the G1 judge layer — **NOT** the installed `#[global_allocator]` chain (unmeasured for this configuration; P454 measured a different chain gap, `docs/perf/OPEN_ITEMS.md:355`). The preset does **NOT** reach time parity vs mimalloc (paired 95% upper <= 1.10 never met: P606 slot 1 upper 1.1427556064440232; P607 upper 1.1209018374333202; P615 runs 1-3 CIs [1.075490, 1.102110] / [1.073444, 1.100306] / [1.075435, 1.101944], letter D fired 3/3 — `P606_SLOT1_COVERAGE_ARMS_RESULTS.md:169`, `P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:212`, `P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md:123,151,179,502`) and does **NOT** close card 162 memory goal: the memory dual-rule breach vs mimalloc remains — P607 ratio 1.116334, delta +226,680,832 bytes (216.179688 MiB) (`P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:165`); P615 run 1 ratio 1.116319 / +226,654,208 bytes (216.154297 MiB), run 2 1.116327 / +226,668,544 bytes (216.167969 MiB), run 3 1.116345 / +226,705,408 bytes (216.203125 MiB) (`P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md:214,242,270`). P614 diagnostics (n=5, NOT timing evidence) put its peak median at 2022.102 MiB vs `sefer` 1942.445 MiB and `mi` 1810.383 MiB (`P614_LARGE_DENSE_RESIDUAL_GAP_READOUT.md:109-112`). The preset still wins vs the uncached `sefer` base on `large_dense` (P606 slot 1 0.693418 [0.682507, 0.704503]; P607 0.394992 [0.387541, 0.402587]), at the guard prices and memory breaches below. Both dense handles (A/B, since removed) were closed as non-levers on `large_dense` (outcome C in 3/3 P615 runs, `P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md:502`).

**When NOT to use:** sparse `large`, `wild` and `phase` pay a measured price — P607 time vs `sefer`: `large` 1.637771 [1.588436, 1.688639], `wild` 1.215554 [1.200627, 1.230667], `phase` 1.162642 [1.146403, 1.179111] (`P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:81,91,101`), and memory vs `mi` breaches on `wild` (ratio 2.621576, +720,680,960 bytes / 687.294922 MiB) and `phase` (ratio 1.816258, +468,039,680 bytes / 446.357422 MiB) (`:185,195`); `wild` time on the P615 host class is UNKNOWN (control anchor outside [0.98, 1.02] in 3/3 runs, `P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md:502,514`). Do not use it in memory-sensitive deployments that cannot accept a 2 GiB per-heap budget/headroom plus the pool pin; Windows/macOS, THP `always` hosts and other host classes are unmeasured. It is not a cost-free tuning knob: shrinking the budget is a measured time loss on `large_dense` (parity uppers 2 GiB 1.1209018374333202 -> 1 GiB 1.1426456693207383 -> 512 MiB 1.3059529569230048 -> 256 MiB 1.869266359401489; headroom 512 MiB 1.1864867353073842; THP advised-bytes caps 3.0191624705192632 / 3.2583699644518616 — `P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:265,288-290`). First-config-wins and the two conflict counters are unchanged: a differing THP tuple counts `AllocCore::dbg_thp_tuple_conflicts()` / `AllocStats::thp_tuple_conflicts` and NOT `config_conflicts_total()`; a differing per-heap re-claim counts `config_conflicts_total()`.

#### Owner-idle-release mode (opt-in, task #391; `large-cache-idle-release`)

`LargeCacheConfig::new(CachedPayloadDecommit::Keep).release_after_idle()` selects
`LargeCacheMode::IdleRelease`. The feature is **off by default and is NOT in
`production` or any other bundle** — `production` implies
`large-cache-adaptive`, which has no idle runtime. There, and under
`numa-aware`, the setting is accepted and resolves to `Lazy`
(`resolved_mode()` says so; the
adaptive learned-target decay timer reuses the same
`last_decay_tick`/mode-dispatch state this mode reinterprets, and
`numa-aware` uses a distinct reservation path with a cfg-excluded THP
release ledger). Selecting the mode changes **no other knob**: `budget_bytes`
unset, `headroom_bytes` 256 MiB, `decay_interval_ms` 1000 ms,
`decay_rate_percent` 10 % all keep their existing defaults; chain further
setters to override individual knobs. The constructor is `const` and
infallible (no config `Result` is introduced).

Semantics (design [`P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md`](perf/P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md),
implementation notes [`P422_IDLE_RELEASE_IMPLEMENTATION_NOTES.md`](perf/P422_IDLE_RELEASE_IMPLEMENTATION_NOTES.md)):
release is **idle-triggered but owner-event-driven, per-heap only** — there
is no background thread, worker, or poll hook, and the registry maintenance
pass never takes over a live owner's private `AllocCore` Large cache. The
**first qualifying Large owner event** (alloc/free/reclaim on the owning
thread) after a full quiet interval (the existing `decay_interval_ms`,
default 1000 ms) releases **at most one FIFO-oldest cached span as a whole
reservation** — never a partial unmap/decommit — even when cached bytes are
at or below the `headroom_bytes`/budget floor (a deliberate floor override;
idle alone reclaims 0 KiB under `Lazy` — R29-13). The activity timestamp
refreshes whether a victim existed or not, so another release needs a fresh
full quiet interval plus a later owner event; the policy never loops or
drains, and admission-pressure FIFO eviction and `Lazy` decay keep their
separate behaviour. An explicitly **zero `decay_interval_ms`** is NOT
rejected and does NOT panic (configuration is infallible by contract, no
`Result`): at **config resolution**,
[`resolved_decay_interval`](../crates/core/sefer-policy/src/large_cache_config.rs)
clamps it to the default 1000 ms when the resolved mode is `IdleRelease`, so
it does NOT inherit `Lazy`'s "tick on every operation" meaning; `Lazy` keeps
its zero semantics. No runtime conflict is reachable from an ordinary
builder — the runtime interval-zero guard/counter is defensive only,
reachable solely through direct internal/debug overrides that bypass
config resolution (e.g. the `dbg_set_decay_config` debug seam), not
through ordinary builder configuration (diagnostic).
Specified in P416 §4.1 / P422 §2 rule 5. For a known phase
boundary, the existing explicit `trim_current_thread()` full trim is the
simpler alternative. THP budget semantics are unchanged: a mapping's
`ThpRuntime` charge returns **only after a confirmed successful whole native
release** (success-only ledger refund; failed or unknown releases keep the
charge and are reported separately from confirmed releases). Eviction uses
the recorded whole-reservation geometry (`reservation`, `reservation_len`,
`usable_size`, `reserved_capacity`) without recomputing from a stale
`large_size`, so `exact-span-large` builds (page-rounded spans) release
exactly what was cached.

The honest price, as measured in P422: releasing a span returns committed
memory to the OS after quiet intervals, and the first post-pause 8 MiB
operation then cost **0.63–0.98 ms/op across the three treatments vs
0.13–0.14 ms/op for their same-profile `Lazy` controls** in P422's
instrumented judge (the G1 idle judge WITHOUT `#[global_allocator]`, not a
production measurement). The 12 MiB gauge decrease remaining after
subtracting the idle-released usable bytes from each treatment's
ck2→ck3 decline (treatment: default 228→212 MiB, a 16 MiB drop with
4 MiB idle release; cache1g/cache2g 432→412, a 20 MiB drop with 8 MiB
idle release; controls: 228→216 and 432→420, 12 MiB drops with zero
idle release; `total_slots` unchanged) is consistent with, and
strongly supports, a cache hit in both treatment and control; the
whole-run `run_seg_reserved_delta` totals are identical between paired
arms and the treatments' `run_seg_released_delta` is exactly one greater,
matching the pairs without an extra reservation — but those are whole-run
totals, not operation-window counters, so a fresh reserve during the
post-pause operation is not isolated and is not definitively excluded.
The latency difference is compatible with the
synchronous whole-span release happening inside the same instrumented
allocate+touch operation (the Linux release path reaches `munmap`); no
syscall share or causal
time decomposition is asserted, and `p381_large_cache_hits_delta = 0`
for idle-arm records is NOT hit evidence
(`examples/g1_wild_judge/diag.rs:396-402` maps the idle arms via
`_ => 0`). The
measured benefit in the same job: 4–8 MiB of usable cache bytes returned
per confirmed idle release and a lower net RSS change of the whole paired
operation (−3.80/−7.56/−7.56 MiB = −1.63/−1.71/−1.71% — the RSS change of
the whole operation, not a released-byte count). See
[`P422_IDLE_RELEASE_RESULTS.md`](perf/P422_IDLE_RELEASE_RESULTS.md).
Code-verified dispatch shape: under this mode `maybe_decay_large_cache`
early-returns before the sole `run_decay_step`, so `headroom_bytes` and
`decay_rate_percent` do NOT govern the timed release (FIFO eviction under
budget pressure is a separate mechanism); both fields stay saved and
participate in config comparison on reclaim/fallback. Whole-span
granularity can release more or less than any byte target, and draining a
large retained cache takes many qualifying events/intervals.

Cost honesty, both directions: in an **enabled-mode `Lazy` build**, the
`LargeCacheMode` dispatch adds one comparison on the existing
`maybe_decay_large_cache` Large decision point — real but **unmeasured**
(P416 §7). With the feature **on**, IdleRelease clocks every eligible
Large event — that per-event work is **not free**. The **feature-off**
default build's zero-cost claim is **not yet proven**: it requires a real
`scripts/ghost_zero_cost.mjs --require-ir` run ending in
`[ghost-zero-cost] OK ... Ir delta 0` (exit code alone proves nothing, and
`--allow-declared-runtime` can make the script skip with exit 0); **no such
run has happened for this chunk, and no zero-cost claim may be made until
CI**. The feature-off zero-Ir obligation is separate from P422's opt-in
measurements and remains open: item 162 in `docs/perf/OPEN_ITEMS.md`.

Every number above is cited, not invented — see the linked gate reports for
full methodology, raw logs, and honest scope caveats (every row is a
workload-shape-specific result, not a general "N % faster" claim).
**The `~22 %` small-pool latency win is measured on a single-threaded,
single-shot 1024 B teardown micro-benchmark** — a follow-up check on a
more application-shaped scenario (8 concurrent request-handler threads,
mixed object sizes, continuous multi-round churn) found the win does
**NOT** reproduce as a statistically distinguishable effect at that scale
(`t=-0.119`, in the same rough noise band as a same-vs-same control's own
`t=-1.039`), and the mechanism fires identically in both arms in this
workload (`decommit_calls_total = 40` in EVERY launch of BOTH the
`default` and `throughput` arms — bit-identical, not merely non-zero), so
this workload does not separate them on that dimension — see
[`R30_7_SERVER_SHAPED_THROUGHPUT_PROFILE_AB_GATE.md`](perf/R30_7_SERVER_SHAPED_THROUGHPUT_PROFILE_AB_GATE.md)
§0.1. This comparison's own minimum detectable effect is ≈19 % of the
mean (≈131 ms of a ≈697 ms mean, `crit(p<0.05)=2.101 × se`), so treat the
`~22 %` figure as workload-shape-specific and this null as UNDERPOWERED —
it cannot rule out a real effect up to roughly 15-19 % at this workload's
scale, not a confirmed absence of one (see the same report's §0.2). A
follow-up sweep of the small-pool cap through 8/16/32 on the SAME
8-thread server-shaped workload
([`R31_2`](perf/R31_2_POOL_CAP_THRESHOLD_SWEEP_GATE.md)) found the
mechanism delta stays ZERO at every cap up to 32 — a genuinely more
decisive null (~4-5 % minimum-detectable-effect) than R30-7's own — so
`SmallPoolPolicy::Throughput`'s win does not currently have ANY
multi-threaded server-shaped evidence behind it; the small-pool win is
*binary*, not graduated (R27-5 §4.1): a heap either absorbs its peak
segment demand (zero decommits, full win) or it doesn't — there is no
partial win from an intermediate cap.

> **Dated correction (2026-07-30, Round 30 review response — see
> `docs/reviews/2026-07-30-r30-full-review.md` §4 P1-2/P1-3).** This
> paragraph originally read "even though the underlying pool-overflow
> mechanism is proven activated in that workload too," citing only the
> `default` arm's non-zero `decommit_calls_total` as if that alone
> validated the null. The corrected text above states the fuller, more
> important finding instead: the mechanism activates IDENTICALLY in both
> arms (40 = 40, not merely "non-zero"), so this workload does not
> distinguish the two configs on the dimension `SmallPoolPolicy::Throughput`
> exists to affect. The paragraph also originally omitted this
> comparison's own minimum detectable effect, now added.

For RSS-bounded servers, containers, or any deployment where you want
to cap how much memory the allocator holds onto, use
`SeferAlloc::with_config(...)`. Every builder method is `const fn`,
so the config lives in a `static` initialiser and is resolved at
compile time — zero runtime overhead, no env vars, no parse errors.

### Settings at a glance — how each one works and what it changes

Every setting answers one question: how much freed memory may the allocator keep for the next request instead of
returning it to the OS. Keeping memory makes the next allocation of that kind cheap (no system call, no page faults on
first touch); returning it lowers RSS. The defaults favour speed for bursts that repeat, with bounded retention.

| Setting | How it works | Faster when | Costs | Change it when |
|---|---|---|---|---|
| [`Profile`](#named-profiles-profile-alloc-decommit) (`SeferAlloc::with_profile(profile, choice)`) | Named presets for the two axes below (small pool, large cache); `Profile::new()` is the default profile, and the mandatory `CachedPayloadDecommit` choice is passed explicitly alongside it (`SeferAlloc::with_profile(profile, choice)`, `Profile::to_config(choice)`, `LargeCacheConfig::for_profile(profile, choice)`) | — | — | You want a measured preset instead of individual numbers |
| `LargeCacheConfig::large_dense(choice)` (opt-in dense Large preset; takes the mandatory `CachedPayloadDecommit` choice) | One `const fn` preset taking the mandatory `CachedPayloadDecommit` choice and reproducing the measured `p606_u256k` arm: 2 GiB `budget_bytes` + 2 GiB `headroom_bytes`, `Always` THP with 256 KiB minimum and `UsablePrefix` extent, pool baseline 4 segments / 16 MiB plus adaptive ceiling 32 segments / 128 MiB under `small-pool-adaptive` | Many fresh Large allocations per heap repeating a working set (`large_dense`) | **Does not close the memory goal:** memory dual-rule breach vs mimalloc remains (P607 ratio 1.116334, +226,680,832 bytes / 216.179688 MiB); time parity upper never <= 1.10; sparse `large`/`wild`/`phase` pay time/memory prices; up to 2 GiB retained per heap; exact reproduction only in the measured `small-pool-adaptive` build with `WJ_SMALL_POOL_ADAPTIVE_OFF` unset | A dense Large workload whose own time+RSS measurement accepts the trade-off; see the dense recipes paragraph below |
| `.headroom_bytes` (large cache, default 256 MiB per heap) | A freed Large block (above ~253 KiB, rounded up to whole 4 MiB segments) is kept in the heap's cache; the time decay gives cached bytes above this floor back to the OS | The same large sizes are allocated again soon after being freed | **256 MiB decay floor plus learned adaptive extra, bounded by the heap's recent peak of live Large bytes; `budget_bytes` remains the hard ceiling** | Many threads each touch Large blocks and the sum of floors is too much for the machine (lower it), or a burst is bigger than the floor and is re-faulted every round (raise it) |
| `.budget_bytes` (large cache, default unbounded) | Hard ceiling on cached bytes per heap: a free that would exceed it evicts the oldest cached spans first; `0` turns the cache off | — | A burst bigger than the ceiling is partly re-reserved and re-faulted | You need a real RSS bound for the Large cache (containers) |
| `.decay_interval_ms` / `.decay_rate_percent` (default 1000 ms / 10 %) | Each due interval releases this fraction of the bytes above the decay target (the floor plus the learned adaptive extra), at least 75 % after a quiet interval under adaptive retention; checked on Large allocs/frees, never on a timer | — | Faster decay = less memory held, more re-faults on the next burst | Bursts repeat less often than every few intervals, so the cache has shrunk before they return (raise the interval), or memory must go back sooner (lower it, or raise the rate) |
| `.pool(SmallSegmentPoolConfig…)` (baseline default 4 segments / 16 MiB per heap; under `production`'s `small-pool-adaptive` the adaptive target may rise to 64 segments / 256 MiB) | Empty 4 MiB small-block segments are kept, with their free lists, up to the resolved retention cap: `min(pool_segments, pool_byte_cap / 4 MiB)` in builds without `small-pool-adaptive`; under it, the adaptive target is bounded instead by the independent `adaptive_pool_segments` / `adaptive_pool_byte_cap` knobs (default 64 segments / 256 MiB), and the baseline `min(...)` does NOT cap the adaptive target — setting either baseline knob to `0` disables the pool entirely. A kept segment is reused only by the size classes it already has free blocks for | Small-block bursts of the same sizes grow and shrink a heap repeatedly | That many committed segments per heap (at the adaptive ceiling: up to 256 MiB per heap) | A heap re-grows by more than 16 MiB every cycle in the same sizes (raise both numbers together, and the `adaptive_pool_*` knobs too if you need to bound adaptive retention); a workload that switches sizes gains nothing ([details](#tuning-the-small-segment-pool-alloc-decommit)) |
| `.peak_retention_bytes` (default 768 MiB; only with `peak-retention`) | A heap keeps freed small segments and Large spans up to its recent peak above the `production` limits, on one process-wide ledger; rounded down to 32 MiB, `0` off, at most 8160 MiB | A program frees and allocates its peak again, or frees at the end and exits | Up to this much more for the whole process; with different values per heap, at most the largest | Lower it if the process must give memory back sooner or has a tight limit; raise it if the peak above the `production` limits is larger |
| `.depot_budget_bytes` (default 1 MiB per heap) | Full magazines of freed small blocks are parked up to this budget instead of going back to segment free lists | A free burst is followed by an alloc burst of the same sizes | The budget per heap | Memory per thread matters more than this path (`0` turns it off) |
| `.route_pin_cache_slots` (default 32, process-wide) | Per-thread cache used when a block is freed by a thread other than the one that allocated it | Producer/consumer threads free into many owners' segments | ≈ 0.29 MiB per slot per freeing thread | Many cross-thread owners per freeing thread (raise) or many idle producer threads (lower) |
| `.huge_page_after_segments` (Linux, default 1, process-wide) | From the N-th ordinary small segment of the process on, new ordinary small segments are advised `MADV_HUGEPAGE`; `0` never advises the ordinary small segments (the independent sidecar slab advice stays on) | A heap grows large and touches its memory densely | Up to 2 MiB extra RSS per lightly used segment | Strict RSS limits (`0`), or a sparsely touched heap (raise it) |
| `.windows_64k_pages_after_segments` (default 33, process-wide; only with `windows-64k-pages`) | From the N-th ordinary small segment the process reserves on, new ordinary small segments use 64 KiB pages on 64-bit Windows; `1` from the first, `0` never | A heap holds many small segments and writes them densely | Resident memory in 64 KiB steps: touching one byte brings in 64 KiB instead of 4 KiB | A small or sparsely touched heap (keep the default, raise it, or `0`) |
| `.huge_page_mode` / `.huge_page_block_min_bytes` / `.huge_page_budget_bytes` / `.huge_page_gradient` (supported Linux default `Always`, process-wide) | On the supported ordinary Linux fresh Large path only (`align < SEGMENT`, non-NUMA), `Always` attempts `MADV_HUGEPAGE` over the separately 2 MiB-floored extent when the **requested** size reaches the default 8 MiB minimum. `Off` suppresses positive advice; `Auto` learns per-request-size-group shares. Origin filtering happens first. The advised-byte budget limits outstanding advised bytes, **not RSS**. The first explicit config publishes the whole tuple once; a runtime policy publication supersedes it for later fresh reservations, and later runtime publications update it. Biased and NUMA-aware paths are excluded. Later differing explicit configs are ignored and counted in `AllocStats::thp_tuple_conflicts` / `AllocCore::dbg_thp_tuple_conflicts()` (distinct from the per-heap `config_conflicts_total()`); identical re-publication adds none. Measured effect of `huge_page_block_min_bytes`: P415 (2/4 MiB minima: `large_dense` ~13%/~8% faster at unchanged peak RSS, sparse `large` ~17%/~12% slower with +153/+99 MiB peak RSS); P609 installed `#[global_allocator]` `realloc_x2_warm` with 1 MiB minimum only: `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer/mi` 2.8516, `sefer_hpbmin1/mi` 1.4602 (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`; one host per job, installed global allocator layer; the cause of the residual gap is not established). Enable only after measuring your own dense/sparse or realloc-chain workload and RSS. | Sparse workloads may use more resident memory with a lower threshold | Tune against your own dense and sparse workload; see [How to choose a threshold for your workload](#how-to-choose-a-threshold-for-your-workload) |
| `.decommit_cached_payload: CachedPayloadDecommit` (mandatory choice; no default — passed to `LargeCacheConfig::new(choice)`) | A freed Large block keeps its cache slot, VA reservation and byte accounting, but under `Release` the payload pages are returned to the OS at deposit: Linux/Android `MADV_DONTNEED` (lazy re-fault as zero pages), Windows `MEM_DECOMMIT` with a hit-path `recommit` before writes (refusal releases the slot and falls back to a fresh mapping or null); Darwin/BSD/miri/mock are no-ops; `Keep` (former `false`) leaves the cached payload committed as before | RSS-sensitive workloads whose peak is retained-but-free cached Large payload | A cache hit re-faults (Linux) or recommits (Windows) the payload before writing; THP backing is not restored on reuse | Cache deposits dominate peak RSS and next-use latency matters less; choose `Keep` for RSS-insensitive latency-critical Large churn |
| `.huge_page_realloc_min_bytes` (**implemented; measured in P410; still opt-in, default `None`**) | Optional minimum (`Option<usize>`, default `None`) for fresh `ReallocMove` destinations only. `None` inherits the global minimum; `Some(0)` is valid. Ordinary allocations keep the global minimum; the origin filter runs first and can make this knob inactive. The first explicit config publishes the whole tuple; a runtime policy publication supersedes it for later fresh reservations. Later differing explicit configs are ignored and counted in `AllocStats::thp_tuple_conflicts` / `AllocCore::dbg_thp_tuple_conflicts()` (separate from `config_conflicts_total()`, which counts per-heap re-claim/fallback large-cache/pool policy mismatches; identical re-publication adds none). P410's synthetic direct-call G1 judge changed only the realloc minimum to 1 MiB; primary instrumented `realloc_wall_ns/ops` ratios (`sefer_rmmin1/sefer`) were 0.5748 [0.5624; 0.5876] cold x2, 0.5550 [0.5385; 0.5721] warm x2, and 0.9608 [0.9347; 0.9876] x1p25 (zero advice attempts). Timing arms are paired within each job/host; jobs used different hosts, so do not compare across jobs. [P410 results](perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md). P609's installed `#[global_allocator]` `realloc_x2_warm` job (one host per job, installed global allocator layer; the cause of the residual gap is not established) measured `sefer_hpbmin1` (`huge_page_block_min_bytes(1 MiB)` only): `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer/mi` 2.8516, `sefer_hpbmin1/mi` 1.4602 (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`), and the `huge_page_realloc_min_bytes(1 MiB)` arm `sefer_rmmin1/sefer` 0.5246 [0.5200; 0.5291] (line 116); enable only after measuring your own realloc chain and RSS. | Large-buffer realloc chains | A lower minimum can increase sparse-workload memory; the advised-byte budget is not an RSS cap | Use only when realloc destinations need a different threshold, and measure your own chain and RSS; see [`P410_REALLOC_MOVE_THP_MIN_DESIGN.md`](perf/P410_REALLOC_MOVE_THP_MIN_DESIGN.md) |

Three facts that the table cannot show:

- **The large cache keeps at most 8 base blocks per heap** (40 with `large-cache-extended` alone; with the `production` default `large-cache-adaptive`, it can open learned extension slots up to 256 total). A cached block serves a request that is no larger than it and at least half its size. When all addressable slots are full, a free gives the oldest cached block back to the OS, whatever the headroom. Without adaptive retention, a program that frees and re-allocates a working set of more than 8 Large blocks re-faults most of it every round: 47.6× (Windows) and 63.1× (Linux) slower than mimalloc for 128 × 16 MiB in
  [`docs/perf/J11_BIG_BLOCK_JUDGE_MAP.md`](perf/J11_BIG_BLOCK_JUDGE_MAP.md). Raising `headroom_bytes` does not
  change that; the slot count does.
- **Retention is per heap.** With one heap per active thread, every number above multiplies by the number of threads
  that use that kind of memory (see [Where each setting's memory sits](#where-each-settings-memory-sits)).
- **Nothing is released while the process is idle.** Decay runs from allocator calls. To give memory back at a known
  point, call `SeferAlloc::trim_current_thread()` from that thread (its large cache, pool and parked magazines). The
  worker started by `SeferAlloc::start_maintenance()` reclaims heaps no thread currently owns; it does not take over
  a live thread's caches (see [Memory policy](#memory-policy--read-this-before-you-deploy-seferallocnewchoice)).
  A worker that knows it will sit idle can trim just before it parks. The next burst then faults the memory in
  again: on Linux about 25 to 100 ms for each GiB the trim returned (hosted runners,
  [`docs/perf/P660_IDLE_RESULTS.md`](perf/P660_IDLE_RESULTS.md)), so trim before long pauses, not short ones.

**Learned retention (enabled by `production` via Cargo feature `large-cache-adaptive`).** The fixed 8 slots are the
wrong size for a program that frees and re-allocates a big working set, and the right size depends on the program. The heap learns it: an allocation that misses the cache while a span the cache recently gave back would have served it
is counted as a *mistake*, with the number of bytes given back since that span left as its *distance*. A decaying histogram of
distances yields the retention that would have prevented 90 % of recent mistakes; the cache keeps `headroom_bytes` plus that
learned extra, never more than the heap's own recent peak of live Large bytes, and opens extension slots (up to 256 total)
only under that target. It starts as the base cache (no byte budget unless you set `budget_bytes`). When the habit
stops (an interval with no mistakes and little use of the retained memory) the extra halves each interval and decay releases
3/4 of the excess per step, returning memory toward the `headroom_bytes` floor. To use the old fixed 8-slot behavior, build without `large-cache-adaptive` and `large-cache-extended` (there is no runtime mode switch); use the other `production` features: `alloc-global alloc-xthread alloc-decommit fastbin alloc-segment-directory small-pool-adaptive primordial-lazy-commit compact-segment-prefix free-lane-own-bank`. J14 C2's warm 2 GiB free/re-alloc rounds ran at mimalloc speed (sefer/mi 0.96–1.17) versus 27–67× slower without; its formal NO-GO was solely the Windows many-16x128 MiB A/A cell (0.949–1.000) not containing 1, accepted by the owner on 2026-11-25. The separate Windows A/B found `large` x/base 0.655 (0.602–0.712) and x/mi 0.952 (0.803–1.128); ratios only meaningful (CPU-capped run). See [`docs/perf/P217_ADAPTIVE_PROMOTION.md`](perf/P217_ADAPTIVE_PROMOTION.md) for the bounded interpretation and full data.

```rust
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, LargeCacheConfig, LargeCacheMode};

const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    .budget_bytes(512 * 1024 * 1024)      // 512 MiB hard ceiling per shard
    .headroom_bytes(64 * 1024 * 1024)     //  64 MiB anti-thrash floor
    .decay_interval_ms(200)               // 200 ms per due decay interval
    .decay_rate_percent(25)               //  25 % of excess released per tick
    .mode(LargeCacheMode::Lazy);          // inline decay; maintenance is separate

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);
```

### Parameters

| Method | Default | What it does |
|---|---|---|
| `.budget_bytes(N)` | `None` (unbounded) | Hard ceiling on cached bytes **per heap, that is per thread**. In a container divide the memory left for the cache by the number of threads that use Large blocks; the RSS limit itself is not a safe value. FIFO eviction fires before admitting a new span that would exceed the limit. `0` ⇒ cache disabled (nothing is cached). |
| `.headroom_bytes(N)` | `256 MiB` | Anti-thrash floor — the decay step does NOT release bytes below this level. Higher headroom = more memory retained between ticks (less aggressive trimming). |
| `.decay_interval_ms(N)` | `1000` ms | Monotonic elapsed-time period for counting due decay steps, not minimum spacing between invocations. Each eligible clock check processes up to eight due intervals; the timer advances by `due × interval`, retaining the remainder and excess whole-interval debt for later invocations. One call gives back at most about 16 MiB (it stops after the span that crosses that); later eligible calls run the rest of the due steps without reading the clock. A step computes the current excess and FIFO-evicts whole spans toward `excess × rate`. A zero interval means "one step per eligible event" under `Lazy` only; under the feature-gated `IdleRelease` mode (`release_after_idle()`) an explicit zero is clamped at config resolution to the default 1000 ms interval. |
| `.decay_rate_percent(N)` | `10` % | Fraction of the excess released per tick, integer percent in `[1, 100]` (clamped). `10` ⇒ release 10 % per tick (self-damping exponential decay); `100` ⇒ flush all excess in one tick. |
| `.peak_retention_bytes(N)` | `768 MiB` | Only with `peak-retention`, inert without it: how many bytes the process may keep above the `production` limits. Rounded down to 32 MiB, at most 8160 MiB; `0` switches the retention off. Each heap charges the shared ledger against its own value. `Release`, an explicit `budget_bytes` or small-pool knob, or a headroom below 256 MiB switch the retention off regardless. |
| `.depot_budget_bytes(N)` | `1 MiB` | Per-heap (per-thread) byte budget for full small-class magazines parked **above** the fixed depot floor, so a free burst larger than one magazine refills from parked magazines instead of round-tripping through segment free lists. `0` turns the overflow off. Rounded down to 256 B, capped at 16,774,912 B. Needs `fastbin` + `alloc-decommit` (ignored otherwise). See [Depot overflow budget](#depot-overflow-budget-fastbin--alloc-decommit). |
| `.decommit_cached_payload: CachedPayloadDecommit` (chosen in the constructor) | no default — mandatory `CachedPayloadDecommit` argument to `LargeCacheConfig::new` (`Keep` / `Release`) | Per-heap first-claim-wins choice (a conflicting later request increments `config_conflicts_total()`): under `Release`, both Large-cache deposit sites decommit the payload range while keeping the slot; a hit still reports non-fresh (so `alloc_zeroed` zeros explicitly), and on Windows the hit path recommits the payload first (a refused recommit releases the slot and falls back to a fresh mapping or null); `Keep` (former `false`) leaves the cached payload committed, reproducing the previous default behavior byte-for-byte. Platform query `Reservation::decommit_reclaims_and_zeroes()` makes Darwin/BSD/miri/mock a documented no-op; Linux/Android re-faults lazily. `budget_bytes`/`headroom_bytes`/decay/`IdleRelease` are unchanged; THP advice is fresh-only so reuse is THP-cold; realloc move destinations and Small-to-Large promotions use the same hit path. P613 cache-off boundary (an UPPER BOUND, one host): `large` −72.80 % (−382.9 MiB), `wild` −19.26 % (−22.2 MiB), `phase` −1.99 % (below the 10 % bar). The P619 measurement slot returned verdict D in all three runs, and the P619 staged default-flip plan is superseded by owner decision 2026-12-21 (task #544 / P623): there is no default to flip; the flag is an explicit per-config choice. See [Decommitting cached Large payloads](#decommitting-cached-large-payloads-decommit_cached_payload-mandatory-cachedpayloaddecommit-choice). |
| `.route_pin_cache_slots(N)` | `32` | Slots of the per-thread cache of route descriptors used when a block is freed on a thread other than the one that allocated it (`alloc-xthread`). Rounded down to a power of two, clamped to `4..=64`. More slots keep a producer that frees into more owner segments off the shared directory lookup, and raise the worst-case memory held by an idle producer thread (≈ 0.29 MiB per slot). Process-wide, first config wins. See [Foreign-free route pin cache](#foreign-free-route-pin-cache-alloc-xthread--alloc-decommit). |
| `.huge_page_after_segments(N)` | `1` | Linux transparent-huge-page hint for growing heaps: from the N-th small segment (4 MiB each, counted over the process) on, a newly reserved small segment is advised `MADV_HUGEPAGE`. The default `1` hints the very first reservation; `0` never hints. Fewer page faults while a heap grows, more resident memory for lightly used segments. Process-wide, first config wins. See [Transparent huge pages](#transparent-huge-pages-linux). |
| `.windows_64k_pages_after_segments(N)` | `33` | Only with `windows-64k-pages`: from the N-th ordinary small segment (4 MiB each, counted over the process) on, 64-bit Windows reserves it with 64 KiB pages, so touching one byte brings in 64 KiB of resident memory. The default keeps the first 32 segments (128 MiB) on 4 KiB pages; `1` starts at the first, `0` never; values above `u32::MAX` act as `0`. Process-wide, first config wins. |
| `.huge_page_mode(M)` | `Always` on Linux (`alloc-decommit`, not `numa-aware`); `Off` on Android (code-supported, unmeasured) and other OSes | Large-block THP policy on the supported ordinary fresh Segment path (`align < SEGMENT`, non-NUMA, `alloc-decommit`): Linux defaults `Always` and attempts `MADV_NOHUGEPAGE` under explicit `Off` (that pin is Linux-only); Android defaults `Off` but is code-supported — an explicit runtime setter may submit positive advice (unmeasured); other unsupported OSes default `Off` and are no-ops. `Always` advises eligible fresh requests (default minimum 8 MiB); explicit `Auto` learns a per-request-size-group share from clean owner-free controls; positive advice is best effort (kernel refusal does not fail allocation or change accounting). `align >= SEGMENT` and NUMA-aware paths are outside this policy. |
| `.huge_page_block_min_bytes(N)` | `8 MiB` | Compares `N` with the **requested** size of a supported fresh Large block; the `usize` is stored without validation or rounding. `0` admits every such request; use `Off` to suppress positive advice. The advised extent is a separate quantity and rounds down to the 2 MiB granule. The six-word policy codec packs as `u64` and saturates on decode, so values are exact on targets with `usize` <= 64 bits; larger values on a hypothetical wider target cannot round-trip above `u64::MAX`. Later differing explicit configs are ignored and counted in `AllocStats::thp_tuple_conflicts` / `AllocCore::dbg_thp_tuple_conflicts()` (separate from `config_conflicts_total()`, which counts per-heap re-claim/fallback large-cache/pool policy mismatches; identical re-publication adds none). P609 installed `#[global_allocator]` `realloc_x2_warm` with 1 MiB minimum only: `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer/mi` 2.8516, `sefer_hpbmin1/mi` 1.4602 (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`; one host per job, installed global allocator layer; the cause of the residual gap is not established). Enable only for a measured dense workload or realloc chain whose own timing/RSS accepts the trade-off. |
| `.huge_page_budget_bytes(N)` | `0` (unlimited) | Upper bound on bytes **advised** by supported-path positive advice and still outstanding, process-wide. It bounds advice, not resident memory. Not the large-cache `budget_bytes`. |
| `.huge_page_gradient(G)` | `LargeThpGradient::CAUTIOUS` | Asymmetric rise/fall rates, slow-mean anchor, floor, gain and curve for `Auto`; ignored by `Off`/`Always`. Presets and normalized custom values are described below. |
| `.huge_page_extent(E)` | `ThpExtent::PayloadPrefix` | Which byte range of an eligible fresh Large mapping the positive advice covers (task #332 stage A): `PayloadPrefix` ends at the 2 MiB floor of the requested block's end (the last huge page's rounding slack is left alone); `UsablePrefix` covers the whole usable (rounded-up) prefix, slack included. The advised range always clamps to the usable span, rounds down to the 2 MiB granule and never extends into `reserved_capacity`. Ignored by `Off`. See [Large-block THP advice](#large-block-thp-advice-linux-default-explicit-overrides). |
| `.huge_page_origins(O)` | `ThpOrigins::Both` | Which allocator origins may apply Large-THP policy on the supported path (task #332 stage A): `Both` (default), `AllocOnly` (fresh allocations only — `alloc`, `alloc_zeroed`, batch, aligned) or `ReallocMoveOnly` (only mappings born of a realloc move: the allocator's own move leg, a foreign move leg, or a Small/medium→Large promotion). A denied origin receives neither positive advice nor a `MADV_NOHUGEPAGE` pin and has no accounting effect. Cache hits and in-place growth never advise regardless. See [Large-block THP advice](#large-block-thp-advice-linux-default-explicit-overrides). |
| `.huge_page_realloc_min_bytes(N)` (**implemented; measured in P410; still opt-in, default `None`**) | `None` (inherit `.huge_page_block_min_bytes`) | Stores a ReallocMove-destination requested-size minimum without validation or rounding; `Some(0)` is valid. Ordinary Alloc uses the global minimum. The origin filter runs first and can make this inactive. The first explicit config publishes the whole tuple, while runtime publications supersede/update runtime policy for subsequent fresh reservations. Later differing explicit configs are ignored and counted in `AllocStats::thp_tuple_conflicts` / `AllocCore::dbg_thp_tuple_conflicts()` (separate from `config_conflicts_total()`, which counts per-heap re-claim/fallback large-cache/pool policy mismatches; identical re-publication adds none). Values pack as `u64` and saturate on decode (same >64-bit `usize` caveat as above). In the P410 synthetic direct-call G1 judge, `sefer_rmmin1` changed only this handle to 1 MiB; primary `realloc_wall_ns/ops` timing included `bench-internals` instrumentation, with paired ratios vs `sefer` 0.5748 [0.5624; 0.5876] cold x2 and 0.5550 [0.5385; 0.5721] warm x2. Arms are paired within jobs; jobs used different hosts. [P410 results](perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md). P609's installed `#[global_allocator]` `realloc_x2_warm` job (one host per job, installed global allocator layer; the cause of the residual gap is not established) measured `sefer_hpbmin1` (`huge_page_block_min_bytes(1 MiB)` only): `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer/mi` 2.8516, `sefer_hpbmin1/mi` 1.4602 (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`), and the `huge_page_realloc_min_bytes(1 MiB)` arm `sefer_rmmin1/sefer` 0.5246 [0.5200; 0.5291] (line 116); enable only after measuring your own realloc-chain timing and RSS. |
| `.mode(M)` | `Lazy` | Decay trigger. **`Lazy`** is event-driven: above headroom, the first eligible call primes a nonzero-interval timer; subsequent clock checks occur every 64th eligible large alloc/free and process bounded catch-up inline. A zero interval bypasses the stride and runs one step per eligible call, including the first — **Lazy semantics only**: under the feature-gated `IdleRelease` mode an explicit zero instead resolves to the default 1000 ms interval (clamped at config resolution). No background thread, idle process pays nothing. `LargeCacheMode` is `#[non_exhaustive]`, leaving room for a future background-scavenger mode as a non-breaking addition. |
| `LargeCacheConfig::large_dense(choice)` | fixed preset taking the mandatory `CachedPayloadDecommit` choice (no default; pass `CachedPayloadDecommit::Keep` for the committed-payload baseline) | Returns the fixed measured `u256k` composition: 2 GiB budget/headroom, `Always` @ 256 KiB minimum, `UsablePrefix` extent, pool baseline 4 / 16 MiB plus adaptive ceiling 32 / 128 MiB under `small-pool-adaptive`, all other knobs at defaults, and `decommit_cached_payload` set to `choice`. Explicit setters chained after it win (`.large_dense(CachedPayloadDecommit::Keep).budget_bytes(x)` resolves `x`). Judge-layer measured trade-off, scope and when NOT to use: the dense recipes paragraph above and `docs/perf/P620_LARGE_DENSE_PUBLIC_PARAMETER_DESIGN.md`. |

The table lists the `LargeCacheConfig` methods that set a number directly. The empty-segment pool is set through
`.pool(SmallSegmentPoolConfig::new().pool_segments(N).pool_byte_cap(B))` (baseline default **4 segments / 16 MiB**; under
`production`'s `small-pool-adaptive` these baseline knobs do NOT bound the adaptive retention ceiling — chain
`.adaptive_pool_segments(...)` / `.adaptive_pool_byte_cap(...)` for that; see
[Tuning the small-segment pool](#tuning-the-small-segment-pool-alloc-decommit)) and the named bundles of
`SmallPoolPolicy` / `LargeCachePolicy` through [`Profile`](#named-profiles-profile-alloc-decommit).

### Where each setting's memory sits

Every setting trades memory held between bursts for speed on the next one. This table says whose memory it is, how
large it can get, and what bounds it, so a deployment can add up the worst case before choosing a value.

| Setting | Scope | Most memory it can hold | What shrinks it |
|---|---|---|---|
| `.headroom_bytes` / `.budget_bytes` / `.decay_*` (large-segment cache; adaptive retention is enabled in `production`) | per heap (per thread) | decay floor `headroom_bytes` (default 256 MiB), plus learned extra bounded by recent peak live Large bytes; `budget_bytes` is a hard ceiling | decay ticks on large allocs and frees; quiet intervals forget learned extra |
| `.pool(pool_segments, pool_byte_cap)` (empty small segments; baseline default 16 MiB, adaptive ceiling 256 MiB under `production`'s `small-pool-adaptive`) | per heap | without `small-pool-adaptive`: `min(pool_segments, pool_byte_cap / 4 MiB)` × 4 MiB committed (default 16 MiB); under `production`'s `small-pool-adaptive` the adaptive target instead rises toward the 64 segments / 256 MiB ceiling — the baseline `min(...)` does NOT cap it (set the `adaptive_pool_*` knobs to bound it, or a baseline knob to `0` to disable) | decay on allocator activity, not while the thread is idle; `trim`, thread exit |
| `.peak_retention_bytes` (only with `peak-retention`) | per process | the value (default 768 MiB) on top of the rows above | decay ticks, up to 128 MiB per interval from each of the pool and the Large cache; `trim`, thread exit |
| `.depot_budget_bytes` (parked magazines) | per heap | the budget (default 1 MiB) plus the fixed 241,408 B floor | decay on cold events; `trim`, thread exit |
| `.large_region(..)` (only with `large-region`, Linux) | per heap | idle region memory up to `headroom_bytes` (default 256 MiB) on top of the same floor of the Large cache; under strict overcommit, `RLIMIT_AS` or `RLIMIT_DATA` each region of 256 MiB counts in full | decay ticks; the gate closing; `trim`, thread exit |
| class tables of dense small segments (Linux, no setting) | per process | up to 256 KiB per live 4 MiB segment of blocks below 1 KiB, plus 8 MiB | a 2 MiB slab whose tables are all free goes back to the OS, except four such slabs |
| `.route_pin_cache_slots` (foreign-free route cache) | per freeing thread, count set process-wide | slots × ≈ 0.29 MiB of route descriptors (default 32 slots ≈ 9.3 MiB) | a miss sweeps dead entries; thread exit |
| `.huge_page_after_segments` (Linux huge pages) | per process | up to 2 MiB per hinted segment that is only lightly touched; none below the threshold | the kernel splits or reclaims under pressure; segment release |
| `.windows_64k_pages_after_segments` (only with `windows-64k-pages`) | per process | up to 60 KiB per touched 64 KiB step of a segment from the threshold on; none below it | segment release |
| `.decommit_cached_payload` (cached Large payload) | per heap (per thread), first-claim-wins; the choice is mandatory per config (no default) | the payload span of occupied Large-cache slots is released to the OS under `Release` on a supported platform; with `Keep` it stays committed as before | eviction/release; on Windows a hit recommits only the payload range before writes |
| `.huge_page_mode` / `.huge_page_budget_bytes` (Large-block huge pages, opt-in on the supported ordinary fresh path) | per process | with `Always`: up to 2 MiB per touched 2 MiB region of each advised eligible Large block, within the budget of advised bytes if one is set | kernel may decline the hint; the policy excludes biased and NUMA-aware reservations |

Totals multiply by the number of live heaps or freeing threads: 32 threads at the defaults can hold up to 32 × (16 MiB
baseline pool + 1.2 MiB depot) of small-block memory plus the large-cache floors and route caches of the threads that free
across threads — and under `production`'s `small-pool-adaptive`, each heap's small-pool share can additionally grow toward
its 256 MiB adaptive ceiling when segments empty and regrow. Per-heap settings are fixed when a thread's heap is first created ("first claim wins"; a recycled heap
keeps its settings and a conflicting request is counted by `config_conflicts_total()`); the route cache slot count is
process-wide and the first config materialised wins. The large-cache `decommit_cached_payload` choice is likewise
mandatory per config (no default) and per-heap first-claim-wins; a differing later request increments
`config_conflicts_total()`. An ignored process-wide value (`route_pin_cache_slots`, `huge_page_after_segments`,
`windows_64k_pages_after_segments`) adds one to `AllocStats::process_config_conflicts` each time a heap is set up or
re-claimed with it (not on later calls of the fallback path).

Under `mlockall(MCL_FUTURE)` every mapping is resident at once: address space reserved for later (4 MiB segments,
regions, sidecars) counts in full, and a low `RLIMIT_MEMLOCK` makes reservations fail. Locked pages also cannot be
decommitted (`madvise` answers `EINVAL`), so resident memory does not shrink.

**Reading the settings back.** What a request resolved to is not always what was asked for (the pool is the
minimum of two numbers; values are clamped, rounded or ignored on a recycled heap). With `bench-internals` +
`internals` the effective values are observable through the real `#[global_allocator]`:
`SeferAlloc::dbg_current_pool_cap()` (pool), `dbg_current_depot_overflow()` (depot), `dbg_current_large_cache_budget()`
(large cache) and `RoutePin::dbg_route_pin_cache_slots()` (route cache); `LargeCacheConfig::dbg_resolved_*` resolve a
config without allocating (including `dbg_resolved_decommit_cached_payload()`); `SeferAlloc::dbg_current_large_cache_runtime_config()` exposes the resolved `decommit_cached_payload` (`CachedPayloadDecommit`) field of the bound heap; the resolved `resolved_decommit_cached_payload()` / `dbg_resolved_decommit_cached_payload()` bool maps `Keep` -> `false` and `Release` -> `true`. A benchmark that sweeps a setting must report these read-backs per arm. Without those features, `SeferAlloc::current_retention_limits()` (public, `alloc-decommit`) reports the live Large-cache byte budget and the baseline pool segment cap of the current thread's heap, and `LargeCacheConfig::low_memory(choice)` is a preset that sets both the Large-cache budget and the empty-small-segment pool limits to zero.

**Test-only features.** `numa-aware-mock`, `lazy-commit-fault-injection`
and `page-map-diag` are test fixtures, not part of the public API.

The model is **"allocate fast, release slowly"**: each tick removes a
constant fraction of the current excess, so the cache approaches the
headroom aggressively when far above it and gently when near it —
self-damping, no oscillation. An idle process pays nothing (the tick
is gated by the very next large alloc/free).

Bounded catch-up is the accepted [R34-11 design](perf/R34_11_CATCHUP_DECAY_GATE.md#1-the-fix-code-change).
After a long idle, more than eight due intervals leave debt for later eligible
clock checks: another batch can run without a fresh full interval after the
previous batch. Calls at or below headroom do not advance the timer, so returning
excess can encounter that debt. This is not a per-batch minimum-spacing guarantee.
One call gives back at most about 16 MiB (it stops after the span that crosses that); later eligible calls run the rest of the due steps without reading the clock.


`SeferAlloc::new(choice)` is equivalent to
`SeferAlloc::with_config(LargeCacheConfig::new(choice))`; the `CachedPayloadDecommit`
choice is mandatory (no default; for example `CachedPayloadDecommit::Keep`). Want to set
values from env / CLI / a config file? Read them in your own code and
pass to the builder — the allocator is intentionally agnostic.

Full reference + a worked tokio server example + how to verify the
config is live: **[`docs/INTEGRATION.md`](INTEGRATION.md)**.

| Feature | Pulls in | What it enables | Default | When to use |
|---|---|---|---|---|
| `std` | — | `SyncRegion`, all `std`-gated tiers | **on** | almost always |
| `alloc-core` | `std` | The segment substrate (`AllocCore`) | off | building on `AllocCore` directly |
| `alloc-xthread` | `alloc-core` | Cross-thread publication through pinned route sidecars | off | multi-thread allocator; also pulled in automatically by `alloc-global` (R5-01) |
| `alloc-global` | `alloc-core + alloc-xthread` | The `SeferAlloc` `#[global_allocator]` face | off | process-wide allocator |
| `alloc-decommit` | `alloc-core` | Return empty-segment payload pages to OS + `SegmentTable` slot-recycle | off | long-running / DBMS workloads |
| `numa-aware` | `alloc-core` | NUMA-node stamping + local-node preference (Linux `mbind`, Windows `VirtualAllocExNuma`) | off | multi-socket NUMA hardware |
| `fastbin` | `alloc-global + alloc-xthread` | Per-thread magazine (tcache) fast path — array-based per-class pop/push, the hot path does not touch the block body; own-thread double free is checked only with `misuse-checks` | off (on under `production`) | server-churn / mixed-size multi-threaded workloads |
| **`production`** | `alloc-global + alloc-xthread + alloc-decommit + fastbin + alloc-segment-directory + primordial-lazy-commit + large-cache-adaptive + small-pool-adaptive + compact-segment-prefix + free-lane-own-bank` | Bundle for long-running programs. Explicit `start_maintenance()` is required for autonomous ownerless progress. | off | Long-running services; measure time and peak memory on your own load. |
| `large-cache-adaptive` | `large-cache-extended` | Learns Large-cache retention from reuse; up to 256 total slots within learned target | off (on under `production`) | default long-running bundle; omit `large-cache-adaptive` and `large-cache-extended` for fixed 8-slot behavior |
| `large-cache-idle-release` | `alloc-decommit` | Opt-in owner-idle-release Large-cache mode: `LargeCacheConfig::new(CachedPayloadDecommit::Keep).release_after_idle()` selects `LargeCacheMode::IdleRelease` — on the first eligible Large owner event after a full quiet interval (`decay_interval_ms`, default 1000 ms) release at most one FIFO-oldest cached span as a whole reservation, even at or below the `headroom_bytes` floor (deliberate override). No background thread: an owner that receives no calls releases nothing. Full semantics in the Large-cache axis / P381 section above ("Owner-idle-release mode") | off; **NOT in `production`** or any bundle — `production` implies `large-cache-adaptive`, under which, as under `numa-aware`, the mode resolves to `Lazy`; `--all-features` pulls it; the per-PR check matrix pins the enabled-feature clippy strings `production large-cache-idle-release internals bench-internals` and its `exact-span-large` variant (in these rows `production` compiles the idle runtime out; without `production` it works with `exact-span-large` too) | releasing retained Large spans after idle intervals when RSS matters more than post-idle reuse latency; P422 measured the opt-in pause protocol (instrumented G1 idle judge WITHOUT `#[global_allocator]`, not production): first post-pause 8 MiB operation 0.63–0.98 ms/op vs 0.13–0.14 ms/op same-profile controls, benefit 4–8 MiB usable returned per confirmed idle release and paired whole-operation RSS change −3.80/−7.56/−7.56 MiB (−1.63/−1.71/−1.71%, the RSS change of the whole operation, not released bytes) — see `docs/perf/P422_IDLE_RELEASE_RESULTS.md`; the feature-off zero-Ir proof still requires a real `ghost-zero-cost --require-ir` run that has not happened (see OPEN_ITEMS item 162) |
| `small-pool-adaptive` | `alloc-decommit` | Lets the empty-small-segment pool grow its retention target adaptively, up to a 64 segments / 256 MiB ceiling, when a heap actually empties and regrows segments (task #282); the baseline 4 / 16 MiB config knobs stay unchanged | off (on under `production`) | long-running bundle; workload evidence is G1-shape-specific (see `docs/perf/OPEN_ITEMS.md` item 159) — the mechanism is NOT exercised by G1 `regrow` |
| `alloc-stats` | `alloc-core` | Per-hit **diagnostic** counters: bumps `stats().tcache_hits` (magazine) and `stats().large_cache_hits` (large cache) on each hit. Default OFF and **NOT** in `production` — the per-hit increment is compiled out of the churn/large-cache hot paths, and without it those two `stats()` fields read `0` (all other `stats()` fields are unaffected). The counter storage lives in the shared registry slot, so toggling this never changes layout/ABI. | off | you poll `stats().tcache_hits` / `.large_cache_hits` and want the real hit counts (add alongside `production`) |
| `hardened` | `fastbin` | Opt-in own-thread interior-pointer guard, rejecting non-block starts; detected Small free-list corruption (bad head or continuation, cycle) aborts the process after a stderr line instead of returning null. It does not make duplicate or invalid foreign frees legal; the old X7 ring generation path was removed with the ring. | off | Extra misuse detection, subject to current acceptance gates. |
| `misuse-checks` | — | Checks that reject a contract violation (double free, foreign or interior pointer, a small-block layout of another size class, an old layout larger than the block; a layout that differs only within the class, and the layout of a Large free, are not compared): the per-block state byte, the payload-start and bump bounds, the flush and reclaim guards, the realloc and Large-free address checks. **Needed only when unsafe code can pass such a pointer; safe code cannot.** Without it a release build runs none of them and such a call is undefined behaviour, as the `GlobalAlloc` contract allows (debug builds keep them and abort on a hit). | off in `production`; on in `hardened` | unsafe code, FFI, untrusted pointers |
| `experimental` | `std` + deps | `LockFreeRegion` / `EpochRegion` / `ShardedRegion`: reads take no lock, writers do (legacy/deprecated; kept for backward compat and research baseline) | off | RCU / epoch experiments only |
| `pinning` | `experimental` + `core_affinity` | Thread-per-core pinning with `core_affinity` (`PinnedRunner` is NOT deprecated) | off | `shard == core` workloads |
| `batch-api` | `experimental` + `alloc-core` | Tcache-aware batch alloc/dealloc (`SeferAlloc::alloc_batch`/`dealloc_batch`). **⚠ No semver guarantees** — signature/behavior may change or the feature may be removed in any release while it depends on `experimental` (R12-12) | off | you have measured a real batch-size win for your workload and accept an unstable API |
| `internals` | — | Test/measurement-only access to internal module paths and selected diagnostic methods; does not enable allocator features or change crate-root re-export gates. Separate from `bench-internals`, which gates measurement-only probes. | off (not in `production`) | Internal white-box tests and measurement only; not application API. Everything behind this feature, and every item marked `#[doc(hidden)]`, may change or go in any release, patch releases included. |
| `bench-internals` | — | Test/performance-only diagnostic hooks, including selected unsafe raw-pointer probes; absent from plain `production` library builds. The removed coarse-dirty and ring probes are no longer part of this feature. | off | Internal CI and measurement only; not application API. |
| `default` | `std` | Manifest alias: `default = ["std"]` | **on** (default) | No separate runtime effect beyond `std` itself; disable default features for **Region-only** `no_std` + `alloc` handle-store usage (the `alloc-core` allocator substrate itself requires `std`, so the allocator tiers do not build `no_std`). No platform scope beyond `std`'s. |
| `alloc-segment-directory` | `alloc-core` | Per-class segment directory — a lazily-materialised `class_nonempty` bitmap sidecar that replaces the linear scan over segments in `find_segment_with_free` with a walk over a bounded window of bitmap words (tested several words at a time, candidates re-validated) | off directly; **on under `production`** (since R8-3, task #216); `--all-features` also pulls it | Opens no new `unsafe` seam (reuses the existing `alloc_core::os` aperture); feature-OFF builds remain byte-for-byte semantically identical. Consumer caveat: it is a `production` member, so any `--features production` build pulls it in — build without `production` if you do not want it. |
| `primordial-lazy-commit` | `alloc-core` (+ `aligned-vmem/lazy-commit`) | Lazily commits ONLY the primordial (bootstrap) segment — the measured ~5.1x smaller first-heap commit (`docs/perf/R12_9_PRIMORDIAL_LAZY_COMMIT.md`) | off directly; **on under `production`** since R12-9; `--all-features` also pulls it | Incremental-commit effect is Windows-gated (Unix/miri reserve lazily but commit eagerly — same behaviour, no RSS deferral); overridden by `numa-aware`. The primordial segment is structurally never decommitted, so it avoids the sibling feature's decommit/recommit-cycle cost. |
| `small-segment-lazy-commit` | `alloc-core` (+ `aligned-vmem/lazy-commit`) | Lazily commits ordinary (non-primordial) small segments — reserve + B3 decommit-aware reuse of pooled/decommitted segments | off; **NOT in `production`** — R8-10 (task #223) measured 50–75x more commit/decommit syscalls on empty→pool→reuse→refill cycles; `--all-features` pulls it | Same Windows-gated-effect caveat as `primordial-lazy-commit`; stays opt-in, promotion tracked in `docs/perf/OPEN_ITEMS.md` item 26. |
| `exact-span-large` | `alloc-core` | Sizes the Large/huge dedicated segment to the exact page-rounded request instead of a whole 4 MiB `SEGMENT` multiple (fixes ~15x reservation amplification — e.g. a 260 KiB request paying 4 MiB) | off; experimental, **NOT in `production`**; `--all-features` pulls it | Leaves less OPT-G in-place-grow committed headroom (see `large-reserved-capacity`); cost delta not measured in this README (item 28 CONDITIONAL-GO, not promoted). Portable code path, Windows/Unix. |
| `large-reserved-capacity` | `exact-span-large` (+ `aligned-vmem/lazy-commit`) | Gives a growing Large `realloc` a cheap in-place path via a reserved-but-uncommitted geometric (4x) VA span, committing only the missing tail | off; experimental, **NOT in `production`**; `--all-features` pulls it | Windows-gated EFFECT (incremental commit is Windows-only; Unix/miri commit the whole span eagerly at reserve); overridden by `numa-aware`. Requires `exact-span-large`, whose headroom loss it exists to counteract. |
| `large-cache-extended` | `alloc-decommit` | Widens `AllocCore::large_cache` beyond its fixed 8 base slots via a lazily-materialised 32-slot extension sidecar (40 total) | off directly; **on under `production`** via `large-cache-adaptive`; `--all-features` also pulls it | Materialises only on first overflow of the base 8 slots (zero cost below that); `large_cache_budget_bytes` remains the primary RSS control. Consumer caveat: pulled into any `--features production` build transitively — omit the `large-cache-adaptive`/`large-cache-extended` pair for fixed 8-slot behaviour. |
| `medium-classes` | `alloc-core` | Experimental exact "medium" size classes (256 KiB / 320 KiB / 384 KiB / 512 KiB / 768 KiB / 1 MiB) reusing the small-segment substrate; `SMALL_MAX` rises to 1 MiB (55 classes) | off; experimental, **NOT in `production`**; `--all-features` pulls it | Feature-OFF builds remain byte-for-byte identical; per-size cost not measured in this README (R10-2 gate, not promoted). |
| `aligned-medium-classes` | `alloc-core` | Windows only: the `medium-classes` sizes (256 KiB to 1 MiB) are available to requests with alignment above 16; with alignment at most 16 behavior matches a build without medium classes. No realloc promotion. `medium-classes` wins when both are enabled. Elsewhere selection, layout and allocation paths match feature-off: on Linux the earlier form was slower (`docs/perf/T712_RESULTS.md`). Windows `aligned_64k`: 1.01 of mimalloc pooled against 2.06 without it (`docs/perf/T698_MEDIUM_CLASSES_RESULTS.md`; GO on EPYC 7763 there and on 9V45 in `docs/perf/T707_RESULTS.md`). | off; opt-in, **NOT in `production` or `production-fast`**; included by `production-max`; `--all-features` pulls it | Windows workloads with many large over-aligned blocks; measure your own workload. |
| `page-map-diag` | `alloc-core` | Diagnostic-only per-page class bookkeeping (`PageMap` write sites); the load-bearing test oracle for the §13 dealloc-layout-class regression gates | off; **NOT in `production`**; `--all-features` pulls it | Diagnostic/test-only, not application API. The `PageMap` bytes are unconditional in every build (layout never shifts); with it OFF the carve/reset hot paths save the class read/write and `dbg_page_map_class_for` is not meaningful. |
| `virgin-zero-skip` | `alloc-decommit` | Skips `alloc_zeroed`'s explicit zero pass for genuinely first-touch ("virgin") small-carve blocks, which the OS already zero-fills; reused blocks are always zeroed explicitly as before | off; **NOT in `production`** (promotion is a separate, explicit decision); `--all-features` pulls it | Requires `alloc-decommit`; withheld unconditionally under miri; design-verified CONDITIONAL GO twice — the realised win is not re-measured in this README. |
| `compact-segment-prefix` | `alloc-core` | Opt-in compact ordinary-Small segment prefix: when effective, omits the 256 KiB per-granule `StateByte` region, so the payload starts at the page/header/table minimum (8 KiB) instead of 264 KiB. Effective-layout gate: the feature is accepted under `misuse-checks`, `hardened`, debug assertions, Miri and Kani, but those configurations keep the original full `StateByte` layout (fallback). The actual compact layout requires a release build with none of those exclusions; `--all-features` and the feature-powerset checks compile on the fallback. Part of `production` since task #473: against mimalloc the peak RSS no longer breaches the dual rule (ratio above 1.10 and delta above 64 MiB) in grow64, growmix or regrow (P504 and same-job slots), and no measured scenario is significantly slower with it (same-job slots of 2026-12-15 and 2026-12-16; in several cells the interval includes 1.00 and growmix, regrow and grow1k are faster, see `docs/perf/P504_COMPACT_PREFIX_RESULTS.md`). | off (on under `production`); feature-only in an incompatible profile selects the fallback layout | Ordinary Small segments in release builds; memory footprint of growing heaps |
| `free-lane-own-bank` | `alloc-global + fastbin` | Own-thread small-free fast lane with ONE segment lookup: the lane reads only the own-segment bank (not the memo, then `own_cache`, then the bank) and writes neither the memo nor `own_cache`; the bank is compact, 1024 slots of one pointer (the biased address of the segment's first payload byte) in the same 8 KiB instead of 512 `(key, root)` pairs. Frees the bank cannot answer (two live segments 1024 apart in segment index, Large blocks, foreign pointers) take the unchanged chain. A small block aligned above 16 takes the lane as well (task #723): 114 instead of 132 instructions per allocate and free pair of 64 bytes at alignment 64, alignments up to 16 unchanged, Large pairs 7 to 25 of about 1700 to 2100 more (`docs/perf/T723_RESULTS.md`). In `production` since task #623: time against `production` without it, direct `GlobalAlloc` calls on a static `SeferAlloc`, four hosted machines per system (Linux / Windows): `wild` 0.8883 [0.8556; 0.9222] / 0.9101 [0.9043; 0.9159], `growmix` 0.9036 / 0.9678, `regrow` 0.9743 / 0.9918, `phase` 0.9868 / 0.9838, no scenario with a point above 1.0039, memory the same (`docs/perf/P676_OWN_BANK_PRODUCTION.md`). `hardened` compiles the fast lane out (the compact bank layout stays). | off (on under `production`) | default long-running bundle |
| `bounded-ingress-sweep` | `alloc-global + alloc-xthread + alloc-segment-directory` | Opt-in ordinary-Small discovery visits at most one sidecar slice per scalar allocation or magazine refill: at most 512 bitmap words (32,768 records). A partially drained segment resumes before a new segment is taken; after completion, discovery rotates to another segment. The owner re-arms the notification route once per pass, not on resumed slices. Refusal retries, post-reclamation retries (including moving realloc), rescue and teardown remain exempt and may drain without this limit. With `class-run-records`, the optional eighth fresh pass can copy run records in `note_foreign_drain`; that copy still covers the whole segment and is outside the slice bound. Measured on hosted Linux and Windows with many blocks freed by other threads (`docs/perf/T706_RESULTS.md`): the owner's longest call takes at most 0.36 ms (worst cell median) against up to 49 ms in `production`, and the same calls take 1.3 to 2.7 % longer in total. Inside `production-fast` the longest call of that load takes 0.34 ms on Linux and 0.54 ms on Windows (worst cell median, not a limit) against up to 79 and 106 ms (`docs/perf/T715_RESULTS.md`), and on ordinary loads no cost is visible (`docs/perf/T714_RESULTS.md`, formally undecided). At the end of a thread the postponed work is done at once: after 256 MiB of blocks freed by another thread and one call the exit takes 19.4 ms instead of 2.1 on Linux and 28.1 instead of 8.1 on Windows, while calls and exit together take 0.93 to 1.01 of the time (`docs/perf/T721_RESULTS.md`; five of 28 cells too noisy to exclude a cost of 5 %). | off; **NOT in `production` or `production-fast`**; part of `production-max`; `--all-features` pulls it, but `numa-aware` compiles the sweep out | Workloads where other threads free into many of one thread's segments between two of its allocations; measure your own workload. |
| `dense-large-huge` | `alloc-global`, `alloc-decommit` | A per-heap density gate for Large blocks: each fresh Large block on base pages is checked at the thread's next Large call (`mincore`); after two blocks with at least half their pages resident, the heap's fresh Large mappings are advised `MADV_HUGEPAGE` at any Large size, over the whole usable span; checks (every 64 to 1024 Large allocations) close the gate when most recent ones are sparse. Linux with THP `madvise` and 4 KiB pages only; off under `numa-aware` and under any explicit huge-page setting. See the memory policy. | off; opt-in; part of `production-fast`, not of `production`. Evidence (`docs/perf/P650_DENSE_GATE_RESULTS.md`): dense Large blocks take 0.43 of the time of `production-fast` without it, still about 1.17 times mimalloc, with peak memory 1.12 times mimalloc. Cost on another load: handing 1 MiB blocks to another thread, `production` plus this feature alone takes 0.87 to 0.93 of the time of `production` on AMD processors and 1.13 to 1.74 times on Intel ones when each page gets one write, with about double the peak memory (`docs/perf/T711_RESULTS.md`) | Programs that fill many Large blocks densely; measure time and peak memory yourself. |
| `production-fast` | `production + small-lane-batch + peak-retention + dense-large-huge + windows-64k-pages + class-run-records + large-region + windows-large-spans + windows-large-64k-pages` | Every speedup that costs memory, on top of `production`, behind one switch: the `small-lane-batch` bundle, `peak-retention` (next rows; up to 768 MiB more retained memory per process), on Linux the huge-page gate for densely written Large blocks (`dense-large-huge`) and, on 64-bit Windows, 64 KiB pages from the 33rd small segment on (`windows-64k-pages`), class records per run instead of per block (`class-run-records`, about 5 % less peak memory in `grow64`), shared huge-page regions for dense Large blocks on Linux (`large-region`, mode `Auto`) and, on Windows, smaller Large spans (`windows-large-spans`) and 64 KiB pages for dense Large blocks (`windows-large-64k-pages`). Cost: 35,088 B more metadata per heap slot (without `virgin-zero-skip`; the empty magazines of a new slot are not written), up to eight times as many small blocks cached per thread, and on Windows a doubling `realloc` chain on cold memory about 8 % slower. CPU requirement on x86_64: the small-object paths use `prefetchw` without a CPU check; 64-bit NetBurst processors are not supported. Evidence: single-threaded G1 scenarios on hosted Linux (`docs/perf/P638_G1_PRODUCTION_FAST_CONFIRMATION_RESULTS.md`): time is within 1.10 of mimalloc in 27 of 28 class-scenario cells, with no memory violation; the goal of all 28 is not met because of `wild` on EPYC 9V74 (about 1.11); that series ran before `dense-large-huge` joined. On Windows (`docs/perf/P645_WINDOWS_G1_STANDING_RESULTS.md`) 30 of 35 time cells and all memory cells are met, before `windows-64k-pages` joined. The last three features and the 128-slot magazine joined on 2026-12-24 by owner decision; the whole bundle was then measured against mimalloc on thirty hosts per system (`docs/perf/P668_RESULTS.md`): 31 of 32 cells pass on Linux and 30 of 32 on Windows, with no memory violation; what fails is `wild`, on EPYC 9V74 on both systems (upper bounds 1.105 and 1.103), on EPYC 7763 on Windows (1.13) and over all thirty Windows hosts (1.0941 [1.0824; 1.1060]), so by its own rule that study did not meet the goal on either system. A later change brought `wild` on Windows within 1.10 on every processor class with at least three hosts (`docs/perf/P683_P684_SPLIT.md`). These are single-threaded loads. With four threads `large_dense` loses its lead: 1.15 of mimalloc on Windows and 1.08 on Linux (three hosts each, `docs/perf/P675_THREADS.md`). Under `hardened` the lane and the bundle are compiled out. | off; opt-in | Single-threaded small-object workloads where time matters more than memory; verify your own workload. |
| `production-max` | `production-fast + bounded-ingress-sweep + large-realloc-growth-room + aligned-medium-classes` | `production-fast` plus the three later speedups, for programs that already accept the memory cost of `production-fast` and match at least one of these loads. (1) Other threads free many blocks of a thread, and one slow call matters (Linux and Windows): `bounded-ingress-sweep` splits that work over several calls: the longest call takes 0.340 ms on Linux and 0.538 ms on Windows (worst cell median, not a limit) against up to 79 and 106 ms in `production-fast` (`docs/perf/T715_RESULTS.md`). (2) Buffers that grow by doubling past the Large limit (Linux only): `large-realloc-growth-room` reserves room for the next doubling, so the chain takes 0.021 (warm) and 0.156 (cold) of the time in `production-fast` (`docs/perf/T716_RESULTS.md`). (3) Many blocks of 256 KiB to 1 MiB with an alignment above 16 (Windows only): `aligned-medium-classes` places several of them in one segment, and `aligned_64k` takes 0.48 of the time in `production-fast` (`docs/perf/T712_RESULTS.md`). Measured as a whole against `production-fast` (`docs/perf/T717_RESULTS.md`, forty hosts per system, single-threaded loads and blocks exchanged between threads): the gains of (2) and (3) stay, `vecgrow` on Linux takes 0.643 of the time, and no scenario is slower by more than 1 % pooled; memory peaks are the same or lower, up to 0.7 MiB. Two costs: the end of a thread takes longer with (1), 19.4 ms instead of 2.1 on Linux after 256 MiB of blocks freed by another thread (`docs/perf/T721_RESULTS.md`), and Large blocks written after buffers grown with (2) took 1.069 of the time (`docs/perf/T724_RESULTS.md`). `hardened` keeps all three but turns off the fast lane and the Large regions of `production-fast`; `numa-aware` turns off the first two; `medium-classes` replaces the third. The rows of the features give the details. | off; opt-in | Programs with one of the three loads; measure time and peak memory yourself. |
| `large-region` | `dense-large-huge + peak-retention` | Mode `Auto` on Linux: dense Large blocks (`large_dense`) take 0.8853 of the time of `production-fast` and are level with mimalloc (1.0044 [0.9897; 1.0193]), with a peak of 0.928 of it; the G1 scenarios are unchanged (`docs/perf/P654_T3_RESULTS.md`; it joined `production-fast` as an owner exception: level, not proven faster). Mode `Always` is not measured. Shared huge-page regions for Large blocks (`LargeCacheConfig::large_region`). A heap places Large blocks up to `max_block_bytes` (alignment at most 4096) as runs of 64 KiB slots inside mappings advised `MADV_HUGEPAGE`. Mode `Auto`, the default, does so only while the heap's density gate (the one of `dense-large-huge`) is open: it opens after two densely written blocks, checks now and then, and closes when most recent checks are sparse, after which free region memory is returned; a program that writes its blocks sparsely creates no region and keeps its Large cache. `Auto` needs THP `madvise` and no explicit huge-page, budget or pool setting. Mode `Always` skips the gate; `Off` disables. `realloc` of a run always moves and `alloc_zeroed` always zeroes it. 64-bit Linux with 4 KiB pages only; off under `hardened` and `numa-aware` (`docs/perf/P654_LARGE_REGION_PRODUCT_DESIGN.md`). It also turns on the two features it implies. | off; part of `production-fast`, **NOT in `production`** | Programs that fill many Large blocks densely; measure time and peak memory yourself. |
| `small-lane-batch` | `free-lane-own-bank` | Opt-in bundle of three small-object changes on top of `free-lane-own-bank` (in `production`): (1) the per-class magazine holds 128 blocks instead of 16 for 16..144 B and 64 up to 1024 B (larger classes stay at 16), a depot exchange moves 64, a full 128-slot magazine parks its oldest 64 and keeps the newest (`docs/perf/P662_RESULTS.md`), and the depot shrinks to one floor magazine for 16..144 B and none above; (2) a magazine flush that links 4 or more same-segment blocks which are not one contiguous run writes grouped free-list links (the group head names up to 7 following blocks in its own free body), so a refill reads a group with one link load and prefetches its blocks; a contiguous run, ascending or descending, keeps ordinary links; (3) each small magazine issue write-prefetches the first line of the next block (`prefetchw` on x86_64, `prfm pstl1keep` on aarch64). The magazine depths of all classes sit in one array, the top blocks in a second, from which a magazine hit takes its block (`docs/perf/P685_HEADS_PRICE.md`: faster on `wild` and `phase`, about 1 % slower on `grow64`), and the slot stacks in a third (1024-byte stride). A growing `realloc` whose destination class has an empty magazine refills it with one block instead of the class depth, so the grown size's class stays un-warmed (a later same-class `alloc` pays one magazine miss; task #692, `docs/perf/P692_REALLOC_LANE_BATCH.md`). CPU requirement on x86_64: there is no run-time check, and 64-bit NetBurst processors (Pentium 4 / Xeon, family 15) raise an illegal-instruction fault on `prefetchw`; do not enable the bundle for them (processors without the `PREFETCHW` flag that are newer than NetBurst execute it as a no-op). The group links also weaken one check: without the bundle a free-list link that is not a multiple of 16 aborts the process, with it a use-after-free write that adds 1 to 7 to the first word of a freed block is read as a group size and can go unnoticed. Cost: without `virgin-zero-skip`, `HeapCore` grows by 44,304 B and the depot in the same registry slot shrinks by 9,216 B, so a slot grows by 35,088 B net (the heap is built in place, not on the stack; a new slot does not write its empty magazines, the fallback heap is written whole), and a thread can cache up to eight times as many small blocks. Evidence: as part of `production-fast` (row above); each part alone only in throwaway prototype builds, always together with `free-lane-own-bank` (`docs/perf/P630_ALLOCATION_LEVERS_RESULTS.md`). | off; **NOT in `production`**; `--all-features` pulls it, but `hardened` removes the whole bundle there | Not promoted; verify your own workload before enabling. |
| `windows-64k-pages` | `alloc-core` | 64-bit Windows only: an ordinary small segment (not the primordial one, not Large spans or sidecars), from the 33rd one the process reserves on (`LargeCacheConfig::windows_64k_pages_after_segments`), is reserved and committed with 64 KiB pages (`VirtualAlloc2`, `MEM_64K_PAGES`, resolved at run time; absent before Windows 10 1803). A refusal for lack of memory or address space affects only that request; any other refusal switches it off for the process. A refused segment takes today's path. No effect with `numa-aware` or `small-segment-lazy-commit`. Cost: touching one byte of such a segment brings in 64 KiB instead of 4 KiB (up to 16 times the working set for blocks that are allocated and only partly written; at most the carved part of the segment). Commit charge is unchanged. On six Windows hosts (`docs/perf/P653_WINDOWS_PAIRS_RESULTS.md`, part C) the growth scenarios take 0.58 to 0.86 of the previous time; `phase` keeps 236 instead of 180 MiB resident. | off; part of `production-fast`, **NOT in `production`**; `--all-features` pulls it, but the call site is compiled out there | Measure your own workload, peak working set included, before enabling. |
| `windows-large-spans` | `alloc-core` | Windows only: a Large span is the request rounded up to an eighth of its power of two (at least 64 KiB, never above the 4 MiB rounding) instead of whole 4 MiB segments, with room for twice the size when a `realloc` moves into it. Peak commit of sparse Large loads falls to about that of mimalloc; a doubling `realloc` chain on cold memory is about 9 % slower (`docs/perf/P652_WINDOWS_LARGE_SPANS_RESULTS.md`; it joined `production-fast` as an owner exception to that bound). No effect on other targets or with `exact-span-large`. | off; part of `production-fast`, **NOT in `production`** | Programs on Windows with many sparse Large blocks, where promised memory matters. |
| `windows-large-64k-pages` | `windows-64k-pages + dense-large-huge` | Together with `windows-large-spans`, dense Large blocks (`large_dense`) take 0.7531 of the time of mimalloc with a peak of 1.0043 of it, and the other scenarios are unchanged; alone 0.8465, with a peak 0.25 % above the base (`docs/perf/P663_RESULTS.md`). 64-bit Windows: behind the per-heap density gate of `dense-large-huge`, fresh Large mappings are reserved with 64 KiB pages (`VirtualAlloc2`, `MEM_64K_PAGES`). The gate reads residency with `K32QueryWorkingSetEx`, one call for a clearly sparse block; its checks stay on 4 KiB pages. Blocks from the Large cache keep the pages they have. A refusal falls back silently. No effect elsewhere, with `numa-aware`, with `large-reserved-capacity`, or on spans that are not a multiple of 64 KiB (`exact-span-large`). Cost: up to 16 times the resident memory for a sparsely touched block of such a mapping (`docs/perf/P663_WINDOWS_LARGE_64K_DESIGN.md`). | off; part of `production-fast`, **NOT in `production`** | Programs on Windows that fill many Large blocks densely; measure time and peak memory yourself. |
| `peak-retention` | `small-pool-adaptive + large-cache-adaptive` | Part of `production-fast`. A heap keeps freed small segments and Large spans up to its own recent peak instead of returning them at the `production` limits (64 pooled segments; 256 MiB plus learned extra of cached Large bytes). Everything above those limits is charged to one process-wide budget, 768 MiB unless `peak_retention_bytes` says otherwise (steps of 32 MiB), and returned by the decay ticks, up to 128 MiB per interval from each of the pool and the Large cache. Off for a config with any explicit `budget_bytes` or small-pool knob, a headroom below 256 MiB, or `CachedPayloadDecommit::Release`. Cost: up to that budget (default 768 MiB) more retained memory per process. Most of the expected gain is a delayed return of memory, which mimalloc does too. Evidence: only as part of `production-fast` (row above), single-threaded on Linux; not measured alone (`docs/perf/P637_PEAK_RETENTION_DESIGN.md`). | off; **NOT in `production`** | Verify your own workload and memory budget. |
| `large-realloc-growth-room` | `alloc-core` | Linux only, on top of `production`: a growing `realloc` that moves into Large reserves at the destination the next doubling of the requested size including the header, so the final leg of a doubling chain (2 -> 4 MiB) no longer moves. Cache-first: a destination served from a cached span takes today's move path unchanged; a refused growth reservation retries the ordinary reservation and takes today's path. Qualified only when the allocation is aligned below `SEGMENT` (4 MiB), in the non-NUMA arm, `large-reserved-capacity` is off, and the Linux THP policy is the default (no runtime publication, no nondefault tuple); under any other policy the ordinary reservation is used. The reserved room is at least one 4 MiB segment payload; The ordinary prefix receives the same advice as before. No advice is issued on the extra tail or on in-place growth. Preregistered rules and activation-counter deltas in `docs/perf/T701_PREREG.md`. Inside `production-fast` the chain takes 0.021 (warm) and 0.156 (cold) of the time without it, other scenarios are unchanged (`docs/perf/T716_RESULTS.md`, formally undecided). Large blocks written after such buffers took 1.069 [1.023; 1.117] of the time in `production-fast`, and a buffer that stops growing can hold twice the address space (`docs/perf/T724_RESULTS.md`). | off; **NOT in `production` or `production-fast`**; included by `production-max`; `realloc_x2_warm` 0.050 of mimalloc pooled, no cost seen on `realloc_x1p25` (`docs/perf/T713_RESULTS.md`) (`docs/perf/T701_RESULTS.md`; GO on EPYC 7763 there and on 9V74 in `docs/perf/T707_RESULTS.md`) | Programs with doubling growth chains (`vecgrow`-like); measure time and peak memory yourself before enabling. |
| `class-run-records` | `alloc-global` | The class of carved blocks below 1 KiB is recorded per run (up to two run descriptors per 4 KiB page) instead of one byte per block; a third run in a page uses the byte record. Accepts and rejects the same frees. A segment that keeps receiving frees from other threads gets the byte records too and then saves no memory. Cost: the sidecar span of a 4 MiB segment grows from 52 to 60 KiB; two-thread and four-thread exchange loads are up to 1.6 % slower. Evidence (`docs/perf/P647_CLASS_RUN_RECORDS_GATE_RESULTS.md`, 30 Linux hosts): `grow64` 0.968 of the time and 64 MiB less peak, `growmix` 0.974, `regrow` 0.980. | off; part of `production-fast`, **NOT in `production`** | Programs with many small blocks; verify your own workload. |
| `numa-aware-mock` | `numa-aware` | TEST-ONLY marker/gate for the NUMA mock integration tests; the mock backend itself is activated only by the build-time `RUSTFLAGS="--cfg numa_shim_mock"` flag, never by a Cargo feature | off; **NOT in `production`**; `--all-features` pulling it is harmless (it does not activate the mock) | Test-only, not application API; under plain `--all-features` (no cfg) the mock-using test files skip cleanly. |
| `lazy-commit-fault-injection` | `primordial-lazy-commit` + `small-segment-lazy-commit` + `aligned-vmem/fault-injection` | TEST-ONLY fixture: the ONLY manifest edge compiling aligned-vmem's commit fault-injection hooks, armed by the R7-B2/B4 grow-on-carve rollback tests to force a REAL commit to fail at an exact point in a live allocation sequence | off; only `--all-features` and fault-arming test configurations enable it — no production or opt-in bundle turns it on | Not application API. Cost caveat even when nothing is armed: one uncontended mutex acquire per commit; `production` deliberately never compiles the hook (`tests/release_graph_no_fault_injection.rs` asserts the split). |

**Feature-inventory note (docs-only audit, task #355).** The root
`Cargo.toml` `[features]` section defines **46 keys, including
`default`**, and the table above has **46 Cargo-feature rows, including the
`default` alias** — **0 row-less matrix keys**; every
manifest key appears exactly once. Parameter rows in the larger feature
section are not Cargo features. Categories: `default` is the
default-on alias (`["std"]`); **`production`** bundles ten
features (the three bundles are pinned by `tests/no_stale_doc_references.rs`);
**consumer-relevant opt-in** features
(`alloc-core`, `alloc-xthread`, `alloc-global`, `alloc-decommit`,
`alloc-segment-directory`, `fastbin`, `primordial-lazy-commit`,
`large-cache-extended`, `large-cache-adaptive`, `large-cache-idle-release`, `small-pool-adaptive`,
`numa-aware`, `hardened`, `misuse-checks`, `alloc-stats`,
`experimental`, `pinning`, `batch-api`, the lazy-commit variants and the
Large-span sizing pair) each carry a row stating meaning, default /
`production` / `--all-features` status and their cost or platform
caveats (several are Windows-gated-effect or unmeasured — stated per
row); the free-lane feature
`free-lane-own-bank` (in `production`), the opt-in `small-lane-batch` bundle built on it, the opt-in `bounded-ingress-sweep` (task #704: one sidecar slice—up to 512 bitmap words / 32,768 records—per ordinary Small discovery call or refill; resumes partial segments, rotates after completion, and arms only on fresh discovery; refusal, post-reclamation, rescue and teardown paths are exempt), the opt-in `large-region`, `peak-retention`, `windows-64k-pages`, `windows-large-spans`, `windows-large-64k-pages`, `class-run-records` and `dense-large-huge` rows, and `production-fast` (= `production` + `small-lane-batch` + `peak-retention` + `dense-large-huge` + `windows-64k-pages` + `class-run-records` + `large-region` + `windows-large-spans` + `windows-large-64k-pages`) and `production-max` (= `production-fast` + `bounded-ingress-sweep` + `large-realloc-growth-room` + `aligned-medium-classes`); **internal/diagnostic** features (`internals`, `bench-internals`,
`page-map-diag`) and **test-only** features (`numa-aware-mock`,
`lazy-commit-fault-injection`) are gated rows explicitly marked not
application API. `--all-features` pulls every opt-in key, as intended
for the all-combinations build tier. The default is `std`; the exact
`production` list is
`alloc-global + alloc-xthread + alloc-decommit + fastbin +
alloc-segment-directory + primordial-lazy-commit + large-cache-adaptive +
small-pool-adaptive + compact-segment-prefix + free-lane-own-bank` (ten features, no diagnostics — `alloc-stats`,
`internals`, `bench-internals` are deliberately excluded). The manifest is
the source of truth; a full per-feature audit (each of the 46 keys with
its README coverage status) lives in
[`docs/USER_FLAGS_AUDIT.md`](USER_FLAGS_AUDIT.md).
[Code-derived: `Cargo.toml` `[features]` — 46 keys counted (45 before task #716 added `production-max`; 43 before task #704 added `bounded-ingress-sweep`; 33 before task #391 added `large-cache-idle-release`, 34 before task #444 added `compact-segment-prefix`; `free-lane-own-bank`, `small-lane-batch`, `production-fast`, `peak-retention`, `windows-64k-pages`, `windows-large-spans`, `class-run-records`, `dense-large-huge`, `large-region` and `windows-large-64k-pages` came later; task #636 removed three); the README matrix carries a row per key, matching the manifest one-for-one]

**NUMA policy — eager reservation, no forced Small rescue.** `numa-aware`
selects eager reservation for both primordial and ordinary Small segments,
overriding `primordial-lazy-commit` and `small-segment-lazy-commit` without a
compile error or runtime diagnostic. Ordinary Small segments use
`numa::reserve_aligned_on_node` in
`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs`; the primordial segment
uses the plain eager reservation in `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/bootstrap.rs`.
NUMA Large reservations also omit extra reserved-capacity growth headroom.
The forced Small directory-rescue path is excluded under `numa-aware`, even
though the segment directory supports NUMA-aware lookup. These are existing
allocation-policy choices, not measured RSS or latency results.
`small-segment-lazy-commit` remains opt-in, outside `production`; its promotion
status is tracked in `docs/perf/OPEN_ITEMS.md` item 26.

`production` is the right starting point for almost any multi-thread or
async use of `SeferAlloc`. Without `alloc-decommit`, unregister /
free-list still runs unconditionally (freed large-segment slots recycle
normally), but empty small segments are pinned — their slots cannot be
recycled until they are decommitted; a long-running tokio server with
many small-segment carve/decay cycles will eventually hit the
`MAX_SEGMENTS` cap (see `## Honest limitations`).
For `no_std` use, disable the default features: only the handle containers work there.

### Tuning the large-segment cache (`alloc-decommit`)

The `alloc-decommit` feature carries a per-thread large-segment free-cache.
Configuration is via the `LargeCacheConfig` const builder — all knobs are
set at compile time in a `static` initialiser; no environment reads, no
runtime parse errors.

| Builder method | Default | Meaning |
|---|---|---|
| `budget_bytes(n)` | `None` | Per-shard ceiling on total cached bytes. `0` = cache disabled (every span released to the OS immediately). With the `production` default (adaptive retention), unset means no hard byte admission limit: extension slots grow only under the learned target; without adaptive retention but with `large-cache-extended`, unset resolves to the 256 MiB default, and with neither feature it is unbounded. An explicit `.budget_bytes(n)` always wins as a hard cap. |
| `decay_rate_percent(n)` | `10` (10 %/tick) | Integer percent of `excess = cached − decay target` to release back to the OS per tick; the target is the headroom floor plus learned adaptive extra when adaptive retention is active; after a quiet interval adaptive retention releases at least 75 %. Range `[1, 100]`, clamped. |
| `decay_interval_ms(n)` | `1000` (1 s) | Monotonic elapsed-time period for due steps, not minimum spacing between batches. A clock check processes up to eight due intervals and advances the timer by `due × interval`; excess debt remains for later invocations. See the bounded catch-up policy in [Parameters](#parameters). Idle processes pay nothing. A zero interval's "one step per eligible event" meaning applies to `Lazy` only; under `IdleRelease` an explicit zero resolves to the default interval at config resolution (see [Owner-idle-release mode](#owner-idle-release-mode-opt-in-task-391-large-cache-idle-release)). |
| `headroom_bytes(n)` | `256 MiB` | Floor of the decay target; below it, decay is a no-op (anti-thrashing pad). |
| `mode(m)` | `LargeCacheMode::Lazy` | `LargeCacheMode::Lazy` is the default. `LargeCacheMode::IdleRelease` is available **only** with the `large-cache-idle-release` feature (default off, NOT in `production`) and resolves to `Lazy` under `large-cache-adaptive` or `numa-aware` — see [Owner-idle-release mode](#owner-idle-release-mode-opt-in-task-391-large-cache-idle-release) above. The enum is `#[non_exhaustive]` (future modes may be added as non-breaking variants). Implemented today: `Lazy` (default) and the feature-gated `IdleRelease`. |

The model is "**allocate fast, release slowly**": on a large `free`, the
span is admitted to the cache (subject to budget); subsequent eligible large
ops trigger clock checks and bounded catch-up as described above. Each due step
computes the excess over the decay target — the headroom floor plus the learned
adaptive extra when adaptive retention is active (`production` default) — and
applies the chosen decay rate to that excess (at least 75 % after a quiet
interval under adaptive retention). The learned extra is bounded by
the recent peak of live Large bytes, so quiet intervals release learned
retention first. No step runs before its interval is due, but several steps can
run in one invocation.
To bound cached Large blocks (containers, mobile), add `.budget_bytes(n)` to
your config. The budget is per heap, that is per thread, and it is not a process
RSS ceiling: divide the memory you can give to the cache by the number of
threads that use Large blocks.

### Decommitting cached Large payloads (`decommit_cached_payload`, mandatory `CachedPayloadDecommit` choice)

The cached-payload decommit policy is a **mandatory explicit choice** with **no default** anywhere: every constructor (`LargeCacheConfig::new(choice)`, `large_dense(choice)`, `for_profile(profile, choice)`, `Profile::to_config(choice)`, `SeferAlloc::new(choice)`, `SeferAlloc::with_profile(profile, choice)`, `AllocCore::new(choice)`, `AllocCore::new_with_owner(owner, choice)`, `HeapRegistry::claim_lease(choice)` / `dbg_claim_lease(choice)`) requires a `CachedPayloadDecommit` (`Keep` or `Release`). `Keep` is the former `false` (the cached payload stays committed — the measured branch, reproducing the previous default behavior byte-for-byte); `Release` is the former `true` (both Large-cache deposit sites decommit the freed payload while KEEPING the cache slot, its VA reservation and its byte accounting). The `LargeCacheConfig` field `decommit_cached_payload` has type `CachedPayloadDecommit`; there is no setter, only the constructor argument. A hit still returns the non-fresh signal so `alloc_zeroed` keeps its explicit zeroing. On Linux/Android the payload re-faults lazily as zero pages; on Windows the hit path recommits the payload range before any header or payload write, and a refused recommit releases the reservation and falls back to a fresh mapping or null. The Darwin family, the four BSDs, miri and the `aligned_vmem_mock` backend are documented no-ops (the compile-time query `Reservation::decommit_reclaims_and_zeroes()` is `false`, so no call is made). `budget_bytes`, `headroom_bytes`, decay and `IdleRelease` are unchanged; THP advice is fresh-only, so a decommitted reuse is THP-cold and the advised-byte ledger is not RSS; realloc move destinations and Small-to-Large promotions use the same hit path. The choice is per-heap first-claim-wins: a conflicting later request keeps the old value and increments `config_conflicts_total()` (not the THP tuple counter). Readback: `LargeCacheConfig::resolved_decommit_cached_payload()` (`Keep` -> `false`, `Release` -> `true`), `dbg_resolved_decommit_cached_payload()` (`internals`), and `LargeCacheRuntimeConfig::decommit_cached_payload` (the resolved `CachedPayloadDecommit` choice) via `SeferAlloc::dbg_current_large_cache_runtime_config()` (`bench-internals` + `internals`).

When to choose `Release`: an RSS-sensitive workload whose peak is dominated by cached Large payload that is not reused soon. P613 measured a cache-off boundary ceiling of `large` −72.80 % (−382.9 MiB), `wild` −19.26 % (−22.2 MiB), and `phase` −1.99 % (below the 10 % bar) — one host, and cache-off also destroys slot reuse, so the flag win is strictly bounded by these. When to choose `Keep`: RSS-insensitive latency-critical Large churn, Windows-heavy workloads where the per-hit recommit price is expected to dominate, and THP-dense reuse. The P619 measurement slot returned verdict D in all three runs, and the P619 staged default-flip plan is **superseded by the owner decision 2026-12-21 (task #544 / P623)**: there is no `DEFAULT_DECOMMIT_CACHED_PAYLOAD` and no default to flip; the flag is an explicit per-config `CachedPayloadDecommit` choice. The P613 cache-off informational time columns were 1.9570 [1.9168, 1.9980] vs mimalloc in `large` and 1.3836 [1.3547, 1.4131] in `wild` (upper bounds of the cache-off cost, not a flag cost estimate).

| Platform | Deposit | Hit |
|---|---|---|
| Linux / Android | `madvise(MADV_DONTNEED)`; pages return to the OS, mapping stays valid | No extra call; touched pages re-fault as zero pages |
| Windows | `VirtualFree(MEM_DECOMMIT)`; payload unmapped | `VirtualAlloc(MEM_COMMIT)` recommit over the payload before writes; refusal releases the slot and falls back to a fresh mapping or null |
| Darwin / BSD / miri / `aligned_vmem_mock` | No call (documented no-op; pages stay committed) | No extra call |

### Tuning the small-segment pool (`alloc-decommit`)

The `alloc-decommit` feature also carries the **empty-small-segment
hysteresis pool** (Mechanism 2): when a small segment empties, the
allocator MAY retain it — still registered in the segment table, pages
still committed, per-class free lists still populated. **The pool is a
same-class free-list reserve, not a carve reserve:** reuse happens when a
later allocation of a class the segment already held free blocks for scans
registered segments (`find_segment_with_free`) and finds them there —
no OS syscall, no metadata re-init, no page fault for that reuse.
`reserve_small_segment` (the path taken when no registered segment —
pooled included — has a free block of the requested class) always performs
a genuine fresh OS reservation; a pooled segment is never popped as a
carve target for a class it has no free blocks for. A workload that
switches size classes right after a segment empties therefore gets no
benefit from that pooled segment: it sits fully committed, contributing to
RSS, until a same-class allocation reuses it, the hysteresis decay drains
it, or an explicit drain releases it. Its default
(`SmallSegmentPoolConfig::DEFAULT` = `pool_segments=4,
pool_byte_cap=16 MiB`) is deliberately **RSS-conservative** — it caps
both how many empty segments are retained (4) and how much committed
RSS the pool holds (16 MiB). Under `production`'s `small-pool-adaptive`
feature (task #282) the pool's retention *target* may additionally grow
adaptively, up to a 64 segments / 256 MiB ceiling, when a heap actually
empties and regrows segments; the baseline knobs above are unchanged, but
**an explicit `.pool_segments(n)` / `.pool_byte_cap(n)` does NOT bound
the adaptive ceiling**: it sets the floor of the target. That many empty segments
stay eligible right after a decay step too, where the default falls back to one;
an unset ceiling below the baseline rises to it. To cap the
adaptive retention, also set `.adaptive_pool_segments(...)` and/or
`.adaptive_pool_byte_cap(...)` (defaults 64 segments / 256 MiB when
unset; explicit values, including `Some(0)`, are honoured verbatim).
Setting either baseline knob to `0` disables the
pool entirely (immediate release of every empty small segment, adaptively
included).
Raising these knobs therefore only helps a **same-class** working-set
that churns allocations across a segment boundary (allocate N, free N,
reallocate N, ...); it does not accelerate a class-switching or
producer→consumer handoff workload — carving a pooled segment as a fresh
target for a different class is not implemented.

For latency-sensitive workloads that churn allocations across a segment
boundary, raise BOTH knobs together via `SmallSegmentPoolConfig`,
composed into `LargeCacheConfig`:

```rust
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, LargeCacheConfig, SmallSegmentPoolConfig};

const POOL: SmallSegmentPoolConfig = SmallSegmentPoolConfig::new()
    .pool_segments(8)
    .pool_byte_cap(32 * 1024 * 1024);

const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep).pool(POOL);

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);
```

Under `production`'s `small-pool-adaptive`, the baseline knobs above do
NOT bound the adaptive retention ceiling: to also cap the adaptive
target, chain `.adaptive_pool_segments(...)` / `.adaptive_pool_byte_cap(...)`
onto the same `SmallSegmentPoolConfig` (unset adaptive fields resolve to
64 segments / 256 MiB; explicit values, including `Some(0)`, are honoured
verbatim; setting a baseline knob to `0` disables the pool adaptively too).

**Measured benefit** (stated narrowly — do not generalize beyond the
shape that was measured): on the 1024-byte allocate/free
churn-with-teardown workload at batch size 120, the paired
`(8, 32 MiB)` config ran with **~22 % lower elapsed time** and
**9 → 0 decommit syscalls per run** versus the `(4, 16 MiB)` default,
measured natively on Windows on a single host (paired t = 8.114,
sign test 19/20). See
[`docs/perf/R27_4_REAL_DEFAULT_AB_GATE.md`](perf/R27_4_REAL_DEFAULT_AB_GATE.md).
This is a workload-shape-specific result, not a general
"sefer-alloc is 22 % faster" claim.

**Cost — given equal prominence to the benefit:** the paired config
retains **~+8 MiB of committed RSS per materialised heap** versus the
`4 / 16 MiB` default (scaling linearly to **~+255 MiB across 32
heaps**), and this retained memory does **NOT** decay during pure idle
time in that historical measurement — small-pool decay was event-driven.
The current explicitly started maintenance worker may perform a later cold
trim after owner exit; no new RSS retention measurement is claimed here.
Without successful startup, retention persists until further allocation
pressure, explicit trim or thread exit. See
[`docs/perf/R27_3_POOL_RETENTION_GATE.md`](perf/R27_3_POOL_RETENTION_GATE.md).

**Trap — both knobs must move together.** The effective runtime BASELINE cap is
`min(pool_segments, pool_byte_cap / SEGMENT)` where `SEGMENT` = 4 MiB
(under `production`'s `small-pool-adaptive` the adaptive retention target
is additionally governed by the independent `adaptive_pool_*` knobs — see
the note above; these baseline knobs do not bound it).
With the default `pool_byte_cap = 16 MiB`, `pool_byte_cap / SEGMENT`
already equals 4, so a lone `.pool_segments(8)` (without also raising
`.pool_byte_cap(...)`) resolves to `min(8, 4) = 4` — a **silent no-op**
that changes nothing observable. Both knobs must be raised together, as
in the recipe above. This exact trap is encoded as a CI guard:
`tests/small_segment_pool.rs::paired_knob_promotion_is_not_a_noop`.

**Sizing the pool — what a segment of pool costs and when it pays (measured, CF-1).**
Each retained segment is 4 MiB of committed memory **per heap** (per thread that owns a heap), and it stays committed after
the burst that filled it. The pool does not change the peak: in seven fill-then-free shapes (1 GiB growth in 64 B and 1 KiB
blocks, mixed growth, regrow, large spans, a seeded random mix, phases; a static `SeferAlloc` instance called through `GlobalAlloc` shims with the system allocator as the process's own, one process per run)
the peak RSS was the same at every pool size (six shapes; the seventh moved by 1–2 %), and the memory left in the process after the run grew by about 4 MiB per pool
segment:

| `pool_segments` (with `pool_byte_cap` = N × 4 MiB) | 0 | 4 (default) | 8 | 16 | 32 | 64 | 1024 |
|---|---:|---:|---:|---:|---:|---:|---:|
| RSS left after growing 1 GiB in 64 B blocks and freeing it (Windows, MiB; mimalloc leaves 1031) | 12 | 29 | 46 | 80 | 149 | 285 | 1172 |
| segments released to the OS during that run (of 274 reserved) | 272 | 268 | 264 | 256 | 240 | 208 | 0 |

What the extra memory buys depends on the workload shape. The pool serves a reuse only when the program **refills what it
emptied** (allocate N, free N, allocate N again in the same size class). In the seven shapes above the pool served at most 13
reservations of 1086–1099 (phase scenario) and none in the other six, so no size from 8 to 64 was distinguishable from the
default in time on Linux or on Windows; the one clear time gain was pool 1024 on Windows (growth in 1 KiB blocks 0.757 of the
default's time, range 0.70–0.84 over 7 repetitions; regrow 0.794), which retains the whole burst — it is the "keep every empty
segment" policy, not a size to adopt blindly. A churn shape that does cross a segment boundary repeatedly (1 KiB batches with
teardown) gained 22 % at 8 segments (see above). **Rule of thumb:** keep the default; raise `pool_segments` and
`pool_byte_cap` together to the number of segments your steady state empties and refills in one cycle (the working set of the
cycle divided by 4 MiB), accept N × 4 MiB × (number of heaps) of retained memory, and verify the change on your own workload.
Read the resolved value back with `SeferAlloc::dbg_current_pool_cap()` (`bench-internals`) when you measure.

**How much is retained, and for how long.** Without `small-pool-adaptive`, the cap of one heap is `min(pool_segments, pool_byte_cap / 4 MiB)` segments, so the
most a heap keeps is that many times 4 MiB; under `production`'s `small-pool-adaptive` the adaptive target can rise beyond that, bounded by the `adaptive_pool_*` knobs (64 segments / 256 MiB by default). The baseline total is that figure times the number of heaps (threads) that ever filled
their pool. Retention is temporary, not permanent: a pooled segment is released one at a time, oldest first, whenever the
owning thread reaches a cold path (a small-segment reserve miss, or a large alloc, free or reclaim) at least one decay interval
(`decay_interval_ms`, default 1000 ms) after the previous release. The release is driven by the thread's own operations: a
thread that performs no allocator operation at all after its burst never drains its pool, and the memory it holds stays until
its heap performs a cold-path operation again (the first such call only starts the timer). Emptying a pool of N segments takes
at least N decay intervals and at least N cold-path operations.
Full tables, both systems, the mechanism counters and the reproduction commands:
[`docs/perf/CF1_POOL_SEGMENTS.md`](perf/CF1_POOL_SEGMENTS.md).

### Depot overflow budget (`fastbin` + `alloc-decommit`)

Every thread heap keeps a magazine of up to 16 free blocks per small size
class. When a free finds the magazine full, the full magazine is parked in
the heap's **depot** and the freed block starts a new one; when an
allocation finds the magazine empty, a parked magazine is reloaded whole.
Neither direction touches the segment free lists or the freed blocks'
bodies (only the per-block state byte changes), which is why a parked
round-trip is much cheaper than flushing blocks back to their segments and
draining them again.

The depot has two parts:

- **The floor** — a fixed number of magazines per class (8 for the six
  smallest classes, then 7, 1, and 2 for 240..1024 B), 241,408 B of parked
  blocks per heap at most. Always on with `fastbin`.
- **The overflow** — magazines parked above the floor, bounded by
  `LargeCacheConfig::depot_budget_bytes` (bytes of parked blocks, shared by
  all classes of the heap). Default **1 MiB**.

What the setting changes:

| Setting | Effect |
|---|---|
| `0` | No overflow: a free burst beyond the floor flushes whole magazines to their segments, as before this setting existed. |
| `1 MiB` (default) | A burst of up to ~1 MiB of small blocks per thread (on top of the floor) is parked and reissued without segment traffic. |
| larger | Larger bursts stay parked; the per-thread retention grows by the same amount (see below). |

How it behaves:

- **Per heap, not per process.** Each thread's heap has its own budget;
  with T threads the overflow can hold up to T × budget.
- **First claim wins.** The budget is fixed when a thread's heap is first
  created; a recycled heap keeps the budget it was created with and a
  conflicting request is counted by `config_conflicts_total` (same rule as
  the other `LargeCacheConfig` knobs).
- **No fairness between classes.** Whichever classes park first use the
  budget; a class whose ring is full, or that finds the budget used up,
  flushes as with `0`.
- **Floor first.** Parks fill the floor before the overflow and reloads
  empty the floor first, so a small cohort keeps running on the floor (the
  path without the overflow) even while the overflow holds another burst.
- **Decay.** Overflow records of a class that parked nothing during a decay
  epoch (at least 256 cold events — overflow parks and reloads and refills
  from segments — or twice the records held) lose half of their low-water
  mark over the next events, oldest first, at most 4 magazines per event.
  The floor never decays, and floor-only traffic advances no epoch: a
  thread that only hits its magazines or its floor keeps its overflow until
  a cold event or trim — retention is bounded by the budget, not by time.
- **Refusals are cheap.** When the overflow refuses a class (budget used by
  other classes, its ring full, or the OS refused memory), the class stops
  trying until the overflow shrinks; its later frees cost what they cost
  with budget `0`.
- **Trim, thread exit and heap recycle** empty the overflow and the floor
  and return the overflow's committed record pages to the OS (lazily on
  Darwin and the BSDs); the address range (≈ 1.5 × budget, reserved on the
  first overflow park) stays with the heap slot.
- **What the budget does not bound.** It counts the bytes of parked blocks.
  The overflow's own record pages (128 B per parked magazine, committed on
  demand) come on top, and a parked block keeps its whole segment
  resident, so a sparse pattern (every k-th block freed) can hold more
  segment memory than the budget suggests.

```rust
use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, SeferAlloc};

// Off: only the fixed floor.
static GLOBAL: SeferAlloc =
    SeferAlloc::with_config(LargeCacheConfig::new(CachedPayloadDecommit::Keep).depot_budget_bytes(0));
```

**Measurements** (pre-registered, `docs/perf/b4_ablate/G1_K7_PREREG.md`
Addenda 6–10; report `docs/perf/b4_ablate/G1_K7_A6_VERDICT.md`; Windows,
i7-11800H; default budget 1 MiB against the floor-only depot):

| Axis | Result |
|---|---|
| Time, own A/B (40 processes × 2000 blocks, net of a null copy) | bulk16k −52 %, bulk16k_32 −27 %, bulk64k −9.9 %, churn64 −2.9 %, churn1024 −3.0 %; pair16 +0.62 %, pair64 +0.73 % (slower) |
| Time vs mimalloc (t_mi / t_sefer, 16 sessions, floor-only → this setting) | bulk16k 0.496 → 0.831, churn64 0.775 → 0.838, churn1024 0.917 → 0.960; no kernel slower |
| Instructions (iai, 106 benches) | growth16 −17 %, cold alloc/free 4n −13.6 %, recycle alloc/free −7.9 %; one-time +2.4–2.6 k Ir per thread heap, +430 Ir per flush-all, ≈ +70 Ir per segment release, ≈ +0.15 Ir per allocation carved from a fresh segment |
| RSS (budget 0 / 512 KiB / 1 MiB / 2 MiB) | at most +284 KiB over the floor-only depot while the thread lives (2 MiB budget), ≤ +60 KiB after it exits — parked blocks stay in memory the floor-only arm keeps resident in its segments anyway |

The pair16 / pair64 and per-bench instruction costs above exceed the
pre-registered no-loss rules; the setting ships under the owner's two
scoped exceptions to those rules (Addenda 7 and 10). Use `0` where only
single alloc/free pairs matter.

### Foreign-free route pin cache (`alloc-xthread` + `alloc-decommit`)

When a thread frees a block that another thread allocated, the allocator must find which segment the block belongs to and
hand the block back to the owner. Each freeing thread keeps a small cache of the route descriptors of the owner
segments it freed into recently, so a repeated free into the same segment skips the shared directory lookup (a
shard-locked search plus a reference-count update). A miss costs about 440–460 extra instructions per free
(`docs/perf/DZ3_PIN_CACHE_DIRECT_MAPPED.md`).

The cache is **direct-mapped**: a segment's slot is `(address / 4 MiB) mod slots`. Segments of one owner on 64-bit
Unix sit 8 MiB apart, so in practice the cache serves about **half as many owner segments as it has slots** in any free order (cyclic or random);
a sequential order — all frees of one segment, then the next — needs a single slot and always hits.

```rust
use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, SeferAlloc};

// A producer thread that frees into up to ~32 owner segments (e.g. a thread
// pool draining blocks that many worker threads allocated): 64 slots.
static GLOBAL: SeferAlloc =
    SeferAlloc::with_config(LargeCacheConfig::new(CachedPayloadDecommit::Keep).route_pin_cache_slots(64));
```

| Slots | Owner segments served on the fast path (cyclic or random order, Linux) | Worst-case memory held by an idle producer thread |
|---:|---|---:|
| 4 | about 2 (inferred; 4 measured: none at m = 4 cyclic) | ≈ 1.2 MiB |
| 8 | 4 | ≈ 2.3 MiB |
| 16 | 8 | ≈ 4.6 MiB |
| **32 (default)** | **16** | **≈ 9.3 MiB** |
| 64 | 32 | ≈ 18.6 MiB |

How it behaves:

- **What the memory is.** A cached entry keeps a route descriptor and its sidecar (System allocations, not allocator
  segments) alive after the owner released the segment, until the slot is reused, a later miss sweeps it, or the thread
  exits. The figure is the worst case — every size class in use in the segment; typical entries are much smaller.
  An idle thread that never misses again keeps its entries until it exits.
- **Too few slots cost more than the lookup they save.** Where a producer's owner segments outnumber the reach, every
  free misses and costs 2.5–3.1 times the time of the default in the measured cells (`docs/perf/CF2_ROUTE_PIN_CACHE_SLOTS.md`
  section B); lower the value only when the producer frees into few owner segments, and measure.
- **No cost when it is not needed.** The hit path reads the slot count from the thread's cache; instructions and time
  of a hit are unchanged within measurement noise at every setting.
- **Process-wide, first config wins.** Producer threads usually only free and never bind a heap, so the setting cannot
  travel with a heap. The first heap of the process publishes the value of its config, the default included; every thread adopts it at its
  first insert into the cache. A different value from a later config is ignored and counted in
  `AllocStats::process_config_conflicts` (not by `config_conflicts_total`). Build the `SeferAlloc` static with the value so every heap carries the same setting.
- **Out of range is safe.** Values are rounded down to a power of two and clamped to `4..=64`; no value panics.
- **Needs `alloc-xthread` and `alloc-decommit`** (the config type exists only with `alloc-decommit`); without
  `alloc-xthread` there is no cross-thread free path and the value is ignored.

**Measurements** (Linux, WSL2, i7-11800H; `docs/perf/CF2_ROUTE_PIN_CACHE_SLOTS.md`; time per foreign free of one
producer thread, medians of 9 interleaved processes; Linux only, Windows not measured):

| Shape | 4 slots | 8 | 16 | 32 (default) | 64 | mimalloc |
|---|---:|---:|---:|---:|---:|---:|
| 16 owner segments, cyclic order | 80.3 ns | 85.2 | 86.5 | **29.0** | 30.9 | 49.3 |
| 32 owner segments, cyclic order | 97.5 ns | 99.6 | 97.3 | 103.6 | **36.9** | 68.2 |
| 32 owner segments, random order | 161.4 ns | 165.1 | 153.7 | 124.2 | **44.9** | 53.4 |
| 64 owner segments, cyclic order | 103.0 ns | 115.8 | 107.8 | 108.6 | 112.6 | 48.3 |

No slot count up to 64 serves 64 owner segments in a cyclic order.

### Transparent huge pages (Linux)

A heap that grows in small blocks pays one page fault per 4 KiB page it first touches. On Linux the allocator can advise the
kernel to back a small segment with 2 MiB pages (`MADV_HUGEPAGE`), which cuts those faults. The hint goes only to **newly
reserved** ordinary small segments from the N-th one of the process on (`LargeCacheConfig::huge_page_after_segments(N)`, default **1**,
i.e. every ordinary small-segment reservation is hinted; the primordial mapping is not an ordinary reservation; the default was 4 until
2026-12-03 and 16 until 2026-11-30): heaps that reserve no ordinary small segment at all keep 4 KiB pages and their RSS. Note that `0`
disables only this ordinary small-segment hint: the independent sidecar/leaf slab advice (its slab-source threshold is a separate policy
constant, `SLAB_FROM_SIDECAR`) is a separate lever and stays on.

```text
static GLOBAL: SeferAlloc = SeferAlloc::with_config(LargeCacheConfig::new(CachedPayloadDecommit::Keep).huge_page_after_segments(0)); // never hint
```

| `N` | Minor page faults, 1 GiB growth in 64 B blocks (mimalloc reference: 33,432) | Peak RSS of the small shape `wild`, MiB | Peak RSS of the shape `phase`, MiB |
|---:|---:|---:|---:|
| 0 (never) | 331,728 | 41 | 185 |
| **1 (default)** | **53,882** | **110** | **310** |
| 4 (the former default) | 56,937 | 100 | 307 |
| 16 (the former default) | 69,166 | 62 | 295 |
| 64 | 118,078 | 41 | 231 |

How to choose:

- **Why 1.** The table above is the WSL2 sweep (`docs/perf/CF3_HUGE_PAGE_THRESHOLD.md`). The CF-3 round kept 16, and the paired
  Linux rotation (`docs/perf/P238_G1_THP_THRESHOLD_LINUX.md`) moved the default to 4 on a threshold-against-threshold comparison.
  **P283 (2026-12-03)** moves it to **1** on the remote-free judge of the RP2 task: hinting from the first ordinary reservation
  removes 2.76–2.88 thousand minor page faults from the fill phase of every cell and lowers the full cycle (fill, producer wave,
  owner re-allocation) against the clean control in three of four cells (0.82, 0.94 and 0.84 of main's at 4×64, 16×64 and 16×1024;
  64×64 shows no shift), most in the 4-segment and the 1 KiB shapes. The raw records, the reducer and the tables are in
  [`P281`](perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md) §4.2–4.3 (`docs/perf/p281/`). The owner phase alone is not
  improved by this threshold. Growth stays neutral in the paired G1 run 47087606531 (threshold 1 against 4, 0.98 to 1.01 on the
  growth shapes). Known costs, same G1 run: `wild` takes 1.042 times the time of 4 with a peak RSS of 119 against 109 MiB, and a
  lightly touched hinted segment holds up to 2 MiB more RSS; the G1 records are not archived in the repository, so that run
  identifier is their only evidence. In the growth shape, never hinting costs 5.83 times the faults of 4 (331,728 / 56,937).
- **RSS-sensitive deployments** (containers with tight limits, many small processes): `0`. A huge page is committed whole, so a
  lightly touched segment can hold more resident memory than 4 KiB pages would.
- **Growth-heavy single-process servers:** the default already hints every ordinary reservation; `4` delays the hint past the first
  12 MiB if early RSS matters more than first-touch faults.
- **Process-wide, first config wins.** The segment count is a process counter, so the threshold is too; the first heap materialised
  publishes it and a different value from a later config is ignored. Values above `u32::MAX` mean "never"; no value panics.
- **A no-op** on unsupported platforms (other than Linux/Android), with `numa-aware`, and where the system has transparent huge pages disabled (`never`); the
  ordinary small-segment hint is honoured in the `madvise` mode (the measured one) and irrelevant in `always`. Advice is supported on Linux and Android
  (`aligned_vmem::Reservation::advise_huge_pages` has a real `madvise(MADV_HUGEPAGE)` cfg arm for both); Linux is the measured scope.
  This paragraph applies only to the ordinary small-segment hint; Large-block THP follows the separate policy below.
- **Read it back** with `AllocCore::dbg_huge_page_after_segments()` and the hinted-segment count with
  `AllocCore::dbg_thp_hinted_small_segments()` (`bench-internals`); `LargeCacheConfig::dbg_resolved_huge_page_after_segments()` resolves a
  config without allocating.

Measurements (Linux, WSL2, i7-11800H, 9 interleaved processes per cell): `docs/perf/CF3_HUGE_PAGE_THRESHOLD.md`. Wall-clock medians on the
shared machine did not separate the thresholds; the page-fault counts above are exact.

### Large-block THP advice (Linux default, explicit overrides)

Separate from the small-segment hint above, only the supported **ordinary, non-NUMA fresh Large Segment path with `align < SEGMENT`** receives Large THP policy on Linux with `alloc-decommit`. On that path, a fresh block is eligible for `MADV_HUGEPAGE` when its **requested size is at least the default requested-size minimum of 8 MiB** (users can set a different minimum with `.huge_page_block_min_bytes(N)`); the default mode is `Always`, the advice-byte budget is unlimited (`0`). Android's default is `Off` but it is code-supported: an explicit runtime setter may publish `Always` and submit advice (unmeasured). Other unsupported OS defaults are also `Off` and their fresh-advice path is a no-op. Advice is best effort: kernel refusal does not fail allocation or alter THP accounting; `align >= SEGMENT` (biased reservations) and NUMA-aware reservations bypass both positive advice and explicit `Off` policy.
Task #332 stage A adds two further knobs, `.huge_page_extent(ThpExtent)` and `.huge_page_origins(ThpOrigins)`; both default to the pre-existing behavior (`ThpExtent::PayloadPrefix`, `ThpOrigins::Both`) — the default is unchanged: an unset config behaves byte-identically to before. The first config that publishes the THP tuple fixes it; later configs are ignored. The runtime setter may publish a whole versioned policy that supersedes the config tuple for subsequent fresh reservations, and each later runtime publication updates the runtime policy. The two enums are re-exported from the crate root with the other THP types (`sefer_alloc::{ThpExtent, ThpOrigins}`, `alloc-core` + `alloc-decommit`) and from `sefer_alloc::alloc_core` (the latter path needs `internals`); the internal origin tag `ReservationOrigin` is a doc-hidden internal tag consumed by the advice path's `ThpOrigins` filtering — it is exported from the `sefer-alloc-core` workspace crate (with a crate-private `sefer-registry` alias) but is **not** part of the user-facing public API: there is no `sefer_alloc::alloc_core::ReservationOrigin` (or any other root reexport) and none is intended. **Source-compatibility note:** the THREE new public `LargeCacheConfig` fields — task #332's `huge_page_extent` and `huge_page_origins` and task #410's `huge_page_realloc_min_bytes` (`Option<usize>`) — make field-complete struct literals of that type (no `..base` struct update) a source break (they stop compiling until all three fields are added); `LargeCacheConfig::new(choice)` and the setters are unaffected. The public `ThpTuple` struct is `#[non_exhaustive]`: outside its crate start from `ThpTuple::DEFAULT` and assign fields; a struct literal does not compile. #410 also extends the packed format to six words (format v2: a presence flag in word-0 bit 22 and the minimum value in word 5 `w5`), and the built-in codec decodes a five-word v1 tuple identically (bit-22 flag absent, `w5` defaulting to `None`), but hand-rolled code that hardcoded the five-word v1 layout or word count must move to the versioned codec or add the sixth word. The `#[doc(hidden)]` `AllocCore::alloc_large` also gained an `origin` parameter (hidden low-level path only — normal `alloc`/`new` callers are unaffected). No exhaustive `LargeCacheConfig { .. }` literal exists in this repository (verified by search: only the crate-internal constructions in `sefer-policy`'s `large_cache_config.rs` and `profile.rs`).
A knobless config publishes nothing, so a tuple read before publication uses defaults; another `AllocCore` may later publish the first explicit tuple. VMA policy is chosen once for each fresh reservation and is not recalculated on a cache hit or in-place growth, so a mapping retains its original advice policy.
Task #343 Stage B v1 adds the process-wide RUNTIME setter, independent of allocator construction: `SeferAlloc::set_huge_page_policy(HugePagePolicy) -> Result<u64, HugePagePolicyError>` and `SeferAlloc::huge_page_policy() -> HugePagePolicySnapshot` (the retained setter signature has exactly one policy argument; feature gates `alloc-global` + `alloc-decommit`; under `numa-aware` the setter returns `HugePagePolicyError::Unsupported`; the types re-export from the crate root). The setter publishes a WHOLE versioned policy value — mode, minimum, advised-byte budget, `Auto` gradient, extent, origins and (task #410) the realloc-move minimum `huge_page_realloc_min_bytes` — under a two-bank seqlock cell; versions increase by one per accepted publication and never wrap (exhaustion returns `HugePagePolicyError::VersionExhausted`). There is NO user callback anywhere in this design. A fresh Large allocation takes a bounded descriptor-and-bank snapshot, with bounded retries (not necessarily one literal load under contention). Consuming a NONZERO Auto token in the owner's training path performs one Relaxed version probe and, only when the saved version still matches, one bounded coherent snapshot read (at most eight descriptor Acquire loads plus the bank words). A version-zero token instead performs exactly one Relaxed descriptor read; that read determines whether the token is current or stale, and when current the first-config tuple is then read through `ThpRuntime::current()` (a Stage-A read, not another Stage B snapshot). Small allocations, Large-cache hits, and ordinary in-place realloc with no token read no policy state; in-place realloc consuming a NONZERO token performs the one version probe. The public getter uses a seqlock retry loop, so it is lock-free but not wait-free and may retry/yield while a setter publishes. A publication affects NEW fresh Large reservations only: existing mappings, their advice and their ledger charges are never revisited and the ledger is never reset — a reservation's budget is taken from ITS OWN snapshot, so lowering the budget stops new issuances only after existing charges are given back. The first-config write-once tuple (`LargeCacheConfig` THP knobs) is a distinct first-publication-only tuple and its `thp_tuple_conflicts` accounting stays separate and untouched: a setter that wins before the first config keeps its value, and the later config still performs its existing first-config accounting. The first-config tuple's extent and origins cannot be selected per allocation; the runtime setter's policy may be updated separately. `Auto` saves its snapshot's policy version inside its control-observation token (version 0 preserves the pre-Stage-B raw encoding); token consumption is path-specific: the owner-free observation consumes and clears the token BEFORE its version check (a stale token is declined, the stale diagnostic increments, and the learner and budget ledger are not reset), while the owner's own moving realloc instead reads and accounts the captured token (invalidation-by-token) before clearing the header field. The public getter distinguishes the three process states through the snapshot version (0 = no setter publication, i.e. config/default behavior; >= 1 = the returned policy) and never exposes the internal SkipAdvice outcome. On unsupported non-Linux targets the APIs exist but fresh-advice behavior is a no-op; Android is code-supported, defaults to `Off`, and its setter can publish `Always` and submit advice (unmeasured). Documented Linux limitation of `Off` → `Always` transitions: an `Off` snapshot may set `MADV_NOHUGEPAGE` on a fresh mapping, and reusing that mapping from the Large cache will not reapply the new policy — only NEW fresh reservations pick the `Always` snapshot up.

Use `.huge_page_mode(LargeThpMode::Off)` on that supported ordinary path for sparse-touch or latency-sensitive workloads where advice is unsuitable. Off's `MADV_NOHUGEPAGE` attempt has the same path scope; it does not apply to biased or NUMA-aware reservations. All measured cells were fresh, short processes: first-touch memory-compaction stalls in a long-lived process on fragmented memory were **not measured**. The evidence comes from **one hosted Linux x86_64 machine with THP mode `madvise`**, not a cross-platform guarantee.

### How to choose a threshold for your workload

Large-block timing can involve OS reserve/release and map/unmap work, first-touch faults, and `madvise`, not only allocator bookkeeping; how much each costs on a real workload remains unmeasured. P404's diagnostic saw 73,006 minor faults in the initial phase and 68,849 at the first replacement phase; the median final-free delta was zero. This does not establish a cause. P404's VMA census was only at `live_peak`, may include the final replacement chunk and probe overhead, and is not per-replacement evidence. In `large_dense`, P381's `cache2g` released 5 segments versus 165 for baseline `b`, and ended with +1393.900 MiB RSS. This is limited evidence consistent with Large-cache retention reducing OS returns, not a causal finding. Caching reusable Large blocks and increasing Large-cache headroom/budget or retained capacity can avoid repeated OS reserve/release on later bursts, at the cost of retaining more memory/RSS. The small-segment pool retains small-segment capacity; it does not retain Large blocks. Pre-retaining an approximate working set can speed repeat bursts at the cost of RSS, so balance speed against RSS for your workload. A lower threshold is a separate, proactive advice choice on fresh reservations; budget is not an RSS cap. Do not promise the same outcome elsewhere.

For dense large requests, users may choose `.huge_page_block_min_bytes` to suit a dense workload; P353 measured `thp2/b` time ratios of 0.8870–0.9206 and `thp4/b` of 0.9266–0.9476 on `large_dense` (2/4 MiB minima). On sparse `large`, those settings breached the owner dual rule: it fails only when BOTH peak-RSS ratio > 1.10 and delta > 64 MiB; 2 MiB had ratio 1.2896–1.2898 and delta +152.93–152.94 MiB, while 4 MiB had ratio 1.1874–1.1876 and delta +98.96–99.02 MiB. These are P353 results from three runs of the specific Linux judge workload, not universal recommendations; measure the dense and sparse shapes that matter to your workload. For large-buffer realloc chains, `.huge_page_realloc_min_bytes` can set a separate minimum for fresh `ReallocMove` destinations; ordinary allocations retain the global minimum. P410's `sefer_rmmin1` changed only this handle to 1 MiB (global minimum, origins and default unchanged) in a synthetic direct-call G1 judge. Its primary instrumented `realloc_wall_ns/ops` paired ratios vs `sefer` were 0.5748 [0.5624; 0.5876] cold x2 and 0.5550 [0.5385; 0.5721] warm x2; vs `mi`, 0.8771 [0.8405; 0.9153] cold x2 and 1.0434 [0.9832; 1.1074] warm x2. The `sefer_rmmin1/sefer` x1p25 ratio was 0.9608 [0.9347; 0.9876]. The entire x1p25 chain stayed below the 1 MiB threshold and produced zero advice attempts, so this knob should not change it; the report owner treats the roughly 4% difference from equality as noise-like. Median peak RSS was +2.0 MiB for x2 (7.3 vs 5.3 MiB) and unchanged at displayed MiB precision for x1p25. Guard-scenario median peak RSS matched at displayed MiB precision versus `sefer`; ratios by scenario were `large` 1.0000, `large_dense` 1.0000, `wild` 1.0000, `phase` 1.0000, and `vecgrow` 0.9999, with no dual-rule breach. These are instrumented direct-call judge results only: the three timing jobs ran on AMD EPYC 9V74 (cold x2), AMD EPYC 7763 (warm x2), and AMD EPYC 9V45 (x1p25); Intel Xeon 6975P-C appeared only in the `large_dense` guard job. Arms are paired within each job; do not compare across jobs. Only 1 MiB was tested (not 512 KiB, 2 MiB or 4 MiB); do not infer effects for other programs. The default remains `None`. See [P410 results](perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md). P609 (task #516) measured the installed `#[global_allocator]` layer on the `realloc_x2_warm` job (one host per job, installed global allocator layer; the cause of the residual gap is not established): with `huge_page_block_min_bytes(1 MiB)` only, `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer/mi` 2.8516, `sefer_hpbmin1/mi` 1.4602, and the `huge_page_realloc_min_bytes(1 MiB)` arm `sefer_rmmin1/sefer` 0.5246 [0.5200; 0.5291] (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`, line 116 for the `sefer_rmmin1/sefer` row); enable either only after measuring your own workload and RSS, and the default stays unchanged.

Check a representative workload with repeated elapsed-time and external peak-RSS observation. There are no public per-run advice counters: the public runtime getter returns only a policy snapshot, not an effect counter. The advised-byte budget is **not** an RSS cap. P353 and P404 are Linux observations, not guarantees for another workload or system.

```text
static GLOBAL: SeferAlloc = SeferAlloc::with_config(
    LargeCacheConfig::new(CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(8 << 20)
        .huge_page_budget_bytes(256 << 20)
        // P410 (task #410, implemented): dedicated moving-realloc minimum.
        // 1 MiB for ReallocMove destinations; ordinary allocations keep 8 MiB.
        // .huge_page_realloc_min_bytes(1 << 20)
        // Omit (default `None`) to inherit `huge_page_block_min_bytes` = today.
);
```

- **`huge_page_mode`:** On the supported ordinary Linux/Android path only (`align < SEGMENT`, non-NUMA fresh Segment), `Off` requests `MADV_NOHUGEPAGE` where supported (the explicit pin is Linux-only) and never advises `MADV_HUGEPAGE`; `Always` is the supported Linux default and can be selected by the runtime setter on Android, attempting positive advice for eligible fresh blocks over the prefix selected by `huge_page_extent` — with the default `ThpExtent::PayloadPrefix` this ends at the 2 MiB floor of the requested size's end (payload offset plus requested size), not at the rounded-up usable span. `Auto` uses a separate process-wide estimate for each of six requested-size groups.
  Its prior is optimistic one. The fixed selector names one candidate per complete aligned cohort of eight eligible requests; a per-group
  adaptive cadence thins those candidates: every four consecutive valid controls that agree with the estimate in force (within 1/8 of it)
  halve the control rate, from 1 in 8 down to 1 in 256 after twenty agreements, and the first disagreeing control returns the group to
  1 in 8. Each selected fresh no-THP control feeds bounded owner-free residency observations; the other fresh requests use the learned
  share. Controls continue even at share zero (at least 1 in 256 requests of the group), allowing recovery; recovery after a workload
  change can take up to about 511 requests of that group at the floor. The cadence thresholds are fixed, not configurable, and not measured.
  The runtime learner is accepted on exact source `6c2ba419` (CI `42512485612`); cost and performance effect remain unmeasured.
- **`huge_page_extent` (task #332 stage A):** selects which byte range of an eligible fresh mapping the positive advice covers. `ThpExtent::PayloadPrefix` (the default) uses `min(payload_end, usable_span)` — the requested payload prefix, leaving the last huge page's rounding slack alone; `ThpExtent::UsablePrefix` uses the usable (rounded-up) span, slack included, as the upper bound of the advised range (an upper bound, not a coverage promise: `Auto` control selection, the budget remainder and the 2 MiB granule floor can still shorten it). In both cases the advised length still clamps to the usable span and to the budget remainder, rounds DOWN to the 2 MiB granule (a block ending exactly on a 2 MiB multiple gains no extra advised region), and never extends into the mapping's `reserved_capacity`. `Off` ignores the extent entirely.
- **`huge_page_origins` (task #332 stage A):** selects which allocator origins may apply Large-THP policy. The origin of every fresh Large mapping is **explicitly threaded** through the advice call by the caller — never inferred from size or pointer values: ordinary allocations (including `alloc_zeroed`, batch, aligned and the debug test forwarder) carry `ReservationOrigin::Alloc`; a destination mapping of a realloc move (the allocator's own move leg, a foreign move leg, or a Small/medium→Large promotion) carries `ReservationOrigin::ReallocMove`. `ThpOrigins::Both` (the default) allows both; `AllocOnly` restricts policy to `Alloc`; `ReallocMoveOnly` restricts it to `ReallocMove`. The filter runs BEFORE any branch that touches the mapping: a denied origin attempts neither the `MADV_HUGEPAGE` advice nor the `MADV_NOHUGEPAGE` pin (including the `Off` and below-minimum pins) and has no accounting effect — no ledger mutation, no diagnostic record, no budget charge. Cache hits, in-place growth and the aligned-above-segment path never advise regardless of this knob; bench-internals positive-advice attempt counters are kept separately per origin.
- **Below-minimum mappings:** For `Always`/`Auto`, a fresh mapping receives `nh` only when neither cache-compatible usable geometry nor reserved capacity can hold the minimum eligible request; cache hits and in-place growth keep the existing VMA policy. This below-minimum `MADV_NOHUGEPAGE` pin (like the explicit `Off` pin) is guarded by `cfg!(target_os = "linux")` in `advise_fresh_large` and therefore applies to **Linux only**, not Android; Android positive-advice eligibility is a separate question.
- **First publication:** A knobless config leaves the tuple unpublished, so reads use defaults; another `AllocCore` may publish the first explicit tuple later. The tuple is then write-once.
- **Policy scope and best effort:** Policy applies only to the supported ordinary Linux/Android fresh Segment path (`align < SEGMENT`, non-NUMA); other non-Linux platforms, biased (`align >= SEGMENT`) and NUMA-aware paths bypass positive advice and explicit `Off`. Kernel refusal does not fail allocation or alter accounting.
- **`huge_page_realloc_min_bytes` (task #410, implemented; P410 measured; still opt-in):** a dedicated advice minimum for `ReservationOrigin::ReallocMove` destinations (`Option<usize>`, default `None` = inherit `huge_page_block_min_bytes`, i.e. today's behavior; `Some(0)` is a valid zero minimum). It is resolved at advice use in `advise_fresh_large` AFTER the origin filter and before the below-minimum pin decision, and ONLY when the origin is `ReallocMove`: `Some(min)` with `ReallocMove` replaces `tuple.min_bytes` for that decision; `None`, or any `Alloc`-origin reservation, uses `tuple.min_bytes` — so an origin filter excluding `ReallocMove` makes the knob inert while `Alloc` destinations always keep the global minimum. The value travels in the write-once first-wins config tuple (`LargeCacheConfig::huge_page_realloc_min_bytes(N)`), in the same `ThpTuple` six-word format v2 codec as the other knobs (presence flag in word-0 bit 22, value in word 5 `w5`; a v1 five-word tuple decodes identically), in `HugePagePolicy` (builder `.huge_page_realloc_min_bytes(N)`, accessor `.huge_page_realloc_min_bytes_value() -> Option<usize>`), and therefore in the Stage B runtime setter's whole versioned publication — a runtime policy snapshot carries the knob. Once a runtime setter publishes, fresh reservations use that runtime snapshot instead of the first-config tuple; subsequent runtime publications update the runtime policy. P410 measured only the 1 MiB candidate in a synthetic direct-call G1 judge; all reported times include `bench-internals` instrumentation, timing arms are paired within each job/host, and jobs used different hosts (no cross-job timing inference). See [P410 results](perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md) for scoped timing/RSS results. The option remains opt-in/default `None`, and the owner decision remains open (OPEN_ITEMS item 161).
- **Realloc-move destinations and P410 results (task #410; knob implemented):** every fresh Large mapping's origin is threaded explicitly (`ReservationOrigin::Alloc` vs `ReservationOrigin::ReallocMove`), the origin filter runs before any pin or advice, the below-minimum `MADV_NOHUGEPAGE` pin is conditional (first-wins: only when neither cache-compatible geometry nor reserved capacity could serve the minimum, so cache reuse never inherits a no-THP VMA), and the write-once first-config tuple is separate from the Stage B seqlock runtime policy. P410 uses these invariants for the dedicated realloc-move minimum (only 1 MiB in the judge's `sefer_rmmin1` arm) while ordinary allocations keep the global minimum; the direct-call G1 timing includes `bench-internals` instrumentation, arms are paired within each job/host, and jobs use different hosts. See the [P410 results](perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md); this neither generalizes to other programs nor closes the owner questions (item 161): [`docs/perf/P410_REALLOC_MOVE_THP_MIN_DESIGN.md`](perf/P410_REALLOC_MOVE_THP_MIN_DESIGN.md).
- **`huge_page_block_min_bytes`:** the unrounded eligibility gate compares the *requested* size, default 8 MiB; `0` makes every supported-path fresh Large block eligible. The separate advised extent is rounded down to its 2 MiB granule. The `usize` is packed as `u64` and decode saturates, so values are exact where `usize` is at most 64 bits; above-`u64::MAX` values on hypothetical wider targets do not round-trip.
- **`huge_page_realloc_min_bytes` detail:** optional minimum only for fresh `ReallocMove` destinations. `None` inherits the global minimum; values, including `Some(0)`, are stored without validation or rounding. Ordinary Alloc uses the global minimum; an origin filter excluding moves makes this inactive.
- **Both publications carry it:** the first explicit config includes this value in its whole tuple. A runtime policy publication supersedes that tuple for subsequent fresh reservations; later runtime publications update the runtime policy.
- **Price:** lower values may increase sparse memory; the advised-byte budget is not an RSS cap.
- **Measurement status:** P410 has completed a synthetic direct-call G1 judge comparison for only the 1 MiB candidate. Its primary `realloc_wall_ns/ops` timing includes `bench-internals` instrumentation; arms are paired within each job/host, jobs use different hosts, and cross-job timing comparisons are invalid. See [P410 results](perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md). No effects are established for other programs; 512 KiB, 2 MiB and 4 MiB remain unmeasured. Default stays `None`.

  ```text
  // First-config tuple route (write-once, first-wins): compile-shaped, NOT a
  // runnable doctest.
  static CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
      // dedicated moving-realloc minimum, 1 MiB for ReallocMove destinations
      .huge_page_realloc_min_bytes(1 << 20);
  // Runtime setter route (Stage B, opt-in): a publication here carries the
  // knob in the whole versioned policy and supersedes the first-config tuple.
  let policy = HugePagePolicy::new().huge_page_realloc_min_bytes(1 << 20);
  // SeferAlloc::set_huge_page_policy(policy)
  ```
- **`huge_page_budget_bytes`:** `0` is unlimited. Otherwise each accepted positive advice is charged to a process-wide ledger before the `madvise`,
  clipped to what is left, and the charge stays through the Large cache. It is returned only after checked successful native release;
  release failure consumes ownership and retains the charge, without pointer reuse or retry. **The budget bounds the positively advised bytes, not process RSS**: the kernel may decline, partially grant or back memory
  regardless of the advice (system mode `always`); if the kernel backs an advised region with a huge page and that region is touched, the whole 2 MiB page may become resident.
- **Gradient:** each valid control updates a fast estimate and a slow EMA mean, then applies the configured anchor, floor, curve and gain.
  `CAUTIOUS` falls at 1/4 and recovers at 1/32 per admitted observation; `EAGER` falls at 1/32 and recovers at 1/4. `STEADY` uses 1/8 in both
  directions, a 1/64 slow mean and a half-weight anchor. Smaller shift means faster response. These rates count observations, not time or all requests.
  `LargeThpGradient::custom` normalizes shifts to 0..=31, Q31 anchor/floor to 0..=SCALE and a zero gain denominator to one; gain is an exact
  rational, with explicit `Generous`/`Linear`/`Strict` curves. No callback or task/thread identity is involved.
- **Admission limits:** only validated clean owner controls train. Remote UNKNOWN, sampler failures, cache second lives and invalidated old-realloc
  tokens do not. Candidate cohorts are global across eligible sizes, not per group (the cadence level is per group, so interleaved
  groups see statistical rather than exact rates); under-observed groups can retain the optimistic prior.
  Each update has at most eight source-level CAS attempts; rejected updates are counted separately. This is not a wait-free, fairness or sampling-bias guarantee.
- **Cost:** only fresh reservations are advised; a Large-cache hit, an in-place growth and the aligned-above-segment path never are.
  Eligible Auto requests take an ordinal RMW; candidates read one cadence word, non-controls read a coherent estimator pair, and valid owner
  controls pay bounded sampling/update work plus one bounded cadence CAS (agreement) or one `fetch_and` (disagreement).
  Header size is 144 bytes (128 to 136 for mapping charge, then to 144 for the observation token); this learning step adds no header field.
  Process-state memory, instruction-count, contention and workload effects remain unmeasured; no cache-line isolation or speedup is claimed.
- **Combination:** requested minimum and outstanding byte budget constrain both `Always` and `Auto`. The gradient affects only `Auto`; a learned
  share never bypasses the budget or expands the mapping. Budget rejection does not disable future clean-control learning.
- **Process-wide, first config wins as a whole.** The first heap materialised with any of the seven knobs set (mode, minimum, budget, gradient, extent, origins, realloc minimum) publishes the whole
  tuple (unset knobs take their defaults); a later differing config is ignored and counted in `AllocStats::thp_tuple_conflicts`.
  The count is taken only at heap materialisation, not when a recycled heap is re-claimed or on the fallback path. This counter is separate from `config_conflicts_total()` (which counts per-heap slot re-claim / fallback large-cache/pool policy mismatches; a THP-tuple conflict does not increment it); an identical re-publication adds no conflict, and Stage B runtime-setter publications are versioned updates, not THP-tuple conflicts. A config that sets
  none of the seven knobs publishes nothing.
- **A no-op** on other non-Linux targets, with `numa-aware` and without `alloc-decommit`; the allocator never claims physical huge backing,
  only accepted advice.
- **Measured tradeoff, owner accepted.** The [registered range-Always/Off study](perf/j13_limited_20261111/J13_LIMITED_ALWAYS_OFF.md)
  found dense eligible payload ratios of 0.1273–0.1597 (Always/Off, six cells). Sparse `edge-128MiB` had a ratio of 10.0406;
  CACHE second-life payload had a ratio of 1.0231. These costs are not erased by the dense benefit. The study reports approximately
  2 MiB extra peak RSS in cycle cells; the advice budget is not an RSS limit. Cold, cache and whole-child scopes remain separate.
  Auto performance and long-lived fragmented-memory behavior remain unmeasured. Historical whole-mapping J13 results are not this
  range-based implementation. Fault counts/AnonHugePages corroborate activation, not exact physical attribution or standalone speed.
- **Final comparative measurements (2026-11-15, relative, not canonical).** Under the owner-requested hard limits `wnice -p high -c 10` (a hard
  10% CPU cap with HIGH priority, job-free launch), a [final comparative run](perf/FINAL_COMPARATIVE_BENCH_20261115.md) repeated both
  comparisons on a different host and compiler level than the 2026-11-11 study, so absolute multiples differ and only directions carry over.
  Windows `bench:table` passed its self-check (51/51 expected bench ids): SeferAlloc was faster than mimalloc in every size cell except
  churn+teardown at 1024B (1.40x slower) and `manual_realloc_sim` (1.14x slower). The WSL2 J13 rerun found cold eligible cells (8 MiB and
  above) at Always/Off 0.37–0.46 (geometric mean of 12 per-block paired ratios of the Always metric over the Off metric), no difference below
  the 8 MiB threshold, CACHE second life at 0.3043 (0.2592–0.3574) — Always about 3.29x faster on this host, the opposite direction to the
  GitHub-runner study's 1.0231 (cause not investigated) — and sparse `edge-128MiB` 11.9x slower (10.0406 in the 2026-11-11 study). These
  relative numbers are not canonical; no runtime, default or feature change.
- **Read it back** with `AllocCore::dbg_thp_tuple()`, `dbg_thp_tuple_conflicts()`, advised/charged byte counters and
  `dbg_thp_learning_telemetry()` (`bench-internals` plus `internals`). Learning rows contain e/m/share from one coherent pair, then independent
  applied/dropped counters; the whole array is not a coherent snapshot. `LargeCacheConfig::dbg_resolved_thp_tuple()` (`internals`) resolves a config without allocating.

### Huge pages: settings and when to enable them

This section condenses the two huge-page levers above — the **small-segment
`huge_page_after_segments` hint** (see
[Transparent huge pages](#transparent-huge-pages-linux)) and the **Large-block
THP tuple** `mode` / `huge_page_block_min_bytes` / `huge_page_budget_bytes` /
`huge_page_gradient` / `huge_page_realloc_min_bytes` / `huge_page_extent` / `huge_page_origins` (see
[Large-block THP advice](#large-block-thp-advice-linux-default-explicit-overrides))
— into a single decision table. It adds no new controls.

**How the controls work, in one paragraph each.**

- **Small-segment hint (`huge_page_after_segments`, Linux, default `1`).**
  From the N-th ordinary small segment of the process on, each newly reserved
  ordinary small segment (4 MiB) is advised `MADV_HUGEPAGE` via a positive
  `madvise(MADV_HUGEPAGE)` call; `0` never advises the ordinary small
  segments (the independent sidecar-slab advice stays on regardless — its
  threshold is a separate policy constant). `MADV_HUGEPAGE` is a hint, not a
  reservation: the kernel may decline, and a lightly touched hinted segment
  can hold up to 2 MiB more RSS. Process-wide, first config wins. Defaults
  site in code (`LargeCacheConfig`, field `huge_page_after_segments` in
  `crates/core/sefer-policy/src/large_cache_config.rs`; the default constant
  is `DEFAULT_HUGE_PAGE_AFTER_SEGMENTS`). [Code-derived: mechanism, default
  site, first-wins rule] [Measured: the value `1` is measured by the P281
  RP2 A/B (`docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md` §4.2–4.3);
  the CF3 threshold sweep (`docs/perf/CF3_HUGE_PAGE_THRESHOLD.md`) measured
  while the default was still 16 and is evidence for the sweep's thresholds,
  not for the later move to `1`] [Not measured: Android, which the code
  supports (`aligned_vmem` has a real `madvise` arm for Linux and Android)
  but where no measurement exists]. The RSS-sensitive alternative is `0`
  (never hint; a lightly touched hinted segment holds up to 2 MiB more RSS),
  and the value was 4 until 2026-12-03 and 16 before that.

- **Large-block THP tuple (Linux defaults; fresh Large path only).** Scope: read only on the supported ordinary, non-NUMA fresh Large Segment path under `alloc-decommit` (gated out under `numa-aware`). The **default `Always` is Linux-only** (Linux + `alloc-decommit` + not `numa-aware`); Android shares the code path but defaults to `Off` (an explicit runtime setter may publish `Always` and submit advice — unmeasured); other non-Linux targets default `Off` and are no-ops. This is the fresh-Large policy tuple, not the small-segment `huge_page_after_segments` hint. The seven knobs
  form ONE write-once, process-wide tuple: the first config that sets any of
  the seven publishes the whole tuple (unset knobs take their defaults) and
  later differing configs are ignored and counted in
  `AllocStats::thp_tuple_conflicts` (separate from `config_conflicts_total()`, which counts per-heap re-claim/fallback large-cache/pool policy mismatches); a knobless config publishes nothing.
  Defaults site in code (`LargeCacheConfig` fields and `ThpTuple::DEFAULT` in
  `crates/core/sefer-policy`; Linux defaults: `Always`, minimum 8 MiB,
  unlimited budget `0`, gradient `CAUTIOUS`, realloc minimum `None` (inherits the
  block minimum), extent `PayloadPrefix`, origins `Both`). On the eligible fresh Large reservation only: the **origins
  filter runs first** — a denied origin (`ThpOrigins`) receives neither
  positive advice nor a `MADV_NOHUGEPAGE` pin and has no accounting effect —
  then the **minimum** gate uses the *requested* size (never the rounded
  usable span), then positive advice covers the byte range chosen by
  **extent**, rounded DOWN to the 2 MiB granule and clamped to the usable
  span and to the budget remainder. `Off` instead attempts
  `MADV_NOHUGEPAGE` on allowed origins (Linux only; Android has no explicit pin); `Auto` learns a per-request-size-group
  share from clean owner-free controls (six size groups, cadence 1-in-8 down
  to 1-in-256, gradient presets shape the estimator). The **budget**
  (`huge_page_budget_bytes`) bounds bytes positively *advised* and still
  outstanding, process-wide — it is an advised-byte ledger, NOT an RSS cap:
  the kernel may decline, partially grant, or back memory regardless of the
  advice; if the kernel backs an advised region with a huge page and that
  region is touched, the whole 2 MiB page may become resident. [Code-derived: all of the above] [Measured: the dense/sparse
  trade-offs below].

- **Runtime setter (`SeferAlloc::set_huge_page_policy`).** Independent of
  construction: it publishes a whole versioned policy (mode, minimum, budget,
  gradient, extent, origins, and realloc minimum) under a two-bank seqlock; versions increase by
  one per accepted publication and never wrap. A publication affects
  subsequent FRESH Large reservations only — existing mappings, their advice
  and their ledger charges are never revisited, and the ledger is never
  reset. The write-once first-config tuple is unchanged by the setter.
  [Code-derived: mechanism] [Not measured: cost and performance effect of the
  runtime setter and the Auto learner].

- **Applicability is exact, not approximate.** All measured evidence below is
  Linux with system THP mode `madvise`. Android is code-supported (default
  `Off`; the runtime setter can publish positive advice) but UNMEASURED. Other
  non-Linux targets: no-op. The `numa-aware` feature and `align >= SEGMENT` (biased) reservations bypass
  both positive advice and explicit `Off`. Without `alloc-decommit` the
  Large-THP policy is absent entirely. [Code-derived: applicability]
  [Measured: Linux `madvise` scope of every cited number].

**Recommendation matrix.** The owner RSS-guard rule used by the perf reports
is, per run × scenario × arm (the guard is defined only against the default
arm `b`, never against `mi`): compute the ratio of MEDIAN peak RSS vs `b`
and the MEDIAN delta; the cell **passes** iff ratio **<= 1.10 OR delta
<= 64 MiB**, and fails the cell only when BOTH are exceeded. Every row below
cites exact report/board values.

| Workload shape | Recommended setting | Expected measured effect | Memory cost / guard status | Use / avoid |
|---|---|---|---|---|
| Many large **sparse** buffers (touched far below their size, e.g. growing heaps holding 8–128 MiB blocks lightly) | Small-segment hint: keep default `1` — this hint governs **ordinary small segments only**; a workload that never reserves an ordinary small segment is unaffected by it either way. Large THP: `Off` or origins-restricted (`ReallocMoveOnly`, the P353 `noadv` arm) | On the sparsely touched `large` scenario the arms without alloc-origin advice were faster (the mechanism was not isolated): P353 `noadv`/base sparse `large` time ratio 0.3016–0.3569 on the ctl slot and 0.1464–0.3088 on the threshold slot (overall 0.1464–0.3569 across 6 runs); `Off`/base 0.3231–0.3784. [Measured: P353 board, six runs] | Sparse `large` RSS ratio for `noadv`/`off` 0.0720–0.0724 vs base — far under the 1.10 guard. [Measured: P353] | **Use** `Off` (or `ReallocMoveOnly`) for sparse-dominant processes; **avoid** default `Always` there. If the ordinary small-segment hint itself costs RSS on your shape, the owner remedy is `huge_page_after_segments(0)` (CF3 swept the thresholds 0/1/4/16/64 while the default was 16; the measured evidence FOR the default `1` is the P281 RP2 A/B). |
| **Dense-filled** large buffers (each fresh block written per page, e.g. the `large_dense` judge shape) | Users may choose `.huge_page_block_min_bytes` for a dense workload; P353's specific Linux judge found 2/4 MiB minima improved dense `large_dense` time (`thp2/b` 0.8870–0.9206; `thp4/b` 0.9266–0.9476), while sparse `large` breached the owner dual rule, which fails only when BOTH peak-RSS ratio > 1.10 AND delta > 64 MiB (2 MiB: ratio 1.2896–1.2898, delta +152.93–152.94 MiB; 4 MiB: ratio 1.1874–1.1876, delta +98.96–99.02 MiB). Three runs of this Linux judge only; not universal recommendations—measure your own dense and sparse workload. | Advice off is a regression on dense shapes: P353 dense `large_dense` `noadv`/base 1.6354–2.1228 on the threshold slot and 2.2685–2.2826 on the ctl slot; `Off`/base 2.2764–2.3012. Lowering the minimum to 2/4 MiB gave dense time ratios 0.8870–0.9206 and 0.9266–0.9476 (P353 thp slot) — a real time gain, but it violates the owner rule on sparse `large` RSS (P353, three runs; 2 MiB: ratio 1.2896–1.2898, delta +152.93–152.94 MiB; 4 MiB: 1.1874–1.1876, +98.96–99.02 MiB — both exceed the ratio and the delta) and P316 additionally rejected the 2/4 MiB minima on every target cell it ran (`wild`/`phase`/`large`/grow controls — it did NOT run `large_dense`). [Measured: P353/P316 arms] | Default passes the guard (dense `large_dense` is RSS-neutral for the arms measured). [Measured: P353] | `huge_page_block_min_bytes` from your own dense and sparse measurements; 2/4 MiB improved P353 dense `large_dense` time but breached the sparse dual rule and are not universal recommendations. |
| **Realloc chains** (repeated growth, e.g. `vecgrow`) | Keep defaults; the realloc minimum remains opt-in (`None` default), and use it only for a measured matching profile after measuring your own timing and RSS. | P353's `rm1` arm (ReallocMoveOnly origins) activates only on `vecgrow`, with `rm1`/base points 0.9700–1.0048 across three runs — at best marginal (biggest departure from 1 roughly 3%; minimum CI lower bound 0.9446). Whether G1 moving reallocs receive advice is NOT proven: P350 telemetry saw zero advice attempts in all 504 RM records, and actual moved-realloc counts/sizes were not measured. [Measured: P353 vecgrow] [Not measured: real moved counts] P337 measured a different P313 x2 chain with `ThpOrigins::ReallocMoveOnly` at 1 MiB: `sefer-realloc-move`/`sefer` 0.554–0.580 cold and 0.503–0.532 warm; it ran no G1 workload or RSS guard. P410's `sefer_rmmin1` changed only the realloc-specific minimum to 1 MiB (global minimum, origins and default unchanged): primary instrumented `realloc_wall_ns/ops` paired ratios vs `sefer` were 0.5748 [0.5624; 0.5876] cold x2 and 0.5550 [0.5385; 0.5721] warm x2; vs `mi`, 0.8771 [0.8405; 0.9153] cold and 1.0434 [0.9832; 1.1074] warm; `sefer_rmmin1/sefer` x1p25 was 0.9608 [0.9347; 0.9876]. The entire x1p25 chain stayed below 1 MiB and produced zero advice attempts, so this is not an effect of the lowered threshold and the knob should not change it; the report owner treats the roughly 4% difference from equality as noise-like. This synthetic direct-call G1 judge's timing includes `bench-internals` instrumentation. The three timing jobs ran on AMD EPYC 9V74 (cold x2), AMD EPYC 7763 (warm x2), and AMD EPYC 9V45 (x1p25); Intel Xeon 6975P-C appeared only in the `large_dense` guard job. Arms are paired within each job; do not compare across jobs. Only 1 MiB was tested. [Measured: P410](perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md) | No RSS violation recorded for `rm1` in P353. P410 `rmmin1` median peak RSS was +2.0 MiB vs `sefer` in both x2 cells (7.3 vs 5.3 MiB), unchanged at displayed MiB precision for x1p25 (3.5 vs 3.5 MiB); guard-scenario median peak RSS matched at displayed MiB precision vs `sefer`, with ratios by scenario: `large` 1.0000, `large_dense` 1.0000, `wild` 1.0000, `phase` 1.0000, `vecgrow` 0.9999. No P410 dual-rule breach for `rmmin1` vs `sefer`. [Measured: P353/P410] | **Use** defaults today; opt in only for a measured matching profile after measuring your own timing and RSS. **Avoid** an origins-restricted default or generalizing P410 to other programs. P410 timing includes `bench-internals` instrumentation; comparisons are paired within jobs, hosts differ, and only 1 MiB was tested. P337's result is narrow: with `ThpOrigins::ReallocMoveOnly` at the 1 MiB minimum, the x2 chain ran at `sefer-realloc-move`/`sefer` 0.554–0.580 cold and 0.503–0.532 warm in measured P313 cells, but P337 ran no G1 workload and no RSS guard. [Measured: P337] |
| **Mixed small + large** (typical server: many small blocks plus occasional large buffers) | Keep both defaults (`huge_page_after_segments(1)`, tuple `Always` @ 8 MiB, `Both`) | The measured G1 workloads include genuine mixes (`wild` and `phase` were measured in P353 and P358); what is NOT measured is YOUR application-specific mix. The sparse and dense rows show the two shapes pull in OPPOSITE directions, so the shipped defaults remain the conservative recommendation for an unmeasured mixed profile — measure your own dominant shape before tuning either lever. [Not measured: application-specific mix] | Not a "defaults-only pass": the P353 controls passed the RSS guard in every measured cell, and P358 Auto passed every measured guard cell (the `wild` auto2 ratio 1.4386–1.4388 stays within the rule only via the delta arm: +52.25..+52.28 MiB). Defaults are recommended for mixed profiles because the dense/sparse time effects pull apart, not because other arms failed the guard. [Measured: P353/P358 guard evaluations] | **Use** defaults; **avoid** tuning either knob from the sparse-only or dense-only rows without measuring your own shape. |

`Auto` and `UsablePrefix` are measured but not recommended as defaults: P358
Auto2/Auto4 sparse `large` time ratios 0.7214–0.7795 / 0.7664–0.8479 with RSS
deltas −151.19..−151.21 / −135.72..−135.74 MiB (a real sparse win), but dense
`large_dense` has NO Auto time gain (auto2/auto4 vs base 1.0062–1.0494 /
1.0123–1.0456), while the UsablePrefix/2 MiB-minimum arms do gain dense time
(`usable8`/base 0.8515–0.9410, `thp2`/base 0.8604–0.9329) and pay for it on
sparse-`large` RSS — `usable8` 1.3776 / +199.29..+199.30 MiB, `thp2`
1.2897–1.2898 / +152.93..+152.95 MiB — both violating the owner rule. Note
the Auto caveat from P358: the learner's controls are released when the owner
frees pinned memory, so only programs that live long enough to free pinned
controls observe the valid release path; a shorter-lived program may not run
long enough to learn anything useful. Separately: "no dense Auto time gain"
is not evidence of low Auto overhead — the runtime cost of the Auto learner
and of the Stage B policy setter are UNMEASURED; only the measured
sparse/dense time and RSS effects above are established.
[Measured: P358 board, three runs]
Auto learning outcome (P358 telemetry): on sparse `large` the learned share went down; on `large_dense` it stayed at the full initial value, so Auto behaved like the default there. A finite `huge_page_budget_bytes` was NOT measured in any cited report (P358 ran Auto with the unlimited budget `0`): choose a finite budget only to bound the advised-byte ledger of a long-lived process, and measure its effect on your own shape first. Alternative gradients are likewise unmeasured. [Not measured: finite budget, other gradients]

No measured Sefer configuration brings dense `large_dense` within 1.1 of
mimalloc. The best measured point is `thp2`/mi 1.6752 on P358's board — the
lowest dense ratio of any P358 arm (auto2 min 1.8069, auto4 min 1.8179,
`usable8` min 1.6899, base min 1.7958), and every arm remained > 1.1; the
P353 board contains a lower best-arm point (`thp2`/mi 1.6512, run 2), while
P353's base `b`/mi spans 1.7937–3.0820 across its six runs. Item 162 stays
open: its next trigger is RESEARCH into a medium-Large pool/arena evaluated
under the owner RSS guard — it is not a choice between already-measured
recommendations, and the shipped defaults are unchanged.

(Measured) evidence files: `docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md`
(generated `docs/perf/p353/p353_board.md`/`.csv`),
`docs/perf/P358_G1_AUTO_USABLE_PREFIX.md` (`docs/perf/p358/`),
`docs/perf/P350_G1_REALLOC_MOVE_ARMS.md` (`docs/perf/p350/`),
`docs/perf/P337_JUDGE_ARMS_REALLOC_COPY.md` (`docs/perf/p337/`),
`docs/perf/P316_LOWER_THP_MINIMUM_PRICE.md`,
`docs/perf/CF3_HUGE_PAGE_THRESHOLD.md`,
`docs/perf/P405_REALLOC_TIME_SLOT_RESULTS.md` (`docs/perf/p405/`),
`docs/perf/P410_REALLOC_MOVE_THP_MIN_DESIGN.md` (implemented design, `docs/perf/p410/`). Open items:
`docs/perf/OPEN_ITEMS.md` items 161–163.
