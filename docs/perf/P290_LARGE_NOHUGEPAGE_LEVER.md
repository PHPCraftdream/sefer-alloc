# P290 — Large no-THP lever: the THP `always` regression of `wild`, `phase` and `large` is removed, growth and `madvise` do not move

`bench` — measurement only. This report changes no code in `main`. It measures, on a measurement branch, a one-line change that follows from the
attribution of P289: a fresh Large reservation below the THP advice minimum gets an explicit no-THP advice, so that the system mode `always`
cannot back its sparsely touched payload with huge pages. The product change (code, tests, documentation) is a separate task and is not claimed here.

## 0. Verdict

1. **The hypothesis of P289 is confirmed.** Under THP `always` the lever lowers the time per operation of Sefer to 0.599 (`wild`), 0.777 (`phase`)
   and 0.643 (`large`) of the unmodified build, paired over five repetitions with narrow 95% intervals (for example `wild` 0.570 to 0.630,
   `phase` 0.774 to 0.780), and the peak resident set from 1126 to 123 MiB (`wild`), 1016 to 316 MiB (`phase`) and 1261 to 732 MiB (`large`) (§2).
2. **Growth does not move.** Under `always` the time ratios of `grow64` and `growmix` are 1.003 [0.993; 1.013] and 1.018 [0.981; 1.057], and their
   resident sets are identical (§2): these scenarios use small blocks and never reach the changed path.
3. **Under `madvise` the lever changes nothing.** All five time ratios lie between 0.994 and 1.001 with intervals containing 1, and the resident
   sets and `AnonHugePages` are identical to the base (§2). The added call is therefore not measurable there.
4. **Against mimalloc, under `always`, the lever build is at the level of the `madvise` rows of the base:** `wild` 1.081 (base under `madvise`
   1.040), `phase` 1.049 (1.064), `large` 0.770 (0.530), `grow64` 1.210 (1.196), `growmix` 1.102 (1.105). The `large` ratio stays above its
   `madvise` value; why is not investigated here.
5. **The sparse mappings are 4 MiB mappings, consistent with dedicated Large ones.** In the base build under `always` the sparse memory sits in 24 + 13 merged mappings of 8 MiB and
   more (`wild`: 826 + 1452 MiB, 358 + 660 MiB resident). In the lever build the snapshot shows 590 mappings of 4–8 MiB totalling 2360 MiB
   (`wild`) and 722 of 2888 MiB (`phase`): 590 × 4 MiB and 722 × 4 MiB, the 4 MiB granule of a Large mapping. Their resident fraction is 0.05 and
   0.10; `AnonHugePages` falls to 92 and 300 MiB in total, 88 and 292 MiB of it in these mappings, the dense ones that do not differ from the base
   (§2, third table).

## 1. What was measured

Workflow of the `g1-leafpool-paired.yml` slot on measurement branch `p289-large-nohugepage-20261204` (commit `cc91bf7e9d551b68db1de39c4f11d01d2c090161`,
tree `f30739f9d36bb2cbf6ed534b852445cf6df1c0ec`, never merged; `docs/perf/p290/measurement_branch.patch`), run `47280471800` on a hosted Intel Xeon
Platinum 8370C runner (4 vCPU, kernel 7.0.0-1020-azure, rustc 1.100.1). Two builds of `examples/g1_wild_judge` (`--features production`): `lever`, the
commit as pushed, and `base`, the same tree with the single line marked `LEVER289` deleted (`baseline_diff.txt`: one file, one deletion; the marker occurs
once, `marker_count.txt`); the mimalloc arm is the base binary with `mi`. The lever is the call `segment.try_disable_transparent_huge_pages()` in the
ineligible branch of `advise_fresh_large` (a request below the advice minimum, default 8 MiB). Scenarios `wild`, `phase`, `large`, `grow64`, `growmix`;
system THP `always` and `madvise` (set through `/sys/kernel/mm/transparent_hugepage/enabled` and read back); five repetitions per cell, launch order
rotated per (mode, scenario, repetition), seed 1, scale 1, one process per run: 150 runs. The judge was patched to write `/proc/self/smaps` at its
largest `AnonHugePages` peak for repetition 1 of `wild` and `phase` (the patch of P289); the reducer asserts that each snapshot's `AnonHugePages` equals the
record's `anon_huge_peak` to within 64 KiB and that the three arms computed the same checksum in every repetition. Raw files: `docs/perf/p290/`.

