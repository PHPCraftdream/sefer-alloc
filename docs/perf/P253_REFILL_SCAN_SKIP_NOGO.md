# P253 — refill scan-skip lever (ii), bounded negative scan in the NULL-sidecar arm: measured NO-GO (task #275, `bench`)

Measurement-only report. No production or opt-in code changed: the measured change lives on the
measurement branch only (commit `83b7cc2654a2028e845792d8611b6821e3f2a202`, never merged). The
tables below are derived by `scripts/p253_refill_scan_skip_report.mjs` from the raw data committed
next to this file (`node scripts/p253_refill_scan_skip_report.mjs --check` fails when a generated
block or the summary CSV is stale); the script also asserts the verdict statements (intervals,
directions, medians). Nothing is typed by hand into a table. All time ratios are within-run ratios
of one CI job (arms `base`, `head`, `ctl` = the base binary again, `mi` = mimalloc from the base
binary); runs on different runner CPUs are never compared.

## 0. Verdict

NO-GO. On the paired CI machine (AMD EPYC 9V74, run `46887387229` of `g1-leafpool-paired.yml`,
12 repetitions, six G1 scenarios):

1. Paired time head/base: the Student-t 95% interval of the per-repetition log ratios contains 1
   in ALL six scenarios (grow64 0.997 (0.968-1.027), grow1k 0.987 (0.975-1.000), growmix 0.999
   (0.972-1.028), regrow 1.003 (0.977-1.030), wild 1.008 (0.988-1.029), phase 1.005
   (0.992-1.018)). The noise floor (`ctl/base`, the base binary against itself) also contains 1
   everywhere in this run; this does not by itself establish that the run had the sensitivity to
   detect the effect the instruction counts show.
2. Callgrind Ir/op falls slightly in the four growth scenarios: grow64 144.96 → 142.66 (-2.29,
   -1.58% of base Ir/op 144.96), grow1k 153.60 → 151.31 (-2.30, -1.49% of base Ir/op 153.60),
   growmix 276.98 → 274.96 (-2.02, -0.73% of base Ir/op 276.98), regrow 197.49 → 194.81 (-2.69,
   -1.36% of base Ir/op 197.49); wild 166.00 → 166.00 and phase 151.23 → 151.18 are unchanged.
   The DESIGN INTENDS one-off-per-64-discoveries savings (63 negative scans skipped, the 64th
   full), not per-operation path changes — but this artifact has no activation oracle, so the
   cadence/saving is design-based intent, NOT a measured mechanism-activation fact; only the
   counter-level decrease is measured. These instruction-savings do not translate into paired
   wall-clock movement.
3. Peak RSS and page faults are unchanged to displayed precision (median of 12; small one-count
   fault differences only).
4. **No path-activation evidence exists.** The artifact has NO per-arm skip counter or activation
   oracle: Callgrind totals and function annotations do NOT prove the skip branch fired in the
   head binary. The source code of `83b7cc2654` states how the skip is INTENDED to trigger
   (routed + armed + non-rescue discovery with an ingress cell, 63 negative scans skipped, the
   64th full) — that is intent, not activation evidence. Under the path-activation-oracle rule
   this measurement alone cannot distinguish "mechanism active but worthless" from "mechanism
   inactive"; the NO-GO verdict is about the lever as measured (no time effect where it would
   have to appear), and any future GO attempt MUST add a counter oracle first.

## 1. What was measured

The change under measurement adds the bounded negative-scan cadence of the materialised directory
to the NULL-sidecar arm of `find_segment`
(`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs`):
when the directory sidecar is NULL, the discovery is routed, armed (an ingress cell is present),
not a rescue and not NUMA, 63 consecutive negative discoveries skip the O(S) linear scan; every
64th runs it (`DIRECTORY_MISS_FULL_SCAN_PERIOD = 64`) and re-runs
`maybe_materialize_directory`, re-entering the trusted fast path. The ingress poll precedes every
early `None` (SC-6), so a terminal publication is still seen. Observable behavior is unchanged
except bounded transient growth from carves during a suppression window.

