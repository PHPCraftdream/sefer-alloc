# P313 fault probe v3 — P315 THP paired ratios (sefer-thp / mi / sefer)

Derived only from the raw JSONL + machine identity of the P315 slot.
ONE probe binary handles the arm tokens `sefer|sefer-thp|mi` (single
sha256; no realloc gate family in this slot). Ratio > 1 means
sefer-thp slower (timed ns/op).

HEAD `62f9f92f1cf15f04cea25ade01c966c17a17e72e`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: AMD EPYC 7763 64-Core Processor (4 logical cores), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux,
THP enabled: always [madvise] never.
9 repetitions x 108 linear slot positions, 972 records:
each rep runs the six cells in manifest order; per (cell, rep) six
triplets, one per permutation of the three arms (slot_pos =
cell_index*18 + permutation*3 + position). Schedule rationale: the
six-permutation design is fully balanced — each arm launches exactly
twice in each triplet position and every ordered arm pair appears in
both relative orders three times per (cell, rep), so positional and
warm-up bias cancels symmetrically across arms instead of correlating
with one of them. Per-rep paired log ratios of six-record arm means;
geometric mean with 95% two-sided Student-t interval (df 8, t=2.306).
All computed in code from the raw inputs.

| cell | ops | final B | ns/op sefer-thp | ns/op mi | ns/op sefer | sefer-thp/mi gm [95% CI] | sefer-thp/sefer gm [95% CI] |
|---|---:|---:|---:|---:|---:|---:|---:|
| z1m-warm | 5120 | — | 41791.378 | 42011.620 | 41449.046 | 0.995 [0.979; 1.010] | 1.008 [0.997; 1.019] |
| z1m-fresh | 5120 | — | 49181.534 | 49195.581 | 49208.236 | 1.000 [0.992; 1.007] | 0.999 [0.994; 1.005] |
| realloc-x2-4mib-copied | 16 | 4194304 | 50683.835 | 69525.154 | 92452.570 | 0.729 [0.716; 0.742] | 0.548 [0.540; 0.557] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 7963.837 | 5480.198 | 8543.409 | 1.456 [1.340; 1.583] | 0.935 [0.871; 1.004] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 41526.148 | 35994.038 | 82072.955 | 1.153 [1.121; 1.187] | 0.506 [0.495; 0.517] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 7389.002 | 4881.274 | 7499.738 | 1.513 [1.433; 1.598] | 0.985 [0.942; 1.030] |

> **WARNING (x1.25 cells — `realloc-x1p25-1mib-copied` and `realloc-x1p25-1mib-copied-warm`):** this r34_23-capped (max_steps=32) chain ends at 96256 B (~94 KiB), NOT the 1 MiB endpoint labelled in its historical cell name.

Phase table: probe-reported per-phase medians per arm
(54 launches per arm per cell): minflt, majflt, RSS KiB Δ
(rss_kb_delta), AnonHugePages Δ (anon_huge_kb_delta) and AnonHugePages
at phase end (anon_huge_kb_end); `—` = no samples.

| cell | phase | minflt sefer / sefer-thp / mi | majflt sefer / sefer-thp / mi | RSS KiB Δ sefer / sefer-thp / mi | anon huge KiB Δ sefer / sefer-thp / mi | anon huge KiB end sefer / sefer-thp / mi |
|---|---|---:|---:|---:|---:|---:|
| z1m-warm | setup | 623 / 623 / 39 | 0 / 0 / 0 | 86284 / 86284 / 67600 | 83968 / 83968 / 67584 | 83968 / 83968 / 71680 |
| z1m-warm | timed | 0 / 0 / 25 | 0 / 0 / 0 | 0 / 0 / 27364 | 0 / 0 / 26624 | 83968 / 83968 / 98304 |
| z1m-warm | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 83968 / 83968 / 98304 |
| z1m-fresh | setup | 1 / 1 / 3 | 0 / 0 / 0 | 0 / 0 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| z1m-fresh | timed | 733 / 733 / 74 | 0 / 0 / 0 | 174616 / 174616 / 140020 | 172032 / 172032 / 139264 | 172032 / 172032 / 143360 |
| z1m-fresh | teardown | 1 / 1 / 0 | 0 / 0 / 0 | 4 / 4 / 0 | 0 / 0 / 0 | 172032 / 172032 / 143360 |
| realloc-x2-4mib-copied | setup | 1 / 1 / 3 | 0 / 0 / 0 | 0 / 0 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| realloc-x2-4mib-copied | timed | 1100 / 589 / 9 | 0 / 0 / 0 | 2428 / 4476 / 14344 | 0 / 4096 / 14336 | 0 / 4096 / 18432 |
| realloc-x2-4mib-copied | teardown | 1 / 1 / 0 | 0 / 0 / 0 | 4 / 4 / 0 | 0 / 0 / 0 | 0 / 4096 / 18432 |
| realloc-x1p25-1mib-copied | setup | 1 / 1 / 3 | 0 / 0 / 0 | 0 / 0 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| realloc-x1p25-1mib-copied | timed | 144 / 144 / 1 | 0 / 0 / 0 | 572 / 576 / 2048 | 0 / 0 / 2048 | 0 / 0 / 6144 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 6144 |
| realloc-x2-4mib-copied-warm | setup | 107 / 107 / 9 | 0 / 0 / 0 | 352 / 352 / 8204 | 0 / 0 / 8192 | 0 / 0 / 12288 |
| realloc-x2-4mib-copied-warm | timed | 1000 / 489 / 3 | 0 / 0 / 0 | 2096 / 4140 / 6144 | 0 / 4096 / 6144 | 0 / 4096 / 18432 |
| realloc-x2-4mib-copied-warm | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 4096 / 18432 |
| realloc-x1p25-1mib-copied-warm | setup | 107 / 107 / 9 | 0 / 0 / 0 | 356 / 348 / 8204 | 0 / 0 / 8192 | 0 / 0 / 12288 |
| realloc-x1p25-1mib-copied-warm | timed | 128 / 128 / 1 | 0 / 0 / 0 | 492 / 492 / 2048 | 0 / 0 / 2048 | 0 / 0 / 14336 |
| realloc-x1p25-1mib-copied-warm | teardown | 1 / 1 / 0 | 0 / 0 / 0 | 4 / 4 / 0 | 0 / 0 / 0 | 0 / 0 / 14336 |

Config oracle (sefer-thp launches only): all conflict deltas
(config and tuple) are exactly 0 across the 324 sefer-thp
launches; advised_bytes_delta spans 0..4194304 B and
charged_bytes_delta is exactly 0 across all launches (under the
requested budget of 0 the ledger performs no charge; exact
keys/mode/min_bytes/budget_bytes/equal gradient validated). Note:
advised bytes do NOT guarantee huge-page residency — the charged
counter and the phase RSS/AnonHugePages medians above are the actual
residency evidence.
