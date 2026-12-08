# P313 fault probe v3 — P315 THP paired ratios (sefer-thp / mi / sefer)

Derived only from the raw JSONL + machine identity of the P315 slot.
ONE probe binary handles the arm tokens `sefer|sefer-thp|mi` (single
sha256; no realloc gate family in this slot). Ratio > 1 means
sefer-thp slower (timed ns/op).

HEAD `3b2bcd19582a52d60f8d78f348085e7c17310590`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: AMD EPYC 7763 64-Core Processor (4 logical cores), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux,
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
| z1m-warm | 5120 | — | 48264.921 | 44593.892 | 54774.140 | 1.083 [1.060; 1.106] | 0.882 [0.863; 0.900] |
| z1m-fresh | 5120 | — | 53386.531 | 49422.071 | 65970.224 | 1.080 [1.073; 1.088] | 0.809 [0.799; 0.819] |
| realloc-x2-4mib-copied | 16 | 4194304 | 56916.086 | 67809.023 | 91525.498 | 0.840 [0.778; 0.907] | 0.621 [0.598; 0.645] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 8073.538 | 5226.133 | 8128.192 | 1.542 [1.462; 1.627] | 0.991 [0.952; 1.032] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 48439.314 | 34689.502 | 82454.966 | 1.399 [1.346; 1.454] | 0.587 [0.566; 0.609] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 7428.289 | 4922.003 | 7350.195 | 1.510 [1.434; 1.591] | 1.011 [0.970; 1.054] |

> **WARNING (x1.25 cells — `realloc-x1p25-1mib-copied` and `realloc-x1p25-1mib-copied-warm`):** this r34_23-capped (max_steps=32) chain ends at 96256 B (~94 KiB), NOT the 1 MiB endpoint labelled in its historical cell name.

Phase table: probe-reported per-phase medians per arm
(54 launches per arm per cell): minflt, majflt, RSS KiB Δ
(rss_kb_delta), AnonHugePages Δ (anon_huge_kb_delta) and AnonHugePages
at phase end (anon_huge_kb_end); `—` = no samples.

| cell | phase | minflt sefer / sefer-thp / mi | majflt sefer / sefer-thp / mi | RSS KiB Δ sefer / sefer-thp / mi | anon huge KiB Δ sefer / sefer-thp / mi | anon huge KiB end sefer / sefer-thp / mi |
|---|---|---:|---:|---:|---:|---:|
| z1m-warm | setup | 327 / 71 / 39 | 0 / 0 / 0 | 1304 / 129052 / 67600 | 0 / 129024 / 67584 | 0 / 131072 / 71680 |
| z1m-warm | timed | 16130 / 2 / 25 | 0 / 0 / 0 | 64516 / 4 / 27338 | 0 / 0 / 26624 | 0 / 131072 / 98304 |
| z1m-warm | teardown | 5 / 5 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 16384 / 98304 |
| z1m-fresh | setup | 1 / 1 / 3 | 0 / 0 / 0 | 0 / 0 / 4 | 0 / 0 / 0 | 0 / 2048 / 4096 |
| z1m-fresh | timed | 33783 / 264.5 / 74 | 0 / 0 / 0 | 131644 / 260158 / 139996 | 0 / 260096 / 139264 | 0 / 262144 / 143360 |
| z1m-fresh | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 262144 / 143360 |
| realloc-x2-4mib-copied | setup | 1 / 0.5 / 3 | 0 / 0 / 0 | 0 / 0 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| realloc-x2-4mib-copied | timed | 1099 / 588 / 8 | 0 / 0 / 0 | 2388 / 6476 / 14340 | 0 / 6144 / 14336 | 0 / 6144 / 18432 |
| realloc-x2-4mib-copied | teardown | 1 / 1 / 0 | 0 / 0 / 0 | 4 / 4 / 0 | 0 / 0 / 0 | 0 / 6144 / 18432 |
| realloc-x1p25-1mib-copied | setup | 1 / 0 / 3 | 0 / 0 / 0 | 0 / 0 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| realloc-x1p25-1mib-copied | timed | 143 / 143 / 1 | 0 / 0 / 0 | 536 / 536 / 2048 | 0 / 0 / 2048 | 0 / 0 / 6144 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 6144 |
| realloc-x2-4mib-copied-warm | setup | 106 / 106 / 8 | 0 / 0 / 0 | 296 / 296 / 8200 | 0 / 0 / 8192 | 0 / 0 / 12288 |
| realloc-x2-4mib-copied-warm | timed | 1000 / 489 / 3 | 0 / 0 / 0 | 2096 / 6184 / 6144 | 0 / 6144 / 6144 | 0 / 6144 / 18432 |
| realloc-x2-4mib-copied-warm | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 6144 / 18432 |
| realloc-x1p25-1mib-copied-warm | setup | 106 / 106 / 7 | 0 / 0 / 0 | 296 / 296 / 8200 | 0 / 0 / 8192 | 0 / 0 / 12288 |
| realloc-x1p25-1mib-copied-warm | timed | 128 / 128 / 1 | 0 / 0 / 0 | 492 / 492 / 2048 | 0 / 0 / 2048 | 0 / 0 / 14336 |
| realloc-x1p25-1mib-copied-warm | teardown | 1 / 1 / 0 | 0 / 0 / 0 | 4 / 4 / 0 | 0 / 0 / 0 | 0 / 0 / 14336 |

Config oracle (sefer-thp launches only): all conflict deltas
(config and tuple) are exactly 0 across the 324 sefer-thp
launches; advised_bytes_delta spans 0..1040187392 B and
charged_bytes_delta is exactly 0 across all launches (under the
requested budget of 0 the ledger performs no charge; exact
keys/mode/min_bytes/budget_bytes/equal gradient validated). Note:
advised bytes do NOT guarantee huge-page residency — the charged
counter and the phase RSS/AnonHugePages medians above are the actual
residency evidence.
