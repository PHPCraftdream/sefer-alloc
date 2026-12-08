# P336 — a carve-first magazine refill is faster in the growth scenarios but peaks at about 1.7x the base RSS in `wild`, and the prototype merges `Ok(0)` with failure: NO-GO as a knob or a default

`bench` — measurement only. This report changes no code, no default and no feature. Item 160's refill path runs the free-block discovery pass (`find_segment_with_free_impl`) on every magazine refill miss. Task #342's prototype tests the opposite order from the shipped free-before-bump policy: under the measurement-only cfg `p336_carve_first`, a magazine refill miss first tries a full `try_carve_batch` carve from the current segment and returns immediately on a hit; the discovery pass runs only when the carve yields nothing. The hypothesis was that skipping discovery on carve hits saves time where discovery is the cost (P320, P326), at the price of whatever discovery was also reclaiming.

## 0. Verdict

Ratios are geometric means of twelve paired repetitions [95% Student-t interval] of the G1 judge (seed 1, scale 1), one run per host; below 1 the first named build is faster or smaller. Every table is derived by `docs/perf/p336x/p336x_summary.py` from the committed raw records (`p336x_summary.md`, `p336x_summary.csv`); all numbers below are read from that generated summary, not hand-computed. Full tables live there; nothing is copied here.

