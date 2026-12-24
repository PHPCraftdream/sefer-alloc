# P680 — a larger `peak-retention` budget does not help; P678's cause is withdrawn

Measurement only (task #632, `OPEN_ITEMS.md` item 174). Rules: `P680_RETENTION_BUDGET_PREREG.md`.
Fork run 51594443233, tag `measured/p680`, four Windows and two Linux machines, five rounds.

**Result by the registered rule: the default of 768 MiB qualifies**, so it stays. On Windows,
four heaps of 256 MiB, it takes 0.932 of the time of 3072 MiB.

**This contradicts P678**, which took the budget for the cause: there 3 GiB gave 0.881 of the
time of 768 MiB on three machines. The cell is too noisy on hosted runners with two cores for
such a comparison: here one machine gives 1.49 of mimalloc's time at 1152 MiB and another
0.94. The confirmation of H5 in P678 is withdrawn.

What is left of the finding: with four threads `production-fast` is at 1.07 to 1.15 of
mimalloc on Windows in all three series (P675, P678, P680) and at 1.07 to 1.09 on Linux, while with
one thread it is faster. A count that does not depend on the clock points at the reason: on
Windows it faults 73 pages per replacement, mimalloc 33 (P678, `four256`). A likely explanation,
not tested, is that mimalloc hands freed blocks of one thread to another.

One heap of 1 GiB on Windows gains about 4 % from a budget of 1536 MiB or more.

<!-- table -->
| system | cell | build | time / budget 3072 | time / mimalloc (each machine) | peak, MiB |
|---|---|---|--:|--:|--:|
| Windows | `large_dense` 4 | 768 MiB | 0.932 | 1.066 (1.09 0.95 1.12 1.12) | 2247 |
| Windows | `large_dense` 4 | 1152 MiB | 0.997 | 1.141 (1.08 0.94 1.12 1.49) | 2210 |
| Windows | `large_dense` 4 | 1536 MiB | 0.958 | 1.096 (1.07 0.96 1.19 1.18) | 2249 |
| Windows | `large_dense` 4 | 3072 MiB | 1.000 | 1.144 (1.04 0.96 1.23 1.40) | 2247 |
| Windows | `large_dense` 4 | mimalloc | 0.874 | 1 | 1715 |
| Windows | `large_dense` 1 | 768 MiB | 1.040 | 0.776 (0.76 0.68 0.89 0.78) | 1829 |
| Windows | `large_dense` 1 | 1152 MiB | 1.044 | 0.779 (0.76 0.68 0.88 0.81) | 1850 |
| Windows | `large_dense` 1 | 1536 MiB | 0.997 | 0.744 (0.73 0.65 0.85 0.77) | 1850 |
| Windows | `large_dense` 1 | 3072 MiB | 1.000 | 0.746 (0.73 0.65 0.86 0.76) | 1850 |
| Windows | `large_dense` 1 | mimalloc | 1.340 | 1 | 1900 |
| Windows | `phase` 4 | 768 MiB | 1.006 | 1.020 (1.07 1.05 1.04 0.93) | 1308 |
| Windows | `phase` 4 | 1152 MiB | 1.000 | 1.014 (1.08 1.04 1.03 0.91) | 1309 |
| Windows | `phase` 4 | 1536 MiB | 0.997 | 1.011 (1.09 1.03 1.03 0.89) | 1309 |
| Windows | `phase` 4 | 3072 MiB | 1.000 | 1.014 (1.08 1.06 1.04 0.89) | 1309 |
| Windows | `phase` 4 | mimalloc | 0.986 | 1 | 1078 |
| Linux | `large_dense` 4 | 768 MiB | 1.029 | 1.088 (1.10 1.07) | 1799 |
| Linux | `large_dense` 4 | 1152 MiB | 1.010 | 1.068 (1.09 1.05) | 1799 |
| Linux | `large_dense` 4 | 1536 MiB | 0.980 | 1.036 (1.08 1.00) | 1799 |
| Linux | `large_dense` 4 | 3072 MiB | 1.000 | 1.057 (1.07 1.04) | 1799 |
| Linux | `large_dense` 4 | mimalloc | 0.946 | 1 | 1781 |
| Linux | `large_dense` 1 | 768 MiB | 1.007 | 0.960 (0.99 0.93) | 1591 |
| Linux | `large_dense` 1 | 1152 MiB | 0.997 | 0.950 (0.99 0.91) | 1591 |
| Linux | `large_dense` 1 | 1536 MiB | 0.992 | 0.946 (0.98 0.91) | 1591 |
| Linux | `large_dense` 1 | 3072 MiB | 1.000 | 0.953 (0.99 0.92) | 1591 |
| Linux | `large_dense` 1 | mimalloc | 1.049 | 1 | 1943 |
| Linux | `phase` 4 | 768 MiB | 1.003 | 1.000 (1.12 0.89) | 1584 |
| Linux | `phase` 4 | 1152 MiB | 1.003 | 1.000 (1.12 0.89) | 1582 |
| Linux | `phase` 4 | 1536 MiB | 1.004 | 1.001 (1.13 0.89) | 1583 |
| Linux | `phase` 4 | 3072 MiB | 1.000 | 0.997 (1.12 0.89) | 1584 |
| Linux | `phase` 4 | mimalloc | 1.003 | 1 | 3169 |

Smallest budget within 1.02 of 3072 MiB on Windows, `large_dense` 4: **768 MiB**.
<!-- /table -->

- Raw: `_raw_p680_retention_budget.log`; `node scripts/p680_report.mjs` derives the table and the
  CSV, `--check` compares.
