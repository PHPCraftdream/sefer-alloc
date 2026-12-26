# P687 research: `large_dense` in four threads — what mimalloc shares, where our faults come from, what to change

Task #637, `OPEN_ITEMS.md` item 174.

Research only: nothing was built, run or dispatched. Product code is read at upstream `main` `3050d0f87`; paths are
relative to the repository root. `core/` = `crates/core/sefer-alloc-core/src/alloc_core/`.

Marks: **[M]** measured (raw logs of P678 and P680), **[S]** read in source, **[C]** computed by replaying the
judge's exact random stream through a model of the allocator, **[G]** guess. `docs/perf/p687/p687_logs.py` prints the
**[M]** numbers, `p687_tables.py` the **[C]** numbers.

## 0. Answer

1. **mimalloc does share freed blocks of these sizes between threads, and this alone explains its lower fault count.**
   [M, S, C] The recorded counts already prove it; no new run is needed for that.
2. **We do not get worse by putting four threads in one process. mimalloc gets better.** [M] With equal fault counts,
   our four threads take as long as the slowest of four processes.
3. **Our 73 faults per replacement are fresh memory taken on a cache miss** (96 %). 4.1 % of the Large allocations miss.
   When they do, the heap's own cache nearly always holds enough idle bytes, but not in one piece that fits, and for 95 %
   of the missed pages another heap holds a span that fits. [C]
4. On Windows a second cost is not a fault at all: **we give memory back during the final frees, mimalloc does not.**
   It is 6.9 % of mimalloc's wall time, where the whole gap is 8.5 % (means of seven machines). [M]
5. **Recommendation:** bring the existing per-heap regions to Windows. No new concurrency, about half the faults, less
   memory, and one thread gains too [C]. Do not build an exchange between heaps now. Linux needs a measurement, not code.

## 1. Does mimalloc share, and what makes its count fall?

Version: mimalloc **3.3.2** (commit `30b2d9d8`), from `libmimalloc-sys` 0.1.49 / `mimalloc` 0.1.52 in `Cargo.lock`. Its
`build.rs` takes v3 unless the feature `v2` is on, and we do not enable it.

### 1.1 The mechanism [S]

- A block above 512 KiB is a page of its own, cut from a 1 GiB arena in 64 KiB slices (`types.h:416-431`,
  `arena.c:978-998`). These blocks are 98.6 % of the bytes of this load.
- Such a page is full at birth, so it is made ownerless at once (`page.c:1034-1037`, `:388-390`). The source gives the
  reason: "to allow for sharing of memory between theaps".
- Its free goes straight to the arena: `free.c:57-87`, `:357-382`, then `arena.c:1276-1283` sets the free bits.
  Any thread can take the slices from that moment.
- A thread starts its search at its own place, but it walks every chunk used so far before it touches a new one
  (`arena.c:398-402`, `bitmap.c:1221-1234`, `:1763-1837`).
- The purge delay is 1000 ms (`options.c:140`, `:149`; `arena.c:2020-2082`). Every P678 run is shorter.

So the exchange is the shared arena bitmap. It is not the reclaim of abandoned pages: that serves blocks up to
512 KiB, 1.4 % of the bytes.

### 1.2 The recorded counts say the same [M]

Windows, P678, medians of 15 runs.

| | mimalloc | `production-fast` | the same, 3 GiB budget |
|---|--:|--:|--:|
| churn faults, four processes, sum | 268,147 | 336,249 | 336,248 |
| churn faults, four threads | 169,258 | 362,782 | 336,228 |
| spread of the four-thread count over the runs | 145,394 to 191,335 | 362,775 to 372,455 | 336,220 to 336,232 |
| all faults x 4 KiB, four threads | 1708 MiB | 2468 MiB | 2364 MiB |
| peak memory, four threads | 1708 MiB | 2248 MiB | 2248 MiB |

1. **Our heaps simply add up.** Once the budget is out of the way, four threads and four processes differ by 20 faults.
2. **mimalloc's do not:** 99,000 faults fewer in one process.
3. **Its count depends on how the threads interleave.** With one thread it repeats within 5 faults, with four it
   spreads over 46,000. That needs state shared between the threads. Ours, with the 3 GiB budget, repeats within 12.
4. **Every mimalloc fault is a first touch:** faults times 4 KiB equal the peak. It returned nothing, so purge timing
   plays no part.

### 1.3 The count follows from the source [C]

I modelled the arena (chunk bins, first fit, start by thread number, size rounding, 4 MiB pages for small blocks) and
replayed the judge. Nothing is fitted; two start values are assumed (size of the arena header, thread number 1).

