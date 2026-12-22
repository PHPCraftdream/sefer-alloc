# P627 — G1 standing of `production-fast` and `production` against mimalloc (measurement-only)

Task #569. `bench`: no runtime code, default or feature changed. Design, frozen before any series data: `docs/perf/P627_G1_LAYOUT_RANDOMIZED_STANDING_DESIGN.md`, section 8.

## 1. Answers of the frozen rules

1. **`production-fast` against mimalloc (primary): NOT MET.** Memory passes in every cell. Time fails in the cells listed in section 2.
2. **Plain `production`: NOT MET** (reported only). Memory passes in every cell.
3. **`carve-first` joins `production-fast`: the rule answers YES**, as a recommendation; only the owner changes a feature. The answer rests on one cell and does not fix `grow64` or `wild`, see section 3.
4. **Conditional carve-first work (P621 S1/S2, P622 D0): stays OPEN**, because `grow64` fails on the three AMD classes.

The verdict tables per class are in `docs/perf/P627_G1_LAYOUT_RANDOMIZED_STANDING_RESULTS_generated.md`, all cells in `docs/perf/P627_G1_LAYOUT_RANDOMIZED_STANDING_RESULTS_summary.csv`.

## 2. Numbers

A ratio is time per operation (or median peak RSS) of the arm over mimalloc 0.1.52, below 1 is better. A cell passes on time when the upper bound of the paired 95 % interval is at most 1.10 in each of the first three valid jobs of the class. A memory violation needs a ratio above 1.10 and a delta above 64 MiB. The block is written by `docs/perf/p627/p627_facts.py` from the packed raw records.

<!-- BEGIN p627:facts -->
| arm | time cells not within 1.10, of 28 |
|---|---|
| `production-fast` | 8 |
| `production` | 14 |
| `production-fast carve-first` | 7 |

Cells of `production-fast` that fail. Each entry is the range of the three job ratios to mimalloc, then the largest upper bound.

| class | scenario | jobs above 1.10 | `production-fast` | `production` | `production-fast carve-first` |
|---|---|---|---|---|---|
| 7763 | `grow64` | 2 of 3 | 1.083..1.092, 1.116 | 1.082..1.091, 1.116 | 1.082..1.101, 1.115 |
| 7763 | `wild` | 1 of 3 | 1.074..1.091, 1.108 | 1.229..1.236, 1.251 | 1.087..1.098, 1.110 |
| 9V74 | `grow64` | 3 of 3 | 1.081..1.105, 1.149 | 1.073..1.077, 1.111 | 1.066..1.102, 1.130 |
| 9V74 | `wild` | 3 of 3 | 1.121..1.148, 1.177 | 1.291..1.308, 1.336 | 1.118..1.145, 1.164 |
| 9V74 | `phase` | 1 of 3 | 1.057..1.074, 1.103 | 1.124..1.149, 1.165 | 1.051..1.074, 1.101 |
| 9V45 | `grow64` | 3 of 3 | 1.142..1.152, 1.168 | 1.106..1.123, 1.137 | 1.123..1.128, 1.148 |
| 9V45 | `wild` | 2 of 3 | 1.049..1.119, 1.144 | 1.233..1.297, 1.316 | 1.087..1.156, 1.176 |
| 6975P-C | `phase` | 1 of 3 | 1.040..1.061, 1.115 | 1.041..1.046, 1.056 | 1.020..1.031, 1.041 |

Time of one build over the other, range of the job ratios over the three selected jobs of each class.

| scenario | `production-fast` / `production`, AMD | same, Intel | `carve-first` added, AMD | same, Intel |
|---|---|---|---|---|
| `grow64` | 1.001..1.039 | 0.936..0.963 | 0.979..1.007 | 0.977..0.992 |
| `grow1k` | 0.972..1.011 | 0.952..1.018 | 0.994..1.008 | 0.977..1.000 |
| `growmix` | 0.864..0.909 | 0.945..0.978 | 0.991..1.005 | 0.995..1.006 |
| `regrow` | 0.781..0.895 | 0.834..0.849 | 0.994..1.018 | 1.001..1.012 |
| `large` | 0.965..1.002 | 0.991..1.003 | 1.006..1.021 | 1.018..1.024 |
| `wild` | 0.851..0.889 | 0.892..0.916 | 0.988..1.036 | 1.031..1.075 |
| `phase` | 0.934..0.976 | 0.995..1.020 | 0.987..1.003 | 0.962..0.991 |

