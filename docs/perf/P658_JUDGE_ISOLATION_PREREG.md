# P658 preregistration: is the new judge isolated from its other arms?

Written 2026-12-23 before any run, task #593. The judge: `docs/perf/P658_JUDGE_PER_ARM.md`; the problem it
answers: `docs/perf/P657_JUDGE_SHIFT_RESULTS.md` (the old judge moved the unchanged allocator by 4 to 11 %).

- **Builds:** base `37b4b23370d6727629ccd335f4bd69b6513879b2`, head `ed7b7820445a8983ac02b58b42ffe2c57cc256f4`,
  which only compiles in four dummy arms, each as its own type and as branches of the shared `match`. Both
  `production-fast`; entry point `sefer_default`, record field `dispatch` = `per_arm`.
- **Hosts and scenarios:** six Linux and six Windows hosts; the seven G1 scenarios and `large_dense`. Notes as in
  `docs/perf/p658/isolation_linux/prereg.json` and `docs/perf/p658/isolation_windows/prereg.json`. The GO / NO-GO line of the
  generated digest is not used.
- **Rule, per system:** the judge is *isolated* if head/base, pooled over the hosts, has its point within 0.99
  to 1.01 in all eight scenarios. It is *not isolated* if in any scenario the point is outside 0.98 to 1.02
  with an interval that excludes 1.00. Otherwise one more run with the same note, then the same rule; still in
  between: usable with a stated error of the largest deviation seen.
- **Not shown by this run:** whether `mi` is isolated; the tool runs it from the base binary only. Its functions
  are built the same way.
- **Second use, reported without a rule:** `base/mi` of these runs is the first standing of `production-fast`
  (with 64 KiB pages on Windows and the density gate on Linux, without `class-run-records` and
  `large-region`) against mimalloc with the new judge. A verdict on the goal needs its own series.
