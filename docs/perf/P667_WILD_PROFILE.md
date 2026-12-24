# P667: where `wild` still loses to mimalloc on EPYC 7763 (Windows)

Measurement only, 2026-12-24, task #590. Sampled ETW profile (one sample is about 1 ms), runs 51456034771, 51456042811 and
51456050545, all on EPYC 7763, 40 launches per arm and run; entry point `sefer_default` of the per-arm judge; source
tag `measured-20261224/p667-profile` (`main` at `0071b5d29` with a changed profiling script). Tables come from
`docs/perf/p667/p667_table.py`; per run `docs/perf/P667_WILD_PROFILE_summary.csv`. A profile shows where time is spent; it is not a speed
verdict.

| ms per launch, mean of three runs | allocate | free | exchange | kernel | rest | all |
|---|---|---|---|---|---|---|
| production-fast | 96.1 | 40.8 | 4.0 | 36.5 | 51.6 | 229.0 |
| + deep-magazine | 99.1 | 36.9 | 2.4 | 36.2 | 47.2 | 221.8 |
| mimalloc | 86.4 | 36.1 | 0.7 | 29.9 | 45.4 | 198.4 |
| `+ deep-magazine` minus mimalloc | +12.7 | +0.8 | +1.7 | +6.4 | +1.8 | +23.4 |

Groups: *allocate* and *free* are the allocator's entry functions together with the judge's own code around them (the
first write into a block, the read before a free), because the wait for a cache line lands on either side of the
call. *Exchange* is the magazine refill and park with their copy. *Rest* is the judge's size generator, the C library
and the loader.

- **Freeing is level**, and the exchange cost fell with `deep-magazine`. The remaining idea of P657 (one compare
  instead of three at a free) can therefore gain about 1 ms of 220 at most and is dropped.
- **Kernel:** releasing address space (`MiDeleteVa*`) takes 3 to 4 ms and almost nothing in mimalloc. Without the
  profiler the whole kernel difference is 1.4 ms (P663 base arm, six hosts of several CPU classes: 35.6 against 34.2 ms), so
  removing the releases would gain less than 1 %. `wild` makes 77 releases; with `windows-large-spans` 53, so the full
  retention budget explains only part of them.
- **Allocation** holds more than half of the gap, spread over the judge's loop and the first write into the block. No single
  place stands out.

**Conclusion:** no known change brings `wild` on EPYC 7763 from about 1.115 (P662 with `deep-magazine`) to 1.10. The final
series (task #594) decides whether that cell needs a recorded exception.
