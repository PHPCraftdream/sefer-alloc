All figures are derived by `p322_summary.mjs` from the committed per-run records; ratios are Sefer / mimalloc time per operation, ensembles are geometric means over 16 odd seeds (six paired repetitions per seed) with a seed-cluster bootstrap 95% interval; a cell is a LOSS iff the point is above 1.03 and the lower bound above 1.

Loss board, `sefer` / `mi`:

| scenario | scale | host | run | ensemble [95%] | seeds min / median / max | seeds above 1.03 | result |
|---|---|---|---|---:|---|---:|---|
| grow64 | 1.0 | Intel(R) Xeon(R) 6975P-C | run4 | 1.283 [1.275; 1.290] | 1.247 / 1.283 / 1.299 | 16 of 16 | LOSS |
| grow64 | 0.25 | Intel(R) Xeon(R) 6975P-C | run4 | 1.310 [1.296; 1.322] | 1.255 / 1.313 / 1.329 | 16 of 16 | LOSS |
| growmix | 1.0 | Intel(R) Xeon(R) 6975P-C | run4 | 1.138 [1.131; 1.145] | 1.116 / 1.137 / 1.165 | 16 of 16 | LOSS |
| growmix | 0.25 | Intel(R) Xeon(R) 6975P-C | run4 | 1.134 [1.126; 1.142] | 1.117 / 1.134 / 1.164 | 16 of 16 | LOSS |
| phase | 1.0 | AMD EPYC 7763 64-Core Processor | run1 | 1.131 [1.117; 1.141] | 1.076 / 1.136 / 1.153 | 16 of 16 | LOSS |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run2 | 1.148 [1.141; 1.155] | 1.125 / 1.148 / 1.170 | 16 of 16 | LOSS |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run3 | 1.148 [1.139; 1.156] | 1.117 / 1.149 / 1.178 | 16 of 16 | LOSS |
| phase | 1.0 | Intel(R) Xeon(R) 6975P-C | run6 | 1.043 [1.036; 1.049] | 1.025 / 1.041 / 1.069 | 15 of 16 | LOSS |
| phase | 1.0 | Intel(R) Xeon(R) 6975P-C | run7 | 1.048 [1.039; 1.055] | 1.020 / 1.050 / 1.064 | 14 of 16 | LOSS |
| phase | 1.0 | INTEL(R) XEON(R) PLATINUM 8573C | run5 | 1.043 [1.023; 1.056] | 0.981 / 1.049 / 1.076 | 13 of 16 | LOSS |
| phase | 0.25 | AMD EPYC 7763 64-Core Processor | run1 | 1.109 [1.101; 1.117] | 1.091 / 1.109 / 1.125 | 16 of 16 | LOSS |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run2 | 1.084 [1.072; 1.095] | 1.053 / 1.084 / 1.109 | 16 of 16 | LOSS |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run3 | 1.071 [1.059; 1.082] | 1.035 / 1.077 / 1.103 | 16 of 16 | LOSS |
| phase | 0.25 | Intel(R) Xeon(R) 6975P-C | run6 | 1.002 [0.990; 1.014] | 0.968 / 1.002 / 1.034 | 1 of 16 | no loss |
| phase | 0.25 | Intel(R) Xeon(R) 6975P-C | run7 | 0.998 [0.986; 1.010] | 0.955 / 1.008 / 1.019 | 0 of 16 | no loss |
| phase | 0.25 | INTEL(R) XEON(R) PLATINUM 8573C | run5 | 1.001 [0.993; 1.010] | 0.967 / 1.003 / 1.028 | 0 of 16 | no loss |
| regrow | 1.0 | Intel(R) Xeon(R) 6975P-C | run4 | 1.073 [1.068; 1.079] | 1.053 / 1.073 / 1.089 | 16 of 16 | LOSS |
| regrow | 0.25 | Intel(R) Xeon(R) 6975P-C | run4 | 1.069 [1.057; 1.080] | 1.036 / 1.071 / 1.103 | 16 of 16 | LOSS |
| wild | 1.0 | AMD EPYC 7763 64-Core Processor | run1 | 1.237 [1.225; 1.249] | 1.192 / 1.236 / 1.284 | 16 of 16 | LOSS |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run2 | 1.281 [1.266; 1.295] | 1.233 / 1.281 / 1.318 | 16 of 16 | LOSS |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run3 | 1.295 [1.274; 1.314] | 1.219 / 1.290 / 1.359 | 16 of 16 | LOSS |
| wild | 1.0 | Intel(R) Xeon(R) 6975P-C | run6 | 1.047 [1.035; 1.060] | 1.014 / 1.047 / 1.108 | 13 of 16 | LOSS |
| wild | 1.0 | Intel(R) Xeon(R) 6975P-C | run7 | 1.047 [1.035; 1.059] | 1.012 / 1.044 / 1.090 | 13 of 16 | LOSS |
| wild | 1.0 | INTEL(R) XEON(R) PLATINUM 8573C | run5 | 1.058 [1.037; 1.076] | 0.968 / 1.052 / 1.104 | 15 of 16 | LOSS |
| wild | 0.25 | AMD EPYC 7763 64-Core Processor | run1 | 0.859 [0.835; 0.881] | 0.781 / 0.866 / 0.904 | 0 of 16 | no loss |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run2 | 0.869 [0.836; 0.901] | 0.741 / 0.885 / 0.969 | 0 of 16 | no loss |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run3 | 0.887 [0.861; 0.911] | 0.809 / 0.884 / 0.968 | 0 of 16 | no loss |
| wild | 0.25 | Intel(R) Xeon(R) 6975P-C | run6 | 0.594 [0.576; 0.612] | 0.549 / 0.587 / 0.646 | 0 of 16 | no loss |
| wild | 0.25 | Intel(R) Xeon(R) 6975P-C | run7 | 0.583 [0.565; 0.603] | 0.535 / 0.584 / 0.636 | 0 of 16 | no loss |
| wild | 0.25 | INTEL(R) XEON(R) PLATINUM 8573C | run5 | 0.583 [0.562; 0.603] | 0.501 / 0.588 / 0.648 | 0 of 16 | no loss |

