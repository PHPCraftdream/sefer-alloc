# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)

Derived only from the p322 raw JSONL and machine.txt; one child process per arm, strictly sequential, six permutation-rotated repetitions per (scenario, scale, seed) cell.

Host class: Intel (cpu `Intel(R) Xeon(R) 6975P-C (4 logical cores)`), OS `Linux 7.0.0-1018-aws x86_64 GNU/Linux`, THP enabled raw `always [madvise] never` (active `madvise`, required `madvise`, shared rule docs/perf/p318/thp_mode.py).
Binary: g1_wild_judge sha256 `e4c017b5c6fd736349e563c2cae36d15a2db6d4c6d6f2e0ddc8c4e44519435d6` (ONE hash for all 1152 launches).
Plan: N = 1152 = 2 scenario(s) x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in every launch position per cell.

Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed before data): r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition; per seed L_s = mean of the 6 paired logs, exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1. AMD and Intel are never pooled; System relations are reported separately and never scored.

## Primary pair: sefer / mi

| scenario | scale | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 | LOSS |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| wild | 0.25 | 0.583 [0.565; 0.603] | 0.535 | 0.584 | 0.636 | 1 | 0.00 | 0.00 | no |
| wild | 1.0 | 1.047 [1.035; 1.059] | 1.012 | 1.044 | 1.090 | 3 | 1.00 | 0.81 | LOSS |
| phase | 0.25 | 0.998 [0.986; 1.010] | 0.955 | 1.008 | 1.019 | 19 | 0.62 | 0.00 | no |
| phase | 1.0 | 1.048 [1.039; 1.055] | 1.020 | 1.050 | 1.064 | 7 | 1.00 | 0.88 | LOSS |

## Seed losses (primary pair, same rule per seed)

- `phase` scale 1.0 seed 1: exp(L_s) = 1.041 [1.029; 1.052] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 3: exp(L_s) = 1.052 [1.043; 1.062] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 5: exp(L_s) = 1.063 [1.030; 1.098] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 7: exp(L_s) = 1.064 [1.045; 1.084] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 9: exp(L_s) = 1.047 [1.029; 1.065] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 11: exp(L_s) = 1.059 [1.042; 1.077] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 15: exp(L_s) = 1.055 [1.032; 1.078] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 19: exp(L_s) = 1.045 [1.030; 1.060] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 21: exp(L_s) = 1.049 [1.037; 1.060] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 25: exp(L_s) = 1.048 [1.030; 1.065] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 27: exp(L_s) = 1.052 [1.035; 1.069] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 29: exp(L_s) = 1.059 [1.014; 1.106] (t CI df=5) — marked seed loss
- `phase` scale 1.0 seed 31: exp(L_s) = 1.053 [1.013; 1.095] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 1: exp(L_s) = 1.061 [1.040; 1.082] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 3: exp(L_s) = 1.090 [1.082; 1.098] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 5: exp(L_s) = 1.041 [1.023; 1.058] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 7: exp(L_s) = 1.044 [1.017; 1.071] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 9: exp(L_s) = 1.046 [1.028; 1.064] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 11: exp(L_s) = 1.079 [1.040; 1.119] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 13: exp(L_s) = 1.049 [1.034; 1.064] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 15: exp(L_s) = 1.047 [1.038; 1.055] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 17: exp(L_s) = 1.044 [1.019; 1.069] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 23: exp(L_s) = 1.086 [1.075; 1.097] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 27: exp(L_s) = 1.041 [1.029; 1.053] (t CI df=5) — marked seed loss
- `wild` scale 1.0 seed 31: exp(L_s) = 1.030 [1.005; 1.056] (t CI df=5) — marked seed loss

## System relations (reported separately, never scored, never averaged across hosts)

| scenario | scale | pair | ensemble [boot 95%] | seed min | median | max | worst seed | frac>1 | frac>1.03 |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| wild | 0.25 | sefer/sys | 0.775 [0.764; 0.789] | 0.739 | 0.772 | 0.844 | 3 | 0.00 | 0.00 |
| wild | 0.25 | mi/sys | 1.329 [1.284; 1.376] | 1.199 | 1.310 | 1.476 | 29 | 1.00 | 1.00 |
| wild | 1.0 | sefer/sys | 0.751 [0.744; 0.759] | 0.734 | 0.749 | 0.782 | 23 | 0.00 | 0.00 |
| wild | 1.0 | mi/sys | 0.718 [0.713; 0.723] | 0.706 | 0.718 | 0.732 | 29 | 0.00 | 0.00 |
| phase | 0.25 | sefer/sys | 0.536 [0.534; 0.539] | 0.529 | 0.535 | 0.546 | 25 | 0.00 | 0.00 |
| phase | 0.25 | mi/sys | 0.537 [0.531; 0.544] | 0.524 | 0.533 | 0.563 | 11 | 0.00 | 0.00 |
| phase | 1.0 | sefer/sys | 0.474 [0.472; 0.476] | 0.468 | 0.473 | 0.480 | 29 | 0.00 | 0.00 |
| phase | 1.0 | mi/sys | 0.452 [0.450; 0.455] | 0.448 | 0.451 | 0.463 | 17 | 0.00 | 0.00 |

## Losses (losses.jsonl)