| churn faults | model | recorded |
|---|--:|--:|
| streams 0 / 1 / 2 / 3, one process each | 89,000 / 39,793 / 80,448 / 58,077 | 89,451 / 40,164 / 80,208 / 58,324 |
| four threads, one shared arena | 149,000 to 202,000 | 145,000 to 191,000 |
| four threads, an arena each | 267,000 | 268,147 (four processes) |

**Why sharing helps:** the four heaps do not peak together. Their own live peaks add up to 1465 MiB; the peak of the
sum is about 1150 MiB (1125 to 1294, depending on the timing). A shared pool grows to the second number, separate heaps
to the first.

**Linux is the same story in 2 MiB pages** [M]: mimalloc's churn faults fall from 553 (four processes) to 312-348, its
peak from 2210 to 1754 MiB. Ours stay at 4,225 against 4,185-4,208, and 1806 against 1799 MiB.

### 1.4 The alternatives

| alternative | verdict | evidence |
|---|---|---|
| purge or decommit timing | rejected | nothing is purged within 1000 ms; faults equal the peak |
| commit granularity | rejected for the count | mimalloc commits per block on Windows (`arena.c:235-242`, `:355`), but a commit is not a fault, and the count equals touched memory |
| first touch on Windows | it is the unit of cost, not the cause | our 64 KiB pages make a page cheaper (0.32 to 0.45 us against 0.48 to 0.88, one thread, two-point fit [C]); the counter still counts 4 KiB pages |
| address-space lock | small | equal fault counts, 3 GiB budget: four threads against the slowest of four processes +5, -3, -3 % (Windows), +2, +4, +7 % (Linux) [M] |
| cores, L3, bandwidth | real, but it hits both allocators in both layouts | it cannot change a fault count; it is the best candidate for the *warm* loss, see 1.5 |

mimalloc's four threads are 15 to 26 % *faster* than its slowest process on Windows and 14 to 17 % on Linux [M].

### 1.5 The warm loss is a different one

With four separate processes nothing can be shared, and we still lose 10 to 19 % on Windows (`proc4warm`). User time
is higher there (121.5 against 105.5 ms, 125.0 against 101.5, 215.0 against 199.2); kernel time is higher on one machine
of three [M].

A possible reason is reuse order. In the warm cell mimalloc hands out memory that was written more recently: the median
distance between two writes of the same place is 20 to 33 % shorter, and 61 to 86 % of the writes fall within a quarter
of a 32 MiB L3, against 53 to 73 % for us [C]. That this costs the measured time is a **guess**.

## 2. Where our 73 faults per replacement come from

The model follows `windows_large_span` (`core/large/alloc_core_large.rs:49`), best fit within twice the size
(`core/large/alloc_core_large_cache.rs:111-154`), the retention limit (`core/large/large_cache_adaptive.rs:437-492`) and
the 768 MiB budget
(`crates/core/sefer-policy/src/policy/large_thp_runtime/state/peak_retention_budget.rs:18`). It reproduces the recorded
cache hits **exactly** (952, 946, 935, 939 for the four streams) and the recorded shares (384, 192, 416, 320 MiB). Faults
come out 1.2 to 1.8 % low, because blocks below 253 KiB are not modelled.

| part (four threads, 5,000 replacements) | faults | per replacement |
|---|--:|--:|
| each heap's own live peak above its fill | 107,800 | 21.6 |
| fragmentation that remains even if free neighbours merge | 78,500 | 15.7 |
| **spans cannot be split or merged** | 145,100 | **29.0** |
| the 768 MiB budget (362,782 - 336,228, measured) | 26,600 | 5.3 |
| blocks below 253 KiB, headers | 4,800 | 1.0 |
| **sum** | **362,800** | **72.6** |

mimalloc's 34: about 6 from the peak of the *summed* live bytes, 28 from fragmentation. In four processes: 22 and 32.

- 3,922 Large allocations in churn, 161 misses. Those misses are 96 % of the faults; the rest is the untouched tail of
  reused spans.
- At a miss (weighted by pages) the own cache holds 129 MiB idle on average, all four caches 581 MiB. In 97 % the own
  idle bytes would be enough in total. In 29 % a span larger than twice the size lies idle in the own cache.
- **Per-heap floors do not matter here.** All shares together use up the 768 MiB, and lifting the limit changes 7 % of
  the faults. That is why P680 saw no effect in time.

**The gap in time, seven Windows and five Linux machines, in % of mimalloc's wall time [M]:**

