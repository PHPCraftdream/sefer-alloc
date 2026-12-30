# Configuration: every feature and every setting

This is the complete reference for configuring `sefer-alloc`. It assumes you know Rust and Cargo and nothing about
this crate. Measurements are kept short here; each one links to its report.

There are two kinds of switches:

- **Cargo features** choose what is compiled in. Set them in `Cargo.toml`. See [Features](#4-features).
- **Settings** are numbers and modes you pass in code to `SeferAlloc::with_config(...)`. See [Settings](#6-settings-in-code).

Contents: [1. Quick choice](#1-quick-choice) · [2. Words used here](#2-words-used-here) ·
[3. The three bundles](#3-the-three-bundles) · [4. Features](#4-features) ·
[5. What switches what off](#5-what-switches-what-off) · [6. Settings in code](#6-settings-in-code) ·
[7. How much freed memory can stay](#7-how-much-freed-memory-can-stay) ·
[8. Giving memory back](#8-giving-memory-back) · [9. Recipes](#9-recipes) ·
[10. Checking what is in force](#10-checking-what-is-in-force)

---

## 1. Quick choice

```toml
[dependencies]
sefer-alloc = { version = "0.3", features = ["production"] }
```

```rust
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);
```

Without an allocator feature (`sefer-alloc = "0.3"` alone) you get only the handle containers `Region`, `Handle` and
`SyncRegion`; the type `SeferAlloc` does not exist. Enabling a feature does not replace your allocator either: the
`#[global_allocator]` line does.

| Your situation | Feature list | Settings |
|---|---|---|
| A server, a command-line tool, "I do not know yet" | `production` | none |
| Little memory: a container, many small processes | `production` | recipe [small container](#small-container) |
| Speed matters more than memory, and you can measure | `production-fast` | none: several settings switch its parts off, see [section 5](#5-what-switches-what-off) |
| The same, and other threads free your blocks, or buffers grow by doubling (Linux), or many big blocks with large alignment (Windows) | `production-max` | none |
| `unsafe` code or C code may free a wrong pointer | `production` + `misuse-checks`, or `production` + `hardened` | none |
| Only the handle containers, also without `std` | default, or `default-features = false` | none |

Every allocator feature needs a 64-bit target; a 32-bit build stops with a compile error.

---

## 2. Words used here

| Word | Meaning |
|---|---|
| **Heap** | The memory one thread allocates from. Each thread gets its own heap at its first allocation (at most 4096 heaps; further threads share one). A thread that exits empties its heap and leaves it for the next new thread. "Per heap" therefore means "per thread that allocates". |
| **Segment** | A 4 MiB piece of address space taken from the operating system. |
| **Small block** | A request up to about 253 KiB. Many small blocks share one segment. |
| **Large block** | A request above that. It gets its own reservation, called its **span**. A span is the request plus a header, rounded up to whole segments: 260 KiB takes 4 MiB, 4 MiB takes 8 MiB, 10 MB takes 12 MiB. |
| **Resident memory (RSS)** | Memory that really occupies RAM. On Linux and macOS a page counts only after it is written. |
| **Recent peak** | The most memory a heap had in use at one time. After the program shrinks, this value sinks slowly, by about an eighth of the difference per release interval. |
| **Experimental** | Works and is tested, but has a known weakness and may change or go in any minor release. |
| **Commit** | Memory Windows has promised to the process. It counts against the system limit even if it was never written. |
| **Large cache** | Freed Large blocks a heap keeps to serve the next Large request without asking the system. A cached span serves requests from half its size up to its size. |
| **Pool** | Empty small segments a heap keeps for the same purpose. |
| **Huge page** | A 2 MiB page (Linux) instead of 4 KiB. Fewer page faults, but writing one byte can make 2 MiB resident. Windows can use 64 KiB pages in a similar way. |
| **THP mode** | The Linux system setting in `/sys/kernel/mm/transparent_hugepage/enabled`: `madvise` (a program must ask; common default), `always` or `never`. |

---

## 3. The three bundles

A bundle is a Cargo feature that turns on other features. `production-fast` contains `production`, and
`production-max` contains `production-fast`.

| Feature | `production` | `production-fast` | `production-max` | Acts on |
|---|:-:|:-:|:-:|---|
| `alloc-global`, `alloc-xthread`, `alloc-decommit`, `fastbin` | yes | yes | yes | every system |
| `alloc-segment-directory`, `compact-segment-prefix`, `free-lane-own-bank` | yes | yes | yes | every system |
| `large-cache-adaptive` (with `large-cache-extended`), `small-pool-adaptive` | yes | yes | yes | every system |
| `primordial-lazy-commit` | yes | yes | yes | Windows |
| `small-lane-batch`, `peak-retention`, `class-run-records` | no | yes | yes | every system |
| `dense-large-huge`, `large-region` | no | yes | yes | Linux |
| `windows-64k-pages`, `windows-large-spans`, `windows-large-64k-pages` | no | yes | yes | Windows |
| `bounded-ingress-sweep` | no | no | yes | every system |
| `large-realloc-growth-room` | no | no | yes | Linux |
| `aligned-medium-classes` | no | no | yes | Windows |

A bundle feature that does not act on your system changes nothing there. That is true for the bundles, not always for a
feature you add by hand, because it also turns on the features it needs, and those may act: `windows-large-64k-pages` on
Linux turns on `dense-large-huge`, and `large-region` on Windows turns on `peak-retention`.

### `production`

- **What you get:** the general-purpose allocator for long-running programs on every supported system.
- **Price:** each thread keeps freed memory for reuse ([section 7](#7-how-much-freed-memory-can-stay)). Wrong and
  double frees are not detected.
- **Choose it** unless you have measured a reason for another bundle.

### `production-fast`

- **What you get:** `production` plus speedups that cost memory.
- **Price:** up to 768 MiB more freed memory kept per process (`peak-retention`); about 34 KiB more bookkeeping per
  heap and up to eight times as many small blocks cached per thread (`small-lane-batch`); more resident memory for
  blocks that are allocated and only partly written (huge pages on Linux, 64 KiB pages on Windows). On Windows a buffer
  that doubles by `realloc` in fresh memory is about 8 % slower. On Linux, once Large blocks prove to be filled, they live
  in shared areas (`large-region`): `realloc` of a block below 32 MiB then always copies, and each area counts with
  256 MiB where address space is limited.
- **One load that can get slower:** handing 1 MiB blocks from thread to thread took 1.13 to 1.74 times as long on Intel
  processors and 0.87 to 0.93 on AMD, with about double the peak memory; measured with `production` plus
  `dense-large-huge` alone ([T711](perf/T711_RESULTS.md)).
- **Measured** against mimalloc on thirty machines per system, one thread: within 10 % of its time or faster in 31 of
  32 cells on Linux and 30 of 32 on Windows ([P668](perf/P668_RESULTS.md)).
- **Do not use** on 64-bit Pentium 4 / Xeon processors of family 15: they stop with an illegal instruction.
- **On macOS** it adds `small-lane-batch`, `peak-retention` and `class-run-records` to `production`; the other parts do
  nothing there. The effect on macOS was not measured.

### `production-max`

- **What you get:** `production-fast` plus three features, each for one kind of load: shorter pauses when other threads
  free your blocks (every system), cheap growth of doubling buffers (Linux), dense packing of big blocks with large
  alignment (Windows).
- **Price:** everything `production-fast` costs. In a program whose threads free each other's blocks in large numbers,
  the allocations that take such blocks back are 1.3 to 2.7 % slower in total, and a thread exits more slowly (19.4 ms
  instead of 2.1 ms on Linux after 256 MiB, [T721](perf/T721_RESULTS.md)). Large blocks written after a doubling buffer
  took 7 % longer in one test.
- **Measured** against `production-fast` on forty machines per system: averaged over the machines, none of the ordinary
  test programs is slower by more than 1 % ([T717](perf/T717_RESULTS.md)). The prices above come from tests made to
  provoke them.
- **On macOS** it adds only `bounded-ingress-sweep` to `production-fast`; not measured there.
- **Choose it** if you accept `production-fast` and have one of the three loads.

### Leaving something out of `production`

Cargo features only add, so you cannot subtract one from a bundle. List the features yourself instead. The whole of
`production` is:

```toml
features = [
  "alloc-global", "alloc-xthread", "alloc-decommit", "fastbin", "alloc-segment-directory",
  "primordial-lazy-commit", "large-cache-adaptive", "small-pool-adaptive",
  "compact-segment-prefix", "free-lane-own-bank",
]
```

These names turn on `std`, `alloc-core` and `large-cache-extended` by themselves. Some also turn on others of the list:
as long as `large-cache-adaptive` or `small-pool-adaptive` is there, leaving out `alloc-decommit` changes nothing. After an
edit, look at the result with `cargo tree -e features -i sefer-alloc`.

### Adding one feature to a bundle

You can add single features, also ones from a larger bundle: `features = ["production", "windows-large-spans"]`. Every
combination compiles. The bundles are what the project tests most, so test your own combination on your own load.

### Features of your dependencies count too

Your program gets one copy of `sefer-alloc` 0.3 with all features that you and your dependencies ask for together. (Build
scripts and dependencies for other systems may be counted separately; see "features" in the Cargo book.) If a dependency
enables `sefer-alloc/hardened`, your program gets `hardened`. `default-features = false` in your own
`Cargo.toml` does not undo that; only changing the dependency does. See what you really get with
`cargo tree -e features -i sefer-alloc`.

**If you write a library:** do not enable allocator features and do not declare a `#[global_allocator]`. Both decisions
belong to the application.

---

## 4. Features

Each entry has the same lines. **In** says which bundles contain the feature; "none" means you must name it yourself.
"Every system" means Linux, Windows and macOS on 64-bit processors.

### 4.1 The base

#### `std` (and `default`)

- **Does:** lets the crate use the standard library and adds `SyncRegion`, the thread-safe handle container.
  `default` contains only `std`.
- **In:** on by default. **Acts on:** every target, 32-bit included.
- **Turn off** (`default-features = false`) only for the plain handle containers in a `no_std` program that has
  `alloc`. The allocator needs `std`: any allocator feature turns it on again.

#### `alloc-core`

- **Does:** compiles the low-level single-thread allocator `AllocCore`, which you call directly. It does not touch your
  program's normal allocations.
- **In:** every bundle. **Acts on:** every system.
- **Use it alone** only to build your own allocator on top. Public methods: `new`, `new_with_config`, `alloc`,
  `alloc_zeroed`, `dealloc`, `realloc`.

#### `alloc-xthread`

- **Does:** lets one thread free a block that another thread allocated; the block goes back to its owner.
- **In:** every bundle; `alloc-global` always turns it on, so you never need to name it.
- **Price:** a thread that frees blocks of other threads keeps a lookup cache, at most about 9.3 MiB
  (setting [`route_pin_cache_slots`](#route_pin_cache_slots)).

#### `alloc-global`

- **Does:** adds the type `SeferAlloc` for `#[global_allocator]`.
- **In:** every bundle. **Acts on:** every system.
- **Alone, without `alloc-decommit`,** emptied small segments are never reused, so a program that keeps growing and
  shrinking its small blocks ends at 4096 segments per heap (16 GiB) with failed allocations. Use `production`.

#### `alloc-decommit`

- **Does:** gives emptied memory back to the system or keeps it for reuse, and adds the settings type
  `LargeCacheConfig`. Everything in [section 6](#6-settings-in-code) needs it.
- **In:** every bundle. **Acts on:** every system.
- **Price:** freed memory is kept for reuse, see [section 7](#7-how-much-freed-memory-can-stay).

#### `fastbin`

- **Does:** each thread keeps a short list of freed small blocks per size and serves the next request from it. This is
  the main speedup for small blocks.
- **In:** every bundle. **Acts on:** every system.
- **Price:** up to 16 blocks per size and thread, plus parked lists of about 236 KiB and, by default, up to 1 MiB more
  (setting [`depot_budget_bytes`](#depot_budget_bytes)).

#### `free-lane-own-bank`

- **Does:** a shorter path for freeing a small block on the thread that allocated it. Up to about 11 % less time in the
  measured programs; memory unchanged ([P676](perf/P676_OWN_BANK_PRODUCTION.md)).
- **In:** every bundle. **Acts on:** every system. **Off under:** `hardened`.

#### `alloc-segment-directory`

- **Does:** an index of which segments have free blocks of which size, so a heap with many segments finds one without
  looking at all of them.
- **In:** every bundle. **Acts on:** every system. **Price:** a small table, created when first needed.

#### `compact-segment-prefix`

- **Does:** saves 256 KiB of bookkeeping in every 4 MiB small segment.
- **In:** every bundle. **Acts on:** every system, in release builds.
- **Off under:** `misuse-checks`, `hardened` and debug builds, because those need the saved table for their checks.

#### `primordial-lazy-commit`

- **Does:** on Windows the first segment of each heap is committed as it is used instead of all at once, so a thread
  that allocates little costs about 5 times less commit.
- **In:** every bundle. **Acts on:** Windows. **Off under:** `numa-aware`.

### 4.2 Keeping freed memory for reuse

#### `large-cache-extended`

- **Does:** raises the number of spans in the Large cache from 8 to 40 per heap.
- **In:** every bundle, through `large-cache-adaptive`, which raises the number further, to 256. **Acts on:** every
  system.
- **Alone** (without `large-cache-adaptive`) it also gives the cache a default limit of 256 MiB per heap.

#### `large-cache-adaptive`

- **Does:** the heap notices when it gave a span back and needed it again soon after, and then keeps more: up to 256
  spans, and up to its recent peak of Large blocks in use. When the need stops, it goes back down.
- **In:** every bundle. **Acts on:** every system.
- **Price:** more freed memory kept, see [section 7](#7-how-much-freed-memory-can-stay). Bound it with
  [`budget_bytes`](#budget_bytes).
- **Want the fixed 8 spans?** Leave out this feature and `large-cache-extended`
  ([how](#leaving-something-out-of-production)).

#### `large-cache-idle-release`

- **Does:** adds another way to shrink the Large cache, chosen in code with `.release_after_idle()`. It replaces the
  gradual release: after a pause of at least one [`decay_interval_ms`](#decay_interval_ms), the next Large allocation or
  free gives one cached span back, even below `headroom_bytes`.
- **In:** none. **Acts on:** every system.
- **Has no effect together with** `large-cache-adaptive`, that is with every bundle, or with `numa-aware`: the setting is
  accepted and the normal mode stays. To use it, write your own feature list without `large-cache-adaptive`.
- **Does not** act while the program is completely idle; no background thread exists for it.
- **Price:** the first 8 MiB allocation after a pause took 0.6 to 1.0 ms instead of 0.13 ms
  ([P422](perf/P422_IDLE_RELEASE_RESULTS.md)). If you know when a pause starts,
  [`trim_current_thread()`](#8-giving-memory-back) is simpler and works with every bundle.

#### `small-pool-adaptive`

- **Does:** the number of empty small segments a heap keeps follows its use: at least 1, up to 64 (256 MiB), as many as
  it recently had in use.
- **In:** every bundle. **Acts on:** every system. **Bound it with**
  [`adaptive_pool_segments`](#adaptive_pool_segments-and-adaptive_pool_byte_cap).

#### `peak-retention`

- **Does:** all heaps together may keep up to 768 MiB more freed memory than the limits above, each heap up to its own
  recent peak. The heaps draw from this one amount in the order in which they need it. A program that frees and
  allocates its peak again does not pay for new memory each time.
- **In:** `production-fast`, `production-max`. **Acts on:** every system.
- **Price:** that memory. An idle thread keeps its share until it exits or trims.
- **Limit:** setting [`peak_retention_bytes`](#peak_retention_bytes).
- **Off when** you set `budget_bytes`, any pool setting, a `headroom_bytes` below 256 MiB, or `Release`.

### 4.3 Small blocks: speed and memory

#### `small-lane-batch`

- **Does:** each thread keeps 128 (up to 144 bytes) or 64 (up to 1024 bytes) freed blocks per size instead of 16, moves
  them in larger groups and loads the next block into the processor cache early. Larger blocks keep 16.
- **In:** `production-fast`, `production-max`. **Acts on:** every system. **Off under:** `hardened`.
- **Price:** about 34 KiB per heap and up to eight times as many cached small blocks. One corruption check is weaker:
  a build stops the process when it recognises a damaged link between free blocks (what each build recognises is in the
  part about `hardened`), and with this feature a write after free that adds 1 to 7 to the first word of a block is not
  recognised. 64-bit processors of the Pentium 4
  family stop with an illegal instruction.

#### `class-run-records`

- **Does:** notes the size of small blocks below 1 KiB once per group of neighbours instead of once per block. A program
  that grows to 1 GiB of small blocks took 64 MiB (about 5 %) less peak memory and 3 % less time
  ([P647](perf/P647_CLASS_RUN_RECORDS_GATE_RESULTS.md)).
- **In:** `production-fast`, `production-max`. **Acts on:** every system.
- **Price:** loads that pass blocks between threads were up to 1.6 % slower; segments other threads free into save
  nothing.
- **Together with** `misuse-checks` or `hardened` it works; wrong frees are found just the same.

#### `bounded-ingress-sweep`

- **Does:** when other threads freed many blocks of your thread, your thread takes them back in small portions over many
  allocations instead of all in one. The longest single allocation fell from up to 49 ms to 0.36 ms
  ([T706](perf/T706_RESULTS.md)).
- **In:** `production-max`. **Acts on:** every system; measured on Linux and Windows. **Off under:** `numa-aware`.
- **Price:** the same calls take 1.3 to 2.7 % longer in total, and the rest of the work is done when the thread exits,
  which can take tens of milliseconds. An allocation that is about to fail still does all the work at once.
- **Use it when** other threads free your blocks and one slow allocation hurts.

#### `virgin-zero-skip`

- **Does:** `alloc_zeroed` (`vec![0; n]`, `calloc`) does not write zeros into a small block that was never used before,
  because the system delivers such memory already zeroed. Reused blocks are still zeroed.
- **In:** none. **Acts on:** every system.
- **Use it when** your program allocates many zeroed small buffers and writes only part of them, or writes them much
  later. In other programs no gain was found. Memory that went back to the system and was taken again counts as new:
  it is a new mapping, which every system delivers zeroed.
- **Large blocks** do not need it: a new Large block is never zeroed a second time in any build.
- **Price:** the guarantee "this memory is zero" then rests on the allocator's own record of unused blocks.

#### `small-segment-lazy-commit`

- **Does:** on Windows all small segments are committed as they are used, not only the first one of a heap.
- **In:** none. **Acts on:** Windows. **Off under:** `numa-aware`. It switches `windows-64k-pages` off, but not
  `windows-large-64k-pages`.
- **Price:** 50 to 75 times as many system calls when a heap repeatedly empties and refills segments.
- **Use it when** commit is scarce and heaps do not shrink and grow all the time.

### 4.4 Large blocks

#### `dense-large-huge`

- **Does:** on Linux requests of 8 MiB and more always get huge pages, filled or not (see
  [`huge_page_mode`](#huge_page_mode)). This feature adds the smaller Large blocks, if they are worth it: it watches
  whether your Large blocks are really filled. After two blocks with at least half of their pages written, new Large
  blocks of any size get huge pages. When more than half of the last eight checked blocks were not filled, the smaller
  blocks go back to 4 KiB pages. The request covers the block's whole span, so a 300 KiB block, whose span is 4 MiB, can
  get a huge page too.
- **In:** `production-fast`, `production-max`. **Acts on:** Linux with THP mode `madvise` and 4 KiB pages. On Windows it
  does nothing by itself; `windows-large-64k-pages` uses the same detector.
- **Gain:** filling Large blocks took 0.43 of the time ([P650](perf/P650_DENSE_GATE_RESULTS.md)).
- **Price:** up to 2 MiB more resident memory per Large block, and see the slower load under
  [`production-fast`](#production-fast).
- **Off under:** `numa-aware`, any [`huge_page_*` setting of Large blocks](#5-what-switches-what-off).

#### `large-region`

- **Does:** once blocks prove to be filled (the same detector), Large blocks up to 32 MiB are placed side by side in
  shared 256 MiB areas with huge pages instead of one mapping each.
- **In:** `production-fast`, `production-max`. **Acts on:** 64-bit Linux with 4 KiB pages. It turns on
  `dense-large-huge` and `peak-retention`.
- **Gain:** filling Large blocks took 0.89 of the time of `production-fast` without it
  ([P654](perf/P654_T3_RESULTS.md)).
- **Price:** `realloc` of such a block always copies, so a growing buffer below 32 MiB copies at each step once the
  heap has switched to shared areas. Where address space is limited or counted (`ulimit -v`, strict
  overcommit), each area counts with its full 256 MiB.
- **Off under:** `hardened`, `numa-aware`; in its default mode also by the settings listed in
  [section 5](#5-what-switches-what-off). Setting: [`large_region`](#67-large_region).

#### `large-realloc-growth-room`

- **Does:** when a growing buffer is moved to a Large block, address space for its next doubling is reserved with it, so
  the next step grows in place instead of copying. After that step the buffer moves once more and gets new room, so
  about every second step is free.
- **In:** `production-max`. **Acts on:** Linux.
- **Gain:** a buffer doubling to 4 MiB took 0.02 (memory reused) to 0.16 (fresh memory) of the time
  ([T716](perf/T716_RESULTS.md)). Buffers filled completely and growing to 16 MiB took 0.82 of the time
  ([T724](perf/T724_RESULTS.md)).
- **Price:** a buffer that got such room and stops growing holds more address space than its span: room for twice the
  requested size, in whole segments, so 8 MiB instead of 4 MiB for a 2 MiB buffer. It is not RAM. It stays reserved in
  the Large cache too. A buffer placed in a cached block or in a shared area gets no new room. Large blocks written
  after such buffers took 7 % longer in one test ([T724](perf/T724_RESULTS.md)).
- **Off under:** `numa-aware`, `large-reserved-capacity`, and any `huge_page_*` value of Large blocks that differs from
  the default; also after any call of `set_huge_page_policy`. In `production-max` it works next to `dense-large-huge` and
  `large-region`, and the gain was measured there; only a heap that has switched to the shared areas of `large-region`
  copies buffers below 32 MiB instead. You can add it to `production` alone.

#### `windows-large-spans`

- **Does:** on Windows a Large span is rounded up by at most an eighth (or 64 KiB, if that is more) instead of to whole
  4 MiB: 260 KiB takes 320 KiB, 3 MiB takes 3.25 MiB. A buffer moved by `realloc` gets, and commits, room for twice its
  size, but not more than the 4 MiB rounding would give.
- **In:** `production-fast`, `production-max`. **Acts on:** Windows. **No effect with** `exact-span-large`.
- **Gain:** much less commit. **Price:** a buffer that doubles in fresh memory is 8 to 9 % slower
  ([P652](perf/P652_WINDOWS_LARGE_SPANS_RESULTS.md)).

#### `windows-64k-pages`

- **Does:** on Windows new small segments use 64 KiB pages from the 33rd segment of the process on (after 128 MiB), so
  growing takes fewer page faults: 0.58 to 0.86 of the time ([P653](perf/P653_WINDOWS_PAIRS_RESULTS.md)).
- **In:** `production-fast`, `production-max`. **Acts on:** 64-bit Windows 10 version 1803 or newer.
- **Price:** writing one byte makes 64 KiB resident instead of 4 KiB; blocks that are filled completely cost almost
  nothing more. Commit does not change.
- **Off under:** `numa-aware`, `small-segment-lazy-commit`. Setting:
  [`windows_64k_pages_after_segments`](#windows_64k_pages_after_segments).

#### `windows-large-64k-pages`

- **Does:** the same for Large blocks, once they prove to be filled (the detector of `dense-large-huge`). It turns on
  `windows-64k-pages` and `dense-large-huge`.
- **In:** `production-fast`, `production-max`. **Acts on:** 64-bit Windows 10 version 1803 or newer.
- **Gain:** filling Large blocks took 0.75 of mimalloc's time together with `windows-large-spans`, and 0.85 without it
  ([P663](perf/P663_RESULTS.md)).
- **Price:** a block written sparsely can hold up to 16 times the resident memory.
- **Off under:** `numa-aware`, `large-reserved-capacity`, any `huge_page_*` setting of Large blocks (also on Windows,
  also `Off`), and `windows_64k_pages_after_segments(0)`. With `exact-span-large` it acts only on the few spans that
  happen to be a multiple of 64 KiB.

#### `medium-classes`

- **Does:** requests from 253 KiB to 1 MiB become small blocks. They are rounded up to 256, 320, 384, 512, 768 KiB or
  1 MiB, and 3 to 15 of them share one segment. Without it each takes at least 4 MiB of address space. Everything said
  about Large blocks (Large cache, `budget_bytes`, huge pages for Large blocks) then no longer applies to them.
- **In:** none. **Acts on:** every system.
- **Gain** against `production`, 16 such blocks in use at once: allocating about 31 times and freeing about 211 times
  faster. A heap can also hold many more of them, see [limits](#limits-worth-knowing).
- **Price:** growing such a block with `realloc` copies it and was about 2100 times slower than growing a Large block in
  place: about 82 µs per call. Rule of thumb from that test: worthwhile if a block is resized at most about
  ten times in its life, not if it grows step by step
  ([R22-18](perf/R22_18_MEDIUM_CLASSES_FATE_DECISION.md)).
- **Use it for** many buffers of 256 KiB to 1 MiB that keep their size.

#### `aligned-medium-classes`

- **Does:** the same as `medium-classes`, with all its consequences, but only for requests of 253 KiB to 1 MiB that ask for an alignment above 16 bytes, for
  example 64 KiB. Other requests are untouched. Allocating, writing and freeing such blocks took 0.48 of the time of
  `production-fast` ([T712](perf/T712_RESULTS.md)).
- **In:** `production-max`. **Acts on:** Windows (on Linux it was slower, so it does nothing there).
- **Price:** `realloc` of these blocks copies, as with `medium-classes`.
- **With `medium-classes`** the wider feature wins.

#### `exact-span-large` (experimental)

- **Does:** a Large span is rounded to whole pages instead of whole 4 MiB: 260 KiB takes about 264 KiB.
- **In:** none; it needs `alloc-global` or a bundle next to it. **Acts on:** every system. It switches off
  `windows-large-spans` and, for nearly all sizes, `windows-large-64k-pages`.
- **Price:** no spare room at the end of a block, so growing with `realloc` moves it more often: a doubling buffer took
  about twice the instructions ([R13-6](perf/R13_6_EXACT_SPAN_RESERVED_CAPACITY_PRODUCTION_GATE.md)).
- **Use it for** many live Large blocks just above 253 KiB that do not grow. It does not raise the limit of 4095.

#### `large-reserved-capacity` (experimental)

- **Does:** repairs part of that price: a Large block reserves four times its address space (64 MiB in all at most) and grows
  into it without moving. It turns on `exact-span-large`.
- **In:** none. **Acts on:** every system. The reserve costs no RAM until it is written; on Windows it costs no commit
  either, on Linux with strict overcommit it counts in full. Blocks of 64 MiB and more get no reserve. **Off under:**
  `numa-aware`. It switches off
  `large-realloc-growth-room` and `windows-large-64k-pages`.
- **On Linux** use `large-realloc-growth-room` instead.

### 4.5 Finding mistakes, statistics, several sockets

#### `misuse-checks`

- **Does:** detects wrong frees: the same block twice, a pointer into the middle of a block, a pointer that is not from
  this allocator, a small block freed or resized with the size of another block size group.
- **What happens on a hit with this feature:** the call does nothing and is counted
  (`stats().rejected_frees` for the thread's own blocks, `stats().foreign_or_unroutable_frees` for others). The program
  goes on, in release and in debug builds.
- **Without this feature** it depends on the build. A **release** build runs none of these checks, and a wrong free is
  undefined behaviour, as Rust's `GlobalAlloc` contract says. A **debug** build (`cargo build`, `cargo test` without
  `--release`) runs them and stops the process with a message, so such a mistake shows up during development.
- **In:** none; `hardened` contains it. **Acts on:** every system.
- **Not caught:** a second free after the address was handed out again; two threads freeing the same block at the same
  moment; a wrong size within the same size group; the size passed for a Large block.
- **Price:** 256 KiB more per small segment and some time per free.
- **Not needed** for safe Rust code: it cannot make such a call.

#### `hardened`

- **Does:** everything in `misuse-checks`; additionally computes for every free on the block's own thread that the
  address is the start of a block, instead of relying on the bookkeeping alone; and stops the process with a message on
  standard error when a list of free blocks is found damaged.
- **In:** none. **Acts on:** every system.
- **Switches off:** the short path of `free-lane-own-bank`, all of `small-lane-batch`, `large-region` and
  `compact-segment-prefix`. Everything else in the bundles keeps working.
- **Price:** the lost speedups and 256 KiB more per small segment.
- **Damaged lists without this feature:** a build without `hardened` stops when a link that it follows points outside
  the used part of the segment or between two 16-byte steps. With `small-lane-batch` (in `production-fast` and
  `production-max`) links of blocks freed in groups are checked less: damage that adds 1 to 7 to a link is not noticed,
  because the lowest bits of such a link carry a count. `hardened` also recognises links that look possible but lead to
  a wrong place, and loops.
- **`misuse-checks` or `hardened`?** The first ignores and counts a bad free; the second also stops the process on
  damage. Both are aids for finding bugs, not a guarantee that every bad free is harmless.

#### `alloc-stats`

- **Does:** makes two counters in the statistics work: `tcache_hits` (small blocks served from the thread's own list)
  and `large_cache_hits`. All other counters work without it.
- **In:** none; add it next to a bundle. **Acts on:** every system. **Price:** one counter update per hit.

#### `numa-aware`

- **Does:** on a machine with several processor sockets, asks the system for memory close to the processor the thread
  runs on, and prefers such segments.
- **In:** none. **Acts on:** Linux and Windows; nothing on macOS.
- **Switches off:** all huge-page requests on Linux, `dense-large-huge`, `large-region`, `windows-64k-pages`,
  `windows-large-64k-pages`, `primordial-lazy-commit`, `small-segment-lazy-commit`, `large-realloc-growth-room`,
  `bounded-ingress-sweep`, the reserve of `large-reserved-capacity` and the mode of `large-cache-idle-release`.
  `SeferAlloc::set_huge_page_policy` returns an error. No message tells you so, and it happens on every system, on macOS
  too.
- **Not verified** on a machine with two sockets, and no speedup was measured
  ([record](NUMA_GATE_2026-12-30_0.3.0_two_socket_waiver.md)). Use it only on such a machine, after measuring with and
  without it.

### 4.6 Containers and unstable interfaces

#### `experimental`

- **Does:** adds three older handle containers for many readers, `LockFreeRegion`, `EpochRegion` and `ShardedRegion`.
  They are deprecated; use `SyncRegion` in new code. It is not an allocator feature: it neither needs nor changes the
  allocator.
- **In:** none. **Needs** `std` and 64-bit atomics.

#### `pinning`

- **Does:** adds `PinnedRunner`, which starts one worker thread per processor core, ties it to that core (crate
  `core_affinity`) and gives it its own part of a `ShardedRegion`. It also turns on `experimental`. `PinnedRunner` itself
  is not marked deprecated, but the container it drives is.
- **In:** none. **Acts on:** every system; where the system refuses to tie a thread to a core, it runs untied.
- **Use it** only if you already use `ShardedRegion`.

#### `batch-api`

- **Does:** adds the `unsafe` methods `SeferAlloc::alloc_batch` and `dealloc_batch`, which allocate or free many blocks
  of one size in one call. It also turns on `experimental`. You need `alloc-global` as well, which every bundle has.

  ```text
  unsafe fn alloc_batch(&self, layout: Layout, out: &mut [*mut u8]) -> usize   // how many entries were filled
  unsafe fn dealloc_batch(&self, layout: Layout, blocks: &[*mut u8])           // null entries are skipped
  ```

  The rules are those of `GlobalAlloc::alloc` and `dealloc` for every single block; only the first `n` entries that
  `alloc_batch` reports are blocks.
- **In:** none. **Acts on:** every system. **No stability promise:** the methods may change or go in any release.
- **Use it** only if you measured a gain in your program; it saves the per-call lookup of the thread's heap.

### 4.7 Not for applications

These exist for the crate's own tests and measurements and may change in any release, patch releases included. None of
them is in a bundle. `--all-features` turns them on together with `numa-aware`, `hardened` and the rest, so never build
or measure an application with `--all-features`.

| Feature | What it is |
|---|---|
| `internals` | Makes private modules and diagnostic methods (`dbg_*`) visible. Allocation does not change. |
| `bench-internals` | More diagnostic methods, some `unsafe`, and counters in the fast paths, so the allocator gets slower. |
| `page-map-diag` | Extra bookkeeping that some tests compare against. |
| `numa-aware-mock` | Marks tests that use a pretended NUMA machine. Alone it pretends nothing (that needs the build flag `--cfg numa_shim_mock`), but it turns on `numa-aware` with everything that switches off. |
| `lazy-commit-fault-injection` | Lets a test make a memory request fail. It turns on `small-segment-lazy-commit`. |

---

## 5. What switches what off

Nothing in this section produces an error or a warning. The settings are explained in [section 6](#6-settings-in-code).

| If you set | these stop working |
|---|---|
| `CachedPayloadDecommit::Release` | `peak-retention`; `large-region` in its default mode |
| `budget_bytes` (any value) | the same two |
| any pool setting: `pool_segments`, `pool_byte_cap`, `adaptive_pool_segments`, `adaptive_pool_byte_cap` | the same two |
| `headroom_bytes` below 256 MiB | the same two |
| `peak_retention_bytes` below 32 MiB (it is rounded down to 0) | the same two |
| any **huge-page setting of Large blocks**: `huge_page_mode`, `huge_page_block_min_bytes`, `huge_page_budget_bytes`, `huge_page_gradient`, `huge_page_extent`, `huge_page_origins`, `huge_page_realloc_min_bytes` — even with the default value, even on Windows | `dense-large-huge`; `large-region` in its default mode; `windows-large-64k-pages`. If a value differs from the default, also `large-realloc-growth-room` |
| `huge_page_mode(Off)` or `huge_page_budget_bytes` above 0 | additionally `large-region` in mode `Always` |
| a call of `SeferAlloc::set_huge_page_policy`, whatever the values | for blocks reserved afterwards: `dense-large-huge`, `large-region` in its default mode, `windows-large-64k-pages`, `large-realloc-growth-room` |
| `windows_64k_pages_after_segments(0)` | `windows-64k-pages` and also `windows-large-64k-pages` |

The presets contain such settings:

| Preset | contains |
|---|---|
| `LargeCacheConfig::low_memory` | `budget_bytes(0)` and pool settings |
| `LargeCacheConfig::large_dense` | `budget_bytes`, pool settings and huge-page settings |
| `SmallPoolPolicy::Throughput` | pool settings |
| `LargeCachePolicy::Trimmed64MiB`, `LargeCachePolicy::LowHeadroom` | `headroom_bytes` below 256 MiB |

**Not** in the list, so safe with every bundle: `huge_page_after_segments`, `primordial_huge_page`,
`depot_budget_bytes`, `route_pin_cache_slots`, `decay_interval_ms`, `decay_rate_percent`, `headroom_bytes` of 256 MiB and
more, `peak_retention_bytes` of 32 MiB and more, and the settings of `large_region`.

Features that switch off other features:

| Feature | switches off |
|---|---|
| `hardened` | the short path of `free-lane-own-bank`, `small-lane-batch`, `large-region`, `compact-segment-prefix` |
| `misuse-checks` | `compact-segment-prefix` |
| `numa-aware` | the list under [`numa-aware`](#numa-aware) |
| `large-cache-adaptive` (every bundle) | the mode of `large-cache-idle-release` |
| `small-segment-lazy-commit` | `windows-64k-pages` |
| `exact-span-large` | `windows-large-spans`, for nearly all sizes `windows-large-64k-pages` |
| `large-reserved-capacity` | `large-realloc-growth-room`, `windows-large-64k-pages` |
| `medium-classes` | `aligned-medium-classes` (it covers the same requests) |

System settings: with THP mode `never` no huge-page request has any effect, and `dense-large-huge` and `large-region`
stay off. With `always` the kernel uses huge pages without being asked: `dense-large-huge` and `large-region` stay off
too, requests add nothing, and only `huge_page_mode(Off)` still changes something: it asks the kernel not to use huge pages
for new Large blocks. Small segments then get huge pages whatever you set.

---

## 6. Settings in code

```rust
use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, SeferAlloc, SmallSegmentPoolConfig};

const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    .budget_bytes(64 << 20)
    .headroom_bytes(32 << 20)
    .pool(SmallSegmentPoolConfig::new().adaptive_pool_segments(8));

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);
```

- All settings are methods of `LargeCacheConfig`, also those that have nothing to do with the Large cache. Only the four
  pool settings belong to `SmallSegmentPoolConfig`, and those of section 6.7 to `LargeRegionConfig`.
- All settings need `alloc-decommit`, which every bundle has. A setting that needs one more feature says so.
- All methods are `const`, so a `static` like the one above has its values from the moment the program is compiled. The
  allocator reads no environment variables. The one exception is [`set_huge_page_policy`](#changing-them-while-the-program-runs).
- No value is rejected and none panics: out-of-range values are rounded or limited as described. Where no range is
  given, every number is allowed.
- **Scope.** *Per heap* settings belong to the heap of a thread. *Per process* settings exist once.
  `peak_retention_bytes` is in between: all heaps share one count of memory, but each heap compares it with its own limit.
- **When a setting is read.** Settings go to a heap when a thread allocates for the first time. A thread that already has a
  heap keeps it, whatever static it uses later.
- **If two configurations disagree.** With one `#[global_allocator]` this cannot happen. With several `SeferAlloc`
  statics in one program, a per-heap setting is fixed for a heap by the static that created that heap, also when a later
  thread takes the heap over; a per-process setting is fixed by the first static used in the process, its defaults
  included (exception: the seven huge-page settings of Large blocks are fixed by the first static that sets one of
  them). A different later value is ignored. It is counted only at the moment a thread gets its heap, new or taken over
  from an exited thread: `stats().config_conflicts` per heap, `stats().process_config_conflicts` per process,
  `stats().thp_tuple_conflicts` for the huge-page settings of Large blocks, and `GLOBAL.fallback_config_conflicts()` for
  the shared reserve heap. **Zeros do not prove that every static got its settings:** a thread that already has a heap
  ignores the second static without counting. None of this is a memory safety problem, but a limit you rely on may not
  be in force: give all statics the same configuration.

### 6.1 Overview

| Setting | Default | Scope | Needs, besides `alloc-decommit` |
|---|---|---|---|
| [`CachedPayloadDecommit`](#cachedpayloaddecommit-keep-or-release) | none, you must choose | heap | |
| [`budget_bytes`](#budget_bytes) | no limit | heap | |
| [`headroom_bytes`](#headroom_bytes) | 256 MiB | heap | |
| [`decay_interval_ms`](#decay_interval_ms) | 1000 ms | heap | |
| [`decay_rate_percent`](#decay_rate_percent) | 10 % | heap | |
| [`mode`, `release_after_idle`](#mode-and-release_after_idle) | `Lazy` | heap | `large-cache-idle-release` |
| [`pool_segments`, `pool_byte_cap`](#pool_segments-and-pool_byte_cap) | not set (see there) | heap | |
| [`adaptive_pool_segments`, `adaptive_pool_byte_cap`](#adaptive_pool_segments-and-adaptive_pool_byte_cap) | 64 segments, 256 MiB | heap | `small-pool-adaptive` |
| [`peak_retention_bytes`](#peak_retention_bytes) | 768 MiB | one count for the process, limit per heap | `peak-retention` |
| [`depot_budget_bytes`](#depot_budget_bytes) | 1 MiB | heap | `fastbin` |
| [`route_pin_cache_slots`](#route_pin_cache_slots) | 32 | process | `alloc-xthread` |
| [`huge_page_after_segments`](#huge_page_after_segments) | 1 | process | Linux |
| [`primordial_huge_page`](#primordial_huge_page) | `false` | process | Linux |
| [`windows_64k_pages_after_segments`](#windows_64k_pages_after_segments) | 33 | process | `windows-64k-pages`, Windows |
| [`huge_page_mode`](#huge_page_mode) and six more | `Always` on Linux | process | Linux |
| [`large_region`](#67-large_region) | `Auto` | heap | `large-region`, Linux |

### 6.2 The Large cache

#### `CachedPayloadDecommit`: `Keep` or `Release`

The required argument of every constructor. It decides what happens to the pages of a freed Large block that is put into
the Large cache.

| | `Keep` | `Release` |
|---|---|---|
| Memory of a cached block | stays resident / committed | goes back to the system at once; only the address range stays reserved |
| Next use of the block | fast, no page faults | Linux: page faults again; Windows: one more system call and page faults |
| Choose it when | speed matters, or you do not know | memory matters more than the speed of Large blocks |

- On macOS and the BSDs `Release` gives no memory back; there it only has the side effect named below.
- Without `alloc-decommit` there is no Large cache; the argument is still required and has no effect.
- **Also changes:** `Release` switches off `peak-retention` (on every system) and the default mode of `large-region`.

#### `budget_bytes`

The most bytes of freed Large blocks one heap may cache. This is the only hard limit of the Large cache.

- **Default:** no limit. (Exception: 256 MiB in a build with `large-cache-extended` but without
  `large-cache-adaptive`; no bundle is built like that.)
- **`0`:** cache nothing; every freed Large block goes straight back to the system.
- **Counts** whole spans, not requested sizes: a 10 MB block counts 12 MiB. A block larger than the budget is never
  cached.
- **Does not count** address space reserved behind a span for growth (`large-realloc-growth-room`,
  `large-reserved-capacity`): it stays reserved with the cached block. With one of these two features, `production-max`
  included, plan for up to about twice the budget under `ulimit -v`.
- **Total** for the process: this value times the number of threads that use Large blocks.
- **Lower:** less memory, more system calls and page faults when blocks are allocated again. **Higher:** the reverse.
- **Also changes:** any value switches off `peak-retention` and the default mode of `large-region`.

#### `headroom_bytes`

How much of the Large cache the gradual release leaves alone. It is **not** a limit: right after a burst the cache can
hold more, and only later Large calls bring it down to this level.

- **Default:** 256 MiB per heap. **`0`:** everything may be released.
- With `large-cache-adaptive` (every bundle) the level can rise above this value when the heap has learned that it needs
  more, at most to its recent peak of Large blocks in use.
- **Lower:** less memory stays after a burst; the next burst is slower. **Higher:** the reverse.
- **Also changes:** a value below 256 MiB switches off `peak-retention` and the default mode of `large-region`.
- Keep it below `budget_bytes`; otherwise the budget alone decides.

#### `decay_interval_ms`

How often one release step becomes due.

- **Default:** 1000 ms.
- Steps are not run by a timer. They run inside Large allocations and frees of the same thread, and only while the cache
  is above its level. To stay cheap the clock is read only at every 64th such call. So a thread that makes only a few Large
  calls after a burst gives back little or nothing: use [`trim_current_thread()`](#8-giving-memory-back) there.
- How much one check gives back: the share [`decay_rate_percent`](#decay_rate_percent) of the excess for each interval
  that has passed, at most 8 intervals. The work is spread out: one call stops after about 16 MiB (a single larger span
  goes back whole), and the next Large calls do the rest.
- **`0`:** no clock at all; every single Large allocation and free runs one step. That is the way to shrink the cache in a
  thread that makes few Large calls.
- The same interval paces the pool: at most one empty small segment is given back per interval.
- **Lower:** memory goes back sooner, more page faults. **Higher:** the reverse.

#### `decay_rate_percent`

The share of the excess (cache size minus its level) one step gives back.

- **Default:** 10. **Range:** 1 to 100; other values are moved into it. 100 gives back all excess in one step.
- With `large-cache-adaptive` a step gives back at least 75 % if the last interval was quiet: nothing was missing, and
  the memory kept above `headroom_bytes` served less than an eighth of its size.

#### `mode` and `release_after_idle`

`LargeCacheMode::Lazy` (default) is the gradual release described above. `LargeCacheMode::IdleRelease`, chosen with
`.release_after_idle()`, belongs to the feature [`large-cache-idle-release`](#large-cache-idle-release) and stays
without effect in every bundle. In that mode `headroom_bytes` and `decay_rate_percent` do not matter and
`decay_interval_ms(0)` means 1000 ms.

### 6.3 The pool of empty small segments

These four are methods of `SmallSegmentPoolConfig`; pass it with `.pool(...)`. A pooled segment helps only requests of
sizes it already holds free blocks for.

In every bundle the pool moves between a lower and an upper limit:

| | You set nothing | You set |
|---|---|---|
| lower limit (kept even after a release step) | 1 segment | `pool_segments` and `pool_byte_cap` |
| upper limit | 64 segments, 256 MiB | `adaptive_pool_segments` and `adaptive_pool_byte_cap` |

To save memory, set the upper limit. Few programs need the lower one.

#### `adaptive_pool_segments` and `adaptive_pool_byte_cap`

**The upper limit in every bundle.** The pool follows the program: it starts at the lower limit, grows up to the number
of small segments the heap recently had in use, and never beyond this limit.

- **Default:** 64 segments and 256 MiB per heap. The smaller of the two counts (a segment is 4 MiB; a rest below 4 MiB is
  cut off), so raise both together if you want more. At most 4095 segments.
- **`0`:** no pool; every emptied small segment goes straight back to the system.
- **Lower:** less memory, more system calls when a heap shrinks and grows again.
- **Needs** `small-pool-adaptive` (every bundle has it); without it the methods do not exist.

#### `pool_segments` and `pool_byte_cap`

What they mean depends on the build:

| Build | Meaning |
|---|---|
| every bundle (`small-pool-adaptive` on) | the **lower** limit. Not set: 1 segment. It does not limit the pool from above |
| `alloc-decommit` without `small-pool-adaptive` | the fixed size of the pool. Not set: 4 segments (16 MiB) |

- If you set neither, the "not set" value of the table holds. If you set at least one, the smaller of the two counts, and
  the one you left out counts as 4 segments or 16 MiB. So **set both together**:
  `.pool_segments(8)` alone gives `min(8, 16 MiB / 4 MiB)` = 4. In a bundle that raises the lower limit from 1 to 4; in
  the fixed build it changes nothing.
- **`.pool_segments(0)` or `.pool_byte_cap(0)`:** no pool at all, whatever the adaptive limits say.
- If the lower limit is above the upper one: an upper limit you set wins; one you did not set is raised.

**Also changes:** any of these four settings switches off `peak-retention` and the default mode of `large-region`.

#### `peak_retention_bytes`

How much freed memory all heaps together may keep above the limits of the Large cache and the pool, with
`peak-retention`.

- **Default:** 768 MiB. Rounded down to a multiple of 32 MiB; at most 8160 MiB. **`0`** and everything below 32 MiB: off.
- **With several configurations** the largest value decides: the memory held is counted once for the process, but every
  heap checks the count against its own limit. One heap with 32 MiB does not hold back another with 768 MiB. Use the same
  value everywhere.
- **Lower** it if the process has a tight limit; **raise** it if the peak your program frees and allocates again is
  larger. Without the feature it does nothing.

### 6.4 Lists for small blocks and frees from other threads

#### `depot_budget_bytes`

Freed small blocks (up to 1024 bytes) that no longer fit in the thread's own list are parked in ready-made groups. A
fixed amount of about 236 KiB is always available; this setting adds more.

- **Default:** 1 MiB per heap. Rounded down to 256 bytes; at most about 16 MiB. **`0`:** only the fixed amount.
- **Higher:** faster when a thread frees a large number of small blocks and then allocates as many again.
  **Lower:** less memory per thread. A parked block also keeps its segment from being given back.

#### `route_pin_cache_slots`

A thread that frees blocks of other threads remembers in a small table where the last segments belong. This is the number
of places in the table. Segments can collide in it, so it serves about half as many segments as it has places.

- **Default:** 32. Rounded down to 4, 8, 16, 32 or 64; `0` acts as 4.
- Each slot can hold up to about 0.29 MiB, so 32 slots are at most about 9.3 MiB per freeing thread.
- **Higher:** faster for a thread that frees into many segments in mixed order: 32 slots serve about 16 segments,
  64 about 32. Too few slots made such frees 2.5 to 3 times slower.
- **Lower** it only if you have many threads that free little.

### 6.5 Page sizes for small blocks

#### `huge_page_after_segments`

Linux: from which small segment of the process on new segments ask for huge pages.

- **Counts** the small segments of the whole process, without the first one of each heap (that one has
  [its own setting](#primordial_huge_page)).
- **Default:** 1, all of them. **`0`:** never. **`n`:** from the n-th on.
- **`0` or a high value:** less resident memory in programs that use their memory thinly; more page faults while
  growing (about six times as many in a test that grows to 1 GiB).
- Acts with THP mode `madvise`. Not under `numa-aware`. It does not switch off any feature.

#### `primordial_huge_page`

Linux: `true` asks for huge pages for the first segment of every heap too.

- **Default:** `false`. **Use it for** programs that start many short-lived threads which each fill a megabyte or more.
- **Price:** up to about 4 MiB more resident memory per heap, for the life of the process. The gain was not measured
  separately.

#### `windows_64k_pages_after_segments`

Windows, with `windows-64k-pages`: from which small segment of the process on new segments use 64 KiB pages.

- **Default:** 33, so the first 128 MiB keep 4 KiB pages. **`1`:** from the first. **`0`:** never.
- **`0` also** switches off `windows-large-64k-pages`.

### 6.6 Huge pages for Large blocks (Linux)

**Windows users: do not set any of these.** They do nothing for you on Windows, not even `Off`, but each one switches off
`windows-large-64k-pages`.

By default a new Large block of 8 MiB or more asks for huge pages. Seven settings change that. They form one unit: the
first configuration that sets any of them fixes all seven for the process (the others take their defaults), and in the
bundles `production-fast` and `production-max` setting any of them switches off the automatic detection described under
[`dense-large-huge`](#dense-large-huge). **If you use one of those bundles, prefer to set none of them.**

They act on new reservations only, not on blocks from the Large cache; not under `numa-aware`; not for requests with an
alignment of 4 MiB or more; not on Windows or macOS.

#### `huge_page_mode`

- `LargeThpMode::Always` (default on Linux): every new Large block of at least `huge_page_block_min_bytes` asks for huge
  pages.
- `LargeThpMode::Off` (default elsewhere): none does; on Linux the kernel is also asked not to use huge pages for them. If
  the kernel refuses, the allocation still succeeds and nothing reports it.
- `LargeThpMode::Auto`: the allocator measures how fully blocks of each size range are written and asks for a matching
  share of them.
- **`Off` or `Auto`** help programs that allocate Large blocks and write little of them: less resident memory and less
  time. **`Always`** helps programs that fill them.

#### `huge_page_block_min_bytes`

- **Default:** 8 MiB, compared with the requested size. **`0`:** every Large block. Only full 2 MiB pieces of a block get
  huge pages, so blocks below 2 MiB gain nothing.
- **Lower** (for example 2 MiB): filling blocks of 2 to 8 MiB got about 13 % faster, but a program that writes its blocks
  thinly got 17 % slower with 153 MiB more memory ([P415](perf/P415_HUGE_PAGE_SIZE_THRESHOLDS_RESULTS.md)).

#### `huge_page_budget_bytes`

- **Default:** `0`, which here means **unlimited** (the opposite of `budget_bytes(0)`).
- Limits how many bytes of Large blocks may carry a huge-page request at the same time, live and cached ones; a block
  gives its part back when its span goes back to the system. It does not limit resident memory. No finite value was
  measured.

#### `huge_page_extent`

- `ThpExtent::PayloadPrefix` (default): only full 2 MiB pieces of what you asked for.
- `ThpExtent::UsablePrefix`: also the rounding at the end of the span. Faster if blocks are filled, more memory if not.

#### `huge_page_origins`

- `ThpOrigins::Both` (default), `AllocOnly` (only fresh allocations) or `ReallocMoveOnly` (only blocks created when a
  growing buffer moves). Excluded blocks are left entirely to the system.

#### `huge_page_realloc_min_bytes`

- **Default:** not set; then `huge_page_block_min_bytes` applies. **`0`:** every such block.
- A separate minimum for blocks created when a growing buffer moves. With 1 MiB a doubling buffer took about 0.55 of the
  time ([P410](perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md)).

#### `huge_page_gradient`

- Only for `Auto`: how quickly the learned share changes. `LargeThpGradient::CAUTIOUS` (default) drops fast and recovers
  slowly, `EAGER` the reverse, `STEADY` both at the same middle speed. Only the default was measured. Setting it without
  `Auto` changes nothing by itself but still counts as a huge-page setting.

#### Changing them while the program runs

`SeferAlloc::set_huge_page_policy(policy)` replaces all seven values for blocks reserved from now on. Existing and cached
blocks keep their pages. It returns the version number of the policy, or an error under `numa-aware`.

```rust
use sefer_alloc::{HugePagePolicy, LargeThpMode, SeferAlloc};

let policy = HugePagePolicy::from_config(CONFIG).mode(LargeThpMode::Off);
SeferAlloc::set_huge_page_policy(policy).expect("not available with numa-aware");
```

`HugePagePolicy::from_config(CONFIG)` starts from your configuration. `HugePagePolicy::new()` starts from the **built-in
defaults**, so values you do not set are then not those of your configuration. The methods are the settings above without
the prefix `huge_page_`: `mode`, `min_bytes` (for `huge_page_block_min_bytes`), `budget_bytes`, `gradient`, `extent`,
`origins`, and `huge_page_realloc_min_bytes`.

### 6.7 `large_region`

Settings of the feature [`large-region`](#large-region) (Linux):

```rust
use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, LargeRegionConfig, LargeRegionMode};

const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    .large_region(LargeRegionConfig::new().mode(LargeRegionMode::Off));
```

| Method of `LargeRegionConfig` | Default | Meaning |
|---|---|---|
| `mode` | `LargeRegionMode::Auto` | `Auto`: only while Large blocks prove to be filled. `Always`: from the first block; more memory if they are not filled; not measured. `Off`: never |
| `region_bytes` | 256 MiB | size of one shared area; 64 MiB to 1 GiB, rounded down to a power of two |
| `max_bytes` | 4 GiB | most address space of areas per heap; at least one area and at most 64; `0` switches the feature off |
| `max_block_bytes` | 32 MiB | larger blocks get their own mapping; 1 MiB to half an area |
| `idle_bytes` | same as `headroom_bytes`, never more than `budget_bytes` if that is set (this matters for the mode `Always`); with `peak-retention` up to the heap's recent peak, counted against `peak_retention_bytes` | free memory inside the areas that stays resident; `0` gives it back at once |

None of these methods switches another feature off.

### 6.8 Presets

| Preset | What it sets | Use it when |
|---|---|---|
| `LargeCacheConfig::low_memory(choice)` | `budget_bytes(0)`, `pool_segments(0)`, `pool_byte_cap(0)`: Large cache off, pool off. Everything else stays at its default: thread lists, parked groups (1 MiB), huge pages | memory matters most; combine as in the recipe [small container](#small-container) |
| `LargeCacheConfig::large_dense(choice)` | `budget_bytes` and `headroom_bytes` 2 GiB per heap; `huge_page_mode(Always)`, `huge_page_block_min_bytes(256 KiB)`, `huge_page_extent(UsablePrefix)`; pool limits 4 segments (lower) and 32 segments (upper) | Linux with the bundle **`production`**: one or few threads that allocate and fill many Large blocks again and again. Slower and much larger for other programs. With `production-fast` leave it out: it switches off the better mechanisms of that bundle |
| `SeferAlloc::with_profile(profile, choice)` | one or both choices below | you prefer a name to a number |

`Profile::new().small_pool(a).large_cache(b)` has two independent parts:

| Value | Same as |
|---|---|
| `SmallPoolPolicy::Default` | nothing set |
| `SmallPoolPolicy::Throughput` | `pool_segments(8)` and `pool_byte_cap(32 MiB)` |
| `LargeCachePolicy::Default`, `LargeCachePolicy::DiverseTurnover` | nothing set (the second is an old name without an effect) |
| `LargeCachePolicy::Trimmed64MiB` | `headroom_bytes(64 MiB)` |
| `LargeCachePolicy::LowHeadroom` | `headroom_bytes(16 MiB)` |

No profile limits memory: `headroom_bytes` is not a limit.

A setter called after a preset wins over it. A profile becomes a configuration with `for_profile`:

```rust
const CONFIG: LargeCacheConfig =
    LargeCacheConfig::for_profile(Profile::new().large_cache(LargeCachePolicy::Trimmed64MiB), CachedPayloadDecommit::Keep)
        .budget_bytes(128 << 20);
```

---

## 7. How much freed memory can stay

Per heap, that is per thread that allocates, in the bundle `production` with default settings:

| What | At most | Bound it with |
|---|---|---|
| Large cache, right after a burst | the last **8** freed spans, whatever their size; more spans (up to 256) only while all together stay below 256 MiB or, once the heap has learned that it needs more, below its recent peak | `budget_bytes` |
| Large cache, after enough later Large calls | 256 MiB, or the recent peak once learned | `headroom_bytes`, `budget_bytes` |
| Pool of empty small segments | 256 MiB, and not more than the heap recently had in use | `adaptive_pool_segments` |
| The thread's own lists of small blocks, if it uses every size | about 2.3 MiB (2.6 with `small-lane-batch`) | no setting |
| Parked small blocks | about 1.2 MiB | `depot_budget_bytes` |
| Lookup cache of a thread that frees other threads' blocks | about 9.3 MiB | `route_pin_cache_slots` |
| First segment of the heap | up to 4 MiB, also after the thread has exited; the next new thread uses it | number of threads at one time |

`production-fast` and `production-max` add at most 768 MiB for the whole process (`peak_retention_bytes`) and, with
`large-region`, free memory inside the shared areas up to `headroom_bytes` per heap (what goes beyond that, up to the
recent peak, is part of the 768 MiB). `peak_retention_bytes` limits only this extra part, not the rows above.

These are limits, not typical values: a thread never keeps memory it did not use. On Linux and macOS only memory that
was written counts as resident. To plan for a limit, add up:

```text
threads × (budget_bytes + adaptive_pool_segments × 4 MiB + depot_budget_bytes + 3 MiB
           + route_pin_cache_slots × 0.29 MiB + 4 MiB)  +  live data
```

The formula needs `budget_bytes` to be set. Without it put in the larger of 256 MiB, your eight largest Large blocks and
the thread's peak of Large blocks. With `Release` (on Linux and Windows) `budget_bytes` counts as 0: it is only address
space.

**Example.** 32 threads that each now and then free blocks of 10 MB (spans of 12 MiB) under default settings. Each thread
keeps at most the larger of 8 × 12 = 96 MiB and 256 MiB, so the process up to 32 × 256 MiB = 8 GiB; more only if a
thread has more than 256 MiB of such blocks in use at once and learns to keep them. With
`.budget_bytes(16 << 20)` every thread keeps one such span, the process at most 32 × 12 = 384 MiB.

### Limits worth knowing

- One heap can hold at most 4095 segments and Large blocks **together**, whatever their size. The next Large block or
  segment fails, which ends most programs with an out-of-memory abort. A thread that holds thousands of buffers of
  253 KiB to 1 MiB needs `medium-classes` (12 blocks of 320 KiB share a segment, so about 49,000 fit), more threads, or
  smaller buffers. `exact-span-large` and `windows-large-spans` save memory there but do not raise the limit.
- On Windows a Large block commits its whole span at once, with the 4 MiB rounding unless `windows-large-spans` is on.

---

## 8. Giving memory back

**Nothing is given back while the program does nothing.** There is no timer and, by default, no background thread. Ways
to give memory back:

| Way | What it gives back | Notes |
|---|---|---|
| `GLOBAL.trim_current_thread()` (safe, returns nothing; needs `alloc-global`) | everything the calling thread keeps: its lists and parked groups, the pool, the whole Large cache, free shared areas | call it on **each** thread, before it goes idle. The next burst pays page faults again: 25 to 100 ms per GiB on Linux. Not the lookup cache for other threads' blocks. Do not call it in a loop |
| the thread exits | the same, and the lookup cache; not the heap's first segment | |
| the thread keeps working | gradually: Large allocations and frees shrink the Large cache; those and requests that need a new small segment shrink the pool. Ordinary small allocations give nothing back | see [`decay_interval_ms`](#decay_interval_ms) |
| `SeferAlloc::start_maintenance()` | memory in heaps whose thread has exited, when other threads free blocks into them later | see below; never touches the heap of a living thread |
| keep less from the start | | `budget_bytes`, `adaptive_pool_segments`, `Release`, `low_memory` |

**Do I need `start_maintenance()`?** Most programs do not. A thread that exits gives back its freed memory by itself. What
stays are blocks of that thread which other threads still use. When those are freed later, their memory waits until a new
thread takes over the heap or an allocation runs out of memory. Call `SeferAlloc::start_maintenance()` once at the start
of `main` if that is too late for you. It starts one background thread for the rest of the process, which wakes every
10 ms; there is no way to stop it. It returns `Result<(), MaintenanceStartError>`: an error means that the thread could
not be started; a second call returns `Ok(())`. It needs `alloc-global`. Do not call it from `DllMain`, and do not `fork`
afterwards.

---

## 9. Recipes

### Small container

256 MiB limit, a main thread and four workers, `production`:

```rust
use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, SeferAlloc, SmallSegmentPoolConfig};

const POOL: SmallSegmentPoolConfig = SmallSegmentPoolConfig::new().adaptive_pool_segments(2);

const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Release)
    .budget_bytes(16 << 20) // address range only: Release gives the pages back
    .headroom_bytes(8 << 20)
    .pool(POOL) // at most 8 MiB per thread
    .route_pin_cache_slots(8)
    .huge_page_after_segments(0) // Linux: do not ask for huge pages
    .huge_page_mode(sefer_alloc::LargeThpMode::Off);

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);
```

Freed memory kept: 5 × (8 + 2.3 + 1.2 + 2.3 + 4) MiB, about 90 MiB at most; the rest is for live data. On macOS `Release` does
nothing, so add 5 × 16 MiB there or set `budget_bytes(0)`. If the system's THP mode is `always`, small segments get huge
pages in spite of the settings; ask for `madvise` on the host. Even smaller:
`LargeCacheConfig::low_memory(CachedPayloadDecommit::Release).depot_budget_bytes(0)` with the last three settings above.

### Server with many threads

`production`, 32 threads, at most about 1 GiB of freed Large blocks for the process:

```rust
const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    .budget_bytes(32 << 20)
    .headroom_bytes(16 << 20)
    .pool(SmallSegmentPoolConfig::new().adaptive_pool_segments(8)); // 32 MiB per thread
```

Threads that wait for work for a long time call `GLOBAL.trim_current_thread()` before they wait.

### Speed first

`production-fast`, `SeferAlloc::new(CachedPayloadDecommit::Keep)` and **no other setting**. If 768 MiB more memory is too
much, set only `.peak_retention_bytes(n)` with `n` of at least 32 MiB; then nothing else is switched off.

### Windows: the commit size is too large

Many Large blocks of which only a part is written: add `windows-large-spans` to `production`, or take `production-fast` if
you accept its price. 260 KiB then commits 320 KiB instead of 4 MiB.

### Buffers that double, Linux

`production-max`, no huge-page settings. If the same threads also fill many other Large blocks, `large-region` can take the
gain away; then try `production` + `large-realloc-growth-room`, or switch `large-region` off as shown in
[section 6.7](#67-large_region).

### Finding a wrong free

`production` + `misuse-checks`, then look at `GLOBAL.stats().rejected_frees`. Or `production` + `hardened` to stop on
damage.

---

## 10. Checking what is in force

- **What did I compile?** `cargo tree -e features -i sefer-alloc`.
- **What does my configuration mean?** `CONFIG.resolved_budget_bytes()`, `resolved_headroom_bytes()`, `resolved_mode()`
  and the other `resolved_*` methods return the values after rounding, and after other settings and the compiled
  features are taken into account: with `budget_bytes` set, the default mode of `large_region` resolves to `Off`. A
  method of a feature exists only with that feature: `resolved_large_region()` needs `large-region`. They know nothing
  about the machine: `large-region` can still be off because of the system, its page size or THP mode, or `hardened`,
  and no public method shows whether shared areas are in use.
- **What does this thread's heap use?** `GLOBAL.current_retention_limits()` returns the `budget_bytes` in force (`None`:
  no limit) and the lower pool limit, `pool_segments`.
- **What is happening?** `GLOBAL.stats()` returns process-wide counters:

| Field | Meaning |
|---|---|
| `segments_reserved_total` − `segments_released_total` | segments and Large spans the process holds now (the two are read one after the other, so it is approximate while threads run) |
| `tcache_hits`, `large_cache_hits` | need the feature `alloc-stats`, otherwise 0 |
| `rejected_frees` | wrong frees found by `misuse-checks`; should be 0 |
| `foreign_or_unroutable_frees` | frees that matched no block; should be 0 |
| `config_conflicts`, `process_config_conflicts`, `thp_tuple_conflicts` | ignored settings, see [section 6](#6-settings-in-code); should be 0, but 0 is no proof if the program has several statics |

- **How much memory do I really use?** Measure resident memory from outside (`ps`, the container's statistics). Compare
  runs with and without a change on your own load; every number in this document comes from a particular test.

More detail: the [README](../README.md) for the design, limits and speed tables; the linked reports for measurements;
[`INTEGRATION.md`](INTEGRATION.md) for the first installation.
