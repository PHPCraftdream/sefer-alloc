# P313 fault probe v2 — paired ratios (Sefer / mi)

Derived only from the raw JSONL + machine identity of the updated p313
slot (P314). One probe binary and one gate binary (machine.txt
`probe binary sha256:` / `gate binary sha256:`). Ratio > 1 means Sefer
slower (timed ns/op: one zeroed alloc/free pair, one realloc step, or one
gate chain).

HEAD `abed046386cbf059c627c3ab1f386beefd83d7df`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: AMD EPYC 9V45 96-Core Processor (4 logical cores), OS: Linux runnervm5g69j 7.0.0-1020-azure #21-Ubuntu SMP PREEMPT Tue Oct 27 22:34:38 UTC 2026 x86_64 GNU/Linux,
THP enabled: always [madvise] never.
9 repetitions x 28 linear slot positions, 252 records: each rep
runs slot_pos 0..23 as the six probe cells in manifest order x ABBA/BAAB
quartet (odd sefer,mi,mi,sefer; even mi,sefer,sefer,mi), then slot_pos
24..27 as the realloc_direct_gate quartet in the same parity order.
Paired per-rep log ratios of arm means; geometric mean with 95%
two-sided Student-t interval (df 8, t=2.306). Probe phase fields add
nullable rss_kb_delta / anon_huge_kb_delta / anon_huge_kb_end (RSS and
AnonHugePages deltas at the phase boundaries; `—` = no samples). All
computed in code from the raw inputs.

| cell | ops | final B | ns/op Sefer | ns/op mi | ratio Sefer/mi gm [95% CI] |
|---|---:|---:|---:|---:|---:|
| z1m-warm | 5120 | — | 25832.786 | 24819.299 | 1.041 [1.027; 1.055] |
| z1m-fresh | 5120 | — | 31665.961 | 26911.892 | 1.175 [1.120; 1.232] |
| realloc-x2-4mib-copied | 16 | 4194304 | 62645.302 | 48468.511 | 1.293 [1.261; 1.325] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 5169.547 | 3326.901 | 1.562 [1.407; 1.734] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 55512.069 | 22392.226 | 2.481 [2.380; 2.588] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 4959.720 | 3397.250 | 1.459 [1.408; 1.511] |

> **WARNING (x1.25 cells — `realloc-x1p25-1mib-copied` and `realloc-x1p25-1mib-copied-warm`):** this r34_23-capped (max_steps=32) chain ends at 96256 B (~94 KiB), NOT the 1 MiB endpoint labelled in its historical cell name — it is far below P308's 1 MiB Large-class cell and must NOT be treated as Large or as matching P308's 1 MiB cell.

Phase table: probe-reported per-phase medians (setup/timed/teardown)
over the 18 launches of a cell per arm (9 repetitions x 2 launches per arm);
minflt / stime_us / utime_us are integer microseconds measured by the probe
itself via getrusage around each phase; rss/anon-huge columns are the smaps
deltas at the same boundaries (KiB; `—` when the launch recorded null).
Sefer sefer_stats medians over the 18 sefer launches.

