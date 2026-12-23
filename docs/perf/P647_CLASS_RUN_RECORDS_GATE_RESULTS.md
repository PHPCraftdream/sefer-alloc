# P647 result: `class-run-records` is a GO and joins `production-fast`

Measurement, 2026-12-23, task #586. Preregistration `docs/perf/P647_CLASS_RUN_RECORDS_GATE_DESIGN.md` with
its section 11; generated tables `docs/perf/P647_CLASS_RUN_RECORDS_GATE_RESULTS_generated.md`; raw records
`docs/perf/p647/results/`. One series dispatch, run 51365156118 at `3d2b39f2f`, 30 hosts, all complete:
17 AMD, 13 Intel. Entry points: `sefer_default` (single-threaded) and `static SeferAlloc::new(Keep)`
(threaded). Arms: `production-fast` with the feature (`fr`) over without it (`f`).

| AMD, 17 hosts | `fr`/`f` [95 % CI] | bound |
|---|---|---|
| `grow64` | 0.9677 [0.9656; 0.9698] | met |
| `growmix` | 0.9737 [0.9719; 0.9754] | met |
| `regrow` | 0.9796 [0.9786; 0.9807] | met |
| `wild` | 0.9971 [0.9946; 0.9997] | met |
| `grow1k`, `phase`, `large` | 1.0003, 1.0000, 1.0015 | met |
| foreign frees, `mixed`, 4 threads | 1.0159 [1.0126; 1.0192] | 1.03, met |
| foreign frees, `fixed64`, 2 threads | 1.0114 [1.0063; 1.0166] | 1.03, met |

- Every GO cell is met on both vendors; no NO-GO cell is hit; the noise arm is inside its limits everywhere.
- Intel (13 hosts) has rules for five scenarios: `wild` 0.9923, `regrow` 0.9941, the others within 1.0020.
- **Memory, worst host:** peak of `grow64` 64 MiB lower, `growmix` 18, `regrow` 8; `grow1k` 1.9 MiB higher
  (the larger sidecar, predicted in the design).

## What it costs, plainly

- Programs that pass blocks between threads get slower by 0.3 to 1.6 % in this judge. The rule allowed 3 %.
  The effect is real: the intervals exclude 1.00 in three of the four cells.
- A segment that keeps receiving foreign frees takes its byte records again, so it saves no memory.
- Not covered: Windows, macOS, ARM, more than four threads, an installed global allocator.

## About the judge

The series used the judge with one shared function for all arms (P657). Both arms run the same judge source,
so the comparison stands; the ratios to mimalloc in the generated table are not a standing.
