# P680 — preregistration: how large the `peak-retention` budget must be

Written before the first dispatch (task #632). P678: on Windows four heaps of 256 MiB use up
the process-wide 768 MiB, and 3 GiB removes the loss against mimalloc.

**Judge.** `examples/p675_mt_g1.rs`, `production-fast`, budgets 768 (the default), 1152,
1536 and 3072 MiB, and mimalloc; cells `large_dense 4` (4 × 256 MiB), `large_dense 1`
(1 GiB) and `phase 4`. Four Windows machines and two Linux ones, five rounds, builds in turn.

**Rule.** Per machine the median of five rounds, then the geometric mean over the machines
of a system. The candidate is the smallest budget whose `large_dense 4` time on Windows is at
most 1.02 of that with 3072 MiB. It is put before the owner with its peak in every cell; the
default is not changed on this result alone, because the budget is memory a process may keep.
If 768 qualifies, or no budget below 3072 does, that is the result.
