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
| z1m-warm | 5120 | — | 28469.482 | 31708.531 | 0.898 [0.881; 0.916] |
| z1m-fresh | 5120 | — | 37882.407 | 36965.398 | 1.025 [0.942; 1.114] |
| realloc-x2-4mib-copied | 16 | 4194304 | 69986.118 | 50310.115 | 1.390 [1.329; 1.454] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 6296.233 | 3529.305 | 1.772 [1.487; 2.113] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 66765.927 | 25387.865 | 2.606 [2.273; 2.988] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 5533.490 | 3770.543 | 1.462 [1.369; 1.561] |

> **WARNING (x1.25 cells — `realloc-x1p25-1mib-copied` and `realloc-x1p25-1mib-copied-warm`):** this r34_23-capped (max_steps=32) chain ends at 96256 B (~94 KiB), NOT the 1 MiB endpoint labelled in its historical cell name — it is far below P308's 1 MiB Large-class cell and must NOT be treated as Large or as matching P308's 1 MiB cell.

Phase table: probe-reported per-phase medians (setup/timed/teardown)
over the 18 launches of a cell per arm (9 repetitions x 2 launches per arm);
minflt / stime_us / utime_us are integer microseconds measured by the probe
itself via getrusage around each phase; rss/anon-huge columns are the smaps
deltas at the same boundaries (KiB; `—` when the launch recorded null).
Sefer sefer_stats medians over the 18 sefer launches.

| cell | phase | minflt Sefer / mi | stime us Sefer / mi | utime us Sefer / mi | rss KiB Δ Sefer / mi | anon huge KiB Δ Sefer / mi | anon huge KiB end Sefer / mi |
|---|---|---:|---:|---:|---:|---:|---:|
| z1m-warm | setup | 327 / 38 | 857 / 3433.5 | 0 / 0 | 1304 / 67600 | 0 / 67584 | 0 / 71680 |
| z1m-warm | timed | 16130 / 25 | 18941 / 1378 | 126660 / 161104 | 64516 / 27364 | 0 / 26624 | 0 / 98304 |
| z1m-warm | teardown | 5 / 0 | 6007.5 / 7 | 88.5 / 189.5 | 0 / 0 | 0 / 0 | 0 / 98304 |
| z1m-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=5121 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=5121 segments_released_total=56 segments_reserved_total=63 tcache_hits=0 thp_tuple_conflicts=0 | | | | | |
| z1m-fresh | setup | 1 / 2 | 93.5 / 98 | 0 / 0 | 0 / 4 | 0 / 0 | 0 / 4096 |
| z1m-fresh | timed | 33782 / 74 | 40831 / 6712.5 | 154523 / 177346 | 131640 / 140020 | 0 / 139264 | 0 / 143360 |
| z1m-fresh | teardown | 0 / 0 | 3030.5 / 8 | 100 / 189.5 | 0 / 0 | 0 / 0 | 0 / 143360 |
| z1m-fresh | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=128 heaps_claimed_high_water=0 large_cache_hits=4873 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=4873 segments_released_total=120 segments_reserved_total=247 tcache_hits=0 thp_tuple_conflicts=0 | | | | | |
| realloc-x2-4mib-copied | setup | 1 / 2 | 87.5 / 90.5 | 0 / 0 | 0 / 4 | 0 / 0 | 0 / 4096 |
| realloc-x2-4mib-copied | timed | 1099 / 8 | 1149 / 829.5 | 0 / 0 | 2388 / 14340 | 0 / 14336 | 0 / 18432 |
| realloc-x2-4mib-copied | teardown | 1 / 0 | 153 / 81.5 | 0 / 0 | 4 / 0 | 0 / 0 | 0 / 18432 |
| realloc-x2-4mib-copied | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=2 tcache_hits=1 thp_tuple_conflicts=0 | | | | | |
| realloc-x1p25-1mib-copied | setup | 0.5 / 2 | 84 / 86 | 0 / 0 | 0 / 4 | 0 / 0 | 0 / 4096 |
| realloc-x1p25-1mib-copied | timed | 143 / 1 | 251 / 181 | 0 / 0 | 536 / 2048 | 0 / 2048 | 0 / 6144 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 | 84.5 / 81 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 6144 |
| realloc-x1p25-1mib-copied | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=0 tcache_hits=2 thp_tuple_conflicts=0 | | | | | |
| realloc-x2-4mib-copied-warm | setup | 106 / 7 | 214.5 / 504.5 | 0 / 0 | 296 / 8200 | 0 / 8192 | 0 / 12288 |
| realloc-x2-4mib-copied-warm | timed | 999 / 3 | 1049 / 465 | 0 / 0 | 2092 / 6144 | 0 / 6144 | 0 / 18432 |
| realloc-x2-4mib-copied-warm | teardown | 1 / 0 | 153 / 76.5 | 0 / 0 | 4 / 0 | 0 / 0 | 0 / 18432 |
| realloc-x2-4mib-copied-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=1 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=2 tcache_hits=13 thp_tuple_conflicts=0 | | | | | |
| realloc-x1p25-1mib-copied-warm | setup | 106 / 6 | 212 / 523.5 | 0 / 0 | 296 / 8196 | 0 / 8192 | 0 / 12288 |
| realloc-x1p25-1mib-copied-warm | timed | 128 / 1 | 255.5 / 209.5 | 0 / 0 | 492 / 2048 | 0 / 2048 | 0 / 14336 |
| realloc-x1p25-1mib-copied-warm | teardown | 1 / 0 | 100.5 / 82 | 0 / 0 | 4 / 0 | 0 / 0 | 0 / 14336 |
| realloc-x1p25-1mib-copied-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=1 tcache_hits=7 thp_tuple_conflicts=0 | | | | | |