| | fill | churn | final frees | rest | sum |
|---|--:|--:|--:|--:|--:|
| Windows, 4 threads | -11.8 | +11.2 | **+6.9** | +2.3 | +8.5 |
| Linux, 4 threads | -3.7 | +9.1 | +0.1 | +0.8 | +6.3 |
| Windows, 1 thread of 1 GiB | -15.9 | -11.6 | +3.8 | -0.1 | -23.8 |

The machines differ: EPYC 9V45 and 7763 stand at +18 and +23 % in P678, Xeon 8573C at -4 %. **The AMD classes on
Windows are the ones above 1.10.** On Linux every machine is between +4.5 and +8.6 %.

## 3. The cheap observation before any code

The hypotheses are already separated by 1.2. What is still worth one small run is whether **the judge's four random
streams are typical**, because they are fixed and every candidate below is judged on them. The knob exists:
`P678_THREAD` shifts the streams (`examples/p675_mt_g1.rs:378`). One Windows machine, `large_dense 4`, builds
`production-fast` and `mi`, three repeats, **only the churn faults are read**.

Predictions, fixed before the run [C]: smallest to largest over 27 modelled runs (nine interleavings, three costs of a
fault), median in brackets. Stream 0 is recorded. The rules are in `P687_CHURN_FAULTS_PREREG.md`.

| `P678_THREAD` | ours | mimalloc | medians, ours / mimalloc |
|---|--:|--:|--:|
| 0 (recorded) | 363,000 to 372,000 (363,000) | 145,000 to 191,000 (169,000) | 2.1 |
| 4 | 482,000 to 498,000 (484,000) | 240,000 to 312,000 (269,000) | 1.8 |
| 8 | 398,000 to 431,000 (401,000) | 200,000 to 260,000 (218,000) | 1.8 |
| 12 | 382,000 to 415,000 (389,000) | 217,000 to 271,000 (237,000) | 1.6 |
| 16 | 452,000 to 468,000 (452,000) | 222,000 to 251,000 (230,000) | 2.0 |

- Ours is a range too: the four heaps race for the 768 MiB budget, so the timing decides who gets the last share.
- If the model fails, the fault numbers of section 4 are void.
- An extra arm at no cost: the same `mi` binary with `MIMALLOC_PURGE_DELAY=-1`. Prediction: no change. A change would
  mean that I missed a purge.
- The recorded streams look like the worst of the five for us, so a wall-time verdict should use several.

## 4. Candidates

All fault numbers [C]. Times are the fault change times the price per page fitted from P678 (0.44, 0.47, 0.70 us) plus
the final frees; they are **estimates**, three machines, no interval. "Other streams" = means over 10 sets of four
heaps and 40 single heaps not used by the judge.

| | today | 1. wider reuse | 2. regions on Windows | 3a. hand over | 3b. one region set per process |
|---|--:|--:|--:|--:|--:|
| churn faults, judge, 4 threads (mimalloc: 169,000) | 358,000 | 283,000 | 186,000 | 300,000 | 68,000 |
| the same, other streams | 433,000 | 399,000 (-8 %) | 241,000 (-44 %) | 365,000 (-16 %) | 143,000 (-67 %) |
| one heap of 256 MiB, other streams | 100,700 | 91,500 | 60,300 | 98,200 | 60,300 |
| peak MiB, judge, 4 threads (mimalloc: 1708) | 2224 | 2015 | 1771 | 2215 | 1310 |
| time / mimalloc, cold cell | 1.12 | 1.02 to 1.05 | 0.89 to 0.96 | 1.00 to 1.02 | 0.78 to 0.89 |
| time / mimalloc, warm cell | 1.09 | 1.05 | 1.04 | 1.04 | 1.02 |

To bring the worst machine (EPYC 7763, 1.25) to 1.10 by faults alone, a change must remove about 140,000 of the
363,000; if it also removes the cost of the final frees, about 70,000.

### Candidate 1: reuse a span up to four times the request while the density gate is open

- **Mechanism.** `LARGE_CACHE_SIZE_FACTOR` is 2 (`core/alloc_core/alloc_core_impl.rs:159`), used in the best fit and in
  the learning rule (`large_cache_adaptive.rs:231`). Use 4 in dense heaps, under a feature of `production-fast`.
- **Memory.** Lower peak. Even without the gate the sparse scenarios stay within 0.5 MiB of today's resident Large memory.
- **Concurrency.** None. No atomic, no new ghost rule; tests that pin the factor need the second value.
- **One thread.** Fewer faults in 34 of 40 streams.
- **Honest limit.** The judge flatters it: -21 % on its streams, -8 % on others. It does not bring the 7763 to 1.10
  (estimate 1.14). It is a stopgap, and candidate 2 replaces it.

