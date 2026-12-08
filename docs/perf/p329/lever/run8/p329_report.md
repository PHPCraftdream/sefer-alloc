# P313 fault probe v3 — P315 THP paired ratios (sefer-thp / mi / sefer)

Derived only from the raw JSONL + machine identity of the P315 slot.
ONE probe binary handles the arm tokens `sefer|sefer-thp|mi` (single
sha256; no realloc gate family in this slot). Ratio > 1 means
sefer-thp slower (timed ns/op).

HEAD `3b2bcd19582a52d60f8d78f348085e7c17310590`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: AMD EPYC 9V74 80-Core Processor (4 logical cores), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux,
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
| z1m-warm | 5120 | — | 34822.876 | 32178.736 | 32515.380 | 1.082 [1.073; 1.091] | 1.071 [1.064; 1.078] |
| z1m-fresh | 5120 | — | 39949.216 | 35869.379 | 41252.109 | 1.114 [1.106; 1.121] | 0.968 [0.961; 0.976] |
| realloc-x2-4mib-copied | 16 | 4194304 | 57805.367 | 49380.212 | 103466.469 | 1.171 [1.126; 1.217] | 0.559 [0.546; 0.572] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 8887.423 | 4201.773 | 8837.087 | 2.115 [1.993; 2.244] | 1.005 [0.964; 1.049] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 47575.035 | 26419.644 | 91430.240 | 1.801 [1.730; 1.875] | 0.520 [0.499; 0.542] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 8149.725 | 3941.927 | 8158.040 | 2.067 [1.981; 2.157] | 0.999 [0.964; 1.035] |

> **WARNING (x1.25 cells — `realloc-x1p25-1mib-copied` and `realloc-x1p25-1mib-copied-warm`):** this r34_23-capped (max_steps=32) chain ends at 96256 B (~94 KiB), NOT the 1 MiB endpoint labelled in its historical cell name.

Phase table: probe-reported per-phase medians per arm
(54 launches per arm per cell): minflt, majflt, RSS KiB Δ
(rss_kb_delta), AnonHugePages Δ (anon_huge_kb_delta) and AnonHugePages
at phase end (anon_huge_kb_end); `—` = no samples.

| cell | phase | minflt sefer / sefer-thp / mi | majflt sefer / sefer-thp / mi | RSS KiB Δ sefer / sefer-thp / mi | anon huge KiB Δ sefer / sefer-thp / mi | anon huge KiB end sefer / sefer-thp / mi |
|---|---|---:|---:|---:|---:|---:|
| z1m-warm | setup | 328 / 71 / 39 | 0 / 0 / 0 | 1304 / 129052 / 67600 | 0 / 129024 / 67584 | 0 / 131072 / 71680 |
| z1m-warm | timed | 16130 / 1 / 25 | 0 / 0 / 0 | 64516 / 4 / 27344 | 0 / 0 / 26624 | 0 / 131072 / 98304 |
| z1m-warm | teardown | 5 / 5 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 16384 / 98304 |
| z1m-fresh | setup | 2 / 1 / 3 | 0 / 0 / 0 | 0 / 0 / 4 | 0 / 0 / 0 | 0 / 2048 / 4096 |
| z1m-fresh | timed | 33782 / 264 / 74 | 0 / 0 / 0 | 131640 / 260156 / 140000 | 0 / 260096 / 139264 | 0 / 262144 / 143360 |
| z1m-fresh | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 262144 / 143360 |
| realloc-x2-4mib-copied | setup | 1 / 1 / 3 | 0 / 0 / 0 | 0 / 0 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| realloc-x2-4mib-copied | timed | 1099 / 588 / 8 | 0 / 0 / 0 | 2388 / 6476 / 14340 | 0 / 6144 / 14336 | 0 / 6144 / 18432 |
| realloc-x2-4mib-copied | teardown | 1 / 1 / 0 | 0 / 0 / 0 | 4 / 4 / 0 | 0 / 0 / 0 | 0 / 6144 / 18432 |
| realloc-x1p25-1mib-copied | setup | 1 / 1 / 3 | 0 / 0 / 0 | 0 / 0 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| realloc-x1p25-1mib-copied | timed | 143 / 143 / 1 | 0 / 0 / 0 | 536 / 536 / 2048 | 0 / 0 / 2048 | 0 / 0 / 6144 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 6144 |
| realloc-x2-4mib-copied-warm | setup | 106 / 106 / 7 | 0 / 0 / 0 | 296 / 296 / 8198 | 0 / 0 / 8192 | 0 / 0 / 12288 |
| realloc-x2-4mib-copied-warm | timed | 1000 / 489 / 3 | 0 / 0 / 0 | 2096 / 6184 / 6144 | 0 / 6144 / 6144 | 0 / 6144 / 18432 |
| realloc-x2-4mib-copied-warm | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 6144 / 18432 |
| realloc-x1p25-1mib-copied-warm | setup | 106 / 106 / 7.5 | 0 / 0 / 0 | 296 / 296 / 8198 | 0 / 0 / 8192 | 0 / 0 / 12288 |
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
