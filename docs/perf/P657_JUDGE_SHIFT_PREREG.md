# P657 preregistration: does the judge program move the result?

Written 2026-12-23 before any run, task #590. Reasoning: `docs/perf/P657_WINDOWS_WILD_RESEARCH.md`, sections 3.1 and 7 (A).

- **Question:** the allocator sources of two commits are identical (`git diff` over `src`, `crates` and
  `Cargo.lock` is empty); the judge of the later one has more arms in its shared allocation functions.
  Does Sefer's time differ between the two binaries?
- **Builds:** base `3568e3d03f10be27bfff5e0317aa897754344c9f` (P645), head
  `d83f8e21fe3b9593e23bbf7a14448e0a8fdfe423` (P648 base), both `production-fast`. Six Windows hosts, scenarios
  `wild phase grow64`, note as in `docs/perf/p657/judge/prereg.json`, entry point `sefer_default`.
- **This is no promotion decision.** The GO / NO-GO line of the generated digest is not used.
- **Rule:** head/base must be 1.00 if the judge does not matter.
  - *Refuted:* the point of `wild` and of `phase` lies within 0.99 to 1.01 in every CPU class.
  - *Confirmed:* in `wild` or `phase` the pooled 95 % interval excludes 1.00 and the point is outside
    0.99 to 1.01, or the same holds in every job of one CPU class with at least two jobs.
  - Otherwise undecided; one more run with the same note.
  - The draw must contain an EPYC 7763 or a Xeon 8573C; without one, one more run.
- **Known before:** ratios to mimalloc of `wild` shifted by 1.05 on EPYC 7763 and 1.02 on Xeon 8573C between
  the two series. Part of that shift may come from mimalloc's side, which this run does not show.
- **If confirmed:** the judge gets one function per allocator, and the standing against mimalloc is measured
  again before any further change is judged by it.
