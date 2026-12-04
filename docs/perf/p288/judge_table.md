# g1_wild_judge: seed 1, scale 1, 7 round(s) of ABBA per scenario, one process per run

ns = min over runs of ns per op (op = one alloc, free or realloc); RSS = median peak RSS. Ratio = sefer / mimalloc (< 1: sefer better).

| Scenario | ops | sefer ns/op | mi ns/op | time ratio | sefer peak MiB | mi peak MiB | RSS ratio |
|---|---:|---:|---:|---:|---:|---:|---:|
| grow64 | 33554432 | 8.95 | 7.30 | 1.226 | 1304 | 1162 | 1.122 |
| grow1k | 2097152 | 35.87 | 33.65 | 1.066 | 1119 | 1042 | 1.074 |
| growmix | 2920386 | 64.41 | 51.27 | 1.256 | 1305 | 1162 | 1.123 |
| regrow | 2191530 | 60.41 | 48.75 | 1.239 | 661 | 589 | 1.123 |
| large | 10374 | 3617.14 | 5229.92 | 0.692 | 528 | 1228 | 0.430 |
| wild | 8573461 | 12.92 | 10.15 | 1.273 | 119 | 421 | 0.283 |
| phase | 36626747 | 9.54 | 8.69 | 1.098 | 314 | 547 | 0.574 |
