# P659: where `production-fast` loses `large_dense` to mimalloc on Windows

Task #595, 2026-12-23. Read-only research: nothing was built, run or dispatched. Paths are relative to the
repository root, tree at `a1d5e866b`. "7763", "9V74", "9V45", "8573C" are hosted CPU classes. "Window" is the
part of a launch the judge times. Marks: **[M]** measured (recorded data), **[R]** replay of the request stream,
**[I]** inference.

## 0. Answer

1. The gap is kernel time, in two halves of nearly equal size [I, from M and R]:
   - **more fresh memory:** 502,133 page faults against 453,406, 10.7 % more [M];
   - **memory given back inside the window:** 1,079 MiB at the final frees [R, confirmed by counters]. mimalloc
     gives nothing back there: its purge delay is 1000 ms, a launch lasts 0.25 to 0.67 s.
2. Over the whole process Sefer already uses less CPU: 0.911 of mimalloc, pooled [M]. mimalloc pays after the timer stops.
3. **Cheapest change that should reach the goal: 64 KiB pages for fresh Large mappings, behind the existing density
   gate.** Predicted 0.82 to 0.87 of mimalloc [I]. Sparse programs keep their memory: the gate stays closed there [R].
4. `windows-large-spans` alone: about 1.09 [I], just inside 1.10; it also removes the memory excess. Both: 0.74 to 0.79.

## 1. The gap by CPU class [M]

Mean per launch, `sefer_default` (base and base again) / `mi`, difference in brackets. User, kernel and cycles are
read after the process has ended, so they include start and exit. The window does not.

| class (jobs) | window ms | user ms | kernel ms | 10^6 cycles | whole-process CPU ratio |
|---|---|---|---|---|---|
| 7763 (3) | 319 / 267 (+53) | 149 / 145 (+4) | 208 / 246 (-38) | 870 / 954 (-84) | 0.913 |
| 9V74 (2) | 314 / 267 (+48) | 146 / 150 (-4) | 199 / 226 (-27) | 894 / 978 (-85) | 0.913 |
| 8573C (1) | 671 / 582 (+90) | 394 / 374 (+20) | 326 / 426 (-100) | 1655 / 1835 (-180) | 0.902 |

| same in every class | Sefer | mimalloc |
|---|---|---|
| page faults | 502,133 | 453,406 |
| peak working set, MiB | 1957.2 | 1767.7 |
| end working set, MiB | 878.2 | 1767.3 |
| peak commit, MiB | 2041.9 | 1838.6 |

- **The window gap is kernel time [I].** User time is about equal. Window minus user time leaves 171 against 122 ms
  (7763), 168 against 117 (9V74), 278 against 208 (8573C).
- **CPU outside the window** (cycles over the clock rate, minus the window): 37 against 124 ms on 7763, 30 against
  110 on 9V74, 48 against 216 on 8573C. mimalloc collects by force at process end (`mi_process_done`, `init.c:1168`)
  and so decommits its 1767 MiB there [I, from code].
- **Memory rule:** today's peak is 1.107 of mimalloc's and 190 MiB above it: outside "1.10 and 64 MiB" against mimalloc.

## 2. What the scenario does [R]

I used the stream generator and cache model of `docs/perf/p646/p646_replay.py` and added 4 KiB faults, 64 KiB pages,
finer spans, the gate and pages released. My additions are scratch scripts, not committed. Seed 1, as in the judge:
187 blocks fill 1 GiB, then 5,000 free-and-allocate pairs, then all are freed. 4,040 allocations are Large.

The model matches recorded counters it was not fitted to:

| scenario | build | Large mappings, model | recorded (small segments included) | releases, model / recorded |
|---|---|---|---|---|
| `large_dense`, `large` | today | 188 | 193 | 103 / 103 |
| `large` | `windows-large-spans` | 220 | 225 | 50 / 50 |
| `wild` | today; finer spans | 277; 309 | 299; 331 | 77 / 77; 53 / 53 |
| `phase` | today; finer spans | 572; 525 | 642; 596 | 316 / 316; 269 / 270 |

