# P337 judge arms — five-arm paired ratios

Derived only from the raw JSONL + machine identity of the P337 slot.
ONE `p337_fault_probe` binary handles the five runtime arm tokens
`mi, sefer, sefer-alloc-only, sefer-realloc-move, sefer-usable-prefix`
(single sha256). Ratio > 1 means the first arm slower (timed ns/op).

HEAD `6a36cc2b5bf0f2aa2c7331cb300c3b0e99d83101`, rustc 1.100.1 (20ddd0171 2026-11-25), cargo 1.100.1 (3acc79c0c 2026-11-05), CPU: AMD EPYC 7763 64-Core Processor (4 logical cores),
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
| z1m-warm | 5120 | — | 45252.137 | 57008.406 | 51417.867 | 56941.844 | 51394.605 | 1.260 [1.255; 1.265] | 1.136 [1.130; 1.141] | 0.902 [0.896; 0.907] | 1.258 [1.255; 1.262] | 0.999 [0.996; 1.002] | 1.136 [1.130; 1.142] | 0.902 [0.896; 0.908] |
| z1m-fresh | 5120 | — | 51763.663 | 68903.669 | 56577.658 | 68653.060 | 56600.420 | 1.331 [1.327; 1.335] | 1.093 [1.091; 1.095] | 0.821 [0.819; 0.824] | 1.326 [1.322; 1.330] | 0.996 [0.995; 0.997] | 1.093 [1.091; 1.095] | 0.821 [0.819; 0.824] |
| realloc-x2-4mib-copied | 16 | 4194304 | 70200.371 | 91431.901 | 91323.586 | 50638.717 | 56970.432 | 1.302 [1.291; 1.314] | 0.811 [0.801; 0.822] | 0.623 [0.617; 0.629] | 0.721 [0.714; 0.729] | 0.554 [0.551; 0.556] | 1.301 [1.286; 1.315] | 0.999 [0.994; 1.003] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 5745.871 | 8002.227 | 7994.209 | 8047.590 | 7938.446 | 1.393 [1.345; 1.444] | 1.382 [1.332; 1.435] | 0.992 [0.977; 1.007] | 1.401 [1.360; 1.444] | 1.006 [0.992; 1.019] | 1.392 [1.348; 1.437] | 0.999 [0.982; 1.017] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 36768.178 | 82696.254 | 83256.903 | 41614.021 | 47756.499 | 2.250 [2.208; 2.293] | 1.299 [1.274; 1.325] | 0.577 [0.573; 0.582] | 1.132 [1.117; 1.148] | 0.503 [0.499; 0.508] | 2.265 [2.229; 2.302] | 1.007 [0.997; 1.016] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 5286.314 | 7520.131 | 7452.701 | 7393.523 | 7408.026 | 1.423 [1.361; 1.488] | 1.402 [1.364; 1.442] | 0.985 [0.965; 1.006] | 1.400 [1.353; 1.447] | 0.983 [0.958; 1.010] | 1.411 [1.369; 1.454] | 0.991 [0.965; 1.018] |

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
| z1m-warm | setup | 38 / 327 / 71 / 327 / 71 | 0 / 0 / 0 / 0 / 0 | 4171.5 / 1110 / 7566 / 877 / 7553 | 67600 / 1304 / 129052 / 1304 / 129052 | 67584 / 0 / 129024 / 0 / 129024 | 71680 / 0 / 131072 / 0 / 131072 |
| z1m-warm | timed | 25 / 16130 / 2 / 16130 / 2 | 0 / 0 / 0 / 0 / 0 | 1708.5 / 24848 / 236 / 24991 / 228.5 | 27424 / 64516 / 4 / 64516 / 4 | 26624 / 0 / 0 / 0 / 0 | 98304 / 0 / 131072 / 0 / 131072 |
| z1m-warm | teardown | 0 / 5 / 5 / 5 / 5 | 0 / 0 / 0 / 0 / 0 | 7 / 6871.5 / 1006 / 6574 / 1006 | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 98304 / 0 / 16384 / 0 / 16384 |
| z1m-fresh | setup | 2 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 106 / 112 / 109 / 112 / 109 | 4 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 4096 / 0 / 2048 / 0 / 2048 |
| z1m-fresh | timed | 74 / 33782 / 264 / 33782 / 264 | 0 / 0 / 0 / 0 / 0 | 8574 / 52269 / 30694 / 50927.5 / 30714 | 140084 / 131640 / 260156 / 131640 / 260156 | 139264 / 0 / 260096 / 0 / 260096 | 143360 / 0 / 262144 / 0 / 262144 |
| z1m-fresh | teardown | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 8 / 3359 / 27 / 3105 / 27 | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 143360 / 0 / 262144 / 0 / 262144 |
| realloc-x2-4mib-copied | setup | 2 / 1 / 1 / 1 / 1 | 0 / 0 / 0 / 0 / 0 | 110 / 104 / 105 / 105 / 105 | 4 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 4096 / 0 / 0 / 0 / 0 |
| realloc-x2-4mib-copied | timed | 8 / 1099 / 1099 / 588 / 588 | 0 / 0 / 0 / 0 / 0 | 1140 / 1490 / 1486 / 884.5 / 984 | 14340 / 2388 / 2388 / 4432 / 6476 | 14336 / 0 / 0 / 4096 / 6144 | 18432 / 0 / 0 / 4096 / 6144 |
| realloc-x2-4mib-copied | teardown | 0 / 1 / 1 / 1 / 1 | 0 / 0 / 0 / 0 / 0 | 104 / 174 / 173 / 139 / 132 | 0 / 4 / 4 / 4 / 4 | 0 / 0 / 0 / 0 / 0 | 18432 / 0 / 0 / 4096 / 6144 |
| realloc-x1p25-1mib-copied | setup | 2 / 0 / 1 / 1 / 0 | 0 / 0 / 0 / 0 / 0 | 117 / 105 / 105 / 105 / 105 | 4 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 4096 / 0 / 0 / 0 / 0 |
| realloc-x1p25-1mib-copied | timed | 1 / 143 / 143 / 143 / 143 | 0 / 0 / 0 / 0 / 0 | 271 / 334 / 333 / 334 / 334 | 2048 / 536 / 536 / 536 / 536 | 2048 / 0 / 0 / 0 / 0 | 6144 / 0 / 0 / 0 / 0 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 99 / 103 / 102 / 102 / 103 | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 6144 / 0 / 0 / 0 / 0 |
| realloc-x2-4mib-copied-warm | setup | 6 / 106 / 106 / 106 / 106 | 0 / 0 / 0 / 0 / 0 | 741.5 / 267 / 262 / 262 / 262 | 8200 / 296 / 296 / 296 / 296 | 8192 / 0 / 0 / 0 / 0 | 12288 / 0 / 0 / 0 / 0 |
| realloc-x2-4mib-copied-warm | timed | 3 / 999 / 999 / 488 / 488 | 0 / 0 / 0 / 0 / 0 | 654 / 1372 / 1368.5 / 760 / 861 | 6144 / 2096 / 2096 / 4140 / 6184 | 6144 / 0 / 0 / 4096 / 6144 | 18432 / 0 / 0 / 4096 / 6144 |
| realloc-x2-4mib-copied-warm | teardown | 0 / 1 / 1 / 1 / 1 | 0 / 0 / 0 / 0 / 0 | 101 / 173 / 172 / 138 / 131.5 | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 18432 / 0 / 0 / 4096 / 6144 |
| realloc-x1p25-1mib-copied-warm | setup | 6 / 106 / 106 / 106 / 106 | 0 / 0 / 0 / 0 / 0 | 754 / 266 / 260 / 261 / 261 | 8196 / 296 / 296 / 296 / 296 | 8192 / 0 / 0 / 0 / 0 | 12288 / 0 / 0 / 0 / 0 |
| realloc-x1p25-1mib-copied-warm | timed | 1 / 128 / 128 / 128 / 128 | 0 / 0 / 0 / 0 / 0 | 266 / 337 / 336 / 335 / 335.5 | 2048 / 492 / 492 / 492 / 492 | 2048 / 0 / 0 / 0 / 0 | 14336 / 0 / 0 / 0 / 0 |
| realloc-x1p25-1mib-copied-warm | teardown | 0 / 1 / 1 / 1 / 1 | 0 / 0 / 0 / 0 / 0 | 99 / 122 / 122 / 122 / 122 | 0 / 4 / 4 / 4 / 4 | 0 / 0 / 0 / 0 / 0 | 14336 / 0 / 0 / 0 / 0 |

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
