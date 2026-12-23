# P646 stage 0 preregistration: region emulator against mimalloc (measurement only, no data yet)

Task #589. Frozen before any data. Plan: `docs/perf/P646_LARGE_REGION_PLAN.md`.

The arms are throwaway code inside the judge. **No product verdict follows from them.** A positive result only allows stage 1 of the plan.

## 1. Question

Are page faults the cause of the dense Large gap, and do shared huge-page regions close it?

## 2. What is measured

- **Entry point:** `SeferAlloc`'s `GlobalAlloc::alloc` / `dealloc` / `realloc` on a `static`, called through the judge's `#[inline(never)]` shims (`a_alloc`, `a_dealloc`, `a_realloc` in `examples/g1_wild_judge/dispatch.rs`). The process global allocator stays `System`.
- The region arms add one dispatch above that entry point (`region_arm.rs`): requests above 258,752 bytes (`SegmentLayout::SMALL_MAX`) go to the throwaway `RegionHeap`; all others go to `sefer_default`.
- Why this layer: a product version would sit inside `HeapCore`'s Large path, below `GlobalAlloc`. The emulator sits above it, so it under-counts the product's bookkeeping (section 4).
- **Builds:** A = `--features production`, B = `--features production-fast`. Twelve link orders each.
- **Arms** (judge arm, build):

| arm | judge arm | build | what it is |
|---|---|---|---|
| `prod` | `sefer_default` | A | today's `production` |
| `prod_control` | `sefer_default` | A | same binaries (A/A anchor) |
| `fast` | `sefer_default` | B | today's `production-fast` |
| `fast_adv` | `sefer_fast_adv` | B | `fast` with huge-page advice on every Large block, whole span |
| `r64` | `region_r64` | B | lever 1: 256 MiB regions, 64 KiB slots |
| `r64g` | `region_r64g` | B | lever 2: `r64` behind the density gate |
| `r4m` | `region_r4m` | B | lever 3: the same in 4 MiB units |
| `mi` | `mi` | A | mimalloc |

## 3. The emulator

- A 256 MiB mapping aligned to 4 MiB, advised as a whole with `MADV_HUGEPAGE`; up to 16.
- A block takes `ceil((4096 + size) / unit)` units. Best fit over all regions, lowest address on a tie; neighbours merge. With 64 KiB units no run starts on a 4 MiB boundary (plan stage 1).
- A header is written in the first page of the run; the payload starts 4096 bytes in. Two hash tables stand in for the segment table and the route directory; free looks the block up there and checks the header.
- **Idle limit:** 256 MiB plus `min(recent peak of live region bytes, 768 MiB)` (the size of `PeakRetentionBudget`). The recent peak loses 1/8 of its distance to the live size per second.
- **Purge:** `MADV_DONTNEED` on whole 2 MiB chunks (4 MiB units: whole units) with no live unit, oldest first, when idle bytes exceed the limit. Once a second the share above 256 MiB is purged too (idle stamps have one-second grain). The clock is read once per 64 operations.
- **realloc:** shrink returns the tail units; grow takes the free right neighbour; otherwise move and copy. A block moves between the two sources when it crosses 253 KiB.
- **Zeroing:** not implemented. No scenario calls `alloc_zeroed`.
- **Density gate** (`r64g`, plan stage 3): the thread's minor faults (`RUSAGE_THREAD`) are read when an old-path Large block is returned and again at the next Large call (alloc, free or realloc). A block is dense if the difference exceeds `bytes / 256 KiB + 8`. Two dense blocks open the gate. While open, one Large allocation in 64 takes the old path; if more than half of the last 8 such samples are sparse, the gate closes. A sample counts only for fresh 4 KiB-page memory: a request below 8 MiB at an address the old path has not returned before.

`g1_wild_judge region_selftest` (run by the workflow, Linux) drives `RegionHeap` against a naive model: runs never overlap, neighbours merge, contents of live blocks stay, purged memory reads zero, counts match; it also checks the gate's state machine.

## 4. What the emulator leaves out, and which way it biases

| Left out | Effect on the region arms |
|---|---|
| Cross-thread free, routes and sidecars for foreign threads | faster than a product (optimistic) |
| Lifecycle words, terminal claim/release, ghost and misuse checks, statistics | optimistic |
| Segment-window pointer lookup and the second probe of stage 1 | optimistic |
| `HeapCore` thread binding (a `thread_local` `RefCell` stands in) | small, either way |
| Zeroed allocation, OOM retry, trim, `Drop` order | none in these scenarios |
| Region bytes are unknown to `production-fast`'s peak-retention accounting | small paths only; unknown sign |
| Freshness in the gate is "new address", not "new mapping" | fewer gate samples; unknown sign |
| Dirty accounting counts whole units, touched or not | earlier purge (pessimistic), more for `r4m` |

The optimistic items are the reason a GO here does not prove the product number: the plan's own limit is real bookkeeping above about 5 % of run time.

## 5. Grid and hosts

- Scenarios `large_dense`, `large`, `wild`, `phase`; scale 1; 12 rounds; seed `2r - 1`; each arm twice per round; 768 launches, one process each. Round `r` uses the binaries with link-order seed `r`.
- Hosts: three valid AMD jobs and three Intel jobs, at most 12 dispatches. The first three valid jobs of each vendor, by run id, are selected.
- Workflow `.github/workflows/p646_slot.yml`, manual. The input `trial` marks a tooling run that never enters the series.

## 6. A job is void if