## 2. Tables

Statistics: per repetition the ratio of the time per operation of two arms, geometric mean over the five repetitions with a 95% t interval on the logs
(4 degrees of freedom) for the lever against the base; the other two time columns are geometric means without interval; peak resident set and
`AnonHugePages` are medians over the five repetitions; the mapping table is the snapshot of repetition 1.

| THP | scenario | time ratio lever / base, paired over 5 repetitions [95% interval] | time ratio base / mimalloc | time ratio lever / mimalloc |
|---|---|---:|---:|---:|
| always | wild | 0.599 [0.570; 0.630] | 1.804 | 1.081 |
| always | phase | 0.777 [0.774; 0.780] | 1.349 | 1.049 |
| always | large | 0.643 [0.638; 0.647] | 1.199 | 0.770 |
| always | grow64 | 1.003 [0.993; 1.013] | 1.207 | 1.210 |
| always | growmix | 1.018 [0.981; 1.057] | 1.083 | 1.102 |
| madvise | wild | 0.999 [0.950; 1.050] | 1.040 | 1.039 |
| madvise | phase | 0.994 [0.940; 1.051] | 1.064 | 1.057 |
| madvise | large | 0.997 [0.959; 1.036] | 0.530 | 0.529 |
| madvise | grow64 | 1.001 [0.983; 1.019] | 1.196 | 1.197 |
| madvise | growmix | 0.998 [0.975; 1.021] | 1.105 | 1.102 |

| THP | scenario | peak RSS base (MiB, median of 5) | peak RSS lever (MiB) | peak RSS mimalloc (MiB) | lever / base | AnonHugePages at the peak, base (MiB) | AnonHugePages at the peak, lever (MiB) |
|---|---|---:|---:|---:|---:|---:|---:|
| always | wild | 1126 | 123 | 421 | 0.11 | 1106 | 92 |
| always | phase | 1016 | 316 | 547 | 0.31 | 966 | 300 |
| always | large | 1261 | 732 | 1228 | 0.58 | 1256 | 716 |
| always | grow64 | 1305 | 1305 | 1162 | 1.00 | 1294 | 1294 |
| always | growmix | 1308 | 1308 | 1164 | 1.00 | 1296 | 1296 |
| madvise | wild | 119 | 119 | 421 | 1.00 | 88 | 88 |
| madvise | phase | 314 | 314 | 547 | 1.00 | 296 | 296 |
| madvise | large | 528 | 528 | 1228 | 1.00 | 510 | 510 |
| madvise | grow64 | 1304 | 1304 | 1162 | 1.00 | 1164 | 1164 |
| madvise | growmix | 1305 | 1305 | 1162 | 1.00 | 1270 | 1270 |

