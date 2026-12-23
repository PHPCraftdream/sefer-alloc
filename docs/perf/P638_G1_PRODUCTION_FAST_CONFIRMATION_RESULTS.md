# P638 — confirming series of `production-fast` against mimalloc: results (measurement-only)

Task #581. `bench`: no runtime code, default or feature changed. Design, frozen before any series data: `docs/perf/P638_G1_PRODUCTION_FAST_CONFIRMATION_DESIGN.md`.

## 1. Answer

**NOT MET, by one cell.** `production-fast` with default settings passes 27 of the 28 time cells of the four stop classes and all 28 memory cells. The cell that fails is `wild` time on EPYC 9V74.

The strict rule (each of the first three jobs of a class) and the numbers pooled over all jobs of the class agree on every evaluated cell, so the answer does not depend on which of the two is used.

For comparison, the P627 series had 8 failing cells of 28 for the `production-fast` of that day. That series used other judge settings (explicit pool knobs), so the two counts are not a controlled before and after.

Verdict tables per class: `docs/perf/P638_G1_PRODUCTION_FAST_CONFIRMATION_RESULTS_generated.md`; all cells: `docs/perf/P638_G1_PRODUCTION_FAST_CONFIRMATION_RESULTS_summary.csv`.

## 2. Numbers

A ratio is time per operation (or median peak RSS) of the arm over mimalloc 0.1.52, below 1 is better. A cell passes on time when the upper bound of the paired 95 % interval is at most 1.10 in each of the first three valid jobs of the class. A memory violation needs a ratio above 1.10 and a delta above 64 MiB. The block is written by `docs/perf/p638/p638_facts.py` from the packed raw records.

<!-- BEGIN p638:facts -->
| class | valid jobs | stop class | time cells F, of 7 | `production-fast`: pooled upper bound above 1.10, of 7 | `production`: same |
|---|---|---|---|---|---|
| 7763 | 6 | yes | 0 | 0 | 4 |
| 9V74 | 7 | yes | 1 | 1 | 4 |
| 9V45 | 3 | yes | 0 | 0 | 4 |
| 6975P-C | 10 | yes | 0 | 0 | 0 |
| 8573C | 9 | no | 0 | 0 | 0 |
| 6973P-C | 2 | no | ID | fewer than 3 jobs | fewer than 3 jobs |
| 8370C | 3 | no | 0 | 0 | 0 |

Time cells that fail. Selected: range of the three job ratios to mimalloc, then the largest upper bound. "Above 1.10" counts the jobs whose upper bound is above it. Pooled: geometric mean over all valid jobs of the class with the 95 % t interval over jobs.

| class | scenario | selected jobs above 1.10 | `production-fast`, selected | all jobs above 1.10 | `production-fast`, pooled | `production`, pooled |
|---|---|---|---|---|---|---|
| 9V74 | `wild` | 3 of 3 | 1.100..1.119, 1.129 | 7 of 7 | 1.108 [1.101; 1.114] | 1.301 [1.291; 1.312] |

`production`, pooled upper bound above 1.10 (reported, not judged): 7763 `grow64`, `growmix`, `wild`, `phase`; 9V74 `growmix`, `regrow`, `wild`, `phase`; 9V45 `grow64`, `growmix`, `regrow`, `wild`.

All 40 valid jobs: `production-fast` over `production`, and memory against mimalloc.

