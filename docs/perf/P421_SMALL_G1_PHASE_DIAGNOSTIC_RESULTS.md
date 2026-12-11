# P421 — Small G1 scenarios: phase diagnostic results (measurement-only)

**Status: measurement-only `bench` evidence.** This report documents one dispatch of the P421 slot (`docs/perf/p418/p418_slot.yml`, design in [`P421_SMALL_G1_PHASE_DIAGNOSTIC_DESIGN.md`](P421_SMALL_G1_PHASE_DIAGNOSTIC_DESIGN.md)). It changes no runtime code and no shipped default. Companion digest CSV: [`P421_SMALL_G1_PHASE_DIAGNOSTIC_RESULTS_summary.csv`](P421_SMALL_G1_PHASE_DIAGNOSTIC_RESULTS_summary.csv); per-run records (gzip), host identity, binary hashes and the digest script are under `docs/perf/p421/`.

## 1. Question and scope

Task #389 (owner decision of 2026-12-10: run the diagnostic). P418 left open where the time gap to mimalloc in the five small G1 scenarios is spent. The judge now records, in a separate diagnostic build, `getrusage` deltas (minor faults, major faults, user time, system time) between phase boundaries of each scenario. This dispatch measures all five small scenarios once, with two builds: a clean binary (the only source of paired time) and a diagnostic binary (counters only).

**Entry point under test:** direct allocator calls from the G1 judge (`examples/g1_wild_judge`), arms `sefer` and `mi`; not a `#[global_allocator]` chain. The diagnostic build is `production internals bench-internals alloc-decommit` with `WJ_PHASE_DIAG=1` at build time; the clean build is `production internals` with the variable unset (every marker compiled away).

## 2. Run and source identity

- CI run `48570213359` (manual dispatch of the slot copied over the measurement workflow on the throwaway branch `p421-slot-20261210`, kept on the remote as source identity). Slot source commit `54c32a5da58d4f6b22431a8eb6c92da8e0683e9e`, which is the judge change of the P421 pull request head `98b07e05c848649720da65326eb6f1dda7dc5c06` plus the slot file as the workflow; no PMU host (`pmu_host=false`, so no `perf stat`; no Callgrind step in this dispatch).
- One job and one host per scenario, **different hosts per job** (CPU model in the tables); paired comparisons are valid only inside a job and the jobs are never pooled. THP `madvise` on every host.
- Per job: smoke of both binaries and both arms for all five scenarios (strict, exactly one record, expected arm and scenario, positive peak RSS; the diagnostic smoke requires nonzero `phase_deltas` for `grow64`/`sefer`); 20 clean paired repetitions with rotated launch order; 2 diagnostic repetitions per arm with rotated order (each arm leads once; order file `diag_order.txt`). No failed or invalid launch; every job succeeded.
- Records are stored per job as gzip (`raw_clean.jsonl.gz`, `raw_diag.jsonl.gz`, source SHA-256 beside them), one judge record per line with the repetition number injected as the first key; no binary is included. Probe cost (wall time of one run, clean against diagnostic binary) is in `probe_cost.txt` of each job: the two binaries differ by a few percent per run, so counters from the diagnostic binary are not a timing source.

## 3. Method

Clean series: per-repetition ratio sefer / mi of root `ns_per_op`, geometric mean, two-sided Student-t 95% interval over 20 log ratios. Diagnostic series: process counters between boundaries (`getrusage(RUSAGE_SELF)`: user and system time in microseconds, minor and major faults); both repetitions are listed, there is no interval. `phase_deltas` are process-wide cumulative counters, **not** `ns_per_op`: in `grow64` the free interval also contains the smaps sampler work that the clean `ns_per_op` excludes (both arms run the same sampler). Every table is generated from the committed records by `docs/perf/p421/p421_results_digest.py`.

<!-- BEGIN GENERATED P421 RESULTS (docs/perf/p421/p421_results_digest.py, verbatim) -->
### Generated P421 measurement digest (recomputed from committed per-run records)

