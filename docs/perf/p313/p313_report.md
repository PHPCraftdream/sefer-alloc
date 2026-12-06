# P313 fault probe — paired ratios (Sefer / mi)

Derived only from the raw JSONL + machine identity of the p313 slot of
`.github/workflows/g1-leafpool-paired.yml` (measurement branch). One
release binary built with `--features production,alloc-stats,internals`;
both arms are runtime arguments of the SAME binary (single sha256).
Ratio > 1 means Sefer slower (timed ns/op: one zeroed alloc/free pair or
one realloc step of the chain).

HEAD `0ebfa985d51cccc7a702f7b966660197734e10da`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz (4 logical cores), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux,
THP enabled: always [madvise] never.
9 repetitions, 6 cells, 4 launches per (cell, rep): odd reps
sefer,mi,mi,sefer; even reps mi,sefer,sefer,mi. Paired per-rep log ratios
of arm means; geometric mean with 95% two-sided Student-t interval
(df 8, t=2.306). Ratios are computed in code from the raw inputs.
`final B` is the realloc chain's computed ACTUAL endpoint (zero cells:
`—`); see the warning below about the capped x1.25 chains.

| cell | ops | final B | ns/op Sefer | ns/op mi | ratio Sefer/mi gm [95% CI] |
|---|---:|---:|---:|---:|---:|
| z1m-warm | 5120 | — | 78625.622 | 76315.587 | 1.030 [1.007; 1.054] |
| z1m-fresh | 5120 | — | 89781.526 | 85107.443 | 1.055 [1.043; 1.067] |
| realloc-x2-4mib-copied | 16 | 4194304 | 85127.955 | 141521.778 | 0.602 [0.577; 0.628] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 7130.396 | 10959.319 | 0.684 [0.528; 0.886] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 75058.003 | 72177.007 | 1.042 [0.992; 1.095] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 6296.974 | 9742.335 | 0.653 [0.572; 0.747] |

> **WARNING (x1.25 cells — `realloc-x1p25-1mib-copied` and `realloc-x1p25-1mib-copied-warm`):** this r34_23-capped (max_steps=32) chain ends at 96256 B (~94 KiB), NOT the 1 MiB endpoint labelled in its historical cell name — it is far below P308's 1 MiB Large-class cell and must NOT be treated as Large or as matching P308's 1 MiB cell.

Phase table: probe-reported per-phase medians (setup/timed/teardown)
over the 18 launches of a cell per arm (9 repetitions x 2 launches per arm);
minflt / stime_us / utime_us are integer microseconds measured by the probe
itself via getrusage around each phase. Sefer sefer_stats medians over the
18 sefer launches.

| cell | phase | minflt Sefer / mi | stime us Sefer / mi | utime us Sefer / mi |
|---|---|---:|---:|---:|
| z1m-warm | setup | 326 / 37 | 815 / 8736 | 0 / 0 |
| z1m-warm | timed | 16130 / 26 | 24078 / 3626 | 381616 / 387260 |
| z1m-warm | teardown | 5 / 0 | 3029 / 0 | 245.5 / 16 |
| z1m-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=5121 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=5121 segments_released_total=56 segments_reserved_total=63 tcache_hits=0 thp_tuple_conflicts=0 | | |
| z1m-fresh | setup | 0 / 0 | 0.5 / 2 | 0 / 0 |
| z1m-fresh | timed | 33783 / 75 | 51063.5 / 17624 | 408406 / 414980 |
| z1m-fresh | teardown | 0 / 0 | 1 / 0 | 7 / 2 |
| z1m-fresh | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=128 heaps_claimed_high_water=0 large_cache_hits=4873 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=4873 segments_released_total=120 segments_reserved_total=247 tcache_hits=0 thp_tuple_conflicts=0 | | |
| realloc-x2-4mib-copied | setup | 0 / 0 | 1.5 / 3 | 0 / 0 |
| realloc-x2-4mib-copied | timed | 1101 / 9 | 1294.5 / 1441.5 | 0 / 903 |
| realloc-x2-4mib-copied | teardown | 0 / 0 | 1 / 2 | 0 / 0 |
| realloc-x2-4mib-copied | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=2 tcache_hits=1 thp_tuple_conflicts=0 | | |
| realloc-x1p25-1mib-copied | setup | 0 / 0 | 0 / 3 | 2 / 0 |
| realloc-x1p25-1mib-copied | timed | 144 / 2 | 97 / 291.5 | 103 / 0 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 | 0 / 1 | 0 / 0 |
| realloc-x1p25-1mib-copied | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=0 tcache_hits=2 thp_tuple_conflicts=0 | | |
| realloc-x2-4mib-copied-warm | setup | 106 / 5 | 153.5 / 1157.5 | 0 / 0 |
| realloc-x2-4mib-copied-warm | timed | 1000 / 4 | 1175.5 / 1048.5 | 0 / 0 |
| realloc-x2-4mib-copied-warm | teardown | 0 / 0 | 1 / 2 | 0 / 0 |
| realloc-x2-4mib-copied-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=1 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=2 tcache_hits=13 thp_tuple_conflicts=0 | | |
| realloc-x1p25-1mib-copied-warm | setup | 106 / 4 | 152 / 1119 | 0 / 0 |
| realloc-x1p25-1mib-copied-warm | timed | 129 / 2 | 199.5 / 281.5 | 0 / 0 |
| realloc-x1p25-1mib-copied-warm | teardown | 0 / 0 | 0 / 1 | 0 / 0 |
| realloc-x1p25-1mib-copied-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=1 tcache_hits=7 thp_tuple_conflicts=0 | | |
