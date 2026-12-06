# P313 fault probe v3 — P315 THP paired ratios (sefer-thp / mi / sefer)

Derived only from the raw JSONL + machine identity of the P315 slot.
ONE probe binary handles the arm tokens `sefer|sefer-thp|mi` (single
sha256; no realloc gate family in this slot). Ratio > 1 means
sefer-thp slower (timed ns/op).

HEAD `3badc21ebe0e85111bccd873aaf1a51bd3d1666f`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: AMD EPYC 9V45 96-Core Processor (4 logical cores), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux,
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
| z1m-warm | 5120 | — | 26434.460 | 26802.901 | 26150.960 | 0.986 [0.971; 1.002] | 1.011 [1.000; 1.022] |
| z1m-fresh | 5120 | — | 31169.263 | 28183.611 | 31109.209 | 1.106 [1.087; 1.125] | 1.002 [0.984; 1.020] |
| realloc-x2-4mib-copied | 16 | 4194304 | 35116.200 | 49344.334 | 63315.662 | 0.712 [0.696; 0.728] | 0.555 [0.547; 0.562] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 5149.567 | 3714.582 | 5195.455 | 1.388 [1.306; 1.475] | 0.991 [0.956; 1.027] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 28796.631 | 23130.921 | 55809.606 | 1.244 [1.217; 1.272] | 0.515 [0.495; 0.537] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 4962.259 | 3683.397 | 4970.389 | 1.348 [1.285; 1.415] | 0.999 [0.964; 1.035] |

> **WARNING (x1.25 cells — `realloc-x1p25-1mib-copied` and `realloc-x1p25-1mib-copied-warm`):** this r34_23-capped (max_steps=32) chain ends at 96256 B (~94 KiB), NOT the 1 MiB endpoint labelled in its historical cell name.

Phase table: probe-reported per-phase medians per arm
(54 launches per arm per cell): minflt, majflt, RSS KiB Δ
(rss_kb_delta), AnonHugePages Δ (anon_huge_kb_delta) and AnonHugePages
at phase end (anon_huge_kb_end); `—` = no samples.

| cell | phase | minflt sefer / sefer-thp / mi | majflt sefer / sefer-thp / mi | RSS KiB Δ sefer / sefer-thp / mi | anon huge KiB Δ sefer / sefer-thp / mi | anon huge KiB end sefer / sefer-thp / mi |
|---|---|---:|---:|---:|---:|---:|
| z1m-warm | setup | 327 / 327 / 39 | 0 / 0 / 0 | 1304 / 1304 / 67600 | 0 / 0 / 67584 | 0 / 0 / 71680 |
| z1m-warm | timed | 16130 / 16129 / 25 | 0 / 0 / 0 | 64516 / 64516 / 27332 | 0 / 0 / 26624 | 0 / 0 / 98304 |
| z1m-warm | teardown | 5 / 5 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 98304 |
| z1m-fresh | setup | 1 / 1 / 3 | 0 / 0 / 0 | 0 / 0 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| z1m-fresh | timed | 33783 / 33782 / 74 | 0 / 0 / 0 | 131644 / 131640 / 140004 | 0 / 0 / 139264 | 0 / 0 / 143360 |
| z1m-fresh | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 143360 |
| realloc-x2-4mib-copied | setup | 1 / 1 / 3 | 0 / 0 / 0 | 0 / 0 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| realloc-x2-4mib-copied | timed | 1099 / 588 / 8 | 0 / 0 / 0 | 2388 / 4432 / 14340 | 0 / 4096 / 14336 | 0 / 4096 / 18432 |
| realloc-x2-4mib-copied | teardown | 1 / 1 / 0 | 0 / 0 / 0 | 4 / 4 / 0 | 0 / 0 / 0 | 0 / 4096 / 18432 |
| realloc-x1p25-1mib-copied | setup | 0.5 / 1 / 3 | 0 / 0 / 0 | 0 / 0 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| realloc-x1p25-1mib-copied | timed | 143 / 143 / 1 | 0 / 0 / 0 | 536 / 536 / 2048 | 0 / 0 / 2048 | 0 / 0 / 6144 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 6144 |
| realloc-x2-4mib-copied-warm | setup | 106 / 106 / 7 | 0 / 0 / 0 | 296 / 296 / 8196 | 0 / 0 / 8192 | 0 / 0 / 12288 |
| realloc-x2-4mib-copied-warm | timed | 1000 / 489 / 3 | 0 / 0 / 0 | 2096 / 4140 / 6144 | 0 / 4096 / 6144 | 0 / 4096 / 18432 |
| realloc-x2-4mib-copied-warm | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 4096 / 18432 |
| realloc-x1p25-1mib-copied-warm | setup | 106 / 106 / 8 | 0 / 0 / 0 | 296 / 296 / 8200 | 0 / 0 / 8192 | 0 / 0 / 12288 |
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
