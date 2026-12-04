# P288 — standing G1 comparison against mimalloc after the RP2 levers (control run)

`bench` — measurement only. One run of the G1 wild judge (`g1-wild-judge.yml`, manual dispatch) on `main` at `16887217`, which carries every
runtime lever merged so far: the leaf-chunk pool, the sidecar slab pool, the class-code tile records, the own-thread free bank, the leaf-only
carve preflight, the huge-page threshold 1 (PR 377) and the adaptive small pool in `production` (PR 380). This report changes no code.

## 0. Verdict

1. **Clean Sefer is slower than mimalloc in six of the seven G1 scenarios and faster in one.** Time ratios Sefer / mimalloc, paired over seven
   rounds (§2): `grow1k` 1.060, `phase` 1.091, `grow64` 1.247, `growmix` 1.252, `regrow` 1.268, `wild` 1.275, and `large` 0.699. The 95% intervals are
   narrow (for example `growmix` 1.240 to 1.264) and the judge's own headline (ratio of the minimum of 14 runs per arm) agrees within 0.03.
2. **Against the G1 judge of P237** (run `46350527911`, `main` at `093c922b`: ratios of medians 1.21 to 1.71 in six of seven scenarios and 0.72 for
   `large`, another runner CPU) the six slower scenarios now lie between 1.060 and 1.275. The figures are context, not a paired comparison: the
   runner CPU (this run: AMD EPYC 9V45) and the statistic differ.
3. **Memory.** Sefer's peak RSS is 7% to 12% above mimalloc's in the four growth scenarios (1.074 to 1.123) and far below it in `large` (0.430),
   `wild` (0.283) and `phase` (0.574).
4. **The goal "faster than mimalloc in every scenario" is not met.** The open gaps are 6% to 28% of time in six scenarios. The RP2 owner phase,
   a different shape, is separately open (P281, P284). What the later work established about the remaining gap: it is not instruction-bound
   (P284: time per instruction), the remaining instruction levers of the growth free path are about 1% (item 160, #286), a hot-segment-state
   mirror in its first form is a perf-gate NO-GO (P287), and a bulk return of wholly free segments through the existing pool is a NO-GO by
   code reading (card 147, #285). Hosted runners have no hardware counters, so the cost of the remaining cache misses cannot be attributed.
5. **Correction (2026-12-04, external review): the clause "it is not instruction-bound (P284: time per instruction)" of point 4 is withdrawn.**
   P284 measured the RP2 owner phase (the owner re-allocates the blocks that three other threads freed), not the G1 scenarios, and even there
   the picture differs by cell: in the 64-byte cells Sefer executes 1.25–1.34 times mimalloc's instructions at 1.87–2.06 times its time, so the
   instructions explain part of the gap; at 16×1024 it executes 0.61 times the instructions at 2.33 times the time. P284's time per instruction
   is the ratio of two separate measurements (time on CI, instruction counts from Callgrind), not a hardware-counter reading. This report
   establishes the size of the six G1 gaps, not their cause, and no report has decomposed them on `16887217`. The latest decomposition, P220
   (`docs/perf/P220_TEARDOWN_MISS_ATTRIBUTION.md`, `main` at `d5e89119`, before the levers merged from 27 November to 3 December, local host
   under a 10% CPU cap, Callgrind at scale 0.25), found `growmix` and `wild` losing in user time (1.38 and 1.26) and `regrow` in kernel time
   (1.45), and for `growmix` 1.26 times mimalloc's instructions with 5.5 times its simulated last-level read misses; none of this is
   re-established on `16887217`. A per-scenario decomposition by Callgrind instruction counts and simulated cache misses needs no hardware
   counters.

## 1. What was measured

`g1-wild-judge.yml` run `47271416355`, `main` at `168872174cdbd782a683355b007f78af4a2c9a79`, hosted Linux (AMD EPYC 9V45 96-Core Processor,
4 vCPU, 16,366,632 kB, kernel 7.0.0-1020-azure, THP `madvise`), seed 1, scale 1: seven scenarios, one process per run, 7 rounds of ABBA per
scenario (two runs of each arm per round, 14 per arm). Arms: SeferAlloc with `production` and mimalloc. The runner is a shared VM: only the
ratios between the arms of the same run are read. Raw records: `docs/perf/p288/raw.jsonl.gz` (196 records), the judge's own outputs
`docs/perf/p288/summary.csv` and `docs/perf/p288/judge_table.md`.

## 2. Time and peak resident set

Statistics: the judge's headline is the ratio of the minimum ns per operation over the 14 runs of each arm; the paired figure is, per round, the
ratio of the means of the two runs of each arm, then the geometric mean over the 7 rounds with a 95% t interval on the logs (6 degrees of
freedom); the RSS ratio is the ratio of the medians of the peak resident set. The script asserts that both ratios of the judge's summary are
reproduced from the raw records and that the two arms computed the same checksum.

| scenario | ops | Sefer ns/op (min of 14) | mimalloc ns/op (min of 14) | time ratio, judge headline (min / min) | time ratio, paired over 7 rounds [95% interval] | Sefer peak RSS (MiB, median) | mimalloc peak RSS (MiB, median) | RSS ratio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| grow64 | 33554432 | 8.95 | 7.30 | 1.226 | 1.247 [1.197; 1.299] | 1304 | 1162 | 1.122 |
| grow1k | 2097152 | 35.87 | 33.65 | 1.066 | 1.060 [1.047; 1.073] | 1119 | 1042 | 1.074 |
| growmix | 2920386 | 64.41 | 51.27 | 1.256 | 1.252 [1.240; 1.264] | 1305 | 1162 | 1.123 |
| regrow | 2191530 | 60.41 | 48.75 | 1.239 | 1.268 [1.249; 1.287] | 661 | 589 | 1.123 |
| large | 10374 | 3617.14 | 5229.92 | 0.692 | 0.699 [0.694; 0.703] | 528 | 1228 | 0.430 |
| wild | 8573461 | 12.92 | 10.15 | 1.273 | 1.275 [1.256; 1.295] | 119 | 421 | 0.283 |
| phase | 36626747 | 9.54 | 8.69 | 1.098 | 1.091 [1.081; 1.100] | 314 | 547 | 0.574 |

## 3. What is not claimed

- One run on one runner CPU: the intervals describe the rounds of this run, not the variation between runners.
- The b4 interleave judge, the RP2 judge and the instruction-count rows were not re-run for this report; the RP2 figures are those of P281 and P284.
- Windows is not measured. The operation mix of each scenario is the judge's (an operation is one alloc, free or realloc), so ns per operation
  is comparable between the arms of a scenario, not between scenarios.

## 4. Reproduction

```text
node docs/perf/p288/standing_report.mjs --csv <out.csv>                                       # prints the table, writes the CSV
node docs/perf/p288/standing_report.mjs --check docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md   # every table row of this report, verbatim
```

Summary CSV: `docs/perf/P288_STANDING_VS_MIMALLOC_20261204_summary.csv`.
