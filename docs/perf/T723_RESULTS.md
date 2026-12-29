# T723 — short free path for blocks aligned above 16: results (task #723)

`production` code changed: a thread that frees its own small block aligned above 16 takes
the short lane of `free-lane-own-bank` instead of the full chain. Not with `hardened`. The
class comes from the same tables as before, and the lane makes the same checks. Entry point:
`GlobalAlloc` calls on a static `SeferAlloc` (`examples/t723_align_free.rs`), base
`c11aee7f6`, measured code `d65c1abd5020873a80b650ffac1edfaa449792b8`.

## Result

- **Over-aligned small blocks are cheaper at every size tried:** 64 bytes at alignment 64
  take 114 instructions per allocate and free pair instead of 132 in `production` and 123
  instead of 148 in `production-fast`. In time the pair takes 0.938 to 0.948 in `production`
  on Linux, 0.869 to 0.881 on Windows, and 0.846 to 0.891 in `production-fast` (24 of 24
  cells below 1; four hosts per system).
- **Alignments up to 16 keep their 87 and 96 instructions.** In time 21 of 24 cells hold,
  two are open, and one breaks the rule: 256 bytes in `production-fast` on Linux, 1.034,
  limit 1.03. It comes from one host (EPYC 9V45), where the new executable falls into the
  slow mode of P632 in more of its runs than the old one; the old one shows the mode as well,
  and the medians of the other three hosts agree within 1 %. Named here as the preregistration asks.
- **Large blocks take 7 to 25 instructions more** of about 1650 to 2130, at most 1.4 %: they
  pass through the new function on the way to the full chain. Their time was not measured.

By the rule of `T723_PREREG.md` (no small block needs more instructions, every
over-aligned case is faster) the change goes into the existing builds without a feature of
its own.

The gap to alignment 16 is not closed: 27 of the 45 instructions remain in `production` and
27 of 52 in `production-fast`. A short class lookup on the allocation side as well was tried:
it saved 3 more there and cost every ordinary allocation one instruction, so it was dropped.

## Instructions per allocate and free pair, before → after

Callgrind, difference of 40000 and 20000 pairs, fork run 52539412998, the same code.

| size | align | production | production-fast | production-max |
|---:|---:|---|---|---|
| 8 | 8 | 87 → 87 | 96 → 96 | 96 → 96 |
| 1048576 | 8 | 1712 → 1719 | 1762 → 1769 | 1760 → 1767 |
| 48 | 16 | 87 → 87 | 96 → 96 | 96 → 96 |
| 64 | 16 | 87 → 87 | 96 → 96 | 96 → 96 |
| 1000 | 16 | 87 → 87 | 96 → 96 | 96 → 96 |
| 4096 | 16 | 87 → 87 | 96 → 96 | 96 → 96 |
| 20000 | 16 | 87 → 87 | 96 → 96 | 96 → 96 |
| 250000 | 16 | 87 → 87 | 96 → 96 | 96 → 96 |
| 300000 | 16 | 1712 → 1719 | 1762 → 1769 | 1760 → 1767 |
| 8000000 | 16 | 1652 → 1659 | 1702 → 1709 | 1700 → 1707 |
| 32 | 32 | 132 → 114 | 148 → 123 | 148 → 123 |
| 48 | 32 | 154 → 125 | 170 → 134 | 170 → 134 |
| 100 | 32 | 176 → 150 | 192 → 159 | 192 → 159 |
| 8 | 64 | 132 → 114 | 148 → 123 | 148 → 123 |
| 64 | 64 | 132 → 114 | 148 → 123 | 148 → 123 |
| 80 | 64 | 176 → 150 | 192 → 159 | 192 → 159 |
| 20000 | 64 | 132 → 114 | 148 → 123 | 148 → 123 |
| 24576 | 64 | 176 → 159 | 192 → 168 | 192 → 168 |
| 32768 | 64 | 154 → 139 | 170 → 148 | 170 → 148 |
| 100000 | 64 | 221 → 199 | 237 → 208 | 237 → 208 |
| 300000 | 64 | 1716 → 1730 | 1766 → 1780 | 1764 → 1778 |
| 200000 | 128 | 1790 → 1815 | 1839 → 1864 | 1837 → 1862 |
| 300 | 256 | 154 → 125 | 170 → 134 | 170 → 134 |
| 600 | 512 | 154 → 125 | 170 → 134 | 170 → 134 |
| 1500 | 1024 | 154 → 125 | 170 → 134 | 170 → 134 |
| 4096 | 4096 | 132 → 114 | 148 → 123 | 148 → 123 |
| 30000 | 4096 | 2054 → 2079 | 2103 → 2128 | 2101 → 2126 |
| 3000000 | 4096 | 1716 → 1730 | 1766 → 1780 | 1764 → 1778 |

