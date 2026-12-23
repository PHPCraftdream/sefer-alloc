# P646: the dense Large gap, its cause and the plan of shared huge-page regions (research, nothing new measured)

Task #589, a blocker by the owner's decision of 2026-12-23. The two questions at the end are answered as recommended (delegated by the owner the same day): below 1.00 of mimalloc in `production-fast` and at most 1.10 in `production`; the region is not switched on for every program if the density gate fails.

Paths are relative to the repository root. No build or benchmark was run for this plan.

- **[O]** = observed, from committed raw data.
- **[R]** = inferred, from a Python replay of the judge's exact random stream plus a cost model. The replay matches the operation count for every seed and Sefer's reservations, faults and peak memory within about 1 %. Its mimalloc model reads 6 % low.
- The replay script is not saved; stage 0 must commit one.

## 0. Answer

1. Mimalloc can be beaten without extra memory. The gap is page faults: Sefer takes about 204,600, mimalloc about 1,600.
2. The way is to pack Large blocks into shared huge-page regions, better than mimalloc packs them. Predicted time is 0.92–0.97 of mimalloc, and peak memory about 0.87 **[R]**.
3. No configuration gets there. The best one reaches about 1.07–1.10.

## 1. What happens and where the time goes

1. **Scenario.** One thread, block sizes log-uniform from 64 KiB to 32 MiB.
   - It fills to 1 GiB, does 5000 "free a random block, allocate a new one", then frees everything.
   - It writes one byte per 4 KiB page of each new block. Everything is timed except the memory sampler.
   - Seed 1 has 5186 allocations and 6.9 M page writes. Peak live payload is 1056–1525 MiB by seed, median about 1345.

| | Sefer `production` | mimalloc 3.3.2 (`arena.c`, `os.c`, `prim.c`) |
|---|---|---|
| Placement | Own mapping per block above 253 KiB, 4 MiB aligned and rounded, header in the first page | 64 KiB slices in 1 GiB arenas (`mi_arena_try_alloc_at`); blocks up to 32 MiB stay inside a 32 MiB chunk |
| Mappings | 226 reserved, 164 released [O]; about 3830 cache hits [R] | 2–3 arenas [R]; nothing returned during the run |
| Huge-page advice | Only requests of 8 MiB or more, rounded down to 2 MiB | Whole arena at creation (`unix_mmap`) |
| Memory backed by huge pages | 63 % of peak [O] | 99.8 % [O] |
| Free | Cache, FIFO eviction, `munmap` | Purge after 1000 ms (`mi_arena_schedule_purge`), so never in this run |

2. **Time in ms, user / kernel in brackets [O]:**

| Host (report) | mimalloc | Sefer | ratio |
|---|---|---|---|
| EPYC 9V45 (P607) | 146 (65 / 80) | 416 (80 / 400) | 2.86 |
| EPYC 7763 (P601) | 164 (60 / 105) | 542 (95 / 520) | 3.31 |
| Xeon 6975P-C (P606) | 320 (120 / 195) | 518 (140 / 390) | 1.62 |
| Xeon 8573C (P615) | 396 (190 / 210) | 670 (200 / 490) | 1.69 |

3. **By phase** (P429 diagnostic, one host, Sefer against mimalloc) [O]: allocation 24 / 57 ms, page writes 562 / 286, free 21 / 5.
4. **Cost model [R]:** time = user part + huge faults × a + small faults × b.
   - On 9V45 it fits seven arms within 0.4 %: 68 ms, 86 µs, 1.37 µs. The 200,000 small faults cost about 277 ms, which is the whole gap.
   - On 6975P-C it fits seven arms within 2.5 %: 128 ms, 209 µs, 1.03 µs.
5. **Why the spread.** Fault counts are the same on every host, and all hosts ran THP `madvise`. Intel spends 2–3 times more on the page writes both allocators share, and zeroes huge pages at less than half the speed. The same extra faults are therefore a smaller share.
6. **Not measured, predicted [R]:** `production-fast` gives 2.65 (9V45), 3.02 (7763), 1.60 (8573C), 1.45 (6975P-C). `peak-retention` keeps spans but does not change page size. The same replay gives today's `production` as 2.89 / 3.30 / 1.74 / 1.60.

## 2. The preset

1. **Huge-page advice does the work, not the 2 GiB cache.** On 6975P-C [O]:
   - default: 518 ms
   - 2 GiB cache plus advice from 2 MiB: 423
   - advice on whole spans: 390
   - minimum lowered to 1 MiB: 376
   - minimum lowered to 256 KiB: 352 (mimalloc 320)
