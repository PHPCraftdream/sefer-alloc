# P601 Dense No-Prefault Levers: Results

## Scope and provenance

Measurement-only report for the single P601 slot. Runtime code, defaults, APIs, and shipped behavior are unchanged; every result here is a **RESULT UNDER FLAG**, evaluated only for the opt-in arms of `docs/perf/P601_DENSE_NO_PREFAULT_DESIGN.md` (preregistration), and no default change is authorized or recommended. No allocator data was altered or executed locally; the archived judge binaries were not run.

**Allocator layer under test:** observed — `g1_wild_judge` calls the arm's `SeferAlloc` methods directly through `examples/g1_wild_judge/dispatch.rs`; it is **not** installed as a process `#[global_allocator]`. Every P601 conclusion therefore applies to this judge's G1 whole-scenario direct `SeferAlloc` call path only, not to a universal global-allocator path. In particular no `System` allocator arm participates in P601, so nothing here constrains `System` behavior.

Slot identity: GitHub Actions run `49927553310`, slot commit `282e3548a51ab8a5bad74477743bdf15a14c1248`, source tree `4c181174f49f7b577781b9c7032018908bea0f28` (origin/main at the slot), measured 2026-12-17. One historical note only: the first P601 dispatch, run `49908764115` (slot commit `6d30e7c54a4d460f97be2a068d2b431b17aca582`), failed in the reducer with `missing thp_config` because the judge list omitted two arms; the omission was fixed in PR 575 and that run's data is **not** used as mechanism evidence for any arm in this report. One job and one host per scenario; records are never pooled across hosts. Per scenario, 20 clean repeats and 5 separate diagnostic repeats of the eight preregistered arms (`sefer`, `sefer_control`, `sefer_thp2`, `sefer_cache2g`, `sefer_thp2_cache2g`, `sefer_thp2_cache2g_prefix`, `sefer_stack_b`, `mi`) in the ABBA order, which the reducer validates against the preregistered rotation. Only clean `ns_per_op` supplies timing; diagnostic wall time is never used.

Hosts, read from the archived per-scenario host records: **each scenario ran on a different host/CPU class, so cross-scenario numbers are NOT directly comparable** — every scenario comparison below is within one scenario and one host only:

| Scenario | CPU | Host name | Provider |
|---|---|---|---|
| large_dense | AMD EPYC 7763 64-Core Processor | runnervm5g69j | Azure |
| large | Intel(R) Xeon(R) 6975P-C | ip-10-0-143-152 | AWS |
| wild | Intel(R) Xeon(R) 6975P-C | ip-10-0-134-154 | AWS (a different VM from `large`) |
| phase | AMD EPYC 9V45 96-Core Processor | runnervm5g69j | Azure |

The digest's reducer cross-check passed for all four scenarios (see the GENERATED reducer_crosscheck block): every control/verdict/memory/additivity line is identical to the archived `reducer.txt`.

Raw artifacts and reproduction: `docs/perf/p601/results/manifest.json` plus four gzip archives `docs/perf/p601/results/p601-{large_dense,large,wild,phase}.tar.gz` (no binaries; per the policy of never storing or running measurement binaries). Digest: `docs/perf/p601/p601_results_digest.py` (`python -B -I`, stdlib only); its default mode verifies the archives against the manifest and writes `docs/perf/P601_DENSE_NO_PREFAULT_RESULTS_summary.csv` (32 rows: scenario, arm, host_cpu, sefer_median_ns, arm_median_ns, ratio, interval_lo, interval_hi, verdict, memory_delta_bytes, memory_verdict, control_status). Every table below is reproduced verbatim from the digest's GENERATED output; no table is hand-written.

## What was measured

The preregistered round 2 without prefault: whether the already-existing opt-in levers — the 2 MiB THP threshold (`sefer_thp2`), the explicit 2 GiB Large-cache budget/headroom (`sefer_cache2g`), their combination (`sefer_thp2_cache2g`), and the used-prefix preference (`sefer_thp2_cache2g_prefix`) — help `large_dense` without prefault, with `sefer_stack_b` retained unchanged as the P600 bridge arm and `mi` as the reference. Guards: `large`, `wild`, `phase`. Statistics: paired log-ratio geometric mean, two-sided 95% Student-t interval, n=20 clean pairs, df=19; the memory dual rule and the control window are as preregistered (both restated inside the GENERATED blocks below).

## Preregistered outcomes (exact tables in the GENERATED blocks)