**Clean series** (only source of paired time): per-repetition ratio sefer / mi of root `ns_per_op`, geometric mean, 95% Student-t interval over 20 pairs; one job and host per scenario, hosts are NOT pooled.
**Diagnostic series** (never a timing source): process counters from `getrusage` between phase boundaries, two repetitions per arm (arms rotated so each leads once); values in ms (user, system) and minor faults; both repetitions are shown, there is no interval.

#### Clean series: sefer / mi

| scenario | host CPU | pairs | sefer/mi time [95% CI] | sefer/mi peak RSS | faults sefer / mi (median) |
|---|---|---:|---|---:|---|
| grow64 | AMD EPYC 9V45 96-Core Processor (4 logical cores) | 20 | 1.2454 [1.2096; 1.2823] | 1.122 | 36246 / 33480 |
| growmix | AMD EPYC 9V45 96-Core Processor (4 logical cores) | 20 | 1.2753 [1.2447; 1.3066] | 1.123 | 9134 / 6502 |
| regrow | Intel(R) Xeon(R) 6975P-C (4 logical cores) | 20 | 1.1007 [1.0905; 1.1110] | 1.123 | 8307 / 6206 |
| wild | Intel(R) Xeon(R) 6975P-C (4 logical cores) | 20 | 1.0168 [1.0066; 1.0271] | 0.284 | 8949 / 790 |
| phase | AMD EPYC 7763 64-Core Processor (4 logical cores) | 20 | 1.1602 [1.1417; 1.1789] | 0.574 | 6664 / 857 |

#### Diagnostic phases: grow64 (AMD EPYC 9V45 96-Core Processor (4 logical cores))

| phase | rep | sefer minflt | mi minflt | sefer user ms | mi user ms | sefer sys ms | mi sys ms | gap user ms | gap sys ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| post_last_allocation | 1 | 35811 | 33322 | 134.0 | 108.9 | 112.0 | 91.7 | +25.1 | +20.3 |
| post_last_free | 1 | 281 | 1 | 91.0 | 67.6 | 20.0 | 13.8 | +23.4 | +6.2 |
| window_end | 1 | 0 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | +0.0 | +0.0 |
| post_last_allocation | 2 | 35811 | 33322 | 147.7 | 108.9 | 90.9 | 87.7 | +38.7 | +3.2 |
| post_last_free | 2 | 281 | 1 | 89.9 | 67.9 | 21.0 | 13.0 | +22.0 | +8.0 |
| window_end | 2 | 0 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | +0.0 | +0.0 |

#### Diagnostic phases: growmix (AMD EPYC 9V45 96-Core Processor (4 logical cores))

| phase | rep | sefer minflt | mi minflt | sefer user ms | mi user ms | sefer sys ms | mi sys ms | gap user ms | gap sys ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fill_complete | 1 | 8952 | 6331 | 32.1 | 45.0 | 65.3 | 57.2 | -12.8 | +8.1 |
| free_complete | 1 | 25 | 1 | 119.9 | 64.7 | 2.7 | 3.7 | +55.2 | -1.0 |
| window_end | 1 | 0 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | -0.0 | +0.0 |
| fill_complete | 2 | 8955 | 6331 | 34.9 | 42.8 | 63.6 | 58.6 | -7.9 | +5.0 |
| free_complete | 2 | 25 | 1 | 117.5 | 60.1 | 2.9 | 3.2 | +57.3 | -0.3 |
| window_end | 2 | 0 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | +0.0 | +0.0 |

#### Diagnostic phases: regrow (Intel(R) Xeon(R) 6975P-C (4 logical cores))

