# P313 fault probe v2 — paired ratios (Sefer / mi)

Derived only from the raw JSONL + machine identity of the updated p313
slot (P314). One probe binary and one gate binary (machine.txt
`probe binary sha256:` / `gate binary sha256:`). Ratio > 1 means Sefer
slower (timed ns/op: one zeroed alloc/free pair, one realloc step, or one
gate chain).

HEAD `abed046386cbf059c627c3ab1f386beefd83d7df`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: AMD EPYC 7763 64-Core Processor (4 logical cores), OS: Linux runnervm5g69j 7.0.0-1020-azure #21-Ubuntu SMP PREEMPT Tue Oct 27 22:34:38 UTC 2026 x86_64 GNU/Linux,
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
| z1m-warm | 5120 | — | 52707.245 | 42005.980 | 1.253 [1.233; 1.274] |
| z1m-fresh | 5120 | — | 64522.783 | 47863.229 | 1.348 [1.333; 1.362] |
| realloc-x2-4mib-copied | 16 | 4194304 | 91264.500 | 69066.955 | 1.325 [1.243; 1.412] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 8471.045 | 5125.339 | 1.652 [1.450; 1.881] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 79521.910 | 35294.455 | 2.255 [2.205; 2.306] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 7450.174 | 4800.596 | 1.553 [1.463; 1.650] |

> **WARNING (x1.25 cells — `realloc-x1p25-1mib-copied` and `realloc-x1p25-1mib-copied-warm`):** this r34_23-capped (max_steps=32) chain ends at 96256 B (~94 KiB), NOT the 1 MiB endpoint labelled in its historical cell name — it is far below P308's 1 MiB Large-class cell and must NOT be treated as Large or as matching P308's 1 MiB cell.

Phase table: probe-reported per-phase medians (setup/timed/teardown)
over the 18 launches of a cell per arm (9 repetitions x 2 launches per arm);
minflt / stime_us / utime_us are integer microseconds measured by the probe
itself via getrusage around each phase; rss/anon-huge columns are the smaps
deltas at the same boundaries (KiB; `—` when the launch recorded null).
Sefer sefer_stats medians over the 18 sefer launches.

| cell | phase | minflt Sefer / mi | stime us Sefer / mi | utime us Sefer / mi | rss KiB Δ Sefer / mi | anon huge KiB Δ Sefer / mi | anon huge KiB end Sefer / mi |
|---|---|---:|---:|---:|---:|---:|---:|
| z1m-warm | setup | 327 / 38 | 1116 / 4201.5 | 0 / 0 | 1304 / 67600 | 0 / 67584 | 0 / 71680 |
| z1m-warm | timed | 16130 / 25 | 24868 / 1647.5 | 228344 / 201479 | 64516 / 27364 | 0 / 26624 | 0 / 98304 |
| z1m-warm | teardown | 5 / 0 | 6699 / 6 | 22.5 / 183 | 0 / 0 | 0 / 0 | 0 / 98304 |
| z1m-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=5121 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=5121 segments_released_total=56 segments_reserved_total=63 tcache_hits=0 thp_tuple_conflicts=0 | | | | | |
| z1m-fresh | setup | 1 / 2 | 105.5 / 112.5 | 0 / 0 | 0 / 4 | 0 / 0 | 0 / 4096 |
| z1m-fresh | timed | 33782 / 74 | 52832 / 8543.5 | 274130 / 232622 | 131640 / 140020 | 0 / 139264 | 0 / 143360 |
| z1m-fresh | teardown | 0 / 0 | 3579.5 / 7 | 3.5 / 179.5 | 0 / 0 | 0 / 0 | 0 / 143360 |
| z1m-fresh | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=128 heaps_claimed_high_water=0 large_cache_hits=4873 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=4873 segments_released_total=120 segments_reserved_total=247 tcache_hits=0 thp_tuple_conflicts=0 | | | | | |
| realloc-x2-4mib-copied | setup | 1 / 2 | 102.5 / 107.5 | 0 / 0 | 0 / 4 | 0 / 0 | 0 / 4096 |
| realloc-x2-4mib-copied | timed | 1099 / 7.5 | 1405 / 1209.5 | 80 / 0 | 2388 / 14338 | 0 / 14336 | 0 / 18432 |
| realloc-x2-4mib-copied | teardown | 1 / 0 | 181.5 / 108 | 0 / 0 | 4 / 0 | 0 / 0 | 0 / 18432 |
| realloc-x2-4mib-copied | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=2 tcache_hits=1 thp_tuple_conflicts=0 | | | | | |
| realloc-x1p25-1mib-copied | setup | 1 / 2 | 98.5 / 116.5 | 0 / 0 | 0 / 4 | 0 / 0 | 0 / 4096 |
| realloc-x1p25-1mib-copied | timed | 143 / 1 | 332 / 258 | 0 / 0 | 536 / 2048 | 0 / 2048 | 0 / 6144 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 | 100.5 / 97 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 6144 |
| realloc-x1p25-1mib-copied | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=0 tcache_hits=2 thp_tuple_conflicts=0 | | | | | |
| realloc-x2-4mib-copied-warm | setup | 106 / 7 | 258.5 / 623.5 | 0 / 0 | 296 / 8196 | 0 / 8192 | 0 / 12288 |
| realloc-x2-4mib-copied-warm | timed | 999 / 3 | 1355 / 627.5 | 0 / 0 | 2092 / 6144 | 0 / 6144 | 0 / 18432 |
| realloc-x2-4mib-copied-warm | teardown | 1 / 0 | 163 / 90.5 | 0 / 0 | 4 / 0 | 0 / 0 | 0 / 18432 |
| realloc-x2-4mib-copied-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=1 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=2 tcache_hits=13 thp_tuple_conflicts=0 | | | | | |
| realloc-x1p25-1mib-copied-warm | setup | 105 / 7 | 254 / 640.5 | 0 / 0 | 296 / 8200 | 0 / 8192 | 0 / 12288 |
| realloc-x1p25-1mib-copied-warm | timed | 128 / 1 | 340 / 251.5 | 0 / 0 | 492 / 2048 | 0 / 2048 | 0 / 14336 |
| realloc-x1p25-1mib-copied-warm | teardown | 1 / 0 | 114 / 94 | 0 / 0 | 4 / 0 | 0 / 0 | 0 / 14336 |
| realloc-x1p25-1mib-copied-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=1 tcache_hits=7 thp_tuple_conflicts=0 | | | | | |

