# P659 probe preregistration: do 64 KiB pages for Large blocks beat mimalloc on dense blocks?

Written 2026-12-23 before any run, task #595. Reasoning: `docs/perf/P659_WINDOWS_LARGE_DENSE_RESEARCH.md`, sections 4 to 6.

- **Builds:** both at `ac8c838d8fb961d91be9c96082cfdece6b23344f`, a throwaway commit on top of `05f47952d`. Base
  `production-fast windows-large-spans`; head `production-fast windows-large-64k-probe`: every fresh Large mapping
  asks for 64 KiB pages, **without** the density gate a product would have.
- **Run:** six Windows hosts, `large_dense large`, per-arm judge, entry point `sefer_default`.
- **Rule** (`docs/perf/p659/probe/prereg.json`), on `large_dense` head/mi:
  - upper bound at most 1.00: build the gated version;
  - point at or above 1.00: the idea is dropped;
  - in between: one more run, then as dropped.
- **This decides building, not adoption.** The gated version gets its own series with all eight scenarios and
  the memory guard. `large` is printed because the probe is expected to use about 200 MiB more there.
- **Activation:** `win64k_reservations` of the diagnostic record about 188 in `large_dense` in the head and 0 in the
  base. Otherwise the run says nothing.
- **Reported beside:** `base/mi` (`windows-large-spans` alone; predicted 1.09) and the whole processor time.
- **Prediction** (a model, not data): head/mi 0.82 to 0.87.