| phase | rep | sefer minflt | mi minflt | sefer user ms | mi user ms | sefer sys ms | mi sys ms | gap user ms | gap sys ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| initial_fill | 1 | 5157 | 3180 | 17.0 | 31.1 | 74.2 | 65.4 | -14.1 | +8.8 |
| partial_free | 1 | 1453 | 1428 | 9.9 | 10.8 | 4.8 | 1.6 | -0.9 | +3.2 |
| second_fill | 1 | 1427 | 1426 | 37.1 | 28.4 | 2.1 | 0.4 | +8.7 | +1.7 |
| final_free | 1 | 117 | 1 | 20.3 | 15.1 | 2.3 | 1.0 | +5.2 | +1.2 |
| window_end | 1 | 0 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | +0.0 | +0.0 |
| initial_fill | 2 | 5157 | 3180 | 15.0 | 22.8 | 74.6 | 67.7 | -7.8 | +6.9 |
| partial_free | 2 | 1453 | 1428 | 17.2 | 8.9 | 0.7 | 3.9 | +8.3 | -3.2 |
| second_fill | 2 | 1427 | 1426 | 35.6 | 25.0 | 2.5 | 4.2 | +10.7 | -1.7 |
| final_free | 2 | 117 | 2 | 20.4 | 16.3 | 2.4 | 0.4 | +4.1 | +2.0 |
| window_end | 2 | 0 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | +0.0 | +0.0 |

#### Diagnostic phases: wild (Intel(R) Xeon(R) 6975P-C (4 logical cores))

| phase | rep | sefer minflt | mi minflt | sefer user ms | mi user ms | sefer sys ms | mi sys ms | gap user ms | gap sys ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| mixed_ops_0_100000 | 1 | 2157 | 605 | 21.0 | 18.9 | 7.2 | 37.0 | +2.1 | -29.8 |
| mixed_ops_100000_200000 | 1 | 660 | 10 | 11.4 | 8.3 | 2.8 | 2.5 | +3.1 | +0.3 |
| mixed_ops_200000_300000 | 1 | 779 | 9 | 10.0 | 9.0 | 2.0 | 0.9 | +1.0 | +1.1 |
| mixed_ops_300000_400000 | 1 | 493 | 3 | 10.4 | 8.7 | 2.1 | 0.0 | +1.7 | +2.1 |
| mixed_ops_400000_500000 | 1 | 1079 | 2 | 12.2 | 9.4 | 2.0 | 0.0 | +2.8 | +2.0 |
| mixed_ops_500000_600000 | 1 | 1020 | 3 | 10.4 | 7.7 | 1.9 | 0.8 | +2.7 | +1.1 |
| mixed_ops_600000_700000 | 1 | 513 | 0 | 13.3 | 9.1 | 1.1 | 0.0 | +4.2 | +1.1 |
| mixed_ops_700000_800000 | 1 | 1162 | 1 | 8.1 | 7.6 | 5.0 | 0.0 | +0.5 | +5.0 |
| mixed_ops_800000_900000 | 1 | 437 | 4 | 10.2 | 6.6 | 1.1 | 1.1 | +3.5 | -0.1 |
| final_free_all | 1 | 497 | 0 | 12.8 | 8.9 | 3.0 | 0.0 | +3.9 | +3.0 |
| window_end | 1 | 0 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | -0.0 | +0.0 |
| mixed_ops_0_100000 | 2 | 2157 | 604 | 14.0 | 14.9 | 13.2 | 39.0 | -1.0 | -25.9 |
| mixed_ops_100000_200000 | 2 | 660 | 9 | 12.2 | 10.0 | 2.1 | 1.0 | +2.2 | +1.1 |
| mixed_ops_200000_300000 | 2 | 779 | 10 | 10.1 | 7.0 | 2.0 | 3.0 | +3.1 | -1.0 |
| mixed_ops_300000_400000 | 2 | 493 | 3 | 10.8 | 6.3 | 1.9 | 2.4 | +4.5 | -0.5 |
| mixed_ops_400000_500000 | 2 | 1079 | 2 | 12.5 | 8.8 | 1.8 | 0.7 | +3.7 | +1.1 |
| mixed_ops_500000_600000 | 2 | 1020 | 3 | 10.2 | 8.3 | 2.1 | 0.2 | +1.9 | +1.8 |
| mixed_ops_600000_700000 | 2 | 513 | 0 | 11.5 | 8.9 | 3.2 | 0.0 | +2.6 | +3.2 |
| mixed_ops_700000_800000 | 2 | 1162 | 1 | 11.0 | 7.7 | 2.0 | 0.0 | +3.3 | +2.0 |
| mixed_ops_800000_900000 | 2 | 437 | 3 | 10.6 | 7.1 | 0.9 | 0.7 | +3.5 | +0.1 |
| final_free_all | 2 | 497 | 0 | 11.9 | 9.0 | 5.0 | 0.0 | +3.0 | +5.0 |
| window_end | 2 | 0 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | +0.0 | +0.0 |