1. **NO-GO as a knob or a default.** The prototype is faster than base in the growth scenarios — time `x` / `b` (numerator `vx`, denominator `vb`): `grow64` 0.892 to 0.934 (the whole interval below 1 in all three runs), `grow1k` 0.965 to 0.980 (all below 1), `growmix` 0.965 to 0.992 (runs 2 and 3 below 1, run 1's interval contains 1, so no gain is claimed there); `regrow` sits on both sides of 1 (0.981 to 1.014) and no timing effect is claimed. But `wild` costs time, 1.030 to 1.082 (all intervals above 1, above the `ctl` / `b` noise floor of 0.991 to 1.007), and **peak RSS `x` / `b` in `wild` is about 1.7x in all three runs (1.724 to 1.726; numerator `vx`, denominator `vb`)**, against 1.000 on `grow64` / `grow1k` / `growmix`, 1.004 on `regrow` and 1.102 on `phase`. The decision criterion applied: growth-scenario time wins with intervals below 1, no scenario regression beyond the noise floor, and peak RSS within the project's usual +10% / +64 MiB band. The `wild` peak-RSS ratio fails the memory criterion by a wide margin on every host; the knob is not offered.
2. **Mechanism, consistent with the counts.** Whole-process Callgrind instructions `vx` / `vb` (scale 0.03125, start-up included): 0.922 (`grow64`), 0.953 (`growmix`), 0.972 (`regrow`), identical across the three runs. Per-function Ir: `find_segment_with_free_impl` collapses under `vx` — not listed at all in `grow64` and `growmix` (below the annotate listing threshold), 309,292 -> 8,976 Ir in `regrow` (a 97% reduction, numerator `vx`, denominator `vb`) — while `try_carve_batch` Ir shifts slightly upward (e.g. `regrow` 781,726 -> 855,819). The win is dominated by not running discovery, not by cheaper carving.
3. **Discovery bypasses positive re-use.** The carve runs *before* the discovery pass that also re-uses freed blocks: on a carve hit, blocks a discovery scan would have handed back are left dead and fresh ones are carved, a reading consistent with the `wild` RSS but not established by any counter; the minor-fault deltas are small (`wild` mean minor faults per repetition `x` / `b` 9140 / 8945, 9139 / 8944, 9138 / 8943).
4. **Major honesty limitation — a review blocker, not test evidence.** An independent static review of the prototype found a blocker: it merges the `Ok(0)` (carve produced nothing) and `Err(())` (carve failed) outcomes, and on either it returns to the old refill loop, which may repeat the carve attempt despite an earlier partial sidecar prepare having already mutated state. The one-shot refusal oracle `tests/r11_ph3a_magazine_refill_partial.rs` may fail when the cfg is on — but the prototype was **not** run on that test or on any correctness test. This is a code-review finding only; no failing (or passing) test run exists in the artifacts.
5. **Not counted.** The committed `fn-*.txt` files give per-function Ir from `callgrind_annotate`, not discovery invocation counts, so the "skip happens exactly once per refill" requirement could not be verified from the committed artifacts; Ir is never called a call count anywhere in the summary.
6. **Gap to mimalloc unchanged in shape.** `x` / `mi` tracks `b` / `mi` (e.g. `grow64` 1.031 to 1.150 against 1.107 to 1.256; `wild` 1.132 to 1.360 against 1.046 to 1.320); the prototype does not close the standing gap.

## 1. What and why

1. **Builds.** `examples/g1_wild_judge` with `--features production` (`b`, the `ctl` noise-floor arm and the `mi` arm of the same binary `vb`) and with `RUSTFLAGS="--cfg p336_carve_first --check-cfg=cfg(p336_carve_first)"` in its own target directory (`x`, binary `vx`); the checksum of `b`, `x`, `ctl` and `mi` is asserted equal in every repetition.
2. **Schedule.** Twelve paired repetitions per run in a rotation of the four labels, seven scenarios (`grow64`, `grow1k`, `growmix`, `regrow`, `wild`, `phase`, `large`), one process per launch, judge `ns_per_op` timed region; plus Callgrind instruction counts at scale 0.03125 run before the rotation in the same job.
3. **Measurement-only.** The 49-line patch `proto/p336_carve_first.patch` is committed for provenance and is explicitly not for merging; manual dispatch.
4. **Allocator layer under test:** The judge invokes SeferAlloc through direct `GlobalAlloc` trait calls in `examples/g1_wild_judge` — not via an installed `#[global_allocator]` — so all claims above are limited to that judge entrypoint; nothing here measures or claims behavior of the allocator under `#[global_allocator]` installation or `Box::drop` and similar owning-drop paths.

## 2. CI hosts

Three runs, one host per run; CPU and THP mode are read from each run's committed `machine.txt` (all: THP `always [madvise] never`, rustc 1.100.1):

| run | host | THP | measurement branch | GitHub Actions run |
|---|---|---|---|---|
| run1 | AMD EPYC 9V74 (4 logical cores) | always [madvise] never | `p336x-carve-measure-20261208` | 48002765387 |
| run2 | AMD EPYC 7763 (4 logical cores) | always [madvise] never | `p336x-carve-measure-20261208` | 48002771944 |
| run3 | Intel Xeon 6975P-C (4 logical cores) | always [madvise] never | `p336x-carve-measure-20261208` | 48002779779 |

All three runs are on the measurement branch `p336x-carve-measure-20261208` at HEAD `93eec09ac3f28476b114a88e75827b79ae87b609`; the run IDs above identify the manual `workflow_dispatch` invocations of `g1-leafpool-paired.yml` (dispatched with `gh workflow run g1-leafpool-paired.yml --ref p336x-carve-measure-20261208`).

## 3. Limitations

1. **The blocker above is static-review evidence, not test evidence**; no correctness suite ran with the cfg on.
2. Measurement-only cfg, manual dispatch, single seed (1) and scale (1); every interval is within-run, not pooled across runs.
3. Per-function numbers are Ir only; discovery invocation counts are not recoverable from the committed `fn-*.txt` listings.
4. The two binaries differ per run (rebuilt with different `RUSTFLAGS` cfg), so their sha256s differ; the Callgrind per-function tables are identical across runs.

## 4. Reproduction

1. **Source.** Measurement branch `p336x-carve-measure-20261208`, measured HEAD (all three runs, from `machine.txt`): `93eec09ac3f28476b114a88e75827b79ae87b609`. GitHub Actions run IDs: run1 `48002765387`, run2 `48002771944`, run3 `48002779779`. Patch: `docs/perf/p336x/proto/p336_carve_first.patch`, sha256 `d840121f39be357021865c06e576c49339214702a53d0b8c34a0d3900ece390a` (hashed from disk by the summary tool).
2. **Binary sha256s** (from each run's `bin.sha256`, recorded by the summary): run1 `vb` `6fd9c9fbcf3992bb36b6c3969650cdb8d7e62684b8297db5dcea23cfa45b4a45` / `vx` `ba866e68fe5867bd43d80f3d21719f04a460b9e0696206d60513344bcc34c874`; run2 `vb` `ac0a66324464e8f2ea43914babaca260756dc0db4cd440aec95d1ddcba852bd1` / `vx` `c1de92ed84cc057067b26a65c219f5a8762064186d31f19ef04682b32db8f50e`; run3 `vb` `5f9e7fbd98658f4506a0d2a7f0419d275a1429bc473b0ad703e20e55baa9b219` / `vx` `a48629521e0fece2aca35e5e4edaa4251e83ea057b2f290b41d29c9aeba993b5`.
3. **Slot.** `docs/perf/p336x/proto/p336x_slot.yml` (workflow name `g1-leafpool-paired`, `workflow_dispatch`): copy it over `.github/workflows/g1-leafpool-paired.yml` on a branch at the measured commit, then dispatch the manual workflow against the measurement branch with `gh workflow run g1-leafpool-paired.yml --ref p336x-carve-measure-20261208`, download the artifact into an empty directory. (The runs tabulated in §2 were dispatched this way; the command here is for future reproduction, not a claim of re-running CI.)
4. **Raw data.** Committed per run under `docs/perf/p336x/run1..run3/` (`raw.jsonl`, `machine.txt`, `bin.sha256`, `ir.txt`, `fn-*.txt`, `cg-*.err`, `status.txt`).
5. **Tables.** `python -I docs/perf/p336x/p336x_summary.py --check` regenerates `p336x_summary.md` / `p336x_summary.csv` from those runs.

## 5. Next step

A knob candidate needs what the prototype lacks: distinguishing a capacity miss (`Ok(0)`) from a resource failure (`Err`) instead of merging them, a full-path fallback by cadence (for example carving only every 64th refill), and correctness runs including the `r11_ph3a_magazine_refill_partial` oracle. Separately, the P336b exact-invalidating negative discovery cache was measured afterwards as P345 (`docs/perf/P345_NEGATIVE_DISCOVERY_CACHE.md`): a small, host-dependent gain with no visible RSS cost, not promoted.
