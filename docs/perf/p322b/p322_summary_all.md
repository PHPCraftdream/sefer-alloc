All figures are derived by `p322_summary.mjs` from the committed per-run records; ratios are Sefer / mimalloc time per operation, ensembles are geometric means over 16 odd seeds (six paired repetitions per seed) with a seed-cluster bootstrap 95% interval; a cell is a LOSS iff the point is above 1.03 and the lower bound above 1.

Loss board, `sefer` / `mi`:

| scenario | scale | host | run | ensemble [95%] | seeds min / median / max | seeds above 1.03 | result |
|---|---|---|---|---:|---|---:|---|
| grow64 | 1.0 | AMD EPYC 9V45 96-Core Processor | run9 | 1.206 [1.185; 1.225] | 1.143 / 1.215 / 1.242 | 16 of 16 | LOSS |
| grow64 | 1.0 | Intel(R) Xeon(R) 6975P-C | run11 | 1.278 [1.263; 1.292] | 1.218 / 1.278 / 1.315 | 16 of 16 | LOSS |
| grow64 | 0.25 | AMD EPYC 9V45 96-Core Processor | run9 | 1.209 [1.184; 1.232] | 1.100 / 1.210 / 1.284 | 16 of 16 | LOSS |
| grow64 | 0.25 | Intel(R) Xeon(R) 6975P-C | run11 | 1.308 [1.296; 1.320] | 1.261 / 1.310 / 1.329 | 16 of 16 | LOSS |
| growmix | 1.0 | AMD EPYC 9V74 80-Core Processor | run8 | 1.174 [1.167; 1.184] | 1.149 / 1.172 / 1.205 | 16 of 16 | LOSS |
| growmix | 1.0 | INTEL(R) XEON(R) PLATINUM 8573C | run10 | 1.118 [1.106; 1.130] | 1.078 / 1.122 / 1.165 | 16 of 16 | LOSS |
| growmix | 0.25 | AMD EPYC 9V74 80-Core Processor | run8 | 1.159 [1.145; 1.171] | 1.115 / 1.164 / 1.180 | 16 of 16 | LOSS |
| growmix | 0.25 | INTEL(R) XEON(R) PLATINUM 8573C | run10 | 1.080 [1.064; 1.094] | 1.023 / 1.089 / 1.106 | 15 of 16 | LOSS |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run8 | 1.169 [1.156; 1.183] | 1.138 / 1.170 / 1.203 | 16 of 16 | LOSS |
| phase | 1.0 | INTEL(R) XEON(R) PLATINUM 8573C | run10 | 1.080 [1.073; 1.088] | 1.063 / 1.082 / 1.105 | 16 of 16 | LOSS |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run8 | 1.082 [1.069; 1.094] | 1.037 / 1.085 / 1.110 | 16 of 16 | LOSS |
| phase | 0.25 | INTEL(R) XEON(R) PLATINUM 8573C | run10 | 1.011 [1.001; 1.023] | 0.987 / 1.011 / 1.054 | 2 of 16 | no loss |
| regrow | 1.0 | AMD EPYC 9V45 96-Core Processor | run9 | 1.289 [1.273; 1.307] | 1.243 / 1.284 / 1.343 | 16 of 16 | LOSS |
| regrow | 1.0 | Intel(R) Xeon(R) 6975P-C | run11 | 1.099 [1.092; 1.105] | 1.078 / 1.099 / 1.112 | 16 of 16 | LOSS |
| regrow | 0.25 | AMD EPYC 9V45 96-Core Processor | run9 | 1.162 [1.136; 1.187] | 1.089 / 1.173 / 1.227 | 16 of 16 | LOSS |
| regrow | 0.25 | Intel(R) Xeon(R) 6975P-C | run11 | 1.106 [1.094; 1.118] | 1.079 / 1.111 / 1.136 | 16 of 16 | LOSS |

Ensembles: 16; LOSS 15; at scale 1.0: 8 of 8; at scale 0.25: 7 of 8. In 14 of 15 LOSS ensembles the share of seeds above 1.03 is 16 of 16; the lowest share in a loss is 15 of 16.

Context, the same cells against `System` (below 1: faster than the system allocator):

| scenario | scale | host | run | sefer / sys | mi / sys |
|---|---|---|---|---:|---:|
| grow64 | 1.0 | AMD EPYC 9V45 96-Core Processor | run9 | 0.411 | 0.341 |
| grow64 | 1.0 | Intel(R) Xeon(R) 6975P-C | run11 | 0.621 | 0.486 |
| grow64 | 0.25 | AMD EPYC 9V45 96-Core Processor | run9 | 0.416 | 0.344 |
| grow64 | 0.25 | Intel(R) Xeon(R) 6975P-C | run11 | 0.635 | 0.485 |
| growmix | 1.0 | AMD EPYC 9V74 80-Core Processor | run8 | 0.258 | 0.220 |
| growmix | 1.0 | INTEL(R) XEON(R) PLATINUM 8573C | run10 | 0.443 | 0.396 |
| growmix | 0.25 | AMD EPYC 9V74 80-Core Processor | run8 | 0.287 | 0.248 |
| growmix | 0.25 | INTEL(R) XEON(R) PLATINUM 8573C | run10 | 0.476 | 0.441 |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run8 | 0.504 | 0.431 |
| phase | 1.0 | INTEL(R) XEON(R) PLATINUM 8573C | run10 | 0.476 | 0.441 |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run8 | 0.530 | 0.490 |
| phase | 0.25 | INTEL(R) XEON(R) PLATINUM 8573C | run10 | 0.530 | 0.524 |
| regrow | 1.0 | AMD EPYC 9V45 96-Core Processor | run9 | 0.374 | 0.290 |
| regrow | 1.0 | Intel(R) Xeon(R) 6975P-C | run11 | 0.459 | 0.418 |
| regrow | 0.25 | AMD EPYC 9V45 96-Core Processor | run9 | 0.358 | 0.308 |
| regrow | 0.25 | Intel(R) Xeon(R) 6975P-C | run11 | 0.479 | 0.433 |
