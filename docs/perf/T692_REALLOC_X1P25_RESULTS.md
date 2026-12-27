# Which `production-fast` extra slows `realloc_x1p25`, round one (task #692)

Plan: [T692_REALLOC_X1P25_PREREG.md](T692_REALLOC_X1P25_PREREG.md). All four
verdicts are **UNDECIDED**: no preregistered CPU class reached 3 anchor-valid
jobs. **Nothing is nominated.**

Entry point: `SeferAlloc` and mimalloc statics called directly through
`GlobalAlloc` in `examples/g1_wild_judge.rs`, not an installed global allocator.

Descriptive only (ten jobs per series, outside the verdict), head against
`production` on the same commit:

| head | range of job ratios | digest |
|---|---|---|
| `production-fast` | 1.14 to 1.20 | [full](t692/full/digest.md) |
| without `small-lane-batch` | 1.01 to 1.11 | [digest](t692/no_small_lane_batch/digest.md) |
| without `peak-retention` and `large-region` | 1.08 to 1.20 | [digest](t692/no_peak_retention/digest.md) |
| without `class-run-records` | 1.53 to 2.15 | [digest](t692/no_class_run_records/digest.md) |

Reading for the next round, not a verdict: `small-lane-batch` looks like part of
the loss, and `class-run-records` looks like it offsets a much larger one.

Runs `52036946344`, `52036950485`, `52036954443`, `52036959267` (fork), commit
`3da98addb3756818d5536945b2f7e21636098569`. Raw job archives are beside each
digest; check with `p651_tools.py digest --results <dir> --check <dir>/digest.md`.

## Round two (preregistered before any dispatch)

Same slot, seed `1`, Linux, base `production`, `hosts=20` (ten jobs did not fill
a CPU class). Heads: `production` plus `small-lane-batch`, plus
`class-run-records`, and plus both. One directory each under `docs/perf/t692b/`.
Reading: a series with NO-GO shows that its features alone slow the chain in
that class; GO for both features together with the round-one loss points at
another extra.

Amendment before any dispatch: `hosts=10`, not 20 (the slot allows at most 10).
Base and head are the round-one commit `3da98addb3756818d5536945b2f7e21636098569`.
