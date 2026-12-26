# P687 — churn faults of `large_dense` on other random streams

<!-- table -->
| `P678_THREAD` | build | predicted | three runs | median | within the rule |
|--:|---|--:|--:|--:|---|
| 0 | `production-fast` | 363,000 to 372,000 | 362,776 350,381 362,786 | 362,776 | yes |
| 0 | mimalloc | 145,000 to 191,000 | 153,011 195,815 185,339 | 185,339 | yes |
| 0 | mimalloc, no purge | 145,000 to 191,000 | 192,193 184,562 171,706 | 184,562 | yes |
| 4 | `production-fast` | 482,000 to 498,000 | 484,475 461,395 484,477 | 484,475 | yes |
| 4 | mimalloc | 240,000 to 312,000 | 272,013 263,982 304,335 | 272,013 | yes |
| 8 | `production-fast` | 398,000 to 431,000 | 401,024 401,025 401,020 | 401,024 | yes |
| 8 | mimalloc | 200,000 to 260,000 | 239,509 257,421 218,363 | 239,509 | yes |
| 12 | `production-fast` | 382,000 to 415,000 | 389,403 389,411 382,305 | 389,403 | yes |
| 12 | mimalloc | 217,000 to 271,000 | 241,360 276,815 249,655 | 249,655 | yes |
| 16 | `production-fast` | 452,000 to 468,000 | 451,679 451,684 451,679 | 451,679 | yes |
| 16 | mimalloc | 222,000 to 251,000 | 239,345 277,905 264,299 | 264,299 | yes |

- Model of our cache: accepted. Model of mimalloc: accepted.
- Without purge: inside the range; all faults x 4 KiB are 1.000 to 1.001 of mimalloc's peak.
- Ours / mimalloc, medians: 0: 1.96, 4: 1.78, 8: 1.67, 12: 1.56, 16: 1.71; geometric mean without 0: 1.68, so the judge's streams are typical.
- AMD EPYC 9V74 80-Core Processor; commit `f0b3f8b0f5f461ad8c633bb3b63d947013817f2e`.
<!-- /table -->