- **Control (`sefer_control`/`sefer` interval inside [0.98, 1.02]):** PASS on `large_dense` (CI [0.987156, 0.999201]), `large` (CI [0.992601, 1.003850]), and `wild` (CI [0.994361, 1.007107]). `phase` (CI [0.978665, 1.061167]) falls outside the window — the lower bound is below 0.98 — so **all `phase` timing verdicts are UNKNOWN** per preregistration; its memory results remain valid (the dual rule does not depend on the timing control).
- **Dense primary (`large_dense`, timing valid, host AMD EPYC 7763):** all five P601 opt-in arms meet the `>=5% win` criterion against `sefer` (numerator arm, denominator `sefer`, 20/20 clean pairs, upper CI ≤ 0.95): thp2 0.840339 [0.830791, 0.849997], cache2g 0.883814 [0.871027, 0.896789], thp2_cache2g 0.749627 [0.739706, 0.759682], thp2_cache2g_prefix 0.744857 [0.732481, 0.757443], stack_b 0.738311 [0.726858, 0.749945]. **No arm reaches parity with `mi`.** The digest emits no arm-vs-`mi` parity verdict rows for P601; the reference row gives `mi`/`sefer` = 0.315212 [0.308597, 0.321968], and dividing each arm's emitted arm/`sefer` interval by it (the product invariant, arm/`mi` = (arm/`sefer`) ÷ (`mi`/`sefer`)) puts every arm's `mi`-parity upper bound between 2.43 (stack_b: 0.749945/0.308597 = 2.430) and 2.91 (cache2g: 0.896789/0.308597 = 2.906) — all far above the 1.10 parity bound. Context only, no conclusion drawn: P600 measured its stacks' `mi`-parity uppers at 1.39–1.50 on a different host (Xeon 8573C), so the size of the dense `sefer`-vs-`mi` gap is host-dependent and the P600 and P601 figures must not be pooled or compared causally.
- **Guards (`large`, `wild`):** `sefer_cache2g` on `large` is **within guard** (CI [0.863562, 0.911627], upper ≤ 1.00); every other arm/scenario guard cell on `large` and `wild` has upper CI > 1.00 and the preregistered wording is exactly **"price, remains flag"** — a cost statement, not a failure verdict. All `phase` cells are UNKNOWN (control).
- **Memory (dual rule, breach iff arm/`mi` median peak-RSS ratio > 1.10 AND delta > 64 MiB):** exactly one breach anywhere: `large` × `sefer_stack_b`, ratio 1.262713 (1,691,164,672 / 1,339,310,080 bytes), delta +351,854,592 bytes = +335.554688 MiB — both parts of the rule hold. No breach in `large_dense`, `wild`, or `phase`, and in particular **no memory breach on any non-prefault arm in any scenario** (the P600 `large` memory breaches all involved prefault-bearing stacks; P601 drops prefault and the breach survives only on the bridge arm `sefer_stack_b`, which still carries it).
- **Activation oracles (diagnostic records, never timing):** cache retention is ACTIVE for all 5 diagnostic reps of every cache2g-bearing arm in every scenario; positive THP advice is present for every THP arm in `large_dense`/`large`/`wild` and is exactly 0 in `phase`; prefault counters on the bridge arm show eligible == accepted with 0 refusals where the P429 diagnostic is active (`large_dense`, `large`); prefix hits > 0 with deviations ≤ hits where active; and the prefault/prefix knobs are verified OFF (quiet-zero counters) on every non-stack, non-prefix P601 arm by the reducer validators.
- **Additivity (`log(sefer_thp2_cache2g) − log(sefer_thp2) − log(sefer_cache2g) + log(sefer)`):** the `large_dense` mean log contrast is +0.0092790052 with CI [−0.000176652059, +0.0187346625], which spans 0 — the dense data are consistent with additive combination of thp2 and cache2g (the CI's lower bound is marginally below zero, so at most a negligible non-additivity is excluded only weakly; no cause is asserted). `large` shows a small positive contrast (+0.0160907834, CI [+0.00503370674, +0.02714786], wholly above 0 — mildly super-additive on that host); `wild` and `phase` CIs span 0. The prefix arm is reported descriptively and is never folded into the contrast.

## Coverage and limits (what is NOT proven)

- **Different hosts per scenario:** `large_dense`, `large`, `wild`, and `phase` each ran on its own host/CPU class (two AMD, two Intel, two clouds). No cross-scenario comparison is valid; nothing here characterizes how any arm behaves across hosts, and the host-dependence of the dense `sefer`-vs-`mi` gap is NOT characterized (P600's 1.39–1.50× stack-vs-`mi` uppers on Xeon 8573C versus P601's derived 2.43–2.91 uppers on EPYC 7763 differ, but host and configuration are confounded between runs).
- **Within-run intervals only:** every interval is a within-run, within-host status; no cause is proved, no root cause is attributed.
- **`phase` is UNKNOWN:** its control interval left [0.98, 1.02], so no `phase` timing conclusion exists; only its memory rows and activation oracles are interpretable.
- **No `mi` parity:** no P601 arm reaches the preregistered dense parity bound (upper ≤ 1.10) with `mi`; item 162 of `docs/perf/OPEN_ITEMS.md` stays OPEN.
- **`System` allocator not participating:** the judge is a direct-call entrypoint, not `#[global_allocator]`; nothing is measured or claimed for `System`.
- Covered: clean full-round `ns_per_op`, clean integer-byte peak RSS, the preregistered criteria, the additivity contrast, and the per-arm activation oracles above, all from archived raw JSONL validated by the strict reducer. Not covered: causality, physical page residency (retention is accounting), default-path behavior (all results exist only under flags), kernel THP support and runner variance remain risks.

## Bottom line (owner rule of 2026-12-16: "win in one parameter and loss in another → ship under a user-facing flag"; strictly data-driven, no default change)

- **`sefer_cache2g` qualifies cleanly as a user profile:** it wins ≥5% on dense (`large_dense` 0.883814 [0.871027, 0.896789]) **without a price on the sparse `large` guard** — within guard there ([0.863562, 0.911627]) — and with no memory dual-rule breach anywhere (on `large` its peak RSS is far below `mi`: ratio 0.419468, delta −777,512,960 bytes; on `wild` its interval [0.985178, 1.001552] is the closest-to-neutral of the arms, and the verdict remains the preregistered "price, remains flag" because the upper bound exceeds 1.00 by 0.001552). 
- **Adding thp2 (`sefer_thp2_cache2g`) buys more dense time** — 0.749627 [0.739706, 0.759682] on `large_dense`, about 13 percentage points better than cache2g alone — **and costs guard time**: "price, remains flag" on `large` (1.105780 [1.075399, 1.137018]) and `wild` (1.028119 [1.018625, 1.037702]), with no memory breach in any scenario (largest `large` delta −602 MiB, still below `mi`). Under the owner rule this stack is a user-facing flag, not a default.
- **`sefer_stack_b`** wins dense most among P601 arms (0.738311) but is the single memory breach (`large`, ratio 1.262713, +335.554688 MiB) — exactly the win-one/lose-another shape the owner rule assigns to a user flag.
- No default or runtime change follows from any of this; all arms remain opt-in flags.

## Do not repeat / revisit trigger

Need not be re-tested (absent a structural change to the relevant allocator path): the P601 no-prefault arm set on these four scenario shapes under the same preregistered criteria — the dense win of cache2g, thp2, thp2_cache2g, and thp2_cache2g_prefix, the guard prices of the thp2-bearing arms on `large`/`wild`, and the single `large`/`sefer_stack_b` memory breach are all established within-run results. The failed first dispatch `49908764115` contributes nothing and must not be re-reduced as mechanism evidence.

Reopen conditions:
- Re-run `phase` on another host if its `sefer_control`/`sefer` interval again leaves [0.98, 1.02] — until a control-valid `phase` run exists, its timing verdicts stay UNKNOWN.
- Re-run `large_dense` on an Intel-class host to separate host from configuration: the dense arm ordering and the size of the `sefer`-vs-`mi` gap are currently observed on one AMD host only (P600's differing stack-vs-`mi` figures came from a different host), so host dependence of both the win sizes and the parity gap is unresolved.
- Any change to the THP, Large-cache, or prefix lever implementation, or to the judge's dense workload, voids these results for the changed arm.
- If an owner decision requires cross-host generalization of any arm, that measurement must be a new preregistered slot with per-host pairing; nothing in P601 authorizes pooling.

## History note

Run `49908764115` (slot commit `6d30e7c54a4d460f97be2a068d2b431b17aca582`) failed in the reducer with `missing thp_config` because the judge list omitted two arms; fixed in PR 575. Its collected data is NOT used as mechanism evidence for any arm in this report; all numbers above come exclusively from run `49927553310`.

## Evidence pointers

- Report (this file): `docs/perf/P601_DENSE_NO_PREFAULT_RESULTS.md`; generated CSV `docs/perf/P601_DENSE_NO_PREFAULT_RESULTS_summary.csv`; digest `docs/perf/p601/p601_results_digest.py`.
- Archives + manifest: `docs/perf/p601/results/p601-large_dense.tar.gz`, `docs/perf/p601/results/p601-large.tar.gz`, `docs/perf/p601/results/p601-wild.tar.gz`, `docs/perf/p601/results/p601-phase.tar.gz`, `docs/perf/p601/results/manifest.json`.
- Design/preregistration: `docs/perf/P601_DENSE_NO_PREFAULT_DESIGN.md`; slot `docs/perf/p601/p601_slot.yml`; reducer/digest tools `docs/perf/p601/p601_slot_tools.py`.
- PRs: 573 (P601 design + slot preparation, task #481) and 575 (judge-list fix for the failed first dispatch).

<!-- GENERATED:P601-DIGEST:identity BEGIN -->
### Run and slot identity

- run `49927553310`, slot commit `282e3548a51ab8a5bad74477743bdf15a14c1248`, source tree `4c181174f49f7b577781b9c7032018908bea0f28 (origin/main)`, tree object `f77d4f927242b772bff029fa9d10e365cc307d7750a0e4c30bc8bd7f04465c72`, runner `ubuntu-latest`, cargo_lock sha256 `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`.
- Reducer `docs/perf/p601/p601_slot_tools.py` sha256 `38622d3fdbd241a8f6aac17d9d8c9068bc7c3b45c16934989f243f1d257e6e0a`; digest sha256 `4be02ffa7233fdaea548ea3b2a708983d329f6ecaafe11f38f83c71814599614`.
- All numbers below come only from the four archives in `docs/perf/p601/results/`; clean `ns_per_op` only (n=20), diagnostic wall time never used; paired log-ratio geometric mean with two-sided 95% Student-t interval, n=20, df=19, tcrit_975(19)=2.093024 (same construction as the reducer).
<!-- GENERATED:P601-DIGEST:identity END -->

<!-- GENERATED:P601-DIGEST:time BEGIN -->
### Paired time ratios vs sefer (geomean ratio = geomean(arm ns_per_op) / geomean(sefer ns_per_op), exactly, since the paired log-ratio mean equals the log-ratio of geometric means)


#### large_dense (host cpu: AMD EPYC 7763 64-Core Processor; control CI=[0.987156,0.999201] in [0.98,1.02]: PASS)

| Arm | Arm median ns | Sefer median ns | Geomean ratio | Interval 95% | Verdict |
|---|---:|---:|---:|---|---|
| sefer | 52007.224 | 52007.224 | ratio = 1.000000 (geomean_ns_per_op(sefer) / geomean_ns_per_op(sefer) = 50597.580 / 50597.580) | [1.000000, 1.000000] | baseline |
| sefer_control | 51616.305 | 52007.224 | ratio = 0.993160 (geomean_ns_per_op(sefer_control) / geomean_ns_per_op(sefer) = 50251.516 / 50597.580) | [0.987156, 0.999201] | PASS |
| sefer_thp2 | 43976.409 | 52007.224 | ratio = 0.840339 (geomean_ns_per_op(sefer_thp2) / geomean_ns_per_op(sefer) = 42519.125 / 50597.580) | [0.830791, 0.849997] | win >=5% |
| sefer_cache2g | 44851.297 | 52007.224 | ratio = 0.883814 (geomean_ns_per_op(sefer_cache2g) / geomean_ns_per_op(sefer) = 44718.874 / 50597.580) | [0.871027, 0.896789] | win >=5% |
| sefer_thp2_cache2g | 38155.321 | 52007.224 | ratio = 0.749627 (geomean_ns_per_op(sefer_thp2_cache2g) / geomean_ns_per_op(sefer) = 37929.337 / 50597.580) | [0.739706, 0.759682] | win >=5% |
| sefer_thp2_cache2g_prefix | 37279.332 | 52007.224 | ratio = 0.744857 (geomean_ns_per_op(sefer_thp2_cache2g_prefix) / geomean_ns_per_op(sefer) = 37687.973 / 50597.580) | [0.732481, 0.757443] | win >=5% |
| sefer_stack_b | 37424.552 | 52007.224 | ratio = 0.738311 (geomean_ns_per_op(sefer_stack_b) / geomean_ns_per_op(sefer) = 37356.751 / 50597.580) | [0.726858, 0.749945] | win >=5% |
| mi | 15751.549 | 52007.224 | ratio = 0.315212 (geomean_ns_per_op(mi) / geomean_ns_per_op(sefer) = 15948.953 / 50597.580) | [0.308597, 0.321968] | reference |

#### large (host cpu: Intel(R) Xeon(R) 6975P-C; control CI=[0.992601,1.003850] in [0.98,1.02]: PASS)

| Arm | Arm median ns | Sefer median ns | Geomean ratio | Interval 95% | Verdict |
|---|---:|---:|---:|---|---|
| sefer | 6763.294 | 6763.294 | ratio = 1.000000 (geomean_ns_per_op(sefer) / geomean_ns_per_op(sefer) = 6590.798 / 6590.798) | [1.000000, 1.000000] | baseline |
| sefer_control | 6721.358 | 6763.294 | ratio = 0.998210 (geomean_ns_per_op(sefer_control) / geomean_ns_per_op(sefer) = 6579.000 / 6590.798) | [0.992601, 1.003850] | PASS |
| sefer_thp2 | 7973.137 | 6763.294 | ratio = 1.226380 (geomean_ns_per_op(sefer_thp2) / geomean_ns_per_op(sefer) = 8082.826 / 6590.798) | [1.208975, 1.244036] | price, remains flag |
| sefer_cache2g | 5931.573 | 6763.294 | ratio = 0.887269 (geomean_ns_per_op(sefer_cache2g) / geomean_ns_per_op(sefer) = 5847.810 / 6590.798) | [0.863562, 0.911627] | within guard |
| sefer_thp2_cache2g | 7222.954 | 6763.294 | ratio = 1.105780 (geomean_ns_per_op(sefer_thp2_cache2g) / geomean_ns_per_op(sefer) = 7287.970 / 6590.798) | [1.075399, 1.137018] | price, remains flag |
| sefer_thp2_cache2g_prefix | 7402.279 | 6763.294 | ratio = 1.131950 (geomean_ns_per_op(sefer_thp2_cache2g_prefix) / geomean_ns_per_op(sefer) = 7460.454 / 6590.798) | [1.103475, 1.161159] | price, remains flag |
| sefer_stack_b | 18690.564 | 6763.294 | ratio = 2.849438 (geomean_ns_per_op(sefer_stack_b) / geomean_ns_per_op(sefer) = 18780.068 / 6590.798) | [2.728270, 2.975986] | price, remains flag |
| mi | 12976.108 | 6763.294 | ratio = 1.951819 (geomean_ns_per_op(mi) / geomean_ns_per_op(sefer) = 12864.049 / 6590.798) | [1.877597, 2.028976] | reference |

#### wild (host cpu: Intel(R) Xeon(R) 6975P-C; control CI=[0.994361,1.007107] in [0.98,1.02]: PASS)

| Arm | Arm median ns | Sefer median ns | Geomean ratio | Interval 95% | Verdict |
|---|---:|---:|---:|---|---|
| sefer | 16.027 | 16.027 | ratio = 1.000000 (geomean_ns_per_op(sefer) / geomean_ns_per_op(sefer) = 15.990 / 15.990) | [1.000000, 1.000000] | baseline |
| sefer_control | 16.034 | 16.027 | ratio = 1.000714 (geomean_ns_per_op(sefer_control) / geomean_ns_per_op(sefer) = 16.001 / 15.990) | [0.994361, 1.007107] | PASS |
| sefer_thp2 | 16.675 | 16.027 | ratio = 1.043778 (geomean_ns_per_op(sefer_thp2) / geomean_ns_per_op(sefer) = 16.690 / 15.990) | [1.031847, 1.055847] | price, remains flag |
| sefer_cache2g | 15.834 | 16.027 | ratio = 0.993331 (geomean_ns_per_op(sefer_cache2g) / geomean_ns_per_op(sefer) = 15.883 / 15.990) | [0.985178, 1.001552] | price, remains flag |
| sefer_thp2_cache2g | 16.457 | 16.027 | ratio = 1.028119 (geomean_ns_per_op(sefer_thp2_cache2g) / geomean_ns_per_op(sefer) = 16.439 / 15.990) | [1.018625, 1.037702] | price, remains flag |
| sefer_thp2_cache2g_prefix | 16.547 | 16.027 | ratio = 1.033432 (geomean_ns_per_op(sefer_thp2_cache2g_prefix) / geomean_ns_per_op(sefer) = 16.524 / 15.990) | [1.025199, 1.041731] | price, remains flag |
| sefer_stack_b | 20.743 | 16.027 | ratio = 1.301765 (geomean_ns_per_op(sefer_stack_b) / geomean_ns_per_op(sefer) = 20.815 / 15.990) | [1.288393, 1.315275] | price, remains flag |
| mi | 15.210 | 16.027 | ratio = 0.955857 (geomean_ns_per_op(mi) / geomean_ns_per_op(sefer) = 15.284 / 15.990) | [0.942282, 0.969627] | reference |

#### phase (host cpu: AMD EPYC 9V45 96-Core Processor; control CI=[0.978665,1.061167] in [0.98,1.02]: UNKNOWN -> all timing verdicts UNKNOWN)

| Arm | Arm median ns | Sefer median ns | Geomean ratio | Interval 95% | Verdict |
|---|---:|---:|---:|---|---|
| sefer | 10.463 | 10.463 | ratio = 1.000000 (geomean_ns_per_op(sefer) / geomean_ns_per_op(sefer) = 10.502 / 10.502) | [1.000000, 1.000000] | baseline |
| sefer_control | 10.463 | 10.463 | ratio = 1.019082 (geomean_ns_per_op(sefer_control) / geomean_ns_per_op(sefer) = 10.702 / 10.502) | [0.978665, 1.061167] | UNKNOWN |
| sefer_thp2 | 10.385 | 10.463 | ratio = 1.000933 (geomean_ns_per_op(sefer_thp2) / geomean_ns_per_op(sefer) = 10.512 / 10.502) | [0.975768, 1.026747] | UNKNOWN |
| sefer_cache2g | 10.421 | 10.463 | ratio = 1.004370 (geomean_ns_per_op(sefer_cache2g) / geomean_ns_per_op(sefer) = 10.548 / 10.502) | [0.983181, 1.026015] | UNKNOWN |
| sefer_thp2_cache2g | 10.474 | 10.463 | ratio = 1.003328 (geomean_ns_per_op(sefer_thp2_cache2g) / geomean_ns_per_op(sefer) = 10.537 / 10.502) | [0.991058, 1.015751] | UNKNOWN |
| sefer_thp2_cache2g_prefix | 10.413 | 10.463 | ratio = 0.995081 (geomean_ns_per_op(sefer_thp2_cache2g_prefix) / geomean_ns_per_op(sefer) = 10.450 / 10.502) | [0.984466, 1.005810] | UNKNOWN |
| sefer_stack_b | 13.815 | 10.463 | ratio = 1.325143 (geomean_ns_per_op(sefer_stack_b) / geomean_ns_per_op(sefer) = 13.916 / 10.502) | [1.303871, 1.346761] | UNKNOWN |
| mi | 9.981 | 10.463 | ratio = 0.969441 (geomean_ns_per_op(mi) / geomean_ns_per_op(sefer) = 10.181 / 10.502) | [0.940777, 0.998977] | reference |
<!-- GENERATED:P601-DIGEST:time END -->

<!-- GENERATED:P601-DIGEST:verdicts BEGIN -->
### Preregistered verdicts (criteria independent; dense win upper 95% CI <= 0.95; dense parity vs mi upper <= 1.10; guard upper <= 1.00 else "price, remains flag"; control window [0.98,1.02] else scenario timing UNKNOWN)

| Scenario | Arm | Verdict |
|---|---|---|
| large_dense | sefer | baseline |
| large_dense | sefer_control | PASS |
| large_dense | sefer_thp2 | win >=5% |
| large_dense | sefer_cache2g | win >=5% |
| large_dense | sefer_thp2_cache2g | win >=5% |
| large_dense | sefer_thp2_cache2g_prefix | win >=5% |
| large_dense | sefer_stack_b | win >=5% |
| large_dense | mi | reference |
| large | sefer | baseline |
| large | sefer_control | PASS |
| large | sefer_thp2 | price, remains flag |
| large | sefer_cache2g | within guard |
| large | sefer_thp2_cache2g | price, remains flag |
| large | sefer_thp2_cache2g_prefix | price, remains flag |
| large | sefer_stack_b | price, remains flag |
| large | mi | reference |
| wild | sefer | baseline |
| wild | sefer_control | PASS |
| wild | sefer_thp2 | price, remains flag |
| wild | sefer_cache2g | price, remains flag |
| wild | sefer_thp2_cache2g | price, remains flag |
| wild | sefer_thp2_cache2g_prefix | price, remains flag |
| wild | sefer_stack_b | price, remains flag |
| wild | mi | reference |
| phase | sefer | baseline |
| phase | sefer_control | UNKNOWN |
| phase | sefer_thp2 | UNKNOWN |
| phase | sefer_cache2g | UNKNOWN |
| phase | sefer_thp2_cache2g | UNKNOWN |
| phase | sefer_thp2_cache2g_prefix | UNKNOWN |
| phase | sefer_stack_b | UNKNOWN |
| phase | mi | reference |
<!-- GENERATED:P601-DIGEST:verdicts END -->

<!-- GENERATED:P601-DIGEST:memory BEGIN -->
### Clean median peak RSS and the memory dual rule (breach iff ratio > 1.10 AND delta > 64 MiB; ratio = arm median peak_rss bytes / mi median peak_rss bytes; delta = arm median bytes - mi median bytes)

| Scenario | Arm | Median bytes | Ratio vs mi | Delta bytes | Delta MiB | Breach |
|---|---|---:|---:|---:|---:|---|
| large_dense | sefer | 2055798784.0 | ratio = 1.055052 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2055798784.0 / 1948528640.0) | 107270144.0 | 102.300781 | False |
| large_dense | sefer_control | 2055766016.0 | ratio = 1.055035 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2055766016.0 / 1948528640.0) | 107237376.0 | 102.269531 | False |
| large_dense | sefer_thp2 | 2055778304.0 | ratio = 1.055041 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2055778304.0 / 1948528640.0) | 107249664.0 | 102.281250 | False |
| large_dense | sefer_cache2g | 2097891328.0 | ratio = 1.076654 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2097891328.0 / 1948528640.0) | 149362688.0 | 142.443359 | False |
| large_dense | sefer_thp2_cache2g | 2097911808.0 | ratio = 1.076665 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2097911808.0 / 1948528640.0) | 149383168.0 | 142.462891 | False |
| large_dense | sefer_thp2_cache2g_prefix | 2084188160.0 | ratio = 1.069622 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2084188160.0 / 1948528640.0) | 135659520.0 | 129.375000 | False |
| large_dense | sefer_stack_b | 2097913856.0 | ratio = 1.076666 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 2097913856.0 / 1948528640.0) | 149385216.0 | 142.464844 | False |
| large_dense | mi | 1948528640.0 | ratio = 1.000000 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 1948528640.0 / 1948528640.0) | 0.0 | 0.000000 | False |
| large | sefer | 547332096.0 | ratio = 0.408667 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 547332096.0 / 1339310080.0) | -791977984.0 | -755.289062 | False |
| large | sefer_control | 547258368.0 | ratio = 0.408612 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 547258368.0 / 1339310080.0) | -792051712.0 | -755.359375 | False |
| large | sefer_thp2 | 696066048.0 | ratio = 0.519720 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 696066048.0 / 1339310080.0) | -643244032.0 | -613.445312 | False |
| large | sefer_cache2g | 561797120.0 | ratio = 0.419468 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 561797120.0 / 1339310080.0) | -777512960.0 | -741.494141 | False |
| large | sefer_thp2_cache2g | 707375104.0 | ratio = 0.528164 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 707375104.0 / 1339310080.0) | -631934976.0 | -602.660156 | False |
| large | sefer_thp2_cache2g_prefix | 718854144.0 | ratio = 0.536735 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 718854144.0 / 1339310080.0) | -620455936.0 | -591.712891 | False |
| large | sefer_stack_b | 1691164672.0 | ratio = 1.262713 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 1691164672.0 / 1339310080.0) | 351854592.0 | 335.554688 | True |
| large | mi | 1339310080.0 | ratio = 1.000000 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 1339310080.0 / 1339310080.0) | 0.0 | 0.000000 | False |
| wild | sefer | 119404544.0 | ratio = 0.268674 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 119404544.0 / 444422144.0) | -325017600.0 | -309.960938 | False |
| wild | sefer_control | 119365632.0 | ratio = 0.268586 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 119365632.0 / 444422144.0) | -325056512.0 | -309.998047 | False |
| wild | sefer_thp2 | 177997824.0 | ratio = 0.400515 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 177997824.0 / 444422144.0) | -266424320.0 | -254.082031 | False |
| wild | sefer_cache2g | 119326720.0 | ratio = 0.268499 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 119326720.0 / 444422144.0) | -325095424.0 | -310.035156 | False |
| wild | sefer_thp2_cache2g | 177985536.0 | ratio = 0.400488 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 177985536.0 / 444422144.0) | -266436608.0 | -254.093750 | False |
| wild | sefer_thp2_cache2g_prefix | 179961856.0 | ratio = 0.404934 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 179961856.0 / 444422144.0) | -264460288.0 | -252.208984 | False |
| wild | sefer_stack_b | 365697024.0 | ratio = 0.822860 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 365697024.0 / 444422144.0) | -78725120.0 | -75.078125 | False |
| wild | mi | 444422144.0 | ratio = 1.000000 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 444422144.0 / 444422144.0) | 0.0 | 0.000000 | False |
| phase | sefer | 310540288.0 | ratio = 0.541640 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 310540288.0 / 573333504.0) | -262793216.0 | -250.619141 | False |
| phase | sefer_control | 310536192.0 | ratio = 0.541633 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 310536192.0 / 573333504.0) | -262797312.0 | -250.623047 | False |
| phase | sefer_thp2 | 310511616.0 | ratio = 0.541590 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 310511616.0 / 573333504.0) | -262821888.0 | -250.646484 | False |
| phase | sefer_cache2g | 310577152.0 | ratio = 0.541704 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 310577152.0 / 573333504.0) | -262756352.0 | -250.583984 | False |
| phase | sefer_thp2_cache2g | 310552576.0 | ratio = 0.541661 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 310552576.0 / 573333504.0) | -262780928.0 | -250.607422 | False |
| phase | sefer_thp2_cache2g_prefix | 310716416.0 | ratio = 0.541947 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 310716416.0 / 573333504.0) | -262617088.0 | -250.451172 | False |
| phase | sefer_stack_b | 491520000.0 | ratio = 0.857302 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 491520000.0 / 573333504.0) | -81813504.0 | -78.023438 | False |
| phase | mi | 573333504.0 | ratio = 1.000000 (arm_median_peak_rss_bytes / mi_median_peak_rss_bytes = 573333504.0 / 573333504.0) | 0.0 | 0.000000 | False |
<!-- GENERATED:P601-DIGEST:memory END -->

