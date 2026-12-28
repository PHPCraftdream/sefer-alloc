# T706 preregistration — bounded ingress slices inside a segment

Written before any T706 measurement. No T706 measurements are included here.

## Question and arms

Does bounding one owner allocation's ingress work to one sidecar slice keep the slowest owner allocation below 1 ms without adding more than 5% to the cost of the same allocation sequence? The aspirational median longest call of 600000 ns is reported, not gated. T705's 16-byte dense untouched cells reached 1.00–1.06 ms because one call could drain a whole segment.

T706 compares six arms: `production`, `bounded-clean`, two independent `bounded-clean` controls, `bounded`, and `diagnostic`. The candidate is `production bounded-ingress-sweep`; production behavior and all T705 gates remain unchanged. `bounded` and `diagnostic` are instrumented oracle arms and do not decide speed.

## Workloads and equal-call contract

Six arms execute the same exact call count for every matched workload: `4096 + 128 * 64 + (4,194,304 / size if dense and position is first or last, otherwise 0)`. The window is the same at 4, 16 and 64 segments: a longer window alone raises a maximum, and the growth gate compares 64 with 4. It is sized for 64 segments of 8 slices, one slice per 16-block refill. Sparse matching records are at most 1024 and fit within the 4096 margin. Each arm runs six samples across 108 workloads: 3888 rows per host, one fresh process per row, left-rotated arm order and 1-based order slot.

Wave construction must match the requested position: dense-first and dense-last each include the complete matching segment (`4 MiB / size` records); sparse waves include the same matching sparse block count as the matched workload. Decoy occupancy and the `none` case retain their T705 positioning contract.

## Capacity budget

Record buffers live outside the allocator under test. A wave buffer holds every block the wave can free (`groups * (4 MiB / size + 2)` dense, `groups * ceil(4096 / segments)` sparse); a fill buffer holds `(groups + 3) * (4 MiB / size + 2) + 4 * REFILL_N` addresses. The harness fails before the measurement when one is too small.

## Completion and instrumentation

The bounded sweep counter counts slices, not completed segments. Both instrumented arms must independently report actual completion from the allocator's reclaimed-record observer: compare the per-window reclaimed-record delta against the known published record count for that workload. Do not infer completion from slices or segment count. Keep sweep slice totals as a separate observer. The diagnostic baseline retains its T705 first-call counter oracle (segments/found); bounded first-call slice evidence is checked only where valid, and is not substituted for actual completion. The observer is instrumentation-only and must compile in supported feature configurations, including `--all-features`/NUMA configurations where the hook is gated off.

## Raw contract

```text
os,host,arm,sample,order,segments,wave,position,size,touched,calls,longest_ns,longest_index,total_ns,published,processed,slices,exhaustion,extra_reserved,build
```

All arms report the same exact `calls` formula above. Only `bounded` and `diagnostic` have `published` and `processed`; all other observer fields on clean/timing arms are blank, and `slices` is additionally blank for diagnostic. Instrumented arms report actual completion and reservation delta; bounded additionally reports slices/exhaustion. Require positive integer times, in-range longest index, and `longest_ns <= total_ns <= calls * longest_ns`.

## Oracles and gates

For bounded runs: no call takes more than one slice; the first call makes progress where the workload promises matching records; all expected published records are actually reclaimed by the end of the window; exhaustion is a 1-based call within the window and is at least the segment count (it can occur before final empty trailing slices). Bounded slice totals are between `segments` and `8 * segments`, and no greater than calls. The diagnostic retains the T705 first-call gate: exhaustion is call 1 iff position is not `first`; otherwise it is not call 1. Both instrumented arms must report positive `published`, `processed == published`, and each other's published count must match per paired workload. `published` exists only on instrumented rows. Reservation difference is `bounded.extra_reserved - diagnostic.extra_reserved <= 1` segment for each pair.

Pair by OS, host, sample, wave, touch, position and size; growth pairs 64 with 4 segments. Validate rotation and never pair by order. Form exact ratios before pooling; use medians of sorted ratios, averaging the two middle values. Do not pool OS, sizes or positions.

| Gate | Candidate | Control | Limit |
|---|---|---|---|
| Growth | `bounded-clean` longest at 64 / same at 4 | `max(A64*B4, B64*A4) / min(A64*B4, B64*A4)` | median ≤ 3/2 |
| Total | `bounded-clean.total_ns / production.total_ns` | `control-a.total_ns / control-b.total_ns` | median ≤ 21/20 |
| Longest | Per-cell median of six `bounded-clean.longest_ns` samples, including first call | — | ≤ 1,000,000 ns |
| Reservation | `bounded.extra_reserved - diagnostic.extra_reserved` | — | ≤ 1 segment |

Growth medians use 72 ratios and total medians use 216 per OS × size × position. Report aspirational-band medians and clean/control individual samples over 1 ms without gating them.

Any invalid data, incomplete completion, observer breach, unmatched pairs, rotation/call-count/build error, or failed control makes the outcome UNDECIDED. Otherwise a candidate or reservation breach is FAIL; all gates passing is GO for this workload only. Preserve raw rows; never impute or discard.

## Measurement failures

Upload partial host CSVs even on timeout. Run aggregation, derivation and verdict upload even if build, measurement or raw download fails. `--measurement-failed` forces UNDECIDED and a nonzero exit.