<!-- GENERATED:summary -->
| scenario | ops | Ir/op base | Ir/op head | change (delta; percentage of base Ir/op) | D1 read misses/op base -> head | LL read misses/op base -> head | time head/base (geometric-mean ratio; Student-t 95% interval of the log ratios, n = 12) | verdict on time |
|---|---:|---:|---:|---|---|---|---|---|
| grow64 | 33,554,432 | 144.96 | 142.66 | -2.29 (-1.58% of base Ir/op 144.96) | 0.8261 -> 0.7115 | 0.6716 -> 0.6716 | 0.997 (0.968-1.027) | interval contains 1 |
| grow1k | 2,097,152 | 153.60 | 151.31 | -2.30 (-1.49% of base Ir/op 153.60) | 0.8369 -> 0.7314 | 0.6308 -> 0.6309 | 0.987 (0.975-1.000) | interval contains 1 |
| growmix | 2,920,386 | 276.98 | 274.96 | -2.02 (-0.73% of base Ir/op 276.98) | 3.6904 -> 3.6101 | 1.7139 -> 1.7138 | 0.999 (0.972-1.028) | interval contains 1 |
| regrow | 2,191,530 | 197.49 | 194.81 | -2.69 (-1.36% of base Ir/op 197.49) | 1.1986 -> 1.0521 | 0.2745 -> 0.2742 | 1.003 (0.977-1.030) | interval contains 1 |
| wild | 8,573,461 | 166.00 | 166.00 | -0.00 (-0.00% of base Ir/op 166.00) | 0.9633 -> 0.9344 | 0.0549 -> 0.0538 | 1.008 (0.988-1.029) | interval contains 1 |
| phase | 36,626,747 | 151.23 | 151.18 | -0.04 (-0.03% of base Ir/op 151.23) | 0.5359 -> 0.5334 | 0.0160 -> 0.0159 | 1.005 (0.992-1.018) | interval contains 1 |
<!-- /GENERATED:summary -->

## 2. Measured data and its identity

| item | value |
|---|---|
| workflow / run | `g1-leafpool-paired.yml`, GitHub Actions run `46887387229`, paired rotated arms base/head/ctl/mi, 12 repetitions, six G1 scenarios, Callgrind cache simulation, scale 1, sefer arm |
| measured commit | `83b7cc2654a2028e845792d8611b6821e3f2a202` (measurement branch; machine record line 7) |
| measured `crates` tree | `f460d1565f402ed43ad79b6e0e997ed6db36ead7` (machine record line 8; confirmed equal to `git ls-tree 83b7cc2654... crates`) |
| base commit | `a44ae3c65927e4bdaaab267f96d02cc12c787a9b`; base `crates` tree `4619f2775e7e84c25781e46fb517b4e0af39f348`. Provenance: obtained READ-ONLY with `git ls-tree a44ae3c... crates` in the task repository. It is NOT recorded in the artifact — `P253_refill_nogo_46887387229_base_tree.txt` is a change list (`M crates/.../find_segment/scan.rs`), not a tree hash |
| binary sha256 (never copied or executed by this task) | vbase `9f36d705738611e6dad4f22560149465771838ae335e12e6c9ad18335ec66cdf`, vhead `cfce4709bbdf7febda30a913b378ce8740772d77d815eedf1d5a6252933bdbc4` (artifact `bin.sha256`, committed verbatim) |
| machine | Linux x86_64, 4 vCPU, AMD EPYC 9V74 80-Core Processor, 16 GiB, THP `madvise` (`P253_refill_nogo_46887387229_machine.txt`) |

Committed evidence (all under `docs/perf/`, with uncompressed sizes):
`P253_refill_nogo_46887387229_raw.jsonl` (97,078 B — 288 rows: 6 scenarios × 4 arms × 12
repetitions; verbatim, under the 200 KiB tier-1 ceiling),
`P253_refill_nogo_46887387229_machine.txt` (327 B), `P253_refill_nogo_46887387229_base_tree.txt`
(91 B), `P253_refill_nogo_46887387229_bin.sha256` (180 B),
`P253_46887387229_callgrind_stdout.jsonl` (3,844 B — the per-run ops/checksum one-liners), and
`P253_46887387229_callgrind_totals_excerpt.txt` (7,851 B — a clearly marked minimal Callgrind
EXCERPT: for each of the twelve `P253_46887387229_cg-<scenario>-v<base|head>.out.gz` profiles of
run `46887387229`, only the raw `events:` and `totals:` lines, committed verbatim, one labelled
block per scenario and arm; every Callgrind number in this report is derived from exactly those
lines by the script).

The complete raw profiles themselves are excluded from the commit, and why: each embeds an
absolute runner filesystem path (a `cob=(7)` reference line naming the profiled binary on the
runner filesystem); repository files must not embed machine paths, and per the small-size policy
only the relevant section — the event declaration and totals — is committed, with an explicit
truncation marker and the reproducibility context (workflow `g1-leafpool-paired.yml`, run
`46887387229`, `valgrind --tool=callgrind --cache-sim=yes ... "$B/$v" "$sc" sefer 1 1`) in the
excerpt file itself. The profiles were NOT sanitized/reserialized: the committed lines are the
verbatim originals.

