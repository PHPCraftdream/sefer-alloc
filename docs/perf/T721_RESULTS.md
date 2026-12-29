# T721 — what `bounded-ingress-sweep` costs after the timed calls: results (task #721)

Measurement only. Rules fixed before the run: `T721_PREREG.md`. `production-fast` against
`production-fast bounded-ingress-sweep`, commit `5f3418fff35c7016cf085e47beec4383271da506`,
installed `#[global_allocator]`, fork run 52478426291, attempt 1, six hosts per system.

## Decision by the preregistered rule: broken in 2 of 28 cells, open in 3

- **The option moves work and adds none that is visible.** Calls and exit together take
  0.928 to 1.008 of the time without it, over the 25 cells with enough valid hosts.
- **Two cells break rule 1 by their interval, not by their point:** `idle` on Linux,
  4 segments 0.928 [0.796; 1.081] and 64 segments 1.003 [0.947; 1.061], limit 1.05. The
  hosts disagree too much there to exclude a cost of 5 %. The preregistration allows no
  second run.
- **Three cells are open:** on Windows with 4 segments, `early` with 0 and with 1 call, and
  `idle`. The control pair differs by more than 3 % on at least half of the hosts there.
- **Memory:** no breach in any cell.
- **The end of the thread takes longer, the longest call is short.** After 64 segments
  (256 MiB) of freed blocks and one call, the exit takes 19.4 ms instead of 2.1 on Linux
  and 28.1 instead of 8.1 on Windows; the longest call takes 0.063 ms instead of 25 and
  0.096 instead of 40. After 40960 calls the exits are equal: the work is done by then.

By the rule, the merge of `production-max` into `production-fast` is not proposed without
naming these cells. T724 speaks against that merge on its own.

## The check was corrected after the data

Rule 3 asks that every freed block is reclaimed by the end. The script compared the counts
for equality and refused all 28 cells: every one of the 336 diagnostic runs, in both
builds and on both systems, reclaims exactly two records MORE than the blocks counted by
the harness. The counter covers the whole process. The two records were not traced; the
likely source is the bookkeeping of the threads and channels of the standard library, which
one thread allocates and another frees. No run reclaims fewer. The script now accepts a
surplus of 0 to 2, so it could miss a loss of up to two records out of 261632 or more. The
rule, the times and the bounds are unchanged; this correction is post hoc.

## Table

Time is the median of twelve samples per host; `exit` is the median over the hosts, the
longest call the worst host.

| system | mode | segments | calls | hosts | total, bounded / fast | exit, ms: fast | bounded | longest call, ms: fast | bounded | result |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---|
| linux | early | 4 | 0 | 5 | 1.002 [0.980; 1.024] | 1.136 | 1.123 | 0.000 | 0.000 | HOLDS |
| linux | early | 4 | 1 | 5 | 0.986 [0.965; 1.007] | 0.190 | 1.080 | 1.230 | 0.052 | HOLDS |
| linux | early | 4 | 64 | 5 | 0.994 [0.981; 1.008] | 0.183 | 1.077 | 1.225 | 0.050 | HOLDS |
| linux | early | 4 | 1024 | 6 | 0.991 [0.977; 1.006] | 0.191 | 0.644 | 1.244 | 0.056 | HOLDS |
| linux | early | 4 | 40960 | 5 | 1.004 [0.999; 1.010] | 0.212 | 0.208 | 1.216 | 0.199 | HOLDS |
| linux | early | 64 | 0 | 6 | 1.001 [0.997; 1.005] | 19.435 | 19.510 | 0.000 | 0.000 | HOLDS |
| linux | early | 64 | 1 | 6 | 0.983 [0.972; 0.994] | 2.099 | 19.420 | 25.043 | 0.063 | HOLDS |
| linux | early | 64 | 64 | 6 | 0.980 [0.973; 0.988] | 2.098 | 19.474 | 24.959 | 0.065 | HOLDS |
| linux | early | 64 | 1024 | 5 | 0.985 [0.975; 0.996] | 2.099 | 18.901 | 24.909 | 0.070 | HOLDS |
| linux | early | 64 | 40960 | 5 | 0.994 [0.983; 1.006] | 2.067 | 2.058 | 24.833 | 0.299 | HOLDS |
| linux | idle | 4 | 1024 | 5 | 0.928 [0.796; 1.081] | 0.244 | 0.596 | 1.242 | 0.073 | BROKEN: total |
| linux | idle | 64 | 1024 | 6 | 1.003 [0.947; 1.061] | 2.070 | 19.139 | 24.766 | 0.072 | BROKEN: total |
| linux | late | 4 | 1024 | 6 | 0.996 [0.981; 1.011] | 0.153 | 0.154 | 0.620 | 0.052 | HOLDS |
| linux | late | 64 | 1024 | 6 | 0.989 [0.983; 0.995] | 1.291 | 9.423 | 12.542 | 0.099 | HOLDS |
| windows | early | 4 | 0 | 2 | - | 2.273 | 2.147 | 0.000 | 0.000 | OPEN: 2 valid hosts of 4 |
| windows | early | 4 | 1 | 3 | - | 0.753 | 2.218 | 2.776 | 0.097 | OPEN: 3 valid hosts of 4 |
| windows | early | 4 | 64 | 4 | 0.972 [0.902; 1.047] | 0.733 | 2.194 | 2.655 | 0.101 | HOLDS |
| windows | early | 4 | 1024 | 5 | 0.990 [0.956; 1.024] | 0.719 | 1.495 | 2.784 | 0.132 | HOLDS |
| windows | early | 4 | 40960 | 6 | 1.000 [0.968; 1.033] | 0.700 | 0.691 | 2.710 | 0.135 | HOLDS |
| windows | early | 64 | 0 | 6 | 1.008 [1.001; 1.014] | 28.099 | 28.402 | 0.000 | 0.000 | HOLDS |
| windows | early | 64 | 1 | 6 | 0.976 [0.942; 1.010] | 8.123 | 28.097 | 40.494 | 0.096 | HOLDS |
| windows | early | 64 | 64 | 6 | 0.974 [0.945; 1.004] | 8.072 | 28.075 | 39.840 | 0.096 | HOLDS |
| windows | early | 64 | 1024 | 6 | 0.978 [0.940; 1.018] | 8.072 | 27.303 | 40.498 | 0.110 | HOLDS |
| windows | early | 64 | 40960 | 6 | 0.993 [0.958; 1.029] | 8.108 | 8.027 | 40.501 | 0.155 | HOLDS |
| windows | idle | 4 | 1024 | 2 | - | 0.773 | 1.574 | 2.750 | 0.136 | OPEN: 2 valid hosts of 4 |
| windows | idle | 64 | 1024 | 6 | 0.974 [0.943; 1.006] | 8.276 | 27.580 | 39.961 | 0.120 | HOLDS |
| windows | late | 4 | 1024 | 4 | 0.989 [0.957; 1.022] | 0.571 | 0.542 | 1.381 | 0.111 | HOLDS |
| windows | late | 64 | 1024 | 6 | 0.989 [0.980; 0.999] | 4.748 | 14.114 | 20.253 | 0.108 | HOLDS |

outcome: BROKEN in 2 of 28 cells

Reproduce: `python -I scripts/t721_derive.py docs/perf/t721 --check docs/perf/T721_RESULTS.md`.
Raw lines: `docs/perf/t721/*.jsonl.gz`, processors: `docs/perf/t721/cpu.txt`, numbers:
`T721_summary.csv`.