Gate table: realloc_direct_gate, one SAMPLE (sample_idx 0) per
(pattern, payload) per process; ns_per_chain is the whole chain; per-rep
paired log ratios, geometric mean with 95% t interval (df 8). The gate
warms every pattern once untimed before its SAMPLE; the probe warm cell
warms only the x2→1 MiB chain, so the cross-check below compares shapes,
not absolute levels.

| gate cell | ns/chain Sefer | ns/chain mi | ratio Sefer/mi gm [95% CI] |
|---|---:|---:|---:|
| geometric_x2_4mib / copied | 1283286.000 | 290818.889 | 4.331 [3.725; 5.037] |
| geometric_x2_4mib / untouched | 86031.000 | 165695.667 | 0.507 [0.403; 0.639] |
| geometric_x2_1mib / copied | 7903.556 | 44258.444 | 0.178 [0.154; 0.206] |
| geometric_x2_1mib / untouched | 6873.000 | 43492.778 | 0.158 [0.141; 0.177] |
| geometric_x1p5_1mib / copied | 251771.333 | 127469.667 | 1.988 [1.803; 2.192] |
| geometric_x1p5_1mib / untouched | 17868.556 | 110352.111 | 0.164 [0.144; 0.186] |
| geometric_x1p25_1mib / copied | 133551.111 | 30109.778 | 4.467 [3.794; 5.261] |
| geometric_x1p25_1mib / untouched | 10749.222 | 28853.000 | 0.377 [0.336; 0.424] |
| shrink_grow_osc / copied | 68872.000 | 47155.889 | 1.464 [1.357; 1.580] |
| shrink_grow_osc / untouched | 66626.778 | 48691.222 | 1.372 [1.176; 1.599] |
| neighbour_pressure / copied | 14041.889 | 536930.222 | 0.026 [0.022; 0.032] |
| neighbour_pressure / untouched | 257.333 | 520376.222 | 0.000 [0.000; 0.001] |

x2 4 MiB cross-check — gate `geometric_x2_4mib/copied` 4.331 [3.725; 5.037] vs probe `realloc-x2-4mib-copied-warm` 2.255 [2.205; 2.306];
paired gate/probe ratio (difference of per-rep log ratios, 9 reps, df 8): 1.921 [1.651; 2.235] — above 1 means the
gate chain is slower than the probe warm cell on the same repetitions.
