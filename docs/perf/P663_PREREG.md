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

## Amendment, 2026-12-23: the form with a one-call density check

Written after the first decision run (NO-GO by `large` 1.0182, `docs/perf/P663_RESULTS.md`) and before any run of the
changed code.

- **Change:** `aligned_vmem::mostly_resident` asks about 128 pages spread over the block first and answers "sparse" when
  fewer than a quarter are resident; otherwise all pages are counted as before. Nothing else differs.
- **Run** (`docs/perf/p663/alone2/prereg.json`): base and head as in the decision run, both at the commit that adds
  this amendment. The rule, the bounds and the activation check are those above; none is relaxed. Earlier runs are not
  pooled with it.
- **Prediction:** `large` head/base at most 1.005; `large_dense` as before.
- **Limit:** this is the second form tried. If it is not a GO after at most two runs, the feature stays a separate flag
  and is not measured again without a new mechanism.
- The run with `windows-large-spans` on both sides (`with_spans`) measures the first form and is reported only.

## Second amendment, 2026-12-23: the changed form together with `windows-large-spans`

Written after the changed form's run alone (`docs/perf/P663_RESULTS.md`) and before any run of it with the finer spans.

- **Run** (`docs/perf/p663/with_spans2/prereg.json`): both sides at `5202f7b66`, base `production-fast windows-large-spans`,
  head the same plus `windows-large-64k-pages`. The rule is the original one, including the peak condition, which is
  checked by hand per job. One more run if undecided.
- It is the verdict if the owner puts `windows-large-spans` into `production-fast`; otherwise it is reported only.
- **Prediction:** `large_dense` head/mi 0.74 to 0.82, peak at most 1.01 of mimalloc, `large` head/base at most 1.01.
