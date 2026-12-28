# T705 preregistration — bounded ingress after remote frees

Written after seeing T704 data and before any T705 measurement.

Does `bounded-ingress-sweep` limit the slowest owner allocation without adding more than 5% to the cost of the same allocation sequence?

## Why change the measurement?

T704 remains **FAIL**. On `none`/`last`, two Windows hosts exceeded 1 ms, 12 of 96 growth comparisons failed, 77 of 288 drain-time cells failed and none exceeded the reservation allowance. T704 measured `first` but excluded it from the goals. An immediate hit still drains a whole matching segment, so those goals could miss a slow call even without a search through decoys.

T704 compared unequal work. `process_ingress` normally drains notified segments until a hit or exhaustion. On `last`/`none`, `diagnostic` therefore empties the backlog on call one. `bounded` spends its one-segment budget even on a miss; later allocations can use local blocks without advancing the sweep. The harness added each call's elapsed time to `total_empty_ns` only until cumulative processing reached `segments`. That charged the bounded arm for intervening allocations absent from the baseline sum. T705 times equal call counts and checks exhaustion separately.

Two **historical T704 checks only**, recomputed from raw rows, motivate replication and controls:

- Applying the same worst-of-three `longest_ns` growth rule to mimalloc gives **43/96** breaches (64 segments > 1.5 times 4, matched by OS, host, wave, position, size and touch). A large ratio need not mean a long stall.
- In each of the **288** `none`/`last` cells, including segment count, pool the three `bounded` and three `diagnostic` drain times. Across all 20 balanced label splits per cell, the first triple's median exceeds 1.05 times the other's in 972 of 5760 assignments. Uniform relabeling thus gives **972 / 20 = 48.6 expected breaches**, not a correction to the observed 77. No label splits enter T705.

## Schedule and workload

Use hosts 1–3 on each of `linux` and `windows`. Cross 4/16/64 notified segments, `dense`/`sparse` waves, `first`/`last`/`none` requested-class positions in fill order, 16/64/1024 B requests and **both** `touched` and `untouched` on every arm. The owner writes one byte per fill block only in `touched`. In both modes, the owner makes a volatile one-byte write to each timed allocation after stopping its timer. Remote frees cover every block in dense waves or evenly spaced `ceil(4096 / segments)` blocks per segment in sparse waves. Decoys are 256 B.

Run six arms × six samples × 108 workloads = **3888 rows per host**, one fresh process per row. For samples 1–6, rotate `production, bounded-clean, control-a, control-b, bounded, diagnostic` left by `sample - 1`. Record the 1-based slot as `order`. Each arm occupies every slot once, balancing early/late effects but not eliminating drift or carryover.

- **Clean timing:** `production` is the baseline; `bounded-clean` adds only the bound. `control-a` and `control-b` independently rerun that same `bounded-clean` binary to check repeatability. `build` equals the arm name except both controls record `bounded-clean`.
- **Oracles:** `bounded` and `diagnostic` add `internals`, `bench-internals` and `alloc-stats` to the candidate and baseline respectively. Counters verify drain and reservations; instrumented timings do not decide speed or prove what happened in a particular clean run. Omit page-fault probes on all arms to avoid disturbing call spacing.
- Drop `production-fast` and `diagnostic-fast` because they change more than the sweep, and mimalloc because it cannot isolate this feature. Spend those runs on same-build controls and replication.

Time **4096** owner allocations after the free wave, except `dense` + `first`: use **`4194304 // size + 4096`** on every arm. A hit can supply local blocks and postpone discovery of the decoys. A full segment holds roughly four times as many 16 B blocks as 64 B blocks. At 16 B, the smallest class, a 4 MiB segment holds at most 262144 blocks (261632 with the compact 8 KiB prefix). The 266240-call window covers that capacity plus a tail. T704's 16384-call cap left all 108 dense-first 64 B runs per oracle without exhaustion. Never stop at exhaustion or extend a single arm.

## Raw contract

```text
os,host,arm,sample,order,segments,wave,position,size,touched,calls,longest_ns,longest_index,total_ns,processed,exhaustion,extra_reserved,build
```

