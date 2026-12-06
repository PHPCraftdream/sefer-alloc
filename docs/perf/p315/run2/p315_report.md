# P313 fault probe v3 — P315 THP paired ratios (sefer-thp / mi / sefer)

Derived only from the raw JSONL + machine identity of the P315 slot.
ONE probe binary handles the arm tokens `sefer|sefer-thp|mi` (single
sha256; no realloc gate family in this slot). Ratio > 1 means
sefer-thp slower (timed ns/op).

HEAD `3badc21ebe0e85111bccd873aaf1a51bd3d1666f`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: Intel(R) Xeon(R) 6975P-C (4 logical cores), OS: Linux 7.0.0-1018-aws x86_64 GNU/Linux,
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
| z1m-warm | 5120 | — | 41037.591 | 38186.252 | 41078.103 | 1.075 [1.058; 1.092] | 0.999 [0.994; 1.004] |
| z1m-fresh | 5120 | — | 72333.929 | 69261.185 | 72636.280 | 1.045 [1.030; 1.060] | 0.996 [0.983; 1.009] |
| realloc-x2-4mib-copied | 16 | 4194304 | 54651.342 | 104852.184 | 68439.507 | 0.522 [0.500; 0.545] | 0.798 [0.775; 0.822] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 5075.293 | 6922.982 | 5062.278 | 0.735 [0.680; 0.793] | 1.003 [0.951; 1.057] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 44474.506 | 52153.729 | 61401.940 | 0.852 [0.808; 0.899] | 0.724 [0.694; 0.754] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 4542.608 | 7256.067 | 4680.774 | 0.627 [0.599; 0.656] | 0.971 [0.935; 1.008] |

> **WARNING (x1.25 cells — `realloc-x1p25-1mib-copied` and `realloc-x1p25-1mib-copied-warm`):** this r34_23-capped (max_steps=32) chain ends at 96256 B (~94 KiB), NOT the 1 MiB endpoint labelled in its historical cell name.

Phase table: probe-reported per-phase medians per arm
(54 launches per arm per cell): minflt, majflt, RSS KiB Δ
(rss_kb_delta), AnonHugePages Δ (anon_huge_kb_delta) and AnonHugePages
at phase end (anon_huge_kb_end); `—` = no samples.

| cell | phase | minflt sefer / sefer-thp / mi | majflt sefer / sefer-thp / mi | RSS KiB Δ sefer / sefer-thp / mi | anon huge KiB Δ sefer / sefer-thp / mi | anon huge KiB end sefer / sefer-thp / mi |
|---|---|---:|---:|---:|---:|---:|
| z1m-warm | setup | 328 / 327 / 39 | 0 / 0 / 0 | 1330 / 1308 / 67600 | 0 / 0 / 67584 | 0 / 0 / 71680 |
| z1m-warm | timed | 16130 / 16130 / 25 | 0 / 0 / 0 | 64516 / 64516 / 27284 | 0 / 0 / 26624 | 0 / 0 / 98304 |
| z1m-warm | teardown | 5 / 5 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 98304 |
| z1m-fresh | setup | 1 / 1 / 3 | 0 / 0 / 0 | 0 / 28 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| z1m-fresh | timed | 33783 / 33783 / 74 | 0 / 0 / 0 | 131644 / 131644 / 139940 | 0 / 0 / 139264 | 0 / 0 / 143360 |
| z1m-fresh | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 143360 |
| realloc-x2-4mib-copied | setup | 1 / 1 / 3 | 0 / 0 / 0 | 0 / 32 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| realloc-x2-4mib-copied | timed | 1099 / 588 / 8 | 0 / 0 / 0 | 2388 / 4432 / 14340 | 0 / 4096 / 14336 | 0 / 4096 / 18432 |
| realloc-x2-4mib-copied | teardown | 1 / 1 / 0 | 0 / 0 / 0 | 4 / 4 / 0 | 0 / 0 / 0 | 0 / 4096 / 18432 |
| realloc-x1p25-1mib-copied | setup | 1 / 1 / 3 | 0 / 0 / 0 | 12 / 24 / 4 | 0 / 0 / 0 | 0 / 0 / 4096 |
| realloc-x1p25-1mib-copied | timed | 143 / 143 / 1 | 0 / 0 / 0 | 536 / 536 / 2048 | 0 / 0 / 2048 | 0 / 0 / 6144 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 6144 |
| realloc-x2-4mib-copied-warm | setup | 106 / 106 / 8 | 0 / 0 / 0 | 308 / 322 / 8200 | 0 / 0 / 8192 | 0 / 0 / 12288 |
| realloc-x2-4mib-copied-warm | timed | 1000 / 489 / 3 | 0 / 0 / 0 | 2096 / 4140 / 6144 | 0 / 4096 / 6144 | 0 / 4096 / 18432 |
| realloc-x2-4mib-copied-warm | teardown | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 4096 / 18432 |
| realloc-x1p25-1mib-copied-warm | setup | 106 / 106 / 7.5 | 0 / 0 / 0 | 328 / 324 / 8200 | 0 / 0 / 8192 | 0 / 0 / 12288 |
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