2. The cache alone saves 8–14 % (P601) [O]. Advice plus `peak-retention`, without the 2 GiB budget, equals the preset [R].
3. **The 216 MiB.** At the peak moment live payload is about 1000 MiB, but the spans holding it have about 1370 MiB resident (tails of oversized reused spans, 2 MiB rounding). Idle cached spans hold another 625 MiB [R].
4. **Same time without that memory: yes.** Extra memory is also extra zeroing, so packing improves both.

## 3. Levers

Time and peak are relative to mimalloc. The range covers the four hosts. All values are [R] unless marked.

| # | Lever | Time | Peak | Guards and verdict |
|---|---|---|---|---|
| 1 | Shared 256 MiB regions, 64 KiB slots, best fit, merging | 0.92–0.94 | 0.87 | Always on: `large` goes from 0.50–0.64 to about 1.0 and from 556 to about 1200 MiB; `wild` about 370 MiB (mimalloc 421). **Main lever** |
| 2 | Lever 1 behind a density gate | 0.95–0.97 | 0.87 | Sparse programs stay on today's path. **Recommended** |
| 3 | Lever 1 in 4 MiB units | 1.00–1.02 | 1.00–1.03 | No change to pointer lookup, but parity only |
| 4 | Advice on all Large blocks | 1.07–1.10 | 1.11 | `wild` ×2.6 and `phase` ×1.8 of mimalloc's memory with the same advice in the preset [O]. Reject |
| 5 | Lever 4 plus 2 MiB span rounding | 1.04–1.05 | 1.04 | Same guard problem; fallback behind the gate |
| 6 | 2 MiB rounding alone | 1.49–2.78 | 0.99 | Free, small gain |
| 7 | Pre-faulting | −6 % [O] | – | `large` ×3.5 [O]; no effect once pages are huge (P615) [O]. Reject |
| 8 | Keep spans to the recent peak | −8 % | 1.06 | Already in `production-fast`. Lever 1 needs it: with only 256 MiB of idle allowance it falls to 1.8–1.9 |
| 9 | More small classes (`medium-classes-wide`) | – | – | `wild` ×4.4 memory and +5–10 % time over `production` (P329) [O]. Reject |

1. **Arithmetic for lever 1.** Huge faults fall from mimalloc's 915 or so to about 795. On 9V45 that is 120 × 88 µs ≈ 10 ms of 146.
2. **Sizes just above the small limit matter.** Blocks of 253 KiB–2 MiB hold about 5 % of the bytes but cause about 63,000 small faults, half of mimalloc's whole run time on 9V45. The region has to take them too.
3. **`wild` on EPYC 9V74** (the one failing G1 cell, 1.108) might drop to about 1.07 with lever 1 always on. With the gate it stays as it is.
4. **Cost class.** Levers 4 and 5 cost memory. Lever 2 lowers peak memory but holds idle memory for about a second, so it belongs in `production-fast` first.
5. **Small programs.** No region exists until the gate opens, so nothing changes for them.
6. **Safety.** No new cross-thread protocol. Blocks become neighbours in memory, so the region stays off under `hardened`.

## 4. Recommended path

### Stage 0: one measurement, no product code

1. **Emulator.** Add a judge-only region allocator in a new file under `examples/g1_wild_judge/`. It serves blocks above 253 KiB; smaller ones go to `production-fast`.
2. **Arms:** `prod`, `prod_control`, `fast`, `fast` with advice on all Large blocks, `r64` (lever 1), `r64g` (lever 2), `r4m` (lever 3), `mi`.
3. **Grid.** `large_dense`, `large`, `wild`, `phase`; 12 rounds, seed 2r−1, each arm twice per round. Copy `docs/perf/p638` and `.github/workflows/p638_slot.yml`, and keep `faults`, `kernel_ms` and `anon_huge_peak`, which the P638 collector drops.
4. **Hosts:** three valid AMD jobs and three Intel jobs, at most 12 dispatches.
5. **Activation evidence:** regions created, runs carved and merged, huge-page share at least 95 % in `r64`, resolved settings, zero config conflicts. A host with THP `never` is void.
6. **Rules fixed now:**
   - Go: `r64`/`mi` upper bound at most 0.98 and peak at most 0.95 in all six jobs.
   - If `r4m` also meets 0.98, choose it, because pointer lookup then stays unchanged.
   - If the `r64` ratio is outside 0.93 ± 0.04, the cost model is wrong: stop.
   - Gate: opens in every `large_dense` launch, never in the other three scenarios, and its upper bound is at most 1.00.

### Stage 1: block identity (feature `large-region`, off by default)

