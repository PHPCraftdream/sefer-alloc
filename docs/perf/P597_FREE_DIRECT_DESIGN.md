# P597 — own-thread Small free without the magazine (`free-direct`): design

**Class:** design only. No code, no `Cargo.toml`, no test and no CI file changes with this document;
nothing was built, run or measured for it. Every number below is either cited from a committed report
(file named next to it) or marked **ESTIMATE** (code reading, no measurement). Paths are relative to the
repository root. Code references are to `main` @ `3c16a95c4` (PR 566, `compact-segment-prefix` in
`production`).

## 0. Summary

1. **What is proposed.** A new opt-in Cargo feature `free-direct` (not in `production`). With it, a
   registry heap frees an own-thread Small block straight into its segment's per-class free list
   (`BinTable` head) instead of the magazine, and allocates Small blocks from those lists (the segment
   "page" model of mimalloc's `page->free`). There is no magazine push and no batched flush on this path.
2. **The one structural change.** Today the free lane proves the block's canonical root (memo,
   `own_cache` or bank), parks the block in the magazine and throws the root away; the flush later
   re-derives it (`canonical_base_of_flush`) and touches two cold header lines per block (OPEN_ITEMS item
   160, P591 update). `free-direct` links the block while that proven root and the segment's header line
   are still warm.
3. **The block body rule (R1-01 / P1-box).** The block being freed is never written in its own `dealloc`
   call. Each class keeps exactly one *pending* block (`block`, `root`); a free parks the current block
   there and links the *previous* pending block. This is the same one-free deferral the shipped R1-01
   swap-top already uses (it evicts `slots[cnt - 1]`, the previous free), with the same strength and the
   same residual (§4.2).
4. **Chosen variant: FD-B** (§3.4): free = pending swap + single-block link through the existing
   `flush_run`; alloc = pending (LIFO-1) → the existing scalar Small path (`AllocCore::alloc_small`:
   current segment's bin → class cursor / directory → carve). FD-A (direct free, magazine kept for alloc
   only — the P335 shape) is kept as a measurement-only arm. FD-C (mimalloc's two lists `free` +
   `local_free` in the second `BinTable` footprint that the layout has reserved since `d759997e2`) is
   deferred.
