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
> `tcmalloc`). Measurements, with their dates and builds, are in
> [Performance](#performance).

---

## Install

```toml
[dependencies]
sefer-alloc = { version = "0.3", features = ["production"] }
```

Or via cargo:

```sh
cargo add sefer-alloc@0.3 --features production
```

The `production` feature is the bundle for long-running programs. It is shorthand for
`alloc-global + alloc-xthread + alloc-decommit + fastbin + alloc-segment-directory + primordial-lazy-commit + large-cache-adaptive + small-pool-adaptive + compact-segment-prefix + free-lane-own-bank` — the drop-in
`GlobalAlloc` face, terminal-sidecar cross-thread free, OS page decommit, the
per-thread fast-bin magazine, learned large-cache retention, adaptive
small-segment-pool retention (task #282) and the one-lookup own-thread free
lane (task #623). Without `alloc-decommit` the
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
No background thread is started. Few programs need one: see
[`start_maintenance()`](docs/CONFIGURATION.md#8-giving-memory-back).

```rust
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

fn main() {
    let v: Vec<u8> = (0..1024).map(|i| i as u8).collect();
    println!("vector of {} bytes", v.len());
}
```

The argument is a required choice about freed Large blocks (above about 253 KiB) that the allocator keeps for reuse:
`CachedPayloadDecommit::Keep` keeps their memory, so the next use is fast; `CachedPayloadDecommit::Release` gives the
memory back at once and keeps only the address range (Linux and Windows; no effect on macOS). Take `Keep` if you do not
know.

### Memory policy — read this before you deploy `SeferAlloc::new(choice)`

- **Freed memory is kept for reuse, per thread.** With the defaults of `production` a thread can keep its last eight
  freed Large blocks whatever their size, or 256 MiB of them if that is more, and up to 256 MiB of empty small segments.
  32 busy threads can keep 32 times that.
- **Nothing is given back while the program does nothing.** Release steps run inside later allocations and frees. Call
  `SeferAlloc::trim_current_thread()` on a thread before it goes idle.
- **To bound it with `production`,** set `budget_bytes` (Large blocks) and `adaptive_pool_segments` (small segments); both
  count per thread. `headroom_bytes` is not a limit. With `production-fast` and `production-max` the same two settings
  give the limit, but switch parts of the bundle off; `peak_retention_bytes` there reduces only the extra 768 MiB.
- **A Large block takes whole 4 MiB steps** of address space, on Windows also of commit: 260 KiB takes 4 MiB. On Windows
  the feature `windows-large-spans` (in `production-fast`) avoids that: 260 KiB takes 320 KiB.

[`docs/CONFIGURATION.md`](docs/CONFIGURATION.md) has the worst case as a formula, ready recipes (small container, server
with many threads, speed first) and the ways to give memory back.

---

## Configuration

**[`docs/CONFIGURATION.md`](docs/CONFIGURATION.md) is the complete reference:** every Cargo feature and every setting
in plain words, with its default, its price, what it needs, and what it silently switches off. Start there. The
measurements behind the values are in [`docs/CONFIGURATION_EVIDENCE.md`](docs/CONFIGURATION_EVIDENCE.md).

Settings are passed in code and fixed when the program is compiled; the allocator reads no environment variables:

```rust
use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, SeferAlloc, SmallSegmentPoolConfig};

const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    .budget_bytes(64 << 20)   // at most 64 MiB of freed Large blocks per thread
    .headroom_bytes(32 << 20) // gradual release stops at 32 MiB per thread
    .pool(SmallSegmentPoolConfig::new().adaptive_pool_segments(8)); // at most 32 MiB of empty small segments per thread

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);
```

| I want to | Setting |
|---|---|
| limit freed Large blocks | [`budget_bytes`](docs/CONFIGURATION.md#budget_bytes) |
| keep less after a burst | [`headroom_bytes`](docs/CONFIGURATION.md#headroom_bytes), [`decay_interval_ms`](docs/CONFIGURATION.md#decay_interval_ms), [`decay_rate_percent`](docs/CONFIGURATION.md#decay_rate_percent) |
| limit empty small segments | [`adaptive_pool_segments`](docs/CONFIGURATION.md#adaptive_pool_segments-and-adaptive_pool_byte_cap) |
| keep as little as possible | [`LargeCacheConfig::low_memory`](docs/CONFIGURATION.md#68-presets), [small container](docs/CONFIGURATION.md#small-container) |
| limit the extra memory of `production-fast` | [`peak_retention_bytes`](docs/CONFIGURATION.md#peak_retention_bytes) |
| tune lists of small blocks and frees from other threads | [`depot_budget_bytes`](docs/CONFIGURATION.md#depot_budget_bytes), [`route_pin_cache_slots`](docs/CONFIGURATION.md#route_pin_cache_slots) |
| change huge pages (Linux) or 64 KiB pages (Windows) | [page sizes](docs/CONFIGURATION.md#65-page-sizes-for-small-blocks), [Large blocks](docs/CONFIGURATION.md#66-huge-pages-for-large-blocks-linux), [`large_region`](docs/CONFIGURATION.md#67-large_region) |

**Before you add a setting to `production-fast` or `production-max`,** read
[what switches what off](docs/CONFIGURATION.md#5-what-switches-what-off): several settings silently turn parts of those
bundles off.

---

## Two independent APIs, one package

`sefer-alloc` also ships `Region<T>` — a typed handle store for
slot-storage use cases, independent of the `SeferAlloc` allocator below.
`Region<T>` is a thin typed membrane over a third-party
[`slotmap::SlotMap`](https://crates.io/crates/slotmap); it shares no
backing memory, no segment substrate, and no allocator invariants with
`SeferAlloc`. Generational handles instead of pointers; a stale handle
returns `None`, never UB (after about 2^31 reuses of one slot its generation
wraps, and an old handle could then name a later value; `docs/INVARIANTS.md`).
This API needs no features beyond the default:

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
| aarch64 (linux-gnu, apple-darwin) | supported (CI) | supported (CI: linux-gnu under `qemu-user`, which does not model weak memory, plus selected tests of `production` and `production-fast` and all of `aligned-vmem` on a native arm64 runner; `production-max` and kernels with 16 or 64 KiB pages are not run there; apple-darwin on real hardware) |
| x86_64 linux-musl | no claim | selected allocator and cross-thread tests in CI (`test-musl`); no wider claim |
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
the ecosystem wraps a C or C++ codebase: `mimalloc` (C), `jemalloc`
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
the moment one of the features with own `unsafe` code (`experimental`, `alloc-core` and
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

- On **large alloc/free** (`alloc_large` / `dealloc_large`) sefer-alloc was
  **~12–33× faster than `mimalloc`** (4/16/64 MiB) on 2026-07-06 via the OPT-E
  large-segment cache — a 4 MiB cycle took ~59 ns vs mimalloc's ~716 ns, ~302×
  faster than `System` (one Windows host, an earlier build, the blocks were not
  written; see [docs/ALLOC_BENCH.md](docs/ALLOC_BENCH.md)).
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
                                    │  SegmentTable + page_map + bin_table                │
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

There are 20 workspace members: the root `sefer-alloc` package and 19 companions. Every member is published on its own.

```
sefer-alloc
 ├── sefer-alloc-api   (crates/core/sefer-alloc-api)             — Rust 1.100 `Allocator` for sefer-alloc (depends on it, not the other way round)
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
 ├── ghost-lint         (crates/verify/ghost-lint)             — source checks for atomic orderings and step order (standalone, dev-only)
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

The tables inventory attributes, not every caller trusted with raw memory.
Two callers use `sefer-alloc-core`'s safe `Node` wrappers without an allow:
[`free_group.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/free_group.rs)
reads and writes free-list metadata in freed blocks, and
[`platform/numa.rs`](crates/core/sefer-alloc-core/src/alloc_core/platform/numa.rs)
uses `Node::offset` to derive a root within a reservation. Audit their bounds
and access rights along with the wrappers, which call `RootNode` across the
crate boundary.

#### Tier 1 — module-level seams

| File | Sites | Audit notes |
|---|---:|---|
| [`src/global/heap_slot.rs`](src/global/heap_slot.rs) | 1 | Windows x86-64: this thread's heap pointer in a `TlsAlloc` slot of the thread block. `unsafe`: the OS TLS functions and one `gs:` load; the `thread_local!` cell stays the truth. |
| [`src/global/sefer_alloc/batch.rs`](src/global/sefer_alloc/batch.rs) | 1 | The `batch-api` `alloc_batch`/`dealloc_batch` `unsafe fn` boundary pair — resolves the per-thread heap once, delegates to `HeapCore::alloc_batch`/`dealloc_batch` |
| [`src/global/tls_heap.rs`](src/global/tls_heap.rs) | 1 | Linux glibc only: the nested `pthread_dtor` module registers a key whose destructor releases the heap bound inside another key's destructor (task #663). `unsafe`: `pthread_key_create`, `pthread_setspecific` and the `extern "C"` destructor. |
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
| [`crates/core/sefer-alloc-api/src/lib.rs`](crates/core/sefer-alloc-api/src/lib.rs) | 9 | `GlobalAlloc` callback function pointer and non-unwind trampoline; `Allocator` implementation for `SeferAllocator`. Each raw pointer dereference/call, `realloc` call and resize copy or tail clear carries a local `// SAFETY:` proof. |
| [`crates/core/sefer-alloc-api/tests/contract.rs`](crates/core/sefer-alloc-api/tests/contract.rs) | 12 | Contract integration tests: direct byte access/deallocation and observing allocated buffers. |
| [`crates/core/sefer-alloc-api/tests/miri_zst.rs`](crates/core/sefer-alloc-api/tests/miri_zst.rs) | 1 | Isolated zero-sized layout/no-op deallocation Miri test. |
| [`crates/core/sefer-alloc-api/tests/refusal.rs`](crates/core/sefer-alloc-api/tests/refusal.rs) | 1 | Refusal contract test: writes, resizes and frees live blocks while the test hook refuses reservations. |
| [`src/registry/p660_ranges_diag.rs`](src/registry/p660_ranges_diag.rs) | 2 | TEST-ONLY (`bench-internals` + `internals`): the bounded-trim experiment and the release counters of task #660, one scoped `unsafe` deref each of this thread's bound `HeapCore` under the `current_for_trim` contract. |
| [`src/global/sefer_alloc/core.rs`](src/global/sefer_alloc/core.rs) | 1 | `current_retention_limits` (task #665): one scoped `unsafe` deref of this thread's bound `HeapCore` under the `current_for_trim` contract, read-only. |
| [`src/global/sefer_alloc/current_heap_diag.rs`](src/global/sefer_alloc/current_heap_diag.rs) | 5 | TEST-ONLY `dbg_current_peak_retention` (`peak-retention`), `dbg_current_dense_large_gate` (`dense-large-huge`), `dbg_current_large_region` (`large-region`), `dbg_current_segment_id` (task #704) and `dbg_current_ingress_keep_passes` (task #669), all also `bench-internals` + `internals` gated: one scoped `unsafe` deref each of this thread's bound `HeapCore` under the `current_for_trim` contract. |
| [`src/global/sefer_alloc/diag.rs`](src/global/sefer_alloc/diag.rs) | 17 | Exclusive current-heap trim and diagnostic delegation sites, including Task #222's pool reuse, occupancy, and adaptive-ceiling observers, plus the P0-3 cache-mode diagnostic accessor `dbg_current_large_cache_mode` (call-site block into `dbg_large_cache_mode`, mirroring `dbg_current_large_cache_runtime_config`). |
| [`src/global/tls_heap.rs`](src/global/tls_heap.rs) | 1 | `dbg_restore_local_for_test` (R29-7/task #438, gated `bench-internals`) — `unsafe fn` boundary: installs a caller-supplied raw pointer as THIS thread's live TLS `LOCAL` binding; the single-writer contract lives in its `# Safety` doc. R6-T37 moved this item out of tier 1; the file's tier-1 row is the `pthread_dtor` module. |
| [`src/alloc_core/public_alloc_core.rs`](src/alloc_core/public_alloc_core.rs) | 2 | The root `AllocCore` without `internals`: its `dealloc` / `realloc` `unsafe fn` pair, forwarding the caller-pointer contract to the engine. |
| [`src/global/sefer_alloc/maintenance/flush_ablate_diag.rs`](src/global/sefer_alloc/maintenance/flush_ablate_diag.rs) | 1 | P461/P427 flush-ablation end/replay probe (`bench-internals` + `fastbin` gated): one scoped `unsafe` deref of this thread's owned `HeapCore` to invoke `dbg_flush_ablation_end_and_replay` (same exclusive-owner current-thread contract as `src/global/sefer_alloc/diag.rs`). |
| [`src/registry/p496_route_diag.rs`](src/registry/p496_route_diag.rs) | 1 | P496/task #436 route-outcome observer (`bench-internals` + `fastbin` + `not(hardened)` gated): one scoped `unsafe` deref of this thread's owned `HeapCore` via `current_for_trim` to call the read-only `dbg_p496_route_probe` (same exclusive-owner current-thread contract as the sibling `dbg_current_*` observers). |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/directory_diag.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/directory_diag.rs) | 2 | `dbg_rebuild_directory` — internal call-site block into `sidecar::deref_mut` (R14-9, task #294) |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/header_diag.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/header_diag.rs) | 8 | `dbg_stamp_kind_byte` (raw metadata write) — `unsafe fn` boundary Direct Large geometry, terminal and header metadata diagnostics. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/table_diag.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/table_diag.rs) | 6 | `dbg_stamp_segment_id` (raw metadata write) + `dbg_unregister` / `dbg_recycle` — `unsafe fn` boundaries Direct metadata and segment-ID diagnostics. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/bootstrap.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/bootstrap.rs) | 5 | Bootstrap metadata access, including terminal initialization in the unpublished Primordial mapping. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/lifecycle.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/lifecycle.rs) | 6 | `Drop::drop` — internal call-site block into `deref_large_cache_extension_mut` (R14-1, task #286) Direct Large metadata reads during cache release and allocator lifecycle. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/sidecar_test_hooks.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/sidecar_test_hooks.rs) | 3 | Test-only terminal-sidecar publication boundary. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/large_control/observe_large_control.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/large_control/observe_large_control.rs) | 3 | Raw Large header observation and charge access. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/mem_impl.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/mem_impl.rs) | 11 | `dealloc` / `realloc` — `unsafe fn` boundaries (caller-pointer contract); plus `dealloc_at_base` (the shared `kind_at`-onward tail both `dealloc` and the non-fastbin `dealloc_with_base` call) and `dealloc_with_base` itself (xxs-r5-01c: already-proven-`base` sibling entry, non-fastbin only) Direct header and state accesses for block classification and free. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/realloc_fastpath.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/realloc_fastpath.rs) | 16 | Direct owner-root metadata reads and writes, including Large in-place grow. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/sidecar_drain.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/sidecar_drain.rs) | 8 | Raw metadata inspection and owner-side reclaim/retirement after routed publication. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/alloc_core_small_refill_impl.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/alloc_core_small_refill_impl.rs) | 1 | The shared small-segment refill loop — facade-removal crate unsafe accessor (file lives in `alloc_core/`; module path unchanged). |
| [`crates/core/sefer-alloc-core/src/alloc_core/config/continuation_bounds.rs`](crates/core/sefer-alloc-core/src/alloc_core/config/continuation_bounds.rs) | 1 | Adapts the canonical segment continuation geometry for alloc-core callers. |
| [`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs`](crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs) | 7 | Large allocation, validation and reclaim, including direct cached-header access and fresh terminal initialization before payload issue. |
| [`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache.rs`](crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache.rs) | 7 | Internal call-site blocks into `deref_large_cache_extension[_mut]` in `large_cache_scan_bound` / `large_cache_slot_get` / `large_cache_slot_take` / `large_cache_slot_set` / `large_cache_occ_words` / `dbg_large_cache_extended_slot_sizes` (R14-1, task #286; J14 moved the free-slot search onto the occupancy words and added the active-bound and high-word reads) `peak-retention`: `large_cache_highest_occupied` reads the own sidecar. |
| [`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache_eviction.rs`](crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache_eviction.rs) | 5 | Cached Large metadata observation and exclusive eviction access. |
| [`crates/core/sefer-alloc-core/src/alloc_core/large/large_cache_adaptive.rs`](crates/core/sefer-alloc-core/src/alloc_core/large/large_cache_adaptive.rs) | 6 | J14 (`large-cache-adaptive`): `adaptive_ext` / `adaptive_ref` — the two call-site blocks into `deref_large_cache_extension[_mut]` through which every learned-retention hook reaches the sidecar state `peak-retention`: four owner-only accesses (share read, trim and teardown take on the own sidecar; header reads of the own registered segments). |
| [`crates/core/sefer-alloc-core/src/alloc_core/large/region/region_block.rs`](crates/core/sefer-alloc-core/src/alloc_core/large/region/region_block.rs) | 8 | `large-region`: route registration and table removal of a run, its header and terminal words, the zeroed set sidecar and owner-only accesses to it. |
| [`crates/core/sefer-alloc-core/src/alloc_core/large/region/region_retention.rs`](crates/core/sefer-alloc-core/src/alloc_core/large/region/region_retention.rs) | 17 | `large-region`: owner-only accesses to the set sidecar and the one `try_decommit` of pages without a live slot. Three of them are the `bench-internals` release counters of task #660. |
| [`crates/core/sefer-segment/src/segment/segment_table/impl_group/routing/register_run.rs`](crates/core/sefer-segment/src/segment/segment_table/impl_group/routing/register_run.rs) | 1 | `large-region`: `register_run`, the `unsafe fn` that registers a run without a hash entry. |
| [`crates/core/sefer-alloc-core/src/alloc_core/config/reservation_hooks.rs`](crates/core/sefer-alloc-core/src/alloc_core/config/reservation_hooks.rs) | 2 | Test-only raw large allocation boundary; registration of a fresh reservation with one retry. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs) | 14 | Small allocation metadata and state-array access during freelist and bump issue. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/free_list_checks.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/free_list_checks.rs) | 2 | `hardened` free-list node check: header kind, bump and state-byte reads of a live owned segment. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/prefetch_for_write.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/prefetch_for_write.rs) | 1 | `small-lane-batch`: the `prefetchw` / `prfm` hint in inline assembly; a hint faults on no address and accesses no memory. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/dealloc.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/dealloc.rs) | 2 | Small free state transition and test-only issue-state probe. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/directory.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/directory.rs) | 6 | `maybe_materialize_directory` / `directory` / `directory_mut` — internal call-site blocks into `sidecar::deref[_mut]` (R14-9, task #294) Direct header reads for directory node and class synchronization. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/class_cursor.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/class_cursor.rs) | 3 | Mapped Small header reads for class cursor validation and recording. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/ingress_discovery.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/ingress_discovery.rs) | 3 | Mapped metadata and owner-side notified route drain. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs) | 6 | `find_segment_with_free_impl` — direct segment header access for sidecar drain and candidate selection. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan_backoff.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan_backoff.rs) | 5 | Reads and updates mapped segment metadata for sidecar scan deferral. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan_directory.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan_directory.rs) | 2 | `scan_directory_candidates` — calls the `unsafe fn` `os::read_directory_class_set_bits` (P590 O(1) per-class negative summary); `scan_directory_walk` calls the `unsafe fn`s `os::read_directory_node_bucket` / `os::read_directory_class_words` (R17-2, task #319) and reads only the initialised, high-water-bounded prefix of the by-value word copy (P265, task #229). |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs) | 5 | Small reservation metadata access, including terminal initialization before any block is issued or either word is exposed. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_diag.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_diag.rs) | 10 | `dbg_corrupt_freelist_head_next` / `dbg_drain_freelist_batch` / `dbg_state_bytes_for` / `dbg_payload_start_for` — `unsafe fn` declarations (the two former bitmap-dump hooks were removed with the B4 dead bitmaps; `dbg_state_bytes_for` is the state-byte successor) Direct Small metadata and state-array probes. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs) | 8 | `flush_class` test boundary and `flush_class_internal` crate-private production implementation; both are `unsafe fn` boundaries with caller-pointer contracts. Direct refill/flush metadata and state updates. Task #371 adds the same facade-removal attribute on the single `refill_class_bump_impl` refill fn (no diagnostic split; the P371 window state is cfg `bench-internals`-only). Task #388 moves `refill_class_bump_impl` (and its attribute) verbatim into `alloc_core_small_refill_impl.rs`. P590 adds `flush_class_at_root`, an `unsafe fn` boundary with `flush_class_internal`'s caller-pointer contract plus a caller-proven canonical root that every block shares (one same-segment run, no segment lookup). |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs) | 26 | Small pool and reclaim metadata, including exclusive link repair and mapped neighbor access. `release_pool_tail` is the pool decay eviction as its own method. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/adaptive.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/adaptive.rs) | 1 | Adaptive small-pool metadata and policy; scoped unsafe access. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decommit.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decommit.rs) | 3 | `dbg_force_decommit_retain_for` (R29-8, task #439, gated `bench-internals`) — `unsafe fn` boundary: decommits a caller-pointer's segment payload via `decommit_empty_segment_impl` with NO `live_count` check, so the `live_count == 0` precondition lives in the `# Safety` contract, not the body Direct mapped decommit-status probe. Task #256 follow-up: the §4.7 retained-leg call to the now-`unsafe fn` `SegmentTable::reset_small_sidecar_for_decommit` carries a localized `#[allow(unsafe_code)]` + `// SAFETY:` proof (hook owner-root / live base / `live_count == 0`). |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decomp_hooks.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/decomp_hooks.rs) | 6 | The R29-3 (task #434) segment-lifecycle-decomposition `unsafe fn` boundary `dbg_decomp_decommit_payload` (decommit a caller-supplied segment base's payload) — gated `bench-internals`, forwarding its `# Safety` contract verbatim to the `HeapCore`-level delegation of the same name in `heap_core/diag/diag_probes.rs`; plus the R31-6 (task #469) sibling `unsafe fn` boundary `dbg_decomp_recommit_payload` (recommit a caller-supplied segment base's payload — a real `VirtualAlloc(MEM_COMMIT)` on Windows, a documented no-op on Unix/miri — the counterpart `examples/r29_3_decomposition_gate.rs`'s Measurement B re-fault loop was missing, which crashed that example on Windows); plus `dbg_decomp_release` — `unsafe fn` again as of R31-15 (task #486): R31-4's move-consuming `ReservedSmallSegment` handle closed unforgeability and double-release but NOT owner-binding (a handle reserved on one `AllocCore` could be released on a DIFFERENT `AllocCore`, both safe API calls, corrupting the wrong heap's pool/directory/`SegmentTable` state — a CONFIRMED P0 soundness defect), so the `# Safety` contract ("handle reserved on THIS SAME `AllocCore`, still live/unreleased") is back, layered with a release-build (non-`debug_assert!`) owner-id check as defence-in-depth (see `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/reserved_small_segment.rs`'s module doc, "Owner-binding" section); plus two task #504 (F11 step 2) `unsafe fn` boundaries, `dbg_decomp_win_commit_only` (commits a caller-supplied segment base's `[PAGE, SEGMENT)` range — documented raw-pointer precondition) and `dbg_decomp_win_release_only` (releases a caller-supplied `(reservation_ptr, reservation_len)` pair — same double-release/wrong-reservation hazard class as `dbg_decomp_release`), both gated `bench-internals`, isolating `VirtualAlloc(MEM_RESERVE)` from `VirtualAlloc(MEM_COMMIT)` for the Windows-native decomposition gate. |
| [`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_reclaim.rs`](crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_reclaim.rs) | 1 | Owner-side reclaim of a detached Small sidecar record. |
| [`crates/core/sefer-registry/src/registry/heap_core/init_in_place.rs`](crates/core/sefer-registry/src/registry/heap_core/init_in_place.rs) | 7 | `small-lane-batch`: the in-place `HeapCore` constructors (the `AllocCore` constructor call under the slot-lease contract, and field-by-field writes into the caller's `MaybeUninit`). `small-lane-batch`: `init_slot` / `init_slot_with_config` (`unsafe fn`, zeroed storage) skip the empty magazine slots. |
| [`crates/core/sefer-registry/src/proofs/depot_overflow_proofs.rs`](crates/core/sefer-registry/src/proofs/depot_overflow_proofs.rs) | 3 | Kani-only overflow ring and fast park/reload equivalence harnesses. |
| [`crates/core/sefer-registry/src/registry/heap_core/alloc/batch.rs`](crates/core/sefer-registry/src/registry/heap_core/alloc/batch.rs) | 3 | Class allocation under the derived-class contract; the magazine refill tail and substrate refill calls. |
| [`crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs`](crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs) | 6 | Owner state-byte transitions on magazine issue and refill; scoped class allocation, refill calls, large metadata access, and large allocation. |
| [`crates/core/sefer-registry/src/registry/heap_core/core.rs`](crates/core/sefer-registry/src/registry/heap_core/core.rs) | 4 | Owner-aware `AllocCore` construction under the caller-lease contract, by value (`new`, `new_with_config`) and in place (`init_in`, `init_in_with_config`). |
| [`crates/core/sefer-registry/src/registry/heap_core/diag/diag_probes.rs`](crates/core/sefer-registry/src/registry/heap_core/diag/diag_probes.rs) | 8 | `dbg_dealloc_own_thread_with_base` (R23-3, task #372, gated `bench-internals`) / `dbg_flush_class_only` (R28-1, task #430, gated `bench-internals`) / `dbg_clear_magazine_on_hit` (R29-10, task #441, gated `bench-internals`) — `unsafe fn` boundaries (delegation to the unsafe producer / documented raw-pointer contract) — plus the R29-3 `dbg_decomp_decommit_payload`/`dbg_decomp_recommit_payload` (R31-6, task #469) delegations (gated `bench-internals`); see the R24-6/R25-1 note below the table. (`dbg_decomp_release`'s delegation is `unsafe fn` again as of R31-15/task #486 — forwards the identical `# Safety` contract; see the `alloc_core_small_pool/decomp_hooks.rs` row above for why.) Plus two task #504 (F11 step 2) delegations, `dbg_decomp_win_commit_only`/`dbg_decomp_win_release_only` (gated `bench-internals`), forwarding their identical `# Safety` contracts from the `alloc_core_small_pool/decomp_hooks.rs` originals. |
| [`crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs`](crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs) | 1 | P461/P427 flush-ablation replay (gated `bench-internals`): one scoped `unsafe` batch `flush_class_internal` replay of diverted production flushes — each buffered entry is a live, magazine-resident, exactly-once-freed contract upheld verbatim from the production flush path. |
| [`crates/core/sefer-registry/src/registry/heap_core/diag/queries.rs`](crates/core/sefer-registry/src/registry/heap_core/diag/queries.rs) | 4 | `dbg_stamp_kind_byte` (R6-T33, gated `alloc-global` + `internals`) — `unsafe fn` delegation to `AllocCore::dbg_stamp_kind_byte` (raw segment-header write), forwarding its `# Safety` contract; used by the corrupted-kind regression test. Also includes the caller-pointer boundary for `dbg_reservation_for_test`. Direct metadata access for strict-word and directory probes. |
| [`crates/core/sefer-registry/src/registry/heap_core/free/dealloc.rs`](crates/core/sefer-registry/src/registry/heap_core/free/dealloc.rs) | 4 | `dealloc` — `unsafe fn` boundary (caller-pointer contract) + internal call-site block into `AllocCore::dealloc`; the Large move leg with one retry |
| [`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_batch.rs`](crates/core/sefer-registry/src/registry/heap_core/free/dealloc_batch.rs) | 8 | Batch free caller-pointer boundaries and internal scalar/flush calls. |
| [`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs`](crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs) | 3 | Fast free lane metadata access: under `free-lane-own-bank` (in `production`) the one-lookup lane only; without it the memo, second-chance and bank-chance lanes. |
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
| [`crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs`](crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs) | 2 | Inserts mapped segment bases into the table hash index. |
| [`crates/core/sefer-segment/src/segment/segment_table/impl_group/issue_transaction.rs`](crates/core/sefer-segment/src/segment/segment_table/impl_group/issue_transaction.rs) | 6 | Prepares and commits single-block and run issue transactions, including the whole fresh-run issue. |
| [`crates/core/sefer-segment/src/segment/segment_table/impl_group/segment_table_impl.rs`](crates/core/sefer-segment/src/segment/segment_table/impl_group/segment_table_impl.rs) | 14 | Segment table initialization, registration, issue, recycle, and raw base iteration. Audit note (task #256 follow-up): `reset_small_sidecar_for_decommit` is now `pub unsafe fn` — the raw-`base` owner contract (`base` is a canonical live registered Small root, header readable, table owner-exclusive, retain-reset caller has established `live_count == 0`; only the retained-decommit reset path invokes it) lives in its `# Safety` doc; the item allow covers the `SegmentHeader::segment_id_at` header read. |
| [`crates/core/sefer-segment/src/segment/support/segment_directory/segment_directory_impl.rs`](crates/core/sefer-segment/src/segment/support/segment_directory/segment_directory_impl.rs) | 3 | `init_node_ids_raw` variants — raw fixup of not-yet-valid sidecar storage. |
| [`crates/core/sefer-segment/src/segment/segment_route/pool_hooks.rs`](crates/core/sefer-segment/src/segment/segment_route/pool_hooks.rs) | 2 | TEST-ONLY (`bench-internals` + `internals`): the `Drop` of the leaf-chunk and sidecar-span pool guards returns the taken memory once through the pool's own give path (task #664). |
| [`crates/core/sefer-segment/src/support/facade/platform.rs`](crates/core/sefer-segment/src/support/facade/platform.rs) | 1 | Forwards segment release to the platform implementation. |
| [`crates/primitives/tagged-index-stack/benches/tagged_index_stack_bench.rs`](crates/primitives/tagged-index-stack/benches/tagged_index_stack_bench.rs) | 1 | `HeadContentionStorage`'s `StackStorage<16>` unsafe impl, isolating the head cache line from the link array for a contention benchmark row. |
| [`crates/primitives/tagged-index-stack/scripts/tis_p3_ab/codegen_wrapper.rs.tmpl`](crates/primitives/tagged-index-stack/scripts/tis_p3_ab/codegen_wrapper.rs.tmpl) | 3 | Codegen A/B wrapper template: the `StackStorage<16>` unsafe impl, the forced-monomorphization push probe function, and the `instantiate` call-site block; materialized by `crates/primitives/tagged-index-stack/scripts/tis_p3_ab_runner.mjs`. |
| [`crates/primitives/tagged-index-stack/scripts/tis_p3_ab/harness_bin.rs`](crates/primitives/tagged-index-stack/scripts/tis_p3_ab/harness_bin.rs) | 6 | Wall-clock A/B harness template: the `StackStorage<16>` unsafe impl and five `push_index` call-site blocks, with the storage and publish-authority contracts documented locally; materialized by `crates/primitives/tagged-index-stack/scripts/tis_p3_ab_runner.mjs`. |
| [`crates/primitives/tagged-index-stack/src/imp.rs`](crates/primitives/tagged-index-stack/src/imp.rs) | 10 | `StackStorage` is an unsafe trait with unsafe hooks. The crate-private `SealedStorage` trait and bridge make all three hooks `unsafe fn`; the bridge contains their three call-site `unsafe` blocks, each with a `// SAFETY:` proof. The shared `push_index_impl` and `pop_index_impl` are the caller-side proof regions, while `StackOps::push_index` and `ArrayIndexStack::push` carry the public unsafe boundaries; the direct `ArrayIndexStack` sealed-hook implementation is the ninth region. The tenth is `store_next_for_test`, a `--cfg loom`-only raw link-cell write forwarder used solely by the loom tiny-tag counterfactual (an `unsafe fn`, not a safe one, since misuse can double-issue an index). The library otherwise uses `#![deny(unsafe_code)]`; implementor obligations live in `StackStorage`'s `# Safety` documentation and caller obligations in each unsafe function's `# Safety` section. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/reclaim_large.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/reclaim_large.rs) | 1 | The owner side of a Large block another thread freed: claim, then `cache_or_release_large`. |
| [`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/large_control/dealloc_large.rs`](crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/large_control/dealloc_large.rs) | 1 | The free of a Large block by its owner and the one path every freed span takes into the Large cache or back to the OS; owner-root header and lifecycle contracts. |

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
carve target, the heap may keep it in its pool of empty segments; otherwise its
payload pages are returned to the OS (`madvise MADV_DONTNEED`
/ `VirtualFree MEM_DECOMMIT`); the segment is reset to a clean blank,
re-committed on first reuse. **No epoch reclamation (M11) is needed** —
the four-point safety argument is recorded in
[`docs/PHASE35_DECOMMIT_DESIGN.md §1`](docs/PHASE35_DECOMMIT_DESIGN.md):
Variant-2 cross-thread free dissolves the only reason epoch was ever
considered.

`OPT-E` adds a small cache (`LARGE_CACHE_SLOTS = 8` base slots, up to 256 in total under
`production` through `large-cache-adaptive`, no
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
(AWS `*.metal`, Graviton, dual-socket dev box). **0.3.0 was not run on a
two-socket machine** ([record](docs/NUMA_GATE_2026-12-30_0.3.0_two_socket_waiver.md)):
check page placement on your own hardware before relying on this feature. See
[`docs/PHASE_NUMA_DESIGN.md`](docs/PHASE_NUMA_DESIGN.md).

---

## Performance

The tables in this section are dated. The first one was measured at commit `404e5c3fc`,
shortly before release 0.3.0 and not repeated on the release itself; the later ones describe earlier builds, and "current" in their headings means
current **at the cited run**.

### Current build (2026-12-29)

`production` on hosted CI machines, nanoseconds for one allocation and one free, lower is better. **These are best times,
not typical ones:** the fastest of 200 short rounds in each process, then the median of three processes, then the median
of three hosts. "Speed-up" is the mimalloc time divided by the SeferAlloc time on one host, lowest and highest of the
three hosts, so a number below 1 means SeferAlloc is slower. That range is not a confidence interval, and it is not the
ratio of the two times shown. One thread, small blocks, mimalloc 0.1.52 (`libmimalloc-sys` 0.1.49); the calls go straight
to the allocators, not through `#[global_allocator]`. The first three kinds of work run on memory already in use; "new
working sets" replaces blocks in 16 sets of 256 blocks that were filled before the clock starts. The time includes the
loop and the write. The table comes from `npm run bench:table:paired` (once as it is, once
with the regime `fresh:16`) through `scripts/t725_table.py`; raw samples are in `docs/perf/t725/`, all cells in
[`T725_README_TABLE_summary.csv`](docs/perf/T725_README_TABLE_summary.csv). The measured commit adds only the CI job to `5106f0baf` (task #723).

<!-- T725-TABLE:BEGIN -->
| Work | Size | SeferAlloc, Linux | mimalloc, Linux | Speed-up, Linux | SeferAlloc, Windows | mimalloc, Windows | Speed-up, Windows |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bulk: 1024 allocations, then 1024 frees | 16 B | 5.2 | 4.8 | 0.86–0.92 | 5.2 | 5.6 | 0.98–1.10 |
| Bulk: 1024 allocations, then 1024 frees | 64 B | 4.8 | 6.8 | 1.05–1.49 | 4.8 | 6.6 | 1.23–1.57 |
| Bulk: 1024 allocations, then 1024 frees | 256 B | 5.5 | 9.3 | 1.49–1.76 | 5.5 | 8.7 | 1.52–1.60 |
| Bulk: 1024 allocations, then 1024 frees | 1024 B | 7.7 | 22.2 | 2.58–2.89 | 6.4 | 15.8 | 2.47–2.63 |
| Replace one block at a time | 16 B | 4.8 | 6.1 | 1.25–1.40 | 4.2 | 5.8 | 1.00–1.44 |
| Replace one block at a time | 64 B | 4.8 | 6.9 | 1.45–1.55 | 4.2 | 6.8 | 1.21–1.69 |
| Replace one block at a time | 256 B | 4.8 | 11.3 | 2.03–2.73 | 4.2 | 8.4 | 1.90–2.18 |
| Replace one block at a time | 1024 B | 4.8 | 20.0 | 3.98–4.16 | 4.2 | 16.1 | 3.20–4.15 |
| Replace and write 16 bytes | 16 B | 5.0 | 6.0 | 1.18–1.29 | 4.3 | 5.6 | 0.96–1.31 |
| Replace and write 16 bytes | 64 B | 5.5 | 6.2 | 1.12–1.44 | 4.4 | 5.9 | 0.98–1.40 |
| Replace and write 16 bytes | 256 B | 5.1 | 9.9 | 1.90–2.28 | 4.4 | 8.1 | 1.67–1.90 |
| Replace and write 16 bytes | 1024 B | 5.3 | 20.8 | 3.65–4.07 | 4.5 | 18.2 | 4.01–4.18 |
| Replace and write, new working sets | 16 B | 5.2 | 6.0 | 1.16–1.35 | 4.5 | 5.7 | 1.02–1.28 |
| Replace and write, new working sets | 64 B | 5.2 | 8.0 | 1.54–1.75 | 4.4 | 7.8 | 1.56–1.77 |
| Replace and write, new working sets | 256 B | 5.5 | 10.5 | 1.70–2.09 | 4.5 | 9.2 | 1.58–2.06 |
| Replace and write, new working sets | 1024 B | 5.6 | 67.6 | 9.43–13.59 | 4.7 | 56.8 | 11.26–13.98 |

Of the 96 host cells SeferAlloc is faster than mimalloc in 88, equal in 1 and slower in 7: Linux, "Bulk: 1024 allocations, then 1024 frees", 16 B: 0.86, 0.91, 0.92; Windows, "Bulk: 1024 allocations, then 1024 frees", 16 B: 0.98, 0.99; Windows, "Replace and write 16 bytes", 16 B: 0.96; Windows, "Replace and write 16 bytes", 64 B: 0.98.

Hosts: Linux on AMD EPYC 7763, AMD EPYC 9V74, Intel(R) Xeon(R) Platinum 8370C; Windows on AMD EPYC 9V45, AMD EPYC 9V74, Intel(R) Xeon(R) Platinum 8370C. Commit `404e5c3fc`.
<!-- T725-TABLE:END -->

The older tables below keep their own dates (2026-11-04 and earlier) and describe earlier builds.

**J13 current state (2026-11-11).** The [registered range-Always/Off study](docs/perf/j13_limited_20261111/J13_LIMITED_ALWAYS_OFF.md)
measured 960 children across ten cells on source `573cb7c2`; PR #229 published its raw evidence and generated report. The owner accepted
its disclosed sparse-edge/CACHE costs and approved supported-Linux default `Always` for requested sizes at least 8 MiB, with explicit
`Off` retained. This is separate from Auto runtime correctness acceptance on `6c2ba419` (CI `42512485612`); Auto performance remains
unmeasured and Auto is not the default. See [THP guidance](docs/CONFIGURATION_EVIDENCE.md#large-block-thp-advice-linux-default-explicit-overrides) for scope and limits.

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
(`alloc-decommit`): the freed segment is parked in the large cache
(8 base slots, up to 256 in total under `production`) with pages kept committed, so the next alloc of a compatible size
returns it with **no OS round-trip**. This is the crate's flagship strength.

| Workload | SeferAlloc | mimalloc | System | vs mimalloc | vs System |
|---|---|---|---|---|---|
| `alloc(4 MiB) + free`  | **~58.6 ns** | ~716 ns  | ~17.7 µs | **~12.2× faster** | **~302× faster** |
| `alloc(16 MiB) + free` | **~61.9 ns** | — | — | **~13.5× faster** | **~237× faster** |
| `alloc(64 MiB) + free` | **~60.8 ns** | — | — | **~33× faster** | **~258× faster** |

(measured 2026-07-06 post-X-arc, see [docs/ALLOC_BENCH.md](docs/ALLOC_BENCH.md);
that section records only the ratios for 16 and 64 MiB, not the times of `mimalloc`
and `System`. The load reuses one size and touches no new memory; it says nothing about
growing or densely written blocks.)

The cache is byte-budget'd (per-shard, default unbounded — set via
`LargeCacheConfig::new(CachedPayloadDecommit::Keep).budget_bytes(n)` in `SeferAlloc::with_config` to cap
it, where `budget_bytes(0)` disables caching), with lazy 10 %/sec exponential
decay back to its level (`headroom_bytes`, or more once the heap has learned that it needs it). There is no per-span size cap — a 30 GB
segment on a 64 GB box is cacheable now. The 0.3.0 `span_usable` fix (#134)
stops one cached block from growing with each reuse; it does not limit the memory
of the process. Only `budget_bytes` limits what the cache keeps.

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
ran unconditionally at that time (since then they are compiled
in only with `misuse-checks`: `production` does not detect double frees) and **the own-thread magazine free path does not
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
`fastbin` remains default-on in `production`; its M2 double-free guard (at the time
of this text; today a release build of `production` has it only with `misuse-checks`) is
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

The comparisons in this section are older than the table "Current build" above; where they differ, that table is right.

- **Where sefer-alloc wins big:**
  - **Large blocks served from the cache and not written:** 12–33× faster than
    `mimalloc`, ~237–302× faster than `System` on one Windows host on 2026-07-06
    ([docs/ALLOC_BENCH.md](docs/ALLOC_BENCH.md)). Filled blocks are another
    matter: `production-fast` took 1.01 of mimalloc's time on Linux and 0.79 on
    Windows ([P668](docs/perf/P668_RESULTS.md), `large_dense`).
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
The throughput tables above are dated; each describes the build it names.

---

## Verification evidence

This is a verification-first project. The release workflow publishes a crate only
from a commit of `main` whose full CI run is green: the feature matrix on Linux,
Windows and macOS, Miri, loom, ThreadSanitizer and the evidence registry
(`docs/evidence/`). The present tree contains **619 integration test files**
(count basis: root `tests/*.rs` targets as reported by `classify-tests --json`,
confirmed by a direct file inventory),
**119 example binaries**, **31 benches**, and **29 root Loom models**
in `tests/`, plus two member-crate
real-type suites; **5 libFuzzer targets** in `fuzz/`
(`region_ops`, `global_alloc_ops`, `heap_core_ops`).
Counts cover root `*.rs` targets in each folder, excluding nested fixtures
and support modules. Nested helpers and fixtures are not separate integration targets.

| Tool | What it proves | Where in repo |
|---|---|---|
| Unit / integration tests | Construction, edge cases, end-to-end behaviour | `tests/*.rs` (619 files) |
| Examples | Executable soak, burn-in, RSS, and macro verification harnesses | `examples/*.rs` (119 files) |
| Benches | Reproducible performance and gate harnesses | `benches/*.rs` (31 files) |
| `proptest` differential | Op-stream agreement with a reference model (M1–M4) | `tests/alloc_core_differential.rs`, `tests/differential.rs` |
| `loom` | Bounded protocol interleavings; see `scripts/loom.mjs` for selected configurations | **Root (29 files):** `tests/loom_active_kind_index.rs`, `tests/loom_depot_recycle_handoff.rs`, `tests/loom_b4_r1_pin_cache.rs`, `tests/loom_b4_scan_skip_empty_publish.rs`, `tests/loom_fallback_actual.rs`, `tests/loom_g1_ingress_exact.rs`, `tests/loom_r8_maintenance_lease.rs`, `tests/loom_r11_ph4a_heap_lease.rs`, `tests/loom_r11_registry_claim.rs`, `tests/loom_r6_selector_model.rs`, `tests/loom_registry_free_slots.rs`, `tests/loom_registry_hints_actual.rs`, `tests/loom_r19_registry_free_set.rs`, `tests/loom_r20_heap_reuse_spill.rs`, `tests/loom_route_pin_unlink.rs`, `tests/loom_r11_ph4b_publish_recycle_drain.rs`, `tests/loom_sidecar_bitmap_actual.rs`, `tests/loom_sidecar_summary.rs`, `tests/loom_terminal_large.rs`, `tests/loom_terminal_owner_drain.rs`, `tests/loom_thp_ledger.rs`, `tests/loom_thp_learning_cell.rs`, `tests/loom_thp_cadence_cell.rs`, `tests/loom_thp_tuple_cell.rs`, `tests/loom_thp_policy_bank.rs`, `tests/loom_nl3_remote_reclaim.rs`, `tests/loom_nl3_owner_teardown.rs`, `tests/loom_class_tile_issue_actual.rs`, `tests/loom_class_run_records.rs`; **member suites:** `crates/primitives/once-ptr-cell/tests/loom_once_ptr_cell.rs`, `crates/primitives/tagged-index-stack/tests/loom_aba.rs`, `crates/containers/sefer-concurrent/tests/loom_epoch.rs`, `crates/containers/sefer-concurrent/tests/loom_sharded.rs`, `crates/containers/sefer-concurrent/tests/loom_r11_epoch_false_full.rs` |
| `miri` | Selected provenance/aliasing checks, not a whole-project proof | `scripts/miri-matrix.mjs` is the single manifest of Miri targets (GREEN, EXPECTED-RED with its card, WAIVED); `scripts/miri.mjs` runs it and `scripts/verify-miri-target-wiring.mjs` checks that every Miri test file is classified and wired in CI; it includes terminal `r8_global_box_provenance` cases and existing bounded regressions, including tagged-index-stack `narrow_domain_unchecked_storage` |
| Safe-surface stress (pure-safe API) | In one multi-threaded load with `SeferAlloc` installed, the live blocks it tracks never overlap and keep their contents. It does not cover every interleaving and does not exclude the P1-box defect above | `tests/stress_safe_surface_no_aliasing.rs` (6 threads × 1500 iters × 6 size classes; zero `unsafe`; 30+ runs) |
| ThreadSanitizer | Real cross-thread races in selected binaries | `scripts/tsan.mjs` / CI; results of the removed ring design do not describe the current code |
| Valgrind `memcheck` | UAF, leaks, invalid reads at the process level | Manual: clean on all three cross-thread test binaries. Note: `helgrind` / `DRD` are inapplicable to lock-free atomic code (Valgrind doesn't model Rust atomics) — TSan is the right concurrency detector here. |
| aarch64 via `qemu-user` | Code-gen + relaxed-memory smoke on ARM | CI job + manual 13/13 tests pass. Honest caveat: TCG translation does not fully model ARM's weak-memory; only the `test-arm-native` job (selected allocator tests) runs on real arm64 Linux. |
| libFuzzer | Op-stream invariants under random input | `fuzz/fuzz_targets/region_ops.rs`, `global_alloc_ops.rs`, `heap_core_ops.rs` (fastbin magazine), `safe_global_alloc_ops.rs` (safe std code on the installed allocator), `large_realloc_ops.rs` (sizes up to 12 MiB) |
| Soak harness | N-thread × hours stability | `examples/soak_xthread.rs` (32 / 64 / 128 workers) |
| tokio burn-in | Live `#[global_allocator]` under tokio multi-thread runtime | `examples/tokio_burn_in.rs` |
| RSS probe | Memory recovery under asymmetric cross-thread pressure | `examples/rss_probe.rs` |
| Macro-bench | MT throughput vs `mimalloc` and System | `examples/malloc_macro.rs` (larson + mstress) |
| Flamegraph profiling | Hot path identification per workload | `docs/PROFILE_FLAMEGRAPHS.md` (4 scenarios) |

The CI jobs are in `.github/workflows/ci.yml`; which of them run for a change is
described in [`docs/CI_TIERS.md`](docs/CI_TIERS.md). They include:
test matrix on x86_64 + aarch64 (9 feature combinations), selected allocator
tests on x86_64 musl and native arm64 Linux, a `windows-latest`
`production` run, the workspace member crates' own suites, miri (strict- and
plain-provenance rows from the manifest), ThreadSanitizer, an MSRV (1.93) check, clippy, rustfmt.
(libFuzzer has its own nightly/manual cadence — see `fuzz/README.md` — not a
per-push job.)

The full safety stack and the relationship between layers is documented in
[`docs/ARCHITECTURE.md §8`](docs/ARCHITECTURE.md) and
[`docs/INVARIANTS.md`](docs/INVARIANTS.md).

---

## Features matrix

Three bundles, each containing the one before it: **`production`** (start here), **`production-fast`** (faster, up to
768 MiB more kept memory per process), **`production-max`** (three more speedups for particular loads). What they contain,
cost and gain: [the three bundles](docs/CONFIGURATION.md#3-the-three-bundles). Every name below links to its entry with
price, conflicts and when to use it. All allocator features need a 64-bit target.

| Feature | In plain words | In bundle | Acts on |
|---|---|---|---|
| [`std`, `default`](docs/CONFIGURATION.md#std-and-default) | The standard library; adds `SyncRegion`. On by default; turn off only for the handle containers in `no_std` programs | (default) | every target |
| [`alloc-core`](docs/CONFIGURATION.md#alloc-core) | The low-level single-thread allocator `AllocCore`, to be called directly | `production` and larger | every system |
| [`alloc-xthread`](docs/CONFIGURATION.md#alloc-xthread) | One thread may free what another allocated; always on with `alloc-global` | `production` and larger | every system |
| [`alloc-global`](docs/CONFIGURATION.md#alloc-global) | The type `SeferAlloc` for `#[global_allocator]` | `production` and larger | every system |
| [`alloc-decommit`](docs/CONFIGURATION.md#alloc-decommit) | Gives emptied memory back or keeps it for reuse; adds the settings | `production` and larger | every system |
| [`fastbin`](docs/CONFIGURATION.md#fastbin) | A list of freed small blocks per thread: the main speedup for small blocks | `production` and larger | every system |
| [`free-lane-own-bank`](docs/CONFIGURATION.md#free-lane-own-bank) | A shorter path for freeing a small block on its own thread | `production` and larger | every system |
| [`alloc-segment-directory`](docs/CONFIGURATION.md#alloc-segment-directory) | An index of segments with free blocks | `production` and larger | every system |
| [`compact-segment-prefix`](docs/CONFIGURATION.md#compact-segment-prefix) | 256 KiB less bookkeeping per small segment | `production` and larger | every system, release builds |
| [`primordial-lazy-commit`](docs/CONFIGURATION.md#primordial-lazy-commit) | The first segment of a thread is committed as it is used | `production` and larger | Windows |
| [`large-cache-extended`](docs/CONFIGURATION.md#large-cache-extended) | Up to 40 instead of 8 cached Large blocks per thread | `production` and larger | every system |
| [`large-cache-adaptive`](docs/CONFIGURATION.md#large-cache-adaptive) | The cache of Large blocks learns its size, up to 256 blocks | `production` and larger | every system |
| [`small-pool-adaptive`](docs/CONFIGURATION.md#small-pool-adaptive) | The number of kept empty small segments follows the use, up to 64 | `production` and larger | every system |
| [`peak-retention`](docs/CONFIGURATION.md#peak-retention) | The process may keep up to 768 MiB more freed memory, up to its recent peak | `production-fast` and larger | every system |
| [`small-lane-batch`](docs/CONFIGURATION.md#small-lane-batch) | Up to eight times as many cached small blocks per thread | `production-fast` and larger | every system |
| [`class-run-records`](docs/CONFIGURATION.md#class-run-records) | Less memory when there are very many blocks below 1 KiB | `production-fast` and larger | every system |
| [`dense-large-huge`](docs/CONFIGURATION.md#dense-large-huge) | Huge pages for Large blocks that prove to be filled | `production-fast` and larger | Linux |
| [`large-region`](docs/CONFIGURATION.md#large-region) | Filled Large blocks share areas of huge pages | `production-fast` and larger | Linux |
| [`windows-64k-pages`](docs/CONFIGURATION.md#windows-64k-pages) | 64 KiB pages for small segments after the first 128 MiB | `production-fast` and larger | Windows |
| [`windows-large-spans`](docs/CONFIGURATION.md#windows-large-spans) | Large blocks take little more than requested instead of whole 4 MiB | `production-fast` and larger | Windows |
| [`windows-large-64k-pages`](docs/CONFIGURATION.md#windows-large-64k-pages) | 64 KiB pages for Large blocks that prove to be filled | `production-fast` and larger | Windows |
| [`bounded-ingress-sweep`](docs/CONFIGURATION.md#bounded-ingress-sweep) | No long pause when other threads freed many of your blocks | `production-max` | every system |
| [`large-realloc-growth-room`](docs/CONFIGURATION.md#large-realloc-growth-room) | A doubling buffer grows in place | `production-max` | Linux |
| [`aligned-medium-classes`](docs/CONFIGURATION.md#aligned-medium-classes) | Blocks of 253 KiB to 1 MiB with an alignment above 16 share segments | `production-max` | Windows |
| [`misuse-checks`](docs/CONFIGURATION.md#misuse-checks) | Most wrong and double frees are ignored and counted; without it they are undefined behaviour | none | every system |
| [`hardened`](docs/CONFIGURATION.md#hardened) | `misuse-checks`, and the process stops on damaged free lists; slower | none | every system |
| [`alloc-stats`](docs/CONFIGURATION.md#alloc-stats) | Counts cache hits in `stats()` | none | every system |
| [`numa-aware`](docs/CONFIGURATION.md#numa-aware) | Memory near the processor on machines with several sockets; switches many other features off; not verified on such a machine | none | Linux, Windows |
| [`medium-classes`](docs/CONFIGURATION.md#medium-classes) | Blocks of 253 KiB to 1 MiB share segments; `realloc` of them is much slower | none | every system |
| [`virgin-zero-skip`](docs/CONFIGURATION.md#virgin-zero-skip) | Zeroed small blocks that were never used are not zeroed again | none | every system |
| [`large-cache-idle-release`](docs/CONFIGURATION.md#large-cache-idle-release) | A Large block goes back after a pause; no effect with any bundle | none | every system |
| [`small-segment-lazy-commit`](docs/CONFIGURATION.md#small-segment-lazy-commit) | Every small segment is committed as it is used; many more system calls | none | Windows |
| [`exact-span-large`](docs/CONFIGURATION.md#exact-span-large-experimental) | Experimental: Large blocks take whole pages instead of whole 4 MiB; growing is slower | none | every system |
| [`large-reserved-capacity`](docs/CONFIGURATION.md#large-reserved-capacity-experimental) | Experimental: room to grow for `exact-span-large` | none | every system |
| [`experimental`](docs/CONFIGURATION.md#experimental) | Older handle containers for many readers; deprecated | none | every system |
| [`pinning`](docs/CONFIGURATION.md#pinning) | `PinnedRunner`: one worker thread per processor core | none | every system |
| [`batch-api`](docs/CONFIGURATION.md#batch-api) | Allocate or free many blocks in one call; no stability promise | none | every system |
| [`internals`](docs/CONFIGURATION.md#47-not-for-applications) | Not for applications: private modules | none |  |
| [`bench-internals`](docs/CONFIGURATION.md#47-not-for-applications) | Not for applications: measuring hooks | none |  |
| [`page-map-diag`](docs/CONFIGURATION.md#47-not-for-applications) | Not for applications: test bookkeeping | none |  |
| [`numa-aware-mock`](docs/CONFIGURATION.md#47-not-for-applications) | Not for applications: pretended NUMA machine | none |  |
| [`lazy-commit-fault-injection`](docs/CONFIGURATION.md#47-not-for-applications) | Not for applications: failing memory requests | none |  |

The table has every feature of `Cargo.toml` except the three bundles. A feature that does not act on your system is
harmless there. Cargo unites the features of all dependents, so a dependency can turn one on for your whole program; see
[Additive features](#additive-features-can-change-the-global-allocator).

### Tuning the small-segment pool (`alloc-decommit`)

A heap keeps some emptied small segments. **The pool is a
same-class free-list reserve, not a carve reserve:** it helps a later allocation of a size the segment already has free
blocks for, and a pooled segment is never popped as a
carve target for a class it has no free blocks for. A larger pool therefore helps a program that frees and allocates the
same sizes again; it does not accelerate a class-switching or
producer→consumer handoff workload. Settings:
[`pool_segments` and the adaptive limits](docs/CONFIGURATION.md#63-the-pool-of-empty-small-segments); measurements:
[evidence](docs/CONFIGURATION_EVIDENCE.md#tuning-the-small-segment-pool-alloc-decommit).

### Depot overflow budget (`fastbin` + `alloc-decommit`)

Setting: [`depot_budget_bytes`](docs/CONFIGURATION.md#depot_budget_bytes); behaviour in detail and measurements:
[evidence](docs/CONFIGURATION_EVIDENCE.md#depot-overflow-budget-fastbin--alloc-decommit).

### Foreign-free route pin cache (`alloc-xthread` + `alloc-decommit`)

Setting: [`route_pin_cache_slots`](docs/CONFIGURATION.md#route_pin_cache_slots); behaviour in detail and measurements:
[evidence](docs/CONFIGURATION_EVIDENCE.md#foreign-free-route-pin-cache-alloc-xthread--alloc-decommit).

### Huge pages (Linux)

Small segments and Large blocks of 8 MiB and more ask for huge pages by default. Settings:
[small blocks](docs/CONFIGURATION.md#65-page-sizes-for-small-blocks),
[Large blocks](docs/CONFIGURATION.md#66-huge-pages-for-large-blocks-linux); measurements:
[evidence](docs/CONFIGURATION_EVIDENCE.md#huge-pages-settings-and-when-to-enable-them).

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
| [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md) | **Every feature and every setting in plain words**, recipes, memory worst case |
| [`docs/CONFIGURATION_EVIDENCE.md`](docs/CONFIGURATION_EVIDENCE.md) | Measurements and mechanisms behind the settings |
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
  Forking an activated multithreaded process is unsupported.

- **Unloading a library that contains `SeferAlloc` is unsupported** (`dlclose`,
  `FreeLibrary`), with or without the maintenance worker. The crate has no
  teardown for its registry: wherever the library is really unmapped, the heaps
  of all other threads and their memory are lost until the process ends.

- **Real-time threads can spin forever.** Allocator locks spin and then
  `yield_now`. A `SCHED_FIFO`/`SCHED_RR` thread that waits for a lock whose
  holder has a lower priority on the same CPU never lets the holder run (with
  Linux RT throttling it is a long stall instead). There is no priority
  inheritance and no futex wait.

- **`errno` and `GetLastError` are not preserved.** Any allocator call,
  `dealloc` included, may change them. Some OS queries are made lazily inside an
  allocation: under `dense-large-huge` on Linux a heap's first Large check opens
  `/sys/kernel/mm/transparent_hugepage/enabled` (a seccomp filter must allow
  it). With `windows-64k-pages`, CRT startup resolves `VirtualAlloc2`; earlier
  requests use plain pages.

- **One TLS slot per loaded copy (Windows x86-64).** The allocator takes one
  `TlsAlloc` index at its first thread bind and never frees it, so each load and
  unload of a library that contains the allocator uses one up. Only the 64
  slots of the thread block are used; without one the allocator works through
  `thread_local!`.

- **Cross-thread frees of interior pointers in Small blocks.** The
  sidecar's zero class is the signal. Only with `misuse-checks` does the
  producer reject it recoverably; with debug assertions and without
  `misuse-checks`, the producer aborts. In unchecked release `production` and
  `production-fast`, the owner drops and counts each detached zero-class bit
  and continues processing valid records. A nonzero class outside the supported
  range remains fatal. Such a free breaks the `GlobalAlloc` contract in every
  build. Residual: a granule-aligned foreign free whose offset equals a live
  block's start is indistinguishable from a valid remote free of that block and
  is honored (block starts carry no owner-thread identity).

- **Own-thread small frees are not checked in `production`.** A wrong pointer
  or layout goes into the magazine and is issued again. `misuse-checks` (part of
  `hardened`) compares the block's state byte, which holds its class, so it
  rejects a wrong class and an address that starts no live block.

- **Some single-thread small-object scenarios are behind `mimalloc`.** In
  `wild` `production` takes 1.1457 [1.0886; 1.2057] of its time on Linux and 1.1513
  [1.1161; 1.1877] on Windows (`docs/perf/P676_OWN_BANK_PRODUCTION.md`, four machines
  each); `production-fast` takes 1.0454 [1.0402; 1.0506] on Windows on EPYC 7763, eight machines,
  the class that failed before, and 1.0559 [1.0388; 1.0732] on EPYC 9V45, three machines
  (`docs/perf/P683_P684_SPLIT.md`). The older
  flamegraph at [`docs/PROFILE_FLAMEGRAPHS.md §1`](docs/PROFILE_FLAMEGRAPHS.md)
  shows where the time went when it was taken.
- **NUMA latency-speedup is not benchmarked on real hardware.** QEMU
  `-numa` verifies correctness, not asymmetry. Real measurement needs a
  2-socket dev box / cloud `.metal` instance — flagged in
  [`docs/PHASE_NUMA_DESIGN.md`](docs/PHASE_NUMA_DESIGN.md).
- **ARM weak-memory is partial coverage.** aarch64 13/13 under `qemu-user`
  proves code-gen + most race-conditions; TCG does not fully model ARM's
  weak memory. On real ARM hardware CI runs the macOS job and the selected
  allocator set of `test-arm-native`; passing tests do not prove the orderings.
- **Valgrind helgrind / DRD are inapplicable.** Both report thousands of
  false positives on legitimate lock-free atomic load/store pairs (Valgrind
  does not model Rust atomics). `ThreadSanitizer` is the right concurrency
  detector for this codebase. Valgrind `memcheck` is run and clean.
- **The large-cache has no fixed per-span size cap.** The old
  `MAX_CACHED_LARGE_BYTES = 64 MiB` ceiling was removed (#90); admission is
  governed by `LargeCacheConfig::budget_bytes` (default `None` — unbounded)
  and the slot count (8 base slots; `production` extends them to 256 through
  `large-cache-adaptive`), not by span size. A
  workload with sustained multi-GB large allocations is cacheable subject to
  the configured budget (or the process's available RSS, if unbounded).
- **`alloc-decommit` is opt-in.** Without it, unregister and the
  SegmentTable free-list still recycle freed large-segment slots
  unconditionally, but empty small segments cannot be recycled (they
  are recycled only when decommitted). Long-running processes with
  many small-segment carve/decay cycles will pin slots and eventually
  hit the `MAX_SEGMENTS` cap. Use the `production` feature alias to avoid
  this.
- **A hard cap per heap (per thread) on simultaneously-LIVE Large objects:
  `MAX_SEGMENTS - 1` (4095), shared with the heap's small segments.** For many
  buffers of 253 KiB to 1 MiB the feature `medium-classes` avoids it. Every
  Large allocation —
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
  span is committed eagerly (the commit happens at reservation time, not
  on first touch; for a fully committed Large span this is a released
  over-reserve probe followed by one reserve+commit call of exactly the
  span, with the two-call reserve-then-commit path as the fallback — via
  `Segment::reserve`'s 4 MiB-aligned `vmem::reserve_aligned`), so the
  rounded size is real commit
  charge, not merely address space. Together with the 4095-live-Large
  cap above, a single-threaded async server holding one 260 KiB buffer
  per connection hits the cap after 4095 connections with up to
  ~16 GiB committed for ~1 GiB requested — and the next request returns
  null → `handle_alloc_error` (abort) in a `GlobalAlloc` consumer. On Windows
  `windows-large-spans` (in `production-fast`) avoids most of this: 260 KiB
  takes 320 KiB. The experimental, opt-in `exact-span-large` feature sizes the reservation
  to the page-exact request instead (260 KiB → ~264 KiB); it is
  CONDITIONAL-GO, not promoted, with a known realloc-growth regression —
  see item 28 in [`docs/perf/OPEN_ITEMS.md`](docs/perf/OPEN_ITEMS.md).

---

### When the OS refuses memory

On Linux one reservation is usually two kernel mappings (measured for Large
blocks, `docs/perf/P679_LINUX_VMA_CENSUS_RESULTS.md`). With `vm.max_map_count`
at the kernel default of 65530 the process would run out of mappings near 32
thousand live reservations (derived, not observed); raise the limit for such a
program.

Before `alloc`, `alloc_zeroed` or `realloc` returns null, the heap gives back
what it holds (the Large cache, the pooled segments), collects what other
threads freed into it, does the same for the heaps of exited threads, and
retries if that can have helped. The memory of a live, idle thread stays with
it. A request no release can serve (size plus alignment over `2^48` bytes, on
32-bit over `isize::MAX`) returns null and leaves every cache as it was; a
smaller request that the OS still cannot serve does empty them. On a panicking
thread the heaps of exited threads are skipped.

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
copied (the old block leaks). A route
`remove` that gives up during exit still leaves the entry linked and the caller frees the VA; a
duplicate registration of the same key then reports `Duplicate` rather than a silent recycle.
`OncePtrCell` initialization waits outside the avoided binding path are not covered. If the
shutdown query is unavailable (no `ntdll` export), the previous waiting behavior remains.
Non-Windows targets are unchanged. Evidence: `tests/con01_exit_stranded_lock.rs`
(scenarios `shard_realloc`, `own_oom`), `tests/con01_exit_main_return.rs`,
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
  initialization, the registry/directory locks and the locks of the two
  metadata pools (sidecar slabs and class leaves, Linux) can be inherited while held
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

## Signal handlers and real-time threads

**Allocating or freeing in a signal handler is not supported.** The allocator
is not async-signal-safe: a handler can interrupt its own thread inside the
allocator. It can then wait for ever on a lock that this thread already holds
(the route-directory shard locks, the fallback-heap lock, the metadata-pool
locks on Linux), or enter the thread's heap again while the interrupted call
is still changing it; nothing detects that second entry.

**Real-time threads.** The route-directory shard locks and the fallback-heap
lock are spin locks that yield after a short spin, without priority
inheritance: a real-time thread that waits for one of them, held by a
lower-priority thread on the same CPU, can starve the holder. The metadata
pools on Linux use `std` mutexes. Do not allocate or free on a hard real-time
path.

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
of the entire build — including for your binary. Features outside
`production` that change global-allocator behaviour include:

- `virgin-zero-skip` — not in `production`: `alloc_zeroed` may skip the
  explicit zero fill for a genuinely virgin block; the zeroing guarantee then
  rests on the allocator's virgin-bit invariant.
- `hardened` — adds own-thread interior-pointer and layout-consistency
  guards, and aborts on more kinds of Small free-list corruption than
  `production` does (see [`SECURITY.md`](SECURITY.md)).
- `bench-internals` — measurement-only counters on hot paths plus additional
  `unsafe` diagnostic hooks; allocation results do not change, but the
  shipped code does.
- `misuse-checks` — compiles the contract checks on free and `realloc` into
  release builds and switches the compact segment prefix off (256 KiB more
  per ordinary small segment).
- `peak-retention` — by default up to 768 MiB more retained memory per process.
- `small-lane-batch` — larger per-class magazines: a heap slot grows by
  35,088 B and a thread can cache up to eight times as many small blocks; a growing
  `realloc` into a class with an empty magazine refills one block.
- `numa-aware` — node-steered reservations; turns off all huge-page requests
  on Linux and about ten other features
  ([list](docs/CONFIGURATION.md#numa-aware)).
- `dense-large-huge`, `large-region` — huge-page advice or shared huge-page
  regions for Large blocks on Linux.
- `windows-64k-pages`, `windows-large-spans`, `windows-large-64k-pages` —
  different Windows page sizes and Large span sizes.
- `medium-classes`, `exact-span-large`, `large-reserved-capacity` — different
  size classes and Large reservation sizes.
- `production-fast` and `production-max` turn several of these on at once. The
  [Features matrix](#features-matrix) describes every feature and its cost.

Check what a build actually ships with
`cargo tree -e features -i sefer-alloc`. `default-features = false` on your own
dependency line does not remove a feature that another crate enables; only a
change in that crate does. Mock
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
