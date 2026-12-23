# P648 retest preregistration: the hot paths without saved registers, on the per-arm judge

Written 2026-12-23 before any run, task #590.

- **Why again:** P648 was a NO-GO because `wild` took 1.0825 on Windows. The judge of that run moved an unchanged
  allocator by up to 11 % when its shared functions changed (`docs/perf/P657_JUDGE_SHIFT_RESULTS.md`), and P648 changes exactly
  the code that is inlined into those functions. The per-arm judge is isolated (`docs/perf/P658_JUDGE_ISOLATION_RESULTS.md`).
- **Builds:** base `be926d11cc1d2850da4149e6ec4bee54681e047a`, head `bb757b669d7a2daeeee8950429348bc696f1fae8`: the same two
  changes, taken from the reverted commit without edits. Both `production-fast`; six hosts per system; the seven G1
  scenarios; entry point `sefer_default`.
- **Rule, as in P648:** Windows: upper bound of head/base in `wild` at most 1.00, every other scenario at most
  1.015. Linux: every scenario at most 1.015. NO-GO: a point above 1.015, or a memory breach. The changes come
  back only if Windows is GO and Linux is GO; an undecided system gets one more run with the same note.
- **Either outcome closes the question:** no third measurement of these two changes.
- **Activation:** no run-time counter exists; the CI dumps cited in `docs/perf/P648_HOT_PATH_RESULTS.md` show no saved
  register on either path for the same source change.
