# P337 judge arms — five-arm paired ratios

Derived only from the raw JSONL + machine identity of the P337 slot.
ONE `p337_fault_probe` binary handles the five runtime arm tokens
`mi, sefer, sefer-alloc-only, sefer-realloc-move, sefer-usable-prefix`
(single sha256). Ratio > 1 means the first arm slower (timed ns/op).

HEAD `6a36cc2b5bf0f2aa2c7331cb300c3b0e99d83101`, rustc 1.100.1 (20ddd0171 2026-11-25), cargo 1.100.1 (3acc79c0c 2026-11-05), CPU: AMD EPYC 9V74 80-Core Processor (4 logical cores),
OS: Linux 7.0.0-1020-azure, THP enabled: always [madvise] never.
9 repetitions x 3600 linear slot positions, 32400 records: each rep
runs the six cells in manifest order; per (cell, rep) ALL 120
lexicographic permutations of the five arms as five-record quintets
(slot_pos = cell_index*600 + permutation*5 + position). The design is
fully balanced — each arm launches 120 times per cell per rep, exactly
24 times in each quintet position, every ordered arm pair in both
relative orders equally. Paired per-rep log ratios of 120-record arm
means; geometric mean with 95% two-sided Student-t interval (df 8,
t=2.306). `final B` is the realloc chain's computed ACTUAL endpoint.

| cell | ops | final B | ns/op mi | ns/op sefer | ns/op sefer-alloc-only | ns/op sefer-realloc-move | ns/op sefer-usable-prefix | sefer/mi gm [95% CI] | usable/mi | usable/sefer | realloc-move/mi | realloc-move/sefer | alloc-only/mi | alloc-only/sefer |
|---|---:|---:|---:|---:|---:|---:|---:||---:|---:|---:|---:|---:|---:|---:|
| z1m-warm | 5120 | — | 31884.574 | 31716.723 | 34781.725 | 31643.173 | 34814.013 | 0.995 [0.990; 1.000] | 1.093 [1.077; 1.108] | 1.098 [1.086; 1.110] | 0.993 [0.987; 0.998] | 0.998 [0.996; 0.999] | 1.092 [1.076; 1.108] | 1.097 [1.085; 1.110] |
| z1m-fresh | 5120 | — | 35939.506 | 39299.145 | 40678.974 | 39051.881 | 40681.575 | 1.094 [1.090; 1.097] | 1.132 [1.127; 1.137] | 1.035 [1.031; 1.040] | 1.087 [1.082; 1.091] | 0.994 [0.992; 0.995] | 1.132 [1.126; 1.138] | 1.035 [1.031; 1.039] |
| realloc-x2-4mib-copied | 16 | 4194304 | 52825.529 | 89441.792 | 89117.309 | 50893.541 | 54950.628 | 1.696 [1.617; 1.779] | 1.042 [0.994; 1.092] | 0.614 [0.610; 0.618] | 0.965 [0.919; 1.013] | 0.569 [0.564; 0.574] | 1.690 [1.606; 1.778] | 0.996 [0.991; 1.002] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 4396.252 | 6980.563 | 7003.590 | 7060.661 | 7021.498 | 1.590 [1.523; 1.661] | 1.600 [1.534; 1.669] | 1.006 [0.993; 1.019] | 1.609 [1.539; 1.682] | 1.012 [0.999; 1.025] | 1.596 [1.530; 1.665] | 1.003 [0.993; 1.014] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 25858.509 | 80338.625 | 80360.611 | 41988.277 | 46053.630 | 3.108 [3.053; 3.164] | 1.782 [1.750; 1.814] | 0.573 [0.570; 0.576] | 1.624 [1.589; 1.661] | 0.523 [0.519; 0.526] | 3.109 [3.050; 3.169] | 1.000 [0.998; 1.002] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 4020.920 | 6550.473 | 6554.036 | 6590.565 | 6602.084 | 1.629 [1.611; 1.647] | 1.642 [1.619; 1.665] | 1.008 [0.995; 1.021] | 1.639 [1.618; 1.661] | 1.006 [0.998; 1.015] | 1.630 [1.611; 1.649] | 1.001 [0.992; 1.009] |

> **WARNING (x1.25 cells):** this r34_23-capped (max_steps=32) chain
ends at 96256 B (~94 KiB), NOT the 1 MiB endpoint
labelled in its historical cell name.

