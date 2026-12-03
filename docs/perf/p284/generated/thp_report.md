# Owner phase with and without THP (9 repetitions per cell and label, 144 processes)

## Paired ratios of the owner phase wall time (geometric mean of per-repetition ratios, 95% t interval on the logs)

| cell | Sefer / mimalloc (THP default) | Sefer / mimalloc (THP off) | Sefer THP default / THP off | mimalloc THP default / THP off |
|---|---:|---:|---:|---:|
| total_S4_B64 | 1.90 [1.64; 2.20] | 1.70 [1.44; 2.01] | 0.97 [0.91; 1.03] | 0.87 [0.68; 1.11] |
| total_S16_B64 | 2.05 [1.95; 2.16] | 1.87 [1.80; 1.96] | 0.89 [0.84; 0.93] | 0.81 [0.78; 0.84] |
| total_S16_B1024 | 2.26 [1.99; 2.57] | 1.40 [1.29; 1.52] | 0.83 [0.71; 0.96] | 0.51 [0.48; 0.55] |
| total_S64_B64 | 1.94 [1.82; 2.06] | 1.74 [1.64; 1.84] | 1.02 [0.97; 1.08] | 0.92 [0.86; 0.98] |

## Medians per label (upper-middle median over repetitions)

| cell | label | owner phase (ms) | user CPU (ms) | system CPU (ms) | minor faults | AnonHugePages before (MiB) | AnonHugePages after (MiB) |
|---|---|---:|---:|---:|---:|---:|---:|
| total_S4_B64 | sefer | 3.63 | 2.9 | 0.8 | 466 | 14.0 | 14.0 |
| total_S4_B64 | mi | 1.76 | 1.0 | 1.0 | 461 | 18.0 | 18.0 |
| total_S4_B64 | sefer_off | 3.67 | 3.0 | 0.9 | 466 | 0.0 | 0.0 |
| total_S4_B64 | mi_off | 1.99 | 1.9 | 0.6 | 466 | 4.0 | 4.0 |
| total_S16_B64 | sefer | 17.05 | 13.4 | 3.8 | 1860 | 62.0 | 62.0 |
| total_S16_B64 | mi | 8.29 | 6.4 | 2.0 | 1845 | 62.0 | 64.0 |
| total_S16_B64 | sefer_off | 19.27 | 17.4 | 2.1 | 1860 | 0.0 | 0.0 |
| total_S16_B64 | mi_off | 10.16 | 6.4 | 4.9 | 2871 | 4.0 | 4.0 |
| total_S16_B1024 | sefer | 3.19 | 3.0 | 0.0 | 116 | 58.0 | 58.0 |
| total_S16_B1024 | mi | 1.37 | 0.9 | 0.6 | 117 | 62.0 | 64.0 |
| total_S16_B1024 | sefer_off | 3.65 | 4.2 | 0.6 | 116 | 0.0 | 0.0 |
| total_S16_B1024 | mi_off | 2.68 | 2.0 | 1.2 | 1160 | 4.0 | 4.0 |
| total_S64_B64 | sefer | 72.62 | 65.3 | 9.0 | 7417 | 260.0 | 260.0 |
| total_S64_B64 | mi | 38.75 | 27.6 | 12.2 | 7385 | 234.0 | 256.0 |
| total_S64_B64 | sefer_off | 72.40 | 61.4 | 13.0 | 7437 | 0.0 | 0.0 |
| total_S64_B64 | mi_off | 41.36 | 28.0 | 15.8 | 13274 | 4.0 | 4.0 |

User and system CPU are `getrusage(RUSAGE_SELF)` differences around the owner phase. Their sum follows the phase time; on a kernel with tick-based accounting (the machine record of the run lists `CLK_TCK`) the split between the two is sampled per tick and is not a phase-local measurement. The split is listed for completeness and is not used for any conclusion of the report.

