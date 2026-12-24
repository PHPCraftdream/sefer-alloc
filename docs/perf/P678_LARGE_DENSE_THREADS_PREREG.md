# P678 — preregistration: why `large_dense` loses its lead in four threads

Written before the first dispatch (task #632, `OPEN_ITEMS.md` item 174). Measurement only; no
default changes on its result.

## Question

P675: with the same total work, `production-fast` / mimalloc wall time goes from 0.725 (1 thread)
to 1.152 (4 threads) on Windows and from 0.936 to 1.078 on Linux. Which of these causes it: the
size of each heap, a cost each new heap pays before its steady state, something the heaps of one
process share, the OS calls of the steady state, or only running four threads at once?

## Judge and builds

`examples/p675_mt_g1.rs`, mode `large_dense <threads> [<MiB per thread> <ops> <warm ops>]`.
The threads pass four phases together: fill, warm (untimed replacements), churn (measured
replacements), drain. Each phase reports wall time, user and kernel CPU time and page faults of
the process (`[us, user_ms, kernel_ms, faults]`).

- `production`, `production-fast`, `mi` (`--cfg rp2_mimalloc`).
- `budget`: `production-fast` with `--cfg p675_budget`, `peak-retention` budget 3 GiB instead
  of 768 MiB.
- `diag`: `production-fast internals bench-internals alloc-stats`. Gate, region and share
  counters per thread after churn; cache hits and OS calls of the process. Its times are not used.

## Cells

| cell | processes | threads | MiB per thread | warm ops | churn ops per thread |
|---|--:|--:|--:|--:|--:|
| `one1024` (P675, 1 thread) | 1 | 1 | 1024 | 0 | 5000 |
| `four256` (P675, 4 threads) | 1 | 4 | 256 | 0 | 1250 |
| `one256` | 1 | 1 | 256 | 0 | 1250 |
| `one256warm` | 1 | 1 | 256 | 2500 | 5000 |
| `four256warm` | 1 | 4 | 256 | 2500 | 5000 |
| `proc4` | 4 | 1 | 256 | 0 | 1250 |
| `proc4warm` | 4 | 1 | 256 | 2500 | 5000 |

`proc4*`: four processes started at one instant (`P678_START_MS`), each with its own seed
(`P678_THREAD` 0..3): the same per-thread work as `four256*`, with no shared address space,
budget or route directory. The largest cell holds 1 GiB live; all fit a 16 GiB runner.

Linux and Windows, three machines each, five rounds, builds and cells in turn; `diag` once per
cell and machine.

## Quantities

Per cell, build and machine the median of five rounds (`proc4*`: first the mean of the four
processes of a round); then the geometric mean of the three machines. `W` = `wall_us`, `C` =
`churn` wall time. For a build `b`, `X_b(cell) = value_b(cell) / value_mi(cell)`, on `W` for cold
cells and on `C` for warm cells.

- `L` (cold loss) = `X(four256) / X(one256)` for `production-fast`.
- `Lw` (warm loss) = `X(four256warm) / X(one256warm)`.
- `Lp`, `Lpw` = the same with `proc4`, `proc4warm` in place of `four256`, `four256warm`.
- `S` (size) = `X(one256) / X(one1024)`.

Each rule is applied to Linux and to Windows separately. A system is judged only if
`X(four256) - X(one1024) > 0.05` there, as in P675; otherwise "not reproduced".

## Arithmetic before the run

Sizes are log-uniform from 64 KiB to 32 MiB: mean 5.1 MiB, 7 in 9 below the 8 MiB under which a
block is judged by the gate. A heap of 256 MiB holds about 50 blocks and does 1300 Large
allocations in P675; one of 1 GiB about 200 and 5200. The gate opens after two dense judged
blocks, about the fourth Large allocation: 0.3 % of a small heap's allocations. Regions keep
256 MiB of free memory per heap without any share, the size of the whole small heap, so no
`share_refused` is expected.

## Hypotheses, fixed before any data

| | hypothesis | confirmed if | rejected if |
|---|---|---|---|
| H1 | the gate stays shut, or closes again | some `diag` thread has `gate_eligible` and not (`gate_opened` = 1, `gate_closed` = 0) | every thread has that; its cost before opening is then 0.3 % by the arithmetic above |
| H2 | a smaller heap is worse by itself | `S` >= 1.07 | `S` <= 1.03 |
| H3 | each new heap pays a warm-up (cache filling, slot learning, first faults) | `L` >= 1.07 and `Lw` <= 1.03 | `L` >= 1.07 and `Lw - 1` >= 2/3 of `L - 1` |
| H4 | the heaps share something of the process (budget, route directory, kernel memory-map lock) | `Lw` >= 1.07 and `Lpw` <= 1.03 | `Lw` >= 1.07 and `Lpw - 1` >= 2/3 of `Lw - 1` (then the loss comes with running four at once, whatever they share) |
| H5 | the retention budget | `budget` / `production-fast` <= 0.95 on `four256` or `four256warm`, and not on the matching `one256` cell | between 0.97 and 1.03 on both |
| H6 | kernel lock or OS calls in the steady state | churn `kernel_ms` per replacement of `production-fast` in `four256warm` >= 1.5 times `one256warm`, and >= 20 % of its user + kernel time | `kernel_ms` < 10 % of user + kernel in `four256warm` churn |
| H7 | four heaps recycle memory worse: more fresh pages per replacement | churn faults per replacement of `production-fast` rise by >= 1.2 times from `one256warm` to `four256warm` and by < 1.1 times for mimalloc | they rise by < 1.1 times |

A value between the two bounds is "undecided"; `L` or `Lw` below 1.07 leaves H3 and H4
"nothing to explain". `peak_mib`, cache hits and `share_refused` are reported for every cell and
read with H5 and H7, without a rule of their own. `production` is reported, without a rule.

## Limits

Three machines give no interval. Four virtual processors may be two cores. CPU times have a step
of 10 ms (Linux) or 15.6 ms (Windows): for H6 the warm cells, four times longer, are used.
Separate warm processes start churn only roughly together; `churn_at_ms` shows the overlap.

## Run

Workflow `p678/p678_probe.yml`: copy to `.github/workflows/` and push the branch `probe-p678`.