Also excluded from the commit:

- `cg-*.annotate.txt` — function annotations carry absolute runner filesystem paths;
  repository files must not embed machine paths, and no committed number derives from them
  (totals come from the excerpted `events:`/`totals:` lines).
- `cg-*.valgrind.txt` — redundant with the profiles' `totals:` line (committed via the excerpt); nothing committed
  derives from it.
- `bin/` — the two measured binaries are NEVER copied or executed by this task; only their
  sha256 hashes are committed.

## 3. Paired time (12 repetitions, rotated arms)

The statistic in every ratio column is the geometric-mean ratio, i.e. the exponential of the mean
of the per-repetition log ratios; the interval is the Student-t 95% interval of those log ratios
(t = 2.201 for n = 12). `ctl` is the base binary run again: its interval is the noise floor, and
an interval of `head/base` that excludes 1 would be an effect.

<!-- GENERATED:paired -->
| scenario | head/base (geometric-mean ratio; Student-t 95% interval of the log ratios, n = 12) | verdict | ctl/base (noise floor, the base binary against itself) | head/mi |
|---|---|---|---|---|
| grow64 | 0.997 (0.968-1.027) | interval contains 1 | 0.993 (0.974-1.012) | 1.225 (1.148-1.308) |
| grow1k | 0.987 (0.975-1.000) | interval contains 1 | 0.997 (0.985-1.010) | 1.070 (1.034-1.107) |
| growmix | 0.999 (0.972-1.028) | interval contains 1 | 0.995 (0.982-1.008) | 1.181 (1.120-1.245) |
| regrow | 1.003 (0.977-1.030) | interval contains 1 | 1.002 (0.991-1.012) | 1.195 (1.160-1.232) |
| wild | 1.008 (0.988-1.029) | interval contains 1 | 1.003 (0.998-1.008) | 1.303 (1.256-1.351) |
| phase | 1.005 (0.992-1.018) | interval contains 1 | 1.004 (0.989-1.018) | 1.138 (1.092-1.186) |
<!-- /GENERATED:paired -->

Every `head/base` interval contains 1: the lever does not move paired wall-clock time in any
scenario. The `ctl/base` intervals also contain 1 in this run; that is the observed control
result, not evidence of the run's detection sensitivity.

## 4. Callgrind with the cache simulation (scale 1, sefer arm)

Ir and cache-miss totals per operation; the change percentage is always stated with its
denominator (the base Ir/op) inline.

## 5. Memory (median of the 12 repetitions per arm)

<!-- GENERATED:mem -->
| scenario | peak RSS MiB head / base / mi (median of 12) | page faults head / base / mi (median of 12) | fault change head - base |
|---|---|---|---|
| grow64 | 1304.3 / 1304.3 / 1161.9 | 38,786 / 38,785 / 33,467 | +1 (0.00% of base 38,785) |
| grow1k | 1119.8 / 1119.8 / 1042.0 | 6,885 / 6,884 / 2,747 | +1 (0.01% of base 6,884) |
| growmix | 1305.2 / 1305.2 / 1162.4 | 11,644 / 11,643 / 6,492 | +1 (0.01% of base 11,643) |
| regrow | 661.1 / 661.1 / 588.6 | 10,848 / 10,846 / 6,195 | +2 (0.02% of base 10,846) |
| wild | 110.8 / 110.8 / 420.7 | 9,319 / 9,318 / 778 | +1 (0.01% of base 9,318) |
| phase | 305.3 / 305.3 / 546.7 | 8,842 / 8,836 / 844 | +6 (0.07% of base 8,836) |
<!-- /GENERATED:mem -->

Peak RSS and page faults are unchanged to displayed precision; the remaining fault differences
are one-count effects.

## 6. Machine-readable summary

`P253_REFILL_SCAN_SKIP_NOGO_summary.csv` (written by the same script) holds the per-scenario
Ir/op and cache-miss figures, the three paired ratios with their intervals, and the memory
medians.

## 7. Limitations and follow-up

- No path-activation oracle (section 0, point 4). Any GO attempt must add a per-arm skip counter
  (e.g. reuse/extend `directory_miss_streak` observability under `bench-internals`) and assert
  activation before trusting any timing again.
- The instruction saving (~2 Ir/op in four scenarios) is real at the counter level but below the
  paired-time resolution of this run; re-testing this lever without the oracle and a
  higher-sensitivity design is not warranted.
- Open-items bookkeeping: this NO-GO is a SEPARATE lever from the earlier P253 leaf-chunk pool
  work recorded under item 160 of `docs/perf/OPEN_ITEMS.md`; item 160 (the overall Linux G1 gap)
  remains OPEN.
