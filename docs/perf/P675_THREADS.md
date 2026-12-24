# P675 — several independent threads, and the memory of idle threads

Measurement only (task #625). Rules: `P675_THREADS_PREREG.md`. Three hosted machines per
system, five rounds each. A cell gives the geometric mean over the machines and, in
brackets, each machine's ratio of medians; below 1 sefer-alloc is faster.

**What it says.**

- `wild` and `phase`: `production-fast` stands to mimalloc with four threads about as it
  does with one. `wild` on Windows stays above 1.10 (1.18), the known gap of task #590.
- `large_dense` does not keep its lead. With four threads doing the same total work,
  `production-fast` falls from 0.73 to 1.15 of mimalloc's time on Windows and from 0.94 to
  1.08 on Linux. mimalloc gains more from the threads (Windows 2.7 to 3.4 times faster,
  `production-fast` 1.7 to 2.1 times). By the registered rule this is a finding to explain:
  `OPEN_ITEMS.md` item 174. The cause is not measured here.
- Idle threads: no build gives memory back in the 5 s; `production` keeps less than
  mimalloc, `production-fast` 0.9 to 1.3 times as much. No cell reaches the bound of twice.

<!-- table -->
| system | workload | threads | `production` / mimalloc, time | `production-fast` / mimalloc, time | peak MiB: `production`, `production-fast`, mimalloc |
|---|---|--:|--:|--:|--:|
| Linux | wild | 1 | 1.271 (1.21 1.17 1.44) | 1.022 (1.01 0.97 1.09) | 209, 211, 755 |
| Linux | wild | 4 | 1.123 (1.06 1.06 1.25) | 0.955 (0.92 0.92 1.04) | 834, 834, 2795 |
| Linux | phase | 1 | 1.142 (1.09 1.06 1.29) | 1.029 (1.00 0.97 1.12) | 401, 401, 865 |
| Linux | phase | 4 | 1.029 (0.96 0.97 1.18) | 0.987 (0.93 0.93 1.12) | 1583, 1583, 3194 |
| Linux | large_dense | 1 | 2.083 (1.85 1.85 2.65) | 0.936 (0.92 0.92 0.97) | 1974, 1591, 1943 |
| Linux | large_dense | 4 | 1.978 (1.82 1.83 2.33) | 1.078 (1.05 1.08 1.10) | 2114, 1799, 1775 |
| Windows | wild | 1 | 1.471 (1.43 1.58 1.41) | 1.166 (1.16 1.22 1.13) | 94, 103, 93 |
| Windows | wild | 4 | 1.404 (1.36 1.48 1.37) | 1.181 (1.20 1.20 1.14) | 383, 620, 374 |
| Windows | phase | 1 | 1.125 (1.12 1.14 1.12) | 1.028 (1.06 1.03 1.00) | 222, 323, 256 |
| Windows | phase | 4 | 1.104 (1.05 1.15 1.12) | 1.024 (1.00 1.05 1.02) | 884, 1307, 1072 |
| Windows | large_dense | 1 | 1.290 (1.35 1.23 1.30) | 0.725 (0.68 0.68 0.82) | 1969, 1829, 1900 |
| Windows | large_dense | 4 | 1.652 (1.67 1.65 1.64) | 1.152 (1.08 1.22 1.16) | 2193, 2061, 1733 |

| system | threads | build | after the frees, MiB | 5 s later, MiB |
|---|--:|---|--:|--:|
| Linux | 1 | `production` | 117 117 117 | 117 117 117 |
| Linux | 1 | `production-fast` | 238 238 238 | 238 238 238 |
| Linux | 1 | mimalloc | 243 243 243 | 243 243 243 |
| Linux | 4 | `production` | 468 468 468 | 468 468 468 |
| Linux | 4 | `production-fast` | 949 949 949 | 949 949 949 |
| Linux | 4 | mimalloc | 849 871 770 | 849 871 771 |
| Linux | 16 | `production` | 1860 1862 1862 | 1860 1862 1862 |
| Linux | 16 | `production-fast` | 3784 3784 3784 | 3784 3784 3784 |
| Linux | 16 | mimalloc | 3088 2908 2992 | 3088 2908 2992 |
| Windows | 1 | `production` | 98 98 98 | 98 98 98 |
| Windows | 1 | `production-fast` | 220 220 220 | 220 220 220 |
| Windows | 1 | mimalloc | 212 212 212 | 212 212 212 |
| Windows | 4 | `production` | 382 382 382 | 382 382 382 |
| Windows | 4 | `production-fast` | 912 912 912 | 912 912 912 |
| Windows | 4 | mimalloc | 819 828 811 | 819 828 811 |
| Windows | 16 | `production` | 1516 1515 1516 | 1515 1515 1516 |
| Windows | 16 | `production-fast` | 2458 2449 2455 | 2457 2449 2455 |
| Windows | 16 | mimalloc | 2725 2496 2396 | 2725 2496 2396 |
<!-- /table -->

- Judge: `examples/p675_mt_g1.rs`, installed as `#[global_allocator]`. It copies the sizes
  and operations of the G1 scenarios, but not the timed region or the counters, so its
  ratios are not comparable with P668 digit by digit.
- Machines: Linux 1 and 2 Xeon Platinum 8573C, 3 EPYC 7763; Windows 1 Xeon Platinum 8370C,
  2 EPYC 9V45, 3 EPYC 7763; four virtual processors each.
- `peak`: the largest resident size in samples every 2 ms. The high peak of mimalloc in
  `wild` and `phase` on Linux was not investigated.
- Three machines give no interval worth a verdict; no default changes on this result.

Commit `870015ab7ae2bb83395357e2fac73d3cc3910b13` (fork tag `measured/p675`), run
51583773873. Raw lines: `_raw_p675_threads.log`; `node scripts/p675_report.mjs` derives the
tables and `P675_THREADS_summary.csv`, `--check` compares.