Null intervals (no contiguous phase exists in this mixed stream; reason recorded in the records): fill, release.

#### Diagnostic phases: phase (AMD EPYC 7763 64-Core Processor (4 logical cores))

| phase | rep | sefer minflt | mi minflt | sefer user ms | mi user ms | sefer sys ms | mi sys ms | gap user ms | gap sys ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| mixed_ops_0_100000 | 1 | 712 | 412 | 87.7 | 83.1 | 0.9 | 2.7 | +4.6 | -1.8 |
| mixed_ops_100000_200000 | 1 | 828 | 98 | 94.9 | 88.9 | 16.0 | 9.0 | +6.0 | +7.1 |
| mixed_ops_200000_300000 | 1 | 1938 | 170 | 7.1 | 10.0 | 12.1 | 15.0 | -2.9 | -2.9 |
| mixed_ops_300000_400000 | 1 | 10 | 1 | 92.1 | 75.9 | 7.0 | 0.0 | +16.2 | +7.0 |
| mixed_ops_400000_500000 | 1 | 28 | 0 | 98.4 | 86.6 | 2.9 | 0.0 | +11.8 | +2.9 |
| mixed_ops_500000_600000 | 1 | 1654 | 14 | 6.8 | 5.5 | 7.0 | 2.0 | +1.3 | +5.0 |
| mixed_ops_600000_700000 | 1 | 0 | 1 | 88.9 | 75.8 | 3.0 | 0.0 | +13.1 | +3.0 |
| mixed_ops_700000_800000 | 1 | 14 | 0 | 98.7 | 85.9 | 4.1 | 0.0 | +12.8 | +4.1 |
| mixed_ops_800000_900000 | 1 | 1322 | 5 | 7.4 | 6.8 | 6.9 | 0.0 | +0.6 | +6.9 |
| final_free_all | 1 | 2 | 0 | 91.1 | 73.8 | 7.0 | 1.0 | +17.3 | +6.0 |
| window_end | 1 | 0 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | -0.0 | +0.0 |
| mixed_ops_0_100000 | 2 | 712 | 414 | 83.0 | 75.4 | 4.0 | 0.8 | +7.6 | +3.2 |
| mixed_ops_100000_200000 | 2 | 829 | 98 | 94.1 | 88.6 | 11.0 | 8.0 | +5.5 | +3.0 |
| mixed_ops_200000_300000 | 2 | 1937 | 170 | 9.3 | 7.7 | 10.1 | 17.9 | +1.6 | -7.9 |
| mixed_ops_300000_400000 | 2 | 10 | 1 | 88.1 | 75.8 | 6.0 | 0.0 | +12.3 | +6.0 |
| mixed_ops_400000_500000 | 2 | 28 | 0 | 94.8 | 86.0 | 1.0 | 0.0 | +8.8 | +0.9 |
| mixed_ops_500000_600000 | 2 | 1654 | 14 | 6.9 | 6.6 | 6.0 | 1.0 | +0.3 | +4.9 |
| mixed_ops_600000_700000 | 2 | 0 | 1 | 86.9 | 75.3 | 3.0 | 1.0 | +11.6 | +2.0 |
| mixed_ops_700000_800000 | 2 | 14 | 0 | 93.1 | 87.2 | 5.0 | 0.0 | +5.8 | +5.0 |
| mixed_ops_800000_900000 | 2 | 1322 | 5 | 7.9 | 6.5 | 5.0 | 0.0 | +1.3 | +5.0 |
| final_free_all | 2 | 2 | 0 | 87.5 | 76.2 | 7.0 | 0.0 | +11.3 | +7.0 |
| window_end | 2 | 0 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | +0.0 | +0.0 |

