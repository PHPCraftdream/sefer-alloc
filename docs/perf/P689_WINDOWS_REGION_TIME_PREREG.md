# P689 preregistration: time of the Large regions on 64-bit Windows

Task #637. Written before any run of this series. P688 measured counts only and ended between its bounds; the
decision there was to go on. Change: the trial that brings `large-region` to Windows, an opt-in of `production-fast`.
`production` is not touched.

Head `34056bb1459baf80cc5c99f6ca94a23330ffcfb0`, base `87601c3bc6a0b8fda75a7dca13eedbbc42e623e5`, both
`production-fast`. Entry point: `#[global_allocator]` `SeferAlloc` (part A), direct `GlobalAlloc` calls on a static
`SeferAlloc` (part B). Windows only.

## A. Multi-thread probe

`p689/p689_probe.yml`, judge `examples/p675_mt_g1.rs` of the head in every arm, arms `base`, `head`, `mi`. Built
once; 20 hosts run the same files, 21 repeats, the arm order rotated by repeat and host.

| cell | `P678_THREAD` | arguments |
|---|---|---|
| `four256t0` .. `four256t16` | 0, 4, 8, 12, 16 | `large_dense 4` |
| `one256` | 0 | `large_dense 1 256 1250 0` |
| `one1024` | 0 | `large_dense 1` |
| `four256warm` | 0 | `large_dense 4 256 5000 2500` |

Activation: one run per cell and host of `base` and `head` built with `internals bench-internals alloc-stats`. Every
heap of `head` must have carved runs from a region, no heap of `base` may have a region. A host that fails this, lacks
a repeat, is a re-run attempt or ran other binaries than its batch is void. No host is void for its times.

## B. Usual scenarios

`p651_pair.yml`, note `p689 large regions on windows` (`p689/windows/prereg.json`), 10 hosts, the seven G1 scenarios,
`large_dense` and `vecgrow`; anchor and void rules of `P651_PAIR_SLOT_USAGE.md`. A second run only if a scenario has
fewer than 3 anchor-valid hosts.

**The realloc cell is `vecgrow`**: chains grow from 64 KiB to 32 MiB by doubling, every new page written, 8 chains at
once. By reading the code its gate opens in the first chain and the later steps are region runs, which have no spare
capacity, while the base gives a realloc destination twice its size (`windows-large-spans`). Evidence: `runs_carved`
of `large_region.in_force` in the diagnostic records. If it is zero on any host, the realloc question stays open.

By reading, not measured: `large_dense` and `vecgrow` use regions; `grow64`, `grow1k`, `growmix`, `regrow` have no
Large block; `large` writes two bytes of a block and never reallocates, so its gate stays shut; `wild` and `phase`
may open it, because a moving `realloc` writes its new block densely. The records decide.

## Rules

Time is `wall_us` in part A, `ns_per_op` in part B. A host's value is the ratio of the medians of its repeats. Pooled:
geometric mean over hosts, two-sided 95 % t interval over hosts.

1. `large_dense` in four threads: per host the geometric mean over the five streams of `head/mi`. For every CPU class
   with at least 3 hosts and over all hosts the upper bound is at most 1.10. EPYC 7763 and one EPYC 9V class must be
   among the judged classes; otherwise a second batch of 20 (at most two batches, pooled).
2. One heap (`one256` and `one1024`, each): `head/base` upper bound at most 1.02 over all hosts.
3. Every scenario of part B, `vecgrow` included: `head/base` point at most 1.010 over all hosts, upper bound at most
   1.03.
4. Peak resident memory `head/base` at most 1.02 in every cell of A and B (the point). Peak commit is reported as a
   price.
5. All pass: the change goes to `production-fast`. Rule 1 passes and 3 or 4 fails in one cell: the coordinator
   decides with the numbers. Rule 1 fails: compare `head/base`; no landing without a clear gain.

Two cases rule 5 leaves open, fixed here: rule 2 fails, or 3 or 4 fails in more than one cell — the change does not
land as it is.

The warm cell's churn time is reported and decides nothing. The P651 digest's own verdict has the same limits as rule
3; its memory rule is only reported there.

## Reading

```sh
python -B -I -X utf8 docs/perf/p689/p689_derive.py --logs docs/perf/p689/cells --pair docs/perf/p689/windows \
  --csv docs/perf/P689_WINDOWS_REGION_TIME_summary.csv --md docs/perf/P689_WINDOWS_REGION_TIME_DIGEST.md
```

`--check` compares both files with the raw records. `cells/` holds one log per host, `bB-hNN.log`.