Ensembles: 30; LOSS 21; at scale 1.0: 15 of 15; at scale 0.25: 6 of 15. In 15 of 21 LOSS ensembles the share of seeds above 1.03 is 16 of 16; the lowest share in a loss is 13 of 16.

Context, the same cells against `System` (below 1: faster than the system allocator):

| scenario | scale | host | run | sefer / sys | mi / sys |
|---|---|---|---|---:|---:|
| grow64 | 1.0 | Intel(R) Xeon(R) 6975P-C | run4 | 0.623 | 0.486 |
| grow64 | 0.25 | Intel(R) Xeon(R) 6975P-C | run4 | 0.646 | 0.493 |
| growmix | 1.0 | Intel(R) Xeon(R) 6975P-C | run4 | 0.472 | 0.415 |
| growmix | 0.25 | Intel(R) Xeon(R) 6975P-C | run4 | 0.522 | 0.460 |
| phase | 1.0 | AMD EPYC 7763 64-Core Processor | run1 | 0.533 | 0.471 |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run2 | 0.496 | 0.432 |
| phase | 1.0 | AMD EPYC 9V74 80-Core Processor | run3 | 0.498 | 0.434 |
| phase | 1.0 | Intel(R) Xeon(R) 6975P-C | run6 | 0.472 | 0.453 |
| phase | 1.0 | Intel(R) Xeon(R) 6975P-C | run7 | 0.474 | 0.452 |
| phase | 1.0 | INTEL(R) XEON(R) PLATINUM 8573C | run5 | 0.482 | 0.462 |
| phase | 0.25 | AMD EPYC 7763 64-Core Processor | run1 | 0.583 | 0.525 |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run2 | 0.524 | 0.484 |
| phase | 0.25 | AMD EPYC 9V74 80-Core Processor | run3 | 0.526 | 0.492 |
| phase | 0.25 | Intel(R) Xeon(R) 6975P-C | run6 | 0.537 | 0.536 |
| phase | 0.25 | Intel(R) Xeon(R) 6975P-C | run7 | 0.536 | 0.537 |
| phase | 0.25 | INTEL(R) XEON(R) PLATINUM 8573C | run5 | 0.537 | 0.537 |
| regrow | 1.0 | Intel(R) Xeon(R) 6975P-C | run4 | 0.458 | 0.427 |
| regrow | 0.25 | Intel(R) Xeon(R) 6975P-C | run4 | 0.480 | 0.449 |
| wild | 1.0 | AMD EPYC 7763 64-Core Processor | run1 | 0.794 | 0.641 |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run2 | 0.750 | 0.585 |
| wild | 1.0 | AMD EPYC 9V74 80-Core Processor | run3 | 0.754 | 0.582 |
| wild | 1.0 | Intel(R) Xeon(R) 6975P-C | run6 | 0.751 | 0.717 |
| wild | 1.0 | Intel(R) Xeon(R) 6975P-C | run7 | 0.751 | 0.718 |
| wild | 1.0 | INTEL(R) XEON(R) PLATINUM 8573C | run5 | 0.747 | 0.706 |
| wild | 0.25 | AMD EPYC 7763 64-Core Processor | run1 | 0.790 | 0.921 |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run2 | 0.737 | 0.848 |
| wild | 0.25 | AMD EPYC 9V74 80-Core Processor | run3 | 0.733 | 0.827 |
| wild | 0.25 | Intel(R) Xeon(R) 6975P-C | run6 | 0.785 | 1.322 |
| wild | 0.25 | Intel(R) Xeon(R) 6975P-C | run7 | 0.775 | 1.329 |
| wild | 0.25 | INTEL(R) XEON(R) PLATINUM 8573C | run5 | 0.783 | 1.343 |