Gate table: realloc_direct_gate, one SAMPLE (sample_idx 0) per
(pattern, payload) per process; ns_per_chain is the whole chain; per-rep
paired log ratios, geometric mean with 95% t interval (df 8). The gate
warms every pattern once untimed before its SAMPLE; the probe warm cell
warms only the x2→1 MiB chain, so the cross-check below compares shapes,
not absolute levels.

| gate cell | ns/chain Sefer | ns/chain mi | ratio Sefer/mi gm [95% CI] |
|---|---:|---:|---:|
| geometric_x2_4mib / copied | 905324.000 | 177342.111 | 5.150 [4.613; 5.750] |
| geometric_x2_4mib / untouched | 46700.222 | 83815.778 | 0.565 [0.492; 0.649] |
| geometric_x2_1mib / copied | 5832.000 | 22675.333 | 0.215 [0.149; 0.310] |
| geometric_x2_1mib / untouched | 2737.222 | 20977.000 | 0.130 [0.117; 0.145] |
| geometric_x1p5_1mib / copied | 183068.556 | 78725.000 | 2.350 [2.073; 2.665] |
| geometric_x1p5_1mib / untouched | 10214.222 | 58519.889 | 0.170 [0.147; 0.198] |
| geometric_x1p25_1mib / copied | 97249.444 | 20074.556 | 4.933 [4.256; 5.718] |
| geometric_x1p25_1mib / untouched | 4315.556 | 17632.111 | 0.254 [0.188; 0.342] |
| shrink_grow_osc / copied | 34873.333 | 22177.778 | 1.569 [1.423; 1.731] |
| shrink_grow_osc / untouched | 29469.889 | 21372.000 | 1.380 [1.212; 1.570] |
| neighbour_pressure / copied | 10107.333 | 219295.111 | 0.046 [0.042; 0.051] |
| neighbour_pressure / untouched | 150.111 | 202879.444 | 0.001 [0.001; 0.001] |

x2 4 MiB cross-check — gate `geometric_x2_4mib/copied` 5.150 [4.613; 5.750] vs probe `realloc-x2-4mib-copied-warm` 2.606 [2.273; 2.988];
paired gate/probe ratio (difference of per-rep log ratios, 9 reps, df 8): 1.976 [1.676; 2.330] — above 1 means the
gate chain is slower than the probe warm cell on the same repetitions.
