# g1_wild_judge: seed 1, scale 1, 7 round(s) of ABBA per scenario, one process per run

ns = min over runs of ns per op (op = one alloc, free or realloc); RSS = median peak RSS. Ratio = sefer / mimalloc (< 1: sefer better).

| Scenario | ops | sefer ns/op | mi ns/op | time ratio | sefer peak MiB | mi peak MiB | RSS ratio |
|---|---:|---:|---:|---:|---:|---:|---:|
| grow64 | 33554432 | 14.86 | 12.05 | 1.233 | 1304 | 1162 | 1.122 |
| grow1k | 2097152 | 47.46 | 46.24 | 1.026 | 1119 | 1042 | 1.074 |
| growmix | 2920386 | 89.99 | 76.31 | 1.179 | 1305 | 1162 | 1.123 |
| regrow | 2191530 | 78.59 | 70.80 | 1.110 | 661 | 589 | 1.123 |
| large | 10374 | 4670.07 | 6888.97 | 0.678 | 528 | 1228 | 0.430 |
| wild | 8573461 | 22.99 | 18.53 | 1.241 | 119 | 421 | 0.283 |
| phase | 36626747 | 18.99 | 16.55 | 1.147 | 314 | 547 | 0.574 |
