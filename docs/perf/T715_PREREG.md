# T715 preregistration — bounded ingress with dense decoy-copy attribution

Written before any T715 measurement. This file specifies gates and workload only; it contains no measurements or results. T706's per-OS/per-regime decision structure is extended to separate touch modes, with `production-fast` substituted for its production-feature build.

## Question and six arms

Does bounded ingress keep the worst cell median of longest owner allocations at or below 1 ms and the same timed sequence within 5% of `production-fast`, for both a single fresh dense publication and a copy-reclaim history? Does the instrumented oracle show whether the longest call is a copy call or another call? This workload-specific gate does not claim performance for other traffic.

Six arms, in this exact rotation order, each have six samples: `production` (build `production-fast`), `bounded-clean`, `control-a`, `control-b`, `bounded`, `diagnostic`. `bounded-clean`, `control-a`, and `control-b` all use the same candidate binary. The `production` arm reports build `production-fast` and requests the `production-fast` feature; the candidate is `production-fast bounded-ingress-sweep`. `bounded` adds `internals bench-internals alloc-stats` to the candidate features; `diagnostic` adds those observer features to `production-fast`. The two oracle arms are diagnostic/instrumented and do not decide speed.

## Workloads and execution contract

Invoke `t715_ingress <4|16|64> <single|copy> <touched|untouched>`; all three arguments are mandatory. Check the emitted `segments,regime,touch,` prefix against the invocation. The owner fills both classes with a volatile first-byte write per fill allocation in `touched`, without that explicit fill write in `untouched`. Neither mode changes the post-allocation write during drains. The request is **64 bytes**, aligned to 16 bytes. No request-class block is remotely freed (`Position::None`). The freer instead publishes blocks from 4, 16 or 64 distinct full 4 MiB decoy segments of 16-byte blocks. The owner waits for publication before draining. The last block in each selected run stays live as an anchor; the first seven slots are excluded from the final publication in both regimes.

- `single`: no warmup. The seven slots stay live. The freer publishes all remaining non-anchor blocks once.
- `copy`: seven untimed waves on those same bases. Wave i frees just slot i per base (i = 0…6), then the owner makes 40,960 untimed allocations before the next publication. The final wave frees exactly the same dense range as `single`. Only this last drain supplies the CSV statistics. The eighth foreign drain triggers the first whole-segment run copy. Later copies cover only newly carved starts; this is not a recurring copy every eighth drain.

The fixed **40,960-call window** (640 batches at a nominal 64 calls per refill) allows repeated ingress opportunities even at 64 segments. It is not a guarantee of completion: the oracles must demonstrate that. Continuing after exhaustion keeps work comparable instead of rewarding a shorter drain with fewer allocations. Each call times only the owner's allocation with `Instant`; the first-byte volatile write, observer reads, publication, setup and warmups are outside the interval. Allocations are retained. `total_ns` sums these intervals, not process wall time; `longest_index` records the first maximum.

Each row is a fresh process, not another run in a persistent process. Per OS × host, the full grid is 3 segment counts × 2 regimes × 2 touch modes × 6 samples × 6 arms = **432 rows and fresh processes**. Rotate arm order left by one per sample and execute every arm/segment/regime/touch cell (touched then untouched within each regime, all six arms per mode) in the declared order; record order as 1–6. Never re-order or pair observations by order slot. Build binaries once per OS in a separate build job, then copy/use those artifacts in run jobs; do not count build processes as measurement processes.

## Raw CSV contract

```text
os,host,arm,sample,order,segments,regime,touch,calls,longest_ns,longest_index,total_ns,published,processed,slices,first_sweep,exhaustion,extra_reserved,copy_segments,copy_records,copy_max_ns,ordinary_max_ns,nonsweep_max_ns,copy_calls,longest_kind,build
```