Phase table: probe-reported per-phase medians per arm (1080
launches per arm per cell; `—` = no samples): page faults (minflt,
majflt), CPU (stime us), RSS KiB Δ, AnonHugePages KiB Δ and
AnonHugePages KiB at phase end; five arms per column, manifest arm
order.

| cell | phase | minflt mi / sefer / alloc-only / realloc-move / usable | majflt mi / sefer / alloc-only / realloc-move / usable | stime us mi / sefer / alloc-only / realloc-move / usable | RSS KiB Δ mi / sefer / alloc-only / realloc-move / usable | anon huge KiB Δ mi / sefer / alloc-only / realloc-move / usable | anon huge KiB end mi / sefer / alloc-only / realloc-move / usable |
|---|---|---|---|---|---|---|---|
| z1m-warm | setup | 38 / 327 / 71 / 327 / 71 | 0 / 0 / 0 / 0 / 0 | 3285.5 / 1004 / 5382 / 786 / 5398 | 67600 / 1304 / 129052 / 1304 / 129052 | 67584 / 0 / 129024 / 0 / 129024 | 71680 / 0 / 131072 / 0 / 131072 |
| z1m-warm | timed | 25 / 16130 / 2 / 16130 / 2 | 0 / 0 / 0 / 0 / 0 | 1488 / 21959.5 / 379 / 21965 / 345.5 | 27424 / 64516 / 4 / 64516 / 4 | 26624 / 0 / 0 / 0 / 0 | 98304 / 0 / 131072 / 0 / 131072 |
| z1m-warm | teardown | 0 / 5 / 5 / 5 / 5 | 0 / 0 / 0 / 0 / 0 | 7 / 6002 / 964 / 5820 / 957.5 | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 98304 / 0 / 16384 / 0 / 16384 |
| z1m-fresh | setup | 2 / 1 / 0 / 0.5 / 1 | 0 / 0 / 0 / 0 / 0 | 87 / 87 / 88 / 87 / 88 | 4 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 4096 / 0 / 2048 / 0 / 2048 |
| z1m-fresh | timed | 74 / 33782 / 265 / 33783 / 265 | 0 / 0 / 0 / 0 / 0 | 6716 / 44991 / 22196 / 43845.5 / 22207 | 140084 / 131640 / 260160 / 131644 / 260160 | 139264 / 0 / 260096 / 0 / 260096 | 143360 / 0 / 262144 / 0 / 262144 |
| z1m-fresh | teardown | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 9 / 3024.5 / 27 / 3007 / 27 | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 143360 / 0 / 262144 / 0 / 262144 |
| realloc-x2-4mib-copied | setup | 2 / 0 / 1 / 1 / 0.5 | 0 / 0 / 0 / 0 / 0 | 88 / 81 / 81 / 81 / 81 | 4 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 4096 / 0 / 0 / 0 / 0 |
| realloc-x2-4mib-copied | timed | 8 / 1099 / 1099 / 588 / 588 | 0 / 0 / 0 / 0 / 0 | 873 / 1465.5 / 1459 / 870 / 934 | 14340 / 2388 / 2388 / 4432 / 6476 | 14336 / 0 / 0 / 4096 / 6144 | 18432 / 0 / 0 / 4096 / 6144 |
| realloc-x2-4mib-copied | teardown | 0 / 1 / 1 / 1 / 1 | 0 / 0 / 0 / 0 / 0 | 86 / 138 / 137 / 109 / 105 | 0 / 4 / 4 / 4 / 4 | 0 / 0 / 0 / 0 / 0 | 18432 / 0 / 0 / 4096 / 6144 |
| realloc-x1p25-1mib-copied | setup | 2 / 0 / 1 / 1 / 1 | 0 / 0 / 0 / 0 / 0 | 90 / 81 / 81 / 81 / 81 | 4 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 4096 / 0 / 0 / 0 / 0 |
| realloc-x1p25-1mib-copied | timed | 1 / 143 / 143 / 143 / 143 | 0 / 0 / 0 / 0 / 0 | 195 / 286 / 288 / 288 / 287 | 2048 / 536 / 536 / 536 / 536 | 2048 / 0 / 0 / 0 / 0 | 6144 / 0 / 0 / 0 / 0 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 77 / 81 / 81 / 81 / 81 | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 6144 / 0 / 0 / 0 / 0 |
| realloc-x2-4mib-copied-warm | setup | 6 / 106 / 106 / 106 / 106 | 0 / 0 / 0 / 0 / 0 | 468 / 224 / 223 / 222 / 221 | 8196 / 296 / 296 / 296 / 296 | 8192 / 0 / 0 / 0 / 0 | 12288 / 0 / 0 / 0 / 0 |
| realloc-x2-4mib-copied-warm | timed | 3 / 999 / 999 / 488 / 488 | 0 / 0 / 0 / 0 / 0 | 474 / 1340 / 1339 / 743 / 809 | 6144 / 2096 / 2096 / 4140 / 6184 | 6144 / 0 / 0 / 4096 / 6144 | 18432 / 0 / 0 / 4096 / 6144 |
| realloc-x2-4mib-copied-warm | teardown | 0 / 1 / 1 / 1 / 1 | 0 / 0 / 0 / 0 / 0 | 79 / 135 / 135 / 108 / 105 | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 18432 / 0 / 0 / 4096 / 6144 |
| realloc-x1p25-1mib-copied-warm | setup | 6 / 106 / 106 / 106 / 106 | 0 / 0 / 0 / 0 / 0 | 500 / 226 / 223 / 224 / 223 | 8200 / 296 / 296 / 296 / 296 | 8192 / 0 / 0 / 0 / 0 | 12288 / 0 / 0 / 0 / 0 |
| realloc-x1p25-1mib-copied-warm | timed | 1 / 128 / 128 / 128 / 128 | 0 / 0 / 0 / 0 / 0 | 206 / 284 / 284 / 286 / 286 | 2048 / 492 / 492 / 492 / 492 | 2048 / 0 / 0 / 0 / 0 | 14336 / 0 / 0 / 0 / 0 |
| realloc-x1p25-1mib-copied-warm | teardown | 0 / 1 / 1 / 1 / 1 | 0 / 0 / 0 / 0 / 0 | 78 / 96 / 95 / 96 / 96 | 0 / 4 / 4 / 4 / 4 | 0 / 0 / 0 / 0 / 0 | 14336 / 0 / 0 / 0 / 0 |