| scenario | time, AMD | time, Intel | peak RSS / mi (delta MiB) | peak RSS - `production`, MiB | end RSS - `production`, MiB |
|---|---|---|---|---|---|
| `grow64` | 0.940..0.968 | 0.896..0.921 | 1.065..1.065 (+75.8..+75.9) | -0.0..+0.0 | +772.9..+772.9 |
| `grow1k` | 0.907..0.959 | 0.948..0.975 | 1.009..1.009 (+9.5..+9.6) | -0.0..+0.0 | +772.9..+772.9 |
| `growmix` | 0.871..0.908 | 0.951..0.979 | 1.050..1.050 (+58.4..+58.5) | -6.1..-6.1 | -6.0..-6.0 |
| `regrow` | 0.771..0.871 | 0.822..0.881 | 1.048..1.048 (+28.3..+28.4) | -6.0..-6.0 | +279.2..+279.3 |
| `large` | 0.875..0.911 | 0.899..0.909 | 0.453..0.453 (-672.0..-671.9) | +30.4..+30.4 | +80.6..+80.6 |
| `wild` | 0.811..0.872 | 0.835..0.875 | 0.280..0.280 (-303.1..-303.0) | +2.4..+2.4 | +15.5..+15.5 |
| `phase` | 0.919..0.946 | 0.930..0.960 | 0.545..0.545 (-248.8..-248.7) | +1.8..+1.9 | +1.4..+1.4 |
<!-- END p638:facts -->

## 3. Reading

- **`wild` on EPYC 9V74 is a real miss, not noise.** Every valid job of that class is above the bound, and so is the pooled interval. The design named this cell in advance as the likely one.
- In that same scenario `production-fast` needs far less memory than mimalloc (table above). Whether some of that memory can buy the missing time was not tested here.
- **A lead, not a finding.** On this cell the throwaway retention lever of P631 (arm `qm`, `docs/perf/P631_PRODUCTION_FAST_LEVERS_RESULTS_summary.csv`) stood at 1.080 [1.073; 1.088] and kept 115.6 MiB at the end; the shipped `peak-retention` keeps about 110 MiB. The two series differ in hosts and in the judge arm, so the difference may have another cause.
- Plain `production` is above the bound in four of seven scenarios on each of the three AMD classes by the pooled numbers (list above), and in none on the Intel classes with at least three jobs.
- `production-fast` is faster than `production` in every scenario, on AMD and on Intel.
- **Memory cost of `peak-retention`.** Peak RSS hardly moves. After the peak a process keeps much more than `production`, most in `grow64` and `grow1k` (end RSS column); in `grow64` this ends 76 MiB above mimalloc, which keeps its memory as well.
- **Slow mode (P632).** The trigger is not reached: `production-fast` and `production` have about the same small share of slow launches in `phase` and `wild` (generated report). P632 is not reopened.

By the frozen rule there is no new round of lever search after this series. The failing cell and the options go to the owner.

## 4. Runs

- 40 series dispatches of at most 40, all from fork tag `p638-series-20261223` = commit `92688974228c45696a0308a016d8311da63fd2eb` (main after PR 678), all successful at attempt 1, no void series job. The stop rule was met: the third job of the last open class (EPYC 9V45) came in the final batch.
- Trial 51223814593 is not evidence. It ran before the series and its tables were read; no rule, threshold or tool changed after that. The generated report counts it as its one void job.
- The series was dispatched in batches of eight; only the CPU class and the job status were read between batches. The scripts for this report were written before any series time was read.
- Each job proved on its host what design section 7 lists: the feature composition, the write prefetch present and executed in the B builds only, 24 different timed binaries, the retention policy on with its limits, and the retained memory visible in the timed binaries.
- Entry point: the `GlobalAlloc` methods of a static `SeferAlloc` called by `examples/g1_wild_judge`, not an installed `#[global_allocator]`.

## 5. Not covered

Multi-threaded loads, Windows, macOS, ARM, an installed global allocator, several threads sharing the retention budget. Xeon 6973P-C had two jobs only, one short of an answer. No multiplicity correction.

## 6. Files and reproduction

`docs/perf/p638/results/` holds one archive per job, `manifest.sha256.json` and `dispatches.tsv` (unedited `gh run list` output). From the repository root:

```text
python -B -I -X utf8 docs/perf/p638/p638_tools.py digest --results docs/perf/p638/results --check docs/perf/P638_G1_PRODUCTION_FAST_CONFIRMATION_RESULTS_generated.md
python -B -I -X utf8 docs/perf/p638/p638_facts.py --check
```

A new job: dispatch `.github/workflows/p638_slot.yml` from the tag.