Memory, all 15 selected jobs.

| scenario | `production-fast` / mi peak RSS (delta MiB) | `production-fast` - `production`, MiB | `carve-first` adds, MiB |
|---|---|---|---|
| `grow64` | 1.065..1.065 (+75.8..+75.9) | -0.0..+0.0 | -0.0..+0.0 |
| `grow1k` | 1.009..1.009 (+9.5..+9.6) | -0.0..+0.0 | -0.0..+0.0 |
| `growmix` | 1.050..1.050 (+58.4..+58.5) | -6.1..-6.1 | +0.0..+0.0 |
| `regrow` | 1.048..1.048 (+28.3..+28.4) | -6.0..-6.0 | +0.5..+0.5 |
| `large` | 0.428..0.428 (-702.4..-702.3) | +0.0..+0.0 | +7.8..+7.8 |
| `wild` | 0.279..0.279 (-303.4..-303.3) | +2.1..+2.2 | +64.3..+64.3 |
| `phase` | 0.541..0.542 (-250.7..-250.6) | -0.1..-0.1 | +26.0..+26.0 |
<!-- END p627:facts -->

## 3. Reading

- `production-fast` removes the failures of `production` in `growmix` and `regrow` on AMD and cuts the `wild` gap, which stays too large on all three AMD classes.
- `grow64` is not improved by the bundle on AMD and is slower than `production` on EPYC 9V45. It is the largest remaining problem of the bundle there.
- The two `phase` failures of `production-fast` come from one job each. On 6975P-C `production` itself passes.
- **`carve-first`.** The only gained cell is `phase` on 6975P-C, where one job of `production-fast` was above the bound. With 56 cells per candidate and no multiplicity correction (design 8.8) one such cell can be chance. On EPYC 9V45 `grow64` gets closer and still fails. In `wild` the added build is slower on EPYC 9V45 and on both Intel classes, and it adds the memory shown above.
- On one thread `production-fast` uses about as much memory as `production`. The cost of its larger thread cache with many threads was not measured.

## 4. Runs

- 24 series dispatches of at most 40, all from tag `p627-series-20261222` = commit `e3a1ea27e3e398381715bba18df487b09e5f3190` (in main through PR 672), all successful at attempt 1, no void job. The stop rule was met: at least three valid jobs on each of the four stop classes. Xeon 8573C was drawn as well and is reported.
- Trial 51094441714 is not evidence. It ran from `a13e586b7`, which differs from the series commit only in one test file and two generated inventories; its tables were read before the series started, and no rule, threshold or tool changed after that.
- The series was dispatched in batches of six; the CPU class and job status were read between batches, no time and no RSS.
- Each job proved on its host that the write prefetch is in every B and C binary, is executed, and is absent from A, that `carve-first` serves blocks in a diagnostic build, and that all 36 timed binaries differ (design 8.4).
- Entry point: the `GlobalAlloc` methods of a static `SeferAlloc` called by `examples/g1_wild_judge`, not an installed `#[global_allocator]`.

## 5. Not covered

Multi-threaded loads, Windows, macOS, an installed global allocator, whether the grouped free-list links are used in each job.

## 6. Files and reproduction

`docs/perf/p627/results/` holds one archive per job, `manifest.sha256.json` and `dispatches.tsv` (unedited `gh run list` output). From the repository root:

```text
python -B -I -X utf8 docs/perf/p627/p627_tools.py digest --results docs/perf/p627/results --check docs/perf/P627_G1_LAYOUT_RANDOMIZED_STANDING_RESULTS_generated.md
python -B -I -X utf8 docs/perf/p627/p627_facts.py --check
```

A new job: dispatch `.github/workflows/p627_slot.yml` from the tag.
