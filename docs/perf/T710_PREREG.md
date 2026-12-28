# T710 — `realloc_x1p25` on the corrected pair slot: preregistration

Task #705, written before the runs and after seeing T692, T701 and T707. Those
series read `production-fast` at 1.09 and `large-realloc-growth-room` at 1.07 of
`production` on `realloc_x1p25`. They ran under a launch order that started
`head` after mimalloc about twice as often as `base`, with one executable shared
by three arms (`P651_PAIR_SLOT_USAGE.md`). This study repeats the question under
the corrected slot. Linux, base `production`, scenarios `realloc_x1p25` (judged)
and `aligned_128` (descriptive, the scenario with the largest known false gap).

| series | head |
|---|---|
| `t710/null` | `production`, the same commit and features |
| `t710/fast` | `production-fast` |
| `t710/room` | `production large-realloc-growth-room` |

Rule: `head/base` on `realloc_x1p25` at most 1.05 on EPYC 7763 and on EPYC 9V74,
each class from its own jobs; one run and one top-up per series.

Reading. The null series comes first: if its pooled `head/base` is outside
[0.98, 1.02], the slot is still biased and the other two decide nothing.
Otherwise GO of `fast` closes card 307, GO of `room` removes the `x1p25` cost
from card 314, and a NO-GO keeps that card open with a gap that is real.