Null intervals (no contiguous phase exists in this mixed stream; reason recorded in the records): fill, release.
<!-- END GENERATED P421 RESULTS -->

## 4. Reading of the results

OBSERVED (tables above; two diagnostic repetitions per arm, so only large and repeated gaps are read):

1. **Clean paired time, per host:** `sefer`/`mi` is 1.25 in `grow64` and 1.28 in `growmix` (EPYC 9V45), 1.10 in `regrow` and 1.02 in `wild` (Xeon 6975P-C), 1.16 in `phase` (EPYC 7763). The `wild` gap is almost absent on this Intel host while P380 measured 1.31 on an EPYC 9V74 host: the small-scenario gaps are host-dependent and must not be generalised from one host.
2. **`growmix`: the whole gap is in the free interval.** User time in the fill interval is lower for `sefer` (32 and 35 ms against 45 and 43 ms for `mi`) while the free interval costs `sefer` about 118 ms of user time against about 62 ms for `mi` (+55 and +57 ms), with equal system time. The fill interval has +5 to +8 ms of system time and 41% more minor faults (8,952 against 6,331).
3. **`grow64`: the user-time gap is spread over both intervals, mostly user time.** Fill: +25 and +39 ms user (+23% and +36%), +20 and +3 ms system, 7.5% more minor faults (35,811 against 33,322). Free: +23 and +22 ms user (+35% and +32%), +6 and +8 ms system, 281 against 1 minor faults.
4. **`regrow`:** the initial fill is cheaper in user time for `sefer` (-14 and -8 ms) with +9 and +7 ms of system time and 62% more minor faults (5,157 against 3,180); the second fill (+9 and +11 ms user) and the final free (+5 and +4 ms user) are slower; the partial free is inconsistent between repetitions.
5. **`wild` and `phase` (mixed streams):** no contiguous fill or release exists (recorded as null with a reason). User time per 100,000-operation interval is higher for `sefer` in nearly every interval (`wild` about +1 to +5 ms on 7 to 13 ms, `phase` about +5 to +17 ms on the heavy 75 to 99 ms intervals), i.e. a roughly uniform per-operation excess rather than one expensive phase. In the first `wild` interval `mi` spends 37 to 39 ms of system time against 7 to 13 ms for `sefer`.

INFERRED (not shown by these counters): (a) the dominant, repeatable excess is **user-side work in the free path** for `growmix` and `grow64` (and the final free of `regrow`), not first-touch kernel cost: the system-time gaps are small and inconsistent next to the user-time gaps, although the fill intervals do show consistently more minor faults for `sefer`; (b) this is consistent with the P371/P395 counters (the flush and canonical-lookup events on the free side) and with the P326 user-time share of the gap, but this run did not measure instructions or a function profile, so no mechanism is declared. Per the slot's decision table the outcome is partial: the user-time reading is supported in the free intervals of `growmix` and `grow64`, the first-touch reading is not supported as the main driver, and no search-cost claim is made (no Callgrind self-Ir was collected in this dispatch).

## 5. Consequences and limits

- No default change. The result redirects the next investigation from the fill/discovery side to the **free side** of the growth scenarios: the next measurement that can name a mechanism is an instruction-level profile of the free interval (for example Callgrind with collection restricted to the interval, or counts per function for `growmix`), on the same scenario and host class.
- Limits: two diagnostic repetitions per arm (no interval, `getrusage` times are kernel-accounted and may be coarse (the recorded values move in steps of about a millisecond or more), so gaps of a few milliseconds are not interpreted); one host per scenario and the hosts differ between scenarios; direct-call judge; the diagnostic binary carries `bench-internals` instrumentation (its counters are not a timing source; probe cost is recorded); no PMU data.
