# P664 — activation/latency of five lock/trim/scan paths (task #664)

No runs yet; measurement only; thresholds fixed in `docs/perf/p664_prereg.md`
(written first). `hits > 0` is branch evidence at the probe sites listed
there, never a timing inference; latency (`probe_med_ns`, `peak_ns`,
`window_med_ns`) is reported separately. `SLOW` = probe median of per-rep
maxima > 5× the paired control; it does not assert where time is spent
inside the branch. The judge fails closed and prints CSV to stdout
(`scripts/p664_report.mjs`); the selftest is `tests/p664_report.test.mjs`.
Cases: `exit_trim`, `leaf_reserve`, `sidecar_reserve`, `reuse_trim`,
`adaptive_scan`; probe sites in the prereg. Coverage: `exit_trim` is
Windows-only, `leaf_reserve` / `sidecar_reserve` are Linux-only pools,
`reuse_trim` / `adaptive_scan` run on both. Producer is the
`p669_churn` example — compile with `RUSTFLAGS='--cfg p664_measurement'`
and features `production internals bench-internals` (do NOT run here);
one fresh process per rep `1..=5`. For `exit_trim`, `hits` is the
post-join counter minus the snapshot returned inside the worker
closure — never a pre-spawn baseline (the loaded claim itself trims)
— asserted exactly `0`/`1` per arm before emit; `ns` is closure-end
through post-join, `window_ns` spawn through post-join — the enclosing
claim/drop window. `adaptive_scan` additionally records the per-arm max
and branch counts; `leaf_reserve` / `sidecar_reserve` record, per take,
the actual under-lock reserve count and its max.

<!-- table -->
| os | case | reps | verdict | probe med ms | peak ms | window med ms | ratio |
|---|---|--:|---|--:|--:|--:|--:|
<!-- /table -->
