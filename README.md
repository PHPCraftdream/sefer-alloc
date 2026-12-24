בס״ד

לכבוד הקדוש ברוך הוא — *for the glory of the Holy One, blessed be He*

# sefer-alloc

[![CI](https://github.com/PHPCraftdream/sefer-alloc/actions/workflows/ci.yml/badge.svg)](https://github.com/PHPCraftdream/sefer-alloc/actions/workflows/ci.yml)
[![Crates.io](https://img.shields.io/crates/v/sefer-alloc.svg)](https://crates.io/crates/sefer-alloc)
[![Documentation](https://docs.rs/sefer-alloc/badge.svg)](https://docs.rs/sefer-alloc)
[![License: MIT OR Apache-2.0](https://img.shields.io/badge/license-MIT%20OR%20Apache--2.0-blue.svg)](#license)
[![MSRV: 1.93](https://img.shields.io/badge/MSRV-1.93-blue.svg)](https://www.rust-lang.org/)
[![100% Rust](https://img.shields.io/badge/100%25%20Rust-no%20C%2FC%2B%2B%20deps-orange.svg)](#why-bother)
[![unsafe: confined](https://img.shields.io/badge/unsafe-confined%20to%20named%20seams-yellow.svg)](#where-unsafe-lives-the-complete-list)

> A safe-by-construction, **100 % Rust** memory toolkit: a drop-in
> `#[global_allocator]` and an independent typed handle store.
> Compiler-enforced `unsafe` confinement, **no C / C++ libraries
> pulled in** (no `libnuma`, no `mimalloc`, no `jemalloc`, no `snmalloc` /
> `tcmalloc`). Historical single-host cached-large measurements are in
> [Performance](#performance); the terminal-sidecar snapshot has no new
> performance or release GO.

---

## Install

```toml
[dependencies]
sefer-alloc = { version = "0.3", features = ["production"] }
```

Or via cargo:

```sh
cargo add sefer-alloc --features production
```

The `production` feature is the intended long-running bundle, pending
terminal-sidecar acceptance. It is shorthand for
`alloc-global + alloc-xthread + alloc-decommit + fastbin + alloc-segment-directory + primordial-lazy-commit + large-cache-adaptive + small-pool-adaptive + compact-segment-prefix` — the drop-in
`GlobalAlloc` face, terminal-sidecar cross-thread free, OS page decommit, the
per-thread fast-bin magazine, learned large-cache retention, and adaptive
small-segment-pool retention (task #282). Without `alloc-decommit` the
`SegmentTable`'s free-list still recycles freed large-segment slots
(large-alloc/free churn keeps working), but empty small segments cannot
be recycled until they are decommitted; long-running processes with
many small-segment carve/decay cycles will pin slots and eventually
hit the `MAX_SEGMENTS` cap (see `## Honest limitations` below for the
exact number and the reasoning behind it).

**Known defect (P1-box, accepted).** Free-list links live inside freed small blocks. If a block is freed
through a by-value `Box` whose receiving frame is still executing when the allocator links it into a free
list (owner reclaim of a cross-thread free, or a later magazine flush), Miri's Stacked Borrows and Tree
Borrows report undefined behaviour (protector violation). No native crash or miscompilation is known; the
aliasing models are experimental, and this is not a guarantee that none exists. Re-issuing those bytes while
the freeing frame is live is a separate model limit shared by any allocator on a shared reservation. Tracked
as `docs/CORRECTNESS_OPEN_ITEMS.md` item 164; do not describe this allocator as "Miri-clean" without this caveat.

For the bare `no_std` + `alloc` handle-store core, see
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md); for the full feature matrix, see
[Features matrix](#features-matrix).

---

## Basic usage

Drop-in `#[global_allocator]` — three lines for basic allocation. Every
`Vec` / `Box` / `String` / `HashMap` allocation in your process
(including those made by `tokio`, `rayon`, `serde_json`, etc.) goes
through `sefer-alloc`.
This alone does **not** start autonomous maintenance; an application
depending on ownerless progress must call and handle
`SeferAlloc::start_maintenance()` during initialization.

```rust
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

fn main() {
    let v: Vec<u8> = (0..1024).map(|i| i as u8).collect();
    println!("vector of {} bytes", v.len());
}
```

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
`.pool_segments(n)` or `.pool_byte_cap(n)` constrains only the baseline
retention, not the adaptive target — to bound adaptive retention you must
also set `.adaptive_pool_segments(...)` and/or
`.adaptive_pool_byte_cap(...)`, or set one baseline knob to `0` to
disable the pool entirely — see
[Tuning the small-segment pool](#tuning-the-small-segment-pool-alloc-decommit)
for a latency-oriented opt-in. For RSS-sensitive or container
deployments, see [Configuration](#configuration) below.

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
> [`SeferAlloc::trim_current_thread()`](docs/design/R30_7_TRIM_SCAVENGE_API_DESIGN.md)
> call — the caller-driven API this exact gap motivated (R31-10, task
> #474): call it once your own code knows a burst/phase has ended, and
> it reclaims immediately instead of waiting for either (a) or (b).
> Measured RSS win: **128.0 MiB during idle** for a representative
> burst→trim→idle→burst sequence
> ([`docs/perf/R31_10_TRIM_CURRENT_THREAD_RSS_GATE.md`](docs/perf/R31_10_TRIM_CURRENT_THREAD_RSS_GATE.md)),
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
[`LargeCacheConfig::headroom_bytes`](#configuration). Note also that
`headroom_bytes` (every value in this section) is a decay FLOOR, not an
admission ceiling — see that section for
[`LargeCacheConfig::budget_bytes`](#configuration) if you need an actual
RSS cap.

Full measured methodology (36-arm subprocess-isolated sweep, the
238–241 MiB/heap post-drain floor at the 256 MiB default, and why idle
never triggers a decay tick) lives in
[`docs/perf/R29_13_LARGE_CACHE_RETENTION_GATE.md`](docs/perf/R29_13_LARGE_CACHE_RETENTION_GATE.md) —
this section states the headline facts and the practical remedy; that
report is where the full raw numbers and methodology live.

> **Every Large request (allocation above ~253 KiB `SMALL_MAX`) is
> rounded up to a whole number of 4 MiB `SEGMENT`s before the OS
> reserve+commit — so a 260 KiB request reserves and commits 4 MiB
> (~16× commit amplification).** On Windows the span is committed eagerly
> (reserve then `MEM_COMMIT` — the commit happens at reservation time, not
> on first touch; for Large this is the two-call path —
> `VirtualAlloc(MEM_RESERVE)` of the aligned address space, then
> `VirtualAlloc(MEM_COMMIT)` over the span — via `Segment::reserve`'s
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
> [`docs/perf/OPEN_ITEMS.md`](docs/perf/OPEN_ITEMS.md). Measured on Linux
> (N × 260 KiB live), the address space reserved per object is 8 MiB by
> default and 4.3 MiB with `exact-span-large`: the aligned reservation, not
> the span rounding, dominates there
> ([`docs/perf/R6_T08_LARGE_COMMIT_AMPLIFICATION_PREREG.md`](docs/perf/R6_T08_LARGE_COMMIT_AMPLIFICATION_PREREG.md) §7).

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
| `SmallPoolPolicy::Throughput` | `(8, 32 MiB)` — baseline knobs only; under `production`'s `small-pool-adaptive` (task #282) these do NOT cap the adaptive ceiling, which stays independently at 64 segments / 256 MiB unless you set `adaptive_pool_*` explicitly | **~22 % lower elapsed time**, 9→0 decommit syscalls/run — but ONLY measured on a single-threaded, single-shot 1024 B batch-120 churn-with-teardown workload under the historical fixed-cap config (paired t=8.114, sign 19/20 — [`R27_4`](docs/perf/R27_4_REAL_DEFAULT_AB_GATE.md)) | **discloses a cost**: ~+8 MiB/heap non-decaying small-pool retention (~+255 MiB at 32 heaps — [`R27_3`](docs/perf/R27_3_POOL_RETENTION_GATE.md) §0) — a historical result measured under fixed caps; it is not a retention bound under today's `production`, where the adaptive ceiling is 64 / 256 MiB |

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
| `LargeCachePolicy::LowHeadroom` | `16 MiB` | **discloses a cost**: 12.5-percentage-point large-cache hit-rate loss vs 64/256 MiB (87.5 % vs 100.0 %, exact at 1/8/32 threads — [`R30_6`](docs/perf/R30_6_LARGE_CACHE_HEADROOM_AB_GATE.md) §0.1) |
| `LargeCachePolicy::Trimmed64MiB` | `64 MiB` | full 100.0 % hit-rate parity with the 256 MiB default **at a 64 MiB rounded working set** (~34–37 MiB/heap vs ~238–241 MiB/heap post-drain floor — [`R30_6`](docs/perf/R30_6_LARGE_CACHE_HEADROOM_AB_GATE.md) §0/§8, [`R29_13`](docs/perf/R29_13_LARGE_CACHE_RETENTION_GATE.md) §0) — but **NOT beyond that boundary**: [`R31_1`](docs/perf/R31_1_LARGE_CACHE_HEADROOM_CROSSING_REGIME_GATE.md) measured the tie BREAKING at 128 MiB/288 MiB bursts, paying the SAME 12.5-percentage-point loss as `LowHeadroom` |
| `LargeCachePolicy::Default` | `256 MiB` (`production` default, unchanged) | baseline — the value `SeferAlloc::new(CachedPayloadDecommit::Keep)` already uses |
| `LargeCachePolicy::DiverseTurnover` | `256 MiB` (same floor as `Default`) | profile value remains opt-in configuration; `large-cache-extended` widening is included in `production` — see below |

`LargeCachePolicy::DiverseTurnover` is a named, explicitly opt-in policy
(task #491) for a workload with genuinely diverse, repeatedly-reused
Large-object sizes (more than the base cache's 8 slots) — it is **not** a
blanket throughput default. The `large-cache-extended` widening feature is
included in `production`; selecting the `DiverseTurnover` profile value
remains opt-in configuration. Under the `production` default, adaptive
retention grows the cache up to 256 total slots based on learned reuse,
rather than stopping at the fixed 40 slots. Choosing this policy means
choosing three measured things together,
not a free lunch on any one of them:

- **Turnover win:** hit rate 33.3 % → 100 % on a workload cycling through
  more than 8 repeatedly-reused distinct Large sizes (paired n=20, `t =
  127.776`, sign 20/20, mean ~385.7 µs/op faster —
  [`R31_3`](docs/perf/R31_3_LARGE_CACHE_EXTENDED_REVERIFICATION_GATE.md) §2).
- **Narrow-working-set cost (real, not free):** on a working set that does
  NOT need the wider cache, the widened O(40) scan bound measurably,
  reproducibly costs more than the base 8-slot scan (real-process A/B at
  N=1/2/4: `t = -11.6 / -7.8 / -13.5`; scan-isolated microjudge: 5.01×
  ns/round, 8 vs 40 slots — [`R31_3`](docs/perf/R31_3_LARGE_CACHE_EXTENDED_REVERIFICATION_GATE.md)
  §8). Small in absolute per-operation terms (roughly 100–500 ns per
  alloc+dealloc pair at these N) but real, not noise.
- **Per-heap, NOT process-wide, RSS retention:** the 256 MiB budget bounds
  retention to ~248 MiB PER HEAP (vs ~432 MiB/heap unbounded for `Default`),
  scaling LINEARLY with concurrently-active heap count — `AllocCore` is
  owner-only (neither `Send` nor `Sync`), so there is no cross-heap
  coordination. A thread-per-core server running many heaps under this
  policy multiplies the ceiling: e.g. 32 concurrently-active heaps ≈ 32 ×
  248 MiB ≈ **7.75 GiB** of retained committed memory in the measured
  workload shape, with nothing bounding the process-wide total —
  [`R31_3`](docs/perf/R31_3_LARGE_CACHE_EXTENDED_REVERIFICATION_GATE.md) §4.
  A process-wide shared budget was considered and deliberately NOT built
  (it would be a new cross-heap synchronization point on a path that has
  none today, and its own contention cost would need the same rigor of
  measurement as every other perf claim in this crate — real added scope
  with no standing evidence yet to justify building it speculatively). If
  you run many large-working-set heaps concurrently under this policy,
  compute your own worst case as `(concurrently-active heap count) × (256
  MiB)` and set [`LargeCacheConfig::budget_bytes`](#configuration)
  explicitly per heap if that total is more than your deployment can
  afford.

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
not general (see [`P381_DENSE_LARGE_PARITY_RESULTS.md`](docs/perf/P381_DENSE_LARGE_PARITY_RESULTS.md)).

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
claims. See [`P381_DENSE_LARGE_PARITY_RESULTS.md`](docs/perf/P381_DENSE_LARGE_PARITY_RESULTS.md)
and its generated tables.

Full evidence trail: `docs/perf/OPEN_ITEMS.md` item 30.

### Dense Large workloads: measured recipes

For dense Large workloads (many fresh Large allocations per heap, measured by the
P601 judge), two opt-in recipes are backed by measured data
([`P601_DENSE_NO_PREFAULT_RESULTS.md`](docs/perf/P601_DENSE_NO_PREFAULT_RESULTS.md)
and its generated tables
[`P601_DENSE_NO_PREFAULT_RESULTS_summary.csv`](docs/perf/P601_DENSE_NO_PREFAULT_RESULTS_summary.csv),
CI run 49927553310, measured 2026-12-17; 20 clean pairs per cell, 95 % CI).
Each scenario ran on its own host (no pooling): `large` and `wild` used the
same CPU model (Intel Xeon 6975P-C) on different VMs (AWS), while `large_dense`
(AMD EPYC 7763, Azure) and `phase` (AMD EPYC 9V45, Azure) are different AMD
models — four different hosts in total, so no cross-scenario comparison is
valid; every ratio below is paired against the `sefer` arm of the same
scenario.

These recipes were confirmed on a second, independent run on a different set of
hosts ([`P601_REPLICATE_RESULTS.md`](docs/perf/P601_REPLICATE_RESULTS.md),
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
[`SeferAlloc::with_config(CONFIG)`](#basic-usage) — the same knob pair the P381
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
`SeferAlloc::with_dense_config(SeferDenseConfig::new(CachedPayloadDecommit::Keep).large_cache(..))` with
both dense handles false (`examples/g1_wild_judge/p601_stack.rs`). That
`with_dense_config` path is equivalent to plain `with_config` when both dense
bools are false per code reading (`sefer_config.rs`, `core.rs`), but that
equivalence was NOT measured.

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
  [`P600_STACKED_DENSE_LEVERS_RESULTS.md`](docs/perf/P600_STACKED_DENSE_LEVERS_RESULTS.md))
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
  far above the 1.10 rule — the gap remains (see
  [`OPEN_ITEMS.md`](docs/perf/OPEN_ITEMS.md) card 162).

**Recommended dense preset — `LargeCacheConfig::large_dense(choice)` (opt-in; takes the mandatory `CachedPayloadDecommit` choice).**
`LargeCacheConfig::large_dense(choice)` is one `const fn` preset that takes the mandatory `CachedPayloadDecommit` choice (no default) and applies it to `decommit_cached_payload` — pass `CachedPayloadDecommit::Keep` for the committed-payload baseline — while reproducing the measured `p606_u256k` configuration (design [`P620`](docs/perf/P620_LARGE_DENSE_PUBLIC_PARAMETER_DESIGN.md)): `budget_bytes(2 << 30)`, `headroom_bytes(2 << 30)`, `huge_page_mode(LargeThpMode::Always)`, `huge_page_block_min_bytes(256 << 10)`, `huge_page_extent(ThpExtent::UsablePrefix)`, and the judge pool pin — baseline `pool_segments(4)` / `pool_byte_cap(4 << 22)` (16 MiB) plus, under `small-pool-adaptive`, `adaptive_pool_segments(32)` / `adaptive_pool_byte_cap(32 << 22)` (128 MiB). Every other knob stays at its default, and both dense handles are `false`: plain `SeferAlloc::with_config(LargeCacheConfig::large_dense(CachedPayloadDecommit::Keep))` suffices (no `large-dense-levers`). It is **opt-in only**: `LargeCacheConfig::new(choice)`, `Profile` (with its own explicit choice) and `production` are otherwise unchanged, and explicit setters chained after it win (`.large_dense(CachedPayloadDecommit::Keep).budget_bytes(x)` resolves `x`). `Profile` is orthogonal and never yields this preset.

**When to use:** dense Large workloads whose traffic repeats many fresh Large allocations per heap — the G1 `large_dense` scenario. The preset matches the measured arm composition exactly only in a build carrying `small-pool-adaptive` with the judge escape `WJ_SMALL_POOL_ADAPTIVE_OFF` unset (the measured build shape: `examples/g1_wild_judge/thp.rs:202-217`); without `small-pool-adaptive` the adaptive fields are absent (baseline 4 / 16 MiB), and under the judge escape the judge pins 4 / 16 MiB instead, so exact reproduction does not hold in those builds.

**Honest state (judge layer only; one host class per run):** every number is direct `GlobalAlloc` calls on static `SeferAlloc` instances at the G1 judge layer — **NOT** the installed `#[global_allocator]` chain (unmeasured for this configuration; P454 measured a different chain gap, `docs/perf/OPEN_ITEMS.md:355`). The preset does **NOT** reach time parity vs mimalloc (paired 95% upper <= 1.10 never met: P606 slot 1 upper 1.1427556064440232; P607 upper 1.1209018374333202; P615 runs 1-3 CIs [1.075490, 1.102110] / [1.073444, 1.100306] / [1.075435, 1.101944], letter D fired 3/3 — `P606_SLOT1_COVERAGE_ARMS_RESULTS.md:169`, `P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:212`, `P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md:123,151,179,502`) and does **NOT** close card 162 memory goal: the memory dual-rule breach vs mimalloc remains — P607 ratio 1.116334, delta +226,680,832 bytes (216.179688 MiB) (`P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:165`); P615 run 1 ratio 1.116319 / +226,654,208 bytes (216.154297 MiB), run 2 1.116327 / +226,668,544 bytes (216.167969 MiB), run 3 1.116345 / +226,705,408 bytes (216.203125 MiB) (`P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md:214,242,270`). P614 diagnostics (n=5, NOT timing evidence) put its peak median at 2022.102 MiB vs `sefer` 1942.445 MiB and `mi` 1810.383 MiB (`P614_LARGE_DENSE_RESIDUAL_GAP_READOUT.md:109-112`). The preset still wins vs the uncached `sefer` base on `large_dense` (P606 slot 1 0.693418 [0.682507, 0.704503]; P607 0.394992 [0.387541, 0.402587]), at the guard prices and memory breaches below. Both dense handles (A/B) are closed as non-levers on `large_dense` (outcome C in 3/3 P615 runs, `P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md:502`).

**When NOT to use:** sparse `large`, `wild` and `phase` pay a measured price — P607 time vs `sefer`: `large` 1.637771 [1.588436, 1.688639], `wild` 1.215554 [1.200627, 1.230667], `phase` 1.162642 [1.146403, 1.179111] (`P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:81,91,101`), and memory vs `mi` breaches on `wild` (ratio 2.621576, +720,680,960 bytes / 687.294922 MiB) and `phase` (ratio 1.816258, +468,039,680 bytes / 446.357422 MiB) (`:185,195`); `wild` time on the P615 host class is UNKNOWN (control anchor outside [0.98, 1.02] in 3/3 runs, `P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md:502,514`). Do not use it in memory-sensitive deployments that cannot accept a 2 GiB per-heap budget/headroom plus the pool pin; Windows/macOS, THP `always` hosts and other host classes are unmeasured. It is not a cost-free tuning knob: shrinking the budget is a measured time loss on `large_dense` (parity uppers 2 GiB 1.1209018374333202 -> 1 GiB 1.1426456693207383 -> 512 MiB 1.3059529569230048 -> 256 MiB 1.869266359401489; headroom 512 MiB 1.1864867353073842; THP advised-bytes caps 3.0191624705192632 / 3.2583699644518616 — `P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:265,288-290`). First-config-wins and the two conflict counters are unchanged: a differing THP tuple counts `AllocCore::dbg_thp_tuple_conflicts()` / `AllocStats::thp_tuple_conflicts` and NOT `config_conflicts_total()`; a differing per-heap re-claim counts `config_conflicts_total()`.

**Owner-idle-release mode (opt-in, task #391; `large-cache-idle-release`).**
`LargeCacheConfig::new(CachedPayloadDecommit::Keep).release_after_idle()` selects
`LargeCacheMode::IdleRelease`. The feature is **off by default and is NOT in
`production` or any other bundle** — `production` implies
`large-cache-adaptive`, under which the idle API is deliberately NOT
selectable (the API is cfg-compiled only under
`all(feature = "large-cache-idle-release", not(feature =
"large-cache-adaptive"), not(feature = "numa-aware"))`, so it is unavailable
under both excluded combinations: `large-cache-idle-release` +
`large-cache-adaptive`, and `large-cache-idle-release` + `numa-aware`; the
adaptive learned-target decay timer reuses the same
`last_decay_tick`/mode-dispatch state this mode reinterprets, and
`numa-aware` uses a distinct reservation path with a cfg-excluded THP
release ledger). Selecting the mode changes **no other knob**: `budget_bytes`
unset, `headroom_bytes` 256 MiB, `decay_interval_ms` 1000 ms,
`decay_rate_percent` 10 % all keep their existing defaults; chain further
setters to override individual knobs. The constructor is `const` and
infallible (no config `Result` is introduced).

Semantics (design [`P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md`](docs/perf/P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md),
implementation notes [`P422_IDLE_RELEASE_IMPLEMENTATION_NOTES.md`](docs/perf/P422_IDLE_RELEASE_IMPLEMENTATION_NOTES.md)):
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
[`resolved_decay_interval`](crates/core/sefer-policy/src/large_cache_config.rs)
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
[`P422_IDLE_RELEASE_RESULTS.md`](docs/perf/P422_IDLE_RELEASE_RESULTS.md).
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
[`R30_7_SERVER_SHAPED_THROUGHPUT_PROFILE_AB_GATE.md`](docs/perf/R30_7_SERVER_SHAPED_THROUGHPUT_PROFILE_AB_GATE.md)
§0.1. This comparison's own minimum detectable effect is ≈19 % of the
mean (≈131 ms of a ≈697 ms mean, `crit(p<0.05)=2.101 × se`), so treat the
`~22 %` figure as workload-shape-specific and this null as UNDERPOWERED —
it cannot rule out a real effect up to roughly 15-19 % at this workload's
scale, not a confirmed absence of one (see the same report's §0.2). A
follow-up sweep of the small-pool cap through 8/16/32 on the SAME
8-thread server-shaped workload
([`R31_2`](docs/perf/R31_2_POOL_CAP_THRESHOLD_SWEEP_GATE.md)) found the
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

---

## Configuration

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
| `LargeCacheConfig::large_dense(choice)` (opt-in dense Large preset; takes the mandatory `CachedPayloadDecommit` choice) | One `const fn` preset taking the mandatory `CachedPayloadDecommit` choice and reproducing the measured `p606_u256k` arm: 2 GiB `budget_bytes` + 2 GiB `headroom_bytes`, `Always` THP with 256 KiB minimum and `UsablePrefix` extent, pool baseline 4 segments / 16 MiB plus adaptive ceiling 32 segments / 128 MiB under `small-pool-adaptive`, dense handles `false` | Many fresh Large allocations per heap repeating a working set (`large_dense`) | **Does not close the memory goal:** memory dual-rule breach vs mimalloc remains (P607 ratio 1.116334, +226,680,832 bytes / 216.179688 MiB); time parity upper never <= 1.10; sparse `large`/`wild`/`phase` pay time/memory prices; up to 2 GiB retained per heap; exact reproduction only in the measured `small-pool-adaptive` build with `WJ_SMALL_POOL_ADAPTIVE_OFF` unset | A dense Large workload whose own time+RSS measurement accepts the trade-off; see the dense recipes paragraph below |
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
| `.decommit_cached_payload: CachedPayloadDecommit` (mandatory choice; no default — passed to `LargeCacheConfig::new(choice)`; `.decommit_cached_payload(bool)` overrides explicitly) | A freed Large block keeps its cache slot, VA reservation and byte accounting, but under `Release` the payload pages are returned to the OS at deposit: Linux/Android `MADV_DONTNEED` (lazy re-fault as zero pages), Windows `MEM_DECOMMIT` with a hit-path `recommit` before writes (refusal releases the slot and falls back to a fresh mapping or null); Darwin/BSD/miri/mock are no-ops; `Keep` (former `false`) leaves the cached payload committed as before | RSS-sensitive workloads whose peak is retained-but-free cached Large payload | A cache hit re-faults (Linux) or recommits (Windows) the payload before writing; THP backing is not restored on reuse | Cache deposits dominate peak RSS and next-use latency matters less; choose `Keep` for RSS-insensitive latency-critical Large churn |
| `.huge_page_realloc_min_bytes` (**implemented; measured in P410; still opt-in, default `None`**) | Optional minimum (`Option<usize>`, default `None`) for fresh `ReallocMove` destinations only. `None` inherits the global minimum; `Some(0)` is valid. Ordinary allocations keep the global minimum; the origin filter runs first and can make this knob inactive. The first explicit config publishes the whole tuple; a runtime policy publication supersedes it for later fresh reservations. Later differing explicit configs are ignored and counted in `AllocStats::thp_tuple_conflicts` / `AllocCore::dbg_thp_tuple_conflicts()` (separate from `config_conflicts_total()`, which counts per-heap re-claim/fallback large-cache/pool policy mismatches; identical re-publication adds none). P410's synthetic direct-call G1 judge changed only the realloc minimum to 1 MiB; primary instrumented `realloc_wall_ns/ops` ratios (`sefer_rmmin1/sefer`) were 0.5748 [0.5624; 0.5876] cold x2, 0.5550 [0.5385; 0.5721] warm x2, and 0.9608 [0.9347; 0.9876] x1p25 (zero advice attempts). Timing arms are paired within each job/host; jobs used different hosts, so do not compare across jobs. [P410 results](docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md). P609's installed `#[global_allocator]` `realloc_x2_warm` job (one host per job, installed global allocator layer; the cause of the residual gap is not established) measured `sefer_hpbmin1` (`huge_page_block_min_bytes(1 MiB)` only): `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer/mi` 2.8516, `sefer_hpbmin1/mi` 1.4602 (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`), and the `huge_page_realloc_min_bytes(1 MiB)` arm `sefer_rmmin1/sefer` 0.5246 [0.5200; 0.5291] (line 116); enable only after measuring your own realloc chain and RSS. | Large-buffer realloc chains | A lower minimum can increase sparse-workload memory; the advised-byte budget is not an RSS cap | Use only when realloc destinations need a different threshold, and measure your own chain and RSS; see [`P410_REALLOC_MOVE_THP_MIN_DESIGN.md`](docs/perf/P410_REALLOC_MOVE_THP_MIN_DESIGN.md) |

Three facts that the table cannot show:

- **The large cache keeps at most 8 base blocks per heap** (40 with `large-cache-extended` alone; with the `production` default `large-cache-adaptive`, it can open learned extension slots up to 256 total). A cached block serves a request that is no larger than it and at least half its size. When all addressable slots are full, a free gives the oldest cached block back to the OS, whatever the headroom. Without adaptive retention, a program that frees and re-allocates a working set of more than 8 Large blocks re-faults most of it every round: 47.6× (Windows) and 63.1× (Linux) slower than mimalloc for 128 × 16 MiB in
  [`docs/perf/J11_BIG_BLOCK_JUDGE_MAP.md`](docs/perf/J11_BIG_BLOCK_JUDGE_MAP.md). Raising `headroom_bytes` does not
  change that; the slot count does.
- **Retention is per heap.** With one heap per active thread, every number above multiplies by the number of threads
  that use that kind of memory (see [Where each setting's memory sits](#where-each-settings-memory-sits)).
- **Nothing is released while the process is idle.** Decay runs from allocator calls. To give memory back at a known
  point, call `SeferAlloc::trim_current_thread()` from that thread (its large cache, pool and parked magazines). The
  worker started by `SeferAlloc::start_maintenance()` reclaims heaps no thread currently owns; it does not take over
  a live thread's caches (see [Memory policy](#memory-policy--read-this-before-you-deploy-seferallocnewchoice)).

**Learned retention (enabled by `production` via Cargo feature `large-cache-adaptive`).** The fixed 8 slots are the
wrong size for a program that frees and re-allocates a big working set, and the right size depends on the program. The heap learns it: an allocation that misses the cache while a span the cache recently gave back would have served it
is counted as a *mistake*, with the number of bytes given back since that span left as its *distance*. A decaying histogram of
distances yields the retention that would have prevented 90 % of recent mistakes; the cache keeps `headroom_bytes` plus that
learned extra, never more than the heap's own recent peak of live Large bytes, and opens extension slots (up to 256 total)
only under that target. It starts as the base cache (no byte budget unless you set `budget_bytes`). When the habit
stops (an interval with no mistakes and little use of the retained memory) the extra halves each interval and decay releases
3/4 of the excess per step, returning memory toward the `headroom_bytes` floor. To use the old fixed 8-slot behavior, build without `large-cache-adaptive` and `large-cache-extended` (there is no runtime mode switch); use the other `production` features: `alloc-global alloc-xthread alloc-decommit fastbin alloc-segment-directory small-pool-adaptive primordial-lazy-commit compact-segment-prefix`. J14 C2's warm 2 GiB free/re-alloc rounds ran at mimalloc speed (sefer/mi 0.96–1.17) versus 27–67× slower without; its formal NO-GO was solely the Windows many-16x128 MiB A/A cell (0.949–1.000) not containing 1, accepted by the owner on 2026-11-25. The separate Windows A/B found `large` x/base 0.655 (0.602–0.712) and x/mi 0.952 (0.803–1.128); ratios only meaningful (CPU-capped run). See [`docs/perf/P217_ADAPTIVE_PROMOTION.md`](docs/perf/P217_ADAPTIVE_PROMOTION.md) for the bounded interpretation and full data.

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
| `.decay_interval_ms(N)` | `1000` ms | Monotonic elapsed-time period for counting due decay steps, not minimum spacing between invocations. Each eligible clock check processes up to eight due intervals; the timer advances by `due × interval`, retaining the remainder and excess whole-interval debt for later invocations. A step computes the current excess and FIFO-evicts whole spans toward `excess × rate`. A zero interval means "one step per eligible event" under `Lazy` only; under the feature-gated `IdleRelease` mode (`release_after_idle()`) an explicit zero is clamped at config resolution to the default 1000 ms interval. |
| `.decay_rate_percent(N)` | `10` % | Fraction of the excess released per tick, integer percent in `[1, 100]` (clamped). `10` ⇒ release 10 % per tick (self-damping exponential decay); `100` ⇒ flush all excess in one tick. |
| `.peak_retention_bytes(N)` | `768 MiB` | Only with `peak-retention`, inert without it: how many bytes the process may keep above the `production` limits. Rounded down to 32 MiB, at most 8160 MiB; `0` switches the retention off. Each heap charges the shared ledger against its own value. `Release`, an explicit `budget_bytes` or small-pool knob, or a headroom below 256 MiB switch the retention off regardless. |
| `.depot_budget_bytes(N)` | `1 MiB` | Per-heap (per-thread) byte budget for full small-class magazines parked **above** the fixed depot floor, so a free burst larger than one magazine refills from parked magazines instead of round-tripping through segment free lists. `0` turns the overflow off. Rounded down to 256 B, capped at 16,774,912 B. Needs `fastbin` + `alloc-decommit` (ignored otherwise). See [Depot overflow budget](#depot-overflow-budget-fastbin--alloc-decommit). |
| `.decommit_cached_payload: CachedPayloadDecommit` (the `.decommit_cached_payload(bool)` setter remains an explicit override) | no default — mandatory `CachedPayloadDecommit` argument to `LargeCacheConfig::new` (`Keep` / `Release`); `.decommit_cached_payload(bool)` overrides explicitly (`true` -> `Release`, `false` -> `Keep`) | Per-heap first-claim-wins choice (a conflicting later request increments `config_conflicts_total()`): under `Release`, both Large-cache deposit sites decommit the payload range while keeping the slot; a hit still reports non-fresh (so `alloc_zeroed` zeros explicitly), and on Windows the hit path recommits the payload first (a refused recommit releases the slot and falls back to a fresh mapping or null); `Keep` (former `false`) leaves the cached payload committed, reproducing the previous default behavior byte-for-byte. Platform query `Reservation::decommit_reclaims_and_zeroes()` makes Darwin/BSD/miri/mock a documented no-op; Linux/Android re-faults lazily. `budget_bytes`/`headroom_bytes`/decay/`IdleRelease` are unchanged; THP advice is fresh-only so reuse is THP-cold; realloc move destinations and Small-to-Large promotions use the same hit path. P613 cache-off boundary (an UPPER BOUND, one host): `large` −72.80 % (−382.9 MiB), `wild` −19.26 % (−22.2 MiB), `phase` −1.99 % (below the 10 % bar). The P619 measurement slot returned verdict D in all three runs, and the P619 staged default-flip plan is superseded by owner decision 2026-12-21 (task #544 / P623): there is no default to flip; the flag is an explicit per-config choice. See [Decommitting cached Large payloads](#decommitting-cached-large-payloads-decommit_cached_payload-mandatory-cachedpayloaddecommit-choice). |
| `.route_pin_cache_slots(N)` | `32` | Slots of the per-thread cache of route descriptors used when a block is freed on a thread other than the one that allocated it (`alloc-xthread`). Rounded down to a power of two, clamped to `4..=64`. More slots keep a producer that frees into more owner segments off the shared directory lookup, and raise the worst-case memory held by an idle producer thread (≈ 0.29 MiB per slot). Process-wide, first config wins. See [Foreign-free route pin cache](#foreign-free-route-pin-cache-alloc-xthread--alloc-decommit). |
| `.huge_page_after_segments(N)` | `1` | Linux transparent-huge-page hint for growing heaps: from the N-th small segment (4 MiB each, counted over the process) on, a newly reserved small segment is advised `MADV_HUGEPAGE`. The default `1` hints the very first reservation; `0` never hints. Fewer page faults while a heap grows, more resident memory for lightly used segments. Process-wide, first config wins. See [Transparent huge pages](#transparent-huge-pages-linux). |
| `.windows_64k_pages_after_segments(N)` | `33` | Only with `windows-64k-pages`: from the N-th ordinary small segment (4 MiB each, counted over the process) on, 64-bit Windows reserves it with 64 KiB pages, so touching one byte brings in 64 KiB of resident memory. The default keeps the first 32 segments (128 MiB) on 4 KiB pages; `1` starts at the first, `0` never; values above `u32::MAX` act as `0`. Process-wide, first config wins. |
| `.huge_page_mode(M)` | `Always` on Linux (`alloc-decommit`, not `numa-aware`); `Off` on Android (code-supported, unmeasured) and other OSes | Large-block THP policy on the supported ordinary fresh Segment path (`align < SEGMENT`, non-NUMA, `alloc-decommit`): Linux defaults `Always` and attempts `MADV_NOHUGEPAGE` under explicit `Off` (that pin is Linux-only); Android defaults `Off` but is code-supported — an explicit runtime setter may submit positive advice (unmeasured); other unsupported OSes default `Off` and are no-ops. `Always` advises eligible fresh requests (default minimum 8 MiB); explicit `Auto` learns a per-request-size-group share from clean owner-free controls; positive advice is best effort (kernel refusal does not fail allocation or change accounting). `align >= SEGMENT` and NUMA-aware paths are outside this policy. |
| `.huge_page_block_min_bytes(N)` | `8 MiB` | Compares `N` with the **requested** size of a supported fresh Large block; the `usize` is stored without validation or rounding. `0` admits every such request; use `Off` to suppress positive advice. The advised extent is a separate quantity and rounds down to the 2 MiB granule. The six-word policy codec packs as `u64` and saturates on decode, so values are exact on targets with `usize` <= 64 bits; larger values on a hypothetical wider target cannot round-trip above `u64::MAX`. Later differing explicit configs are ignored and counted in `AllocStats::thp_tuple_conflicts` / `AllocCore::dbg_thp_tuple_conflicts()` (separate from `config_conflicts_total()`, which counts per-heap re-claim/fallback large-cache/pool policy mismatches; identical re-publication adds none). P609 installed `#[global_allocator]` `realloc_x2_warm` with 1 MiB minimum only: `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer/mi` 2.8516, `sefer_hpbmin1/mi` 1.4602 (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`; one host per job, installed global allocator layer; the cause of the residual gap is not established). Enable only for a measured dense workload or realloc chain whose own timing/RSS accepts the trade-off. |
| `.huge_page_budget_bytes(N)` | `0` (unlimited) | Upper bound on bytes **advised** by supported-path positive advice and still outstanding, process-wide. It bounds advice, not resident memory. Not the large-cache `budget_bytes`. |
| `.huge_page_gradient(G)` | `LargeThpGradient::CAUTIOUS` | Asymmetric rise/fall rates, slow-mean anchor, floor, gain and curve for `Auto`; ignored by `Off`/`Always`. Presets and normalized custom values are described below. |
| `.huge_page_extent(E)` | `ThpExtent::PayloadPrefix` | Which byte range of an eligible fresh Large mapping the positive advice covers (task #332 stage A): `PayloadPrefix` ends at the 2 MiB floor of the requested block's end (the last huge page's rounding slack is left alone); `UsablePrefix` covers the whole usable (rounded-up) prefix, slack included. The advised range always clamps to the usable span, rounds down to the 2 MiB granule and never extends into `reserved_capacity`. Ignored by `Off`. See [Large-block THP advice](#large-block-thp-advice-linux-default-explicit-overrides). |
| `.huge_page_origins(O)` | `ThpOrigins::Both` | Which allocator origins may apply Large-THP policy on the supported path (task #332 stage A): `Both` (default), `AllocOnly` (fresh allocations only — `alloc`, `alloc_zeroed`, batch, aligned) or `ReallocMoveOnly` (only mappings born of a realloc move: the allocator's own move leg, a foreign move leg, or a Small/medium→Large promotion). A denied origin receives neither positive advice nor a `MADV_NOHUGEPAGE` pin and has no accounting effect. Cache hits and in-place growth never advise regardless. See [Large-block THP advice](#large-block-thp-advice-linux-default-explicit-overrides). |
| `.huge_page_realloc_min_bytes(N)` (**implemented; measured in P410; still opt-in, default `None`**) | `None` (inherit `.huge_page_block_min_bytes`) | Stores a ReallocMove-destination requested-size minimum without validation or rounding; `Some(0)` is valid. Ordinary Alloc uses the global minimum. The origin filter runs first and can make this inactive. The first explicit config publishes the whole tuple, while runtime publications supersede/update runtime policy for subsequent fresh reservations. Later differing explicit configs are ignored and counted in `AllocStats::thp_tuple_conflicts` / `AllocCore::dbg_thp_tuple_conflicts()` (separate from `config_conflicts_total()`, which counts per-heap re-claim/fallback large-cache/pool policy mismatches; identical re-publication adds none). Values pack as `u64` and saturate on decode (same >64-bit `usize` caveat as above). In the P410 synthetic direct-call G1 judge, `sefer_rmmin1` changed only this handle to 1 MiB; primary `realloc_wall_ns/ops` timing included `bench-internals` instrumentation, with paired ratios vs `sefer` 0.5748 [0.5624; 0.5876] cold x2 and 0.5550 [0.5385; 0.5721] warm x2. Arms are paired within jobs; jobs used different hosts. [P410 results](docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md). P609's installed `#[global_allocator]` `realloc_x2_warm` job (one host per job, installed global allocator layer; the cause of the residual gap is not established) measured `sefer_hpbmin1` (`huge_page_block_min_bytes(1 MiB)` only): `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer/mi` 2.8516, `sefer_hpbmin1/mi` 1.4602 (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`), and the `huge_page_realloc_min_bytes(1 MiB)` arm `sefer_rmmin1/sefer` 0.5246 [0.5200; 0.5291] (line 116); enable only after measuring your own realloc-chain timing and RSS. |
| `.mode(M)` | `Lazy` | Decay trigger. **`Lazy`** is event-driven: above headroom, the first eligible call primes a nonzero-interval timer; subsequent clock checks occur every 64th eligible large alloc/free and process bounded catch-up inline. A zero interval bypasses the stride and runs one step per eligible call, including the first — **Lazy semantics only**: under the feature-gated `IdleRelease` mode an explicit zero instead resolves to the default 1000 ms interval (clamped at config resolution). No background thread, idle process pays nothing. `LargeCacheMode` is `#[non_exhaustive]`, leaving room for a future background-scavenger mode as a non-breaking addition. |
| `LargeCacheConfig::large_dense(choice)` | fixed preset taking the mandatory `CachedPayloadDecommit` choice (no default; pass `CachedPayloadDecommit::Keep` for the committed-payload baseline) | Returns the fixed measured `u256k` composition: 2 GiB budget/headroom, `Always` @ 256 KiB minimum, `UsablePrefix` extent, pool baseline 4 / 16 MiB plus adaptive ceiling 32 / 128 MiB under `small-pool-adaptive`, all other knobs at defaults, dense handles `false`, and `decommit_cached_payload` set to `choice`. Explicit setters chained after it win (`.large_dense(CachedPayloadDecommit::Keep).budget_bytes(x)` resolves `x`). Judge-layer measured trade-off, scope and when NOT to use: the dense recipes paragraph above and `docs/perf/P620_LARGE_DENSE_PUBLIC_PARAMETER_DESIGN.md`. |

The table lists the `LargeCacheConfig` methods that set a number directly. The empty-segment pool is set through
`.pool(SmallSegmentPoolConfig::new().pool_segments(N).pool_byte_cap(B))` (baseline default **4 segments / 16 MiB**; under
`production`'s `small-pool-adaptive` these baseline knobs do NOT bound the adaptive retention ceiling — chain
`.adaptive_pool_segments(...)` / `.adaptive_pool_byte_cap(...)` for that; see
[Tuning the small-segment pool](#tuning-the-small-segment-pool-alloc-decommit)) and the named bundles of
`SmallPoolPolicy` / `LargeCachePolicy` through [`Profile`](#named-profiles-profile-alloc-decommit).

### Large-cache dense-placement handles (P481, opt-in, default off)

Two further Large-cache handles exist under the default-off feature `large-dense-levers`
(NOT in `production`). They are NOT `LargeCacheConfig` knobs (adding fields to that type
would break exhaustive struct literals — P395 §6): they are the two bools of the additive
`SeferDenseConfig` wrapper, installed through the additive constructor
`SeferAlloc::with_dense_config(SeferDenseConfig)` (readable form in
`tests/p481_dense_config_first_wins.rs`). Each bool is process-level, first-config-wins:
the first successful cold bind/fallback materialisation settles it; later configs with a
different value are absorbed and (under `bench-internals`) counted in
`P481_DENSE_CONFIG_CONFLICTS`; passive readback via
`SeferAlloc::dbg_large_dense_readback()` and counters via
`SeferAlloc::dbg_large_dense_counters()`. Default chains (`new(choice)`/`with_config(...)`) settle both config cells to `false` via the if-unset publication,
which happens only after a successful cold
bind/fallback materialisation — this settlement is not itself a
conflict-counting path. With both values `false` the default build issues
no OS call and no selector work beyond what existed before.

| Handle (default `false`) | What it does | Costs / risks | When to consider |
|---|---|---|---|
| `.prefault_fresh_large(true)` (Handle A) | After the normal THP advice, a fresh ORDINARY Large reservation (never a cache hit, never a `ReallocMove` destination; `align < SEGMENT`, non-NUMA) is prefaulted with `madvise(MADV_POPULATE_WRITE)` over EXACTLY the full base pages inside the requested payload — start at the payload offset, length `floor(size/page)*page`: no header prefix, no partial tail page, and a request smaller than one base page skips without any OS call or counter movement. Supported Linux only (Android, like every other non-Linux target, is unsupported and returns the typed refusal; kernels older than 5.14 reject the advice). | Up to the requested payload size of extra resident memory per fresh Large block, immediately (vs lazily over time); one syscall per fresh reservation. ANY refusal — unsupported platform, kernel `EINVAL`, validation — is counted (`P481_PREFAULT_REFUSALS`) and silently absorbed: lazy touching resumes and the allocation contract, THP policy, cache and free behavior are unchanged. | Latency-sensitive dense large workloads where first-touch fault storms on fresh Large blocks dominate (e.g. large-buffer bursts); measure your own RSS and timing. |
| `.prefer_used_large_prefix(true)` (Handle B) | Among EQUAL best-fit Large-cache candidates of one heap and the same `usable_size`, the slot with the GREATEST previously issued/requested payload prefix wins the tie (dense placement), instead of the historical first-slot tie-break. The history belongs to the cache reservation and resets when that reservation is released. Bench counters: independent cache-hit count (`P481_PREFIX_HITS`) and how often the ON selector chose a different slot than the first-slot tie-break (`P481_PREFIX_TIE_DEVIATIONS`). | ONLY a dense-placement hint — no guarantee that the recorded prefix is touched, resident, or zero. Verified storage cost after the `NonNull` niche representation fix: the history adds +0 bytes per base cache slot versus the prior 56-byte `Option<CachedLarge>` and does not grow `HeapCore` beyond its existing 9472-byte pin; selector scans equal candidates when ON (and one flag read per Large allocation). With the handle off the first-slot tie behavior is preserved exactly; while the handle is ON under `large-cache-adaptive` the exact-fit early break is SUPPRESSED so every equal best-fit candidate is considered (while OFF the historical first-slot early exit is preserved byte-exactly). | Workloads that repeatedly reuse large buffers of the same span with varying requested sizes, where denser in-slot reuse may reduce TLB/page-table pressure; measure your own workload. |

No performance or RSS benefit is claimed for either handle; the P481 instrumentation
exists so a later judge can measure activation and deviation rates
(`crates/core/sefer-alloc-core/src/alloc_core/large_dense_flags.rs`).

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
| class tables of dense small segments (Linux, no setting) | per process | up to 256 KiB per 4 MiB segment of blocks below 1 KiB that was ever live at once | nothing: freed tables are reused, never returned to the OS |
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
`config_conflicts_total()`.

**Reading the settings back.** What a request resolved to is not always what was asked for (the pool is the
minimum of two numbers; values are clamped, rounded or ignored on a recycled heap). With `bench-internals` +
`internals` the effective values are observable through the real `#[global_allocator]`:
`SeferAlloc::dbg_current_pool_cap()` (pool), `dbg_current_depot_overflow()` (depot), `dbg_current_large_cache_budget()`
(large cache) and `RoutePin::dbg_route_pin_cache_slots()` (route cache); `LargeCacheConfig::dbg_resolved_*` resolve a
config without allocating (including `dbg_resolved_decommit_cached_payload()`); `SeferAlloc::dbg_current_large_cache_runtime_config()` exposes the resolved `decommit_cached_payload` (`CachedPayloadDecommit`) field of the bound heap; the resolved `resolved_decommit_cached_payload()` / `dbg_resolved_decommit_cached_payload()` bool maps `Keep` -> `false` and `Release` -> `true`. A benchmark that sweeps a setting must report these read-backs per arm.

The model is **"allocate fast, release slowly"**: each tick removes a
constant fraction of the current excess, so the cache approaches the
headroom aggressively when far above it and gently when near it —
self-damping, no oscillation. An idle process pays nothing (the tick
is gated by the very next large alloc/free).

Bounded catch-up is the accepted [R34-11 design](docs/perf/R34_11_CATCHUP_DECAY_GATE.md#1-the-fix-code-change).
After a long idle, more than eight due intervals leave debt for later eligible
clock checks: another batch can run without a fresh full interval after the
previous batch. Calls at or below headroom do not advance the timer, so returning
excess can encounter that debt. This is not a per-batch minimum-spacing guarantee.


`SeferAlloc::new(choice)` is equivalent to
`SeferAlloc::with_config(LargeCacheConfig::new(choice))`; the `CachedPayloadDecommit`
choice is mandatory (no default; for example `CachedPayloadDecommit::Keep`). Want to set
values from env / CLI / a config file? Read them in your own code and
pass to the builder — the allocator is intentionally agnostic.

Full reference + a worked tokio server example + how to verify the
config is live: **[`docs/INTEGRATION.md`](docs/INTEGRATION.md)**.

---

## Two independent APIs, one package

`sefer-alloc` also ships `Region<T>` — a typed handle store for
slot-storage use cases, independent of the `SeferAlloc` allocator below.
`Region<T>` is a thin typed membrane over a third-party
[`slotmap::SlotMap`](https://crates.io/crates/slotmap); it shares no
backing memory, no segment substrate, and no allocator invariants with
`SeferAlloc`. Generational handles instead of pointers; a stale handle
returns `None`, never UB. This API needs no features beyond the default:

```rust
use sefer_alloc::Region;

let mut region = Region::new();
let a = region.insert("alpha");
let b = region.insert("beta");

assert_eq!(region.get(a), Some(&"alpha"));

region.remove(a);
assert_eq!(region.get(a), None);          // stale handle → None, never UB
assert_eq!(region.get(b), Some(&"beta")); // others stay valid
```

For `no_std` + `alloc` targets, disable the `std` feature:
`sefer-alloc = { version = "0.3", default-features = false }`. The
default build is `#![forbid(unsafe_code)]` at the top; the only
`unsafe` comes from `slotmap`'s core wrapped by a thin typed
membrane. No version-scoped audit record for `slotmap` is tracked by
this project (see `crates/containers/sefer-region/README.md` "## Safety").

`SeferAlloc` (the `#[global_allocator]` below) is a separate, OS-backed
segment allocator: ordinarily SEGMENT-aligned (4 MiB) OS-backed spans,
self-hosted heap metadata, per-thread heaps, and numeric route lookup into
independently pinned sidecars for foreign frees. Small/Primordial remote
publication is a sidecar bitmap bit; Large uses a descriptor state word.
The old segment/heap rings, overflow and intrusive spill are removed.
Over-segment Large alignment uses separate release-token, usable-root and
payload addresses. `Region<T>` above does not
use any of this — it is backed entirely by `slotmap`'s own storage. See
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the 30-minute tour.

Under `production`, the crate becomes `#![deny(unsafe_code)]` and every
`unsafe` lives in named confined seams — never in the
alloc-path body outside them. Each `unsafe` block carries a `// SAFETY:` proof; the
compiler enforces the confinement (a stray `unsafe` outside a named
seam is a hard error). Complete inventory:
[Where unsafe lives](#where-unsafe-lives-the-complete-list).

---

## Target support

This is an explicit support decision, not an accident of whatever happened
to compile last. Metadata/magazine layout bounds, pointer provenance and
`AtomicU64` publication/ownership have not been audited at 32-bit pointer
widths. The header constraint is a page budget
(`size_of::<SegmentHeader>() <= PAGE`), not an exact byte-size pin. The
crate root declares the boundary (decision R2-17,
`docs/reviews/2026-09-22-120730-src-review-xa-round-2.md` §R2-17): any build
with `alloc-core` — and therefore every feature built on it
(`alloc-global`, `production`, `fastbin`, …) — is rejected at compile time on
a non-64-bit target by the gate in `src/lib.rs`. Allocator support for
32-bit pointer widths is a possible future undertaking, not a configuration
toggle: it requires re-deriving the pinned layouts for the target ABI and
re-auditing the atomics, and is scoped out here. The region-only
`Region<T>` surface is unaffected and stays available on 32-bit (std or
no_std). If you see the gate, the marker message to grep for is
`sefer-alloc: allocator features require a 64-bit target`.
Separately, the `experimental` concurrent tier requires `std` and 64-bit
atomics (`target_has_atomic = "64"`) for its `AtomicU64` counters and IDs.
`pinning` and `batch-api` imply `experimental` and inherit this requirement.
Pointer-width atomics (`target_has_atomic = "ptr"`), required by companion
crates, do not imply 64-bit atomics; neither does the allocator's pointer-width
layout gate establish this capability. The crate root explicitly rejects
`experimental` on targets without it, with a diagnostic stating that
`experimental` (including `pinning`, which implies it) requires
`64-bit atomics (target_has_atomic = "64")`. This capability requirement
is not a claim of tested support for every target that satisfies it.

| Target class | Region-only (`Region<T>`) | Allocator (`alloc-core`/`production`/…) |
|---|---|---|
| x86_64 (linux-gnu, windows-msvc) | supported (CI) | supported (CI) |
| aarch64 (linux-gnu via cross, apple-darwin) | supported (CI) | supported (CI: linux-gnu under `qemu-user`, which does not model weak memory; apple-darwin on real hardware) |
| other 64-bit pointer-width targets | expected to work, not CI-tested, no claim | not CI-tested; 64-bit layout gate alone does not establish OS-backend or atomic/provenance support |
| 32-bit pointer-width targets (e.g. i686-*) | supported (std or no_std) | REJECTED at compile time by the R2-17 gate; metadata/magazine bounds, atomics and pointer provenance require a separate 32-bit audit |

The support boundary is pinned in both directions by
`tests/regression_r2_17_64bit_target_gate.rs`: the allocator build must fail
on a 32-bit target with the gate message, and the region-only
`--no-default-features` build must still succeed there. Both rows skip (with
a printed reason) on machines with no 32-bit std target installed; the manual
command sequence is in that file's module doc.

---

## Why bother

Two things, both rare in the same crate.

**Pure Rust, no C / C++ libraries pulled in.** Every comparable allocator in
the ecosystem wraps a C or C++ codebase: `mimalloc` (C++), `jemalloc`
(C, via `tikv-jemallocator`), `snmalloc` (C++), `tcmalloc` (C++). The most
common NUMA crates wrap `libnuma` (C). `sefer-alloc` is 100 % Rust — it
calls into the OS directly (`mmap` / `VirtualAlloc` / `mbind` etc. — the
same syscalls every allocator uses), but it does not link a single C or
C++ library. The only C dependency anywhere in this repository is the
optional `mimalloc` *dev*-dependency used as a baseline in benchmarks; it
is never on a consumer's runtime path. If a Rust-only build matrix matters
to you (cross-compilation, audit perimeter, supply-chain surface),
`sefer-alloc` is one of the few production-track choices.

**Safety claim is structural, not prose.** Most Rust allocators have
`unsafe` smeared across their hot paths and ask auditors to trust the
narrative. `sefer-alloc` makes the claim compiler-enforced: the default
build is `#![forbid(unsafe_code)]` at the top;
the moment any allocator feature (`experimental`, `alloc-core` and
above) is on, the crate switches to `#![deny(unsafe_code)]` and the
confined seams lift it with `#![allow(unsafe_code)]` only inside named
files. The compiler enforces it — a stray `unsafe` outside a named seam is
a hard error in every configuration. The intelligence (placement, free
lists, page maps, segment registries, bin tables, alloc bitmaps, owner
stamping, recycle policy) lives in pure safe integer arithmetic; the hand
(OS aperture, intrusive free-list r/w, NUMA syscalls, the
`unsafe impl GlobalAlloc` trait obligation, the TLS-binding raw-pointer
handoff, the heap-slot table) is split across small audited files.

The workspace extraction **improved the audit story** further: the two
OS-unsafe sub-problems (virtual-memory aperture and NUMA syscalls) are now
independently-publishable crates (`aligned-vmem` and `numa-shim`), each with
a single responsibility, a small line count, and their own `cargo test`. An
auditor who wants to verify the OS-memory unsafe can read those two crates
in isolation — they do not have to navigate the full allocator codebase.

The complete inventory by feature is in
[Where unsafe lives](#where-unsafe-lives-the-complete-list) below.

The performance is honest (numbers from a single Windows dev host with
criterion `sample_size(10)` — see [Performance](#performance) for the
disclaimer):

- On **large alloc/free** (`alloc_large` / `dealloc_large`) sefer-alloc is
  **~12–35× faster than `mimalloc`** (4/16/64 MiB) via the OPT-E large-segment
  cache — a 4 MiB cycle is ~59 ns vs mimalloc's ~716 ns, and ~302× faster than
  `System` (measured 2026-07-06, see [docs/ALLOC_BENCH.md](docs/ALLOC_BENCH.md)).
  Preconditions for these headline ratios: same-size reuse inside the decay
  window with a size factor ≤ 2× (the OPT-E cache holds 8 committed slots) —
  do not extrapolate them to mixed-size or cold-first-touch workloads, where
  the cache misses and the numbers regress to OS-round-trip cost.
- On **single-thread small-class churn** (the reuse pattern) it **beats
  `mimalloc` at 256 B and above** on the realistic writing pattern (256 B
  1.57×, 1024 B 8.59× faster; 16 B and 64 B are within-noise ties on this
  run) after the P0–P6 perf arcs, the round4 remediation batch, Round7–9
  (directory + lazy-commit + Large fresh-zero-skip), and Round10–13
  (class-aware dirty routing promoted to `production` in R13-9)
  (measured 2026-07-23 via `npm run bench:table`, post-Round13, see
  [docs/ALLOC_BENCH.md](docs/ALLOC_BENCH.md)). The old
  256 B churn loss was **eliminated in P6 (Э6)** — its cause was a stale
  per-heap key in the block body (not the M2 bitmap), now removed; M2 was
  strengthened in the process. On cold first-touch of tiny blocks the P3
  bump-direct carve removed the tautological round-trip; the current
  measurement shows a 2.4–2.7× cold gap at 16 B/256 B and **parity at 64 B**
  (16 B 2.37×, 256 B 2.71× slower, 64 B 1.00× faster — a noisy single-host
  run, see the Warm bulk burst table below); the residual is honest per-block
  page-fault work, called out in
  [`docs/ALLOC_BENCH.md`](docs/ALLOC_BENCH.md).
- On **realloc** the 0.3.0 X-arc (OPT-G in-place Large growth) still wins, at
  a more modest margin than first published: `realloc_grow_geometric`
  (64 B→4 MiB) is **~1.8× faster than `mimalloc`** (~238 µs vs ~431 µs) and
  ~12× faster than `System` (a path-activation-oracle re-verification found
  the chain's final 2 MiB→4 MiB grow exceeds the committed span and copies —
  see the R34-23 gate,
  [`docs/perf/R34_23_REALLOC_AND_VEC_GATE.md`](docs/perf/R34_23_REALLOC_AND_VEC_GATE.md));
  `realloc_grow_neighbour_pressure` (formerly `realloc_in_place_unfavorable`;
  renamed for honesty — after OPT-G the neighbours no longer block sefer's
  in-place growth) is confirmed and even better than first published: **~3,350×
  faster** (~400 ns vs ~1.34 ms) — every Large growth step that fits the
  committed 4 MiB span is a header update returning the same pointer.
- On **MT cross-thread** (`malloc_macro` larson/mstress) it is competitive
  with `mimalloc`, leading at T≥2 (historical 0.2.0 shape).

The verification stack is also honest: proptest differential against a
reference model, miri with strict-provenance, ThreadSanitizer (×3 clean runs),
Valgrind memcheck (clean), aarch64 (qemu), libFuzzer, soak / RSS /
tokio-burn-in harnesses. The [Verification evidence](#verification-evidence)
section records the current file inventory and spells out what each layer
actually proves.

---

## Architecture & principles

### Two independent APIs, one package

`Region<T>`/`Handle<T>` and `SeferAlloc` share NO backing memory — corrected
2026-08-09 per the static release audit's F5
(`docs/reviews/2026-08-09-sefer-region-static-release-audit.md`); an earlier
version of this section drew both as reaching into the same `HeapCore`/
`AllocCore`/`SegmentTable` box via a shared Cartographer, which was false.

```
         ┌───────────────────┐         ┌────────────────────────┐
         │  Region<T>        │         │  SeferAlloc           │
         │  Handle<T>        │         │  #[global_allocator]   │
         │  (safe membrane,  │         │  (unsafe trait impl)   │
         │  wraps slotmap,   │         │                        │
         │  own storage)     │         │                        │
         └───────────────────┘         └──────────┬─────────────┘
                                                   │
                                                   ▼
                                    ┌─────────────────────────────────────────────────────┐
                                    │  HeapCore (registry + stamp + xthread routing)      │
                                    │  AllocCore (single-thread alloc/dealloc/realloc)    │
                                    │  SegmentTable + page_map + bin_table + alloc_bitmap │
                                    │  RouteDirectory + terminal sidecar ingress         │
                                    │                                                     │
                                    │  Hand (confined-unsafe seams):                      │
                                    │    os::      mmap/VirtualAlloc, decommit/recommit   │
                                    │    node::    intrusive free-list pointer r/w        │
                                    │    numa::    mbind / VirtualAllocExNuma (opt-in)    │
                                    └─────────────────────────────────────────────────────┘
```

Only `SeferAlloc` reaches into the OS-backed segment substrate — via the safe
Cartographer plus the documented `unsafe impl GlobalAlloc` aperture. `Region<T>`
is a separate, independent typed API entirely backed by third-party
`slotmap::SlotMap`; it never touches the Cartographer, the segment substrate,
or the Hand. The Hand is always the same three modules within `SeferAlloc` —
there is no second copy of `mmap` somewhere else in the crate, and `Region<T>`
has no `unsafe` of its own at all (`#![forbid(unsafe_code)]`).

### Three organs

| Organ | Responsibility | Safety |
|---|---|---|
| **Cartographer** | All placement / free-list / page-map / segment-registry / bin-table / alloc-bitmap / decommit-policy / NUMA-preference logic. Pure integer arithmetic over indices and offsets. Never touches raw memory. | safe |
| **Membrane** | The typed APIs (`Handle<T>`, `Region<T>`, `AllocCore::alloc`, `SeferAlloc::alloc`). Total — cannot express UB at the type level. | safe |
| **Hand** | The confined-`unsafe` seams that touch raw memory. Each is a single audited file; every `unsafe { ... }` block carries a `// SAFETY:` proof. | confined |

The deliberate inversion: all the intelligence lives in the safe Cartographer,
so the Hand stays mechanical and small. Verification is over a total Membrane
and an integer algorithm, not a tangle of pointer math.

### Workspace: 20 members (root + 19 companions)

There are 20 workspace members total: the root `sefer-alloc` package plus 19 companions—17 published crates, the unpublished `sefer-alloc-api` helper, and repository-only `ghost-lint`.

```
sefer-alloc
 ├── sefer-alloc-api   (crates/core/sefer-alloc-api)             — unpublished Rust 1.100 `Allocator` helper
 ├── sefer-policy       (crates/core/sefer-policy)                   — allocator POLICY layer (config types, Large-THP policy runtime) (feature: alloc-core)
 ├── sefer-alloc-core   (crates/core/sefer-alloc-core)       — the extracted AllocCore segment substrate (P2.2: former `src/alloc_core` tree) (feature: alloc-core)
 ├── sefer-registry     (crates/core/sefer-registry)             — heap registry, leases, cross-thread routing and primordial fallback (P2.3; feature: alloc-global)
 ├── sefer-segment      (crates/core/sefer-segment)             — segment/route substrate (SegmentTable, route directory, sidecar bitmap) (feature: alloc-core)
 ├── sefer-region       (crates/containers/sefer-region)             — typed handle store (Handle<T>/Region<T>)
 ├── sefer-concurrent   (crates/containers/sefer-concurrent)    — legacy/research concurrent tier (feature: experimental/pinning)
 ├── aligned-vmem       (crates/platform/aligned-vmem)               — OS virtual-memory aperture           (feature: alloc-core)
 ├── sefer-platform     (crates/platform/sefer-platform)     — fatal/process-exit + SEGMENT OS aperture (feature: alloc-core)
 ├── numa-shim          (crates/platform/numa-shim)               — NUMA detection + binding             (feature: numa-aware)
 ├── malloc-bench-rs    (crates/bench/malloc-bench-rs)       — portable GlobalAlloc bench harness   (standalone, dev-only)
 ├── once-ptr-cell      (crates/primitives/once-ptr-cell)      — lazy CAS-published pointer cell      (feature: alloc-core)
 ├── size-classes       (crates/primitives/size-classes)       — const-built size-class tables + lookup (feature: alloc-core)
 ├── sefer-ghost        (crates/primitives/sefer-ghost)         — checking-build-only ghost_assert!/ghost_event! (always: not feature-gated)
 ├── tagged-index-stack (crates/primitives/tagged-index-stack) — ABA-tagged free-index stack          (verification-only: loom/kani; not a runtime dep)
 ├── globalalloc-model  (crates/verify/globalalloc-model)  — differential op-stream test harness   (standalone, dev-only)
 ├── proc-memstat       (crates/platform/proc-memstat)       — same-instant RSS / commit self-probe (standalone, dev-only)
 └── proc-probe         (crates/platform/proc-probe)         — RESULT key=value stdout protocol     (standalone, dev-only)
```

`sefer-alloc-api` is standalone and does not contribute to the root runtime feature graph. `malloc-bench-rs`, `globalalloc-model`, `proc-memstat`, and `proc-probe` are not in sefer-alloc's runtime dependency tree — they are dev-only / example infra. Runtime and opt-in dependencies are pulled in under the feature gates noted above (`alloc-core`, `alloc-global`,
`numa-aware`), `sefer-concurrent` under `experimental`/`pinning`, and
`sefer-region` plus `sefer-ghost` unconditionally (`sefer-ghost` compiles to no
code in production builds). `tagged-index-stack` is verification-only (not a
runtime dependency).

(A former crate, `ring-mpsc` — a standalone bounded MPSC index ring
+ DirtyRouter — was removed from the workspace: it had zero production
consumers; its old proposed ring replacement was investigated and found
NO-GO before the terminal-sidecar cutover, see
`docs/crate_extraction/CRATE_P4_FOLLOWUP_NOGO.md`.)

P2.3 leaves `src/registry/mod.rs` as the root re-export facade; the
implementation and unsafe seams live in `sefer-registry`. Root TLS and
`GlobalAlloc` dispatch stay in `sefer-alloc`.

Per-crate status:

| crate | crates.io | docs.rs |
|---|---|---|
| `sefer-alloc-api` | Not yet published (opt-in adapter package) | Not published |
| `sefer-policy` | [![Crates.io](https://img.shields.io/crates/v/sefer-policy.svg)](https://crates.io/crates/sefer-policy) | [![Documentation](https://docs.rs/sefer-policy/badge.svg)](https://docs.rs/sefer-policy) |
| `sefer-region` | [![Crates.io](https://img.shields.io/crates/v/sefer-region.svg)](https://crates.io/crates/sefer-region) | [![Documentation](https://docs.rs/sefer-region/badge.svg)](https://docs.rs/sefer-region) |
| `sefer-concurrent` | [![Crates.io](https://img.shields.io/crates/v/sefer-concurrent.svg)](https://crates.io/crates/sefer-concurrent) | [![Documentation](https://docs.rs/sefer-concurrent/badge.svg)](https://docs.rs/sefer-concurrent) |
| `aligned-vmem` | [![Crates.io](https://img.shields.io/crates/v/aligned-vmem.svg)](https://crates.io/crates/aligned-vmem) | [![Documentation](https://docs.rs/aligned-vmem/badge.svg)](https://docs.rs/aligned-vmem) |
| `numa-shim` | [![Crates.io](https://img.shields.io/crates/v/numa-shim.svg)](https://crates.io/crates/numa-shim) | [![Documentation](https://docs.rs/numa-shim/badge.svg)](https://docs.rs/numa-shim) |
| `malloc-bench-rs` | [![Crates.io](https://img.shields.io/crates/v/malloc-bench-rs.svg)](https://crates.io/crates/malloc-bench-rs) | [![Documentation](https://docs.rs/malloc-bench-rs/badge.svg)](https://docs.rs/malloc-bench-rs) |
| `once-ptr-cell` | [![Crates.io](https://img.shields.io/crates/v/once-ptr-cell.svg)](https://crates.io/crates/once-ptr-cell) | [![Documentation](https://docs.rs/once-ptr-cell/badge.svg)](https://docs.rs/once-ptr-cell) |
| `size-classes` | [![Crates.io](https://img.shields.io/crates/v/size-classes.svg)](https://crates.io/crates/size-classes) | [![Documentation](https://docs.rs/size-classes/badge.svg)](https://docs.rs/size-classes) |
| `sefer-ghost` | [![Crates.io](https://img.shields.io/crates/v/sefer-ghost.svg)](https://crates.io/crates/sefer-ghost) | [![Documentation](https://docs.rs/sefer-ghost/badge.svg)](https://docs.rs/sefer-ghost) |
| `tagged-index-stack` | [![Crates.io](https://img.shields.io/crates/v/tagged-index-stack.svg)](https://crates.io/crates/tagged-index-stack) | [![Documentation](https://docs.rs/tagged-index-stack/badge.svg)](https://docs.rs/tagged-index-stack) |
| `globalalloc-model` | [![Crates.io](https://img.shields.io/crates/v/globalalloc-model.svg)](https://crates.io/crates/globalalloc-model) | [![Documentation](https://docs.rs/globalalloc-model/badge.svg)](https://docs.rs/globalalloc-model) |
| `proc-memstat` | [![Crates.io](https://img.shields.io/crates/v/proc-memstat.svg)](https://crates.io/crates/proc-memstat) | [![Documentation](https://docs.rs/proc-memstat/badge.svg)](https://docs.rs/proc-memstat) |
| `proc-probe` | [![Crates.io](https://img.shields.io/crates/v/proc-probe.svg)](https://crates.io/crates/proc-probe) | [![Documentation](https://docs.rs/proc-probe/badge.svg)](https://docs.rs/proc-probe) |

### Where `unsafe` lives (the complete list)

The extraction **improved the audit story**, not just reorganised code.
An auditor who wants to verify the OS-memory unsafe no longer has to read
through a large general-purpose allocator crate — they can audit `aligned-vmem`
(OS aperture) and `numa-shim` (NUMA syscalls) independently.

Source of truth: `grep -rnE '^\s*#!?\[allow\(unsafe_code\)\]' src/ crates/`
— **two tiers in one command**: `#![...]` matches are module-level seams
(tier 1); `#[...]` matches are item-scoped allows (tier 2), including
unsafe declarations and scoped blocks. Both are comment-proof: `^\s*#!?\[` requires
the line to begin with the attribute, not a `//` prefix.
[The linked root crate header](src/lib.rs) points to this README section and
the source command above; the tables below are complete for both trees and
both tiers. The allow inventory does not
list crates with no matching attributes: `sefer-policy` owns safe policy
arithmetic and atomics; `sefer-region` delegates generational storage to
`slotmap`; `size-classes` owns pointer-free size-class arithmetic; `sefer-ghost`
owns checking-build macros and an atomic shadow table; and `proc-probe` is a
safe protocol and re-export layer over `proc-memstat`.

#### Tier 1 — module-level seams

| File | Sites | Audit notes |
|---|---:|---|
| [`src/global/exact_object/exact_shard.rs`](src/global/exact_object/exact_shard.rs) | 1 | Opt-in prototype (`exact-object-proto`, not in `production`): out-of-object descriptor array in raw `System` memory under a shard spinlock. |
| [`src/global/exact_object/narrow.rs`](src/global/exact_object/narrow.rs) | 1 | Opt-in prototype (`exact-object-proto`, not in `production`): exact `System` alloc/free of narrow requests with the original pointer and Layout. |
| [`src/global/sefer_alloc/batch.rs`](src/global/sefer_alloc/batch.rs) | 1 | The `batch-api` `alloc_batch`/`dealloc_batch` `unsafe fn` boundary pair — resolves the per-thread heap once, delegates to `HeapCore::alloc_batch`/`dealloc_batch` |
| [`src/global/sefer_alloc/global_alloc.rs`](src/global/sefer_alloc/global_alloc.rs) | 1 | The `unsafe impl GlobalAlloc` alloc-face seam — the trait obligation + pointer handoff to the `HeapCore` (the registry-resident per-thread heap) |
| [`crates/bench/malloc-bench-rs/src/lib.rs`](crates/bench/malloc-bench-rs/src/lib.rs) | 1 | Raw allocate/free and mailbox-drain helpers for allocator benchmarks. |
| [`crates/containers/sefer-concurrent/src/epoch/hand.rs`](crates/containers/sefer-concurrent/src/epoch/hand.rs) | 1 | The legacy epoch-tier `AtomicSlot<T>` (older experimental concurrent tier, extracted to the `sefer-concurrent` crate and re-exported through sefer-alloc under `experimental`/`pinning`; superseded by `alloc-xthread` for the global allocator path; **deprecated**) |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/large_control/sample_owned_large_residency.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/large_control/sample_owned_large_residency.rs) | 1 | Temporary owning VM adoption for owner-terminal residency sampling; validated original geometry and provenance, with release suppressed so the caller retains ownership |
| [`crates/core/sefer-alloc-core/src/alloc_core/large/large_cache_extended.rs`](crates/core/sefer-alloc-core/src/alloc_core/large/large_cache_extended.rs) | 1 | The lazily-materialised large-cache extension sidecar (owner-only, no `OncePtrCell` — no cross-thread publisher); reserves via `alloc_core::platform::sidecar::reserve`, dereferences via `sidecar::deref[_mut]` |
| [`crates/core/sefer-alloc-core/src/alloc_core/platform/node.rs`](crates/core/sefer-alloc-core/src/alloc_core/platform/node.rs) | 1 | Intrusive free-list node r/w through raw pointers (the generalised "hand" discipline); also `release_segment` thin wrapper |
| [`crates/core/sefer-alloc-core/src/alloc_core/platform/os.rs`](crates/core/sefer-alloc-core/src/alloc_core/platform/os.rs) | 1 | The directory-sidecar trio (`reserve_directory_sidecar` / `read_directory_*`); the SEGMENT OS aperture is `crates/platform/sefer-platform/src/os.rs` (tier-1 seam, re-exported through this file's conduit `pub(crate) use`) |
| [`crates/core/sefer-alloc-core/src/alloc_core/platform/sidecar.rs`](crates/core/sefer-alloc-core/src/alloc_core/platform/sidecar.rs) | 1 | R14-9 (task #294): the shared owner-only lazily-materialised sidecar primitive (`reserve` / `reserve_zeroed_with` / `deref` / `deref_mut`) used by `os.rs`'s `SegmentDirectory` reservation and `large_cache_extended.rs`'s `LargeCacheExtension` reservation |
| [`crates/core/sefer-alloc-core/tests/alloc_core_contract.rs`](crates/core/sefer-alloc-core/tests/alloc_core_contract.rs) | 1 | Member-local allocation, deallocation, and reallocation contract tests. |
| [`crates/core/sefer-registry/src/fallback.rs`](crates/core/sefer-registry/src/fallback.rs) | 1 | The primordial fallback heap — `static mut MaybeUninit<HeapCore>` + atomic-init state-machine + spinlock-guarded `&mut` handout (so the global allocator survives reentrant / early-init / teardown access) |
| [`crates/core/sefer-registry/src/registry/bootstrap/ensure.rs`](crates/core/sefer-registry/src/registry/bootstrap/ensure.rs) | 1 | The process-global `ensure()` accessor, the per-chunk materialisation slow path (`ensure_chunk_slow`), and the test-only dbg hooks (OOM injection, sentinel-rollback probe, slot introspection) |
| [`crates/core/sefer-registry/src/registry/bootstrap/loom_shim.rs`](crates/core/sefer-registry/src/registry/bootstrap/loom_shim.rs) | 1 | R1-07: `--cfg loom`-only const-capable stand-in for `once_ptr_cell::OncePtrCell` (loom's real atomics have no const constructor, so the const `static REGISTRY` initializer needs this shim under loom builds) — `unsafe impl Send`/`Sync` for the `AtomicPtr`-backed cell + three `NonNull::new_unchecked` sites, each proved by the preceding `is_ready` check; never on a loom-modeled interleaving itself |
| [`crates/core/sefer-registry/src/registry/bootstrap/registry.rs`](crates/core/sefer-registry/src/registry/bootstrap/registry.rs) | 1 | The `Registry` struct: `MAX_HEAPS`, per-chunk slot resolution, and process-global metadata. New claims use fallible `slot_or_none` and can reach fallback on chunk OOM; infallible `slot` retains an abort only as an invariant tripwire for already-materialised chunks. |
| [`crates/core/sefer-registry/src/registry/heap_registry/claim.rs`](crates/core/sefer-registry/src/registry/heap_registry/claim.rs) | 1 | file owns the lease-claim path: slot picking + the `FREE → LIVE` CAS (`claim_lease` / `claim_lease_with_config`), OOM push-back, the config-conflict rollback guard, and `HeapLease` (its `Drop` performs the `LIVE → FREE` Release CAS) — the pointer handoff `*mut HeapCore` out of a slot's `UnsafeCell`. The legacy raw-pointer surface (`claim` / `claim_with_config` / `unsafe fn recycle` / `HeapLease::into_raw`) was removed (task #2119) |
| [`crates/core/sefer-registry/src/registry/heap_registry/heap_slot.rs`](crates/core/sefer-registry/src/registry/heap_registry/heap_slot.rs) | 1 | `Sync` impl on `HeapSlot` under the atomic single-writer protocol; slot `UnsafeCell` hand-off, including owner-only Depot storage. `HeapSlot` is deliberately not `Send`. |
| [`crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs`](crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs) | 1 | Genuine System-backed mixed-leaf pointers, owner-only presence bits, and exact layout deallocation after unlink and the last pin. |
| [`crates/core/sefer-segment/src/segment/segment_route/directory/blocks.rs`](crates/core/sefer-segment/src/segment/segment_route/directory/blocks.rs) | 1 | System-backed sorted entry-pointer blocks, the per-shard block index and spare blocks; mutated only under the shard lock. |
| [`crates/core/sefer-segment/src/segment/segment_route/directory/route_directory.rs`](crates/core/sefer-segment/src/segment/segment_route/directory/route_directory.rs) | 1 | System-backed route entries and sidecars; shard-lock pin acquisition prevents load/increment UAF. Numeric foreign-free lookup uses this directory. |
| [`crates/core/sefer-segment/src/segment/segment_route/route_state/shard_lock.rs`](crates/core/sefer-segment/src/segment/segment_route/route_state/shard_lock.rs) | 1 | Non-allocating spin lock guarding route-directory shards; std `Mutex` boxes a pthread mutex on first lock on macOS, which would re-enter the installed global allocator during heap construction. |
| [`crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar.rs`](crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar.rs) | 1 | In-place construction of the pending words and adaptive class map before publication. |
| [`crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs`](crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs) | 1 | Process-lifetime huge-page slab pool of sidecar spans for dense heaps: raw span carve, free-list link in the first word, pages discarded to the OS on release. |
| [`crates/core/sefer-segment/src/segment/segment_table/impl_group/routing/route_slots.rs`](crates/core/sefer-segment/src/segment/segment_table/impl_group/routing/route_slots.rs) | 1 | System-backed owner-only registration handles; unlink before segment OS release without GlobalAlloc recursion. |
| [`crates/core/sefer-segment/src/support/continuation_bounds.rs`](crates/core/sefer-segment/src/support/continuation_bounds.rs) | 1 | Caches segment-relative bounds for owner-only freelist walks. |
| [`crates/core/sefer-segment/src/support/facade/leaf_slab.rs`](crates/core/sefer-segment/src/support/facade/leaf_slab.rs) | 1 | Process-wide pool of sidecar leaf chunks: free-list links stored in free chunks and slab carving under the pool lock; the slab is reserved and advised through `aligned-vmem`. |
| [`crates/core/sefer-segment/src/support/node.rs`](crates/core/sefer-segment/src/support/node.rs) | 1 | Reads and writes intrusive freelist links stored inside freed blocks. |
| [`crates/platform/aligned-vmem/src/lib.rs`](crates/platform/aligned-vmem/src/lib.rs) | 1 | OS reservation, commit, decommit, and release of aligned virtual memory. |
| [`crates/platform/numa-shim/src/lib.rs`](crates/platform/numa-shim/src/lib.rs) | 1 | Direct OS calls for NUMA detection and placement. |
| [`crates/platform/proc-memstat/src/lib.rs`](crates/platform/proc-memstat/src/lib.rs) | 1 | Process memory snapshot via Windows and macOS FFI or Linux `/proc`. |
| [`crates/platform/sefer-platform/src/fatal.rs`](crates/platform/sefer-platform/src/fatal.rs) | 1 | The last message of the process goes to the raw stderr descriptor, without the std lock |
| [`crates/platform/sefer-platform/src/os.rs`](crates/platform/sefer-platform/src/os.rs) | 1 | The SEGMENT-aligned OS aperture moved here by P1.4 (`Segment`, `SEGMENTS_*` counters, reserve/release/commit/decommit wrappers, depot-overflow storage); page-aligned ranges inside allocator-owned reservations |
| [`crates/platform/sefer-platform/src/process_exit.rs`](crates/platform/sefer-platform/src/process_exit.rs) | 1 | The Windows loader-shutdown FFI probe |
| [`crates/primitives/once-ptr-cell/src/lib.rs`](crates/primitives/once-ptr-cell/src/lib.rs) | 1 | Atomic pointer cell `Send`/`Sync` contracts and ready-pointer conversion. |
| [`crates/verify/globalalloc-model/src/lib.rs`](crates/verify/globalalloc-model/src/lib.rs) | 1 | `RawAllocator` implementor contract and the `DoubleFreeOk` consent token. |

#### Tier 2 — item-scoped allows

| File | Sites | Audit notes |
|---|---:|---|
| [`crates/core/sefer-alloc-api/src/lib.rs`](crates/core/sefer-alloc-api/src/lib.rs) | 9 | `GlobalAlloc` callback function pointer and non-unwind trampoline; `Allocator` implementation for SeferAlloc. Each raw pointer dereference/call, `realloc` call and resize copy or tail clear carries a local `// SAFETY:` proof. |
| [`crates/core/sefer-alloc-api/tests/contract.rs`](crates/core/sefer-alloc-api/tests/contract.rs) | 6 | Contract integration tests: direct byte access/deallocation and observing allocated buffers. |
| [`crates/core/sefer-alloc-api/tests/miri_zst.rs`](crates/core/sefer-alloc-api/tests/miri_zst.rs) | 1 | Isolated zero-sized layout/no-op deallocation Miri test. |
| [`src/global/sefer_alloc/sefer_config.rs`](src/global/sefer_alloc/sefer_config.rs) | 3 | TEST-ONLY `dbg_current_peak_retention` (`peak-retention`), `dbg_current_dense_large_gate` (`dense-large-huge`) and `dbg_current_large_region` (`large-region`), all also `bench-internals` + `internals` gated: one scoped `unsafe` deref each of this thread's bound `HeapCore` under the `current_for_trim` contract. |
| [`src/global/sefer_alloc/diag.rs`](src/global/sefer_alloc/diag.rs) | 17 | Exclusive current-heap trim and diagnostic delegation sites, including Task #222's pool reuse, occupancy, and adaptive-ceiling observers, plus the P0-3 cache-mode diagnostic accessor `dbg_current_large_cache_mode` (call-site block into `dbg_large_cache_mode`, mirroring `dbg_current_large_cache_runtime_config`). |
| [`src/global/tls_heap.rs`](src/global/tls_heap.rs) | 1 | `dbg_restore_local_for_test` (R29-7/task #438, gated `bench-internals`) — `unsafe fn` boundary: installs a caller-supplied raw pointer as THIS thread's live TLS `LOCAL` binding; the single-writer contract lives in its `# Safety` doc. R6-T37 moved the file out of tier 1. |
| [`src/global/exact_object/flush_ablate_diag.rs`](src/global/exact_object/flush_ablate_diag.rs) | 1 | P461/P427 flush-ablation end/replay probe (`bench-internals` + `fastbin` gated): one scoped `unsafe` deref of this thread's owned `HeapCore` to invoke `dbg_flush_ablation_end_and_replay` (same exclusive-owner current-thread contract as `src/global/sefer_alloc/diag.rs`). |
| [`src/registry/p496_route_diag.rs`](src/registry/p496_route_diag.rs) | 1 | P496/task #436 route-outcome observer (`bench-internals` + `fastbin` + `not(hardened)` gated): one scoped `unsafe` deref of this thread's owned `HeapCore` via `current_for_trim` to call the read-only `dbg_p496_route_probe` (same exclusive-owner current-thread contract as the sibling `dbg_current_*` observers). |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/directory_diag.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/directory_diag.rs) | 2 | `dbg_rebuild_directory` — internal call-site block into `sidecar::deref_mut` (R14-9, task #294) |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/header_diag.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/header_diag.rs) | 8 | `dbg_stamp_kind_byte` (raw metadata write) — `unsafe fn` boundary Direct Large geometry, terminal and header metadata diagnostics. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/table_diag.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/table_diag.rs) | 6 | `dbg_stamp_segment_id` (raw metadata write) + `dbg_unregister` / `dbg_recycle` — `unsafe fn` boundaries Direct metadata and segment-ID diagnostics. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/bootstrap.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/bootstrap.rs) | 5 | Bootstrap metadata access, including terminal initialization in the unpublished Primordial mapping. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/lifecycle.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/lifecycle.rs) | 6 | `Drop::drop` — internal call-site block into `deref_large_cache_extension_mut` (R14-1, task #286) Direct Large metadata reads during cache release and allocator lifecycle. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/sidecar_test_hooks.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/sidecar_test_hooks.rs) | 3 | Test-only terminal-sidecar publication boundary. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/large_control/observe_large_control.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/large_control/observe_large_control.rs) | 3 | Raw Large header observation and charge access. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/mem_impl.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/mem_impl.rs) | 11 | `dealloc` / `realloc` — `unsafe fn` boundaries (caller-pointer contract); plus `dealloc_at_base` (the shared `kind_at`-onward tail both `dealloc` and the non-fastbin `dealloc_with_base` call) and `dealloc_with_base` itself (xxs-r5-01c: already-proven-`base` sibling entry, non-fastbin only) Direct header and state accesses for block classification and free. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/realloc_fastpath.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/realloc_fastpath.rs) | 13 | Direct owner-root metadata reads and writes, including Large in-place grow. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/sidecar_drain.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/sidecar_drain.rs) | 8 | Raw metadata inspection and owner-side reclaim/retirement after routed publication. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/alloc_core_small_refill_impl.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/alloc_core_small_refill_impl.rs) | 3 | Task #388: the shared small-segment refill loop — facade-removal crate unsafe accessor plus the two LIVE/MAG publication-contract refill fns (file lives in `alloc_core/`; module path unchanged). |
| [`crates/core/sefer-alloc-core/src/alloc_core/config/continuation_bounds.rs`](crates/core/sefer-alloc-core/src/alloc_core/config/continuation_bounds.rs) | 1 | Adapts the canonical segment continuation geometry for alloc-core callers. |
| [`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs`](crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs) | 7 | Large allocation, validation and reclaim, including direct cached-header access and fresh terminal initialization before payload issue. |
| [`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache.rs`](crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache.rs) | 7 | Internal call-site blocks into `deref_large_cache_extension[_mut]` in `large_cache_scan_bound` / `large_cache_slot_get` / `large_cache_slot_take` / `large_cache_slot_set` / `large_cache_occ_words` / `dbg_large_cache_extended_slot_sizes` (R14-1, task #286; J14 moved the free-slot search onto the occupancy words and added the active-bound and high-word reads) `peak-retention`: `large_cache_highest_occupied` reads the own sidecar. |
| [`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache_eviction.rs`](crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache_eviction.rs) | 5 | Cached Large metadata observation and exclusive eviction access. |
| [`crates/core/sefer-alloc-core/src/alloc_core/large/large_cache_adaptive.rs`](crates/core/sefer-alloc-core/src/alloc_core/large/large_cache_adaptive.rs) | 6 | J14 (`large-cache-adaptive`): `adaptive_ext` / `adaptive_ref` — the two call-site blocks into `deref_large_cache_extension[_mut]` through which every learned-retention hook reaches the sidecar state `peak-retention`: four owner-only accesses (share read, trim and teardown take on the own sidecar; header reads of the own registered segments). |
| [`crates/core/sefer-alloc-core/src/alloc_core/large/region/region_block.rs`](crates/core/sefer-alloc-core/src/alloc_core/large/region/region_block.rs) | 8 | `large-region`: route registration and table removal of a run, its header and terminal words, the zeroed set sidecar and owner-only accesses to it. |
| [`crates/core/sefer-alloc-core/src/alloc_core/large/region/region_retention.rs`](crates/core/sefer-alloc-core/src/alloc_core/large/region/region_retention.rs) | 12 | `large-region`: owner-only accesses to the set sidecar and the one `try_decommit` of pages without a live slot. |
| [`crates/core/sefer-segment/src/segment/segment_table/impl_group/routing/register_run.rs`](crates/core/sefer-segment/src/segment/segment_table/impl_group/routing/register_run.rs) | 1 | `large-region`: `register_run`, the `unsafe fn` that registers a run without a hash entry. |
| [`crates/core/sefer-alloc-core/src/alloc_core/config/reservation_hooks.rs`](crates/core/sefer-alloc-core/src/alloc_core/config/reservation_hooks.rs) | 2 | Test-only raw large allocation boundary; registration of a fresh reservation with one retry. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_carve_first.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_carve_first.rs) | 2 | Task #388: the cfg(carve-first) Stage-0 attempt — the `unsafe fn` boundary (LIVE/MAG publication contract) and one scoped SegmentMeta virgin read under the documented owner-root contracts. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs) | 14 | Small allocation metadata and state-array access during freelist and bump issue. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/free_list_checks.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/free_list_checks.rs) | 1 | `hardened` free-list node check: header kind, bump and state-byte reads of a live owned segment. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/prefetch_for_write.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/prefetch_for_write.rs) | 1 | `small-lane-batch`: the `prefetchw` / `prfm` hint in inline assembly; a hint faults on no address and accesses no memory. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/dealloc.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/dealloc.rs) | 2 | Small free state transition and test-only issue-state probe. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/directory.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/directory.rs) | 6 | `maybe_materialize_directory` / `directory` / `directory_mut` — internal call-site blocks into `sidecar::deref[_mut]` (R14-9, task #294) Direct header reads for directory node and class synchronization. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/class_cursor.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/class_cursor.rs) | 3 | Mapped Small header reads for class cursor validation and recording. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/ingress_discovery.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/ingress_discovery.rs) | 1 | Mapped metadata and owner-side notified route drain. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs) | 6 | `find_segment_with_free_impl` — direct segment header access for sidecar drain and candidate selection. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan_backoff.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan_backoff.rs) | 5 | Reads and updates mapped segment metadata for sidecar scan deferral. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan_directory.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan_directory.rs) | 2 | `scan_directory_candidates` — calls the `unsafe fn` `os::read_directory_class_set_bits` (P590 O(1) per-class negative summary); `scan_directory_walk` calls the `unsafe fn`s `os::read_directory_node_bucket` / `os::read_directory_class_words` (R17-2, task #319) and reads only the initialised, high-water-bounded prefix of the by-value word copy (P265, task #229). |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs) | 5 | Small reservation metadata access, including terminal initialization before any block is issued or either word is exposed. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_diag.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_diag.rs) | 9 | `dbg_corrupt_freelist_head_next` / `dbg_drain_freelist_batch` / `dbg_state_bytes_for` / `dbg_payload_start_for` — `unsafe fn` declarations (the two former bitmap-dump hooks were removed with the B4 dead bitmaps; `dbg_state_bytes_for` is the state-byte successor) Direct Small metadata and state-array probes. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs) | 8 | `flush_class` test boundary and `flush_class_internal` crate-private production implementation; both are `unsafe fn` boundaries with caller-pointer contracts. Direct refill/flush metadata and state updates. Task #371 adds the same facade-removal attribute on the single `refill_class_bump_impl` refill fn (no diagnostic split; the P371 window state is cfg `bench-internals`-only). Task #388 moves `refill_class_bump_impl` (and its attribute) verbatim into `alloc_core_small_refill_impl.rs`. P590 adds `flush_class_at_root`, an `unsafe fn` boundary with `flush_class_internal`'s caller-pointer contract plus a caller-proven canonical root that every block shares (one same-segment run, no segment lookup). |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs) | 29 | Small pool and reclaim metadata, including exclusive link repair and mapped neighbor access. `release_pool_tail` is the pool decay eviction as its own method. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/adaptive.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/adaptive.rs) | 1 | Adaptive small-pool metadata and policy; scoped unsafe access. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decommit.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decommit.rs) | 3 | `dbg_force_decommit_retain_for` (R29-8, task #439, gated `bench-internals`) — `unsafe fn` boundary: decommits a caller-pointer's segment payload via `decommit_empty_segment_impl` with NO `live_count` check, so the `live_count == 0` precondition lives in the `# Safety` contract, not the body Direct mapped decommit-status probe. Task #256 follow-up: the §4.7 retained-leg call to the now-`unsafe fn` `SegmentTable::reset_small_sidecar_for_decommit` carries a localized `#[allow(unsafe_code)]` + `// SAFETY:` proof (hook owner-root / live base / `live_count == 0`). |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decomp_hooks.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decomp_hooks.rs) | 6 | The R29-3 (task #434) segment-lifecycle-decomposition `unsafe fn` boundary `dbg_decomp_decommit_payload` (decommit a caller-supplied segment base's payload) — gated `bench-internals`, forwarding its `# Safety` contract verbatim to the `HeapCore`-level delegation of the same name in `heap_core/diag/diag_probes.rs`; plus the R31-6 (task #469) sibling `unsafe fn` boundary `dbg_decomp_recommit_payload` (recommit a caller-supplied segment base's payload — a real `VirtualAlloc(MEM_COMMIT)` on Windows, a documented no-op on Unix/miri — the counterpart `examples/r29_3_decomposition_gate.rs`'s Measurement B re-fault loop was missing, which crashed that example on Windows); plus `dbg_decomp_release` — `unsafe fn` again as of R31-15 (task #486): R31-4's move-consuming `ReservedSmallSegment` handle closed unforgeability and double-release but NOT owner-binding (a handle reserved on one `AllocCore` could be released on a DIFFERENT `AllocCore`, both safe API calls, corrupting the wrong heap's pool/directory/`SegmentTable` state — a CONFIRMED P0 soundness defect), so the `# Safety` contract ("handle reserved on THIS SAME `AllocCore`, still live/unreleased") is back, layered with a release-build (non-`debug_assert!`) owner-id check as defence-in-depth (see `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/reserved_small_segment.rs`'s module doc, "Owner-binding" section); plus two task #504 (F11 step 2) `unsafe fn` boundaries, `dbg_decomp_win_commit_only` (commits a caller-supplied segment base's `[PAGE, SEGMENT)` range — documented raw-pointer precondition) and `dbg_decomp_win_release_only` (releases a caller-supplied `(reservation_ptr, reservation_len)` pair — same double-release/wrong-reservation hazard class as `dbg_decomp_release`), both gated `bench-internals`, isolating `VirtualAlloc(MEM_RESERVE)` from `VirtualAlloc(MEM_COMMIT)` for the Windows-native decomposition gate. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_reclaim.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_reclaim.rs) | 1 | Owner-side reclaim of a detached Small sidecar record. |
| [`crates/core/sefer-registry/src/registry/heap_core/init_in_place.rs`](crates/core/sefer-registry/src/registry/heap_core/init_in_place.rs) | 7 | `small-lane-batch`: the in-place `HeapCore` constructors (the `AllocCore` constructor call under the slot-lease contract, and field-by-field writes into the caller's `MaybeUninit`). `small-lane-batch`: `init_slot` / `init_slot_with_config` (`unsafe fn`, zeroed storage) skip the empty magazine slots. |
| [`crates/core/sefer-registry/src/fallback/fallback_carve.rs`](crates/core/sefer-registry/src/fallback/fallback_carve.rs) | 2 | Task #388: the `carve-first` sibling of `with_heap_config` (moved out of `fallback.rs`): one scoped `unsafe` deref of the READY fallback heap under the fallback lock. Task #427 adds the dense-carve sibling `with_heap_config_carve_dense` with the same one-scoped-unsafe-deref shape. |
| [`crates/core/sefer-registry/src/fallback/fallback_dense.rs`](crates/core/sefer-registry/src/fallback/fallback_dense.rs) | 1 | Task #427: the `large-dense-levers` sibling of `with_heap_config` (moved out of `fallback.rs`): one scoped `unsafe` deref of the READY fallback heap under the fallback lock. |
| [`crates/core/sefer-registry/src/proofs/depot_overflow_proofs.rs`](crates/core/sefer-registry/src/proofs/depot_overflow_proofs.rs) | 3 | Kani-only overflow ring and fast park/reload equivalence harnesses. |
| [`crates/core/sefer-registry/src/registry/heap_core/alloc/batch.rs`](crates/core/sefer-registry/src/registry/heap_core/alloc/batch.rs) | 3 | Class allocation under the derived-class contract; the magazine refill tail and substrate refill calls. |
| [`crates/core/sefer-registry/src/registry/heap_core/alloc/carve_first.rs`](crates/core/sefer-registry/src/registry/heap_core/alloc/carve_first.rs) | 6 | Task #388: the cfg(carve-first) MAG refill arms — each tagged refill publication under the LIVE/MAG publication contract. |
| [`crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs`](crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs) | 6 | Owner state-byte transitions on magazine issue and refill; scoped class allocation, refill calls, large metadata access, and large allocation. |
| [`crates/core/sefer-registry/src/registry/heap_core/core.rs`](crates/core/sefer-registry/src/registry/heap_core/core.rs) | 4 | Owner-aware `AllocCore` construction under the caller-lease contract, by value (`new`, `new_with_config`) and in place (`init_in`, `init_in_with_config`). |
| [`crates/core/sefer-registry/src/registry/heap_core/diag/diag_probes.rs`](crates/core/sefer-registry/src/registry/heap_core/diag/diag_probes.rs) | 8 | `dbg_dealloc_own_thread_with_base` (R23-3, task #372, gated `bench-internals`) / `dbg_flush_class_only` (R28-1, task #430, gated `bench-internals`) / `dbg_clear_magazine_on_hit` (R29-10, task #441, gated `bench-internals`) — `unsafe fn` boundaries (delegation to the unsafe producer / documented raw-pointer contract) — plus the R29-3 `dbg_decomp_decommit_payload`/`dbg_decomp_recommit_payload` (R31-6, task #469) delegations (gated `bench-internals`); see the R24-6/R25-1 note below the table. (`dbg_decomp_release`'s delegation is `unsafe fn` again as of R31-15/task #486 — forwards the identical `# Safety` contract; see the `alloc_core_small_pool/decomp_hooks.rs` row above for why.) Plus two task #504 (F11 step 2) delegations, `dbg_decomp_win_commit_only`/`dbg_decomp_win_release_only` (gated `bench-internals`), forwarding their identical `# Safety` contracts from the `alloc_core_small_pool/decomp_hooks.rs` originals. |
| [`crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs`](crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs) | 1 | P461/P427 flush-ablation replay (gated `bench-internals`): one scoped `unsafe` batch `flush_class_internal` replay of diverted production flushes — each buffered entry is a live, magazine-resident, exactly-once-freed contract upheld verbatim from the production flush path. |
| [`crates/core/sefer-registry/src/registry/heap_core/diag/queries.rs`](crates/core/sefer-registry/src/registry/heap_core/diag/queries.rs) | 4 | `dbg_stamp_kind_byte` (R6-T33, gated `alloc-global` + `internals`) — `unsafe fn` delegation to `AllocCore::dbg_stamp_kind_byte` (raw segment-header write), forwarding its `# Safety` contract; used by the corrupted-kind regression test. Also includes the caller-pointer boundary for `dbg_reservation_for_test`. Direct metadata access for strict-word and directory probes. |
| [`crates/core/sefer-registry/src/registry/heap_core/free/dealloc.rs`](crates/core/sefer-registry/src/registry/heap_core/free/dealloc.rs) | 3 | `dealloc` — `unsafe fn` boundary (caller-pointer contract) + internal call-site block into `AllocCore::dealloc`; the Large move leg with one retry |
| [`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_batch.rs`](crates/core/sefer-registry/src/registry/heap_core/free/dealloc_batch.rs) | 8 | Batch free caller-pointer boundaries and internal scalar/flush calls. |
| [`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs`](crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs) | 3 | Fast free, second-chance and bank-chance lane metadata access (under `free-lane-own-bank`: the one-lookup lane only). |
| [`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs`](crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs) | 8 | `dealloc_own_thread[_with_base]` — internal call-site blocks into `AllocCore::flush_class` / `AllocCore::dealloc` + R17-4 Large-kind routing block in `dealloc_own_thread_with_base` (R32-3/task #494: `realloc`'s move leg and `try_promote_to_large` now call the safe `dealloc_own_thread[_with_base]` bodies directly with their already-proven `base` instead of routing back through `HeapCore::dealloc` — this file hosts that routing block today) + R1-01's free-side byte-budget-cap call into `AllocCore::flush_class` (a single-block batch, once a class's magazine reaches its D3 refill-byte-budget cap) + P590's same-segment overflow half-flush: `flush_half_at_root`'s call into `AllocCore::flush_class_at_root` and `magazine_compact_push`, the overflow compaction moved verbatim out of `free_magazine_full` and shared by both overflow paths. Direct owner header/state access on free and magazine paths. |
| [`crates/core/sefer-registry/src/registry/heap_core/free/realloc.rs`](crates/core/sefer-registry/src/registry/heap_core/free/realloc.rs) | 7 | Caller-pointer boundary plus scoped owner metadata reads/writes, promotion, and the large-allocation call. |
| [`crates/core/sefer-registry/src/registry/heap_core/state/depot_overflow.rs`](crates/core/sefer-registry/src/registry/heap_core/state/depot_overflow.rs) | 10 | Record operations and fast park/reload, reservation commit/decommit, and Kani construction/copy helpers. |
| [`crates/core/sefer-registry/src/registry/heap_core/state/tcache.rs`](crates/core/sefer-registry/src/registry/heap_core/state/tcache.rs) | 2 | `small-lane-batch`: `Tcache::init_in` writes the empty magazine class by class into the caller's storage (`unsafe fn`, caller provides writable, aligned storage). `small-lane-batch`: `init_zeroed_in` writes only the non-zero limits into zeroed storage. |
| [`crates/core/sefer-registry/src/registry/heap_core/state/tcache_flush.rs`](crates/core/sefer-registry/src/registry/heap_core/state/tcache_flush.rs) | 3 | Internal call-site blocks for `AllocCore::flush_class`: the teardown drain (with the 128-slot upper half) and the G1-K7 depot-overflow decay |
| [`crates/core/sefer-registry/src/registry/heap_core_xthread/routing.rs`](crates/core/sefer-registry/src/registry/heap_core_xthread/routing.rs) | 3 | Unique-transfer foreign publication boundaries: `dealloc_routing`'s call-site block, `publish_foreign` (cached-pin fast path + uncached fallback), and `publish_foreign_uncached`. |
| [`crates/core/sefer-registry/src/registry/heap_core_xthread/sidecar_drain.rs`](crates/core/sefer-registry/src/registry/heap_core_xthread/sidecar_drain.rs) | 2 | Test-only sidecar publication and synthetic detached-record reclaim boundaries. |
| [`crates/core/sefer-segment/src/node_proofs.rs`](crates/core/sefer-segment/src/node_proofs.rs) | 9 | Kani-only Node word and freelist link round-trip harnesses. |
| [`crates/core/sefer-segment/src/segment/bitmap/state_byte.rs`](crates/core/sefer-segment/src/segment/bitmap/state_byte.rs) | 7 | StateByte constructor and six state-array accesses; each access carries its own mapping, bounds and owner-access requirements. |
| [`crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/block_kind.rs`](crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/block_kind.rs) | 1 | Classifies a block from a mapped segment base. |
| [`crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/descriptors.rs`](crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/descriptors.rs) | 5 | Initializes raw descriptor storage and accesses mapped segment headers. |
| [`crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/segment_header_impl.rs`](crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/segment_header_impl.rs) | 1 | Reads the header at a caller-supplied segment base. |
| [`crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/segment_header_meta_fields.rs`](crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/segment_header_meta_fields.rs) | 2 | Pool link stores: exclusive owner updates, canonical live neighbors (or null), and link repair before traversal. |
| [`crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/segment_header_views.rs`](crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/segment_header_views.rs) | 17 | Raw header field reads/writes and snapshots; caller supplies the live aligned mapping and per-field access permission. |
| [`crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/terminal_words.rs`](crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/terminal_words.rs) | 2 | `init_small_terminal` and `init_large_terminal` initialize both atomics in fresh, aligned, exclusively writable terminal storage before exposure, with no readers or loans. |
| [`crates/core/sefer-segment/src/segment/segment_route/route_state/pin.rs`](crates/core/sefer-segment/src/segment/segment_route/route_state/pin.rs) | 5 | Consuming Small/Large publication boundaries (`publish_small` / `publish_small_borrowed` / `publish_large`): the caller must uniquely own and transfer the current allocation; address lookup alone grants no right to free it. Plus the `bench-internals`-gated `dbg_publish_cached_for_test` hook (address-only input that drives the production cached fast path) — unlike a read-only class probe, publication creates a reclaim obligation, so it is an `unsafe fn`. The `internals` + `bench-internals` hook `dbg_cache_insert_for_test` requires a fresh lookup of the correct current non-fallback Small/Primordial route; private test routes must cover only fixture-owned storage and never shadow production allocations. |
| [`crates/core/sefer-segment/src/segment/segment_route/route_state/registration.rs`](crates/core/sefer-segment/src/segment/segment_route/route_state/registration.rs) | 1 | `RouteRegistration::drop` — drops the counted owner reference exactly once, only after a successful unlink; a failed unlink during Windows process exit intentionally retains the descriptor and its sidecar. |
| [`crates/core/sefer-segment/src/segment/segment_route/route_state/route_pin_cache.rs`](crates/core/sefer-segment/src/segment/segment_route/route_state/route_pin_cache.rs) | 2 | `cache_insert` requires the current non-fallback Small/Primordial route and matching key/incarnation; private test routes must not shadow production allocations. `publish_cached` — the per-thread cached-pin publication boundary: publishes through a still-linked cached pin without a directory lookup (the Release `linked = false` store on unlink under the shard lock is what makes the cached path sound). |
| [`crates/core/sefer-segment/src/segment/segment_table/impl_group/active_kind/active_kind_impl/active_kind_index.rs`](crates/core/sefer-segment/src/segment/segment_table/impl_group/active_kind/active_kind_impl/active_kind_index.rs) | 1 | Initializes the active-kind index in caller-provided storage. |
| [`crates/core/sefer-segment/src/segment/segment_table/impl_group/active_kind/active_kind_impl/active_kind_ops.rs`](crates/core/sefer-segment/src/segment/segment_table/impl_group/active_kind/active_kind_impl/active_kind_ops.rs) | 1 | Reads the active-kind index for its diagnostic census. |
| [`crates/core/sefer-segment/src/segment/segment_table/impl_group/harness.rs`](crates/core/sefer-segment/src/segment/segment_table/impl_group/harness.rs) | 6 | Test harness for route attachment, registration, and table insertion. |
| [`crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs`](crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs) | 1 | Inserts mapped segment bases into the table hash index. |
| [`crates/core/sefer-segment/src/segment/segment_table/impl_group/issue_transaction.rs`](crates/core/sefer-segment/src/segment/segment_table/impl_group/issue_transaction.rs) | 6 | Prepares and commits single-block and run issue transactions, including the whole fresh-run issue. |
| [`crates/core/sefer-segment/src/segment/segment_table/impl_group/segment_table_impl.rs`](crates/core/sefer-segment/src/segment/segment_table/impl_group/segment_table_impl.rs) | 14 | Segment table initialization, registration, issue, recycle, and raw base iteration. Audit note (task #256 follow-up): `reset_small_sidecar_for_decommit` is now `pub unsafe fn` — the raw-`base` owner contract (`base` is a canonical live registered Small root, header readable, table owner-exclusive, retain-reset caller has established `live_count == 0`; only the retained-decommit reset path invokes it) lives in its `# Safety` doc; the item allow covers the `SegmentHeader::segment_id_at` header read. |
| [`crates/core/sefer-segment/src/segment/support/segment_directory/segment_directory_impl.rs`](crates/core/sefer-segment/src/segment/support/segment_directory/segment_directory_impl.rs) | 3 | `init_node_ids_raw` variants — raw fixup of not-yet-valid sidecar storage. |
| [`crates/core/sefer-segment/src/support/facade/platform.rs`](crates/core/sefer-segment/src/support/facade/platform.rs) | 1 | Forwards segment release to the platform implementation. |
| [`crates/primitives/tagged-index-stack/benches/tagged_index_stack_bench.rs`](crates/primitives/tagged-index-stack/benches/tagged_index_stack_bench.rs) | 1 | `HeadContentionStorage`'s `StackStorage<16>` unsafe impl, isolating the head cache line from the link array for a contention benchmark row. |
| [`crates/primitives/tagged-index-stack/scripts/tis_p3_ab/codegen_wrapper.rs.tmpl`](crates/primitives/tagged-index-stack/scripts/tis_p3_ab/codegen_wrapper.rs.tmpl) | 3 | Codegen A/B wrapper template: the `StackStorage<16>` unsafe impl, the forced-monomorphization push probe function, and the `instantiate` call-site block; materialized by `crates/primitives/tagged-index-stack/scripts/tis_p3_ab_runner.mjs`. |
| [`crates/primitives/tagged-index-stack/scripts/tis_p3_ab/harness_bin.rs`](crates/primitives/tagged-index-stack/scripts/tis_p3_ab/harness_bin.rs) | 6 | Wall-clock A/B harness template: the `StackStorage<16>` unsafe impl and five `push_index` call-site blocks, with the storage and publish-authority contracts documented locally; materialized by `crates/primitives/tagged-index-stack/scripts/tis_p3_ab_runner.mjs`. |
| [`crates/primitives/tagged-index-stack/src/imp.rs`](crates/primitives/tagged-index-stack/src/imp.rs) | 10 | `StackStorage` is an unsafe trait with unsafe hooks. The crate-private `SealedStorage` trait and bridge make all three hooks `unsafe fn`; the bridge contains their three call-site `unsafe` blocks, each with a `// SAFETY:` proof. The shared `push_index_impl` and `pop_index_impl` are the caller-side proof regions, while `StackOps::push_index` and `ArrayIndexStack::push` carry the public unsafe boundaries; the direct `ArrayIndexStack` sealed-hook implementation is the ninth region. The tenth is `store_next_for_test`, a `--cfg loom`-only raw link-cell write forwarder used solely by the loom tiny-tag counterfactual (an `unsafe fn`, not a safe one, since misuse can double-issue an index). The library otherwise uses `#![deny(unsafe_code)]`; implementor obligations live in `StackStorage`'s `# Safety` documentation and caller obligations in each unsafe function's `# Safety` section. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/reclaim_large.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/reclaim_large.rs) | 3 | P619: owner-side Large reclaim/deposit path moved verbatim from `alloc_core_large.rs` (pure move) plus the P619 payload decommit deposit; same owner-root header/lifecycle contracts. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/large_control/dealloc_large.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/large_control/dealloc_large.rs) | 4 | P619: own-thread Large free/deposit path moved verbatim from `mem_impl.rs` (pure move) plus the P619 payload decommit deposit; same owner-root header/lifecycle contracts. |

The per-file totals count textual attributes, not counts of unsafe operations or of seams
enabled by a particular feature set. The scan includes member tests, benches,
proof harnesses and repository-only templates under the two trees.

**R24-6 (task #384) / R25-1 (task #395) / R28-1 (task #430) / R29-10 (task #441) note —
measurement-only `unsafe fn dbg_*` hooks in `heap_core/diag/`.** All seven
of those files' `unsafe fn` entries above are `#[doc(hidden)]`, exist ONLY to
let this crate's own `benches/perf_gate_iai.rs` / `tests/` harnesses isolate
a specific perf-gate sub-cost or reconstruct a hard-to-reach test scenario,
and are never called from any production alloc path — none of the four
changes what `SeferAlloc::alloc`/`dealloc` actually does. They are **not
equivalent** on one axis a prior review flagged as worth distinguishing
precisely: whether the hook's own `#[cfg]` gate happens to be fully
satisfied by plain `--features production` alone.

- `dbg_dealloc_own_thread_with_base` (R23-3, task #372) was moved behind
  `bench-internals` for its measurement-only pointer contract. The sibling
  `dbg_push_coarse_only_entry` and its `class-aware-dirty` caller were
  removed with the old ingress; their earlier gate discussion is historical.
- `dbg_flush_class_only` (R28-1, task #430) — added to isolate
  `AllocCore::flush_class`'s own standalone Ir cost inside the
  magazine-overflow free path (see `docs/perf/
  R28_1_FLUSH_CLASS_ISOLATION_GATE.md`) — was made `pub unsafe fn` +
  `bench-internals`-gated (`alloc-global + fastbin + bench-internals`) from
  the moment it was created, per CLAUDE.md's benchmark-hook rule (the rule
  this exact R25-1 fix above prompted): it derives a `flush_class` call from
  a caller-supplied raw-pointer slice with zero validation beyond
  `flush_class`'s own per-block M2 guards, so it was never a candidate for a
  safe `pub fn`. One caller (`benches/perf_gate_iai.rs`'s
  `dealloc_flush_class_only_16b` arm).
- `dbg_clear_magazine_on_hit` (R29-10, task #441) — added to isolate the
  ALLOC-side magazine-hit `clear_magazine` block's standalone Ir cost (see
  `docs/perf/R29_10_ALLOC_HIT_CLEAR_MAGAZINE_ISOLATION_GATE.md`) — was made `pub
  unsafe fn` + `bench-internals`-gated (`alloc-global + fastbin +
  bench-internals`) from the moment it was created, per CLAUDE.md's
  benchmark-hook rule. Unlike its siblings it delegates to no single callable
  production function: it inlines the three-line production magazine-hit clear
  block byte-for-byte, but the COMBINATION of safe primitives derives an
  unchecked metadata write from a caller raw pointer (the exact R25-1 shape),
  so it carries a `# Safety` contract on `issued` rather than being a safe `pub
  fn`. One caller (`benches/perf_gate_iai.rs`'s `alloc_clear_magazine_only_16b`
  arm).
- *(Historical — R27-10/task #428)* a fourth hook,
  `dbg_overflow_bitmap_clear_pass` (R24-2, task #380), once lived in this
  file. It was additionally a **safe** `pub fn` that derived a segment base
  from an unvalidated caller pointer and wrote allocator metadata through it
  — a genuine safe-code-reachable soundness hole R25-1 (task #395) fixed by
  making it `pub unsafe fn` + `bench-internals`-gated. The optimization
  region it measured (the magazine-overflow bitmap-clear pass) then racked up
  four consecutive NO-GOs (R24-3/R24-4/R25-3/R26-7), so R27-10 removed the
  hook and its single bench arm outright rather than keep an `unsafe fn`
  whose only caller left a temporary magazine-state invariant broken on
  return (see `docs/reviews/2026-07-28-r26-readonly-review.md` P2). Git
  history preserves the reproducer.
The old `dbg_push_to_ring` hook was removed with ring ingress. The counts
above are source-attribute counts, independent of feature selection.

### The segment substrate (Phase 8)

Ordinary Small/Primordial segments are `SEGMENT = 4 MiB` OS-backed,
SEGMENT-aligned spans. Large requests with alignment at or above SEGMENT use
a biased reservation: OS release token, usable metadata root and aligned
payload are distinct. Segment metadata includes a `SegmentHeader` (kind, magic, bump
cursor, owner state, NUMA node id, live-count); a `page_map` (one byte per
page, per-page descriptor); a `BinTable` (per-size-class free-list heads);
and, only in builds with `misuse-checks` or debug assertions, one state byte per
`MIN_BLOCK` granule.
Foreign-free sidecars are independent System allocations outside the payload.

A self-hosted `SegmentTable` carved from the **primordial** segment indexes
every live segment by base pointer. It is **append-only with NULL-slot
recycle** under `alloc-decommit` (see [`docs/ARCHITECTURE.md §3`](docs/ARCHITECTURE.md))
and from `0.1.0` ships an **open-addressing hash side-index** for O(1)
`contains_base` at DBMS scale. Allocator callbacks do not allocate through
the installed global allocator: route entries/sidecars use `System` on
registration, while ordinary heap metadata remains self-hosted. This is
the M5 non-recursion boundary, not a blanket "no `std::alloc`" claim.

### Per-thread heaps and the lock-free fast path

A thread allocates from its own `HeapCore`'s per-class magazine (tcache) via a
single pointer read; deallocates with a single pointer write through the `node`
seam. No lock, no atomic on the common case. Slow path: refill `REFILL_BATCH
= 31` blocks from the current segment (the constant is **measured** — see
commit `81fec54`, bigger refills hurt locality).

A thread binds its heap once, on first use, by claiming a registry slot. The
default selector reuses a released heap first: it takes the one-slot reuse
hint, then a slot from the FREE-slot bitmap that a displaced hint spilled
into, and only then mints fresh capacity or scans a full registry. Reuse takes an
already-materialised heap instead of initialising a new slot. Every path
ends in the same lock-free slot-state CAS, which alone grants ownership
(R20 PRF-04, [`docs/perf/R20_PRF04_HEAP_REUSE_RUN02_REPORT.md`](docs/perf/R20_PRF04_HEAP_REUSE_RUN02_REPORT.md):
deterministic Ir GO; native latency not measured).

Cross-thread free (`alloc-xthread`, implied by `alloc-global`) uses an address
only for numeric directory lookup. The pinned route supplies its owner-issued
Small/Primordial class and bitmap, or the Large instance state; the foreign
publisher never reads the header or writes block slack. Owner sweeps exchange
each covered bitmap word once. `trim_current_thread()` and TLS teardown use
that finite sweep; after successful `start_maintenance()`, a fair worker also
visits ownerless heaps. No ring-capacity retry or intrusive spill remains.
The former ring/race investigation remains historical context in
[`docs/RACE_DRAIN_RECLAIM.md`](docs/RACE_DRAIN_RECLAIM.md).

### Decommit (Phase 35) and large-cache (OPT-E)

When a small segment's live-count drops to zero AND it is not the current
carve target, payload pages are returned to the OS (`madvise MADV_DONTNEED`
/ `VirtualFree MEM_DECOMMIT`); the segment is reset to a clean blank,
re-committed on first reuse. **No epoch reclamation (M11) is needed** —
the four-point safety argument is recorded in
[`docs/PHASE35_DECOMMIT_DESIGN.md §1`](docs/PHASE35_DECOMMIT_DESIGN.md):
Variant-2 cross-thread free dissolves the only reason epoch was ever
considered.

`OPT-E` adds a small fixed-slot cache (`LARGE_CACHE_SLOTS = 8` slots, no
fixed per-span size cap — governed instead by the configurable
`LargeCacheConfig::budget_bytes`, default unbounded) inside each `AllocCore`
that holds freed large-segment OS reservations and reuses them on the next
`alloc_large` of comparable size — **without** decommitting and
re-committing pages, so the hit path is a `register` + header rewrite
(~42 ns at 4 MiB instead of 254 µs).

### NUMA-aware path (opt-in `numa-aware`)

The same hot path stamps `SegmentHeader::node_id` to the current thread's
NUMA node when `numa-aware` is on, and `find_segment_with_free` prefers
local-node segments with foreign-node fallback. The OS syscalls live in
[`crates/core/sefer-alloc-core/src/alloc_core/platform/numa.rs`](crates/core/sefer-alloc-core/src/alloc_core/platform/numa.rs) (Linux `mbind` via
`syscall(2)`, no `libnuma` dependency; Windows `VirtualAllocExNuma`;
macOS / miri no-op). Honest caveat: a QEMU `-numa` topology verifies
correctness, not latency-asymmetry — that needs real 2-socket hardware
(AWS `*.metal`, Graviton, dual-socket dev box). See
[`docs/PHASE_NUMA_DESIGN.md`](docs/PHASE_NUMA_DESIGN.md).

---

## Performance

The tables in this section are dated, pre-terminal-sidecar measurements.
Headings such as "current" mean current **at the cited run**, not this dirty
snapshot. No throughput, latency or RSS improvement is inferred for the
new ingress or maintenance worker without a fresh controlled gate.

The main speed tables below were measured on 2026-11-04 (`npm run bench:table`, `production` of PR #201 without `misuse-checks`) and 2026-11-25 (paired tables, commit `8390fee6`), other tables on the dates in their captions; `production` has changed since then, so they do not describe the current build. They are refreshed before a release.

**J13 current state (2026-11-11).** The [registered range-Always/Off study](docs/perf/j13_limited_20261111/J13_LIMITED_ALWAYS_OFF.md)
measured 960 children across ten cells on source `573cb7c2`; PR #229 published its raw evidence and generated report. The owner accepted
its disclosed sparse-edge/CACHE costs and approved supported-Linux default `Always` for requested sizes at least 8 MiB, with explicit
`Off` retained. This is separate from Auto runtime correctness acceptance on `6c2ba419` (CI `42512485612`); Auto performance remains
unmeasured and Auto is not the default. See [THP guidance](#large-block-thp-advice-linux-default-explicit-overrides) for scope and limits.

Historical whole-mapping J13 campaign-2 RSS limits failed by 2–142 KiB; owner acceptance remains recorded separately in immutable
`7ae557aa:docs/perf/J13_OWNER_DECISION.md`. Those historical misses are not an automatic veto for current range Always. Fault counts and
AnonHugePages corroborate activation, not exact attribution or standalone speed. `SegmentHeader` remains 144 bytes; correctness item 264
remains open, and layout is not proof of instruction-count neutrality.

**sefer-alloc 0.3.x — small-class churn/cold tables re-measured 2026-07-23
post-Round13 (class-aware dirty routing promoted to `production` in R13-9,
on top of directory + lazy-commit + Large fresh-zero-skip from Round7–9);
large-alloc and realloc tables 2026-07-06 post-X-arc** (criterion benches on a single Windows
dev host, `SeferAlloc`
called directly through its `GlobalAlloc` impl — apples-to-apples — vs
`mimalloc 0.1` vs `System`). Per [CLAUDE.md](CLAUDE.md) the project's bench profile is the quick
one — `sample_size(10)`, short warm-up — and the host is noisy (±15–20 %), so
these are honest **comparative** measurements, **not** a rigorous statistical
suite. Trust the relative shape and the order of magnitude, not the exact
percentages; the rigorous, deterministic gate is the instruction-count
`perf_gate_iai` bench (#127/#128/#144) on Linux CI. Source-of-truth tables +
per-bench commentary live in
[`docs/ALLOC_BENCH.md`](docs/ALLOC_BENCH.md); re-run
`cargo bench --features production` for your own numbers. **Lower is better**
(latency).

> **Normativity note (R14-10/task #295):** every table below reports
> absolute `ns/op` for THREE allocators (`SeferAlloc`/`mimalloc`/`System`)
> measured back-to-back on one shared, uncontrolled Windows dev host.
> Independent reruns of the same tree have shown the absolute numbers for
> all three allocators drift together by up to **±60%** between runs (host
> load, thermal/power-plan state, background processes — not a code change
> in any of the three allocators). The **`vs mimalloc`/`vs System` ratio
> columns are the normative signal** — they cancel most of that shared
> host-noise drift because all three allocators are measured in the same
> run under the same conditions. Do not read an absolute `ns/op` cell
> across two different table refreshes (or against a number from a
> different day) as a regression/improvement signal by itself. **The one
> source of normative ABSOLUTE numbers in this document is the iai gate**
> (deterministic instruction counts, Valgrind-based, immune to host wall-clock
> noise) — see [`docs/perf/IAI_BASELINE.md`](docs/perf/IAI_BASELINE.md) and
> the "Honest verdict" section below.

### Cross-version comparison (0.2.1 → pre-round6 → current)

A same-harness three-way run (published **0.2.1** vs the tree immediately
**before the round6 wave** vs **current HEAD**) separates the pre-round6 gains
from the round6 wave's own effect — full tables, methodology and caveats in
[`docs/perf/R6_CROSS_VERSION_BENCH.md`](docs/perf/R6_CROSS_VERSION_BENCH.md).
Headline (vs-mimalloc ratio, host-drift-normalised):

- **All the large wall-clock wins landed between 0.2.1 and pre-round6**, not in
  the wave: `realloc_grow` went from copy-and-free (ms-scale, ~7× *slower* than
  mimalloc at 0.2.1) to in-place (µs-scale, ~30–1000× faster) via OPT-G; 256 B
  churn flipped from ~1.25× slower to ~1.6× faster and 1024 B churn rose to
  ~9–10× faster via Э6 — all before `345fa9b`.
- **The round6 wave itself is flat-to-slightly-better on throughput and
  regresses no family beyond host noise** (probable modest wins on 4 MiB
  large-alloc/free and the 1024 B teardown/decommit diagnostic). This is by
  design: round6 P0 work targeted **OS commit charge** (≈7.4× lower for the
  first heap), **cross-thread-free tail latency**, and **the SMALL_MAX
  fragmentation cliff** (opt-in `medium-classes`) — axes `bench:table` does not
  measure (see the R6-OPT-A judges). The wave delivered its targeted wins
  without costing throughput.

The 0.2.1 column carries the current harness ported onto the release tag, kept
as the local `bench/0.2.1` branch so 0.2.1 stays re-measurable
(`git worktree add ../sa-021 bench/0.2.1 && cd ../sa-021 && npm run bench:table`).

### Cross-version comparison — 0.2.1 → 0.3.0 (post-round7)

A fresh same-harness run of published **0.2.1** vs **current 0.3.0** (`49046ef`,
all Round7 landed), mimalloc/System as reference — full 7-group tables + the two
ratio columns (`vs 0.2.1`, `vs mimalloc`) in
[`docs/perf/R7_CROSS_VERSION_BENCH.md`](docs/perf/R7_CROSS_VERSION_BENCH.md).
Headline (ns/op, lower is better; 0.3.0's improvement over 0.2.1):

| Workload (1024 B) | 0.2.1 | 0.3.0 | vs 0.2.1 | vs mimalloc |
|---|---:|---:|---|---|
| churn (reuse) | 45.4 | 21.4 | **2.12× faster** | **10.7× faster** |
| churn + write | 38.6 | 23.2 | **1.66× faster** | **8.6× faster** |
| `segment_decommit_cycle` (ns/batch) | 405 980 | 1 277 | **~318× faster** | **4.5× faster** |
| `working_set_cycle` (ns/batch) | 1 031 300 | 256 100 | **4.03× faster** | — |

- **The ~318× decommit-cycle win** comes from retaining emptied segments instead
  of releasing them to the OS: the **Mechanism-2 small-segment hysteresis pool**
  (default 4 seg / 16 MiB, presets in
  [`R7_POOL_CAP_PRESETS.md`](docs/perf/R7_POOL_CAP_PRESETS.md)) + the OPT-E
  large-segment cache turn an empty→reuse cycle from a `VirtualAlloc`+`MEM_COMMIT`
  syscall storm into a cheap pool-pop over the existing reservation.
- Separately, the **chunked Registry** (R6-OPT-P0-2, `e4b3e1d`+`8dc6fe8`) cut the
  Windows **first-alloc commit charge from ≈128 MiB to ≈6 MiB (~21.7×)** —
  replacing a monolithic `[HeapSlot; 4096]` inline array (committed whole on first
  alloc) with 64 lazily-materialised 64-slot chunks.
- 0.3.0 loses to mimalloc only on the cold path at small sizes (16–64 B,
  ~1.9–2.7× slower); churn at 64 B+ is a clean win (up to 10.7×).

### Large alloc / free (`benches/large_realloc.rs`, headline)

`alloc(N) + free` round-trip served by the OPT-E large-cache
(`alloc-decommit`): the freed segment is parked in the `LARGE_CACHE_SLOTS = 8`
cache with pages kept committed, so the next alloc of a compatible size
returns it with **no OS round-trip**. This is the crate's flagship strength.

| Workload | SeferAlloc | mimalloc | System | vs mimalloc | vs System |
|---|---|---|---|---|---|
| `alloc(4 MiB) + free`  | **~58.6 ns** | ~716 ns  | ~17.7 µs | **~12.2× faster** | **~302× faster** |
| `alloc(16 MiB) + free` | **~61.9 ns** | ~1.13 µs | ~17.7 µs | **~13.5× faster** | **~237× faster** |
| `alloc(64 MiB) + free` | **~60.8 ns** | ~2.58 µs | ~18.8 µs | **~33× faster** | **~258× faster** |

(measured 2026-07-06 post-X-arc, see [docs/ALLOC_BENCH.md](docs/ALLOC_BENCH.md);
the 16/64 MiB `mimalloc`/`System` absolute columns were not re-recorded in the
post-X-arc section — only `SeferAlloc` ns and the `vs mimalloc`/`vs System`
ratios were — so those two cells are carried from the pre-X-arc run.)

The cache is byte-budget'd (per-shard, default unbounded — set via
`LargeCacheConfig::new(CachedPayloadDecommit::Keep).budget_bytes(n)` in `SeferAlloc::with_config` to cap
it, where `budget_bytes(0)` disables caching), with lazy 10 %/sec exponential
decay back to `live + headroom`. There is no per-span size cap — a 30 GB
segment on a 64 GB box is cacheable now. The 0.3.0 `span_usable` fix (#134)
keeps this win without unbounded RSS amplification across cache reuse.

### Realloc grow under neighbour pressure

| Bench | SeferAlloc | mimalloc | System | Notes |
|---|---|---|---|---|
| `realloc_grow_geometric` (64 B→4 MiB) | **~238 µs** | ~431 µs | ~2.86 ms | **~1.8× faster than mimalloc; ~12× faster than System** |
| `realloc_grow_neighbour_pressure`     | **~400 ns** | ~1.34 ms | ~7.55 ms | **~3,350× faster than mimalloc; ~18,900× faster than System** |

(Re-measured 2026-08-04 by the R34-23 gate
([`docs/perf/R34_23_REALLOC_AND_VEC_GATE.md`](docs/perf/R34_23_REALLOC_AND_VEC_GATE.md)):
the `realloc_grow_geometric` row was previously published as "~9.7 µs / ~40×
faster than mimalloc", but a path-activation-oracle-equipped re-verification
found the 64 B → 4 MiB ×2 chain's final grow (2 MiB → 4 MiB) exceeds the Large
segment's committed `span_usable` by the header-offset bytes, forcing a 2 MiB
copy that dominates the ~238 µs timing — the published 9.7 µs was physically
impossible given that copy. The `realloc_grow_neighbour_pressure` row is
confirmed and even improved: sefer grows in-place (100% in-place oracle) while
mimalloc/System copy every step.)

(`realloc_grow_neighbour_pressure` was renamed from `realloc_in_place_unfavorable`
in the 2026-07-09 review: after OPT-G the live neighbours no longer prevent
sefer's in-place Large growth, so the bench measures sefer's header-update path
against the copy-and-free path mimalloc/System still take — not an adversarial
in-place case for sefer.)

(OPT-G grows a Large block in place whenever the new size fits the
already-committed 4 MiB span — a header update returning the same pointer, zero
copy. For the geometric chain this holds for the 256 KiB → 512 KiB → 1 MiB → 2
MiB grows; only the final 2 → 4 MiB grow exceeds the span and copies.)

### Small-class churn vs warm bulk burst (`benches/global_alloc.rs`)

Two patterns. **Churn** (steady-state over a live working set — each iteration
frees a pseudo-random slot and allocates a replacement) is the common shape of
real workloads and what the `fastbin` per-thread magazine
([`docs/FASTBIN_DESIGN.md`](docs/FASTBIN_DESIGN.md)) targets. **Warm bulk
burst** (alloc-1024-then-free-1024; no reuse within one iteration's allocation
half, but warm across criterion iterations — labelled "Cold direct" in older
runs) is the historically documented worst-case where mimalloc's cheaper
first-touch carve led at tiny sizes.

The **P0–P6 perf arc** (below) attacked exactly these two fronts. On cold tiny
blocks the P3 bump-direct batched carve (Э1) removed the tautological
`carve → BinTable → pop` round-trip that made every virgin block pay ~40
metadata-touch instructions: it roughly **halved the cold gap at P3 time**
(16 B 2.6× → 1.60× slower, 64 B 2.0× → 1.15× slower) and brought **cold 256 B
to parity at P3 time** — though the current re-measurement puts the cold
tiny gap at 2.67× / 1.97× slower and cold 256 B at 1.52× slower on this
noisy host (see the Warm bulk burst column below and the iai gate for the
deterministic signal). On churn the one-branch resolver (Э2) + classify-once
(Э4) + lock-free hit counter (Э5) **widened the tiny-block lead** (16 B 1.26× →
1.63× faster, 64 B 1.23× → 1.69× faster); then **Э6 (P6) eliminated the 256 B
churn loss entirely** by moving the M2 double-free oracle out of the block body
and into hot metadata (see below). Ranges below span two runs on a noisy host;
the deterministic per-op proof is the iai gate (see below).

Churn is measured two ways. **Non-writing** (`global_alloc_churn`, the original
bench — blocks are never written; the artificial pattern where the old
stale-key slow path bit hardest) vs **writing** (`global_alloc_churn_write`,
new in P6.0 — each block is written after alloc; **the realistic pattern**,
because real code writes to the memory it allocates). The writing row is the
headline.

All three patterns below now have fully re-measured absolute ns/pair (every
allocator column, every size) — no stale carried figures. Reproduce with
`npm run bench:table` ([`scripts/bench-table.mjs`](scripts/bench-table.mjs)),
the canonical wall-clock comparison script that always prints this exact shape
(ns/pair for these three sized groups, fixed bench set, vs-mimalloc ratio). It exists precisely so this table
is regenerated the same way each time instead of hand-assembled in different
units — an earlier ad-hoc table once read as a 20 ns → 40 ns "regression" that
was actually a µs-per-batch vs ns-per-op unit mixup.

**Churn + write** (`bench_churn_alloc_write` — same as churn but writes 16 B
after each alloc; **the realistic pattern**, real code writes to what it
allocates) — the headline:

| Size | SeferAlloc | mimalloc | System | Sefer vs mimalloc |
|---|---:|---:|---:|---:|
|   16 B | **6.8 ns** |  11.7 ns | 63.5 ns | **1.73× faster** |
|   64 B | **7.1 ns** |  10.7 ns | 55.9 ns | **1.50× faster** |
|  256 B | **7.9 ns** |  15.3 ns | 67.1 ns | **1.94× faster** |
| 1024 B | **10.8 ns** | 105.4 ns | 71.8 ns | **9.77× faster** |

**Churn, non-writing** (`bench_churn_alloc`, working-set reuse — 1 free + 1
alloc per pair; the artificial pattern where the old stale-key slow path bit
hardest, before Э6 removed it):

| Size | SeferAlloc | mimalloc | System | Sefer vs mimalloc |
|---|---:|---:|---:|---:|
|   16 B | **7.6 ns** |  12.7 ns | 56.1 ns | **1.67× faster** |
|   64 B | **6.9 ns** |  13.4 ns | 61.6 ns | **1.93× faster** |
|  256 B | **7.0 ns** |  30.8 ns | 78.1 ns | **4.40× faster** |
| 1024 B | **8.7 ns** |  97.7 ns | 63.5 ns | **11.17× faster** |

**Warm bulk burst** (`bench_direct_alloc`, alloc 1024 then free 1024 — 1 alloc
+ 1 free per pair; no reuse WITHIN one iteration's allocation half, but
criterion reuses freed cache/freelist/pool blocks ACROSS iterations, so this is
warm, not truly cold/first-touch. Historically the worst case where mimalloc's
cheaper carve led at tiny sizes):

| Size | SeferAlloc | mimalloc | System | Sefer vs mimalloc |
|---|---:|---:|---:|---:|
|   16 B | **6.1 ns** |   6.9 ns | 64.0 ns | **1.14× faster** |
|   64 B | **6.9 ns** |   9.6 ns | 74.3 ns | **1.39× faster** |
|  256 B | **6.9 ns** |  11.0 ns | 61.1 ns | **1.59× faster** |
| 1024 B | **6.7 ns** |  21.5 ns | 95.0 ns | **3.19× faster** |

(Measured 2026-11-04 via `npm run bench:table` on the NL-9 tree (PR #201, `production` without
`misuse-checks`; raw log `docs/perf/_raw_nl9_bench_table.log`, tables rewritten from it by
`scripts/nl9_readme_tables.mjs`) — Windows dev host, criterion `sample_size(10)`, same R5-R3 methodology as before
(the previous table, 2026-10-29 on the G1-K7 tree, `docs/perf/_raw_g1_k7_bench_table.log`, spans several waves of
changes and a quieter or busier host; the two are not a paired comparison). A second full run the same day
(`docs/perf/_raw_nl9_bench_table_run2.log`) reproduces SeferAlloc's absolute figures (6.1–10.4 ns per pair in these
three groups, within 1.5 ns of this run) while mimalloc's 16 B cells move (bulk burst 6.9 → 6.1 ns, churn + write
11.7 → 7.2 ns), so the 16 B "faster" cells are ties within noise: run 2 reads 1.01× slower (bulk burst) and 1.00×
slower (churn + write) there; from 64 B up the lead holds in both runs
(TLS-heap reset between groups + rotated arm order per `(group, size)`, see
`docs/agent_reviews_round5/performance_review.md` §4.1 items 2-3). This
single-host run carries the usual ±15-20% noise band; treat the relative
shape and order of magnitude as the signal, not the exact percentages — an
isolated single-run wall-clock delta on this host cannot distinguish "the
code changed" from "the host was busier this time"
(see `docs/perf/R5_R2_CHURN_REGRESSION_PAIRED_AB.md`, which needed 20
alternating paired repetitions to separate a real effect from this exact
class of noise). The deterministic tie-breaker for this exact churn path is
`npm run iai`: `docs/perf/IAI_BASELINE.md`'s R5-R2b entry shows `Ir` for
`churn_256b`/`small_churn_16b` DROPPED 20.6% across the whole round4+round5
window (42,880 → 34,036), i.e. the hot path got strictly cheaper by the one
noise-free measure available — the wall-clock ratios above should be read
as "SeferAlloc vs mimalloc/System, this run", not as "SeferAlloc got slower
since the last table." vs `System`: ~4–7× faster across the board, same
shape as before.)

**Not refreshed at `d5e89119` (#219, 2026-11-26).** Two full `npm run bench:table` runs at `origin/main`
`d5e89119` (`large-cache-adaptive` in `production`) under a 10 % CPU cap
(`docs/perf/_raw_p219_bench_table_run1.log`, `docs/perf/_raw_p219_bench_table_run2.log`) do not reproduce each other: in the four canonical sized groups
30 of 48 cells differ by more than 2× between the runs (largest 37.3×, Churn + write 1024B SeferAlloc; e.g.
mimalloc warm bulk burst 16B 42.5 → 6.0 ns, SeferAlloc churn + write 16B
87.2 → 16.0 ns; per-cell list `docs/perf/P219_BENCH_TABLE_REPRO_summary.csv`). The tables above
therefore stay at their NL-9 values. The deterministic refresh for `d5e89119` is the `#219` section of
`docs/perf/IAI_BASELINE.md`.

**#224 combined IAI update (2026-11-29):** the post-#225 dispatch `cold_alloc_free_256x16b` result is 30,587 Ir (LTO) and 35,484 Ir (no-LTO), against 30,289 mimalloc Ir in both profiles: 0.98% and 17.15% above mimalloc, respectively. The controlled base→d9 delta is attributable to #223 commit `a5e3f96f` bundling the entire SmallSidecar backing change; PR #305 control run head `1e81884bf68455f5763aaa1d71b6e9faabac0392` confirms source equivalence. LTO `multiseg_cold_256k` +2.33% is accepted because removing `#[inline]` on `ActiveKindIndex::next` costs more in no-LTO; experiment 46200600619 is context only, not a result. Main moved post-`be2d854e` through PR #310 Large reservation contract changes (+5 Ir only on Large-reserve paths); no remeasurement. No new wall-clock run was made. Exact run identities and evidence: [`docs/perf/P224_COMBINED_MEASUREMENT_REPORT.md`](docs/perf/P224_COMBINED_MEASUREMENT_REPORT.md).

### Paired short-sample table (`npm run bench:table:paired`)

The criterion table above measures each allocator in its own long window, so host
noise that moves between windows lands on one arm only, and it is built with
`internals bench-internals`, which add diagnostic counters to SeferAlloc's hot
path. The paired table ([`scripts/bench-table-paired.mjs`](scripts/bench-table-paired.mjs),
`examples/bench_table_paired.rs`) times the same bodies under plain `--features
production`: per round all three arms run one short sample back to back, the arm
order walking all six permutations; a cell is the median over 3 processes of each
process's minimum over 200 rounds, with the range of those minimums in parentheses
(ns/pair). Report, raw samples and manifests:
[`docs/perf/BT1_PAIRED_BENCH_TABLE.md`](docs/perf/BT1_PAIRED_BENCH_TABLE.md).

Steady state — each churn working set of 256 lives for the whole run; 2048 pairs per sample:

**Warm bulk burst** (alloc 1024 then free 1024):

| Size | SeferAlloc (ns/pair) | mimalloc (ns/pair) | System (ns/pair) | Sefer vs mimalloc |
|---|---:|---:|---:|---:|
| 16B | 4.2 (4.2–4.4) | 4.6 (4.5–4.6) | 42.9 (42.7–43.3) | **1.08× faster** |
| 64B | 3.8 (3.8–3.9) | 6.2 (6.0–6.2) | 43.8 (43.5–43.8) | **1.64× faster** |
| 256B | 4.4 (4.3–4.5) | 7.7 (7.6–7.9) | 56.0 (44.2–56.9) | **1.76× faster** |
| 1024B | 6.1 (6.0–6.3) | 15.9 (15.6–16.0) | 45.4 (44.9–82.5) | **2.61× faster** |

**Churn, non-writing**:

| Size | SeferAlloc (ns/pair) | mimalloc (ns/pair) | System (ns/pair) | Sefer vs mimalloc |
|---|---:|---:|---:|---:|
| 16B | 4.0 (4.0–4.0) | 5.6 (5.5–5.6) | 38.6 (37.9–39.3) | **1.41× faster** |
| 64B | 3.9 (3.9–3.9) | 6.0 (5.7–6.2) | 41.3 (41.1–42.3) | **1.54× faster** |
| 256B | 4.0 (3.9–4.0) | 9.3 (8.6–9.4) | 35.6 (35.5–36.3) | **2.35× faster** |
| 1024B | 4.0 (3.9–4.0) | 16.9 (15.9–19.4) | 43.8 (40.9–43.8) | **4.28× faster** |

**Churn + write**:

| Size | SeferAlloc (ns/pair) | mimalloc (ns/pair) | System (ns/pair) | Sefer vs mimalloc |
|---|---:|---:|---:|---:|
| 16B | 4.2 (4.1–4.6) | 5.5 (5.5–5.5) | 39.3 (38.6–39.3) | **1.32× faster** |
| 64B | 4.1 (4.1–4.2) | 5.6 (5.5–5.6) | 41.3 (41.0–42.8) | **1.37× faster** |
| 256B | 4.2 (4.2–4.2) | 8.8 (8.5–8.9) | 38.7 (38.2–39.2) | **2.08× faster** |
| 1024B | 4.4 (4.4–4.5) | 19.1 (19.0–19.8) | 63.1 (61.5–72.9) | **4.31× faster** |

Fresh working sets — each sample prefills 16 new sets and runs one body on each (16 384 pairs), the shape criterion's `iter_batched` produces:

**Churn, non-writing**:

| Size | SeferAlloc (ns/pair) | mimalloc (ns/pair) | System (ns/pair) | Sefer vs mimalloc |
|---|---:|---:|---:|---:|
| 16B | 3.9 (3.8–4.0) | 5.4 (5.3–5.4) | 37.3 (36.7–37.8) | **1.38× faster** |
| 64B | 3.9 (3.9–4.0) | 7.0 (7.0–7.2) | 37.3 (36.8–38.8) | **1.78× faster** |
| 256B | 4.0 (3.9–4.3) | 8.6 (8.5–8.8) | 38.5 (37.7–41.3) | **2.17× faster** |
| 1024B | 4.3 (4.3–4.4) | 65.9 (65.9–68.4) | 41.8 (40.1–43.8) | **15.29× faster** |

**Churn + write**:

| Size | SeferAlloc (ns/pair) | mimalloc (ns/pair) | System (ns/pair) | Sefer vs mimalloc |
|---|---:|---:|---:|---:|
| 16B | 4.1 (4.0–4.2) | 5.6 (5.5–5.6) | 37.4 (36.9–37.6) | **1.34× faster** |
| 64B | 4.2 (4.1–4.3) | 7.3 (7.1–7.4) | 37.6 (37.0–39.0) | **1.74× faster** |
| 256B | 4.5 (4.4–4.6) | 8.8 (8.7–9.6) | 39.6 (38.5–39.9) | **1.95× faster** |
| 1024B | 5.1 (4.9–5.7) | 66.2 (65.8–69.7) | 45.9 (42.4–47.5) | **13.09× faster** |

(Measured 2026-11-25, commit `8390fee6` — `production` with `large-cache-adaptive`, task #217 — same Windows dev host as the criterion table, every process under a 10 % hard CPU cap; raw samples, manifests and CSVs in `docs/perf/p217/` (`bench_paired_*`), tables printed by `node scripts/bench-table-paired.mjs --from <prefix>` after `gunzip` of the `.jsonl.gz` samples. The previous tables were measured 2026-10-29 on commit `73241d28`; built with the `bench:table` feature set instead, every SeferAlloc cell was 1.3–3.4 ns/pair higher while mimalloc moved by at most 0.6 ns — see the BT1 report.)

**The 256 B churn loss is GONE (Э6, P6) — and M2 got stronger, not weaker.**
Through P5 sefer-alloc trailed mimalloc at 256 B churn (~1.16–1.25× slower), and
the docs pinned that on "the M2 bitmap price". That framing was incomplete: the
real cost was a stale per-heap key stamped into the freed block's **body**
(word1) and read back as a magazine double-free filter — on a non-writing bench
the key survived the free and forced a slow-path scan plus a cold/conflict cache
line touch at the 256 B stride. **Э6 removed the key entirely**: the two exact
oracles (in-magazine scan + the `BinTable` `is_free` bitmap, both hot metadata)
now run unconditionally and **the own-thread magazine free path does not
touch the block body**. The later-added remote spill was removed by the
terminal-sidecar cutover. On the historical realistic writing pattern
sefer-alloc now **leads at every size** (256 B
1.64× faster, 2026-07-10); the artificial non-writing pattern leads too
(256 B 2.12× faster). This is
not a trade for safety — M2 was **strengthened**: the pre-Э6
flushed-double-free-after-user-write hole is now closed (the oracle no longer
depends on block-body contents; `tests/regression_merged/regression_magazine_oracles.rs` test (c)
is RED pre-Э6, GREEN on Э6). Every P0–P6 speedup deleted a tautology, never a
guard.

**Where we trailed — the warm bulk burst at 16–64 B and non-writing churn
at 16–64 B (2026-10-29 re-measurement on the G1-K7 tree: bulk burst 16 B
2.46×, 64 B 1.44× slower, 256 B 1.04× slower, 1024 B 1.74× faster; churn
16 B 1.18×, 64 B 1.13× slower). The 2026-11-04 re-measurement on the NL-9 tree (tables above)
no longer shows a deficit: 16 B is a tie within noise, 64 B and up lead in both runs.** This was the
cold carve path (`global_alloc`, no reuse), unchanged by Э6 (which targets
only the churn free path). The residual was honest per-block work — page-map
writes and page faults on genuinely fresh pages, not ceremony — documented in
[`docs/perf/PERF_PLAN_beat_mimalloc_small_medium.md`](docs/perf/PERF_PLAN_beat_mimalloc_small_medium.md).
The `alloc-runfreelist` experimental feature (PERF-3) attempted to close
exactly this cold/recycle gap via a run-encoded freelist representation and
was **honest-rejected** — it regressed every one of the 11 iai benches
*including the four cold/recycle targets*, and the wall-clock judge confirmed
the regression direction and magnitude (+40 %/+43 % on the 16 B/64 B cold
storm); see
[`docs/perf/PERF3_RUN_FREELIST_EXPERIMENT.md`](docs/perf/PERF3_RUN_FREELIST_EXPERIMENT.md).
The feature and its source (Ф1–Ф4: `run_stack.rs` + the gated branches in
`alloc_core_small.rs` / `alloc_core_small_magazine.rs` / `alloc_core_small_pool.rs`
/ `segment_header.rs`) have been **removed entirely** (R6-CQ-4); the experiment
record stays as institutional memory, so a reader does not need to wonder
whether work on this gap is silently ongoing.

The DETERMINISTIC counterpart to these noisy single-host wall-clock ratios is
the instruction-count `perf_gate_iai` gate (Valgrind, Linux-only CI): the P0
benches (`cold_alloc_free_256x16b` / `_256x64b`, `churn_256b`) plus the new
`churn_write_256b` bench (#150) exist to confirm the per-op `Ir` deltas of
Э1–Э6; their `Ir` baseline is captured on the first Linux perf-gate run.

### MT cross-thread (`examples/malloc_macro.rs`, larson + mstress)

> **2026-10-30 correction:** these tables predate the harness fix in
> [`docs/perf/G1_MT1_HARNESS_SHIM.md`](docs/perf/G1_MT1_HARNESS_SHIM.md),
> which moves every `alloc`/`dealloc` behind an `#[inline(never)]` shim
> (the `__rust_alloc` boundary). That report holds the current-build A/B.

**Historical 0.2.0 numbers** — the MT macro-benchmarks were NOT re-run for
0.3.0 this pass (the single-thread criterion tables above were); the crossover
shape (mimalloc leads at T=1, SeferAlloc leads at T≥2) is expected to hold but
the exact figures are not current-build. Historical legacy worker-window
million-legacy-ops/sec (see the metric clarification below), T = 1 / 2 / 4
worker threads, unpinned.

**Metric clarification (task #249):** the columns below are the harness's
legacy **worker-window** throughput axis: summed legacy `ops` over the span
from the earliest worker's post-barrier start to the latest worker's end. The
legacy `ops` counter is NOT a count of completed alloc+free pairs. It is
incremented once per larson step, once per block that mstress's free-half
loop frees locally or hands off (a successful send is counted at the sender
although nothing is freed there), once per mstress final local free, and once
per mailbox receipt that a worker drains BEFORE its own end stamp. A
cross-thread handoff therefore counts once at the sender and a second time at
the receiver ONLY if the receiving worker drains the block before its own end
stamp; prefill allocations count not at all. A receipt drained only in the
post-join final sweep contributes to neither the `ops` numerator nor the
timed window, and thread spawn and the setup hook sit outside the window too.
The additive end-to-end axis (`run_report` / `run_report_with` in
`malloc-bench-rs`, a separate instrumented execution) counts completed
alloc+free pairs once (prefill and teardown included) over the full wall time
and exposes `handoff_sent`, `received_in_worker`, `received_after_join`,
`late_drain_ns` and the setup and cleanup boundaries; for successful handoffs
`handoff_sent == received_in_worker + received_after_join`. The historical
table values are unchanged; only the wording of the axis is clarified.

**larson** (server-churn, working-set + occasional cross-thread free):

| T | SeferAlloc | mimalloc | System | vs mimalloc |
|--:|-----------:|---------:|-------:|------------:|
| 1 | ~20.5 M | ~27.9 M | ~6.9 M | **1.36× slower** |
| 2 | ~23.2 M | ~18.2 M | ~6.8 M | **1.28× faster** |
| 4 | ~39.4 M | ~32.5 M | ~13.4 M | **1.21× faster** |

**mstress** (rounds of fill → free-half → refill, with cross-thread):

| T | SeferAlloc | mimalloc | System | vs mimalloc |
|--:|-----------:|---------:|-------:|------------:|
| 1 | ~26.6 M | ~34.0 M | ~4.1 M | **1.28× slower** |
| 2 | ~44.7 M | ~37.6 M | ~6.2 M | **1.19× faster** |
| 4 | ~84.1 M | ~64.0 M | ~13.5 M | **1.31× faster** |

`SeferAlloc` overtakes `mimalloc` at T ≥ 2 on both workloads (the
per-thread heap takes no shared lock; cross-thread frees route through
the lock-free Phase-10/12.6 remote path). Single-thread (T = 1) `mimalloc`
leads — see the verdict below.

> Reconciliation note: the mstress rows above are **historical 0.2.0
> macro-bench numbers** (this run's shape — the "faster at T ≥ 2"
> verdict). `docs/ALLOC_BENCH.md`'s Phase-13.4a mstress table shows an
> earlier snapshot where the T = 2 / T = 4 rows are within-noise
> parity vs mimalloc; the ratios differ because the two runs are
> different points in the 0.2.0 evolution, not different builds under
> the current tree. Both are labelled with their origin run.

### Warm bulk burst (`benches/global_alloc.rs::global_alloc`)

`alloc N → free N` per criterion iteration — no working-set reuse WITHIN one
iteration's allocation half (every block in that half is a fresh carve), but
criterion re-runs the closure many times so freed blocks are reused ACROSS
iterations (warm). Historically the documented worst case for a per-thread
magazine; the **P3 bump-direct batched carve (Э1)** removed the tautological
`carve → BinTable → pop` round-trip that made every virgin block pay ~40
metadata-touch instructions. This is the same measurement as the "Warm bulk
burst" column of the Performance table above (current `vs mimalloc` ratios
reproduced here for the dedicated section; absolute ns/pair for every
allocator are now in the main Warm bulk burst table above, re-measured
2026-07-14 via `npm run bench:table`):

| Size | vs mimalloc (2026-07-23, post-Round13) | (pre-P3 was) |
|---|---|---|
|   16 B | 2.37× slower | 2.6× slower |
|   64 B | **1.00× faster** | 2.0× slower |
|  256 B | 2.71× slower | 1.5× slower |
| 1024 B | **1.26× faster** | 1.2× faster |

(Warm-bulk-burst `vs mimalloc` ratios measured 2026-07-23, post-Round13 tree, same
R5-R3 methodology fix (TLS-state isolation + arm-order rotation), see
[docs/ALLOC_BENCH.md](docs/ALLOC_BENCH.md) and the main Performance table
above — all absolute ns/op columns were re-recorded in this run; the
qualitative shape — small sizes trail, 1024 B leads — is broadly unchanged
since the 2026-07-20 run, within this host's usual noise band, though 64 B
moved from a 1.98× loss to parity this run (a single-host wall-clock swing,
not attributed to any Round13 code change — Round13's one `production`
addition at that time, `class-aware-dirty`, was remote-drain-only and
iai-confirmed to add zero cost to that single-thread cold path; it has since
been removed with the old ingress. See
`docs/perf/R13_9_CLASS_AWARE_DIRTY_PRODUCTION_GATE.md` §1a/§3). The
"pre-P3 was" column is the pre-X-arc historical run, kept for the
before/after of the Э1 trajectory.)

The P3 carve removed the tautological round-trip, but the cold tiny gap
still sits at ~2.4–2.7× rather than the ~1.15–1.60× the earlier P3-era run
recorded — the residual is honest per-block work (page-map writes, page
faults on genuinely fresh pages) on a noisy single host, not ceremony, and
the deterministic signal is the iai gate below. Э6 (P6) does **not** touch
this cold carve path (it targets only the churn free path), so cold tiny
remains the one place `mimalloc` leads. The
old P7 alloc-side bulk-bypass was retired in P3 (bump-direct IS the ideal
bulk path, so the streak-detection heuristic no longer buys anything).
`fastbin` remains default-on in `production`; its M2 double-free guard is now
paid entirely in hot metadata (no block-body touch on free after Э6), so
256 B churn — previously a ~16 % loss — now **leads** mimalloc on the
realistic writing pattern (see the verdict below).

Reproduce with:

```bash
cargo bench --bench large_realloc --features "alloc-global alloc-decommit" -- large_alloc_free
cargo bench --bench global_alloc  --features production -- global_alloc_churn
cargo bench --bench global_alloc  --features production -- global_alloc_churn_write
cargo bench --bench global_alloc  --features production -- "^global_alloc/"
cargo run   --release --example malloc_macro --features "alloc-global alloc-xthread"
```

### Honest verdict

- **Where sefer-alloc wins big:**
  - **Large alloc/free OPT-E:** 12–33× faster than `mimalloc`, ~237–302× faster
    than `System` (measured 2026-07-06 post-X-arc, see
    [docs/ALLOC_BENCH.md](docs/ALLOC_BENCH.md)). The headline.
  - **Real-world churn (the common shape) — leads at 256 B and above.** On the
    realistic writing pattern: **1.57× on
    256 B**, **8.59× on 1024 B** (measured 2026-07-23 via `npm run bench:table`,
    post-Round13, see [docs/ALLOC_BENCH.md](docs/ALLOC_BENCH.md)). 16 B and
    64 B are within-noise ties this run (1.07× and 1.00× slower — see the
    Churn + write table above). The 256 B churn loss was eliminated in P6
    (Э6) — the cause was a stale per-heap key in the block body, not the M2
    bitmap; removing it also **strengthened** M2 (see below).
  - **Warm bulk burst after P3 (Э1 bump-direct carve):** the tautological
    round-trip is gone; the 2026-07-23 post-Round13 re-measurement shows a
    2.37× cold gap at 16 B and 2.71× at 256 B (vs the 2.6× / 1.5× pre-P3
    baseline on this noisy host), while 64 B sits at **parity** (1.00×
    faster, vs 1.98× slower the prior run — a single-host wall-clock swing,
    not a code-driven change) and cold 1024 B **1.26× faster**.
  - **Realloc** (`realloc_grow_geometric`): **~1.8× faster than `mimalloc`**,
    ~12× faster than `System` (re-verified by the R34-23 gate; the prior
    "~40×" figure was measured before a path-activation-oracle re-check found
    the chain's final grow exceeds the committed span and copies — see
    [`docs/perf/R34_23_REALLOC_AND_VEC_GATE.md`](docs/perf/R34_23_REALLOC_AND_VEC_GATE.md));
    `realloc_grow_neighbour_pressure` (formerly
    `realloc_in_place_unfavorable`) **~3,350× faster**, confirmed and improved
    (post-X-arc OPT-G in-place Large growth).
  - **MT macro at T ≥ 2:** larson 1.22–1.38× faster, mstress ≈parity to 1.04×
    faster (measured 2026-07-06 post-R1/R2/R3, see
    [docs/ALLOC_BENCH.md](docs/ALLOC_BENCH.md); the earlier "1.19–1.31× faster
    on mstress" was the 0.2.0 historical run — mstress is the noisier workload
    and the mimalloc column swung run-to-run this re-run).
- **Where it ties:** `manual_realloc_sim` (manual `alloc`+`copy`+`dealloc`
  geometric grow chain — NOT real `Vec`, NOT `GlobalAlloc::realloc`; 1.07×
  faster than mimalloc as of the 2026-07-23 post-Round13 re-measurement —
  this bench has swung across parity in both directions across successive
  re-measurements on this host and should be read as within-noise, not a stable
  lead or loss in either direction); 16 B and 64 B churn (see above);
  MT mstress T = 2 within noise.
- **Where it now leads (was a loss through P5):**
  - **256 B churn: eliminated the loss in P6 (Э6).** Was ~1.16–1.25× behind
    mimalloc. The real cause was a stale per-heap key stamped in the block body
    (word1) — not the M2 bitmap, as the P5 docs said — which on a non-writing
    bench survived the free and forced a slow-path scan plus a cold cache-line
    touch at the 256 B stride. Э6 moved the M2 oracle entirely into hot
    metadata and stopped touching the block body; the free path is now cheaper
    than mimalloc's (mimalloc writes `next` into the block body on every free;
    we write nothing to it). On the realistic writing pattern we now lead 256 B
    by 1.57× (2026-07-23 post-Round13; non-writing 1.71×), and M2 was **strengthened** (the
    flushed-double-free-after-user-write hole is closed;
    `tests/regression_merged/regression_magazine_oracles.rs` test (c) is RED pre-Э6, GREEN on Э6).
- **Where it loses:**
  - **Cold tiny blocks (16 B, 256 B): 2.4–2.7× behind `mimalloc`** (2026-07-23
    post-Round13 re-measurement: 16 B 2.37×, 256 B 2.71× slower; 64 B at
    parity this run). The P3
    bump-direct carve removed the tautological round-trip but did not fully
    close the gap — what remains is honest per-block work (page-map writes,
    page faults on genuinely fresh pages), not ceremony.
  - **Single-thread larson/mstress T = 1:** the historical 0.2.0 figures
    (1.28–1.36× behind `mimalloc`) were partly a harness artifact: the
    harness inlined sefer-alloc's `alloc` into the workload loop and paid a
    store-forward stall on every allocation that no `#[global_allocator]`
    program pays. With the `__rust_alloc`-style boundary (2026-10-30,
    [`docs/perf/G1_MT1_HARNESS_SHIM.md`](docs/perf/G1_MT1_HARNESS_SHIM.md))
    the gap is 1.07–1.22× on larson and 1.14–1.27× on mstress (Linux /
    Windows); at T ≥ 2 sefer-alloc leads. See
    [`docs/FASTBIN_DESIGN.md`](docs/FASTBIN_DESIGN.md) §0.
  - **Synthetic bulk (16–256 B alloc-1024-then-free-1024):** 1.5–2.3× slower
    (2026-07-20, last measured — not part of `npm run bench:table`'s tracked
    bench set, so not re-run in the 2026-07-23 post-Round13 pass above) — the
    magazine's design worst case (every free overflows, every alloc empties
    and refills). Documented trade-off; not a real-world pattern.

These losses include the cost of defensive checks and the crate's confined
unsafe seams under `production`. `GlobalAlloc::dealloc` still requires a
currently live allocation, the matching `Layout`, and exactly one free;
double-free is outside its unsafe-caller contract even while the segment
remains mapped. `production` does not check for it; with `misuse-checks` the
state-byte and stale-offset checks reject some invalid frees as no-ops, but this
is defence-in-depth, **not** a "double-free of LIVE/MAPPED memory = no-op, never
UB" guarantee. In
particular, duplicate frees while a terminal sidecar publication is pending
violate that contract; the bitmap/state-word protocol is not a license to
free one live allocation twice. Mapped foreign-pointer rejection is
best-effort, not a promise for arbitrary dangling or unmapped addresses.
The former ring↔magazine residual and `hardened` generation-wrap discussion
in older reports describes removed code, not the current production path.
The terminal-sidecar cutover still needs full feature, Miri/Loom and platform
acceptance; the historical throughput tables above are not a fresh GO verdict.

---

## Verification evidence

This is a verification-first project, but the terminal-sidecar snapshot still
needs its acceptance run. The present tree contains **616 integration test files**
(count basis: root `tests/*.rs` targets as reported by `classify-tests --json`,
confirmed by a direct file inventory),
**114 example binaries**, **35 benches**, and **30 root Loom models**
in `tests/`, plus two member-crate
real-type suites; **3 libFuzzer targets** in `fuzz/`
(`region_ops`, `global_alloc_ops`, `heap_core_ops`).
Counts cover root `*.rs` targets in each folder, excluding nested fixtures
and support modules. Nested helpers and fixtures are not separate integration targets.

| Tool | What it proves | Where in repo |
|---|---|---|
| Unit / integration tests | Construction, edge cases, end-to-end behaviour | `tests/*.rs` (616 files) |
| Examples | Executable soak, burn-in, RSS, and macro verification harnesses | `examples/*.rs` (114 files) |
| Benches | Reproducible performance and gate harnesses | `benches/*.rs` (35 files) |
| `proptest` differential | Op-stream agreement with a reference model (M1–M4) | `tests/alloc_core_differential.rs`, `tests/differential.rs` |
| `loom` | Bounded protocol interleavings; see `scripts/loom.mjs` for selected configurations | **Root (30 files):** `tests/loom_active_kind_index.rs`, `tests/loom_depot_recycle_handoff.rs`, `tests/loom_b4_r1_pin_cache.rs`, `tests/loom_b4_scan_skip_empty_publish.rs`, `tests/loom_exact_shard_actual.rs`, `tests/loom_fallback_actual.rs`, `tests/loom_g1_ingress_exact.rs`, `tests/loom_r8_maintenance_lease.rs`, `tests/loom_r11_ph4a_heap_lease.rs`, `tests/loom_r11_registry_claim.rs`, `tests/loom_r6_selector_model.rs`, `tests/loom_registry_free_slots.rs`, `tests/loom_registry_hints_actual.rs`, `tests/loom_r19_registry_free_set.rs`, `tests/loom_r20_heap_reuse_spill.rs`, `tests/loom_route_pin_unlink.rs`, `tests/loom_r11_ph4b_publish_recycle_drain.rs`, `tests/loom_sidecar_bitmap_actual.rs`, `tests/loom_sidecar_summary.rs`, `tests/loom_terminal_large.rs`, `tests/loom_terminal_owner_drain.rs`, `tests/loom_thp_ledger.rs`, `tests/loom_thp_learning_cell.rs`, `tests/loom_thp_cadence_cell.rs`, `tests/loom_thp_tuple_cell.rs`, `tests/loom_thp_policy_bank.rs`, `tests/loom_nl3_remote_reclaim.rs`, `tests/loom_nl3_owner_teardown.rs`, `tests/loom_class_tile_issue_actual.rs`, `tests/loom_class_run_records.rs`; **member suites:** `crates/primitives/once-ptr-cell/tests/loom_once_ptr_cell.rs`, `crates/primitives/tagged-index-stack/tests/loom_aba.rs`, `crates/containers/sefer-concurrent/tests/loom_epoch.rs`, `crates/containers/sefer-concurrent/tests/loom_sharded.rs`, `crates/containers/sefer-concurrent/tests/loom_r11_epoch_false_full.rs` |
| `miri` | Selected provenance/aliasing checks, not a whole-project proof | `scripts/miri-matrix.mjs` is the single manifest of Miri targets (GREEN, EXPECTED-RED with its card, WAIVED); `scripts/miri.mjs` runs it and `scripts/verify-miri-target-wiring.mjs` checks that every Miri test file is classified and wired in CI; it includes terminal `r8_global_box_provenance` cases and existing bounded regressions, including tagged-index-stack `narrow_domain_unchecked_storage`; execution for this snapshot is pending |
| Safe-surface stress (pure-safe API) | M1/M3 soundness: `alloc` never hands out aliasing pointers, so no purely-safe `Box`/`Vec`/`Arc` usage can trigger double-free/UAF | `tests/stress_safe_surface_no_aliasing.rs` (6 threads × 1500 iters × 6 size classes; zero `unsafe`; 30+ runs) |
| ThreadSanitizer | Real cross-thread races in selected binaries | `scripts/tsan.mjs` / CI; old ring-era results are not cutover acceptance |
| Valgrind `memcheck` | UAF, leaks, invalid reads at the process level | Manual: clean on all three cross-thread test binaries. Note: `helgrind` / `DRD` are inapplicable to lock-free atomic code (Valgrind doesn't model Rust atomics) — TSan is the right concurrency detector here. |
| aarch64 via `qemu-user` | Code-gen + relaxed-memory smoke on ARM | CI job + manual 13/13 tests pass. Honest caveat: TCG translation does not fully model ARM's weak-memory; real ARM hardware verification is a follow-up. |
| libFuzzer | Op-stream invariants under random input | `fuzz/fuzz_targets/region_ops.rs`, `global_alloc_ops.rs`, `heap_core_ops.rs` (fastbin magazine) |
| Soak harness | N-thread × hours stability | `examples/soak_xthread.rs` (32 / 64 / 128 workers) |
| tokio burn-in | Live `#[global_allocator]` under tokio multi-thread runtime | `examples/tokio_burn_in.rs` |
| RSS probe | Memory recovery under asymmetric cross-thread pressure | `examples/rss_probe.rs` |
| Macro-bench | MT throughput vs `mimalloc` and System | `examples/malloc_macro.rs` (larson + mstress) |
| Flamegraph profiling | Hot path identification per workload | `docs/PROFILE_FLAMEGRAPHS.md` (4 scenarios) |

Every CI job is wired (`.github/workflows/ci.yml`) and runs on every push:
test matrix on x86_64 + aarch64 (9 feature combinations), a `windows-latest`
`production` run, the workspace member crates' own suites, miri (strict- and
plain-provenance rows from the manifest), ThreadSanitizer, an MSRV (1.93) check, clippy, rustfmt.
(libFuzzer has its own nightly/manual cadence — see `fuzz/README.md` — not a
per-push job.)

The full safety stack and the relationship between layers is documented in
[`docs/ARCHITECTURE.md §8`](docs/ARCHITECTURE.md) and
[`docs/INVARIANTS.md`](docs/INVARIANTS.md).

---

## Features matrix

| Feature | Pulls in | What it enables | Default | When to use |
|---|---|---|---|---|
| `std` | — | `SyncRegion`, all `std`-gated tiers | **on** | almost always |
| `alloc-core` | `std` | The segment substrate (`AllocCore`) | off | building on `AllocCore` directly |
| `alloc-xthread` | `alloc-core` | Cross-thread publication through pinned route sidecars | off | multi-thread allocator; also pulled in automatically by `alloc-global` (R5-01) |
| `alloc-global` | `alloc-core + alloc-xthread` | The `SeferAlloc` `#[global_allocator]` face | off | process-wide allocator |
| `alloc-decommit` | `alloc-core` | Return empty-segment payload pages to OS + `SegmentTable` slot-recycle | off | long-running / DBMS workloads |
| `numa-aware` | `alloc-core` | NUMA-node stamping + local-node preference (Linux `mbind`, Windows `VirtualAllocExNuma`) | off | multi-socket NUMA hardware |
| `fastbin` | `alloc-global + alloc-xthread` | Per-thread magazine (tcache) fast path — array-based per-class pop/push, M2 protected by hot-metadata oracles (no block-body touch) | off (on under `production`) | server-churn / mixed-size multi-threaded workloads |
| **`production`** | `alloc-global + alloc-xthread + alloc-decommit + fastbin + alloc-segment-directory + primordial-lazy-commit + large-cache-adaptive + small-pool-adaptive + compact-segment-prefix` | Intended long-running bundle; terminal-sidecar acceptance and new performance gates are still pending. Explicit `start_maintenance()` is required for autonomous ownerless progress. | off | Evaluate with the current release-readiness gates before deployment. |
| `large-cache-adaptive` | `large-cache-extended` | Learns Large-cache retention from reuse; up to 256 total slots within learned target | off (on under `production`) | default long-running bundle; omit `large-cache-adaptive` and `large-cache-extended` for fixed 8-slot behavior |
| `large-cache-idle-release` | `alloc-decommit` | Opt-in owner-idle-release Large-cache mode: `LargeCacheConfig::new(CachedPayloadDecommit::Keep).release_after_idle()` selects `LargeCacheMode::IdleRelease` — on the first eligible Large owner event after a full quiet interval (`decay_interval_ms`, default 1000 ms) release at most one FIFO-oldest cached span as a whole reservation, even at or below the `headroom_bytes` floor (deliberate override). No background thread: an owner that receives no calls releases nothing. Full semantics in the Large-cache axis / P381 section above ("Owner-idle-release mode") | off; **NOT in `production`** or any bundle — `production` implies `large-cache-adaptive`, under which the idle API is deliberately unselectable; also cfg-excluded under `numa-aware`; `--all-features` pulls it; the per-PR check matrix pins the enabled-feature clippy strings `production large-cache-idle-release internals bench-internals` and its `exact-span-large` variant (under which the cfg-gated idle API is compiled out, but the feature's non-gated code and subcrate mirrors compile) | releasing retained Large spans after idle intervals when RSS matters more than post-idle reuse latency; P422 measured the opt-in pause protocol (instrumented G1 idle judge WITHOUT `#[global_allocator]`, not production): first post-pause 8 MiB operation 0.63–0.98 ms/op vs 0.13–0.14 ms/op same-profile controls, benefit 4–8 MiB usable returned per confirmed idle release and paired whole-operation RSS change −3.80/−7.56/−7.56 MiB (−1.63/−1.71/−1.71%, the RSS change of the whole operation, not released bytes) — see `docs/perf/P422_IDLE_RELEASE_RESULTS.md`; the feature-off zero-Ir proof still requires a real `ghost-zero-cost --require-ir` run that has not happened (see OPEN_ITEMS item 162) |
| `small-pool-adaptive` | `alloc-decommit` | Lets the empty-small-segment pool grow its retention target adaptively, up to a 64 segments / 256 MiB ceiling, when a heap actually empties and regrows segments (task #282); the baseline 4 / 16 MiB config knobs stay unchanged | off (on under `production`) | long-running bundle; workload evidence is G1-shape-specific (see `docs/perf/OPEN_ITEMS.md` item 159) — the mechanism is NOT exercised by G1 `regrow` |
| `alloc-stats` | `alloc-core` | Per-hit **diagnostic** counters: bumps `stats().tcache_hits` (magazine) and `stats().large_cache_hits` (large cache) on each hit. Default OFF and **NOT** in `production` — the per-hit increment is compiled out of the churn/large-cache hot paths, and without it those two `stats()` fields read `0` (all other `stats()` fields are unaffected). The counter storage lives in the shared registry slot, so toggling this never changes layout/ABI. | off | you poll `stats().tcache_hits` / `.large_cache_hits` and want the real hit counts (add alongside `production`) |
| `hardened` | `fastbin` | Opt-in own-thread interior-pointer guard, rejecting non-block starts; detected Small free-list corruption (bad head or continuation, cycle) aborts the process after a stderr line instead of returning null. It does not make duplicate or invalid foreign frees legal; the old X7 ring generation path was removed with the ring. | off | Extra misuse detection, subject to current acceptance gates. |
| `misuse-checks` | — | Checks that reject a contract violation (double free, foreign or interior pointer, a layout that differs from the allocation's, an old layout larger than the block): the per-block state byte, the payload-start and bump bounds, the flush and reclaim guards, the realloc and Large-free address checks. **Needed only when unsafe code can pass such a pointer; safe code cannot.** Without it a release build runs none of them and such a call is undefined behaviour, as the `GlobalAlloc` contract allows (debug builds keep them and abort on a hit). | off in `production`; on in `hardened` | unsafe code, FFI, untrusted pointers |
| `experimental` | `std` + deps | Lock-free `LockFreeRegion` / `EpochRegion` / `ShardedRegion` (legacy/deprecated; kept for backward compat and research baseline) | off | RCU / epoch experiments only |
| `pinning` | `experimental` + `core_affinity` | Thread-per-core pinning with `core_affinity` (`PinnedRunner` is NOT deprecated) | off | `shard == core` workloads |
| `batch-api` | `experimental` + `alloc-core` | Tcache-aware batch alloc/dealloc (`SeferAlloc::alloc_batch`/`dealloc_batch`). **⚠ No semver guarantees** — signature/behavior may change or the feature may be removed in any release while it depends on `experimental` (R12-12) | off | you have measured a real batch-size win for your workload and accept an unstable API |
| `internals` | — | Test/measurement-only access to internal module paths and selected diagnostic methods; does not enable allocator features or change crate-root re-export gates. Separate from `bench-internals`, which gates measurement-only probes. | off (not in `production`) | Internal white-box tests and measurement only; not application API. |
| `bench-internals` | — | Test/performance-only diagnostic hooks, including selected unsafe raw-pointer probes; absent from plain `production` library builds. The removed coarse-dirty and ring probes are no longer part of this feature. | off | Internal CI and measurement only; not application API. |
| `default` | `std` | Manifest alias: `default = ["std"]` | **on** (default) | No separate runtime effect beyond `std` itself; disable default features for **Region-only** `no_std` + `alloc` handle-store usage (the `alloc-core` allocator substrate itself requires `std`, so the allocator tiers do not build `no_std`). No platform scope beyond `std`'s. |
| `alloc-segment-directory` | `alloc-core` | Per-class segment directory — a lazily-materialised `class_nonempty` bitmap sidecar that replaces the linear scan over segments in `find_segment_with_free` with a walk over a bounded window of bitmap words (tested several words at a time, candidates re-validated) | off directly; **on under `production`** (since R8-3, task #216); `--all-features` also pulls it | Opens no new `unsafe` seam (reuses the existing `alloc_core::os` aperture); feature-OFF builds remain byte-for-byte semantically identical. Consumer caveat: it is a `production` member, so any `--features production` build pulls it in — build without `production` if you do not want it. |
| `primordial-lazy-commit` | `alloc-core` (+ `aligned-vmem/lazy-commit`) | Lazily commits ONLY the primordial (bootstrap) segment — the measured ~5.1x smaller first-heap commit (`docs/perf/R12_9_PRIMORDIAL_LAZY_COMMIT.md`) | off directly; **on under `production`** since R12-9; `--all-features` also pulls it | Incremental-commit effect is Windows-gated (Unix/miri reserve lazily but commit eagerly — same behaviour, no RSS deferral); overridden by `numa-aware`. The primordial segment is structurally never decommitted, so it avoids the sibling feature's decommit/recommit-cycle cost. |
| `small-segment-lazy-commit` | `alloc-core` (+ `aligned-vmem/lazy-commit`) | Lazily commits ordinary (non-primordial) small segments — reserve + B3 decommit-aware reuse of pooled/decommitted segments | off; **NOT in `production`** — R8-10 (task #223) measured 50–75x more commit/decommit syscalls on empty→pool→reuse→refill cycles; `--all-features` pulls it | Same Windows-gated-effect caveat as `primordial-lazy-commit`; stays opt-in, promotion tracked in `docs/perf/OPEN_ITEMS.md` item 26. |
| `alloc-lazy-commit` | `primordial-lazy-commit + small-segment-lazy-commit` | Pure convenience alias enabling BOTH lazy-commit policies together (the pre-R12-9 behaviour, byte-for-byte) | off; `--all-features` pulls it | No `#[cfg]` of its own; inherits the `small-segment-lazy-commit` syscall-cost caveat. Convenience/test idiom, not a distinct runtime mode. |
| `exact-span-large` | `alloc-core` | Sizes the Large/huge dedicated segment to the exact page-rounded request instead of a whole 4 MiB `SEGMENT` multiple (fixes ~15x reservation amplification — e.g. a 260 KiB request paying 4 MiB) | off; experimental, **NOT in `production`**; `--all-features` pulls it | Leaves less OPT-G in-place-grow committed headroom (see `large-reserved-capacity`); cost delta not measured in this README (item 28 CONDITIONAL-GO, not promoted). Portable code path, Windows/Unix. |
| `large-reserved-capacity` | `exact-span-large` (+ `aligned-vmem/lazy-commit`) | Gives a growing Large `realloc` a cheap in-place path via a reserved-but-uncommitted geometric (4x) VA span, committing only the missing tail | off; experimental, **NOT in `production`**; `--all-features` pulls it | Windows-gated EFFECT (incremental commit is Windows-only; Unix/miri commit the whole span eagerly at reserve); overridden by `numa-aware`. Requires `exact-span-large`, whose headroom loss it exists to counteract. |
| `large-cache-extended` | `alloc-decommit` | Widens `AllocCore::large_cache` beyond its fixed 8 base slots via a lazily-materialised 32-slot extension sidecar (40 total) | off directly; **on under `production`** via `large-cache-adaptive`; `--all-features` also pulls it | Materialises only on first overflow of the base 8 slots (zero cost below that); `large_cache_budget_bytes` remains the primary RSS control. Consumer caveat: pulled into any `--features production` build transitively — omit the `large-cache-adaptive`/`large-cache-extended` pair for fixed 8-slot behaviour. |
| `medium-classes` | `alloc-core` | Experimental exact "medium" size classes (256 KiB / 320 KiB / 384 KiB / 512 KiB / 768 KiB / 1 MiB) reusing the small-segment substrate; `SMALL_MAX` rises to 1 MiB (55 classes) | off; experimental, **NOT in `production`**; `--all-features` pulls it | Feature-OFF builds remain byte-for-byte identical; per-size cost not measured in this README (R10-2 gate, not promoted). |
| `medium-classes-wide` | `medium-classes` | Three more exact medium classes (1.25 / 1.5 / 1.75 MiB); the table grows to 58 classes / `SMALL_MAX` = 1.75 MiB, partially closing the 1–2 MiB cliff | off; experimental, **NOT in `production`**; `--all-features` pulls it | Same caveats as `medium-classes`; 2 MiB is deliberately out of scope. |
| `exact-object-proto` | `alloc-global + std` | Opt-in prototype (Ph1b): exact System object + out-of-object descriptor for narrow requests | off; **NOT in `production`**; `--all-features` pulls it | Prototype only, not promoted; not application API. |
| `page-map-diag` | `alloc-core` | Diagnostic-only per-page class bookkeeping (`PageMap` write sites); the load-bearing test oracle for the §13 dealloc-layout-class regression gates | off; **NOT in `production`**; `--all-features` pulls it | Diagnostic/test-only, not application API. The `PageMap` bytes are unconditional in every build (layout never shifts); with it OFF the carve/reset hot paths save the class read/write and `dbg_page_map_class_for` is not meaningful. |
| `virgin-zero-skip` | `alloc-decommit` | Skips `alloc_zeroed`'s explicit zero pass for genuinely first-touch ("virgin") small-carve blocks, which the OS already zero-fills; reused blocks are always zeroed explicitly as before | off; **NOT in `production`** (promotion is a separate, explicit decision); `--all-features` pulls it | Requires `alloc-decommit`; withheld unconditionally under miri; design-verified CONDITIONAL GO twice — the realised win is not re-measured in this README. |
| `compact-segment-prefix` | `alloc-core` | Opt-in compact ordinary-Small segment prefix: when effective, omits the 256 KiB per-granule `StateByte` region, so the payload starts at the page/header/table minimum (8 KiB) instead of 264 KiB. Effective-layout gate: the feature is accepted under `misuse-checks`, `hardened`, debug assertions, Miri and Kani, but those configurations keep the original full `StateByte` layout (fallback). The actual compact layout requires a release build with none of those exclusions; `--all-features` and the feature-powerset checks compile on the fallback. Part of `production` since task #473: against mimalloc the peak RSS no longer breaches the dual rule (ratio above 1.10 and delta above 64 MiB) in grow64, growmix or regrow (P504 and same-job slots), and no measured scenario is significantly slower with it (same-job slots of 2026-12-15 and 2026-12-16; in several cells the interval includes 1.00 and growmix, regrow and grow1k are faster, see `docs/perf/P504_COMPACT_PREFIX_RESULTS.md`). | off (on under `production`); feature-only in an incompatible profile selects the fallback layout | Ordinary Small segments in release builds; memory footprint of growing heaps |
| `free-route-bank-first` | `alloc-global + fastbin` | Opt-in experimental probe order of the own-thread small-free fast lane after a tier-1 memo miss: own-segment bank before the `own_cache` (the default order is the reverse). Measured NO-GO on instrumented builds (`docs/perf/P435_FREE_ROUTE_BANK_FIRST_RESULTS.md`). Has no effect together with `free-lane-own-bank`. | off; **NOT in `production`**; `--all-features` pulls it (and `hardened`, which removes the lane) | Experiments only. |
| `free-lane-own-bank` | `alloc-global + fastbin` | Opt-in own-thread small-free fast lane with ONE segment lookup: the lane reads only the own-segment bank (not the memo, then `own_cache`, then the bank) and writes neither the memo nor `own_cache`; the bank is compact, 1024 slots of one tagged root pointer in the same 8 KiB instead of 512 `(key, root)` pairs. Frees the bank cannot answer (two live segments 1024 apart in segment index, Large blocks, foreign pointers) take the unchanged chain. Takes precedence over `free-route-bank-first`. Evidence: measured on throwaway prototype builds only (GitHub run 50997173174: six AMD Linux hosts, 12 random link orders each, against `production`): `wild` 0.910 [0.904; 0.917], `growmix` 0.910 [0.906; 0.914], `grow64` 1.009 [1.004; 1.014], no other G1 scenario worse than the frozen limit; the raw data is not committed, and Windows and multi-threaded loads were not measured. | off; **NOT in `production`**; `--all-features` pulls it, but `hardened` removes the lane there | Not promoted; verify your own workload before enabling. |
| `dense-large-huge` | `alloc-global`, `alloc-decommit` | A per-heap density gate for Large blocks: each fresh Large block on base pages is checked at the thread's next Large call (`mincore`); after two blocks with at least half their pages resident, the heap's fresh Large mappings are advised `MADV_HUGEPAGE` at any Large size, over the whole usable span; checks (every 64 to 1024 Large allocations) close the gate when most recent ones are sparse. Linux with THP `madvise` and 4 KiB pages only; off under `numa-aware` and under any explicit huge-page setting. See the memory policy. | off; opt-in; part of `production-fast`, not of `production`. Evidence (`docs/perf/P650_DENSE_GATE_RESULTS.md`): dense Large blocks take 0.43 of the time of `production-fast` without it, still about 1.17 times mimalloc, with peak memory 1.12 times mimalloc | Programs that fill many Large blocks densely; measure time and peak memory yourself. |
| `production-fast` | `production + small-lane-batch + peak-retention + dense-large-huge + windows-64k-pages + class-run-records + large-region + windows-large-spans + windows-large-64k-pages` | Every speedup that costs memory, on top of `production`, behind one switch: the compact-bank free lane (`free-lane-own-bank`), the `small-lane-batch` bundle, `peak-retention` (next rows; up to 768 MiB more retained memory per process), on Linux the huge-page gate for densely written Large blocks (`dense-large-huge`) and, on 64-bit Windows, 64 KiB pages from the 33rd small segment on (`windows-64k-pages`), class records per run instead of per block (`class-run-records`, about 5 % less peak memory in `grow64`), shared huge-page regions for dense Large blocks on Linux (`large-region`, mode `Auto`) and, on Windows, smaller Large spans (`windows-large-spans`) and 64 KiB pages for dense Large blocks (`windows-large-64k-pages`). Cost: 34,688 B more metadata per heap slot (without `virgin-zero-skip`; the empty magazines of a new slot are not written), up to eight times as many small blocks cached per thread, and on Windows a doubling `realloc` chain on cold memory about 8 % slower. Evidence: single-threaded G1 scenarios on hosted Linux (`docs/perf/P638_G1_PRODUCTION_FAST_CONFIRMATION_RESULTS.md`): time is within 1.10 of mimalloc in 27 of 28 class-scenario cells, with no memory violation; the goal of all 28 is not met because of `wild` on EPYC 9V74 (about 1.11); that series ran before `dense-large-huge` joined. On Windows (`docs/perf/P645_WINDOWS_G1_STANDING_RESULTS.md`) 30 of 35 time cells and all memory cells are met, before `windows-64k-pages` joined. The last three features and the 128-slot magazine joined on 2026-12-24 by owner decision; the whole bundle was then measured against mimalloc on thirty hosts per system (`docs/perf/P668_RESULTS.md`): 31 of 32 cells pass on Linux and 30 of 32 on Windows, with no memory violation; what fails is `wild`, on EPYC 9V74 on both systems (upper bounds 1.105 and 1.103) and on EPYC 7763 on Windows (1.13). Multi-threaded loads were not measured. Under `hardened` the lane and the bundle are compiled out. | off; opt-in | Single-threaded small-object workloads where time matters more than memory; verify your own workload. |
| `large-region` | `dense-large-huge + peak-retention` | Mode `Auto` on Linux: dense Large blocks (`large_dense`) take 0.8853 of the time of `production-fast` and are level with mimalloc (1.0044 [0.9897; 1.0193]), with a peak of 0.928 of it; the G1 scenarios are unchanged (`docs/perf/P654_T3_RESULTS.md`; it joined `production-fast` as an owner exception: level, not proven faster). Mode `Always` is not measured. Shared huge-page regions for Large blocks (`LargeCacheConfig::large_region`). A heap places Large blocks up to `max_block_bytes` (alignment at most 4096) as runs of 64 KiB slots inside mappings advised `MADV_HUGEPAGE`. Mode `Auto`, the default, does so only while the heap's density gate (the one of `dense-large-huge`) is open: it opens after two densely written blocks, checks now and then, and closes when most recent checks are sparse, after which free region memory is returned; a program that writes its blocks sparsely creates no region and keeps its Large cache. `Auto` needs THP `madvise` and no explicit huge-page, budget or pool setting. Mode `Always` skips the gate; `Off` disables. `realloc` of a run always moves and `alloc_zeroed` always zeroes it. 64-bit Linux with 4 KiB pages only; off under `hardened` and `numa-aware` (`docs/perf/P654_LARGE_REGION_PRODUCT_DESIGN.md`). It also turns on the two features it implies. | off; part of `production-fast`, **NOT in `production`** | Programs that fill many Large blocks densely; measure time and peak memory yourself. |
| `small-lane-batch` | `free-lane-own-bank` | Opt-in bundle of three small-object changes on top of `free-lane-own-bank`: (1) the per-class magazine holds 128 blocks instead of 16 for 16..144 B and 64 up to 1024 B (larger classes stay at 16), a depot exchange moves 64, a full 128-slot magazine parks its oldest 64 and keeps the newest (`docs/perf/P662_RESULTS.md`), and the depot shrinks to one floor magazine for 16..144 B and none above; (2) a magazine flush that links 4 or more same-segment blocks which are not one contiguous run writes grouped free-list links (the group head names up to 7 following blocks in its own free body), so a refill reads a group with one link load and prefetches its blocks; a contiguous run, ascending or descending, keeps ordinary links; (3) each small magazine issue write-prefetches the first line of the next block (`prefetchw` on x86_64, `prfm pstl1keep` on aarch64). Cost: without `virgin-zero-skip`, `HeapCore` grows by 43,904 B and the depot in the same registry slot shrinks by 9,216 B, so a slot grows by 34,688 B net (the heap is built in place, not on the stack; a new slot does not write its empty magazines, the fallback heap is written whole), and a thread can cache up to eight times as many small blocks. Evidence: as part of `production-fast` (row above); each part alone only in throwaway prototype builds, always together with `free-lane-own-bank` (`docs/perf/P630_ALLOCATION_LEVERS_RESULTS.md`). | off; **NOT in `production`**; `--all-features` pulls it, but `hardened` removes the whole bundle there | Not promoted; verify your own workload before enabling. |
| `windows-64k-pages` | `alloc-core` | 64-bit Windows only: an ordinary small segment (not the primordial one, not Large spans or sidecars), from the 33rd one the process reserves on (`LargeCacheConfig::windows_64k_pages_after_segments`), is reserved and committed with 64 KiB pages (`VirtualAlloc2`, `MEM_64K_PAGES`, resolved at run time; absent before Windows 10 1803). The first refusal switches it off for the process and today's path is used. No effect with `numa-aware` or `small-segment-lazy-commit`. Cost: touching one byte of such a segment brings in 64 KiB instead of 4 KiB (up to 16 times the working set for blocks that are allocated and only partly written; at most the carved part of the segment). Commit charge is unchanged. On six Windows hosts (`docs/perf/P653_WINDOWS_PAIRS_RESULTS.md`, part C) the growth scenarios take 0.58 to 0.86 of the previous time; `phase` keeps 236 instead of 180 MiB resident. | off; part of `production-fast`, **NOT in `production`**; `--all-features` pulls it, but the call site is compiled out there | Measure your own workload, peak working set included, before enabling. |
| `windows-large-spans` | `alloc-core` | Windows only: a Large span is the request rounded up to an eighth of its power of two (at least 64 KiB, never above the 4 MiB rounding) instead of whole 4 MiB segments, with room for twice the size when a `realloc` moves into it. Peak commit of sparse Large loads falls to about that of mimalloc; a doubling `realloc` chain on cold memory is about 9 % slower (`docs/perf/P652_WINDOWS_LARGE_SPANS_RESULTS.md`; it joined `production-fast` as an owner exception to that bound). No effect on other targets or with `exact-span-large`. | off; part of `production-fast`, **NOT in `production`** | Programs on Windows with many sparse Large blocks, where promised memory matters. |
| `windows-large-64k-pages` | `windows-64k-pages + dense-large-huge` | Together with `windows-large-spans`, dense Large blocks (`large_dense`) take 0.7531 of the time of mimalloc with a peak of 1.0043 of it, and the other scenarios are unchanged; alone 0.8465, with a peak 0.25 % above the base (`docs/perf/P663_RESULTS.md`). 64-bit Windows: behind the per-heap density gate of `dense-large-huge`, fresh Large mappings are reserved with 64 KiB pages (`VirtualAlloc2`, `MEM_64K_PAGES`). The gate reads residency with `K32QueryWorkingSetEx`, one call for a clearly sparse block; its checks stay on 4 KiB pages. Blocks from the Large cache keep the pages they have. A refusal falls back silently. No effect elsewhere, with `numa-aware`, with `large-reserved-capacity`, or on spans that are not a multiple of 64 KiB (`exact-span-large`). Cost: up to 16 times the resident memory for a sparsely touched block of such a mapping (`docs/perf/P663_WINDOWS_LARGE_64K_DESIGN.md`). | off; part of `production-fast`, **NOT in `production`** | Programs on Windows that fill many Large blocks densely; measure time and peak memory yourself. |
| `peak-retention` | `small-pool-adaptive + large-cache-adaptive` | Part of `production-fast`. A heap keeps freed small segments and Large spans up to its own recent peak instead of returning them at the `production` limits (64 pooled segments; 256 MiB plus learned extra of cached Large bytes). Everything above those limits is charged to one process-wide budget, 768 MiB unless `peak_retention_bytes` says otherwise (steps of 32 MiB), and returned by the decay ticks, up to 128 MiB per interval from each of the pool and the Large cache. Off for a config with any explicit `budget_bytes` or small-pool knob, a headroom below 256 MiB, or `CachedPayloadDecommit::Release`. Cost: up to that budget (default 768 MiB) more retained memory per process. Most of the expected gain is a delayed return of memory, which mimalloc does too. Evidence: only as part of `production-fast` (row above), single-threaded on Linux; not measured alone (`docs/perf/P637_PEAK_RETENTION_DESIGN.md`). | off; **NOT in `production`** | Verify your own workload and memory budget. |
| `class-run-records` | `alloc-global` | The class of carved blocks below 1 KiB is recorded per run (up to two run descriptors per 4 KiB page) instead of one byte per block; a third run in a page uses the byte record. Accepts and rejects the same frees. A segment that keeps receiving frees from other threads gets the byte records too and then saves no memory. Cost: the sidecar span of a 4 MiB segment grows from 52 to 60 KiB; two-thread and four-thread exchange loads are up to 1.6 % slower. Evidence (`docs/perf/P647_CLASS_RUN_RECORDS_GATE_RESULTS.md`, 30 Linux hosts): `grow64` 0.968 of the time and 64 MiB less peak, `growmix` 0.974, `regrow` 0.980. | off; part of `production-fast`, **NOT in `production`** | Programs with many small blocks; verify your own workload. |
| `carve-first` | `alloc-global + alloc-decommit + fastbin` | Opt-in **carve-first small-segment magazine refill** prototype (task #388; P336/P419 design): on a MAG refill miss — and only there — the heap attempts a fresh bump-carve **before** draining free lists, selected by a process-level, first-config-wins `carve_first` bool published through the additive `SeferConfig` / `SeferAlloc::with_sefer_config` constructor (§ below). Ordinary magazine hits and scalar calls are never dispatched by the flag (no extra instruction or branch there). With the bool false, the enabled build's refill/retry behavior and count are exactly the pre-#388 default path; the only refill-path residue is one cold `carve_first_enabled()` branch per magazine-miss sibling (paid once at the refill miss) in carve-first-enabled builds. With the feature OFF the code is cfg-excluded, so there is nothing to branch on; no byte-identical `.text`/Ir claim is made for any configuration until the strict CI `ghost-zero-cost --require-ir` gate (without `--allow-declared-runtime`) has been run. Separately, on the fallback heap chain (feature on) each fallback allocation's `with_heap_config_carve` lookup calls `publish_carve_first`, whose already-settled cost is one Relaxed atomic load of the flag cell (bench-internals adds a second Relaxed load plus a compare and a possible Relaxed counter increment only on a conflicting explicit value; the unset first-settle runs the AcqRel/Relaxed CAS). | off; experimental, **NOT in `production`**; `--all-features` pulls it | Growth-with-few-frees workloads only, **after** reading the mandatory [carve-first warning](#carve-first-magazine-refill-carve-first-opt-in-experimental): the P419 slot measured **`wild` peak RSS ×1.5996 (+72.6 MiB)** vs the sefer no-flag build (memory rule still breached; candidate absolute 193.7 MiB vs mimalloc 422.9 MiB, with no mimalloc parity in any small scenario and `grow64` vs mimalloc 1.1312 [1.1011; 1.1620]); verify your own workload against both the default and mimalloc before relying on it. |
| `large-dense-levers` | `alloc-global + alloc-decommit` | Opt-in **Large-cache dense-placement handles** (task #427, P481 design): two default-off bools of the additive `SeferDenseConfig` / `SeferAlloc::with_dense_config` constructor — `prefault_fresh_large` (Handle A: `MADV_POPULATE_WRITE` prefault of a fresh ordinary Large reservation's requested payload after the normal THP advice, supported Linux only, ANY refusal silently absorbed) and `prefer_used_large_prefix` (Handle B: among equal best-fit Large-cache candidates of the same `usable_size`, the slot with the greatest payload-prefix history wins the tie; hint only). Both are process-level, first-config-wins; default chains settle both config cells to `false` via the if-unset publication, which happens only after a successful cold materialisation (no conflict count), so with the bools false the enabled build adds one Acquire flag load per fresh Large reservation (A) and per large allocation (B) and no OS call/selector work. With the feature OFF the code is cfg-excluded (the prefault call site, the tie-break helper, the flag module, the config type). Bench counters under `bench-internals`: `P481_PREFAULT_ACTIVATIONS/REFUSALS`, `P481_PREFIX_HITS/TIE_DEVIATIONS`, `P481_DENSE_CONFIG_CONFLICTS`. See [Large-cache dense-placement handles](#large-cache-dense-placement-handles-p481-opt-in-default-off). | off; experimental, **NOT in `production`**; `--all-features` pulls it | Dense large-block workloads; **no performance or RSS benefit is claimed** — the instrumentation exists for a later judge to measure. |
| `numa-aware-mock` | `numa-aware` | TEST-ONLY marker/gate for the NUMA mock integration tests; the mock backend itself is activated only by the build-time `RUSTFLAGS="--cfg numa_shim_mock"` flag, never by a Cargo feature | off; **NOT in `production`**; `--all-features` pulling it is harmless (it does not activate the mock) | Test-only, not application API; under plain `--all-features` (no cfg) the mock-using test files skip cleanly. |
| `lazy-commit-fault-injection` | `alloc-lazy-commit` + `aligned-vmem/fault-injection` | TEST-ONLY fixture: the ONLY manifest edge compiling aligned-vmem's commit fault-injection hooks, armed by the R7-B2/B4 grow-on-carve rollback tests to force a REAL commit to fail at an exact point in a live allocation sequence | off; only `--all-features` and fault-arming test configurations enable it — no production or opt-in bundle turns it on | Not application API. Cost caveat even when nothing is armed: one uncontended mutex acquire per commit; `production` deliberately never compiles the hook (`tests/release_graph_no_fault_injection.rs` asserts the split). |

**Feature-inventory note (docs-only audit, task #355).** The root
`Cargo.toml` `[features]` section defines **exactly 48 keys, including
`default`**, and the table above now has **exactly 48 rows, one per key
(the `default` alias included)** — **0 row-less matrix keys**; every
manifest key appears exactly once. Categories: `default` is the
default-on alias (`["std"]`); **`production`** bundles the nine
production features; **consumer-relevant opt-in** features
(`alloc-core`, `alloc-xthread`, `alloc-global`, `alloc-decommit`,
`alloc-segment-directory`, `fastbin`, `primordial-lazy-commit`,
`large-cache-extended`, `large-cache-adaptive`, `large-cache-idle-release`, `small-pool-adaptive`,
`numa-aware`, `hardened`, `misuse-checks`, `alloc-stats`,
`experimental`, `pinning`, `batch-api`, the lazy-commit variants and the
Large-span sizing pair) each carry a row stating meaning, default /
`production` / `--all-features` status and their cost or platform
caveats (several are Windows-gated-effect or unmeasured — stated per
row); the opt-in free-lane variants `free-route-bank-first` and
`free-lane-own-bank`, the opt-in `small-lane-batch` bundle built on the latter, the opt-in `large-region`, `peak-retention`, `windows-64k-pages`, `windows-large-spans`, `windows-large-64k-pages`, `class-run-records` and `dense-large-huge` rows, and `production-fast` (= `production` + `small-lane-batch` + `peak-retention` + `dense-large-huge` + `windows-64k-pages` + `class-run-records` + `large-region` + `windows-large-spans` + `windows-large-64k-pages`); the **opt-in experimental `carve-first`** prototype row (task #388)
carries the mandatory P336 memory warning; **internal/diagnostic** features (`internals`, `bench-internals`,
`page-map-diag`) and **test-only** features (`numa-aware-mock`,
`lazy-commit-fault-injection`) are gated rows explicitly marked not
application API. `--all-features` pulls every opt-in key, as intended
for the all-combinations build tier. The default is `std`; the exact
`production` list is
`alloc-global + alloc-xthread + alloc-decommit + fastbin +
alloc-segment-directory + primordial-lazy-commit + large-cache-adaptive +
small-pool-adaptive + compact-segment-prefix` (nine features, no diagnostics — `alloc-stats`,
`internals`, `bench-internals` are deliberately excluded). The manifest is
the source of truth; a full per-feature audit (each of the 48 keys with
its README coverage status) lives in
[`docs/USER_FLAGS_AUDIT.md`](docs/USER_FLAGS_AUDIT.md).
[Code-derived: `Cargo.toml` `[features]` — 48 keys counted (33 before task #391 added `large-cache-idle-release`, 34 before task #388 added `carve-first`, 35 before task #444 added `compact-segment-prefix`; `large-dense-levers`, `free-route-bank-first`, `free-lane-own-bank` `small-lane-batch`, `production-fast`, `peak-retention`, `windows-64k-pages`, `windows-large-spans`, `class-run-records`, `dense-large-huge`, `large-region` and `windows-large-64k-pages` came later); the README matrix carries a row per key, matching the manifest one-for-one]

### Carve-first magazine refill (`carve-first`, opt-in experimental)

**⚠ Warning — read before enabling.** In the P336 prototype
([`docs/perf/P336_CARVE_FIRST_PROTOTYPE.md`](docs/perf/P336_CARVE_FIRST_PROTOTYPE.md))
carve-first made the `grow64` workload about **7–11% faster** (x/b ratio
**0.892–0.934**), but that is a prototype result, not a guarantee. The
implemented flag was subsequently measured in the P419 slot
([`docs/perf/P419_CARVE_FIRST_FLAG_DESIGN.md`](docs/perf/P419_CARVE_FIRST_FLAG_DESIGN.md)
§7.1): `grow64` time vs the default build **0.9267** [**0.9018; 0.9523**],
but `wild` **peak RSS ×1.5996 (+72.6 MiB)** vs the sefer no-flag arm —
still breaching the project memory rule (ratio > 1.10 AND delta > 64 MiB).
Absolute candidate `wild` peak RSS was **193.7 MiB** vs mimalloc's
**422.9 MiB** on the same protocol, but **parity with mimalloc was not
observed in any small scenario**, and `grow64` against mimalloc was
**1.1312** [**1.1011; 1.1620**] (slower). No performance win is claimed for
any configuration. Enable it only for growth-with-few-frees
workloads where that memory headroom is acceptable. Do not enable it for mixed
workloads, high-churn workloads, containers with memory limits, or any process
where peak RSS is tight. If you enable it, verify your own workload: compare
peak RSS and time against both the default configuration and mimalloc (`mi`),
measuring warm, cold, and production-shaped runs, and guard on both memory
limits. Opting in does not waive automatic reporting: memory-limit violations
are still reported. The measurement context: the G1 judge layer measured
is direct `GlobalAlloc` calls — not `#[global_allocator]` integration and not
`Box` drops. In that harness the carve-first readback evidence costs two
Acquire atomic loads per applicable record, taken after the timer stops
(never on the measured path).

**Result contract (implemented; P419 §2 / P420 §1, task #406).** Internally
the tagged refill paths classify every refill step into exactly **FOUR
`CarveFirstOutcome` tags** — `Served`, `CapacityMiss`,
`PreparedCommitMiss`, `ResourceFailure` — but the caller observes exactly
**THREE outward response buckets**, because a `PreparedCommitMiss` is
folded by the Stage-0 caller into the same bucket as a `CapacityMiss`:

- **Served** (`CarveFirstOutcome::Served`) — a nonzero prefix of fresh
  blocks was carved and issued.
- **Clean fallthrough (Stage-0 no-issued-state fallthrough)** — the union
  of TWO internal tags, `CarveFirstOutcome::CapacityMiss` (the plain
  **no-space capacity miss** at the bump position) and
  `CarveFirstOutcome::PreparedCommitMiss` (a **commit-charge miss after a
  successful sidecar prepare**): nothing was carved, issued or
  issued-state mutated and the pre-#388 refill continues. On the miss the
  prepared leaves are retained accepted state, a single existing fallback
  counter records the miss (one counter serves both tags), and the
  ordinary legacy free-before-bump refill runs. **Distinguish the two
  tagged-refill shapes:** this folding applies ONLY to the FIRST Stage-0
  tagged refill, where a first-refill `PreparedCommitMiss` rides the same
  single fallback counter + legacy tail as a `CapacityMiss`. It is a
  different mechanism from the outer **rescue-retry**: the P420 §1.4
  retry predicate admits ONLY a first `CapacityMiss` (with rescue-drain
  progress > 0) for its single retry, and any `PreparedCommitMiss` that
  ever surfaced inside the legacy tail's tagged refills is treated
  defensively as a final stop, never a rescue. Caveat: under
  `small-segment-lazy-commit`, the decommitted marker can be cleared
  before the failing `commit_pages` and is not restored on the miss
  return, so "nothing mutated" means no issued state, not a
  byte-identical segment; the retained sidecar leaf's backing memory
  persists until the normal reset/teardown path reclaims it.
- **Prepare failure** (`CarveFirstOutcome::ResourceFailure`) — the sidecar
  prepare itself refused mid-range (possibly a partial prepare): the
  request returns **null**, counts exactly one rollback, moves no issue
  counter, and starts the next refill from the same bump.

Additional behavior when the flag is enabled: a **partial prepare** (some
leaf groups promoted, then a refusal) returns null with no retry; a
**persistent OOM on the tagged-tail retry** likewise surfaces as null. The
retained **sidecar leaf may stay prepared with zero issued blocks** — be
precise about what reclamation means: an ordinary owner reset **clears the
leaf's class codes** (so no stale class code survives a reset) but does
**NOT free the leaf's backing memory**; the backing persists until the
segment's teardown path releases it, so a zero-issued prepared leaf keeps
paying its backing-memory footprint (the memory cost named in the warning
above) across resets and until teardown. Configuration is
**process-level, first-config-wins**: the first successful cold bind
publishes the `carve_first` value; later conflicting instances are
absorbed (counted under `bench-internals`, never reconfiguring). Platform
scope: the genuine lazy-commit fault legs (and the tests pinning them) are
**Windows-only** (`windows`, `not(miri)`, no `numa-aware`); on other
platforms the flag compiles but its lazy-commit fault rows have no
executed coverage. `production` **excludes** the flag: it is default-off,
opt-in via `SeferConfig` only.

**What it is and how to enable it.** The `carve-first` Cargo feature (task
#388) ships the P419-designed opt-in refill mode: on a MAG magazine refill
miss — and only there, before the first discovery/free-drain — the heap
attempts a fresh bump-carve of the refill batch. Everything else is default
behavior: ordinary magazine hits and scalar calls (including the scalar batch
API refill and `alloc_zeroed`'s virgin-skip logic) are not dispatched by the
flag, with no extra instruction or branch on those paths.

The API is the additive wrapper designed in P419 §3 — **no field was added to
`LargeCacheConfig`** (avoiding the literal-compatibility break documented by
P395 §6). `SeferConfig` bundles the existing `LargeCacheConfig` defaults plus
one bool, `.carve_first(bool)`, default `false`; it is consumed only by the
new sibling constructor:

```text
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, SeferConfig};

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_sefer_config(
    SeferConfig::new(CachedPayloadDecommit::Keep).carve_first(true),
);
```

`SeferConfig::new(choice)` takes the mandatory `CachedPayloadDecommit`
choice (no default); `SeferConfig::new(CachedPayloadDecommit::Keep)` is
byte-identical allocator behavior to
`SeferAlloc::new(CachedPayloadDecommit::Keep)` /
`SeferAlloc::with_config(LargeCacheConfig::new(CachedPayloadDecommit::Keep))`.

**Binding semantics: process-level, first-config-wins.** Whichever
`SeferConfig` publishes first on the cold initialization chain fixes the
process-wide `carve_first` value; later instances with a different value are
absorbed without reconfiguring anything (counted under `bench-internals`).
This matches the existing binding semantics of the per-process small-path
knobs: a registry slot's config is fixed at its first materialization and
survives slot recycling; the config is consulted only on the cold first bind.

**Cost when disabled — be precise about the levels.** The owner decision is
two-level:

- **Feature level (compile-time):** with the `carve-first` feature OFF, the
  crate code is cfg-excluded — there is no flag read, no branch, and no
  carve-first body in the build at all. The feature is default-off and **NOT
  in `production`**; this is not a production-mode promotion. Byte-identical
  `.text`/Ir for any configuration is **not claimed** until the strict CI
  `node scripts/ghost_zero_cost.mjs --base origin/main --head <head>
  --require-ir` gate (without `--allow-declared-runtime`) has actually run
  and passed.
- **Runtime-bool level:** in a carve-first-enabled build the runtime bool is
  real, not a compile-time const, so a build with the feature on but the flag
  still **false** keeps the pre-#388 refill/retry behavior and count exactly,
  but the magazine-miss siblings each carry **one cold
  `carve_first_enabled()` branch**, evaluated once per refill miss (the flag
  is never stored in or read by
  `HeapCore`/`AllocCore`/`PerClass`/`Tcache` — its readback lives in the
  registry crate outside every heap struct, so `HeapCore`'s static pin
  (`assert!(size_of::<HeapCore>() <= 9472)`) stays satisfiable; pin <=9472
  only — no new measured size has been performed). The fast paths (magazine
  hits, scalar calls) never load or branch on it.
- **Fallback-chain lookup (feature on):** the one-time cell publication on a
  successful cold TLS/fallback bind is not per-allocation, but the fallback
  helper `with_heap_config_carve` runs on **every fallback allocation** and
  calls `publish_carve_first` (`crates/core/sefer-registry/src/fallback.rs`)
  before taking the fallback lock. On an already-settled cell that call is
  exactly **one Relaxed atomic load** of the flag
  (`crates/core/sefer-registry/src/registry/carve_first_flag.rs`); under
  `bench-internals` an already-settled cell additionally takes a second
  Relaxed load plus a compare, and a conflicting explicit value adds one
  Relaxed `fetch_add`; without `bench-internals` the settled path is the
  single Relaxed load only. An unset cell runs the settle
  `compare_exchange(UNSET, v, AcqRel, Relaxed)` once. This is not "one
  branch" — it is the atomic accounting above, on the fallback path only
  (TLS-cached heaps never touch it).
- **G1 judge reader diagnostics (measurement only):** the
  `g1_wild_judge` readback/counters APIs exist only under the full
  `carve-first` + `bench-internals` conjunction
  (`src/global/sefer_alloc/core.rs:487,498`). In a FULL-CONJUNCTION build,
  each applicable record (sefer-config arms) performs **two Acquire atomic
  loads** of the flag after the timer stops — one from
  `carve_first_diag::readback_gate(arm)` (`enabled.rs:506`) and one from
  `carve_first_diag::readback_json(arm)` (`enabled.rs:782`), each calling
  `SeferAlloc::dbg_carve_first_readback()`. In a carve-first-only build
  WITHOUT `bench-internals` the readback is unavailable: the fail-closed
  gate check is silently skipped and the JSON emits
  `carve_first_resolved: null` with
  `carve_first_readback_scope: "unavailable_without_bench_internals"`; for
  `mi`/feature-off the scope is `"not_applicable_binary_or_arm"`, with no
  flag load. These are post-timer diagnostics, never on the measured
  allocation path.

**Feature interactions are listed in the feature matrix and are not claims.**
`carve-first` requires `alloc-global + alloc-decommit + fastbin` (the
magazine-refill carve path's runtime substrate). See
`docs/perf/P419_CARVE_FIRST_FLAG_DESIGN.md` and the
P420 implementation notes
([`docs/perf/P420_CARVE_FIRST_IMPLEMENTATION_NOTES.md`](docs/perf/P420_CARVE_FIRST_IMPLEMENTATION_NOTES.md))
for the design and stage/authorization context.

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
For embedded / `no_std` use, stay with the default `std` feature.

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
| `mode(m)` | `LargeCacheMode::Lazy` | `LargeCacheMode::Lazy` is the default. `LargeCacheMode::IdleRelease` is available **only** with the `large-cache-idle-release` feature (default off, NOT in `production`, excluded under `large-cache-adaptive` and `numa-aware`) — see [Owner-idle-release mode](#owner-idle-release-mode-opt-in-task-391-large-cache-idle-release) above. The enum is `#[non_exhaustive]` (future modes may be added as non-breaking variants). Implemented today: `Lazy` (default) and the feature-gated `IdleRelease`, whose restrictions above are enforced — the idle API is cfg-compiled only under `all(feature = "large-cache-idle-release", not(feature = "large-cache-adaptive"), not(feature = "numa-aware"))`, so a resolved `IdleRelease` mode cannot exist in those builds. |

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
For a hard RSS ceiling (containers, mobile), add
`.budget_bytes(512 * 1024 * 1024)` to your config (or whatever fits).

### Decommitting cached Large payloads (`decommit_cached_payload`, mandatory `CachedPayloadDecommit` choice)

The cached-payload decommit policy is a **mandatory explicit choice** with **no default** anywhere: every constructor (`LargeCacheConfig::new(choice)`, `large_dense(choice)`, `for_profile(profile, choice)`, `Profile::to_config(choice)`, `SeferAlloc::new(choice)`, `SeferAlloc::with_profile(profile, choice)`, `SeferConfig::new(choice)`, `SeferDenseConfig::new(choice)`, `AllocCore::new(choice)`, `AllocCore::new_with_owner(owner, choice)`, `HeapRegistry::claim_lease(choice)` / `dbg_claim_lease(choice)`) requires a `CachedPayloadDecommit` (`Keep` or `Release`). `Keep` is the former `false` (the cached payload stays committed — the measured branch, reproducing the previous default behavior byte-for-byte); `Release` is the former `true` (both Large-cache deposit sites decommit the freed payload while KEEPING the cache slot, its VA reservation and its byte accounting). The `LargeCacheConfig` field `decommit_cached_payload` has type `CachedPayloadDecommit`, and the `.decommit_cached_payload(bool)` setter (`true` -> `Release`, `false` -> `Keep`) remains an explicit override chained on the builder. A hit still returns the non-fresh signal so `alloc_zeroed` keeps its explicit zeroing. On Linux/Android the payload re-faults lazily as zero pages; on Windows the hit path recommits the payload range before any header or payload write, and a refused recommit releases the reservation and falls back to a fresh mapping or null. The Darwin family, the four BSDs, miri and the `aligned_vmem_mock` backend are documented no-ops (the compile-time query `Reservation::decommit_reclaims_and_zeroes()` is `false`, so no call is made). `budget_bytes`, `headroom_bytes`, decay and `IdleRelease` are unchanged; THP advice is fresh-only, so a decommitted reuse is THP-cold and the advised-byte ledger is not RSS; realloc move destinations and Small-to-Large promotions use the same hit path. The choice is per-heap first-claim-wins: a conflicting later request keeps the old value and increments `config_conflicts_total()` (not the THP tuple counter). Readback: `LargeCacheConfig::resolved_decommit_cached_payload()` (`Keep` -> `false`, `Release` -> `true`), `dbg_resolved_decommit_cached_payload()` (`internals`), and `LargeCacheRuntimeConfig::decommit_cached_payload` (the resolved `CachedPayloadDecommit` choice) via `SeferAlloc::dbg_current_large_cache_runtime_config()` (`bench-internals` + `internals`).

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
the adaptive ceiling** — the two knob pairs are independent. To cap the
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
[`docs/perf/R27_4_REAL_DEFAULT_AB_GATE.md`](docs/perf/R27_4_REAL_DEFAULT_AB_GATE.md).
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
[`docs/perf/R27_3_POOL_RETENTION_GATE.md`](docs/perf/R27_3_POOL_RETENTION_GATE.md).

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
[`docs/perf/CF1_POOL_SEGMENTS.md`](docs/perf/CF1_POOL_SEGMENTS.md).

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
  travel with a heap. The first heap materialised with an explicit config publishes it; every thread adopts it at its
  first insert into the cache. A different value from a later config is ignored (it is not counted by
  `config_conflicts_total`). Build the `SeferAlloc` static with the value so every heap carries the same setting.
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
  [`P281`](docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md) §4.2–4.3 (`docs/perf/p281/`). The owner phase alone is not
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
Task #332 stage A adds two further knobs, `.huge_page_extent(ThpExtent)` and `.huge_page_origins(ThpOrigins)`; both default to the pre-existing behavior (`ThpExtent::PayloadPrefix`, `ThpOrigins::Both`) — the default is unchanged: an unset config behaves byte-identically to before. The first config that publishes the THP tuple fixes it; later configs are ignored. The runtime setter may publish a whole versioned policy that supersedes the config tuple for subsequent fresh reservations, and each later runtime publication updates the runtime policy. The two enums are re-exported from the crate root with the other THP types (`sefer_alloc::{ThpExtent, ThpOrigins}`, `alloc-core` + `alloc-decommit`) and from `sefer_alloc::alloc_core` (the latter path needs `internals`); the internal origin tag `ReservationOrigin` is a doc-hidden internal tag consumed by the advice path's `ThpOrigins` filtering — it is exported from the `sefer-alloc-core` workspace crate (with a crate-private `sefer-registry` alias) but is **not** part of the user-facing public API: there is no `sefer_alloc::alloc_core::ReservationOrigin` (or any other root reexport) and none is intended. **Source-compatibility note:** the THREE new public `LargeCacheConfig` fields — task #332's `huge_page_extent` and `huge_page_origins` and task #410's `huge_page_realloc_min_bytes` (`Option<usize>`) — make field-complete struct literals of that type (no `..base` struct update) a source break (they stop compiling until all three fields are added); `LargeCacheConfig::new(choice)` and the setters are unaffected. The same applies to the public `ThpTuple` struct, whose task #332 `extent` / `origins` fields break field-complete `ThpTuple { ... }` literals and full destructuring patterns written without `..`; task #410 ALSO adds a new public `ThpTuple` field, `huge_page_realloc_min_bytes: Option<usize>`, so field-complete `ThpTuple { ... }` literals and full destructuring patterns written without `..` break again for that field as well; #410 additionally extends the packed format to six words (format v2: a presence flag in word-0 bit 22 and the minimum value in word 5 `w5`), and the built-in codec decodes a five-word v1 tuple identically (bit-22 flag absent, `w5` defaulting to `None`), but hand-rolled code that hardcoded the five-word v1 layout or word count must move to the versioned codec or add the sixth word. The `#[doc(hidden)]` `AllocCore::alloc_large` also gained an `origin` parameter (hidden low-level path only — normal `alloc`/`new` callers are unaffected). No exhaustive `LargeCacheConfig { .. }` literal exists in this repository (verified by search: only the crate-internal constructions in `sefer-policy`'s `large_cache_config.rs` and `profile.rs`).
A knobless config publishes nothing, so a tuple read before publication uses defaults; another `AllocCore` may later publish the first explicit tuple. VMA policy is chosen once for each fresh reservation and is not recalculated on a cache hit or in-place growth, so a mapping retains its original advice policy.
Task #343 Stage B v1 adds the process-wide RUNTIME setter, independent of allocator construction: `SeferAlloc::set_huge_page_policy(HugePagePolicy) -> Result<u64, HugePagePolicyError>` and `SeferAlloc::huge_page_policy() -> HugePagePolicySnapshot` (the retained setter signature has exactly one policy argument; feature gates `alloc-global` + `alloc-decommit`, absent under `numa-aware`; the types re-export from the crate root). The setter publishes a WHOLE versioned policy value — mode, minimum, advised-byte budget, `Auto` gradient, extent, origins and (task #410) the realloc-move minimum `huge_page_realloc_min_bytes` — under a two-bank seqlock cell; versions increase by one per accepted publication and never wrap (exhaustion returns `HugePagePolicyError::VersionExhausted`). There is NO user callback anywhere in this design. A fresh Large allocation takes a bounded descriptor-and-bank snapshot, with bounded retries (not necessarily one literal load under contention). Consuming a NONZERO Auto token in the owner's training path performs one Relaxed version probe and, only when the saved version still matches, one bounded coherent snapshot read (at most eight descriptor Acquire loads plus the bank words). A version-zero token instead performs exactly one Relaxed descriptor read; that read determines whether the token is current or stale, and when current the first-config tuple is then read through `ThpRuntime::current()` (a Stage-A read, not another Stage B snapshot). Small allocations, Large-cache hits, and ordinary in-place realloc with no token read no policy state; in-place realloc consuming a NONZERO token performs the one version probe. The public getter uses a seqlock retry loop, so it is lock-free but not wait-free and may retry/yield while a setter publishes. A publication affects NEW fresh Large reservations only: existing mappings, their advice and their ledger charges are never revisited and the ledger is never reset — a reservation's budget is taken from ITS OWN snapshot, so lowering the budget stops new issuances only after existing charges are given back. The first-config write-once tuple (`LargeCacheConfig` THP knobs) is a distinct first-publication-only tuple and its `thp_tuple_conflicts` accounting stays separate and untouched: a setter that wins before the first config keeps its value, and the later config still performs its existing first-config accounting. The first-config tuple's extent and origins cannot be selected per allocation; the runtime setter's policy may be updated separately. `Auto` saves its snapshot's policy version inside its control-observation token (version 0 preserves the pre-Stage-B raw encoding); token consumption is path-specific: the owner-free observation consumes and clears the token BEFORE its version check (a stale token is declined, the stale diagnostic increments, and the learner and budget ledger are not reset), while the owner's own moving realloc instead reads and accounts the captured token (invalidation-by-token) before clearing the header field. The public getter distinguishes the three process states through the snapshot version (0 = no setter publication, i.e. config/default behavior; >= 1 = the returned policy) and never exposes the internal SkipAdvice outcome. On unsupported non-Linux targets the APIs exist but fresh-advice behavior is a no-op; Android is code-supported, defaults to `Off`, and its setter can publish `Always` and submit advice (unmeasured). Documented Linux limitation of `Off` → `Always` transitions: an `Off` snapshot may set `MADV_NOHUGEPAGE` on a fresh mapping, and reusing that mapping from the Large cache will not reapply the new policy — only NEW fresh reservations pick the `Always` snapshot up.

Use `.huge_page_mode(LargeThpMode::Off)` on that supported ordinary path for sparse-touch or latency-sensitive workloads where advice is unsuitable. Off's `MADV_NOHUGEPAGE` attempt has the same path scope; it does not apply to biased or NUMA-aware reservations. All measured cells were fresh, short processes: first-touch memory-compaction stalls in a long-lived process on fragmented memory were **not measured**. The evidence comes from **one hosted Linux x86_64 machine with THP mode `madvise`**, not a cross-platform guarantee.

### How to choose a threshold for your workload

Large-block timing can involve OS reserve/release and map/unmap work, first-touch faults, and `madvise`, not only allocator bookkeeping; how much each costs on a real workload remains unmeasured. P404's diagnostic saw 73,006 minor faults in the initial phase and 68,849 at the first replacement phase; the median final-free delta was zero. This does not establish a cause. P404's VMA census was only at `live_peak`, may include the final replacement chunk and probe overhead, and is not per-replacement evidence. In `large_dense`, P381's `cache2g` released 5 segments versus 165 for baseline `b`, and ended with +1393.900 MiB RSS. This is limited evidence consistent with Large-cache retention reducing OS returns, not a causal finding. Caching reusable Large blocks and increasing Large-cache headroom/budget or retained capacity can avoid repeated OS reserve/release on later bursts, at the cost of retaining more memory/RSS. The small-segment pool retains small-segment capacity; it does not retain Large blocks. Pre-retaining an approximate working set can speed repeat bursts at the cost of RSS, so balance speed against RSS for your workload. A lower threshold is a separate, proactive advice choice on fresh reservations; budget is not an RSS cap. Do not promise the same outcome elsewhere.

For dense large requests, users may choose `.huge_page_block_min_bytes` to suit a dense workload; P353 measured `thp2/b` time ratios of 0.8870–0.9206 and `thp4/b` of 0.9266–0.9476 on `large_dense` (2/4 MiB minima). On sparse `large`, those settings breached the owner dual rule: it fails only when BOTH peak-RSS ratio > 1.10 and delta > 64 MiB; 2 MiB had ratio 1.2896–1.2898 and delta +152.93–152.94 MiB, while 4 MiB had ratio 1.1874–1.1876 and delta +98.96–99.02 MiB. These are P353 results from three runs of the specific Linux judge workload, not universal recommendations; measure the dense and sparse shapes that matter to your workload. For large-buffer realloc chains, `.huge_page_realloc_min_bytes` can set a separate minimum for fresh `ReallocMove` destinations; ordinary allocations retain the global minimum. P410's `sefer_rmmin1` changed only this handle to 1 MiB (global minimum, origins and default unchanged) in a synthetic direct-call G1 judge. Its primary instrumented `realloc_wall_ns/ops` paired ratios vs `sefer` were 0.5748 [0.5624; 0.5876] cold x2 and 0.5550 [0.5385; 0.5721] warm x2; vs `mi`, 0.8771 [0.8405; 0.9153] cold x2 and 1.0434 [0.9832; 1.1074] warm x2. The `sefer_rmmin1/sefer` x1p25 ratio was 0.9608 [0.9347; 0.9876]. The entire x1p25 chain stayed below the 1 MiB threshold and produced zero advice attempts, so this knob should not change it; the report owner treats the roughly 4% difference from equality as noise-like. Median peak RSS was +2.0 MiB for x2 (7.3 vs 5.3 MiB) and unchanged at displayed MiB precision for x1p25. Guard-scenario median peak RSS matched at displayed MiB precision versus `sefer`; ratios by scenario were `large` 1.0000, `large_dense` 1.0000, `wild` 1.0000, `phase` 1.0000, and `vecgrow` 0.9999, with no dual-rule breach. These are instrumented direct-call judge results only: the three timing jobs ran on AMD EPYC 9V74 (cold x2), AMD EPYC 7763 (warm x2), and AMD EPYC 9V45 (x1p25); Intel Xeon 6975P-C appeared only in the `large_dense` guard job. Arms are paired within each job; do not compare across jobs. Only 1 MiB was tested (not 512 KiB, 2 MiB or 4 MiB); do not infer effects for other programs. The default remains `None`. See [P410 results](docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md). P609 (task #516) measured the installed `#[global_allocator]` layer on the `realloc_x2_warm` job (one host per job, installed global allocator layer; the cause of the residual gap is not established): with `huge_page_block_min_bytes(1 MiB)` only, `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer/mi` 2.8516, `sefer_hpbmin1/mi` 1.4602, and the `huge_page_realloc_min_bytes(1 MiB)` arm `sefer_rmmin1/sefer` 0.5246 [0.5200; 0.5291] (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`, line 116 for the `sefer_rmmin1/sefer` row); enable either only after measuring your own workload and RSS, and the default stays unchanged.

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
- **`huge_page_origins` (task #332 stage A):** selects which allocator origins may apply Large-THP policy. The origin of every fresh Large mapping is **explicitly threaded** through the advice call by the caller — never inferred from size or pointer values: ordinary allocations (including `alloc_zeroed`, batch, aligned and the debug test forwarder) carry `ReservationOrigin::Alloc`; a destination mapping of a realloc move (the allocator's own move leg, a foreign move leg, or a Small/medium→Large promotion) carries `ReservationOrigin::ReallocMove`. `ThpOrigins::Both` (the default) allows both; `AllocOnly` restricts policy to `Alloc`; `ReallocMoveOnly` restricts it to `ReallocMove`. The filter runs BEFORE any branch that touches the mapping: a denied origin attempts neither the `MADV_HUGEPAGE` advice nor the `MADV_NOHUGEPAGE` pin (including the `Off` and below-minimum pins) and has no accounting effect — no ledger mutation, no diagnostic record, no budget charge. Cache hits, in-place growth and the aligned-above-segment path never advise regardless of this knob; the opt-in `exact-object-proto` prototype grows narrow objects through the ordinary allocation route, so a Large destination there carries `Alloc`, not `ReallocMove` (outside this contract); bench-internals positive-advice attempt counters are kept separately per origin.
- **Below-minimum mappings:** For `Always`/`Auto`, a fresh mapping receives `nh` only when neither cache-compatible usable geometry nor reserved capacity can hold the minimum eligible request; cache hits and in-place growth keep the existing VMA policy. This below-minimum `MADV_NOHUGEPAGE` pin (like the explicit `Off` pin) is guarded by `cfg!(target_os = "linux")` in `advise_fresh_large` and therefore applies to **Linux only**, not Android; Android positive-advice eligibility is a separate question.
- **First publication:** A knobless config leaves the tuple unpublished, so reads use defaults; another `AllocCore` may publish the first explicit tuple later. The tuple is then write-once.
- **Policy scope and best effort:** Policy applies only to the supported ordinary Linux/Android fresh Segment path (`align < SEGMENT`, non-NUMA); other non-Linux platforms, biased (`align >= SEGMENT`) and NUMA-aware paths bypass positive advice and explicit `Off`. Kernel refusal does not fail allocation or alter accounting.
- **`huge_page_realloc_min_bytes` (task #410, implemented; P410 measured; still opt-in):** a dedicated advice minimum for `ReservationOrigin::ReallocMove` destinations (`Option<usize>`, default `None` = inherit `huge_page_block_min_bytes`, i.e. today's behavior; `Some(0)` is a valid zero minimum). It is resolved at advice use in `advise_fresh_large` AFTER the origin filter and before the below-minimum pin decision, and ONLY when the origin is `ReallocMove`: `Some(min)` with `ReallocMove` replaces `tuple.min_bytes` for that decision; `None`, or any `Alloc`-origin reservation, uses `tuple.min_bytes` — so an origin filter excluding `ReallocMove` makes the knob inert while `Alloc` destinations always keep the global minimum. The value travels in the write-once first-wins config tuple (`LargeCacheConfig::huge_page_realloc_min_bytes(N)`), in the same `ThpTuple` six-word format v2 codec as the other knobs (presence flag in word-0 bit 22, value in word 5 `w5`; a v1 five-word tuple decodes identically), in `HugePagePolicy` (builder `.huge_page_realloc_min_bytes(N)`, accessor `.huge_page_realloc_min_bytes_value() -> Option<usize>`), and therefore in the Stage B runtime setter's whole versioned publication — a runtime policy snapshot carries the knob. Once a runtime setter publishes, fresh reservations use that runtime snapshot instead of the first-config tuple; subsequent runtime publications update the runtime policy. P410 measured only the 1 MiB candidate in a synthetic direct-call G1 judge; all reported times include `bench-internals` instrumentation, timing arms are paired within each job/host, and jobs used different hosts (no cross-job timing inference). See [P410 results](docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md) for scoped timing/RSS results. The option remains opt-in/default `None`, and the owner decision remains open (OPEN_ITEMS item 161).
- **Realloc-move destinations and P410 results (task #410; knob implemented):** every fresh Large mapping's origin is threaded explicitly (`ReservationOrigin::Alloc` vs `ReservationOrigin::ReallocMove`), the origin filter runs before any pin or advice, the below-minimum `MADV_NOHUGEPAGE` pin is conditional (first-wins: only when neither cache-compatible geometry nor reserved capacity could serve the minimum, so cache reuse never inherits a no-THP VMA), and the write-once first-config tuple is separate from the Stage B seqlock runtime policy. P410 uses these invariants for the dedicated realloc-move minimum (only 1 MiB in the judge's `sefer_rmmin1` arm) while ordinary allocations keep the global minimum; the direct-call G1 timing includes `bench-internals` instrumentation, arms are paired within each job/host, and jobs use different hosts. See the [P410 results](docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md); this neither generalizes to other programs nor closes the owner questions (item 161): [`docs/perf/P410_REALLOC_MOVE_THP_MIN_DESIGN.md`](docs/perf/P410_REALLOC_MOVE_THP_MIN_DESIGN.md).
- **`huge_page_block_min_bytes`:** the unrounded eligibility gate compares the *requested* size, default 8 MiB; `0` makes every supported-path fresh Large block eligible. The separate advised extent is rounded down to its 2 MiB granule. The `usize` is packed as `u64` and decode saturates, so values are exact where `usize` is at most 64 bits; above-`u64::MAX` values on hypothetical wider targets do not round-trip.
- **`huge_page_realloc_min_bytes` detail:** optional minimum only for fresh `ReallocMove` destinations. `None` inherits the global minimum; values, including `Some(0)`, are stored without validation or rounding. Ordinary Alloc uses the global minimum; an origin filter excluding moves makes this inactive.
- **Both publications carry it:** the first explicit config includes this value in its whole tuple. A runtime policy publication supersedes that tuple for subsequent fresh reservations; later runtime publications update the runtime policy.
- **Price:** lower values may increase sparse memory; the advised-byte budget is not an RSS cap.
- **Measurement status:** P410 has completed a synthetic direct-call G1 judge comparison for only the 1 MiB candidate. Its primary `realloc_wall_ns/ops` timing includes `bench-internals` instrumentation; arms are paired within each job/host, jobs use different hosts, and cross-job timing comparisons are invalid. See [P410 results](docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md). No effects are established for other programs; 512 KiB, 2 MiB and 4 MiB remain unmeasured. Default stays `None`.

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
- **Measured tradeoff, owner accepted.** The [registered range-Always/Off study](docs/perf/j13_limited_20261111/J13_LIMITED_ALWAYS_OFF.md)
  found dense eligible payload ratios of 0.1273–0.1597 (Always/Off, six cells). Sparse `edge-128MiB` had a ratio of 10.0406;
  CACHE second-life payload had a ratio of 1.0231. These costs are not erased by the dense benefit. The study reports approximately
  2 MiB extra peak RSS in cycle cells; the advice budget is not an RSS limit. Cold, cache and whole-child scopes remain separate.
  Auto performance and long-lived fragmented-memory behavior remain unmeasured. Historical whole-mapping J13 results are not this
  range-based implementation. Fault counts/AnonHugePages corroborate activation, not exact physical attribution or standalone speed.
- **Final comparative measurements (2026-11-15, relative, not canonical).** Under the owner-requested hard limits `wnice -p high -c 10` (a hard
  10% CPU cap with HIGH priority, job-free launch), a [final comparative run](docs/perf/FINAL_COMPARATIVE_BENCH_20261115.md) repeated both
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
| **Realloc chains** (repeated growth, e.g. `vecgrow`) | Keep defaults; the realloc minimum remains opt-in (`None` default), and use it only for a measured matching profile after measuring your own timing and RSS. | P353's `rm1` arm (ReallocMoveOnly origins) activates only on `vecgrow`, with `rm1`/base points 0.9700–1.0048 across three runs — at best marginal (biggest departure from 1 roughly 3%; minimum CI lower bound 0.9446). Whether G1 moving reallocs receive advice is NOT proven: P350 telemetry saw zero advice attempts in all 504 RM records, and actual moved-realloc counts/sizes were not measured. [Measured: P353 vecgrow] [Not measured: real moved counts] P337 measured a different P313 x2 chain with `ThpOrigins::ReallocMoveOnly` at 1 MiB: `sefer-realloc-move`/`sefer` 0.554–0.580 cold and 0.503–0.532 warm; it ran no G1 workload or RSS guard. P410's `sefer_rmmin1` changed only the realloc-specific minimum to 1 MiB (global minimum, origins and default unchanged): primary instrumented `realloc_wall_ns/ops` paired ratios vs `sefer` were 0.5748 [0.5624; 0.5876] cold x2 and 0.5550 [0.5385; 0.5721] warm x2; vs `mi`, 0.8771 [0.8405; 0.9153] cold and 1.0434 [0.9832; 1.1074] warm; `sefer_rmmin1/sefer` x1p25 was 0.9608 [0.9347; 0.9876]. The entire x1p25 chain stayed below 1 MiB and produced zero advice attempts, so this is not an effect of the lowered threshold and the knob should not change it; the report owner treats the roughly 4% difference from equality as noise-like. This synthetic direct-call G1 judge's timing includes `bench-internals` instrumentation. The three timing jobs ran on AMD EPYC 9V74 (cold x2), AMD EPYC 7763 (warm x2), and AMD EPYC 9V45 (x1p25); Intel Xeon 6975P-C appeared only in the `large_dense` guard job. Arms are paired within each job; do not compare across jobs. Only 1 MiB was tested. [Measured: P410](docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md) | No RSS violation recorded for `rm1` in P353. P410 `rmmin1` median peak RSS was +2.0 MiB vs `sefer` in both x2 cells (7.3 vs 5.3 MiB), unchanged at displayed MiB precision for x1p25 (3.5 vs 3.5 MiB); guard-scenario median peak RSS matched at displayed MiB precision vs `sefer`, with ratios by scenario: `large` 1.0000, `large_dense` 1.0000, `wild` 1.0000, `phase` 1.0000, `vecgrow` 0.9999. No P410 dual-rule breach for `rmmin1` vs `sefer`. [Measured: P353/P410] | **Use** defaults today; opt in only for a measured matching profile after measuring your own timing and RSS. **Avoid** an origins-restricted default or generalizing P410 to other programs. P410 timing includes `bench-internals` instrumentation; comparisons are paired within jobs, hosts differ, and only 1 MiB was tested. P337's result is narrow: with `ThpOrigins::ReallocMoveOnly` at the 1 MiB minimum, the x2 chain ran at `sefer-realloc-move`/`sefer` 0.554–0.580 cold and 0.503–0.532 warm in measured P313 cells, but P337 ran no G1 workload and no RSS guard. [Measured: P337] |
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

---

## Run the examples

See [Install](#install) above for the Cargo dependency. The repository
ships several runnable examples that exercise the allocator under real
workloads:

```bash
# Handle store / global allocator example
cargo run --example global_allocator --features alloc-global

# Multi-thread macro-benchmark (larson + mstress, T=1/2/4)
cargo run --release --example malloc_macro --features "alloc-global alloc-xthread"

# Tokio async burn-in (256 tasks × 10 s)
cargo run --release --example tokio_burn_in --features "alloc-global alloc-xthread"

# Stability soak (default: avail_par threads × 5 s)
cargo run --release --example soak_xthread --features "alloc-global alloc-xthread"

# Production-style RSS probe
cargo run --release --example rss_probe --features "alloc-global alloc-xthread alloc-decommit"
```

---

## Documentation map

| Doc | What it covers |
|---|---|
| [`docs/INTEGRATION.md`](docs/INTEGRATION.md) | How to attach the allocator to a project + the `LargeCacheConfig` builder (budget / decay period / decay rate / headroom / mode) |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | 30-minute end-to-end technical tour |
| [`docs/INVARIANTS.md`](docs/INVARIANTS.md) | The I1–I7 (Region) and M1–M8 (Malloc) invariants |
| [`docs/DESIGN.md`](docs/DESIGN.md) | Cartographer / Membrane / Hand model for `Region<T>` |
| [`docs/ALLOC_PLAN.md`](docs/ALLOC_PLAN.md) | Detailed Phase 8+ allocator plan |
| [`docs/PHASE35_DECOMMIT_DESIGN.md`](docs/PHASE35_DECOMMIT_DESIGN.md) | M6 decommit + why no epoch reclamation is needed |
| [`docs/PHASE_NUMA_DESIGN.md`](docs/PHASE_NUMA_DESIGN.md) | NUMA-aware path design |
| [`docs/CROSS_THREAD_STATE_MACHINES.md`](docs/CROSS_THREAD_STATE_MACHINES.md) | The cross-thread-free state-machine spec |
| [`docs/DURABILITY.md`](docs/DURABILITY.md) | Ultra-long-run counter inventory: every monotonic/wrapping cursor, its wrap arithmetic, verdict, and boundary test |
| [`docs/RACE_DRAIN_RECLAIM.md`](docs/RACE_DRAIN_RECLAIM.md) | The §13 / §14 race investigation (the four "peelings") |
| [`docs/ALLOC_BENCH.md`](docs/ALLOC_BENCH.md) | Full benchmark results, OPT-E numbers, honest verdicts |
| [`docs/FASTBIN_DESIGN.md`](docs/FASTBIN_DESIGN.md) | Per-thread tcache magazine design (P0–P6), full sweep, win/loss ledger, production decision |
| [`docs/PROFILE_FLAMEGRAPHS.md`](docs/PROFILE_FLAMEGRAPHS.md) | Flamegraph profiling report (4 scenarios, 6 optimisation candidates) |
| [`docs/HEAP_BENCH.md`](docs/HEAP_BENCH.md), [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) | Per-tier bench writeups |
| [`docs/PLAN.md`](docs/PLAN.md), [`docs/ALLOC_PLAN_PHASE12-13.md`](docs/ALLOC_PLAN_PHASE12-13.md) | Phase plans, dependency DAGs, risk registers |
| [`docs/FEATURE_PROMOTION_STATUS.md`](docs/FEATURE_PROMOTION_STATUS.md) | Per-feature promotion status: which opt-in features have a gate verdict and why each is or is not in `production` |
| [`docs/CI_TIERS.md`](docs/CI_TIERS.md) | Which CI job groups run for which change class, and when the full set runs |
| [`docs/perf/OPEN_ITEMS.md`](docs/perf/OPEN_ITEMS.md), [`docs/CORRECTNESS_OPEN_ITEMS.md`](docs/CORRECTNESS_OPEN_ITEMS.md) | Current-state open-item indexes (perf / correctness) read at every round start |
| [`docs/evidence/REGISTRY.md`](docs/evidence/REGISTRY.md) | Generated evidence registry: each claim, its source commit and its re-verification status |
| [`docs/perf/round-manifests/`](docs/perf/round-manifests/) | Per-round manifests: commits by category, net `production` impact, verdicts |
| [`docs/GLOSSARY.md`](docs/GLOSSARY.md) | Identifier glossary: decodes the ID families used in source comments (I1–I7, M1–M11, Phase/P/Ф codes, Э-series, OPT-A…H, X7, W/A/MUST/SEC items, `task #NNN`) |
| [`docs/design/R30_7_TRIM_SCAVENGE_API_DESIGN.md`](docs/design/R30_7_TRIM_SCAVENGE_API_DESIGN.md) | Historical design and measured caller-driven `trim_current_thread()` result. The old no-background-thread premise predates today's explicitly started maintenance worker. |
| [`docs/perf/R30_7_SERVER_SHAPED_THROUGHPUT_PROFILE_AB_GATE.md`](docs/perf/R30_7_SERVER_SHAPED_THROUGHPUT_PROFILE_AB_GATE.md) | Does the `Profile::Throughput` small-pool win hold in a multi-thread, mixed-size, continuous-cycle workload (not R27-4's single-thread teardown micro-benchmark)? Measured: no statistically distinguishable effect at this scale — the mechanism fires identically in both arms (`decommit_calls_total=40` in both), so this workload does not separate them; the null is underpowered (MDE ≈19% of the mean), not a confirmed absence of effect (§0.1/§0.2, corrected 2026-07-30) |

---

## Honest limitations

- **Limits of autonomous maintenance.** Foreign frees, finite strict trim and
  the optional maintenance worker are covered by tests on Linux and Windows,
  with Miri and ThreadSanitizer runs of the main paths; the cost of the worker
  itself was never measured. `start_maintenance()` must be called outside
  allocator callbacks and handled as a `Result`; it starts a process-lifetime
  worker with no shutdown, no reclamation deadline, and no guarantee of
  physical OS return while live allocations or retention policy prevent it.
  `start_maintenance()` is a process-global side effect with no opt-out:
  any dependency in the binary can activate the process-lifetime worker.
  Never call it under an OS loader lock (Windows `DllMain`, DLL static
  constructors): startup confirms the worker within a fixed internal bound
  and aborts the process if the worker cannot be scheduled, rather than
  hanging the caller forever.
  Forking an activated multithreaded process or unloading allocator code
  while the worker exists is unsupported.

- **Cross-thread frees of interior pointers are dropped only with
  `misuse-checks` (or `hardened`).** The terminal sidecar records a block's size
  class only in the block's start granule, so those builds drop a foreign
  `dealloc` of a 16-aligned interior offset into a live block at the producer and
  count it in `foreign_or_unroutable_frees`. `production` and `production-fast`
  do not check: the owner meets the record later and aborts the process, on its
  own thread. Such a free breaks the `GlobalAlloc` contract in every build. Residual: a
  granule-aligned foreign free whose offset equals a live block's start is
  indistinguishable from a valid remote free of that block and is honored
  (block starts carry no owner-thread identity).

- **Own-thread small frees are not checked in `production`.** A wrong pointer
  or layout goes into the magazine and is issued again. `misuse-checks` rejects
  offsets not divisible by the supplied class stride; a coincident-divisible
  wrong-class free is rejected only by `hardened`'s exact owner-class check
  (~33 Ir/free in the PR #57 iai A/B).

- **Single-thread small-class hot path is ~1.2–2× behind `mimalloc`.** The
  flamegraph at [`docs/PROFILE_FLAMEGRAPHS.md §1`](docs/PROFILE_FLAMEGRAPHS.md)
  shows where; OPT-C lazy stamp recovers ~1 %, the structural gap remains.
- **NUMA latency-speedup is not benchmarked on real hardware.** QEMU
  `-numa` verifies correctness, not asymmetry. Real measurement needs a
  2-socket dev box / cloud `.metal` instance — flagged in
  [`docs/PHASE_NUMA_DESIGN.md`](docs/PHASE_NUMA_DESIGN.md).
- **ARM weak-memory is partial coverage.** aarch64 13/13 under `qemu-user`
  proves code-gen + most race-conditions; TCG does not fully model ARM's
  weak memory. Verification on real ARM hardware (Graviton / Apple Silicon
  / Raspberry Pi) is a follow-up.
- **Valgrind helgrind / DRD are inapplicable.** Both report thousands of
  false positives on legitimate lock-free atomic load/store pairs (Valgrind
  does not model Rust atomics). `ThreadSanitizer` is the right concurrency
  detector for this codebase. Valgrind `memcheck` is run and clean.
- **The large-cache has no fixed per-span size cap.** The old
  `MAX_CACHED_LARGE_BYTES = 64 MiB` ceiling was removed (#90); admission is
  governed by `LargeCacheConfig::budget_bytes` (default `None` — unbounded)
  and the fixed `LARGE_CACHE_SLOTS = 8` slot count, not by span size. A
  workload with sustained multi-GB large allocations is cacheable subject to
  the configured budget (or the process's available RSS, if unbounded).
- **`alloc-decommit` is opt-in.** Without it, unregister and the
  SegmentTable free-list still recycle freed large-segment slots
  unconditionally, but empty small segments cannot be recycled (they
  are recycled only when decommitted). Long-running processes with
  many small-segment carve/decay cycles will pin slots and eventually
  hit the `MAX_SEGMENTS` cap. Use the `production` feature alias to avoid
  this.
- **A hard cap on simultaneously-LIVE Large objects: `MAX_SEGMENTS - 1`
  (4095), reproducible, not a soft degradation.** Every Large allocation —
  regardless of feature combination, and independent of `alloc-decommit`
  (which only recycles a slot once its object is *freed*, not while it
  stays alive) — consumes exactly one `SegmentTable` slot
  (`crates/core/sefer-segment/src/segment/segment_table/mod.rs`). Slot 0 is permanently reserved for
  the primordial segment, so the usable ceiling is `MAX_SEGMENTS - 1`. Past
  it, `alloc()` returns null on every further request (graceful OOM, not a
  panic/abort inside this crate) until an existing Large object is freed;
  for a `GlobalAlloc` consumer that surfaces as `handle_alloc_error`
  (process abort by default). Alloc/dealloc latency stays flat approaching
  the ceiling (no non-linear slowdown) — it is a binary wall, not
  degradation. R13-8 first measured and located this precisely at 1023
  live objects when `MAX_SEGMENTS` was 1024
  ([`docs/perf/R13_8_MEDIUM_WORKING_SET_JUDGE.md`](docs/perf/R13_8_MEDIUM_WORKING_SET_JUDGE.md));
  R14-7 raised `MAX_SEGMENTS` 4× (to 4096) after confirming the raise is
  cheap on every axis measured — idle-process RSS unchanged, primordial
  segment metadata footprint +84 KiB inside a large fixed 4 MiB budget,
  and no scan-path degradation (the `production`-default
  `alloc-segment-directory` bounds the hot lookup path independent of
  table size; the only true `O(table size)` walk is the one-time `Drop`
  teardown) — see
  [`docs/perf/R14_7_EXPANDABLE_SEGMENT_TABLE_DESIGN.md`](docs/perf/R14_7_EXPANDABLE_SEGMENT_TABLE_DESIGN.md)
  for the follow-on design (an expandable/chained table, evaluated jointly
  against the cold-carve gap) if a workload still needs more than 4095
  simultaneously-live Large objects.
- **More than `MAX_HEAPS` (4096) simultaneously-live thread heaps degrade to
  the shared fallback heap, not to failure.** A thread that cannot claim a
  slot keeps allocating through the spinlock-guarded primordial fallback; its
  frees take the fallback lock. R6-T07 caches the saturated verdict per
  thread, so the per-allocation cost is one TLS check plus (on registry
  version changes, or at most every 64th allocation) one claim retry — not a
  full selector pass per allocation. Thread-per-connection servers above the
  cap should pool connections onto at most 4096 allocator-using threads.
- **Large commit amplification: every Large request is rounded up to
  whole 4 MiB `SEGMENT`s before reserve+commit.** Any allocation above
  ~253 KiB (`SMALL_MAX`) is a Large request, and `Segment::reserve`
  rounds it up to a whole number of 4 MiB `SEGMENT`s
  (`crates/core/sefer-alloc-core/src/alloc_core/platform/os.rs`) — a 260 KiB request therefore
  reserves and commits 4 MiB (~16× amplification), and on Windows the
  span is committed eagerly (reserve then `MEM_COMMIT` — the commit
  happens at reservation time, not on first touch; for Large this is
  the two-call path — `VirtualAlloc(MEM_RESERVE)` of the aligned
  address space, then `VirtualAlloc(MEM_COMMIT)` over the span — via
  `Segment::reserve`'s 4 MiB-aligned `vmem::reserve_aligned`), so the
  rounded size is real commit
  charge, not merely address space. Together with the 4095-live-Large
  cap above, a single-threaded async server holding one 260 KiB buffer
  per connection hits the cap after 4095 connections with up to
  ~16 GiB committed for ~1 GiB requested — and the next request returns
  null → `handle_alloc_error` (abort) in a `GlobalAlloc` consumer. The
  experimental, opt-in `exact-span-large` feature sizes the reservation
  to the page-exact request instead (260 KiB → ~264 KiB); it is
  CONDITIONAL-GO, not promoted, with a known realloc-growth regression —
  see item 28 in [`docs/perf/OPEN_ITEMS.md`](docs/perf/OPEN_ITEMS.md).

---

## Process exit on Windows

On Windows, `ExitProcess` terminates every other thread before the exiting thread runs its
thread-local destructors. A terminated thread that held an allocator spin lock never releases it.
Once the loader reports that the process is shutting down, contended allocator waits give up after
their initial 64 spins without touching the locked data: foreign-free lookups return no route (a
counted no-op), teardown skips the cache trim, and an allocation that cannot use the fallback heap
is served by `System` and deliberately leaked until the process ends. A later free of such a block
is a counted no-op. Stop and join allocator-using threads before exiting where you can; this is a
bounded-exit measure, not a complete shutdown-safety guarantee.

**Residual limits.** Allocator paths that still return null while the process is exiting now escape
to `System` instead of aborting: `alloc`/`alloc_zeroed`/`realloc` in both the own-heap and fallback
branches (the fallback's own lock give-up and the `Some(null)` inner-route failure are covered), a
`realloc` whose route lookup fails is served by a fresh `System` block with `min(old, new)` bytes
copied (the old block leaks), and an exact-object registration that cannot reach its descriptor
table returns the `System` block unregistered (a later free is a counted unroutable no-op). A route
`remove` that gives up during exit still leaves the entry linked and the caller frees the VA; a
duplicate registration of the same key then reports `Duplicate` rather than a silent recycle.
`OncePtrCell` initialization waits outside the avoided binding path are not covered. If the
shutdown query is unavailable (no `ntdll` export), the previous waiting behavior remains.
Non-Windows targets are unchanged. Evidence: `tests/con01_exit_stranded_lock.rs`
(scenarios `shard_realloc`, `own_oom`, `exact_shard`), `tests/con01_exit_main_return.rs`,
`tests/con01_exit_detector_probe.rs`; tracked as `docs/CORRECTNESS_OPEN_ITEMS.md` item 185.

---

## Fork safety

**There is no `pthread_atfork` handling anywhere in this crate.** Unlike
glibc/jemalloc/mimalloc, `SeferAlloc` does not register `prepare`/`parent`/
`child` hooks around `fork()`.

**The contract:** `fork()` from a single-threaded process is fine — the
child is a byte-for-byte copy of a single-threaded, therefore internally
consistent, allocator state. `fork()` from a **multi-threaded** process
followed immediately by `exec()` (e.g. `std::process::Command`, or any
`fork`+`execve` pattern) is also fine — POSIX already requires the child of
a multithreaded `fork()` to call only async-signal-safe functions until a
successful `exec()`, and `exec()` replaces the address space before this
allocator's copied state is ever touched again.

**What is unsafe: allocating or freeing through `SeferAlloc` in the child of
a multi-threaded `fork()`, before `exec()`.** The child inherits every other
thread's in-flight allocator state as a frozen snapshot, but only the
forking thread survives to run it — so any state another thread was
mutating at the instant of `fork()` can wedge the child, sometimes on the
`GlobalAlloc::dealloc` path, not just `alloc`:

- **Frozen locks and ownership states.** The fallback lock, primordial
  initialization and registry/directory locks can be inherited while held
  by a thread that does not survive the fork. A child allocation/free can
  then deadlock or observe an owner state no surviving thread can advance.
- **No automatic repair.** Numeric sidecar ingress and an explicitly started
  process-lifetime maintenance worker do not make post-fork allocator use
  safe. Forking a multithreaded process with maintenance activated is
  specifically unsupported; the worker does not survive in the child.

**`fork`+`exec` is safe** because none of the above windows are ever
observed by the child: the child never calls back into `SeferAlloc` before
the address space is replaced. Deliberately out of scope here (minimum-fix
docs only, no runtime code change): a full `pthread_atfork` handler that
resets the fallback lock/`INIT_STATE`/route state and marks orphaned slots
abandoned in the child — tracked in `docs/CORRECTNESS_OPEN_ITEMS.md`.

---

## MSRV

**1.93.** Raised from 1.88 (2026-09-28): on rustc <= 1.92 std keeps its
thread-local destructor list on the global allocator. On targets without
`__cxa_thread_atexit_impl` (Windows, Apple, ...) an unnamed thread's first
allocation lands inside that list's registration, `SeferAlloc`'s thread bind
registers its own TLS guard there, and std aborts with `the global allocator
may not use TLS with destructors`. std 1.93 moved the list to `System`. MSRV
bumps are minor releases. CI's `msrv` job compiles the crate on 1.93 on
`ubuntu-latest`; `msrv-runtime-windows` runs `tests/global_alloc_installed.rs`
and `tests/global_alloc_mt.rs` on 1.93 on `windows-latest`, because glibc and
a compile-only check never exercise this path.

---

## Contributing

PRs welcome — please read [`CONTRIBUTING.md`](CONTRIBUTING.md) first. The
short version: this is a verification-first project, so a PR is expected
to come with tests + run the right verification layer for what it changes
(`cargo test --features production` minimum; miri / loom / TSan for
cross-thread; `// SAFETY:` for any new `unsafe`).

The codebase conventions are documented in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and `CLAUDE.md` (one
export per file; `mod.rs` only re-exports; tests live in `tests/` not
inline; `unsafe` only in named seams). The compiler enforces the unsafe
discipline; the rest is convention.

---

## Security

Memory-safety bugs, soundness holes, and `unsafe`-contract violations
qualify as security issues. **Please do not open public issues for these.**
Use GitHub Security Advisories (private) per [`SECURITY.md`](SECURITY.md).
Acknowledgement within 72 hours; coordinated disclosure standard.

### Additive features can change the global allocator

Cargo features are additive and unified across the whole dependency graph:
any dependency that enables a `sefer-alloc` feature changes the feature set
of the entire build — including for your binary. The features that change
global-allocator behavior are:

- `exact-object-proto` — prototype (not in `production`): narrow requests are
  served by exact `System` allocations with an out-of-object descriptor shard;
  a `Layout` mismatch aborts.
- `virgin-zero-skip` — not in `production`: `alloc_zeroed` may skip the
  explicit zero fill for a genuinely virgin block; the zeroing guarantee then
  rests on the allocator's virgin-bit invariant.
- `hardened` — adds own-thread interior-pointer and layout-consistency
  guards; detected Small free-list corruption aborts the process instead of
  returning null (new abort paths).
- `bench-internals` — measurement-only counters on hot paths plus additional
  `unsafe` diagnostic hooks; allocation results do not change, but the
  shipped code does.

Check what a build actually ships with
`cargo tree -e features -i sefer-alloc`, and set `default-features = false`
on your direct dependency to control the feature set deliberately. Mock
backends are already restricted by a build-time `--cfg` flag (see
`numa-aware-mock` in `Cargo.toml`) for exactly this reason; a similar
`--cfg` restriction for the features above is a possible future direction,
not the current behavior.

---

## Code of Conduct

This project adopts the [Contributor Covenant 2.1](CODE_OF_CONDUCT.md).

---

## License

Dual-licensed under either [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE),
at your option. Contributions are accepted under the same terms (per
`CONTRIBUTING.md`).

[`Handle`]: https://docs.rs/sefer-alloc
[`slotmap`]: https://crates.io/crates/slotmap
