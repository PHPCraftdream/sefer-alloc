# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: AMD (cpu `AMD EPYC 9V45 96-Core Processor (4 logical cores)`), OS `Linux 7.0.0-1020-azure x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `4fd7f2855df99cfe12998f3d13fee331d57149116a288bf60387e2927d397dd1` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| regrow | 0.25 | 1.162 [1.136; 1.187] | 1.089 | 1.173 | 1.227 | 17 | 1.00 | 1.00 | LOSS |
| regrow | 1.0 | 1.289 [1.273; 1.307] | 1.243 | 1.284 | 1.343 | 3 | 1.00 | 1.00 | LOSS |
| grow64 | 0.25 | 1.209 [1.184; 1.232] | 1.100 | 1.210 | 1.284 | 25 | 1.00 | 1.00 | LOSS |
| grow64 | 1.0 | 1.206 [1.185; 1.225] | 1.143 | 1.215 | 1.242 | 25 | 1.00 | 1.00 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `grow64` scale 0.25 seed 1: exp(L_s) = 1.180 [1.141; 1.221] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 3: exp(L_s) = 1.241 [1.219; 1.263] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 5: exp(L_s) = 1.195 [1.120; 1.275] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 7: exp(L_s) = 1.192 [1.156; 1.228] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 9: exp(L_s) = 1.228 [1.141; 1.322] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 11: exp(L_s) = 1.204 [1.154; 1.257] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 13: exp(L_s) = 1.215 [1.174; 1.257] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 15: exp(L_s) = 1.186 [1.155; 1.218] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 17: exp(L_s) = 1.266 [1.185; 1.353] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 19: exp(L_s) = 1.226 [1.201; 1.252] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 23: exp(L_s) = 1.232 [1.179; 1.288] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 25: exp(L_s) = 1.284 [1.136; 1.452] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 27: exp(L_s) = 1.219 [1.192; 1.246] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 29: exp(L_s) = 1.186 [1.147; 1.227] (t CI df=5) — marked seed loss
- `grow64` scale 0.25 seed 31: exp(L_s) = 1.198 [1.139; 1.260] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 1: exp(L_s) = 1.219 [1.180; 1.258] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 3: exp(L_s) = 1.220 [1.199; 1.241] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 5: exp(L_s) = 1.196 [1.116; 1.282] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 7: exp(L_s) = 1.228 [1.200; 1.256] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 9: exp(L_s) = 1.143 [1.027; 1.272] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 11: exp(L_s) = 1.229 [1.203; 1.256] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 13: exp(L_s) = 1.160 [1.074; 1.253] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 15: exp(L_s) = 1.173 [1.078; 1.277] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 17: exp(L_s) = 1.194 [1.126; 1.266] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 19: exp(L_s) = 1.226 [1.190; 1.263] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 21: exp(L_s) = 1.206 [1.064; 1.366] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 23: exp(L_s) = 1.237 [1.190; 1.286] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 25: exp(L_s) = 1.242 [1.178; 1.310] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 27: exp(L_s) = 1.211 [1.168; 1.255] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 29: exp(L_s) = 1.242 [1.203; 1.283] (t CI df=5) — marked seed loss
- `grow64` scale 1.0 seed 31: exp(L_s) = 1.178 [1.056; 1.314] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 1: exp(L_s) = 1.205 [1.126; 1.289] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 3: exp(L_s) = 1.183 [1.102; 1.271] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 5: exp(L_s) = 1.153 [1.043; 1.275] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 7: exp(L_s) = 1.214 [1.078; 1.368] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 9: exp(L_s) = 1.173 [1.039; 1.325] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 11: exp(L_s) = 1.136 [1.066; 1.209] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 13: exp(L_s) = 1.178 [1.085; 1.278] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 15: exp(L_s) = 1.099 [1.003; 1.205] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 17: exp(L_s) = 1.227 [1.147; 1.313] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 19: exp(L_s) = 1.181 [1.128; 1.237] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 21: exp(L_s) = 1.177 [1.097; 1.262] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 23: exp(L_s) = 1.135 [1.032; 1.248] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 25: exp(L_s) = 1.173 [1.049; 1.312] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 27: exp(L_s) = 1.154 [1.099; 1.211] (t CI df=5) — marked seed loss
- `regrow` scale 0.25 seed 29: exp(L_s) = 1.123 [1.058; 1.192] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 1: exp(L_s) = 1.243 [1.171; 1.319] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 3: exp(L_s) = 1.343 [1.197; 1.506] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 5: exp(L_s) = 1.260 [1.190; 1.334] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 7: exp(L_s) = 1.305 [1.243; 1.370] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 9: exp(L_s) = 1.271 [1.228; 1.315] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 11: exp(L_s) = 1.324 [1.180; 1.485] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 13: exp(L_s) = 1.306 [1.270; 1.344] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 15: exp(L_s) = 1.274 [1.227; 1.323] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 17: exp(L_s) = 1.280 [1.259; 1.303] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 19: exp(L_s) = 1.282 [1.251; 1.314] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 21: exp(L_s) = 1.286 [1.241; 1.332] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 23: exp(L_s) = 1.297 [1.263; 1.332] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 25: exp(L_s) = 1.280 [1.253; 1.308] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 27: exp(L_s) = 1.306 [1.260; 1.353] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 29: exp(L_s) = 1.286 [1.249; 1.324] (t CI df=5) — marked seed loss
- `regrow` scale 1.0 seed 31: exp(L_s) = 1.280 [1.259; 1.300] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| regrow | 0.25 | sefer/sys | 0.358 [0.350; 0.366] | 0.334 | 0.356 | 0.383 | 17 | 0.00 | 0.00 |
| regrow | 0.25 | mi/sys | 0.308 [0.304; 0.312] | 0.301 | 0.307 | 0.320 | 15 | 0.00 | 0.00 |
| regrow | 1.0 | sefer/sys | 0.374 [0.369; 0.379] | 0.360 | 0.375 | 0.387 | 11 | 0.00 | 0.00 |
| regrow | 1.0 | mi/sys | 0.290 [0.286; 0.294] | 0.281 | 0.292 | 0.300 | 5 | 0.00 | 0.00 |
| grow64 | 0.25 | sefer/sys | 0.416 [0.411; 0.422] | 0.407 | 0.414 | 0.439 | 25 | 0.00 | 0.00 |
| grow64 | 0.25 | mi/sys | 0.344 [0.338; 0.351] | 0.322 | 0.344 | 0.374 | 21 | 0.00 | 0.00 |
| grow64 | 1.0 | sefer/sys | 0.411 [0.407; 0.415] | 0.398 | 0.410 | 0.422 | 25 | 0.00 | 0.00 |
| grow64 | 1.0 | mi/sys | 0.341 [0.335; 0.347] | 0.329 | 0.339 | 0.360 | 9 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-fc84d6567146d036fc9d285a4fb28ebc` ensemble `grow64` scale 0.25 sefer/mi: point 1.208903 CI [1.184292, 1.232127] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-33da0e75b4af088bdf2d27b22b4f6e45` seed seed 1 `grow64` scale 0.25 sefer/mi: point 1.180234 CI [1.140807, 1.221024] (Student-t 95%, df=5)
- `p322-72ea0d0dbd84f7b74db269f1d5aa95c8` seed seed 3 `grow64` scale 0.25 sefer/mi: point 1.240906 CI [1.219123, 1.263078] (Student-t 95%, df=5)
- `p322-b852586ffe9eef9e8c6da3463fdfd2bb` seed seed 5 `grow64` scale 0.25 sefer/mi: point 1.195058 CI [1.120214, 1.274904] (Student-t 95%, df=5)
- `p322-db1fb3e5648801f01d6709d4e684dc23` seed seed 7 `grow64` scale 0.25 sefer/mi: point 1.191673 CI [1.156473, 1.227944] (Student-t 95%, df=5)
- `p322-7959fe0e77d502b2983c377ad0378702` seed seed 9 `grow64` scale 0.25 sefer/mi: point 1.228143 CI [1.141135, 1.321785] (Student-t 95%, df=5)
- `p322-63d5baae619eb9fe1b0b814a21b524b9` seed seed 11 `grow64` scale 0.25 sefer/mi: point 1.20412 CI [1.15364, 1.25681] (Student-t 95%, df=5)
- `p322-af6c576e5d1437640353052dbac71459` seed seed 13 `grow64` scale 0.25 sefer/mi: point 1.214909 CI [1.174203, 1.257027] (Student-t 95%, df=5)
- `p322-14199f3f71b8ed3d1d905efc82f0539c` seed seed 15 `grow64` scale 0.25 sefer/mi: point 1.185956 CI [1.155035, 1.217705] (Student-t 95%, df=5)
- `p322-15e923097c845152a4d84c79c3862120` seed seed 17 `grow64` scale 0.25 sefer/mi: point 1.26649 CI [1.185261, 1.353286] (Student-t 95%, df=5)
- `p322-506b572fbfe00e16250ba19fbe50ea58` seed seed 19 `grow64` scale 0.25 sefer/mi: point 1.226446 CI [1.201011, 1.252419] (Student-t 95%, df=5)
- `p322-1b5765b83e188e8a2589cb20f7bd4c4a` seed seed 23 `grow64` scale 0.25 sefer/mi: point 1.232153 CI [1.178792, 1.287931] (Student-t 95%, df=5)
- `p322-641613b8f95c8d38dc2d4def19878e95` seed seed 25 `grow64` scale 0.25 sefer/mi: point 1.284305 CI [1.1358, 1.452227] (Student-t 95%, df=5)
- `p322-cf1d81a5f47e38c2b689ac0e2b4ae445` seed seed 27 `grow64` scale 0.25 sefer/mi: point 1.218573 CI [1.192099, 1.245635] (Student-t 95%, df=5)
- `p322-6d8f14a0f6a1f1ef7a8131a2e068630d` seed seed 29 `grow64` scale 0.25 sefer/mi: point 1.186026 CI [1.146723, 1.226677] (Student-t 95%, df=5)
- `p322-0d6ac48e850d7d47309e1109ebdea634` seed seed 31 `grow64` scale 0.25 sefer/mi: point 1.197829 CI [1.138726, 1.26] (Student-t 95%, df=5)
- `p322-a47b809890455d288248f5b17f5b6534` ensemble `grow64` scale 1.0 sefer/mi: point 1.206143 CI [1.185095, 1.224901] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-5c8d54164d47ca880a89940b9558ff9b` seed seed 1 `grow64` scale 1.0 sefer/mi: point 1.218645 CI [1.180215, 1.258326] (Student-t 95%, df=5)
- `p322-fd51ef1bacf90b95ab08c2b39f3894bd` seed seed 3 `grow64` scale 1.0 sefer/mi: point 1.219958 CI [1.199191, 1.241085] (Student-t 95%, df=5)
- `p322-cfa8806acf61747b32706134fb6b9f22` seed seed 5 `grow64` scale 1.0 sefer/mi: point 1.196175 CI [1.116287, 1.281781] (Student-t 95%, df=5)
- `p322-727d4765bfa8879e6c7bda6c77291230` seed seed 7 `grow64` scale 1.0 sefer/mi: point 1.227682 CI [1.199571, 1.256451] (Student-t 95%, df=5)
- `p322-4239f325c69a8e008cc7facbc12c883f` seed seed 9 `grow64` scale 1.0 sefer/mi: point 1.143086 CI [1.027038, 1.272248] (Student-t 95%, df=5)
- `p322-02bbda972bd1c2114ae1534c1015055b` seed seed 11 `grow64` scale 1.0 sefer/mi: point 1.229089 CI [1.203155, 1.255582] (Student-t 95%, df=5)
- `p322-22a7190900a20349e3d8a41383140d39` seed seed 13 `grow64` scale 1.0 sefer/mi: point 1.159864 CI [1.073724, 1.252914] (Student-t 95%, df=5)
- `p322-dc8f2eedc7d3d5e821a008b757dee38d` seed seed 15 `grow64` scale 1.0 sefer/mi: point 1.173184 CI [1.077588, 1.277261] (Student-t 95%, df=5)
- `p322-f0cab2060e5b6553f3918b5b629be7db` seed seed 17 `grow64` scale 1.0 sefer/mi: point 1.193991 CI [1.126395, 1.265644] (Student-t 95%, df=5)
- `p322-5a2670ce5b44a83b912d48dc962d1033` seed seed 19 `grow64` scale 1.0 sefer/mi: point 1.225981 CI [1.19029, 1.262742] (Student-t 95%, df=5)
- `p322-da7eb842670b94d35f905d9c7ab858a2` seed seed 21 `grow64` scale 1.0 sefer/mi: point 1.20558 CI [1.064313, 1.365598] (Student-t 95%, df=5)
- `p322-3bab921728a65075d55876e10d5d04da` seed seed 23 `grow64` scale 1.0 sefer/mi: point 1.237436 CI [1.190427, 1.286302] (Student-t 95%, df=5)
- `p322-4d1591aeafe8f525b013f83c3ba06417` seed seed 25 `grow64` scale 1.0 sefer/mi: point 1.242357 CI [1.177926, 1.310313] (Student-t 95%, df=5)
- `p322-c4159aea63792befd254d2df90c1e6ad` seed seed 27 `grow64` scale 1.0 sefer/mi: point 1.210757 CI [1.16805, 1.255026] (Student-t 95%, df=5)
- `p322-75479384d5bf4aa991573455983df05a` seed seed 29 `grow64` scale 1.0 sefer/mi: point 1.242243 CI [1.203203, 1.282551] (Student-t 95%, df=5)
- `p322-cbe99309a93ae9ec88c4c343b9517390` seed seed 31 `grow64` scale 1.0 sefer/mi: point 1.177957 CI [1.055762, 1.314294] (Student-t 95%, df=5)
- `p322-72122bd3e8912cb5e96424fc248750f8` ensemble `regrow` scale 0.25 sefer/mi: point 1.161904 CI [1.136264, 1.187368] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-81db8b521aef8b9d2e63144c6aa800e6` seed seed 1 `regrow` scale 0.25 sefer/mi: point 1.204575 CI [1.126012, 1.288619] (Student-t 95%, df=5)
- `p322-1699c0b62b856f81e374b5d079023736` seed seed 3 `regrow` scale 0.25 sefer/mi: point 1.183339 CI [1.10157, 1.271179] (Student-t 95%, df=5)
- `p322-b99a6ebf45a97bb690b9365085630d58` seed seed 5 `regrow` scale 0.25 sefer/mi: point 1.152953 CI [1.042983, 1.274517] (Student-t 95%, df=5)
- `p322-6918caf17fb51ecdd256875c086034e1` seed seed 7 `regrow` scale 0.25 sefer/mi: point 1.214465 CI [1.078437, 1.367652] (Student-t 95%, df=5)
- `p322-f74038efe0fc67898f641a37e2bde131` seed seed 9 `regrow` scale 0.25 sefer/mi: point 1.173425 CI [1.039044, 1.325187] (Student-t 95%, df=5)
- `p322-026a43412449e6dca5aeafe6eff8658f` seed seed 11 `regrow` scale 0.25 sefer/mi: point 1.135501 CI [1.066485, 1.208984] (Student-t 95%, df=5)
- `p322-b6552ac989bb08ddce5db2d361ab1274` seed seed 13 `regrow` scale 0.25 sefer/mi: point 1.177785 CI [1.085354, 1.278087] (Student-t 95%, df=5)
- `p322-49128d81d055613a789d3af77ee57a0b` seed seed 15 `regrow` scale 0.25 sefer/mi: point 1.099274 CI [1.002681, 1.205172] (Student-t 95%, df=5)
- `p322-372bcc410ec73de2623126f60b528740` seed seed 17 `regrow` scale 0.25 sefer/mi: point 1.227397 CI [1.14735, 1.313028] (Student-t 95%, df=5)
- `p322-98fcffa5fe07109d43324667a849161b` seed seed 19 `regrow` scale 0.25 sefer/mi: point 1.180931 CI [1.127841, 1.23652] (Student-t 95%, df=5)
- `p322-ffc63c819feadf044993cb5a0065d238` seed seed 21 `regrow` scale 0.25 sefer/mi: point 1.176841 CI [1.097316, 1.262129] (Student-t 95%, df=5)
- `p322-6b2cfe0f52f35a41e1997e188fb7892e` seed seed 23 `regrow` scale 0.25 sefer/mi: point 1.135173 CI [1.03236, 1.248226] (Student-t 95%, df=5)
- `p322-1c40a13dbd8e599a47ba51157765220d` seed seed 25 `regrow` scale 0.25 sefer/mi: point 1.173212 CI [1.049171, 1.311918] (Student-t 95%, df=5)
- `p322-1eb50cb6ae6912cbbb4955f6e0c80d1c` seed seed 27 `regrow` scale 0.25 sefer/mi: point 1.153606 CI [1.098684, 1.211274] (Student-t 95%, df=5)
- `p322-6c9d9a99c33094f957bab92231e8941f` seed seed 29 `regrow` scale 0.25 sefer/mi: point 1.123107 CI [1.057814, 1.19243] (Student-t 95%, df=5)
- `p322-7fb0ce57af02b375d0e18ec9b5ad41eb` ensemble `regrow` scale 1.0 sefer/mi: point 1.288683 CI [1.273361, 1.306836] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-8d35c3ba7d67c097672f8d0523a22b3c` seed seed 1 `regrow` scale 1.0 sefer/mi: point 1.243014 CI [1.171299, 1.319119] (Student-t 95%, df=5)
- `p322-33b22873619f14271334b69ec9b5e162` seed seed 3 `regrow` scale 1.0 sefer/mi: point 1.342922 CI [1.197278, 1.506283] (Student-t 95%, df=5)
- `p322-fda586975d9941b784d654c77bff46a7` seed seed 5 `regrow` scale 1.0 sefer/mi: point 1.259661 CI [1.189669, 1.333772] (Student-t 95%, df=5)
- `p322-9f9c9c501543197ddb2c979787606544` seed seed 7 `regrow` scale 1.0 sefer/mi: point 1.304766 CI [1.243085, 1.369508] (Student-t 95%, df=5)
- `p322-9f5af0336033b49a662ada0b8559d255` seed seed 9 `regrow` scale 1.0 sefer/mi: point 1.270923 CI [1.228425, 1.314891] (Student-t 95%, df=5)
- `p322-6aedbe89cae4f49dde77469aa61446c4` seed seed 11 `regrow` scale 1.0 sefer/mi: point 1.323921 CI [1.180124, 1.485239] (Student-t 95%, df=5)
- `p322-52f7bf6ccd8216dfcea9bf381ef85596` seed seed 13 `regrow` scale 1.0 sefer/mi: point 1.306465 CI [1.269706, 1.344288] (Student-t 95%, df=5)
- `p322-ca81ccc9abd2b2a2987845222b7698c6` seed seed 15 `regrow` scale 1.0 sefer/mi: point 1.274089 CI [1.227299, 1.322663] (Student-t 95%, df=5)
- `p322-d8bc801dfc2639751cc0737b46756cd3` seed seed 17 `regrow` scale 1.0 sefer/mi: point 1.280486 CI [1.258598, 1.302755] (Student-t 95%, df=5)
- `p322-8bcb0321c39454f107d14327a280881f` seed seed 19 `regrow` scale 1.0 sefer/mi: point 1.282288 CI [1.251471, 1.313865] (Student-t 95%, df=5)
- `p322-6d4089fce13b7802166447f335e8ba5e` seed seed 21 `regrow` scale 1.0 sefer/mi: point 1.285678 CI [1.241202, 1.331748] (Student-t 95%, df=5)
- `p322-8f4977becb683ab49191f959b36a23cd` seed seed 23 `regrow` scale 1.0 sefer/mi: point 1.296689 CI [1.262676, 1.331618] (Student-t 95%, df=5)
- `p322-9ff6e16d6134c34650de22e5c21d73a2` seed seed 25 `regrow` scale 1.0 sefer/mi: point 1.280364 CI [1.253034, 1.30829] (Student-t 95%, df=5)
- `p322-a8375d697879a13957464cd2dca599d1` seed seed 27 `regrow` scale 1.0 sefer/mi: point 1.305617 CI [1.260346, 1.352514] (Student-t 95%, df=5)
- `p322-09b171f66616bf1586b71b680d41fc6b` seed seed 29 `regrow` scale 1.0 sefer/mi: point 1.285857 CI [1.248915, 1.323892] (Student-t 95%, df=5)
- `p322-93fe2dd41f9e3675d72f80428da415b8` seed seed 31 `regrow` scale 1.0 sefer/mi: point 1.279607 CI [1.259361, 1.300179] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
