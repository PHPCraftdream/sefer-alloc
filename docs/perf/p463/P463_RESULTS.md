# P463 `large_dense` touch diagnostic — measurement-only report

## Scope and identity

This report records the completed diagnostic in CI run `49735298774` (slot branch `p599-p463-slot-20261216`), on `ubuntu-latest`, with 10 repetitions each for `sefer` and `mi`. The immutable measured source is slot commit `a3765bc0bae63d7d19370f369c56d51309eebda4`, based on measured main source `3c16a95c4681af3742a114990db53f79f488fa83`. The judge was built with `G1_TOUCH_DIAG=1` and features `production internals`. This later report worktree is not the measured source. The archive excludes the binary `judge`; its file hashes, archive hash, source/run identity, and reducer-output hash are recorded in `results/manifest.json`.

The task is measurement-only: **runtime behavior and defaults are unchanged**. The committed `p463_results_digest.py` reads only `results/p463-large_dense.tar.gz` during normal generation/check, derives all values below from `records.jsonl` and archived judge stdout, and writes the summary CSV and this report's generated block. Run from any directory with `python -B -I docs/perf/p463/p463_results_digest.py`, `--selftest`, or `--check`.

## Measurement and boundaries

Each judge process ran the `large_dense` workload at scale 1, with 10,374 operations. `getrusage` snapshots provide whole-process deltas for `ru_minflt`, `ru_majflt`, `ru_utime`, and `ru_stime` across initial wave, five replacement intervals, final free, and the post-final-free interval ending at the timer boundary. Each boundary snapshot precedes the `smaps` sampler, so sampler work falls into the following interval; final readout is after `timer_end`. The judge's corrected `ns_per_op` excludes the sampler work; `ns_per_op_raw` retains it.

The separate `perf stat` wrapper was attempted but all 20 attempts report unavailable counters (`perf_stat.available=false`); no perf counter values are used here. `strace` was present, but its loss counters were unavailable (`loss_count=unavailable`, `loss_unknown=true`). The calibration sequence passed its positive/negative syscall-control checks, which verifies the control mechanics only, not completeness or address/fault/cache linkage in the allocator runs. The CI reducer recorded `phase_status=VALIDATED`, `address_status=BLOCKED_UNKNOWN_TRACE`, and `causal_decision=NONE`. The reducer output is hashed as provenance only; it is not a numeric source.

## Generated results

<!-- P463 GENERATED START -->
## Generated measurement tables

Medians of 10 repetitions per arm. Phase values are `getrusage` deltas in the judge's whole-process phase boundaries; wall-time values are the judge's sampler-corrected `ns_per_op`. The separate `ns_per_op_raw` includes the judge's sampler window.

| Arm | Phase | Minor faults (median) | Major faults (median) | User CPU (µs, median) | System CPU (µs, median) |
|---|---|---:|---:|---:|---:|
| sefer | initial_wave | 73052.0 | 0.0 | 10678.5 | 120221.0 |
| sefer | replacement_1000 | 68855.5 | 0.0 | 21665.5 | 114133.0 |
| sefer | replacement_2000 | 29801.0 | 0.0 | 16379.5 | 54733.5 |
| sefer | replacement_3000 | 13556.0 | 0.0 | 12066.0 | 30809.5 |
| sefer | replacement_4000 | 13375.0 | 0.0 | 12509.0 | 31793.5 |
| sefer | replacement_5000 | 5166.0 | 0.0 | 11767.5 | 17709.0 |
| sefer | final_free | 0.0 | 0.0 | 128.5 | 45904.5 |
| sefer | post_final_readout | 0.0 | 0.0 | 1.0 | 12.5 |
| mi | initial_wave | 594.0 | 0.0 | 2414.0 | 41911.0 |
| mi | replacement_1000 | 257.0 | 0.0 | 12304.0 | 19102.5 |
| mi | replacement_2000 | 4.0 | 0.0 | 10923.5 | 631.5 |
| mi | replacement_3000 | 44.0 | 0.0 | 12805.5 | 3280.0 |
| mi | replacement_4000 | 69.0 | 0.0 | 12712.5 | 5199.0 |
| mi | replacement_5000 | 1.0 | 0.0 | 11202.0 | 437.0 |
| mi | final_free | 0.0 | 0.0 | 0.0 | 426.5 |
| mi | post_final_readout | 0.0 | 0.0 | 0.0 | 12.0 |

### Judge RSS and anonymous huge-page residency

Medians across 10 repetitions; MiB uses 1,048,576 bytes.

