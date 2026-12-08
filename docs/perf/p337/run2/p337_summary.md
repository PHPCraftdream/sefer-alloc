# P337 summary — five-arm per-cell means

Derived only from the raw JSONL + machine identity (mean-based;
paired geometric-mean CIs and the strict schedule/oracle validation
live in the reducer's report).

HEAD `6a36cc2b5bf0f2aa2c7331cb300c3b0e99d83101`, rustc 1.100.1 (20ddd0171 2026-11-25),
CPU: AMD EPYC 9V74 80-Core Processor (4 logical cores), THP: always [madvise] never.

| cell | arm | n | mean ns/op | median ns/op | vs mi | vs sefer |
|---|---|---:|---:|---:|---:|---:|
| z1m-warm | mi | 1080 | 34231.860 | 33379.337 | 1.000 | 1.013 |
| z1m-warm | sefer | 1080 | 33781.380 | 32803.549 | 0.987 | 1.000 |
| z1m-warm | sefer-alloc-only | 1080 | 36605.114 | 35816.875 | 1.069 | 1.084 |
| z1m-warm | sefer-realloc-move | 1080 | 33782.985 | 32838.039 | 0.987 | 1.000 |
| z1m-warm | sefer-usable-prefix | 1080 | 36599.323 | 35787.143 | 1.069 | 1.083 |
| z1m-fresh | mi | 1080 | 38154.765 | 37888.933 | 1.000 | 0.918 |
| z1m-fresh | sefer | 1080 | 41557.226 | 40938.868 | 1.089 | 1.000 |
| z1m-fresh | sefer-alloc-only | 1080 | 40781.030 | 40225.692 | 1.069 | 0.981 |
| z1m-fresh | sefer-realloc-move | 1080 | 41248.994 | 40647.227 | 1.081 | 0.993 |
| z1m-fresh | sefer-usable-prefix | 1080 | 40796.795 | 40235.789 | 1.069 | 0.982 |
| realloc-x2-4mib-copied | mi | 1080 | 52093.953 | 49829.969 | 1.000 | 0.578 |
| realloc-x2-4mib-copied | sefer | 1080 | 90069.722 | 88498.719 | 1.729 | 1.000 |
| realloc-x2-4mib-copied | sefer-alloc-only | 1080 | 90000.486 | 88089.375 | 1.728 | 0.999 |
| realloc-x2-4mib-copied | sefer-realloc-move | 1080 | 52265.830 | 51355.344 | 1.003 | 0.580 |
| realloc-x2-4mib-copied | sefer-usable-prefix | 1080 | 56968.734 | 55906.281 | 1.094 | 0.632 |
| realloc-x1p25-1mib-copied | mi | 1080 | 4312.452 | 3811.985 | 1.000 | 0.606 |
| realloc-x1p25-1mib-copied | sefer | 1080 | 7120.867 | 6765.015 | 1.651 | 1.000 |
| realloc-x1p25-1mib-copied | sefer-alloc-only | 1080 | 7121.569 | 6781.593 | 1.651 | 1.000 |
| realloc-x1p25-1mib-copied | sefer-realloc-move | 1080 | 7184.114 | 6783.485 | 1.666 | 1.009 |
| realloc-x1p25-1mib-copied | sefer-usable-prefix | 1080 | 7190.219 | 6814.468 | 1.667 | 1.010 |
| realloc-x2-4mib-copied-warm | mi | 1080 | 27054.681 | 26242.000 | 1.000 | 0.329 |
| realloc-x2-4mib-copied-warm | sefer | 1080 | 82264.593 | 80047.688 | 3.041 | 1.000 |
| realloc-x2-4mib-copied-warm | sefer-alloc-only | 1080 | 81654.665 | 79836.969 | 3.018 | 0.993 |
| realloc-x2-4mib-copied-warm | sefer-realloc-move | 1080 | 43801.375 | 42883.594 | 1.619 | 0.532 |
| realloc-x2-4mib-copied-warm | sefer-usable-prefix | 1080 | 48539.790 | 47337.156 | 1.794 | 0.590 |
| realloc-x1p25-1mib-copied-warm | mi | 1080 | 4312.167 | 4107.906 | 1.000 | 0.646 |
| realloc-x1p25-1mib-copied-warm | sefer | 1080 | 6671.890 | 6362.407 | 1.547 | 1.000 |
| realloc-x1p25-1mib-copied-warm | sefer-alloc-only | 1080 | 6710.115 | 6373.640 | 1.556 | 1.006 |
| realloc-x1p25-1mib-copied-warm | sefer-realloc-move | 1080 | 6724.346 | 6355.500 | 1.559 | 1.008 |
| realloc-x1p25-1mib-copied-warm | sefer-usable-prefix | 1080 | 6651.533 | 6346.422 | 1.543 | 0.997 |