Include the first call. `longest_ns` is the maximum individual allocation duration, `longest_index` its first zero-based index, and `total_ns` the sum of all `calls` durations, including calls after exhaustion. Require positive integer times, an in-range index and `longest_ns <= total_ns <= calls * longest_ns` on every row.

Leave `processed`, `exhaustion` and `extra_reserved` blank on **all four clean arms**, including `production`. On both oracles report cumulative notified segments processed over the window, the first **1-based** call reaching `segments` (blank if incomplete), and the increase in `segments_reserved_total` over the **full window**. Unlike T704's snapshot at exhaustion, this counts reservations shifted to later calls in the same window. Require complete drain and check `bounded` processes at most one segment on every call.

## Pairing and gates

Match OS, host, sample, wave, touch, position and size. Match segment count too except for growth. **Validate rotation; never pair by `order`.** Form each ratio before pooling. For each of the 18 **OS × size × position** groups, compute separate candidate and control medians using exact fractions: sort the ratios and average the two middle values without rounding. All limits are inclusive.

| Gate | Candidate | Control | Limit |
|---|---|---|---|
| Growth | `bounded-clean` longest at 64 segments / same at 4 | `max(A64*B4, B64*A4) / min(A64*B4, B64*A4)` | median ≤ 3/2 (1.5) |
| Total | `bounded-clean.total_ns / production.total_ns` | `control-a.total_ns / control-b.total_ns` | median ≤ 21/20 (1.05) |

For each matched pair of control runs at both segment counts, `A4` and `A64` are `control-a.longest_ns` at 4 and 64 segments; `B4` and `B64` are the corresponding `control-b` values. The exact cross-product ratio compares the larger growth factor with the smaller. Genuine shared growth cancels, while run-to-run noise in either direction increases the discrepancy. Swapping A and B cannot change it, so opposite deviations cannot mask each other.

Each growth median uses **72 ratios** (2 waves × 2 touches × 3 hosts × 6 samples; ranks 36 and 37). The control median must be ≤ 1.5. For example, if the candidate and both controls double from 4 to 64 segments in every pair, the control discrepancy is 1 but candidate growth is 2. With valid data and all other gates passing, the verdict is **FAIL**, not **UNDECIDED**.

Each total median uses **216 ratios** (also × 3 matched segment counts; ranks 108 and 109). Use raw times, not adjusted times or ratios of medians. Pooling reduces sensitivity to isolated spikes but can hide regressions on one host, wave, touch or segment count. Retain the paired inputs and report coverage. Never pool OS, sizes or positions.

**Longest call**, unpooled, `first` included: in every cell (OS, host, size, position, wave, touch, segments) the median of the six `bounded-clean.longest_ns` values is at most 1000000 (1 ms). T704 took the worst sample; here one interrupt in any window of the study would then decide the goal, the same defect as the per-cell growth rule. A cost of the allocator that returns in every run (the write into each freed block and its page fault) stays in the median; one seen in fewer than half of the samples does not, so the script also prints how many single samples of `bounded-clean`, `control-a` and `control-b` exceed 1 ms. This rule is easier to pass than T704's: the two T704 breaches (1.02 and 1.18 ms, other samples of those cells 0.51 to 0.74 ms) would pass it.

**Reservation**, unpooled: **every** oracle pair must have `bounded.extra_reserved - diagnostic.extra_reserved ≤ 1` segment.

**UNDECIDED** overrides all other outcomes if either control fails, any drain is incomplete or data are invalid. Reject malformed headers or fields, missing, duplicate or unexpected rows, wrong builds, rotation or call counts, observer violations and unmatched pairs. Preserve raw rows and report reasons; never impute or discard. Otherwise any candidate or reservation breach means **FAIL**; all gates passing means **GO** for this workload only.

## Measurement failures

Each host appends rows as they complete. The measurement step times out before the job deadline to leave time for upload. Even on failure or step timeout, the host attempts to upload any partial CSV.

Aggregation runs even if build or measurement jobs fail or are skipped. Derivation runs even if the raw download fails or finds no artifacts. Missing files or rows invalidate the grid. If the build, measurement or raw download did not succeed, the workflow passes `--measurement-failed` after the raw directory. Python rejects even a complete grid in that case, reports **UNDECIDED** and exits nonzero. The workflow preserves the exit status and attempts to upload the verdict artifact even on rejection.
