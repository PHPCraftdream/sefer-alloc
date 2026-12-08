# P337 summary — five-arm per-cell means

Derived only from the raw JSONL + machine identity (mean-based;
paired geometric-mean CIs and the strict schedule/oracle validation
live in the reducer's report).

HEAD `6a36cc2b5bf0f2aa2c7331cb300c3b0e99d83101`, rustc 1.100.1 (20ddd0171 2026-11-25),
CPU: AMD EPYC 9V74 80-Core Processor (4 logical cores), THP: always [madvise] never.

| cell | arm | n | mean ns/op | median ns/op | vs mi | vs sefer |
|---|---|---:|---:|---:|---:|---:|
| z1m-warm | mi | 1080 | 31884.574 | 32244.999 | 1.000 | 1.005 |
| z1m-warm | sefer | 1080 | 31716.723 | 31976.706 | 0.995 | 1.000 |
| z1m-warm | sefer-alloc-only | 1080 | 34781.725 | 34880.174 | 1.091 | 1.097 |
| z1m-warm | sefer-realloc-move | 1080 | 31643.173 | 31853.517 | 0.992 | 0.998 |
| z1m-warm | sefer-usable-prefix | 1080 | 34814.013 | 34902.923 | 1.092 | 1.098 |
| z1m-fresh | mi | 1080 | 35939.506 | 36009.405 | 1.000 | 0.915 |
| z1m-fresh | sefer | 1080 | 39299.145 | 39392.617 | 1.093 | 1.000 |
| z1m-fresh | sefer-alloc-only | 1080 | 40678.974 | 41043.454 | 1.132 | 1.035 |
| z1m-fresh | sefer-realloc-move | 1080 | 39051.881 | 39141.171 | 1.087 | 0.994 |
| z1m-fresh | sefer-usable-prefix | 1080 | 40681.575 | 41047.269 | 1.132 | 1.035 |
| realloc-x2-4mib-copied | mi | 1080 | 52825.529 | 52268.625 | 1.000 | 0.591 |
| realloc-x2-4mib-copied | sefer | 1080 | 89441.792 | 88188.125 | 1.693 | 1.000 |
| realloc-x2-4mib-copied | sefer-alloc-only | 1080 | 89117.309 | 87630.469 | 1.687 | 0.996 |
| realloc-x2-4mib-copied | sefer-realloc-move | 1080 | 50893.541 | 50138.375 | 0.963 | 0.569 |
| realloc-x2-4mib-copied | sefer-usable-prefix | 1080 | 54950.628 | 54420.219 | 1.040 | 0.614 |
| realloc-x1p25-1mib-copied | mi | 1080 | 4396.252 | 4003.375 | 1.000 | 0.630 |
| realloc-x1p25-1mib-copied | sefer | 1080 | 6980.563 | 6747.297 | 1.588 | 1.000 |
| realloc-x1p25-1mib-copied | sefer-alloc-only | 1080 | 7003.590 | 6760.907 | 1.593 | 1.003 |
| realloc-x1p25-1mib-copied | sefer-realloc-move | 1080 | 7060.661 | 6781.140 | 1.606 | 1.011 |
| realloc-x1p25-1mib-copied | sefer-usable-prefix | 1080 | 7021.498 | 6757.969 | 1.597 | 1.006 |
| realloc-x2-4mib-copied-warm | mi | 1080 | 25858.509 | 25408.562 | 1.000 | 0.322 |
| realloc-x2-4mib-copied-warm | sefer | 1080 | 80338.625 | 79393.875 | 3.107 | 1.000 |
| realloc-x2-4mib-copied-warm | sefer-alloc-only | 1080 | 80360.611 | 79235.719 | 3.108 | 1.000 |
| realloc-x2-4mib-copied-warm | sefer-realloc-move | 1080 | 41988.277 | 41460.875 | 1.624 | 0.523 |
| realloc-x2-4mib-copied-warm | sefer-usable-prefix | 1080 | 46053.630 | 45662.906 | 1.781 | 0.573 |
| realloc-x1p25-1mib-copied-warm | mi | 1080 | 4020.920 | 3933.562 | 1.000 | 0.614 |
| realloc-x1p25-1mib-copied-warm | sefer | 1080 | 6550.473 | 6350.485 | 1.629 | 1.000 |
| realloc-x1p25-1mib-copied-warm | sefer-alloc-only | 1080 | 6554.036 | 6334.953 | 1.630 | 1.001 |
| realloc-x1p25-1mib-copied-warm | sefer-realloc-move | 1080 | 6590.565 | 6374.562 | 1.639 | 1.006 |
| realloc-x1p25-1mib-copied-warm | sefer-usable-prefix | 1080 | 6602.084 | 6360.610 | 1.642 | 1.008 |
