# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: AMD (cpu `AMD EPYC 9V45 96-Core Processor (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `e8ad27483b79199f71f0bb1af87d0a04adf2412adf508d6e977f8851db286ae2` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| regrow | 0.25 | 1.149 [1.134; 1.164] | 1.105 | 1.148 | 1.182 | 15 | 1.00 | 1.00 | LOSS |
| regrow | 1.0 | 1.283 [1.270; 1.302] | 1.255 | 1.278 | 1.354 | 5 | 1.00 | 1.00 | LOSS |
| grow64 | 0.25 | 1.198 [1.164; 1.227] | 1.077 | 1.210 | 1.276 | 21 | 1.00 | 1.00 | LOSS |
| grow64 | 1.0 | 1.225 [1.208; 1.241] | 1.161 | 1.231 | 1.278 | 5 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `grow64` scale 0.25 seed 1: exp(L_s) = 1.150 [1.012; 1.307] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 3: exp(L_s) = 1.216 [1.059; 1.397] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 5: exp(L_s) = 1.218 [1.188; 1.250] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 7: exp(L_s) = 1.219 [1.205; 1.233] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 9: exp(L_s) = 1.211 [1.164; 1.259] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 11: exp(L_s) = 1.241 [1.212; 1.271] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 13: exp(L_s) = 1.209 [1.163; 1.257] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 15: exp(L_s) = 1.191 [1.114; 1.274] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 17: exp(L_s) = 1.156 [1.111; 1.204] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 19: exp(L_s) = 1.237 [1.207; 1.267] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 21: exp(L_s) = 1.276 [1.037; 1.570] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 23: exp(L_s) = 1.195 [1.160; 1.231] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 25: exp(L_s) = 1.220 [1.193; 1.247] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 27: exp(L_s) = 1.184 [1.071; 1.309] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 29: exp(L_s) = 1.183 [1.140; 1.228] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 1: exp(L_s) = 1.234 [1.219; 1.250] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 3: exp(L_s) = 1.196 [1.159; 1.234] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 5: exp(L_s) = 1.278 [1.177; 1.388] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 7: exp(L_s) = 1.230 [1.214; 1.247] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 9: exp(L_s) = 1.257 [1.184; 1.334] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 11: exp(L_s) = 1.161 [1.066; 1.265] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 13: exp(L_s) = 1.235 [1.184; 1.289] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 15: exp(L_s) = 1.213 [1.175; 1.251] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 17: exp(L_s) = 1.206 [1.188; 1.225] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 19: exp(L_s) = 1.233 [1.211; 1.255] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 21: exp(L_s) = 1.238 [1.187; 1.292] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 23: exp(L_s) = 1.211 [1.189; 1.233] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 25: exp(L_s) = 1.216 [1.188; 1.245] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 27: exp(L_s) = 1.250 [1.191; 1.313] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 29: exp(L_s) = 1.231 [1.213; 1.249] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 31: exp(L_s) = 1.207 [1.140; 1.277] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 1: exp(L_s) = 1.105 [1.035; 1.178] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 3: exp(L_s) = 1.138 [1.076; 1.203] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 5: exp(L_s) = 1.180 [1.125; 1.237] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 7: exp(L_s) = 1.138 [1.100; 1.177] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 9: exp(L_s) = 1.180 [1.144; 1.218] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 11: exp(L_s) = 1.155 [1.074; 1.243] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 13: exp(L_s) = 1.160 [1.111; 1.211] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 15: exp(L_s) = 1.182 [1.116; 1.251] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 17: exp(L_s) = 1.146 [1.103; 1.190] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 19: exp(L_s) = 1.120 [1.046; 1.200] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 21: exp(L_s) = 1.145 [1.067; 1.229] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 23: exp(L_s) = 1.147 [1.101; 1.195] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 25: exp(L_s) = 1.150 [1.091; 1.212] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 27: exp(L_s) = 1.142 [1.109; 1.176] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 29: exp(L_s) = 1.153 [1.030; 1.291] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 31: exp(L_s) = 1.153 [1.122; 1.186] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 1: exp(L_s) = 1.305 [1.249; 1.363] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 3: exp(L_s) = 1.292 [1.246; 1.339] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 5: exp(L_s) = 1.354 [1.136; 1.615] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 7: exp(L_s) = 1.281 [1.256; 1.306] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 9: exp(L_s) = 1.282 [1.263; 1.302] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 11: exp(L_s) = 1.287 [1.275; 1.298] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 13: exp(L_s) = 1.276 [1.253; 1.299] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 15: exp(L_s) = 1.275 [1.255; 1.294] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 17: exp(L_s) = 1.255 [1.197; 1.317] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 19: exp(L_s) = 1.273 [1.239; 1.307] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 21: exp(L_s) = 1.259 [1.251; 1.267] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 23: exp(L_s) = 1.260 [1.234; 1.285] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 25: exp(L_s) = 1.272 [1.256; 1.288] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 27: exp(L_s) = 1.274 [1.256; 1.293] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 29: exp(L_s) = 1.297 [1.234; 1.364] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 31: exp(L_s) = 1.284 [1.232; 1.338] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| regrow | 0.25 | sefer/sys | 0.355 [0.349; 0.360] | 0.338 | 0.354 | 0.375 | 1 | 0.00 | 0.00 |
| regrow | 0.25 | mi/sys | 0.309 [0.304; 0.314] | 0.299 | 0.305 | 0.339 | 1 | 0.00 | 0.00 |
| regrow | 1.0 | sefer/sys | 0.377 [0.372; 0.383] | 0.368 | 0.376 | 0.400 | 5 | 0.00 | 0.00 |
| regrow | 1.0 | mi/sys | 0.294 [0.291; 0.296] | 0.286 | 0.293 | 0.300 | 17 | 0.00 | 0.00 |
| grow64 | 0.25 | sefer/sys | 0.416 [0.410; 0.425] | 0.398 | 0.414 | 0.443 | 3 | 0.00 | 0.00 |
| grow64 | 0.25 | mi/sys | 0.347 [0.340; 0.357] | 0.332 | 0.346 | 0.377 | 31 | 0.00 | 0.00 |
| grow64 | 1.0 | sefer/sys | 0.406 [0.401; 0.411] | 0.392 | 0.407 | 0.417 | 5 | 0.00 | 0.00 |
| grow64 | 1.0 | mi/sys | 0.332 [0.327; 0.336] | 0.317 | 0.333 | 0.349 | 11 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-fc84d6567146d036fc9d285a4fb28ebc` ensemble `grow64` scale 0.25 sefer/mi: point 1.198226 CI [1.164409, 1.227248] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-33da0e75b4af088bdf2d27b22b4f6e45` seed seed 1 `grow64` scale 0.25 sefer/mi: point 1.150088 CI [1.012271, 1.306668] (Student-t 95%, df=5)
- `p322-72ea0d0dbd84f7b74db269f1d5aa95c8` seed seed 3 `grow64` scale 0.25 sefer/mi: point 1.21607 CI [1.058918, 1.396546] (Student-t 95%, df=5)
- `p322-b852586ffe9eef9e8c6da3463fdfd2bb` seed seed 5 `grow64` scale 0.25 sefer/mi: point 1.218401 CI [1.187593, 1.250008] (Student-t 95%, df=5)
- `p322-db1fb3e5648801f01d6709d4e684dc23` seed seed 7 `grow64` scale 0.25 sefer/mi: point 1.218893 CI [1.205085, 1.232859] (Student-t 95%, df=5)
- `p322-7959fe0e77d502b2983c377ad0378702` seed seed 9 `grow64` scale 0.25 sefer/mi: point 1.210819 CI [1.164448, 1.259037] (Student-t 95%, df=5)
- `p322-63d5baae619eb9fe1b0b814a21b524b9` seed seed 11 `grow64` scale 0.25 sefer/mi: point 1.241188 CI [1.212005, 1.271074] (Student-t 95%, df=5)
- `p322-af6c576e5d1437640353052dbac71459` seed seed 13 `grow64` scale 0.25 sefer/mi: point 1.209061 CI [1.163177, 1.256756] (Student-t 95%, df=5)
- `p322-14199f3f71b8ed3d1d905efc82f0539c` seed seed 15 `grow64` scale 0.25 sefer/mi: point 1.191334 CI [1.114372, 1.273612] (Student-t 95%, df=5)
- `p322-15e923097c845152a4d84c79c3862120` seed seed 17 `grow64` scale 0.25 sefer/mi: point 1.156395 CI [1.110984, 1.203663] (Student-t 95%, df=5)
- `p322-506b572fbfe00e16250ba19fbe50ea58` seed seed 19 `grow64` scale 0.25 sefer/mi: point 1.236856 CI [1.207113, 1.267332] (Student-t 95%, df=5)
- `p322-efa82dc2a925f0655740b39a36b44c78` seed seed 21 `grow64` scale 0.25 sefer/mi: point 1.27593 CI [1.036734, 1.570314] (Student-t 95%, df=5)
- `p322-1b5765b83e188e8a2589cb20f7bd4c4a` seed seed 23 `grow64` scale 0.25 sefer/mi: point 1.195314 CI [1.160257, 1.23143] (Student-t 95%, df=5)
- `p322-641613b8f95c8d38dc2d4def19878e95` seed seed 25 `grow64` scale 0.25 sefer/mi: point 1.220003 CI [1.193273, 1.247332] (Student-t 95%, df=5)
- `p322-cf1d81a5f47e38c2b689ac0e2b4ae445` seed seed 27 `grow64` scale 0.25 sefer/mi: point 1.183975 CI [1.070759, 1.309162] (Student-t 95%, df=5)
- `p322-6d8f14a0f6a1f1ef7a8131a2e068630d` seed seed 29 `grow64` scale 0.25 sefer/mi: point 1.183444 CI [1.140234, 1.228292] (Student-t 95%, df=5)
- `p322-a47b809890455d288248f5b17f5b6534` ensemble `grow64` scale 1.0 sefer/mi: point 1.22451 CI [1.208265, 1.240985] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-5c8d54164d47ca880a89940b9558ff9b` seed seed 1 `grow64` scale 1.0 sefer/mi: point 1.234364 CI [1.21852, 1.250414] (Student-t 95%, df=5)
- `p322-fd51ef1bacf90b95ab08c2b39f3894bd` seed seed 3 `grow64` scale 1.0 sefer/mi: point 1.195509 CI [1.158629, 1.233563] (Student-t 95%, df=5)
- `p322-cfa8806acf61747b32706134fb6b9f22` seed seed 5 `grow64` scale 1.0 sefer/mi: point 1.278257 CI [1.177263, 1.387916] (Student-t 95%, df=5)
- `p322-727d4765bfa8879e6c7bda6c77291230` seed seed 7 `grow64` scale 1.0 sefer/mi: point 1.230287 CI [1.213665, 1.247137] (Student-t 95%, df=5)
- `p322-4239f325c69a8e008cc7facbc12c883f` seed seed 9 `grow64` scale 1.0 sefer/mi: point 1.257034 CI [1.184132, 1.334425] (Student-t 95%, df=5)
- `p322-02bbda972bd1c2114ae1534c1015055b` seed seed 11 `grow64` scale 1.0 sefer/mi: point 1.160969 CI [1.065829, 1.264602] (Student-t 95%, df=5)
- `p322-22a7190900a20349e3d8a41383140d39` seed seed 13 `grow64` scale 1.0 sefer/mi: point 1.235269 CI [1.18378, 1.288998] (Student-t 95%, df=5)
- `p322-dc8f2eedc7d3d5e821a008b757dee38d` seed seed 15 `grow64` scale 1.0 sefer/mi: point 1.212609 CI [1.175261, 1.251144] (Student-t 95%, df=5)
- `p322-f0cab2060e5b6553f3918b5b629be7db` seed seed 17 `grow64` scale 1.0 sefer/mi: point 1.206462 CI [1.187915, 1.225299] (Student-t 95%, df=5)
- `p322-5a2670ce5b44a83b912d48dc962d1033` seed seed 19 `grow64` scale 1.0 sefer/mi: point 1.233174 CI [1.21146, 1.255278] (Student-t 95%, df=5)
- `p322-da7eb842670b94d35f905d9c7ab858a2` seed seed 21 `grow64` scale 1.0 sefer/mi: point 1.237959 CI [1.186595, 1.291547] (Student-t 95%, df=5)
- `p322-3bab921728a65075d55876e10d5d04da` seed seed 23 `grow64` scale 1.0 sefer/mi: point 1.210767 CI [1.188721, 1.233222] (Student-t 95%, df=5)
- `p322-4d1591aeafe8f525b013f83c3ba06417` seed seed 25 `grow64` scale 1.0 sefer/mi: point 1.216426 CI [1.188192, 1.245331] (Student-t 95%, df=5)
- `p322-c4159aea63792befd254d2df90c1e6ad` seed seed 27 `grow64` scale 1.0 sefer/mi: point 1.250321 CI [1.190859, 1.312752] (Student-t 95%, df=5)
- `p322-75479384d5bf4aa991573455983df05a` seed seed 29 `grow64` scale 1.0 sefer/mi: point 1.230788 CI [1.212918, 1.248921] (Student-t 95%, df=5)
- `p322-cbe99309a93ae9ec88c4c343b9517390` seed seed 31 `grow64` scale 1.0 sefer/mi: point 1.206514 CI [1.139503, 1.277467] (Student-t 95%, df=5)
- `p322-72122bd3e8912cb5e96424fc248750f8` ensemble `regrow` scale 0.25 sefer/mi: point 1.149401 CI [1.134186, 1.164106] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-81db8b521aef8b9d2e63144c6aa800e6` seed seed 1 `regrow` scale 0.25 sefer/mi: point 1.104564 CI [1.035378, 1.178373] (Student-t 95%, df=5)
- `p322-1699c0b62b856f81e374b5d079023736` seed seed 3 `regrow` scale 0.25 sefer/mi: point 1.137757 CI [1.075848, 1.203229] (Student-t 95%, df=5)
- `p322-b99a6ebf45a97bb690b9365085630d58` seed seed 5 `regrow` scale 0.25 sefer/mi: point 1.179833 CI [1.125348, 1.236956] (Student-t 95%, df=5)
- `p322-6918caf17fb51ecdd256875c086034e1` seed seed 7 `regrow` scale 0.25 sefer/mi: point 1.137835 CI [1.100075, 1.176891] (Student-t 95%, df=5)
- `p322-f74038efe0fc67898f641a37e2bde131` seed seed 9 `regrow` scale 0.25 sefer/mi: point 1.180165 CI [1.143763, 1.217725] (Student-t 95%, df=5)
- `p322-026a43412449e6dca5aeafe6eff8658f` seed seed 11 `regrow` scale 0.25 sefer/mi: point 1.155168 CI [1.073925, 1.242558] (Student-t 95%, df=5)
- `p322-b6552ac989bb08ddce5db2d361ab1274` seed seed 13 `regrow` scale 0.25 sefer/mi: point 1.159819 CI [1.111103, 1.210671] (Student-t 95%, df=5)
- `p322-49128d81d055613a789d3af77ee57a0b` seed seed 15 `regrow` scale 0.25 sefer/mi: point 1.181659 CI [1.116125, 1.251041] (Student-t 95%, df=5)
- `p322-372bcc410ec73de2623126f60b528740` seed seed 17 `regrow` scale 0.25 sefer/mi: point 1.14586 CI [1.103154, 1.190219] (Student-t 95%, df=5)
- `p322-98fcffa5fe07109d43324667a849161b` seed seed 19 `regrow` scale 0.25 sefer/mi: point 1.120459 CI [1.046455, 1.199696] (Student-t 95%, df=5)
- `p322-ffc63c819feadf044993cb5a0065d238` seed seed 21 `regrow` scale 0.25 sefer/mi: point 1.145112 CI [1.067296, 1.228602] (Student-t 95%, df=5)
- `p322-6b2cfe0f52f35a41e1997e188fb7892e` seed seed 23 `regrow` scale 0.25 sefer/mi: point 1.146868 CI [1.100807, 1.194857] (Student-t 95%, df=5)
- `p322-1c40a13dbd8e599a47ba51157765220d` seed seed 25 `regrow` scale 0.25 sefer/mi: point 1.149809 CI [1.090975, 1.211815] (Student-t 95%, df=5)
- `p322-1eb50cb6ae6912cbbb4955f6e0c80d1c` seed seed 27 `regrow` scale 0.25 sefer/mi: point 1.142005 CI [1.108868, 1.176132] (Student-t 95%, df=5)
- `p322-6c9d9a99c33094f957bab92231e8941f` seed seed 29 `regrow` scale 0.25 sefer/mi: point 1.152859 CI [1.029895, 1.290505] (Student-t 95%, df=5)
- `p322-f74fd8d105d063e70278300a13817d55` seed seed 31 `regrow` scale 0.25 sefer/mi: point 1.153383 CI [1.121591, 1.186076] (Student-t 95%, df=5)
- `p322-7fb0ce57af02b375d0e18ec9b5ad41eb` ensemble `regrow` scale 1.0 sefer/mi: point 1.282663 CI [1.270306, 1.301687] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-8d35c3ba7d67c097672f8d0523a22b3c` seed seed 1 `regrow` scale 1.0 sefer/mi: point 1.30491 CI [1.249283, 1.363013] (Student-t 95%, df=5)
- `p322-33b22873619f14271334b69ec9b5e162` seed seed 3 `regrow` scale 1.0 sefer/mi: point 1.291741 CI [1.245928, 1.339239] (Student-t 95%, df=5)
- `p322-fda586975d9941b784d654c77bff46a7` seed seed 5 `regrow` scale 1.0 sefer/mi: point 1.354256 CI [1.135766, 1.614778] (Student-t 95%, df=5)
- `p322-9f9c9c501543197ddb2c979787606544` seed seed 7 `regrow` scale 1.0 sefer/mi: point 1.281041 CI [1.256279, 1.306291] (Student-t 95%, df=5)
- `p322-9f5af0336033b49a662ada0b8559d255` seed seed 9 `regrow` scale 1.0 sefer/mi: point 1.282442 CI [1.263055, 1.302127] (Student-t 95%, df=5)
- `p322-6aedbe89cae4f49dde77469aa61446c4` seed seed 11 `regrow` scale 1.0 sefer/mi: point 1.286624 CI [1.275486, 1.297859] (Student-t 95%, df=5)
- `p322-52f7bf6ccd8216dfcea9bf381ef85596` seed seed 13 `regrow` scale 1.0 sefer/mi: point 1.275889 CI [1.252863, 1.299339] (Student-t 95%, df=5)
- `p322-ca81ccc9abd2b2a2987845222b7698c6` seed seed 15 `regrow` scale 1.0 sefer/mi: point 1.27458 CI [1.255299, 1.294157] (Student-t 95%, df=5)
- `p322-d8bc801dfc2639751cc0737b46756cd3` seed seed 17 `regrow` scale 1.0 sefer/mi: point 1.255312 CI [1.196696, 1.3168] (Student-t 95%, df=5)
- `p322-8bcb0321c39454f107d14327a280881f` seed seed 19 `regrow` scale 1.0 sefer/mi: point 1.272911 CI [1.239285, 1.30745] (Student-t 95%, df=5)
- `p322-6d4089fce13b7802166447f335e8ba5e` seed seed 21 `regrow` scale 1.0 sefer/mi: point 1.259012 CI [1.250732, 1.267347] (Student-t 95%, df=5)
- `p322-8f4977becb683ab49191f959b36a23cd` seed seed 23 `regrow` scale 1.0 sefer/mi: point 1.259612 CI [1.23425, 1.285496] (Student-t 95%, df=5)
- `p322-9ff6e16d6134c34650de22e5c21d73a2` seed seed 25 `regrow` scale 1.0 sefer/mi: point 1.271904 CI [1.255542, 1.28848] (Student-t 95%, df=5)
- `p322-a8375d697879a13957464cd2dca599d1` seed seed 27 `regrow` scale 1.0 sefer/mi: point 1.274349 CI [1.2561, 1.292863] (Student-t 95%, df=5)
- `p322-09b171f66616bf1586b71b680d41fc6b` seed seed 29 `regrow` scale 1.0 sefer/mi: point 1.297285 CI [1.234221, 1.363571] (Student-t 95%, df=5)
- `p322-93fe2dd41f9e3675d72f80428da415b8` seed seed 31 `regrow` scale 1.0 sefer/mi: point 1.283859 CI [1.231636, 1.338296] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
