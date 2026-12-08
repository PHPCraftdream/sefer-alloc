# P337 summary — five-arm per-cell means

Derived only from the raw JSONL + machine identity (mean-based;
paired geometric-mean CIs and the strict schedule/oracle validation
live in the reducer's report).

HEAD `6a36cc2b5bf0f2aa2c7331cb300c3b0e99d83101`, rustc 1.100.1 (20ddd0171 2026-11-25),
CPU: AMD EPYC 7763 64-Core Processor (4 logical cores), THP: always [madvise] never.

| cell | arm | n | mean ns/op | median ns/op | vs mi | vs sefer |
|---|---|---:|---:|---:|---:|---:|
| z1m-warm | mi | 1080 | 45252.137 | 44602.486 | 1.000 | 0.794 |
| z1m-warm | sefer | 1080 | 57008.406 | 56133.986 | 1.260 | 1.000 |
| z1m-warm | sefer-alloc-only | 1080 | 51417.867 | 51236.879 | 1.136 | 0.902 |
| z1m-warm | sefer-realloc-move | 1080 | 56941.844 | 56083.018 | 1.258 | 0.999 |
| z1m-warm | sefer-usable-prefix | 1080 | 51394.605 | 51266.501 | 1.136 | 0.902 |
| z1m-fresh | mi | 1080 | 51763.663 | 51633.584 | 1.000 | 0.751 |
| z1m-fresh | sefer | 1080 | 68903.669 | 68583.870 | 1.331 | 1.000 |
| z1m-fresh | sefer-alloc-only | 1080 | 56577.658 | 56520.390 | 1.093 | 0.821 |
| z1m-fresh | sefer-realloc-move | 1080 | 68653.060 | 68350.954 | 1.326 | 0.996 |
| z1m-fresh | sefer-usable-prefix | 1080 | 56600.420 | 56536.303 | 1.093 | 0.821 |
| realloc-x2-4mib-copied | mi | 1080 | 70200.371 | 68744.531 | 1.000 | 0.768 |
| realloc-x2-4mib-copied | sefer | 1080 | 91431.901 | 88597.875 | 1.302 | 1.000 |
| realloc-x2-4mib-copied | sefer-alloc-only | 1080 | 91323.586 | 88263.250 | 1.301 | 0.999 |
| realloc-x2-4mib-copied | sefer-realloc-move | 1080 | 50638.717 | 50023.750 | 0.721 | 0.554 |
| realloc-x2-4mib-copied | sefer-usable-prefix | 1080 | 56970.432 | 56460.469 | 0.812 | 0.623 |
| realloc-x1p25-1mib-copied | mi | 1080 | 5745.871 | 5556.047 | 1.000 | 0.718 |
| realloc-x1p25-1mib-copied | sefer | 1080 | 8002.227 | 7584.843 | 1.393 | 1.000 |
| realloc-x1p25-1mib-copied | sefer-alloc-only | 1080 | 7994.209 | 7566.203 | 1.391 | 0.999 |
| realloc-x1p25-1mib-copied | sefer-realloc-move | 1080 | 8047.590 | 7574.968 | 1.401 | 1.006 |
| realloc-x1p25-1mib-copied | sefer-usable-prefix | 1080 | 7938.446 | 7567.781 | 1.382 | 0.992 |
| realloc-x2-4mib-copied-warm | mi | 1080 | 36768.178 | 35476.469 | 1.000 | 0.445 |
| realloc-x2-4mib-copied-warm | sefer | 1080 | 82696.254 | 79817.312 | 2.249 | 1.000 |
| realloc-x2-4mib-copied-warm | sefer-alloc-only | 1080 | 83256.903 | 79819.531 | 2.264 | 1.007 |
| realloc-x2-4mib-copied-warm | sefer-realloc-move | 1080 | 41614.021 | 41212.500 | 1.132 | 0.503 |
| realloc-x2-4mib-copied-warm | sefer-usable-prefix | 1080 | 47756.499 | 47552.563 | 1.299 | 0.577 |
| realloc-x1p25-1mib-copied-warm | mi | 1080 | 5286.314 | 5080.453 | 1.000 | 0.703 |
| realloc-x1p25-1mib-copied-warm | sefer | 1080 | 7520.131 | 7097.188 | 1.423 | 1.000 |
| realloc-x1p25-1mib-copied-warm | sefer-alloc-only | 1080 | 7452.701 | 7099.390 | 1.410 | 0.991 |
| realloc-x1p25-1mib-copied-warm | sefer-realloc-move | 1080 | 7393.523 | 7056.500 | 1.399 | 0.983 |
| realloc-x1p25-1mib-copied-warm | sefer-usable-prefix | 1080 | 7408.026 | 7117.093 | 1.401 | 0.985 |