Config oracle: every Sefer launch carries a strict thp_config
(requested == resolved == process, mode Always, budget 0, gradient
CAUTIOUS, zero conflict deltas, charged_bytes_delta exactly 0 under
the requested budget of 0); default sefer min_bytes is the 8 MiB
default tuple, configured arms 1 MiB. All 25920 Sefer
launches validated; advised_bytes_delta spans 0..1040187392 B. advised bytes do NOT guarantee huge-page
residency — the phase RSS/AnonHugePages medians above are the
residency evidence.

Activation summary (fresh-advice telemetry, all deltas non-negative,
attempts > 0 iff submitted bytes > 0). The EXPECTED_ATTEMPTS oracle is
derived from the Stage-A source geometry (ThpAdvice::GRANULE = 2 MiB,
SEGMENT = 4 MiB, usable span rounds header_offset+request up to SEGMENT):
z1m-fresh configured-UsablePrefix arms submit exactly 4 MiB per alloc
attempt (positive count is cache-dependent); z1m-warm alloc is exactly
zero (every timed replacement reuses the mapping it just freed); the
COLD x2 cell shows UsablePrefix realloc_move EXACTLY ONCE with 8 MiB
(SMALL_MAX=258752 B: the first Large-classified 256 KiB move is below
the 1 MiB request threshold so advise_fresh_large returns before any
positive advice; the 4 MiB span covers in-place growth through 1 MiB
and 2 MiB; only the final 4 MiB destination does not fit that span
and requests the fresh 8 MiB usable span) and the WARM x2 cell shows
the same ONCE with 8 MiB (setup already warmed to 1 MiB);
sefer-realloc-move shows PayloadPrefix realloc_move EXACTLY ONCE
with 4 MiB on BOTH x2 cells (the 1 MiB and in-place 2 MiB steps floor to
zero); every other oracle origin (and
the 8 MiB default sefer everywhere) is exactly zero; AllocOnly has no
realloc_move origin anywhere. The table reports the ACTUAL exact totals:

| arm | alloc attempts | alloc bytes | realloc_move attempts | realloc_move bytes |
|---|---:|---:|---:|---:|
| sefer | 0 | 0 | 0 | 0 |
| sefer-usable-prefix | 266760 | 1118872535040 | 2160 | 18119393280 |
| sefer-realloc-move | 0 | 0 | 2160 | 9059696640 |
| sefer-alloc-only | 266760 | 1118872535040 | 0 | 0 |
| mi | null | null | null | null |