### Candidate 2 (recommended): the per-heap regions on Windows

- **Mechanism.** `large-region` already cuts Large blocks from 256 MiB regions with best fit and merging, behind the
  density gate, but only on Linux (`core/large/region/region_block.rs:49-52`). This removes the 29.0 of section 2.
- **Work.** Reserve the region with 64 KiB pages (`try_reserve_aligned_prefer_64k_pages`) instead of asking for huge
  pages (`region_block.rs:25-28`). Return idle pages without losing the commit: today's purge
  (`region_retention.rs:183`) would decommit on Windows and need a commit again. A discard call that keeps the commit is
  a new small primitive in `aligned-vmem`; its price is **not known**.
- **Memory.** Lower resident peak in dense programs, none in sparse ones (the gate stays shut). Commit charge rises in
  steps of 256 MiB; peak commit must be measured.
- **Concurrency.** None: owner-only, no atomics. The region rules (`large-region/unlink-before-reuse`,
  `purge-before-share-return`) and tests apply; new are the Windows tests and the primitive.
- **One thread.** Fewer faults in 39 of 40 streams. Reuse order also moves to mimalloc's level (65 to 89 % within a
  quarter of the L3), which may help the warm cell [G].
- **Risk.** At thread exit all regions are unmapped, more memory at once than today. The timer mostly misses that; a
  program does not. Linux also shows one bad cell: one warm heap at 1.17 of mimalloc.

### Candidate 3: exchange between heaps

- **3a, hand over instead of release.** A span the cache evicts or refuses goes to one process-wide list (at most
  512 MiB) instead of the system; `alloc_large_slow` looks there before it reserves. It removes the cost of the final
  frees and some faults. After the last free up to about 490 MiB more stays until some heap's next decay tick. It does
  nothing on Linux, where dense blocks live in regions, and becomes useless on Windows after candidate 2.
- **3b, one region set for the process,** behind a lock. The largest gain, and the only one that helps Linux (estimate
  0.99 to 1.04 instead of 1.065).
- **Protocol (both).** Old owner: unlink the route, finish the state word, then put the memory under the lock. New
  owner: take it under the lock, then write the header and register. The lock carries the ordering; the header is
  written outside it. The existing `ShardLock` shape does not allocate.
- **Verification.** One loom model with three threads (old owner, new owner, a foreign free at the same address). About
  four ghost rules: unlink before hand-over, storage touched only under its guard, THP charge returned before
  hand-over, bytes released before their share returns. Fixtures and mutants for each, inventory scopes,
  `Invariant-Check` trailers, `ghost-zero-cost`. 3b adds thread exit, teardown, purge under the lock, and `fork`.
- **One thread.** 3a changes the count by -3 %, 3b equals candidate 2. A list that takes *most* idle spans (32 MiB
  private) would cut the judge's faults to 163,000, but costs one heap 2 to 8 % more.

## 5. Recommendation and thresholds

1. Run the observation of section 3 (P687).
2. If the model holds, build candidate 2 as an opt-in trial and **judge the counts first**:
   - continue if `four256` has at most 200,000 churn faults (predicted 191,000) and `one256` at most 70,000;
   - stop if `four256` stays above 250,000.
3. Then time, several streams, at least twelve Windows hosts with both AMD classes: upper bound at most 1.10 of mimalloc
   in `large_dense` with 4 threads, and one thread not slower than today (upper bound 1.02).
4. **Do not build candidate 3 now.** Proof that it is not needed: after step 3 the upper bound is at most 1.10 on every
   class on Windows, and Linux holds the same bound as it is. Linux probably does already (five machines, at most
   +8.6 %), but no series was large enough. If a class stays above 1.10, choose 3b, not 3a.
5. Candidate 1 only if candidate 2 is postponed.
6. **Doing nothing is right** if the count run shows that the judge's streams are the exception and the AMD classes on
   Windows have an upper bound of at most 1.10 over several streams with today's code. I do not expect it: our count is
   1.6 to 2.0 times mimalloc's on the other streams too.

## 6. What I could not establish

- Times of any candidate. The page prices come from two cells per machine, with a scatter larger than some effects.
- The cause of the warm loss (1.5).
- The price of returning region pages on Windows while keeping the commit, and the peak commit charge.
- The model covers this judge and the Large blocks of `large`, `wild` and `phase`, no real program.