| cell | phase | minflt Sefer / mi | stime us Sefer / mi | utime us Sefer / mi | rss KiB Δ Sefer / mi | anon huge KiB Δ Sefer / mi | anon huge KiB end Sefer / mi |
|---|---|---:|---:|---:|---:|---:|---:|
| z1m-warm | setup | 327 / 38 | 795 / 3176 | 0 / 0 | 1304 / 67600 | 0 / 67584 | 0 / 71680 |
| z1m-warm | timed | 16129 / 25 | 16279 / 1631 | 115960 / 125274 | 64516 / 27364 | 0 / 26624 | 0 / 98304 |
| z1m-warm | teardown | 5 / 0 | 5345.5 / 7 | 0 / 174.5 | 0 / 0 | 0 / 0 | 0 / 98304 |
| z1m-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=5121 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=5121 segments_released_total=56 segments_reserved_total=63 tcache_hits=0 thp_tuple_conflicts=0 | | | | | |
| z1m-fresh | setup | 1 / 2 | 82.5 / 96 | 0 / 0 | 0 / 4 | 0 / 0 | 0 / 4096 |
| z1m-fresh | timed | 33783 / 74 | 37495 / 5991.5 | 120962 / 131466 | 131644 / 140020 | 0 / 139264 | 0 / 143360 |
| z1m-fresh | teardown | 0 / 0 | 2961 / 9 | 0 / 172 | 0 / 0 | 0 / 0 | 0 / 143360 |
| z1m-fresh | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=128 heaps_claimed_high_water=0 large_cache_hits=4873 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=4873 segments_released_total=120 segments_reserved_total=247 tcache_hits=0 thp_tuple_conflicts=0 | | | | | |
| realloc-x2-4mib-copied | setup | 1 / 2 | 80 / 79.5 | 0 / 0 | 0 / 4 | 0 / 0 | 0 / 4096 |
| realloc-x2-4mib-copied | timed | 1099 / 8 | 1052.5 / 844.5 | 0 / 0 | 2388 / 14340 | 0 / 14336 | 0 / 18432 |
| realloc-x2-4mib-copied | teardown | 1 / 0 | 139.5 / 78.5 | 0 / 0 | 4 / 0 | 0 / 0 | 0 / 18432 |
| realloc-x2-4mib-copied | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=2 tcache_hits=1 thp_tuple_conflicts=0 | | | | | |
| realloc-x1p25-1mib-copied | setup | 1 / 2 | 73.5 / 78.5 | 0 / 0 | 0 / 4 | 0 / 0 | 0 / 4096 |
| realloc-x1p25-1mib-copied | timed | 143 / 1 | 225.5 / 161 | 0 / 0 | 536 / 2048 | 0 / 2048 | 0 / 6144 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 | 73.5 / 64.5 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 6144 |
| realloc-x1p25-1mib-copied | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=0 tcache_hits=2 thp_tuple_conflicts=0 | | | | | |
| realloc-x2-4mib-copied-warm | setup | 106 / 7 | 186 / 434.5 | 0 / 0 | 296 / 8198 | 0 / 8192 | 0 / 12288 |
| realloc-x2-4mib-copied-warm | timed | 999 / 3 | 966 / 416.5 | 0 / 0 | 2092 / 6144 | 0 / 6144 | 0 / 18432 |
| realloc-x2-4mib-copied-warm | teardown | 1 / 0 | 143 / 69 | 0 / 0 | 4 / 0 | 0 / 0 | 0 / 18432 |
| realloc-x2-4mib-copied-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=1 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=2 tcache_hits=13 thp_tuple_conflicts=0 | | | | | |
| realloc-x1p25-1mib-copied-warm | setup | 106 / 7 | 184.5 / 439.5 | 0 / 0 | 296 / 8198 | 0 / 8192 | 0 / 12288 |
| realloc-x1p25-1mib-copied-warm | timed | 128 / 1 | 235 / 166 | 0 / 0 | 492 / 2048 | 0 / 2048 | 0 / 14336 |
| realloc-x1p25-1mib-copied-warm | teardown | 1 / 0 | 89 / 63 | 0 / 0 | 4 / 0 | 0 / 0 | 0 / 14336 |
| realloc-x1p25-1mib-copied-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=1 tcache_hits=7 thp_tuple_conflicts=0 | | | | | |

Gate table: realloc_direct_gate, one SAMPLE (sample_idx 0) per
(pattern, payload) per process; ns_per_chain is the whole chain; per-rep
paired log ratios, geometric mean with 95% t interval (df 8). The gate
warms every pattern once untimed before its SAMPLE; the probe warm cell
warms only the x2→1 MiB chain, so the cross-check below compares shapes,
not absolute levels.

| gate cell | ns/chain Sefer | ns/chain mi | ratio Sefer/mi gm [95% CI] |
|---|---:|---:|---:|
| geometric_x2_4mib / copied | 823069.111 | 170032.111 | 4.862 [4.493; 5.262] |
| geometric_x2_4mib / untouched | 48144.889 | 77250.000 | 0.612 [0.518; 0.724] |
| geometric_x2_1mib / copied | 3955.000 | 23651.444 | 0.168 [0.150; 0.190] |
| geometric_x2_1mib / untouched | 2854.444 | 20875.778 | 0.138 [0.119; 0.159] |
| geometric_x1p5_1mib / copied | 169321.111 | 86639.000 | 2.012 [1.645; 2.461] |
| geometric_x1p5_1mib / untouched | 7627.000 | 60356.444 | 0.129 [0.106; 0.157] |
| geometric_x1p25_1mib / copied | 90443.444 | 21001.667 | 4.412 [3.734; 5.214] |
| geometric_x1p25_1mib / untouched | 3808.222 | 15146.333 | 0.266 [0.205; 0.344] |
| shrink_grow_osc / copied | 37336.556 | 23422.333 | 1.617 [1.214; 2.154] |
| shrink_grow_osc / untouched | 25869.111 | 19182.000 | 1.354 [1.264; 1.450] |
| neighbour_pressure / copied | 9545.444 | 210284.889 | 0.045 [0.039; 0.053] |
| neighbour_pressure / untouched | 145.889 | 215267.667 | 0.001 [0.001; 0.001] |

x2 4 MiB cross-check — gate `geometric_x2_4mib/copied` 4.862 [4.493; 5.262] vs probe `realloc-x2-4mib-copied-warm` 2.481 [2.380; 2.588];
paired gate/probe ratio (difference of per-rep log ratios, 9 reps, df 8): 1.959 [1.825; 2.103] — above 1 means the
gate chain is slower than the probe warm cell on the same repetitions.
