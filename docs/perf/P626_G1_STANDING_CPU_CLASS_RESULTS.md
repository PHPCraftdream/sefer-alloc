# P626 — G1 standing of current `production` against mimalloc by CPU class: results (measurement-only)

Task #558. Design: `docs/perf/P626_G1_STANDING_CPU_CLASS_DESIGN.md`. No runtime code and no default changed.

## 1. What was measured

- Entry point: `SeferAlloc` and `mimalloc::MiMalloc` through the `GlobalAlloc` methods, called by `examples/g1_wild_judge`. It is not an installed `#[global_allocator]`.
- Source: commit `1be1e13b06cb6954ca6eaf6ae1205a92c47c765e`, build `cargo build --release --example g1_wild_judge --features production`. One source tree, lock file and rustc for all jobs; the digest checks this.
- 49 dispatches, 49 valid jobs, 504 records per job, one host and one CPU class per job.
- Every record passed the compact-layout, operation-count and checksum oracles.

## 2. Verdicts

A verdict comes from the first three valid jobs of a class in run-id order. P means the upper bound of the paired 95% interval of sefer/mi time is at most 1.10 in all three jobs. F means parity within 1.10 is not shown.

The table is copied from the generated report.

time axis

Legend: P = PASS, F = FAIL, ID = insufficient data, NR = class not observed.

| class | grow64 | grow1k | growmix | regrow | large | wild | phase |
|---|---|---|---|---|---|---|---|
| `INTEL(R) XEON(R) PLATINUM 8573C` | P | P | P | P | P | P | F |
| `AMD EPYC 7763 64-Core Processor` | F | P | F | P | P | F | F |
| `AMD EPYC 9V74 80-Core Processor` | F | P | F | F | P | F | F |
| `Intel(R) Xeon(R) 6973P-C` | NR | NR | NR | NR | NR | NR | NR |
| `Intel(R) Xeon(R) 6975P-C` | F | P | F | P | P | P | F |
| `AMD EPYC 9V45 96-Core Processor` | F | P | F | F | P | F | F |
| `Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz` | ID | ID | ID | ID | ID | ID | ID |

memory axis

Legend: P = PASS, F = FAIL, ID = insufficient data, NR = class not observed.

| class | grow64 | grow1k | growmix | regrow | large | wild | phase |
|---|---|---|---|---|---|---|---|
| `INTEL(R) XEON(R) PLATINUM 8573C` | P | P | P | P | P | P | P |
| `AMD EPYC 7763 64-Core Processor` | P | P | P | P | P | P | P |
| `AMD EPYC 9V74 80-Core Processor` | P | P | P | P | P | P | P |
| `Intel(R) Xeon(R) 6973P-C` | NR | NR | NR | NR | NR | NR | NR |
| `Intel(R) Xeon(R) 6975P-C` | P | P | P | P | P | P | P |
| `AMD EPYC 9V45 96-Core Processor` | P | P | P | P | P | P | P |
| `Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz` | ID | ID | ID | ID | ID | ID | ID |

- **Memory:** no violation in any scenario on the five classes with a verdict.
- **Time on AMD:** `wild` fails on all three AMD classes with every selected interval wholly above 1.10. `phase` and `growmix` fail on all three, `regrow` on two.
- **Time on Intel:** the failures are close to the bound. Section 3 explains why such cells need a second look.

All intervals are in `P626_G1_STANDING_CPU_CLASS_RESULTS_generated.md`, one CSV row per job and scenario in `P626_G1_STANDING_CPU_CLASS_RESULTS_summary.csv`.

## 3. The interval does not include code layout

`grow64` on Xeon 6975P-C was 0.985 in P608 and 1.09–1.11 here. Two extra runs explain it (`docs/perf/p626/layout/`, tables in `P626_G1_STANDING_CPU_CLASS_RESULTS_layout_generated.md`):

- Twelve commits on one host. On Xeon 6973P-C sefer's `grow64` time rises by 1.0505 [1.0435; 1.0575] at `77516f971`, which changes only the judge. The hot instructions of `a_alloc` and `a_dealloc` before and after are the same (`llvm-objdump` of the two judges, binaries not archived); their addresses differ.
- One source linked in twelve section orders. On 6975P-C the `grow64` ratio ranges from 0.982 to 1.115 with the link order. On the AMD hosts the range is 1 to 6 % per scenario.

Each P626 job used one link order, so its interval does not contain this spread. Averaged over link orders, on one or two hosts per class:

- `grow64` is within 1.10 on 6975P-C, 7763 and 9V74, although P626 gives F there.
- `growmix` is within 1.10 on 6975P-C and above it on 7763 and 9V74.
- `wild` stays far above 1.10 on 7763 and 9V74. Layout does not explain that gap.

The P626 verdicts stand as the outcome of the preregistered rule. Cells near 1.10 are not evidence for or against the goal. The next slot links every round in a different order.

## 4. Deviation from the preregistered stop rule

The design continues until five mandatory classes are covered or 80 dispatches are used. The series stopped at 49. Xeon 6973P-C was never drawn and stays "not observed". Reason: the layout finding shows that further jobs of the same definition would repeat its bias. The verdict of every covered cell was already fixed by its first three jobs, so stopping changes none of them.

## 5. Reproduction

```
python -B -I -X utf8 docs/perf/p626/p626_pack_results.py --check --results docs/perf/p626/results
python -B -I -X utf8 docs/perf/p626/p626_results_digest.py --results docs/perf/p626/results --check-report docs/perf/P626_G1_STANDING_CPU_CLASS_RESULTS_generated.md
python -B -I -X utf8 docs/perf/p626/p626_layout_digest.py --check docs/perf/P626_G1_STANDING_CPU_CLASS_RESULTS_layout_generated.md
```

The layout runs used throwaway workflows on a branch that was not merged; `docs/perf/p626/layout/*_workflow.yml` are their exact texts. GitHub runs: 50954407588 (history), 50958320852 (link order).