1. **Problem.** A block is found by its 4 MiB window, so two blocks in one window collide.
2. **Change.** One function `identity_key(root, payload)`: the root itself if it is 64 KiB aligned but not 4 MiB aligned, otherwise today's window key. Use it in:
   - `SegmentTable::register_payload` and `unregister`
   - `RouteDirectory::register_route` and `lookup`
   - the masks in `hash_find` and `hash_remove` (ids fit in 16 bits)
3. **Lookup.** The second probe runs only after a miss, and only if the address is 4096 modulo 64 KiB. Call sites: `canonical_block_of`, `canonical_root_for`, `realloc_inplace_fast_path_known_base`.
4. **Structure limits.** `segment_table_impl.rs` has 999 lines, and its directory and `alloc_core/large/` each hold 7 entries. Do pure moves first.

### Stage 2: the region (`alloc_core/large/region/`)

1. **`run_map.rs`:** safe, pure bitmap of 4096 slots with best fit and merging.
2. **`large_region.rs`:** one 256 MiB mapping advised as a whole, a dirty bitmap, idle stamps per 2 MiB page.
3. **`large_region_set.rs`:** up to 16 regions, stored in the existing cache sidecar because the `HeapCore` size is pinned.
4. **Hook into:** `alloc_large`, `dealloc_large_at_base`, `reclaim_large_segment`, `realloc_large_inplace_known_base` (grow into a free neighbour), the decay tick, trim, out-of-memory retry, `Drop`.
5. **Idle limit:** 256 MiB plus a `PeakRetentionBudget` share. The replay never exceeds it before the final free.
6. **Off for:** `numa-aware`, `hardened`, `Release`, explicit budget or huge-page settings, page size other than 4096, alignment above a page, non-Linux.

### Stage 3: density gate

1. Read the thread's minor-fault count (`RUSAGE_THREAD`) around Large calls served by fresh 4 KiB-page memory.
2. A block counts as dense if faults exceed bytes / 256 KiB + 8. Two dense blocks open the gate.
3. While open, 1 call in 64 uses the old path as a check. A sparse majority closes the gate.

### Stage 4: ship

Confirm on shipped code, then add to `production-fast`. For `production`, an idle limit of half the recent peak predicts 0.98–1.00.

### Invariants and tests

| Invariant | Mutant the test must catch |
|---|---|
| Runs never overlap (property test against a naive model) | Free returns one slot too few |
| No run starts on a 4 MiB boundary | Boundary rule removed; free two blocks of one window in both orders |
| Register, lookup and unregister use one key | `unregister` uses the window key |
| Unregister and unlink the route before returning slots | Order swapped; foreign free, then reuse, under miri |
| `alloc_zeroed` skips zeroing only on never-dirtied slots | Always reports fresh |
| Purge touches only 2 MiB pages with no live run or header | Rounding outward |
| Memory is released before its budget share | Order swapped |
| A second free is rejected | Unregister skipped |
| Gate stays shut on sparse blocks and opens on dense ones | Threshold set to zero |

**Ghost rules.** The region is owner-only and adds no atomics.
- Release regions only through `release_large_mapping` (rule `thp-ledger/large-release-sole-path`).
- Reuse the claim-live then release-consumed transitions.
- Rewrite the "fresh mapping" safety comment at `init_large_terminal`, because the header memory is now recycled.
- Add `Invariant-Check:` trailers for the touched `large/*` and `route-pin/*` rules.
- `ghost-zero-cost` must stay green with the feature off.

## 5. What could stop it, and the honest best case

1. **Hard floor.** Zeroing the peak live payload once is unavoidable, so perfect packing gives about 0.85–0.88 **[R]**.
2. **Realistic result:** 0.92–0.94 always on, 0.95–0.97 with the gate, about 1.0 in `production`.
3. **What would break it:**
   - real bookkeeping above about 5 % of run time
   - a gate that misreads mixed programs or blocks filled by another thread (these stay on today's path)
   - many threads each fragmenting their own regions
   - hosts too fragmented for huge pages
4. **Not covered:** Windows, macOS, THP `always`, multi-threaded loads, an installed global allocator.

## Questions for the owner

1. **What counts as "beaten"?**
   - Context: the G1 goal allows up to 1.10 of mimalloc's time. `production-fast` can probably go below 1.00; `production` probably only equals it.
   - Options: (a) below 1.00 in both; (b) below 1.00 in `production-fast`, at most 1.10 in `production`.
   - Recommendation: (b).
2. **If the density gate fails its test, may the region be always on in `production-fast`?**
   - Context: programs with large, mostly untouched buffers would go from about half of mimalloc's time to about equal, and from about 556 to 1200 MiB. That is still within the mimalloc-only limits.
   - Options: (a) yes; (b) no, keep it as a separate switch.
   - Recommendation: (b), because it would slow programs that are fast today.
