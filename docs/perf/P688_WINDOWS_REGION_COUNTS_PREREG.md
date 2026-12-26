# P688 preregistration: page-fault counts of the Large regions on 64-bit Windows

Task #637. Written before any run. Measurement only of an opt-in change (`production-fast`); `production` is not
touched.

## Question

Do the per-heap regions (`large-region`), brought to Windows, remove the page faults that
`P687_LARGE_DENSE_THREADS_RESEARCH.md` (candidate 2) predicts?

## Entry point

`#[global_allocator]` `SeferAlloc` in `examples/p675_mt_g1.rs`, the layer `production-fast` ships at.

## Design

One `windows-latest` machine, `p688/p688_probe.yml`, three repeats, the arms in turn.

| arm | source | build |
|---|---|---|
| `base` | the commit before the trial | `production-fast` |
| `head` | the trial | `production-fast` |
| `mi` | the trial | `--cfg rp2_mimalloc` |

All arms run the judge of the trial.

| cell | `P678_THREAD` | arguments |
|---|--:|---|
| `four256` | 0 | `large_dense 4` |
| `four256t8` | 8 | `large_dense 4` |
| `one256` | 0 | `large_dense 1 256 1250 0` |

Recorded per run: churn faults, all faults (fill, warm, churn, drain), peak resident size, peak commit charge (both
sampled every 2 ms), churn and wall time.

Activation: separate runs of `base` and `head` built with `internals bench-internals alloc-stats` print each heap's
`regions` and `runs_carved`. Every heap of `head` must have both above zero, every heap of `base` no region. Otherwise
the run is invalid.

## Rule

Medians of `head`, churn faults.

1. **Continue** if `four256` is at most 200,000 and `one256` at most 70,000.
2. **Stop** if `four256` is above 250,000.
3. In between, the coordinator decides.

`four256t8`, peak memory, peak commit and the times are reported and decide nothing. The prediction for `four256` is
186,000 to 191,000 (a model, not a measurement).

## Not covered

Time (a later series on many hosts, if the counts pass), sparse programs, the price of `DiscardVirtualMemory`, and
whether 64 KiB pages are in fact large in physical memory.
