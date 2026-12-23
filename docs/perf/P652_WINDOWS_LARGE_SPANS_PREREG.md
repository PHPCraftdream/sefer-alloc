# P652 preregistration: does `windows-large-spans` join `production-fast`?

Measurement plan only, written before any run (2026-12-23, task #591).
Tool and default rules: `docs/perf/P651_PAIR_SLOT_USAGE.md`. Entry point: `sefer_default`.

- **Question:** Large blocks on Windows commit 2.8 (`wild`) and 3.2 (`phase`) times what
  mimalloc commits (P645), because spans are rounded up to 4 MiB. Does the finer rounding
  remove that without a loss of time?
- **Builds:** both at `8daa9468728d6b2c8ae23d8bfa54d9afea70e2ae`; base `production-fast`, head
  `production-fast windows-large-spans`. Six Windows hosts per dispatch, at most two each.
- **Run A**, the seven G1 scenarios (`docs/perf/p652/g1/prereg.json`): upper bound of head/base
  at most 1.015 in each, and no breach of peak working set.
- **Run B**, `vecgrow`, `realloc_x2_cold`, `realloc_x2_warm` (`docs/perf/p652/growth/prereg.json`):
  upper bound at most 1.05. A growing block may be copied once more; that is the known price.
- **Commit rule, read from the medians table of run A:** peak commit of head over base at most
  0.50 in `wild` and in `phase`, and at most 1.00 in the other five.
- **GO** (joins `production-fast`): A and B are GO and the commit rule holds. **NO-GO:** A or B is
  NO-GO, or the commit rule fails. Otherwise the second dispatch, then no adoption.
- **Activation evidence:** the commit medians themselves; nothing else in the head build can
  lower them.
- **Prediction** (replay, not data): commit `wild` 0.36, `phase` 0.31, `large` 0.89 of the base;
  time unchanged; one extra copy of 0.3 to 0.7 ms in a growth chain.

## Second part: the version with four times the room (written 2026-12-23, before its runs)

- **Known before:** the first version's runs (`docs/perf/P652_WINDOWS_LARGE_SPANS_RESULTS.md`): run A GO,
  run B NO-GO by `realloc_x2_cold` (1.0869). The new version changes one constant for that reason.
- **Builds:** both at `5ca7c800bd1e39f49b1fac10fdfd19b782d944cf`; features as above.
- **Rules:** unchanged, every bound above, on new runs (notes `... v2, g1` and `... v2, growth`,
  `docs/perf/p652/g1_v2/`, `docs/perf/p652/growth_v2/`). The first version's runs do not count here.
- **Prediction** (replay): commit `phase` 0.34 and `wild` 0.36 of the base; no growth scenario above 1.02.
- **Last attempt:** if this version is NO-GO too, the rounding is not tuned further on these scenarios.

## Third part: the first version again, on the per-arm judge (written 2026-12-23, before its runs)

- **Why:** all runs above used the judge that moved an unchanged allocator by up to 11 % (`docs/perf/P657_JUDGE_SHIFT_RESULTS.md`).
  The verdict hung on one scenario at 1.0869 against 1.05. The per-arm judge is isolated
  (`docs/perf/P658_JUDGE_ISOLATION_RESULTS.md`). No code of the feature changed: this is not another tuning attempt.
- **Builds:** both at `05f47952de13b1ea355f43aa518ab3a27e7d88ad`; base `production-fast`, head
  `production-fast windows-large-spans`. `production-fast` now holds `windows-64k-pages` and `class-run-records`.
- **Rules:** those of runs A and B and the commit rule, unchanged, on new runs (notes `p652 retest with the per-arm judge, g1` and
  `..., growth`). Earlier runs do not count here.
- **GO:** the feature joins `production-fast`. **NO-GO or undecided after the second dispatch:** it stays
  separate unless the owner makes an exception. No fourth measurement.
