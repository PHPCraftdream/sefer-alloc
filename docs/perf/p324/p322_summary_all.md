All figures are derived by `p322_summary.mjs` from the committed per-run records; ratios are Sefer / mimalloc time per operation, ensembles are geometric means over 16 odd seeds (six paired repetitions per seed) with a seed-cluster bootstrap 95% interval; a cell is a LOSS iff the point is above 1.03 and the lower bound above 1.

Loss board, `sefer` / `mi`:

| scenario | scale | host | run | ensemble [95%] | seeds min / median / max | seeds above 1.03 | result |
|---|---|---|---|---:|---|---:|---|
| grow64 | 1.0 | AMD EPYC 7763 64-Core Processor | run3 | 1.160 [1.134; 1.185] | 1.089 / 1.153 / 1.235 | 16 of 16 | LOSS |
| grow64 | 0.25 | AMD EPYC 7763 64-Core Processor | run3 | 1.139 [1.115; 1.163] | 1.069 / 1.127 / 1.216 | 16 of 16 | LOSS |
| growmix | 1.0 | AMD EPYC 7763 64-Core Processor | run3 | 1.165 [1.154; 1.174] | 1.126 / 1.168 / 1.188 | 16 of 16 | LOSS |
| growmix | 0.25 | AMD EPYC 7763 64-Core Processor | run3 | 1.118 [1.098; 1.135] | 1.038 / 1.127 / 1.159 | 16 of 16 | LOSS |
| phase | 1.0 | AMD EPYC 7763 64-Core Processor | run2 | 1.145 [1.128; 1.159] | 1.086 / 1.140 / 1.178 | 16 of 16 | LOSS |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run1 | 1.137 [1.118; 1.161] | 1.079 / 1.126 / 1.228 | 16 of 16 | LOSS |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run4 | 1.151 [1.145; 1.156] | 1.131 / 1.151 / 1.168 | 16 of 16 | LOSS |
| phase | 0.25 | AMD EPYC 7763 64-Core Processor | run2 | 1.106 [1.095; 1.117] | 1.074 / 1.109 / 1.128 | 16 of 16 | LOSS |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run1 | 1.064 [1.053; 1.074] | 1.031 / 1.066 / 1.090 | 16 of 16 | LOSS |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run4 | 1.093 [1.082; 1.105] | 1.052 / 1.092 / 1.127 | 16 of 16 | LOSS |
| regrow | 1.0 | AMD EPYC 7763 64-Core Processor | run3 | 1.113 [1.106; 1.120] | 1.100 / 1.112 / 1.138 | 16 of 16 | LOSS |
| regrow | 0.25 | AMD EPYC 7763 64-Core Processor | run3 | 1.019 [0.997; 1.041] | 0.960 / 1.023 / 1.057 | 7 of 16 | no loss |
| wild | 1.0 | AMD EPYC 7763 64-Core Processor | run2 | 1.248 [1.237; 1.261] | 1.219 / 1.248 / 1.283 | 16 of 16 | LOSS |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run1 | 1.258 [1.244; 1.272] | 1.227 / 1.256 / 1.309 | 16 of 16 | LOSS |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run4 | 1.308 [1.291; 1.325] | 1.263 / 1.306 / 1.382 | 16 of 16 | LOSS |
| wild | 0.25 | AMD EPYC 7763 64-Core Processor | run2 | 0.837 [0.815; 0.860] | 0.791 / 0.835 / 0.936 | 0 of 16 | no loss |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run1 | 0.866 [0.841; 0.891] | 0.802 / 0.867 / 0.918 | 0 of 16 | no loss |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run4 | 0.932 [0.899; 0.963] | 0.829 / 0.953 / 0.998 | 0 of 16 | no loss |

Ensembles: 18; LOSS 14; at scale 1.0: 9 of 9; at scale 0.25: 5 of 9. In every LOSS ensemble the share of seeds above 1.03 is all 16 of 16.

Context, the same cells against `System` (below 1: faster than the system allocator):

| scenario | scale | host | run | sefer / sys | mi / sys |
|---|---|---|---|---:|---:|
| grow64 | 1.0 | AMD EPYC 7763 64-Core Processor | run3 | 0.429 | 0.370 |
| grow64 | 0.25 | AMD EPYC 7763 64-Core Processor | run3 | 0.440 | 0.386 |
| growmix | 1.0 | AMD EPYC 7763 64-Core Processor | run3 | 0.297 | 0.255 |
| growmix | 0.25 | AMD EPYC 7763 64-Core Processor | run3 | 0.318 | 0.285 |
| phase | 1.0 | AMD EPYC 7763 64-Core Processor | run2 | 0.532 | 0.465 |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run1 | 0.503 | 0.442 |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run4 | 0.499 | 0.434 |
| phase | 0.25 | AMD EPYC 7763 64-Core Processor | run2 | 0.578 | 0.522 |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run1 | 0.522 | 0.490 |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run4 | 0.527 | 0.482 |
| regrow | 1.0 | AMD EPYC 7763 64-Core Processor | run3 | 0.346 | 0.311 |
| regrow | 0.25 | AMD EPYC 7763 64-Core Processor | run3 | 0.349 | 0.342 |
| wild | 1.0 | AMD EPYC 7763 64-Core Processor | run2 | 0.804 | 0.644 |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run1 | 0.744 | 0.591 |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run4 | 0.742 | 0.568 |
| wild | 0.25 | AMD EPYC 7763 64-Core Processor | run2 | 0.792 | 0.946 |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run1 | 0.729 | 0.842 |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run4 | 0.716 | 0.768 |
