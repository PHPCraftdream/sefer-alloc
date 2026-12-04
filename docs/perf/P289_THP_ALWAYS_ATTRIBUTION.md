# P289 — THP=always attribution of the sparse-heap regression of `wild` and `phase`

`bench` — measurement only. This report changes no code. It attributes, per mapping, the regression recorded in item 160 and #259: under the
system setting `always` clean Sefer holds several times more resident memory than under `madvise`, and mimalloc does not. One manual run on a
measurement branch (the G1 judge patched to write `/proc/self/smaps` at its largest `AnonHugePages` peak; two runs per cell).

## 0. Verdict

1. **The regression reproduces and is Sefer-specific.** Under THP `always` Sefer's peak resident set is 9.45 times (`wild`) and 3.24 times
   (`phase`) its value under `madvise`, and 2.68 and 1.86 times mimalloc's; its time per operation is 1.22 and 1.10 times its `madvise` time
   and 1.53 and 1.20 times mimalloc's. mimalloc does not move between the modes (peak resident set ratio 1.00 in both scenarios): its one 1 GiB
   arena is advised by the allocator itself (§2).
2. **The extra memory sits in the same large mappings in both modes.** In `wild` the anonymous mappings of 8 MiB and more span 822 + 1452 MiB
   under `always` and 826 + 1452 MiB under `madvise`; they hold 27 MiB resident under `madvise` (11 + 16) and 1018 MiB under `always`
   (358 + 660), all of it huge-backed: the growth of `AnonHugePages` between the modes is 1106 − 88 = 1018 MiB. In `phase` the same mappings
   hold 13 MiB (10 + 3) and 670 MiB (480 + 190) and `AnonHugePages` grows by 966 − 296 = 670 MiB (§2, third table).
3. **They are touched sparsely.** The resident fraction of those mappings is 0.44 and 0.45 (`wild`) and 0.25 (`phase`) of their size under
   `always` against 0.01 or less under `madvise`: a few 4 KiB pages per 2 MiB region under `madvise`, a whole 2 MiB page per touched region under
   `always`. In `wild` the fraction of one half is what one touched 2 MiB region per 4 MiB segment would give; this is an inference from the
   fractions, since `smaps` does not name the allocator's structures.
4. **The dense mappings do not change.** The 4–8 MiB mappings hold 88 MiB (`wild`) and 292 MiB (`phase`) resident in both modes.
5. **Not established.** Which allocator structure the sparse mappings are (small segments, dedicated Large mappings below the advice minimum,
   pooled or cached segments) and whether the small-segment hint was applied to them: the `thp_res` and `thp_hinted` fields of the judge
   record are zero stubs in this build (the counters need the `internals` feature), so the record does not say.
6. **A candidate lever, not implemented.** An explicit `MADV_NOHUGEPAGE` on mappings that the allocator's own policy does not advise would make
   `always` behave like `madvise`. The `madvise` rows are an upper bound of what it could gain, not a prediction: `wild` 1126 → 119 MiB and
   24.02 → 19.64 ns/op, `phase` 1016 → 314 MiB and 16.81 → 15.32 ns/op. Risks: the kernel's huge pages are lost for dense unadvised mappings
   under `always`, one more `madvise` call per reservation, and the lever needs to know which mappings are sparse.

## 1. What was measured

Workflow `g1-leafpool-paired.yml` slot of measurement branch `p260-thp-always-smaps-20261204` (commit `83cef4ea6d24dc7d10b0974c6df14f05bca014dd`,
tree `10733a5691e9ec5aeb078f71dc8e8f949040bcdf`, never merged; `docs/perf/p289/measurement_branch.patch`), run `47274217867` on a hosted AMD EPYC 9V74
80-Core runner (4 vCPU, kernel 7.0.0-1020-azure, rustc 1.100.1). The judge `examples/g1_wild_judge` (`--features production`, seed 1, scale 1) ran
scenarios `wild` and `phase`, arms `sefer` and `mi`, once per system THP mode (`always`, then `madvise`, set through
`/sys/kernel/mm/transparent_hugepage/enabled` and read back), two runs per cell. The patch only writes the `smaps` snapshot of the largest
`AnonHugePages` peak to the file named by `G1_SMAPS_OUT`; the reducer asserts that each snapshot's `AnonHugePages` equals the record's `anon_huge_peak`
to within 64 KiB. Raw files: `docs/perf/p289/` (judge records `rec_*.json`, snapshots `smaps_*.txt.gz`, THP mode readbacks, binary hash).

## 2. Tables: per cell, ratios between the modes and the arms, anonymous mappings by size

| scenario | arm | THP | ns/op (median of 2) | peak RSS (MiB) | AnonHugePages at the peak (MiB) | minor faults |
|---|---|---|---:|---:|---:|---:|
| wild | sefer | always | 24.02 | 1126 | 1106 | 1319 |
| wild | sefer | madvise | 19.64 | 119 | 88 | 8987 |
| wild | mi | always | 15.69 | 421 | 416 | 798 |
| wild | mi | madvise | 14.71 | 421 | 416 | 799 |
| phase | sefer | always | 16.81 | 1016 | 966 | 1740 |
| phase | sefer | madvise | 15.32 | 314 | 296 | 6778 |
| phase | mi | always | 13.98 | 547 | 542 | 863 |
| phase | mi | madvise | 13.63 | 547 | 542 | 864 |

