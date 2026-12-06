Time ratio sefer-thp / sefer (default configuration), geometric mean [95% CI] (below 1: the THP arm is faster):

| cell | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (Intel(R) Xeon(R) 6975P-C) | run3 (AMD EPYC 7763 64-Core Processor) |
|---|---:|---:|---:|
| z1m-warm | 1.011 [1.000; 1.022] | 0.999 [0.994; 1.004] | 0.999 [0.994; 1.004] |
| z1m-fresh | 1.002 [0.984; 1.020] | 0.996 [0.983; 1.009] | 0.994 [0.991; 0.998] |
| realloc-x2-4mib-copied | 0.555 [0.547; 0.562] | 0.798 [0.775; 0.822] | 0.555 [0.544; 0.567] |
| realloc-x1p25-1mib-copied | 0.991 [0.956; 1.027] | 1.003 [0.951; 1.057] | 0.965 [0.922; 1.010] |
| realloc-x2-4mib-copied-warm | 0.515 [0.495; 0.537] | 0.724 [0.694; 0.754] | 0.506 [0.492; 0.519] |
| realloc-x1p25-1mib-copied-warm | 0.999 [0.964; 1.035] | 0.971 [0.935; 1.008] | 1.010 [0.969; 1.052] |

Time ratio sefer-thp / mimalloc, geometric mean [95% CI]:

| cell | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (Intel(R) Xeon(R) 6975P-C) | run3 (AMD EPYC 7763 64-Core Processor) |
|---|---:|---:|---:|
| z1m-warm | 0.986 [0.971; 1.002] | 1.075 [1.058; 1.092] | 1.217 [1.208; 1.226] |
| z1m-fresh | 1.106 [1.087; 1.125] | 1.045 [1.030; 1.060] | 1.288 [1.280; 1.296] |
| realloc-x2-4mib-copied | 0.712 [0.696; 0.728] | 0.522 [0.500; 0.545] | 0.729 [0.709; 0.749] |
| realloc-x1p25-1mib-copied | 1.388 [1.306; 1.475] | 0.735 [0.680; 0.793] | 1.543 [1.458; 1.632] |
| realloc-x2-4mib-copied-warm | 1.244 [1.217; 1.272] | 0.852 [0.808; 0.899] | 1.189 [1.153; 1.225] |
| realloc-x1p25-1mib-copied-warm | 1.348 [1.285; 1.415] | 0.627 [0.599; 0.656] | 1.527 [1.465; 1.591] |

Mechanism evidence, sefer-thp launches: distinct values of `advised_bytes_delta` and `charged_bytes_delta` per cell (bytes):

| cell | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (Intel(R) Xeon(R) 6975P-C) | run3 (AMD EPYC 7763 64-Core Processor) |
|---|---:|---:|---:|
| z1m-warm | 0 | 0 | 0 |
| z1m-fresh | 0 | 0 | 0 |
| realloc-x2-4mib-copied | 4194304 | 4194304 | 4194304 |
| realloc-x1p25-1mib-copied | 0 | 0 | 0 |
| realloc-x2-4mib-copied-warm | 4194304 | 4194304 | 4194304 |
| realloc-x1p25-1mib-copied-warm | 0 | 0 | 0 |
| z1m-warm (charged) | 0 | 0 | 0 |
| z1m-fresh (charged) | 0 | 0 | 0 |
| realloc-x2-4mib-copied (charged) | 0 | 0 | 0 |
| realloc-x1p25-1mib-copied (charged) | 0 | 0 | 0 |
| realloc-x2-4mib-copied-warm (charged) | 0 | 0 | 0 |
| realloc-x1p25-1mib-copied-warm (charged) | 0 | 0 | 0 |

Timed phase, Sefer default / sefer-thp / mimalloc: minor faults, resident-set delta (KiB) and `AnonHugePages` at the end of the phase (KiB):

| cell, quantity | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (Intel(R) Xeon(R) 6975P-C) | run3 (AMD EPYC 7763 64-Core Processor) |
|---|---:|---:|---:|
| z1m-warm, minor faults | 16130 / 16129 / 25 | 16130 / 16130 / 25 | 16129 / 16129 / 25 |
| z1m-warm, RSS delta KiB | 64516 / 64516 / 27332 | 64516 / 64516 / 27284 | 64516 / 64516 / 27288 |
| z1m-warm, AnonHugePages end KiB | 0 / 0 / 98304 | 0 / 0 / 98304 | 0 / 0 / 98304 |
| z1m-fresh, minor faults | 33783 / 33782 / 74 | 33783 / 33783 / 74 | 33782 / 33782 / 74 |
| z1m-fresh, RSS delta KiB | 131644 / 131640 / 140004 | 131644 / 131644 / 139940 | 131640 / 131640 / 139946 |
| z1m-fresh, AnonHugePages end KiB | 0 / 0 / 143360 | 0 / 0 / 143360 | 0 / 0 / 143360 |
| realloc-x2-4mib-copied, minor faults | 1099 / 588 / 8 | 1099 / 588 / 8 | 1099 / 588 / 8 |
| realloc-x2-4mib-copied, RSS delta KiB | 2388 / 4432 / 14340 | 2388 / 4432 / 14340 | 2388 / 4432 / 14340 |
| realloc-x2-4mib-copied, AnonHugePages end KiB | 0 / 4096 / 18432 | 0 / 4096 / 18432 | 0 / 4096 / 18432 |
| realloc-x2-4mib-copied-warm, minor faults | 1000 / 489 / 3 | 1000 / 489 / 3 | 1000 / 489 / 3 |
| realloc-x2-4mib-copied-warm, RSS delta KiB | 2096 / 4140 / 6144 | 2096 / 4140 / 6144 | 2096 / 4140 / 6144 |
| realloc-x2-4mib-copied-warm, AnonHugePages end KiB | 0 / 4096 / 18432 | 0 / 4096 / 18432 | 0 / 4096 / 18432 |
