# P672 — does a class switch take fresh segments while the pool holds empty ones?

**Verdict: NO-GO for reusing a pooled segment for another class (item 65); nothing built.**

An empty small segment goes to the heap's pool with its old free lists, so it serves its
old class only; a miss of another class reserves a new 4 MiB segment. The question was how
often that happens while the pool is not empty. `phase` of `g1_wild_judge` is the scenario
that switches classes (8–64 B, 1–16 KiB, 64 KiB–1 MiB in turn).

| scenario | fresh segments | of them with a non-empty pool | most pooled then |
|---|--:|--:|--:|
| `phase`, seed 1 | 69 | 1 | 7 |
| `phase`, seed 2 | 68 | 2 | 7 |
| `wild`, both seeds | 21 | 0 | 0 |
| `growmix` | 289–291 | 0 | 0 |
| `grow64` | 256 | 0 | 0 |

The numbers are the same on Linux and Windows and, for `phase` and `wild`, for `production`
and `production-fast`: they follow from the workload, not from timing. At most 7 segments
(28 MiB) were idle beside a fresh one, twice in a run. The extra page faults and the larger
peak of `phase` on Windows (P668) therefore do not come from here.

- Method: four counters in `reserve_small_segment_impl`, read at exit. Entry point: direct
  `GlobalAlloc` calls on a static `SeferAlloc`, one process per row.
- Source: `04475f768` plus `docs/perf/p672/probe.patch` (measured commit `761b68174`).
- Data: `P672_POOL_FOR_OTHER_CLASS_summary.csv`, raw `_raw_p672_pool_probe.log`, run
  51576821492 of the fork.