`calls` is exactly 40960; `longest_index` is zero-based and in range. Longest and total times are positive integers and must satisfy `longest_ns <= total_ns <= calls * longest_ns - longest_index` because each earlier call must be at least 1 ns below the first maximum. `build` identifies the actual binary (`production-fast`, `bounded-clean`, `bounded`, or `diagnostic`; control rows identify `bounded-clean`). Every arm must report `published`, the final wave's actual free count. Require `240000 * segments <= published <= (262144 - 8) * segments` as an aggregate density check for 16-byte decoys; the CSV cannot establish individual base counts. Require equality across all six arms within OS × host × segment count × regime × touch × sample. Clean arms leave all 12 observer fields from `processed` through `longest_kind` blank. Both instrumented arms must supply every field in both regimes, including explicit zeros. No imputation.

## Oracle and failure attribution

The driver checks each instrumented drain independently, including each untimed warmup: reclaimed-record deltas must sum to that wave's publication. The second sweep counter must not change. A bounded call visits at most one slice. Warmups must not copy; their assertions are enforced in-process, not separate CSV rows. Sparse warmups can exhaust before the last slice.

For both final regimes require `processed == published`. `first_sweep` and `exhaustion` are zero-based indices of the first sweep and first cumulative reclamation of `published`, respectively. Require `0 <= first_sweep <= exhaustion < calls`; the first sweep may be delayed, with no refill alignment or fixed spacing assumed. `extra_reserved` is the nonnegative change in segments reserved over the drain.

- Unbounded `diagnostic`: one sweep visits all segments (`slices == segments`), `first_sweep == exhaustion`.
- `bounded`: eight slices per segment, each covering at most 32,768 record positions; the first slice may be partial; `slices == 8 * segments` and `first_sweep + slices - 1 <= exhaustion`.

Classify each call as `copy` (copy-bearing sweep with positive owner `dbg_leaf_copy_totals` deltas; segment and record positivity must agree), `ordinary` (noncopy sweep), or `nonsweep` (no sweep). For sweep count S (`slices` for bounded, one otherwise), class counts are `copy_calls`, `S - copy_calls`, and `calls - S`. Each class maximum is zero if absent and positive if present. Require `longest_ns == max(copy_max_ns, ordinary_max_ns, nonsweep_max_ns)`. Report all three allocation-duration maxima and `longest_kind` (`copy|ordinary|nonsweep`) per instrumented row. Update the index and kind only on a strict increase: the first maximum wins ties and its class maximum must equal `longest_ns`.

Validate the class at `longest_index` against the sweep endpoints and available class counts. `first_sweep` is `copy` in the copy regime and `ordinary` otherwise; a distinct `exhaustion` is `ordinary`. Only nonsweeps can occur outside this inclusive window, but gaps inside it may also be nonsweeps. After fixing the endpoints and winner, require enough distinct later positions for every other tied class to attain its maximum.

Instrumented rows additionally require `sum(class maxima) <= total_ns <= sum(class count × class maximum) - E`, where E is the minimum number of calls in classes tied for the overall maximum (including the winner) forced before `longest_index`. Count fixed earlier calls and place as many remaining calls from those classes as possible in later eligible slots. Each forced earlier call reduces the upper bound by at least 1 ns.

- `single`: `copy_segments`, `copy_records`, `copy_calls` and `copy_max_ns` are zero.
- `copy`: `copy_segments == segments`, `published <= copy_records <= 262144 * segments`, and exactly `segments` copy calls for `bounded` versus one for `diagnostic` (no ordinary sweep).

## Pairing and gates

Derive independently for each OS × regime × touch; do not pool OS, regime, touch, host, segment counts, or samples before forming ratios. Pair by host, sample, segment count, regime, and touch; growth pairs 64 with 4 segments. Pair controls by the same keys, never by order. Use exact ratios and the median (averaging the two middle sorted values when needed).

| Gate | Candidate statistic | Control statistic | Limit |
|---|---|---|---|
| Longest | Maximum, over host × segment cells, of the six-sample median `bounded-clean.longest_ns` | — | ≤ 1,000,000 ns |
| Growth | Median of `bounded-clean.longest_ns(64) / bounded-clean.longest_ns(4)` over host × sample | Median symmetric ratio of control-a/control-b growth | ≤ 3/2 |
| Total cost | Median of `bounded-clean.total_ns / production.total_ns` over host × segment × sample | Median of `control-a.total_ns / control-b.total_ns` over the same cells | ≤ 21/20 |
| Reservation | Maximum paired `bounded.extra_reserved - diagnostic.extra_reserved` over host × segment × sample | — | ≤ 1 segment |

