# P678 — why `large_dense` loses its lead in four threads

Measurement only (task #632, `OPEN_ITEMS.md` item 174). Rules and cells:
`P678_LARGE_DENSE_THREADS_PREREG.md`. Fork run 51591122324, commit
`0a09241918ada8e5adf15d2a2e1469597c9301dd` (tag `measured/p678`), three machines per
system, five rounds.

> **Correction, 2026-12-24 (P680, `P680_RETENTION_BUDGET.md`):** the budget is not the cause.
> Four more machines show no gain from a larger one; the difference below was scatter between
> runs. The rule fixed in advance was met here, but three machines were too few for it.

**Windows: the process-wide `peak-retention` budget (H5, confirmed).** Four heaps want more
than its 768 MiB and use it up; with 3 GiB `four256` takes 0.881 of the time and stands at
0.985 of mimalloc instead of 1.118. The peak stays the same. One heap of 1 GiB gains too
(0.759 to 0.714).

What the budget does not explain: once the caches are warm, four threads still lose 13 % on
one (`Lw`), and four separate processes lose as much (`Lpw` 1.191), so H4 is rejected: the
warm loss comes with running four at once. mimalloc faults half as many pages per
replacement in `four256` (33 against 73) and in four processes almost as many as we do (54 against
67); a cache its threads share would explain that, but it was not measured.

**Linux:** the loss is small (1.065) and the budget plays no part in it (1.005).

| hypothesis | Linux | Windows |
|---|---|---|
| H1 gate shut | rejected | rejected |
| H2 a smaller heap is worse | rejected | rejected |
| H3 warm-up of each heap | confirmed, barely (`L` 1.071 against the bound 1.07) | undecided (`L` 1.446, `Lw` 1.135) |
| H4 something shared by the process | nothing to explain | rejected |
| H5 the budget | rejected | **confirmed** |
| H6 kernel in the steady state | rejected (4 % of the CPU time) | undecided (17 %, the rule wants 20 %) |
| H7 worse recycling when warm | rejected | rejected |

Next: P680 looks for the smallest budget that gives the gain.

<!-- table -->
**Linux**, time against mimalloc (mean over the machines, then each machine)

| cell | `production` | `production-fast` | the same, budget 3 GiB | peak MiB: fast, 3 GiB, mimalloc | churn faults per replacement: the same |
|---|--:|--:|--:|--:|--:|
| `one1024` | 2.771 (2.67 2.74 2.91) | 0.984 (0.98 0.98 0.99) | 0.967 (0.96 0.97 0.98) | 1591, 1591, 1943 | 0.2, 0.2, 0.1 |
| `four256` | 2.012 (1.89 1.96 2.20) | 1.065 (1.06 1.05 1.08) | 1.069 (1.06 1.04 1.10) | 1799, 1799, 1754 | 0.8, 0.8, 0.1 |
| `one256` | 2.810 (2.81 2.84 2.78) | 0.994 (0.98 0.99 1.01) | 0.991 (0.98 0.99 1.00) | 523, 523, 650 | 0.7, 0.7, 0.1 |
| `one256warm` | 1.370 (1.32 1.40 1.40) | 1.167 (1.10 1.14 1.26) | 1.146 (1.11 1.15 1.18) | 781, 781, 699 | 0.1, 0.1, 0.0 |
| `four256warm` | 0.990 (0.93 0.98 1.06) | 1.037 (1.01 1.06 1.04) | 1.040 (1.02 1.06 1.04) | 2144, 2144, 1946 | 0.1, 0.1, 0.0 |
| `proc4` | 1.674 (1.58 1.64 1.81) | 0.966 (0.97 0.98 0.96) | 0.967 (0.95 0.98 0.98) | 451, 452, 553 | 0.8, 0.8, 0.1 |
| `proc4warm` | 0.755 (0.73 0.71 0.83) | 0.989 (0.99 0.98 0.99) | 0.982 (0.99 0.98 0.97) | 538, 538, 611 | 0.1, 0.1, 0.0 |

**Windows**, time against mimalloc (mean over the machines, then each machine)

| cell | `production` | `production-fast` | the same, budget 3 GiB | peak MiB: fast, 3 GiB, mimalloc | churn faults per replacement: the same |
|---|--:|--:|--:|--:|--:|
| `one1024` | 1.319 (1.32 1.33 1.31) | 0.759 (0.78 0.84 0.67) | 0.714 (0.70 0.81 0.64) | 1829, 1850, 1900 | 42.0, 41.2, 43.9 |
| `four256` | 1.607 (1.64 1.64 1.54) | 1.118 (1.18 1.25 0.94) | 0.985 (1.05 1.03 0.88) | 2247, 2250, 1701 | 72.6, 67.2, 33.4 |
| `one256` | 1.280 (1.29 1.28 1.27) | 0.773 (0.79 0.86 0.68) | 0.765 (0.78 0.83 0.69) | 656, 655, 619 | 79.0, 79.0, 71.6 |
| `one256warm` | 1.112 (1.10 1.10 1.14) | 0.961 (1.01 0.95 0.93) | 0.980 (1.04 0.94 0.96) | 746, 748, 739 | 5.5, 5.5, 5.6 |
| `four256warm` | 1.115 (1.17 1.05 1.13) | 1.090 (1.12 1.06 1.09) | 1.086 (1.12 1.05 1.10) | 2526, 2517, 1907 | 5.4, 5.2, 1.0 |
| `proc4` | 1.383 (1.38 1.43 1.34) | 0.948 (0.89 1.04 0.92) | 0.937 (0.89 1.04 0.89) | 571, 571, 526 | 67.3, 67.2, 53.6 |
| `proc4warm` | 1.003 (1.01 1.02 0.98) | 1.144 (1.10 1.19 1.14) | 1.137 (1.08 1.16 1.17) | 660, 660, 612 | 5.2, 5.2, 2.9 |

| quantity | Linux | Windows |
|---|--:|--:|
| `X(four256) - X(one1024)` | 0.080 | 0.359 |
| `S` | 1.010 | 1.019 |
| `L` | 1.071 | 1.446 |
| `Lw` | 0.888 | 1.135 |
| `Lp` | 0.972 | 1.225 |
| `Lpw` | 0.847 | 1.191 |
| budget / fast, `four256` | 1.005 | 0.881 |
| budget / fast, `one256` | 0.996 | 0.989 |
| budget / fast, `four256warm` | 1.003 | 0.996 |

Diagnostic build: the gate opened once and stayed open in all 114 heaps. Windows, `four256`: the four heaps together held 768, 768, 768 MiB of the 768 MiB budget (machines 1 to 3).
<!-- /table -->

- Machines: Linux 1 and 2 EPYC 9V74, 3 EPYC 7763; Windows 1 EPYC 9V45, 2 EPYC 7763, 3 Xeon Platinum 8573C;
  two cores with two threads each.
- Three machines give no interval. No default changes on this result.
- Raw: `_raw_p678_large_dense_threads.log.gz`; `node scripts/p678_report.mjs` derives the tables
  and the CSV, `--check` compares.