Peak working set of `large_dense`: 1939 MiB against 1957 recorded; end 860 against 878; commit 2012 against 2042.

| `large_dense` | cache hits | fresh maps | pages first touched | pages released in the window | peak / end working set MiB |
|---|---|---|---|---|---|
| today | 3,852 | 188 | 496,349 | 276,240, all at the final frees | 1939 / 860 |
| finer spans | 3,820 | 220 | 472,166 | 129,339 | 1753 / 1339 |
| gated 64 KiB pages | 3,852 | 188 (182 with 64 KiB) | 497,593 | 276,960 | 1944 / 862 |
| both | 3,820 | 220 (214 with 64 KiB) | 473,089 | 129,616 | 1757 / 1342 |
| retention budget 2 GiB, not 768 MiB | 3,852 | 188 | 496,349 | 55,326 | 1939 / 1723 |
| merged regions, best fit, no limit | 3,864 | - | 386,824 | 0 | 1511 / 1511 |

- **The cache releases nothing during the 5,000 pairs**, so the hit rate is not the problem. The causes are the 4 MiB
  rounding, which fills more memory, and the final return above headroom plus the 768 MiB share.
- My mimalloc model gives 428,000 to 433,000 pages, 5 % below the recorded 453,406; I use the recorded number.
- **Seed matters for finer spans:** the median over 12 seeds is 34,000 pages fewer and 70,000 releases fewer than
  today. Seed 1 gives 24,000 and 147,000, so the judge flatters them.

## 3. Price of a page on hosted Windows [M]

From the P644 probe artifacts (runs 51267960611 and 51270640877: one region at a time, 200 repeats) and P653. The
artifacts are not in the repository and expire 30 days after the runs; they should be committed.

| us per 4 KiB page | 9V45 | 8573C |
|---|---|---|
| first touch, 4 KiB pages, 32 MiB region | 0.415 | 0.786 |
| first touch, 64 KiB pages, 32 MiB region | 0.240 | 0.398 |
| `MEM_RELEASE` of touched memory, 4 KiB / 64 KiB pages | 0.088 / 0.084 | 0.140 / 0.139 |
| `MEM_DECOMMIT` of touched 4 MiB | 0.215 | 0.317 |

- **Saving per page in the judge**, `grow1k`, P653: 0.166 (7763), 0.163 to 0.167 (9V74), 0.50 to 0.52 (8573C).
  Where only 7/8 of the segments had 64 KiB pages, the first two rise to 0.19.
- **Why the fault counter does not fall:** it counts pages. For 16,384 pages touched in order, tracing saw 1,504 fault
  events with 4 KiB and 1,024 with 64 KiB pages: Windows already groups ordered faults. The gain is less work per page.

**Split of the gap [I].** With the probe's prices, 8573C: 38 ms for extra fresh pages plus 39 ms for the release, 77
of 90 ms, with nothing fitted. For 7763 and 9V74 there is no probe. Fitted with the 9V45 ratio of the two prices:
45 % fresh pages and 55 % release, at 0.44 to 0.49 us per fresh page and 0.09 to 0.10 us per released one.

**The release half depends on the test's length [I]:** past one second mimalloc's purge falls inside the run.

## 4. What each candidate can remove

Ratio to mimalloc, pooled over the six recorded jobs; today 1.184. All ratios are inference: replay counts times
section 3 prices. The range is the spread of the measured saving per page, not a confidence interval.