For control growth form each arm's 64/4 longest-time ratio, then divide the larger by the smaller within each host × sample before taking the median. Each stratum has nine absolute cells, 18 growth pairs and 54 total-cost and reservation pairs. Reservation is a signed difference, not an absolute value or a difference of maxima.

Run all four gates separately for `single` and `copy` in both touch modes on each OS (eight independent strata). Require each control statistic to pass its corresponding limit; a failed/invalid control makes the relevant outcome UNDECIDED. A valid complete dataset with passing controls is FAIL if any candidate gate fails, otherwise GO for this workload only. Malformed or missing rows, wrong rotation/build/call count, incomplete publication/reclamation, invalid times, observer breach, or unpaired data yields UNDECIDED (not a candidate FAIL). Preserve raw files and explain validation failures; never drop inconvenient rows.

## Failure handling and attribution limits

Upload partial host CSVs even on timeout. Run aggregation, derivation, and verdict upload even when build, measurement, or raw download fails. A build/run/download failure forces UNDECIDED and a nonzero derivation exit; retain the available partial artifacts and record build, run and download statuses individually in the verdict artifact before invoking derivation with `--measurement-failed`. Do not convert a timeout or missing host into a performance result. Distinguish candidate-gate failures from invalid evidence and control failures in the report. The per-call copy maxima only classify calls where the owner counter delta was observed; they cannot attribute clean-arm maxima, identify work outside that counter, or establish that a measured longest call was caused solely by copying.

## Runtime budget (planning estimate, not a measurement)

The caller reports about 900 seconds including setup for 3,888 processes per host in T706 fork run `52335417016`. At unchanged amortized cost, T715 gives `900 / 3888 × 432 = 100 seconds` per host. With 16-byte rather than 256-byte decoys at equal segment counts, there are 16× as many records. Scaling the entire baseline by 16, including setup and process overhead that need not scale with record count, gives a conservative working estimate of **26m40s** per host. At 24× the baseline, the same grid takes **40 minutes**.

These are planning assumptions, not bounds. Dense final frees can cost more than scaling sparse publication by record count alone. Half the processes also run seven sparse warmups (286,720 extra owner calls each). Fill writes, instrumentation and runner variability can push the mean past the 42-minute run budget (about 5.83 seconds per process), so timeout is possible and yields UNDECIDED. The **50-minute host job** allows 5 minutes for binary download, 42 minutes for the run and 3 minutes for upload and other overhead. Separate OS builds retain 55 minutes each; aggregation retains 20 minutes including a 10-minute raw download cap.

## Amendment before the second run (2026-12-28), written after seeing the first

The first run (fork run 52372178582, commit `a0bd03bfb`) ended in FAIL: on Linux, in
the `copy` regime, the longest call was up to 11.2 ms and grew with the number of
segments. The harness has a defect that explains it. The freeing thread dropped its
list of block addresses, 2 MiB per segment, right after releasing the owner, so the
unmapping ran at the same time as the owner's first timed call. That call maps memory
for the copied records and has to wait for the same address-space lock.

What points to it: only Linux, only call 0, only the regime whose first call maps
memory; one copy handles one segment, yet the time is linear in the number of
segments (0.09 to 0.17 ms each, and the line through 4 and 64 predicts 16 within
12 %). T706 frees its list before the release. This is an inference from the data;
the second run tests it.

Change: the list lives until the owner has finished. Workloads, arms, counts, gates
and limits stay as they are. The first run decides nothing and stays in the report
with its raw rows. There is no third run:

- the longest call falls below the limit in every cell: the defect was the cause, and
  the verdict of the second run counts;
- it still grows with the segments: the explanation is wrong, and FAIL stands.