## Time

Fork run 52540176077, attempt 1. 48 cells: HOLDS 45, BROKEN 1, OPEN 2.

| build | system | case | alignment | hosts | new / old | old, ns | new, ns | result |
|---|---|---|---|---:|---:|---:|---:|---|
| production | linux | 1024_a64_live64 | larger | 4 of 4 | 0.945 | 4.85 | 4.82 | HOLDS |
| production | linux | 1024_a64_live64 | 16 | 4 of 4 | 1.000 | 4.20 | 4.19 | HOLDS |
| production | linux | 256_a256_live64 | larger | 4 of 4 | 0.943 | 4.85 | 4.81 | HOLDS |
| production | linux | 256_a256_live64 | 16 | 4 of 4 | 1.001 | 4.19 | 4.19 | HOLDS |
| production | linux | 4096_a4096_live1 | larger | 4 of 4 | 0.948 | 4.79 | 4.76 | HOLDS |
| production | linux | 4096_a4096_live1 | 16 | 4 of 4 | 1.001 | 4.17 | 4.19 | HOLDS |
| production | linux | 4096_a4096_live64 | larger | 4 of 4 | 0.938 | 4.87 | 4.83 | HOLDS |
| production | linux | 4096_a4096_live64 | 16 | 4 of 4 | 1.000 | 5.13 | 5.16 | HOLDS |
| production | linux | 64_a64_live1 | larger | 4 of 4 | 0.945 | 4.81 | 4.75 | HOLDS |
| production | linux | 64_a64_live1 | 16 | 4 of 4 | 0.998 | 4.19 | 4.18 | HOLDS |
| production | linux | 64_a64_live64 | larger | 4 of 4 | 0.944 | 4.85 | 4.81 | HOLDS |
| production | linux | 64_a64_live64 | 16 | 4 of 4 | 1.001 | 4.19 | 4.19 | HOLDS |
| production | windows | 1024_a64_live64 | larger | 4 of 4 | 0.871 | 8.39 | 7.27 | HOLDS |
| production | windows | 1024_a64_live64 | 16 | 3 of 4 | 1.000 | 5.77 | 5.67 | HOLDS |
| production | windows | 256_a256_live64 | larger | 4 of 4 | 0.869 | 8.38 | 7.24 | HOLDS |
| production | windows | 256_a256_live64 | 16 | 4 of 4 | 1.011 | 5.50 | 5.59 | HOLDS |
| production | windows | 4096_a4096_live1 | larger | 4 of 4 | 0.872 | 8.37 | 7.30 | HOLDS |
| production | windows | 4096_a4096_live1 | 16 | 4 of 4 | 1.003 | 5.54 | 5.60 | HOLDS |
| production | windows | 4096_a4096_live64 | larger | 4 of 4 | 0.881 | 8.60 | 7.54 | HOLDS |
| production | windows | 4096_a4096_live64 | 16 | 1 of 4 | - | 8.13 | 8.82 | OPEN |
| production | windows | 64_a64_live1 | larger | 4 of 4 | 0.873 | 8.40 | 7.33 | HOLDS |
| production | windows | 64_a64_live1 | 16 | 4 of 4 | 1.008 | 5.56 | 5.63 | HOLDS |
| production | windows | 64_a64_live64 | larger | 4 of 4 | 0.870 | 8.37 | 7.25 | HOLDS |
| production | windows | 64_a64_live64 | 16 | 4 of 4 | 1.011 | 5.49 | 5.61 | HOLDS |
| production-fast | linux | 1024_a64_live64 | larger | 4 of 4 | 0.887 | 5.53 | 5.11 | HOLDS |
| production-fast | linux | 1024_a64_live64 | 16 | 3 of 4 | 1.004 | 4.33 | 4.38 | HOLDS |
| production-fast | linux | 256_a256_live64 | larger | 4 of 4 | 0.855 | 5.53 | 4.75 | HOLDS |
| production-fast | linux | 256_a256_live64 | 16 | 4 of 4 | 1.034 | 4.29 | 4.61 | BROKEN |
| production-fast | linux | 4096_a4096_live1 | larger | 4 of 4 | 0.849 | 5.38 | 4.63 | HOLDS |
| production-fast | linux | 4096_a4096_live1 | 16 | 4 of 4 | 1.002 | 4.23 | 4.26 | HOLDS |
| production-fast | linux | 4096_a4096_live64 | larger | 4 of 4 | 0.856 | 5.49 | 4.79 | HOLDS |
| production-fast | linux | 4096_a4096_live64 | 16 | 4 of 4 | 0.996 | 4.52 | 4.52 | HOLDS |
| production-fast | linux | 64_a64_live1 | larger | 4 of 4 | 0.846 | 5.36 | 4.61 | HOLDS |
| production-fast | linux | 64_a64_live1 | 16 | 4 of 4 | 0.999 | 4.25 | 4.25 | HOLDS |
| production-fast | linux | 64_a64_live64 | larger | 4 of 4 | 0.881 | 5.51 | 5.05 | HOLDS |
| production-fast | linux | 64_a64_live64 | 16 | 4 of 4 | 1.016 | 4.30 | 4.45 | HOLDS |
| production-fast | windows | 1024_a64_live64 | larger | 4 of 4 | 0.891 | 8.70 | 7.86 | HOLDS |
| production-fast | windows | 1024_a64_live64 | 16 | 4 of 4 | 0.997 | 6.17 | 6.19 | HOLDS |
| production-fast | windows | 256_a256_live64 | larger | 4 of 4 | 0.880 | 8.69 | 7.68 | HOLDS |
| production-fast | windows | 256_a256_live64 | 16 | 4 of 4 | 0.991 | 5.80 | 5.77 | HOLDS |
| production-fast | windows | 4096_a4096_live1 | larger | 4 of 4 | 0.882 | 8.69 | 7.72 | HOLDS |
| production-fast | windows | 4096_a4096_live1 | 16 | 4 of 4 | 0.995 | 5.80 | 5.78 | HOLDS |
| production-fast | windows | 4096_a4096_live64 | larger | 4 of 4 | 0.870 | 9.61 | 8.27 | HOLDS |
| production-fast | windows | 4096_a4096_live64 | 16 | 1 of 4 | - | 7.88 | 7.93 | OPEN |
| production-fast | windows | 64_a64_live1 | larger | 4 of 4 | 0.882 | 8.71 | 7.73 | HOLDS |
| production-fast | windows | 64_a64_live1 | 16 | 4 of 4 | 0.994 | 5.80 | 5.77 | HOLDS |
| production-fast | windows | 64_a64_live64 | larger | 4 of 4 | 0.879 | 8.72 | 7.68 | HOLDS |
| production-fast | windows | 64_a64_live64 | 16 | 4 of 4 | 0.991 | 5.80 | 5.76 | HOLDS |

Reproduce: `python -I scripts/t723_derive.py docs/perf/t723 --check docs/perf/T723_RESULTS.md`.
Data: `docs/perf/t723/ir.csv`, `docs/perf/t723/*.jsonl.gz` (one median per run and case), hashes
of the full lines and processors in `docs/perf/t723/time-raw.txt`, numbers in
`T723_summary.csv`. `docs/perf/t723/table.txt` is the first measurement, before the change.