| candidate | predicted | memory of dense programs | sparse programs, peak working set (`large` 25, `wild` 56, `phase` 236 MiB now) |
|---|---|---|---|
| (a1) 64 KiB pages for Large, always | 0.82 to 0.87 | peak +5 MiB | **+197, +197, +107 MiB: breaks the rule in all three**; with finer spans +127, +82, +72, still a breach |
| (a2) the same behind the gate | 0.82 to 0.87 | peak +5 MiB | unchanged: the gate takes 7, 12, 21 samples and never opens |
| (b) budget 2 GiB, not 768 MiB | 1.10 to 1.11 | peak same; **about 860 MiB more kept after the last free** | peak same, at most 8 MiB more kept |
| (c) shared regions with 64 KiB pages, idle limit 1 GiB | 0.72 to 0.76 | peak 1511 MiB, the lowest | unchanged behind the gate |
| (d) `windows-large-spans` | 1.09 | peak 1753 to 1772 MiB, equal to mimalloc | slightly lower; commit 0.36 and 0.31 of today in `wild` and `phase` [M] |
| (a2) + (d) | 0.74 to 0.79 | peak as (d) | as (d) |

- **Safety margin of (a2):** 1.10 needs 0.04 to 0.06 us saved per page, 1.00 needs about 0.10 on AMD and 0.18 on
  8573C. The measured saving is 0.16 to 0.19 and 0.39 to 0.51.
- **(b) can never reach 1.00:** with every release removed the ratio is still about 1.09. It lowers no cost, it
  only moves it behind the timer. The budget is also shared with the small-segment pool.
- **(c), hidden costs:** idle memory goes back by `MEM_DECOMMIT`, 2.3 to 2.4 times dearer per page than `MEM_RELEASE`.
  Windows charges commit for a whole region, or needs separate commit calls, undocumented with `MEM_64K_PAGES`.

**A Windows equivalent of `mincore`: yes, `K32QueryWorkingSetEx`.** It takes an array of addresses of the own
process and marks each page as in the working set or not, 16 bytes per page, no privilege.
- Cost: one paper gives 0.47 us per call against 2.04 us for `mincore`; I found no figure for batches of addresses.
- The gate needs about 64 addresses spread over the block, 6 times in `large_dense` and 7 to 21 times in the sparse
  scenarios. At an assumed 5 us each this is below 0.3 % of `large`.
- A page trimmed under memory pressure counts as absent, so the gate errs towards "sparse", the safe side.

## 5. Ranking

| # | change | place | risk | reuse |
|---|---|---|---|---|
| 1 | (a2) gated 64 KiB pages | see below | low to medium | gate logic as it is; `try_reserve_aligned_prefer_64k_pages` takes any multiple of 64 KiB, so both span roundings fit |
| 2 | (d) `windows-large-spans` | `core/large/alloc_core_large.rs:40`, built | low; one growth scenario was 1.087 against 1.05, retest queued | all of it; adds to 1 |
| 3 | (c) regions on Windows | `core/large/region/region_block.rs:26`, `:51`, `region_retention.rs` | high: commit, decommit and recommit handling is new | run map, routes, gate |
| 4 | (b) larger budget | `crates/core/sefer-policy/src/policy/large_thp_runtime/state/peak_retention_budget.rs:18` | memory price for every program with a peak | one constant |

`core/` = `crates/core/sefer-alloc-core/src/alloc_core/`. (a1) is not ranked: the memory rule rejects it.

**Work for change 1**
1. `core/config/dense_large_gate.rs:117`: allow the gate on 64-bit Windows with `windows-64k-pages` (now Linux only).
2. `crates/platform/aligned-vmem/src/api/residency/resident_pages.rs:13`: a Windows body (now `None` there).
3. `core/large/alloc_core_large.rs:752`, `:764` and the retries `:784`, `:794`: ask `fresh_mapping` **before** the
   reservation, because the page size is fixed by that call. On Linux the gate is asked after it
   (`core/alloc_core/mem/advise_fresh_large.rs:141`), and off Linux that function returns at `:119`.
4. `crates/platform/sefer-platform/src/os.rs:277`: a variant of `reserve_small_64k_pages` with a length, and a counter.

**Remaining risk:** a program that turns sparse keeps cached 64 KiB spans until they are released; a sparse touch
there costs up to 16 times the memory. On Linux the same gate accepts 2 MiB pages.

