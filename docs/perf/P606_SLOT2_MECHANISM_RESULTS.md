# P606 slot 2 — mechanism diagnostic: did the flagless residue disappear — Results

## Scope

Measurement-only report for the single P606 slot-2 diagnostic (design `docs/perf/P606_COVERAGE_LEVER_ARMS_DESIGN.md` §7.2): a **RESULT** about whether the class-`none` (flagless) non-THP residue of the `large_dense` THP arms disappeared under the coverage lever, measured with the P604 per-VMA smaps cross-table machinery. This slot is **diagnostic-only: no timing at all** — no `ns_per_op`, no paired CI, no clean/diag comparison, no cross-host ratio is computed or published (GENERATED `identity`: "Diag-only slot: no timing oracle"). Runtime code, defaults, APIs and shipped behavior are unchanged; **no default change is authorized or recommended by this report**. No allocator code was executed locally; the archived judge binary (`vj-diag`) was NOT run locally and is NOT committed (its sha256 is recorded in the byte-sidecar `vj-diag.sha256` and in the results `manifest.json`). Timing and memory pricing of the coverage lever is slot 1's question and lives in a SEPARATE report on a DIFFERENT host (see Confounds and limits).

Every table below is reproduced verbatim from the fail-closed digest `docs/perf/p606/p606_s2_digest.py` (default mode, `python -B -I -X utf8`), which verifies the packed archive `docs/perf/p606/results_s2/p606s2-large_dense.tar.gz` against `docs/perf/p606/results_s2/manifest.json` (archive and per-member sha256) BEFORE any number is computed. No table is hand-written. Companion CSV: `docs/perf/p606/P606_S2_MECH_summary.csv` (written by the same digest run; slot commit `2f5bd5d9eec8f4dfaafbfd59d624a27987919b62`). The digest's GENERATED sections on the archive byte-match the slot's own Digest step output (committed as `docs/perf/p606/results_s2/slot_digest.txt`) except the expected `Data source:` line (collected slot directory there, archived tar here). The seven byte-sidecars live OUTSIDE the fail-closed pack contour, pinned by `docs/perf/p606/results_s2/sidecars.sha256`.

## Allocator layer under test

Observed — the judge calls the arm's `SeferAlloc` methods directly (design §2; `examples/g1_wild_judge/dispatch.rs`); it is **not** installed as a `#[global_allocator]`. `mi` runs via a direct mimalloc binding. Every conclusion here applies to the judge's direct-call path only; nothing constrains `System` or any global-allocator path (same convention as P603/P604/P605).

## Identity

One manual CI slot run: GitHub Actions run `50233738663`, slot `docs/perf/p606/p606_slot2.yml`, slot commit `2f5bd5d9eec8f4dfaafbfd59d624a27987919b62` (source `origin/main` `da6734625`). TWO trees, named separately (the P603/P604 lesson): the SLOT-COMMIT tree recorded in-slot (byte-sidecar `source_identity.txt`, `tree=`) is `ef917a79ae221fe12e0fb36a14ba958140232bba` (git `rev-parse`-verified); the SOURCE tree of `origin/main` `da6734625` is `e2bda95de59a43e02e784a58ac051a8bac347cee` (also `git rev-parse`-verified). The two are DISTINCT and are recorded as distinct. `cargo_lock_sha256` `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`, runner label `ubuntu-latest`, host `runnervmee2he`, one-shot carrier `p690-p606-s2-run1-20261218` (preserved as archive tag `archive/p690-p606-s2-run1-20261218`).

One host, one scenario (`large_dense`): AMD EPYC 9V45 96-Core Processor, kernel Linux 7.0.0-1024-azure (byte-sidecar `host.txt`) — a DIFFERENT host class from slot 1's `large_dense` host (Intel Xeon 6975P-C, AWS); any cross-slot numeric comparison is CONTEXT ONLY, never evidence. Host THP mode is RECORDED IN-RECORD by the D6 oracle: bracket-selected `enabled=madvise`, `defrag=madvise`, identical in every record's begin and end (GENERATED `oracles`); the belt-and-braces `host_thp.txt` byte-sidecar recorded the same bracket selection — per oracle D6 the slot ran under host THP `madvise`/`madvise`.