| Arm | Metric | Median (bytes) | Median (MiB) | Ratio (numerator / denominator) |
|---|---|---:|---:|---:|
| sefer | `peak_rss` | 2036736000.0 | 1942.3828 | — |
| sefer | `end_rss` | 593412096.0 | 565.9219 | — |
| sefer | `anon_huge_peak` | 1289748480.0 | 1230.0000 | — |
| sefer | `anon_huge_end` | 360710144.0 | 344.0000 | — |
| sefer | `anon_huge_peak / peak_rss` (ratio) | numerator 1289748480.0 bytes | denominator 2036736000.0 bytes | 63.32% (1289748480.0/2036736000.0 bytes) |
| mi | `peak_rss` | 1898190848.0 | 1810.2559 | — |
| mi | `end_rss` | 1898190848.0 | 1810.2559 | — |
| mi | `anon_huge_peak` | 1893728256.0 | 1806.0000 | — |
| mi | `anon_huge_end` | 1893728256.0 | 1806.0000 | — |
| mi | `anon_huge_peak / peak_rss` (ratio) | numerator 1893728256.0 bytes | denominator 1898190848.0 bytes | 99.76% (1893728256.0/1898190848.0 bytes) |

### Replacement-phase shares (aggregated over 10 repetitions per arm)

Replacement numerator sums the five registered intervals `replacement_1000` through `replacement_5000` over all 10 repetitions. Denominator sums the same counter over all eight registered phase intervals and all 10 repetitions. Faults means `minflt + majflt`; system time is `stime_us`. These phase-boundary sums are distinct from whole-process judge `faults` and `kernel_ms` medians.

| Arm | Measure | Numerator | Denominator | Share |
|---|---|---:|---:|---:|
| sefer | Fault counts (minflt + majflt) | 1307541 faults | 2038066 faults | 64.16% (1307541/2038066 faults) |
| sefer | System CPU | 2487655 µs | 4154300 µs | 59.88% (2487655/4154300 µs) |
| mi | Fault counts (minflt + majflt) | 3750 faults | 9691 faults | 38.70% (3750/9691 faults) |
| mi | System CPU | 289539 µs | 711447 µs | 40.70% (289539/711447 µs) |

| Comparison | Sefer median | mi median | Difference |
|---|---:|---:|---:|
| Corrected judge wall time | 44210.8245 ns/op | 12620.6295 ns/op | 31590.1950 ns/op (numerator 31590.1950 ns/op; denominator mi 12620.6295 ns/op; ratio 250.31%) |
| Judge `user_ms` | 80.0 ms | 60.0 ms | 20.0 ms |
| Judge `kernel_ms` | 420.0 ms | 70.0 ms | 350.0 ms |
| Judge `faults` | 203928.0 faults | 1091.5 faults | 202836.5 faults |
| System-time difference / corrected wall-time gap | numerator 350000.0 µs | denominator 327716.7 µs | 106.80% (350000.0/327716.7 µs) |

The system-time share is a descriptive cross-counter comparison, not a causal decomposition: `getrusage` system time is whole-process and 10-ms-granular in the judge's output, while corrected wall time excludes sampler cost; numerator and denominator therefore have distinct measurement boundaries.
<!-- P463 GENERATED END -->

The report's phase tables and calculations are generated from the archive. Percentages include their numerator and denominator in the generated report and CSV. The system-time share of the corrected wall-time gap is descriptive only: the `getrusage` system-time total is whole-process and reported at 10-ms granularity, while corrected wall time uses the judge's separate sampler-excluded timing boundary. This comparison does not decompose the cause of elapsed time.

## Interpretation and limits

System CPU and minor-fault deltas are concentrated in the initial wave and first replacement intervals for `sefer`; later replacement intervals remain measurable, while final-free minor faults are zero in the observed medians. These are phase-level accounting observations, not attribution to particular pages, address ranges, cache events, or syscalls. The measured gap and phase patterns do not identify a cause.

Because the trace status is `BLOCKED_UNKNOWN_TRACE`, this report does **not** attribute faults to address ranges or cache events; it does not claim fresh-reservation, cache-hit untouched-tail, or reclaim-after-touch causality; and it does not state a repeat-touch share. P455 §5 requires address/event linkage and failure rules that this run cannot satisfy. `perf stat` and `getrusage` are discussed only descriptively; they are different wrappers/boundaries, and perf counters were unavailable.

P455 §6 row 3 asks for exactly one diagnosis-selected retention/granularity contrast, selected only if a qualifying victim eviction or confirmed return followed by same-range reuse is implicated. This diagnostic establishes neither: range attribution and event completeness are unknown, and no exact address/advice/cache-history link exists. Therefore **none of the row-3 contrasts is supported or selected by these data**; phase-only counters cannot choose victim/retention versus retain/advice granularity. This is not a recommendation to run either contrast from this measurement alone.

No root cause, causal fraction, policy win, retention mechanism, or default recommendation is established. No other workload is measured here. Runtime and defaults remain unchanged.