## 6. The experiment that decides between 1 and 2

No gate code yet: in the replay the gate opens after two samples and covers 182 of 188 mappings.

- **Code variant (throwaway trial branch, one commit X on top of `05f47952de13b1ea355f43aa518ab3a27e7d88ad`):**
  feature `windows-large-64k-probe`, implying `windows-64k-pages`. Under it, `Segment::reserve(usable)` at
  `alloc_core_large.rs:752` and `:784` becomes a new `Segment::reserve_large_64k_pages(usable)`, that is
  `try_reserve_aligned_prefer_64k_pages(usable, SEGMENT)` with the same counters. Nothing else changes, no gate.
- **Tool:** `p651_pair.yml`, Windows, 6 hosts, both refs X.
  - base features: `production-fast windows-large-spans`
  - head features: `production-fast windows-large-64k-probe`
  - `base/mi` then judges change 2, `head/mi` change 1, `head/base` compares them on the same hosts.
- **Scenarios:** `large_dense large`.
- **Preregistration:** `{"note": "p659 large 64k pages against finer spans, windows", "os": "windows", "kind": "opt-in",
  "target": ["large_dense"], "target_ratio": "head/mi", "target_bound": 1.00, "memory": "reported", "max_runs": 2}`
- **Activation counter:** `win64k_reservations` of the diagnostic record: 188 in the head in both scenarios, 0 in the
  base. `seg_reserved` / `seg_released`: 193 / 103 in the head, 225 / 50 in the base. The peak of `large` in the head
  should be near 220 MiB; this shows the pages in use and is not a verdict.
- **Prediction:** `head/mi` 0.82 to 0.87, `base/mi` 1.09, `head/base` 0.75 to 0.80.

| result in `large_dense` | next step |
|---|---|
| `head/mi` upper bound at most 1.00 | build change 1 with the gate; keep change 2 beside it |
| **`head/mi` point at or above 1.00: refuted** (the pages save under about 0.10 us each) | drop change 1; take change 2 if its upper bound is at most 1.10, else design regions |
| in between | second dispatch, then as refuted |

If the counter is not 188 the run says nothing. The gated feature later needs its own series: eight scenarios, memory guard.

## 7. What I could not establish

- In-window kernel and user time of the timed arms: the pair tool overwrites the judge's values with whole-process ones.
- Prices per page on 7763 and 9V74: the split there is a fit. 8573C is one job; other classes have none.
- Whether 64 KiB pages also speed up the roughly 6 million repeated writes to resident pages; not counted.
- How often a fragmented machine lacks contiguous 64 KiB blocks; Windows then falls back to 4 KiB pages silently.
- `windows-large-spans` in `large_dense`: never measured. The queued retest does not include this scenario.

## 8. Question for the owner

**Should the test also show the time a program spends after its last operation?**
- **Context:** the clock stops when the last block is freed. Sefer has by then returned 1,079 MiB to Windows;
  mimalloc returns its memory while the program closes, which is not counted. With all processor time counted, Sefer
  uses 9 % less than mimalloc; by the clock it needs 18 % more.
- **Options:** (a) keep the clock as it is; (b) keep it for the verdict and print the total processor time, already
  recorded, beside it; (c) judge by the total.
- **Recommendation:** (b). Real programs notice both, and (c) would hide a real delay. Change 1 is useful under every
  option: it lowers the cost itself and does not move it.

**Sources:** [VirtualAlloc2](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc2),
[QueryWorkingSetEx](https://learn.microsoft.com/en-us/windows/win32/api/psapi/nf-psapi-queryworkingsetex),
[Page Cache Attacks](https://arxiv.org/html/1901.01161v1) (0.47 us, seen as a search excerpt).
mimalloc: `libmimalloc-sys` 0.1.49, v3 sources (`options.c:140`, `arena.c:2059`, `init.c:1149`).
