# Integration Guide

How to attach `sefer-alloc` to a project as the global allocator and tune
its three operational knobs at compile time: **size limit**, **release period**,
**release trigger**.

This guide is a consolidated answer to "how do I use it in production".
For the wider documentation map see [`README.md`](../README.md) §
*Documentation map*.

---

## 1. Add the dependency

Pick the feature set that matches the workload. The recommended starter
for multi-thread / long-running processes is `production`:

```toml
[dependencies]
sefer-alloc = { version = "0.3", features = ["production"] }
```

`production` bundles ten features: `alloc-global + alloc-xthread + alloc-decommit + fastbin + alloc-segment-directory + primordial-lazy-commit + large-cache-adaptive + small-pool-adaptive + compact-segment-prefix + free-lane-own-bank` —
the drop-in `GlobalAlloc` face, cross-thread terminal publication, empty-segment
decommit, the per-thread magazine, the segment directory, lazy initial
commit of the primordial segment (disabled by `numa-aware`), learned
large-cache retention, adaptive small-segment-pool retention
(task #282), the compact small-segment prefix (task #473; effective in
release builds without `misuse-checks`, `hardened`, debug assertions, Miri or
Kani, which keep the full state-byte layout) and the one-lookup own-thread free
lane (`free-lane-own-bank`, task #623; `hardened` builds do not use it).

Other valid feature shapes:

| Shape | `features = [...]` | Use case |
|---|---|---|
| Handle store only (default) | _omit_ | `Region<T>` / `Handle<T>` for typed slot storage |
| `no_std` + `alloc` core | `default-features = false` | embedded targets |
| Global allocator (`alloc-global` implies `alloc-xthread`, R5-01) | `["alloc-global"]` | multi-thread process, no segment recycling (4096-segment ceiling) |
| **Recommended for servers** | `["production"]` | long-running multi-thread (DBMS, async runtime) |
| `production` + NUMA | `["production", "numa-aware"]` | multi-socket NUMA hardware; turns off the Large-block huge-page advice that is on by default on Linux, so measure both |

Full feature matrix: [`README.md`](../README.md#features-matrix).

## 2. Install as `#[global_allocator]`

One declaration at the crate root (binary or library top-level):

```rust
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

fn main() {
    // Every Vec/Box/String/HashMap allocation in this process — including
    // those made by tokio, async-std, std collections, third-party crates —
    // now goes through sefer-alloc.
    let v: Vec<u8> = (0..1024).collect();
    println!("{}", v.len());
}
```

That's the full integration. The cached-payload decommit policy is a
mandatory explicit choice (`CachedPayloadDecommit`, no default):
`CachedPayloadDecommit::Keep` reproduces the previous default behavior
byte-for-byte (the cached payload stays committed), while
`CachedPayloadDecommit::Release` decommits cached Large payloads at deposit;
every constructor below takes the choice explicitly. Everything below is
**optional tuning** via the `LargeCacheConfig` const builder, set in the code at
compile time.

---

## 3. The three compile-time knobs (`alloc-decommit`)

The large-segment cache has tunable policy (so do the small-segment pool, the
depot, the route cache and huge pages; see the README). The cache policy governs **how aggressively empty large blocks are returned to
the OS** versus held in a per-shard free-list for reuse. Configuration is
via `LargeCacheConfig` — a `Copy + Clone + const fn` builder — passed to
`SeferAlloc::with_config(...)`. `LargeCacheConfig::new(choice)` takes the
mandatory `CachedPayloadDecommit` choice (`Keep` / `Release`, no default);
`Keep` leaves the cached payload committed (the measured baseline) and
`Release` decommits it at deposit while keeping the slot. All methods are
`const fn`, so the config lives in a `static` initialiser and is resolved at
compile time (zero runtime overhead, no env reads, no parse errors).

### 3.1 Size limit — *how much memory the cache may hold*

Two knobs work together. The cache admits any large free until the
**budget** is hit; **headroom** is the level below which the decay does
not pull memory back to the OS (anti-thrashing floor).

| Builder method | Default | Meaning |
|---|---|---|
| `.budget_bytes(n)` | `None` (**unbounded**) | Per-shard hard ceiling on cached bytes. `0` = cache disabled (every span released to the OS immediately). No admission limit when unset; FIFO eviction fires only when this is set and the new span would exceed it. |
| `.headroom_bytes(n)` | `256 MiB` | Floor below which the periodic decay is a no-op. Above this, `excess = cached − headroom` is the amount eligible for release. |

**Containers / RSS-sensitive deployments**: the budget is **per heap, that is per
thread**. Set it to the memory you can give to cached Large blocks divided by the
number of threads that use them, not to the RSS ceiling. Without it the cache will retain
whatever the workload churned through until the OS or the decay clock
pulls it back.

### 3.2 Release period — *how often the cache releases excess*

| Builder method | Default | Meaning |
|---|---|---|
| `.decay_interval_ms(n)` | `1000` (1 s) | Elapsed-time period, in ms, for counting due decay ticks; not a minimum spacing between runs. A tick computes the excess over the decay target (`headroom` plus the learned adaptive extra) and releases `excess × rate` back to the OS (at least 75 % of the excess after a quiet interval under adaptive retention). |
| `.decay_rate_percent(n)` | `10` (10 %/tick) | Fraction of the excess released on each tick, in integer percent `[1, 100]`. Values outside the range are clamped. |

The model is **self-damping exponential decay**: each tick removes a
constant *fraction* of the current excess, so the cache approaches
`headroom` aggressively when far above it and gently when near it. No
oscillation, no spike. An idle process pays nothing — the tick is gated
by the very next alloc/free that happens to be a large one (the "lazy"
trigger below).

### 3.3 Release trigger — *event-driven or thread-driven*

| Builder method | Default | Meaning |
|---|---|---|
| `.mode(m)` | `LargeCacheMode::Lazy` | Selects how the decay tick fires. |

- **`LargeCacheMode::Lazy` (default, fully implemented).** Event-driven:
  each large `alloc` and `free` checks whether `decay_interval_ms` has
  elapsed since the previous tick; if so, one decay step per elapsed interval,
  at most eight, runs **inline on that call**. No background thread, no extra syscall on the
  common path, no allocation. Idle process → no work. This is the
  mobile/embedded/serverless-friendly mode.

  `LargeCacheMode` is `#[non_exhaustive]`; the other variant, `IdleRelease`,
  needs the feature `large-cache-idle-release`; with `production` it is
  accepted and resolves to `Lazy`. A future background-scavenger mode (e.g. a dedicated thread
  visiting idle shards on a timer so a quiescent shard still gets decay)
  may be added as a non-breaking change, but it does not exist today —
  earlier `Background`/`Both` placeholders were never implemented and have
  been removed from the enum.

**Practical recommendation:** keep the default `Lazy`. It already covers
DBMS / tokio servers / async runtimes where allocation pressure is
continuous, as well as idle workloads (a tick is gated by the next large
op, but `headroom` bounds how much can accumulate before that op fires).

### 3.4 Large-block THP selectors (Linux, task #332 stage A)

Two additional `LargeCacheConfig` knobs refine the existing Large-block
THP policy (see the README section "Large-block THP advice" for the full
policy: supported ordinary Linux fresh Large path only, `align < SEGMENT`,
non-NUMA, `alloc-decommit`). The **defaults are unchanged**: an unset config behaves exactly as
before these knobs existed.

| Builder method | Default | Meaning |
|---|---|---|
| `.huge_page_extent(e)` | `ThpExtent::PayloadPrefix` | Which byte range of an eligible fresh Large mapping the positive `MADV_HUGEPAGE` advice covers. `PayloadPrefix` ends at the 2 MiB floor of the requested block's end (last huge page's rounding slack untouched); `UsablePrefix` covers the whole usable (rounded-up) prefix, slack included. The advised range always clamps to the usable span and the budget remainder, rounds down to the 2 MiB granule, and never extends into the mapping's `reserved_capacity`. Ignored by mode `Off`. |
| `.huge_page_origins(o)` | `ThpOrigins::Both` | Which allocator origins may apply Large-THP policy. Every fresh Large mapping's origin is threaded explicitly through the advice call — never inferred from size or pointer: ordinary allocations (including `alloc_zeroed`, batch, aligned) are `Alloc`; destinations of a realloc move (own move leg, foreign move leg, Small/medium→Large promotion) are `ReallocMove`. `AllocOnly` and `ReallocMoveOnly` restrict policy to one origin. A denied origin attempts neither the positive advice nor a `MADV_NOHUGEPAGE` pin and has no accounting effect (no ledger change, no diagnostics). Cache hits and in-place growth never advise regardless. |

Both knobs share the existing policy rules: process-wide, first config
wins (the first heap materialised with any of the six large-THP knobs
publishes the whole write-once tuple; later differing configs are ignored
and counted in `AllocStats::thp_tuple_conflicts`), explicit-only (a
knobless config publishes nothing), and a no-op under `numa-aware`.
Scope: the policy applies on the Linux/Android policy scope, but the
`MADV_NOHUGEPAGE` (no-THP) branch itself runs only on the supported
ordinary Linux path; denied-origin filtering works on every
advice-capable path. The first-config tuple remains process-wide and write-once: its first
publishing config fixes that tuple, and later config conflicts are still
counted in `AllocStats::thp_tuple_conflicts`. Separately, the Stage B runtime
setter can change policy, including extent and origins, for **new fresh Large
reservations**. It does not rebind the first-config tuple itself or revisit
existing mappings; a version-zero reservation continues to use the
`ThpRuntime::current()` first-config tuple.

```rust
use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, ThpExtent, ThpOrigins};

const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    .huge_page_extent(ThpExtent::UsablePrefix) // advise the rounded-up prefix too
    .huge_page_origins(ThpOrigins::AllocOnly); // realloc moves never advise
```

`ThpExtent` and `ThpOrigins` are re-exported from the crate root
(`sefer_alloc::{ThpExtent, ThpOrigins}`) and from
`sefer_alloc::alloc_core`, behind `alloc-core` + `alloc-decommit`, like
the other THP types; the `sefer_alloc::alloc_core` path additionally needs
the `internals` feature, the crate-root path does not.

**Source compatibility:** `LargeCacheConfig` gained two new public
fields (`huge_page_extent`, `huge_page_origins`). This is a **source
break for one construction style only**: field-complete struct literals
naming every field (without `..base` struct update) stop compiling until
the two new fields are added to the literal; a literal ending in
`..LargeCacheConfig::new(CachedPayloadDecommit::Keep)` keeps compiling.
`LargeCacheConfig::new(choice)` and the builder setters (including the two
above) are unaffected; `LargeCacheConfig::DEFAULT` no longer exists (task
#544 / P623) — the mandatory `CachedPayloadDecommit` choice is passed to
`new(choice)` instead. The same
does not apply to the public `ThpTuple` struct, which is
`#[non_exhaustive]`: outside its crate start from `ThpTuple::DEFAULT` and
assign fields, a struct literal does not compile. The doc-hidden
low-level `AllocCore::alloc_large` gained an `origin` parameter
(hidden path only — ordinary `alloc`/`realloc` callers are unaffected).
The internal origin tag `ReservationOrigin` stays internal: it is not
re-exported from the crate root and none is intended.

---

## 4. Worked example — RSS-bounded server

A containerised tokio server with a 512 MiB RSS ceiling, aggressive
trimming every 200 ms:

```toml
# Cargo.toml
[dependencies]
sefer-alloc = { version = "0.3", features = ["production"] }
tokio = { version = "1", features = ["rt-multi-thread", "macros"] }
```

```rust
// src/main.rs
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, LargeCacheConfig, LargeCacheMode};

const CACHE_CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    .budget_bytes(48 * 1024 * 1024)       // per thread: 5 threads x 48 = 240 MiB
    .headroom_bytes(16 * 1024 * 1024)     // floor: don't decay below 16 MiB
    .decay_interval_ms(200)               // tick every 200 ms
    .decay_rate_percent(25)               // release 25 % of excess per tick
    .mode(LargeCacheMode::Lazy);          // event-driven (no background thread)

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_config(CACHE_CONFIG);

#[tokio::main(flavor = "multi_thread", worker_threads = 4)]
async fn main() {
    // ... your server ...
}
```

What this means in practice:
- No heap caches more than 48 MiB of large segments; the main thread and four
  workers together at most 240 MiB, which leaves room for live data under 512 MiB.
- Below 16 MiB the cache is left alone (anti-thrashing).
- Every 200 ms, on the next large alloc/free, 25 % of the excess above
  16 MiB is returned to the OS.
- Idle process → no ticks, no work, no syscalls.

For a desktop / dev profile that retains memory more aggressively for
throughput, use `SeferAlloc::new(CachedPayloadDecommit::Keep)` (equivalent to
`SeferAlloc::with_config(LargeCacheConfig::new(CachedPayloadDecommit::Keep))`): the defaults
(`headroom=256 MiB`, `interval=1 s`, `rate=10 %/tick`, unbounded budget)
are already tuned for the throughput-first case.

---

## 5. Verifying the configuration is live

**Honest scope:** the `dbg_*` config accessors (`dbg_decay_config`,
`dbg_large_cache_mode`, `dbg_large_cache_used`, `dbg_large_cache_hits`, …)
live on [`AllocCore`], the low-level per-thread segment substrate — **not**
on [`SeferAlloc`] itself. They need the `internals` feature; without it the
root `AllocCore` has only `new`, `new_with_config`, `alloc`, `alloc_zeroed`,
`dealloc` and `realloc`. There is currently no method on `SeferAlloc` (the
type you actually hold as `#[global_allocator]`) that reaches into its
internal per-thread `AllocCore` to read these back; the accessors are
exercised directly against a standalone `AllocCore::new_with_config(cfg)`
instance in the crate's own test suite (see `tests/large_cache_config_knobs.rs`,
`tests/large_cache_mode.rs`), which is a **different, additional** `AllocCore`
built purely to assert the config plumbing — not the one servicing your
process's actual `#[global_allocator]` allocations.

If you want to confirm your `LargeCacheConfig` is wired the way you expect
**before** deploying it as `#[global_allocator]`, build the identical config
against a standalone `AllocCore` in a unit test and read it back the same
way the crate's own tests do:

```rust
# #[cfg(feature = "alloc-decommit")]
# {
use sefer_alloc::alloc_core::{AllocCore, CachedPayloadDecommit, LargeCacheConfig, LargeCacheMode};

const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    .budget_bytes(512 * 1024 * 1024)
    .decay_rate_percent(25)
    .mode(LargeCacheMode::Lazy);

let ac = AllocCore::new_with_config(CONFIG).expect("OS reservation failed");
let (rate_bp, _interval_ms, _headroom) = ac.dbg_decay_config();
assert_eq!(rate_bp, 2500); // dbg_decay_config's rate is in basis points (25% = 2500 bp)
assert_eq!(ac.dbg_large_cache_mode(), LargeCacheMode::Lazy);
# }
```

This verifies the `LargeCacheConfig` builder produced the values you
intended — it does NOT verify the `#[global_allocator]` process's live
per-thread heap, because that heap is not reachable from outside the crate.

**Track RSS over time** with `ps`/`top`/`docker stats` against the REAL
running process instead — this is the only externally-observable signal for
the live `#[global_allocator]` configuration today. The decay profile
becomes visible: aggressive settings produce a sawtooth that damps toward
`headroom`; default settings produce a gentle slope. A follow-up
improvement (not yet implemented) would be a public `SeferAlloc::dbg_*`
passthrough for exactly this purpose.

[`AllocCore`]: https://docs.rs/sefer-alloc/latest/sefer_alloc/struct.AllocCore.html
[`SeferAlloc`]: https://docs.rs/sefer-alloc/latest/sefer_alloc/struct.SeferAlloc.html

---

## 6. The sub-crates (optional)

If you only want one of `sefer-alloc`'s building blocks, you can `cargo
add` it independently — these are real crates.io packages, not just
internal modules:

| Crate | What it gives you | When to use |
|---|---|---|
| [`sefer-region`](https://docs.rs/sefer-region) | `Region<T>` / `Handle<T>` / `SyncRegion<T>` typed handle store | typed slot storage without an allocator stack |
| [`aligned-vmem`](https://docs.rs/aligned-vmem) | SEGMENT-aligned `mmap` / `VirtualAlloc` + page decommit/recommit | building your own allocator on top of a verified OS aperture |
| [`numa-shim`](https://docs.rs/numa-shim) | NUMA detection + binding (`mbind` / `VirtualAllocExNuma`, no `libnuma`) | NUMA-aware code without C dependencies |
| [`malloc-bench-rs`](https://docs.rs/malloc-bench-rs) | portable `GlobalAlloc` benchmark harness (larson + mstress) | benchmarking your own allocator |

`sefer-alloc` re-exports `sefer-region`'s surface, so existing code
using `use sefer_alloc::{Region, Handle, SyncRegion};` continues to
work unchanged.

---

## 7. Common pitfalls

### Heap reuse and NUMA

The registry's default selection is hint → nonempty spill bitmap → bump →
scan at capacity. A release swaps the hint and spills a displaced valid slot
into a separate, summary-indexed bitmap; claims consult it only when the hint
is empty. With `numa-aware`, reuse may return pages first-touched on another
node; the allocator does not migrate those pages.

- **Forgetting `#[global_allocator]`.** The dependency builds and the
  type compiles, but every allocation still goes through the system
  allocator. The declaration must be on a `static` at the crate root,
  not inside a function.

- **Wrong feature set.** `cargo add sefer-alloc` without
  `--features production` (or at least `--features alloc-global`) gives
  you the handle store only — `SeferAlloc` is not exported.

- **`with_config` only available under `alloc-decommit`.** The
  `LargeCacheConfig` type and `SeferAlloc::with_config` are only
  compiled when the `alloc-decommit` feature is on (included in
  `production`). Without it, use `SeferAlloc::new(CachedPayloadDecommit::Keep)`
  (the only constructor; the mandatory `CachedPayloadDecommit` choice is
  still required).

- **Setting `budget_bytes` smaller than `headroom_bytes`.** Legal but
  pointless — the cache will be forced into FIFO eviction at the budget
  ceiling before decay ever kicks in. Keep `headroom < budget` (or
  leave `budget` unset for the throughput-first default).
