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
| z1m-warm | 5120 | — | 62107.244 | 62793.939 | 62069.646 | 0.989 [0.981; 0.997] | 1.001 [0.994; 1.008] |
| z1m-fresh | 5120 | — | 63861.637 | 63297.231 | 63388.934 | 1.009 [1.003; 1.016] | 1.008 [1.000; 1.015] |
| realloc-x2-4mib-copied | 16 | 4194304 | 57465.178 | 90258.441 | 96233.265 | 0.638 [0.604; 0.673] | 0.597 [0.582; 0.612] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 8491.762 | 7210.457 | 8561.396 | 1.183 [1.067; 1.312] | 0.991 [0.964; 1.018] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 48415.819 | 45346.786 | 84718.432 | 1.072 [1.011; 1.136] | 0.571 [0.562; 0.581] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 7977.104 | 6259.869 | 8014.958 | 1.277 [1.221; 1.335] | 0.995 [0.971; 1.020] |

> **WARNING (x1.25 cells — `realloc-x1p25-1mib-copied` and `realloc-x1p25-1mib-copied-warm`):** this r34_23-capped (max_steps=32) chain ends at 96256 B (~94 KiB), NOT the 1 MiB endpoint labelled in its historical cell name.

Phase table: probe-reported per-phase medians per arm
(54 launches per arm per cell): minflt, majflt, RSS KiB Δ
(rss_kb_delta), AnonHugePages Δ (anon_huge_kb_delta) and AnonHugePages
at phase end (anon_huge_kb_end); `—` = no samples.

| cell | phase | minflt sefer / sefer-thp / mi | majflt sefer / sefer-thp / mi | RSS KiB Δ sefer / sefer-thp / mi | anon huge KiB Δ sefer / sefer-thp / mi | anon huge KiB end sefer / sefer-thp / mi |
|---|---|---:|---:|---:|---:|---:|
| z1m-warm | setup | 624 / 624 / 40 | 0 / 0 / 0 | 86290 / 86288 / 67616 | 83968 / 83968 / 67584 | 83968 / 83968 / 71680 |
| z1m-warm | timed | 0 / 0 / 25 | 0 / 0 / 0 | 0 / 0 / 27358 | 0 / 0 / 26624 | 83968 / 83968 / 98304 |
| z1m-warm | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 83968 / 83968 / 98304 |
| z1m-fresh | setup | 1 / 1 / 3.5 | 0 / 0 / 0 | 0 / 0 / 12 | 0 / 0 / 0 | 0 / 0 / 4096 |
| z1m-fresh | timed | 733 / 733 / 74 | 0 / 0 / 0 | 174616 / 174616 / 140046 | 172032 / 172032 / 139264 | 172032 / 172032 / 143360 |
| z1m-fresh | teardown | 1 / 1 / 0 | 0 / 0 / 0 | 4 / 4 / 0 | 0 / 0 / 0 | 172032 / 172032 / 143360 |
| realloc-x2-4mib-copied | setup | 1 / 1 / 3 | 0 / 0 / 0 | 0 / 0 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| realloc-x2-4mib-copied | timed | 1100 / 589 / 9 | 0 / 0 / 0 | 2440 / 4492 / 14344 | 0 / 4096 / 14336 | 0 / 4096 / 18432 |
| realloc-x2-4mib-copied | teardown | 1 / 1 / 0 | 0 / 0 / 0 | 4 / 4 / 0 | 0 / 0 / 0 | 0 / 4096 / 18432 |
| realloc-x1p25-1mib-copied | setup | 1 / 2 / 3 | 0 / 0 / 0 | 0 / 16 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| realloc-x1p25-1mib-copied | timed | 144 / 144 / 1 | 0 / 0 / 0 | 568 / 570 / 2048 | 0 / 0 / 2048 | 0 / 0 / 6144 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 6144 |
| realloc-x2-4mib-copied-warm | setup | 108 / 108 / 9 | 0 / 0 / 0 | 360 / 360 / 8204 | 0 / 0 / 8192 | 0 / 0 / 12288 |
| realloc-x2-4mib-copied-warm | timed | 1000 / 489 / 3 | 0 / 0 / 0 | 2096 / 4140 / 6144 | 0 / 4096 / 6144 | 0 / 4096 / 18432 |
| realloc-x2-4mib-copied-warm | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 4096 / 18432 |
| realloc-x1p25-1mib-copied-warm | setup | 108 / 108 / 9 | 0 / 0 / 0 | 360 / 360 / 8210 | 0 / 0 / 8192 | 0 / 0 / 12288 |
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
