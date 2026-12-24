# P668 preregistration: the whole `production-fast` against mimalloc

Written 2026-12-24 before any run, task #594. The bundle after the owner's decision of 2026-12-24: `production` +
`small-lane-batch` (with the 128-slot magazine) + `peak-retention` + `dense-large-huge` + `windows-64k-pages` + `class-run-records` +
`large-region` + `windows-large-spans` + `windows-large-64k-pages`. Each part was measured on its own; this series judges them
together.

- **Builds:** head `production-fast` at `11db90d837e7ec9d7f246f7725592ca70cc215ca`; base `production-fast` at
  `0071b5d29119a7f970aeb8cf0f1e05f08d071785`, the bundle before the decision; mimalloc from the same judge. Per-arm judge, entry
  point `sefer_default`, a real global-allocator path per arm.
- **Size:** three dispatches of ten hosts per system, all counted (`docs/perf/p668/linux/prereg.json`,
  `docs/perf/p668/windows/prereg.json`); no further runs, whatever the result.
- **Scenarios:** the seven G1 ones and `large_dense`.
- **Goal, per system.** Met if all three hold:
  1. pooled over all valid jobs, the upper bound of head/mi is at most 1.10 in every scenario;
  2. the same within every CPU class with at least three valid jobs; classes with fewer are listed, not judged;
  3. no memory breach against mimalloc: the median peak of a job above 1.10 of mimalloc and more than 64 MiB above it.
- **If not met:** the failing cells are listed and go to the owner as they are. No cell is dropped, no bound moved.
- **Known before, from earlier series of the parts:** `wild` on EPYC 7763 is about 1.12 of mimalloc on Linux without the
  128-slot magazine and 1.115 on Windows with it, so rule 2 is expected to fail there.
- **Reported without a rule:** head/base in every scenario (what the new parts give together), peak commit on Windows.
- **Activation:** in `large_dense` seven regions on Linux, more than 100 Large reservations with 64 KiB pages on Windows, none
  of either in `wild` and `phase`; magazine exchanges in `wild` below 55,000 in the head.
