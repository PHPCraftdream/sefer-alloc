# P663 preregistration: does `windows-large-64k-pages` join `production-fast`?

Written 2026-12-23 before any run, task #595. Design `docs/perf/P663_WINDOWS_LARGE_64K_DESIGN.md`; why it was built
`docs/perf/P659_PROBE_RESULTS.md`.

- **Builds:** all at `a8822abfe9c2446b334fd2948cb23740fe875885`; per-arm judge, entry point `sefer_default`; eight scenarios
  (`large_dense` and the seven G1 ones); six Windows hosts per dispatch.
- **Decision run** (`docs/perf/p663/alone/prereg.json`): base `production-fast`, head the same plus `windows-large-64k-pages`.
- **Second run** (`docs/perf/p663/with_spans/prereg.json`): both sides also with `windows-large-spans`. It decides only if the owner puts
  `windows-large-spans` into `production-fast`; then this one is the verdict and the first is reported.
- **GO** needs all of: `large_dense` head/mi with an upper bound of at most 1.00; the seven G1 scenarios with an
  upper bound of head/base of at most 1.015; no memory breach over base; median peak working set of
  `large_dense` at most 1.10 of mimalloc in every job, or at most the base's.
- **NO-GO:** `large_dense` head/mi point above 1.00, a G1 point above 1.015, or a memory breach. In between: one
  more run with the same note, then not adopted.
- **Activation:** `win64k_large_reservations` above 100 in `large_dense` in the head, 0 in `large`, `wild` and `phase`;
  the gate record open in `large_dense` and never opened in those three.
- **Prediction** (a model, not data): `large_dense` 0.82 to 0.87 alone and 0.74 to 0.79 with the finer spans; the
  others unchanged.
- **Peak, known before:** the ungated probe peaked at 1962 MiB, 1.11 of mimalloc, in `large_dense`; the base has
  about the same (P659, section 2 of the research), which is why the rule also accepts the base's peak.
