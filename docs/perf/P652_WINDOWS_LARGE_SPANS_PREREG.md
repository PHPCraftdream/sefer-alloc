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