| scenario | Sefer peak RSS always / madvise | Sefer peak RSS / mimalloc, THP always | Sefer ns/op always / madvise | Sefer ns/op / mimalloc ns/op, THP always | mimalloc peak RSS always / madvise |
|---|---:|---:|---:|---:|---:|
| wild | 9.45 | 2.68 | 1.22 | 1.53 | 1.00 |
| phase | 3.24 | 1.86 | 1.10 | 1.20 | 1.00 |

| scenario | arm | THP | anonymous mappings by size | mappings | Size (MiB) | Rss (MiB) | AnonHugePages (MiB) | Rss / Size |
|---|---|---|---|---:|---:|---:|---:|---:|
| wild | sefer | always | < 2 MiB | 14 | 3 | 1 | 0 | 0.38 |
| wild | sefer | always | 2-4 MiB | 6 | 13 | 2 | 0 | 0.16 |
| wild | sefer | always | 4-8 MiB | 23 | 92 | 88 | 88 | 0.96 |
| wild | sefer | always | 8-64 MiB | 24 | 822 | 358 | 358 | 0.44 |
| wild | sefer | always | >= 64 MiB | 13 | 1452 | 660 | 660 | 0.45 |
| wild | sefer | madvise | < 2 MiB | 13 | 1 | 0 | 0 | 0.56 |
| wild | sefer | madvise | 2-4 MiB | 5 | 11 | 1 | 0 | 0.12 |
| wild | sefer | madvise | 4-8 MiB | 23 | 92 | 88 | 88 | 0.96 |
| wild | sefer | madvise | 8-64 MiB | 24 | 826 | 11 | 0 | 0.01 |
| wild | sefer | madvise | >= 64 MiB | 13 | 1452 | 16 | 0 | 0.01 |
| wild | mi | always | < 2 MiB | 14 | 1 | 1 | 0 | 0.74 |
| wild | mi | always | 2-4 MiB | 2 | 5 | 0 | 0 | 0.01 |
| wild | mi | always | >= 64 MiB | 1 | 1024 | 416 | 416 | 0.41 |
| wild | mi | madvise | < 2 MiB | 13 | 1 | 1 | 0 | 0.74 |
| wild | mi | madvise | 2-4 MiB | 2 | 5 | 0 | 0 | 0.01 |
| wild | mi | madvise | >= 64 MiB | 1 | 1024 | 416 | 416 | 0.41 |
| phase | sefer | always | < 2 MiB | 15 | 3 | 1 | 0 | 0.38 |
| phase | sefer | always | 2-4 MiB | 8 | 17 | 6 | 4 | 0.36 |
| phase | sefer | always | 4-8 MiB | 142 | 568 | 292 | 292 | 0.51 |
| phase | sefer | always | 8-64 MiB | 82 | 1926 | 480 | 480 | 0.25 |
| phase | sefer | always | >= 64 MiB | 7 | 764 | 190 | 190 | 0.25 |
| phase | sefer | madvise | < 2 MiB | 15 | 3 | 1 | 0 | 0.39 |
| phase | sefer | madvise | 2-4 MiB | 33 | 67 | 5 | 4 | 0.07 |
| phase | sefer | madvise | 4-8 MiB | 123 | 492 | 292 | 292 | 0.59 |
| phase | sefer | madvise | 8-64 MiB | 82 | 1950 | 10 | 0 | 0.01 |
| phase | sefer | madvise | >= 64 MiB | 7 | 766 | 3 | 0 | 0.00 |
| phase | mi | always | < 2 MiB | 14 | 1 | 1 | 0 | 0.75 |
| phase | mi | always | 2-4 MiB | 2 | 5 | 0 | 0 | 0.01 |
| phase | mi | always | >= 64 MiB | 1 | 1024 | 542 | 542 | 0.53 |
| phase | mi | madvise | < 2 MiB | 14 | 1 | 1 | 0 | 0.75 |
| phase | mi | madvise | 2-4 MiB | 2 | 5 | 0 | 0 | 0.01 |
| phase | mi | madvise | >= 64 MiB | 1 | 1024 | 542 | 542 | 0.53 |

## 4. What is not claimed

- Two runs per cell on one runner: the time figures are medians of two and indicate the direction; the resident-set and `AnonHugePages` figures are
  identical to the MiB between the two runs of every cell (the peak resident set and `AnonHugePages` of the record of `_r1` and `_r2` agree).
- No wall-time claim for the lever and no claim about other kernels or distributions: the runner's THP defaults are `madvise` and `defrag` `madvise`.
- The grouping is by the size of the merged mapping, not by allocator role: adjacent anonymous mappings with equal permissions appear as one entry.

## 5. Reproduction

```text
node docs/perf/p289/thp_always_report.mjs --csv <out.csv>                                          # prints the tables, writes the CSV
node docs/perf/p289/thp_always_report.mjs --check docs/perf/P289_THP_ALWAYS_ATTRIBUTION.md      # every table row of this report, verbatim
```

Summary CSV: `docs/perf/P289_THP_ALWAYS_ATTRIBUTION_summary.csv`. The next measurement is a measurement-branch variant with `MADV_NOHUGEPAGE` on the
mappings the allocator does not advise, under `always`, over `wild`, `phase` and the growth scenarios (which need the huge pages).
