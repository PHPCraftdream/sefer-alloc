# P428 symmetric free-order-fold window results (task #431) — measurement-only: no runtime code and no default changed

This report narrates the P428 symmetric free-order-fold window diagnostic
(growmix and grow64). It is **measurement-only**: no runtime code and no
default changed. All measurement and result figures — every ratio, interval,
verdict word from the reducer, criterion threshold, and unit-bearing number —
live exclusively in the verbatim generated block between the markers below and
in the companion summary CSV at
`docs/perf/P428_SYMMETRIC_WINDOW_RESULTS_summary.csv`; nothing in this
narrative restates or recomputes them. The canonical wording of the
preregistered decision rule (including the full dual corrected-RSS criterion
and all three logic branches) is the exact generated rule phrase inside that
block.

## Sourcing and provenance

- **Arms:** the compared arms are Sefer (`sefer_on` / `sefer_off` /
  `sefer_off_control`) against mimalloc (`mi`), in both fold states of the
  free-order fold.
- **Measured source:** slot commit
  `11afda263e62fec423c321baa439502cd996988d`, carried on base `main`
  `c2692099235a472a11ca536d1a1c9426fffb1230`.
- **PR lineage:** the measurement harness/code was merged as PR 526 before
  this one-shot dispatch; the subsequent slot-correction PR 527 and
  reducer-only PR 528 are detailed in the run history below.
- **Run history (GitHub Actions):**
  - run **49180968703** — failed; **no data was produced**. The Callgrind
    install step failed because `apt-get` had no `sudo` on the hosted runner,
    and the artifact-upload step had no `if: always()`. Fixed by PR 527, merge
    commit `c26920992`.
  - run **49182093981** — all measurement steps completed and all artifacts
    were produced; the Reduce step alone failed (`rc2`) because the
    then-current reducer applied the fixed split-sum tolerance to Callgrind
    timing records, which do not satisfy it. This is a tolerance-policy
    failure, not a data failure. PR 528 merge `1259c9665` corrected the
    reducer (relative tolerance for Callgrind records only) and the fix was
    recorded before any offline reduction. That PR is a pre-reduction,
    reducer-only change: it touched no measured code.
- **All reduction is offline:** every figure in the generated block comes from
  the corrected, committed reducer (`docs/perf/p428/p428_slot_tools.py`,
  imported by the digest) applied offline to the committed raw records in
  `docs/perf/p428/results/`. No CI-side reduction output is used; run
  49182093981's own Reduce failure left the archived raw records complete and
  never reduced in CI.
- **One host per scenario job, no pooling:** each scenario ran as one CI job
  on one host; the growmix and grow64 jobs are reported independently and
  never pooled or cross-compared. The identical host-name string in the two
  `machine.txt` files proves neither shared use nor distinct hosts; whether
  the two jobs shared a physical host is not established.
- **P428 meaning (F0 vs F1):** P428 asks whether the P427 flush-ablation
  comparison changes once the judge-side free-order fold recording is made
  **symmetric across ALL arms** (it previously armed only on the Sefer arms).
  **F0** is the fold-OFF state (the primary state; the fold helper is not
  invoked in the marker body); **F1** is the fold-ON state (the
  equivalent-work arm, fold recording active on every arm). The paired F0/F1
  families quantify the symmetric fold's own cost; the F0 primary family is
  the decision family.
- **P427 context and caveat:** the P427 preregistered verdicts carry a
  recorded validity caveat — they were obtained under asymmetric free-path
  diagnostics (fold recording armed on the Sefer arms only) and are therefore
  not confirmed as robust. That is precisely the asymmetry P428 removes. The
  P428 outcomes may therefore differ from the P427 ones; this narrative makes
  no claim about direction or verdict — the generated block's reducer-emitted
  decision phrases are canonical for the P428 data.

## Allocator layer under test

The judge makes direct `SeferAlloc` calls through the existing G1 judge call
paths. This report therefore does **not** establish the behavior of an
application using `SeferAlloc` as its `#[global_allocator]`.

## Preregistration status (§§6.0 / 6 of the design)

The measured primary family and the full decision rule are preregistered in
`docs/perf/P428_SYMMETRIC_WINDOW_DIAGNOSTIC_DESIGN.md`: §6.0 (the
pre-registration amendment, recorded before any P428 data) changes ONLY the
measurement source of the primary family — the F0 ON/mi decision is measured
from the split field that isolates free work only, instead of the full marker
window — while the parity reference, the confidence-interval construction,
the decision logic, and the corrected-RSS formula are unchanged from §6.
The complete preregistered rule text (design §6, including the exact dual
corrected-RSS trip criterion and the verbatim UNKNOWN / INSUFFICIENT /
HEADROOM branch wording) is reproduced **inside the generated block only**, as
a dedicated quoted section, because this narrative carries no numeric
criterion. The digest emits the reducer's decision phrases verbatim next to
it; no threshold is added by this report.

## Observed interpretation

- **The tables are exclusively the generated block.** Every result table,
  family statistic, and verdict phrase for this report is inside the verbatim
  generated block below (or the summary CSV); this narrative contains no
  observation figures of any kind.
- **Oracle integrity:** the digest validated the archive before any figure was
  produced — every `manifest.sha256` line's hash and byte size against the
  actual bytes (verbatim files and decoded pack entries), exact entry sets and
  counts, gzip validity, exactly the two scenario directories, the slot
  invocation-order journals, smoke-record schema via the imported reducer's
  own loader, and binary identity via `bin.sha256` (two distinct hashes per
  job over the clean/diag binaries; the executable binaries themselves are not
  archived). The reducers are fail-closed: any record deviation aborts rather
  than degrades.
- **Split window vs clean comparator:** the split-window F-series measure
  free work inside the marker window on the diagnostic build; the clean
  full-scenario `sefer/mi` series measures whole-scenario per-operation time
  on the clean build. For the same judge, the clean comparator is a full
  round — a different, coarser lens on a different build — and the two are
  reported separately and never bridged.
- **What is NOT established by these data:**
  - the **cause** of any residual gap between arms or between the window and
    clean views;
  - **single-platform / per-host bounds** — one hosted runner configuration,
    one host per job, no cross-host or multi-window generalization;
  - **bench-internals instrumentation is not production** — the window series
    runs on a diagnostic build whose in-window instrumentation is part of the
    measured code; only paired ratios within a family are interpretable;
  - **Ir is not time** — Callgrind instruction counts are deterministic
    counters, never a time measurement, and are not convertible to one by
    these data;
  - **the P427/P428 gap must not be explained causally from this report** —
    the experiments differ in fold symmetry and reduction tooling; these data
    alone do not attribute any difference between the campaigns to a cause.
- The P427 verdict caveat above applies to that campaign only; the P428
  outcomes may differ, and only the generated block's reducer-emitted decision
  phrases speak for the P428 data. This narrative states no direction and no
  verdict.

## Neutral next-step options (no option selected; ownership and the decision belong to the decision-maker)

1. Read the generated block's decision phrases and the corrected-RSS risk
   accounting as preregistered, per scenario, per job, without pooling.
2. If the decision-maker wants broader support: repeat on additional hosts or
   with production-representative builds, since these bounds are
   single-platform and per-host.
3. If residual-gap attribution is wanted: design a follow-up diagnostic that
   isolates the un-split residual components inside the marker window.
4. If cross-campaign comparison is wanted: define it in advance with a
   pooling/comparison protocol, rather than comparing narratives.
5. Accept the measurement and move to other scenarios or campaigns.

No option is selected; no product behavior, default, or optimization is
proposed, changed, or implied by this report.

<!-- BEGIN GENERATED P428 RESULTS (docs/perf/p428/p428_results_digest.py, verbatim) -->

# P428 symmetric free-order-fold window results digest (GENERATED — task #431)

Generator: `docs/perf/p428/p428_results_digest.py` (stdlib only, `python -B -I`). Verify byte-exactness with: `python -B -I docs/perf/p428/p428_results_digest.py --check-report docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md`.

Provenance and limits: ALL figures below come from the committed archive `docs/perf/p428/results/` via the imported reducer `p428_slot_tools.run_reduce` (and, for the comparison section, the committed `docs/perf/p427/results/` via the imported `p427_slot_tools.run_reduce`); no analysis table exists and no supplied offline log was read. Archive integrity (every `manifest.sha256` line's sha256 AND byte size vs the actual bytes — verbatim files, the two gzip pack containers (listed in the manifest and hash/size-checked on disk), and decoded pack entries against their tagged manifest records; exact entry counts 160 win / 40 clean per scenario, gzip validity, exactly the two scenario dirs, slot journals, smoke-record schema via the reducer's own loader, and `bin.sha256` binary identity: exactly two lines with two DISTINCT 64-hex hashes over the target-clean/target-diag binaries; the executable binaries are NOT archived) was validated by this digest before any figure was produced. Units: `window_split` fields and `free_window_ns` = nanoseconds; clean `ns_per_op` = nanoseconds per operation; Callgrind `Ir` = instruction count (NEVER time); `peak_rss` = BYTES, RSS deltas = MiB. The two jobs are reported independently and NEVER pooled or cross-compared. Percentages always state numerator and denominator. No absolute machine path appears in this block.

## Job growmix (ONE job, ONE host per job, ONE binary pair — jobs never pooled)

- archive run id: 49182093981; slot commit: 11afda263e62fec423c321baa439502cd996988d; base head (base_main): c2692099235a472a11ca536d1a1c9426fffb1230
- OS: Linux inferred from the p428 slot workflow (GitHub Actions ubuntu runner); exact distro/kernel not recorded; no host identity claim
- nproc (machine.txt, archived verbatim): 4
- binary features (SLOT DEFINITIONS from docs/perf/p428/p428_slot.yml, not measured): clean build: features `production,internals` via CARGO_TARGET_DIR=target-clean, WJ_PHASE_DIAG explicitly unset at build time; diag build: features `production,internals,bench-internals,alloc-decommit` via CARGO_TARGET_DIR=target-diag, WJ_PHASE_DIAG=1 at build time
- binary sha256 (target-clean): 03c4f0ced7a8e89ab8e971e829234600895b9c6660f169b96a6a5a5a48bbbae7
- binary sha256 (target-diag): 7b9c241df112deaa2689652cdd376f4d7bd1582c42c99c1254507fbae369f5e3
- repeats: 20 reps x 2 series (F0 fold OFF, F1 fold ON) x 4 labels; 20 clean sefer/mi pairs; 2 Callgrind reps per label (scale 0.125); 2 smoke guard records (reps 1001)
- window_split maximum observed signed (sum - full) across all 160 diagnostic records = -801 ns (reducer tolerance 100000 ns)

### Digest status booleans

- workload_equal_ok: true (checksum, seed and ops equal across the 4 labels of every rep in BOTH series AND identical across F0/F1 per rep — FAIL-CLOSED inside run_reduce; the ops equality is recomputed here from the returned records as a cross-check, not asserted)
- route_ok (F0): true (0/20 reps with OFF/ON route divergence; reported, never rejected)
- rss_rule_tripped (F0 corrected): false (0/20 reps trip the dual rule)
- window_oracle_ok: true (the imported reducer re-validated the P426 window oracle per Callgrind cell FAIL-CLOSED inside run_reduce, so a returned cg structure proves it)

### Preregistered decision (F0 ON/mi window_split.free_only_ns, emitted by the imported reducer _print_decision_p428 — verbatim, no new thresholds)

```
  preregistered rule vs parity reference 1.1 (F0 ON/mi ONLY; valid oracles are fail-closed — reaching this line means they held):
  lower bound minus reference, relative to reference = 25.8692% (numerator 0.284562, denominator 1.1)
  upper bound minus reference, relative to reference = 29.4265% (numerator 0.323691, denominator 1.1)
  verdict: INSUFFICIENT: with valid oracles, unchanged route and non-tripped corrected RSS, whole flush removal does not reach window parity (lower 95% CI bound above 1.1)
```

Self-check: the verdict line above is byte-identical to the imported `p428_slot_tools._print_decision_p428` output for THIS job's data (captured via contextlib.redirect_stdout); quotable rule reference 1.1 with df=19, tcrit(0.975,19)=2.093024.

### Preregistration quotation (design §6/§6.0 — EXACT wording, quoted; no results appear here)

```
Corrected RSS (new in P428 — the decision-relevant memory check). For every rep: `corrected_ON_rss = peak_rss(sefer_on) − flush_ablation.buffer_bytes` (bytes). **`corrected_ON_rss` must be POSITIVE** — a non-positive value is an underflow/corruption (buffer bytes exceeding the process peak) and FAILS CLOSED before any ratio or division is formed. The trip test compares corrected ON vs OFF:

    ratio   = max(OFF, corrected_ON) / min(OFF, corrected_ON)   (UNITLESS)
    delta   = |OFF − corrected_ON| / 1048576                     (MiB)
    RISK    iff ratio > 1.10 AND delta > 64 MiB

(direction-agnostic, both directions covered). A corrected-RSS trip feeds UNKNOWN.

**EXACT preregistered decision rule (F0 ON/mi ONLY, measured from `window_split.free_only_ns` per §6.0, per scenario, per host):**

- **lower 95% CI bound > 1.10** — insufficient for window parity — applies ONLY when (a) every oracle in §5 is valid for all records of the series (they are fail-closed, so reaching a verdict at all means valid), (b) the route is UNCHANGED (zero `route_changed` reps in F0), and (c) the corrected RSS did not trip (zero RISK reps). Otherwise the branch below applies.
- **UNKNOWN** — if the CI crosses 1.10, OR any F0 rep's OFF/ON route fields diverge (including an exact batch flush-event-fingerprint difference), OR any F0 rep trips the corrected-RSS dual rule above. Measurements are kept, not discarded.
- **upper 95% CI bound ≤ 1.10** — HEADROOM ONLY — NOT a product win: the diverted blocks are returned post-window; the route's work still exists, only its placement relative to the timer changed.

All other families carry NO threshold and NO preregistered verdict.
```

Design §6.0 amendment — the EXACT two preregistration-amendment bullets, quoted verbatim from `docs/perf/P428_SYMMETRIC_WINDOW_DIAGNOSTIC_DESIGN.md` (section "Pre-registration amendment (before any P428 data)"):

```
- **ONLY change: the primary decision family (F0 ON/mi) is measured from `window_split.free_only_ns` instead of `free_window_ns`.**
- The thresholds (1.10 parity reference), the CI construction (paired log-t, two-sided 95%, df = 19), the decision logic (INSUFFICIENT / UNKNOWN / HEADROOM ONLY, route-change and corrected-RSS gating) and the corrected RSS formula (`corrected_ON = peak_rss − buffer_bytes`, dual rule 1.10 / 64 MiB, positivity fail-closed) remain EXACTLY unchanged. No other family, threshold, or oracle is amended.
```

All three F0 ON/mi branches (INSUFFICIENT / UNKNOWN / HEADROOM ONLY) are emitted for the MEASURED data by the imported reducer's _print_decision_p428 in the decision section above; the quotation is the rule text only. Units: peak_rss BYTES, delta MiB = bytes / 1,048,576; ratio UNITLESS; the dual rule is ratio > 1.10 AND delta > 64 MiB.

### F0/F1 window families (marker-body ns; paired ratios UNITLESS; imported reducer statistics, verbatim printing; NO threshold except the F0 ON/mi decision above)


family f0 ON/mi (f0 ON/mi: sefer_on / mi (decision metric = free_only_ns for F0, full window otherwise; no threshold outside F0 ON/mi)):
  rep1: ratio = 1.450793 (numerator 9.01779e+07, denominator 6.21577e+07) UNITLESS
  rep2: ratio = 1.413419 (numerator 9.00675e+07, denominator 6.37231e+07) UNITLESS
  rep3: ratio = 1.405530 (numerator 8.86821e+07, denominator 6.30952e+07) UNITLESS
  rep4: ratio = 1.422253 (numerator 8.91044e+07, denominator 6.26502e+07) UNITLESS
  rep5: ratio = 1.426438 (numerator 8.87538e+07, denominator 6.22206e+07) UNITLESS
  rep6: ratio = 1.407182 (numerator 8.82457e+07, denominator 6.27109e+07) UNITLESS
  rep7: ratio = 1.418549 (numerator 8.8988e+07, denominator 6.27317e+07) UNITLESS
  rep8: ratio = 1.430002 (numerator 8.93024e+07, denominator 6.24491e+07) UNITLESS
  rep9: ratio = 1.429835 (numerator 8.93202e+07, denominator 6.24689e+07) UNITLESS
  rep10: ratio = 1.378085 (numerator 8.91893e+07, denominator 6.47197e+07) UNITLESS
  rep11: ratio = 1.427856 (numerator 8.98174e+07, denominator 6.29037e+07) UNITLESS
  rep12: ratio = 1.418187 (numerator 9.06975e+07, denominator 6.39531e+07) UNITLESS
  rep13: ratio = 1.333321 (numerator 8.98725e+07, denominator 6.7405e+07) UNITLESS
  rep14: ratio = 1.421879 (numerator 9.08558e+07, denominator 6.38984e+07) UNITLESS
  rep15: ratio = 1.427548 (numerator 9.07938e+07, denominator 6.36012e+07) UNITLESS
  rep16: ratio = 1.266341 (numerator 8.88384e+07, denominator 7.01536e+07) UNITLESS
  rep17: ratio = 1.409705 (numerator 8.97851e+07, denominator 6.36907e+07) UNITLESS
  rep18: ratio = 1.400976 (numerator 8.9622e+07, denominator 6.39711e+07) UNITLESS
  rep19: ratio = 1.405123 (numerator 9.09285e+07, denominator 6.47121e+07) UNITLESS
  rep20: ratio = 1.398332 (numerator 8.91201e+07, denominator 6.37331e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.403990
  median of the per-rep paired ratios = 1.415803
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.384562, 1.423691]
  reps outside median ±20% of family f0 ON/mi (window [0.8 x 1.415803, 1.2 x 1.415803] = [1.132643, 1.698964]): none
  median (no reps excluded) = 1.415803


family f0 OFF/mi (f0 OFF/mi: sefer_off / mi window ns (real route vs mi; no threshold)):
  rep1: ratio = 1.594010 (numerator 1.21545e+08, denominator 7.6251e+07) UNITLESS
  rep2: ratio = 1.530433 (numerator 1.19425e+08, denominator 7.80338e+07) UNITLESS
  rep3: ratio = 1.935138 (numerator 1.49869e+08, denominator 7.74462e+07) UNITLESS
  rep4: ratio = 1.573866 (numerator 1.20601e+08, denominator 7.66272e+07) UNITLESS
  rep5: ratio = 1.576079 (numerator 1.19938e+08, denominator 7.60991e+07) UNITLESS
  rep6: ratio = 1.546335 (numerator 1.20675e+08, denominator 7.80396e+07) UNITLESS
  rep7: ratio = 1.548730 (numerator 1.19946e+08, denominator 7.74477e+07) UNITLESS
  rep8: ratio = 1.563492 (numerator 1.20929e+08, denominator 7.73455e+07) UNITLESS
  rep9: ratio = 1.576555 (numerator 1.20165e+08, denominator 7.62202e+07) UNITLESS
  rep10: ratio = 1.497911 (numerator 1.20431e+08, denominator 8.03995e+07) UNITLESS
  rep11: ratio = 1.586023 (numerator 1.21731e+08, denominator 7.67525e+07) UNITLESS
  rep12: ratio = 1.537296 (numerator 1.21843e+08, denominator 7.92583e+07) UNITLESS
  rep13: ratio = 1.466868 (numerator 1.21157e+08, denominator 8.25955e+07) UNITLESS
  rep14: ratio = 1.556905 (numerator 1.24079e+08, denominator 7.9696e+07) UNITLESS
  rep15: ratio = 1.570594 (numerator 1.23279e+08, denominator 7.84918e+07) UNITLESS
  rep16: ratio = 1.370038 (numerator 1.23212e+08, denominator 8.99335e+07) UNITLESS
  rep17: ratio = 1.535257 (numerator 1.22147e+08, denominator 7.95613e+07) UNITLESS
  rep18: ratio = 1.548420 (numerator 1.25002e+08, denominator 8.07289e+07) UNITLESS
  rep19: ratio = 1.532320 (numerator 1.2342e+08, denominator 8.05443e+07) UNITLESS
  rep20: ratio = 1.543832 (numerator 1.21764e+08, denominator 7.88711e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.556623
  median of the per-rep paired ratios = 1.548575
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.512664, 1.601859]
  reps outside median ±20% of family f0 OFF/mi (window [0.8 x 1.548575, 1.2 x 1.548575] = [1.238860, 1.858290]): rep3 ratio 1.935138
  median with outliers (20 reps) = 1.548575; median without them (19 reps) = 1.548420 (descriptive sensitivity only, NO threshold)


family f0 OFF_control/OFF (f0 OFF_control/OFF: repeatability control, CI SHOULD cover 1.0; no threshold):
  rep1: ratio = 0.991654 (numerator 1.2053e+08, denominator 1.21545e+08) UNITLESS
  rep2: ratio = 1.014746 (numerator 1.21187e+08, denominator 1.19425e+08) UNITLESS
  rep3: ratio = 0.800400 (numerator 1.19955e+08, denominator 1.49869e+08) UNITLESS
  rep4: ratio = 1.003789 (numerator 1.21058e+08, denominator 1.20601e+08) UNITLESS
  rep5: ratio = 1.049846 (numerator 1.25917e+08, denominator 1.19938e+08) UNITLESS
  rep6: ratio = 0.996926 (numerator 1.20304e+08, denominator 1.20675e+08) UNITLESS
  rep7: ratio = 1.001598 (numerator 1.20137e+08, denominator 1.19946e+08) UNITLESS
  rep8: ratio = 1.011817 (numerator 1.22358e+08, denominator 1.20929e+08) UNITLESS
  rep9: ratio = 0.991221 (numerator 1.1911e+08, denominator 1.20165e+08) UNITLESS
  rep10: ratio = 1.048761 (numerator 1.26304e+08, denominator 1.20431e+08) UNITLESS
  rep11: ratio = 1.017495 (numerator 1.23861e+08, denominator 1.21731e+08) UNITLESS
  rep12: ratio = 1.009973 (numerator 1.23059e+08, denominator 1.21843e+08) UNITLESS
  rep13: ratio = 1.003762 (numerator 1.21612e+08, denominator 1.21157e+08) UNITLESS
  rep14: ratio = 0.995547 (numerator 1.23527e+08, denominator 1.24079e+08) UNITLESS
  rep15: ratio = 0.997378 (numerator 1.22956e+08, denominator 1.23279e+08) UNITLESS
  rep16: ratio = 0.998378 (numerator 1.23012e+08, denominator 1.23212e+08) UNITLESS
  rep17: ratio = 0.998510 (numerator 1.21965e+08, denominator 1.22147e+08) UNITLESS
  rep18: ratio = 0.981541 (numerator 1.22695e+08, denominator 1.25002e+08) UNITLESS
  rep19: ratio = 1.000695 (numerator 1.23505e+08, denominator 1.2342e+08) UNITLESS
  rep20: ratio = 1.020326 (numerator 1.24239e+08, denominator 1.21764e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.995416
  median of the per-rep paired ratios = 1.001147
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.970551, 1.020917]
  reps outside median ±20% of family f0 OFF_control/OFF (window [0.8 x 1.001147, 1.2 x 1.001147] = [0.800917, 1.201376]): rep3 ratio 0.800400
  median with outliers (20 reps) = 1.001147; median without them (19 reps) = 1.001598 (descriptive sensitivity only, NO threshold)


family f0 ON/OFF (f0 ON/OFF: diverted vs real route (no threshold)):
  rep1: ratio = 0.889080 (numerator 1.08063e+08, denominator 1.21545e+08) UNITLESS
  rep2: ratio = 0.879438 (numerator 1.05027e+08, denominator 1.19425e+08) UNITLESS
  rep3: ratio = 0.686941 (numerator 1.02951e+08, denominator 1.49869e+08) UNITLESS
  rep4: ratio = 0.864374 (numerator 1.04244e+08, denominator 1.20601e+08) UNITLESS
  rep5: ratio = 0.865419 (numerator 1.03797e+08, denominator 1.19938e+08) UNITLESS
  rep6: ratio = 0.851270 (numerator 1.02727e+08, denominator 1.20675e+08) UNITLESS
  rep7: ratio = 0.866720 (numerator 1.03959e+08, denominator 1.19946e+08) UNITLESS
  rep8: ratio = 0.877788 (numerator 1.0615e+08, denominator 1.20929e+08) UNITLESS
  rep9: ratio = 0.863341 (numerator 1.03744e+08, denominator 1.20165e+08) UNITLESS
  rep10: ratio = 0.873545 (numerator 1.05202e+08, denominator 1.20431e+08) UNITLESS
  rep11: ratio = 0.860585 (numerator 1.0476e+08, denominator 1.21731e+08) UNITLESS
  rep12: ratio = 0.868548 (numerator 1.05827e+08, denominator 1.21843e+08) UNITLESS
  rep13: ratio = 0.880520 (numerator 1.06681e+08, denominator 1.21157e+08) UNITLESS
  rep14: ratio = 0.858951 (numerator 1.06578e+08, denominator 1.24079e+08) UNITLESS
  rep15: ratio = 0.866423 (numerator 1.06812e+08, denominator 1.23279e+08) UNITLESS
  rep16: ratio = 0.840416 (numerator 1.0355e+08, denominator 1.23212e+08) UNITLESS
  rep17: ratio = 0.858757 (numerator 1.04895e+08, denominator 1.22147e+08) UNITLESS
  rep18: ratio = 0.856900 (numerator 1.07114e+08, denominator 1.25002e+08) UNITLESS
  rep19: ratio = 0.873739 (numerator 1.07837e+08, denominator 1.2342e+08) UNITLESS
  rep20: ratio = 0.860454 (numerator 1.04772e+08, denominator 1.21764e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.856074
  median of the per-rep paired ratios = 0.864896
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.834962, 0.877720]
  reps outside median ±20% of family f0 ON/OFF (window [0.8 x 0.864896, 1.2 x 0.864896] = [0.691917, 1.037875]): rep3 ratio 0.686941
  median with outliers (20 reps) = 0.864896; median without them (19 reps) = 0.865419 (descriptive sensitivity only, NO threshold)
  descriptive in-window flush share of f0 ON/OFF (1 - ON/OFF geomean); a window-TIME share, NOT an eliminated-work claim = 14.3926% (numerator 0.143926, denominator 1)


family f1 ON/mi (f1 ON/mi: sefer_on / mi (decision metric = free_only_ns for F0, full window otherwise; no threshold outside F0 ON/mi)):
  rep1: ratio = 1.419964 (numerator 1.34091e+08, denominator 9.44328e+07) UNITLESS
  rep2: ratio = 1.386335 (numerator 1.29763e+08, denominator 9.36017e+07) UNITLESS
  rep3: ratio = 1.386225 (numerator 1.30355e+08, denominator 9.40362e+07) UNITLESS
  rep4: ratio = 1.376584 (numerator 1.32125e+08, denominator 9.59803e+07) UNITLESS
  rep5: ratio = 1.381916 (numerator 1.31719e+08, denominator 9.5316e+07) UNITLESS
  rep6: ratio = 1.390259 (numerator 1.34555e+08, denominator 9.67844e+07) UNITLESS
  rep7: ratio = 1.363928 (numerator 1.33343e+08, denominator 9.7764e+07) UNITLESS
  rep8: ratio = 1.407377 (numerator 1.36599e+08, denominator 9.70593e+07) UNITLESS
  rep9: ratio = 1.422497 (numerator 1.36275e+08, denominator 9.58002e+07) UNITLESS
  rep10: ratio = 1.349619 (numerator 1.28295e+08, denominator 9.506e+07) UNITLESS
  rep11: ratio = 1.789214 (numerator 1.69708e+08, denominator 9.48504e+07) UNITLESS
  rep12: ratio = 1.380508 (numerator 1.33426e+08, denominator 9.66499e+07) UNITLESS
  rep13: ratio = 1.375608 (numerator 1.31343e+08, denominator 9.54796e+07) UNITLESS
  rep14: ratio = 1.357965 (numerator 1.30019e+08, denominator 9.57455e+07) UNITLESS
  rep15: ratio = 1.427029 (numerator 1.32963e+08, denominator 9.31745e+07) UNITLESS
  rep16: ratio = 1.404917 (numerator 1.3099e+08, denominator 9.32367e+07) UNITLESS
  rep17: ratio = 1.393649 (numerator 1.31081e+08, denominator 9.40562e+07) UNITLESS
  rep18: ratio = 1.371738 (numerator 1.31208e+08, denominator 9.5651e+07) UNITLESS
  rep19: ratio = 1.398734 (numerator 1.31732e+08, denominator 9.41794e+07) UNITLESS
  rep20: ratio = 1.373662 (numerator 1.30556e+08, denominator 9.5042e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.405405
  median of the per-rep paired ratios = 1.386280
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.367257, 1.444618]
  reps outside median ±20% of family f1 ON/mi (window [0.8 x 1.386280, 1.2 x 1.386280] = [1.109024, 1.663536]): rep11 ratio 1.789214
  median with outliers (20 reps) = 1.386280; median without them (19 reps) = 1.386225 (descriptive sensitivity only, NO threshold)


family f1 OFF/mi (f1 OFF/mi: sefer_off / mi window ns (real route vs mi; no threshold)):
  rep1: ratio = 1.654846 (numerator 1.56272e+08, denominator 9.44328e+07) UNITLESS
  rep2: ratio = 1.582132 (numerator 1.4809e+08, denominator 9.36017e+07) UNITLESS
  rep3: ratio = 1.583612 (numerator 1.48917e+08, denominator 9.40362e+07) UNITLESS
  rep4: ratio = 1.577190 (numerator 1.51379e+08, denominator 9.59803e+07) UNITLESS
  rep5: ratio = 1.572878 (numerator 1.4992e+08, denominator 9.5316e+07) UNITLESS
  rep6: ratio = 1.541061 (numerator 1.49151e+08, denominator 9.67844e+07) UNITLESS
  rep7: ratio = 1.560316 (numerator 1.52543e+08, denominator 9.7764e+07) UNITLESS
  rep8: ratio = 1.582146 (numerator 1.53562e+08, denominator 9.70593e+07) UNITLESS
  rep9: ratio = 1.575735 (numerator 1.50956e+08, denominator 9.58002e+07) UNITLESS
  rep10: ratio = 1.541382 (numerator 1.46524e+08, denominator 9.506e+07) UNITLESS
  rep11: ratio = 1.580690 (numerator 1.49929e+08, denominator 9.48504e+07) UNITLESS
  rep12: ratio = 1.527359 (numerator 1.47619e+08, denominator 9.66499e+07) UNITLESS
  rep13: ratio = 1.588980 (numerator 1.51715e+08, denominator 9.54796e+07) UNITLESS
  rep14: ratio = 1.553729 (numerator 1.48763e+08, denominator 9.57455e+07) UNITLESS
  rep15: ratio = 1.564936 (numerator 1.45812e+08, denominator 9.31745e+07) UNITLESS
  rep16: ratio = 1.589284 (numerator 1.4818e+08, denominator 9.32367e+07) UNITLESS
  rep17: ratio = 1.581174 (numerator 1.48719e+08, denominator 9.40562e+07) UNITLESS
  rep18: ratio = 1.560954 (numerator 1.49307e+08, denominator 9.5651e+07) UNITLESS
  rep19: ratio = 1.573485 (numerator 1.4819e+08, denominator 9.41794e+07) UNITLESS
  rep20: ratio = 1.557824 (numerator 1.48059e+08, denominator 9.5042e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.572286
  median of the per-rep paired ratios = 1.574610
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.560338, 1.584325]
  reps outside median ±20% of family f1 OFF/mi (window [0.8 x 1.574610, 1.2 x 1.574610] = [1.259688, 1.889532]): none
  median (no reps excluded) = 1.574610


family f1 OFF_control/OFF (f1 OFF_control/OFF: repeatability control, CI SHOULD cover 1.0; no threshold):
  rep1: ratio = 0.982401 (numerator 1.53521e+08, denominator 1.56272e+08) UNITLESS
  rep2: ratio = 0.985860 (numerator 1.45996e+08, denominator 1.4809e+08) UNITLESS
  rep3: ratio = 1.013095 (numerator 1.50867e+08, denominator 1.48917e+08) UNITLESS
  rep4: ratio = 0.991535 (numerator 1.50098e+08, denominator 1.51379e+08) UNITLESS
  rep5: ratio = 1.014499 (numerator 1.52094e+08, denominator 1.4992e+08) UNITLESS
  rep6: ratio = 1.007195 (numerator 1.50224e+08, denominator 1.49151e+08) UNITLESS
  rep7: ratio = 1.008532 (numerator 1.53844e+08, denominator 1.52543e+08) UNITLESS
  rep8: ratio = 0.976337 (numerator 1.49928e+08, denominator 1.53562e+08) UNITLESS
  rep9: ratio = 1.008489 (numerator 1.52237e+08, denominator 1.50956e+08) UNITLESS
  rep10: ratio = 1.006163 (numerator 1.47427e+08, denominator 1.46524e+08) UNITLESS
  rep11: ratio = 1.255322 (numerator 1.88209e+08, denominator 1.49929e+08) UNITLESS
  rep12: ratio = 1.017189 (numerator 1.50157e+08, denominator 1.47619e+08) UNITLESS
  rep13: ratio = 0.992090 (numerator 1.50515e+08, denominator 1.51715e+08) UNITLESS
  rep14: ratio = 0.986094 (numerator 1.46694e+08, denominator 1.48763e+08) UNITLESS
  rep15: ratio = 1.008983 (numerator 1.47122e+08, denominator 1.45812e+08) UNITLESS
  rep16: ratio = 1.002533 (numerator 1.48555e+08, denominator 1.4818e+08) UNITLESS
  rep17: ratio = 0.994956 (numerator 1.47969e+08, denominator 1.48719e+08) UNITLESS
  rep18: ratio = 0.994718 (numerator 1.48518e+08, denominator 1.49307e+08) UNITLESS
  rep19: ratio = 1.003179 (numerator 1.48661e+08, denominator 1.4819e+08) UNITLESS
  rep20: ratio = 1.002842 (numerator 1.48479e+08, denominator 1.48059e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.011205
  median of the per-rep paired ratios = 1.003010
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.986815, 1.036197]
  reps outside median ±20% of family f1 OFF_control/OFF (window [0.8 x 1.003010, 1.2 x 1.003010] = [0.802408, 1.203612]): rep11 ratio 1.255322
  median with outliers (20 reps) = 1.003010; median without them (19 reps) = 1.002842 (descriptive sensitivity only, NO threshold)


family f1 ON/OFF (f1 ON/OFF: diverted vs real route (no threshold)):
  rep1: ratio = 0.858064 (numerator 1.34091e+08, denominator 1.56272e+08) UNITLESS
  rep2: ratio = 0.876245 (numerator 1.29763e+08, denominator 1.4809e+08) UNITLESS
  rep3: ratio = 0.875356 (numerator 1.30355e+08, denominator 1.48917e+08) UNITLESS
  rep4: ratio = 0.872808 (numerator 1.32125e+08, denominator 1.51379e+08) UNITLESS
  rep5: ratio = 0.878591 (numerator 1.31719e+08, denominator 1.4992e+08) UNITLESS
  rep6: ratio = 0.902144 (numerator 1.34555e+08, denominator 1.49151e+08) UNITLESS
  rep7: ratio = 0.874136 (numerator 1.33343e+08, denominator 1.52543e+08) UNITLESS
  rep8: ratio = 0.889537 (numerator 1.36599e+08, denominator 1.53562e+08) UNITLESS
  rep9: ratio = 0.902751 (numerator 1.36275e+08, denominator 1.50956e+08) UNITLESS
  rep10: ratio = 0.875590 (numerator 1.28295e+08, denominator 1.46524e+08) UNITLESS
  rep11: ratio = 1.131920 (numerator 1.69708e+08, denominator 1.49929e+08) UNITLESS
  rep12: ratio = 0.903853 (numerator 1.33426e+08, denominator 1.47619e+08) UNITLESS
  rep13: ratio = 0.865718 (numerator 1.31343e+08, denominator 1.51715e+08) UNITLESS
  rep14: ratio = 0.874004 (numerator 1.30019e+08, denominator 1.48763e+08) UNITLESS
  rep15: ratio = 0.911877 (numerator 1.32963e+08, denominator 1.45812e+08) UNITLESS
  rep16: ratio = 0.883994 (numerator 1.3099e+08, denominator 1.4818e+08) UNITLESS
  rep17: ratio = 0.881401 (numerator 1.31081e+08, denominator 1.48719e+08) UNITLESS
  rep18: ratio = 0.878782 (numerator 1.31208e+08, denominator 1.49307e+08) UNITLESS
  rep19: ratio = 0.888940 (numerator 1.31732e+08, denominator 1.4819e+08) UNITLESS
  rep20: ratio = 0.881783 (numerator 1.30556e+08, denominator 1.48059e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.893861
  median of the per-rep paired ratios = 0.880092
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.870070, 0.918303]
  reps outside median ±20% of family f1 ON/OFF (window [0.8 x 0.880092, 1.2 x 0.880092] = [0.704073, 1.056110]): rep11 ratio 1.131920
  median with outliers (20 reps) = 0.880092; median without them (19 reps) = 0.878782 (descriptive sensitivity only, NO threshold)
  descriptive in-window flush share of f1 ON/OFF (1 - ON/OFF geomean); a window-TIME share, NOT an eliminated-work claim = 10.6139% (numerator 0.106139, denominator 1)

### Window-split descriptive families (amendment fields full_window_ns / sample_ns / free_only_ns, shuffle_ns; paired across the same label pairs; NO threshold)


family f0 full_window_ns ON/mi (f0 full_window_ns ON/mi (descriptive; no threshold)):
  rep1: ratio = 1.417202 (numerator 1.08063e+08, denominator 7.6251e+07) UNITLESS
  rep2: ratio = 1.345921 (numerator 1.05027e+08, denominator 7.80338e+07) UNITLESS
  rep3: ratio = 1.329325 (numerator 1.02951e+08, denominator 7.74462e+07) UNITLESS
  rep4: ratio = 1.360408 (numerator 1.04244e+08, denominator 7.66272e+07) UNITLESS
  rep5: ratio = 1.363968 (numerator 1.03797e+08, denominator 7.60991e+07) UNITLESS
  rep6: ratio = 1.316349 (numerator 1.02727e+08, denominator 7.80396e+07) UNITLESS
  rep7: ratio = 1.342315 (numerator 1.03959e+08, denominator 7.74477e+07) UNITLESS
  rep8: ratio = 1.372416 (numerator 1.0615e+08, denominator 7.73455e+07) UNITLESS
  rep9: ratio = 1.361105 (numerator 1.03744e+08, denominator 7.62202e+07) UNITLESS
  rep10: ratio = 1.308492 (numerator 1.05202e+08, denominator 8.03995e+07) UNITLESS
  rep11: ratio = 1.364908 (numerator 1.0476e+08, denominator 7.67525e+07) UNITLESS
  rep12: ratio = 1.335216 (numerator 1.05827e+08, denominator 7.92583e+07) UNITLESS
  rep13: ratio = 1.291607 (numerator 1.06681e+08, denominator 8.25955e+07) UNITLESS
  rep14: ratio = 1.337304 (numerator 1.06578e+08, denominator 7.9696e+07) UNITLESS
  rep15: ratio = 1.360799 (numerator 1.06812e+08, denominator 7.84918e+07) UNITLESS
  rep16: ratio = 1.151402 (numerator 1.0355e+08, denominator 8.99335e+07) UNITLESS
  rep17: ratio = 1.318412 (numerator 1.04895e+08, denominator 7.95613e+07) UNITLESS
  rep18: ratio = 1.326842 (numerator 1.07114e+08, denominator 8.07289e+07) UNITLESS
  rep19: ratio = 1.338848 (numerator 1.07837e+08, denominator 8.05443e+07) UNITLESS
  rep20: ratio = 1.328396 (numerator 1.04772e+08, denominator 7.88711e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.332585
  median of the per-rep paired ratios = 1.338076
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.307933, 1.357701]
  reps outside median ±20% of family f0 full_window_ns ON/mi (window [0.8 x 1.338076, 1.2 x 1.338076] = [1.070461, 1.605691]): none
  median (no reps excluded) = 1.338076

family f0 sample_ns ON/mi (f0 sample_ns ON/mi (descriptive; no threshold)):
  rep1: ratio = 2.383784 (numerator 2.31332e+06, denominator 970442) UNITLESS
  rep2: ratio = 1.733041 (numerator 1.72267e+06, denominator 994017) UNITLESS
  rep3: ratio = 1.795174 (numerator 1.74107e+06, denominator 969861) UNITLESS
  rep4: ratio = 1.760962 (numerator 1.70492e+06, denominator 968178) UNITLESS
  rep5: ratio = 1.770047 (numerator 1.6994e+06, denominator 960086) UNITLESS
  rep6: ratio = 1.810093 (numerator 1.74579e+06, denominator 964473) UNITLESS
  rep7: ratio = 1.778770 (numerator 1.7252e+06, denominator 969881) UNITLESS
  rep8: ratio = 1.813044 (numerator 1.75457e+06, denominator 967747) UNITLESS
  rep9: ratio = 1.703884 (numerator 1.68486e+06, denominator 988838) UNITLESS
  rep10: ratio = 1.779454 (numerator 1.74058e+06, denominator 978153) UNITLESS
  rep11: ratio = 1.778111 (numerator 1.72705e+06, denominator 971283) UNITLESS
  rep12: ratio = 1.188034 (numerator 1.71964e+06, denominator 1.44746e+06) UNITLESS
  rep13: ratio = 1.791247 (numerator 1.75073e+06, denominator 977382) UNITLESS
  rep14: ratio = 1.805022 (numerator 1.7657e+06, denominator 978213) UNITLESS
  rep15: ratio = 1.849163 (numerator 1.7731e+06, denominator 958864) UNITLESS
  rep16: ratio = 1.278945 (numerator 1.67887e+06, denominator 1.3127e+06) UNITLESS
  rep17: ratio = 1.763921 (numerator 1.73586e+06, denominator 984092) UNITLESS
  rep18: ratio = 1.818250 (numerator 1.77945e+06, denominator 978663) UNITLESS
  rep19: ratio = 1.749965 (numerator 1.75322e+06, denominator 1.00186e+06) UNITLESS
  rep20: ratio = 1.760353 (numerator 1.73473e+06, denominator 985443) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.740782
  median of the per-rep paired ratios = 1.778440
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.633019, 1.855656]
  reps outside median ±20% of family f0 sample_ns ON/mi (window [0.8 x 1.778440, 1.2 x 1.778440] = [1.422752, 2.134128]): rep1 ratio 2.383784, rep12 ratio 1.188034, rep16 ratio 1.278945
  median with outliers (20 reps) = 1.778440; median without them (17 reps) = 1.778770 (descriptive sensitivity only, NO threshold)

family f0 free_only_ns ON/mi (f0 free_only_ns ON/mi (descriptive; no threshold)):
  rep1: ratio = 1.450793 (numerator 9.01779e+07, denominator 6.21577e+07) UNITLESS
  rep2: ratio = 1.413419 (numerator 9.00675e+07, denominator 6.37231e+07) UNITLESS
  rep3: ratio = 1.405530 (numerator 8.86821e+07, denominator 6.30952e+07) UNITLESS
  rep4: ratio = 1.422253 (numerator 8.91044e+07, denominator 6.26502e+07) UNITLESS
  rep5: ratio = 1.426438 (numerator 8.87538e+07, denominator 6.22206e+07) UNITLESS
  rep6: ratio = 1.407182 (numerator 8.82457e+07, denominator 6.27109e+07) UNITLESS
  rep7: ratio = 1.418549 (numerator 8.8988e+07, denominator 6.27317e+07) UNITLESS
  rep8: ratio = 1.430002 (numerator 8.93024e+07, denominator 6.24491e+07) UNITLESS
  rep9: ratio = 1.429835 (numerator 8.93202e+07, denominator 6.24689e+07) UNITLESS
  rep10: ratio = 1.378085 (numerator 8.91893e+07, denominator 6.47197e+07) UNITLESS
  rep11: ratio = 1.427856 (numerator 8.98174e+07, denominator 6.29037e+07) UNITLESS
  rep12: ratio = 1.418187 (numerator 9.06975e+07, denominator 6.39531e+07) UNITLESS
  rep13: ratio = 1.333321 (numerator 8.98725e+07, denominator 6.7405e+07) UNITLESS
  rep14: ratio = 1.421879 (numerator 9.08558e+07, denominator 6.38984e+07) UNITLESS
  rep15: ratio = 1.427548 (numerator 9.07938e+07, denominator 6.36012e+07) UNITLESS
  rep16: ratio = 1.266341 (numerator 8.88384e+07, denominator 7.01536e+07) UNITLESS
  rep17: ratio = 1.409705 (numerator 8.97851e+07, denominator 6.36907e+07) UNITLESS
  rep18: ratio = 1.400976 (numerator 8.9622e+07, denominator 6.39711e+07) UNITLESS
  rep19: ratio = 1.405123 (numerator 9.09285e+07, denominator 6.47121e+07) UNITLESS
  rep20: ratio = 1.398332 (numerator 8.91201e+07, denominator 6.37331e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.403990
  median of the per-rep paired ratios = 1.415803
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.384562, 1.423691]
  reps outside median ±20% of family f0 free_only_ns ON/mi (window [0.8 x 1.415803, 1.2 x 1.415803] = [1.132643, 1.698964]): none
  median (no reps excluded) = 1.415803

family f0 shuffle_ns ON/mi (f0 shuffle_ns ON/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.186608 (numerator 1.55705e+07, denominator 1.31219e+07) UNITLESS
  rep2: ratio = 0.994024 (numerator 1.3236e+07, denominator 1.33156e+07) UNITLESS
  rep3: ratio = 0.936241 (numerator 1.2527e+07, denominator 1.33801e+07) UNITLESS
  rep4: ratio = 1.032746 (numerator 1.34339e+07, denominator 1.30079e+07) UNITLESS
  rep5: ratio = 1.032852 (numerator 1.33418e+07, denominator 1.29174e+07) UNITLESS
  rep6: ratio = 0.886633 (numerator 1.27349e+07, denominator 1.43632e+07) UNITLESS
  rep7: ratio = 0.963616 (numerator 1.3245e+07, denominator 1.37451e+07) UNITLESS
  rep8: ratio = 1.083600 (numerator 1.50917e+07, denominator 1.39274e+07) UNITLESS
  rep9: ratio = 0.998133 (numerator 1.27376e+07, denominator 1.27614e+07) UNITLESS
  rep10: ratio = 0.970788 (numerator 1.42712e+07, denominator 1.47007e+07) UNITLESS
  rep11: ratio = 1.026238 (numerator 1.32145e+07, denominator 1.28766e+07) UNITLESS
  rep12: ratio = 0.967686 (numerator 1.34087e+07, denominator 1.38565e+07) UNITLESS
  rep13: ratio = 1.059416 (numerator 1.50565e+07, denominator 1.42121e+07) UNITLESS
  rep14: ratio = 0.941773 (numerator 1.39552e+07, denominator 1.4818e+07) UNITLESS
  rep15: ratio = 1.022446 (numerator 1.42434e+07, denominator 1.39307e+07) UNITLESS
  rep16: ratio = 0.705694 (numerator 1.30312e+07, denominator 1.84658e+07) UNITLESS
  rep17: ratio = 0.898357 (numerator 1.33724e+07, denominator 1.48854e+07) UNITLESS
  rep18: ratio = 0.995808 (numerator 1.5712e+07, denominator 1.57781e+07) UNITLESS
  rep19: ratio = 1.021890 (numerator 1.51537e+07, denominator 1.48291e+07) UNITLESS
  rep20: ratio = 0.983393 (numerator 1.39164e+07, denominator 1.41514e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.980840
  median of the per-rep paired ratios = 0.994916
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.935493, 1.028385]
  reps outside median ±20% of family f0 shuffle_ns ON/mi (window [0.8 x 0.994916, 1.2 x 0.994916] = [0.795933, 1.193899]): rep16 ratio 0.705694
  median with outliers (20 reps) = 0.994916; median without them (19 reps) = 0.995808 (descriptive sensitivity only, NO threshold)

family f0 shuffle_ns OFF/mi (f0 shuffle_ns OFF/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.051582 (numerator 1.37987e+07, denominator 1.31219e+07) UNITLESS
  rep2: ratio = 0.965130 (numerator 1.28513e+07, denominator 1.33156e+07) UNITLESS
  rep3: ratio = 0.968409 (numerator 1.29575e+07, denominator 1.33801e+07) UNITLESS
  rep4: ratio = 1.016768 (numerator 1.32261e+07, denominator 1.30079e+07) UNITLESS
  rep5: ratio = 1.009139 (numerator 1.30355e+07, denominator 1.29174e+07) UNITLESS
  rep6: ratio = 0.988229 (numerator 1.41941e+07, denominator 1.43632e+07) UNITLESS
  rep7: ratio = 0.975402 (numerator 1.3407e+07, denominator 1.37451e+07) UNITLESS
  rep8: ratio = 1.006453 (numerator 1.40173e+07, denominator 1.39274e+07) UNITLESS
  rep9: ratio = 1.026605 (numerator 1.31009e+07, denominator 1.27614e+07) UNITLESS
  rep10: ratio = 0.877264 (numerator 1.28964e+07, denominator 1.47007e+07) UNITLESS
  rep11: ratio = 1.074300 (numerator 1.38334e+07, denominator 1.28766e+07) UNITLESS
  rep12: ratio = 0.993664 (numerator 1.37687e+07, denominator 1.38565e+07) UNITLESS
  rep13: ratio = 0.960162 (numerator 1.36459e+07, denominator 1.42121e+07) UNITLESS
  rep14: ratio = 1.001093 (numerator 1.48342e+07, denominator 1.4818e+07) UNITLESS
  rep15: ratio = 1.028697 (numerator 1.43305e+07, denominator 1.39307e+07) UNITLESS
  rep16: ratio = 0.786939 (numerator 1.45314e+07, denominator 1.84658e+07) UNITLESS
  rep17: ratio = 0.928085 (numerator 1.38149e+07, denominator 1.48854e+07) UNITLESS
  rep18: ratio = 0.819230 (numerator 1.29259e+07, denominator 1.57781e+07) UNITLESS
  rep19: ratio = 1.016930 (numerator 1.50802e+07, denominator 1.48291e+07) UNITLESS
  rep20: ratio = 1.013823 (numerator 1.4347e+07, denominator 1.41514e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.972600
  median of the per-rep paired ratios = 0.997378
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.937204, 1.009334]
  reps outside median ±20% of family f0 shuffle_ns OFF/mi (window [0.8 x 0.997378, 1.2 x 0.997378] = [0.797903, 1.196854]): rep16 ratio 0.786939
  median with outliers (20 reps) = 0.997378; median without them (19 reps) = 1.001093 (descriptive sensitivity only, NO threshold)

family f0 shuffle_ns OFF_control/OFF (f0 shuffle_ns OFF_control/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 0.945652 (numerator 1.30488e+07, denominator 1.37987e+07) UNITLESS
  rep2: ratio = 1.006852 (numerator 1.29394e+07, denominator 1.28513e+07) UNITLESS
  rep3: ratio = 1.012478 (numerator 1.31191e+07, denominator 1.29575e+07) UNITLESS
  rep4: ratio = 0.964912 (numerator 1.2762e+07, denominator 1.32261e+07) UNITLESS
  rep5: ratio = 1.013107 (numerator 1.32063e+07, denominator 1.30355e+07) UNITLESS
  rep6: ratio = 0.950922 (numerator 1.34975e+07, denominator 1.41941e+07) UNITLESS
  rep7: ratio = 0.970522 (numerator 1.30118e+07, denominator 1.3407e+07) UNITLESS
  rep8: ratio = 1.070076 (numerator 1.49996e+07, denominator 1.40173e+07) UNITLESS
  rep9: ratio = 0.995325 (numerator 1.30396e+07, denominator 1.31009e+07) UNITLESS
  rep10: ratio = 1.193450 (numerator 1.53912e+07, denominator 1.28964e+07) UNITLESS
  rep11: ratio = 1.057359 (numerator 1.46268e+07, denominator 1.38334e+07) UNITLESS
  rep12: ratio = 1.040499 (numerator 1.43263e+07, denominator 1.37687e+07) UNITLESS
  rep13: ratio = 1.016700 (numerator 1.38738e+07, denominator 1.36459e+07) UNITLESS
  rep14: ratio = 0.981958 (numerator 1.45665e+07, denominator 1.48342e+07) UNITLESS
  rep15: ratio = 1.064670 (numerator 1.52572e+07, denominator 1.43305e+07) UNITLESS
  rep16: ratio = 1.053471 (numerator 1.53084e+07, denominator 1.45314e+07) UNITLESS
  rep17: ratio = 0.996230 (numerator 1.37628e+07, denominator 1.38149e+07) UNITLESS
  rep18: ratio = 1.137801 (numerator 1.47071e+07, denominator 1.29259e+07) UNITLESS
  rep19: ratio = 0.932557 (numerator 1.40631e+07, denominator 1.50802e+07) UNITLESS
  rep20: ratio = 1.140200 (numerator 1.63585e+07, denominator 1.4347e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.025089
  median of the per-rep paired ratios = 1.012792
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.993957, 1.057195]
  reps outside median ±20% of family f0 shuffle_ns OFF_control/OFF (window [0.8 x 1.012792, 1.2 x 1.012792] = [0.810234, 1.215351]): none
  median (no reps excluded) = 1.012792

family f0 shuffle_ns ON/OFF (f0 shuffle_ns ON/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.128403 (numerator 1.55705e+07, denominator 1.37987e+07) UNITLESS
  rep2: ratio = 1.029938 (numerator 1.3236e+07, denominator 1.28513e+07) UNITLESS
  rep3: ratio = 0.966782 (numerator 1.2527e+07, denominator 1.29575e+07) UNITLESS
  rep4: ratio = 1.015715 (numerator 1.34339e+07, denominator 1.32261e+07) UNITLESS
  rep5: ratio = 1.023498 (numerator 1.33418e+07, denominator 1.30355e+07) UNITLESS
  rep6: ratio = 0.897194 (numerator 1.27349e+07, denominator 1.41941e+07) UNITLESS
  rep7: ratio = 0.987917 (numerator 1.3245e+07, denominator 1.3407e+07) UNITLESS
  rep8: ratio = 1.076652 (numerator 1.50917e+07, denominator 1.40173e+07) UNITLESS
  rep9: ratio = 0.972266 (numerator 1.27376e+07, denominator 1.31009e+07) UNITLESS
  rep10: ratio = 1.106609 (numerator 1.42712e+07, denominator 1.28964e+07) UNITLESS
  rep11: ratio = 0.955262 (numerator 1.32145e+07, denominator 1.38334e+07) UNITLESS
  rep12: ratio = 0.973857 (numerator 1.34087e+07, denominator 1.37687e+07) UNITLESS
  rep13: ratio = 1.103372 (numerator 1.50565e+07, denominator 1.36459e+07) UNITLESS
  rep14: ratio = 0.940744 (numerator 1.39552e+07, denominator 1.48342e+07) UNITLESS
  rep15: ratio = 0.993924 (numerator 1.42434e+07, denominator 1.43305e+07) UNITLESS
  rep16: ratio = 0.896758 (numerator 1.30312e+07, denominator 1.45314e+07) UNITLESS
  rep17: ratio = 0.967968 (numerator 1.33724e+07, denominator 1.38149e+07) UNITLESS
  rep18: ratio = 1.215540 (numerator 1.5712e+07, denominator 1.29259e+07) UNITLESS
  rep19: ratio = 1.004878 (numerator 1.51537e+07, denominator 1.50802e+07) UNITLESS
  rep20: ratio = 0.969985 (numerator 1.39164e+07, denominator 1.4347e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.008471
  median of the per-rep paired ratios = 0.990920
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.972782, 1.045471]
  reps outside median ±20% of family f0 shuffle_ns ON/OFF (window [0.8 x 0.990920, 1.2 x 0.990920] = [0.792736, 1.189104]): rep18 ratio 1.215540
  median with outliers (20 reps) = 0.990920; median without them (19 reps) = 0.987917 (descriptive sensitivity only, NO threshold)

family f0 full_window_ns OFF/mi (f0 full_window_ns OFF/mi (descriptive; no threshold)):
  rep1: ratio = 1.594010 (numerator 1.21545e+08, denominator 7.6251e+07) UNITLESS
  rep2: ratio = 1.530433 (numerator 1.19425e+08, denominator 7.80338e+07) UNITLESS
  rep3: ratio = 1.935138 (numerator 1.49869e+08, denominator 7.74462e+07) UNITLESS
  rep4: ratio = 1.573866 (numerator 1.20601e+08, denominator 7.66272e+07) UNITLESS
  rep5: ratio = 1.576079 (numerator 1.19938e+08, denominator 7.60991e+07) UNITLESS
  rep6: ratio = 1.546335 (numerator 1.20675e+08, denominator 7.80396e+07) UNITLESS
  rep7: ratio = 1.548730 (numerator 1.19946e+08, denominator 7.74477e+07) UNITLESS
  rep8: ratio = 1.563492 (numerator 1.20929e+08, denominator 7.73455e+07) UNITLESS
  rep9: ratio = 1.576555 (numerator 1.20165e+08, denominator 7.62202e+07) UNITLESS
  rep10: ratio = 1.497911 (numerator 1.20431e+08, denominator 8.03995e+07) UNITLESS
  rep11: ratio = 1.586023 (numerator 1.21731e+08, denominator 7.67525e+07) UNITLESS
  rep12: ratio = 1.537296 (numerator 1.21843e+08, denominator 7.92583e+07) UNITLESS
  rep13: ratio = 1.466868 (numerator 1.21157e+08, denominator 8.25955e+07) UNITLESS
  rep14: ratio = 1.556905 (numerator 1.24079e+08, denominator 7.9696e+07) UNITLESS
  rep15: ratio = 1.570594 (numerator 1.23279e+08, denominator 7.84918e+07) UNITLESS
  rep16: ratio = 1.370038 (numerator 1.23212e+08, denominator 8.99335e+07) UNITLESS
  rep17: ratio = 1.535257 (numerator 1.22147e+08, denominator 7.95613e+07) UNITLESS
  rep18: ratio = 1.548420 (numerator 1.25002e+08, denominator 8.07289e+07) UNITLESS
  rep19: ratio = 1.532320 (numerator 1.2342e+08, denominator 8.05443e+07) UNITLESS
  rep20: ratio = 1.543832 (numerator 1.21764e+08, denominator 7.88711e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.556623
  median of the per-rep paired ratios = 1.548575
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.512664, 1.601859]
  reps outside median ±20% of family f0 full_window_ns OFF/mi (window [0.8 x 1.548575, 1.2 x 1.548575] = [1.238860, 1.858290]): rep3 ratio 1.935138
  median with outliers (20 reps) = 1.548575; median without them (19 reps) = 1.548420 (descriptive sensitivity only, NO threshold)

family f0 sample_ns OFF/mi (f0 sample_ns OFF/mi (descriptive; no threshold)):
  rep1: ratio = 1.317665 (numerator 1.27872e+06, denominator 970442) UNITLESS
  rep2: ratio = 1.265549 (numerator 1.25798e+06, denominator 994017) UNITLESS
  rep3: ratio = 1.316026 (numerator 1.27636e+06, denominator 969861) UNITLESS
  rep4: ratio = 1.312481 (numerator 1.27072e+06, denominator 968178) UNITLESS
  rep5: ratio = 1.323366 (numerator 1.27054e+06, denominator 960086) UNITLESS
  rep6: ratio = 1.304480 (numerator 1.25814e+06, denominator 964473) UNITLESS
  rep7: ratio = 1.317466 (numerator 1.27778e+06, denominator 969881) UNITLESS
  rep8: ratio = 1.312164 (numerator 1.26984e+06, denominator 967747) UNITLESS
  rep9: ratio = 1.290851 (numerator 1.27644e+06, denominator 988838) UNITLESS
  rep10: ratio = 1.286328 (numerator 1.25823e+06, denominator 978153) UNITLESS
  rep11: ratio = 1.331268 (numerator 1.29304e+06, denominator 971283) UNITLESS
  rep12: ratio = 0.882235 (numerator 1.277e+06, denominator 1.44746e+06) UNITLESS
  rep13: ratio = 1.328247 (numerator 1.2982e+06, denominator 977382) UNITLESS
  rep14: ratio = 1.336579 (numerator 1.30746e+06, denominator 978213) UNITLESS
  rep15: ratio = 1.342671 (numerator 1.28744e+06, denominator 958864) UNITLESS
  rep16: ratio = 0.968690 (numerator 1.2716e+06, denominator 1.3127e+06) UNITLESS
  rep17: ratio = 1.284773 (numerator 1.26434e+06, denominator 984092) UNITLESS
  rep18: ratio = 1.297794 (numerator 1.2701e+06, denominator 978663) UNITLESS
  rep19: ratio = 1.285782 (numerator 1.28817e+06, denominator 1.00186e+06) UNITLESS
  rep20: ratio = 1.273946 (numerator 1.2554e+06, denominator 985443) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.262429
  median of the per-rep paired ratios = 1.308322
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.199739, 1.328395]
  reps outside median ±20% of family f0 sample_ns OFF/mi (window [0.8 x 1.308322, 1.2 x 1.308322] = [1.046658, 1.569987]): rep12 ratio 0.882235, rep16 ratio 0.968690
  median with outliers (20 reps) = 1.308322; median without them (18 reps) = 1.312322 (descriptive sensitivity only, NO threshold)

family f0 free_only_ns OFF/mi (f0 free_only_ns OFF/mi (descriptive; no threshold)):
  rep1: ratio = 1.712839 (numerator 1.06466e+08, denominator 6.21577e+07) UNITLESS
  rep2: ratio = 1.652698 (numerator 1.05315e+08, denominator 6.37231e+07) UNITLESS
  rep3: ratio = 2.149680 (numerator 1.35634e+08, denominator 6.30952e+07) UNITLESS
  rep4: ratio = 1.693580 (numerator 1.06103e+08, denominator 6.26502e+07) UNITLESS
  rep5: ratio = 1.697686 (numerator 1.05631e+08, denominator 6.22206e+07) UNITLESS
  rep6: ratio = 1.677893 (numerator 1.05222e+08, denominator 6.27109e+07) UNITLESS
  rep7: ratio = 1.677935 (numerator 1.0526e+08, denominator 6.27317e+07) UNITLESS
  rep8: ratio = 1.691632 (numerator 1.05641e+08, denominator 6.24491e+07) UNITLESS
  rep9: ratio = 1.693428 (numerator 1.05787e+08, denominator 6.24689e+07) UNITLESS
  rep10: ratio = 1.642091 (numerator 1.06276e+08, denominator 6.47197e+07) UNITLESS
  rep11: ratio = 1.694715 (numerator 1.06604e+08, denominator 6.29037e+07) UNITLESS
  rep12: ratio = 1.669921 (numerator 1.06797e+08, denominator 6.39531e+07) UNITLESS
  rep13: ratio = 1.575723 (numerator 1.06212e+08, denominator 6.7405e+07) UNITLESS
  rep14: ratio = 1.689186 (numerator 1.07936e+08, denominator 6.38984e+07) UNITLESS
  rep15: ratio = 1.692731 (numerator 1.0766e+08, denominator 6.36012e+07) UNITLESS
  rep16: ratio = 1.531042 (numerator 1.07408e+08, denominator 7.01536e+07) UNITLESS
  rep17: ratio = 1.681042 (numerator 1.07067e+08, denominator 6.36907e+07) UNITLESS
  rep18: ratio = 1.732116 (numerator 1.10805e+08, denominator 6.39711e+07) UNITLESS
  rep19: ratio = 1.654253 (numerator 1.0705e+08, denominator 6.47121e+07) UNITLESS
  rep20: ratio = 1.665703 (numerator 1.0616e+08, denominator 6.37331e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.690409
  median of the per-rep paired ratios = 1.685114
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.641223, 1.741069]
  reps outside median ±20% of family f0 free_only_ns OFF/mi (window [0.8 x 1.685114, 1.2 x 1.685114] = [1.348091, 2.022137]): rep3 ratio 2.149680
  median with outliers (20 reps) = 1.685114; median without them (19 reps) = 1.681042 (descriptive sensitivity only, NO threshold)

family f0 shuffle_ns ON/mi (f0 shuffle_ns ON/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.186608 (numerator 1.55705e+07, denominator 1.31219e+07) UNITLESS
  rep2: ratio = 0.994024 (numerator 1.3236e+07, denominator 1.33156e+07) UNITLESS
  rep3: ratio = 0.936241 (numerator 1.2527e+07, denominator 1.33801e+07) UNITLESS
  rep4: ratio = 1.032746 (numerator 1.34339e+07, denominator 1.30079e+07) UNITLESS
  rep5: ratio = 1.032852 (numerator 1.33418e+07, denominator 1.29174e+07) UNITLESS
  rep6: ratio = 0.886633 (numerator 1.27349e+07, denominator 1.43632e+07) UNITLESS
  rep7: ratio = 0.963616 (numerator 1.3245e+07, denominator 1.37451e+07) UNITLESS
  rep8: ratio = 1.083600 (numerator 1.50917e+07, denominator 1.39274e+07) UNITLESS
  rep9: ratio = 0.998133 (numerator 1.27376e+07, denominator 1.27614e+07) UNITLESS
  rep10: ratio = 0.970788 (numerator 1.42712e+07, denominator 1.47007e+07) UNITLESS
  rep11: ratio = 1.026238 (numerator 1.32145e+07, denominator 1.28766e+07) UNITLESS
  rep12: ratio = 0.967686 (numerator 1.34087e+07, denominator 1.38565e+07) UNITLESS
  rep13: ratio = 1.059416 (numerator 1.50565e+07, denominator 1.42121e+07) UNITLESS
  rep14: ratio = 0.941773 (numerator 1.39552e+07, denominator 1.4818e+07) UNITLESS
  rep15: ratio = 1.022446 (numerator 1.42434e+07, denominator 1.39307e+07) UNITLESS
  rep16: ratio = 0.705694 (numerator 1.30312e+07, denominator 1.84658e+07) UNITLESS
  rep17: ratio = 0.898357 (numerator 1.33724e+07, denominator 1.48854e+07) UNITLESS
  rep18: ratio = 0.995808 (numerator 1.5712e+07, denominator 1.57781e+07) UNITLESS
  rep19: ratio = 1.021890 (numerator 1.51537e+07, denominator 1.48291e+07) UNITLESS
  rep20: ratio = 0.983393 (numerator 1.39164e+07, denominator 1.41514e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.980840
  median of the per-rep paired ratios = 0.994916
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.935493, 1.028385]
  reps outside median ±20% of family f0 shuffle_ns ON/mi (window [0.8 x 0.994916, 1.2 x 0.994916] = [0.795933, 1.193899]): rep16 ratio 0.705694
  median with outliers (20 reps) = 0.994916; median without them (19 reps) = 0.995808 (descriptive sensitivity only, NO threshold)

family f0 shuffle_ns OFF/mi (f0 shuffle_ns OFF/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.051582 (numerator 1.37987e+07, denominator 1.31219e+07) UNITLESS
  rep2: ratio = 0.965130 (numerator 1.28513e+07, denominator 1.33156e+07) UNITLESS
  rep3: ratio = 0.968409 (numerator 1.29575e+07, denominator 1.33801e+07) UNITLESS
  rep4: ratio = 1.016768 (numerator 1.32261e+07, denominator 1.30079e+07) UNITLESS
  rep5: ratio = 1.009139 (numerator 1.30355e+07, denominator 1.29174e+07) UNITLESS
  rep6: ratio = 0.988229 (numerator 1.41941e+07, denominator 1.43632e+07) UNITLESS
  rep7: ratio = 0.975402 (numerator 1.3407e+07, denominator 1.37451e+07) UNITLESS
  rep8: ratio = 1.006453 (numerator 1.40173e+07, denominator 1.39274e+07) UNITLESS
  rep9: ratio = 1.026605 (numerator 1.31009e+07, denominator 1.27614e+07) UNITLESS
  rep10: ratio = 0.877264 (numerator 1.28964e+07, denominator 1.47007e+07) UNITLESS
  rep11: ratio = 1.074300 (numerator 1.38334e+07, denominator 1.28766e+07) UNITLESS
  rep12: ratio = 0.993664 (numerator 1.37687e+07, denominator 1.38565e+07) UNITLESS
  rep13: ratio = 0.960162 (numerator 1.36459e+07, denominator 1.42121e+07) UNITLESS
  rep14: ratio = 1.001093 (numerator 1.48342e+07, denominator 1.4818e+07) UNITLESS
  rep15: ratio = 1.028697 (numerator 1.43305e+07, denominator 1.39307e+07) UNITLESS
  rep16: ratio = 0.786939 (numerator 1.45314e+07, denominator 1.84658e+07) UNITLESS
  rep17: ratio = 0.928085 (numerator 1.38149e+07, denominator 1.48854e+07) UNITLESS
  rep18: ratio = 0.819230 (numerator 1.29259e+07, denominator 1.57781e+07) UNITLESS
  rep19: ratio = 1.016930 (numerator 1.50802e+07, denominator 1.48291e+07) UNITLESS
  rep20: ratio = 1.013823 (numerator 1.4347e+07, denominator 1.41514e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.972600
  median of the per-rep paired ratios = 0.997378
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.937204, 1.009334]
  reps outside median ±20% of family f0 shuffle_ns OFF/mi (window [0.8 x 0.997378, 1.2 x 0.997378] = [0.797903, 1.196854]): rep16 ratio 0.786939
  median with outliers (20 reps) = 0.997378; median without them (19 reps) = 1.001093 (descriptive sensitivity only, NO threshold)

family f0 shuffle_ns OFF_control/OFF (f0 shuffle_ns OFF_control/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 0.945652 (numerator 1.30488e+07, denominator 1.37987e+07) UNITLESS
  rep2: ratio = 1.006852 (numerator 1.29394e+07, denominator 1.28513e+07) UNITLESS
  rep3: ratio = 1.012478 (numerator 1.31191e+07, denominator 1.29575e+07) UNITLESS
  rep4: ratio = 0.964912 (numerator 1.2762e+07, denominator 1.32261e+07) UNITLESS
  rep5: ratio = 1.013107 (numerator 1.32063e+07, denominator 1.30355e+07) UNITLESS
  rep6: ratio = 0.950922 (numerator 1.34975e+07, denominator 1.41941e+07) UNITLESS
  rep7: ratio = 0.970522 (numerator 1.30118e+07, denominator 1.3407e+07) UNITLESS
  rep8: ratio = 1.070076 (numerator 1.49996e+07, denominator 1.40173e+07) UNITLESS
  rep9: ratio = 0.995325 (numerator 1.30396e+07, denominator 1.31009e+07) UNITLESS
  rep10: ratio = 1.193450 (numerator 1.53912e+07, denominator 1.28964e+07) UNITLESS
  rep11: ratio = 1.057359 (numerator 1.46268e+07, denominator 1.38334e+07) UNITLESS
  rep12: ratio = 1.040499 (numerator 1.43263e+07, denominator 1.37687e+07) UNITLESS
  rep13: ratio = 1.016700 (numerator 1.38738e+07, denominator 1.36459e+07) UNITLESS
  rep14: ratio = 0.981958 (numerator 1.45665e+07, denominator 1.48342e+07) UNITLESS
  rep15: ratio = 1.064670 (numerator 1.52572e+07, denominator 1.43305e+07) UNITLESS
  rep16: ratio = 1.053471 (numerator 1.53084e+07, denominator 1.45314e+07) UNITLESS
  rep17: ratio = 0.996230 (numerator 1.37628e+07, denominator 1.38149e+07) UNITLESS
  rep18: ratio = 1.137801 (numerator 1.47071e+07, denominator 1.29259e+07) UNITLESS
  rep19: ratio = 0.932557 (numerator 1.40631e+07, denominator 1.50802e+07) UNITLESS
  rep20: ratio = 1.140200 (numerator 1.63585e+07, denominator 1.4347e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.025089
  median of the per-rep paired ratios = 1.012792
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.993957, 1.057195]
  reps outside median ±20% of family f0 shuffle_ns OFF_control/OFF (window [0.8 x 1.012792, 1.2 x 1.012792] = [0.810234, 1.215351]): none
  median (no reps excluded) = 1.012792

family f0 shuffle_ns ON/OFF (f0 shuffle_ns ON/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.128403 (numerator 1.55705e+07, denominator 1.37987e+07) UNITLESS
  rep2: ratio = 1.029938 (numerator 1.3236e+07, denominator 1.28513e+07) UNITLESS
  rep3: ratio = 0.966782 (numerator 1.2527e+07, denominator 1.29575e+07) UNITLESS
  rep4: ratio = 1.015715 (numerator 1.34339e+07, denominator 1.32261e+07) UNITLESS
  rep5: ratio = 1.023498 (numerator 1.33418e+07, denominator 1.30355e+07) UNITLESS
  rep6: ratio = 0.897194 (numerator 1.27349e+07, denominator 1.41941e+07) UNITLESS
  rep7: ratio = 0.987917 (numerator 1.3245e+07, denominator 1.3407e+07) UNITLESS
  rep8: ratio = 1.076652 (numerator 1.50917e+07, denominator 1.40173e+07) UNITLESS
  rep9: ratio = 0.972266 (numerator 1.27376e+07, denominator 1.31009e+07) UNITLESS
  rep10: ratio = 1.106609 (numerator 1.42712e+07, denominator 1.28964e+07) UNITLESS
  rep11: ratio = 0.955262 (numerator 1.32145e+07, denominator 1.38334e+07) UNITLESS
  rep12: ratio = 0.973857 (numerator 1.34087e+07, denominator 1.37687e+07) UNITLESS
  rep13: ratio = 1.103372 (numerator 1.50565e+07, denominator 1.36459e+07) UNITLESS
  rep14: ratio = 0.940744 (numerator 1.39552e+07, denominator 1.48342e+07) UNITLESS
  rep15: ratio = 0.993924 (numerator 1.42434e+07, denominator 1.43305e+07) UNITLESS
  rep16: ratio = 0.896758 (numerator 1.30312e+07, denominator 1.45314e+07) UNITLESS
  rep17: ratio = 0.967968 (numerator 1.33724e+07, denominator 1.38149e+07) UNITLESS
  rep18: ratio = 1.215540 (numerator 1.5712e+07, denominator 1.29259e+07) UNITLESS
  rep19: ratio = 1.004878 (numerator 1.51537e+07, denominator 1.50802e+07) UNITLESS
  rep20: ratio = 0.969985 (numerator 1.39164e+07, denominator 1.4347e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.008471
  median of the per-rep paired ratios = 0.990920
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.972782, 1.045471]
  reps outside median ±20% of family f0 shuffle_ns ON/OFF (window [0.8 x 0.990920, 1.2 x 0.990920] = [0.792736, 1.189104]): rep18 ratio 1.215540
  median with outliers (20 reps) = 0.990920; median without them (19 reps) = 0.987917 (descriptive sensitivity only, NO threshold)

family f0 full_window_ns OFF_control/OFF (f0 full_window_ns OFF_control/OFF (descriptive; no threshold)):
  rep1: ratio = 0.991654 (numerator 1.2053e+08, denominator 1.21545e+08) UNITLESS
  rep2: ratio = 1.014746 (numerator 1.21187e+08, denominator 1.19425e+08) UNITLESS
  rep3: ratio = 0.800400 (numerator 1.19955e+08, denominator 1.49869e+08) UNITLESS
  rep4: ratio = 1.003789 (numerator 1.21058e+08, denominator 1.20601e+08) UNITLESS
  rep5: ratio = 1.049846 (numerator 1.25917e+08, denominator 1.19938e+08) UNITLESS
  rep6: ratio = 0.996926 (numerator 1.20304e+08, denominator 1.20675e+08) UNITLESS
  rep7: ratio = 1.001598 (numerator 1.20137e+08, denominator 1.19946e+08) UNITLESS
  rep8: ratio = 1.011817 (numerator 1.22358e+08, denominator 1.20929e+08) UNITLESS
  rep9: ratio = 0.991221 (numerator 1.1911e+08, denominator 1.20165e+08) UNITLESS
  rep10: ratio = 1.048761 (numerator 1.26304e+08, denominator 1.20431e+08) UNITLESS
  rep11: ratio = 1.017495 (numerator 1.23861e+08, denominator 1.21731e+08) UNITLESS
  rep12: ratio = 1.009973 (numerator 1.23059e+08, denominator 1.21843e+08) UNITLESS
  rep13: ratio = 1.003762 (numerator 1.21612e+08, denominator 1.21157e+08) UNITLESS
  rep14: ratio = 0.995547 (numerator 1.23527e+08, denominator 1.24079e+08) UNITLESS
  rep15: ratio = 0.997378 (numerator 1.22956e+08, denominator 1.23279e+08) UNITLESS
  rep16: ratio = 0.998378 (numerator 1.23012e+08, denominator 1.23212e+08) UNITLESS
  rep17: ratio = 0.998510 (numerator 1.21965e+08, denominator 1.22147e+08) UNITLESS
  rep18: ratio = 0.981541 (numerator 1.22695e+08, denominator 1.25002e+08) UNITLESS
  rep19: ratio = 1.000695 (numerator 1.23505e+08, denominator 1.2342e+08) UNITLESS
  rep20: ratio = 1.020326 (numerator 1.24239e+08, denominator 1.21764e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.995416
  median of the per-rep paired ratios = 1.001147
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.970551, 1.020917]
  reps outside median ±20% of family f0 full_window_ns OFF_control/OFF (window [0.8 x 1.001147, 1.2 x 1.001147] = [0.800917, 1.201376]): rep3 ratio 0.800400
  median with outliers (20 reps) = 1.001147; median without them (19 reps) = 1.001598 (descriptive sensitivity only, NO threshold)

family f0 sample_ns OFF_control/OFF (f0 sample_ns OFF_control/OFF (descriptive; no threshold)):
  rep1: ratio = 1.001065 (numerator 1.28008e+06, denominator 1.27872e+06) UNITLESS
  rep2: ratio = 1.020985 (numerator 1.28438e+06, denominator 1.25798e+06) UNITLESS
  rep3: ratio = 0.969188 (numerator 1.23704e+06, denominator 1.27636e+06) UNITLESS
  rep4: ratio = 0.974055 (numerator 1.23775e+06, denominator 1.27072e+06) UNITLESS
  rep5: ratio = 1.015582 (numerator 1.29034e+06, denominator 1.27054e+06) UNITLESS
  rep6: ratio = 0.995653 (numerator 1.25267e+06, denominator 1.25814e+06) UNITLESS
  rep7: ratio = 0.992514 (numerator 1.26822e+06, denominator 1.27778e+06) UNITLESS
  rep8: ratio = 1.006672 (numerator 1.27832e+06, denominator 1.26984e+06) UNITLESS
  rep9: ratio = 0.985689 (numerator 1.25818e+06, denominator 1.27644e+06) UNITLESS
  rep10: ratio = 1.044931 (numerator 1.31476e+06, denominator 1.25823e+06) UNITLESS
  rep11: ratio = 0.989389 (numerator 1.27932e+06, denominator 1.29304e+06) UNITLESS
  rep12: ratio = 0.994785 (numerator 1.27034e+06, denominator 1.277e+06) UNITLESS
  rep13: ratio = 0.970378 (numerator 1.25975e+06, denominator 1.2982e+06) UNITLESS
  rep14: ratio = 0.997518 (numerator 1.30421e+06, denominator 1.30746e+06) UNITLESS
  rep15: ratio = 0.989748 (numerator 1.27424e+06, denominator 1.28744e+06) UNITLESS
  rep16: ratio = 1.011372 (numerator 1.28606e+06, denominator 1.2716e+06) UNITLESS
  rep17: ratio = 1.011137 (numerator 1.27842e+06, denominator 1.26434e+06) UNITLESS
  rep18: ratio = 1.020179 (numerator 1.29573e+06, denominator 1.2701e+06) UNITLESS
  rep19: ratio = 1.029029 (numerator 1.32556e+06, denominator 1.28817e+06) UNITLESS
  rep20: ratio = 1.075051 (numerator 1.34962e+06, denominator 1.2554e+06) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.004441
  median of the per-rep paired ratios = 0.999292
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.992661, 1.016360]
  reps outside median ±20% of family f0 sample_ns OFF_control/OFF (window [0.8 x 0.999292, 1.2 x 0.999292] = [0.799433, 1.199150]): none
  median (no reps excluded) = 0.999292

family f0 free_only_ns OFF_control/OFF (f0 free_only_ns OFF_control/OFF (descriptive; no threshold)):
  rep1: ratio = 0.997506 (numerator 1.06201e+08, denominator 1.06466e+08) UNITLESS
  rep2: ratio = 1.015635 (numerator 1.06962e+08, denominator 1.05315e+08) UNITLESS
  rep3: ratio = 0.778548 (numerator 1.05598e+08, denominator 1.35634e+08) UNITLESS
  rep4: ratio = 1.008992 (numerator 1.07057e+08, denominator 1.06103e+08) UNITLESS
  rep5: ratio = 1.054793 (numerator 1.11419e+08, denominator 1.05631e+08) UNITLESS
  rep6: ratio = 1.003148 (numerator 1.05553e+08, denominator 1.05222e+08) UNITLESS
  rep7: ratio = 1.005668 (numerator 1.05856e+08, denominator 1.0526e+08) UNITLESS
  rep8: ratio = 1.004148 (numerator 1.06079e+08, denominator 1.05641e+08) UNITLESS
  rep9: ratio = 0.990784 (numerator 1.04812e+08, denominator 1.05787e+08) UNITLESS
  rep10: ratio = 1.031248 (numerator 1.09597e+08, denominator 1.06276e+08) UNITLESS
  rep11: ratio = 1.012661 (numerator 1.07953e+08, denominator 1.06604e+08) UNITLESS
  rep12: ratio = 1.006220 (numerator 1.07461e+08, denominator 1.06797e+08) UNITLESS
  rep13: ratio = 1.002507 (numerator 1.06478e+08, denominator 1.06212e+08) UNITLESS
  rep14: ratio = 0.997390 (numerator 1.07655e+08, denominator 1.07936e+08) UNITLESS
  rep15: ratio = 0.988513 (numerator 1.06423e+08, denominator 1.0766e+08) UNITLESS
  rep16: ratio = 0.990769 (numerator 1.06417e+08, denominator 1.07408e+08) UNITLESS
  rep17: ratio = 0.998653 (numerator 1.06923e+08, denominator 1.07067e+08) UNITLESS
  rep18: ratio = 0.962867 (numerator 1.06691e+08, denominator 1.10805e+08) UNITLESS
  rep19: ratio = 1.009953 (numerator 1.08116e+08, denominator 1.0705e+08) UNITLESS
  rep20: ratio = 1.003477 (numerator 1.0653e+08, denominator 1.0616e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.991609
  median of the per-rep paired ratios = 1.003313
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.964334, 1.019655]
  reps outside median ±20% of family f0 free_only_ns OFF_control/OFF (window [0.8 x 1.003313, 1.2 x 1.003313] = [0.802650, 1.203975]): rep3 ratio 0.778548
  median with outliers (20 reps) = 1.003313; median without them (19 reps) = 1.003477 (descriptive sensitivity only, NO threshold)

family f0 shuffle_ns ON/mi (f0 shuffle_ns ON/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.186608 (numerator 1.55705e+07, denominator 1.31219e+07) UNITLESS
  rep2: ratio = 0.994024 (numerator 1.3236e+07, denominator 1.33156e+07) UNITLESS
  rep3: ratio = 0.936241 (numerator 1.2527e+07, denominator 1.33801e+07) UNITLESS
  rep4: ratio = 1.032746 (numerator 1.34339e+07, denominator 1.30079e+07) UNITLESS
  rep5: ratio = 1.032852 (numerator 1.33418e+07, denominator 1.29174e+07) UNITLESS
  rep6: ratio = 0.886633 (numerator 1.27349e+07, denominator 1.43632e+07) UNITLESS
  rep7: ratio = 0.963616 (numerator 1.3245e+07, denominator 1.37451e+07) UNITLESS
  rep8: ratio = 1.083600 (numerator 1.50917e+07, denominator 1.39274e+07) UNITLESS
  rep9: ratio = 0.998133 (numerator 1.27376e+07, denominator 1.27614e+07) UNITLESS
  rep10: ratio = 0.970788 (numerator 1.42712e+07, denominator 1.47007e+07) UNITLESS
  rep11: ratio = 1.026238 (numerator 1.32145e+07, denominator 1.28766e+07) UNITLESS
  rep12: ratio = 0.967686 (numerator 1.34087e+07, denominator 1.38565e+07) UNITLESS
  rep13: ratio = 1.059416 (numerator 1.50565e+07, denominator 1.42121e+07) UNITLESS
  rep14: ratio = 0.941773 (numerator 1.39552e+07, denominator 1.4818e+07) UNITLESS
  rep15: ratio = 1.022446 (numerator 1.42434e+07, denominator 1.39307e+07) UNITLESS
  rep16: ratio = 0.705694 (numerator 1.30312e+07, denominator 1.84658e+07) UNITLESS
  rep17: ratio = 0.898357 (numerator 1.33724e+07, denominator 1.48854e+07) UNITLESS
  rep18: ratio = 0.995808 (numerator 1.5712e+07, denominator 1.57781e+07) UNITLESS
  rep19: ratio = 1.021890 (numerator 1.51537e+07, denominator 1.48291e+07) UNITLESS
  rep20: ratio = 0.983393 (numerator 1.39164e+07, denominator 1.41514e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.980840
  median of the per-rep paired ratios = 0.994916
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.935493, 1.028385]
  reps outside median ±20% of family f0 shuffle_ns ON/mi (window [0.8 x 0.994916, 1.2 x 0.994916] = [0.795933, 1.193899]): rep16 ratio 0.705694
  median with outliers (20 reps) = 0.994916; median without them (19 reps) = 0.995808 (descriptive sensitivity only, NO threshold)

family f0 shuffle_ns OFF/mi (f0 shuffle_ns OFF/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.051582 (numerator 1.37987e+07, denominator 1.31219e+07) UNITLESS
  rep2: ratio = 0.965130 (numerator 1.28513e+07, denominator 1.33156e+07) UNITLESS
  rep3: ratio = 0.968409 (numerator 1.29575e+07, denominator 1.33801e+07) UNITLESS
  rep4: ratio = 1.016768 (numerator 1.32261e+07, denominator 1.30079e+07) UNITLESS
  rep5: ratio = 1.009139 (numerator 1.30355e+07, denominator 1.29174e+07) UNITLESS
  rep6: ratio = 0.988229 (numerator 1.41941e+07, denominator 1.43632e+07) UNITLESS
  rep7: ratio = 0.975402 (numerator 1.3407e+07, denominator 1.37451e+07) UNITLESS
  rep8: ratio = 1.006453 (numerator 1.40173e+07, denominator 1.39274e+07) UNITLESS
  rep9: ratio = 1.026605 (numerator 1.31009e+07, denominator 1.27614e+07) UNITLESS
  rep10: ratio = 0.877264 (numerator 1.28964e+07, denominator 1.47007e+07) UNITLESS
  rep11: ratio = 1.074300 (numerator 1.38334e+07, denominator 1.28766e+07) UNITLESS
  rep12: ratio = 0.993664 (numerator 1.37687e+07, denominator 1.38565e+07) UNITLESS
  rep13: ratio = 0.960162 (numerator 1.36459e+07, denominator 1.42121e+07) UNITLESS
  rep14: ratio = 1.001093 (numerator 1.48342e+07, denominator 1.4818e+07) UNITLESS
  rep15: ratio = 1.028697 (numerator 1.43305e+07, denominator 1.39307e+07) UNITLESS
  rep16: ratio = 0.786939 (numerator 1.45314e+07, denominator 1.84658e+07) UNITLESS
  rep17: ratio = 0.928085 (numerator 1.38149e+07, denominator 1.48854e+07) UNITLESS
  rep18: ratio = 0.819230 (numerator 1.29259e+07, denominator 1.57781e+07) UNITLESS
  rep19: ratio = 1.016930 (numerator 1.50802e+07, denominator 1.48291e+07) UNITLESS
  rep20: ratio = 1.013823 (numerator 1.4347e+07, denominator 1.41514e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.972600
  median of the per-rep paired ratios = 0.997378
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.937204, 1.009334]
  reps outside median ±20% of family f0 shuffle_ns OFF/mi (window [0.8 x 0.997378, 1.2 x 0.997378] = [0.797903, 1.196854]): rep16 ratio 0.786939
  median with outliers (20 reps) = 0.997378; median without them (19 reps) = 1.001093 (descriptive sensitivity only, NO threshold)

family f0 shuffle_ns OFF_control/OFF (f0 shuffle_ns OFF_control/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 0.945652 (numerator 1.30488e+07, denominator 1.37987e+07) UNITLESS
  rep2: ratio = 1.006852 (numerator 1.29394e+07, denominator 1.28513e+07) UNITLESS
  rep3: ratio = 1.012478 (numerator 1.31191e+07, denominator 1.29575e+07) UNITLESS
  rep4: ratio = 0.964912 (numerator 1.2762e+07, denominator 1.32261e+07) UNITLESS
  rep5: ratio = 1.013107 (numerator 1.32063e+07, denominator 1.30355e+07) UNITLESS
  rep6: ratio = 0.950922 (numerator 1.34975e+07, denominator 1.41941e+07) UNITLESS
  rep7: ratio = 0.970522 (numerator 1.30118e+07, denominator 1.3407e+07) UNITLESS
  rep8: ratio = 1.070076 (numerator 1.49996e+07, denominator 1.40173e+07) UNITLESS
  rep9: ratio = 0.995325 (numerator 1.30396e+07, denominator 1.31009e+07) UNITLESS
  rep10: ratio = 1.193450 (numerator 1.53912e+07, denominator 1.28964e+07) UNITLESS
  rep11: ratio = 1.057359 (numerator 1.46268e+07, denominator 1.38334e+07) UNITLESS
  rep12: ratio = 1.040499 (numerator 1.43263e+07, denominator 1.37687e+07) UNITLESS
  rep13: ratio = 1.016700 (numerator 1.38738e+07, denominator 1.36459e+07) UNITLESS
  rep14: ratio = 0.981958 (numerator 1.45665e+07, denominator 1.48342e+07) UNITLESS
  rep15: ratio = 1.064670 (numerator 1.52572e+07, denominator 1.43305e+07) UNITLESS
  rep16: ratio = 1.053471 (numerator 1.53084e+07, denominator 1.45314e+07) UNITLESS
  rep17: ratio = 0.996230 (numerator 1.37628e+07, denominator 1.38149e+07) UNITLESS
  rep18: ratio = 1.137801 (numerator 1.47071e+07, denominator 1.29259e+07) UNITLESS
  rep19: ratio = 0.932557 (numerator 1.40631e+07, denominator 1.50802e+07) UNITLESS
  rep20: ratio = 1.140200 (numerator 1.63585e+07, denominator 1.4347e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.025089
  median of the per-rep paired ratios = 1.012792
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.993957, 1.057195]
  reps outside median ±20% of family f0 shuffle_ns OFF_control/OFF (window [0.8 x 1.012792, 1.2 x 1.012792] = [0.810234, 1.215351]): none
  median (no reps excluded) = 1.012792

family f0 shuffle_ns ON/OFF (f0 shuffle_ns ON/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.128403 (numerator 1.55705e+07, denominator 1.37987e+07) UNITLESS
  rep2: ratio = 1.029938 (numerator 1.3236e+07, denominator 1.28513e+07) UNITLESS
  rep3: ratio = 0.966782 (numerator 1.2527e+07, denominator 1.29575e+07) UNITLESS
  rep4: ratio = 1.015715 (numerator 1.34339e+07, denominator 1.32261e+07) UNITLESS
  rep5: ratio = 1.023498 (numerator 1.33418e+07, denominator 1.30355e+07) UNITLESS
  rep6: ratio = 0.897194 (numerator 1.27349e+07, denominator 1.41941e+07) UNITLESS
  rep7: ratio = 0.987917 (numerator 1.3245e+07, denominator 1.3407e+07) UNITLESS
  rep8: ratio = 1.076652 (numerator 1.50917e+07, denominator 1.40173e+07) UNITLESS
  rep9: ratio = 0.972266 (numerator 1.27376e+07, denominator 1.31009e+07) UNITLESS
  rep10: ratio = 1.106609 (numerator 1.42712e+07, denominator 1.28964e+07) UNITLESS
  rep11: ratio = 0.955262 (numerator 1.32145e+07, denominator 1.38334e+07) UNITLESS
  rep12: ratio = 0.973857 (numerator 1.34087e+07, denominator 1.37687e+07) UNITLESS
  rep13: ratio = 1.103372 (numerator 1.50565e+07, denominator 1.36459e+07) UNITLESS
  rep14: ratio = 0.940744 (numerator 1.39552e+07, denominator 1.48342e+07) UNITLESS
  rep15: ratio = 0.993924 (numerator 1.42434e+07, denominator 1.43305e+07) UNITLESS
  rep16: ratio = 0.896758 (numerator 1.30312e+07, denominator 1.45314e+07) UNITLESS
  rep17: ratio = 0.967968 (numerator 1.33724e+07, denominator 1.38149e+07) UNITLESS
  rep18: ratio = 1.215540 (numerator 1.5712e+07, denominator 1.29259e+07) UNITLESS
  rep19: ratio = 1.004878 (numerator 1.51537e+07, denominator 1.50802e+07) UNITLESS
  rep20: ratio = 0.969985 (numerator 1.39164e+07, denominator 1.4347e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.008471
  median of the per-rep paired ratios = 0.990920
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.972782, 1.045471]
  reps outside median ±20% of family f0 shuffle_ns ON/OFF (window [0.8 x 0.990920, 1.2 x 0.990920] = [0.792736, 1.189104]): rep18 ratio 1.215540
  median with outliers (20 reps) = 0.990920; median without them (19 reps) = 0.987917 (descriptive sensitivity only, NO threshold)

family f0 full_window_ns ON/OFF (f0 full_window_ns ON/OFF (descriptive; no threshold)):
  rep1: ratio = 0.889080 (numerator 1.08063e+08, denominator 1.21545e+08) UNITLESS
  rep2: ratio = 0.879438 (numerator 1.05027e+08, denominator 1.19425e+08) UNITLESS
  rep3: ratio = 0.686941 (numerator 1.02951e+08, denominator 1.49869e+08) UNITLESS
  rep4: ratio = 0.864374 (numerator 1.04244e+08, denominator 1.20601e+08) UNITLESS
  rep5: ratio = 0.865419 (numerator 1.03797e+08, denominator 1.19938e+08) UNITLESS
  rep6: ratio = 0.851270 (numerator 1.02727e+08, denominator 1.20675e+08) UNITLESS
  rep7: ratio = 0.866720 (numerator 1.03959e+08, denominator 1.19946e+08) UNITLESS
  rep8: ratio = 0.877788 (numerator 1.0615e+08, denominator 1.20929e+08) UNITLESS
  rep9: ratio = 0.863341 (numerator 1.03744e+08, denominator 1.20165e+08) UNITLESS
  rep10: ratio = 0.873545 (numerator 1.05202e+08, denominator 1.20431e+08) UNITLESS
  rep11: ratio = 0.860585 (numerator 1.0476e+08, denominator 1.21731e+08) UNITLESS
  rep12: ratio = 0.868548 (numerator 1.05827e+08, denominator 1.21843e+08) UNITLESS
  rep13: ratio = 0.880520 (numerator 1.06681e+08, denominator 1.21157e+08) UNITLESS
  rep14: ratio = 0.858951 (numerator 1.06578e+08, denominator 1.24079e+08) UNITLESS
  rep15: ratio = 0.866423 (numerator 1.06812e+08, denominator 1.23279e+08) UNITLESS
  rep16: ratio = 0.840416 (numerator 1.0355e+08, denominator 1.23212e+08) UNITLESS
  rep17: ratio = 0.858757 (numerator 1.04895e+08, denominator 1.22147e+08) UNITLESS
  rep18: ratio = 0.856900 (numerator 1.07114e+08, denominator 1.25002e+08) UNITLESS
  rep19: ratio = 0.873739 (numerator 1.07837e+08, denominator 1.2342e+08) UNITLESS
  rep20: ratio = 0.860454 (numerator 1.04772e+08, denominator 1.21764e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.856074
  median of the per-rep paired ratios = 0.864896
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.834962, 0.877720]
  reps outside median ±20% of family f0 full_window_ns ON/OFF (window [0.8 x 0.864896, 1.2 x 0.864896] = [0.691917, 1.037875]): rep3 ratio 0.686941
  median with outliers (20 reps) = 0.864896; median without them (19 reps) = 0.865419 (descriptive sensitivity only, NO threshold)

family f0 sample_ns ON/OFF (f0 sample_ns ON/OFF (descriptive; no threshold)):
  rep1: ratio = 1.809098 (numerator 2.31332e+06, denominator 1.27872e+06) UNITLESS
  rep2: ratio = 1.369399 (numerator 1.72267e+06, denominator 1.25798e+06) UNITLESS
  rep3: ratio = 1.364087 (numerator 1.74107e+06, denominator 1.27636e+06) UNITLESS
  rep4: ratio = 1.341705 (numerator 1.70492e+06, denominator 1.27072e+06) UNITLESS
  rep5: ratio = 1.337534 (numerator 1.6994e+06, denominator 1.27054e+06) UNITLESS
  rep6: ratio = 1.387597 (numerator 1.74579e+06, denominator 1.25814e+06) UNITLESS
  rep7: ratio = 1.350145 (numerator 1.7252e+06, denominator 1.27778e+06) UNITLESS
  rep8: ratio = 1.381720 (numerator 1.75457e+06, denominator 1.26984e+06) UNITLESS
  rep9: ratio = 1.319969 (numerator 1.68486e+06, denominator 1.27644e+06) UNITLESS
  rep10: ratio = 1.383359 (numerator 1.74058e+06, denominator 1.25823e+06) UNITLESS
  rep11: ratio = 1.335652 (numerator 1.72705e+06, denominator 1.29304e+06) UNITLESS
  rep12: ratio = 1.346618 (numerator 1.71964e+06, denominator 1.277e+06) UNITLESS
  rep13: ratio = 1.348580 (numerator 1.75073e+06, denominator 1.2982e+06) UNITLESS
  rep14: ratio = 1.350479 (numerator 1.7657e+06, denominator 1.30746e+06) UNITLESS
  rep15: ratio = 1.377227 (numerator 1.7731e+06, denominator 1.28744e+06) UNITLESS
  rep16: ratio = 1.320283 (numerator 1.67887e+06, denominator 1.2716e+06) UNITLESS
  rep17: ratio = 1.372944 (numerator 1.73586e+06, denominator 1.26434e+06) UNITLESS
  rep18: ratio = 1.401031 (numerator 1.77945e+06, denominator 1.2701e+06) UNITLESS
  rep19: ratio = 1.361012 (numerator 1.75322e+06, denominator 1.28817e+06) UNITLESS
  rep20: ratio = 1.381812 (numerator 1.73473e+06, denominator 1.2554e+06) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.378914
  median of the per-rep paired ratios = 1.362550
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.336958, 1.422187]
  reps outside median ±20% of family f0 sample_ns ON/OFF (window [0.8 x 1.362550, 1.2 x 1.362550] = [1.090040, 1.635060]): rep1 ratio 1.809098
  median with outliers (20 reps) = 1.362550; median without them (19 reps) = 1.361012 (descriptive sensitivity only, NO threshold)

family f0 free_only_ns ON/OFF (f0 free_only_ns ON/OFF (descriptive; no threshold)):
  rep1: ratio = 0.847011 (numerator 9.01779e+07, denominator 1.06466e+08) UNITLESS
  rep2: ratio = 0.855219 (numerator 9.00675e+07, denominator 1.05315e+08) UNITLESS
  rep3: ratio = 0.653832 (numerator 8.86821e+07, denominator 1.35634e+08) UNITLESS
  rep4: ratio = 0.839791 (numerator 8.91044e+07, denominator 1.06103e+08) UNITLESS
  rep5: ratio = 0.840225 (numerator 8.87538e+07, denominator 1.05631e+08) UNITLESS
  rep6: ratio = 0.838660 (numerator 8.82457e+07, denominator 1.05222e+08) UNITLESS
  rep7: ratio = 0.845414 (numerator 8.8988e+07, denominator 1.0526e+08) UNITLESS
  rep8: ratio = 0.845339 (numerator 8.93024e+07, denominator 1.05641e+08) UNITLESS
  rep9: ratio = 0.844343 (numerator 8.93202e+07, denominator 1.05787e+08) UNITLESS
  rep10: ratio = 0.839226 (numerator 8.91893e+07, denominator 1.06276e+08) UNITLESS
  rep11: ratio = 0.842535 (numerator 8.98174e+07, denominator 1.06604e+08) UNITLESS
  rep12: ratio = 0.849254 (numerator 9.06975e+07, denominator 1.06797e+08) UNITLESS
  rep13: ratio = 0.846165 (numerator 8.98725e+07, denominator 1.06212e+08) UNITLESS
  rep14: ratio = 0.841754 (numerator 9.08558e+07, denominator 1.07936e+08) UNITLESS
  rep15: ratio = 0.843340 (numerator 9.07938e+07, denominator 1.0766e+08) UNITLESS
  rep16: ratio = 0.827111 (numerator 8.88384e+07, denominator 1.07408e+08) UNITLESS
  rep17: ratio = 0.838590 (numerator 8.97851e+07, denominator 1.07067e+08) UNITLESS
  rep18: ratio = 0.808824 (numerator 8.9622e+07, denominator 1.10805e+08) UNITLESS
  rep19: ratio = 0.849401 (numerator 9.09285e+07, denominator 1.0705e+08) UNITLESS
  rep20: ratio = 0.839485 (numerator 8.91201e+07, denominator 1.0616e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.830562
  median of the per-rep paired ratios = 0.842144
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.808525, 0.853200]
  reps outside median ±20% of family f0 free_only_ns ON/OFF (window [0.8 x 0.842144, 1.2 x 0.842144] = [0.673715, 1.010573]): rep3 ratio 0.653832
  median with outliers (20 reps) = 0.842144; median without them (19 reps) = 0.842535 (descriptive sensitivity only, NO threshold)

family f0 shuffle_ns ON/mi (f0 shuffle_ns ON/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.186608 (numerator 1.55705e+07, denominator 1.31219e+07) UNITLESS
  rep2: ratio = 0.994024 (numerator 1.3236e+07, denominator 1.33156e+07) UNITLESS
  rep3: ratio = 0.936241 (numerator 1.2527e+07, denominator 1.33801e+07) UNITLESS
  rep4: ratio = 1.032746 (numerator 1.34339e+07, denominator 1.30079e+07) UNITLESS
  rep5: ratio = 1.032852 (numerator 1.33418e+07, denominator 1.29174e+07) UNITLESS
  rep6: ratio = 0.886633 (numerator 1.27349e+07, denominator 1.43632e+07) UNITLESS
  rep7: ratio = 0.963616 (numerator 1.3245e+07, denominator 1.37451e+07) UNITLESS
  rep8: ratio = 1.083600 (numerator 1.50917e+07, denominator 1.39274e+07) UNITLESS
  rep9: ratio = 0.998133 (numerator 1.27376e+07, denominator 1.27614e+07) UNITLESS
  rep10: ratio = 0.970788 (numerator 1.42712e+07, denominator 1.47007e+07) UNITLESS
  rep11: ratio = 1.026238 (numerator 1.32145e+07, denominator 1.28766e+07) UNITLESS
  rep12: ratio = 0.967686 (numerator 1.34087e+07, denominator 1.38565e+07) UNITLESS
  rep13: ratio = 1.059416 (numerator 1.50565e+07, denominator 1.42121e+07) UNITLESS
  rep14: ratio = 0.941773 (numerator 1.39552e+07, denominator 1.4818e+07) UNITLESS
  rep15: ratio = 1.022446 (numerator 1.42434e+07, denominator 1.39307e+07) UNITLESS
  rep16: ratio = 0.705694 (numerator 1.30312e+07, denominator 1.84658e+07) UNITLESS
  rep17: ratio = 0.898357 (numerator 1.33724e+07, denominator 1.48854e+07) UNITLESS
  rep18: ratio = 0.995808 (numerator 1.5712e+07, denominator 1.57781e+07) UNITLESS
  rep19: ratio = 1.021890 (numerator 1.51537e+07, denominator 1.48291e+07) UNITLESS
  rep20: ratio = 0.983393 (numerator 1.39164e+07, denominator 1.41514e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.980840
  median of the per-rep paired ratios = 0.994916
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.935493, 1.028385]
  reps outside median ±20% of family f0 shuffle_ns ON/mi (window [0.8 x 0.994916, 1.2 x 0.994916] = [0.795933, 1.193899]): rep16 ratio 0.705694
  median with outliers (20 reps) = 0.994916; median without them (19 reps) = 0.995808 (descriptive sensitivity only, NO threshold)

family f0 shuffle_ns OFF/mi (f0 shuffle_ns OFF/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.051582 (numerator 1.37987e+07, denominator 1.31219e+07) UNITLESS
  rep2: ratio = 0.965130 (numerator 1.28513e+07, denominator 1.33156e+07) UNITLESS
  rep3: ratio = 0.968409 (numerator 1.29575e+07, denominator 1.33801e+07) UNITLESS
  rep4: ratio = 1.016768 (numerator 1.32261e+07, denominator 1.30079e+07) UNITLESS
  rep5: ratio = 1.009139 (numerator 1.30355e+07, denominator 1.29174e+07) UNITLESS
  rep6: ratio = 0.988229 (numerator 1.41941e+07, denominator 1.43632e+07) UNITLESS
  rep7: ratio = 0.975402 (numerator 1.3407e+07, denominator 1.37451e+07) UNITLESS
  rep8: ratio = 1.006453 (numerator 1.40173e+07, denominator 1.39274e+07) UNITLESS
  rep9: ratio = 1.026605 (numerator 1.31009e+07, denominator 1.27614e+07) UNITLESS
  rep10: ratio = 0.877264 (numerator 1.28964e+07, denominator 1.47007e+07) UNITLESS
  rep11: ratio = 1.074300 (numerator 1.38334e+07, denominator 1.28766e+07) UNITLESS
  rep12: ratio = 0.993664 (numerator 1.37687e+07, denominator 1.38565e+07) UNITLESS
  rep13: ratio = 0.960162 (numerator 1.36459e+07, denominator 1.42121e+07) UNITLESS
  rep14: ratio = 1.001093 (numerator 1.48342e+07, denominator 1.4818e+07) UNITLESS
  rep15: ratio = 1.028697 (numerator 1.43305e+07, denominator 1.39307e+07) UNITLESS
  rep16: ratio = 0.786939 (numerator 1.45314e+07, denominator 1.84658e+07) UNITLESS
  rep17: ratio = 0.928085 (numerator 1.38149e+07, denominator 1.48854e+07) UNITLESS
  rep18: ratio = 0.819230 (numerator 1.29259e+07, denominator 1.57781e+07) UNITLESS
  rep19: ratio = 1.016930 (numerator 1.50802e+07, denominator 1.48291e+07) UNITLESS
  rep20: ratio = 1.013823 (numerator 1.4347e+07, denominator 1.41514e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.972600
  median of the per-rep paired ratios = 0.997378
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.937204, 1.009334]
  reps outside median ±20% of family f0 shuffle_ns OFF/mi (window [0.8 x 0.997378, 1.2 x 0.997378] = [0.797903, 1.196854]): rep16 ratio 0.786939
  median with outliers (20 reps) = 0.997378; median without them (19 reps) = 1.001093 (descriptive sensitivity only, NO threshold)

family f0 shuffle_ns OFF_control/OFF (f0 shuffle_ns OFF_control/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 0.945652 (numerator 1.30488e+07, denominator 1.37987e+07) UNITLESS
  rep2: ratio = 1.006852 (numerator 1.29394e+07, denominator 1.28513e+07) UNITLESS
  rep3: ratio = 1.012478 (numerator 1.31191e+07, denominator 1.29575e+07) UNITLESS
  rep4: ratio = 0.964912 (numerator 1.2762e+07, denominator 1.32261e+07) UNITLESS
  rep5: ratio = 1.013107 (numerator 1.32063e+07, denominator 1.30355e+07) UNITLESS
  rep6: ratio = 0.950922 (numerator 1.34975e+07, denominator 1.41941e+07) UNITLESS
  rep7: ratio = 0.970522 (numerator 1.30118e+07, denominator 1.3407e+07) UNITLESS
  rep8: ratio = 1.070076 (numerator 1.49996e+07, denominator 1.40173e+07) UNITLESS
  rep9: ratio = 0.995325 (numerator 1.30396e+07, denominator 1.31009e+07) UNITLESS
  rep10: ratio = 1.193450 (numerator 1.53912e+07, denominator 1.28964e+07) UNITLESS
  rep11: ratio = 1.057359 (numerator 1.46268e+07, denominator 1.38334e+07) UNITLESS
  rep12: ratio = 1.040499 (numerator 1.43263e+07, denominator 1.37687e+07) UNITLESS
  rep13: ratio = 1.016700 (numerator 1.38738e+07, denominator 1.36459e+07) UNITLESS
  rep14: ratio = 0.981958 (numerator 1.45665e+07, denominator 1.48342e+07) UNITLESS
  rep15: ratio = 1.064670 (numerator 1.52572e+07, denominator 1.43305e+07) UNITLESS
  rep16: ratio = 1.053471 (numerator 1.53084e+07, denominator 1.45314e+07) UNITLESS
  rep17: ratio = 0.996230 (numerator 1.37628e+07, denominator 1.38149e+07) UNITLESS
  rep18: ratio = 1.137801 (numerator 1.47071e+07, denominator 1.29259e+07) UNITLESS
  rep19: ratio = 0.932557 (numerator 1.40631e+07, denominator 1.50802e+07) UNITLESS
  rep20: ratio = 1.140200 (numerator 1.63585e+07, denominator 1.4347e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.025089
  median of the per-rep paired ratios = 1.012792
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.993957, 1.057195]
  reps outside median ±20% of family f0 shuffle_ns OFF_control/OFF (window [0.8 x 1.012792, 1.2 x 1.012792] = [0.810234, 1.215351]): none
  median (no reps excluded) = 1.012792

family f0 shuffle_ns ON/OFF (f0 shuffle_ns ON/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.128403 (numerator 1.55705e+07, denominator 1.37987e+07) UNITLESS
  rep2: ratio = 1.029938 (numerator 1.3236e+07, denominator 1.28513e+07) UNITLESS
  rep3: ratio = 0.966782 (numerator 1.2527e+07, denominator 1.29575e+07) UNITLESS
  rep4: ratio = 1.015715 (numerator 1.34339e+07, denominator 1.32261e+07) UNITLESS
  rep5: ratio = 1.023498 (numerator 1.33418e+07, denominator 1.30355e+07) UNITLESS
  rep6: ratio = 0.897194 (numerator 1.27349e+07, denominator 1.41941e+07) UNITLESS
  rep7: ratio = 0.987917 (numerator 1.3245e+07, denominator 1.3407e+07) UNITLESS
  rep8: ratio = 1.076652 (numerator 1.50917e+07, denominator 1.40173e+07) UNITLESS
  rep9: ratio = 0.972266 (numerator 1.27376e+07, denominator 1.31009e+07) UNITLESS
  rep10: ratio = 1.106609 (numerator 1.42712e+07, denominator 1.28964e+07) UNITLESS
  rep11: ratio = 0.955262 (numerator 1.32145e+07, denominator 1.38334e+07) UNITLESS
  rep12: ratio = 0.973857 (numerator 1.34087e+07, denominator 1.37687e+07) UNITLESS
  rep13: ratio = 1.103372 (numerator 1.50565e+07, denominator 1.36459e+07) UNITLESS
  rep14: ratio = 0.940744 (numerator 1.39552e+07, denominator 1.48342e+07) UNITLESS
  rep15: ratio = 0.993924 (numerator 1.42434e+07, denominator 1.43305e+07) UNITLESS
  rep16: ratio = 0.896758 (numerator 1.30312e+07, denominator 1.45314e+07) UNITLESS
  rep17: ratio = 0.967968 (numerator 1.33724e+07, denominator 1.38149e+07) UNITLESS
  rep18: ratio = 1.215540 (numerator 1.5712e+07, denominator 1.29259e+07) UNITLESS
  rep19: ratio = 1.004878 (numerator 1.51537e+07, denominator 1.50802e+07) UNITLESS
  rep20: ratio = 0.969985 (numerator 1.39164e+07, denominator 1.4347e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.008471
  median of the per-rep paired ratios = 0.990920
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.972782, 1.045471]
  reps outside median ±20% of family f0 shuffle_ns ON/OFF (window [0.8 x 0.990920, 1.2 x 0.990920] = [0.792736, 1.189104]): rep18 ratio 1.215540
  median with outliers (20 reps) = 0.990920; median without them (19 reps) = 0.987917 (descriptive sensitivity only, NO threshold)

family f1 full_window_ns ON/mi (f1 full_window_ns ON/mi (descriptive; no threshold)):
  rep1: ratio = 1.419964 (numerator 1.34091e+08, denominator 9.44328e+07) UNITLESS
  rep2: ratio = 1.386335 (numerator 1.29763e+08, denominator 9.36017e+07) UNITLESS
  rep3: ratio = 1.386225 (numerator 1.30355e+08, denominator 9.40362e+07) UNITLESS
  rep4: ratio = 1.376584 (numerator 1.32125e+08, denominator 9.59803e+07) UNITLESS
  rep5: ratio = 1.381916 (numerator 1.31719e+08, denominator 9.5316e+07) UNITLESS
  rep6: ratio = 1.390259 (numerator 1.34555e+08, denominator 9.67844e+07) UNITLESS
  rep7: ratio = 1.363928 (numerator 1.33343e+08, denominator 9.7764e+07) UNITLESS
  rep8: ratio = 1.407377 (numerator 1.36599e+08, denominator 9.70593e+07) UNITLESS
  rep9: ratio = 1.422497 (numerator 1.36275e+08, denominator 9.58002e+07) UNITLESS
  rep10: ratio = 1.349619 (numerator 1.28295e+08, denominator 9.506e+07) UNITLESS
  rep11: ratio = 1.789214 (numerator 1.69708e+08, denominator 9.48504e+07) UNITLESS
  rep12: ratio = 1.380508 (numerator 1.33426e+08, denominator 9.66499e+07) UNITLESS
  rep13: ratio = 1.375608 (numerator 1.31343e+08, denominator 9.54796e+07) UNITLESS
  rep14: ratio = 1.357965 (numerator 1.30019e+08, denominator 9.57455e+07) UNITLESS
  rep15: ratio = 1.427029 (numerator 1.32963e+08, denominator 9.31745e+07) UNITLESS
  rep16: ratio = 1.404917 (numerator 1.3099e+08, denominator 9.32367e+07) UNITLESS
  rep17: ratio = 1.393649 (numerator 1.31081e+08, denominator 9.40562e+07) UNITLESS
  rep18: ratio = 1.371738 (numerator 1.31208e+08, denominator 9.5651e+07) UNITLESS
  rep19: ratio = 1.398734 (numerator 1.31732e+08, denominator 9.41794e+07) UNITLESS
  rep20: ratio = 1.373662 (numerator 1.30556e+08, denominator 9.5042e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.405405
  median of the per-rep paired ratios = 1.386280
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.367257, 1.444618]
  reps outside median ±20% of family f1 full_window_ns ON/mi (window [0.8 x 1.386280, 1.2 x 1.386280] = [1.109024, 1.663536]): rep11 ratio 1.789214
  median with outliers (20 reps) = 1.386280; median without them (19 reps) = 1.386225 (descriptive sensitivity only, NO threshold)

family f1 sample_ns ON/mi (f1 sample_ns ON/mi (descriptive; no threshold)):
  rep1: ratio = 1.726794 (numerator 1.7221e+06, denominator 997281) UNITLESS
  rep2: ratio = 1.697572 (numerator 1.73612e+06, denominator 1.02271e+06) UNITLESS
  rep3: ratio = 1.770804 (numerator 1.60902e+06, denominator 908639) UNITLESS
  rep4: ratio = 1.732231 (numerator 1.69832e+06, denominator 980426) UNITLESS
  rep5: ratio = 1.779536 (numerator 1.69548e+06, denominator 952763) UNITLESS
  rep6: ratio = 1.849776 (numerator 1.75888e+06, denominator 950861) UNITLESS
  rep7: ratio = 1.760775 (numerator 1.73946e+06, denominator 987895) UNITLESS
  rep8: ratio = 1.792891 (numerator 1.74167e+06, denominator 971431) UNITLESS
  rep9: ratio = 1.812062 (numerator 1.76705e+06, denominator 975158) UNITLESS
  rep10: ratio = 1.695248 (numerator 1.63378e+06, denominator 963741) UNITLESS
  rep11: ratio = 1.692592 (numerator 1.67017e+06, denominator 986755) UNITLESS
  rep12: ratio = 1.768630 (numerator 1.71866e+06, denominator 971744) UNITLESS
  rep13: ratio = 1.711013 (numerator 1.74007e+06, denominator 1.01698e+06) UNITLESS
  rep14: ratio = 1.722669 (numerator 1.64918e+06, denominator 957342) UNITLESS
  rep15: ratio = 1.832403 (numerator 1.75598e+06, denominator 958294) UNITLESS
  rep16: ratio = 1.779708 (numerator 1.68394e+06, denominator 946186) UNITLESS
  rep17: ratio = 1.779272 (numerator 1.795e+06, denominator 1.00884e+06) UNITLESS
  rep18: ratio = 1.770303 (numerator 1.73466e+06, denominator 979866) UNITLESS
  rep19: ratio = 1.846640 (numerator 1.7969e+06, denominator 973065) UNITLESS
  rep20: ratio = 1.751405 (numerator 1.72665e+06, denominator 985864) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.762992
  median of the per-rep paired ratios = 1.769467
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.740630, 1.785642]
  reps outside median ±20% of family f1 sample_ns ON/mi (window [0.8 x 1.769467, 1.2 x 1.769467] = [1.415573, 2.123360]): none
  median (no reps excluded) = 1.769467

family f1 free_only_ns ON/mi (f1 free_only_ns ON/mi (descriptive; no threshold)):
  rep1: ratio = 1.480007 (numerator 1.18765e+08, denominator 8.02462e+07) UNITLESS
  rep2: ratio = 1.452758 (numerator 1.15377e+08, denominator 7.94191e+07) UNITLESS
  rep3: ratio = 1.451018 (numerator 1.15951e+08, denominator 7.99102e+07) UNITLESS
  rep4: ratio = 1.447011 (numerator 1.17075e+08, denominator 8.09084e+07) UNITLESS
  rep5: ratio = 1.437695 (numerator 1.1619e+08, denominator 8.08168e+07) UNITLESS
  rep6: ratio = 1.443328 (numerator 1.18087e+08, denominator 8.18159e+07) UNITLESS
  rep7: ratio = 1.436031 (numerator 1.17205e+08, denominator 8.16174e+07) UNITLESS
  rep8: ratio = 1.476437 (numerator 1.21117e+08, denominator 8.20336e+07) UNITLESS
  rep9: ratio = 1.482009 (numerator 1.20385e+08, denominator 8.1231e+07) UNITLESS
  rep10: ratio = 1.431927 (numerator 1.14218e+08, denominator 7.97651e+07) UNITLESS
  rep11: ratio = 1.925852 (numerator 1.5545e+08, denominator 8.07176e+07) UNITLESS
  rep12: ratio = 1.444842 (numerator 1.1805e+08, denominator 8.17043e+07) UNITLESS
  rep13: ratio = 1.451810 (numerator 1.1708e+08, denominator 8.06441e+07) UNITLESS
  rep14: ratio = 1.443455 (numerator 1.15763e+08, denominator 8.01983e+07) UNITLESS
  rep15: ratio = 1.487790 (numerator 1.17882e+08, denominator 7.92329e+07) UNITLESS
  rep16: ratio = 1.465394 (numerator 1.16678e+08, denominator 7.96222e+07) UNITLESS
  rep17: ratio = 1.452464 (numerator 1.16917e+08, denominator 8.04957e+07) UNITLESS
  rep18: ratio = 1.431927 (numerator 1.16873e+08, denominator 8.16194e+07) UNITLESS
  rep19: ratio = 1.473407 (numerator 1.17444e+08, denominator 7.97095e+07) UNITLESS
  rep20: ratio = 1.433339 (numerator 1.15833e+08, denominator 8.08134e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.474303
  median of the per-rep paired ratios = 1.451414
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.430762, 1.519169]
  reps outside median ±20% of family f1 free_only_ns ON/mi (window [0.8 x 1.451414, 1.2 x 1.451414] = [1.161131, 1.741697]): rep11 ratio 1.925852
  median with outliers (20 reps) = 1.451414; median without them (19 reps) = 1.451018 (descriptive sensitivity only, NO threshold)

family f1 shuffle_ns ON/mi (f1 shuffle_ns ON/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.031443 (numerator 1.36029e+07, denominator 1.31882e+07) UNITLESS
  rep2: ratio = 0.961304 (numerator 1.26494e+07, denominator 1.31586e+07) UNITLESS
  rep3: ratio = 0.969101 (numerator 1.27938e+07, denominator 1.32017e+07) UNITLESS
  rep4: ratio = 0.947442 (numerator 1.33498e+07, denominator 1.40904e+07) UNITLESS
  rep5: ratio = 1.021168 (numerator 1.38322e+07, denominator 1.35455e+07) UNITLESS
  rep6: ratio = 1.049344 (numerator 1.47083e+07, denominator 1.40166e+07) UNITLESS
  rep7: ratio = 0.949839 (numerator 1.43974e+07, denominator 1.51577e+07) UNITLESS
  rep8: ratio = 0.977629 (numerator 1.37387e+07, denominator 1.40531e+07) UNITLESS
  rep9: ratio = 1.038938 (numerator 1.41224e+07, denominator 1.35931e+07) UNITLESS
  rep10: ratio = 0.868256 (numerator 1.24423e+07, denominator 1.43302e+07) UNITLESS
  rep11: ratio = 0.957500 (numerator 1.25863e+07, denominator 1.31449e+07) UNITLESS
  rep12: ratio = 0.977318 (numerator 1.36559e+07, denominator 1.39729e+07) UNITLESS
  rep13: ratio = 0.906222 (numerator 1.25217e+07, denominator 1.38174e+07) UNITLESS
  rep14: ratio = 0.864104 (numerator 1.26063e+07, denominator 1.45889e+07) UNITLESS
  rep15: ratio = 1.026277 (numerator 1.33234e+07, denominator 1.29823e+07) UNITLESS
  rep16: ratio = 0.996845 (numerator 1.26271e+07, denominator 1.26671e+07) UNITLESS
  rep17: ratio = 0.985616 (numerator 1.23684e+07, denominator 1.25489e+07) UNITLESS
  rep18: ratio = 0.965402 (numerator 1.25992e+07, denominator 1.30507e+07) UNITLESS
  rep19: ratio = 0.925423 (numerator 1.24892e+07, denominator 1.34957e+07) UNITLESS
  rep20: ratio = 0.981353 (numerator 1.2995e+07, denominator 1.3242e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.968696
  median of the per-rep paired ratios = 0.973210
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.944510, 0.993502]
  reps outside median ±20% of family f1 shuffle_ns ON/mi (window [0.8 x 0.973210, 1.2 x 0.973210] = [0.778568, 1.167851]): none
  median (no reps excluded) = 0.973210

family f1 shuffle_ns OFF/mi (f1 shuffle_ns OFF/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.081367 (numerator 1.42613e+07, denominator 1.31882e+07) UNITLESS
  rep2: ratio = 0.997690 (numerator 1.31282e+07, denominator 1.31586e+07) UNITLESS
  rep3: ratio = 0.984939 (numerator 1.30029e+07, denominator 1.32017e+07) UNITLESS
  rep4: ratio = 1.048313 (numerator 1.47711e+07, denominator 1.40904e+07) UNITLESS
  rep5: ratio = 1.036494 (numerator 1.40398e+07, denominator 1.35455e+07) UNITLESS
  rep6: ratio = 0.962906 (numerator 1.34967e+07, denominator 1.40166e+07) UNITLESS
  rep7: ratio = 0.890682 (numerator 1.35007e+07, denominator 1.51577e+07) UNITLESS
  rep8: ratio = 1.101785 (numerator 1.54835e+07, denominator 1.40531e+07) UNITLESS
  rep9: ratio = 1.043020 (numerator 1.41778e+07, denominator 1.35931e+07) UNITLESS
  rep10: ratio = 0.954147 (numerator 1.36731e+07, denominator 1.43302e+07) UNITLESS
  rep11: ratio = 0.975390 (numerator 1.28214e+07, denominator 1.31449e+07) UNITLESS
  rep12: ratio = 0.967840 (numerator 1.35235e+07, denominator 1.39729e+07) UNITLESS
  rep13: ratio = 1.056568 (numerator 1.45991e+07, denominator 1.38174e+07) UNITLESS
  rep14: ratio = 0.911381 (numerator 1.3296e+07, denominator 1.45889e+07) UNITLESS
  rep15: ratio = 0.976382 (numerator 1.26757e+07, denominator 1.29823e+07) UNITLESS
  rep16: ratio = 1.029855 (numerator 1.30452e+07, denominator 1.26671e+07) UNITLESS
  rep17: ratio = 1.044608 (numerator 1.31086e+07, denominator 1.25489e+07) UNITLESS
  rep18: ratio = 1.051319 (numerator 1.37205e+07, denominator 1.30507e+07) UNITLESS
  rep19: ratio = 0.959913 (numerator 1.29547e+07, denominator 1.34957e+07) UNITLESS
  rep20: ratio = 0.991173 (numerator 1.31251e+07, denominator 1.3242e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.001820
  median of the per-rep paired ratios = 0.994432
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.976045, 1.028275]
  reps outside median ±20% of family f1 shuffle_ns OFF/mi (window [0.8 x 0.994432, 1.2 x 0.994432] = [0.795545, 1.193318]): none
  median (no reps excluded) = 0.994432

family f1 shuffle_ns OFF_control/OFF (f1 shuffle_ns OFF_control/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.040081 (numerator 1.48329e+07, denominator 1.42613e+07) UNITLESS
  rep2: ratio = 1.000077 (numerator 1.31292e+07, denominator 1.31282e+07) UNITLESS
  rep3: ratio = 1.167327 (numerator 1.51786e+07, denominator 1.30029e+07) UNITLESS
  rep4: ratio = 0.883827 (numerator 1.30551e+07, denominator 1.47711e+07) UNITLESS
  rep5: ratio = 1.002623 (numerator 1.40766e+07, denominator 1.40398e+07) UNITLESS
  rep6: ratio = 1.005527 (numerator 1.35713e+07, denominator 1.34967e+07) UNITLESS
  rep7: ratio = 1.134212 (numerator 1.53126e+07, denominator 1.35007e+07) UNITLESS
  rep8: ratio = 0.905887 (numerator 1.40263e+07, denominator 1.54835e+07) UNITLESS
  rep9: ratio = 1.052507 (numerator 1.49223e+07, denominator 1.41778e+07) UNITLESS
  rep10: ratio = 1.001359 (numerator 1.36917e+07, denominator 1.36731e+07) UNITLESS
  rep11: ratio = 1.113183 (numerator 1.42726e+07, denominator 1.28214e+07) UNITLESS
  rep12: ratio = 1.072024 (numerator 1.44975e+07, denominator 1.35235e+07) UNITLESS
  rep13: ratio = 0.980836 (numerator 1.43193e+07, denominator 1.45991e+07) UNITLESS
  rep14: ratio = 0.992530 (numerator 1.31967e+07, denominator 1.3296e+07) UNITLESS
  rep15: ratio = 1.113965 (numerator 1.41203e+07, denominator 1.26757e+07) UNITLESS
  rep16: ratio = 0.991457 (numerator 1.29338e+07, denominator 1.30452e+07) UNITLESS
  rep17: ratio = 0.972572 (numerator 1.27491e+07, denominator 1.31086e+07) UNITLESS
  rep18: ratio = 0.982045 (numerator 1.34741e+07, denominator 1.37205e+07) UNITLESS
  rep19: ratio = 0.996984 (numerator 1.29156e+07, denominator 1.29547e+07) UNITLESS
  rep20: ratio = 0.973833 (numerator 1.27816e+07, denominator 1.31251e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.016747
  median of the per-rep paired ratios = 1.000718
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.983855, 1.050738]
  reps outside median ±20% of family f1 shuffle_ns OFF_control/OFF (window [0.8 x 1.000718, 1.2 x 1.000718] = [0.800574, 1.200861]): none
  median (no reps excluded) = 1.000718

family f1 shuffle_ns ON/OFF (f1 shuffle_ns ON/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 0.953833 (numerator 1.36029e+07, denominator 1.42613e+07) UNITLESS
  rep2: ratio = 0.963530 (numerator 1.26494e+07, denominator 1.31282e+07) UNITLESS
  rep3: ratio = 0.983920 (numerator 1.27938e+07, denominator 1.30029e+07) UNITLESS
  rep4: ratio = 0.903778 (numerator 1.33498e+07, denominator 1.47711e+07) UNITLESS
  rep5: ratio = 0.985214 (numerator 1.38322e+07, denominator 1.40398e+07) UNITLESS
  rep6: ratio = 1.089768 (numerator 1.47083e+07, denominator 1.34967e+07) UNITLESS
  rep7: ratio = 1.066418 (numerator 1.43974e+07, denominator 1.35007e+07) UNITLESS
  rep8: ratio = 0.887314 (numerator 1.37387e+07, denominator 1.54835e+07) UNITLESS
  rep9: ratio = 0.996087 (numerator 1.41224e+07, denominator 1.41778e+07) UNITLESS
  rep10: ratio = 0.909982 (numerator 1.24423e+07, denominator 1.36731e+07) UNITLESS
  rep11: ratio = 0.981659 (numerator 1.25863e+07, denominator 1.28214e+07) UNITLESS
  rep12: ratio = 1.009794 (numerator 1.36559e+07, denominator 1.35235e+07) UNITLESS
  rep13: ratio = 0.857704 (numerator 1.25217e+07, denominator 1.45991e+07) UNITLESS
  rep14: ratio = 0.948125 (numerator 1.26063e+07, denominator 1.3296e+07) UNITLESS
  rep15: ratio = 1.051102 (numerator 1.33234e+07, denominator 1.26757e+07) UNITLESS
  rep16: ratio = 0.967946 (numerator 1.26271e+07, denominator 1.30452e+07) UNITLESS
  rep17: ratio = 0.943527 (numerator 1.23684e+07, denominator 1.31086e+07) UNITLESS
  rep18: ratio = 0.918277 (numerator 1.25992e+07, denominator 1.37205e+07) UNITLESS
  rep19: ratio = 0.964070 (numerator 1.24892e+07, denominator 1.29547e+07) UNITLESS
  rep20: ratio = 0.990092 (numerator 1.2995e+07, denominator 1.31251e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.966937
  median of the per-rep paired ratios = 0.966008
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.940061, 0.994581]
  reps outside median ±20% of family f1 shuffle_ns ON/OFF (window [0.8 x 0.966008, 1.2 x 0.966008] = [0.772806, 1.159210]): none
  median (no reps excluded) = 0.966008

family f1 full_window_ns OFF/mi (f1 full_window_ns OFF/mi (descriptive; no threshold)):
  rep1: ratio = 1.654846 (numerator 1.56272e+08, denominator 9.44328e+07) UNITLESS
  rep2: ratio = 1.582132 (numerator 1.4809e+08, denominator 9.36017e+07) UNITLESS
  rep3: ratio = 1.583612 (numerator 1.48917e+08, denominator 9.40362e+07) UNITLESS
  rep4: ratio = 1.577190 (numerator 1.51379e+08, denominator 9.59803e+07) UNITLESS
  rep5: ratio = 1.572878 (numerator 1.4992e+08, denominator 9.5316e+07) UNITLESS
  rep6: ratio = 1.541061 (numerator 1.49151e+08, denominator 9.67844e+07) UNITLESS
  rep7: ratio = 1.560316 (numerator 1.52543e+08, denominator 9.7764e+07) UNITLESS
  rep8: ratio = 1.582146 (numerator 1.53562e+08, denominator 9.70593e+07) UNITLESS
  rep9: ratio = 1.575735 (numerator 1.50956e+08, denominator 9.58002e+07) UNITLESS
  rep10: ratio = 1.541382 (numerator 1.46524e+08, denominator 9.506e+07) UNITLESS
  rep11: ratio = 1.580690 (numerator 1.49929e+08, denominator 9.48504e+07) UNITLESS
  rep12: ratio = 1.527359 (numerator 1.47619e+08, denominator 9.66499e+07) UNITLESS
  rep13: ratio = 1.588980 (numerator 1.51715e+08, denominator 9.54796e+07) UNITLESS
  rep14: ratio = 1.553729 (numerator 1.48763e+08, denominator 9.57455e+07) UNITLESS
  rep15: ratio = 1.564936 (numerator 1.45812e+08, denominator 9.31745e+07) UNITLESS
  rep16: ratio = 1.589284 (numerator 1.4818e+08, denominator 9.32367e+07) UNITLESS
  rep17: ratio = 1.581174 (numerator 1.48719e+08, denominator 9.40562e+07) UNITLESS
  rep18: ratio = 1.560954 (numerator 1.49307e+08, denominator 9.5651e+07) UNITLESS
  rep19: ratio = 1.573485 (numerator 1.4819e+08, denominator 9.41794e+07) UNITLESS
  rep20: ratio = 1.557824 (numerator 1.48059e+08, denominator 9.5042e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.572286
  median of the per-rep paired ratios = 1.574610
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.560338, 1.584325]
  reps outside median ±20% of family f1 full_window_ns OFF/mi (window [0.8 x 1.574610, 1.2 x 1.574610] = [1.259688, 1.889532]): none
  median (no reps excluded) = 1.574610

family f1 sample_ns OFF/mi (f1 sample_ns OFF/mi (descriptive; no threshold)):
  rep1: ratio = 1.276147 (numerator 1.27268e+06, denominator 997281) UNITLESS
  rep2: ratio = 1.245809 (numerator 1.2741e+06, denominator 1.02271e+06) UNITLESS
  rep3: ratio = 1.333695 (numerator 1.21185e+06, denominator 908639) UNITLESS
  rep4: ratio = 1.281845 (numerator 1.25675e+06, denominator 980426) UNITLESS
  rep5: ratio = 1.312819 (numerator 1.2508e+06, denominator 952763) UNITLESS
  rep6: ratio = 1.317938 (numerator 1.25318e+06, denominator 950861) UNITLESS
  rep7: ratio = 1.275232 (numerator 1.2598e+06, denominator 987895) UNITLESS
  rep8: ratio = 1.303906 (numerator 1.26666e+06, denominator 971431) UNITLESS
  rep9: ratio = 1.299441 (numerator 1.26716e+06, denominator 975158) UNITLESS
  rep10: ratio = 1.312266 (numerator 1.26468e+06, denominator 963741) UNITLESS
  rep11: ratio = 1.295748 (numerator 1.27859e+06, denominator 986755) UNITLESS
  rep12: ratio = 1.293936 (numerator 1.25738e+06, denominator 971744) UNITLESS
  rep13: ratio = 1.258213 (numerator 1.27958e+06, denominator 1.01698e+06) UNITLESS
  rep14: ratio = 1.309888 (numerator 1.25401e+06, denominator 957342) UNITLESS
  rep15: ratio = 1.301354 (numerator 1.24708e+06, denominator 958294) UNITLESS
  rep16: ratio = 1.335504 (numerator 1.26364e+06, denominator 946186) UNITLESS
  rep17: ratio = 1.270552 (numerator 1.28178e+06, denominator 1.00884e+06) UNITLESS
  rep18: ratio = 1.283375 (numerator 1.25754e+06, denominator 979866) UNITLESS
  rep19: ratio = 1.277762 (numerator 1.24334e+06, denominator 973065) UNITLESS
  rep20: ratio = 1.284902 (numerator 1.26674e+06, denominator 985864) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.293315
  median of the per-rep paired ratios = 1.294842
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.282394, 1.304329]
  reps outside median ±20% of family f1 sample_ns OFF/mi (window [0.8 x 1.294842, 1.2 x 1.294842] = [1.035874, 1.553811]): none
  median (no reps excluded) = 1.294842

family f1 free_only_ns OFF/mi (f1 free_only_ns OFF/mi (descriptive; no threshold)):
  rep1: ratio = 1.753805 (numerator 1.40736e+08, denominator 8.02462e+07) UNITLESS
  rep2: ratio = 1.683311 (numerator 1.33687e+08, denominator 7.94191e+07) UNITLESS
  rep3: ratio = 1.685653 (numerator 1.34701e+08, denominator 7.99102e+07) UNITLESS
  rep4: ratio = 1.672882 (numerator 1.3535e+08, denominator 8.09084e+07) UNITLESS
  rep5: ratio = 1.665852 (numerator 1.34629e+08, denominator 8.08168e+07) UNITLESS
  rep6: ratio = 1.642706 (numerator 1.34399e+08, denominator 8.18159e+07) UNITLESS
  rep7: ratio = 1.688135 (numerator 1.37781e+08, denominator 8.16174e+07) UNITLESS
  rep8: ratio = 1.667738 (numerator 1.36811e+08, denominator 8.20336e+07) UNITLESS
  rep9: ratio = 1.668201 (numerator 1.3551e+08, denominator 8.1231e+07) UNITLESS
  rep10: ratio = 1.649655 (numerator 1.31585e+08, denominator 7.97651e+07) UNITLESS
  rep11: ratio = 1.682756 (numerator 1.35828e+08, denominator 8.07176e+07) UNITLESS
  rep12: ratio = 1.625826 (numerator 1.32837e+08, denominator 8.17043e+07) UNITLESS
  rep13: ratio = 1.684379 (numerator 1.35835e+08, denominator 8.06441e+07) UNITLESS
  rep14: ratio = 1.673497 (numerator 1.34212e+08, denominator 8.01983e+07) UNITLESS
  rep15: ratio = 1.664564 (numerator 1.31888e+08, denominator 7.92329e+07) UNITLESS
  rep16: ratio = 1.681311 (numerator 1.3387e+08, denominator 7.96222e+07) UNITLESS
  rep17: ratio = 1.668759 (numerator 1.34328e+08, denominator 8.04957e+07) UNITLESS
  rep18: ratio = 1.645783 (numerator 1.34328e+08, denominator 8.16194e+07) UNITLESS
  rep19: ratio = 1.680992 (numerator 1.33991e+08, denominator 7.97095e+07) UNITLESS
  rep20: ratio = 1.654008 (numerator 1.33666e+08, denominator 8.08134e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.671808
  median of the per-rep paired ratios = 1.670820
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.660032, 1.683669]
  reps outside median ±20% of family f1 free_only_ns OFF/mi (window [0.8 x 1.670820, 1.2 x 1.670820] = [1.336656, 2.004985]): none
  median (no reps excluded) = 1.670820

family f1 shuffle_ns ON/mi (f1 shuffle_ns ON/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.031443 (numerator 1.36029e+07, denominator 1.31882e+07) UNITLESS
  rep2: ratio = 0.961304 (numerator 1.26494e+07, denominator 1.31586e+07) UNITLESS
  rep3: ratio = 0.969101 (numerator 1.27938e+07, denominator 1.32017e+07) UNITLESS
  rep4: ratio = 0.947442 (numerator 1.33498e+07, denominator 1.40904e+07) UNITLESS
  rep5: ratio = 1.021168 (numerator 1.38322e+07, denominator 1.35455e+07) UNITLESS
  rep6: ratio = 1.049344 (numerator 1.47083e+07, denominator 1.40166e+07) UNITLESS
  rep7: ratio = 0.949839 (numerator 1.43974e+07, denominator 1.51577e+07) UNITLESS
  rep8: ratio = 0.977629 (numerator 1.37387e+07, denominator 1.40531e+07) UNITLESS
  rep9: ratio = 1.038938 (numerator 1.41224e+07, denominator 1.35931e+07) UNITLESS
  rep10: ratio = 0.868256 (numerator 1.24423e+07, denominator 1.43302e+07) UNITLESS
  rep11: ratio = 0.957500 (numerator 1.25863e+07, denominator 1.31449e+07) UNITLESS
  rep12: ratio = 0.977318 (numerator 1.36559e+07, denominator 1.39729e+07) UNITLESS
  rep13: ratio = 0.906222 (numerator 1.25217e+07, denominator 1.38174e+07) UNITLESS
  rep14: ratio = 0.864104 (numerator 1.26063e+07, denominator 1.45889e+07) UNITLESS
  rep15: ratio = 1.026277 (numerator 1.33234e+07, denominator 1.29823e+07) UNITLESS
  rep16: ratio = 0.996845 (numerator 1.26271e+07, denominator 1.26671e+07) UNITLESS
  rep17: ratio = 0.985616 (numerator 1.23684e+07, denominator 1.25489e+07) UNITLESS
  rep18: ratio = 0.965402 (numerator 1.25992e+07, denominator 1.30507e+07) UNITLESS
  rep19: ratio = 0.925423 (numerator 1.24892e+07, denominator 1.34957e+07) UNITLESS
  rep20: ratio = 0.981353 (numerator 1.2995e+07, denominator 1.3242e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.968696
  median of the per-rep paired ratios = 0.973210
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.944510, 0.993502]
  reps outside median ±20% of family f1 shuffle_ns ON/mi (window [0.8 x 0.973210, 1.2 x 0.973210] = [0.778568, 1.167851]): none
  median (no reps excluded) = 0.973210

family f1 shuffle_ns OFF/mi (f1 shuffle_ns OFF/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.081367 (numerator 1.42613e+07, denominator 1.31882e+07) UNITLESS
  rep2: ratio = 0.997690 (numerator 1.31282e+07, denominator 1.31586e+07) UNITLESS
  rep3: ratio = 0.984939 (numerator 1.30029e+07, denominator 1.32017e+07) UNITLESS
  rep4: ratio = 1.048313 (numerator 1.47711e+07, denominator 1.40904e+07) UNITLESS
  rep5: ratio = 1.036494 (numerator 1.40398e+07, denominator 1.35455e+07) UNITLESS
  rep6: ratio = 0.962906 (numerator 1.34967e+07, denominator 1.40166e+07) UNITLESS
  rep7: ratio = 0.890682 (numerator 1.35007e+07, denominator 1.51577e+07) UNITLESS
  rep8: ratio = 1.101785 (numerator 1.54835e+07, denominator 1.40531e+07) UNITLESS
  rep9: ratio = 1.043020 (numerator 1.41778e+07, denominator 1.35931e+07) UNITLESS
  rep10: ratio = 0.954147 (numerator 1.36731e+07, denominator 1.43302e+07) UNITLESS
  rep11: ratio = 0.975390 (numerator 1.28214e+07, denominator 1.31449e+07) UNITLESS
  rep12: ratio = 0.967840 (numerator 1.35235e+07, denominator 1.39729e+07) UNITLESS
  rep13: ratio = 1.056568 (numerator 1.45991e+07, denominator 1.38174e+07) UNITLESS
  rep14: ratio = 0.911381 (numerator 1.3296e+07, denominator 1.45889e+07) UNITLESS
  rep15: ratio = 0.976382 (numerator 1.26757e+07, denominator 1.29823e+07) UNITLESS
  rep16: ratio = 1.029855 (numerator 1.30452e+07, denominator 1.26671e+07) UNITLESS
  rep17: ratio = 1.044608 (numerator 1.31086e+07, denominator 1.25489e+07) UNITLESS
  rep18: ratio = 1.051319 (numerator 1.37205e+07, denominator 1.30507e+07) UNITLESS
  rep19: ratio = 0.959913 (numerator 1.29547e+07, denominator 1.34957e+07) UNITLESS
  rep20: ratio = 0.991173 (numerator 1.31251e+07, denominator 1.3242e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.001820
  median of the per-rep paired ratios = 0.994432
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.976045, 1.028275]
  reps outside median ±20% of family f1 shuffle_ns OFF/mi (window [0.8 x 0.994432, 1.2 x 0.994432] = [0.795545, 1.193318]): none
  median (no reps excluded) = 0.994432

family f1 shuffle_ns OFF_control/OFF (f1 shuffle_ns OFF_control/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.040081 (numerator 1.48329e+07, denominator 1.42613e+07) UNITLESS
  rep2: ratio = 1.000077 (numerator 1.31292e+07, denominator 1.31282e+07) UNITLESS
  rep3: ratio = 1.167327 (numerator 1.51786e+07, denominator 1.30029e+07) UNITLESS
  rep4: ratio = 0.883827 (numerator 1.30551e+07, denominator 1.47711e+07) UNITLESS
  rep5: ratio = 1.002623 (numerator 1.40766e+07, denominator 1.40398e+07) UNITLESS
  rep6: ratio = 1.005527 (numerator 1.35713e+07, denominator 1.34967e+07) UNITLESS
  rep7: ratio = 1.134212 (numerator 1.53126e+07, denominator 1.35007e+07) UNITLESS
  rep8: ratio = 0.905887 (numerator 1.40263e+07, denominator 1.54835e+07) UNITLESS
  rep9: ratio = 1.052507 (numerator 1.49223e+07, denominator 1.41778e+07) UNITLESS
  rep10: ratio = 1.001359 (numerator 1.36917e+07, denominator 1.36731e+07) UNITLESS
  rep11: ratio = 1.113183 (numerator 1.42726e+07, denominator 1.28214e+07) UNITLESS
  rep12: ratio = 1.072024 (numerator 1.44975e+07, denominator 1.35235e+07) UNITLESS
  rep13: ratio = 0.980836 (numerator 1.43193e+07, denominator 1.45991e+07) UNITLESS
  rep14: ratio = 0.992530 (numerator 1.31967e+07, denominator 1.3296e+07) UNITLESS
  rep15: ratio = 1.113965 (numerator 1.41203e+07, denominator 1.26757e+07) UNITLESS
  rep16: ratio = 0.991457 (numerator 1.29338e+07, denominator 1.30452e+07) UNITLESS
  rep17: ratio = 0.972572 (numerator 1.27491e+07, denominator 1.31086e+07) UNITLESS
  rep18: ratio = 0.982045 (numerator 1.34741e+07, denominator 1.37205e+07) UNITLESS
  rep19: ratio = 0.996984 (numerator 1.29156e+07, denominator 1.29547e+07) UNITLESS
  rep20: ratio = 0.973833 (numerator 1.27816e+07, denominator 1.31251e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.016747
  median of the per-rep paired ratios = 1.000718
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.983855, 1.050738]
  reps outside median ±20% of family f1 shuffle_ns OFF_control/OFF (window [0.8 x 1.000718, 1.2 x 1.000718] = [0.800574, 1.200861]): none
  median (no reps excluded) = 1.000718

family f1 shuffle_ns ON/OFF (f1 shuffle_ns ON/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 0.953833 (numerator 1.36029e+07, denominator 1.42613e+07) UNITLESS
  rep2: ratio = 0.963530 (numerator 1.26494e+07, denominator 1.31282e+07) UNITLESS
  rep3: ratio = 0.983920 (numerator 1.27938e+07, denominator 1.30029e+07) UNITLESS
  rep4: ratio = 0.903778 (numerator 1.33498e+07, denominator 1.47711e+07) UNITLESS
  rep5: ratio = 0.985214 (numerator 1.38322e+07, denominator 1.40398e+07) UNITLESS
  rep6: ratio = 1.089768 (numerator 1.47083e+07, denominator 1.34967e+07) UNITLESS
  rep7: ratio = 1.066418 (numerator 1.43974e+07, denominator 1.35007e+07) UNITLESS
  rep8: ratio = 0.887314 (numerator 1.37387e+07, denominator 1.54835e+07) UNITLESS
  rep9: ratio = 0.996087 (numerator 1.41224e+07, denominator 1.41778e+07) UNITLESS
  rep10: ratio = 0.909982 (numerator 1.24423e+07, denominator 1.36731e+07) UNITLESS
  rep11: ratio = 0.981659 (numerator 1.25863e+07, denominator 1.28214e+07) UNITLESS
  rep12: ratio = 1.009794 (numerator 1.36559e+07, denominator 1.35235e+07) UNITLESS
  rep13: ratio = 0.857704 (numerator 1.25217e+07, denominator 1.45991e+07) UNITLESS
  rep14: ratio = 0.948125 (numerator 1.26063e+07, denominator 1.3296e+07) UNITLESS
  rep15: ratio = 1.051102 (numerator 1.33234e+07, denominator 1.26757e+07) UNITLESS
  rep16: ratio = 0.967946 (numerator 1.26271e+07, denominator 1.30452e+07) UNITLESS
  rep17: ratio = 0.943527 (numerator 1.23684e+07, denominator 1.31086e+07) UNITLESS
  rep18: ratio = 0.918277 (numerator 1.25992e+07, denominator 1.37205e+07) UNITLESS
  rep19: ratio = 0.964070 (numerator 1.24892e+07, denominator 1.29547e+07) UNITLESS
  rep20: ratio = 0.990092 (numerator 1.2995e+07, denominator 1.31251e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.966937
  median of the per-rep paired ratios = 0.966008
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.940061, 0.994581]
  reps outside median ±20% of family f1 shuffle_ns ON/OFF (window [0.8 x 0.966008, 1.2 x 0.966008] = [0.772806, 1.159210]): none
  median (no reps excluded) = 0.966008

family f1 full_window_ns OFF_control/OFF (f1 full_window_ns OFF_control/OFF (descriptive; no threshold)):
  rep1: ratio = 0.982401 (numerator 1.53521e+08, denominator 1.56272e+08) UNITLESS
  rep2: ratio = 0.985860 (numerator 1.45996e+08, denominator 1.4809e+08) UNITLESS
  rep3: ratio = 1.013095 (numerator 1.50867e+08, denominator 1.48917e+08) UNITLESS
  rep4: ratio = 0.991535 (numerator 1.50098e+08, denominator 1.51379e+08) UNITLESS
  rep5: ratio = 1.014499 (numerator 1.52094e+08, denominator 1.4992e+08) UNITLESS
  rep6: ratio = 1.007195 (numerator 1.50224e+08, denominator 1.49151e+08) UNITLESS
  rep7: ratio = 1.008532 (numerator 1.53844e+08, denominator 1.52543e+08) UNITLESS
  rep8: ratio = 0.976337 (numerator 1.49928e+08, denominator 1.53562e+08) UNITLESS
  rep9: ratio = 1.008489 (numerator 1.52237e+08, denominator 1.50956e+08) UNITLESS
  rep10: ratio = 1.006163 (numerator 1.47427e+08, denominator 1.46524e+08) UNITLESS
  rep11: ratio = 1.255322 (numerator 1.88209e+08, denominator 1.49929e+08) UNITLESS
  rep12: ratio = 1.017189 (numerator 1.50157e+08, denominator 1.47619e+08) UNITLESS
  rep13: ratio = 0.992090 (numerator 1.50515e+08, denominator 1.51715e+08) UNITLESS
  rep14: ratio = 0.986094 (numerator 1.46694e+08, denominator 1.48763e+08) UNITLESS
  rep15: ratio = 1.008983 (numerator 1.47122e+08, denominator 1.45812e+08) UNITLESS
  rep16: ratio = 1.002533 (numerator 1.48555e+08, denominator 1.4818e+08) UNITLESS
  rep17: ratio = 0.994956 (numerator 1.47969e+08, denominator 1.48719e+08) UNITLESS
  rep18: ratio = 0.994718 (numerator 1.48518e+08, denominator 1.49307e+08) UNITLESS
  rep19: ratio = 1.003179 (numerator 1.48661e+08, denominator 1.4819e+08) UNITLESS
  rep20: ratio = 1.002842 (numerator 1.48479e+08, denominator 1.48059e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.011205
  median of the per-rep paired ratios = 1.003010
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.986815, 1.036197]
  reps outside median ±20% of family f1 full_window_ns OFF_control/OFF (window [0.8 x 1.003010, 1.2 x 1.003010] = [0.802408, 1.203612]): rep11 ratio 1.255322
  median with outliers (20 reps) = 1.003010; median without them (19 reps) = 1.002842 (descriptive sensitivity only, NO threshold)

family f1 sample_ns OFF_control/OFF (f1 sample_ns OFF_control/OFF (descriptive; no threshold)):
  rep1: ratio = 0.997490 (numerator 1.26948e+06, denominator 1.27268e+06) UNITLESS
  rep2: ratio = 0.976270 (numerator 1.24386e+06, denominator 1.2741e+06) UNITLESS
  rep3: ratio = 1.051485 (numerator 1.27424e+06, denominator 1.21185e+06) UNITLESS
  rep4: ratio = 0.982285 (numerator 1.23449e+06, denominator 1.25675e+06) UNITLESS
  rep5: ratio = 1.006419 (numerator 1.25883e+06, denominator 1.2508e+06) UNITLESS
  rep6: ratio = 1.025788 (numerator 1.28549e+06, denominator 1.25318e+06) UNITLESS
  rep7: ratio = 1.069821 (numerator 1.34776e+06, denominator 1.2598e+06) UNITLESS
  rep8: ratio = 1.009119 (numerator 1.2782e+06, denominator 1.26666e+06) UNITLESS
  rep9: ratio = 1.009974 (numerator 1.2798e+06, denominator 1.26716e+06) UNITLESS
  rep10: ratio = 1.009891 (numerator 1.27719e+06, denominator 1.26468e+06) UNITLESS
  rep11: ratio = 1.017820 (numerator 1.30137e+06, denominator 1.27859e+06) UNITLESS
  rep12: ratio = 1.015070 (numerator 1.27632e+06, denominator 1.25738e+06) UNITLESS
  rep13: ratio = 0.994451 (numerator 1.27248e+06, denominator 1.27958e+06) UNITLESS
  rep14: ratio = 1.011564 (numerator 1.26851e+06, denominator 1.25401e+06) UNITLESS
  rep15: ratio = 1.006449 (numerator 1.25512e+06, denominator 1.24708e+06) UNITLESS
  rep16: ratio = 1.005246 (numerator 1.27026e+06, denominator 1.26364e+06) UNITLESS
  rep17: ratio = 1.007789 (numerator 1.29177e+06, denominator 1.28178e+06) UNITLESS
  rep18: ratio = 0.980505 (numerator 1.23302e+06, denominator 1.25754e+06) UNITLESS
  rep19: ratio = 1.010785 (numerator 1.25675e+06, denominator 1.24334e+06) UNITLESS
  rep20: ratio = 0.999566 (numerator 1.26619e+06, denominator 1.26674e+06) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.009170
  median of the per-rep paired ratios = 1.008454
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.999167, 1.019274]
  reps outside median ±20% of family f1 sample_ns OFF_control/OFF (window [0.8 x 1.008454, 1.2 x 1.008454] = [0.806763, 1.210145]): none
  median (no reps excluded) = 1.008454

family f1 free_only_ns OFF_control/OFF (f1 free_only_ns OFF_control/OFF (descriptive; no threshold)):
  rep1: ratio = 0.976424 (numerator 1.37418e+08, denominator 1.40736e+08) UNITLESS
  rep2: ratio = 0.984554 (numerator 1.31622e+08, denominator 1.33687e+08) UNITLESS
  rep3: ratio = 0.997863 (numerator 1.34413e+08, denominator 1.34701e+08) UNITLESS
  rep4: ratio = 1.003375 (numerator 1.35807e+08, denominator 1.3535e+08) UNITLESS
  rep5: ratio = 1.015813 (numerator 1.36758e+08, denominator 1.34629e+08) UNITLESS
  rep6: ratio = 1.007191 (numerator 1.35366e+08, denominator 1.34399e+08) UNITLESS
  rep7: ratio = 0.995657 (numerator 1.37183e+08, denominator 1.37781e+08) UNITLESS
  rep8: ratio = 0.984009 (numerator 1.34623e+08, denominator 1.36811e+08) UNITLESS
  rep9: ratio = 1.003871 (numerator 1.36034e+08, denominator 1.3551e+08) UNITLESS
  rep10: ratio = 1.006627 (numerator 1.32457e+08, denominator 1.31585e+08) UNITLESS
  rep11: ratio = 1.270973 (numerator 1.72634e+08, denominator 1.35828e+08) UNITLESS
  rep12: ratio = 1.011628 (numerator 1.34382e+08, denominator 1.32837e+08) UNITLESS
  rep13: ratio = 0.993278 (numerator 1.34922e+08, denominator 1.35835e+08) UNITLESS
  rep14: ratio = 0.985218 (numerator 1.32228e+08, denominator 1.34212e+08) UNITLESS
  rep15: ratio = 0.998915 (numerator 1.31745e+08, denominator 1.31888e+08) UNITLESS
  rep16: ratio = 1.003588 (numerator 1.3435e+08, denominator 1.3387e+08) UNITLESS
  rep17: ratio = 0.997017 (numerator 1.33927e+08, denominator 1.34328e+08) UNITLESS
  rep18: ratio = 0.996146 (numerator 1.3381e+08, denominator 1.34328e+08) UNITLESS
  rep19: ratio = 1.003707 (numerator 1.34488e+08, denominator 1.33991e+08) UNITLESS
  rep20: ratio = 1.005719 (numerator 1.3443e+08, denominator 1.33666e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.010526
  median of the per-rep paired ratios = 1.001145
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.984895, 1.036823]
  reps outside median ±20% of family f1 free_only_ns OFF_control/OFF (window [0.8 x 1.001145, 1.2 x 1.001145] = [0.800916, 1.201374]): rep11 ratio 1.270973
  median with outliers (20 reps) = 1.001145; median without them (19 reps) = 0.998915 (descriptive sensitivity only, NO threshold)

family f1 shuffle_ns ON/mi (f1 shuffle_ns ON/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.031443 (numerator 1.36029e+07, denominator 1.31882e+07) UNITLESS
  rep2: ratio = 0.961304 (numerator 1.26494e+07, denominator 1.31586e+07) UNITLESS
  rep3: ratio = 0.969101 (numerator 1.27938e+07, denominator 1.32017e+07) UNITLESS
  rep4: ratio = 0.947442 (numerator 1.33498e+07, denominator 1.40904e+07) UNITLESS
  rep5: ratio = 1.021168 (numerator 1.38322e+07, denominator 1.35455e+07) UNITLESS
  rep6: ratio = 1.049344 (numerator 1.47083e+07, denominator 1.40166e+07) UNITLESS
  rep7: ratio = 0.949839 (numerator 1.43974e+07, denominator 1.51577e+07) UNITLESS
  rep8: ratio = 0.977629 (numerator 1.37387e+07, denominator 1.40531e+07) UNITLESS
  rep9: ratio = 1.038938 (numerator 1.41224e+07, denominator 1.35931e+07) UNITLESS
  rep10: ratio = 0.868256 (numerator 1.24423e+07, denominator 1.43302e+07) UNITLESS
  rep11: ratio = 0.957500 (numerator 1.25863e+07, denominator 1.31449e+07) UNITLESS
  rep12: ratio = 0.977318 (numerator 1.36559e+07, denominator 1.39729e+07) UNITLESS
  rep13: ratio = 0.906222 (numerator 1.25217e+07, denominator 1.38174e+07) UNITLESS
  rep14: ratio = 0.864104 (numerator 1.26063e+07, denominator 1.45889e+07) UNITLESS
  rep15: ratio = 1.026277 (numerator 1.33234e+07, denominator 1.29823e+07) UNITLESS
  rep16: ratio = 0.996845 (numerator 1.26271e+07, denominator 1.26671e+07) UNITLESS
  rep17: ratio = 0.985616 (numerator 1.23684e+07, denominator 1.25489e+07) UNITLESS
  rep18: ratio = 0.965402 (numerator 1.25992e+07, denominator 1.30507e+07) UNITLESS
  rep19: ratio = 0.925423 (numerator 1.24892e+07, denominator 1.34957e+07) UNITLESS
  rep20: ratio = 0.981353 (numerator 1.2995e+07, denominator 1.3242e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.968696
  median of the per-rep paired ratios = 0.973210
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.944510, 0.993502]
  reps outside median ±20% of family f1 shuffle_ns ON/mi (window [0.8 x 0.973210, 1.2 x 0.973210] = [0.778568, 1.167851]): none
  median (no reps excluded) = 0.973210

family f1 shuffle_ns OFF/mi (f1 shuffle_ns OFF/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.081367 (numerator 1.42613e+07, denominator 1.31882e+07) UNITLESS
  rep2: ratio = 0.997690 (numerator 1.31282e+07, denominator 1.31586e+07) UNITLESS
  rep3: ratio = 0.984939 (numerator 1.30029e+07, denominator 1.32017e+07) UNITLESS
  rep4: ratio = 1.048313 (numerator 1.47711e+07, denominator 1.40904e+07) UNITLESS
  rep5: ratio = 1.036494 (numerator 1.40398e+07, denominator 1.35455e+07) UNITLESS
  rep6: ratio = 0.962906 (numerator 1.34967e+07, denominator 1.40166e+07) UNITLESS
  rep7: ratio = 0.890682 (numerator 1.35007e+07, denominator 1.51577e+07) UNITLESS
  rep8: ratio = 1.101785 (numerator 1.54835e+07, denominator 1.40531e+07) UNITLESS
  rep9: ratio = 1.043020 (numerator 1.41778e+07, denominator 1.35931e+07) UNITLESS
  rep10: ratio = 0.954147 (numerator 1.36731e+07, denominator 1.43302e+07) UNITLESS
  rep11: ratio = 0.975390 (numerator 1.28214e+07, denominator 1.31449e+07) UNITLESS
  rep12: ratio = 0.967840 (numerator 1.35235e+07, denominator 1.39729e+07) UNITLESS
  rep13: ratio = 1.056568 (numerator 1.45991e+07, denominator 1.38174e+07) UNITLESS
  rep14: ratio = 0.911381 (numerator 1.3296e+07, denominator 1.45889e+07) UNITLESS
  rep15: ratio = 0.976382 (numerator 1.26757e+07, denominator 1.29823e+07) UNITLESS
  rep16: ratio = 1.029855 (numerator 1.30452e+07, denominator 1.26671e+07) UNITLESS
  rep17: ratio = 1.044608 (numerator 1.31086e+07, denominator 1.25489e+07) UNITLESS
  rep18: ratio = 1.051319 (numerator 1.37205e+07, denominator 1.30507e+07) UNITLESS
  rep19: ratio = 0.959913 (numerator 1.29547e+07, denominator 1.34957e+07) UNITLESS
  rep20: ratio = 0.991173 (numerator 1.31251e+07, denominator 1.3242e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.001820
  median of the per-rep paired ratios = 0.994432
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.976045, 1.028275]
  reps outside median ±20% of family f1 shuffle_ns OFF/mi (window [0.8 x 0.994432, 1.2 x 0.994432] = [0.795545, 1.193318]): none
  median (no reps excluded) = 0.994432

family f1 shuffle_ns OFF_control/OFF (f1 shuffle_ns OFF_control/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.040081 (numerator 1.48329e+07, denominator 1.42613e+07) UNITLESS
  rep2: ratio = 1.000077 (numerator 1.31292e+07, denominator 1.31282e+07) UNITLESS
  rep3: ratio = 1.167327 (numerator 1.51786e+07, denominator 1.30029e+07) UNITLESS
  rep4: ratio = 0.883827 (numerator 1.30551e+07, denominator 1.47711e+07) UNITLESS
  rep5: ratio = 1.002623 (numerator 1.40766e+07, denominator 1.40398e+07) UNITLESS
  rep6: ratio = 1.005527 (numerator 1.35713e+07, denominator 1.34967e+07) UNITLESS
  rep7: ratio = 1.134212 (numerator 1.53126e+07, denominator 1.35007e+07) UNITLESS
  rep8: ratio = 0.905887 (numerator 1.40263e+07, denominator 1.54835e+07) UNITLESS
  rep9: ratio = 1.052507 (numerator 1.49223e+07, denominator 1.41778e+07) UNITLESS
  rep10: ratio = 1.001359 (numerator 1.36917e+07, denominator 1.36731e+07) UNITLESS
  rep11: ratio = 1.113183 (numerator 1.42726e+07, denominator 1.28214e+07) UNITLESS
  rep12: ratio = 1.072024 (numerator 1.44975e+07, denominator 1.35235e+07) UNITLESS
  rep13: ratio = 0.980836 (numerator 1.43193e+07, denominator 1.45991e+07) UNITLESS
  rep14: ratio = 0.992530 (numerator 1.31967e+07, denominator 1.3296e+07) UNITLESS
  rep15: ratio = 1.113965 (numerator 1.41203e+07, denominator 1.26757e+07) UNITLESS
  rep16: ratio = 0.991457 (numerator 1.29338e+07, denominator 1.30452e+07) UNITLESS
  rep17: ratio = 0.972572 (numerator 1.27491e+07, denominator 1.31086e+07) UNITLESS
  rep18: ratio = 0.982045 (numerator 1.34741e+07, denominator 1.37205e+07) UNITLESS
  rep19: ratio = 0.996984 (numerator 1.29156e+07, denominator 1.29547e+07) UNITLESS
  rep20: ratio = 0.973833 (numerator 1.27816e+07, denominator 1.31251e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.016747
  median of the per-rep paired ratios = 1.000718
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.983855, 1.050738]
  reps outside median ±20% of family f1 shuffle_ns OFF_control/OFF (window [0.8 x 1.000718, 1.2 x 1.000718] = [0.800574, 1.200861]): none
  median (no reps excluded) = 1.000718

family f1 shuffle_ns ON/OFF (f1 shuffle_ns ON/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 0.953833 (numerator 1.36029e+07, denominator 1.42613e+07) UNITLESS
  rep2: ratio = 0.963530 (numerator 1.26494e+07, denominator 1.31282e+07) UNITLESS
  rep3: ratio = 0.983920 (numerator 1.27938e+07, denominator 1.30029e+07) UNITLESS
  rep4: ratio = 0.903778 (numerator 1.33498e+07, denominator 1.47711e+07) UNITLESS
  rep5: ratio = 0.985214 (numerator 1.38322e+07, denominator 1.40398e+07) UNITLESS
  rep6: ratio = 1.089768 (numerator 1.47083e+07, denominator 1.34967e+07) UNITLESS
  rep7: ratio = 1.066418 (numerator 1.43974e+07, denominator 1.35007e+07) UNITLESS
  rep8: ratio = 0.887314 (numerator 1.37387e+07, denominator 1.54835e+07) UNITLESS
  rep9: ratio = 0.996087 (numerator 1.41224e+07, denominator 1.41778e+07) UNITLESS
  rep10: ratio = 0.909982 (numerator 1.24423e+07, denominator 1.36731e+07) UNITLESS
  rep11: ratio = 0.981659 (numerator 1.25863e+07, denominator 1.28214e+07) UNITLESS
  rep12: ratio = 1.009794 (numerator 1.36559e+07, denominator 1.35235e+07) UNITLESS
  rep13: ratio = 0.857704 (numerator 1.25217e+07, denominator 1.45991e+07) UNITLESS
  rep14: ratio = 0.948125 (numerator 1.26063e+07, denominator 1.3296e+07) UNITLESS
  rep15: ratio = 1.051102 (numerator 1.33234e+07, denominator 1.26757e+07) UNITLESS
  rep16: ratio = 0.967946 (numerator 1.26271e+07, denominator 1.30452e+07) UNITLESS
  rep17: ratio = 0.943527 (numerator 1.23684e+07, denominator 1.31086e+07) UNITLESS
  rep18: ratio = 0.918277 (numerator 1.25992e+07, denominator 1.37205e+07) UNITLESS
  rep19: ratio = 0.964070 (numerator 1.24892e+07, denominator 1.29547e+07) UNITLESS
  rep20: ratio = 0.990092 (numerator 1.2995e+07, denominator 1.31251e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.966937
  median of the per-rep paired ratios = 0.966008
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.940061, 0.994581]
  reps outside median ±20% of family f1 shuffle_ns ON/OFF (window [0.8 x 0.966008, 1.2 x 0.966008] = [0.772806, 1.159210]): none
  median (no reps excluded) = 0.966008

family f1 full_window_ns ON/OFF (f1 full_window_ns ON/OFF (descriptive; no threshold)):
  rep1: ratio = 0.858064 (numerator 1.34091e+08, denominator 1.56272e+08) UNITLESS
  rep2: ratio = 0.876245 (numerator 1.29763e+08, denominator 1.4809e+08) UNITLESS
  rep3: ratio = 0.875356 (numerator 1.30355e+08, denominator 1.48917e+08) UNITLESS
  rep4: ratio = 0.872808 (numerator 1.32125e+08, denominator 1.51379e+08) UNITLESS
  rep5: ratio = 0.878591 (numerator 1.31719e+08, denominator 1.4992e+08) UNITLESS
  rep6: ratio = 0.902144 (numerator 1.34555e+08, denominator 1.49151e+08) UNITLESS
  rep7: ratio = 0.874136 (numerator 1.33343e+08, denominator 1.52543e+08) UNITLESS
  rep8: ratio = 0.889537 (numerator 1.36599e+08, denominator 1.53562e+08) UNITLESS
  rep9: ratio = 0.902751 (numerator 1.36275e+08, denominator 1.50956e+08) UNITLESS
  rep10: ratio = 0.875590 (numerator 1.28295e+08, denominator 1.46524e+08) UNITLESS
  rep11: ratio = 1.131920 (numerator 1.69708e+08, denominator 1.49929e+08) UNITLESS
  rep12: ratio = 0.903853 (numerator 1.33426e+08, denominator 1.47619e+08) UNITLESS
  rep13: ratio = 0.865718 (numerator 1.31343e+08, denominator 1.51715e+08) UNITLESS
  rep14: ratio = 0.874004 (numerator 1.30019e+08, denominator 1.48763e+08) UNITLESS
  rep15: ratio = 0.911877 (numerator 1.32963e+08, denominator 1.45812e+08) UNITLESS
  rep16: ratio = 0.883994 (numerator 1.3099e+08, denominator 1.4818e+08) UNITLESS
  rep17: ratio = 0.881401 (numerator 1.31081e+08, denominator 1.48719e+08) UNITLESS
  rep18: ratio = 0.878782 (numerator 1.31208e+08, denominator 1.49307e+08) UNITLESS
  rep19: ratio = 0.888940 (numerator 1.31732e+08, denominator 1.4819e+08) UNITLESS
  rep20: ratio = 0.881783 (numerator 1.30556e+08, denominator 1.48059e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.893861
  median of the per-rep paired ratios = 0.880092
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.870070, 0.918303]
  reps outside median ±20% of family f1 full_window_ns ON/OFF (window [0.8 x 0.880092, 1.2 x 0.880092] = [0.704073, 1.056110]): rep11 ratio 1.131920
  median with outliers (20 reps) = 0.880092; median without them (19 reps) = 0.878782 (descriptive sensitivity only, NO threshold)

family f1 sample_ns ON/OFF (f1 sample_ns ON/OFF (descriptive; no threshold)):
  rep1: ratio = 1.353131 (numerator 1.7221e+06, denominator 1.27268e+06) UNITLESS
  rep2: ratio = 1.362626 (numerator 1.73612e+06, denominator 1.2741e+06) UNITLESS
  rep3: ratio = 1.327744 (numerator 1.60902e+06, denominator 1.21185e+06) UNITLESS
  rep4: ratio = 1.351358 (numerator 1.69832e+06, denominator 1.25675e+06) UNITLESS
  rep5: ratio = 1.355508 (numerator 1.69548e+06, denominator 1.2508e+06) UNITLESS
  rep6: ratio = 1.403538 (numerator 1.75888e+06, denominator 1.25318e+06) UNITLESS
  rep7: ratio = 1.380749 (numerator 1.73946e+06, denominator 1.2598e+06) UNITLESS
  rep8: ratio = 1.375015 (numerator 1.74167e+06, denominator 1.26666e+06) UNITLESS
  rep9: ratio = 1.394494 (numerator 1.76705e+06, denominator 1.26716e+06) UNITLESS
  rep10: ratio = 1.291847 (numerator 1.63378e+06, denominator 1.26468e+06) UNITLESS
  rep11: ratio = 1.306266 (numerator 1.67017e+06, denominator 1.27859e+06) UNITLESS
  rep12: ratio = 1.366860 (numerator 1.71866e+06, denominator 1.25738e+06) UNITLESS
  rep13: ratio = 1.359875 (numerator 1.74007e+06, denominator 1.27958e+06) UNITLESS
  rep14: ratio = 1.315126 (numerator 1.64918e+06, denominator 1.25401e+06) UNITLESS
  rep15: ratio = 1.408074 (numerator 1.75598e+06, denominator 1.24708e+06) UNITLESS
  rep16: ratio = 1.332612 (numerator 1.68394e+06, denominator 1.26364e+06) UNITLESS
  rep17: ratio = 1.400393 (numerator 1.795e+06, denominator 1.28178e+06) UNITLESS
  rep18: ratio = 1.379412 (numerator 1.73466e+06, denominator 1.25754e+06) UNITLESS
  rep19: ratio = 1.445215 (numerator 1.7969e+06, denominator 1.24334e+06) UNITLESS
  rep20: ratio = 1.363065 (numerator 1.72665e+06, denominator 1.26674e+06) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.363158
  median of the per-rep paired ratios = 1.362845
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.345758, 1.380783]
  reps outside median ±20% of family f1 sample_ns ON/OFF (window [0.8 x 1.362845, 1.2 x 1.362845] = [1.090276, 1.635414]): none
  median (no reps excluded) = 1.362845

family f1 free_only_ns ON/OFF (f1 free_only_ns ON/OFF (descriptive; no threshold)):
  rep1: ratio = 0.843883 (numerator 1.18765e+08, denominator 1.40736e+08) UNITLESS
  rep2: ratio = 0.863036 (numerator 1.15377e+08, denominator 1.33687e+08) UNITLESS
  rep3: ratio = 0.860805 (numerator 1.15951e+08, denominator 1.34701e+08) UNITLESS
  rep4: ratio = 0.864981 (numerator 1.17075e+08, denominator 1.3535e+08) UNITLESS
  rep5: ratio = 0.863039 (numerator 1.1619e+08, denominator 1.34629e+08) UNITLESS
  rep6: ratio = 0.878629 (numerator 1.18087e+08, denominator 1.34399e+08) UNITLESS
  rep7: ratio = 0.850661 (numerator 1.17205e+08, denominator 1.37781e+08) UNITLESS
  rep8: ratio = 0.885293 (numerator 1.21117e+08, denominator 1.36811e+08) UNITLESS
  rep9: ratio = 0.888388 (numerator 1.20385e+08, denominator 1.3551e+08) UNITLESS
  rep10: ratio = 0.868016 (numerator 1.14218e+08, denominator 1.31585e+08) UNITLESS
  rep11: ratio = 1.144463 (numerator 1.5545e+08, denominator 1.35828e+08) UNITLESS
  rep12: ratio = 0.888682 (numerator 1.1805e+08, denominator 1.32837e+08) UNITLESS
  rep13: ratio = 0.861926 (numerator 1.1708e+08, denominator 1.35835e+08) UNITLESS
  rep14: ratio = 0.862538 (numerator 1.15763e+08, denominator 1.34212e+08) UNITLESS
  rep15: ratio = 0.893801 (numerator 1.17882e+08, denominator 1.31888e+08) UNITLESS
  rep16: ratio = 0.871578 (numerator 1.16678e+08, denominator 1.3387e+08) UNITLESS
  rep17: ratio = 0.870386 (numerator 1.16917e+08, denominator 1.34328e+08) UNITLESS
  rep18: ratio = 0.870058 (numerator 1.16873e+08, denominator 1.34328e+08) UNITLESS
  rep19: ratio = 0.876510 (numerator 1.17444e+08, denominator 1.33991e+08) UNITLESS
  rep20: ratio = 0.866586 (numerator 1.15833e+08, denominator 1.33666e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.881861
  median of the per-rep paired ratios = 0.869037
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.856227, 0.908263]
  reps outside median ±20% of family f1 free_only_ns ON/OFF (window [0.8 x 0.869037, 1.2 x 0.869037] = [0.695230, 1.042844]): rep11 ratio 1.144463
  median with outliers (20 reps) = 0.869037; median without them (19 reps) = 0.868016 (descriptive sensitivity only, NO threshold)

family f1 shuffle_ns ON/mi (f1 shuffle_ns ON/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.031443 (numerator 1.36029e+07, denominator 1.31882e+07) UNITLESS
  rep2: ratio = 0.961304 (numerator 1.26494e+07, denominator 1.31586e+07) UNITLESS
  rep3: ratio = 0.969101 (numerator 1.27938e+07, denominator 1.32017e+07) UNITLESS
  rep4: ratio = 0.947442 (numerator 1.33498e+07, denominator 1.40904e+07) UNITLESS
  rep5: ratio = 1.021168 (numerator 1.38322e+07, denominator 1.35455e+07) UNITLESS
  rep6: ratio = 1.049344 (numerator 1.47083e+07, denominator 1.40166e+07) UNITLESS
  rep7: ratio = 0.949839 (numerator 1.43974e+07, denominator 1.51577e+07) UNITLESS
  rep8: ratio = 0.977629 (numerator 1.37387e+07, denominator 1.40531e+07) UNITLESS
  rep9: ratio = 1.038938 (numerator 1.41224e+07, denominator 1.35931e+07) UNITLESS
  rep10: ratio = 0.868256 (numerator 1.24423e+07, denominator 1.43302e+07) UNITLESS
  rep11: ratio = 0.957500 (numerator 1.25863e+07, denominator 1.31449e+07) UNITLESS
  rep12: ratio = 0.977318 (numerator 1.36559e+07, denominator 1.39729e+07) UNITLESS
  rep13: ratio = 0.906222 (numerator 1.25217e+07, denominator 1.38174e+07) UNITLESS
  rep14: ratio = 0.864104 (numerator 1.26063e+07, denominator 1.45889e+07) UNITLESS
  rep15: ratio = 1.026277 (numerator 1.33234e+07, denominator 1.29823e+07) UNITLESS
  rep16: ratio = 0.996845 (numerator 1.26271e+07, denominator 1.26671e+07) UNITLESS
  rep17: ratio = 0.985616 (numerator 1.23684e+07, denominator 1.25489e+07) UNITLESS
  rep18: ratio = 0.965402 (numerator 1.25992e+07, denominator 1.30507e+07) UNITLESS
  rep19: ratio = 0.925423 (numerator 1.24892e+07, denominator 1.34957e+07) UNITLESS
  rep20: ratio = 0.981353 (numerator 1.2995e+07, denominator 1.3242e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.968696
  median of the per-rep paired ratios = 0.973210
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.944510, 0.993502]
  reps outside median ±20% of family f1 shuffle_ns ON/mi (window [0.8 x 0.973210, 1.2 x 0.973210] = [0.778568, 1.167851]): none
  median (no reps excluded) = 0.973210

family f1 shuffle_ns OFF/mi (f1 shuffle_ns OFF/mi (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.081367 (numerator 1.42613e+07, denominator 1.31882e+07) UNITLESS
  rep2: ratio = 0.997690 (numerator 1.31282e+07, denominator 1.31586e+07) UNITLESS
  rep3: ratio = 0.984939 (numerator 1.30029e+07, denominator 1.32017e+07) UNITLESS
  rep4: ratio = 1.048313 (numerator 1.47711e+07, denominator 1.40904e+07) UNITLESS
  rep5: ratio = 1.036494 (numerator 1.40398e+07, denominator 1.35455e+07) UNITLESS
  rep6: ratio = 0.962906 (numerator 1.34967e+07, denominator 1.40166e+07) UNITLESS
  rep7: ratio = 0.890682 (numerator 1.35007e+07, denominator 1.51577e+07) UNITLESS
  rep8: ratio = 1.101785 (numerator 1.54835e+07, denominator 1.40531e+07) UNITLESS
  rep9: ratio = 1.043020 (numerator 1.41778e+07, denominator 1.35931e+07) UNITLESS
  rep10: ratio = 0.954147 (numerator 1.36731e+07, denominator 1.43302e+07) UNITLESS
  rep11: ratio = 0.975390 (numerator 1.28214e+07, denominator 1.31449e+07) UNITLESS
  rep12: ratio = 0.967840 (numerator 1.35235e+07, denominator 1.39729e+07) UNITLESS
  rep13: ratio = 1.056568 (numerator 1.45991e+07, denominator 1.38174e+07) UNITLESS
  rep14: ratio = 0.911381 (numerator 1.3296e+07, denominator 1.45889e+07) UNITLESS
  rep15: ratio = 0.976382 (numerator 1.26757e+07, denominator 1.29823e+07) UNITLESS
  rep16: ratio = 1.029855 (numerator 1.30452e+07, denominator 1.26671e+07) UNITLESS
  rep17: ratio = 1.044608 (numerator 1.31086e+07, denominator 1.25489e+07) UNITLESS
  rep18: ratio = 1.051319 (numerator 1.37205e+07, denominator 1.30507e+07) UNITLESS
  rep19: ratio = 0.959913 (numerator 1.29547e+07, denominator 1.34957e+07) UNITLESS
  rep20: ratio = 0.991173 (numerator 1.31251e+07, denominator 1.3242e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.001820
  median of the per-rep paired ratios = 0.994432
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.976045, 1.028275]
  reps outside median ±20% of family f1 shuffle_ns OFF/mi (window [0.8 x 0.994432, 1.2 x 0.994432] = [0.795545, 1.193318]): none
  median (no reps excluded) = 0.994432

family f1 shuffle_ns OFF_control/OFF (f1 shuffle_ns OFF_control/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 1.040081 (numerator 1.48329e+07, denominator 1.42613e+07) UNITLESS
  rep2: ratio = 1.000077 (numerator 1.31292e+07, denominator 1.31282e+07) UNITLESS
  rep3: ratio = 1.167327 (numerator 1.51786e+07, denominator 1.30029e+07) UNITLESS
  rep4: ratio = 0.883827 (numerator 1.30551e+07, denominator 1.47711e+07) UNITLESS
  rep5: ratio = 1.002623 (numerator 1.40766e+07, denominator 1.40398e+07) UNITLESS
  rep6: ratio = 1.005527 (numerator 1.35713e+07, denominator 1.34967e+07) UNITLESS
  rep7: ratio = 1.134212 (numerator 1.53126e+07, denominator 1.35007e+07) UNITLESS
  rep8: ratio = 0.905887 (numerator 1.40263e+07, denominator 1.54835e+07) UNITLESS
  rep9: ratio = 1.052507 (numerator 1.49223e+07, denominator 1.41778e+07) UNITLESS
  rep10: ratio = 1.001359 (numerator 1.36917e+07, denominator 1.36731e+07) UNITLESS
  rep11: ratio = 1.113183 (numerator 1.42726e+07, denominator 1.28214e+07) UNITLESS
  rep12: ratio = 1.072024 (numerator 1.44975e+07, denominator 1.35235e+07) UNITLESS
  rep13: ratio = 0.980836 (numerator 1.43193e+07, denominator 1.45991e+07) UNITLESS
  rep14: ratio = 0.992530 (numerator 1.31967e+07, denominator 1.3296e+07) UNITLESS
  rep15: ratio = 1.113965 (numerator 1.41203e+07, denominator 1.26757e+07) UNITLESS
  rep16: ratio = 0.991457 (numerator 1.29338e+07, denominator 1.30452e+07) UNITLESS
  rep17: ratio = 0.972572 (numerator 1.27491e+07, denominator 1.31086e+07) UNITLESS
  rep18: ratio = 0.982045 (numerator 1.34741e+07, denominator 1.37205e+07) UNITLESS
  rep19: ratio = 0.996984 (numerator 1.29156e+07, denominator 1.29547e+07) UNITLESS
  rep20: ratio = 0.973833 (numerator 1.27816e+07, denominator 1.31251e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.016747
  median of the per-rep paired ratios = 1.000718
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.983855, 1.050738]
  reps outside median ±20% of family f1 shuffle_ns OFF_control/OFF (window [0.8 x 1.000718, 1.2 x 1.000718] = [0.800574, 1.200861]): none
  median (no reps excluded) = 1.000718

family f1 shuffle_ns ON/OFF (f1 shuffle_ns ON/OFF (growmix only; null for grow64; descriptive; no threshold)):
  rep1: ratio = 0.953833 (numerator 1.36029e+07, denominator 1.42613e+07) UNITLESS
  rep2: ratio = 0.963530 (numerator 1.26494e+07, denominator 1.31282e+07) UNITLESS
  rep3: ratio = 0.983920 (numerator 1.27938e+07, denominator 1.30029e+07) UNITLESS
  rep4: ratio = 0.903778 (numerator 1.33498e+07, denominator 1.47711e+07) UNITLESS
  rep5: ratio = 0.985214 (numerator 1.38322e+07, denominator 1.40398e+07) UNITLESS
  rep6: ratio = 1.089768 (numerator 1.47083e+07, denominator 1.34967e+07) UNITLESS
  rep7: ratio = 1.066418 (numerator 1.43974e+07, denominator 1.35007e+07) UNITLESS
  rep8: ratio = 0.887314 (numerator 1.37387e+07, denominator 1.54835e+07) UNITLESS
  rep9: ratio = 0.996087 (numerator 1.41224e+07, denominator 1.41778e+07) UNITLESS
  rep10: ratio = 0.909982 (numerator 1.24423e+07, denominator 1.36731e+07) UNITLESS
  rep11: ratio = 0.981659 (numerator 1.25863e+07, denominator 1.28214e+07) UNITLESS
  rep12: ratio = 1.009794 (numerator 1.36559e+07, denominator 1.35235e+07) UNITLESS
  rep13: ratio = 0.857704 (numerator 1.25217e+07, denominator 1.45991e+07) UNITLESS
  rep14: ratio = 0.948125 (numerator 1.26063e+07, denominator 1.3296e+07) UNITLESS
  rep15: ratio = 1.051102 (numerator 1.33234e+07, denominator 1.26757e+07) UNITLESS
  rep16: ratio = 0.967946 (numerator 1.26271e+07, denominator 1.30452e+07) UNITLESS
  rep17: ratio = 0.943527 (numerator 1.23684e+07, denominator 1.31086e+07) UNITLESS
  rep18: ratio = 0.918277 (numerator 1.25992e+07, denominator 1.37205e+07) UNITLESS
  rep19: ratio = 0.964070 (numerator 1.24892e+07, denominator 1.29547e+07) UNITLESS
  rep20: ratio = 0.990092 (numerator 1.2995e+07, denominator 1.31251e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.966937
  median of the per-rep paired ratios = 0.966008
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.940061, 0.994581]
  reps outside median ±20% of family f1 shuffle_ns ON/OFF (window [0.8 x 0.966008, 1.2 x 0.966008] = [0.772806, 1.159210]): none
  median (no reps excluded) = 0.966008

### Per-arm window-split medians (ns; median over the 20 reps per label, computed from the reducer-returned raw records; descriptive, NO threshold)

- f0_sefer_off shuffle_ns: median 13783684.5 ns
- f0_sefer_off sample_ns: median 1273979.0 ns
- f0_sefer_off free_only_ns: median 106370869.5 ns
- f0_sefer_off full_window_ns: median 121637973.5 ns
- f0_sefer_off_control shuffle_ns: median 13968458.5 ns
- f0_sefer_off_control sample_ns: median 1278866.5 ns
- f0_sefer_off_control free_only_ns: median 106610207.5 ns
- f0_sefer_off_control full_window_ns: median 122526449.0 ns
- f0_sefer_on shuffle_ns: median 13421301.0 ns
- f0_sefer_on sample_ns: median 1738219.5 ns
- f0_sefer_on free_only_ns: median 89471072.0 ns
- f0_sefer_on full_window_ns: median 104960909.5 ns
- f0_mi shuffle_ns: median 13929050.5 ns
- f0_mi sample_ns: median 977767.5 ns
- f0_mi free_only_ns: median 63645958.5 ns
- f0_mi full_window_ns: median 78265738.5 ns
- f1_sefer_off shuffle_ns: median 13498693.0 ns
- f1_sefer_off sample_ns: median 1261715.0 ns
- f1_sefer_off free_only_ns: median 134363659.5 ns
- f1_sefer_off full_window_ns: median 149033710.0 ns
- f1_sefer_off_control shuffle_ns: median 13858972.0 ns
- f1_sefer_off_control sample_ns: median 1271371.0 ns
- f1_sefer_off_control free_only_ns: median 134459004.5 ns
- f1_sefer_off_control full_window_ns: median 150013084.0 ns
- f1_sefer_on shuffle_ns: median 12894399.0 ns
- f1_sefer_on sample_ns: median 1730653.5 ns
- f1_sefer_on free_only_ns: median 117077665.5 ns
- f1_sefer_on full_window_ns: median 131725342.0 ns
- f1_mi shuffle_ns: median 13520594.5 ns
- f1_mi sample_ns: median 974111.5 ns
- f1_mi free_only_ns: median 80680877.5 ns
- f1_mi full_window_ns: median 95188012.5 ns

### F1/F0 paired equivalent-work costs (same seed per rep; descriptive, NO threshold)


family F1/F0 replay sefer_on (F1/F0 paired replay_ns, armed sefer_on only):
  rep1: ratio = 1.002901 (numerator 5.33448e+07, denominator 5.31905e+07) UNITLESS
  rep2: ratio = 0.986149 (numerator 5.08551e+07, denominator 5.15694e+07) UNITLESS
  rep3: ratio = 0.974098 (numerator 5.15622e+07, denominator 5.29333e+07) UNITLESS
  rep4: ratio = 1.030842 (numerator 5.32795e+07, denominator 5.16854e+07) UNITLESS
  rep5: ratio = 0.996378 (numerator 5.23335e+07, denominator 5.25238e+07) UNITLESS
  rep6: ratio = 1.007741 (numerator 5.24794e+07, denominator 5.20763e+07) UNITLESS
  rep7: ratio = 1.018136 (numerator 5.24686e+07, denominator 5.1534e+07) UNITLESS
  rep8: ratio = 1.006057 (numerator 5.27899e+07, denominator 5.24721e+07) UNITLESS
  rep9: ratio = 0.998704 (numerator 5.28911e+07, denominator 5.29598e+07) UNITLESS
  rep10: ratio = 0.990051 (numerator 5.12995e+07, denominator 5.1815e+07) UNITLESS
  rep11: ratio = 1.127409 (numerator 5.90548e+07, denominator 5.2381e+07) UNITLESS
  rep12: ratio = 1.001481 (numerator 5.297e+07, denominator 5.28916e+07) UNITLESS
  rep13: ratio = 0.986975 (numerator 5.17056e+07, denominator 5.2388e+07) UNITLESS
  rep14: ratio = 1.000831 (numerator 5.24281e+07, denominator 5.23846e+07) UNITLESS
  rep15: ratio = 0.983951 (numerator 5.24232e+07, denominator 5.32783e+07) UNITLESS
  rep16: ratio = 0.990452 (numerator 5.14346e+07, denominator 5.19304e+07) UNITLESS
  rep17: ratio = 0.968688 (numerator 5.10906e+07, denominator 5.27421e+07) UNITLESS
  rep18: ratio = 0.973846 (numerator 5.13805e+07, denominator 5.27604e+07) UNITLESS
  rep19: ratio = 0.966836 (numerator 5.14737e+07, denominator 5.32393e+07) UNITLESS
  rep20: ratio = 0.999969 (numerator 5.19611e+07, denominator 5.19627e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.000058
  median of the per-rep paired ratios = 0.997541
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.984946, 1.015401]
  reps outside median ±20% of family F1/F0 replay sefer_on (window [0.8 x 0.997541, 1.2 x 0.997541] = [0.798033, 1.197049]): none
  median (no reps excluded) = 0.997541

family F1/F0 sefer_off (F1/F0 paired free_window_ns, sefer_off (same seed per rep)):
  rep1: ratio = 1.285713 (numerator 1.56272e+08, denominator 1.21545e+08) UNITLESS
  rep2: ratio = 1.240023 (numerator 1.4809e+08, denominator 1.19425e+08) UNITLESS
  rep3: ratio = 0.993645 (numerator 1.48917e+08, denominator 1.49869e+08) UNITLESS
  rep4: ratio = 1.255207 (numerator 1.51379e+08, denominator 1.20601e+08) UNITLESS
  rep5: ratio = 1.249981 (numerator 1.4992e+08, denominator 1.19938e+08) UNITLESS
  rep6: ratio = 1.235965 (numerator 1.49151e+08, denominator 1.20675e+08) UNITLESS
  rep7: ratio = 1.271765 (numerator 1.52543e+08, denominator 1.19946e+08) UNITLESS
  rep8: ratio = 1.269852 (numerator 1.53562e+08, denominator 1.20929e+08) UNITLESS
  rep9: ratio = 1.256233 (numerator 1.50956e+08, denominator 1.20165e+08) UNITLESS
  rep10: ratio = 1.216659 (numerator 1.46524e+08, denominator 1.20431e+08) UNITLESS
  rep11: ratio = 1.231640 (numerator 1.49929e+08, denominator 1.21731e+08) UNITLESS
  rep12: ratio = 1.211547 (numerator 1.47619e+08, denominator 1.21843e+08) UNITLESS
  rep13: ratio = 1.252223 (numerator 1.51715e+08, denominator 1.21157e+08) UNITLESS
  rep14: ratio = 1.198933 (numerator 1.48763e+08, denominator 1.24079e+08) UNITLESS
  rep15: ratio = 1.182783 (numerator 1.45812e+08, denominator 1.23279e+08) UNITLESS
  rep16: ratio = 1.202637 (numerator 1.4818e+08, denominator 1.23212e+08) UNITLESS
  rep17: ratio = 1.217544 (numerator 1.48719e+08, denominator 1.22147e+08) UNITLESS
  rep18: ratio = 1.194433 (numerator 1.49307e+08, denominator 1.25002e+08) UNITLESS
  rep19: ratio = 1.200700 (numerator 1.4819e+08, denominator 1.2342e+08) UNITLESS
  rep20: ratio = 1.215950 (numerator 1.48059e+08, denominator 1.21764e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.217610
  median of the per-rep paired ratios = 1.224592
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.187654, 1.248322]
  reps outside median ±20% of family F1/F0 sefer_off (window [0.8 x 1.224592, 1.2 x 1.224592] = [0.979674, 1.469510]): none
  median (no reps excluded) = 1.224592

family F1/F0 sefer_off_control (F1/F0 paired free_window_ns, sefer_off_control (same seed per rep)):
  rep1: ratio = 1.273716 (numerator 1.53521e+08, denominator 1.2053e+08) UNITLESS
  rep2: ratio = 1.204723 (numerator 1.45996e+08, denominator 1.21187e+08) UNITLESS
  rep3: ratio = 1.257693 (numerator 1.50867e+08, denominator 1.19955e+08) UNITLESS
  rep4: ratio = 1.239884 (numerator 1.50098e+08, denominator 1.21058e+08) UNITLESS
  rep5: ratio = 1.207896 (numerator 1.52094e+08, denominator 1.25917e+08) UNITLESS
  rep6: ratio = 1.248697 (numerator 1.50224e+08, denominator 1.20304e+08) UNITLESS
  rep7: ratio = 1.280570 (numerator 1.53844e+08, denominator 1.20137e+08) UNITLESS
  rep8: ratio = 1.225325 (numerator 1.49928e+08, denominator 1.22358e+08) UNITLESS
  rep9: ratio = 1.278119 (numerator 1.52237e+08, denominator 1.1911e+08) UNITLESS
  rep10: ratio = 1.167241 (numerator 1.47427e+08, denominator 1.26304e+08) UNITLESS
  rep11: ratio = 1.519522 (numerator 1.88209e+08, denominator 1.23861e+08) UNITLESS
  rep12: ratio = 1.220203 (numerator 1.50157e+08, denominator 1.23059e+08) UNITLESS
  rep13: ratio = 1.237663 (numerator 1.50515e+08, denominator 1.21612e+08) UNITLESS
  rep14: ratio = 1.187549 (numerator 1.46694e+08, denominator 1.23527e+08) UNITLESS
  rep15: ratio = 1.196545 (numerator 1.47122e+08, denominator 1.22956e+08) UNITLESS
  rep16: ratio = 1.207642 (numerator 1.48555e+08, denominator 1.23012e+08) UNITLESS
  rep17: ratio = 1.213210 (numerator 1.47969e+08, denominator 1.21965e+08) UNITLESS
  rep18: ratio = 1.210468 (numerator 1.48518e+08, denominator 1.22695e+08) UNITLESS
  rep19: ratio = 1.203680 (numerator 1.48661e+08, denominator 1.23505e+08) UNITLESS
  rep20: ratio = 1.195114 (numerator 1.48479e+08, denominator 1.24239e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.236924
  median of the per-rep paired ratios = 1.216707
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.205661, 1.268997]
  reps outside median ±20% of family F1/F0 sefer_off_control (window [0.8 x 1.216707, 1.2 x 1.216707] = [0.973365, 1.460048]): rep11 ratio 1.519522
  median with outliers (20 reps) = 1.216707; median without them (19 reps) = 1.213210 (descriptive sensitivity only, NO threshold)

family F1/F0 sefer_on (F1/F0 paired free_window_ns, sefer_on (same seed per rep)):
  rep1: ratio = 1.240861 (numerator 1.34091e+08, denominator 1.08063e+08) UNITLESS
  rep2: ratio = 1.235520 (numerator 1.29763e+08, denominator 1.05027e+08) UNITLESS
  rep3: ratio = 1.266184 (numerator 1.30355e+08, denominator 1.02951e+08) UNITLESS
  rep4: ratio = 1.267454 (numerator 1.32125e+08, denominator 1.04244e+08) UNITLESS
  rep5: ratio = 1.269006 (numerator 1.31719e+08, denominator 1.03797e+08) UNITLESS
  rep6: ratio = 1.309829 (numerator 1.34555e+08, denominator 1.02727e+08) UNITLESS
  rep7: ratio = 1.282647 (numerator 1.33343e+08, denominator 1.03959e+08) UNITLESS
  rep8: ratio = 1.286848 (numerator 1.36599e+08, denominator 1.0615e+08) UNITLESS
  rep9: ratio = 1.313578 (numerator 1.36275e+08, denominator 1.03744e+08) UNITLESS
  rep10: ratio = 1.219508 (numerator 1.28295e+08, denominator 1.05202e+08) UNITLESS
  rep11: ratio = 1.619966 (numerator 1.69708e+08, denominator 1.0476e+08) UNITLESS
  rep12: ratio = 1.260794 (numerator 1.33426e+08, denominator 1.05827e+08) UNITLESS
  rep13: ratio = 1.231172 (numerator 1.31343e+08, denominator 1.06681e+08) UNITLESS
  rep14: ratio = 1.219945 (numerator 1.30019e+08, denominator 1.06578e+08) UNITLESS
  rep15: ratio = 1.244834 (numerator 1.32963e+08, denominator 1.06812e+08) UNITLESS
  rep16: ratio = 1.264996 (numerator 1.3099e+08, denominator 1.0355e+08) UNITLESS
  rep17: ratio = 1.249650 (numerator 1.31081e+08, denominator 1.04895e+08) UNITLESS
  rep18: ratio = 1.224935 (numerator 1.31208e+08, denominator 1.07114e+08) UNITLESS
  rep19: ratio = 1.221589 (numerator 1.31732e+08, denominator 1.07837e+08) UNITLESS
  rep20: ratio = 1.246091 (numerator 1.30556e+08, denominator 1.04772e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.271356
  median of the per-rep paired ratios = 1.255222
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.235492, 1.308260]
  reps outside median ±20% of family F1/F0 sefer_on (window [0.8 x 1.255222, 1.2 x 1.255222] = [1.004177, 1.506266]): rep11 ratio 1.619966
  median with outliers (20 reps) = 1.255222; median without them (19 reps) = 1.249650 (descriptive sensitivity only, NO threshold)

family F1/F0 mi (F1/F0 paired free_window_ns, mi (same seed per rep)):
  rep1: ratio = 1.238447 (numerator 9.44328e+07, denominator 7.6251e+07) UNITLESS
  rep2: ratio = 1.199503 (numerator 9.36017e+07, denominator 7.80338e+07) UNITLESS
  rep3: ratio = 1.214212 (numerator 9.40362e+07, denominator 7.74462e+07) UNITLESS
  rep4: ratio = 1.252561 (numerator 9.59803e+07, denominator 7.66272e+07) UNITLESS
  rep5: ratio = 1.252525 (numerator 9.5316e+07, denominator 7.60991e+07) UNITLESS
  rep6: ratio = 1.240195 (numerator 9.67844e+07, denominator 7.80396e+07) UNITLESS
  rep7: ratio = 1.262322 (numerator 9.7764e+07, denominator 7.74477e+07) UNITLESS
  rep8: ratio = 1.254881 (numerator 9.70593e+07, denominator 7.73455e+07) UNITLESS
  rep9: ratio = 1.256887 (numerator 9.58002e+07, denominator 7.62202e+07) UNITLESS
  rep10: ratio = 1.182346 (numerator 9.506e+07, denominator 8.03995e+07) UNITLESS
  rep11: ratio = 1.235796 (numerator 9.48504e+07, denominator 7.67525e+07) UNITLESS
  rep12: ratio = 1.219429 (numerator 9.66499e+07, denominator 7.92583e+07) UNITLESS
  rep13: ratio = 1.155991 (numerator 9.54796e+07, denominator 8.25955e+07) UNITLESS
  rep14: ratio = 1.201384 (numerator 9.57455e+07, denominator 7.9696e+07) UNITLESS
  rep15: ratio = 1.187059 (numerator 9.31745e+07, denominator 7.84918e+07) UNITLESS
  rep16: ratio = 1.036730 (numerator 9.32367e+07, denominator 8.99335e+07) UNITLESS
  rep17: ratio = 1.182187 (numerator 9.40562e+07, denominator 7.95613e+07) UNITLESS
  rep18: ratio = 1.184843 (numerator 9.5651e+07, denominator 8.07289e+07) UNITLESS
  rep19: ratio = 1.169287 (numerator 9.41794e+07, denominator 8.05443e+07) UNITLESS
  rep20: ratio = 1.205029 (numerator 9.5042e+07, denominator 7.88711e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.205481
  median of the per-rep paired ratios = 1.209620
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.180673, 1.230810]
  reps outside median ±20% of family F1/F0 mi (window [0.8 x 1.209620, 1.2 x 1.209620] = [0.967696, 1.451544]): none
  median (no reps excluded) = 1.209620

### Raw per-rep replay_ns (armed sefer_on only; ns, taken after the timer, outside the decision; sourced directly from the reducer-returned raw records res['win'][series]['sefer_on'][rep]['replay_ns']; descriptive, NO threshold)

- f0 sefer_on replay_ns (20 reps, ns): [53190498, 51569426, 52933279, 51685416, 52523763, 52076323, 51534033, 52472107, 52959777, 51815027, 52381048, 52891641, 52387987, 52384593, 53278261, 51930392, 52742100, 52760407, 53239273, 51962681]
- f1 sefer_on replay_ns (20 reps, ns): [53344779, 50855127, 51562200, 53279520, 52333516, 52479431, 52468645, 52789942, 52891131, 51299534, 59054845, 52969960, 51705614, 52428121, 52423184, 51434575, 51090617, 51380535, 51473664, 51961073]

### Callgrind OFF/ON (diag build, scale 0.125, fold OFF; Ir = instruction count, NEVER time; INFORMATIONAL only)

- cg rep1: OFF 58691567 Ir / ON 34675071 Ir = 1.692616 (UNITLESS Ir/Ir, NOT time)
- cg rep2: OFF 57986368 Ir / ON 34483404 Ir = 1.681573 (UNITLESS Ir/Ir, NOT time)
- median OFF/ON window-Ir ratio = 1.687094 (2 deterministic-capable reps; INFORMATIONAL only)

### Corrected RSS (peak_rss BYTES, deltas MiB; corrected_ON = raw ON peak_rss - flush_ablation.buffer_bytes, must be POSITIVE; RISK iff max/min > 1.10 AND |OFF - corrected| > 64 MiB, direction-agnostic; F0 feeds the decision, F1 descriptive)

- f0 (decision-relevant (corrected)):
  rep1: OFF 1376288768 bytes, raw ON 1399558144 bytes, corrected ON 1376187120 bytes; corrected max/min = 1.000074, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep2: OFF 1376374784 bytes, raw ON 1399787520 bytes, corrected ON 1376394320 bytes; corrected max/min = 1.000014, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep3: OFF 1376264192 bytes, raw ON 1399685120 bytes, corrected ON 1376291920 bytes; corrected max/min = 1.000020, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep4: OFF 1374240768 bytes, raw ON 1397616640 bytes, corrected ON 1374260624 bytes; corrected max/min = 1.000014, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep5: OFF 1374334976 bytes, raw ON 1397596160 bytes, corrected ON 1374240144 bytes; corrected max/min = 1.000069, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep6: OFF 1374294016 bytes, raw ON 1397628928 bytes, corrected ON 1374262832 bytes; corrected max/min = 1.000023, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep7: OFF 1374171136 bytes, raw ON 1397616640 bytes, corrected ON 1374250544 bytes; corrected max/min = 1.000058, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  rep8: OFF 1376346112 bytes, raw ON 1399590912 bytes, corrected ON 1376242240 bytes; corrected max/min = 1.000075, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep9: OFF 1376313344 bytes, raw ON 1399574528 bytes, corrected ON 1376225856 bytes; corrected max/min = 1.000064, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep10: OFF 1374158848 bytes, raw ON 1397473280 bytes, corrected ON 1374112288 bytes; corrected max/min = 1.000034, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep11: OFF 1374175232 bytes, raw ON 1397665792 bytes, corrected ON 1374304800 bytes; corrected max/min = 1.000094, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  rep12: OFF 1376337920 bytes, raw ON 1399767040 bytes, corrected ON 1376377680 bytes; corrected max/min = 1.000029, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep13: OFF 1376260096 bytes, raw ON 1399799808 bytes, corrected ON 1376410448 bytes; corrected max/min = 1.000109, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  rep14: OFF 1376370688 bytes, raw ON 1399640064 bytes, corrected ON 1376247408 bytes; corrected max/min = 1.000090, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep15: OFF 1376288768 bytes, raw ON 1399771136 bytes, corrected ON 1376378480 bytes; corrected max/min = 1.000065, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  rep16: OFF 1376358400 bytes, raw ON 1399549952 bytes, corrected ON 1376183856 bytes; corrected max/min = 1.000127, |OFF-ON corrected| = 0.2 MiB -> ok (direction OFF>ON)
  rep17: OFF 1376186368 bytes, raw ON 1399590912 bytes, corrected ON 1376224816 bytes; corrected max/min = 1.000028, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep18: OFF 1376202752 bytes, raw ON 1399558144 bytes, corrected ON 1376197600 bytes; corrected max/min = 1.000004, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep19: OFF 1376247808 bytes, raw ON 1399603200 bytes, corrected ON 1376242656 bytes; corrected max/min = 1.000004, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep20: OFF 1376296960 bytes, raw ON 1399791616 bytes, corrected ON 1376419856 bytes; corrected max/min = 1.000089, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  f0: reps tripping BOTH corrected-rule halves = 0/20
- f1 (descriptive):
  rep1: OFF 1376350208 bytes, raw ON 1399803904 bytes, corrected ON 1376432880 bytes; corrected max/min = 1.000060, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  rep2: OFF 1376284672 bytes, raw ON 1399640064 bytes, corrected ON 1376246864 bytes; corrected max/min = 1.000027, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep3: OFF 1376276480 bytes, raw ON 1399861248 bytes, corrected ON 1376468048 bytes; corrected max/min = 1.000139, |OFF-ON corrected| = 0.2 MiB -> ok (direction ON>OFF)
  rep4: OFF 1374158848 bytes, raw ON 1397637120 bytes, corrected ON 1374281104 bytes; corrected max/min = 1.000089, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  rep5: OFF 1374273536 bytes, raw ON 1397608448 bytes, corrected ON 1374252432 bytes; corrected max/min = 1.000015, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep6: OFF 1374289920 bytes, raw ON 1397592064 bytes, corrected ON 1374225968 bytes; corrected max/min = 1.000047, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep7: OFF 1374175232 bytes, raw ON 1397555200 bytes, corrected ON 1374189104 bytes; corrected max/min = 1.000010, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep8: OFF 1376276480 bytes, raw ON 1399599104 bytes, corrected ON 1376250432 bytes; corrected max/min = 1.000019, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep9: OFF 1376296960 bytes, raw ON 1399660544 bytes, corrected ON 1376311872 bytes; corrected max/min = 1.000011, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep10: OFF 1374322688 bytes, raw ON 1397673984 bytes, corrected ON 1374312992 bytes; corrected max/min = 1.000007, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep11: OFF 1374220288 bytes, raw ON 1397567488 bytes, corrected ON 1374206496 bytes; corrected max/min = 1.000010, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep12: OFF 1376305152 bytes, raw ON 1399734272 bytes, corrected ON 1376344912 bytes; corrected max/min = 1.000029, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep13: OFF 1376235520 bytes, raw ON 1399840768 bytes, corrected ON 1376451408 bytes; corrected max/min = 1.000157, |OFF-ON corrected| = 0.2 MiB -> ok (direction ON>OFF)
  rep14: OFF 1376329728 bytes, raw ON 1399689216 bytes, corrected ON 1376296560 bytes; corrected max/min = 1.000024, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep15: OFF 1376260096 bytes, raw ON 1399836672 bytes, corrected ON 1376444016 bytes; corrected max/min = 1.000134, |OFF-ON corrected| = 0.2 MiB -> ok (direction ON>OFF)
  rep16: OFF 1376378880 bytes, raw ON 1399660544 bytes, corrected ON 1376294448 bytes; corrected max/min = 1.000061, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep17: OFF 1376198656 bytes, raw ON 1399705600 bytes, corrected ON 1376339504 bytes; corrected max/min = 1.000102, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  rep18: OFF 1376149504 bytes, raw ON 1399681024 bytes, corrected ON 1376320480 bytes; corrected max/min = 1.000124, |OFF-ON corrected| = 0.2 MiB -> ok (direction ON>OFF)
  rep19: OFF 1376346112 bytes, raw ON 1399578624 bytes, corrected ON 1376218080 bytes; corrected max/min = 1.000093, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep20: OFF 1376301056 bytes, raw ON 1399767040 bytes, corrected ON 1376395280 bytes; corrected max/min = 1.000068, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  f1: reps tripping BOTH corrected-rule halves = 0/20

### Route-change accounting (F0+F1; per rep; reported, never rejected)

- f0 rep1: route unchanged
- f0 rep2: route unchanged
- f0 rep3: route unchanged
- f0 rep4: route unchanged
- f0 rep5: route unchanged
- f0 rep6: route unchanged
- f0 rep7: route unchanged
- f0 rep8: route unchanged
- f0 rep9: route unchanged
- f0 rep10: route unchanged
- f0 rep11: route unchanged
- f0 rep12: route unchanged
- f0 rep13: route unchanged
- f0 rep14: route unchanged
- f0 rep15: route unchanged
- f0 rep16: route unchanged
- f0 rep17: route unchanged
- f0 rep18: route unchanged
- f0 rep19: route unchanged
- f0 rep20: route unchanged
- f1 rep1: route unchanged
- f1 rep2: route unchanged
- f1 rep3: route unchanged
- f1 rep4: route unchanged
- f1 rep5: route unchanged
- f1 rep6: route unchanged
- f1 rep7: route unchanged
- f1 rep8: route unchanged
- f1 rep9: route unchanged
- f1 rep10: route unchanged
- f1 rep11: route unchanged
- f1 rep12: route unchanged
- f1 rep13: route unchanged
- f1 rep14: route unchanged
- f1 rep15: route unchanged
- f1 rep16: route unchanged
- f1 rep17: route unchanged
- f1 rep18: route unchanged
- f1 rep19: route unchanged
- f1 rep20: route unchanged

### Clean full-scenario comparator (ns_per_op = ns per operation; judged SEPARATELY by the owner; NO threshold)


family clean sefer/mi (full scenario) (clean sefer / mi full-scenario ns_per_op):
  rep1: ratio = 1.146878 (numerator 71.423, denominator 62.276) UNITLESS
  rep2: ratio = 1.163844 (numerator 71.261, denominator 61.229) UNITLESS
  rep3: ratio = 1.201214 (numerator 72.635, denominator 60.468) UNITLESS
  rep4: ratio = 1.139911 (numerator 70.964, denominator 62.254) UNITLESS
  rep5: ratio = 1.143953 (numerator 71.012, denominator 62.076) UNITLESS
  rep6: ratio = 1.150648 (numerator 71.247, denominator 61.919) UNITLESS
  rep7: ratio = 1.175042 (numerator 71.063, denominator 60.477) UNITLESS
  rep8: ratio = 1.157950 (numerator 72.204, denominator 62.355) UNITLESS
  rep9: ratio = 1.163842 (numerator 71.141, denominator 61.126) UNITLESS
  rep10: ratio = 1.183727 (numerator 72.45, denominator 61.205) UNITLESS
  rep11: ratio = 1.196713 (numerator 72.534, denominator 60.611) UNITLESS
  rep12: ratio = 1.175572 (numerator 71.416, denominator 60.75) UNITLESS
  rep13: ratio = 1.174403 (numerator 71.547, denominator 60.922) UNITLESS
  rep14: ratio = 1.149922 (numerator 71.033, denominator 61.772) UNITLESS
  rep15: ratio = 1.143805 (numerator 71.187, denominator 62.237) UNITLESS
  rep16: ratio = 1.162930 (numerator 71.262, denominator 61.278) UNITLESS
  rep17: ratio = 1.144951 (numerator 71.24, denominator 62.221) UNITLESS
  rep18: ratio = 1.169674 (numerator 71.432, denominator 61.07) UNITLESS
  rep19: ratio = 1.143487 (numerator 70.791, denominator 61.908) UNITLESS
  rep20: ratio = 1.139337 (numerator 70.885, denominator 62.216) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.161249
  median of the per-rep paired ratios = 1.160440
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.152607, 1.169956]
  reps outside median ±20% of family clean sefer/mi (full scenario) (window [0.8 x 1.160440, 1.2 x 1.160440] = [0.928352, 1.392528]): none
  median (no reps excluded) = 1.160440

### P427 reference job growmix (archive run 49086600434, slot commit 45437eb28ba98c43814e63bedd14bbbdeae88877)

- archive run id: 49086600434; slot commit: 45437eb28ba98c43814e63bedd14bbbdeae88877; base head (base_pr514_head): e72f79005f5f7f7ca8409bbee4e406082d6d00fd

### P427 preregistered decision (ON/mi whole-window free_window_ns, emitted by the imported reducer _print_decision — verbatim; measured under ASYMMETRIC diagnostics, verdict NOT confirmed as robust)

```
  preregistered rule vs parity reference 1.1:
  lower bound minus reference, relative to reference = 54.0432% (numerator 0.594475, denominator 1.1)
  upper bound minus reference, relative to reference = 55.9126% (numerator 0.615038, denominator 1.1)
  verdict: INSUFFICIENT: with valid oracles, whole flush removal does not reach window parity (lower 95% CI bound above 1.1)
```


family ON/mi (sefer_on / mi whole-window ns (P427 metric; asymmetric diagnostics)):
  rep1: ratio = 1.659074 (numerator 1.29679e+08, denominator 7.81633e+07) UNITLESS
  rep2: ratio = 1.702229 (numerator 1.29129e+08, denominator 7.58585e+07) UNITLESS
  rep3: ratio = 1.656806 (numerator 1.28158e+08, denominator 7.73523e+07) UNITLESS
  rep4: ratio = 1.689807 (numerator 1.3115e+08, denominator 7.76123e+07) UNITLESS
  rep5: ratio = 1.706014 (numerator 1.30289e+08, denominator 7.63704e+07) UNITLESS
  rep6: ratio = 1.696584 (numerator 1.31751e+08, denominator 7.76568e+07) UNITLESS
  rep7: ratio = 1.695230 (numerator 1.30933e+08, denominator 7.72362e+07) UNITLESS
  rep8: ratio = 1.704778 (numerator 1.30365e+08, denominator 7.64704e+07) UNITLESS
  rep9: ratio = 1.714108 (numerator 1.36729e+08, denominator 7.97667e+07) UNITLESS
  rep10: ratio = 1.744809 (numerator 1.33832e+08, denominator 7.6703e+07) UNITLESS
  rep11: ratio = 1.721937 (numerator 1.3763e+08, denominator 7.99272e+07) UNITLESS
  rep12: ratio = 1.726653 (numerator 1.3323e+08, denominator 7.71611e+07) UNITLESS
  rep13: ratio = 1.694666 (numerator 1.29541e+08, denominator 7.64405e+07) UNITLESS
  rep14: ratio = 1.718366 (numerator 1.29493e+08, denominator 7.53583e+07) UNITLESS
  rep15: ratio = 1.708225 (numerator 1.2831e+08, denominator 7.51129e+07) UNITLESS
  rep16: ratio = 1.692835 (numerator 1.27234e+08, denominator 7.51604e+07) UNITLESS
  rep17: ratio = 1.697806 (numerator 1.28017e+08, denominator 7.54012e+07) UNITLESS
  rep18: ratio = 1.717585 (numerator 1.30774e+08, denominator 7.6138e+07) UNITLESS
  rep19: ratio = 1.739199 (numerator 1.31926e+08, denominator 7.58545e+07) UNITLESS
  rep20: ratio = 1.710481 (numerator 1.29789e+08, denominator 7.58789e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.704725
  median of the per-rep paired ratios = 1.705396
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.694475, 1.715038]
  reps outside median ±20% of family ON/mi (window [0.8 x 1.705396, 1.2 x 1.705396] = [1.364317, 2.046476]): none
  median (no reps excluded) = 1.705396

family clean sefer/mi (full scenario) (P427 clean sefer / mi ns_per_op (no diagnostic; directly comparable in KIND to the P428 clean family but a different run)):
  rep1: ratio = 1.176785 (numerator 70.713, denominator 60.09) UNITLESS
  rep2: ratio = 1.171260 (numerator 71.571, denominator 61.106) UNITLESS
  rep3: ratio = 1.166344 (numerator 70.593, denominator 60.525) UNITLESS
  rep4: ratio = 1.186154 (numerator 71.856, denominator 60.579) UNITLESS
  rep5: ratio = 1.176110 (numerator 70.115, denominator 59.616) UNITLESS
  rep6: ratio = 1.186026 (numerator 71.209, denominator 60.04) UNITLESS
  rep7: ratio = 1.210486 (numerator 72.749, denominator 60.099) UNITLESS
  rep8: ratio = 1.161859 (numerator 70.124, denominator 60.355) UNITLESS
  rep9: ratio = 1.173121 (numerator 70.284, denominator 59.912) UNITLESS
  rep10: ratio = 1.159658 (numerator 70.702, denominator 60.968) UNITLESS
  rep11: ratio = 1.162266 (numerator 70.517, denominator 60.672) UNITLESS
  rep12: ratio = 1.042386 (numerator 70.63, denominator 67.758) UNITLESS
  rep13: ratio = 1.152859 (numerator 70.857, denominator 61.462) UNITLESS
  rep14: ratio = 1.177279 (numerator 70.758, denominator 60.103) UNITLESS
  rep15: ratio = 1.198781 (numerator 71.18, denominator 59.377) UNITLESS
  rep16: ratio = 1.156147 (numerator 70.688, denominator 61.141) UNITLESS
  rep17: ratio = 1.162911 (numerator 69.77, denominator 59.996) UNITLESS
  rep18: ratio = 1.172351 (numerator 70.701, denominator 60.307) UNITLESS
  rep19: ratio = 1.172119 (numerator 71.225, denominator 60.766) UNITLESS
  rep20: ratio = 1.164549 (numerator 70.22, denominator 60.298) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.166020
  median of the per-rep paired ratios = 1.171690
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.150320, 1.181935]
  reps outside median ±20% of family clean sefer/mi (full scenario) (window [0.8 x 1.171690, 1.2 x 1.171690] = [0.937352, 1.406027]): none
  median (no reps excluded) = 1.171690
- P427 Callgrind OFF/ON window-Ir ratios (2 reps): 1.564494, 1.565797 (median 1.565145; Ir = instruction count, NOT time)
- P427 route-changed reps: 0/20; P427 corrected-RSS risk reps: 0/20
- P428-vs-P427 symmetry note: the P428 F0 ON/mi decision metric (free_only_ns, symmetric fold) and the P427 ON/mi metric (whole free_window_ns, asymmetric diagnostics) are DIFFERENT metrics under DIFFERENT validity conditions; this digest reports both verbatim and draws NO cross-protocol conclusion.

### P428-vs-P427 comparison of key families (reducer-derived ONLY; the two columns come from different protocols — P428: symmetric free-order fold, decision metric window_split.free_only_ns; P427: asymmetric free-path diagnostics, whole-window free_window_ns — so ratio/CI rows are NOT directly comparable and NO cross-protocol inference is drawn)

| key family | P428 (this archive) | P427 (committed archive) | note |
|---|---|---|---|
| ON/mi ratio geomean [95% CI] | 1.403990 [1.384562, 1.423691] | 1.704725 [1.694475, 1.715038] | METRIC/SYMMETRY DIFFER: P428 = paired window_split.free_only_ns under SYMMETRIC fold; P427 = paired whole-window free_window_ns under ASYMMETRIC diagnostics |
| clean sefer/mi ns_per_op geomean [95% CI] | 1.161249 [1.152607, 1.169956] | 1.166020 [1.150320, 1.181935] | same metric KIND (clean ns_per_op), DIFFERENT runs/commits; not pooled |
| Callgrind OFF/ON window-Ir median (2 reps) | 1.687094 | 1.565145 | Ir = instruction count, NEVER time; both diag builds, fold OFF |
| route-changed reps / corrected-RSS risk reps | 0/20 / 0/20 | 0/20 / 0/20 | P428 counts are F0; P427 counts are its single series |

## Job grow64 (ONE job, ONE host per job, ONE binary pair — jobs never pooled)

- archive run id: 49182093981; slot commit: 11afda263e62fec423c321baa439502cd996988d; base head (base_main): c2692099235a472a11ca536d1a1c9426fffb1230
- OS: Linux inferred from the p428 slot workflow (GitHub Actions ubuntu runner); exact distro/kernel not recorded; no host identity claim
- nproc (machine.txt, archived verbatim): 4
- binary features (SLOT DEFINITIONS from docs/perf/p428/p428_slot.yml, not measured): clean build: features `production,internals` via CARGO_TARGET_DIR=target-clean, WJ_PHASE_DIAG explicitly unset at build time; diag build: features `production,internals,bench-internals,alloc-decommit` via CARGO_TARGET_DIR=target-diag, WJ_PHASE_DIAG=1 at build time
- binary sha256 (target-clean): 949574981fc8ee1b984bf9c72ad5b5aa69bffc4f09a960f0a56b68c662153f4c
- binary sha256 (target-diag): 7b9c241df112deaa2689652cdd376f4d7bd1582c42c99c1254507fbae369f5e3
- repeats: 20 reps x 2 series (F0 fold OFF, F1 fold ON) x 4 labels; 20 clean sefer/mi pairs; 2 Callgrind reps per label (scale 0.125); 2 smoke guard records (reps 1001)
- window_split maximum observed signed (sum - full) across all 160 diagnostic records = -2894 ns (reducer tolerance 100000 ns)

### Digest status booleans

- workload_equal_ok: true (checksum, seed and ops equal across the 4 labels of every rep in BOTH series AND identical across F0/F1 per rep — FAIL-CLOSED inside run_reduce; the ops equality is recomputed here from the returned records as a cross-check, not asserted)
- route_ok (F0): true (0/20 reps with OFF/ON route divergence; reported, never rejected)
- rss_rule_tripped (F0 corrected): false (0/20 reps trip the dual rule)
- window_oracle_ok: true (the imported reducer re-validated the P426 window oracle per Callgrind cell FAIL-CLOSED inside run_reduce, so a returned cg structure proves it)

### Preregistered decision (F0 ON/mi window_split.free_only_ns, emitted by the imported reducer _print_decision_p428 — verbatim, no new thresholds)

```
  preregistered rule vs parity reference 1.1 (F0 ON/mi ONLY; valid oracles are fail-closed — reaching this line means they held):
  lower bound minus reference, relative to reference = 13.5673% (numerator 0.149241, denominator 1.1)
  upper bound minus reference, relative to reference = 17.5415% (numerator 0.192956, denominator 1.1)
  verdict: INSUFFICIENT: with valid oracles, unchanged route and non-tripped corrected RSS, whole flush removal does not reach window parity (lower 95% CI bound above 1.1)
```

Self-check: the verdict line above is byte-identical to the imported `p428_slot_tools._print_decision_p428` output for THIS job's data (captured via contextlib.redirect_stdout); quotable rule reference 1.1 with df=19, tcrit(0.975,19)=2.093024.

### Preregistration quotation (design §6/§6.0 — EXACT wording, quoted; no results appear here)

```
Corrected RSS (new in P428 — the decision-relevant memory check). For every rep: `corrected_ON_rss = peak_rss(sefer_on) − flush_ablation.buffer_bytes` (bytes). **`corrected_ON_rss` must be POSITIVE** — a non-positive value is an underflow/corruption (buffer bytes exceeding the process peak) and FAILS CLOSED before any ratio or division is formed. The trip test compares corrected ON vs OFF:

    ratio   = max(OFF, corrected_ON) / min(OFF, corrected_ON)   (UNITLESS)
    delta   = |OFF − corrected_ON| / 1048576                     (MiB)
    RISK    iff ratio > 1.10 AND delta > 64 MiB

(direction-agnostic, both directions covered). A corrected-RSS trip feeds UNKNOWN.

**EXACT preregistered decision rule (F0 ON/mi ONLY, measured from `window_split.free_only_ns` per §6.0, per scenario, per host):**

- **lower 95% CI bound > 1.10** — insufficient for window parity — applies ONLY when (a) every oracle in §5 is valid for all records of the series (they are fail-closed, so reaching a verdict at all means valid), (b) the route is UNCHANGED (zero `route_changed` reps in F0), and (c) the corrected RSS did not trip (zero RISK reps). Otherwise the branch below applies.
- **UNKNOWN** — if the CI crosses 1.10, OR any F0 rep's OFF/ON route fields diverge (including an exact batch flush-event-fingerprint difference), OR any F0 rep trips the corrected-RSS dual rule above. Measurements are kept, not discarded.
- **upper 95% CI bound ≤ 1.10** — HEADROOM ONLY — NOT a product win: the diverted blocks are returned post-window; the route's work still exists, only its placement relative to the timer changed.

All other families carry NO threshold and NO preregistered verdict.
```

Design §6.0 amendment — the EXACT two preregistration-amendment bullets, quoted verbatim from `docs/perf/P428_SYMMETRIC_WINDOW_DIAGNOSTIC_DESIGN.md` (section "Pre-registration amendment (before any P428 data)"):

```
- **ONLY change: the primary decision family (F0 ON/mi) is measured from `window_split.free_only_ns` instead of `free_window_ns`.**
- The thresholds (1.10 parity reference), the CI construction (paired log-t, two-sided 95%, df = 19), the decision logic (INSUFFICIENT / UNKNOWN / HEADROOM ONLY, route-change and corrected-RSS gating) and the corrected RSS formula (`corrected_ON = peak_rss − buffer_bytes`, dual rule 1.10 / 64 MiB, positivity fail-closed) remain EXACTLY unchanged. No other family, threshold, or oracle is amended.
```

All three F0 ON/mi branches (INSUFFICIENT / UNKNOWN / HEADROOM ONLY) are emitted for the MEASURED data by the imported reducer's _print_decision_p428 in the decision section above; the quotation is the rule text only. Units: peak_rss BYTES, delta MiB = bytes / 1,048,576; ratio UNITLESS; the dual rule is ratio > 1.10 AND delta > 64 MiB.

### F0/F1 window families (marker-body ns; paired ratios UNITLESS; imported reducer statistics, verbatim printing; NO threshold except the F0 ON/mi decision above)


family f0 ON/mi (f0 ON/mi: sefer_on / mi (decision metric = free_only_ns for F0, full window otherwise; no threshold outside F0 ON/mi)):
  rep1: ratio = 1.251535 (numerator 1.15384e+08, denominator 9.21943e+07) UNITLESS
  rep2: ratio = 1.238490 (numerator 1.15395e+08, denominator 9.31742e+07) UNITLESS
  rep3: ratio = 1.276734 (numerator 1.14907e+08, denominator 9.00009e+07) UNITLESS
  rep4: ratio = 1.235119 (numerator 1.14909e+08, denominator 9.30346e+07) UNITLESS
  rep5: ratio = 1.231006 (numerator 1.14977e+08, denominator 9.3401e+07) UNITLESS
  rep6: ratio = 1.267539 (numerator 1.18046e+08, denominator 9.31297e+07) UNITLESS
  rep7: ratio = 1.293481 (numerator 1.16528e+08, denominator 9.00884e+07) UNITLESS
  rep8: ratio = 1.294863 (numerator 1.16838e+08, denominator 9.0232e+07) UNITLESS
  rep9: ratio = 1.230187 (numerator 1.1476e+08, denominator 9.32864e+07) UNITLESS
  rep10: ratio = 1.276898 (numerator 1.14707e+08, denominator 8.98324e+07) UNITLESS
  rep11: ratio = 1.282064 (numerator 1.15168e+08, denominator 8.98305e+07) UNITLESS
  rep12: ratio = 1.278697 (numerator 1.15215e+08, denominator 9.01038e+07) UNITLESS
  rep13: ratio = 1.452731 (numerator 1.30093e+08, denominator 8.95504e+07) UNITLESS
  rep14: ratio = 1.277493 (numerator 1.1481e+08, denominator 8.9871e+07) UNITLESS
  rep15: ratio = 1.278737 (numerator 1.15347e+08, denominator 9.02042e+07) UNITLESS
  rep16: ratio = 1.273361 (numerator 1.23169e+08, denominator 9.67275e+07) UNITLESS
  rep17: ratio = 1.229994 (numerator 1.1697e+08, denominator 9.50979e+07) UNITLESS
  rep18: ratio = 1.276351 (numerator 1.17418e+08, denominator 9.19953e+07) UNITLESS
  rep19: ratio = 1.215436 (numerator 1.15757e+08, denominator 9.52392e+07) UNITLESS
  rep20: ratio = 1.274272 (numerator 1.15006e+08, denominator 9.02523e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.270910
  median of the per-rep paired ratios = 1.275312
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.249241, 1.292956]
  reps outside median ±20% of family f0 ON/mi (window [0.8 x 1.275312, 1.2 x 1.275312] = [1.020249, 1.530374]): none
  median (no reps excluded) = 1.275312


family f0 OFF/mi (f0 OFF/mi: sefer_off / mi window ns (real route vs mi; no threshold)):
  rep1: ratio = 1.525524 (numerator 1.47389e+08, denominator 9.6615e+07) UNITLESS
  rep2: ratio = 1.437031 (numerator 1.38903e+08, denominator 9.66596e+07) UNITLESS
  rep3: ratio = 1.468038 (numerator 1.38633e+08, denominator 9.44344e+07) UNITLESS
  rep4: ratio = 1.424736 (numerator 1.38809e+08, denominator 9.74281e+07) UNITLESS
  rep5: ratio = 1.396014 (numerator 1.36521e+08, denominator 9.77933e+07) UNITLESS
  rep6: ratio = 1.603862 (numerator 1.56417e+08, denominator 9.7525e+07) UNITLESS
  rep7: ratio = 1.449610 (numerator 1.368e+08, denominator 9.43702e+07) UNITLESS
  rep8: ratio = 1.442948 (numerator 1.36598e+08, denominator 9.46662e+07) UNITLESS
  rep9: ratio = 1.425458 (numerator 1.39272e+08, denominator 9.77032e+07) UNITLESS
  rep10: ratio = 1.446422 (numerator 1.36178e+08, denominator 9.41479e+07) UNITLESS
  rep11: ratio = 1.479241 (numerator 1.39439e+08, denominator 9.42637e+07) UNITLESS
  rep12: ratio = 1.448576 (numerator 1.36923e+08, denominator 9.45223e+07) UNITLESS
  rep13: ratio = 1.464976 (numerator 1.37495e+08, denominator 9.38548e+07) UNITLESS
  rep14: ratio = 1.470339 (numerator 1.36825e+08, denominator 9.30568e+07) UNITLESS
  rep15: ratio = 1.450213 (numerator 1.37199e+08, denominator 9.46064e+07) UNITLESS
  rep16: ratio = 1.372426 (numerator 1.38843e+08, denominator 1.01166e+08) UNITLESS
  rep17: ratio = 1.378861 (numerator 1.37167e+08, denominator 9.94781e+07) UNITLESS
  rep18: ratio = 1.431445 (numerator 1.37973e+08, denominator 9.63873e+07) UNITLESS
  rep19: ratio = 1.413070 (numerator 1.4083e+08, denominator 9.96622e+07) UNITLESS
  rep20: ratio = 1.501013 (numerator 1.42042e+08, denominator 9.46306e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.450634
  median of the per-rep paired ratios = 1.447499
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.427039, 1.474620]
  reps outside median ±20% of family f0 OFF/mi (window [0.8 x 1.447499, 1.2 x 1.447499] = [1.157999, 1.736999]): none
  median (no reps excluded) = 1.447499


family f0 OFF_control/OFF (f0 OFF_control/OFF: repeatability control, CI SHOULD cover 1.0; no threshold):
  rep1: ratio = 0.962013 (numerator 1.4179e+08, denominator 1.47389e+08) UNITLESS
  rep2: ratio = 0.979121 (numerator 1.36003e+08, denominator 1.38903e+08) UNITLESS
  rep3: ratio = 1.004905 (numerator 1.39313e+08, denominator 1.38633e+08) UNITLESS
  rep4: ratio = 0.997313 (numerator 1.38436e+08, denominator 1.38809e+08) UNITLESS
  rep5: ratio = 1.008224 (numerator 1.37644e+08, denominator 1.36521e+08) UNITLESS
  rep6: ratio = 0.877391 (numerator 1.37239e+08, denominator 1.56417e+08) UNITLESS
  rep7: ratio = 0.999745 (numerator 1.36765e+08, denominator 1.368e+08) UNITLESS
  rep8: ratio = 1.013261 (numerator 1.3841e+08, denominator 1.36598e+08) UNITLESS
  rep9: ratio = 0.973852 (numerator 1.3563e+08, denominator 1.39272e+08) UNITLESS
  rep10: ratio = 1.006159 (numerator 1.37016e+08, denominator 1.36178e+08) UNITLESS
  rep11: ratio = 0.984916 (numerator 1.37335e+08, denominator 1.39439e+08) UNITLESS
  rep12: ratio = 1.013827 (numerator 1.38816e+08, denominator 1.36923e+08) UNITLESS
  rep13: ratio = 1.037851 (numerator 1.42699e+08, denominator 1.37495e+08) UNITLESS
  rep14: ratio = 0.996796 (numerator 1.36387e+08, denominator 1.36825e+08) UNITLESS
  rep15: ratio = 0.998081 (numerator 1.36936e+08, denominator 1.37199e+08) UNITLESS
  rep16: ratio = 1.066921 (numerator 1.48135e+08, denominator 1.38843e+08) UNITLESS
  rep17: ratio = 1.000809 (numerator 1.37278e+08, denominator 1.37167e+08) UNITLESS
  rep18: ratio = 1.024020 (numerator 1.41287e+08, denominator 1.37973e+08) UNITLESS
  rep19: ratio = 0.974374 (numerator 1.37221e+08, denominator 1.4083e+08) UNITLESS
  rep20: ratio = 1.001081 (numerator 1.42195e+08, denominator 1.42042e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.995377
  median of the per-rep paired ratios = 1.000277
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.978006, 1.013056]
  reps outside median ±20% of family f0 OFF_control/OFF (window [0.8 x 1.000277, 1.2 x 1.000277] = [0.800222, 1.200332]): none
  median (no reps excluded) = 1.000277


family f0 ON/OFF (f0 ON/OFF: diverted vs real route (no threshold)):
  rep1: ratio = 0.841053 (numerator 1.23962e+08, denominator 1.47389e+08) UNITLESS
  rep2: ratio = 0.896453 (numerator 1.2452e+08, denominator 1.38903e+08) UNITLESS
  rep3: ratio = 0.896028 (numerator 1.24219e+08, denominator 1.38633e+08) UNITLESS
  rep4: ratio = 0.895630 (numerator 1.24322e+08, denominator 1.38809e+08) UNITLESS
  rep5: ratio = 0.908692 (numerator 1.24055e+08, denominator 1.36521e+08) UNITLESS
  rep6: ratio = 0.813686 (numerator 1.27274e+08, denominator 1.56417e+08) UNITLESS
  rep7: ratio = 0.916417 (numerator 1.25366e+08, denominator 1.368e+08) UNITLESS
  rep8: ratio = 0.914348 (numerator 1.24898e+08, denominator 1.36598e+08) UNITLESS
  rep9: ratio = 0.890960 (numerator 1.24086e+08, denominator 1.39272e+08) UNITLESS
  rep10: ratio = 0.914438 (numerator 1.24526e+08, denominator 1.36178e+08) UNITLESS
  rep11: ratio = 0.892345 (numerator 1.24427e+08, denominator 1.39439e+08) UNITLESS
  rep12: ratio = 0.908816 (numerator 1.24438e+08, denominator 1.36923e+08) UNITLESS
  rep13: ratio = 1.011262 (numerator 1.39044e+08, denominator 1.37495e+08) UNITLESS
  rep14: ratio = 0.893010 (numerator 1.22186e+08, denominator 1.36825e+08) UNITLESS
  rep15: ratio = 0.905602 (numerator 1.24248e+08, denominator 1.37199e+08) UNITLESS
  rep16: ratio = 0.953963 (numerator 1.32452e+08, denominator 1.38843e+08) UNITLESS
  rep17: ratio = 0.921718 (numerator 1.26429e+08, denominator 1.37167e+08) UNITLESS
  rep18: ratio = 0.921998 (numerator 1.27211e+08, denominator 1.37973e+08) UNITLESS
  rep19: ratio = 0.881585 (numerator 1.24153e+08, denominator 1.4083e+08) UNITLESS
  rep20: ratio = 0.874798 (numerator 1.24258e+08, denominator 1.42042e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.901840
  median of the per-rep paired ratios = 0.901028
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.883808, 0.920239]
  reps outside median ±20% of family f0 ON/OFF (window [0.8 x 0.901028, 1.2 x 0.901028] = [0.720822, 1.081233]): none
  median (no reps excluded) = 0.901028
  descriptive in-window flush share of f0 ON/OFF (1 - ON/OFF geomean); a window-TIME share, NOT an eliminated-work claim = 9.8160% (numerator 0.09816, denominator 1)


family f1 ON/mi (f1 ON/mi: sefer_on / mi (decision metric = free_only_ns for F0, full window otherwise; no threshold outside F0 ON/mi)):
  rep1: ratio = 1.041132 (numerator 2.13789e+08, denominator 2.05343e+08) UNITLESS
  rep2: ratio = 1.064943 (numerator 2.13938e+08, denominator 2.00892e+08) UNITLESS
  rep3: ratio = 1.045025 (numerator 2.14401e+08, denominator 2.05163e+08) UNITLESS
  rep4: ratio = 1.048203 (numerator 2.14752e+08, denominator 2.04876e+08) UNITLESS
  rep5: ratio = 1.054362 (numerator 2.15354e+08, denominator 2.04251e+08) UNITLESS
  rep6: ratio = 1.048775 (numerator 2.14497e+08, denominator 2.04522e+08) UNITLESS
  rep7: ratio = 1.053894 (numerator 2.15445e+08, denominator 2.04428e+08) UNITLESS
  rep8: ratio = 1.048332 (numerator 2.15015e+08, denominator 2.05102e+08) UNITLESS
  rep9: ratio = 1.046540 (numerator 2.13815e+08, denominator 2.04306e+08) UNITLESS
  rep10: ratio = 1.103634 (numerator 2.27678e+08, denominator 2.06298e+08) UNITLESS
  rep11: ratio = 1.050611 (numerator 2.15228e+08, denominator 2.0486e+08) UNITLESS
  rep12: ratio = 1.051216 (numerator 2.14887e+08, denominator 2.04417e+08) UNITLESS
  rep13: ratio = 1.044528 (numerator 2.14122e+08, denominator 2.04994e+08) UNITLESS
  rep14: ratio = 1.056092 (numerator 2.12798e+08, denominator 2.01496e+08) UNITLESS
  rep15: ratio = 1.048566 (numerator 2.14738e+08, denominator 2.04792e+08) UNITLESS
  rep16: ratio = 1.050661 (numerator 2.15241e+08, denominator 2.04862e+08) UNITLESS
  rep17: ratio = 1.050962 (numerator 2.14954e+08, denominator 2.0453e+08) UNITLESS
  rep18: ratio = 1.044594 (numerator 2.13672e+08, denominator 2.04551e+08) UNITLESS
  rep19: ratio = 1.116414 (numerator 2.28178e+08, denominator 2.04385e+08) UNITLESS
  rep20: ratio = 1.051426 (numerator 2.15536e+08, denominator 2.04994e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.055833
  median of the per-rep paired ratios = 1.050636
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.047040, 1.064700]
  reps outside median ±20% of family f1 ON/mi (window [0.8 x 1.050636, 1.2 x 1.050636] = [0.840509, 1.260763]): none
  median (no reps excluded) = 1.050636


family f1 OFF/mi (f1 OFF/mi: sefer_off / mi window ns (real route vs mi; no threshold)):
  rep1: ratio = 1.127210 (numerator 2.31465e+08, denominator 2.05343e+08) UNITLESS
  rep2: ratio = 1.123577 (numerator 2.25717e+08, denominator 2.00892e+08) UNITLESS
  rep3: ratio = 1.112360 (numerator 2.28216e+08, denominator 2.05163e+08) UNITLESS
  rep4: ratio = 1.111371 (numerator 2.27693e+08, denominator 2.04876e+08) UNITLESS
  rep5: ratio = 1.109261 (numerator 2.26567e+08, denominator 2.04251e+08) UNITLESS
  rep6: ratio = 1.166675 (numerator 2.3861e+08, denominator 2.04522e+08) UNITLESS
  rep7: ratio = 1.101929 (numerator 2.25265e+08, denominator 2.04428e+08) UNITLESS
  rep8: ratio = 1.106476 (numerator 2.2694e+08, denominator 2.05102e+08) UNITLESS
  rep9: ratio = 1.119185 (numerator 2.28656e+08, denominator 2.04306e+08) UNITLESS
  rep10: ratio = 1.095064 (numerator 2.2591e+08, denominator 2.06298e+08) UNITLESS
  rep11: ratio = 1.120436 (numerator 2.29532e+08, denominator 2.0486e+08) UNITLESS
  rep12: ratio = 1.320036 (numerator 2.69838e+08, denominator 2.04417e+08) UNITLESS
  rep13: ratio = 1.104546 (numerator 2.26425e+08, denominator 2.04994e+08) UNITLESS
  rep14: ratio = 1.134423 (numerator 2.28581e+08, denominator 2.01496e+08) UNITLESS
  rep15: ratio = 1.108692 (numerator 2.27051e+08, denominator 2.04792e+08) UNITLESS
  rep16: ratio = 1.102803 (numerator 2.25923e+08, denominator 2.04862e+08) UNITLESS
  rep17: ratio = 1.110263 (numerator 2.27082e+08, denominator 2.0453e+08) UNITLESS
  rep18: ratio = 1.115011 (numerator 2.28076e+08, denominator 2.04551e+08) UNITLESS
  rep19: ratio = 1.116232 (numerator 2.28141e+08, denominator 2.04385e+08) UNITLESS
  rep20: ratio = 1.112295 (numerator 2.28013e+08, denominator 2.04994e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.125000
  median of the per-rep paired ratios = 1.112327
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.104170, 1.146224]
  reps outside median ±20% of family f1 OFF/mi (window [0.8 x 1.112327, 1.2 x 1.112327] = [0.889862, 1.334793]): none
  median (no reps excluded) = 1.112327


family f1 OFF_control/OFF (f1 OFF_control/OFF: repeatability control, CI SHOULD cover 1.0; no threshold):
  rep1: ratio = 0.982137 (numerator 2.2733e+08, denominator 2.31465e+08) UNITLESS
  rep2: ratio = 1.027188 (numerator 2.31854e+08, denominator 2.25717e+08) UNITLESS
  rep3: ratio = 1.046555 (numerator 2.3884e+08, denominator 2.28216e+08) UNITLESS
  rep4: ratio = 0.994775 (numerator 2.26504e+08, denominator 2.27693e+08) UNITLESS
  rep5: ratio = 1.007780 (numerator 2.2833e+08, denominator 2.26567e+08) UNITLESS
  rep6: ratio = 0.949101 (numerator 2.26465e+08, denominator 2.3861e+08) UNITLESS
  rep7: ratio = 1.021995 (numerator 2.3022e+08, denominator 2.25265e+08) UNITLESS
  rep8: ratio = 0.998634 (numerator 2.2663e+08, denominator 2.2694e+08) UNITLESS
  rep9: ratio = 0.994521 (numerator 2.27403e+08, denominator 2.28656e+08) UNITLESS
  rep10: ratio = 1.009289 (numerator 2.28008e+08, denominator 2.2591e+08) UNITLESS
  rep11: ratio = 0.984742 (numerator 2.2603e+08, denominator 2.29532e+08) UNITLESS
  rep12: ratio = 0.840583 (numerator 2.26821e+08, denominator 2.69838e+08) UNITLESS
  rep13: ratio = 0.996394 (numerator 2.25608e+08, denominator 2.26425e+08) UNITLESS
  rep14: ratio = 0.986268 (numerator 2.25442e+08, denominator 2.28581e+08) UNITLESS
  rep15: ratio = 1.003157 (numerator 2.27768e+08, denominator 2.27051e+08) UNITLESS
  rep16: ratio = 1.005438 (numerator 2.27152e+08, denominator 2.25923e+08) UNITLESS
  rep17: ratio = 0.997678 (numerator 2.26555e+08, denominator 2.27082e+08) UNITLESS
  rep18: ratio = 0.992978 (numerator 2.26475e+08, denominator 2.28076e+08) UNITLESS
  rep19: ratio = 1.004944 (numerator 2.29269e+08, denominator 2.28141e+08) UNITLESS
  rep20: ratio = 0.993515 (numerator 2.26535e+08, denominator 2.28013e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.991034
  median of the per-rep paired ratios = 0.997036
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.971143, 1.011333]
  reps outside median ±20% of family f1 OFF_control/OFF (window [0.8 x 0.997036, 1.2 x 0.997036] = [0.797629, 1.196443]): none
  median (no reps excluded) = 0.997036


family f1 ON/OFF (f1 ON/OFF: diverted vs real route (no threshold)):
  rep1: ratio = 0.923636 (numerator 2.13789e+08, denominator 2.31465e+08) UNITLESS
  rep2: ratio = 0.947814 (numerator 2.13938e+08, denominator 2.25717e+08) UNITLESS
  rep3: ratio = 0.939467 (numerator 2.14401e+08, denominator 2.28216e+08) UNITLESS
  rep4: ratio = 0.943162 (numerator 2.14752e+08, denominator 2.27693e+08) UNITLESS
  rep5: ratio = 0.950508 (numerator 2.15354e+08, denominator 2.26567e+08) UNITLESS
  rep6: ratio = 0.898944 (numerator 2.14497e+08, denominator 2.3861e+08) UNITLESS
  rep7: ratio = 0.956408 (numerator 2.15445e+08, denominator 2.25265e+08) UNITLESS
  rep8: ratio = 0.947451 (numerator 2.15015e+08, denominator 2.2694e+08) UNITLESS
  rep9: ratio = 0.935091 (numerator 2.13815e+08, denominator 2.28656e+08) UNITLESS
  rep10: ratio = 1.007826 (numerator 2.27678e+08, denominator 2.2591e+08) UNITLESS
  rep11: ratio = 0.937681 (numerator 2.15228e+08, denominator 2.29532e+08) UNITLESS
  rep12: ratio = 0.796354 (numerator 2.14887e+08, denominator 2.69838e+08) UNITLESS
  rep13: ratio = 0.945663 (numerator 2.14122e+08, denominator 2.26425e+08) UNITLESS
  rep14: ratio = 0.930951 (numerator 2.12798e+08, denominator 2.28581e+08) UNITLESS
  rep15: ratio = 0.945768 (numerator 2.14738e+08, denominator 2.27051e+08) UNITLESS
  rep16: ratio = 0.952718 (numerator 2.15241e+08, denominator 2.25923e+08) UNITLESS
  rep17: ratio = 0.946589 (numerator 2.14954e+08, denominator 2.27082e+08) UNITLESS
  rep18: ratio = 0.936847 (numerator 2.13672e+08, denominator 2.28076e+08) UNITLESS
  rep19: ratio = 1.000163 (numerator 2.28178e+08, denominator 2.28141e+08) UNITLESS
  rep20: ratio = 0.945276 (numerator 2.15536e+08, denominator 2.28013e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.938518
  median of the per-rep paired ratios = 0.945470
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.918704, 0.958760]
  reps outside median ±20% of family f1 ON/OFF (window [0.8 x 0.945470, 1.2 x 0.945470] = [0.756376, 1.134564]): none
  median (no reps excluded) = 0.945470
  descriptive in-window flush share of f1 ON/OFF (1 - ON/OFF geomean); a window-TIME share, NOT an eliminated-work claim = 6.1482% (numerator 0.0614819, denominator 1)

### Window-split descriptive families (amendment fields full_window_ns / sample_ns / free_only_ns; paired across the same label pairs; NO threshold)


family f0 full_window_ns ON/mi (f0 full_window_ns ON/mi (descriptive; no threshold)):
  rep1: ratio = 1.283046 (numerator 1.23962e+08, denominator 9.6615e+07) UNITLESS
  rep2: ratio = 1.288232 (numerator 1.2452e+08, denominator 9.66596e+07) UNITLESS
  rep3: ratio = 1.315403 (numerator 1.24219e+08, denominator 9.44344e+07) UNITLESS
  rep4: ratio = 1.276037 (numerator 1.24322e+08, denominator 9.74281e+07) UNITLESS
  rep5: ratio = 1.268547 (numerator 1.24055e+08, denominator 9.77933e+07) UNITLESS
  rep6: ratio = 1.305041 (numerator 1.27274e+08, denominator 9.7525e+07) UNITLESS
  rep7: ratio = 1.328447 (numerator 1.25366e+08, denominator 9.43702e+07) UNITLESS
  rep8: ratio = 1.319357 (numerator 1.24898e+08, denominator 9.46662e+07) UNITLESS
  rep9: ratio = 1.270025 (numerator 1.24086e+08, denominator 9.77032e+07) UNITLESS
  rep10: ratio = 1.322663 (numerator 1.24526e+08, denominator 9.41479e+07) UNITLESS
  rep11: ratio = 1.319994 (numerator 1.24427e+08, denominator 9.42637e+07) UNITLESS
  rep12: ratio = 1.316490 (numerator 1.24438e+08, denominator 9.45223e+07) UNITLESS
  rep13: ratio = 1.481475 (numerator 1.39044e+08, denominator 9.38548e+07) UNITLESS
  rep14: ratio = 1.313027 (numerator 1.22186e+08, denominator 9.30568e+07) UNITLESS
  rep15: ratio = 1.313316 (numerator 1.24248e+08, denominator 9.46064e+07) UNITLESS
  rep16: ratio = 1.309244 (numerator 1.32452e+08, denominator 1.01166e+08) UNITLESS
  rep17: ratio = 1.270921 (numerator 1.26429e+08, denominator 9.94781e+07) UNITLESS
  rep18: ratio = 1.319790 (numerator 1.27211e+08, denominator 9.63873e+07) UNITLESS
  rep19: ratio = 1.245740 (numerator 1.24153e+08, denominator 9.96622e+07) UNITLESS
  rep20: ratio = 1.313084 (numerator 1.24258e+08, denominator 9.46306e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.308240
  median of the per-rep paired ratios = 1.313055
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.287355, 1.329464]
  reps outside median ±20% of family f0 full_window_ns ON/mi (window [0.8 x 1.313055, 1.2 x 1.313055] = [1.050444, 1.575666]): none
  median (no reps excluded) = 1.313055

family f0 sample_ns ON/mi (f0 sample_ns ON/mi (descriptive; no threshold)):
  rep1: ratio = 1.940910 (numerator 8.57379e+06, denominator 4.4174e+06) UNITLESS
  rep2: ratio = 2.619782 (numerator 9.12084e+06, denominator 3.48153e+06) UNITLESS
  rep3: ratio = 2.101170 (numerator 9.30854e+06, denominator 4.43017e+06) UNITLESS
  rep4: ratio = 2.143492 (numerator 9.40942e+06, denominator 4.38976e+06) UNITLESS
  rep5: ratio = 2.067694 (numerator 9.07444e+06, denominator 4.38868e+06) UNITLESS
  rep6: ratio = 2.100632 (numerator 9.22543e+06, denominator 4.39174e+06) UNITLESS
  rep7: ratio = 2.064920 (numerator 8.83445e+06, denominator 4.27835e+06) UNITLESS
  rep8: ratio = 1.818239 (numerator 8.05604e+06, denominator 4.43069e+06) UNITLESS
  rep9: ratio = 2.112250 (numerator 9.32253e+06, denominator 4.41355e+06) UNITLESS
  rep10: ratio = 2.276154 (numerator 9.81556e+06, denominator 4.31234e+06) UNITLESS
  rep11: ratio = 2.089349 (numerator 9.25527e+06, denominator 4.42974e+06) UNITLESS
  rep12: ratio = 2.088003 (numerator 9.2183e+06, denominator 4.41489e+06) UNITLESS
  rep13: ratio = 2.080362 (numerator 8.9469e+06, denominator 4.30064e+06) UNITLESS
  rep14: ratio = 2.316859 (numerator 7.37312e+06, denominator 3.18238e+06) UNITLESS
  rep15: ratio = 2.022740 (numerator 8.89678e+06, denominator 4.39838e+06) UNITLESS
  rep16: ratio = 2.091865 (numerator 9.27883e+06, denominator 4.43567e+06) UNITLESS
  rep17: ratio = 2.160288 (numerator 9.45509e+06, denominator 4.37677e+06) UNITLESS
  rep18: ratio = 2.230528 (numerator 9.78894e+06, denominator 4.38862e+06) UNITLESS
  rep19: ratio = 1.898888 (numerator 8.39221e+06, denominator 4.41954e+06) UNITLESS
  rep20: ratio = 2.113829 (numerator 9.2481e+06, denominator 4.37504e+06) UNITLESS
  geomean of the 20 per-rep paired ratios = 2.111041
  median of the per-rep paired ratios = 2.096248
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [2.037642, 2.187084]
  reps outside median ±20% of family f0 sample_ns ON/mi (window [0.8 x 2.096248, 1.2 x 2.096248] = [1.676999, 2.515498]): rep2 ratio 2.619782
  median with outliers (20 reps) = 2.096248; median without them (19 reps) = 2.091865 (descriptive sensitivity only, NO threshold)

family f0 free_only_ns ON/mi (f0 free_only_ns ON/mi (descriptive; no threshold)):
  rep1: ratio = 1.251535 (numerator 1.15384e+08, denominator 9.21943e+07) UNITLESS
  rep2: ratio = 1.238490 (numerator 1.15395e+08, denominator 9.31742e+07) UNITLESS
  rep3: ratio = 1.276734 (numerator 1.14907e+08, denominator 9.00009e+07) UNITLESS
  rep4: ratio = 1.235119 (numerator 1.14909e+08, denominator 9.30346e+07) UNITLESS
  rep5: ratio = 1.231006 (numerator 1.14977e+08, denominator 9.3401e+07) UNITLESS
  rep6: ratio = 1.267539 (numerator 1.18046e+08, denominator 9.31297e+07) UNITLESS
  rep7: ratio = 1.293481 (numerator 1.16528e+08, denominator 9.00884e+07) UNITLESS
  rep8: ratio = 1.294863 (numerator 1.16838e+08, denominator 9.0232e+07) UNITLESS
  rep9: ratio = 1.230187 (numerator 1.1476e+08, denominator 9.32864e+07) UNITLESS
  rep10: ratio = 1.276898 (numerator 1.14707e+08, denominator 8.98324e+07) UNITLESS
  rep11: ratio = 1.282064 (numerator 1.15168e+08, denominator 8.98305e+07) UNITLESS
  rep12: ratio = 1.278697 (numerator 1.15215e+08, denominator 9.01038e+07) UNITLESS
  rep13: ratio = 1.452731 (numerator 1.30093e+08, denominator 8.95504e+07) UNITLESS
  rep14: ratio = 1.277493 (numerator 1.1481e+08, denominator 8.9871e+07) UNITLESS
  rep15: ratio = 1.278737 (numerator 1.15347e+08, denominator 9.02042e+07) UNITLESS
  rep16: ratio = 1.273361 (numerator 1.23169e+08, denominator 9.67275e+07) UNITLESS
  rep17: ratio = 1.229994 (numerator 1.1697e+08, denominator 9.50979e+07) UNITLESS
  rep18: ratio = 1.276351 (numerator 1.17418e+08, denominator 9.19953e+07) UNITLESS
  rep19: ratio = 1.215436 (numerator 1.15757e+08, denominator 9.52392e+07) UNITLESS
  rep20: ratio = 1.274272 (numerator 1.15006e+08, denominator 9.02523e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.270910
  median of the per-rep paired ratios = 1.275312
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.249241, 1.292956]
  reps outside median ±20% of family f0 free_only_ns ON/mi (window [0.8 x 1.275312, 1.2 x 1.275312] = [1.020249, 1.530374]): none
  median (no reps excluded) = 1.275312

family f0 full_window_ns OFF/mi (f0 full_window_ns OFF/mi (descriptive; no threshold)):
  rep1: ratio = 1.525524 (numerator 1.47389e+08, denominator 9.6615e+07) UNITLESS
  rep2: ratio = 1.437031 (numerator 1.38903e+08, denominator 9.66596e+07) UNITLESS
  rep3: ratio = 1.468038 (numerator 1.38633e+08, denominator 9.44344e+07) UNITLESS
  rep4: ratio = 1.424736 (numerator 1.38809e+08, denominator 9.74281e+07) UNITLESS
  rep5: ratio = 1.396014 (numerator 1.36521e+08, denominator 9.77933e+07) UNITLESS
  rep6: ratio = 1.603862 (numerator 1.56417e+08, denominator 9.7525e+07) UNITLESS
  rep7: ratio = 1.449610 (numerator 1.368e+08, denominator 9.43702e+07) UNITLESS
  rep8: ratio = 1.442948 (numerator 1.36598e+08, denominator 9.46662e+07) UNITLESS
  rep9: ratio = 1.425458 (numerator 1.39272e+08, denominator 9.77032e+07) UNITLESS
  rep10: ratio = 1.446422 (numerator 1.36178e+08, denominator 9.41479e+07) UNITLESS
  rep11: ratio = 1.479241 (numerator 1.39439e+08, denominator 9.42637e+07) UNITLESS
  rep12: ratio = 1.448576 (numerator 1.36923e+08, denominator 9.45223e+07) UNITLESS
  rep13: ratio = 1.464976 (numerator 1.37495e+08, denominator 9.38548e+07) UNITLESS
  rep14: ratio = 1.470339 (numerator 1.36825e+08, denominator 9.30568e+07) UNITLESS
  rep15: ratio = 1.450213 (numerator 1.37199e+08, denominator 9.46064e+07) UNITLESS
  rep16: ratio = 1.372426 (numerator 1.38843e+08, denominator 1.01166e+08) UNITLESS
  rep17: ratio = 1.378861 (numerator 1.37167e+08, denominator 9.94781e+07) UNITLESS
  rep18: ratio = 1.431445 (numerator 1.37973e+08, denominator 9.63873e+07) UNITLESS
  rep19: ratio = 1.413070 (numerator 1.4083e+08, denominator 9.96622e+07) UNITLESS
  rep20: ratio = 1.501013 (numerator 1.42042e+08, denominator 9.46306e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.450634
  median of the per-rep paired ratios = 1.447499
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.427039, 1.474620]
  reps outside median ±20% of family f0 full_window_ns OFF/mi (window [0.8 x 1.447499, 1.2 x 1.447499] = [1.157999, 1.736999]): none
  median (no reps excluded) = 1.447499

family f0 sample_ns OFF/mi (f0 sample_ns OFF/mi (descriptive; no threshold)):
  rep1: ratio = 1.094570 (numerator 4.83516e+06, denominator 4.4174e+06) UNITLESS
  rep2: ratio = 1.214334 (numerator 4.22774e+06, denominator 3.48153e+06) UNITLESS
  rep3: ratio = 1.065326 (numerator 4.71957e+06, denominator 4.43017e+06) UNITLESS
  rep4: ratio = 1.023612 (numerator 4.49341e+06, denominator 4.38976e+06) UNITLESS
  rep5: ratio = 1.066227 (numerator 4.67932e+06, denominator 4.38868e+06) UNITLESS
  rep6: ratio = 0.965006 (numerator 4.23805e+06, denominator 4.39174e+06) UNITLESS
  rep7: ratio = 0.959759 (numerator 4.10619e+06, denominator 4.27835e+06) UNITLESS
  rep8: ratio = 0.980966 (numerator 4.34635e+06, denominator 4.43069e+06) UNITLESS
  rep9: ratio = 1.099106 (numerator 4.85096e+06, denominator 4.41355e+06) UNITLESS
  rep10: ratio = 1.081642 (numerator 4.66441e+06, denominator 4.31234e+06) UNITLESS
  rep11: ratio = 1.059215 (numerator 4.69204e+06, denominator 4.42974e+06) UNITLESS
  rep12: ratio = 1.044438 (numerator 4.61108e+06, denominator 4.41489e+06) UNITLESS
  rep13: ratio = 1.107870 (numerator 4.76456e+06, denominator 4.30064e+06) UNITLESS
  rep14: ratio = 1.468047 (numerator 4.67188e+06, denominator 3.18238e+06) UNITLESS
  rep15: ratio = 0.956479 (numerator 4.20696e+06, denominator 4.39838e+06) UNITLESS
  rep16: ratio = 1.035009 (numerator 4.59096e+06, denominator 4.43567e+06) UNITLESS
  rep17: ratio = 1.088898 (numerator 4.76586e+06, denominator 4.37677e+06) UNITLESS
  rep18: ratio = 1.085305 (numerator 4.76299e+06, denominator 4.38862e+06) UNITLESS
  rep19: ratio = 1.004752 (numerator 4.44054e+06, denominator 4.41954e+06) UNITLESS
  rep20: ratio = 1.077064 (numerator 4.7122e+06, denominator 4.37504e+06) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.069064
  median of the per-rep paired ratios = 1.065777
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.022835, 1.117382]
  reps outside median ±20% of family f0 sample_ns OFF/mi (window [0.8 x 1.065777, 1.2 x 1.065777] = [0.852621, 1.278932]): rep14 ratio 1.468047
  median with outliers (20 reps) = 1.065777; median without them (19 reps) = 1.065326 (descriptive sensitivity only, NO threshold)

family f0 free_only_ns OFF/mi (f0 free_only_ns OFF/mi (descriptive; no threshold)):
  rep1: ratio = 1.546189 (numerator 1.4255e+08, denominator 9.21943e+07) UNITLESS
  rep2: ratio = 1.445378 (numerator 1.34672e+08, denominator 9.31742e+07) UNITLESS
  rep3: ratio = 1.487876 (numerator 1.3391e+08, denominator 9.00009e+07) UNITLESS
  rep4: ratio = 1.443687 (numerator 1.34313e+08, denominator 9.30346e+07) UNITLESS
  rep5: ratio = 1.411524 (numerator 1.31838e+08, denominator 9.3401e+07) UNITLESS
  rep6: ratio = 1.634014 (numerator 1.52175e+08, denominator 9.31297e+07) UNITLESS
  rep7: ratio = 1.472890 (numerator 1.3269e+08, denominator 9.00884e+07) UNITLESS
  rep8: ratio = 1.465649 (numerator 1.32248e+08, denominator 9.0232e+07) UNITLESS
  rep9: ratio = 1.440915 (numerator 1.34418e+08, denominator 9.32864e+07) UNITLESS
  rep10: ratio = 1.463939 (numerator 1.31509e+08, denominator 8.98324e+07) UNITLESS
  rep11: ratio = 1.499968 (numerator 1.34743e+08, denominator 8.98305e+07) UNITLESS
  rep12: ratio = 1.468400 (numerator 1.32308e+08, denominator 9.01038e+07) UNITLESS
  rep13: ratio = 1.482151 (numerator 1.32727e+08, denominator 8.95504e+07) UNITLESS
  rep14: ratio = 1.470436 (numerator 1.3215e+08, denominator 8.9871e+07) UNITLESS
  rep15: ratio = 1.474308 (numerator 1.32989e+08, denominator 9.02042e+07) UNITLESS
  rep16: ratio = 1.387907 (numerator 1.34249e+08, denominator 9.67275e+07) UNITLESS
  rep17: ratio = 1.392218 (numerator 1.32397e+08, denominator 9.50979e+07) UNITLESS
  rep18: ratio = 1.447971 (numerator 1.33207e+08, denominator 9.19953e+07) UNITLESS
  rep19: ratio = 1.432032 (numerator 1.36386e+08, denominator 9.52392e+07) UNITLESS
  rep20: ratio = 1.521579 (numerator 1.37326e+08, denominator 9.02523e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.468507
  median of the per-rep paired ratios = 1.467025
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.443591, 1.493852]
  reps outside median ±20% of family f0 free_only_ns OFF/mi (window [0.8 x 1.467025, 1.2 x 1.467025] = [1.173620, 1.760430]): none
  median (no reps excluded) = 1.467025

family f0 full_window_ns OFF_control/OFF (f0 full_window_ns OFF_control/OFF (descriptive; no threshold)):
  rep1: ratio = 0.962013 (numerator 1.4179e+08, denominator 1.47389e+08) UNITLESS
  rep2: ratio = 0.979121 (numerator 1.36003e+08, denominator 1.38903e+08) UNITLESS
  rep3: ratio = 1.004905 (numerator 1.39313e+08, denominator 1.38633e+08) UNITLESS
  rep4: ratio = 0.997313 (numerator 1.38436e+08, denominator 1.38809e+08) UNITLESS
  rep5: ratio = 1.008224 (numerator 1.37644e+08, denominator 1.36521e+08) UNITLESS
  rep6: ratio = 0.877391 (numerator 1.37239e+08, denominator 1.56417e+08) UNITLESS
  rep7: ratio = 0.999745 (numerator 1.36765e+08, denominator 1.368e+08) UNITLESS
  rep8: ratio = 1.013261 (numerator 1.3841e+08, denominator 1.36598e+08) UNITLESS
  rep9: ratio = 0.973852 (numerator 1.3563e+08, denominator 1.39272e+08) UNITLESS
  rep10: ratio = 1.006159 (numerator 1.37016e+08, denominator 1.36178e+08) UNITLESS
  rep11: ratio = 0.984916 (numerator 1.37335e+08, denominator 1.39439e+08) UNITLESS
  rep12: ratio = 1.013827 (numerator 1.38816e+08, denominator 1.36923e+08) UNITLESS
  rep13: ratio = 1.037851 (numerator 1.42699e+08, denominator 1.37495e+08) UNITLESS
  rep14: ratio = 0.996796 (numerator 1.36387e+08, denominator 1.36825e+08) UNITLESS
  rep15: ratio = 0.998081 (numerator 1.36936e+08, denominator 1.37199e+08) UNITLESS
  rep16: ratio = 1.066921 (numerator 1.48135e+08, denominator 1.38843e+08) UNITLESS
  rep17: ratio = 1.000809 (numerator 1.37278e+08, denominator 1.37167e+08) UNITLESS
  rep18: ratio = 1.024020 (numerator 1.41287e+08, denominator 1.37973e+08) UNITLESS
  rep19: ratio = 0.974374 (numerator 1.37221e+08, denominator 1.4083e+08) UNITLESS
  rep20: ratio = 1.001081 (numerator 1.42195e+08, denominator 1.42042e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.995377
  median of the per-rep paired ratios = 1.000277
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.978006, 1.013056]
  reps outside median ±20% of family f0 full_window_ns OFF_control/OFF (window [0.8 x 1.000277, 1.2 x 1.000277] = [0.800222, 1.200332]): none
  median (no reps excluded) = 1.000277

family f0 sample_ns OFF_control/OFF (f0 sample_ns OFF_control/OFF (descriptive; no threshold)):
  rep1: ratio = 0.974503 (numerator 4.71188e+06, denominator 4.83516e+06) UNITLESS
  rep2: ratio = 0.944200 (numerator 3.99183e+06, denominator 4.22774e+06) UNITLESS
  rep3: ratio = 0.963384 (numerator 4.54676e+06, denominator 4.71957e+06) UNITLESS
  rep4: ratio = 1.053107 (numerator 4.73204e+06, denominator 4.49341e+06) UNITLESS
  rep5: ratio = 1.012509 (numerator 4.73786e+06, denominator 4.67932e+06) UNITLESS
  rep6: ratio = 1.052325 (numerator 4.45981e+06, denominator 4.23805e+06) UNITLESS
  rep7: ratio = 1.118803 (numerator 4.59402e+06, denominator 4.10619e+06) UNITLESS
  rep8: ratio = 1.099422 (numerator 4.77848e+06, denominator 4.34635e+06) UNITLESS
  rep9: ratio = 0.697957 (numerator 3.38577e+06, denominator 4.85096e+06) UNITLESS
  rep10: ratio = 0.992406 (numerator 4.62899e+06, denominator 4.66441e+06) UNITLESS
  rep11: ratio = 0.990547 (numerator 4.64769e+06, denominator 4.69204e+06) UNITLESS
  rep12: ratio = 1.059651 (numerator 4.88614e+06, denominator 4.61108e+06) UNITLESS
  rep13: ratio = 0.937394 (numerator 4.46627e+06, denominator 4.76456e+06) UNITLESS
  rep14: ratio = 0.915093 (numerator 4.27521e+06, denominator 4.67188e+06) UNITLESS
  rep15: ratio = 1.117943 (numerator 4.70314e+06, denominator 4.20696e+06) UNITLESS
  rep16: ratio = 1.981949 (numerator 9.09905e+06, denominator 4.59096e+06) UNITLESS
  rep17: ratio = 0.958538 (numerator 4.56825e+06, denominator 4.76586e+06) UNITLESS
  rep18: ratio = 0.982887 (numerator 4.68148e+06, denominator 4.76299e+06) UNITLESS
  rep19: ratio = 1.001903 (numerator 4.44899e+06, denominator 4.44054e+06) UNITLESS
  rep20: ratio = 0.991048 (numerator 4.67002e+06, denominator 4.7122e+06) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.023184
  median of the per-rep paired ratios = 0.991727
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.938381, 1.115651]
  reps outside median ±20% of family f0 sample_ns OFF_control/OFF (window [0.8 x 0.991727, 1.2 x 0.991727] = [0.793382, 1.190073]): rep9 ratio 0.697957, rep16 ratio 1.981949
  median with outliers (20 reps) = 0.991727; median without them (18 reps) = 0.991727 (descriptive sensitivity only, NO threshold)

family f0 free_only_ns OFF_control/OFF (f0 free_only_ns OFF_control/OFF (descriptive; no threshold)):
  rep1: ratio = 0.961590 (numerator 1.37075e+08, denominator 1.4255e+08) UNITLESS
  rep2: ratio = 0.980212 (numerator 1.32007e+08, denominator 1.34672e+08) UNITLESS
  rep3: ratio = 1.006370 (numerator 1.34763e+08, denominator 1.3391e+08) UNITLESS
  rep4: ratio = 0.995444 (numerator 1.33701e+08, denominator 1.34313e+08) UNITLESS
  rep5: ratio = 1.008075 (numerator 1.32903e+08, denominator 1.31838e+08) UNITLESS
  rep6: ratio = 0.872516 (numerator 1.32775e+08, denominator 1.52175e+08) UNITLESS
  rep7: ratio = 0.996064 (numerator 1.32168e+08, denominator 1.3269e+08) UNITLESS
  rep8: ratio = 1.010432 (numerator 1.33628e+08, denominator 1.32248e+08) UNITLESS
  rep9: ratio = 0.983806 (numerator 1.32241e+08, denominator 1.34418e+08) UNITLESS
  rep10: ratio = 1.006653 (numerator 1.32384e+08, denominator 1.31509e+08) UNITLESS
  rep11: ratio = 0.984722 (numerator 1.32684e+08, denominator 1.34743e+08) UNITLESS
  rep12: ratio = 1.012224 (numerator 1.33926e+08, denominator 1.32308e+08) UNITLESS
  rep13: ratio = 1.041457 (numerator 1.3823e+08, denominator 1.32727e+08) UNITLESS
  rep14: ratio = 0.999686 (numerator 1.32108e+08, denominator 1.3215e+08) UNITLESS
  rep15: ratio = 0.994292 (numerator 1.3223e+08, denominator 1.32989e+08) UNITLESS
  rep16: ratio = 1.035623 (numerator 1.39031e+08, denominator 1.34249e+08) UNITLESS
  rep17: ratio = 1.002332 (numerator 1.32706e+08, denominator 1.32397e+08) UNITLESS
  rep18: ratio = 1.025493 (numerator 1.36602e+08, denominator 1.33207e+08) UNITLESS
  rep19: ratio = 0.973480 (numerator 1.32769e+08, denominator 1.36386e+08) UNITLESS
  rep20: ratio = 1.001431 (numerator 1.37522e+08, denominator 1.37326e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.993990
  median of the per-rep paired ratios = 1.000558
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.977251, 1.011015]
  reps outside median ±20% of family f0 free_only_ns OFF_control/OFF (window [0.8 x 1.000558, 1.2 x 1.000558] = [0.800447, 1.200670]): none
  median (no reps excluded) = 1.000558

family f0 full_window_ns ON/OFF (f0 full_window_ns ON/OFF (descriptive; no threshold)):
  rep1: ratio = 0.841053 (numerator 1.23962e+08, denominator 1.47389e+08) UNITLESS
  rep2: ratio = 0.896453 (numerator 1.2452e+08, denominator 1.38903e+08) UNITLESS
  rep3: ratio = 0.896028 (numerator 1.24219e+08, denominator 1.38633e+08) UNITLESS
  rep4: ratio = 0.895630 (numerator 1.24322e+08, denominator 1.38809e+08) UNITLESS
  rep5: ratio = 0.908692 (numerator 1.24055e+08, denominator 1.36521e+08) UNITLESS
  rep6: ratio = 0.813686 (numerator 1.27274e+08, denominator 1.56417e+08) UNITLESS
  rep7: ratio = 0.916417 (numerator 1.25366e+08, denominator 1.368e+08) UNITLESS
  rep8: ratio = 0.914348 (numerator 1.24898e+08, denominator 1.36598e+08) UNITLESS
  rep9: ratio = 0.890960 (numerator 1.24086e+08, denominator 1.39272e+08) UNITLESS
  rep10: ratio = 0.914438 (numerator 1.24526e+08, denominator 1.36178e+08) UNITLESS
  rep11: ratio = 0.892345 (numerator 1.24427e+08, denominator 1.39439e+08) UNITLESS
  rep12: ratio = 0.908816 (numerator 1.24438e+08, denominator 1.36923e+08) UNITLESS
  rep13: ratio = 1.011262 (numerator 1.39044e+08, denominator 1.37495e+08) UNITLESS
  rep14: ratio = 0.893010 (numerator 1.22186e+08, denominator 1.36825e+08) UNITLESS
  rep15: ratio = 0.905602 (numerator 1.24248e+08, denominator 1.37199e+08) UNITLESS
  rep16: ratio = 0.953963 (numerator 1.32452e+08, denominator 1.38843e+08) UNITLESS
  rep17: ratio = 0.921718 (numerator 1.26429e+08, denominator 1.37167e+08) UNITLESS
  rep18: ratio = 0.921998 (numerator 1.27211e+08, denominator 1.37973e+08) UNITLESS
  rep19: ratio = 0.881585 (numerator 1.24153e+08, denominator 1.4083e+08) UNITLESS
  rep20: ratio = 0.874798 (numerator 1.24258e+08, denominator 1.42042e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.901840
  median of the per-rep paired ratios = 0.901028
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.883808, 0.920239]
  reps outside median ±20% of family f0 full_window_ns ON/OFF (window [0.8 x 0.901028, 1.2 x 0.901028] = [0.720822, 1.081233]): none
  median (no reps excluded) = 0.901028

family f0 sample_ns ON/OFF (f0 sample_ns ON/OFF (descriptive; no threshold)):
  rep1: ratio = 1.773217 (numerator 8.57379e+06, denominator 4.83516e+06) UNITLESS
  rep2: ratio = 2.157382 (numerator 9.12084e+06, denominator 4.22774e+06) UNITLESS
  rep3: ratio = 1.972326 (numerator 9.30854e+06, denominator 4.71957e+06) UNITLESS
  rep4: ratio = 2.094047 (numerator 9.40942e+06, denominator 4.49341e+06) UNITLESS
  rep5: ratio = 1.939262 (numerator 9.07444e+06, denominator 4.67932e+06) UNITLESS
  rep6: ratio = 2.176808 (numerator 9.22543e+06, denominator 4.23805e+06) UNITLESS
  rep7: ratio = 2.151497 (numerator 8.83445e+06, denominator 4.10619e+06) UNITLESS
  rep8: ratio = 1.853519 (numerator 8.05604e+06, denominator 4.34635e+06) UNITLESS
  rep9: ratio = 1.921789 (numerator 9.32253e+06, denominator 4.85096e+06) UNITLESS
  rep10: ratio = 2.104351 (numerator 9.81556e+06, denominator 4.66441e+06) UNITLESS
  rep11: ratio = 1.972545 (numerator 9.25527e+06, denominator 4.69204e+06) UNITLESS
  rep12: ratio = 1.999163 (numerator 9.2183e+06, denominator 4.61108e+06) UNITLESS
  rep13: ratio = 1.877803 (numerator 8.9469e+06, denominator 4.76456e+06) UNITLESS
  rep14: ratio = 1.578191 (numerator 7.37312e+06, denominator 4.67188e+06) UNITLESS
  rep15: ratio = 2.114777 (numerator 8.89678e+06, denominator 4.20696e+06) UNITLESS
  rep16: ratio = 2.021107 (numerator 9.27883e+06, denominator 4.59096e+06) UNITLESS
  rep17: ratio = 1.983923 (numerator 9.45509e+06, denominator 4.76586e+06) UNITLESS
  rep18: ratio = 2.055208 (numerator 9.78894e+06, denominator 4.76299e+06) UNITLESS
  rep19: ratio = 1.889908 (numerator 8.39221e+06, denominator 4.44054e+06) UNITLESS
  rep20: ratio = 1.962585 (numerator 9.2481e+06, denominator 4.7122e+06) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.974663
  median of the per-rep paired ratios = 1.978234
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.905408, 2.046436]
  reps outside median ±20% of family f0 sample_ns ON/OFF (window [0.8 x 1.978234, 1.2 x 1.978234] = [1.582587, 2.373881]): rep14 ratio 1.578191
  median with outliers (20 reps) = 1.978234; median without them (19 reps) = 1.983923 (descriptive sensitivity only, NO threshold)

family f0 free_only_ns ON/OFF (f0 free_only_ns ON/OFF (descriptive; no threshold)):
  rep1: ratio = 0.809432 (numerator 1.15384e+08, denominator 1.4255e+08) UNITLESS
  rep2: ratio = 0.856862 (numerator 1.15395e+08, denominator 1.34672e+08) UNITLESS
  rep3: ratio = 0.858092 (numerator 1.14907e+08, denominator 1.3391e+08) UNITLESS
  rep4: ratio = 0.855531 (numerator 1.14909e+08, denominator 1.34313e+08) UNITLESS
  rep5: ratio = 0.872111 (numerator 1.14977e+08, denominator 1.31838e+08) UNITLESS
  rep6: ratio = 0.775721 (numerator 1.18046e+08, denominator 1.52175e+08) UNITLESS
  rep7: ratio = 0.878193 (numerator 1.16528e+08, denominator 1.3269e+08) UNITLESS
  rep8: ratio = 0.883474 (numerator 1.16838e+08, denominator 1.32248e+08) UNITLESS
  rep9: ratio = 0.853754 (numerator 1.1476e+08, denominator 1.34418e+08) UNITLESS
  rep10: ratio = 0.872234 (numerator 1.14707e+08, denominator 1.31509e+08) UNITLESS
  rep11: ratio = 0.854727 (numerator 1.15168e+08, denominator 1.34743e+08) UNITLESS
  rep12: ratio = 0.870809 (numerator 1.15215e+08, denominator 1.32308e+08) UNITLESS
  rep13: ratio = 0.980151 (numerator 1.30093e+08, denominator 1.32727e+08) UNITLESS
  rep14: ratio = 0.868786 (numerator 1.1481e+08, denominator 1.3215e+08) UNITLESS
  rep15: ratio = 0.867347 (numerator 1.15347e+08, denominator 1.32989e+08) UNITLESS
  rep16: ratio = 0.917468 (numerator 1.23169e+08, denominator 1.34249e+08) UNITLESS
  rep17: ratio = 0.883478 (numerator 1.1697e+08, denominator 1.32397e+08) UNITLESS
  rep18: ratio = 0.881476 (numerator 1.17418e+08, denominator 1.33207e+08) UNITLESS
  rep19: ratio = 0.848749 (numerator 1.15757e+08, denominator 1.36386e+08) UNITLESS
  rep20: ratio = 0.837467 (numerator 1.15006e+08, denominator 1.37326e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.865444
  median of the per-rep paired ratios = 0.868066
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.847278, 0.884000]
  reps outside median ±20% of family f0 free_only_ns ON/OFF (window [0.8 x 0.868066, 1.2 x 0.868066] = [0.694453, 1.041680]): none
  median (no reps excluded) = 0.868066

family f1 full_window_ns ON/mi (f1 full_window_ns ON/mi (descriptive; no threshold)):
  rep1: ratio = 1.041132 (numerator 2.13789e+08, denominator 2.05343e+08) UNITLESS
  rep2: ratio = 1.064943 (numerator 2.13938e+08, denominator 2.00892e+08) UNITLESS
  rep3: ratio = 1.045025 (numerator 2.14401e+08, denominator 2.05163e+08) UNITLESS
  rep4: ratio = 1.048203 (numerator 2.14752e+08, denominator 2.04876e+08) UNITLESS
  rep5: ratio = 1.054362 (numerator 2.15354e+08, denominator 2.04251e+08) UNITLESS
  rep6: ratio = 1.048775 (numerator 2.14497e+08, denominator 2.04522e+08) UNITLESS
  rep7: ratio = 1.053894 (numerator 2.15445e+08, denominator 2.04428e+08) UNITLESS
  rep8: ratio = 1.048332 (numerator 2.15015e+08, denominator 2.05102e+08) UNITLESS
  rep9: ratio = 1.046540 (numerator 2.13815e+08, denominator 2.04306e+08) UNITLESS
  rep10: ratio = 1.103634 (numerator 2.27678e+08, denominator 2.06298e+08) UNITLESS
  rep11: ratio = 1.050611 (numerator 2.15228e+08, denominator 2.0486e+08) UNITLESS
  rep12: ratio = 1.051216 (numerator 2.14887e+08, denominator 2.04417e+08) UNITLESS
  rep13: ratio = 1.044528 (numerator 2.14122e+08, denominator 2.04994e+08) UNITLESS
  rep14: ratio = 1.056092 (numerator 2.12798e+08, denominator 2.01496e+08) UNITLESS
  rep15: ratio = 1.048566 (numerator 2.14738e+08, denominator 2.04792e+08) UNITLESS
  rep16: ratio = 1.050661 (numerator 2.15241e+08, denominator 2.04862e+08) UNITLESS
  rep17: ratio = 1.050962 (numerator 2.14954e+08, denominator 2.0453e+08) UNITLESS
  rep18: ratio = 1.044594 (numerator 2.13672e+08, denominator 2.04551e+08) UNITLESS
  rep19: ratio = 1.116414 (numerator 2.28178e+08, denominator 2.04385e+08) UNITLESS
  rep20: ratio = 1.051426 (numerator 2.15536e+08, denominator 2.04994e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.055833
  median of the per-rep paired ratios = 1.050636
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.047040, 1.064700]
  reps outside median ±20% of family f1 full_window_ns ON/mi (window [0.8 x 1.050636, 1.2 x 1.050636] = [0.840509, 1.260763]): none
  median (no reps excluded) = 1.050636

family f1 sample_ns ON/mi (f1 sample_ns ON/mi (descriptive; no threshold)):
  rep1: ratio = 2.055301 (numerator 8.7006e+06, denominator 4.23325e+06) UNITLESS
  rep2: ratio = 2.118147 (numerator 8.89576e+06, denominator 4.19978e+06) UNITLESS
  rep3: ratio = 2.459414 (numerator 9.59867e+06, denominator 3.90283e+06) UNITLESS
  rep4: ratio = 1.994667 (numerator 8.8506e+06, denominator 4.43713e+06) UNITLESS
  rep5: ratio = 2.248395 (numerator 9.14226e+06, denominator 4.06613e+06) UNITLESS
  rep6: ratio = 2.107459 (numerator 9.25158e+06, denominator 4.38992e+06) UNITLESS
  rep7: ratio = 2.206816 (numerator 9.22762e+06, denominator 4.18142e+06) UNITLESS
  rep8: ratio = 2.096020 (numerator 9.10417e+06, denominator 4.34355e+06) UNITLESS
  rep9: ratio = 2.161393 (numerator 8.9434e+06, denominator 4.13779e+06) UNITLESS
  rep10: ratio = 1.979309 (numerator 8.7668e+06, denominator 4.42922e+06) UNITLESS
  rep11: ratio = 2.214295 (numerator 9.08466e+06, denominator 4.10273e+06) UNITLESS
  rep12: ratio = 2.218348 (numerator 9.67968e+06, denominator 4.36347e+06) UNITLESS
  rep13: ratio = 2.117956 (numerator 9.42095e+06, denominator 4.44814e+06) UNITLESS
  rep14: ratio = 2.791593 (numerator 7.83728e+06, denominator 2.80746e+06) UNITLESS
  rep15: ratio = 2.180154 (numerator 9.64576e+06, denominator 4.42435e+06) UNITLESS
  rep16: ratio = 2.129553 (numerator 1.0056e+07, denominator 4.72211e+06) UNITLESS
  rep17: ratio = 2.024121 (numerator 8.87607e+06, denominator 4.38515e+06) UNITLESS
  rep18: ratio = 2.033804 (numerator 8.40714e+06, denominator 4.1337e+06) UNITLESS
  rep19: ratio = 2.106830 (numerator 9.34909e+06, denominator 4.43752e+06) UNITLESS
  rep20: ratio = 2.316974 (numerator 1.01167e+07, denominator 4.36632e+06) UNITLESS
  geomean of the 20 per-rep paired ratios = 2.171321
  median of the per-rep paired ratios = 2.123850
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [2.092730, 2.252863]
  reps outside median ±20% of family f1 sample_ns ON/mi (window [0.8 x 2.123850, 1.2 x 2.123850] = [1.699080, 2.548619]): rep14 ratio 2.791593
  median with outliers (20 reps) = 2.123850; median without them (19 reps) = 2.118147 (descriptive sensitivity only, NO threshold)

family f1 free_only_ns ON/mi (f1 free_only_ns ON/mi (descriptive; no threshold)):
  rep1: ratio = 1.019786 (numerator 2.05085e+08, denominator 2.01106e+08) UNITLESS
  rep2: ratio = 1.042453 (numerator 2.05039e+08, denominator 1.96688e+08) UNITLESS
  rep3: ratio = 1.017601 (numerator 2.04799e+08, denominator 2.01257e+08) UNITLESS
  rep4: ratio = 1.027253 (numerator 2.05897e+08, denominator 2.00435e+08) UNITLESS
  rep5: ratio = 1.030111 (numerator 2.06208e+08, denominator 2.0018e+08) UNITLESS
  rep6: ratio = 1.025553 (numerator 2.05242e+08, denominator 2.00128e+08) UNITLESS
  rep7: ratio = 1.029821 (numerator 2.06214e+08, denominator 2.00242e+08) UNITLESS
  rep8: ratio = 1.025665 (numerator 2.05907e+08, denominator 2.00754e+08) UNITLESS
  rep9: ratio = 1.023495 (numerator 2.04868e+08, denominator 2.00165e+08) UNITLESS
  rep10: ratio = 1.084424 (numerator 2.18907e+08, denominator 2.01865e+08) UNITLESS
  rep11: ratio = 1.026829 (numerator 2.0614e+08, denominator 2.00754e+08) UNITLESS
  rep12: ratio = 1.025760 (numerator 2.05203e+08, denominator 2.0005e+08) UNITLESS
  rep13: ratio = 1.020718 (numerator 2.04696e+08, denominator 2.00542e+08) UNITLESS
  rep14: ratio = 1.031569 (numerator 2.04957e+08, denominator 1.98685e+08) UNITLESS
  rep15: ratio = 1.023581 (numerator 2.05089e+08, denominator 2.00364e+08) UNITLESS
  rep16: ratio = 1.025200 (numerator 2.0518e+08, denominator 2.00137e+08) UNITLESS
  rep17: ratio = 1.029639 (numerator 2.06074e+08, denominator 2.00142e+08) UNITLESS
  rep18: ratio = 1.024193 (numerator 2.05262e+08, denominator 2.00413e+08) UNITLESS
  rep19: ratio = 1.094433 (numerator 2.18824e+08, denominator 1.99943e+08) UNITLESS
  rep20: ratio = 1.023884 (numerator 2.05415e+08, denominator 2.00623e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.032417
  median of the per-rep paired ratios = 1.025713
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.023226, 1.041690]
  reps outside median ±20% of family f1 free_only_ns ON/mi (window [0.8 x 1.025713, 1.2 x 1.025713] = [0.820570, 1.230855]): none
  median (no reps excluded) = 1.025713

family f1 full_window_ns OFF/mi (f1 full_window_ns OFF/mi (descriptive; no threshold)):
  rep1: ratio = 1.127210 (numerator 2.31465e+08, denominator 2.05343e+08) UNITLESS
  rep2: ratio = 1.123577 (numerator 2.25717e+08, denominator 2.00892e+08) UNITLESS
  rep3: ratio = 1.112360 (numerator 2.28216e+08, denominator 2.05163e+08) UNITLESS
  rep4: ratio = 1.111371 (numerator 2.27693e+08, denominator 2.04876e+08) UNITLESS
  rep5: ratio = 1.109261 (numerator 2.26567e+08, denominator 2.04251e+08) UNITLESS
  rep6: ratio = 1.166675 (numerator 2.3861e+08, denominator 2.04522e+08) UNITLESS
  rep7: ratio = 1.101929 (numerator 2.25265e+08, denominator 2.04428e+08) UNITLESS
  rep8: ratio = 1.106476 (numerator 2.2694e+08, denominator 2.05102e+08) UNITLESS
  rep9: ratio = 1.119185 (numerator 2.28656e+08, denominator 2.04306e+08) UNITLESS
  rep10: ratio = 1.095064 (numerator 2.2591e+08, denominator 2.06298e+08) UNITLESS
  rep11: ratio = 1.120436 (numerator 2.29532e+08, denominator 2.0486e+08) UNITLESS
  rep12: ratio = 1.320036 (numerator 2.69838e+08, denominator 2.04417e+08) UNITLESS
  rep13: ratio = 1.104546 (numerator 2.26425e+08, denominator 2.04994e+08) UNITLESS
  rep14: ratio = 1.134423 (numerator 2.28581e+08, denominator 2.01496e+08) UNITLESS
  rep15: ratio = 1.108692 (numerator 2.27051e+08, denominator 2.04792e+08) UNITLESS
  rep16: ratio = 1.102803 (numerator 2.25923e+08, denominator 2.04862e+08) UNITLESS
  rep17: ratio = 1.110263 (numerator 2.27082e+08, denominator 2.0453e+08) UNITLESS
  rep18: ratio = 1.115011 (numerator 2.28076e+08, denominator 2.04551e+08) UNITLESS
  rep19: ratio = 1.116232 (numerator 2.28141e+08, denominator 2.04385e+08) UNITLESS
  rep20: ratio = 1.112295 (numerator 2.28013e+08, denominator 2.04994e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.125000
  median of the per-rep paired ratios = 1.112327
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.104170, 1.146224]
  reps outside median ±20% of family f1 full_window_ns OFF/mi (window [0.8 x 1.112327, 1.2 x 1.112327] = [0.889862, 1.334793]): none
  median (no reps excluded) = 1.112327

family f1 sample_ns OFF/mi (f1 sample_ns OFF/mi (descriptive; no threshold)):
  rep1: ratio = 0.957502 (numerator 4.05334e+06, denominator 4.23325e+06) UNITLESS
  rep2: ratio = 1.018089 (numerator 4.27576e+06, denominator 4.19978e+06) UNITLESS
  rep3: ratio = 1.173594 (numerator 4.58034e+06, denominator 3.90283e+06) UNITLESS
  rep4: ratio = 1.052711 (numerator 4.67102e+06, denominator 4.43713e+06) UNITLESS
  rep5: ratio = 1.093544 (numerator 4.44649e+06, denominator 4.06613e+06) UNITLESS
  rep6: ratio = 1.014099 (numerator 4.45181e+06, denominator 4.38992e+06) UNITLESS
  rep7: ratio = 0.962534 (numerator 4.02476e+06, denominator 4.18142e+06) UNITLESS
  rep8: ratio = 1.062848 (numerator 4.61654e+06, denominator 4.34355e+06) UNITLESS
  rep9: ratio = 1.133925 (numerator 4.69195e+06, denominator 4.13779e+06) UNITLESS
  rep10: ratio = 0.901060 (numerator 3.991e+06, denominator 4.42922e+06) UNITLESS
  rep11: ratio = 1.168812 (numerator 4.79532e+06, denominator 4.10273e+06) UNITLESS
  rep12: ratio = 1.038377 (numerator 4.53092e+06, denominator 4.36347e+06) UNITLESS
  rep13: ratio = 1.059929 (numerator 4.71471e+06, denominator 4.44814e+06) UNITLESS
  rep14: ratio = 1.705099 (numerator 4.78699e+06, denominator 2.80746e+06) UNITLESS
  rep15: ratio = 1.087332 (numerator 4.81073e+06, denominator 4.42435e+06) UNITLESS
  rep16: ratio = 0.795188 (numerator 3.75497e+06, denominator 4.72211e+06) UNITLESS
  rep17: ratio = 1.091980 (numerator 4.78849e+06, denominator 4.38515e+06) UNITLESS
  rep18: ratio = 1.041637 (numerator 4.30581e+06, denominator 4.1337e+06) UNITLESS
  rep19: ratio = 1.018353 (numerator 4.51896e+06, denominator 4.43752e+06) UNITLESS
  rep20: ratio = 1.039019 (numerator 4.53669e+06, denominator 4.36632e+06) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.059657
  median of the per-rep paired ratios = 1.047174
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.991108, 1.132947]
  reps outside median ±20% of family f1 sample_ns OFF/mi (window [0.8 x 1.047174, 1.2 x 1.047174] = [0.837739, 1.256609]): rep14 ratio 1.705099, rep16 ratio 0.795188
  median with outliers (20 reps) = 1.047174; median without them (18 reps) = 1.047174 (descriptive sensitivity only, NO threshold)

family f1 free_only_ns OFF/mi (f1 free_only_ns OFF/mi (descriptive; no threshold)):
  rep1: ratio = 1.130785 (numerator 2.27408e+08, denominator 2.01106e+08) UNITLESS
  rep2: ratio = 1.125831 (numerator 2.21438e+08, denominator 1.96688e+08) UNITLESS
  rep3: ratio = 1.111177 (numerator 2.23632e+08, denominator 2.01257e+08) UNITLESS
  rep4: ratio = 1.112674 (numerator 2.23019e+08, denominator 2.00435e+08) UNITLESS
  rep5: ratio = 1.109586 (numerator 2.22117e+08, denominator 2.0018e+08) UNITLESS
  rep6: ratio = 1.170026 (numerator 2.34155e+08, denominator 2.00128e+08) UNITLESS
  rep7: ratio = 1.104845 (numerator 2.21237e+08, denominator 2.00242e+08) UNITLESS
  rep8: ratio = 1.107425 (numerator 2.22321e+08, denominator 2.00754e+08) UNITLESS
  rep9: ratio = 1.118883 (numerator 2.23961e+08, denominator 2.00165e+08) UNITLESS
  rep10: ratio = 1.099324 (numerator 2.21915e+08, denominator 2.01865e+08) UNITLESS
  rep11: ratio = 1.119446 (numerator 2.24733e+08, denominator 2.00754e+08) UNITLESS
  rep12: ratio = 1.326185 (numerator 2.65303e+08, denominator 2.0005e+08) UNITLESS
  rep13: ratio = 1.105539 (numerator 2.21707e+08, denominator 2.00542e+08) UNITLESS
  rep14: ratio = 1.126361 (numerator 2.23791e+08, denominator 1.98685e+08) UNITLESS
  rep15: ratio = 1.109165 (numerator 2.22237e+08, denominator 2.00364e+08) UNITLESS
  rep16: ratio = 1.110065 (numerator 2.22165e+08, denominator 2.00137e+08) UNITLESS
  rep17: ratio = 1.110667 (numerator 2.2229e+08, denominator 2.00142e+08) UNITLESS
  rep18: ratio = 1.116526 (numerator 2.23767e+08, denominator 2.00413e+08) UNITLESS
  rep19: ratio = 1.118409 (numerator 2.23618e+08, denominator 1.99943e+08) UNITLESS
  rep20: ratio = 1.113891 (numerator 2.23473e+08, denominator 2.00623e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.126417
  median of the per-rep paired ratios = 1.113282
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.105232, 1.148008]
  reps outside median ±20% of family f1 free_only_ns OFF/mi (window [0.8 x 1.113282, 1.2 x 1.113282] = [0.890626, 1.335939]): none
  median (no reps excluded) = 1.113282

family f1 full_window_ns OFF_control/OFF (f1 full_window_ns OFF_control/OFF (descriptive; no threshold)):
  rep1: ratio = 0.982137 (numerator 2.2733e+08, denominator 2.31465e+08) UNITLESS
  rep2: ratio = 1.027188 (numerator 2.31854e+08, denominator 2.25717e+08) UNITLESS
  rep3: ratio = 1.046555 (numerator 2.3884e+08, denominator 2.28216e+08) UNITLESS
  rep4: ratio = 0.994775 (numerator 2.26504e+08, denominator 2.27693e+08) UNITLESS
  rep5: ratio = 1.007780 (numerator 2.2833e+08, denominator 2.26567e+08) UNITLESS
  rep6: ratio = 0.949101 (numerator 2.26465e+08, denominator 2.3861e+08) UNITLESS
  rep7: ratio = 1.021995 (numerator 2.3022e+08, denominator 2.25265e+08) UNITLESS
  rep8: ratio = 0.998634 (numerator 2.2663e+08, denominator 2.2694e+08) UNITLESS
  rep9: ratio = 0.994521 (numerator 2.27403e+08, denominator 2.28656e+08) UNITLESS
  rep10: ratio = 1.009289 (numerator 2.28008e+08, denominator 2.2591e+08) UNITLESS
  rep11: ratio = 0.984742 (numerator 2.2603e+08, denominator 2.29532e+08) UNITLESS
  rep12: ratio = 0.840583 (numerator 2.26821e+08, denominator 2.69838e+08) UNITLESS
  rep13: ratio = 0.996394 (numerator 2.25608e+08, denominator 2.26425e+08) UNITLESS
  rep14: ratio = 0.986268 (numerator 2.25442e+08, denominator 2.28581e+08) UNITLESS
  rep15: ratio = 1.003157 (numerator 2.27768e+08, denominator 2.27051e+08) UNITLESS
  rep16: ratio = 1.005438 (numerator 2.27152e+08, denominator 2.25923e+08) UNITLESS
  rep17: ratio = 0.997678 (numerator 2.26555e+08, denominator 2.27082e+08) UNITLESS
  rep18: ratio = 0.992978 (numerator 2.26475e+08, denominator 2.28076e+08) UNITLESS
  rep19: ratio = 1.004944 (numerator 2.29269e+08, denominator 2.28141e+08) UNITLESS
  rep20: ratio = 0.993515 (numerator 2.26535e+08, denominator 2.28013e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.991034
  median of the per-rep paired ratios = 0.997036
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.971143, 1.011333]
  reps outside median ±20% of family f1 full_window_ns OFF_control/OFF (window [0.8 x 0.997036, 1.2 x 0.997036] = [0.797629, 1.196443]): none
  median (no reps excluded) = 0.997036

family f1 sample_ns OFF_control/OFF (f1 sample_ns OFF_control/OFF (descriptive; no threshold)):
  rep1: ratio = 1.183516 (numerator 4.7972e+06, denominator 4.05334e+06) UNITLESS
  rep2: ratio = 1.101749 (numerator 4.71081e+06, denominator 4.27576e+06) UNITLESS
  rep3: ratio = 0.993156 (numerator 4.54899e+06, denominator 4.58034e+06) UNITLESS
  rep4: ratio = 0.976422 (numerator 4.56089e+06, denominator 4.67102e+06) UNITLESS
  rep5: ratio = 1.066969 (numerator 4.74427e+06, denominator 4.44649e+06) UNITLESS
  rep6: ratio = 1.043305 (numerator 4.6446e+06, denominator 4.45181e+06) UNITLESS
  rep7: ratio = 1.149705 (numerator 4.62728e+06, denominator 4.02476e+06) UNITLESS
  rep8: ratio = 0.980914 (numerator 4.52843e+06, denominator 4.61654e+06) UNITLESS
  rep9: ratio = 0.996017 (numerator 4.67326e+06, denominator 4.69195e+06) UNITLESS
  rep10: ratio = 1.243584 (numerator 4.96314e+06, denominator 3.991e+06) UNITLESS
  rep11: ratio = 0.960031 (numerator 4.60366e+06, denominator 4.79532e+06) UNITLESS
  rep12: ratio = 0.998240 (numerator 4.52295e+06, denominator 4.53092e+06) UNITLESS
  rep13: ratio = 0.994889 (numerator 4.69061e+06, denominator 4.71471e+06) UNITLESS
  rep14: ratio = 0.929633 (numerator 4.45015e+06, denominator 4.78699e+06) UNITLESS
  rep15: ratio = 1.025914 (numerator 4.9354e+06, denominator 4.81073e+06) UNITLESS
  rep16: ratio = 1.280829 (numerator 4.80947e+06, denominator 3.75497e+06) UNITLESS
  rep17: ratio = 0.974780 (numerator 4.66772e+06, denominator 4.78849e+06) UNITLESS
  rep18: ratio = 1.058362 (numerator 4.55711e+06, denominator 4.30581e+06) UNITLESS
  rep19: ratio = 0.970678 (numerator 4.38645e+06, denominator 4.51896e+06) UNITLESS
  rep20: ratio = 1.027404 (numerator 4.66102e+06, denominator 4.53669e+06) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.043782
  median of the per-rep paired ratios = 1.012077
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.001343, 1.088021]
  reps outside median ±20% of family f1 sample_ns OFF_control/OFF (window [0.8 x 1.012077, 1.2 x 1.012077] = [0.809661, 1.214492]): rep10 ratio 1.243584, rep16 ratio 1.280829
  median with outliers (20 reps) = 1.012077; median without them (18 reps) = 0.997128 (descriptive sensitivity only, NO threshold)

family f1 free_only_ns OFF_control/OFF (f1 free_only_ns OFF_control/OFF (descriptive; no threshold)):
  rep1: ratio = 0.978549 (numerator 2.2253e+08, denominator 2.27408e+08) UNITLESS
  rep2: ratio = 1.025750 (numerator 2.2714e+08, denominator 2.21438e+08) UNITLESS
  rep3: ratio = 1.047651 (numerator 2.34288e+08, denominator 2.23632e+08) UNITLESS
  rep4: ratio = 0.995158 (numerator 2.21939e+08, denominator 2.23019e+08) UNITLESS
  rep5: ratio = 1.006595 (numerator 2.23582e+08, denominator 2.22117e+08) UNITLESS
  rep6: ratio = 0.947309 (numerator 2.21817e+08, denominator 2.34155e+08) UNITLESS
  rep7: ratio = 1.019674 (numerator 2.25589e+08, denominator 2.21237e+08) UNITLESS
  rep8: ratio = 0.998999 (numerator 2.22098e+08, denominator 2.22321e+08) UNITLESS
  rep9: ratio = 0.994492 (numerator 2.22727e+08, denominator 2.23961e+08) UNITLESS
  rep10: ratio = 1.005074 (numerator 2.23041e+08, denominator 2.21915e+08) UNITLESS
  rep11: ratio = 0.985273 (numerator 2.21423e+08, denominator 2.24733e+08) UNITLESS
  rep12: ratio = 0.837890 (numerator 2.22295e+08, denominator 2.65303e+08) UNITLESS
  rep13: ratio = 0.996425 (numerator 2.20914e+08, denominator 2.21707e+08) UNITLESS
  rep14: ratio = 0.987481 (numerator 2.20989e+08, denominator 2.23791e+08) UNITLESS
  rep15: ratio = 1.002664 (numerator 2.22829e+08, denominator 2.22237e+08) UNITLESS
  rep16: ratio = 1.000783 (numerator 2.22339e+08, denominator 2.22165e+08) UNITLESS
  rep17: ratio = 0.998173 (numerator 2.21884e+08, denominator 2.2229e+08) UNITLESS
  rep18: ratio = 0.991723 (numerator 2.21914e+08, denominator 2.23767e+08) UNITLESS
  rep19: ratio = 1.005636 (numerator 2.24879e+08, denominator 2.23618e+08) UNITLESS
  rep20: ratio = 0.992829 (numerator 2.2187e+08, denominator 2.23473e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.990037
  median of the per-rep paired ratios = 0.997299
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.969922, 1.010569]
  reps outside median ±20% of family f1 free_only_ns OFF_control/OFF (window [0.8 x 0.997299, 1.2 x 0.997299] = [0.797839, 1.196759]): none
  median (no reps excluded) = 0.997299

family f1 full_window_ns ON/OFF (f1 full_window_ns ON/OFF (descriptive; no threshold)):
  rep1: ratio = 0.923636 (numerator 2.13789e+08, denominator 2.31465e+08) UNITLESS
  rep2: ratio = 0.947814 (numerator 2.13938e+08, denominator 2.25717e+08) UNITLESS
  rep3: ratio = 0.939467 (numerator 2.14401e+08, denominator 2.28216e+08) UNITLESS
  rep4: ratio = 0.943162 (numerator 2.14752e+08, denominator 2.27693e+08) UNITLESS
  rep5: ratio = 0.950508 (numerator 2.15354e+08, denominator 2.26567e+08) UNITLESS
  rep6: ratio = 0.898944 (numerator 2.14497e+08, denominator 2.3861e+08) UNITLESS
  rep7: ratio = 0.956408 (numerator 2.15445e+08, denominator 2.25265e+08) UNITLESS
  rep8: ratio = 0.947451 (numerator 2.15015e+08, denominator 2.2694e+08) UNITLESS
  rep9: ratio = 0.935091 (numerator 2.13815e+08, denominator 2.28656e+08) UNITLESS
  rep10: ratio = 1.007826 (numerator 2.27678e+08, denominator 2.2591e+08) UNITLESS
  rep11: ratio = 0.937681 (numerator 2.15228e+08, denominator 2.29532e+08) UNITLESS
  rep12: ratio = 0.796354 (numerator 2.14887e+08, denominator 2.69838e+08) UNITLESS
  rep13: ratio = 0.945663 (numerator 2.14122e+08, denominator 2.26425e+08) UNITLESS
  rep14: ratio = 0.930951 (numerator 2.12798e+08, denominator 2.28581e+08) UNITLESS
  rep15: ratio = 0.945768 (numerator 2.14738e+08, denominator 2.27051e+08) UNITLESS
  rep16: ratio = 0.952718 (numerator 2.15241e+08, denominator 2.25923e+08) UNITLESS
  rep17: ratio = 0.946589 (numerator 2.14954e+08, denominator 2.27082e+08) UNITLESS
  rep18: ratio = 0.936847 (numerator 2.13672e+08, denominator 2.28076e+08) UNITLESS
  rep19: ratio = 1.000163 (numerator 2.28178e+08, denominator 2.28141e+08) UNITLESS
  rep20: ratio = 0.945276 (numerator 2.15536e+08, denominator 2.28013e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.938518
  median of the per-rep paired ratios = 0.945470
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.918704, 0.958760]
  reps outside median ±20% of family f1 full_window_ns ON/OFF (window [0.8 x 0.945470, 1.2 x 0.945470] = [0.756376, 1.134564]): none
  median (no reps excluded) = 0.945470

family f1 sample_ns ON/OFF (f1 sample_ns ON/OFF (descriptive; no threshold)):
  rep1: ratio = 2.146524 (numerator 8.7006e+06, denominator 4.05334e+06) UNITLESS
  rep2: ratio = 2.080511 (numerator 8.89576e+06, denominator 4.27576e+06) UNITLESS
  rep3: ratio = 2.095625 (numerator 9.59867e+06, denominator 4.58034e+06) UNITLESS
  rep4: ratio = 1.894791 (numerator 8.8506e+06, denominator 4.67102e+06) UNITLESS
  rep5: ratio = 2.056064 (numerator 9.14226e+06, denominator 4.44649e+06) UNITLESS
  rep6: ratio = 2.078160 (numerator 9.25158e+06, denominator 4.45181e+06) UNITLESS
  rep7: ratio = 2.292714 (numerator 9.22762e+06, denominator 4.02476e+06) UNITLESS
  rep8: ratio = 1.972079 (numerator 9.10417e+06, denominator 4.61654e+06) UNITLESS
  rep9: ratio = 1.906117 (numerator 8.9434e+06, denominator 4.69195e+06) UNITLESS
  rep10: ratio = 2.196644 (numerator 8.7668e+06, denominator 3.991e+06) UNITLESS
  rep11: ratio = 1.894484 (numerator 9.08466e+06, denominator 4.79532e+06) UNITLESS
  rep12: ratio = 2.136361 (numerator 9.67968e+06, denominator 4.53092e+06) UNITLESS
  rep13: ratio = 1.998205 (numerator 9.42095e+06, denominator 4.71471e+06) UNITLESS
  rep14: ratio = 1.637203 (numerator 7.83728e+06, denominator 4.78699e+06) UNITLESS
  rep15: ratio = 2.005049 (numerator 9.64576e+06, denominator 4.81073e+06) UNITLESS
  rep16: ratio = 2.678048 (numerator 1.0056e+07, denominator 3.75497e+06) UNITLESS
  rep17: ratio = 1.853626 (numerator 8.87607e+06, denominator 4.78849e+06) UNITLESS
  rep18: ratio = 1.952508 (numerator 8.40714e+06, denominator 4.30581e+06) UNITLESS
  rep19: ratio = 2.068861 (numerator 9.34909e+06, denominator 4.51896e+06) UNITLESS
  rep20: ratio = 2.229962 (numerator 1.01167e+07, denominator 4.53669e+06) UNITLESS
  geomean of the 20 per-rep paired ratios = 2.049079
  median of the per-rep paired ratios = 2.062462
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.956838, 2.145668]
  reps outside median ±20% of family f1 sample_ns ON/OFF (window [0.8 x 2.062462, 1.2 x 2.062462] = [1.649970, 2.474955]): rep14 ratio 1.637203, rep16 ratio 2.678048
  median with outliers (20 reps) = 2.062462; median without them (18 reps) = 2.062462 (descriptive sensitivity only, NO threshold)

family f1 free_only_ns ON/OFF (f1 free_only_ns ON/OFF (descriptive; no threshold)):
  rep1: ratio = 0.901839 (numerator 2.05085e+08, denominator 2.27408e+08) UNITLESS
  rep2: ratio = 0.925941 (numerator 2.05039e+08, denominator 2.21438e+08) UNITLESS
  rep3: ratio = 0.915787 (numerator 2.04799e+08, denominator 2.23632e+08) UNITLESS
  rep4: ratio = 0.923229 (numerator 2.05897e+08, denominator 2.23019e+08) UNITLESS
  rep5: ratio = 0.928374 (numerator 2.06208e+08, denominator 2.22117e+08) UNITLESS
  rep6: ratio = 0.876521 (numerator 2.05242e+08, denominator 2.34155e+08) UNITLESS
  rep7: ratio = 0.932096 (numerator 2.06214e+08, denominator 2.21237e+08) UNITLESS
  rep8: ratio = 0.926171 (numerator 2.05907e+08, denominator 2.22321e+08) UNITLESS
  rep9: ratio = 0.914747 (numerator 2.04868e+08, denominator 2.23961e+08) UNITLESS
  rep10: ratio = 0.986446 (numerator 2.18907e+08, denominator 2.21915e+08) UNITLESS
  rep11: ratio = 0.917266 (numerator 2.0614e+08, denominator 2.24733e+08) UNITLESS
  rep12: ratio = 0.773467 (numerator 2.05203e+08, denominator 2.65303e+08) UNITLESS
  rep13: ratio = 0.923276 (numerator 2.04696e+08, denominator 2.21707e+08) UNITLESS
  rep14: ratio = 0.915843 (numerator 2.04957e+08, denominator 2.23791e+08) UNITLESS
  rep15: ratio = 0.922839 (numerator 2.05089e+08, denominator 2.22237e+08) UNITLESS
  rep16: ratio = 0.923550 (numerator 2.0518e+08, denominator 2.22165e+08) UNITLESS
  rep17: ratio = 0.927046 (numerator 2.06074e+08, denominator 2.2229e+08) UNITLESS
  rep18: ratio = 0.917303 (numerator 2.05262e+08, denominator 2.23767e+08) UNITLESS
  rep19: ratio = 0.978562 (numerator 2.18824e+08, denominator 2.23618e+08) UNITLESS
  rep20: ratio = 0.919196 (numerator 2.05415e+08, denominator 2.23473e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 0.916549
  median of the per-rep paired ratios = 0.923034
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.896656, 0.936884]
  reps outside median ±20% of family f1 free_only_ns ON/OFF (window [0.8 x 0.923034, 1.2 x 0.923034] = [0.738427, 1.107640]): none
  median (no reps excluded) = 0.923034

### Per-arm window-split medians (ns; median over the 20 reps per label, computed from the reducer-returned raw records; descriptive, NO threshold)

- f0_sefer_off sample_ns: median 4668147.5 ns
- f0_sefer_off free_only_ns: median 133558337.0 ns
- f0_sefer_off full_window_ns: median 138303250.0 ns
- f0_sefer_off_control sample_ns: median 4638340.0 ns
- f0_sefer_off_control free_only_ns: median 132838909.0 ns
- f0_sefer_off_control full_window_ns: median 137489509.0 ns
- f0_sefer_on sample_ns: median 9221865.5 ns
- f0_sefer_on free_only_ns: median 115365947.5 ns
- f0_sefer_on full_window_ns: median 124432590.5 ns
- f0_mi sample_ns: median 4390749.0 ns
- f0_mi free_only_ns: median 91123796.0 ns
- f0_mi full_window_ns: median 95526754.0 ns
- f1_sefer_off sample_ns: median 4533808.0 ns
- f1_sefer_off free_only_ns: median 223245759.5 ns
- f1_sefer_off full_window_ns: median 227853296.5 ns
- f1_sefer_off_control sample_ns: median 4652808.5 ns
- f1_sefer_off_control free_only_ns: median 222316974.0 ns
- f1_sefer_off_control full_window_ns: median 226986468.0 ns
- f1_sefer_on sample_ns: median 9123218.5 ns
- f1_sefer_on free_only_ns: median 205251858.0 ns
- f1_sefer_on full_window_ns: median 214819177.0 ns
- f1_mi sample_ns: median 4353510.0 ns
- f1_mi free_only_ns: median 200303104.0 ns
- f1_mi full_window_ns: median 204671296.5 ns

### F1/F0 paired equivalent-work costs (same seed per rep; descriptive, NO threshold)


family F1/F0 replay sefer_on (F1/F0 paired replay_ns, armed sefer_on only):
  rep1: ratio = 1.004473 (numerator 7.94651e+07, denominator 7.91113e+07) UNITLESS
  rep2: ratio = 0.999785 (numerator 7.81059e+07, denominator 7.81227e+07) UNITLESS
  rep3: ratio = 1.011075 (numerator 7.923e+07, denominator 7.83621e+07) UNITLESS
  rep4: ratio = 0.974596 (numerator 7.85362e+07, denominator 8.05834e+07) UNITLESS
  rep5: ratio = 1.007394 (numerator 7.98064e+07, denominator 7.92207e+07) UNITLESS
  rep6: ratio = 0.998848 (numerator 7.90259e+07, denominator 7.91171e+07) UNITLESS
  rep7: ratio = 1.005033 (numerator 7.79048e+07, denominator 7.75147e+07) UNITLESS
  rep8: ratio = 1.024889 (numerator 7.86147e+07, denominator 7.67055e+07) UNITLESS
  rep9: ratio = 0.978570 (numerator 7.81645e+07, denominator 7.98763e+07) UNITLESS
  rep10: ratio = 1.002510 (numerator 7.90017e+07, denominator 7.88038e+07) UNITLESS
  rep11: ratio = 0.970782 (numerator 7.83255e+07, denominator 8.06829e+07) UNITLESS
  rep12: ratio = 1.011453 (numerator 7.95619e+07, denominator 7.8661e+07) UNITLESS
  rep13: ratio = 1.002766 (numerator 7.81559e+07, denominator 7.79403e+07) UNITLESS
  rep14: ratio = 1.004172 (numerator 7.61746e+07, denominator 7.58581e+07) UNITLESS
  rep15: ratio = 1.035271 (numerator 8.03268e+07, denominator 7.75901e+07) UNITLESS
  rep16: ratio = 1.048205 (numerator 8.21637e+07, denominator 7.83851e+07) UNITLESS
  rep17: ratio = 0.958970 (numerator 7.92578e+07, denominator 8.26489e+07) UNITLESS
  rep18: ratio = 0.943305 (numerator 7.7177e+07, denominator 8.18155e+07) UNITLESS
  rep19: ratio = 1.005941 (numerator 8.00299e+07, denominator 7.95573e+07) UNITLESS
  rep20: ratio = 1.029840 (numerator 8.10993e+07, denominator 7.87494e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.000583
  median of the per-rep paired ratios = 1.004322
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [0.988658, 1.012653]
  reps outside median ±20% of family F1/F0 replay sefer_on (window [0.8 x 1.004322, 1.2 x 1.004322] = [0.803458, 1.205187]): none
  median (no reps excluded) = 1.004322

family F1/F0 sefer_off (F1/F0 paired free_window_ns, sefer_off (same seed per rep)):
  rep1: ratio = 1.570439 (numerator 2.31465e+08, denominator 1.47389e+08) UNITLESS
  rep2: ratio = 1.624999 (numerator 2.25717e+08, denominator 1.38903e+08) UNITLESS
  rep3: ratio = 1.646182 (numerator 2.28216e+08, denominator 1.38633e+08) UNITLESS
  rep4: ratio = 1.640331 (numerator 2.27693e+08, denominator 1.38809e+08) UNITLESS
  rep5: ratio = 1.659581 (numerator 2.26567e+08, denominator 1.36521e+08) UNITLESS
  rep6: ratio = 1.525479 (numerator 2.3861e+08, denominator 1.56417e+08) UNITLESS
  rep7: ratio = 1.646673 (numerator 2.25265e+08, denominator 1.368e+08) UNITLESS
  rep8: ratio = 1.661369 (numerator 2.2694e+08, denominator 1.36598e+08) UNITLESS
  rep9: ratio = 1.641799 (numerator 2.28656e+08, denominator 1.39272e+08) UNITLESS
  rep10: ratio = 1.658936 (numerator 2.2591e+08, denominator 1.36178e+08) UNITLESS
  rep11: ratio = 1.646117 (numerator 2.29532e+08, denominator 1.39439e+08) UNITLESS
  rep12: ratio = 1.970731 (numerator 2.69838e+08, denominator 1.36923e+08) UNITLESS
  rep13: ratio = 1.646785 (numerator 2.26425e+08, denominator 1.37495e+08) UNITLESS
  rep14: ratio = 1.670610 (numerator 2.28581e+08, denominator 1.36825e+08) UNITLESS
  rep15: ratio = 1.654898 (numerator 2.27051e+08, denominator 1.37199e+08) UNITLESS
  rep16: ratio = 1.627178 (numerator 2.25923e+08, denominator 1.38843e+08) UNITLESS
  rep17: ratio = 1.655524 (numerator 2.27082e+08, denominator 1.37167e+08) UNITLESS
  rep18: ratio = 1.653046 (numerator 2.28076e+08, denominator 1.37973e+08) UNITLESS
  rep19: ratio = 1.619976 (numerator 2.28141e+08, denominator 1.4083e+08) UNITLESS
  rep20: ratio = 1.605254 (numerator 2.28013e+08, denominator 1.42042e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.649489
  median of the per-rep paired ratios = 1.646427
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.613575, 1.686203]
  reps outside median ±20% of family F1/F0 sefer_off (window [0.8 x 1.646427, 1.2 x 1.646427] = [1.317142, 1.975713]): none
  median (no reps excluded) = 1.646427

family F1/F0 sefer_off_control (F1/F0 paired free_window_ns, sefer_off_control (same seed per rep)):
  rep1: ratio = 1.603290 (numerator 2.2733e+08, denominator 1.4179e+08) UNITLESS
  rep2: ratio = 1.704774 (numerator 2.31854e+08, denominator 1.36003e+08) UNITLESS
  rep3: ratio = 1.714410 (numerator 2.3884e+08, denominator 1.39313e+08) UNITLESS
  rep4: ratio = 1.636156 (numerator 2.26504e+08, denominator 1.38436e+08) UNITLESS
  rep5: ratio = 1.658849 (numerator 2.2833e+08, denominator 1.37644e+08) UNITLESS
  rep6: ratio = 1.650158 (numerator 2.26465e+08, denominator 1.37239e+08) UNITLESS
  rep7: ratio = 1.683320 (numerator 2.3022e+08, denominator 1.36765e+08) UNITLESS
  rep8: ratio = 1.637386 (numerator 2.2663e+08, denominator 1.3841e+08) UNITLESS
  rep9: ratio = 1.676644 (numerator 2.27403e+08, denominator 1.3563e+08) UNITLESS
  rep10: ratio = 1.664096 (numerator 2.28008e+08, denominator 1.37016e+08) UNITLESS
  rep11: ratio = 1.645825 (numerator 2.2603e+08, denominator 1.37335e+08) UNITLESS
  rep12: ratio = 1.633972 (numerator 2.26821e+08, denominator 1.38816e+08) UNITLESS
  rep13: ratio = 1.581004 (numerator 2.25608e+08, denominator 1.42699e+08) UNITLESS
  rep14: ratio = 1.652966 (numerator 2.25442e+08, denominator 1.36387e+08) UNITLESS
  rep15: ratio = 1.663315 (numerator 2.27768e+08, denominator 1.36936e+08) UNITLESS
  rep16: ratio = 1.533409 (numerator 2.27152e+08, denominator 1.48135e+08) UNITLESS
  rep17: ratio = 1.650345 (numerator 2.26555e+08, denominator 1.37278e+08) UNITLESS
  rep18: ratio = 1.602936 (numerator 2.26475e+08, denominator 1.41287e+08) UNITLESS
  rep19: ratio = 1.670802 (numerator 2.29269e+08, denominator 1.37221e+08) UNITLESS
  rep20: ratio = 1.593123 (numerator 2.26535e+08, denominator 1.42195e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.642293
  median of the per-rep paired ratios = 1.650252
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.622010, 1.662829]
  reps outside median ±20% of family F1/F0 sefer_off_control (window [0.8 x 1.650252, 1.2 x 1.650252] = [1.320201, 1.980302]): none
  median (no reps excluded) = 1.650252

family F1/F0 sefer_on (F1/F0 paired free_window_ns, sefer_on (same seed per rep)):
  rep1: ratio = 1.724642 (numerator 2.13789e+08, denominator 1.23962e+08) UNITLESS
  rep2: ratio = 1.718101 (numerator 2.13938e+08, denominator 1.2452e+08) UNITLESS
  rep3: ratio = 1.725989 (numerator 2.14401e+08, denominator 1.24219e+08) UNITLESS
  rep4: ratio = 1.727385 (numerator 2.14752e+08, denominator 1.24322e+08) UNITLESS
  rep5: ratio = 1.735952 (numerator 2.15354e+08, denominator 1.24055e+08) UNITLESS
  rep6: ratio = 1.685317 (numerator 2.14497e+08, denominator 1.27274e+08) UNITLESS
  rep7: ratio = 1.718532 (numerator 2.15445e+08, denominator 1.25366e+08) UNITLESS
  rep8: ratio = 1.721518 (numerator 2.15015e+08, denominator 1.24898e+08) UNITLESS
  rep9: ratio = 1.723121 (numerator 2.13815e+08, denominator 1.24086e+08) UNITLESS
  rep10: ratio = 1.828356 (numerator 2.27678e+08, denominator 1.24526e+08) UNITLESS
  rep11: ratio = 1.729748 (numerator 2.15228e+08, denominator 1.24427e+08) UNITLESS
  rep12: ratio = 1.726861 (numerator 2.14887e+08, denominator 1.24438e+08) UNITLESS
  rep13: ratio = 1.539960 (numerator 2.14122e+08, denominator 1.39044e+08) UNITLESS
  rep14: ratio = 1.741589 (numerator 2.12798e+08, denominator 1.22186e+08) UNITLESS
  rep15: ratio = 1.728299 (numerator 2.14738e+08, denominator 1.24248e+08) UNITLESS
  rep16: ratio = 1.625053 (numerator 2.15241e+08, denominator 1.32452e+08) UNITLESS
  rep17: ratio = 1.700194 (numerator 2.14954e+08, denominator 1.26429e+08) UNITLESS
  rep18: ratio = 1.679669 (numerator 2.13672e+08, denominator 1.27211e+08) UNITLESS
  rep19: ratio = 1.837873 (numerator 2.28178e+08, denominator 1.24153e+08) UNITLESS
  rep20: ratio = 1.734582 (numerator 2.15536e+08, denominator 1.24258e+08) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.716575
  median of the per-rep paired ratios = 1.725315
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.687659, 1.745986]
  reps outside median ±20% of family F1/F0 sefer_on (window [0.8 x 1.725315, 1.2 x 1.725315] = [1.380252, 2.070378]): none
  median (no reps excluded) = 1.725315

family F1/F0 mi (F1/F0 paired free_window_ns, mi (same seed per rep)):
  rep1: ratio = 2.125374 (numerator 2.05343e+08, denominator 9.6615e+07) UNITLESS
  rep2: ratio = 2.078339 (numerator 2.00892e+08, denominator 9.66596e+07) UNITLESS
  rep3: ratio = 2.172551 (numerator 2.05163e+08, denominator 9.44344e+07) UNITLESS
  rep4: ratio = 2.102843 (numerator 2.04876e+08, denominator 9.74281e+07) UNITLESS
  rep5: ratio = 2.088595 (numerator 2.04251e+08, denominator 9.77933e+07) UNITLESS
  rep6: ratio = 2.097121 (numerator 2.04522e+08, denominator 9.7525e+07) UNITLESS
  rep7: ratio = 2.166232 (numerator 2.04428e+08, denominator 9.43702e+07) UNITLESS
  rep8: ratio = 2.166581 (numerator 2.05102e+08, denominator 9.46662e+07) UNITLESS
  rep9: ratio = 2.091088 (numerator 2.04306e+08, denominator 9.77032e+07) UNITLESS
  rep10: ratio = 2.191216 (numerator 2.06298e+08, denominator 9.41479e+07) UNITLESS
  rep11: ratio = 2.173265 (numerator 2.0486e+08, denominator 9.42637e+07) UNITLESS
  rep12: ratio = 2.162634 (numerator 2.04417e+08, denominator 9.45223e+07) UNITLESS
  rep13: ratio = 2.184156 (numerator 2.04994e+08, denominator 9.38548e+07) UNITLESS
  rep14: ratio = 2.165297 (numerator 2.01496e+08, denominator 9.30568e+07) UNITLESS
  rep15: ratio = 2.164673 (numerator 2.04792e+08, denominator 9.46064e+07) UNITLESS
  rep16: ratio = 2.025003 (numerator 2.04862e+08, denominator 1.01166e+08) UNITLESS
  rep17: ratio = 2.056033 (numerator 2.0453e+08, denominator 9.94781e+07) UNITLESS
  rep18: ratio = 2.122173 (numerator 2.04551e+08, denominator 9.63873e+07) UNITLESS
  rep19: ratio = 2.050774 (numerator 2.04385e+08, denominator 9.96622e+07) UNITLESS
  rep20: ratio = 2.166250 (numerator 2.04994e+08, denominator 9.46306e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 2.126938
  median of the per-rep paired ratios = 2.144004
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [2.103334, 2.150807]
  reps outside median ±20% of family F1/F0 mi (window [0.8 x 2.144004, 1.2 x 2.144004] = [1.715203, 2.572805]): none
  median (no reps excluded) = 2.144004

### Raw per-rep replay_ns (armed sefer_on only; ns, taken after the timer, outside the decision; sourced directly from the reducer-returned raw records res['win'][series]['sefer_on'][rep]['replay_ns']; descriptive, NO threshold)

- f0 sefer_on replay_ns (20 reps, ns): [79111290, 78122745, 78362127, 80583366, 79220651, 79117081, 77514741, 76705539, 79876258, 78803849, 80682864, 78661024, 77940307, 75858140, 77590131, 78385091, 82648896, 81815498, 79557289, 78749412]
- f1 sefer_on replay_ns (20 reps, ns): [79465135, 78105933, 79230008, 78536193, 79806373, 79025912, 77904842, 78614697, 78164474, 79001677, 78325492, 79561934, 78155892, 76174632, 80326786, 82163661, 79257831, 77176993, 80029937, 81099333]

### Callgrind OFF/ON (diag build, scale 0.125, fold OFF; Ir = instruction count, NEVER time; INFORMATIONAL only)

- cg rep1: OFF 297797695 Ir / ON 265528974 Ir = 1.121526 (UNITLESS Ir/Ir, NOT time)
- cg rep2: OFF 297797695 Ir / ON 265528974 Ir = 1.121526 (UNITLESS Ir/Ir, NOT time)
- median OFF/ON window-Ir ratio = 1.121526 (2 deterministic-capable reps; INFORMATIONAL only)

### Corrected RSS (peak_rss BYTES, deltas MiB; corrected_ON = raw ON peak_rss - flush_ablation.buffer_bytes, must be POSITIVE; RISK iff max/min > 1.10 AND |OFF - corrected| > 64 MiB, direction-agnostic; F0 feeds the decision, F1 descriptive)

- f0 (decision-relevant (corrected)):
  rep1: OFF 1434411008 bytes, raw ON 1702850560 bytes, corrected ON 1434398720 bytes; corrected max/min = 1.000009, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep2: OFF 1434308608 bytes, raw ON 1702830080 bytes, corrected ON 1434378240 bytes; corrected max/min = 1.000049, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  rep3: OFF 1434386432 bytes, raw ON 1702768640 bytes, corrected ON 1434316800 bytes; corrected max/min = 1.000049, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep4: OFF 1434288128 bytes, raw ON 1702584320 bytes, corrected ON 1434132480 bytes; corrected max/min = 1.000109, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep5: OFF 1434488832 bytes, raw ON 1702834176 bytes, corrected ON 1434382336 bytes; corrected max/min = 1.000074, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep6: OFF 1434402816 bytes, raw ON 1702817792 bytes, corrected ON 1434365952 bytes; corrected max/min = 1.000026, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep7: OFF 1434431488 bytes, raw ON 1702866944 bytes, corrected ON 1434415104 bytes; corrected max/min = 1.000011, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep8: OFF 1434304512 bytes, raw ON 1702846464 bytes, corrected ON 1434394624 bytes; corrected max/min = 1.000063, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  rep9: OFF 1434402816 bytes, raw ON 1702817792 bytes, corrected ON 1434365952 bytes; corrected max/min = 1.000026, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep10: OFF 1434435584 bytes, raw ON 1702817792 bytes, corrected ON 1434365952 bytes; corrected max/min = 1.000049, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep11: OFF 1434382336 bytes, raw ON 1702825984 bytes, corrected ON 1434374144 bytes; corrected max/min = 1.000006, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep12: OFF 1434341376 bytes, raw ON 1702727680 bytes, corrected ON 1434275840 bytes; corrected max/min = 1.000046, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep13: OFF 1434402816 bytes, raw ON 1702821888 bytes, corrected ON 1434370048 bytes; corrected max/min = 1.000023, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep14: OFF 1434390528 bytes, raw ON 1702875136 bytes, corrected ON 1434423296 bytes; corrected max/min = 1.000023, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep15: OFF 1434427392 bytes, raw ON 1702866944 bytes, corrected ON 1434415104 bytes; corrected max/min = 1.000009, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep16: OFF 1434406912 bytes, raw ON 1702780928 bytes, corrected ON 1434329088 bytes; corrected max/min = 1.000054, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep17: OFF 1434394624 bytes, raw ON 1702789120 bytes, corrected ON 1434337280 bytes; corrected max/min = 1.000040, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep18: OFF 1434382336 bytes, raw ON 1702694912 bytes, corrected ON 1434243072 bytes; corrected max/min = 1.000097, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep19: OFF 1434439680 bytes, raw ON 1702862848 bytes, corrected ON 1434411008 bytes; corrected max/min = 1.000020, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep20: OFF 1434382336 bytes, raw ON 1702838272 bytes, corrected ON 1434386432 bytes; corrected max/min = 1.000003, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  f0: reps tripping BOTH corrected-rule halves = 0/20
- f1 (descriptive):
  rep1: OFF 1434361856 bytes, raw ON 1702817792 bytes, corrected ON 1434365952 bytes; corrected max/min = 1.000003, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep2: OFF 1434398720 bytes, raw ON 1702760448 bytes, corrected ON 1434308608 bytes; corrected max/min = 1.000063, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep3: OFF 1434320896 bytes, raw ON 1702809600 bytes, corrected ON 1434357760 bytes; corrected max/min = 1.000026, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep4: OFF 1434390528 bytes, raw ON 1702912000 bytes, corrected ON 1434460160 bytes; corrected max/min = 1.000049, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  rep5: OFF 1434398720 bytes, raw ON 1702768640 bytes, corrected ON 1434316800 bytes; corrected max/min = 1.000057, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep6: OFF 1434357760 bytes, raw ON 1702789120 bytes, corrected ON 1434337280 bytes; corrected max/min = 1.000014, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep7: OFF 1434386432 bytes, raw ON 1702875136 bytes, corrected ON 1434423296 bytes; corrected max/min = 1.000026, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep8: OFF 1434394624 bytes, raw ON 1702735872 bytes, corrected ON 1434284032 bytes; corrected max/min = 1.000077, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep9: OFF 1434419200 bytes, raw ON 1702895616 bytes, corrected ON 1434443776 bytes; corrected max/min = 1.000017, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep10: OFF 1434312704 bytes, raw ON 1702866944 bytes, corrected ON 1434415104 bytes; corrected max/min = 1.000071, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  rep11: OFF 1434423296 bytes, raw ON 1702858752 bytes, corrected ON 1434406912 bytes; corrected max/min = 1.000011, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep12: OFF 1434480640 bytes, raw ON 1702830080 bytes, corrected ON 1434378240 bytes; corrected max/min = 1.000071, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep13: OFF 1434382336 bytes, raw ON 1702858752 bytes, corrected ON 1434406912 bytes; corrected max/min = 1.000017, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep14: OFF 1434398720 bytes, raw ON 1702813696 bytes, corrected ON 1434361856 bytes; corrected max/min = 1.000026, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  rep15: OFF 1434320896 bytes, raw ON 1702871040 bytes, corrected ON 1434419200 bytes; corrected max/min = 1.000069, |OFF-ON corrected| = 0.1 MiB -> ok (direction ON>OFF)
  rep16: OFF 1434406912 bytes, raw ON 1702744064 bytes, corrected ON 1434292224 bytes; corrected max/min = 1.000080, |OFF-ON corrected| = 0.1 MiB -> ok (direction OFF>ON)
  rep17: OFF 1434427392 bytes, raw ON 1702715392 bytes, corrected ON 1434263552 bytes; corrected max/min = 1.000114, |OFF-ON corrected| = 0.2 MiB -> ok (direction OFF>ON)
  rep18: OFF 1434402816 bytes, raw ON 1702875136 bytes, corrected ON 1434423296 bytes; corrected max/min = 1.000014, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep19: OFF 1434398720 bytes, raw ON 1702854656 bytes, corrected ON 1434402816 bytes; corrected max/min = 1.000003, |OFF-ON corrected| = 0.0 MiB -> ok (direction ON>OFF)
  rep20: OFF 1434394624 bytes, raw ON 1702838272 bytes, corrected ON 1434386432 bytes; corrected max/min = 1.000006, |OFF-ON corrected| = 0.0 MiB -> ok (direction OFF>ON)
  f1: reps tripping BOTH corrected-rule halves = 0/20

### Route-change accounting (F0+F1; per rep; reported, never rejected)

- f0 rep1: route unchanged
- f0 rep2: route unchanged
- f0 rep3: route unchanged
- f0 rep4: route unchanged
- f0 rep5: route unchanged
- f0 rep6: route unchanged
- f0 rep7: route unchanged
- f0 rep8: route unchanged
- f0 rep9: route unchanged
- f0 rep10: route unchanged
- f0 rep11: route unchanged
- f0 rep12: route unchanged
- f0 rep13: route unchanged
- f0 rep14: route unchanged
- f0 rep15: route unchanged
- f0 rep16: route unchanged
- f0 rep17: route unchanged
- f0 rep18: route unchanged
- f0 rep19: route unchanged
- f0 rep20: route unchanged
- f1 rep1: route unchanged
- f1 rep2: route unchanged
- f1 rep3: route unchanged
- f1 rep4: route unchanged
- f1 rep5: route unchanged
- f1 rep6: route unchanged
- f1 rep7: route unchanged
- f1 rep8: route unchanged
- f1 rep9: route unchanged
- f1 rep10: route unchanged
- f1 rep11: route unchanged
- f1 rep12: route unchanged
- f1 rep13: route unchanged
- f1 rep14: route unchanged
- f1 rep15: route unchanged
- f1 rep16: route unchanged
- f1 rep17: route unchanged
- f1 rep18: route unchanged
- f1 rep19: route unchanged
- f1 rep20: route unchanged

### Clean full-scenario comparator (ns_per_op = ns per operation; judged SEPARATELY by the owner; NO threshold)


family clean sefer/mi (full scenario) (clean sefer / mi full-scenario ns_per_op):
  rep1: ratio = 1.269995 (numerator 11.83, denominator 9.315) UNITLESS
  rep2: ratio = 1.309242 (numerator 11.956, denominator 9.132) UNITLESS
  rep3: ratio = 1.263705 (numerator 11.664, denominator 9.23) UNITLESS
  rep4: ratio = 1.264086 (numerator 11.756, denominator 9.3) UNITLESS
  rep5: ratio = 1.226085 (numerator 11.497, denominator 9.377) UNITLESS
  rep6: ratio = 1.244074 (numerator 11.861, denominator 9.534) UNITLESS
  rep7: ratio = 1.269550 (numerator 11.916, denominator 9.386) UNITLESS
  rep8: ratio = 1.258389 (numerator 11.513, denominator 9.149) UNITLESS
  rep9: ratio = 1.266366 (numerator 11.529, denominator 9.104) UNITLESS
  rep10: ratio = 1.700261 (numerator 15.622, denominator 9.188) UNITLESS
  rep11: ratio = 1.251732 (numerator 11.745, denominator 9.383) UNITLESS
  rep12: ratio = 1.260404 (numerator 11.539, denominator 9.155) UNITLESS
  rep13: ratio = 1.295331 (numerator 12.373, denominator 9.552) UNITLESS
  rep14: ratio = 1.291680 (numerator 11.877, denominator 9.195) UNITLESS
  rep15: ratio = 1.258578 (numerator 11.701, denominator 9.297) UNITLESS
  rep16: ratio = 1.233904 (numerator 11.595, denominator 9.397) UNITLESS
  rep17: ratio = 1.256315 (numerator 11.538, denominator 9.184) UNITLESS
  rep18: ratio = 1.236779 (numerator 11.413, denominator 9.228) UNITLESS
  rep19: ratio = 1.267812 (numerator 11.513, denominator 9.081) UNITLESS
  rep20: ratio = 1.238999 (numerator 11.488, denominator 9.272) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.280028
  median of the per-rep paired ratios = 1.262055
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.239474, 1.321908]
  reps outside median ±20% of family clean sefer/mi (full scenario) (window [0.8 x 1.262055, 1.2 x 1.262055] = [1.009644, 1.514466]): rep10 ratio 1.700261
  median with outliers (20 reps) = 1.262055; median without them (19 reps) = 1.260404 (descriptive sensitivity only, NO threshold)

### P427 reference job grow64 (archive run 49086600434, slot commit 45437eb28ba98c43814e63bedd14bbbdeae88877)

- archive run id: 49086600434; slot commit: 45437eb28ba98c43814e63bedd14bbbdeae88877; base head (base_pr514_head): e72f79005f5f7f7ca8409bbee4e406082d6d00fd

### P427 preregistered decision (ON/mi whole-window free_window_ns, emitted by the imported reducer _print_decision — verbatim; measured under ASYMMETRIC diagnostics, verdict NOT confirmed as robust)

```
  preregistered rule vs parity reference 1.1:
  lower bound minus reference, relative to reference = 98.9005% (numerator 1.08791, denominator 1.1)
  upper bound minus reference, relative to reference = 129.3110% (numerator 1.42242, denominator 1.1)
  verdict: UNKNOWN: routes/RSS materially changed (20/20 reps trip the dual RSS rule; 0/20 reps have OFF/ON route divergence); the measurements are kept, not discarded
```


family ON/mi (sefer_on / mi whole-window ns (P427 metric; asymmetric diagnostics)):
  rep1: ratio = 2.654777 (numerator 2.5339e+08, denominator 9.54469e+07) UNITLESS
  rep2: ratio = 3.913708 (numerator 3.75528e+08, denominator 9.59519e+07) UNITLESS
  rep3: ratio = 2.131100 (numerator 2.13605e+08, denominator 1.00232e+08) UNITLESS
  rep4: ratio = 2.209518 (numerator 2.12501e+08, denominator 9.61753e+07) UNITLESS
  rep5: ratio = 2.226491 (numerator 2.11898e+08, denominator 9.51713e+07) UNITLESS
  rep6: ratio = 2.202105 (numerator 2.12217e+08, denominator 9.63702e+07) UNITLESS
  rep7: ratio = 2.233468 (numerator 2.1232e+08, denominator 9.50627e+07) UNITLESS
  rep8: ratio = 2.147634 (numerator 2.12179e+08, denominator 9.87965e+07) UNITLESS
  rep9: ratio = 2.217644 (numerator 2.12838e+08, denominator 9.5975e+07) UNITLESS
  rep10: ratio = 2.232500 (numerator 2.13045e+08, denominator 9.5429e+07) UNITLESS
  rep11: ratio = 2.705636 (numerator 2.5842e+08, denominator 9.55117e+07) UNITLESS
  rep12: ratio = 2.222160 (numerator 2.12434e+08, denominator 9.55979e+07) UNITLESS
  rep13: ratio = 2.183123 (numerator 2.12579e+08, denominator 9.73739e+07) UNITLESS
  rep14: ratio = 2.213742 (numerator 2.14003e+08, denominator 9.66703e+07) UNITLESS
  rep15: ratio = 2.217141 (numerator 2.12284e+08, denominator 9.57468e+07) UNITLESS
  rep16: ratio = 2.211596 (numerator 2.12008e+08, denominator 9.58618e+07) UNITLESS
  rep17: ratio = 3.075348 (numerator 3.02381e+08, denominator 9.83243e+07) UNITLESS
  rep18: ratio = 2.156200 (numerator 2.1267e+08, denominator 9.86318e+07) UNITLESS
  rep19: ratio = 2.212261 (numerator 2.12406e+08, denominator 9.60131e+07) UNITLESS
  rep20: ratio = 2.201366 (numerator 2.12447e+08, denominator 9.6507e+07) UNITLESS
  geomean of the 20 per-rep paired ratios = 2.349217
  median of the per-rep paired ratios = 2.215441
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [2.187905, 2.522421]
  reps outside median ±20% of family ON/mi (window [0.8 x 2.215441, 1.2 x 2.215441] = [1.772353, 2.658530]): rep2 ratio 3.913708, rep11 ratio 2.705636, rep17 ratio 3.075348
  median with outliers (20 reps) = 2.215441; median without them (17 reps) = 2.212261 (descriptive sensitivity only, NO threshold)

family clean sefer/mi (full scenario) (P427 clean sefer / mi ns_per_op (no diagnostic; directly comparable in KIND to the P428 clean family but a different run)):
  rep1: ratio = 0.884067 (numerator 11.591, denominator 13.111) UNITLESS
  rep2: ratio = 1.239922 (numerator 11.504, denominator 9.278) UNITLESS
  rep3: ratio = 1.275370 (numerator 11.625, denominator 9.115) UNITLESS
  rep4: ratio = 1.252890 (numerator 11.38, denominator 9.083) UNITLESS
  rep5: ratio = 1.116209 (numerator 11.555, denominator 10.352) UNITLESS
  rep6: ratio = 1.254297 (numerator 11.458, denominator 9.135) UNITLESS
  rep7: ratio = 1.253888 (numerator 11.448, denominator 9.13) UNITLESS
  rep8: ratio = 1.260007 (numerator 11.364, denominator 9.019) UNITLESS
  rep9: ratio = 1.243593 (numerator 11.354, denominator 9.13) UNITLESS
  rep10: ratio = 1.267969 (numerator 11.555, denominator 9.113) UNITLESS
  rep11: ratio = 1.134470 (numerator 11.516, denominator 10.151) UNITLESS
  rep12: ratio = 1.246135 (numerator 11.447, denominator 9.186) UNITLESS
  rep13: ratio = 1.235765 (numerator 11.72, denominator 9.484) UNITLESS
  rep14: ratio = 1.204466 (numerator 11.434, denominator 9.493) UNITLESS
  rep15: ratio = 1.236606 (numerator 11.425, denominator 9.239) UNITLESS
  rep16: ratio = 1.285856 (numerator 11.691, denominator 9.092) UNITLESS
  rep17: ratio = 1.264267 (numerator 11.764, denominator 9.305) UNITLESS
  rep18: ratio = 1.257556 (numerator 11.484, denominator 9.132) UNITLESS
  rep19: ratio = 1.234018 (numerator 11.833, denominator 9.589) UNITLESS
  rep20: ratio = 1.207258 (numerator 11.51, denominator 9.534) UNITLESS
  geomean of the 20 per-rep paired ratios = 1.214087
  median of the per-rep paired ratios = 1.244864
  two-sided Student t 95% CI on the log ratios, df=19, tcrit(0.975,19)=2.093024: [1.167991, 1.262001]
  reps outside median ±20% of family clean sefer/mi (full scenario) (window [0.8 x 1.244864, 1.2 x 1.244864] = [0.995891, 1.493837]): rep1 ratio 0.884067
  median with outliers (20 reps) = 1.244864; median without them (19 reps) = 1.246135 (descriptive sensitivity only, NO threshold)
- P427 Callgrind OFF/ON window-Ir ratios (2 reps): 1.092972, 1.092972 (median 1.092972; Ir = instruction count, NOT time)
- P427 route-changed reps: 0/20; P427 corrected-RSS risk reps: 20/20
- P428-vs-P427 symmetry note: the P428 F0 ON/mi decision metric (free_only_ns, symmetric fold) and the P427 ON/mi metric (whole free_window_ns, asymmetric diagnostics) are DIFFERENT metrics under DIFFERENT validity conditions; this digest reports both verbatim and draws NO cross-protocol conclusion.

### P428-vs-P427 comparison of key families (reducer-derived ONLY; the two columns come from different protocols — P428: symmetric free-order fold, decision metric window_split.free_only_ns; P427: asymmetric free-path diagnostics, whole-window free_window_ns — so ratio/CI rows are NOT directly comparable and NO cross-protocol inference is drawn)

| key family | P428 (this archive) | P427 (committed archive) | note |
|---|---|---|---|
| ON/mi ratio geomean [95% CI] | 1.270910 [1.249241, 1.292956] | 2.349217 [2.187905, 2.522421] | METRIC/SYMMETRY DIFFER: P428 = paired window_split.free_only_ns under SYMMETRIC fold; P427 = paired whole-window free_window_ns under ASYMMETRIC diagnostics |
| clean sefer/mi ns_per_op geomean [95% CI] | 1.280028 [1.239474, 1.321908] | 1.214087 [1.167991, 1.262001] | same metric KIND (clean ns_per_op), DIFFERENT runs/commits; not pooled |
| Callgrind OFF/ON window-Ir median (2 reps) | 1.121526 | 1.092972 | Ir = instruction count, NEVER time; both diag builds, fold OFF |
| route-changed reps / corrected-RSS risk reps | 0/20 / 0/20 | 0/20 / 20/20 | P428 counts are F0; P427 counts are its single series |

<!-- END GENERATED P428 RESULTS -->