| scenario | build | THP | anonymous mappings by size | mappings | Size (MiB) | Rss (MiB) | AnonHugePages (MiB) | Rss / Size |
|---|---|---|---|---:|---:|---:|---:|---:|
| wild | base | always | < 2 MiB | 14 | 3 | 1 | 0 | 0.38 |
| wild | base | always | 2-4 MiB | 4 | 9 | 2 | 0 | 0.24 |
| wild | base | always | 4-8 MiB | 23 | 92 | 88 | 88 | 0.96 |
| wild | base | always | 8-64 MiB | 24 | 826 | 358 | 358 | 0.43 |
| wild | base | always | >= 64 MiB | 13 | 1452 | 660 | 660 | 0.45 |
| wild | base | madvise | < 2 MiB | 14 | 3 | 1 | 0 | 0.38 |
| wild | base | madvise | 2-4 MiB | 6 | 13 | 0 | 0 | 0.04 |
| wild | base | madvise | 4-8 MiB | 23 | 92 | 88 | 88 | 0.96 |
| wild | base | madvise | 8-64 MiB | 24 | 822 | 11 | 0 | 0.01 |
| wild | base | madvise | >= 64 MiB | 13 | 1452 | 16 | 0 | 0.01 |
| wild | lever | always | < 2 MiB | 15 | 4 | 2 | 0 | 0.43 |
| wild | lever | always | 2-4 MiB | 4 | 9 | 2 | 0 | 0.24 |
| wild | lever | always | 4-8 MiB | 590 | 2360 | 113 | 88 | 0.05 |
| wild | lever | always | 8-64 MiB | 1 | 10 | 4 | 4 | 0.42 |
| wild | lever | madvise | < 2 MiB | 15 | 4 | 2 | 0 | 0.43 |
| wild | lever | madvise | 2-4 MiB | 4 | 9 | 0 | 0 | 0.05 |
| wild | lever | madvise | 4-8 MiB | 590 | 2360 | 113 | 88 | 0.05 |
| wild | lever | madvise | 8-64 MiB | 1 | 10 | 1 | 0 | 0.14 |
| phase | base | always | < 2 MiB | 14 | 1 | 1 | 0 | 0.53 |
| phase | base | always | 2-4 MiB | 9 | 19 | 7 | 4 | 0.36 |
| phase | base | always | 4-8 MiB | 142 | 568 | 292 | 292 | 0.51 |
| phase | base | always | 8-64 MiB | 82 | 1926 | 480 | 480 | 0.25 |
| phase | base | always | >= 64 MiB | 7 | 764 | 190 | 190 | 0.25 |
| phase | base | madvise | < 2 MiB | 14 | 1 | 1 | 0 | 0.53 |
| phase | base | madvise | 2-4 MiB | 9 | 19 | 5 | 4 | 0.29 |
| phase | base | madvise | 4-8 MiB | 142 | 568 | 292 | 292 | 0.51 |
| phase | base | madvise | 8-64 MiB | 82 | 1926 | 10 | 0 | 0.01 |
| phase | base | madvise | >= 64 MiB | 7 | 764 | 3 | 0 | 0.00 |
| phase | lever | always | < 2 MiB | 15 | 4 | 2 | 0 | 0.41 |
| phase | lever | always | 2-4 MiB | 188 | 377 | 6 | 4 | 0.02 |
| phase | lever | always | 4-8 MiB | 722 | 2888 | 302 | 292 | 0.10 |
| phase | lever | always | 8-64 MiB | 1 | 10 | 4 | 4 | 0.44 |
| phase | lever | madvise | < 2 MiB | 13 | 1 | 0 | 0 | 0.48 |
| phase | lever | madvise | 2-4 MiB | 9 | 19 | 5 | 4 | 0.29 |
| phase | lever | madvise | 4-8 MiB | 812 | 3248 | 302 | 292 | 0.09 |
| phase | lever | madvise | 8-64 MiB | 1 | 10 | 3 | 0 | 0.34 |

## 3. What is not claimed

- No product change and no claim about it: the code, its tests and the documentation are the separate task #289; this report only measures the lever.
- One runner type (Intel Xeon 8370C) and the runner's default `madvise` outside the measurement window; other kernels and distributions are not measured.
- Five repetitions per cell: the intervals describe those repetitions, not the variation between runners.
- The remaining difference of `large` against mimalloc under `always` (0.770 against 0.530 under `madvise`) is not explained.

## 4. Reproduction

```text
node docs/perf/p290/lever_report.mjs --csv <out.csv>                                      # prints the tables, writes the CSV
node docs/perf/p290/lever_report.mjs --check docs/perf/P290_LARGE_NOHUGEPAGE_LEVER.md    # every table row of this report, verbatim
```

Summary CSV: `docs/perf/P290_LARGE_NOHUGEPAGE_LEVER_summary.csv`.
