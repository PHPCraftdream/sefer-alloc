## Time per instruction of the owner phase

Ir per block: Callgrind run (`--toggle-collect` on the owner loop). Time: native run, labels `sefer` / `mi` (machine-default THP), upper-middle median of the repetitions. Same cells and seeds, different processes: the ratio below is a derived figure, not a counter reading.

| cell | blocks | Sefer Ir | mimalloc Ir | Ir ratio | Sefer time (ms) | mimalloc time (ms) | time ratio | Sefer ns/Ir | mimalloc ns/Ir | ns/Ir ratio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4x64 | 235928 | 47.3 M | 38.0 M | 1.25 | 3.63 | 1.76 | 2.06 | 0.0767 | 0.0463 | 1.66 |
| 16x64 | 943712 | 203.3 M | 152.1 M | 1.34 | 17.05 | 8.29 | 2.06 | 0.0839 | 0.0545 | 1.54 |
| 64x64 | 3774848 | 818.3 M | 608.4 M | 1.34 | 72.62 | 38.75 | 1.87 | 0.0887 | 0.0637 | 1.39 |
| 16x1024 | 58976 | 15.2 M | 25.0 M | 0.61 | 3.19 | 1.37 | 2.33 | 0.2104 | 0.0549 | 3.84 |

