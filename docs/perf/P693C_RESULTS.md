# P693C — many short threads with the primordial huge page hint, results (task #693)

Measurement only. Rules fixed before the run: `P693C_PREREG.md`. Fork run
52152434997, commit `c33c949dfb79d256b3a48ba75a43865dc4c9a9ea` (tag
`measured/p693c`: `14139dd6c` plus the workflow file), three hosted Ubuntu
hosts (Intel Xeon Platinum 8573C, AMD EPYC 9V74, AMD EPYC 7763; THP `madvise`).
Entry point: `SeferAlloc` installed as `#[global_allocator]` in
`examples/p669_churn.rs`. Every binary's readback matched its arm. Raw rows:
`p693c/run_52152434997/`; numbers: `P693C_RESULTS_summary.csv`
(`python -I docs/perf/p693c/derive.py docs/perf/p693c/run_52152434997`, add
`--check` to verify).

## Verdict: no closing claim

The rule needed `production` above 1.10 of mimalloc on all three hosts. For
`short` it is 1.18, 0.91 and 1.01; for `churn` `production` is faster than
mimalloc (0.51 to 0.55).

## Recorded numbers

- The gap that opened the task (2.3 to 3.1 times mimalloc on `short`, P669 at
  `08d72b956`) does not reproduce on this commit. Which change removed it is
  not established, and the hosted machines differ.
- With the option, wall time against `production`: `short` 0.28 to 0.53,
  `churn` 0.72 to 0.85.
- Peak resident memory: `short` 2.3 MiB more (1.5 times `production`, 0.78 of
  mimalloc); `churn` 1.1 to 3.1 MiB more (0.85 to 1.02 of mimalloc).

## Table

Medians of 27 samples (9 repetitions, 3 streams) per host, cell and arm.

| host | cell | metric | production | production-thp | mi | production-thp/production | production/mi | production-thp/mi |
|---|---|---|---|---|---|---|---|---|
| 1 | short | wall_ns | 847860 | 445386 | 721316 | 0.525 | 1.175 | 0.617 |
| 1 | short | work_ns | 667824 | 24666 | 463095 | 0.037 | 1.442 | 0.053 |
| 1 | short | peak_rss_kib | 4432 | 6784 | 8688 | 1.531 | 0.510 | 0.781 |
| 1 | short | minor_faults | 594 | 138 | 123 | 0.232 | 4.829 | 1.122 |
| 1 | churn | wall_ns | 4.65766e+06 | 3.97075e+06 | 9.11192e+06 | 0.853 | 0.511 | 0.436 |
| 1 | churn | work_ns | 6.8348e+06 | 3.16394e+06 | 9.56695e+06 | 0.463 | 0.714 | 0.331 |
| 1 | churn | peak_rss_kib | 9868 | 12996 | 12792 | 1.317 | 0.771 | 1.016 |
| 1 | churn | minor_faults | 1986 | 190 | 138 | 0.096 | 14.391 | 1.377 |
| 2 | short | wall_ns | 802290 | 222340 | 877477 | 0.277 | 0.914 | 0.253 |
| 2 | short | work_ns | 647110 | 12077 | 142431 | 0.019 | 4.543 | 0.085 |
| 2 | short | peak_rss_kib | 4436 | 6776 | 8672 | 1.528 | 0.512 | 0.781 |
| 2 | short | minor_faults | 594 | 139 | 123 | 0.234 | 4.829 | 1.130 |
| 2 | churn | wall_ns | 3.56077e+06 | 2.55581e+06 | 6.78005e+06 | 0.718 | 0.525 | 0.377 |
| 2 | churn | work_ns | 4.62195e+06 | 1.18005e+06 | 4.62998e+06 | 0.255 | 0.998 | 0.255 |
| 2 | churn | peak_rss_kib | 9856 | 10960 | 12792 | 1.112 | 0.770 | 0.857 |
| 2 | churn | minor_faults | 1986 | 179 | 140 | 0.090 | 14.186 | 1.279 |
| 3 | short | wall_ns | 935896 | 309237 | 923123 | 0.330 | 1.014 | 0.335 |
| 3 | short | work_ns | 740281 | 16571 | 246730 | 0.022 | 3.000 | 0.067 |
| 3 | short | peak_rss_kib | 4476 | 6780 | 8656 | 1.515 | 0.517 | 0.783 |
| 3 | short | minor_faults | 594 | 138 | 123 | 0.232 | 4.829 | 1.122 |
| 3 | churn | wall_ns | 4.86185e+06 | 3.79017e+06 | 8.92243e+06 | 0.780 | 0.545 | 0.425 |
| 3 | churn | work_ns | 5.75177e+06 | 1.6858e+06 | 6.83756e+06 | 0.293 | 0.841 | 0.247 |
| 3 | churn | peak_rss_kib | 9864 | 10928 | 12832 | 1.108 | 0.769 | 0.852 |
| 3 | churn | minor_faults | 1984 | 177 | 139 | 0.089 | 14.273 | 1.273 |
