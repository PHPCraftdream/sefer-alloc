# `production` against `production-fast`, seeded series (task #659)

Verdict: **UNDECIDED** (both preregistered CPU classes have fewer than 3
anchor-valid jobs). Generated digest:
[T659_PAIRED_SERIES_DIGEST.md](T659_PAIRED_SERIES_DIGEST.md). One run, as
preregistered; it is not repeated.

Entry point: `SeferAlloc` and mimalloc statics called directly through
`GlobalAlloc` in `examples/g1_wild_judge.rs`, not an installed global allocator.

Descriptive only, outside the verdict: `realloc_x1p25` is slower in
`production-fast` in all ten jobs (head/base 1.12 to 1.20), and no job passes
its per-seed control there. `wild` is faster in all ten jobs (0.87 to 0.94),
with half of the jobs failing the control. Two follow-ups: the `realloc_x1p25`
loss, and whether the per-seed control window admits a deterministic holdout.

- Run `52028961575` (fork), base and head `8cfd5940ffcaf01be3c39591166d1b85696178c3`.
- Raw job archives: `docs/perf/t659/`. Check:
  `python docs/perf/p651/p651_tools.py digest --results docs/perf/t659 --check docs/perf/T659_PAIRED_SERIES_DIGEST.md`.
