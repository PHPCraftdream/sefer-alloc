# P653 preregistration: two Windows decisions

Measurement plan only, written before any counted run (2026-12-23, task #590).
Tool and default rules: `docs/perf/P651_PAIR_SLOT_USAGE.md`. Entry point: the judge arm
`sefer_default`. Scenarios: the seven of G1. Six Windows hosts per dispatch, at most two
dispatches per decision. The two decisions are independent.

## A. `alloc` without a frame, alone

- **Question:** P648 rejected two changes measured together (`wild` 1.0825). Is the `alloc`
  half useful without the `free` half?
- **Builds:** base `06d21ad0194fe4e0aa6d39b761b819525f09c39e`, head `df378a98e49a95548e705da1b3f8867769562793`,
  both `production-fast`. They differ only in `hot.rs` and `global_alloc.rs`.
- **Rule** (`docs/perf/p653/alloc/prereg.json`): GO if the upper bound of head/base is at most
  1.00 in `wild` and at most 1.015 elsewhere. A GO still needs a Linux guard run before it
  lands. Anything else: not adopted.
- **Activation evidence:** the CI dump of run 51281012933 (no push on the hit path, 45 to 38
  instructions); no run-time counter exists.
- **Reading for P648:** if `wild` shows no loss here, the `free` half caused it.

## B. `windows-64k-pages` in `production-fast`

- **Question:** do 64 KiB pages for ordinary small segments close the `grow64` gap without
  harm elsewhere?
- **Builds:** both at `06d21ad0194fe4e0aa6d39b761b819525f09c39e`; base `production-fast`, head
  `production-fast windows-64k-pages`.
- **Rule** (`docs/perf/p653/pages64k/prereg.json`): GO, and the feature joins
  `production-fast`, if the upper bound of head/base is at most 0.97 in `grow64` and at most
  1.015 elsewhere, with no memory breach (peak working set above 1.10 and by more than 64 MiB).
- **Activation evidence:** fewer page faults in the timed arms of `grow64`, and the reservation
  counter of the diagnostic build if the judge prints it.
- **Known before this file:** an OS-level probe of 4 MiB regions (page touching 43 to 49 %
  cheaper) and P645: `grow64` misses the 1.10 bound on EPYC 9V74 and 9V45.

## C. `windows-64k-pages` from the 33rd small segment on (written 2026-12-23, before its run)

- **Known before:** part B was a NO-GO because small programs paid the memory (`phase` 179.7 to
  262.9 MiB); its gains were `growmix` 0.51, `regrow` 0.53, `grow1k` 0.66, `grow64` 0.85. The first
  128 MiB of small segments of a process now keep 4 KiB pages. The number 33 was chosen from part B's
  medians, not from a run of this version.
- **Builds:** both at `4d1a2f7f1374d94f7b03f34db9d570545c2d54b6`; base `production-fast`, head
  `production-fast windows-64k-pages`, default threshold.
- **Rule:** that of part B, unchanged (`docs/perf/p653/pages64k_v2/prereg.json`): upper bound of head/base
  at most 0.97 in `grow64` and 1.015 elsewhere, no memory breach. GO: the feature joins
  `production-fast`.
- **Activation evidence:** `win64k_reservations` of the diagnostic build above zero in the growth
  scenarios; 0 or few in `wild`, `large` and `phase`.
- **Prediction:** most of the growth gain stays (a quarter of `regrow` and a tenth of `growmix` lie below
  the threshold); `phase` gains less memory than the rule allows.