5. **Expected Ir per free (ESTIMATE, §3.3):** `growmix` −45 to −70; `regrow` −5 to −15; `grow64` −10 to
   +5 (sign not known: the P590 same-segment half-flush already made `grow64`'s flush cheap). The alloc
   side of FD-B is the main unknown.
6. **What it can and cannot do for G1** (standing P590 HEAD vs mi, EPYC 9V74,
   `docs/perf/P590_STANDING_BASE_VS_HEAD_RESULTS.md`): the closest measured precedent, P335, removed the
   magazine on the free side and gained 1–3 % time in `grow64` and `growmix` but lost 19–28 % in `wild`
   and `phase` (`docs/perf/P335_DIRECT_FREE_NO_GO.md`, older base). At best `free-direct` moves `grow64`
   (1.0976 [1.0821; 1.1134]) under 1.10 and narrows `growmix` (1.1158 [1.1011; 1.1308]); it is not
   expected to close `regrow`, `wild` or `phase` on its own. Whether FD-B avoids P335's `wild`/`phase`
   loss is **not known**; §7 measures it before any decision.
7. **Gate before code.** Stage 0 (§6.1) is a measurement-only patch of FD-B and FD-A, as P335 did.
   The feature (§6.2) is built only if Stage 0 shows a cell where FD-B wins.

## 1. Facts checked for this document

| # | Statement given with the task | Checked against | Result |
|---|---|---|---|
| 1 | G1 sefer/mi (EPYC 9V74): grow64 1.0976 [1.0821; 1.1134], growmix 1.1158, regrow 1.1459, wild 1.3022, phase 1.1658 | `P590_STANDING_BASE_VS_HEAD_RESULTS.md`, HEAD table (run `49625283684`) | matches; host `AMD EPYC 9V74`; within-run CIs only |
| 2 | Alloc side at mi level, free not; grow64 `a_dealloc` ~988M vs ~541M Ir | OPEN_ITEMS item 160, update "P590 follow-up, alloc-side refill plumbing" | matches; local Callgrind at scale 1, **not a CI artifact** |
| 3 | growmix `a_dealloc` 162.4 vs 44.6 Ir/call; `flush_class_internal` 708.9 Ir/call | `P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS.md` (run `49584144241`) | matches; that profile is of base `abac984f`, i.e. before `flush_class_at_root` and P591 |
| 4 | growmix flush residual = two cold loads per block: `BinTable` head (base+0x1400) and header `live_count` (base+0x14) | OPEN_ITEMS item 160 (P590/P591 update); `segment_header_layout.rs:23` (`bin_table_off` = 4096 + 1024 = 0x1400, pinned in `layout_asserts.rs:22-41`); `SegmentHeader` is `repr(C)` with `bump`, `owner_state`, `magic`, then `live_count` (`segment_header_impl.rs:284-328`) → offset 20 = 0x14 | matches |
| 5 | Micro-edits of the free path (#472) gave 0.28 and 0.125 Ir/free | `docs/perf/P592_FREE_SIDE_CANDIDATES_NEGATIVE.md` (+#483 package, corrected 2026-12-16 against the raw profiles archived in `docs/perf/p592_callgrind/results/`) | corrected: the committed negative report gives C1 growmix ≈1.121 Ir/free (181,872 × 9 / 1,460,193) and C1 grow64 ≈0.000293 (546 × 9 / 16,777,216); C2 grow64 full-edge bound ≤0.124937 ≈0.125 Ir/free (2,096,088 = 2,095,845 + 243 incoming edges, over 16,777,216 frees; exact fraction 2096088/16777216 = 0.12493658…) and C2 growmix ≤0.111070 (published `free_magazine_full_fast` calls-in total 162,183 over 1,460,193 frees, ceiling of 162183/1460193 = 0.11106956…; all three edges are sourced from the raw profile — 575 `a_dealloc` frame + 143,367 (edge recorded under `lane_bank_chance`; the raw profile shows the chain a_dealloc → lane_second_chance → lane_bank_chance → free_magazine_full_fast; `lane_second_accept` appears only in the uncommitted annotation `incl-growmix-1-sefer.txt`, not derivable from committed data) + 18,241 `lane_second_chance` — = 162,183; only the 143,942 = 575 + 143,367 partial subset is annotation-confirmed, and the annotation is NOT committed, so that annotation-derived statement is not derivable from committed data). The task-given "0.28" was a misread (growmix C1 is ≈1.12, not 0.28); these are counterfactual codegen estimates, no measurement is claimed, and no runner-independence or cache-miss claim attaches to any of them |
| 6 | Rejected levers (#275, FLUSH_N sweep, `flush_magazine_class` merge, P435 bank-first, P419 carve-first, P327 prefetch, flush run sorting, dense per-heap summary array, fresh-carve lane) | CLAUDE.md (`0465c97` FLUSH_N NO-GO, `e530a9f` merge NO-GO), OPEN_ITEMS 160 (P435 NO-GO via #460; "do not begin physical block sorting"), OPEN_ITEMS 164 (carve-first) | the ones listed are confirmed; the rest are taken as given. None is used as a base here |
| 7 | Already in `main`: `flush_class_at_root`, div-free carve, directory summary bits, `canonical_base_of_flush`, inline empty refill fronts, `compact-segment-prefix` in `production` | `alloc_core_small_magazine.rs:526,572`; `find_segment/scan.rs:118,152`; `Cargo.toml:561` | matches |
| 8 | Ghost rule "R1-01: the freed block body is not written; `next` only in older magazine blocks" in `docs/verification/ghost-rules.json` | `ghost-rules.json` (275 rules, 74 scopes) | **no rule with id or text R1-01 exists there.** R1-01 is a review id: the free-side byte budget (`dealloc_own_base.rs:554`) and the 2026-10-19 swap-top fix of card 164 (`docs/correctness-open-items/TRACKED_correctness_residuals.md` item 164), held by the Miri witness `tests/miri_r1_01_cap_frame.rs` (`scripts/miri-matrix.mjs` `r101` rows) and code comments — not by ghost-lint. §4 treats it accordingly |
| 9 | A free without the magazine was tried before | `P335_DIRECT_FREE_NO_GO.md` + `docs/perf/p335/measurement.patch` | yes: `dealloc_at_base` per own small free, magazine kept for alloc; NO-GO as a mode |

## 2. The current path and where the difference to mimalloc sits

### 2.1 Free (own thread, Small)

1. `GlobalAlloc::dealloc` — `src/global/sefer_alloc/global_alloc.rs:122` → `current_for_dealloc()` (`:133`)
   → `HeapCore::dealloc` (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc.rs:160`) →
   `dealloc_fast` (`:170`).
2. Fast lane — `heap_core/free/dealloc_fast.rs:28`: class from the size seed (`:31-38`); memo compare
   (`:39-43`); kind byte of the root (`:53`, header line 0); the push (`:89-99`: `count`, `slots[i]`).
   Memo miss: `lane_second_chance` (`:115`, `own_cache`) → `lane_bank_chance` (`:147`, bank) →
   `lane_miss` (`:232`, the routed chain). Every accepted free ends at the same push in
   `lane_second_accept` (`:212-225`) or `dealloc_own_thread_with_base`
   (`heap_core/free/dealloc_own_base.rs:487`, push `:559-593`).
3. Full magazine (`cnt >= FREE_PARK_CAP[c]`): `free_magazine_full_fast` (`dealloc_own_base.rs:700`) →
   depot park (`free_magazine_park`, `:630`), or the P590 same-segment half-flush at the root
   (`free_magazine_half_at_root` `:731` → `flush_half_at_root` `:803` → `AllocCore::flush_class_at_root`),
   or `free_magazine_full` (`:845`): R1-01 swap-top for `cap < TCACHE_CAP` (`:915-963`, a one-element
   `flush_class_internal` of `slots[cnt - 1]`) or the overflow half-flush of `slots[0..FLUSH_N]`
   (`:988`, `FLUSH_N` = 8, `state/tcache.rs:153`).
4. Flush — `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:445`
   (`flush_class_internal`): per same-segment run a root lookup `canonical_base_of_flush` (`:526`, memo →
   bank → hash), then `flush_run` (`:607`): `bt.head(c)` (`:650`), per block `Node::write_next` (`:720`)
   and the state byte (`:725`), `set_head` once (`:741`), `publish_nonempty` on empty → non-empty
   (`:751`), `sub_live` once (`:758-759`), `dec_live_batch_and_maybe_decommit`
   (`alloc_core_small_pool/alloc_core_small_pool_impl.rs:108`) → `release_or_pool_empty_segment`
   (`:766`).

### 2.2 Alloc and refill (Small)

1. `HeapCore::alloc_with_class` (`heap_core/alloc/hot.rs:197`): magazine pop (`:261-336`); miss →
   `refill_magazine_miss` (`:781`, depot reload) → `refill_magazine_slow` (`:836`): bounded Large probe
   (`:862`), `refill_magazine_slots` (`:895`) → `AllocCore::refill_class_bump_state_internal` →
   `refill_class_bump_impl` (`alloc_core_small_aux/alloc_core_small_refill_impl.rs:164`): drain
   `small_cur`'s bin (`try_drain_freelist_batch`, `alloc_core_small/alloc_core_small_impl.rs:520`),
   class cursor, `find_segment_with_free` (`find_segment/scan.rs:107`, inline trusted-negative front
   `:152`), then `try_carve_batch` (`alloc_core_small_impl.rs:858`).
2. The scalar path that `free-direct` reuses already exists: `AllocCore::alloc_small`
   (`alloc_core_small_impl.rs:110`): `pop_free(small_cur)` (`:367`), `alloc_small_via_discovery`
   (cursor, then directory/scan), `carve_block_with_refill` (`find_segment/scan.rs:63`, a fixed
   `REFILL_BATCH` = 31 extra blocks linked into the bin by `dealloc_small`, `:78-85`). Non-fastbin
   builds reach it through `AllocCore::alloc_with_class` (`hot.rs:395-404`), which is compiled only
   without `fastbin` (`alloc_core/mem/mem_impl.rs:239`).

### 2.3 Ir decomposition (P590 CI profile, scale 0.125, base `abac984f`)

Derived from `P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS.md`; each figure states numerator/denominator.

| Scenario | `a_dealloc` sefer / mi (Ir/call) | `mi_free` (Ir/call) | `free_magazine_full_fast` per free | `a_dealloc` without it (lane + push) | `flush_class_internal` (Ir/call) |
|---|---:|---:|---:|---:|---:|
| grow64 | 77.2 / 31.2 | 22.2 | 33.5 (70352169 / 2097152) | 43.6 (91492724 / 2097152) | 193.5 |
| growmix | 162.4 / 44.6 | 35.5 | 94.0 (17150665 / 182510) | 68.4 (12490495 / 182510) | 708.9 |
| regrow | 79.4 / 42.0 | 33.0 | 32.5 (4462158 / 137109) | 46.8 (6421400 / 137109) | 206.5 |

| Scenario | `a_alloc` sefer / mi (Ir/call) | `refill_magazine_miss` per alloc | `a_alloc` without it (magazine hit path) |
|---|---:|---:|---:|
| grow64 | 113.2 / 64.6 | 79.5 (166683925 / 2097152) | 33.7 |
| growmix | 124.3 / 197.2 | 90.6 (16541456 / 182510) | 33.7 |
| regrow | 102.8 / 170.9 | 69.1 (9470374 / 137109) | 33.7 |

Reading (inferred, not measured):

1. On that base the flush is 33.5 / 94.0 / 32.5 Ir per free; the lane plus push is 43.6 / 68.4 / 46.8,
   against a whole `a_dealloc` of 31.2 / 44.6 / 42.0 for mi. So the lane itself is above mi's entire
   free in all three; `free-direct` does not touch the lane and cannot remove that part.
2. Since that profile, the P590 same-segment half-flush (`grow64`'s shape: all eight in one segment) and
   P591's bank lookup lowered the flush; P591 alone was −3.5 % of `growmix` program Ir at scale 1
   (OPEN_ITEMS 160, local, not CI). A post-fix CI profile does not exist; the remaining flush cost per
   free is therefore not known exactly. The local scale-1 figure 988M vs 541M `a_dealloc` for `grow64`
   (fact 2) puts the post-fix `grow64` free at roughly 58.9 vs 32.2 Ir/free **if** the frees scale
   linearly to 16777216 (= 2097152 × 8) — an assumption.
3. `growmix` is the scattered shape: each block of a flush batch tends to sit in a different segment
   (P218, cited in `P425_SMALL_FREE_PATH_RESEARCH.md` §4), so the batch amortises nothing, pays one root
   lookup per block and two cold header lines per block (fact 4). At free time the lane has already
   proven the root and read header line 0 (kind byte, same line as `live_count`).

### 2.4 What the magazine buys (why P335 lost)

1. `P448_SMALL_FREE_NO_FLUSH_RESULTS.md` (via OPEN_ITEMS 160): in a bounded window without flush,
   `growmix` sefer/mi is 0.651 [0.570, 0.743] — the push itself is cheaper than mi's free; the cost is
   the flush.
2. `WILD1_GAP_DECOMPOSITION.md` §0: the `wild` gap is the free half of the small LIFO bursts (42.5 of
   68.9 ms on Windows; 41.2 of 42.1 ms on Linux), driven by memo misses (88.8 % of lane frees inside
   `wild`). The magazine plus the depot floor (`DEPOT_K` = 8 magazines for the 16–112 B classes,
   `state/depot.rs:20-29`) absorb a burst of up to 16 + 8 × 16 blocks per class without touching a
   segment.
3. P335 replaced only the free side (`dealloc_at_base` per free) and kept the magazine for alloc. Its
   reading of the `wild`/`phase` loss (the direct free writes the cold block body) is labelled there as
   "consistent with the numbers, not a separate measurement". A second candidate mechanism that P335 did
   not separate: with the free side gone, every alloc is served by refills that drain bins of other
   segments (cold blocks), so the free-to-alloc reuse the magazine and depot gave in bursts disappears.
   Which of the two dominates is **not established**; Stage 0 (§6.1) separates them with the FD-A arm.

## 3. Design

### 3.1 Constraints

1. **Block body (card 164 / R1-01).** No write into the body of the block being freed during its own
   `dealloc` call (P1-box: `Box::drop` frame; Miri SB "weakly protected", TB "write forbidden").
2. **Root provenance.** A link must go through the table-derived root, not the user pointer
   (`flush_run` comment `:707-708`: "Link through the stored reservation root"). Storing the root next to
   the pending block removes the second lookup.
3. **`HeapCore` size pin.** `size_of::<HeapCore>() <= 9472` is asserted unconditionally
   (`heap_core/core.rs:271`, `tests/r34_18_heap_core_stack_pressure_pin.rs`); `--all-features` was
   9464 B at #229 (8 B headroom). A per-class table (49 classes × 16 B = 784 B) does not fit in
   `HeapCore`.
4. **Layout pins.** `PerClass` offsets (`state/tcache.rs:340-368`), the `SegmentHeader` and metadata
   offsets (`layout_asserts.rs`) and `Depot::mags` at offset 0 (`state/depot.rs:95`) must hold in every
   build.
5. **`production` unchanged.** Every change is `#[cfg(feature = "free-direct")]` or
   `#[cfg_attr(feature = "free-direct", ...)]`; the production `.text` must stay identical (§4.6).
6. **Repo structure rules.** File ≤ 1000 lines, directory ≤ 7 entries, one export per file, `mod.rs`
   only wiring, tests only in `tests/`, no doctests, `unsafe` only in seam modules or item-scoped with
   `# Safety`. Near the limit today: `free/dealloc_own_base.rs` 991 lines, `alloc/hot.rs` 972,
   `alloc_core_small/alloc_core_small_impl.rs` 995; `heap_core/state/` and
   `alloc_core/small/alloc_core_small/` are at 7 entries.

### 3.2 The common mechanism: one pending block per class

```text
free_direct(c, root, block):          // the lane has accepted the free: class c, proven root
    [state-byte builds] LIVE -> MAG    // the same commit a magazine push makes today
    (old, old_root) = pend[c]
    pend[c] = (block, root)            // current block parked; its body is not touched
    if old != null:
        link_one(c, old_root, old)     // body write only into the OLDER block

link_one(c, root, b) = flush_class_at_root(c, root, slice::from_ref(&b))
                                       // flush_run::<PROVEN>: write_next, set_head, MAG -> FREE,
                                       // publish_nonempty, sub_live(1), empty-segment policy
```

1. A pending block keeps its credit (`live_count`) until it is linked, exactly as a magazine block does
   (`core.rs:129-140`, D1 invariant). Its segment cannot empty, so `pend[c].root` stays registered and
   mapped while the block is pending.
2. `flush_class_at_root` (`alloc_core_small_magazine.rs:572`) is the reviewed single-run primitive of
   P590; its proof obligation (every entry in `root`'s segment) holds by construction, because `root` is
   the lane's proven root of that very block. R1-01 already flushes a one-element batch
   (`dealloc_own_base.rs:935`).
3. Credit retirement stays inside `flush_run`, so the ghost rules `owner-drain/credit-retire-batch`
   (`sub_live` only in `SegmentMeta::dec_live` and `AllocCore::flush_run`) and
   `owner-drain/credit-retire` (`dec_live` only in `dealloc_small`, `reclaim_sidecar_record`) need no
   change.
4. To make the one-element call lean, `flush_run` gets
   `#[cfg_attr(feature = "free-direct", inline(always))]` (its production attribute `#[inline]` stays):
   with a one-element slice the loop folds. A dedicated `link_one_at_root` (one `dec_live`-style
   retirement) is the fallback if Stage 0 shows the folded `flush_run` still costs too much; it would
   extend `owner-drain/credit-retire` (§4.3).

### 3.3 Variants

| | FD-A: direct free, magazine for alloc | **FD-B: segment page model (chosen)** | FD-C: two lists `free` + `local_free` |
|---|---|---|---|
| Free | pending swap + `link_one` | pending swap + `link_one` | pending swap + push to `local_free[c]` in the second `BinTable` footprint |
| Alloc | pending → magazine pop → batch refill from bins (unchanged) | pending → magazine pop (residue only) → `AllocCore::alloc_small` (bin of `small_cur` → class cursor / directory → carve) | as FD-B, plus a collect (`free = local_free`) when `free` is empty |
| New metadata | `FdTable` | `FdTable` | `FdTable` + init/reset of the second table |
| Layout change | none | none | none (the second 196 B footprint is reserved since `d759997e2` and pinned by `layout_asserts.rs:27-41`) |
| Consumers of `bt.head` to change | none | none | all: drain, cursor, discovery, directory bit meaning, decommit reset (`alloc_core_small_pool/decommit.rs:245`), reclaim, `hardened` validation, `dbg_*` |
| Free Ir vs today (ESTIMATE) | as FD-B | `growmix` −45..−70, `regrow` −5..−15, `grow64` −10..+5 | ≈ FD-B −5 (no `live_count`/directory work on the push) |
| Alloc Ir vs today (ESTIMATE) | refills: as P335 | hit path 35–50 vs 33.7 today; refill machinery not used; carve per block instead of per 16 — **unknown** | as FD-B + collect |
| Main risk | repeats P335's `wild`/`phase` loss (its alloc side is P335's) | scalar alloc cost in growth scenarios; directory transitions per pop | integration surface; benefit unmeasured |

Free estimate, how it is built (ESTIMATE): removed — the push (~4 Ir) and the amortised flush (33.5 /
94.0 / 32.5 Ir per free on the P590 base, less after P590/P591 by an amount not measured on CI; for
`growmix` P591's −3.5 % of scale-1 program Ir (856.8M × 0.035) over 1460080 assumed frees is about
20 Ir/free, leaving roughly 70); added — the pending swap (~5 Ir) and one folded `flush_run` (~15–25 Ir:
segment view, head load, one `write_next`, `set_head`, empty test, `sub_live`, the empty-segment check
reading `live_count`, `small_cur`, `decommitted`, `kind`). The pending block's header line 0 was read by
the lane one free earlier, so `live_count` is expected warm; the `BinTable` line (`0x1400 + 4c`) is cold
when the segment's class list has not been touched recently — one expected miss per scattered free,
against two per block on the flush. P335's measured process Ir (direct/base, scale 0.03125, an older
base): `grow64` 0.941, `growmix` 0.897, `regrow` 0.979 — the same order of magnitude.

### 3.4 Choice: FD-B

1. FD-A is P335 plus the deferral and LIFO-1. P335's alloc side is unchanged in FD-A, so FD-A is expected
   to repeat P335's `wild`/`phase` loss; it is kept only as a measurement-only arm to attribute that loss
   (body/metadata coldness vs loss of refill-free reuse).
2. FD-B changes the alloc side the way mimalloc is built: an alloc takes from a segment's class list
   (`page->free`), a free returns to the block's own segment list, and a burst allocated from one segment
   comes back to the same list LIFO with warm lines. It reuses existing, reviewed primitives
   (`alloc_small`, `pop_free`, `carve_block_with_refill`, `flush_class_at_root`), so the new unsafe
   surface is small (§6.2).
3. FD-C needs every reader of `bt.head` to learn a second list and changes what a directory bit means;
   its gain over FD-B (separate alloc and free lists, sequential locality) is unmeasured. Deferred until
   FD-B data show the LIFO interleaving in one list or the per-pop directory transitions as a cost.

### 3.5 FD-B in detail

**State.** `FdTable { pend: [(*mut u8, *mut u8); SMALL_CLASS_COUNT] }` (784 B on 64-bit). All-zero is
the empty state.

- Placement (recommended): a `#[cfg(feature = "free-direct")] pub(crate) fd: FdTable` field of the
  slot-lifetime `Depot` (`state/depot.rs:89`), after `ovf`. `Depot` is `repr(C)` with `mags` pinned at
  offset 0, lives in the OS-zeroed registry slot region and is reached through `HeapCore::depot`
  (`core.rs:145`) — **no `HeapCore` growth**, the 9472 B pin is untouched.
- Heaps without a depot (the process-global fallback heap, standalone heaps: `depot: None`) run the
  magazine path unchanged. `free-direct` is a per-heap property fixed at bind time, so one heap never
  mixes the two free paths.
- Alternatives (owner question 1): a separate `Option<&'static mut FdTable>` field (+8 B: `--all-features`
  reaches the 9472 B pin with 0 B headroom), or a larger pin.

**Free** (registry heap, Small class `c`, the lane has accepted): at the three push sites —
`dealloc_fast.rs:89`, `lane_second_accept` (`:212`), `dealloc_own_thread_with_base` (`:554`) — a
`#[cfg(feature = "free-direct")]` branch calls `HeapCore::free_direct(c, root, block)` (§3.2) when the
heap's depot is bound. The R1-01 byte budget (`FREE_PARK_CAP`) has no meaning on this path: nothing is
parked except one block per class. The realloc move leg reaches the same sites.

**Alloc** (`HeapCore::alloc_direct(c, layout)`, called before the magazine pop in `alloc_with_class`):

1. `pend[c]` non-null → return it (credit kept; `MAG -> LIVE` in state-byte builds). No segment line.
2. `tcache.classes[c].count > 0` → pop it (blocks put there by `dealloc_batch_small` under `batch-api`,
   or left by a non-FD heap state — keeps mixed callers correct; one load in the common case).
3. Read `small_cur`'s `bt.head(c)`. If empty, run the bounded Large probe
   `drain_large_sidecar_ingress_hot_bounded` exactly as a magazine miss does today (`hot.rs:862`) —
   without it, Small-only churn would stop retiring Large obligations (`hot.rs:826-828`).
4. `AllocCore::alloc_small_direct(c)` — a new doc-hidden entry that calls `alloc_small`
   (`alloc_core_small_impl.rs:110`), which is not reachable from `sefer-registry` in fastbin builds today
   (`alloc_with_class` is `cfg(not(fastbin))`). Order inside is unchanged: free before bump; ingress
   discovery on misses; carve with refill.
5. Carve batch: under `free-direct`, `carve_block_with_refill` caps its batch by the magazine's byte
   budget (`refill_n_for_class(block_size) - 1`, `REFILL_BYTE_BUDGET` = 64 KiB, `state/tcache.rs:118,136`)
   instead of the fixed 31, because each refill block is linked into the bin with a body write
   (`dealloc_small`), i.e. touched at carve time (§5). Production keeps 31.

**`BinTable`.** One list per (segment, class), unchanged: own frees, sidecar reclaims and carve refills
all push to `head[c]`; alloc pops it. LIFO: the most recently linked block is the next one handed out
from that segment.

**`live_count`.** +1 at issue (`pop_free` → `prepare_small_issue`, carve), unchanged on pending, −1 at
`link_one` (`flush_run`'s `sub_live`). Underflow/overflow stay fatal (`segment_header_meta_fields.rs:59-92`).

**Directory.** `publish_nonempty` on empty → non-empty in `flush_run` (`:745-752`), `publish_empty` in
`pop_free` on non-empty → empty (`alloc_core_small_impl.rs:410`). Unchanged code, but the transitions
now happen per block instead of per batch; their count is a Stage 0 observable.

**Empty segment, decommit, pool, release.** `flush_run`'s `dec_live_batch_and_maybe_decommit` →
`release_or_pool_empty_segment`, with the `small_cur` exclusion; unchanged. The current block's credit
keeps its own segment alive during its free, so `link_one` of a block of the same segment cannot recycle
it (`flush_half_at_root` asserts the same, `dealloc_own_base.rs:834-837`); a different segment may
empty, which is the intended early return.

**Cross-thread free.** Unchanged: foreign frees publish into the segment's sidecar (P7/P23), the owner's
discovery consumes them (`reclaim_sidecar_record`, `dec_live`) into the same `head[c]`. A pending block is
`MAG` in state-byte builds, so owner reclaim rejects a foreign double free of it exactly as it rejects a
magazine block today (`hot.rs:903-904`).

**Teardown and slot recycle.** `flush_all_tcache` (`state/tcache_flush.rs:98`), reached from
`trim_for_recycle` (`state/ownership.rs:28`) before `drop(lease)`, links every pending block first, then
runs the existing magazine and depot loop. Invariant: `FdTable` is all-zero at LIVE → FREE (same shape
as P12 I1 for the depot).

**Other features.** `hardened`/`misuse-checks`: guards unchanged (lane checks before parking; `flush_run`
checks `LIVE|MAG` at link). `virgin-zero-skip`: `alloc_zeroed` in an FD heap zeroes (or uses
`alloc_small_with_virgin`). `carve-first`: applies to magazine refills only, inert in FD heaps —
documented, not an error. `batch-api`: covered by alloc step 2. `numa-aware`, `alloc-stats`: unchanged
code paths.

## 4. Invariants, ghost rules, verification

### 4.1 Invariants under `free-direct`

1. **FD-1 (body).** In a `dealloc` call the only block body written is that of a block freed in an
   earlier call (the previous pending of the same class).
2. **FD-2 (credit).** A pending block holds exactly one credit; `link_one` retires exactly one; an
   alloc from `pend` retires none.
3. **FD-3 (exclusivity).** A block is in at most one of: user, `pend[c]`, a `BinTable` list, a
   magazine slot.
4. **FD-4 (root).** `pend[c].root` is the canonical root proven by the lane for `pend[c].block`, and
   `segment_base_of_ptr(pend[c].block) == pend[c].root`.
5. **FD-5 (owner).** `FdTable` is touched only by the lease holder through `&mut HeapCore`.
6. **FD-6 (teardown).** `FdTable` is all-zero before the LIVE → FREE Release of the slot.
7. **FD-7 (liveness).** A Small alloc that misses `small_cur`'s bin runs the bounded Large probe.

### 4.2 R1-01 and card 164

1. R1-01's swap-top evicts `slots[cnt - 1]`, the block of the previous free; FD-B links the previous
   pending block. Both rest on "the previous free's frame has completed". FD-1 is therefore exactly as
   strong as the shipped R1-01 branch.
2. Residual, inherited and not closed: a by-value `Box` whose weak protector outlives its own free (two
   `Box` parameters of one function, both dropped inside it) is still protected when the next free of
   the same class links it. The same pattern reaches R1-01's eviction today. Card 164 stays OPEN /
   ACCEPTED; `free-direct` must not be described as fixing it, and "Miri-clean" without that caveat is
   forbidden (card 164 text).
3. Deeper deferral (pending-k ring) shrinks but does not remove the window; not proposed.

### 4.3 `docs/verification/ghost-rules.json`

Existing rules touched (ids verified in the file):

| Rule | Kind | Effect of FD-B |
|---|---|---|
| `owner-drain/credit-retire-batch` | R5 | unchanged (retirement stays in `flush_run`) |
| `owner-drain/credit-retire` | R5 | unchanged; extended with `AllocCore::link_one_at_root` only if the §3.2 fallback is taken (fixture: a call of `dec_live` from any other function stays red) |
| `owner-drain/credit-store`, `owner-drain/credit-plain` | R5, R10 | unchanged (`live_count` stays a plain `u32`) |
| `depot/owner-only-access` | R5 | extended: the new FD accessor (`HeapCore::fd_table`) joins the allowed list for `depot.as_deref_mut()`; fixture `tests/ghost_lint_fixtures/p12_owner_only_access` gains a case |
| `depot/flush-reloads-parked`, `depot/overflow-release-after-drain` | R3 | unchanged; the pending drain is inserted before the existing calls |
| `teardown/trim-before-release` | R3 | unchanged; FD-6 is reached through it |
| `ghost/hygiene` | R9 | `FdTable` is production data, not ghost; no ghost field in it |

New rules (protocol: a new class-S entry "P597 free-direct pending" with invariants FD-1 … FD-6), each
with a fixture directory and at least one mutant, per `docs/GHOST_CHECKS_PLAN.md` rule 3:

1. `free-direct/drain-before-overflow-release` — R3 in `HeapCore::flush_all_tcache`: `fd_drain_pending`
   before `depot_release_overflow_pages`. Mutant: delete the call; checker `cargo test --features
   "production free-direct internals bench-internals" --test free_direct_teardown` must fail.
2. `free-direct/owner-only` — R5: `FdTable` fields are written only in `HeapCore::free_direct`,
   `HeapCore::alloc_direct`, `HeapCore::fd_drain_pending`.
3. `free-direct/link-older-only` — R4 in `HeapCore::free_direct`: the `flush_class_at_root` call is
   guarded by the `old != null` branch on the value read from `pend[c]` before the store of the current
   block. Mutant: link `block` instead of `old`; checker: the Miri witness of §4.5 under SB must fail
   with frame `Node::write_next`.
4. `free-direct/large-probe-on-miss` — R3 in `HeapCore::alloc_direct`: the bounded Large probe precedes
   `alloc_small_direct` on the empty-bin branch. Mutant: delete; checker: a Small-only churn test that
   requires a pending Large obligation to retire (`tests/free_direct_large_liveness.rs`).

Commits touching a protected place carry `Invariant-Check:` trailers (plan §5,
`scripts/verify-invariant-trailers.mjs`).

### 4.4 Ordering-site inventory

FD-B adds no production atomic. The path-activation counters for §7 (`FD_FREES`, `FD_LINKS`,
`FD_PENDING_HITS`, `FD_SCALAR_ALLOCS`; `bench-internals` only, one Relaxed `fetch_add` each) need a
catalog scope (counter class, e.g. `P597/free-direct-diag-counters`) so that
`node scripts/ghost_inventory.mjs --check` stays green; their `dbg_*` readers are read-only pure
observers and go into `scripts/verify-dbg-hook-safety.mjs`'s `PURE_OBSERVERS` table, gated on
`bench-internals`.

### 4.5 Ghost checks, Miri, loom, Kani

1. Ghost checks (`cfg(any(loom, miri, kani, sefer_ghost))` only): in `free_direct`,
   `ghost_assert!(old != block)` and `ghost_assert!(segment_base_of_ptr(old) == old_root)`; in
   `fd_drain_pending`, every slot is null on return.
2. Miri: new witness `tests/miri_free_direct_box_frame.rs` (one scenario per process, installed
   `#[global_allocator]`, `Box` drops of one class, path-activation oracle `dbg_free_direct_links() > 0`
   under `cfg(miri)`), green under SB and TB with `production free-direct internals bench-internals`;
   new `scripts/miri-matrix.mjs` rows. The counterfactual (FD-1 broken, mutant 3 above) must be red at
   `Node::write_next`. The `paused` rows of card 164 get `production free-direct` twins whose expected
   outcome is recorded from the first CI run, not predicted here.
3. loom: `tests/loom_depot_recycle_handoff.rs` models the depot across slot recycle; add a pending cell
   with the production order (drain inside trim, before `drop(lease)`); mutant: drain after the release
   → causality violation. No other protocol changes.
4. Kani: `crates/core/sefer-registry/src/proofs/free_direct_proofs.rs` (beside `depot_proofs.rs`), a pure
   model of `FdTable` plus per-segment lists and credits over up to four symbolic free/alloc steps:
   FD-1 (a block freed at step k is not linked at step k), FD-2 (credits conserved), FD-3 (no block in two
   places).

### 4.6 Layout across builds

1. Same in every build: `SegmentHeader`, metadata offsets, both `BinTable` footprints, `PerClass`
   (`tcache.rs:340-368`), `size_of::<HeapCore>()`.
2. Explicit `cfg` split: `Depot` gains `fd` after `ovf` under `free-direct` only (`mags` stays at offset
   0, its assert holds); its size grows by 784 B in FD builds only. No `cfg(not(...))` representation is
   introduced.
3. Production identity: the production `.text` must be identical with and without this change; check it
   with the `ghost-zero-cost` job's normalized `.text` diff on the implementing PR.

## 5. RSS

Owner rule: a breach against mi is median peak-RSS ratio > 1.10 **and** signed delta > 64 MiB.

1. Where the peak is. In `grow64`/`growmix`/`regrow` the peak is at the end of the fill phase; FD-B
   changes the free phase, not the fill, except for the carve batch (point 3).
2. Parked memory goes down: a registry heap parks one block per class instead of up to 16 per class plus
   the depot floor (241,408 B, `state/depot.rs:64`) and overflow; segments empty as soon as their last
   block is linked.
3. Early page touches go up a little: every carve refill block is linked with a body write. Bounded by
   the 64 KiB byte budget of §3.5 per class refill; **ESTIMATE** ≤ 49 × 64 KiB ≈ 3.1 MiB touched early
   per heap in the worst case.
4. Margin today. With `compact-segment-prefix` on, P504 measured on/mi `grow64` 1.0653 / +75.9 MiB,
   `growmix` 1.0571 / +66.4, `regrow` 1.0584 / +34.4 (OPEN_ITEMS 164; base `abac984f`, not current main);
   the ratio headroom to 1.10 is about 3.5–4.3 points. P335 measured peak RSS x/b 1.017 in `wild` and
   1.025 in `phase`, unchanged elsewhere. `wild`, `phase` and `large` sit far below mi (P470, OPEN_ITEMS
   160: ratio 0.283, 0.574 and 0.430).
5. Gate (§7): FD vs production median peak-RSS ratio ≤ 1.02 in every scenario, and no dual breach vs mi.

## 6. Implementation plan

### 6.1 Stage 0 — measurement-only prototype (before any feature code)

1. A patch under `--cfg p597_fd` (FD-B) and `--cfg p597_fd_mag` (FD-A), P335-style, on current `main`:
   the three push sites call the pending swap + `flush_class_at_root`; FD-B's alloc takes `pend`, then
   `alloc_small` (through a temporary entry); FD-A's alloc keeps the magazine. Committed as
   `docs/perf/p597/measurement.patch`; the branch is deleted after the report. No tests, no ghost — it
   never merges.
2. Measured as §7 with arms `b` (production), `x` (FD-B), `xa` (FD-A), `ctl` (A/A), `mi`.
3. Go to Stage 1 only if `x` has at least one scenario with x/b upper bound < 1.00 and no scenario with
   x/b lower bound > 1.05 (otherwise the full feature cannot become even a useful flag); FD-A is never
   implemented as a feature.

### 6.2 Stage 1 — the feature (by file)

| File | Change | Lines (ESTIMATE) |
|---|---|---:|
| `Cargo.toml` (root) | `free-direct = ["alloc-global", "fastbin", "sefer-registry?/free-direct", "sefer-alloc-core?/free-direct"]`; not in `production` | 1 |
| `crates/core/sefer-registry/Cargo.toml`, `crates/core/sefer-alloc-core/Cargo.toml` | the feature | 2 |
| `crates/core/sefer-registry/src/registry/heap_core/direct/` (new dir; `heap_core/` 6 → 7 entries) | `mod.rs` (wiring only), `fd_table.rs` (`FdTable`), `free_direct.rs` (`HeapCore::free_direct`), `alloc_direct.rs` (`HeapCore::alloc_direct`), `drain.rs` (`HeapCore::fd_drain_pending`), `diag.rs` (`dbg_*` readers, `bench-internals`) | ~350 |
| `heap_core/mod.rs` | `#[cfg(feature = "free-direct")] mod direct;` | 1 |
| `heap_core/state/depot.rs` | `fd: FdTable` field under the feature | 3 |
| `heap_core/free/dealloc_fast.rs` | two branches (`:89`, `:212`) | 8 |
| `heap_core/free/dealloc_own_base.rs` (991) | one branch at `:554`; stays ≤ 1000 | 4 |
| `heap_core/alloc/hot.rs` (972) | one branch before the magazine pop (`:261`); stays ≤ 1000 | 4 |
| `heap_core/state/tcache_flush.rs` | `fd_drain_pending()` first in `flush_all_tcache` | 2 |
| `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/small_direct_entry.rs` (new; dir 2 → 3) | `AllocCore::alloc_small_direct` (doc-hidden `pub`, safe: no raw-pointer argument) | ~40 |
| `alloc_core_small_magazine.rs` | `#[cfg_attr(feature = "free-direct", inline(always))]` on `flush_run` | 1 |
| `find_segment/scan.rs` | byte-budgeted `REFILL_BATCH` under the feature | 6 |
| `crates/core/sefer-registry/src/proofs/free_direct_proofs.rs` | Kani model (§4.5) | ~120 |
| `docs/verification/ghost-rules.json`, `tests/ghost_lint_fixtures/p597_*` | §4.3, §4.4 | — |
| `scripts/miri-matrix.mjs`, `scripts/check-matrix.mjs` (test row `production free-direct internals bench-internals`; clippy row) | wiring; `tests/ci_clippy_matrix_consistency.rs` regenerates | — |
| README feature table, `CHANGELOG.md`, OPEN_ITEMS item 160 pointer | docs | — |

New `unsafe`: the `flush_class_at_root` call inside `free_direct` (item-scoped `#[allow(unsafe_code)]`
with a `// SAFETY:` naming FD-2/FD-4); no new `pub` function takes a raw pointer to allocator metadata.

### 6.3 Tests (all in `tests/`, `#![cfg(feature = "free-direct")]` unless stated)

| Test | Asserts | Counterfactual (what makes it fail) |
|---|---|---|
| `free_direct_pending.rs` | after frees X then Y of one class in one segment: bin head = X, Y pending, `live_count` dropped by 1 | linking the current block (head = Y); no deferral; no credit retirement |
| `free_direct_lifo.rs` | free X, alloc same class → X, no `FD_LINKS` increment | alloc ignoring `pend` |
| `free_direct_segment_empty.rs` | freeing every block of a non-current segment (plus one more free) pools or releases it | credit not retired at link; pending never linked |
| `free_direct_teardown.rs` | thread exit with pending blocks: next claimant sees an all-zero `FdTable` and consistent `live_count` | drain removed from `flush_all_tcache` (ghost mutant 1) |
| `free_direct_remote_mix.rs` | owner FD frees interleaved with foreign frees into the same segments; every block re-issued once; `hardened` row validates lists | foreign reclaim accepting a `MAG` pending block |
| `free_direct_double_free.rs` (`misuse-checks`) | a second free of the pending block is rejected | pending left `LIVE` instead of `MAG` |
| `free_direct_large_liveness.rs` | Small-only churn retires a pending Large obligation | probe removed (ghost mutant 4) |
| `free_direct_batch_api.rs` (`batch-api`) | blocks freed by `dealloc_batch` are re-issued by FD alloc | alloc step 2 removed |
| `miri_free_direct_box_frame.rs` | §4.5 point 2 | mutant 3 |
| `r34_18_heap_core_stack_pressure_pin.rs` (existing) | holds under `production free-direct` and `--all-features` | an `FdTable` placed in `HeapCore` |

Builds, tests, Miri, loom and Kani run on GitHub CI only (repo rule); locally only `cargo check`,
`cargo clippy`, `cargo fmt` and cargo-free scripts.

## 7. CI measurements and decision

Both slots run one job per scenario on `ubuntu-latest`, with an immutable source identity (slot commit
SHA) recorded before measurement, raw per-sample records first, and tables, ratios and the summary CSV
generated and asserted by one digest script (`docs/perf/p597/p597_results_digest.py`), per CLAUDE.md.
Entry point: `examples/g1_wild_judge`, direct `GlobalAlloc` calls of a static `SeferAlloc` (not an
installed `#[global_allocator]`; the same `SeferAlloc` → thread heap → `HeapCore` chain), the layer
`free-direct` changes.

1. **Callgrind slot** (template `docs/perf/p590_callgrind/p590_slot.yml`): arms `sefer` (production),
   `sefer-fd` (production + `free-direct`, own target dir) and `mi`; scenarios `grow64`, `growmix`,
   `regrow`, `wild`, `phase`, `large`; seed 1, scale 0.125, plus `grow64`/`growmix` at scale 1; Ir only,
   clean builds without `bench-internals`; a second pass with `--cache-sim=yes` for `wild` and `phase`
   (P335's time loss there was not explained by Ir). Reported per call: `a_dealloc`, `a_alloc`,
   `flush_run`, `alloc_small`, `pop_free`, `find_segment_with_free_impl`, `carve_block_with_refill`,
   `mi_free`, `mi_malloc_aligned`.
2. **Activation and config evidence** (separate `bench-internals` build, never timed): per scenario
   `FD_FREES / own small frees` ≥ 0.99, magazine pushes of the registry heap = 0, `FD_LINKS`,
   `FD_PENDING_HITS`, `FD_SCALAR_ALLOCS`, directory set/clear counts; the binary prints whether
   `free-direct` is compiled in.
   - FD-B (`--cfg p597_fd`) P371 growth-scenario gate (`slow_find_segment_calls` > 0 in
     `grow64`/`growmix`/`regrow`) is KEPT: FD-B still reaches `find_segment`. Evidence chain
     (read from source): the FD-B special branch in `HeapCore::alloc`
     (`crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:262-290`) serves pending
     hits and tcache pops but falls through to scalar `core.alloc_with_class(layout, Some(c))`
     (hot.rs:289) → `alloc_small` (the `Some(class_idx)` arm of
     `AllocCore::alloc_with_class`, `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/mem_impl.rs:246`)
     → `alloc_small_via_discovery` (`alloc_core_small/alloc_core_small_impl.rs:125`) →
     `find_segment_with_free` (`find_segment/class_cursor.rs:297`) → `B4_FIND_SEGMENT_CALLS`
     increment (`find_segment/scan.rs:109`; the `hot.rs` line numbers in this block — 262-290,
     289, 276-283 — are PROTOTYPE-TREE numbers: the prototype patch hunk over `hot.rs` is
     `@@ -259,6 +259,35 @@`, so they do not match current `main`). The OOM rescue scan
     (`alloc_core_small_impl.rs:176`, `find_segment_with_free_forced`) BYPASSES the counter:
     `find_segment_with_free_forced` (`find_segment/scan.rs:179`) calls
     `find_segment_with_free_impl` directly and never increments
     `B4_FIND_SEGMENT_CALLS` — the only increment site is `find_segment/scan.rs:109`,
     inside `find_segment_with_free` — so `B4_FIND_SEGMENT_CALLS` does not cover
     OOM-rescue scans.
     Growth workloads drain the pending entry and the tcache (`count == 0`, hot.rs:276-283) on
     fresh fill/refill phases, so both `FD_PENDING_HITS + FD_SCALAR_ALLOCS > 0` (the other
     active fd-b gate) and `slow_find_segment_calls > 0` are reachable; no gate change.
3. **Time and RSS slot** (template `docs/perf/p583/p583_slot.yml`): seven scenarios (`grow64`, `grow1k`,
   `growmix`, `regrow`, `large`, `wild`, `phase`), seven ABBA rounds, arms `b` (production), `x`
   (production + `free-direct`), `b2` (A/A control), `mi`; seed 1, scale 1; corrected paired geometric
   mean with 95 % interval; median peak RSS ratio and signed delta. Stage 0 adds `xa` (FD-A).
4. **Validity (all required):** equal checksums of every arm in every repetition; the activation
   thresholds of point 2; `b2/b` interval contains 1 in at least 6 of 7 scenarios.
5. **Decision (preregistered):**
   1. *Candidate for `production`:* x/b upper bound ≤ 1.01 in every scenario, upper bound < 1.00 in at
      least one of `grow64`, `growmix`, `regrow`, x/b median RSS ratio ≤ 1.02 everywhere, and no dual
      breach of x vs mi. Promotion stays a separate owner decision with the full CI set (Miri, loom,
      Kani, iai and README table refresh per CLAUDE.md).
   2. *Opt-in flag:* at least one scenario with x/b upper bound < 1.00 and at least one with lower bound
      > 1.00 (a trade-off). Documented with the per-scenario table.
   3. *NO-GO:* no scenario with x/b upper bound < 1.00. The feature is removed or left documented as a
      rejected experiment (owner decision), with the result in OPEN_ITEMS.
   4. Reported separately and not part of the decision: x/mi against the G1 goal (upper bound ≤ 1.10).

## 8. Risks and what is not proven

1. **P335 precedent.** A magazine-free own free already lost 19–28 % in `wild` and `phase`. FD-B differs
   on the alloc side, but that this difference removes the loss is a hypothesis.
2. **Alloc side in growth scenarios.** The scalar path carves one block plus a refill batch it links and
   pops again; its per-call Ir in the current tree is not in any committed report (none found). It may
   cost more than today's batch carve into the magazine and eat the free-side gain.
3. **`grow64` gain may be zero.** After P590's same-segment half-flush the batched flush in `grow64` is
   cheap; a per-block link has a fixed cost per free.
4. **Lane cost untouched.** The lane plus push was 43.6 / 68.4 / 46.8 Ir per free on the P590 base, above
   mi's whole free; `free-direct` leaves it.
5. **Directory churn.** Per-block empty ↔ non-empty transitions replace per-batch ones; with a
   materialised directory each is a bit write in the sidecar.
6. **Miri.** FD-1 is as strong as R1-01, not stronger; card 164 stays an accepted defect.
7. **Interplay.** `batch-api`, `virgin-zero-skip`, `carve-first`, `numa-aware`, `hardened`: designed in
   §3.5, verified only by the tests of §6.3 once written.
8. **Ir is not time** (P284, P590 report). Only the paired slot decides.
9. **Generality.** One host class (AMD EPYC), one seed, single-threaded judge; multithreaded and
   remote-free-heavy shapes are not covered by §7.
10. **Numbers corrected downstream (2026-12-16):** the #472 micro-edit results (fact 5) are corrected in
   `docs/perf/P592_FREE_SIDE_CANDIDATES_NEGATIVE.md` (C2 grow64 uses the full 2,096,088-edge sum, bound
   ≤0.124937 ≈0.125 Ir/free, exact 2096088/16777216 = 0.12493658…; C2 growmix the published calls-in total
   162,183, bound ≤0.111070 (ceiling of 162183/1460193 = 0.11106956…), all three edges are sourced from the raw profile (575 + 143,367 + 18,241 =
   162,183); only the 143,942 = 575 + 143,367 partial subset is annotation-confirmed —
   the annotation `incl-growmix-1-sefer.txt` is NOT committed, so that annotation-derived
   statement is not derivable from committed data (the raw profile records the 143,367 edge
   under the `fn=(1718) lane_bank_chance` outline copy at raw line 13086, and shows the chain
   a_dealloc → lane_second_chance → lane_bank_chance → free_magazine_full_fast;
   `lane_second_accept` appears only in the uncommitted annotation);
   C1 growmix ≈1.121,
   C1 grow64 ≈0.000293); they remain counterfactual codegen estimates, micro-edits stay closed, no slot
   is spent, and no runner or miss claims attach to them.

## 9. Owner questions

1. **Where the per-class pending table lives.** Found: `HeapCore` has 8 B of headroom under its 9472 B
   pin with all features. Options: (a) inside the slot's `Depot` record — no `HeapCore` growth, but the
   process-global fallback heap keeps the magazine path; (b) a new pointer field (+8 B, headroom 0);
   (c) raise the pin. Recommendation: (a).
2. **Stage 0 first.** Found: P335, the closest experiment, was a NO-GO. Options: build the feature
   directly, or first run the measurement-only prototype of §6.1 (a few dozen lines, deleted after).
   Recommendation: Stage 0 first.
3. **FD-A as a measured arm.** Found: FD-A's alloc side is P335's. Options: measure it in Stage 0 only, or
   also ship it as a second flag. Recommendation: Stage 0 arm only.
4. **Miri wording.** Found: the deferral gives the same guarantee as the shipped R1-01 branch, not a full
   fix of card 164. Options: accept with that wording, or require a stronger scheme (deeper deferral,
   still not a proof). Recommendation: accept, with the new witness.
5. **Feature combinations.** Found: `carve-first` has no effect in an FD heap; `batch-api` needs the
   magazine fallback of alloc step 2. Options: allow all combinations (recommended), or reject them at
   compile time (complicates the weekly `cargo hack` powerset).


## 10. Stage 0 result (appended 2026-12-17, task #478)

Stage 0 (§6.1) ran and is a **NO-GO**: run `49925483675` (time/RSS, slot commit
`d143fc3f47a7965b128d236cf4a3a591e71249ef`, carrier tag `archive/p627-p597-time-20261216`) and
run `49935137347` (Callgrind, slot commit `3bd00639bc645909d8c0794a18dc12210f2b311b`, carrier tag
`archive/p632-p597-cg-20261217`). The preregistered decision rule (§6.1 go rule; §7 item 5) fails: 0 of 7 scenarios has
x/b upper bound < 1.00 and 6 of 7 have lower bound > 1.05; `no_go = True`,
`candidate_for_production = False`, `opt_in_tradeoff = False` — there is no winning parameter
worth a flag (RSS −7.4 % in `wild` and −6.8 % in `phase` with +67–73 % time there). Stage 1 (task
#479) is NOT built; `free-direct` stays a documented rejected experiment. FD-B's alloc side in
the prototype is always-scalar IN THE GROWTH SCENARIOS (`fd_pending_hits` = 0 of 16,777,216 in
`grow64`, 0 of 1,048,576 in `grow1k`, 26 of 1,095,765 = 0.002 % in `regrow`; in `large` the
pending path serves 583 of 1,147 alloc-side events = 50.8 %, so the restriction is real, not
global), so the verdict applies to the measured configuration: Stage 1's `alloc_direct` (§3.5 steps 4–5)
is the SAME scalar `alloc_small` with carve-with-refill, differing only by the byte-budgeted
carve batch (`refill_n_for_class(block_size) − 1`, 64 KiB) and the bounded Large-probe, so the
measured alloc-side loss (`a_alloc` ~511 Ir/call through `carve_block_with_refill`) would REMAIN
in Stage 1 unless those two differences change it; the reopen conditions and the full evidence
package (archives, manifest, digest, summary CSV) are in
`docs/perf/P597_STAGE0_RESULTS.md` (+ `docs/perf/P597_STAGE0_RESULTS_summary.csv`,
`docs/perf/p597/p597_stage0_digest.py`, `docs/perf/p597/results/`). The §7.2 correction above
(`find_segment_with_free_forced` bypassing the `B4_FIND_SEGMENT_CALLS` increment) is taken
from the prototype carrier tree `archive/p602-fd-stage0-20261216` with one added note — its
`hot.rs` line numbers are prototype-tree numbers (see the note in §7.2); every number in this section is cited from the Stage 0 report, not re-derived here.
