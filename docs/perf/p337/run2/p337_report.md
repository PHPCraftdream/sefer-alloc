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
| z1m-warm | 5120 | — | 34231.860 | 33781.380 | 36605.114 | 33782.985 | 36599.323 | 0.986 [0.978; 0.995] | 1.071 [1.052; 1.090] | 1.086 [1.059; 1.113] | 0.986 [0.979; 0.994] | 1.000 [0.997; 1.003] | 1.071 [1.053; 1.088] | 1.086 [1.061; 1.111] |
| z1m-fresh | 5120 | — | 38154.765 | 41557.226 | 40781.030 | 41248.994 | 40796.795 | 1.089 [1.079; 1.098] | 1.070 [1.059; 1.081] | 0.983 [0.964; 1.002] | 1.080 [1.070; 1.091] | 0.993 [0.990; 0.995] | 1.069 [1.059; 1.080] | 0.982 [0.964; 1.001] |
| realloc-x2-4mib-copied | 16 | 4194304 | 52093.953 | 90069.722 | 90000.486 | 52265.830 | 56968.734 | 1.732 [1.661; 1.806] | 1.095 [1.058; 1.135] | 0.632 [0.627; 0.638] | 1.005 [0.973; 1.037] | 0.580 [0.574; 0.586] | 1.731 [1.664; 1.800] | 0.999 [0.994; 1.004] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 4312.452 | 7120.867 | 7121.569 | 7184.114 | 7190.219 | 1.654 [1.553; 1.762] | 1.671 [1.584; 1.763] | 1.010 [0.993; 1.028] | 1.670 [1.581; 1.764] | 1.009 [0.996; 1.023] | 1.655 [1.574; 1.741] | 1.001 [0.981; 1.021] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 27054.681 | 82264.593 | 81654.665 | 43801.375 | 48539.790 | 3.043 [2.949; 3.141] | 1.795 [1.752; 1.840] | 0.590 [0.581; 0.599] | 1.620 [1.578; 1.664] | 0.532 [0.528; 0.537] | 3.021 [2.931; 3.114] | 0.993 [0.985; 1.001] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 4312.167 | 6671.890 | 6710.115 | 6724.346 | 6651.533 | 1.550 [1.490; 1.612] | 1.545 [1.490; 1.603] | 0.997 [0.986; 1.008] | 1.562 [1.514; 1.611] | 1.008 [0.992; 1.023] | 1.559 [1.499; 1.621] | 1.006 [0.995; 1.017] |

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
| z1m-warm | setup | 38 / 327 / 71 / 327 / 71 | 0 / 0 / 0 / 0 / 0 | 3241 / 997 / 5526 / 780 / 5502.5 | 67600 / 1304 / 129052 / 1304 / 129052 | 67584 / 0 / 129024 / 0 / 129024 | 71680 / 0 / 131072 / 0 / 131072 |
| z1m-warm | timed | 25 / 16130 / 2 / 16130 / 2 | 0 / 0 / 0 / 0 / 0 | 1495 / 21972.5 / 243.5 / 21296.5 / 226 | 27424 / 64516 / 4 / 64516 / 4 | 26624 / 0 / 0 / 0 / 0 | 98304 / 0 / 131072 / 0 / 131072 |
| z1m-warm | teardown | 0 / 5 / 5 / 5 / 5 | 0 / 0 / 0 / 0 / 0 | 7 / 6025.5 / 999 / 5952.5 / 999 | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 98304 / 0 / 16384 / 0 / 16384 |
| z1m-fresh | setup | 2 / 1 / 1 / 1 / 1 | 0 / 0 / 0 / 0 / 0 | 91 / 85 / 88 / 85 / 89 | 4 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 4096 / 0 / 2048 / 0 / 2048 |
| z1m-fresh | timed | 74 / 33783 / 264 / 33782 / 265 | 0 / 0 / 0 / 0 / 0 | 6742 / 44799 / 22801 / 43616 / 22798 | 140084 / 131644 / 260160 / 131640 / 260160 | 139264 / 0 / 260096 / 0 / 260096 | 143360 / 0 / 262144 / 0 / 262144 |
| z1m-fresh | teardown | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 9 / 3042 / 27 / 3029 / 27 | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 143360 / 0 / 262144 / 0 / 262144 |
| realloc-x2-4mib-copied | setup | 2 / 1 / 0 / 1 / 0 | 0 / 0 / 0 / 0 / 0 | 88.5 / 80 / 79 / 80 / 80 | 4 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 4096 / 0 / 0 / 0 / 0 |
| realloc-x2-4mib-copied | timed | 8 / 1099 / 1099 / 588 / 588 | 0 / 0 / 0 / 0 / 0 | 837 / 1467 / 1462 / 884 / 958 | 14340 / 2388 / 2388 / 4432 / 6476 | 14336 / 0 / 0 / 4096 / 6144 | 18432 / 0 / 0 / 4096 / 6144 |
| realloc-x2-4mib-copied | teardown | 0 / 1 / 1 / 1 / 1 | 0 / 0 / 0 / 0 / 0 | 86 / 139 / 138 / 109 / 106 | 0 / 4 / 4 / 4 / 4 | 0 / 0 / 0 / 0 / 0 | 18432 / 0 / 0 / 4096 / 6144 |
| realloc-x1p25-1mib-copied | setup | 2 / 1 / 1 / 1 / 1 | 0 / 0 / 0 / 0 / 0 | 90 / 80 / 80 / 80 / 80 | 4 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 4096 / 0 / 0 / 0 / 0 |
| realloc-x1p25-1mib-copied | timed | 1 / 143 / 143 / 143 / 143 | 0 / 0 / 0 / 0 / 0 | 188 / 285 / 286 / 286 / 286 | 2048 / 536 / 536 / 536 / 536 | 2048 / 0 / 0 / 0 / 0 | 6144 / 0 / 0 / 0 / 0 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 78 / 79 / 80 / 80 / 80 | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 6144 / 0 / 0 / 0 / 0 |
| realloc-x2-4mib-copied-warm | setup | 6 / 106 / 106 / 106 / 106 | 0 / 0 / 0 / 0 / 0 | 476 / 226 / 222 / 222 / 223 | 8200 / 296 / 296 / 296 / 296 | 8192 / 0 / 0 / 0 / 0 | 12288 / 0 / 0 / 0 / 0 |
| realloc-x2-4mib-copied-warm | timed | 3 / 999 / 999 / 488 / 488 | 0 / 0 / 0 / 0 / 0 | 488 / 1346.5 / 1342 / 761 / 831 | 6144 / 2096 / 2096 / 4140 / 6184 | 6144 / 0 / 0 / 4096 / 6144 | 18432 / 0 / 0 / 4096 / 6144 |
| realloc-x2-4mib-copied-warm | teardown | 0 / 1 / 1 / 1 / 1 | 0 / 0 / 0 / 0 / 0 | 80 / 137 / 137 / 108 / 106 | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 18432 / 0 / 0 / 4096 / 6144 |
| realloc-x1p25-1mib-copied-warm | setup | 6 / 106 / 106 / 106 / 106 | 0 / 0 / 0 / 0 / 0 | 500 / 227 / 223 / 223 / 223 | 8200 / 296 / 296 / 296 / 296 | 8192 / 0 / 0 / 0 / 0 | 12288 / 0 / 0 / 0 / 0 |
| realloc-x1p25-1mib-copied-warm | timed | 1 / 128 / 128 / 128 / 128 | 0 / 0 / 0 / 0 / 0 | 215 / 285 / 284 / 284 / 283 | 2048 / 492 / 492 / 492 / 492 | 2048 / 0 / 0 / 0 / 0 | 14336 / 0 / 0 / 0 / 0 |
| realloc-x1p25-1mib-copied-warm | teardown | 0 / 1 / 1 / 1 / 1 | 0 / 0 / 0 / 0 / 0 | 80 / 94 / 93 / 93 / 93 | 0 / 4 / 4 / 4 / 4 | 0 / 0 / 0 / 0 / 0 | 14336 / 0 / 0 / 0 / 0 |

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
