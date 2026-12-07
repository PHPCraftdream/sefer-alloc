All figures are derived by `p322_summary.mjs` from the committed per-run records; ratios are Sefer / mimalloc time per operation, ensembles are geometric means over 16 odd seeds (six paired repetitions per seed) with a seed-cluster bootstrap 95% interval; a cell is a LOSS iff the point is above 1.03 and the lower bound above 1.

Loss board, `sefer` / `mi`:

| scenario | scale | host | run | ensemble [95%] | seeds min / median / max | seeds above 1.03 | result |
|---|---|---|---|---:|---|---:|---|
| grow64 | 1.0 | AMD EPYC 7763 64-Core Processor | run7 | 1.188 [1.162; 1.215] | 1.134 / 1.184 / 1.279 | 16 of 16 | LOSS |
| grow64 | 1.0 | AMD EPYC 9V45 96-Core Processor | run5 | 1.225 [1.208; 1.241] | 1.161 / 1.231 / 1.278 | 16 of 16 | LOSS |
| grow64 | 0.25 | AMD EPYC 7763 64-Core Processor | run7 | 1.158 [1.137; 1.180] | 1.109 / 1.159 / 1.200 | 16 of 16 | LOSS |
| grow64 | 0.25 | AMD EPYC 9V45 96-Core Processor | run5 | 1.198 [1.164; 1.227] | 1.077 / 1.210 / 1.276 | 16 of 16 | LOSS |
| growmix | 1.0 | AMD EPYC 9V45 96-Core Processor | run6 | 1.270 [1.247; 1.288] | 1.170 / 1.274 / 1.326 | 16 of 16 | LOSS |
| growmix | 1.0 | AMD EPYC 9V74 80-Core Processor | run4 | 1.178 [1.166; 1.191] | 1.139 / 1.176 / 1.242 | 16 of 16 | LOSS |
| growmix | 0.25 | AMD EPYC 9V45 96-Core Processor | run6 | 1.251 [1.233; 1.281] | 1.203 / 1.245 / 1.392 | 16 of 16 | LOSS |
| growmix | 0.25 | AMD EPYC 9V74 80-Core Processor | run4 | 1.167 [1.155; 1.183] | 1.131 / 1.167 / 1.218 | 16 of 16 | LOSS |
| phase | 1.0 | AMD EPYC 9V45 96-Core Processor | run6 | 1.132 [1.121; 1.145] | 1.100 / 1.128 / 1.195 | 16 of 16 | LOSS |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run4 | 1.178 [1.165; 1.194] | 1.146 / 1.179 / 1.227 | 16 of 16 | LOSS |
| phase | 0.25 | AMD EPYC 9V45 96-Core Processor | run6 | 1.024 [1.007; 1.042] | 0.967 / 1.025 / 1.085 | 7 of 16 | no loss |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run4 | 1.091 [1.083; 1.100] | 1.073 / 1.089 / 1.115 | 16 of 16 | LOSS |
| regrow | 1.0 | AMD EPYC 7763 64-Core Processor | run7 | 1.098 [1.088; 1.107] | 1.072 / 1.097 / 1.124 | 16 of 16 | LOSS |
| regrow | 1.0 | AMD EPYC 9V45 96-Core Processor | run5 | 1.283 [1.270; 1.302] | 1.255 / 1.278 / 1.354 | 16 of 16 | LOSS |
| regrow | 0.25 | AMD EPYC 7763 64-Core Processor | run7 | 0.989 [0.970; 1.007] | 0.927 / 0.990 / 1.034 | 2 of 16 | no loss |
| regrow | 0.25 | AMD EPYC 9V45 96-Core Processor | run5 | 1.149 [1.134; 1.164] | 1.105 / 1.148 / 1.182 | 16 of 16 | LOSS |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run1 | 1.466 [1.449; 1.482] | 1.428 / 1.472 / 1.511 | 16 of 16 | LOSS |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run2 | 1.463 [1.442; 1.484] | 1.389 / 1.460 / 1.516 | 16 of 16 | LOSS |
| wild | 1.0 | Intel(R) Xeon(R) 6975P-C | run3 | 1.078 [1.065; 1.090] | 1.033 / 1.077 / 1.130 | 16 of 16 | LOSS |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run1 | 0.944 [0.907; 0.979] | 0.809 / 0.956 / 1.024 | 0 of 16 | no loss |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run2 | 0.973 [0.944; 1.000] | 0.895 / 0.969 / 1.037 | 1 of 16 | no loss |
| wild | 0.25 | Intel(R) Xeon(R) 6975P-C | run3 | 0.606 [0.589; 0.623] | 0.553 / 0.602 / 0.680 | 0 of 16 | no loss |

Ensembles: 22; LOSS 17; at scale 1.0: 11 of 11; at scale 0.25: 6 of 11. In every LOSS ensemble the share of seeds above 1.03 is all 16 of 16.

Context, the same cells against `System` (below 1: faster than the system allocator):

| scenario | scale | host | run | sefer / sys | mi / sys |
|---|---|---|---|---:|---:|
| grow64 | 1.0 | AMD EPYC 7763 64-Core Processor | run7 | 0.433 | 0.365 |
| grow64 | 1.0 | AMD EPYC 9V45 96-Core Processor | run5 | 0.406 | 0.332 |
| grow64 | 0.25 | AMD EPYC 7763 64-Core Processor | run7 | 0.436 | 0.377 |
| grow64 | 0.25 | AMD EPYC 9V45 96-Core Processor | run5 | 0.416 | 0.347 |
| growmix | 1.0 | AMD EPYC 9V45 96-Core Processor | run6 | 0.307 | 0.242 |
| growmix | 1.0 | AMD EPYC 9V74 80-Core Processor | run4 | 0.256 | 0.217 |
| growmix | 0.25 | AMD EPYC 9V45 96-Core Processor | run6 | 0.349 | 0.279 |
| growmix | 0.25 | AMD EPYC 9V74 80-Core Processor | run4 | 0.286 | 0.245 |
| phase | 1.0 | AMD EPYC 9V45 96-Core Processor | run6 | 0.479 | 0.423 |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run4 | 0.499 | 0.424 |
| phase | 0.25 | AMD EPYC 9V45 96-Core Processor | run6 | 0.500 | 0.489 |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run4 | 0.527 | 0.483 |
| regrow | 1.0 | AMD EPYC 7763 64-Core Processor | run7 | 0.334 | 0.304 |
| regrow | 1.0 | AMD EPYC 9V45 96-Core Processor | run5 | 0.377 | 0.294 |
| regrow | 0.25 | AMD EPYC 7763 64-Core Processor | run7 | 0.329 | 0.333 |
| regrow | 0.25 | AMD EPYC 9V45 96-Core Processor | run5 | 0.355 | 0.309 |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run1 | 0.823 | 0.562 |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run2 | 0.828 | 0.566 |
| wild | 1.0 | Intel(R) Xeon(R) 6975P-C | run3 | 0.766 | 0.711 |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run1 | 0.791 | 0.838 |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run2 | 0.788 | 0.810 |
| wild | 0.25 | Intel(R) Xeon(R) 6975P-C | run3 | 0.794 | 1.311 |
