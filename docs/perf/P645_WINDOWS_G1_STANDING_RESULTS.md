# P645 results: Windows against mimalloc, `production-fast` meets 30 of 35 time cells

Measurement only, 2026-12-23, task #590. No shipped code, feature or default changed.

- Design and rules: `docs/perf/P645_WINDOWS_G1_STANDING_DESIGN.md`.
- Verdict and every table, generated: `docs/perf/P645_WINDOWS_G1_STANDING_RESULTS_generated.md`;
  CSV `docs/perf/P645_WINDOWS_G1_STANDING_RESULTS_summary.csv`; raw records `docs/perf/p645/results/`.
- Series commit `3568e3d03f10be27bfff5e0317aa897754344c9f`; 24 of at most 40 dispatches, no void job;
  every stop class covered (EPYC 7763, EPYC 9V74, Xeon 8573C).
- Entry point: `sefer_default`, the allocator a program installs as `#[global_allocator]`.

## Verdict: NOT MET for both builds

A cell is one CPU class and one scenario; it passes when the upper bound against mimalloc
is at most 1.10 in all of the first three valid jobs. 35 cells: five classes, seven scenarios.

| build | time cells met | memory cells met | cells that miss time |
|---|---|---|---|
| `production` | 22 of 35 | 35 of 35 | `wild` on all five; `grow64` on four; `regrow` on EPYC 9V45 and Xeon 6973P-C; `phase` on EPYC 7763 and 9V74 |
| `production-fast` | 30 of 35 | 35 of 35 | `wild` on EPYC 7763, 9V74, 9V45; `grow64` on EPYC 9V74 and 9V45 |

`production-fast` meets every cell on both Intel classes. Pooled over all valid jobs of a class,
its misses are `wild` 1.1460 (7763), 1.0981 (9V74), 1.1144 (9V45), and `grow64` 1.0580 (9V74)
and 1.0638 (9V45). `grow64` on EPYC 9V74 misses by one job's interval (1.0751 [1.0478; 1.1032]);
on EPYC 9V45 two jobs miss, one of them with its point (1.1202).

## Reported, no verdict

- Peak commit of `wild` and `phase` is 2.8 and 3.2 times mimalloc, although the working set is
  equal or lower (task #591).
- The slow-launch trigger of P632 is not reached.

## What follows

This is the baseline before the Windows changes of task #590 (hot paths of `alloc` and `free`
without saved registers, the opt-in 64 KiB pages). Each is judged by its own pair run; one
confirming series follows for what is adopted.

## Reproduce

```sh
python -B -I -X utf8 docs/perf/p645/p645_tools.py digest --results docs/perf/p645/results \
  --check docs/perf/P645_WINDOWS_G1_STANDING_RESULTS_generated.md
```