<!-- GENERATED:P601-DIGEST:additivity BEGIN -->
### Additivity (large_dense primary; paired per-repeat log(sefer_thp2_cache2g)-log(sefer_thp2)-log(sefer_cache2g)+log(sefer), mean and two-sided 95% t CI, n=20, df=19)

| Scenario | Mean log contrast | CI95 | n | df | tcrit |
|---|---:|---:|---:|---:|---:|
| large_dense | 0.0092790052 | [-0.000176652059, 0.0187346625] | 20 | 19 | 2.093024 |
| large | 0.0160907834 | [0.00503370674, 0.02714786] | 20 | 19 | 2.093024 |
| wild | -0.00842400177 | [-0.0201336299, 0.00328562638] | 20 | 19 | 2.093024 |
| phase | -0.00197007427 | [-0.0371160259, 0.0331758774] | 20 | 19 | 2.093024 |

Interpretation is descriptive only; the prefix arm is reported descriptively and never folded into the contrast. No cause is asserted and no default change follows.
<!-- GENERATED:P601-DIGEST:additivity END -->

<!-- GENERATED:P601-DIGEST:oracles BEGIN -->
### Activation oracles (diagnostic records only; never timing evidence)

- **Cache retention** (ACTIVE iff the arm diagnostic `sefer_large_cache_used_post` strictly exceeds the same repetition's baseline `sefer` `large_cache_config.resolved_headroom_bytes`; accounting only, never physical residency):
  - large_dense / sefer_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large_dense / sefer_stack_b: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large_dense / sefer_thp2_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large_dense / sefer_thp2_cache2g_prefix: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large / sefer_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large / sefer_stack_b: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large / sefer_thp2_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - large / sefer_thp2_cache2g_prefix: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - wild / sefer_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - wild / sefer_stack_b: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - wild / sefer_thp2_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - wild / sefer_thp2_cache2g_prefix: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - phase / sefer_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - phase / sefer_stack_b: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - phase / sefer_thp2_cache2g: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
  - phase / sefer_thp2_cache2g_prefix: rep1=ACTIVE, rep2=ACTIVE, rep3=ACTIVE, rep4=ACTIVE, rep5=ACTIVE
- **THP advice** (sum of diagnostic `thp_advised_bytes_delta` over the 5 diagnostic reps; must be > 0 in large_dense/large/wild and exactly 0 in phase):
  - large_dense / sefer_stack_b: advice sum = 7631536128 (5 reps)
  - large_dense / sefer_thp2: advice sum = 8684306432 (5 reps)
  - large_dense / sefer_thp2_cache2g: advice sum = 7631536128 (5 reps)
  - large_dense / sefer_thp2_cache2g_prefix: advice sum = 7539261440 (5 reps)
  - large / sefer_stack_b: advice sum = 7631536128 (5 reps)
  - large / sefer_thp2: advice sum = 8684306432 (5 reps)
  - large / sefer_thp2_cache2g: advice sum = 7631536128 (5 reps)
  - large / sefer_thp2_cache2g_prefix: advice sum = 7539261440 (5 reps)
  - wild / sefer_stack_b: advice sum = 371195904 (5 reps)
  - wild / sefer_thp2: advice sum = 371195904 (5 reps)
  - wild / sefer_thp2_cache2g: advice sum = 371195904 (5 reps)
  - wild / sefer_thp2_cache2g_prefix: advice sum = 371195904 (5 reps)
  - phase / sefer_stack_b: advice sum = 0 (5 reps)
  - phase / sefer_thp2: advice sum = 0 (5 reps)
  - phase / sefer_thp2_cache2g: advice sum = 0 (5 reps)
  - phase / sefer_thp2_cache2g_prefix: advice sum = 0 (5 reps)
- **Prefault/prefix activation** (bridge arm `sefer_stack_b` prefault counters; prefix arm `sefer_thp2_cache2g_prefix` prefix counters; eligible==accepted, refusals==0; prefix hits>0, deviations<=hits):
  - large_dense / sefer_stack_b prefault (eligible,accepted,refusals) per rep: rep1=(193, 193, 0), rep2=(219, 219, 0), rep3=(219, 219, 0), rep4=(188, 188, 0), rep5=(188, 188, 0)
  - large_dense / sefer_thp2_cache2g_prefix prefix (hits,deviations) per rep: rep1=(3848, 2831), rep2=(3818, 2451), rep3=(3818, 2451), rep4=(3803, 2733), rep5=(3803, 2733)
  - large / sefer_stack_b prefault (eligible,accepted,refusals) per rep: rep1=(193, 193, 0), rep2=(219, 219, 0), rep3=(219, 219, 0), rep4=(188, 188, 0), rep5=(188, 188, 0)
  - large / sefer_thp2_cache2g_prefix prefix (hits,deviations) per rep: rep1=(3848, 2831), rep2=(3818, 2451), rep3=(3818, 2451), rep4=(3803, 2733), rep5=(3803, 2733)
  - wild / sefer_stack_b prefault (eligible,accepted,refusals) per rep: N/A (P429 diagnostic not active in this scenario)
  - wild / sefer_thp2_cache2g_prefix prefix (hits,deviations) per rep: N/A (P429 diagnostic not active in this scenario)
  - phase / sefer_stack_b prefault (eligible,accepted,refusals) per rep: N/A (P429 diagnostic not active in this scenario)
  - phase / sefer_thp2_cache2g_prefix prefix (hits,deviations) per rep: N/A (P429 diagnostic not active in this scenario)
- **Prefault/prefix off** on every non-stack, non-prefix P601 arm: enforced by the reducer validators (`check_series` -> `validate_p429` OFF counters must be quiet-zero; `validate_p601_stack` prefault slots zero). All archived records passed, else this digest would have failed closed.
<!-- GENERATED:P601-DIGEST:oracles END -->

<!-- GENERATED:P601-DIGEST:reducer_crosscheck BEGIN -->
### Cross-check vs archived reducer.txt (exact-string comparison of every control/verdict/memory/additivity line; mechanism[] record dumps excluded)

| Scenario | Result | Detail |
|---|---|---|
| large_dense | MATCH | all control/verdict/memory/additivity lines identical to reducer.txt |
| large | MATCH | all control/verdict/memory/additivity lines identical to reducer.txt |
| wild | MATCH | all control/verdict/memory/additivity lines identical to reducer.txt |
| phase | MATCH | all control/verdict/memory/additivity lines identical to reducer.txt |
<!-- GENERATED:P601-DIGEST:reducer_crosscheck END -->