- `p322-3466193cf6ebb0e0c0a5171f2d0d8a99` ensemble `phase` scale 1.0 sefer/mi: point 1.047844 CI [1.039358, 1.055245] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-da6bf0a448adb9c0d0b9bb659986efca` seed seed 1 `phase` scale 1.0 sefer/mi: point 1.040563 CI [1.028784, 1.052476] (Student-t 95%, df=5)
- `p322-5b5fe89fbdf21eef1fa23a6282128a96` seed seed 3 `phase` scale 1.0 sefer/mi: point 1.052394 CI [1.043145, 1.061724] (Student-t 95%, df=5)
- `p322-a15284df64d92ddc1348c578bce27cc6` seed seed 5 `phase` scale 1.0 sefer/mi: point 1.063083 CI [1.029519, 1.097741] (Student-t 95%, df=5)
- `p322-99fb2e86333d3e58d81bac03dd91ace7` seed seed 7 `phase` scale 1.0 sefer/mi: point 1.063943 CI [1.044587, 1.083658] (Student-t 95%, df=5)
- `p322-d583e1231d09ceb37ceb9abb6cc09325` seed seed 9 `phase` scale 1.0 sefer/mi: point 1.046789 CI [1.029137, 1.064744] (Student-t 95%, df=5)
- `p322-dc0d2a57714ac526f8cc43079b47683d` seed seed 11 `phase` scale 1.0 sefer/mi: point 1.059367 CI [1.042346, 1.076667] (Student-t 95%, df=5)
- `p322-ad2389022cf131257e7df973aed72c87` seed seed 15 `phase` scale 1.0 sefer/mi: point 1.054778 CI [1.03194, 1.07812] (Student-t 95%, df=5)
- `p322-a225710361b82af4757b6a6d6d6144f0` seed seed 19 `phase` scale 1.0 sefer/mi: point 1.045134 CI [1.030429, 1.060049] (Student-t 95%, df=5)
- `p322-710274632c37cca75005b9dd3059a2ec` seed seed 21 `phase` scale 1.0 sefer/mi: point 1.048533 CI [1.036711, 1.060489] (Student-t 95%, df=5)
- `p322-95fb20395f5fefd633ab112e3b12677b` seed seed 25 `phase` scale 1.0 sefer/mi: point 1.047797 CI [1.0305, 1.065385] (Student-t 95%, df=5)
- `p322-54eb1ff0e88535fdd8a70c1f02825618` seed seed 27 `phase` scale 1.0 sefer/mi: point 1.051944 CI [1.035211, 1.068948] (Student-t 95%, df=5)
- `p322-329a1b760732c54a4982ec622e32b29c` seed seed 29 `phase` scale 1.0 sefer/mi: point 1.059146 CI [1.013857, 1.106458] (Student-t 95%, df=5)
- `p322-16b23edf3c2329b4cd15cfaca3084e06` seed seed 31 `phase` scale 1.0 sefer/mi: point 1.053105 CI [1.012781, 1.095034] (Student-t 95%, df=5)
- `p322-360fe4fa7c55bdbfd053a27f33e7b8ab` ensemble `wild` scale 1.0 sefer/mi: point 1.047018 CI [1.035417, 1.058878] (seed-cluster bootstrap 95% (10000, random.Random(321)))
- `p322-c7f2e43a9a0826f69ac4d4f9b0808e31` seed seed 1 `wild` scale 1.0 sefer/mi: point 1.0612 CI [1.04033, 1.082488] (Student-t 95%, df=5)
- `p322-f1205c3126d16d311abf8c63503fb064` seed seed 3 `wild` scale 1.0 sefer/mi: point 1.089591 CI [1.081658, 1.097583] (Student-t 95%, df=5)
- `p322-47277da210731fb989ec820e866e3c35` seed seed 5 `wild` scale 1.0 sefer/mi: point 1.040657 CI [1.023228, 1.058383] (Student-t 95%, df=5)
- `p322-5dd652726c5f37e6be2405fcf2e3438a` seed seed 7 `wild` scale 1.0 sefer/mi: point 1.043617 CI [1.016654, 1.071294] (Student-t 95%, df=5)
- `p322-e29c527622bc858903e11fa1307e81a8` seed seed 9 `wild` scale 1.0 sefer/mi: point 1.045934 CI [1.028219, 1.063954] (Student-t 95%, df=5)
- `p322-bf90b1011064b06b9055fae9553aeab0` seed seed 11 `wild` scale 1.0 sefer/mi: point 1.078601 CI [1.03985, 1.118795] (Student-t 95%, df=5)
- `p322-7d035eb13eef86568edd6e8f880d8c7e` seed seed 13 `wild` scale 1.0 sefer/mi: point 1.049028 CI [1.034107, 1.064164] (Student-t 95%, df=5)
- `p322-6b7fd11da3c2d0ad904426b3b3eb1d12` seed seed 15 `wild` scale 1.0 sefer/mi: point 1.046735 CI [1.038343, 1.055195] (Student-t 95%, df=5)
- `p322-d0f51a50eb3711391a6c881666185ea8` seed seed 17 `wild` scale 1.0 sefer/mi: point 1.043743 CI [1.019383, 1.068686] (Student-t 95%, df=5)
- `p322-a9c14953b49f241068c925368ad83d12` seed seed 23 `wild` scale 1.0 sefer/mi: point 1.086278 CI [1.075412, 1.097254] (Student-t 95%, df=5)
- `p322-b11c68cc7da2691eac91fd2b841d0fd1` seed seed 27 `wild` scale 1.0 sefer/mi: point 1.040747 CI [1.028986, 1.052642] (Student-t 95%, df=5)
- `p322-4c25bce30b7c836ca05fdcd85b7dd653` seed seed 31 `wild` scale 1.0 sefer/mi: point 1.030076 CI [1.005261, 1.055503] (Student-t 95%, df=5)

Every LOSS carries raw pair IDs and the binary hash in losses.jsonl; hand each to the #320 profiling packet per §8 of docs/research/321_standard_benchmark_coverage.md.
