# P648 preregistration: do the `alloc` and `free` paths without saved registers stay?

Measurement plan only, written before any run of this decision (2026-12-23, task #590).
Tool and default rules: `docs/perf/P651_PAIR_SLOT_USAGE.md`.

- **Question:** are the two changes faster on Windows, where they were aimed, and
  harmless on Linux? (1) The cold arms of `GlobalAlloc::alloc` are outlined. (2) The
  own-thread free lane compares the segment kind with immediates on x86-64 Windows.
- **Builds:** base `d83f8e21fe3b9593e23bbf7a14448e0a8fdfe423` (main), head
  `674db676f6549fd23f97219bf9dab7519e5fae5f`; both with `production-fast`. The other changes
  between them are opt-in features that are off in both builds.
- **Entry point:** the judge arm `sefer_default`.
- **Scenarios:** the seven of G1. Six hosts per system, at most two dispatches each.
- **Rules:** `docs/perf/p648/windows/prereg.json` and `docs/perf/p648/linux/prereg.json`.
  - Windows: GO if the upper bound of head/base is at most 1.00 in `wild` and at most
    1.015 elsewhere. Linux only guards: at most 1.015 everywhere.
  - The changes stay if Windows is GO and Linux is not NO-GO. They are reverted if
    either system is NO-GO. Undecided after the second dispatch: kept only if no point
    is above 1.00 on Windows, and then no speedup is claimed.
- **Activation evidence** (no run-time counter exists): the CI dumps of the machine code.
  Run 51281012933: `p644_sefer_alloc` has no push and no stack adjustment on the hit path,
  45 to 38 instructions on Windows and 41 to 35 on Linux. Run 51285420027:
  `p644_sefer_free` has no push on Windows any more.
- **Known before this file:** nothing measured. The code dumps only.