Arms (exact list, frozen in `p606_mech_rules.SLOT2_ARMS`, design §7.2): `sefer_stack_b` (base), `p606_u256k` (UsablePrefix, min 256 KiB — the maximal-coverage arm), `p606_p256k` (PayloadPrefix, min 256 KiB — preregistered negative control / ablation), `mi`. Diagnostic reps n=5; base seed 0, rep k uses seed k (manifest `seed_note`: "rep k uses seed k (BASE_SEED 0 + rep; verified against diag.jsonl seed field 1..5)"). Launch order: the 20-run journal (4 arms × 5 reps) matches the frozen run-order oracle exactly — cyclic rotation by (rep−1), labels `p606s2_<arm>_rep<k>` (GENERATED `oracles`).

## Preregistered outcome (decision table, design §8(c)/(d); exact rows in the GENERATED `decision_table` block below)

Applied automatically by the digest under the preregistered rules committed BEFORE the run (design §8; constants imported from `docs/perf/p606/p606_mech_rules.py`, frozen before data). Rule (c) "residual disappeared" for an arm iff BOTH the median class-`none` non-THP Rss ≤ 65536 KiB AND the class-`none` share ≤ 0.10. Rule (d) H1 confirmation requires rule-(c) pass for `p606_u256k` AND `p606_p256k` staying in band around the base.

<!-- GENERATED:P606-S2:decision_table BEGIN -->
### Pre-registered decision table (design SS8(c)/(d), applied AUTOMATICALLY; thresholds imported from p606_mech_rules)

Rule (c) constants: NONE_MED_MAX_KIB = 65536 KiB (64 MiB), NONE_SHARE_MAX = 0.10 — both must hold for `pass`.
Rule (d) constants: BASE_NONE_MEDIAN_KIB = 562144, P256K_BAND_REL = 0.1 (band = +/-56214 KiB = +/-10% of the base median; edges 505930-618358 KiB; rep min-max ranges must OVERLAP), REFUTED_FLOOR_KIB = 281072 (REFUTED_MARGIN_REL = 0.50 of the base median).

| arm | none median KiB (min-max) | none share | median <= 65536 KiB | share <= 0.1 | rule (c) |
|---|---:|---:|---|---|---|
| sefer_stack_b | 562132 (554240-613228) | 0.2829 | NO | NO | fail |
| p606_u256k | 3264 (2896-6272) | 0.0016 | YES | YES | pass |
| p606_p256k | 562128 (554236-613224) | 0.2829 | NO | NO | fail |
| mi | 320 (296-324) | 0.0002 | YES | YES | pass |

Rule (d) p256k geometry band: median 562128 KiB vs base median 562132 KiB, ranges 554236-613224 vs 554240-613228 -> **in_band** (p606_mech_rules.classify_p256k).
H1 verdict (p606_mech_rules.h1_verdict; OUTCOME_5_GEOMETRY_WRONG takes PRIORITY over any H1 verdict whenever p256k is out_of_band — design SS9 outcome 5): **H1_CONFIRMED**
Outcome mapping (design SS9): H1_CONFIRMED -> outcome 1/2 follow-up (promote/flag); H1_REFUTED -> outcome 4 (advice telemetry diagnostic next); INTERMEDIATE -> partial shrink reported descriptively, no post-hoc threshold; OUTCOME_5_GEOMETRY_WRONG -> outcome 5 (stop all measurement, re-read the code).

<!-- GENERATED:P606-S2:decision_table END -->

Verdict, stated honestly and mechanically:

- **Rule (c): pass for `p606_u256k`** — the GENERATED `decision_table` row shows "YES / YES / pass"; **fail for `sefer_stack_b` and for `p606_p256k`** — both show "NO / NO / fail". (`mi` passes trivially; it is the reference, not a coverage arm.)
- **Rule (d): `p606_p256k` in_band** — the GENERATED `decision_table` band line reads "in_band (p606_mech_rules.classify_p256k)". **H1_CONFIRMED** per the GENERATED `decision_table`.
- The verdict is the **mechanical outcome of the frozen rules** in `p606_mech_rules.py` (and the digest's GENERATED block implements them verbatim); it is not a prose judgment. What "H1 confirmed" means here, strictly: the coverage lever (UsablePrefix extent + minimum lowered to 256 KiB) removed the flagless residue per rule (c), AND the negative control (PayloadPrefix + the same minimum) stayed in band around the base — the geometry check behaved as the model predicted. This is consistent with H1 from P605 (the flagless residue = below-minimum flagless mappings plus un-advised tails), but it does NOT split the contribution of the two producers, and it does not prove the absence of other flagless producers outside `large_dense` on this host (see What is NOT established).

## Descriptive observations (observation separate from conclusion; all numbers from the GENERATED blocks below)

Per-arm cross-table medians (GENERATED `xtable`; class groups × THPeligible, non-THP Rss = Rss − AnonHugePages, KiB):

<!-- GENERATED:P606-S2:xtable BEGIN -->
### Per-VMA cross-table at `live_peak` per arm (medians over 5 diagnostic reps with min-max; non-THP Rss = Rss - AnonHugePages, KiB; groups = class {hg, nh, none} x THPeligible {0, 1, unknown}; sparse groups absent in a rep count 0)

#### sefer_stack_b (total non-THP Rss median 562144 KiB (554260-613248); dual-flagged hg+nh VMAs med 0; K examples med 8)

| group (class|elig) | non-THP Rss med (min-max) KiB |
|---|---:|
| hg|1 | 20 (12-20) |
| nh|0 | 0 (0-0) |
| none|0 | 562132 (554240-613228) |

- class-none non-THP Rss median 562132 KiB (554240-613228); none share of the Rss pool median 0.2829 (0.2805-0.2937) — the rule-(c) inputs.

#### p606_u256k (total non-THP Rss median 3276 KiB (2916-6292); dual-flagged hg+nh VMAs med 0; K examples med 8)

| group (class|elig) | non-THP Rss med (min-max) KiB |
|---|---:|
| hg|1 | 20 (12-20) |
| nh|0 | 0 (0-0) |
| none|0 | 3264 (2896-6272) |

- class-none non-THP Rss median 3264 KiB (2896-6272); none share of the Rss pool median 0.0016 (0.0014-0.0029) — the rule-(c) inputs.

#### p606_p256k (total non-THP Rss median 562140 KiB (554256-613244); dual-flagged hg+nh VMAs med 0; K examples med 8)

| group (class|elig) | non-THP Rss med (min-max) KiB |
|---|---:|
| hg|1 | 20 (12-20) |
| nh|0 | 0 (0-0) |
| none|0 | 562128 (554236-613224) |

- class-none non-THP Rss median 562128 KiB (554236-613224); none share of the Rss pool median 0.2829 (0.2805-0.2937) — the rule-(c) inputs.

#### mi (total non-THP Rss median 320 KiB (296-324); dual-flagged hg+nh VMAs med 0; K examples med 8)

| group (class|elig) | non-THP Rss med (min-max) KiB |
|---|---:|
| hg|1 | 0 (0-0) |
| nh|0 | 0 (0-0) |
| none|0 | 320 (296-324) |

- class-none non-THP Rss median 320 KiB (296-324); none share of the Rss pool median 0.0002 (0.0002-0.0002) — the rule-(c) inputs.

<!-- GENERATED:P606-S2:xtable END -->

Observations, each a verbatim read of the GENERATED blocks:

- **The class-`none` residue is ABSENT for `p606_u256k` relative to the base**: the base arm's class-`none` median is "562132 KiB (554240-613228)" (GENERATED `xtable`), while `p606_u256k`'s is "3264 KiB (2896-6272)" (GENERATED `xtable`) — the class is still present at a small level but the bulk is gone, and the `nh` class stays at "0 (0-0)" on every arm (GENERATED `xtable`).
- **The negative control did not move**: `p606_p256k`'s class-`none` median is "562128 KiB (554236-613224)" (GENERATED `xtable`) — the base magnitude, as the geometry model predicted (PayloadPrefix + lowered minimum stays blind below the 2 MiB granule).
- **`mi` reference**: total non-THP Rss median "320 KiB (296-324)" (GENERATED `xtable`), class-`none` median "320 KiB (296-324)".
- **K list (GENERATED `klist`, rows of the median rep, rep 3):** the base `sefer_stack_b` K rows are large flagless VMAs — sizes "48234496", "50331648", "39845888", "39845888", "33554432", "31457280", "33554432", "31457280" bytes, all class `none`, THPeligible 0, `start % 2 MiB` = 0, `size % 2 MiB` = 0, `prev hg` True, partially resident (top row rss "19916" KiB) — the same shape family P604/P605 described (kernel-merged runs of below-min flagless spans plus hg-prefix tails). The `p606_u256k` K list is a different population: its largest rows are "12582912" bytes (rss "2976" KiB) and "10485760" bytes (rss "2816" KiB), both class `none` with `prev hg` True, followed by smaller non-2-MiB-multiple rows ("528384", "159744", "6598656" with mods "528384"/"159744"/"307200", rss "304"/"60"/"32" KiB) whose `prev hg` is False; `p606_p256k`'s K list reproduces the base shape row-for-row (same sizes and rss values as the base list, GENERATED `klist`).
- **`mi`'s 1 GiB hg VMA**: `mi`'s largest K row is a single hg VMA of size "1073741824" bytes with rss "1021952" KiB = AH "1021952" KiB (GENERATED `klist`) — fully huge-backed, matching the P604 observation.
- The K list is descriptive evidence only; thresholds are never lowered post-hoc (design §8) — per the digest's own closing line (GENERATED `klist`).

## Confounds and limits

- **Liveness:** the `live_peak` census is a whole-process smaps pass with no allocator-liveness filter; cached/non-live mappings are counted, so "residue" means resident-at-peak, not necessarily live data.
- **K list is a sample, not a census:** the K list holds the top examples of ONE median rep per arm (GENERATED `klist`: "rows of the median rep, rep 3"); statements quoting it describe that median rep only, not all reps and not the full VMA population.
- **One host, n=5:** a single host class (AMD EPYC 9V45, Azure kernel 7.0.0-1024-azure), 5 diagnostic reps per arm, no timing of any kind. Comparisons with slot 1 (different host class: Intel Xeon 6975P-C, AWS) and with P604 (Intel Xeon 6975P-C, AWS) are CONTEXT ONLY, never pooled (P601 replicate discipline).
- **The share denominator is the WHOLE pool Rss, per design erratum E2 — NOT non-THP Rss as the §8 text says.** The design's Appendix D erratum E2 documents that the §8(c)(2) wording ("class-`none` share of non-THP Rss") is unsatisfiable as written and that the implemented share is (class-`none` non-THP Rss) / (sum of ALL cross-table cell Rss — the whole Rss pool), computed per rep and medianed; the digest's header states the same definition. Every "none share" number quoted above from the GENERATED blocks uses the whole-pool denominator.
- **Known stale comment (comment-only mismatch, already documented as Appendix D erratum E2):** `p606_mech_rules.py` lines 27–29 still carry the pre-E2 comment wording ("the class-none share of non-THP Rss") while the implemented denominator is the whole pool; the constant file is part of the frozen implementation package and was deliberately left unedited. The comment does not affect any computed number.
- **Slot 2 cannot split the producer contributions.** The arm set is the §7.2 4-arm list; the intermediate arms `p606_u2` (UsablePrefix, min 2 MiB) and `p606_u1m` (UsablePrefix, min 1 MiB) are ABSENT from this slot, so the relative contributions of producer (i) below-minimum flagless mappings vs producer (ii) un-advised tails `[given, usable)` are NOT separated by this data.
- **Timing/memory impact is slot 1's question**, measured in a separate report on a different host; this slot computes no timing and no whole-process peak-RSS pricing, so nothing here supports or refutes a parity or memory claim.
- **Kernel VMA coalescing** can move memory between classes without any allocator change (design §10); the flagless class content here is post-merge, and the K-list shapes are consistent with kernel merging of adjacent same-flag VMAs.

## Pre-registration integrity

The rules and thresholds used by the decision table were committed to the repository BEFORE the slot ran (PR 589 — the slot-2 mechanism rules `docs/perf/p606/p606_mech_rules.py` and digest `docs/perf/p606/p606_s2_digest.py`; the decision rules themselves were preregistered earlier in the design document `docs/perf/P606_COVERAGE_LEVER_ARMS_DESIGN.md` §7.2/§8/§9/§14). They were not changed after the run; the digest imports the constants from the committed module and never restates them (GENERATED `identity`). CI run `50233738663` was slot 2's FIRST run; all executable oracles passed in every record — 20-run journal order, D5 census self-consistency (all reps ≤ 5% gap), D6 host-THP non-null, the §7.1 Sigma-cells-vs-census oracle on all 20 records, and the VMA-order flag literally true in every record (GENERATED `oracles`).

**Digest tooling note (honest record):** `p606_s2_digest.py --selftest` OVERWRITES the real summary CSV `docs/perf/p606/P606_S2_MECH_summary.csv` with fixture rows; after any `--selftest` invocation the DEFAULT digest must be re-run to restore the real data. The CSV accompanying this report was produced by the default (packed-results) digest run and contains real `sefer_stack_b` data (its `none_median_kib` row is the base magnitude, not a fixture value). **Update (2026-12-19, task #514):** the OVERWRITES claim above does not match the committed digest code — `--selftest` (p606_s2_digest.py) writes ONLY into a `tempfile` directory and never touches this CSV; the selftest now ends with a fail-closed check that the real `results_s2` files and this CSV are sha256-identical before/after (the former pre-condition requiring `results_s2` to be moved away, which made `--selftest` exit 1 with committed results, was replaced by that hash check).

## What is NOT established

- **The producer contribution split**: how much of the removed residue was below-minimum flagless mappings vs un-advised tails — the arms that would separate them (`p606_u2`, `p606_u1m`) are not in slot 2's arm set.
- **Other flagless-extent producers**: H1's confirmation here is scoped to `large_dense` on this host; flagless extents from paths outside the two modeled producers (P605 §1 paths the coverage lever does not touch — e.g. biased reservations, grow-in-place regions, small-pool segments) are not excluded in general, only shown to be negligible in THIS scenario's residue.
- **Behavior on other hosts or under THP=`always`**: one host, `madvise`/`madvise` in-record; nothing here transfers to a different host class or THP mode.
- **That the lever gives parity — it does NOT.** Slot 2 measures no timing and no whole-process memory pricing; the parity/memory verdict belongs to slot 1's separate report (different host). Nothing in this report authorizes a default change or a claim that `p606_u256k` reaches the P601 1.10 bound.
- No claim about `System` or `#[global_allocator]` behavior; no timing claim of any kind.

## Next steps (proposals, NOT launched; each item is a hypothesis until its own preregistered task runs)

- (a) **User-facing flag of the coverage lever** (design §9 outcome 1/2 path, per the owner rule of 2026-12-16: a lever that wins on one axis and loses on another is a USER flag, never a default). Whether it qualifies depends on slot 1's timing gain and memory price — that pricing lives in the separate slot-1 report and is deliberately not restated here.
- (b) **Combinations with the rest of the P601 stack** (cache budget/headroom sizing, prefix preference on the base) up to parity — design §9 outcome 3's path — if and only if slot 1 shows a dense-win without parity. Any such combination is a NEW preregistered slot under the same rules discipline, not an extension of this one.

## Do not repeat / revisit trigger

Do NOT re-run slot 2 on the same THP mode and configuration — the mechanism question for this arm set on `madvise` hosts is answered by run `50233738663` and the frozen rules; a repeat adds no information. Re-run slot 2 only when the ORACLE or machinery changes (a different judge/diagnostic contract), when the host THP mode becomes `always` (mode-dependence per P316/P415 — the mechanism answer is mode-specific), or when the ARM SET changes (e.g. adding `p606_u2`/`p606_u1m` to split the producer contributions).
