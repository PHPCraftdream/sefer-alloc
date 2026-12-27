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

## Round two and the one-block refill

Round two (`t692b/{lane,records,both}`, heads are `production` plus the named
features, base `production`, commit
`3da98addb3756818d5536945b2f7e21636098569`) is UNDECIDED in every series. Its
descriptive pooled ratios put the loss on `small-lane-batch` alone: a `realloc`
that moved into a class with an empty magazine refilled the whole class depth.
The allocator now refills one block there.

After that change the series `t697/realloc_x1p25_fast_vs_production`
(`production-fast` against `production`, commit `045575e55`, one run and one
top-up) is **NO-GO**: both CPU classes are above the 1.05 bound, at 1.10 and
1.12. The pooled ratio is 1.09, against 1.12 to 1.20 in the earlier runs (other
hosted machines and commits, so the two are not a paired comparison).
`production-fast` stays faster than mimalloc on this chain (pooled 0.66). The
rest of the loss has no nominated cause.

Entry point of both: the P651 judge's named allocator statics through
`GlobalAlloc`, Linux. Tables: `python -I docs/perf/p651/series_summary.py
docs/perf/T692_REALLOC_X1P25 <series directories>` (add `--check` to verify);
numbers: `T692_REALLOC_X1P25_summary.csv`.

| series | verdict | per CPU class |
|---|---|---|
| `lane` | UNDECIDED | AMD EPYC 7763 64-Core Processor: UNDECIDED<br>AMD EPYC 7763 64-Core Processor: realloc_x1p25: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: UNDECIDED<br>AMD EPYC 9V74 80-Core Processor: realloc_x1p25: 1 anchor-valid jobs, 3 needed |
| `records` | UNDECIDED | AMD EPYC 7763 64-Core Processor: UNDECIDED<br>AMD EPYC 7763 64-Core Processor: realloc_x1p25: 0 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: UNDECIDED<br>AMD EPYC 9V74 80-Core Processor: realloc_x1p25: 2 anchor-valid jobs, 3 needed |
| `both` | UNDECIDED | AMD EPYC 7763 64-Core Processor: UNDECIDED<br>AMD EPYC 7763 64-Core Processor: realloc_x1p25: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: UNDECIDED<br>AMD EPYC 9V74 80-Core Processor: realloc_x1p25: 1 anchor-valid jobs, 3 needed |
| `realloc_x1p25_fast_vs_production` | NO-GO | AMD EPYC 7763 64-Core Processor: NO-GO<br>AMD EPYC 7763 64-Core Processor: realloc_x1p25 head/base point 1.1040 above 1.050<br>AMD EPYC 9V74 80-Core Processor: NO-GO<br>AMD EPYC 9V74 80-Core Processor: realloc_x1p25 head/base point 1.1167 above 1.050 |

| series | scenario | ratio | pooled (descriptive) |
|---|---|---|---|
| `lane` | realloc_x1p25 | head/base | 1.6638 [1.2870; 2.1509] |
| `lane` | realloc_x1p25 | head/mi | 0.9505 [0.5661; 1.5959] |
| `records` | realloc_x1p25 | head/base | 1.0774 [1.0523; 1.1031] |
| `records` | realloc_x1p25 | head/mi | 0.5496 [0.3505; 0.8619] |
| `both` | realloc_x1p25 | head/base | 1.1447 [1.1188; 1.1711] |
| `both` | realloc_x1p25 | head/mi | 0.6149 [0.4061; 0.9310] |
| `realloc_x1p25_fast_vs_production` | realloc_x1p25 | head/base | 1.0869 [1.0693; 1.1047] |
| `realloc_x1p25_fast_vs_production` | realloc_x1p25 | head/mi | 0.6642 [0.5425; 0.8131] |