1. THP is `never` (or unreadable).
2. Arms of one scenario and seed differ in `ops` or `checksum`, or seed 1 of `large`, `wild`, `phase` misses the judge's frozen values.
3. A binary is not the one its round needs, two link orders give one binary, or a record is not `compact-on`.
4. A region arm: settings differ from section 3, a block was refused, a region lacks the advice; in `r64` and `r4m` no region was created, no run carved or none merged.
5. The diagnostic build of B (no timing) shows a config conflict, `fast` without peak retention, or `fast_adv` without the requested tuple or without advised bytes.
6. The huge-page share (`anon_huge_peak / peak_rss`, median) of `r64` in `large_dense` is below 95 %.
7. The anchor `prod_control/prod` of `large_dense` is outside 0.94..1.06.

A job fails closed; a re-run attempt is never evidence.

## 7. Rules (the plan's thresholds, copied literally)

Plan, section 4 stage 0, item 6:

- "Go: `r64`/`mi` upper bound at most 0.98 and peak at most 0.95 in all six jobs."
- "If `r4m` also meets 0.98, choose it, because pointer lookup then stays unchanged."
- "If the `r64` ratio is outside 0.93 ± 0.04, the cost model is wrong: stop."
- "Gate: opens in every `large_dense` launch, never in the other three scenarios, and its upper bound is at most 1.00."

**One threshold is changed here, before any data.** The stop window is 0.85..0.97 instead of 0.93 ± 0.04. The replay of section 8, written after the plan and closer to the judge's stream, predicts 0.87..0.89, so the plan's window would have stopped the work on a result that agrees with its own model. The upper edge, the one that says the region is not worth it, stays.

How they are computed (fixed now; the plan did not say):

- All time and peak rules use `large_dense`, the scenario of the gap. The plan predicts about 1.0 of mimalloc for `large`, so 0.98 cannot apply there.
- Time ratio of a job: geometric mean over the 12 rounds of (mean `ns_per_op` of the arm / mean of `mi`), with a two-sided 95 % Student-t interval. "Upper bound" is that interval's upper end.
- Peak: median `peak_rss` of the arm / median of `mi`, per job.
- "The `r64` ratio" for the stop rule: geometric mean of the six jobs' point ratios. The stop rule is checked first.

**Which of `r64`, `r64g`, `r4m`:**

1. Stop rule fails: stop. None.
2. `r64` misses Go: NO-GO. None, whatever `r4m` or `r64g` show.
3. `r64` meets Go. Layout: `r4m` if its upper bound is at most 0.98 in all six jobs, else `r64`.
4. Gate: if `r64g` opens in every `large_dense` launch, in no launch of the other three, and its upper bound is at most 1.00 in all six jobs, take the chosen layout behind the gate (lever 2). Otherwise the region is not switched on for every program: it can only be a separate switch, outside `production-fast` (the owner's answer 2).

`r4m` has no gate arm of its own; step 4 judges the gate with `r64g`.

## 8. Predictions (replay, before data)

`python -B -I -X utf8 docs/perf/p646/p646_replay.py` replays the judge's stream. With `--check` it reproduces seed 1 `ops` and `checksum` of `large`, `wild` and `phase` exactly. Faults and peaks of `large_dense`, median over the 12 seeds, are in `docs/perf/p646/p646_predictions.json`; the digest prints them beside the measured values.

Seed 1 of `large_dense` (time by the plan's cost model):

| arm | reservations | huge faults | small faults | peak MiB | EPYC 9V45 ms | 6975P-C ms | over measured `mi` (9V45 / 6975P-C) | peak over measured `mi` |
|---|---|---|---|---|---|---|---|---|
| `prod` | 221 | 878 | 202161 | 1920 | 420 | 520 | 2.88 / 1.62 | 1.06 |
| `fast` | 188 | 614 | 181981 | 1939 | 370 | 444 | 2.54 / 1.39 | 1.07 |
| `fast_adv` | 188 | 1005 | 0 | 2010 | 154 | 338 | 1.06 / 1.06 | 1.11 |
| `r64` | 6 | 724 | 0 | 1448 | 130 | 279 | 0.89 / 0.87 | 0.80 |
| `r64g` | 16 | 813 | 8374 | 1659 | 149 | 307 | 1.02 / 0.96 | 0.92 |
| `r4m` | 8 | 911 | 0 | 1822 | 146 | 318 | 1.00 / 0.99 | 1.01 |
| `mi` (model) | 6 | 768 | 0 | 1536 | 134 | 289 | 0.92 / 0.90 | 0.85 |

Measured `mi` = 146 and 320 ms (plan section 1.2), 1810 MiB (P601/P606/P607 raw records, seed 1).

**Disagreements with the plan above 5 %** (reported, not tuned away):

| Number | Plan | Replay |
|---|---|---|
| `mi` huge faults | about 915 | 768 (model; also total faults 1587 measured) |
| `mi` peak | not stated | 1536 against 1810 measured |
| `r64` huge faults, seed 1 | about 795 | 724 (median over seeds: 768, inside 5 %) |
| `r64` time over `mi`, measured `mi` | 0.92..0.94 | 0.87..0.89, at or below the lower edge (0.89) of the plan's stop window, hence the change in section 7 |
| `r64` peak over `mi` | about 0.87 | 0.80 over measured `mi` (0.94 over the model's `mi`) |
| `r64g` time over `mi`, measured `mi` | 0.95..0.97 | 0.96..1.02, above the gate's 1.00 on one host |

`prod` reservations (221 against 226 measured), released (165 against 164), faults (203,039 against about 204,600) and time (420 and 520 against 416 and 518 measured) agree within 3 %.

**Not modelled:** blocks of 253 KiB and below; decay (runs are under a second); the gate's fault counter (assumed to open at the third Large allocation of a dense load and never to close, and never to open on a sparse one); `wild` and `phase` beyond their Large blocks. Whether the gate stays shut in `wild` and `phase` is therefore **not predicted**: faults of fresh small memory between two Large calls count for the pending block and can exceed its threshold.
