# P690 preregistration: `large_dense` in four threads on Linux, as it is

`OPEN_ITEMS.md` item 174. Written before any run of this series. Measurement only: no product change, so there is no
head/base pair.

## Question

Is `production-fast` on Linux within 1.10 of mimalloc in `large_dense` with 4 threads? P675, P678 and P680 gave
1.065 to 1.088 on few machines.

## Design

Commit `3050d0f872f437d746850734fc39f55bdbd471eb` (upstream `main`). Entry point: `#[global_allocator]` in
`examples/p675_mt_g1.rs`. Arms `fast` (`production-fast`) and `mi` (`--cfg rp2_mimalloc`). `p690/p690_probe.yml`:
built once, 20 `ubuntu-latest` hosts run the same files, 21 repeats, the two arms in turn, the first one alternating
by repeat and host. THP mode and CPU are printed.

| cell | `P678_THREAD` | arguments |
|---|---|---|
| `four256t0` .. `four256t16` | 0, 4, 8, 12, 16 | `large_dense 4` |
| `one256` | 0 | `large_dense 1 256 1250 0` |
| `one1024` | 0 | `large_dense 1` |
| `four256warm` | 0 | `large_dense 4 256 5000 2500` |

Activation: one run per cell and host of a `production-fast internals bench-internals alloc-stats` build. Every heap
must have a region and have carved runs from it. A host that fails this, lacks a repeat, is a re-run attempt or ran
other binaries than its batch is void and listed with its CPU and THP mode. No host is void for its times.

## Rule

A host's value is the geometric mean over the five streams of the ratio of median `wall_us`, `fast` over `mi`.
Pooled: geometric mean over hosts, two-sided 95 % t interval over hosts.

1. For every CPU class with at least 3 valid hosts and over all hosts, an upper bound at most 1.10 closes the Linux
   part of item 174.
2. Above it anywhere, that class is named and the item stays open.
3. At most two batches, pooled. The second one only if the first has no CPU class with 3 valid hosts; never because
   of a time.

A class with fewer than 3 hosts is reported and not judged. The other cells, the warm cell's churn time and peak
resident memory are reported and decide nothing.

## Reading

```sh
python -B -I -X utf8 docs/perf/p690/p690_derive.py --logs docs/perf/p690/cells \
  --csv docs/perf/P690_LARGE_DENSE_LINUX_summary.csv --md docs/perf/P690_LARGE_DENSE_LINUX_DIGEST.md
```

`--check` compares both files with the raw logs. `cells/` holds one log per host, `bB-hNN.log`.
