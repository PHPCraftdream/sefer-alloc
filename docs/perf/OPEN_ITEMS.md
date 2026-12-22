# Open items — cross-round tracking index

**Purpose.** A single durable, session-surviving checklist of every item that a
`docs/perf/*.md` gate report or design doc has flagged as *open / deferred /
follow-up / "revisit when X lands"*, so it can be checked at the START of each
new round before the task queue is formed. This file exists because R14-4's
explicitly-marked-open item ("re-run `scripts/r10_2_medium_gate.mjs` once R14-5
lands") hung unnoticed through three entire rounds (15, 16, 17) and was only
caught by an external review accidentally re-reading the right file (closed as
R18-2). The in-session `TaskList` does NOT fill this role — it does not survive
a session boundary, so a fresh session inherits no memory of prior rounds'
flagged-open items. This file does.

**Convention (mandatory — see CLAUDE.md "Phased delivery").**

1. **Round start:** before forming a new round's task queue, read this file
   end-to-end and decide, for each open item, whether this round closes it,
   defers it (with a one-line reason appended), or leaves it. An item must not
   be silently ignored — every round either moves it or explicitly re-defers it.
2. **When you close an item:** move its entry to §"Recently resolved" with the
   closing round + task number + one-line evidence (commit / doc that records
   the resolution). Do NOT delete the entry — the closure trail is itself the
   artifact that lets a future reviewer confirm an item was actually addressed,
   not just forgotten again. If the entry carries a current-state card (see rule 3),
   update its Status / Current-number to reflect the closure as part of the move.
3. **When a new gate report flags an open item:** add it here in the same commit
   that lands the report (or the report's own follow-up commit), with a
   `file:line`/section pointer back to the report's own "Open items" / §6 /
   "Follow-up" section. A flag that lives only inside a single report's prose is
   exactly the failure mode this index exists to prevent. **Current-state card
   (added R24-9):** every item carries a compact block right after its title —
   Status / Current number-or-verdict / Next trigger / Evidence — that states the
   LATEST correct headline first, before the historical narrative. Fill it in when
   adding an item, and update the Current-number / Status whenever a later round
   supersedes the headline (the card is the first thing a reader sees; the
   historical narrative below it is preserved unchanged, per the append-don't-
   rewrite convention).


**Archive (added R29-6, task #437).** This file keeps only CURRENT-STATE
material — the tier structure, each item's current-state card, and a
`Full history:` pointer. The long dated round-by-round closure narratives
that used to sit inline under each item (and the full "Recently resolved"
write-ups) now live in the sibling file `docs/perf/OPEN_ITEMS_ARCHIVE.md`,
organized by the same `<tier-letter><item-number>` anchors used here — e.g.
item 1 in the `[A]` tier archives to `OPEN_ITEMS_ARCHIVE.md` § `A1`. No text
was deleted in that split (R29-6); every word of history survives there,
just relocated out of the round-start read path. Item numbers and tier
letters, and every current-state card, are unchanged by the split.

**Scope.** This index covers `docs/perf/*.md` only (gate reports + perf design
docs). It is NOT a general issue tracker — code `TODO`/`FIXME` comments, roadmap
wishes, and `docs/reviews/*` plan items are out of scope unless a perf gate
report explicitly flags them as a follow-up. For the analogous durable index
covering correctness bugs, flaky tests, and CI-coverage gaps (the class of
item this file's own scope deliberately excludes), see the sibling document
`docs/CORRECTNESS_OPEN_ITEMS.md` (added R22-3, task #354, after two
independent reviews found R19-1's flaky-test and clippy-dead-code follow-ups
tracked nowhere durable).

**Named in-scope source (added R29-11, task #442):** `docs/perf/IAI_BASELINE.md`
is explicitly an in-scope source document for this index — not merely an
instance of the abstract `docs/perf/*.md` glob above. It is the densest
`honest-reject` source in the perf-doc corpus: eight trigger-bearing reject
sections (X4, X5, X6, G1, T10, R1, R3, R5-R2b). The scope rule was technically
broad enough to cover it from R14 on, but no round's start ritual ever surfaced
the file because it was never *named* here — so those eight documented rejects
went un-indexed across every round from R3's first appearance (2026-07-13) until
R29-11 migrated the seven still-unindexed ones below (items 18–24; R3 itself was
partially closed the prior task by R29-10's item 17). Naming the file explicitly
closes that loophole: the round-start "read this file end-to-end" pass must
treat `IAI_BASELINE.md`'s `honest-reject` sections as first-class open-item
candidates, not background prose. The structural regression guard
`tests/no_stale_doc_references.rs::honest_reject_sections_are_indexed` enforces
this going forward — any new `## <TOKEN> honest-reject` heading in a
`docs/perf/*.md` file whose `TOKEN` does not appear in this index fails the
build.

**Tier key.** **[A]** active / high-value — a real next step a round should
consider taking. **[D]** deferred design — a complete CONDITIONAL-GO design
exists; implement only if its trigger/victim materializes. **[L]** low-priority
— an "honest reject with a revisit trigger"; not recommended now but documented
for completeness.

**Src review round 13 and remediation disposition (2026-10-06).** Для каждого
существующего perf-пункта сохранены status/trigger: исправления correctness/docs
не являются promotion/latency/Ir/RSS A/B и не переоткрывают отвергнутые эксперименты.
81 остаётся INCONCLUSIVE, 82 — НЕ СЕЙЧАС; 72 и 78 сохраняют свои measurement
триггеры. R13-01…05 закрыты в correctness items 168/169, включая настоящий
words-examined diagnostic contract; speedup не заявляется. Evidence:
`docs/reviews/2026-10-06-src-review-sol-round-13.md`, раздел «Принятые исправления после ревью».

**Src review round 14 disposition (2026-10-06).** For every existing item,
LEAVE current status/trigger/closed record: this source audit is not a new
latency/Ir/RSS/hardware gate. R14's prune cost is an experimental-layer
structural finding, not production promotion evidence. 81 stays INCONCLUSIVE,
82 stays НЕ СЕЙЧАС, 72/78 keep their owned measurement triggers. Evidence:
`docs/reviews/2026-10-06-src-review-sol-round-14.md`, complete appendix B.

**Src review round 16 disposition (2026-10-08).** Every existing item keeps
its status/trigger/closed record (round 15 also changed none). Two new
UNMEASURED hypotheses are filed as `[L]` items 83 (Large realloc always
moves on shrink) and 84 (overflow-flush root resolution via table lookup
instead of the R12-02 segment mask); neither is a speedup claim. The O(L)
scalar Large-alloc sweep stays owned by item 78(c). Evidence:
`docs/reviews/2026-10-08-src-review-oxx-round-16.md` §4–§5.

**Src review round 16 follow-up (2026-10-08).** Both hypotheses were measured.
Item 84 shipped (GO, `perf(runtime)` `b707d196`) and moved to "Recently
resolved". Item 83 computed NO-GO under its pre-registered gate (target rows and
RSS strongly favourable, one existing control moved 14 Ir against T=12) and
stays as an `[L]` revisit item; no runtime change shipped for it. Evidence:
`docs/perf/R16_PERF84_FLUSH_ROOT_MASK_GATE.md`,
`docs/perf/R16_PERF83_LARGE_SHRINK_INPLACE_GATE.md`.

---

## Open items

### [A] Active / high-value

**Round-start reading record (2026-11-10).** The earlier worker fully read the perf index, correctness index, `ACTIVE.md`, and all nine tracked tier files. Unrelated items remain out of scope and unchanged.

164. **[A] P419 — small-scenario peak-RSS rule breach of sefer vs mimalloc in `grow64` / `growmix` / `regrow` (ratio > 1.10 AND delta > 64 MiB); the owner's 2026-12-12 decision extends the dual memory rule to sefer-vs-mimalloc comparisons.** (Filed 2026-12-12; `P419_CARVE_FIRST_SLOT_RESULTS.md` + the P421 standing series.)

   > **Current state**
   > - **Status:** OPEN — the P608 remeasure (Update 2026-12-19, task #511 below) returned the preregistered outcome SS2.5 = A vs `mi`; the owner's 2026-12-19 decision is IN: the memory gate is mimalloc (P608 = A — the premise "current default violates vs mimalloc" did NOT confirm) and the System comparison is addressed by CONFIGURATION of the existing memory-return engine, tracked by card 167 (P610, PR 612); measurement-only evidence packaging, no runtime/default change; whether this card itself can be CLOSED on that evidence is an explicit owner decision NOT made here.
   > - **Current number-or-verdict:** outcome A — verbatim from the GENERATED `outcome` block of `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md`: "outcome (SS2.5): A" — "no scenario breaches the dual rule vs mi; the 'current default violates' premise is FALSE post-#566 (design SS2.5 A)." Per scenario vs `mi` (ratio / delta MiB, from the same GENERATED block): `grow64` 1.0653 / +75.9, `grow1k` 1.0092 / +9.6, `growmix` 1.0556 / +64.6, `regrow` 1.0585 / +34.4, `large` 0.4283 / −702.2, `wild` 0.2744 / −305.3, `phase` 0.5419 / −250.5. SEPARATELY — NOT a preregistered criterion of P608 (design §2.3.1 keeps `sys` as context that never gates): against `sys` the dual rule breaches in `growmix`/`regrow`/`large`/`wild`/`phase`; these violations are a NON-preregistered view, and whether the owner's session rule gates on `System` or stays context is the OWNER'S decision, not a verdict of this card (higher sefer-vs-`sys` peaks are a memory-RETENTION-POLICY HYPOTHESIS marker, not a defect conclusion).
   > - **Next trigger:** the owner's decision whether `System` gates the session rule or stays context; otherwise the P608 design §5 "do not repeat / revisit" trigger: do not re-run the same slot on the same configuration; remeasure only if the `production` bundle at `Cargo.toml:561` changes after the slot commit; a second host is required before any statement stronger than "on the measured VM"; a criterion change (System gate vs context) re-opens the interpretation, not the measurement. The controlling Update is P608 results (2026-12-19, task #511) below.
   > - **Evidence:** `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md` (every table GENERATED by `docs/perf/p608/p608_results_digest.py`), `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS_summary.csv`, `docs/perf/p608/results/p608-50292104770.tar.gz` + `docs/perf/p608/results/manifest.sha256.json` + `docs/perf/p608/results/README.md`; older evidence pointers (P419/P421/P453/P504/P593/P594/P595) are in the archive section below.
> - **Update (2026-12-19, task #511, P608 results — measurement-only evidence packaging, runtime and defaults unchanged, Status stays OPEN):** the P608 remeasure of the CURRENT production default (CI run `50292104770`, ONE job/ONE VM, slot commit `10314d858c4ba5fe444bd532beba2bb6318b60dc` = carrier `p704-p608-slot-run1-20261218`, archived tag `archive/p704-p608-slot-run1-20261218`, source = PR #598 merge `1283d2a35412efa56b568f8d5a946b9cae755bb9`; the two trees are distinct; features exactly `production`, payload start 8192 B in 196/196 sefer records, oracle OK) is IN. Preregistered outcome SS2.5 = **A** — verbatim from the GENERATED `outcome` block of `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md`: "outcome (SS2.5): A" — "no scenario breaches the dual rule vs mi; the \"current default violates\" premise is FALSE post-#566 (design SS2.5 A)." Per scenario vs `mi` (ratio / delta MiB, from the same GENERATED block): `grow64` 1.0653 / +75.9, `grow1k` 1.0092 / +9.6, `growmix` 1.0556 / +64.6, `regrow` 1.0585 / +34.4, `large` 0.4283 / −702.2, `wild` 0.2744 / −305.3, `phase` 0.5419 / −250.5 — no breach in any cell: the premise "current default violates vs mi" did NOT confirm. SEPARATELY — **NOT the preregistered criterion of P608** (the design §2.3.1 keeps `sys` as context that never gates); the owner's session rule as relayed by the parent (memory: ratio > 1.10 AND delta > 64 MiB against BOTH `mi` AND Rust System; time upper ≤ 1.10 for `mi`): against `sys` the dual rule BREACHES in `growmix` (1.1461 / +156.4), `regrow` (1.1488 / +80.7), `large` (25.2256 / +505.2), `wild` (3.2248 / +79.7), `phase` (1.5848 / +109.3); against `mi` the ratio condition holds in NO scenario (the delta condition holds in `grow64` and `growmix` only); time upper ≤ 1.10 holds in 6 of 7 scenarios except `growmix` (1.1033) — time is INFORMATIONAL in the design (§2.4) and the interval is the slot's Student-t df=6 estimator, NOT the owner's pairwise interval. Higher sefer-vs-`sys` peaks reflect memory-RETENTION POLICY (System returns memory to the OS immediately) — a HYPOTHESIS marker, not a defect conclusion. The decision "System — gate or context?" awaits the owner (report section "Decision for the owner"). Evidence: `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md` (every table GENERATED by `docs/perf/p608/p608_results_digest.py`, which byte-checks the frozen slot render against the archived `p608_reduced_summary.txt`), `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS_summary.csv`, `docs/perf/p608/results/p608-50292104770.tar.gz` (47712 bytes, 411 members, no binary, no stderr) + `docs/perf/p608/results/manifest.sha256.json` + `docs/perf/p608/results/README.md`. Estimator note: the slot tool takes the sefer median over the comparator's own 14 records while design §2.3.1 words it over all 28; the report's `estimator_sensitivity` block shows identical verdicts under both ("verdicts identical under both estimators in 14/14 cells"). **Do not repeat / revisit trigger (design §5):** do not re-run the same slot on the same configuration; remeasure if the `production` bundle at `Cargo.toml:561` changes after the slot commit; a second host is required before any statement stronger than "on the measured VM"; a criterion change (System gate vs context) re-opens the interpretation, not the measurement.
   > - **Update (2026-12-19, owner decision — see card 167, P610, PR 612; docs only, runtime and defaults unchanged; Status stays OPEN):** the owner decided the "System — gate or context?" question: the memory gate is mimalloc (P608 = A — the card's own premise "current default violates" did NOT confirm), and the sefer-vs-System peak-RSS comparison is addressed by CONFIGURATION of the existing memory-return engine, not as a System gate; the comparison lives in card 167 (P610 design, task #521 implementation). This card's Status stays OPEN — closing it (e.g. as "premise not confirmed") needs an explicit owner decision not made here.
   > - **Update (2026-12-20, task #540, P621 conditional carve-first implementation plan — docs only, no code, no measurement, no dispatch; runtime and defaults unchanged; Status stays OPEN):** `docs/perf/P621_CONDITIONAL_CARVE_FIRST_IMPLEMENTATION_PLAN.md` plans the conditional carve-first mode in three staged, opt-in PRs (S0 diagnostic-only mode + predictor + counters with no behavior change; S1 finite-window Stage-0 attempt in Conditional mode only; S2 segment credit budget with charged-segment identity/generation and confirmed-release credit return), chooses an additive public mode wrapper under the existing `carve-first` feature (no `Cargo.toml` edit for the production config surface; test wiring is owner option B without a manifest edit vs option A with a `Cargo.toml` edit + EV-1 price, P621 section 6.6 item 6), default Off and `production` unchanged, and pre-registers the confirmation slot before any data (arms `sefer[feature_off]`, `sefer_control`, `sefer_carve0`, `sefer_carve1`, `sefer_carve_cond`, `mi`, `sys`; control anchor window [0.98, 1.02] with up to two repeats; memory gate `mi`, `sys` context per 2026-12-19 owner decision; six primary G1 scenarios `grow64`, `growmix`, `regrow`, `grow1k`, `wild`, `phase` plus descriptive guards `large`/`vecgrow`; R26-4 mode/`config_conflicts_total()`/process-isolation oracles, R30-8 path-activation deltas, frozen outcome letters A/B/C/D). Current state quoted from code with file:line: unconditional carve-first exists as a bool-only process cell (`crates/core/sefer-registry/src/registry/carve_first_flag.rs:35-44,206-208`) and cold selection hooks (`crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:551-553,858-860`), four-outcome `CarveFirstOutcome` + `carve_first_magazine_attempt` (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_carve_first.rs:88-248`), and six bench-only `CARVE_FIRST_*` counters (`carve_first_flag.rs:50-99`); Conditional mode, per-class predictor, finite permission window, segment credit budget, charged-segment identity/generation, confirmed-release credit return and truthful Off/Unconditional/Conditional mode readback are NOT implemented. Numeric context quoted with file:line and not recomputed: `grow64` candidate/off 0.9113 [0.9044; 0.9183] and candidate/mi 1.1263 [1.0943; 1.1592] (`docs/perf/P419_CARVE_FIRST_RECHECK_RESULTS_generated.md:22`); `wild` candidate/off 1.0279 [1.0108; 1.0452] (`:25`); unconditional `wild` peak RSS 203147264 B / 193.7363 MiB, ratio 1.600326, +72.6758 MiB, breach YES (`:58`); P613 structural residual in `growmix`/`regrow`/`grow1k` (`docs/perf/P613_PEAK_RSS_RETENTION_SHARE_RESULTS.md:244,248-253`) is not assumed closable by carve-first (`:248-253`). Next trigger: the small D0 diagnostic slot (before S1), then S1/S2 implementation and the frozen confirmation slot; no default change is authorized; open owner questions are listed in P621 §6.6.
   > - **Update (2026-12-20, task #540 → S0 — P621 stage 0 implemented, code + tests, NO measurement, NO dispatch; opt-in only, default Off, `production` unchanged; Status stays OPEN):** S0 landed the observe-only conditional carve-first surface per the P621 plan: three-state `CarveFirstMode` (`Off`/`Unconditional`/`Conditional`) mode cell with first-config-wins publication + `CARVE_FIRST_CONFIG_CONFLICTS` on differing publications + legacy bool projection preserved (`crates/core/sefer-registry/src/registry/carve_first_flag.rs`), additive public `SeferCarveConfig`/`with_carve_config`/`dbg_carve_first_mode_readback` under the existing `carve-first` feature (`src/global/sefer_alloc` face), owner-only predictor side-table outside the pinned `HeapCore` (`crates/core/sefer-registry/src/registry/heap_core/alloc/carve_cond_predictor.rs`) with cold refill-miss eligible-miss/classifier counters (`CARVE_COND_*`, bench-internals only, Relaxed) — Conditional is OBSERVE-ONLY (no Stage-0 attempt selected; allocator decisions and block delivery unchanged in every mode, but Conditional changes the observable `CARVE_COND_*` counters and adds work on the cold refill path; zero cost is NOT claimed or established here — a separate IR check on CI is required). Judge side gained the `sefer_carve_cond` arm + fail-closed mode gate (`carve_first_mode_diag.rs`). Ghost protocol `P621`/scope `P621/carve-cond` inventory green; tests `tests/p621_conditional_mode_readback.rs` / `tests/p621_default_no_behavior_change.rs` (Option B, no `Cargo.toml` edit). Next triggers unchanged: the D0 diagnostic (freezes the streak-hint constant), then S1/S2 and the frozen confirmation slot; no default change is authorized.
   > - **Update (2026-12-20, S0 review fixes — docs/pins only, no behavior change; Status stays OPEN):** fallback caveat pinned: the shared fallback heap (`OWNER_ID_FALLBACK`, `0x7FFF_FFFE`) DOES route through the same cold refill dispatch and its refills call `note_reset`/`observe_refill_result` — soundness comes from `slot_index`'s range check (`carve_cond_predictor.rs:95-98`), not from fallback exclusion; the bounded effect is that fallback refills land in `CARVE_COND_ELIGIBLE_MISSES` but NEVER in `ALL_CARVE`/reuse, and no owner-change reset runs for the fallback (it is never claimed). D0-denominator caveat: `CARVE_COND_ELIGIBLE_MISSES` (any D0 denominator) INCLUDES fallback-heap refills while the numerator populations never do — the D0 diagnostic must filter by heap id or state the skew explicitly when freezing the streak hint (module doc `carve_cond_predictor.rs`, ghost-rules.json protocol P621 invariant I4, both updated in the same change).
   > - **Update (2026-12-20, task #540, S0):** follow-up: правила ghost-lint (R2) для новых функций P621 — `publish_carve_first_mode`, `publish_carve_first_mode_if_unset`, `carve_first_mode`, `carve_first_mode_readback`, `observe_refill_result`, `note_reset`, `clear_heap`, `note_would_verdict` отсутствуют в `rules` каталога (покрыты только scope `P621/carve-cond` и `P388/carve-first-flag`); срабатывание: следующий PR после S0; не добавлены в S0, потому что `ghost-lint` нельзя собрать и проверить локально.
   > - **Update (2026-12-20, task #543, P622 carve-first D0 diagnostic slot design — docs only, no code, no measurement, no dispatch; runtime and defaults unchanged; Status stays OPEN):** `docs/perf/P622_CARVE_FIRST_D0_DIAGNOSTIC_SLOT_DESIGN.md` designs and preregisters the small D0 diagnostic slot (P621 §6.4 `:235-239`; P453 §6 `:269-280`) to run on the S0 diagnostic-only binary (parallel task #504, NOT merged at this HEAD; all S0 artifact names by meaning, "per the actual S0 implementation"): four questions — (a) the `wild` RSS source (Small segment/refill vs Large/THP/faults, attribution share S_small with census/smaps/fault per-phase data), (b) detector prediction vs actual next-refill source (FP/FN fractions over the shared eligible-miss denominator, P621 §4.6 `:181`), (c) grow64-vs-mixed-reuse separation (accept-rate margin), (d) classification without extra search/clock/per-free write (source audit + cold-path Ir ratio ≤ 1.05). Frozen BEFORE any D0 data: three feature-on arms × n=5 diagnostic repeats × 6 scenarios = 90 diagnostic records plus the feature-off anchor pair (arms 1–2) × n=12 × 6 scenarios = 144 — 234 total, six one-scenario jobs one host each (feature-on block 3→4→5, then the anchor queue of twelve passes whose arm ORDER ALTERNATES per pass — odd passes 1→2, even passes 2→1, ABBA-style order rotation INSIDE the queue per the P610/P615 ABBA-block discipline `docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md:64` and the P453 rotation rule `docs/perf/P453_CONDITIONAL_CARVE_FIRST_DESIGN.md:195-198`, no interleaving — the rotation changes no record count), no pooling, no `mi`/`sys` arms; no ABBA TIME rounds for the feature-on diagnostic arms (no paired time claim there), while the anchor pair itself is paired — a two-sided Student-t interval on log ratios, df = 11; control anchor `sefer_control/sefer` time window [0.98, 1.02] informative-diagnostic with up to two repeats of the SAME definition (after two repeats the TIME part alone degrades to UNKNOWN — an explicit §4 AXIS that never changes a verdict — and that record returns to the owner as an advisory alongside a CONTINUE, per the corrected P615 precedent: its wild anchor failed 3/3 at n=20 with intervals centered below 1, `:504` intervals / `:506` counter statement) and a MANDATORY fail-closed reproducibility oracle redefined to what the feature-off pair actually has: deterministic counters identical and CENSUS deltas within a frozen ±1% on `sefer_control` vs `sefer` (the census hooks are gated on internals/bench-internals WITHOUT carve-first; the eligible-miss counter is carve-first-gated, P621 `:66`, and does not exist feature-off — its reproducibility is checked WITHIN each feature-on arm across its own five repetitions — deltas within ±7% of the per-arm median, tolerance derived from the P419 wild spread `docs/perf/P419_CARVE_FIRST_SLOT_RESULTS.md:82-90` (8339..8890, max/min ≈ 1.066); cross-arm deltas are diagnostic only, since the unconditional mode changes the refill source order (P621 `:68,:124`) and the denominator is each arm's own counter (P621 `:66,181`; P453 `:239-241`)); a reproducibility failure on the FIRST dispatch re-dispatches the same record per SS8(a), up to two repeats, then the slot is INVALID; stop-rule numbers (a) S_small < 0.50, (b) FP > 0.05 in wild/phase or FN > 0.10 in grow64 — computed at the S0-published provisional predictor threshold L0 (S0 must publish L0 and record raw per-miss streak lengths; L0 is provisional, "chosen by design, no data", owner-approved at S0 acceptance; the permission window W is a distinct later-S1 quantity, P621 `:79-87`), (c) margin < 0.50, (d) any hot-path write/extra scan or Ir > 1.05 — each threshold labeled "chosen by design, no data" or with its file:line basis; the frozen PROCEDURE deriving streak length L, permission window W and budget B from D0 distributions before S1/S2 and never from confirming-slot repeats (P453 `:224-226`), with the explicit RETURN-TO-OWNER sub-routes "L not found in 1..=64" and "cap reached", and the frozen provisional-L0 route: a (b)-FIRST STOP row with (a) not NO and (c) not NO reroutes to RETURN TO OWNER ("provisional L0 suspect" — a bad provisional threshold, not a proven mechanism failure) when the §3.2 L-scan finds a qualifying L ∈ 1..=64, while an (a)- or (c)-first STOP stands regardless of L; exhaustive outcome mapping INVALID > (d) > (a) > (b) > (c) with STOP / CONTINUE / RETURN TO OWNER rows and no uncovered case, machine-checked by the stdlib script `docs/perf/p622/p622_outcome_fold_check.py` added in this PR (27 = 19 STOP + 2 CONTINUE — exactly {YYY, MYY}: all-YES or (a)-MIXED-only, the latter not blocking CONTINUE — + 6 RETURN, (b)/(c) MIXED without NO; TIME=UNKNOWN only a flag on the CONTINUE rows; MIXED reserved for non-oracle coverage gaps — snapshot/package absence is INVALID, never MIXED); R26-4/R30-8 oracles fail-closed (oracle failure = slot invalid; S0 acceptance conditions incl. observation coverage of the outer depot-reload early-return path, P621 `:28,85,68`); fault counters/snapshots a PACKAGE requirement (absence = INVALID, not MIXED; the future D0 package adds judge code, not a docs-only edit); direct-GlobalAlloc judge layer with the mandatory installed-`#[global_allocator]` confirmation caveat (P621 §4.7 `:186`); P613 structural-residual constraint recorded (P621 §6.3 `:231`). Package plan §7 (p622 yml/tools/emul/fixtures after S0, 234 diagnostic records, ~few hours hosted, INFERRED from the P419 job shape `docs/perf/P419_CARVE_FIRST_SLOT_RESULTS.md:11`). Discrepancies stated, incl. the P453 `:217-218` "upper < 1" vs P621 §4.4 `:164` "≤ 0.90" grow64-improvement threshold conflict (unresolved, confirming slot must cite one) and the two distinct wild-breach quotations (slot ratio 1.5996 `docs/perf/P419_CARVE_FIRST_SLOT_RESULTS.md:67` vs recheck 1.600326 `P419_CARVE_FIRST_RECHECK_RESULTS_generated.md:58` — never pooled).
   > - **Update (2026-12-21, task #556, P621 S0b — S0 brought to the P622 D0 diagnostic-slot acceptance conditions, code + tests, no measurement, no dispatch; opt-in only, default Off, `production` unchanged, feature-off unchanged; Status stays OPEN):** S0b closes P622 §3.3/§5 for the conditional carve-first D0 diagnostic slot: provisional threshold `L0 = 4` published in `crates/core/sefer-registry/src/registry/heap_core/alloc/carve_cond_predictor.rs` (provisional, owner sign-off pending; single place to change) and readable via `SeferAlloc::dbg_carve_cond_streak_l0` + judge JSON `carve_cond_streak_l0`; the read-only would-verdict is recorded BEFORE `observe_refill_result` updates the streak; a 3x66 Relaxed `CARVE_COND_STREAK_HIST` histogram (rows 0 REUSE / 1 ALL-CARVE / 2 UNCLASSIFIED, columns = pre-refill streak saturated at 65, bench-internals only) with `SeferAlloc::dbg_carve_cond_hist_snapshot` and judge JSON `carve_cond_streak_hist` + `carve_cond_streak_hist_rows`/`carve_cond_streak_hist_cols` allows FP/FN/accept-rate recalculation at any L in 1..=64; eligible-miss counting moved to the outer `refill_magazine_miss` entry (plus `refill_magazine_slow_virgin`), so it covers every cold refill path in all modes including the outer depot-reload early return, and every branch (outer/inner depot reload = REUSE row 0, OOM/fallback heap = UNCLASSIFIED row 2 with conservative `would_reject` for the fallback heap, ordinary served refill = REUSE/ALL-CARVE row) records exactly one verdict and one histogram cell in Conditional mode; refill-path `note_reset` is Conditional-gated (zero predictor writes in Off/Unconditional; the claim-path owner-change reset is unchanged). New `tests/p621_s0b_refill_coverage.rs` is wired into the `test-p621-conditional-s0` row of `scripts/check-matrix.mjs` (seven files); `tests/p621_conditional_observe_counters.rs` updated for the published L0. The two P622 §2.4 counters ("forced reuse-first opportunities", "would-be window consumption") were not added (the histogram supplies the pre-reuse run-length distribution for W; forced-reuse-first would need an extra reusable-source scan forbidden by P453/P622 §6.4(d)). Default behavior and feature-off builds unchanged; owner sign-off on L0 = 4 is pending, then D0 can dispatch on this S0b binary.
   > - **Update (2026-12-21, task #558, P626 standing G1 slot design + package — docs/tooling only, no dispatch, no measurement, runtime and defaults unchanged; Status stays OPEN):** `docs/perf/P626_G1_STANDING_CPU_CLASS_DESIGN.md` preregisters, before any P626 data, the standing per-CPU-class G1 position of current production sefer vs mimalloc (design in that file; package `docs/perf/p626/`; manual-only workflow `.github/workflows/p626_slot.yml`, `workflow_dispatch` only). Verdict per (class, scenario, axis) from exactly the first n_min = 3 valid jobs in numeric run-id order; classes never mixed or pooled; validity per (job, scenario) independent of the outcome (time-valid = oracles passed AND anchor point in [0.94, 1.06] for that scenario; memory-valid = oracles passed); time FAIL = parity NOT shown, with a separate `slower-proven` mark when a selected job's lower bound is above 1.10. Five mandatory stop classes (8573C, 7763, 9V74, 6973P-C, 6975P-C) plus the optional EPYC 9V45 (never holds the stop condition); M = 80 dispatch cap; planner coverage 0.970069 and expected 43.1873 dispatches. Oracles O1-O4 + O5r are fail-closed (oracle failure = VOID, data not evidence). The package fixtures are synthetic and NOT data, never citable. No P626 results exist yet (the slot is dispatched manually); the P608 numbers in this card stay as they are.
   > - **Update (2026-12-22, tasks #558 and #566, P626 results; measurement only, runtime and defaults unchanged; Status stays OPEN):** `docs/perf/P626_G1_STANDING_CPU_CLASS_RESULTS.md`, 49 valid jobs of the shipping build. Memory against `mi`: no violation on 8573C, 7763, 9V74, 6975P-C and 9V45. Time not within 1.10: `wild`, `phase` and `growmix` on all three AMD classes, `regrow` on 9V74 and 9V45. The remaining F cells (`grow64` on four classes, `growmix` on 6975P-C, `phase` on both Intel classes) lie near the bound, where the unmeasured code-layout spread (up to 13.6 % for `grow64` on 6975P-C) decides. Next trigger: a slot that links every round in a different section order, and an attribution of the `wild` gap.
   > - **Update (2026-12-21, task #548, P621 ghost-lint R2 rules + fixtures — catalog/fixtures/docs only, no production code, no behavior/default/`production` change, no measurement, no dispatch; Status stays OPEN):** added R2 rules `p621/mode-publish` (`publish_mode_impl`, the shared settle behind the atomic-free `publish_carve_first_mode` forwarder), `p621/mode-default-if-unset`, `p621/mode-query`, `p621/mode-readback`, `p621/predictor-observe` (`observe_refill_result`) and `p621/predictor-reset` (`note_reset`) to `docs/verification/ghost-rules.json`, with selftest fixtures under `tests/ghost_lint_fixtures/p621_*` (accepted excerpt plus mutants for weakened/changed ordering, second settle, extra write, missing write); `publish_carve_first_mode`/`clear_heap` are atomic-free forwarders covered through their callees and `would_verdict`/`cond_miss_begin` are read-only observe-only diagnostics with no rule; P621 prod list/reason and generated `docs/verification/GHOST_INVENTORY.md` updated; ghost-lint binary not built locally (CI `ghost-guard` verifies `check`/`selftest`).
   > - **Update (2026-12-22, task #559, P611 C1 `flush-mix` pre-check package — code, tools and manual workflow, no dispatch, no measurement, defaults and `production` unchanged; Status stays OPEN):** `docs/perf/p611/README.md` holds the frozen criteria (growmix saving >= 20 Ir per overflow flush; wild and phase growth <= 5 bp) and the removal list for a NO-GO. The Ir comparison uses the shipping builds `production` and `production flush-mix`, not `bench-internals` builds, whose base lookup is instrumented. Next trigger: dispatch `.github/workflows/p611-flush-mix-precheck.yml` after the merge.
   > - **Update (2026-12-22, task #564, P627 design and package; no dispatch, no measurement, runtime and defaults unchanged; Status stays OPEN):** `docs/perf/P627_G1_LAYOUT_RANDOMIZED_STANDING_DESIGN.md` preregisters the G1 standing with a different link order in every round, for current `production` and for unconditional `carve-first`, both without `bench-internals`. Stop: four CPU classes covered or 40 dispatches. If `grow64` passes for `production`, the conditional carve-first work (P621 S1/S2, P622 D0) has no G1 target left. Next trigger: dispatch after the merge.
   > - **Update (2026-12-21, task #555, P622 carve-first D0 diagnostic slot code package — code + tooling + workflow, NOT dispatched, NO measurement, runtime and defaults unchanged; Status stays OPEN):** task #555 implemented the code package per `docs/perf/P622_CARVE_FIRST_D0_DIAGNOSTIC_SLOT_DESIGN.md` sections 2-8: judge per-phase D0 capture (`examples/g1_wild_judge/p622_d0_diag.rs` hooked from `phase_diag::mark` boundary / `pre_timer_diag::begin` / `record_tail::print_record` appending the `,"p622_d0":{...}` JSON fragment (Linux; `null` non-Linux), `grow1k` added to the phase diag in `phase_diag.rs` gated by the new flag, census accessor `SeferAlloc::dbg_current_segment_state_reconciliation` in `src/global/sefer_alloc/sefer_config.rs`, fail-closed exit 2 on counter decrease / missing boundary snapshot / truncated phase list; capture gated by the NEW build-time flag `WJ_P622_D0_DIAG` on top of `WJ_PHASE_DIAG` and `internals` + `bench-internals` — older `WJ_PHASE_DIAG`-only builds stay byte-identical and an arm outside the D0 arm list fails closed in `begin`), `docs/perf/p622/` tooling (`p622_slot_tools.py` validate/reduce/absorb/smoke/machine/source-audit + `--selftest`/`--emul`, reusing the frozen `p622_outcome_fold_check.py`; `p622_ir_check.py` INCLUSIVE Ir of the whole cold refill path rooted at `refill_magazine_miss` per eligible miss over callgrind profiles (predictor self Ir descriptive only); `p622_slot_fixtures.py` + 19 SYNTHETIC not-measured fixtures; `p622_slot_shell_emul.py` running the real yml blocks against a stub judge; README), manual-only `.github/workflows/p622_slot.yml` (`workflow_dispatch` only; 6 one-scenario jobs x 39 records = 234; a wild-job-only Callgrind step per design addendum §11 producing paired callgrind profiles, `ir-record-*.json` and `ir_check.json` inside the uploaded artifact; feature-on block order 3->4->5 x 5 reps; 12 alternating anchor passes 1->2 / 2->1; machine snapshot in `$RUNNER_TEMP` before checkout (P624 lesson); `set -euo pipefail`; retention 30 days), L0 read from records (`carve_cond_streak_l0`, never hardcoded in the analysis; provisional 4 in `carve_cond_predictor.rs`, owner sign-off pending), and four explicit gaps NOT substituted (W event order; B would-be-window replay; the two section 2.4 counters "forced reuse-first opportunities" / "would-be window consumption"; `CARVE_COND_SERVES`). These gaps do NOT enter the (a)-(d) stop rule or the fold verdict: W and B are the design-section-3.2 constants frozen only on the CONTINUE branch (design section 4 rule 2, owner sign-off section 8 item 2); the stop rule uses S_small, FP/FN, margin, source audit and Ir only. No dispatch, no measurement, no default change, `production` unchanged.
   > - **Older Update lines:** see `docs/perf/OPEN_ITEMS_ARCHIVE.md`, section "Card 164 — superseded Update lines (moved from OPEN_ITEMS.md on 2026-12-19)" (§ A164).

165. **[A] P609 — realloc x2 warm gap of sefer against mimalloc through the installed `#[global_allocator]`: cause not established; the P609 diagnosis design (PR 605) preregisters a 4-arm slot with frozen criteria C1–C5.** (Filed 2026-12-19, task #517; `P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md`; underlying evidence `P454_P410_GLOBAL_ALLOCATOR_RESULTS.md`.)

   > **Current state**
   > - **Status:** OPEN — the warm x2 gap of `sefer` against `mi` (and its cold-x2 sign inversion) is measured but its cause is NOT established (P454: "not investigated here", `docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS.md:222`); the P609 design (PR 605, merged; design only — no measurements, no dispatch, no code, runtime and defaults unchanged) preregisters the diagnosis. Defaults unchanged: the `huge_page_realloc_min_bytes` knob stays opt-in, the default remains None — the P454 owner decision, quoted at `CHANGELOG.md:42` ("no default recommendation — the `huge_page_realloc_min_bytes` knob stays opt-in, the default remains None (unchanged)"); the closed item 161 (P337/P410 knob decision, task #475) lives in `docs/perf/OPEN_ITEMS_ARCHIVE.md` (§ at line 2520).
   > - **Current number-or-verdict:** numbers verbatim from the P454 GENERATED blocks / `docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS_summary.csv` (timing run `50249790312`, one host per job, 80 paired reps, hosts never pooled): warm x2 `sefer/mi 2.8921 [2.7837; 3.0047]`, `sefer_rmmin1/mi 1.3650 [1.3129; 1.4191]`, `sefer_rmmin1/sefer 0.4720 [0.4671; 0.4768]` (GENERATED `ratios_realloc_x2_warm`, report lines 98-100); cold x2 `sefer/mi 0.5880 [0.5726; 0.6039]` (GENERATED `ratios_realloc_x2_cold`, line 64); `phase` guard `sefer/mi 1.1943 [1.1863; 1.2024]` (GENERATED `ratios_phase`, line 172). The rmmin1 knob recovered about half of sefer's warm time (0.4720) but only about a quarter cold (`sefer_rmmin1/sefer 0.7622 [0.7502; 0.7743]`), and never activated on x1p25/phase (0/80) — the warm-vs-cold asymmetry of BOTH the gap and the knob effect is the fact any causal account must explain. The cause is not established.
   > - **Next trigger:** implement the P609 slot (task #516): one new example arm `p609_global_allocator_sefer_hpbmin1` (`huge_page_block_min_bytes(1 << 20)` ONLY, realloc knob untouched) + `docs/perf/p609/p609_slot.yml` in the frozen P454 slot format — 4 arms (`sefer`, `sefer_rmmin1`, `sefer_hpbmin1`, `mi`) x 3 scenario jobs (`realloc_x2_warm` primary; `realloc_x2_cold`, `realloc_x1p25` controls; `phase` NOT rerun), per-rep observer oracles O1-O3 (O3 count corrected by the parent re-check from 17 to the workload-derived 16 for both x2 scenarios, derived from `chain_sizes`, not stated), with the decision criteria C1-C5 frozen BEFORE any data (C1 destination-span THP policy via the global minimum; C2 cache-inherited policy asymmetry; C3 missed in-place growth; C4 fresh-reservation cost on cache miss; C5 residual — no default change is authorized by ANY outcome). Then dispatch and package the results. Ranked hypotheses H1/H1b (THP policy of destination spans, fresh-span vs cache-inherited), H2 (not-taken in-place growth), H3 (fresh-reservation cost on Large-cache miss), H4 (per-step drains, ranked low — identical cold vs warm); H5/H6 are refuted-by-code; H7 (mimalloc internals) is UNKNOWABLE in this repo (`libmimalloc-sys` from crates.io, not vendored).
   > - **Evidence:** `docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS.md` + `docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS_summary.csv`; design `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md` (PR 605).
   > - **Update (2026-12-19, task #516, P609 slot results — measurement-only, runtime and defaults unchanged; Status stays OPEN):** the slot ran on the disposable carrier `p726-p609-slot-run1-20261219` (slot commit `e2e47b8cc5da8e247054a7d8e3ca12abf10e5e06` = archived tag `archive/p726-p609-slot-run1-20261219`; source = origin/main `f6f40e14cec623fe1569c1b4f853d2f0d43a4703`, PR #611 merge; the two trees are distinct; the carrier differs from the source ONLY in `.github/workflows/g1-leafpool-paired.yml`); three ONE-HOST jobs, hosts never pooled: `realloc_x2_warm` (primary, run `50550668594`, AMD EPYC 9V74), `realloc_x2_cold` (control, run `50550691100`, AMD EPYC 7763), `realloc_x1p25` (control, run `50550713661`, Intel Xeon Platinum 8573C); 80 paired reps x 4 process-isolated arms through the installed `#[global_allocator]`, seed `rep * 7 + 3`, all oracles green (320/320 records per job). Warm x2 (numbers verbatim from the GENERATED blocks of `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md`): `sefer/mi 2.8516 [2.7625; 2.9435]`, `sefer_hpbmin1/sefer 0.5121 [0.5069; 0.5173]`, `sefer_hpbmin1/sefer_rmmin1 0.9762 [0.9658; 0.9868]`, `sefer_rmmin1/sefer 0.5246 [0.5200; 0.5291]`; cold `sefer/mi 1.1843 [1.1548; 1.2145]`; x1p25 `sefer/mi 0.3546 [0.3424; 0.3671]`; median peak RSS sefer 5.1 MiB / rmmin1 7.1 / hpbmin1 7.1 / mi 20.6 (warm); median AnonHugePages sefer 0 KiB vs 4096 KiB in BOTH knob arms on both x2 jobs (coverage proxy, NOT a fault count); census medians identical across Sefer arms (realloc_calls 16, inplace 3, move_dest_large_realloc_move 2, fresh-advice attempts sefer 0 / rmmin1 1 / hpbmin1 1). Decision BY THE PREREGISTERED LETTER (thresholds frozen before data, not fitted): **C1 does NOT fire** — two of its three components hold (hpbmin1/sefer upper 0.5173 <= 0.60; AnonHugePages sefer 0 vs hpbmin1 4096 KiB) but its interval-coverage component fails (1.0 is NOT inside [0.9658; 0.9868]); C2 does not fire (warm sefer census 0.0 vs cold 0.0); C3 does not fire (inplace == 0 in 0.000 of warm sefer reps); C4 does not fire; **C5 residual** — the cause is NOT established to be in the design's enumerated sefer-side mechanisms, and the descriptive picture (knob convergence hpbmin1 ~0.512 vs rmmin1 ~0.525 vs sefer 1.0; sefer THP coverage 0 KiB) is recorded as OBSERVATIONS, NOT as an established cause. Two slot-tool defects found by this run and FIXED in `docs/perf/p609/p609_slot_tools.py` (frozen thresholds and all verdicts untouched): the post-dispatch identity step compared sha256sum-format PATHS against bare binary names, so ALL THREE CI jobs concluded `failure` on that step (every earlier step was green; artifacts uploaded with `if: always()`); the fixed tool (basename parsing, still fail-closed on duplicates/extra/missing/non-hex, counterfactuals in `--selftest`) re-evaluated OFFLINE on the same artifact bytes passes for all three jobs — the failure status is recorded honestly, not masked; and the C1 print line hard-coded "covers 1.0" while the criterion LOGIC always checked coverage correctly (print-only fix; the digest's recomputation matches the archived runner summaries byte-for-byte except that one C1 print line on the warm job). Report + GENERATED blocks `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md`; digest `docs/perf/p609/p609_results_digest.py`; archive + `manifest.json` + `sidecars.sha256` under `docs/perf/p609/results/`; summary CSV `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS_summary.csv`. **Next trigger:** C5 fired (residual) — per the design, the residual goes to the owner with the archived per-rep counter table as the input; the letter-vs-picture divergence of C1 (descriptive convergence but interval upper 0.9868 < 1.0) is exactly the kind of question the design says an owner must decide BEFORE any next preregistration (a re-worded C1 letter is a NEW preregistration, not a re-run); what to run next, and whether any residual mechanism is proposed, is the owner's decision — this card is NOT closed.
   > - **Update (2026-12-20, task #528, P616 realloc x2 warm residual gap readout from the archived P609 diagnostics — analysis-only, NO new measurement, NO code, NO dispatch, runtime and defaults unchanged; Status stays OPEN):** `docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md` (+ summary CSV, digest `docs/perf/p616/p616_diag_readout.py`, `--check`/`--selftest` PASS; reads ONLY the committed `docs/perf/p609/results/` archive verified per file against `manifest.json`/`sidecars.sha256`, imports the frozen `p609_slot_tools` by path, decompresses raw JSONL.gz into a temp dir, cross-checks the recomputed reduce against every archived `slot_summary-<scenario>.md`: warm 1 line differs — exactly the C1 print line, verdict identical; cold/x1p25 byte-identical). Numbers below are quoted verbatim from the GENERATED `inventory`/`deltas`/`residual` blocks of the report: split fields needed for the kernel/fault-vs-user-space split `user_ms` 0/960 records, `kernel_ms` 0/960 records, `faults` 0/960 records; warm `sefer_hpbmin1/sefer 0.5121 [0.5069; 0.5173]`, `sefer_hpbmin1/mi 1.4602 [1.4139; 1.5081]`, `sefer/mi 2.8516 [2.7625; 2.9435]`, `sefer_rmmin1/sefer 0.5246 [0.5200; 0.5291]`; path census identical across the three Sefer arms in 80/80 reps on every counter field, `sefer_hpbmin1 - sefer` deltas `anon_huge_pages_kib` +4096 KiB, fresh-advice attempts +1 per rep, `realloc_calls` +0; `sefer_hpbmin1 - mi` median-of-arm `ns_per_op` difference +11409.1 ns/op; threshold lines: `sefer_hpbmin1/sefer` upper 0.5173 <= 0.90 (substantial improvement), `sefer_hpbmin1/mi` upper 1.5081 > 1.10 (remaining gap substantial); `config.config_conflicts_delta` and `config.tuple_conflicts_delta` are 0 in 720/720 Sefer records. Preregistered verdict from the GENERATED `residual` block: **outcome Z — data insufficient** (`user_ms` absent from the P609 record form, first missing rep 1 arm sefer) — the archived P609 diagnostics cannot attribute the residual to the kernel/fault path or to user space; next step is a NEW preregistration (P617-style) adding `user_ms`/`kernel_ms`/`faults` deltas for ALL FOUR arms (including a rebuilt same-shape `mi` diagnostic arm), no `Cargo.toml` edits, existing handles `sefer`/`sefer_rmmin1`/`sefer_hpbmin1` plus CAND-1/CAND-2/CAND-3 as hypothetical experimental arms only, substantial = >= 10% on the UPPER bound, collection emulator as in P610/P615. Flag inventory: both THP minimum handles (`huge_page_block_min_bytes`, `huge_page_realloc_min_bytes`) are ALREADY public and documented (`alloc-decommit` production feature) — no new flag is justified by the data; candidate hypotheses CAND-1 `realloc_advise_on_cache_hit`, CAND-2 `thp_below_min_pin`, CAND-3 `realloc_move_span_segments` each carry a full Documentation plan (hypothesis, not measured, default = today); documentation gaps of the existing handles listed in the report (README rows `README.md:652,706` unclosed `**`; no `docs/USER_FLAGS_AUDIT.md` row for `huge_page_realloc_min_bytes`; no second-publication conflict test for it; conflict-counter name missing next to the knobs). NOT established: the cause of the warm x2 gap, the kernel/user split, mimalloc internals, any CAND effect, any default change. Do not repeat: re-deriving this readout from the same archive (use `--check`); rerunning the P609 four-arm x three-scenario matrix as a standalone question.
   > - **Update (2026-12-20, task #531, P617 realloc x2 warm kernel/fault split slot design — design/docs only, NO measurement, NO code, NO dispatch, runtime and defaults unchanged, Cargo.toml untouched, perf(runtime) not used; Status stays OPEN):** `docs/perf/P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_DESIGN.md` (parent card 165; follows the P616 outcome Z, `docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:252-256,318`). Answers the split question from code and archived numbers only: exact `minflt`/`majflt` deltas over the timed window ARE computable via `/proc/self/stat` fields 10/12 (std-only, no `Cargo.toml` edit; the same exact counters as `getrusage`), but the kernel/user time split of the P609 single 16-realloc warm window is NOT computable: the window medians are 418,094 ns (`mi`) to 1,212,816 ns (`sefer`), 4.2-12.1% of one 10 ms `USER_HZ` tick (`docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:103-106`), and the whole `sefer_hpbmin1 - mi` residual is +11409.1 ns/op / +205364 ns per rep (`:170-173`) = ~16.4 ms across all 80 reps, below 2 ticks; `clock_gettime(CLOCK_THREAD_CPUTIME_ID/CLOCK_PROCESS_CPUTIME_ID)` via `extern "C"` (no new dependency) gives ns total CPU time but not the user/kernel split; a repeated window (new scenario `realloc_x2_warm_repeat`, R=512 chains per timed window inside one process) makes the ticks resolve (~21-62 ticks/rep, upper-bound estimate) but is a DIFFERENT regime: Job R builds its sefer arms as `_b4m` binaries — the exact P609 configs plus `budget_bytes(4 MiB)` (const knob) — giving per chain 1 hit + 1 fresh + 1 release (the P609 window composition; plain repetition was REJECTED — chains 2..R would double-hit resident deposits: 0 fresh, kernel ≈ 0; `budget_bytes(0)` rejected — 2 fresh + 2 releases; `mi` unchanged, no knob) with the composition frozen as oracle O2 (knob-arm fresh-advice == 1 per chain in BOTH jobs; a missing hit leg is descriptive-only via per-chain faults), all under the frozen regime-shape gate (X/Y scoped to the repeated regime). Frozen P617 slot: two one-host jobs, no cold/x1p25 rerun — Job W = the exact P609 `realloc_x2_warm` window (v2 record, exact faults, total CPU, P609 reproducibility control `sefer_hpbmin1/sefer 0.5121 [0.5069; 0.5173]`, `sefer_hpbmin1/mi 1.4602 [1.4139; 1.5081]`, `sefer/mi 2.8516 [2.7625; 2.9435]` from P616:163-168) and Job R = `realloc_x2_warm_repeat`; arms `sefer`, `sefer_control` (P615 section 3/8(a) control anchor, window [0.98,1.02], up to two repeats of the same definition then UNKNOWN), `sefer_rmmin1`, `sefer_hpbmin1`, rebuilt same-shape `mi`; 80 paired reps x 5 arms = 400 records/job (800 total), seed `rep*7+3`; CAND-1/2/3 are NOT arms here (checked against code: none is a constant of the existing public API; separate design/slot only if outcome X). Frozen criteria: substantial = >= 10% on the conservative UPPER bound (<= 0.90), gap substantial > 1.10, parity <= 1.10; X iff kernel-time share of the `sefer_hpbmin1 - mi` residual lower bootstrap bound >= 0.50 with adequacy (>= 100 ms/arm, CI width <= 0.20) and the per-chain regime-shape gate plus the O2 composition oracle (fresh-advice == 1 per chain); Y iff upper bound < 0.50 (user-space lever class, separate design); Z' iff any gate fails / interval covers 0.50 (split still not computable; hand options to owner); D iff in-run Job W contradicts P609 (four triggers: any of the three ratio thresholds, or the control anchor outside [0.98,1.02] after the two repeats; D is evaluated FIRST and suppresses X/Y/Z'; host-class caveat pre-stated, not breakage); no default change authorized by any outcome. Documentation plan per CAND (rustdoc units/range/default/cited trade-off, README row + when-to-use, CHANGELOG, three tests incl. config-conflict counterfactual, acceptance checklist, USER_FLAGS_AUDIT row, opt-in only; EV-1 feature-edit price only if a new cargo feature is used). Code plan (separate task, NOT this PR): ZERO edits to existing P609/P454 example files (old arms JSON byte-identical by construction); new `examples/p617_global_allocator_shared/{sefer_judge,mimalloc_judge,proc_stats}.rs` + auto-discovered `examples/p617_global_allocator_{sefer,sefer_rmmin1,sefer_hpbmin1,mimalloc}/main.rs` cfg-stub roots (Cargo.toml untouched, no new [[example]]); `docs/perf/p617/` package (p617_slot.yml with workflow_dispatch inputs runner/seed, p617_slot_tools.py importing frozen p609/p610 tools, fixtures, README, p617_slot_shell_emul.py: RESULT-preamble + block-local positions 1..5 + order.txt arm order + identity-by-basename, --emul by path). Risks named: entry point = installed `#[global_allocator]` via std::alloc only; one host per job, never pooled; THP state recorded; mimalloc internals unobservable; diagnostics mechanism evidence; quantization; repeated-window regime risk, regime-shape gate and X/Y regime scoping. Do-not-repeat/revisit in the design section 6. No new card filed; card 165 carries this Update.
   > - **Update (2026-12-20, task #539, P617 realloc x2 warm kernel/fault split slot package — slot ready, NOT dispatched, NO measurement, runtime and defaults unchanged, `Cargo.toml` untouched; Status stays OPEN):** new package `docs/perf/p617/` (`p617_slot.yml` manual-only workflow_dispatch with inputs `runner`/`seed`, two one-host jobs: Job W `realloc_x2_warm` and Job R `realloc_x2_warm_repeat`; `p617_slot_tools.py` validate/reduce/collect/identity/gen-fixtures/`--selftest`/`--emul`, imports the frozen p609/p610 tools by path; `p617_slot_shell_emul.py`; deterministic synthetic fixtures (NOT data) for X, Y, Z'-coverage/coarse/transfer, D, control fail, void, v1-schema and fault-decrease rejection; README) plus new auto-discovered example roots `examples/p617_global_allocator_{sefer,sefer_rmmin1,sefer_hpbmin1,mimalloc}/main.rs` and Job R `_b4m` twins over the new shared v2 judge copy `examples/p617_global_allocator_shared/{sefer_judge,mimalloc_judge,proc_stats}.rs` (schema `p617-global-allocator-record` v2; exact `/proc/self/stat` minflt/majflt/utime/stime and Linux `clock_gettime(CLOCK_THREAD/PROCESS_CPUTIME_ID)` outside the timed window; `window.cache_budget_bytes`; repeated `realloc_x2_warm_repeat` R=512 in Job R; `_b4m` = exact P609 configs + `budget_bytes(4 MiB)`; `mi` rebuilt same-shape v2 record) with ZERO edits to existing P609/P454 example files (old arm JSON stays byte-identical by construction). Frozen per design: 5 arms (`sefer`, `sefer_control`, `sefer_rmmin1`, `sefer_hpbmin1`, `mi`) x 80 paired reps per job, seed `rep * 7 + 3`, rotation `(rep + job_index + k) % 5`; oracles O1-O4 (config/budget readback 268435456 Job W / 4194304 Job R / null mi; knob-arm fresh-advice == 1 per chain; derived path census 16*repeat / 5*repeat; v2 fields + same-rep pairing); split statistic `S = 10 ms * sum(d_stime_ticks) / sum(d_wall_ns)` with deterministic paired bootstrap (10,000 resamples, seed 617), adequacy >= 100 ms and CI width <= 0.20, regime-SHAPE gate, repeated-window residual upper > 1.10, control anchor [0.98, 1.02]; D evaluated FIRST and suppresses X/Y/Z'; X iff S_lo >= 0.50, Y iff S_hi < 0.50, else Z'; X/Y scoped to the repeated regime; no outcome changes any default. Gates on this package: `p617_slot_tools.py --selftest` PASS (14 checks incl. byte-equality fixture drift guard and both sides of every threshold) and `p617_slot_tools.py --emul` PASS (both scenarios, collect -> validate -> identity -> reduce rc=0, 3 fail-closed negatives). NOT dispatched; NOTHING measured. Next trigger: owner manual one-shot dispatch of `p617_slot.yml` (two one-host jobs) and `reduce --both` on the two downloaded raw files.
   > - **Update (2026-12-20, task #542, P617 judge O3 census fix — docs/judge fix only; Status stays OPEN):** run `50677777549` invalid — both jobs failed fail-closed on oracle O3 before any statistics were read or computed (+4 `realloc_calls` per window from the judge's own in-window `proc_stats::sample()` read, `parse_stat` `Vec<&str>` growth, exactly 960 bytes); judge read order fixed in `examples/p617_global_allocator_shared/sefer_judge.rs` (counters immediately after the timed region, proc_stats snapshot after them — judge binaries change); the O3 expectation is derived from code (`chain_sizes`), not fitted to data; run 2 dispatch required after merge; slot constants, criteria, outcome letters and the control anchor unchanged.
   > - **Update (2026-12-21, task #542, P617 realloc x2 warm kernel/fault split slot results — measurement-only results package, runtime and defaults unchanged; Status stays OPEN):** the P617 slot is executed: run 1 (`50677777549`) INVALID per the task #542 judge O3 census defect (fixed in PR 641), then 3 VALID runs — run `50691168885` plus two repeats of the same slot definition per SS8(a). Outcome letter D by the frozen priority (D evaluated FIRST and suppresses X/Y/Z'): Job W control anchor `sefer_control`/`sefer` outside the frozen window [0.98, 1.02] in all three runs, SS8(a) exhausted (two same-definition repeats, then the letter stands); the D trigger is the in-run contradiction with P609 (host-class caveat pre-stated, not breakage). No split letter is issued at D (had D not fired, Job R would have been Z'). Defaults and THP handles NOT changed by the outcome. Report `docs/perf/P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_RESULTS.md` (data `docs/perf/p617/results/`, digest `docs/perf/p617/p617_results_digest.py`). Open owner question recorded, not decided: re-reading the scope of D and archiving >2 MiB uncompressed.
   > - **Update (2026-12-21, task #545, P624 P617-v2 balanced-order, CPU-oracle, R=1024 split slot design — docs-only, NO measurement, NO code, NO dispatch, runtime and defaults unchanged; Status stays OPEN):** `docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md` preregisters the NEXT slot (P624, a v2 of the P617 split question); P617's archived letter D is NOT redefined (3/3 valid runs stand; P615 rule: primary = first valid dispatch, repeats never replace, R-B NOT adopted). Premises verified from the committed P617/P609/P615 archives by `docs/perf/p624/p624_order_audit.py --check` (exit 0; recomputes every §1 data number): P617 rotation `(rep+job+k)%5` placed `sefer_control` after `sefer` in 64/80 reps vs before in 16/80; Job W anchor split 0.9370 [0.9164;0.9580] / 0.9385 [0.9177;0.9597] / 0.9616 [0.9383;0.9854] (after, 64/80) vs 1.0393 [0.9630;1.1215] / 1.0104 [0.9489;1.0759] / 1.0343 [0.9627;1.1112] (before, 16/80), all 0.9566/0.9524/0.9757 outside [0.98,1.02] (3/3 runs; order-balanced 0.9868/0.9738/0.9973); Job R (R=512) attenuated 0.9977/0.9992/0.9991 vs 0.9994/0.9983/0.9957 (all 0.9981/0.9990/0.9984); same later-faster shift on `sefer_hpbmin1/sefer_rmmin1` (0.9144/0.9142/0.9118 vs 0.9954/0.9834/1.0117); P609 has no identical-binary pair (4/4 arms, no `sefer_control`; position-normalized GM 0.99562/0.99408/0.99777/1.01264, 80/80 per position) so the anchor-like effect is not measurable there; P615 ABBA: 10/20 each order in 12/12 jobs, mean log shift +0.0028, after>before 6/12, anchor PASS 7/12 (5/12 fail wide around 1.0). D(ii) fires on EPYC 7763 in the archived runs (OBSERVED: Job W `sefer_hpbmin1/mi` 1.0286/1.0040/1.0089, uppers 1.0547/1.0298/1.0352 <= 1.10, 3/3 runs); independent-of-anchor firing is INFERRED from order-balanced point estimates 1.0089/1.0025/0.9837 (no order-balanced interval computed), vs the P609 warm reference 1.4602 [1.4139;1.5081] measured on EPYC 9V74. Job R adequacy at R=512: per-arm medians min 58.9/129.4/55.6 ms (3/3 runs; 80/80 records per arm) -> R_min = 922 (from the unrounded median minimum ≈ 55.56 ms; 55.6 is the rounded display); R=1024 projects min 117.8/258.8/111.1 ms (3/3 >= 100 ms, INFERRED). CPU classes over the 21/21 archived jobs (P609 3/3 + P615 12/12 + P617 6/6): 8573C 7/21 (33.3%), 7763 6/21 (28.6%), 9V74 3/21 (14.3%), others 5/21 (23.8%); largest class not more than a third; expected attempts 21/7 = 3.0 (8573C), 21/3 = 7.0 (9V74); P(VOID at cap 10) = (6/7)^10 = 0.2141 (9V74), (2/3)^10 = 0.0173 (8573C). Frozen design: ABBA order per `p601.order_for` (every arm each position 16/80, every pair 40/80 each order, anchor adjacency 32/80 + 32/80, non-adjacent 16/80; rotation and warm-up-launch rejected with numbers), frozen CPU class `AMD EPYC 9V74 80-Core Processor` with O5 (first step of each job before build/measurement, fail-closed, only that job re-run, cap 10 attempts per job, cap exhausted -> VOID, artifact `machine.txt` equality, conclusion valid only for that class), D(i)-(iv) and the P609 same-class reference triple (0.5121 [0.5069;0.5173], 1.4602 [1.4139;1.5081], 2.8516 [2.7625;2.9435]) kept (if the class changes D(ii) becomes descriptive-only), Job R R=1024 (O2 fresh-advice == 1024/record, O3 realloc_calls 16384, inplace+move 5120, ops 18432), anchor window [0.98,1.02] + up to two repeats kept, O1-O4 preserved + O5 added, explicit outcome table VOID (non-letter: oracle/package failure or O5 cap exhausted) > D (first, suppresses X/Y/Z') > Z' prerequisites > X (S_lo >= 0.50) / Y (S_hi < 0.50) / Z' (MID), no new letters, machine-checked by `docs/perf/p624/p624_outcome_fold_check.py --check` (exit 0: 4608 = 3072 VOID + 1440 D + 94 Z' + 1 X + 1 Y; valid rows 1536 = 1440 D + 94 Z' + 1 X + 1 Y); storage per owner decision 2 (per-FILE uncompressed size literal CLAUDE.md, P613/P617/P619 not redone — P617 fits: max member 946151 B < 2 MiB, 6/6 archives; future packers check every file, > 2 MiB out of archive with sha256/size/command/excerpt <= 200 KiB + persistent full log), no defaults/allocator code changed. Open sign-off items: frozen class 9V74 + cap 10, P609 same-class reference, R=1024, outcome table/letters, storage reading, anchor/D triggers.
   > - **Update (2026-12-21, task #546, P624 Revision 2 class-stratified design amendment — docs-only, NO measurement, NO code, NO dispatch, runtime and defaults unchanged; Status stays OPEN):** owner decision 2026-12-21 on the CPU class («нужно вести логи на всех процессорах и прогоны вести на попавшихся; если можем заказать какие-то — на всех по очереди прогнать») REJECTS Revision 1's frozen `AMD EPYC 9V74` class, O5 fail-closed retry and attempt cap; no P624 data existed, so `docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md` carries Revision 2 with a was->became change table (old formulations kept). O5r: first step of each task records `machine.txt` (CPU model from `lscpu`/`/proc/cpuinfo`, vCPU count, flags, microcode if available, kernel, THP, NUMA, runner image name as data); fail-closed ONLY on class undefined/unparsed -> task VOID; no class retry, no attempt cap. Per-class stratification: normalization rule (trim, strip trailing ` (<N> logical cores)`, collapse whitespace, case-sensitive) verified on the same 21 archived tasks -> 6/6 classes (8573C 7/21, 7763 6/21, 9V74 3/21, 6973P-C 2/21, 6975P-C 2/21, 9V45 1/21; case-fold collisions 0/6); letter computed separately per class only from that class's valid tasks (mixing classes forbidden); n_min = 3 valid tasks per class (SS8(a): 1 primary + up to 2 repeats; plus >=1 valid Job W and >=1 valid Job R task) else "insufficient data" (no letter); divergent letters = result "depends on class"; the P609 reference is needed ONLY by trigger D(ii) and exists ONLY for class EPYC 9V74 (D(ii) trigger ONLY in class 9V74, descriptive-only elsewhere), while D(i), D(iii), D(iv) do NOT use the P609 reference and are active in EVERY class; outcome table VOID > D > Z' > X/Y unchanged and applied within each class; fold machine check now 2 class axes x 4608 = 9216 evaluations, EPYC 9V74 3072 VOID + 1440 D + 94 Z' + 1 X + 1 Y, other class 3072 VOID + 1344 D + 188 Z' + 2 X + 2 Y (`p624_outcome_fold_check.py --check` exit 0). Coverage dispatch plan: hosted runner label ubuntu-latest (existing slot workflows use `runs-on: ${{ inputs.runner }}` / ubuntu-latest; CPU choice on hosted runners NOT verified from repo), max M = 60 dispatches, early stop when all 6 target classes (all classes observed in the 21 archived tasks) reach n_min=3 valid tasks; conditional i.i.d. p=k/21 model (nonstationary estimate, not a guarantee; 2 task draws per dispatch): P(all 6 covered by M=60) = 0.927703, expected dispatches = 35.1305, per-class shortfall at M=60 max 0.071221 (9V45, 1/21; 6973P-C/6975P-C 0.000564, 9V74 0.000002, 7763/8573C 0.000000), class not seen stays "not observed"; cost from P617 archived run ids/durations (read-only gh run view; P617 raw.jsonl walls R=512 95.635/92.929/103.112 s -> R=1024 191.269/185.859/206.224 s) = projected dispatch 260.635/260.929/271.112 s, mean 264.225 s; expected 9282.4 s = 2.58 h, cap 15853.5 s = 4.40 h (`p624_class_plan_check.py --check` exit 0). Storage: every task's `machine.txt` in its archive; future packer must check "`machine.txt` exists and class parsed" else fail-closed. Sign-off list updated (old class 9V74/8573C and attempt-cap questions removed; new n_min, target classes, M; R=1024, outcome table/D(ii), storage/packer, anchor/D triggers stay). P617 archived D (3/3 valid runs), ABBA order, R=1024, O1-O4, P609 reference, outcome letters, per-file storage unchanged. Scripts: `docs/perf/p624/p624_outcome_fold_check.py`, `p624_order_audit.py`, new `p624_class_plan_check.py` all `--check` exit 0.
   > - **Update (2026-12-21, task #547, P624 slot package — code + synthetic fixtures only, NOT dispatched, NO measurement, runtime and defaults unchanged, Cargo.toml/src/crates untouched; Status stays OPEN):** implemented the P624 Revision 2 slot package: manual-only `.github/workflows/p624_slot.yml` (`workflow_dispatch` only; inputs `runner` default `ubuntu-latest`, `seed`, `repeat` 1..3; no PR/push/schedule triggers), two one-host jobs (`realloc_x2_warm`, `realloc_x2_warm_repeat`), ABBA order per frozen `p601.order_for` (same order both jobs; every arm every position 16/80, every pair 40/80), Job R R=1024, O5r first step recording `machine.txt` (CPU model, vCPU count, flags, microcode if available, kernel, THP, NUMA, runner image; fail-closed only on undefined/unparsed class -> VOID, no class retry/cap), new auto-discovered `examples/p624_global_allocator_{sefer,sefer_b4m,sefer_rmmin1,sefer_rmmin1_b4m,sefer_hpbmin1,sefer_hpbmin1_b4m,mimalloc}/main.rs` plus `examples/p624_global_allocator_shared/{sefer_judge,mimalloc_judge,proc_stats}.rs` copied from the P617 v2 judge with `REPEAT_CHAINS = 1024` and schema `p617-global-allocator-record` v2 unchanged (P617/P609/P454 files untouched). Package `docs/perf/p624/`: `p624_slot_core.py`/`p624_slot_analysis.py`/`p624_strata.py`/`p624_slot_fixtures.py`/`p624_slot_tools.py` (O1-O4 + O5r fail-closed, class normalization via `p624_order_audit.normalize_cpu`, per-class letters n_min=3, primary first valid task, D(ii) active only in class `AMD EPYC 9V74 80-Core Processor` and descriptive-only elsewhere, repeats never replace, anchor repeat allowance unexhausted -> insufficient data; `--selftest`/`--emul`), `p624_slot_shell_emul.py` (real workflow blocks against cargo-free stub), `p624_pack_results.py` (deterministic per-run/task tar.gz + manifest with source/carrier tree, masked runner hostnames, per-FILE uncompressed size policy: <200 KiB tier1, 200 KiB..2 MiB tier2 gzip, >2 MiB excluded with sha256/size/reproduction command/excerpt <=200 KiB + persistent-medium note; mandatory `machine.txt` exists + class parsed else VOID; `--check`/`--selftest` using read-only P617 archive fixture), `p624_results_digest.py` (class -> letter/status + valid-task counts, oracles recomputed from raw records, GENERATED blocks + summary CSV, `--check` regenerates and compares, `--selftest` includes P617 archive negative), `p624_coverage_plan.py` (reads collected artifacts, prints reached/missing/not-observed target classes, dispatches used/remaining M=60, early-stop/cap status; no dispatch; `--check`/`--selftest`), synthetic fixtures under `docs/perf/p624/fixtures/cases/` and `docs/perf/p624/fixtures/results/` (7 synthetic dispatches/14 tasks: letters X/Y/insufficient/not observed, 1 VOID; clearly NOT data). Checks run: `p624_slot_tools.py --selftest` (14 checks) and `--emul` PASS; `p624_pack_results.py --selftest` and `--check --results docs/perf/p624/fixtures/results` PASS; `p624_results_digest.py --selftest` and `--check` PASS; `p624_coverage_plan.py --selftest` and `--check` PASS; `p624_outcome_fold_check.py --check`, `p624_order_audit.py --check`, `p624_class_plan_check.py --check` PASS. No dispatch; next trigger: owner manually dispatches `.github/workflows/p624_slot.yml` after merge and runs the coverage planner/digest on collected artifacts.
   > - **Update (2026-12-21, task #550, P624 slot workflow fix after the first real pilot run — docs/tooling only, pilot VOID not slot data, NO measurement, runtime and defaults unchanged; Status stays OPEN):** first manual pilot run `50802616891` (carrier = main `ab02f0775`) is VOID in both jobs at `Normalize collect` with `p624 collect: O5r machine.txt is missing a CPU model field (cpu_model: or cpu:)`; pilot artifacts are VOID and are NOT slot results/measurements. Cause: step 1 recorded the O5r snapshot in `$OUT/machine.txt` inside `github.workspace` and `actions/checkout@v4` (default `clean: true` -> `git clean -ffdx`) deleted that untracked directory; step 2's `p624_slot_tools.py machine | tee` failure was swallowed without `pipefail`, so build and the whole run continued and only collect failed; `cargo tree` also emitted ANSI escapes into `libmimalloc-sys.txt`/`machine.txt`. Fix: workflow step 1 writes the snapshot to `$RUNNER_TEMP/p624_machine_$SCENARIO.txt` (nothing under `$OUT`/workspace), step 2 copies it to `$OUT/machine.txt` after checkout and runs the class parse immediately after the copy with `set -euo pipefail`, `cargo tree -i libmimalloc-sys --color never`, and every `run:` block containing a pipeline has `set -o pipefail`; matrix/ABBA/R=1024/oracles/design unchanged. Tooling: `p624_slot_contract.py` holds the workflow static contract (`--selftest`: step 1 never writes under `$OUT`/`GITHUB_WORKSPACE`, every piped run block has pipefail, snapshot copy + parse order, `--color never`); `p624_slot_shell_emul.py` models `actions/checkout@v4` clean (`git clean -ffdx` of untracked workspace files between step 1 and step 2) and GitHub's default `bash -e {0}` WITHOUT pipefail, checks the RUNNER_TEMP snapshot, copied `machine.txt`, `p624_class.txt` class key and no ANSI; counterfactual run against the pre-fix workflow from `origin/main` fails at `Normalize collect` with exactly `p624 collect: O5r machine.txt is missing a CPU model field (cpu_model: or cpu:)`, fixed workflow passes. Post-collect path checked in a temporary copy of the pilot artifacts with an explicitly synthetic class `SYNTHETIC-TOOLING-TEST` (tooling smoke only, never committed/packed, not data/evidence): `collect`, `validate`, `reduce`, `identity` exit 0 for both jobs; ANSI lines do not break identity/class parsing; no defect found in the collect->validate->reduce->identity tools. Files: `.github/workflows/p624_slot.yml`, `docs/perf/p624/p624_slot_contract.py`, `docs/perf/p624/p624_slot_tools.py`, `docs/perf/p624/p624_slot_shell_emul.py`, `docs/perf/p624/README.md`, this card, CHANGELOG.
   > - **Update (2026-12-21, task #551, P624 P617-v2 balanced-order CPU-class-stratified slot results — measurement-only; runtime/defaults unchanged; Status stays OPEN):** the P624 Revision 2 slot ran 19 manual dispatches (38 tasks, all valid; pilot 1 run 50802616891 separately VOID, not data, workflow fix PR 648; source = carrier commit 907138d74c19a7bc60ec6ca09b84eda6bdcfba46, branch/tag p771-p624-slot-carrier-20261221 / archive/p771-p624-slot-carrier-20261221, runner `ubuntu-latest`) and the preregistered coverage planner stopped early at 19/60 once every target class reached n_min=3 valid tasks. Per-class letters (classes never pooled, primary = first valid task, repeats never replace): **D** at `INTEL(R) XEON(R) PLATINUM 8573C` (8 valid, W=4/R=4; Job W anchor 0.9729 [0.9498; 0.9966] outside window), `AMD EPYC 7763 64-Core Processor` (9 valid, W=7/R=2; anchor 0.9814 [0.9602; 1.0030] outside window) and `AMD EPYC 9V45 96-Core Processor` (8 valid, W=6/R=2; anchor 0.9790 [0.9642; 0.9939] outside window) — each triggered by D(iv) only; D(i)/D(iii) do not fire and D(ii) is descriptive-only on those classes (its only active class, EPYC 9V74, has no letter); **insufficient data** at `AMD EPYC 9V74 80-Core Processor` (5 valid, W=1/R=4; W anchor 0.9818 [0.9633; 1.0008] outside window, only the primary valid W task, fewer than two valid Job W repeats, repeat allowance unexhausted), `Intel(R) Xeon(R) 6973P-C` (3 valid, W=1/R=2; W anchor 0.9987 [0.9766; 1.0212] outside window, fewer than two valid Job W repeats) and `Intel(R) Xeon(R) 6975P-C` (5 valid, W=0/R=5; no valid Job W task); all 38/38 tasks O5r class parsed, oracles O1-O4 recomputed from raw records, storage per-file uncompressed policy fits (raw.jsonl max 948860 B < 2 MiB, 0 oversize; manifest 138700 B = 7300.0 B/dispatch < 204800 B budget; added archives 3363896 B = 3.36 MB); Job R adequacy gate fails in all three evaluated letter classes (width fail at 8573C and 7763; wall fail at 9V45; residual reproduction fails at 8573C) so no X/Y/Z' letter is issued (D suppresses it). D is a contradiction/re-scope flag, not a defect conclusion; no outcome changes any default, threshold or THP knob (both handles stay opt-in), and no conclusion is drawn on whether the THP knobs help; owner decides whether to continue dispatch beyond the preregistered early stop to cover the three no-letter classes. Report `docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_RESULTS.md` (+ `_summary.csv`; supplement `docs/perf/p624/p624_results_report.py`), archives+manifest `docs/perf/p624/results/`; all checks PASS.
   > - **Update (2026-12-21, task #553, P624 P617-v2 balanced-order CPU-class-stratified slot closure — docs-only, NO code, NO measurement, NO dispatch, runtime and defaults unchanged; Status stays OPEN because card 165 carries the wider P609/P616/P617/P619 line; линия P624 закрыта без новых диспатчей):** owner decision 2026-12-21 accepted on the researcher's conclusion (questions go to the researcher, not to the owner): (1) NO dispatches beyond the preregistered early stop — repeats never replace the primary task (`docs/perf/p624/p624_strata.py:188,226-227`), so the two classes whose primary Job W anchor is outside the window (`AMD EPYC 9V74 80-Core Processor`, `Intel(R) Xeon(R) 6973P-C`) can only get D on any new dispatch (once two valid Job W repeats exist the anchor guard at `p624_strata.py:232` passes and D(iv) fires at `p624_slot_analysis.py:202,230`), and `Intel(R) Xeon(R) 6975P-C` has no valid Job W task (`p624_strata.py:210-224`); hosted runners assign CPU classes randomly, so extra dispatches do not target a class; no preregistration amendment is needed. (2) The letter D is NOT redefined (the P617/P624 rule stays frozen): substantively D here is Job W control-anchor noise (control `sefer_control`/`sefer`, window 0.98..1.02 of width 0.0400 from `p624_slot_core.py:79` and `p624_slot_analysis.py:147-150`; computed by the package code from the archived raw records, in 3 of the 5 classes with a Job W anchor the anchor interval is wider than the whole window: 8573C 0.9729 [0.9498; 0.9966] width 0.0469, 7763 0.9814 [0.9602; 1.0030] width 0.0428, 6973P-C 0.9987 [0.9766; 1.0212] width 0.0446; 9V74 0.9818 [0.9633; 1.0008] width 0.0375, 9V45 0.9790 [0.9642; 0.9939] width 0.0297), not a signal about the allocator; D(i) and D(iii) do not fire in the three lettered classes, so no conclusion for or against the THP handles can be drawn from D. (3) Job R adequacy at the preregistered chain count is NOT established: the wall gate needs every arm median repeated-window wall >= 100 ms (`p624_slot_core.py:83`, `p624_slot_analysis.py:160`; minimum median wall 73.8 ms = `mi` at EPYC 9V45) and the absolute CI-width gate needs <= 0.20 (`p624_slot_core.py:84`, `p624_slot_analysis.py:162`; at EPYC 7763 the split interval [3.5607; 4.0412] is unambiguous by sign but its width 0.4805 exceeds the gate). Cheap route if the line returns: a descriptive read of the already-collected 19 Job R tasks with no new runs; any new slot would carry a revised D(iv), R=2048, the rule "interval entirely on one side of 0.50", the outcome "no split" and a stopping rule matching the letter conditions. (4) `realloc_x2_warm` is not part of the main G1 set; the P624 line is a side branch, and the main effort stays on the main-set G1 gaps (grow64, growmix, regrow, wild, phase and the memory gaps grow64/growmix/regrow). Report `docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_RESULTS.md` (+ `_summary.csv`, `docs/perf/p624/results/report.md`) gains one «Closure (owner questions answered)» section outside the GENERATED blocks; all P624 `--check`/`--selftest` checks PASS; no default, threshold or THP-knob change.
   > - **Do not repeat / revisit trigger (design §"Do not repeat"):** do NOT re-run P454's exact 3-arm config as a standalone question (`docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS.md:232`) — the P609 slot's `sefer_hpbmin1` arm and per-rep counter census are what make it a new preregistration, not a repeat; do NOT rerun `phase`; revisit when the realloc path, either THP knob's decision logic, or the judge workload changes, or when C5 fires and a residual mechanism is proposed.

167. **[A] P610 — closing the sefer-vs-System peak-RSS gap by configuring the existing memory-return engine (design): the owner's 2026-12-19 decision — the memory gate is mimalloc (P608 = A), the System comparison is addressed by configuration.** (Filed 2026-12-19, task #520; `P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_DESIGN.md`, PR 612; underlying evidence `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md`.)

   > **Current state**
   > - **Status:** OPEN — design only merged (PR 612): no measurements, no dispatch, no code; runtime and defaults unchanged. The owner's 2026-12-19 decision (relayed by the parent task, design §1): the memory gate is mimalloc — P608 returned the preregistered outcome A with no dual-rule violation vs `mi` in any scenario — and the sefer-vs-Rust-System gap is addressed by CONFIGURATION: "we have a smart engine with flags: how fast to give memory back and up to what threshold; it is all thought through and configurable; if needed, additional config flags can be added". The P608 confound note is the standing hypothesis this design tests by configuration: "`sys` (Rust System) returns memory to the OS immediately; a higher sefer-vs-`sys` peak reflects MEMORY-RETENTION POLICY, not a proven defect — this is a HYPOTHESIS marker, not a conclusion" (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:225`). Card 164 (P419) keeps the companion record of the same decision: gate = mimalloc, the System comparison closes through the existing engine's settings, tracked here.
   > - **Current number-or-verdict:** against `sys` the owner's dual rule breaches in five scenarios (numbers quoted verbatim from the P608 GENERATED `outcome` block, `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:106,108,110,112,114`): `growmix` 1.1461 / +156.4 MiB, `regrow` 1.1488 / +80.7, `large` 25.2256 / +505.2, `wild` 3.2248 / +79.7, `phase` 1.5848 / +109.3; controls `grow64` 0.8775 / −172.8 and `grow1k` 1.0008 / +0.9 do not breach (`:72,74`). The design inventories 18 existing memory-retention/return knobs (design §2, rows 1–18, including the read-back/activation oracles) and maps the five breaches onto retention mechanisms as HYPOTHESES, not measured (design §3.1–3.5): `large` = Large-cache `headroom_bytes` floor + learned adaptive extra (the same retention is sefer's time WIN there: vs mi 0.5506, `:186`); `growmix`/`regrow` = adaptive small-pool retention + depot magazines; `wild`/`phase` = mixed headroom-scale retention; sefer EVENTUALLY returns memory (`regrow` sefer end 193.9 MiB vs sys 526.3, `:208-209`) — the gap is concentrated at PEAK. The design's working hypothesis is that ALL FIVE breaching scenarios close through existing knobs (marked hypothesis, not measured); where NO existing knob exists it reserves two opt-in flag proposals, form only (design §3.7.1/3.7.2): immediate payload decommit of cached Large blocks while KEEPING the slots, and a peak-following release rate for the adaptive small-pool target — each only if the slot measurement shows a gap, each its own design + implementation + gate task; explicitly NOT proposed: a process-wide cross-heap retention budget (design §3.7.4).
   > - **Next trigger:** implement the P610 slot (task #521): judge `Arm` variants `sefer_lean_pool` (`SmallSegmentPoolConfig::adaptive_pool_segments(4)` / `adaptive_pool_byte_cap(16 MiB)`, public builders only) and `sefer_lean_large` (`budget_bytes(64 MiB)` = `headroom_bytes(64 MiB)`, the P381 recipe pattern) plus `docs/perf/p610/p610_slot.yml` in the frozen P608 slot format, then dispatch and package the results (design §4.6). Frozen decision criteria (design §4.4, before any data): "lean closes System" for scenario S iff (memory vs sys) ratio ≤ 1.10 OR delta ≤ 64 MiB AND no `mi` breach; time guard lean-vs-mi upper ≤ 1.10 compared only within the same job; outcomes A (closes sys in all five, no mi breach, time guard), B (closes in some — per-scenario flag recommendation), C (closes in none — the §3.7 flag becomes the follow-up task); NO outcome authorizes a default change. Do-not-repeat/revisit (design §6): do NOT re-measure P608 itself; the design's "do not run the slot until the owner confirms `sys` is in scope" condition is ANSWERED by the 2026-12-19 decision (gate = mimalloc, System via configuration); do not add arms after dispatch; do not pool hosts; any change to `production`, the judge's arm registry or a knob's default before dispatch requires re-reading the §2 inventory and re-freezing §4.4; if outcome C repeats across both lean arms for a scenario, the follow-up is the §3.7.1 flag's own design task, not another sweep of the same knobs.
   > - **Evidence:** design `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_DESIGN.md` (PR 612); every number quoted from `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md` (GENERATED by `docs/perf/p608/p608_results_digest.py`) and its summary CSV/archive.
   > - **Update (2026-12-20, task #521):** first dispatch (run 50568494291, carrier tag archive/p729-p610-slot-run1-20261220) VOID by a collection-step defect before any measurement: raw file with the judge's RESULT preamble rejected by the one-line check; no data used; fixed in this PR; Status stays OPEN.
   > - **Update (2026-12-20, task #521, run 50579209460 — measurement-only, results package; Status stays OPEN):** the P610 slot ran on one host (`runnervmee2he`, AMD EPYC 7763, THP madvise), one job, 1008 records (6 scenarios x 7 rounds x 2 comparators x 3 arm blocks x 4; slot commit `0f2302af607c50f09f67f7cc2f3665c9931b9b98`, tree `2092f1c9be46d9d43c849c86aba971a71960d2a4`, source PR #620 merge `f702d73c0af980e3c6621b612577679803c178b3`, tree `d53265a9b03919e721ad7fa49c667f306c143941` — TWO DISTINCT trees, carrier differing from the source ONLY in `.github/workflows/g1-leafpool-paired.yml`; numbers below verbatim from the GENERATED blocks of `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md`, digest `docs/perf/p610/p610_results_digest.py`, archive + manifest `docs/perf/p610/results/`). ORACLE: features exactly `production internals bench-internals`; payload start 8192 B on 504/504 sefer-family records; lean R26-4 336/336 lean records requested/resolved + conflicts==0; lean R30-8 56/56 `sefer_lean_large` records in large+wild with p381 hits > 0. OUTCOME (design SS4.4 letters, GENERATED `outcome`): **C for BOTH lean arms** — `sefer_lean_pool`: C — closes sys in none; time-guard upper > 1.10 in growmix, wild, phase; `sefer_lean_large`: C — closes sys in none; time-guard upper > 1.10 in growmix, large, wild, phase. Per-scenario vs sys (ratio / delta MiB, lean_pool/lean_large): growmix 1.1460/+156.3 and 1.1461/+156.4 — BREACH; regrow 1.1488/+80.7 and 1.1487/+80.7 — BREACH; large 25.2882/+505.2 and 13.2483/+254.6 — BREACH; wild 3.2223/+79.6 and 3.0053/+71.8 — BREACH; phase 1.5736/+107.2 and 1.5704/+106.6 — BREACH; control grow1k no breach for any arm (1.0008/+0.8); NO mi breach for any arm in any scenario. Descriptive (not causes): `sefer_lean_pool` within ±0.05% of `sefer` in growmix/regrow/large/wild/grow1k, OUTSIDE the band in `phase` (−0.74% vs mi / −0.72% vs sys — GENERATED `lean_vs_sefer_read` block); `sefer_lean_large` −47.65% vs sefer in `large` (551536640 → 288743424 B) at time GM vs mi 2.0222 [1.9943, 2.0504] (vs `sefer` 0.6744 — a time/memory trade-off, description only), −6.79% in `wild`, −0.94% in `phase`; mechanism table: both knobs RESOLVED as requested with conflicts==0 28/28 and R30-8 counters active where exercised (`sefer_lean_large` p381 hits 3022 large / 4450 wild / 1743 phase), yet closed NO sys breach — whether the residual peaks are held outside the two tested knobs is NOT established. Next trigger per design §6 (outcome C repeats across both lean arms for every breaching scenario): the §3.7.1 flag's own design task — not another sweep of the same knobs; NO outcome authorizes a default change; whether to proceed is the owner's decision.
   > - **Update (2026-12-20, task #522 — docs only, runtime and defaults unchanged; Status stays OPEN):** owner decision: P610's outcome C (both lean arms close `sys` in NONE of the five breaching scenarios — `P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md:113-114`) is passed into P613 (card 168 below) — the next step is NOT another knob sweep but the preregistered peak-RSS retention-share measurement (boundary arms `budget_bytes(0)` / pool `Some(0)` / both off, with the two P610 arms carried as within-run anchors for the outcome-D comparison) that upper-bounds what the §3.7.1/§3.7.2 flags could ever return, and how much of the peak is structural (live set + touched pages + class/segment commit). Owner addendum (2026-12-20, by sense): "a 10% difference is already a good difference; if there is something tunable, we take it out into a flag; every flag must have detailed documentation" — the P613 design freezes the threshold accordingly (>= 10% AND a 16 MiB noise guard, K = 2 scenarios or 2 mechanisms; outcome A/B default = flags, several allowed, each with a mandatory Documentation plan). Defaults unchanged.
   > - **Update (2026-12-20, task #529 — one sentence; Status stays OPEN):** the P613 peak-RSS retention-share data was obtained (run 50606584080) and packaged as card 168's results package — see card 168 for the outcome letter (D), the boundary-arm/anchor/decomposition numbers and the recorded owner decision (the §3.7.1 flag configurable with DEFAULT ON, design ordered as the separate task P619); this card stays OPEN.

168. **[A] P613 — peak-RSS retention share and the §3.7.1 flag worth (design): how much of the sefer peak is retained-but-free memory, upper-bounded by boundary arms, "worth having" decided per the owner's 10% bar.** (Filed 2026-12-20, task #522; `P613_PEAK_RSS_RETENTION_SHARE_DESIGN.md`; underlying evidence `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md` + `P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md`.)

   > **Current state**
   > - **Status:** OPEN — design only (this PR): no measurements, no dispatch, no code; runtime and defaults unchanged. Created per the owner's 2026-12-20 decision passing P610's outcome C forward, plus the same-day addendum: "it is good to explore and, if there is something tunable, possibly surface several flags. A 10% difference is already a good difference. If there is something tunable, we take it out into a flag. Every flag must have detailed documentation."
   > - **Current number-or-verdict:** P610 (card 167, run 50579209460) returned outcome C for BOTH lean arms (`sefer_lean_pool` and `sefer_lean_large` close `sys` in none; `sefer_lean_pool` stays within ±0.05% of `sefer` in growmix/regrow/large/wild/grow1k and −0.74% in phase; `sefer_lean_large` −47.65% in `large`, −6.79% in `wild`, −0.94% in `phase` — GENERATED blocks of `P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md:204-205`), with both knobs RESOLVED as requested (R26-4 conflicts == 0 336/336) and R30-8 counters active — so the tested knobs acted but the peaks did not move in growmix/regrow/grow1k. The P613 design decomposes peak RSS (kernel `VmHWM` via `proc-memstat`, `crates/platform/proc-memstat/src/status_convert.rs:81`) into live set + allocator overhead + retained-but-free + OS effects, and derives the live set FROM CODE (deterministic generators, seed 1 / scale 1): `grow1k` exactly 1 GiB (`examples/g1_wild_judge/workloads.rs:50-53`; `scenarios.rs:192-195`), `growmix`/`regrow` `[target, target+4,096 B)` (`scenarios.rs:358-359`; `regrow` refills to ~512 MiB total, `workloads.rs:62-95`), `wild`/`phase` ≤ 256 MiB + one overshoot slot (`enabled.rs:184-185`) — with the end-touch caveat (`run.rs:92-95`) that makes peak-minus-live a lower bound of held memory. Pre-registered slot (BEFORE data): SIX sefer-family arm blocks in the fixed order (`sefer`, `sefer_lean_pool`, `sefer_lean_large`, `sefer_cache_off`, `sefer_pool_off`, `sefer_floor`) — the two P610 arms are WITHIN-RUN ANCHORS for outcome D (NOT a re-sweep, no new conclusion about them from this slot), plus comparators `sys`/`mi`; boundary arms `sefer_cache_off` (`budget_bytes(0)` — memory upper bound of §3.7.1, time upper bound of its cost, slot-reuse caveat), `sefer_pool_off` (`pool_segments(Some(0)).pool_byte_cap(Some(0))` — §3.7.2 bound), `sefer_floor` (both off — the retention ceiling; the residual is structural, unreachable by ANY retention flag); six scenarios (five breaching + grow1k control), 7 ABBA rounds, ONE VM, one job, 2016 records (6 scenarios × 7 rounds × 2 comparators × 6 arm blocks × 4), features exactly `production internals bench-internals` (the P610 preregistered deviation), R26-4/R30-8 oracles fail-closed, live bytes published from the existing `Run.live` tracker at existing sampler boundaries only.
   > - **Next trigger:** implement the P613 slot as a SEPARATE task (new `examples/g1_wild_judge/p613_stack.rs` on the `p610_stack.rs` pattern — P610 anchor constants REUSED, not duplicated — + registration lines in `arm.rs`/`dispatch.rs`/`enabled.rs`/`p429_diag.rs`; NO `Cargo.toml` change; `docs/perf/p613/` package on the `p610/` pattern incl. the RESULT-preamble collection contract), then the owner dispatches. Frozen criteria (design §3, BEFORE data): substantial = median peak reduction >= 10% (the owner's bar) AND >= 16 MiB (noise guard; 64 MiB explicitly rejected as too strict for `wild`-scale peaks) vs `sefer`, in >= 2 of 5 breaching scenarios OR 1 scenario + the second mechanism; outcomes: A/B = flags BY DEFAULT (§3.7.1 decommit-keeping-slots, §3.7.2 adaptive-pool release rate, plus any decomposition-exposed tunable — decay rate/interval, depot budget, route-pin slots), several allowed, each with the mandatory §3.5 Documentation plan (rustdoc with units/clamp/default/trade-off figures, README row + "when to use", CHANGELOG, default/boundary/config-conflict tests, acceptance checklist); C = structural residual → a DIFFERENT lever class, no retention flag; D = contradiction with the P610 arms, checked WITHIN this run against the anchor blocks (never against the published P610 figures of another run/host) → reconcile first. Time columns informational (GM of block-mean log ratios, Student-t df = 6 — the slot's estimator, not the owner's pairwise wording). NO outcome changes a default.
   > - **Evidence:** design `docs/perf/P613_PEAK_RSS_RETENTION_SHARE_DESIGN.md`; every quoted figure from the GENERATED blocks of `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md` and `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md` (digests `docs/perf/p608/p608_results_digest.py`, `docs/perf/p610/p610_results_digest.py`; archives under `docs/perf/p610/results/`).
   > - **Update (2026-12-20, task #529, run 50606584080 — measurement-only results package; Status stays OPEN):** the P613 slot ran on one host (`runnervmee2he`, `INTEL(R) XEON(R) PLATINUM 8573C`, THP madvise — GENERATED `host` block), one job; slot commit `46bf5714478b482d789610900b757efeed6f0ece` (tree `244552f87f8e1c2058215f7f7e205afb127fe044`), carrier `p743-p613-slot-run1-20261220` (tag `archive/p743-p613-slot-run1-20261220`); source origin/main `7bd3b47dff1a06f9b4527255e6d5c4a386818f50` (PR #627 merge, tree `8fd6fcf0fe6e89a9735b57f5603b583e0735eac4`) — TWO DISTINCT trees, carrier differing from the source ONLY in `.github/workflows/g1-leafpool-paired.yml`; numbers below verbatim from the GENERATED blocks of `docs/perf/P613_PEAK_RSS_RETENTION_SHARE_RESULTS.md` (digest `docs/perf/p613/p613_results_digest.py`; archive + manifest `docs/perf/p613/results/`; report GENERATED `oracles` block: payload start 8192 B 1008/1008 sefer-family records, boundary R26-4 504/504, anchor R26-4 336/336, inverted R30-8 cache 336/336 and pool 336/336, positive bind 168/168, live_bytes 504/504, smaps_errors 0 2016/2016; slot render matched the archived `p613_reduced_summary.txt` byte for byte). OUTCOME (GENERATED `read` block, quoted verbatim): "**outcome letter (design SS3): D; D fired: sefer_cache_off substantial in large, wild but sefer_lean_large is not.**" — D form (a); D form (b) not fired (0/10); H3 guard: "no boundary arm lowers the grow1k control (OK)". Boundary arms vs sefer (GENERATED `read` block, quoted): sefer_cache_off "SUBSTANTIAL (design SS3) vs sefer in large, wild (large: vs mi -72.80% (-382.9 MiB), vs sys -72.80% (-382.9 MiB); wild: vs mi -19.26% (-22.2 MiB), vs sys -19.28% (-22.2 MiB))"; sefer_floor "SUBSTANTIAL (design SS3) vs sefer in large, wild (large: vs mi -72.81% (-383.0 MiB), vs sys -72.81% (-383.0 MiB); wild: vs mi -19.24% (-22.2 MiB), vs sys -19.25% (-22.2 MiB))" (indistinguishable from sefer_cache_off there — GENERATED `boundary` block); sefer_pool_off "not substantial in any breaching scenario"; anchor sefer_lean_large "SUBSTANTIAL (design SS3) vs sefer in large (large: vs mi -47.65% (-250.6 MiB), vs sys -47.66% (-250.7 MiB))" and NOT substantial in wild ("wild: vs mi -6.71%, vs sys -6.78%" — below the bar); anchor sefer_lean_pool "not substantial in any breaching scenario"; growmix/regrow/grow1k: "max |deviation| across all 6 sefer-family arms and both comparators: 0.01%; none is substantial there". RETENTION SHARE (GENERATED `read` block decomposition lines, quoted; retained = sefer − floor, structural = floor − live, System overhead = sys − live; all-record medians): large "DERIVED retained = sefer - floor = 401571840 B (383.0 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = 72.8091%; DERIVED gap closure (sefer - floor)/(sefer - sys) = 39216/51727 = 75.8134%; DERIVED structural residual = floor - live = -989387272 B (-943.6 MiB); DERIVED System overhead = sys - live = -1117499912 B (-1065.7 MiB). [END-TOUCH caveat SS1.1: live bound NOT tight]" — and live_bytes 1139356168 B EXCEEDS the SS1.1 fill-interval upper end by 32059912 B (GENERATED `decomposition` block note); wild "DERIVED retained = sefer - floor = 23302144 B (22.2 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = 19.2554%; DERIVED gap closure (sefer - floor)/(sefer - sys) = 5689/20369 = 27.9297%; DERIVED structural residual = floor - live = -172698463 B (-164.7 MiB); DERIVED System overhead = sys - live = -232827743 B (-222.0 MiB). [END-TOUCH caveat SS1.1: live bound NOT tight]"; phase "DERIVED retained = sefer - floor = 12933120 B (12.3 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = 4.1631%; DERIVED gap closure (sefer - floor)/(sefer - sys) = 6315/55963 = 11.2842%; DERIVED structural residual = floor - live = 29076921 B (27.7 MiB); DERIVED System overhead = sys - live = -72602183 B (-69.2 MiB). [END-TOUCH caveat SS1.1: live bound NOT tight]"; growmix "DERIVED retained = sefer - floor = 4096 B (0.0 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = 0.0003%; DERIVED gap closure (sefer - floor)/(sefer - sys) = 2/80049 = 0.0025%; DERIVED structural residual = floor - live = 212923623 B (203.1 MiB); DERIVED System overhead = sys - live = 48987367 B (46.7 MiB)"; regrow "DERIVED retained = sefer - floor = -20480 B (-0.0 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = -0.0031%; DERIVED gap closure (sefer - floor)/(sefer - sys) = -5/20683 = -0.0242%; DERIVED structural residual = floor - live = 116572044 B (111.2 MiB); DERIVED System overhead = sys - live = 31833996 B (30.4 MiB)"; grow1k "DERIVED retained = sefer - floor = -14336 B (-0.0 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = -0.0013%; DERIVED gap closure (sefer - floor)/(sefer - sys) = -7/432 = -1.6204%; DERIVED structural residual = floor - live = 29046784 B (27.7 MiB); DERIVED System overhead = sys - live = 28147712 B (26.8 MiB)". Time (INFORMATIONAL ONLY, GENERATED `boundary` block): sefer_cache_off vs mi time GM 1.9570 [1.9168, 1.9980] in large and 1.3836 [1.3547, 1.4131] in wild — an UPPER bound of the §3.7.1 flag cost (the arm also destroys slot reuse); no time verdict. **Owner decision (2026-12-20, relayed by the parent task): the §3.7.1 flag (immediate payload decommit of cached Large blocks while KEEPING the slots) will be made configurable, DEFAULT ON; its design is ordered as a separate task (P619); this package only records the measured data — the letter D stands as computed and is not overridden.** Next triggers: the P619 §3.7.1 flag design task (Documentation plan = design §3.5 verbatim); the D reconciliation analysis (design §3: D = stop and reconcile) — the dose-dependence reading (anchor budget vs boundary budget, GENERATED `mechanisms` block) is a CONDITIONAL hypothesis, not the letter; NO outcome changes any default.
   > - **Update (2026-12-20, task #532 — docs only, no code, no measurement, no dispatch; runtime and defaults unchanged BY THIS PR; Status stays OPEN):** `docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_FLAG_DESIGN.md` designs §3.7.1 as a PUBLIC configuration parameter, DEFAULT ON — the owner's 2026-12-20 decision (by sense): the flag becomes configurable with default ON, the single conscious exception to the "no default changes" rule; every flag ships with detailed documentation; a 10% difference is already a good difference; the heavy EV-1 run and macOS checks stay with the owner at the end of the series. Design pins (all code claims with file:line, read in this worktree): the deposit keeps pages committed today (`mem_impl.rs:588-597`, `alloc_core_impl.rs:222`); the flag decommits the reservation-relative payload range `[reservation_back + payload_offset, reservation_back + span_usable)` via `os::decommit_pages` (`os.rs:51-55`) at BOTH deposit sites (own-thread `mem_impl.rs:587`, owner-side `alloc_core_large.rs:953`) while keeping slots/VA/byte-accounting/decay unchanged; platform semantics Linux `MADV_DONTNEED` transparent re-fault+zero / Windows `MEM_DECOMMIT` needing `os::recommit_pages` (`os.rs:74-78`) on hit with a mandatory `false`-fallback (release + `alloc_large_slow`/null; small-pool `Honest OOM` precedent `alloc_core_small_impl.rs:732-746`) / Darwin-BSD-miri-mock no-op by the const query `Reservation::decommit_reclaims_and_zeroes()` (`reservation.rs:349-362`); freshness stays `false` on hits (`alloc_core_large.rs:522`) so calloc keeps its explicit zeroing (`hot.rs:748-766`); THP is fresh-only (`advise_fresh_large.rs:48-49`) so decommitted reuse is THP-cold. Config form: a public `LargeCacheConfig` field `decommit_cached_payload: Option<bool>` + `const` setter + resolved/dbg readbacks + ONE constant `DEFAULT_DECOMMIT_CACHED_PAYLOAD` (task #410 field precedent; NO `Cargo.toml` change, BUT the `evidence-registry` CI job goes red (`evidence-src-stale`, `verify-evidence-registry.mjs:420-452`: 14 strong-status rows incl. the 10 PR 631 reddened; owner policy 2026-12-20: merge with the red job if the rest is green, heavy EV-1 at task #534); the additive-wrapper shape rejected because default-ON must reach `new()`/`with_config(DEFAULT)`); first-config-wins via the existing per-heap machinery, conflict counter `config_conflicts_total()`; runtime home `LargeCacheDecayConfig` (`alloc_core_impl.rs:197-218`) + `LargeCacheRuntimeConfig` readback (`diag.rs:28-54,359`). Preregistered slot (BEFORE data): arms `sefer` (off; the implementation lands default OFF) / `sefer_control` / `sefer_decommit_on` / `sefer_cache_off` (P613 boundary constant reused as within-run bound) / `mi` / `sys`; ALL SIX G1 scenarios; 7 ABBA rounds × 4 arm blocks × 2 comparators × 4 records = 1344 records, one job, one host, features exactly `production internals bench-internals`, up to two control re-dispatches; criteria: on/off time upper ≤ 1.10 (improvement ≤ 0.90, the conservative-upper lesson of P615), `arm/mi` upper ≤ 1.10 (owner's goal; today's margins `large` ~0.54 / `wild` ~1.06 from the P613 package, PR 630, run 50606584080), memory substantial ≥ 10% AND ≥ 16 MiB vs `sefer` + dual rule vs mi and sys; letters with frozen precedence Z' > D > A/B/C: Z' (oracle failure → nothing decided) / D (in-run contradiction with this run's `sefer_cache_off` boundary block → reconcile first) / C (no substantial memory win anywhere → opt-in, flip cancelled, even if a time guard also fails) / A (≥2 scenarios substantial AND all time guards pass → default ON justified) / B (≥1 substantial scenario but not A: exactly one scenario, or any time-guard violation or time UNKNOWN → report plainly, decision returns to the owner, NO silent default-ON); R26-4 resolved-flag readback + conflicts==0, R30-8 via a NEW bench-internals counter `LARGE_PAYLOAD_DECOMMITS` (> 0 on-arm, == 0 off-arm; new counter because none exists for Large payloads today — `SMALL_PAYLOAD_DECOMMITS` is small-only, `counters.rs:208-213`; the judge is single-threaded, so the remote-free deposit/full-drain path is not exercised by the slot). STAGED ORDER (the design's core proposal): design → implementation PR with `DEFAULT_DECOMMIT_CACHED_PAYLOAD = false` → slot → ONLY THEN the flip commit (constant `= true`, `perf(runtime)`, CI-run `bench:table` + `iai` + README/IAI_BASELINE refresh + raw logs + round manifest, CLAUDE.md:237-243,1039-1069,503-528) on outcome A + owner sign-off; B/C leave the default OFF. Implementation files named (§2.4, incl. the 1000-line-cap splits: `mem_impl.rs`/`alloc_core_large.rs`/`counters.rs`/`diag.rs` are at the cap; `large_cache_config.rs` at 934): `large_cache_config.rs`, `alloc_core_impl.rs`, `lifecycle.rs`, `alloc_core_large_cache_eviction.rs`, `mem_impl.rs`, `alloc_core_large.rs`, `counters.rs` (+`LARGE_PAYLOAD_DECOMMITS`), `diag.rs`, `decomp_hooks.rs` census note, judge `p619_stack.rs` + `arm.rs`/`dispatch.rs`/`enabled.rs`/`p429_diag.rs`, slot package `docs/perf/p619/`, six test files (or five + the documented Windows recommit-false gap), full P613 §3.5 Documentation plan; hash-pinned `advise_fresh_large.rs`/`thp_runtime.rs` must NOT be touched; full-drain decommit latency named (the single-threaded judge does not exercise it). NO code, NO measurement, NO default change in task #532 itself.
   > - **Update (2026-12-20, task #536 — implementation landed; default stays OFF; Status stays OPEN):** P619 implementation: public `LargeCacheConfig::decommit_cached_payload: Option<bool>` + `const fn` setter + `resolved_decommit_cached_payload()` / `dbg_resolved_decommit_cached_payload()` + `DEFAULT_DECOMMIT_CACHED_PAYLOAD = false` (the default flip remains a separate commit after this slot + owner sign-off; `production` behavior is byte-identical with the flag untouched); the resolved bool rides `LargeCacheDecayConfig` (first-config-wins + `config_conflicts_total()`) and `LargeCacheRuntimeConfig::decommit_cached_payload`; both deposit sites decommit the payload range while keeping slots (`Reservation::decommit_reclaims_and_zeroes()`: Linux/Android lazy re-fault, Darwin/BSD/miri/mock no-op), `LARGE_PAYLOAD_DECOMMITS` + `dbg_large_payload_decommit_count` observe it, and the Windows hit path recommits before writes with a refused-recommit release + `alloc_large_slow` fallback (Linux-CI-testable via the reviewed `dbg_set_inject_large_recommit_fail` seam); freshness stays `false`. Six counterfactual `tests/p619_*` files, README + `USER_FLAGS_AUDIT.md` + CHANGELOG docs, no `Cargo.toml`/`advise_fresh_large.rs`/`thp_runtime.rs` edits. Next step: P619 measurement slot (then the flip decision).
   > - **Update (2026-12-20, task #538 — slot package only; NOT dispatched; no measurement, no results, no default change; Status stays OPEN):** `docs/perf/p619/` ready for the owner's manual dispatch (design §3): `p619_slot.yml` (manual-only `workflow_dispatch`, inputs `runner` and `seed`, one job/one host, features exactly `production internals bench-internals`, arms `sefer`/`sefer_control`/`sefer_decommit_on`/`sefer_cache_off` + `mi`/`sys`, all six G1 scenarios x 7 ABBA rounds = 1344 clean records + 120 diagnostic repeats, RESULT-preamble raw contract, block-local positions 1..4, `order.txt` with the arm block, binary identity by basename), `p619_slot_tools.py` (validate/reduce/selftest; imports the frozen P613/P610 formulas, adds the on/off UPPER-bound time estimate, letters Z' > D > A/B/C, SS8(a) control procedure, yml contract check), `p619_slot_shell_emul.py`, synthetic fixtures (pass/one_scenario/breach/outd/void/zprime) and README. Judge: new `examples/g1_wild_judge/p619_stack.rs` (const config single source of truth, fail-closed R26-4 requested/resolved `decommit_cached_payload` + conflicts==0, R30-8 `LARGE_PAYLOAD_DECOMMITS`/`P381_LARGE_CACHE_HITS` deltas, reads after the timer) + registration lines only in `arm.rs`/`dispatch.rs`/`enabled.rs`/`p429_diag.rs` (`sefer_decommit_on` new; `sefer_control` = `sefer` relabelled; P613 `sefer_cache_off` reused untouched). No dispatch, no results, no default change. Next: owner copies `p619_slot.yml` to a one-shot branch and dispatches (then the §3.4 letter and the staged flip decision).
   > - **Update (2026-12-20, task #541, P619 slot results — measurement-only, THREE CI runs of ONE slot definition per SS8(a); runtime and defaults unchanged, the default `DEFAULT_DECOMMIT_CACHED_PAYLOAD = false` is NOT flipped; Status stays OPEN):** report `docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_SLOT_RESULTS.md` (key numbers in GENERATED blocks; the handful of hand-written prose constants are checked by the digest --check), digest `docs/perf/p619/results/p619_results_digest.md` (from `p619_results_digest.py`), archive + manifest `docs/perf/p619/results/` (tag `archive/p756-p619-slot-run1-20261220`); runs `50677677953` (run1), `50678983706` (rep1), `50680152891` (rep2) — run1's control anchor fell outside [0.98, 1.02] in `regrow`, and rep1's anchors fell outside in `large`, `wild` and `grow1k`, so the SS8(a) control procedure re-dispatched the SAME slot definition TWICE (the second re-dispatch caused by rep1's anchor failures, not only run1's; same commit `19860973ff445b3e3f13fd216f6e625c60446c4e`, same tree). OUTCOME: **letter D (design SS3.4) in ALL THREE runs** — D form (a): the internal contradiction in `large`, where ON (`sefer_decommit_on`) median peak 114,212,864 B sits BELOW the `sefer_cache_off` boundary 149,977,088 B by a gap of 6.4841% of the sefer baseline 551,571,456 B — beyond the 5 bp noise band (`GENERATED:P619:d_keys_large`) — while both arms are "substantial vs sefer" in `large` and `wild`; per the frozen rule D = stop and reconcile before any flag/default conclusion, and this card awaits the OWNER'S DECISION on reconciling the D contradiction (no adjudication of why, no new conclusion about the P613 arms). R26-4 config identity 792/792 and R30-8 counter oracles pass in every run (`GENERATED:P619:oracles_*`); no new dual-rule breach created by ON. No default change.
   > - **Update (2026-12-21, task #544, P623 mandatory explicit choice — implementation; Status stays OPEN):** `decommit_cached_payload` is now a mandatory explicit `CachedPayloadDecommit { Keep, Release }` choice with no default anywhere (including `SeferAlloc::new(choice)`, `AllocCore::new(choice)`, `LargeCacheConfig::new(choice)`, `Profile::to_config(choice)`, `large_dense(choice)`, `SeferConfig::new(choice)`, `SeferDenseConfig::new(choice)`); removed `LargeCacheConfig::DEFAULT` / `impl Default for LargeCacheConfig` / `DEFAULT_DECOMMIT_CACHED_PAYLOAD` / `impl Default for SeferAlloc` / `SeferConfig` / `SeferDenseConfig`; `Keep` = former false (all existing callers migrated mechanically; behavior byte-identical; hot path unchanged), `Release` = former true; `.decommit_cached_payload(bool)` setter remains an explicit override; the staged flip plan in `docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_FLAG_DESIGN.md` §5–§6 is superseded by owner decision 2026-12-21 (see appended update in that design); docs README/CHANGELOG/USER_FLAGS_AUDIT/INTEGRATION updated; `tests/p623_mandatory_decommit_choice.rs` added, p619/p620 tests rewritten; owner decision 2026-12-20 evidence-registry merge policy remains.
158. **[A] P224 — remaining cold Small alloc/free Ir gap after merged #223 + #225.** (Filed 2026-11-29; `P224_COMBINED_MEASUREMENT_REPORT.md`.)

   > **Current state**
   > - **Status:** OPEN — residual cold gap versus mimalloc; this measures both merged `perf(runtime)` changes and does not isolate causal contribution.
   > - **Current:** run `46203528838`, dispatch head `7d15f472efeac98468a99d403b6fb41e736052c0`; `cold_alloc_free_256x16b` is 30,587 Ir LTO and 35,484 no-LTO, versus mimalloc 30,289 Ir both. Residual 298 Ir (0.98% of mimalloc Ir) LTO; 5,195 Ir (17.15% of mimalloc Ir) no-LTO. The controlled base→d9 delta is attributable to #223 commit `a5e3f96f`, bundling the entire SmallSidecar backing change; d9 repeats and PR #305 control run head `1e81884bf68455f5763aaa1d71b6e9faabac0392` match for every benchmark Ir value. The control confirms tested-source equivalence, not a separate baseline. LTO `multiseg_cold_256k` is +2.33%, accepted because removing `#[inline]` on `ActiveKindIndex::next` costs more without LTO. Experiment 46200600619 is context only, not a result. Main moved after `be2d854e` through PR #310 Large reservation contract changes (+5 Ir only on Large-reserve paths); no remeasurement is included. No new wall-clock run.

   > - **Profile facts (Callgrind Ir; inclusive contexts not additive):** cg-309 LTO cold profile total 30,587; `refill_magazine_miss` inclusive 11,984/16 calls, `refill_magazine_slow` 11,632/16, nested `refill_with_large_rescue` 10,240/16. `try_carve_batch` self 5,386 and separate inclusive 5,712/16 in refill context; `find_segment_with_free_impl` inclusive 2,688/16. Do not sum parent/child. `ActiveKindIndex::next` absent from this selected output. Bench includes diagnostic internals and first-bind/setup work.
   > - **Falsifiable next mechanism:** compare exclusive self Ir and inclusive contexts for refill miss/slow refill, large rescue, carve, and segment search in matched LTO/no-LTO cold profiles. Hypothesis: residual concentrates in refill-miss/slow-refill rather than leaf promotion. Falsified if non-overlapping exclusive refill/carve/search self counts are less than half of residual Ir, or if matched profiles do not show the same dominant path. Keep inclusive rows distinct.
   > - **Evidence:** `P224_COMBINED_MEASUREMENT_REPORT.md`, `P224_COMBINED_IAI_summary.csv`, captured full logs and excerpts.
   > - **Update (2026-11-30, #235, PR #322):** the no-LTO side of this gap moved. The gate-row `cold_alloc_free_256x16b` no-LTO count drops by 3,715 Ir (35,484 -> 31,769) after `SIZE2TAG` / `FREE_PARK_CAP` became visible to the inlining crate; thin-LTO is unchanged. The production-only row is 34,295 -> 30,580 Ir against mimalloc 29,997. What remains between no-LTO and thin-LTO there is one-time bootstrap work, not per-operation work. The refill-miss hypothesis above is unaffected. `P235_NOLTO_CONST_TABLES.md`.

159. **[A] P222 — regrow kernel-time gap versus mimalloc: adaptive empty-Small retention is NULL on G1 `regrow`.** (Filed 2026-11-30; `P222_PAIRED_RESULT.md`.)

   > **Current state**
   > - **Status:** OPEN — the gap is not explained; the `small-pool-adaptive` feature (PR #321, originally opt-in and promoted into the root `production` bundle by task #282 on 2026-12-03) is measured and does not address it.
   > - **Current:** paired G1 `regrow` OFF/ON, run `46335026804` at `2c35b21a`, 20 blocks / 80 launches. The adaptive mechanism is not exercised: pooled-segment reuse and pooled segments after the partial shrink are 0 in all 40 launches of each arm, and segments reserved and page faults are equal in both arms. Elapsed time is 4.11% lower with the feature on (paired t 5.41, 18 of 20 blocks) with 28 fewer segment releases; the CPU-time source is 10 ms-granular. The numbers are generated in `P222_PAIRED_RESULT.md`.
   > - **Next trigger:** a measurement of a workload in which segments do become empty and are regrown, or a profile of where `regrow` spends its kernel time (task #229). The partial shrink in `regrow` frees every second block, so the empty-segment pool has nothing to keep there.
   > - **Evidence:** `P222_PAIRED_RESULT.md`, `P222_PAIRED_RESULT_summary.csv`, `P222_paired_46335026804_report.json.gz`, `scripts/p222_paired_report.mjs`, `.github/workflows/p222-g1-paired.yml`.
   > - **Update (2026-11-30, #237):** on the hosted-runner G1 judge the page faults of `regrow` beyond mimalloc's are accounted for by the two sources of item 160 (sidecar leaf chunks from `System`, the first 15 small segments at 4 KiB), which is consistent with this item's finding that the empty-segment pool is not exercised there.
   > - **Update (2026-12-03, task #282):** task #282 promoted `small-pool-adaptive` into the root `production` bundle (eight features), motivated by the measured P276 RP2 remote-free drain evidence — a workload shape outside the G1 `regrow` shape, where segments do become empty and are regrown. The G1 `regrow` NULL above remains valid and is workload-specific: this item's own Next trigger (a workload where segments empty and regrow) is satisfied by the RP2 evidence, but the broad item — the unexplained `regrow` kernel-time gap versus mimalloc — remains OPEN (see also item 160).

160. **[A] P237 — Linux G1 gap: the extra page faults have two named sources; the user-time gap of `wild`, `phase` and `grow64` is not explained.** (Filed 2026-11-30; `P237_G1_LINUX_ATTRIBUTION.md`.)

   > **Current state**
   > - **Status:** OPEN — the Linux G1 gap itself (page faults + user time vs mimalloc) remains unexplained. The free-direct path is CLOSED FOR THE PROTOTYPE: P597 Stage 0 (task #478, 2026-12-17) is a measured NO-GO — 0 of 7 scenarios with x/b upper bound < 1.00, 6 of 7 with lower > 1.05, `no_go = True`, `opt_in_tradeoff = False`; Stage 1 (task #479) is NOT built. Reopen conditions (any ONE, identical to the report): (1) a revised alloc-side DESIGN with evidence — code reading/estimate or a bench-internals Ir probe — that it plausibly cuts the measured cost driver `carve_block_with_refill` (~7,600–7,750 inclusive Ir/call) via the two Stage 1 differences the prototype did not cover (byte-budgeted carve batch `refill_n_for_class(block_size) − 1`, 64 KiB, design §3.5 step 5; and/or bounded Large-probe, design §3.5 step 3; link `docs/perf/P597_FREE_DIRECT_DESIGN.md` §6.2); or (2) a measured bench-internals Ir probe of any other free-path implementation showing an alloc-side cost materially below the measured ~511 Ir/call `a_alloc` (a workload that merely exercises the pending LIFO is NOT new evidence: `large` already hits it 583/1,147 = 50.8 % and is NO-GO at 1.0023). P448/P428/P590 history below is unchanged by this; nothing here changes runtime/defaults.
   > - **Current:** P597 Stage 0 (task #478) is the current state: FD-B prototype measured +0.2 % to +164.0 % paired time over production (geomeans `large` 1.0023 … `grow64` 2.6404), FD-A also loses everywhere that matters, RSS is slightly BETTER under FD-B (wild 0.9259) but not flag-worthy, Callgrind attributes the loss to the alloc side, which is always-scalar in the growth scenarios (`a_alloc` ~511 vs ~64 Ir/call through `carve_block_with_refill`; in `large` the pending LIFO serves 583 of 1,147 alloc-side events = 50.8 %); that same scalar carve-with-refill path REMAINS in Stage 1's `alloc_direct` (design §3.5 steps 4–5), which differs only by the byte-budgeted carve batch and the bounded Large-probe. Evidence: `docs/perf/P597_STAGE0_RESULTS.md`. Earlier current-state: P428 (task #431) remains a completed measurement-only follow-up to P427: its F0 symmetric-window `free_only_ns` verdict was INSUFFICIENT for both scenarios, with zero route-change and corrected-RSS risk counts; no causal residual explanation. P448 (run `49462230842`) measures a different bounded no-flush free window: `grow64` (16 frees) sefer/mi geomean 0.941942, 95% CI [0.758984, 1.169004], UNKNOWN against 1.10; `growmix` (416 frees) 0.651144 [0.570240, 0.743525], PARITY IN THE BOUNDED NO-FLUSH WINDOW ONLY. The reported P428 F0 ratios (~1.27 grow64 / ~1.40 growmix) are separate metric/run and not causally comparable. P448 does not explain P428's residual after flush removal from window. See generated numeric report/CSV; no full-scenario conclusion. P590 current-state verdict flags (measurement-only; values and within-run CIs from the generated report, not entered by hand): HEAD vs mimalloc corrected 95% CI upper bound > 1.10 scenarios — `grow64`, `growmix`, `phase`, `regrow`, `wild`; dual peak RSS breaches — `grow64`, `growmix`, `regrow`; inter-run noise is unknown and no causes are established; the item stays OPEN.
   > - **Next trigger:** CURRENT (any ONE, identical to the report's reopen conditions): (1) a revised alloc-side DESIGN with evidence — code reading/estimate or a bench-internals Ir probe — that it plausibly cuts the measured cost driver `carve_block_with_refill` (~7,600–7,750 inclusive Ir/call) via the two Stage 1 differences the prototype did not cover (byte-budgeted carve batch `refill_n_for_class(block_size) − 1`, 64 KiB, design §3.5 step 5; and/or bounded Large-probe, design §3.5 step 3; link `docs/perf/P597_FREE_DIRECT_DESIGN.md` §6.2); or (2) a measured bench-internals Ir probe of any other free-path implementation showing an alloc-side cost materially below the measured ~511 Ir/call `a_alloc` (a workload that merely exercises the pending LIFO is NOT new evidence: `large` already hits it 583/1,147 = 50.8 % and is NO-GO at 1.0023). Free-direct on the CURRENT prototype is measured NO-GO (Stage 0, task #478) and Stage 1 (task #479) is NOT built. P611 design merged (2026-12-19, PR 610); the C1 `flush-mix` cheap pre-check (bench-internals Callgrind Ir diff, design §4.1) is not yet run.
   > - **Evidence:** Stage 0 (current): `docs/perf/P597_STAGE0_RESULTS.md`, `docs/perf/P597_STAGE0_RESULTS_summary.csv`, `docs/perf/p597/p597_stage0_digest.py`, archives `docs/perf/p597/results/` (time `p597-stage0-time-49925483675.tar.gz`, replica `p597-stage0-replica-time-49821425769.tar.gz`, Callgrind `p597-stage0-callgrind-49935137347.tar.gz` + profiles `p597-stage0-callgrind-profiles-49935137347.tar`), manifest `docs/perf/p597/results/manifest.sha256.json`, patch `docs/perf/p597/measurement.patch`. Prior: `docs/perf/P448_SMALL_FREE_NO_FLUSH_RESULTS.md`, `docs/perf/P448_SMALL_FREE_NO_FLUSH_RESULTS_summary.csv`, `docs/perf/p448/p448_results_digest.py`, `docs/perf/P448_SMALL_FREE_NO_FLUSH_CALLGRIND_FUNCTION_TABLE.md`, `docs/perf/P448_SMALL_FREE_NO_FLUSH_CALLGRIND_FUNCTION_TABLE_summary.csv`, `docs/perf/p448/p448_callgrind_function_table.py`, archived raw records/profiles/manifests/journals under `docs/perf/p448/results/{grow64,growmix}/`; `docs/perf/p448/results/README.md`; P428 source reports `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md` and its summary CSV.
   > - **Update (2026-12-16, task #477, P597 design only — no code, no measurement, no default change; status stays OPEN):** `docs/perf/P597_FREE_DIRECT_DESIGN.md` designs the opt-in feature `free-direct` (variant FD-B: one pending block per class, linked through the existing `flush_class_at_root` on the next free; alloc takes the pending block, then the scalar Small path), decided under the owner rule of 2026-12-16 (a trade-off ships as a user flag). The closest measured precedent, P335, lost 19-28 % in `wild` and `phase`; whether FD-B avoids that is unknown. Stage 0 is a measurement-only prototype (arms `b`, `x` = FD-B, `xa` = FD-A, `ctl`, `mi`); the feature is built only if Stage 0 shows a scenario with x/b upper bound < 1.00 and none with lower bound > 1.05. Free-side micro-edits stay closed; their earlier unverified scale-1 estimates are corrected by task #483 below; no slot was spent.
   > - **Update (2026-12-16, task #483, P592 — two documentation-only packages, archival and estimation only; no code, no measurement, no slot spent, no default change; status stays OPEN):**
   >   - **P592 Callgrind cache-simulation results** — `docs/perf/P592_CALLGRIND_CACHESIM_RESULTS.md` (+ `docs/perf/P592_CALLGRIND_CACHESIM_RESULTS_summary.csv`; digest `docs/perf/p592_callgrind/p592_results_digest.py`, which verifies the archive and re-checks the generated report block via `--check-report`; archive `docs/perf/p592_callgrind/results/p592-callgrind-49661249197-49662576270.tar.gz` sha256 `620240d6c99412e06e6551989b70eb65f2248ec3a705b1f91aa6d32da3e7f1e0` with manifest `docs/perf/p592_callgrind/results/manifest.sha256.json` recording run/slot/source-baseline/host/kernel/valgrind/rustc/build for both runs plus every member's sha256). Two activations of the same matrix slot on different hosted runners: run `49661249197` (sim OFF, `events: Ir`; Xeon 6973P-C) and run `49662576270` (cache + branch sim ON, primary; Xeon 6975P-C); both slot commits build the same full source baseline `431515103ab1af8c6d8762543306e87f99afc97d` (PR565), and current `main` `d45135258b63f7ff00d562d1a1b97bd4ad31876a` is a separate tree not covered by this comparison. The Ir totals agree to 0.0007%; across different runners only Ir is compared, and no miss/event comparison is claimed to be runner-independent. Scale-1 sefer vs mi (run 49662576270): Ir grow64 4,137,804,173 vs 3,688,834,326 (1.12) and growmix 733,910,193 vs 705,166,415; sefer's simulated `DLmr` excess is disproportionate — grow64 `Run::free` self 16,777,217 DLmr (one per free at the magazine root), growmix `flush_class_internal` self 1,766,336 DLmr. P592 is a descriptive cache simulation only: P221 and P300 are separate prior interventions (the twice-NULL coloring measurements) and are not repeated or confirmed by P592; per-function self/inclusive miss and Ir tables print every fraction's numerator and denominator. Simulated event counts are not time; the wall-clock `ns_per_op` column is host context only and no number in the report is a duration. No cause established; no runtime or default change.
   >   - **P592 free-side candidates NEGATIVE** — `docs/perf/P592_FREE_SIDE_CANDIDATES_NEGATIVE.md` (+ `docs/perf/p592/P592_FREE_SIDE_CANDIDATES_summary.csv`; digest `docs/perf/p592/p592_cand_digest.py`; manifest `docs/perf/p592/manifest.sha256.json`; patches archived verbatim as `docs/perf/p592/candidates/1-recycled-prefix.patch` sha256 `ecf88298ab4a1de52854c48c729dcf21aeae22e36f2915c3addf38487adc1558` and `docs/perf/p592/candidates/2-fullfast-redundant-count.patch` sha256 `eb3a605b587b63ecd57c4afb05928a52a214e8edf096ea8219bbd4901052bca5`). Both #472/#592 free-side candidates are rejected as measured-value plays: counterfactual codegen estimation. From the scale-1 Callgrind counters re-derived from the committed raw profiles in `docs/perf/p592_callgrind/results/` (the supplied REPORT.md is a supplied candidate-estimates document, not a committed artifact) — candidate 1 (`[MaybeUninit]` prefix for the recycled-base record in `flush_class_internal`, ~9 Ir saved per call) C1 = growmix 1.120981 (≈1.121, from 181,872 × 9 / 1,460,193) and grow64 0.000293 (546 × 9 / 16,777,216) Ir per `Run::free`; candidate 2 (remove the redundant `cnt == TCACHE_CAP` conjunct in the `free_magazine_full_fast` tail, ≤1 Ir per event) C2 grow64 ≤ 0.124937 (0.12493658… exact = 2096088/16777216) (≈0.125; full incoming-edge sum 2,096,088 = 2,095,845 (edge record under the raw-profile caller `a_dealloc` in the committed archive; the enclosing function name `dealloc_fast` comes from an uncommitted annotation) + 243 `lane_bank_chance`, over 16,777,216) Ir per free; C2 growmix ≤ 0.111070 (the published `free_magazine_full_fast` calls-in row 162,183 in `docs/perf/P592_CALLGRIND_CACHESIM_RESULTS.md`, over 1,460,193 frees, ceiling of the exact 162183/1460193 = 0.11106956…; the 162,183 total IS the sum of the three incoming edges parsed from the raw profile member `p592-49662576270/cg-growmix-1-sefer.out` of the committed archive — 575 (`a_dealloc` frame) + 143,367 (edge recorded by the raw profile under the `fn=(1718) lane_bank_chance` outline copy at raw line 13086; the raw profile shows the chain a_dealloc → lane_second_chance → lane_bank_chance → free_magazine_full_fast; `lane_second_accept` is visible only in the uncommitted annotation `incl-growmix-1-sefer.txt`, not derivable from committed data) + 18,241 (`lane_second_chance`) — and the 143,942 = 575 + 143,367 partial sum is the annotation-confirmed directly-accounted subset (the annotation `incl-growmix-1-sefer.txt` is NOT committed, so annotation-derived statements are not derivable from committed data), not the total) Ir per free. Together under ~1.3 Ir per free against the ~6 Ir/free target — an order of magnitude short, robust to plausible model error. No runner-independence and no cache-miss claim is made for any candidate number. The separately published P590 scale-0.125 estimates (C1 ≈ 1.1097 growmix / 1.1206 grow64; C2 ≈ 0.1232 / 0.1245 Ir per free) remain as published and are distinct from the scale-1 numbers above. Do-not-repeat is recorded; the only revisit trigger is a structural change of the free path, in particular per `docs/perf/P597_FREE_DIRECT_DESIGN.md`.
   >   - **Consistency with P597 (main):** P597 fact 5 cited the #472 micro-edit results as given and not found in a committed report; the supplied REPORT.md in this package is that candidate-estimates document (not a committed artifact), and its scale-1 candidate numbers are corrected in the NEGATIVE bullet above (figures re-derived from the committed raw profiles). P597's own verdict is retained and agreed: micro-edits remain closed, no slot is spent, and the structural P597 `free-direct` (Stage 0) is the open trigger. This update spends no slot and takes no decision. Item 160's residual — the unexplained Linux G1 gap in user time and page faults — remains OPEN.
   >   - **Correction (2026-12-16, card-160 fix — re-derived from the raw Callgrind profiles committed in `docs/perf/p592_callgrind/results/p592-callgrind-49661249197-49662576270.tar.gz` + manifest):** C2 growmix: the incoming-edge sum is **162,183 = 575 (`a_dealloc`) + 143,367 (`lane_bank_chance`) + 18,241 (`lane_second_chance`)**, parsed from the raw profile member `p592-49662576270/cg-growmix-1-sefer.out` of the committed archive; the raw profile shows the chain a_dealloc → lane_second_chance → lane_bank_chance → free_magazine_full_fast, and 162,183 is exactly the calls-in row published in `docs/perf/P592_CALLGRIND_CACHESIM_RESULTS.md`. The upper bound is 162,183 / 1,460,193 = **0.111070 Ir/free** (exact 0.11106956…, printed bound rounded up); the 143,942 = 575 + 143,367 partial sum — what the uncommitted annotation shows — has bound ≈0.098577 and is a partial subset only. C2 grow64: **2,095,845 (`a_dealloc`) + 243 (`lane_bank_chance`) = 2,096,088** incoming edges, bound 2,096,088 / 16,777,216 = **0.124937 Ir/free** (exact 0.12493658…, printed bound rounded up; 0.1249366 is a rounded value, not exact). The supplied REPORT.md is a provided candidate-estimates document, not committed. The P590 and P592 bases are different (`abac984f`, PR561 head, a verified git ancestor of P592's `431515103`, PR565 head; intervening commit `ee7b7a72d` introduced `flush_class_at_root`/`free_magazine_half_at_root`), and the generic-flush discrepancy (P590 grow64 261,111 vs P592 grow64-0.125 1,101, with growmix identical at 22,504, at the same scale 0.125) is not explained by scale — the attribution stays UNRESOLVED. Scale-1 evidence cites the committed raw-profile archive, the CACHESIM report and P496. No runner-independence and no cache-miss claim is made for any candidate number. The verdict is negative and item 160 remains OPEN.
   > - **Update (2026-12-17, task #478, P597 Stage 0 — measured NO-GO; status stays OPEN):** both Stage 0 slots ran and the preregistered rule (P597 design §6.1: go only if some scenario's x/b upper bound < 1.00 and none lower > 1.05) FAILS: run `49925483675` (time/RSS, slot commit `d143fc3f47a7965b128d236cf4a3a591e71249ef`, carrier tag `archive/p627-p597-time-20261216`, one VM `runnervm5g69j`, 784 paired ABBA samples) has 0 of 7 scenarios with x/b upper < 1.00 and 6 of 7 with lower > 1.05 (x/b: grow64 2.6404 [2.5921; 2.6895], grow1k 1.4131, growmix 1.3168, regrow 1.1638, large 1.0023, wild 1.6685, phase 1.7289); reducer classes `no_go = True`, `candidate_for_production = False`, `opt_in_tradeoff = False` — **Stage 1 (task #479) is NOT built**; there is no winning parameter worth a flag (RSS −7.4 % `wild` / −6.8 % `phase` with +67–73 % time there is not flag-worthy under the owner rule of 2026-12-16). Callgrind run `49935137347` (slot commit `3bd00639bc645909d8c0794a18dc12210f2b311b`, tag `archive/p632-p597-cg-20261217`, 30 profiles, Ir only, single run on a different VM; Ir is not time): FD/sefer whole-run Ir/op 1.83–2.92; key attribution — FD-B's free side drops `a_dealloc` inclusive Ir/call in `growmix` (152.2 vs 169.8 at scale 1) but the always-scalar alloc side explodes `a_alloc` to ~511 vs ~64–73 Ir/call via `carve_block_with_refill` (~7,600–7,750 Ir/call); FD-B prototype limitation: `fd_pending_hits` = 0 in `grow64` with `fd_scalar_allocs` = 16,777,216 — the pending LIFO fires 0 of 16,777,216 allocs in `grow64` and only 26 of 1,095,765 in `regrow`, so the verdict applies to the measured configuration (always-scalar alloc IN THE GROWTH SCENARIOS; in `large` 583 of 1,147 alloc-side events go through the pending LIFO); Stage 1's `alloc_direct` is the same scalar carve-with-refill path (design §3.5 steps 4–5), differing only by the byte-budgeted carve batch and the bounded Large-probe, so the measured alloc-side loss would REMAIN in Stage 1 unless those two differences change it. Activation oracles: FD-B direct free 100 % everywhere, registry magazine pushes 0; FD-A direct free 100 % with magazine events present in every scenario. A/A control b2/b contains 1 in 7 of 7. Evidence package: report `docs/perf/P597_STAGE0_RESULTS.md`, summary CSV `docs/perf/P597_STAGE0_RESULTS_summary.csv`, digest `docs/perf/p597/p597_stage0_digest.py` (`--selftest` and `--check` pass; reuses the slot reducer `p597_results_digest.py` and asserts equality with the archived slot `result.json` files — zero discrepancies), archives `docs/perf/p597/results/p597-stage0-time-49925483675.tar.gz` (sha256 `d169f2c61b1b7e87a0a511cec75a3b50a48ef88d450ca4903f821cc2a1b80f71`) and `docs/perf/p597/results/p597-stage0-callgrind-49935137347.tar.gz` (sha256 `ad8b528aee3240688de425d09b8d96eb662942ec81803fbedc6eca32365cfc13`), manifest `docs/perf/p597/results/manifest.sha256.json` (the ALL 30 raw Callgrind profiles, 1,905,772 bytes total, are committed IN-REPO as the uncompressed tar `docs/perf/p597/results/p597-stage0-callgrind-profiles-49935137347.tar`, 1,935,360 bytes < 2 MiB; the manifest lists the tar sha256 plus per-profile sha256/bytes/summary-Ir, which the digest cross-checks against `callgrind.jsonl` 30/30), prototype patch `docs/perf/p597/measurement.patch` (sha256 `72f2b17f3dd6dffaa84fdd970d8aae97c209ff472ec8f091cc0b565908b1ac33`, base `396892b428e8aba44d69af8f4e5a751b503b59e2`, transferred from tag `archive/p602-fd-stage0-20261216`); first-attempt history (5 failed runs + pre-run E0061) is in the report. Do-not-repeat and the TWO reopen conditions (revised alloc-side design cutting the `carve_block_with_refill` cost driver via the byte-budgeted carve batch / bounded Large-probe, with design or Ir-probe evidence; or a measured Ir probe of another free-path implementation materially below ~511 Ir/call `a_alloc`) are in the report's closing section, identical wording. Item 160 stays OPEN: the G1 free-path gap remains open, but **free-direct as a path is closed for the prototype**. The P597 design doc now carries a "Stage 0 result" section (§10) and the §7.2 `find_segment_with_free_forced` correction ported from the carrier tree.
   > - **Evidence (#458):** preregistration only: `docs/perf/P583_STANDING_VS_SYSTEM_SLOT_DESIGN.md`; manual slot `docs/perf/p583/p583_slot.yml`. No slot dispatch, build, or measurement occurred; no P583 result or real-run provenance exists.
   > - **Update (2026-12-15, task #461, P583 — measurement-only):** run 49570536264, base 134f7477995d531408c2913347519c220e7e9d3f, slot dfebcf0140c005b3b0d4ae54e9a13f788a809298, seven scenarios/one host and run each, 392 executions. Corrected paired time GM (Sefer/comparator): grow64 1.2758/0.6284; grow1k 1.0318/0.4914; growmix 1.1227/0.4504; regrow 1.0763/0.4585; large 0.5540/9.9518; wild 0.9878/0.7491; phase 1.0246/0.4721 (comparators mi/System, respectively). Timing parity fails against mi only in grow64 and growmix (upper bounds 1.2839 and 1.1388; the other five pass) and against System only in large (upper bound 10.1818; the other six pass). RSS breaches: mi—grow64 1.122 / +141.9 MiB, growmix 1.123 / +142.6 MiB, regrow 1.123 / +72.2 MiB; System—growmix 1.219 / +234.4 MiB, regrow 1.219 / +118.6 MiB, large 25.269 / +507.1 MiB, wild 3.330 / +83.5 MiB, phase 1.680 / +127.1 MiB (ratio / signed delta). Full-precision paired intervals, RSS medians/ratios/deltas and decisions: report. Measurement-only; no causes established or code/default decisions.
   > - **Evidence (#461):** P583_STANDING_VS_SYSTEM_RESULTS.md; P583_STANDING_VS_SYSTEM_RESULTS_summary.csv; digest p583/p583_results_digest.py; archive p583/results/p583-49570536264.tar.gz and p583/results/manifest.sha256.json.
   > - **Update (2026-12-15, task #466, P590 — measurement-only, base vs head):** two manual single-run CI executions of the standard P583 G1 production slot (no bench-internals), 392 executions each, on two different VM instances of the same hardware class (both report hostname `runnervm5g69j`; an identical VM name does NOT prove the same physical machine). BASE run `49625246807` (slot commit `b03f01fc34c2de345b7c727e064e6a97deff96fa`, source `abac984f26bc37933d7c429bf96b0ca19e2791e0`); HEAD run `49625283684` (slot commit `7055cc5f2c4f29a13e8b69d8432ecbe13a5af29e`, source PR562 `1cad22649`, five `perf(runtime)` commits P590/P591 not in main; no merge promised). All numbers are digest-generated from the archived reducer outputs; within-run CIs only — inter-run noise is not measured, so few-percent HEAD/BASE changes are not established as effects. Corrected paired GM (Sefer/mi, BASE → HEAD): grow64 1.2501→1.0976, grow1k 1.0344→0.9529, growmix 1.1676→1.1158, regrow 1.2092→1.1459, large 0.7205→0.7528, wild 1.2793→1.3022, phase 1.1398→1.1658; HEAD/BASE changes -12.20% to +4.48% (per comparator, numerator/denominator = HEAD/BASE GM, in the report). HEAD-vs-mi goal-rule flags (CI upper >1.10 AND dual memory breach): grow64, growmix, regrow. RSS breach sets per comparator are identical between the two runs. No cause attribution; no code/default change; the item remains OPEN.
   > - **Evidence (#466):** `docs/perf/P590_STANDING_BASE_VS_HEAD_RESULTS.md`, `docs/perf/P590_STANDING_BASE_VS_HEAD_RESULTS_summary.csv`, digest `docs/perf/p590/p590_results_digest.py`, archive `docs/perf/p590/results/p590-base-49625246807-head-49625283684.tar.gz` and `docs/perf/p590/results/manifest.sha256.json`.
   > - **Update (2026-12-15, P590 — measurement-only):** run 49584144241, slot c152b5cd3dad518ddd3f9cf9f24b18ae22728e57. It is the first clean `--features production` Callgrind profile (Ir only, scale 0.125, seed 1, one run per arm) of grow64 / growmix / regrow, Sefer against mi, through each arm's `GlobalAlloc`.
   >   - Program Ir Sefer/mi: grow64 1.4350, growmix 1.1206, regrow 0.9478. Allocator layer (a_alloc + a_dealloc): 1.9877, 1.1860 and 0.8556.
   >   - grow64: 131,072 magazine refills at 1,271.7 Ir each, of which `find_segment_with_free_impl` takes 695.8 and `try_carve_batch` 355.4 per call; mimalloc's slow path runs 32,801 times.
   >   - growmix: the gap is on the free side. `a_dealloc` is 162.4 against 44.6 Ir per call, and `flush_class_internal` 708.9 Ir per call against 193.5 in grow64.
   >   - Ir is not time and the scale is not the G1 scale 1. No cause established, no code or default decision.
   > - **Evidence (P590):** P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS.md; P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS_summary.csv; digest p590_callgrind/p590_results_digest.py; archive p590_callgrind/results/p590-49584144241.tar.gz and p590_callgrind/results/manifest.sha256.json; slot template p590_callgrind/p590_slot.yml.
   > - **Update (2026-12-15, P590/P591 — perf(runtime), local Callgrind only, wall time NOT yet judged):** four commits on `claude/admiring-einstein-mgkmza` act on the two P590 findings: `ee7b7a72` (same-segment half-flush at the owner root, `flush_class_at_root`), `92f44f5e` (div-free carve, one `issue_fresh_run` call), `90a7f170` (per-class summary bits in the segment directory, materialization threshold 32 to 4, bounded re-check period) and `a9b474fa` (P591: flush run roots resolved memo, then bank, then the cold hash). Local Callgrind, scale 1.0, seed 1, program Ir, base `abac984f` (production, one run per arm, not a CI artifact): grow64 4,920M to 4,308.5M (-12.4%, the first three commits), growmix 856.8M to 788.4M (-8.0%, all four; P591 alone -3.5%). Ir is not time (P284); the gate is the CI paired slot, not yet dispatched (needs the owner's go). Remaining growmix flush misses: two cold loads per block (BinTable head, header `live_count`). Item stays OPEN.
   > - **Update (2026-12-15, P590 follow-up, alloc-side refill plumbing — perf(runtime), local Callgrind only):** the fifth commit inlines the empty answers of the refill chain: the armed-heap trusted-negative discovery front (`armed_empty_directory_discovery`, same effects as `find_segment_with_free_impl`'s trusted-negative branch, compiled out under `alloc-stats` and `numa-aware`), an empty-bin front for `try_drain_freelist_batch`, a one-load `any_active(Large)` front for the Small-miss Large probe, and `refill_magazine_slow` / `refill_class_bump_impl` inlined (no closure frame). Local Callgrind, seed 1, program Ir, base `a9b474fa`, production, one run per arm (not a CI artifact): grow64 scale 1.0 4,307.8M to 4,158.8M (-3.46%), growmix scale 1.0 787.7M to 774.7M (-1.64%), grow64 0.125 -3.36%, regrow 0.125 -1.88%, large 0.125 -0.3%, wild 0.125 +0.09%, phase 0.125 +0.14% (code growth from the inlining). Cumulative since base `abac984f`: grow64 4,920M to 4,158.8M (-15.5%), growmix 856.8M to 774.7M (-9.6%). Cache-sim D1/LL misses unchanged, so the remaining grow64 gap to mimalloc (alloc side now at parity, `a_dealloc` still ~988M against ~541M) is the free side. Wall time is NOT judged; the CI paired slot is still undispatched (needs the owner's go). New test `p590_refill_followup`; mutants (inverted `any`, front ignoring the summary, front never deferring to the period) fail it. Item stays OPEN.
   > - **Update (2026-12-15, task #462 — P590/P591 merged; review follow-ups, status stays OPEN):** PR 562 (the five `perf(runtime)` commits above, a comment-only correction of the directory threshold comments, the classifier pin update, the EV-1 receipts and a regenerated ghost-inventory report) is in main as `3704e2aaa1049e3f640c54d7a9a0d4121406d82c`; its 56 PR checks and the landing CI run `49647749563` are green. Two independent read-only reviews (static reading plus `cargo check`, `clippy` and cargo-free scripts; no tests, no Miri and no mutants were run by the reviewers) found no correctness defect on the refill/alloc side and on the free side. Wall time is described by the two standing runs of #466 above (HEAD against BASE on two different VM instances, inter-run noise not measured), not by a paired A/B inside one job. Open follow-ups, all low severity: (1) `AllocCore::flush_class_at_root` is `pub unsafe` and `#[doc(hidden)]`; release builds do not re-check its same-segment proof, so safety rests on the caller (`flush_half_at_root` checks the OR/XOR spread of all eight slots); (2) coverage gaps: no test for re-registration of a canonical base at the same address (ABA of the exact-base bank), for a memo hit, or for the wrong-segment fallback of the half-flush, and `tests/p590_same_segment_half_flush.rs` is built only without `hardened`; (3) `canonical_base_of_flush` bypasses the bank under `bench-internals`, so instrumented builds do not measure the P591 production path (slots must be built without `bench-internals`); (4) the full re-check period of an empty class is `table.count().clamp(64, 255)` misses instead of 64, so a stale negative answer can hide a free block for up to 255 misses on large tables (accepted 2026-12-15; the standing runs show unchanged peak RSS in all seven scenarios); (5) `tests/b4_class_cursor_discovery_burst.rs` lost its 'directory not materialised' assert because the materialisation threshold is now 4; (6) an exact HEAD/BASE time effect needs a same-job A/B of two builds. Evidence: PRs 562 and 564, `docs/perf/P590_STANDING_BASE_VS_HEAD_RESULTS.md`. No runtime or default change in this note.
   > - **Update (2026-12-15, task #448, P448 — measurement-only):** run `49462230842` successfully measured the validated 16-free (`grow64`) and 416-free (`growmix`) no-flush windows. The generated report/digest/CSV and independent Callgrind report/CSV are recorded above. Measured: grow64 window verdict UNKNOWN; growmix parity in the bounded no-flush window only. Interpreted: this does not evaluate flush costs, decide owner action, explain P428, or alter runtime/defaults. Item remains OPEN.
   > - **Update (2026-12-15, task #436, P496 — measurement-only):**    P496 (task #436, run `49465303354`) observed route counters on memo misses: grow64 has 35/35 bank-only misses at scale 0.125 and 248/300 at scale 1; growmix has 177,736/177,736 and 1,281,295/1,455,058 where bank found the segment (bank_only + both). These are distinct cohorts and descriptive counters, not timing or causal evidence; `ns_per_op` and `ns_per_op_raw` are null. No runtime/default change.
   > - **Evidence (#436, run `49465303354`):** `docs/perf/P496_ROUTE_OUTCOMES_RESULTS.md`, `docs/perf/p496/P496_ROUTE_OUTCOMES.md`, `docs/perf/p496/results/` (12 archived raw records and `SHA256SUMS.txt`), generator/reducer `docs/perf/p496/p496_slot_tools.py`; design context: `docs/perf/P496_ROUTE_OUTCOMES_DIAG_DESIGN.md`, `docs/perf/P434_FREE_ROUTE_LEVER_DESIGN.md`.
   > - **Update (2026-12-15, task #456, P470 — measurement-only):** P470 run 49464417575, current main `a47cdfcec2bb29f7d888015c78455c161d23f330`, seven ABBA rounds, 196 records; corrected `ns_per_op` paired GM [95% CI]: grow64 1.230 [1.219; 1.242], grow1k 1.018 [1.002; 1.034], growmix 1.174 [1.164; 1.184], regrow 1.121 [1.107; 1.135], large 0.675 [0.668; 0.682], wild 1.230 [1.214; 1.246], phase 1.155 [1.138; 1.171]. RSS ratio / signed delta MiB: grow64 1.122 / +142.0; grow1k 1.074 / +77.3; growmix 1.123 / +142.5; regrow 1.123 / +72.2; large 0.430 / -700.4; wild 0.283 / -301.7; phase 0.574 / -232.9. Memory is a breach only when both ratio >1.10 and signed delta >64 MiB; exact values in P470.
   > - **Evidence (#456, run `49464417575`):** `docs/perf/P470_G1_STANDING_20261215.md`, `docs/perf/P470_G1_STANDING_20261215_summary.csv`, `docs/perf/p470/raw.jsonl.gz`, `docs/perf/p470/summary.csv`, `docs/perf/p470/table.md`, `docs/perf/p470/manifest.sha256.txt`, `docs/perf/p470/p470_standing_digest.mjs`; P504 compact-prefix design (`docs/perf/P504_COMPACT_PREFIX_DESIGN.md`, follow-up remains unselected); P428 results/design and P427 limitation; P432/P434 residual/lever research; P419 carve-first results/recheck; P453 conditional carve-first design; P455 `large_dense` research and P429 large-dense levers design; P496 route diagnostics. Earlier evidence and chronology below remain relevant.
   > - **Historical status before task #460:** Lever D / #435 / item 160 was implemented only as default-off `free-route-bank-first`; at that point no run or activation measurement existed. Existing `bank_chance` / `bank_find_calls` / `bank_find_hits` were designated as scoped activation evidence, with P496's four-outcome population shadows treated separately. The manual paired slot was awaiting separate authorization then. Task #460 subsequently ran and archived the instrumented measurement; see the update/evidence below.
   > - **Evidence (#435):** `docs/perf/P435_FREE_ROUTE_BANK_FIRST_DESIGN.md`, `docs/perf/p435/p435_slot.yml`, `docs/perf/p435/p435_slot_tools.py`.
   > - **Update (2026-12-15, task #460, P435 — measurement-only):** archived run `49561542035`; production reduce/aggregate over all seven scenarios yields **NO-GO**. Instrumented A/B, not clean production A/B. Growmix ON/OFF 1.022423 [1.016758; 1.028120], ON/MI 1.355572 [1.318815; 1.393353]; regrow ON/OFF 1.040374 [1.028146; 1.052748]. Other five scenario guards pass. The instrumented run shows growmix +2.2% and regrow +4.0% slower; no causal reason is established. ON/MI 1.356 must not be directly compared with P470 production 1.17 because builds and hosts differ; runner model/physical identity is absent from artifacts. Feature remains opt-in/default-off; do not extrapolate this result to production.
   > - **Evidence (#460):** `docs/perf/P435_FREE_ROUTE_BANK_FIRST_RESULTS.md`, `docs/perf/P435_FREE_ROUTE_BANK_FIRST_RESULTS_summary.csv`, `docs/perf/p435/p435_results_digest.py`, `docs/perf/p435/results/`.
   > - **Update (2026-11-30, #238):** the paired rotation of the huge-page threshold (`P238_G1_THP_THRESHOLD_LINUX.md`, run `46359562818`) shows source B can be removed: threshold 4 is faster than the default 16 in every growth scenario with unchanged growth-scenario RSS and a higher peak RSS only in `wild` and `phase`; the change of the default from 16 to 4 is the separate `perf(runtime)` pull request. Source A (sidecar chunks) is untouched. The same run's counters show a large share of free-path tier-1 lookups missing in `wild` and `growmix` (lead for #229).
   > - **Evidence (#238):** `P238_G1_THP_THRESHOLD_LINUX.md`, `P238_G1_THP_THRESHOLD_LINUX_summary.csv`, `P238_g1_thp_paired_46359562818_raw.jsonl.gz`, `P238_g1_thp_paired_46359562818_evidence.jsonl.gz`, `scripts/p238_thp_paired_report.mjs`, `.github/workflows/g1-thp-paired.yml`.
   > - **Update (2026-11-30, #229):** the paired rotation of the free path's tier-1 cache size (`P239_G1_OWNCACHE_SIZE_LINUX.md`, run `46367808192`) supports the lead: in `wild` the miss share falls from 36.7% (16 entries) to 6.5% (64) and the time to 0.93 (32) and 0.90 (64) of the 16-entry time; `growmix` does not gain. The cache is a field of `HeapCore` (size pin 9216 B), so 256 entries do not build; 32 entries (+256 B per heap) is the candidate, a larger cache would have to live outside `HeapCore`.
   > - **Evidence (#229):** `P239_G1_OWNCACHE_SIZE_LINUX.md`, `P239_G1_OWNCACHE_SIZE_LINUX_summary.csv`, `P239_g1_owncache_paired_46367808192_raw.jsonl.gz`, `P239_g1_owncache_paired_46367808192_evidence.jsonl.gz`, `scripts/p239_owncache_report.mjs`, `.github/workflows/g1-owncache-paired.yml`.
   > - **Update (2026-11-30, #239):** the retry of 32 entries was rejected by the perf-gate (PR #339): the by-value move of `HeapCore` in `HeapRegistry::claim_impl` is one `memcpy` that costs 773 Ir and 8,192 Ir with 256 bytes more (glibc switches to `rep movsb`), so the cache size was not the cost. PR #340 builds the heap in its registry slot (`P250_HEAPCORE_IN_PLACE.md`): -777 Ir without LTO and -155 Ir with thin LTO per heap start in the gate benches that start the heap through `SeferAlloc`. The retry of `OWN_CACHE_SIZE` 32 follows on top of it.
   > - **Evidence (#239):** `P250_HEAPCORE_IN_PLACE.md`, `P250_HEAPCORE_IN_PLACE_summary.csv`, `P250_perfgate_main_46386174217.log.gz`, `P250_perfgate_branch_46399603293.log.gz`, `P250_callgrind_nolto_*.out.gz`, `scripts/p250_heapcore_inplace_report.mjs`.
   > - **Update (2026-11-30, #229):** the retry of 32 entries (PR #341) also needed the `HeapCore` size pin raised 9216 -> 9472 B: `--all-features` is 9208 B, so PR #339 had failed that build as well as the perf-gate. Instruction cost on the gate (`P251_OWNCACHE32_IR.md`): +125 Ir (thin LTO) and +202 Ir (no-LTO) once per heap start on the production cold row, +32 Ir per released segment (`own_cache_clear` scans every entry), no per-operation path moves; the remaining constructor copies that grow with the cache are task #240.
   > - **Evidence (#229, Ir):** `P251_OWNCACHE32_IR.md`, `P251_OWNCACHE32_IR_summary.csv`, `P251_perfgate_own32_46413154813.log.gz`, `P251_callgrind_nolto_*.out.gz`, `scripts/p251_owncache32_ir_report.mjs`.
   > - **Update (2026-11-30, #238 source A):** the paired rotation of the leaf-chunk pool (`P253_G1_LEAFPOOL_LINUX.md`, run `46428072401`) shows source A can be removed: with chunks from index 4 on taken from huge-page-advised slabs the growth scenarios are faster in every repetition (0.926 to 0.965 of the time), `grow1k` page faults fall 24,997 -> 9,643, peak and end RSS do not move; `wild` and `phase` are unchanged. The pool is the `perf(runtime)` change of the same pull request. Remaining page faults of the growth scenarios (first four chunks of each table, the first small segments, other metadata) and the user-time gap are open. Instruction cost of the pool (`P254_LEAFPOOL_IR.md`): production cold row +7 Ir with thin LTO and +1 Ir without LTO, no per-operation path moves.
   > - **Evidence (#238 source A):** `P253_G1_LEAFPOOL_LINUX.md`, `P253_G1_LEAFPOOL_LINUX_summary.csv`, `P253_g1_leafpool_paired_46428072401_raw.jsonl.gz`, `P253_g1_leafpool_paired_46428072401_values.txt`, `P253_g1_leafpool_paired_46428072401_bin.sha256`, `P253_g1_leafpool_paired_46428072401_machine.txt`, `scripts/p253_leafpool_report.mjs`, `.github/workflows/g1-leafpool-paired.yml`; instruction counts: `P254_LEAFPOOL_IR.md`, `P254_LEAFPOOL_IR_summary.csv`, `P254_perfgate_pool_46455283643.log.gz`, `P254_perfgate_control_46449071457.log.gz`, `P254_callgrind_*.out.gz`, `scripts/p254_leafpool_ir_report.mjs`.
   > - **Update (2026-12-02, #275, SEPARATE lever — refill scan-skip, NOT the leaf-chunk pool above):** the bounded negative scan in the NULL-sidecar arm (63 consecutive negative discoveries skip the O(S) scan, every 64th runs it; measurement-branch commit `83b7cc2654`, never merged) is a measured NO-GO: run `46887387229` of `g1-leafpool-paired.yml` (12 reps, six G1 scenarios, Callgrind cache simulation) has the paired head/base 95% interval of the log ratios containing 1 in ALL six scenarios while the `ctl/base` noise floor also contains 1 everywhere; Ir/op falls only ~2 in the four growth scenarios (-1.58% of base Ir/op 144.96 in grow64) and does not move paired time; RSS/faults unchanged. The artifact carries NO path-activation oracle — Callgrind totals do not prove the skip branch fired; any future GO attempt must add a counter oracle first. Item 160's overall Linux G1 gap (page faults + user time) remains OPEN, untouched by this lever. Full narrative: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § 160.
   > - **Evidence (#275):** `P253_REFILL_SCAN_SKIP_NOGO.md`, `P253_REFILL_SCAN_SKIP_NOGO_summary.csv`, `P253_refill_nogo_46887387229_raw.jsonl`, `P253_refill_nogo_46887387229_machine.txt`, `P253_refill_nogo_46887387229_base_tree.txt`, `P253_refill_nogo_46887387229_bin.sha256`, `P253_46887387229_callgrind_stdout.jsonl`, `P253_46887387229_callgrind_totals_excerpt.txt`, `scripts/p253_refill_scan_skip_report.mjs`.
   > - **Update (2026-12-03, #286 and #279):** the instruction levers left in the growth free path are small. With the per-flush counts of `docs/research/253D_flush_run_bookkeeping.md` §5, removing the zeroing of `recycled_bases` (`MaybeUninit`) is at most 0.559 Ir per operation in `growmix` and 0.560 in `grow64` (0.19% of 288.09 Ir per operation) and the reload hoist 1.3–2.2 Ir per operation; a closely related edit (item 128, K6) measured below the layout-noise floor. Storing the segment root in the magazine slot is capped at 12.69 Ir per operation and exceeds the `HeapCore` size pin when done naively (`docs/research/253C_flush_segment_lookup.md`); a direct push of the freed block is ruled out by R1-01. P284 showed on the RP2 owner phase that the time per instruction, not the instruction count, separates Sefer from mimalloc; the same reading is a hypothesis for the growth scenarios. The next lever is the placement of the hot per-segment state: the design study `docs/research/279_hot_segment_state_design.md` recommends a staged dense per-heap table (read-mostly mirror first, then live count and bin heads, directory merge last) and rejects a colored header and a global dense table; each stage is gated on a paired cache simulation, a perf-gate per-operation Ir delta of exactly zero and the paired time of `g1-wild-judge`. Whether simulated miss reductions reach wall time is open (the colored-header measurement of P221 was NULL). Nothing of this is implemented.
   > - **Evidence (#286, #279):** `docs/research/279_hot_segment_state_design.md`, `docs/research/253D_flush_run_bookkeeping.md`, `docs/research/253C_flush_segment_lookup.md`, item 128 of this index.
   > - **Update (2026-12-04, #287 S1):** the first stage of the hot-segment-state design (a write-once `{kind, slot}` mirror read by the own-free lane and by discovery; draft PR 386, closed) is a NO-GO as implemented: the perf-gate run `47269878951` is red in both rows (76 of 106 benches change; 11 thin-LTO and 9 no-LTO benches exceed +10%, the largest `oscillating_live_set_16b` at +19.6%), the allocation hit path is unchanged (148 Ir hit minus prefill in base and head) and the alloc-only benches carry a constant of +880 (thin-LTO) and +835 (no-LTO) Ir. The paired cache simulation and `g1-wild-judge` were not run (the Ir gate comes first). The placement of the hot state stays the open lever; a variant that carries the kind or its validity in the memo entry the free lane already reads (a register compare, no extra load) is not implemented and not measured.
   > - **Evidence (#287 S1):** `docs/perf/P287_HOT_ROW_MIRROR_S1_IAI_NOGO.md`, `docs/perf/P287_HOT_ROW_MIRROR_S1_IAI_NOGO_summary.csv`, `docs/perf/p287/` (raw job logs, `iai_gate_report.mjs`).
   > - **Update (2026-12-04, #288):** control run of the G1 wild judge on `main` at `16887217` (run `47271416355`, AMD EPYC 9V45, 7 rounds of ABBA): clean Sefer over mimalloc in time, paired over rounds with 95% intervals, is 1.060 (`grow1k`), 1.091 (`phase`), 1.247 (`grow64`), 1.252 (`growmix`), 1.268 (`regrow`), 1.275 (`wild`) and 0.699 (`large`); peak RSS 1.074 to 1.123 in the growth scenarios and 0.430 / 0.283 / 0.574 in `large` / `wild` / `phase`. The six slower scenarios were 1.21 to 1.71 in the judge of P237 (another runner CPU, ratio of medians). The goal of being faster in every scenario is not met; the cause of each of the six gaps on this commit is not established (P288 §0 point 5 withdraws the earlier clause "not instruction-bound (P284)", which extended a result of the RP2 owner phase to G1; the latest per-scenario decomposition, P220 on `d5e89119`, predates the levers of 27 November to 3 December), the instruction levers of the growth free path are about 1% (#286) and the first hot-state mirror failed the perf-gate (P287).
   > - **Evidence (#288):** `docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md`, `docs/perf/P288_STANDING_VS_MIMALLOC_20261204_summary.csv`, `docs/perf/p288/` (raw records, the judge's outputs, reducer).
   > - **Update (2026-12-04, #260, THP `always`):** per-mapping attribution (P289, run `47274217867`, `wild` and `phase`, system THP `always` against `madvise`): Sefer's peak resident set is 9.45 / 3.24 times its `madvise` value and 2.68 / 1.86 times mimalloc's (`wild` / `phase`), its time 1.22 / 1.10 times its `madvise` time; mimalloc does not change between the modes (its 1 GiB arena is advised by the allocator). The extra 1018 MiB (`wild`) and 670 MiB (`phase`) are resident in the same anonymous mappings of 8 MiB and more that hold 27 and 13 MiB under `madvise`, all huge-backed, touched sparsely (resident fraction 0.44–0.45 and 0.25 of their size, against 0.01); the dense 4–8 MiB mappings are identical in both modes. Which allocator structure those mappings are is not established (the judge's `thp_res` and `thp_hinted` fields are zero stubs without `internals`). Candidate lever, not implemented: `MADV_NOHUGEPAGE` on mappings the allocator does not advise, so that `always` behaves like `madvise` (upper bound from the `madvise` rows: `wild` 1126 → 119 MiB and 24.02 → 19.64 ns/op, `phase` 1016 → 314 MiB and 16.81 → 15.32 ns/op), at the cost of the kernel's huge pages for dense unadvised mappings.
   > - **Evidence (#260):** `docs/perf/P289_THP_ALWAYS_ATTRIBUTION.md`, `docs/perf/P289_THP_ALWAYS_ATTRIBUTION_summary.csv`, `docs/perf/p289/` (judge records, `smaps` snapshots, reducer, measurement-branch patch).
   > - **Update (2026-12-04, #289, P290):** the candidate lever of the update above is measured on a measurement branch (run `47280471800`, paired rotation lever / base / mimalloc, five repetitions, THP `always` and `madvise`): an explicit no-THP advice on a fresh Large reservation below the advice minimum (one call in the ineligible branch of `advise_fresh_large`) lowers Sefer's time under `always` to 0.599 (`wild`), 0.777 (`phase`) and 0.643 (`large`) of the unmodified build and its peak resident set from 1126 to 123 MiB, from 1016 to 316 MiB and from 1261 to 732 MiB; `grow64` and `growmix` do not move (1.003 and 1.018, intervals containing 1) and under `madvise` all five ratios are 0.994–1.001 with identical resident sets. The sparse mappings of the base build appear in the lever build as 590 (`wild`) and 722 (`phase`) separate 4 MiB mappings, consistent with dedicated Large mappings. The product change (code, tests, documentation) is task #289.
   > - **Evidence (#289, P290):** `docs/perf/P290_LARGE_NOHUGEPAGE_LEVER.md`, `docs/perf/P290_LARGE_NOHUGEPAGE_LEVER_summary.csv`, `docs/perf/p290/` (raw records, `smaps` snapshots, reducer, measurement-branch patch).
   > - **Update (2026-12-04, #292, P292):** decomposition of the six G1 gaps on `main` at `688d7884` (run `47319683265`, AMD EPYC 9V45, THP `madvise`, 15 ABBA repetitions at scale 1, 9 at scale 0.25, Callgrind with a simulated 32 MiB last-level cache). Process CPU ratio Sefer / mimalloc at scale 1: `grow64` 1.192, `growmix` 1.311, `regrow` 1.265, `wild` 1.270, `phase` 1.130, `grow1k` 1.030 (interval contains 1), `large` 0.679. Instructions explain `grow64` fully (Ir ratio 1.324 against CPU 1.192) and `growmix` and `wild` partly (ln Ir ratio / ln CPU ratio 0.51 and 0.30); in `grow1k`, `regrow` and `phase` Sefer executes fewer instructions (0.834, 0.920, 0.995) and is not faster. Simulated LL read misses in Sefer's allocator code are 98 to 312 times mimalloc's in `grow64`, `grow1k`, `growmix` and `wild` (30 times in `phase`, 2.1 times in `regrow`) and sit in few functions: `find_segment_with_free_impl` (7.20 M of 7.30 M in `grow64`), `flush_class_internal` (2.78 M of 5.02 M in `growmix`), `lane_second_chance` and `lane_bank_chance` (0.44 M of 0.49 M in `wild`); whether they carry the time gap is not established (no hardware counter). The `wild` gap depends on the heap size (CPU ratio 0.925 at scale 0.25, 1.270 at scale 1). Candidate levers are listed in the tasks that follow this report; none is measured.
   > - **Evidence (#292, P292):** `docs/perf/P292_G1_DECOMPOSITION.md`, `docs/perf/P292_G1_DECOMPOSITION_summary.csv`, `docs/perf/p292/` (raw records, Callgrind listings, reducer, measurement-branch patch).
   > - **Update (2026-12-06, #300, P300):** the aliasing hypothesis is **not supported**. An opt-in per-segment coloring of the hot metadata (64 colors, measurement branch, run `47583704405`, hosted AMD EPYC 9V74, THP `always` and `madvise`, 9 paired repetitions, 7 scenarios) removes the simulated last-level read misses of the allocator's four functions almost entirely (`find_segment_with_free_impl` in `grow64` 7,200,298 to 71; `flush_class_internal` in `growmix` 2,777,400 to 811; `lane_second_chance` in `wild` 279,794 to 195; `flush_class_internal` in `phase` 122,976 to 230) but the process CPU does not fall: color / base under `always` is 1.0298 (`grow64`), 1.0116 (`growmix`, interval contains 1), 1.0306 (`regrow`), 0.9962 (`wild`, contains 1), 1.0312 (`phase`), 0.9834 (`large`); under `madvise` 1.0241, 1.0130, 1.0268, 1.0077 (contains 1), 1.0268, 0.9881 (contains 1); the control (base binary again) contains 1 in all 14 cells. Consequence: levers justified only by fewer simulated misses from separating metadata (header read of the free lane, bin heads and live counters out of the aliased area) lose that justification; the remaining candidates are instruction-count levers, the kernel-time and page-fault differences and the metadata footprint.
   > - **Evidence (#300, P300):** `docs/perf/P300_COLORING_TEST.md`, `docs/perf/P300_COLORING_TEST_summary.csv`, `docs/perf/p300/` (raw records, raw Callgrind profiles and listings, reducer, measurement-branch patch).
   > - **Update (2026-12-06, #302, design only):** `docs/research/302_single_class_tiles_design.md` evaluates 64 KiB size-segregated Small tiles as a design. No runtime change or measurement. The 6.25% StateByte layout footprint is not established as a cause of the P292 RSS ratios (release StateByte accesses are cfg-elided; the document separates logical, reserved and resident bytes). After P300 (coloring removed the simulated misses without a time effect) this lever stands on memory footprint and instruction count only. Next trigger: correctness and layout review, then a paired `g1-leafpool-paired` CI pilot with perf-gate Ir, RSS, faults and time before any implementation or win claim.
   > - **Update (2026-12-06, #306, census):** `docs/perf/VS_MIMALLOC_CENSUS_20261206.md` collects every committed comparison with mimalloc. Finding: outside the seven G1 scenarios no committed measurement exists on current `main`; the non-G1 families (RP2 owner phase, MT macro larson and mstress, realloc, zeroed and aligned allocation, memory on those shapes) are known only from older trees, so the current non-G1 standing against mimalloc is **unknown**, not a confirmed loss or win. Next trigger: one paired standing run of those families on current `main`.
   > - **Update (2026-12-06, #304, design only):** `docs/research/304_fault_retention_lever_design.md` inventories every source of page faults, decommit and recommit on the small, sidecar and Large paths, the knobs that trade resident memory for faults and the judge interface. Motivation (P292): in `phase` and `wild` Sefer has a large resident-set margin over mimalloc (0.574 and 0.283) but 8.8 and 12.4 times its minor faults. Verdict: go for a measurement phase (paired configuration arms: default, no pool, a higher ceiling with an activation oracle), no go for any product change now; no measurement was run for the document.
   > - **Update (2026-12-06, #305, design only):** `docs/research/305D_flush_bin_live_prefetch_design.md` closes lever D in its placement form: the flush path reads the bin head and updates the live count once per contiguous run, not per block, and after P300 (coloring removed the simulated misses without a time effect) the placement, coloring, prefetch and per-segment grouping variants are not recommended. The only exact code-generation candidate is the zero-initialisation of the recycled-base prefix (about 0.56 Ir per operation in `growmix`). No measurement was run for the document.
   > - **Update (2026-12-06, #294, verdict of the first lever wave):** (A) free lane without the segment-header read: **NO-GO**. A lane threshold or kind kept in the memo, own-cache or bank entry would drop the rejection of a corrupted `kind` byte that `tests/r6_t33_t05_own_free_kind_and_class.rs` pins (`SegmentHeader::kind_at` turns bytes outside `{0,1,2}` into `Unknown`), `HeapCore` has 8 bytes of room (9464 of 9472) and the memo-kind variant already failed the perf-gate once (P287 S1: 76 of 106 benchmarks, +19.6% at most); revisit only if the corruption contract is relaxed under a separate feature. (B) refill without the validating `linear_scan`: **NO-GO**. The scan is the way an own-thread free that landed in another segment's bin table is found again; skipping it sends the refill to a bump carve and raises the resident set, the out-of-memory rescue does not undo it, and the directory is NULL below 32 table slots, where P253 measured the skip at -2 to -2.7 Ir per operation with no resolvable time gain; an activation oracle was written and archived, not merged. (C) coloring: not supported (P300). (D) flush bookkeeping: placement, coloring, prefetch and grouping variants not recommended (305D), one exact code-generation candidate remains (about 0.56 Ir per operation in `growmix`). (E) single-class tiles: conditional correctness-first pilot, no implementation (302). (F) fault retention: measurement phase first (304, task 307). What is left that is measured: the Large no-hugepage policy (#289, PR 394, measurement slot prepared), the non-G1 standing against mimalloc (task 308) and the pool-configuration arms (task 307).
   > - **Update (2026-12-06, #293, P303):** the final patch of the Large no-hugepage policy (PR 394, `d8e20bc9`) against `main` `5d876fd6`, one paired CI run (`47599964697`, hosted AMD EPYC 9V45, THP `always` and `madvise` written and read back, nine repetitions at scales 1 and 0.25, mimalloc through the same judge). Under `always`, scale 1, time lever / base: `wild` 0.750 [0.693; 0.810], `phase` 0.861 [0.841; 0.882], `large` 0.726 [0.717; 0.735], peak resident set 123 / 1126, 316 / 1016 and 732 / 1261 MiB (the prototype's P290 numbers); the growth scenarios' intervals contain 1. Under `madvise` every interval contains 1 except `large` 1.018 [1.004; 1.033] (the call is wasted there). The activation oracle is confirmed (16 below-minimum Large blocks: 16 VMAs with `nh` on the lever, one merged VMA with 67,584 KiB of `AnonHugePages` on the base). Pre-registered criteria: 12 pass, 4 fail (the three time bounds copied from the prototype on another runner, and `large` under `madvise`). PR 394 merged on this evidence; the cost under `madvise` is a follow-up (skip the call when the system mode is not `always`).
   > - **Evidence (#293, P303):** `docs/perf/P303_LARGE_NOHUGEPAGE_FINAL_PATCH.md`, `docs/perf/P303_LARGE_NOHUGEPAGE_FINAL_PATCH_summary.csv`, `docs/perf/p303/` (raw record, oracle snapshots, identities, reducer, overlay, workflow patch).
   > - **Update (2026-12-06, #307, P307):** lever F (retention through the small-segment pool) is **not supported**. One paired CI run (`47602936202`, hosted AMD EPYC 7763, THP `always` and `madvise`, nine repetitions, scale 1) of the stock pool, no pool (both limits 0), a ceiling of 256 and mimalloc: in `phase` and `wild` the process CPU, the minor faults and the peak resident set of the no-pool and the high-ceiling arms do not move (for example `wild` under `always` 0.9931 [0.9874; 0.9988] and 0.9990 [0.9940; 1.0040] of the stock arm; minor faults 1.0002 and 1.0006); without the pool `phase` takes 5.6% (`always`) and 1.2% (`madvise`) more faults. The pool is nearly off the path of these scenarios: 15 pool reuses in `phase`, none in `wild`, `grow1k`, `regrow`, `large`, and the same 508 and 227 released segments with a higher ceiling. The P292 asymmetry reproduces on this runner under `madvise` (Sefer takes 8.8 and 12.4 times mimalloc's faults in `phase` and `wild` with 0.574 and 0.283 of its resident set) and is not caused by pool retention; the other configuration axes (Large cache, depot, sidecar slab, `huge_page_after_segments`) were not varied.
   > - **Evidence (#307, P307):** `docs/perf/P307_POOL_ARMS.md`, `docs/perf/P307_POOL_ARMS_summary.csv`, `docs/perf/p307/` (raw record, counters evidence, identities, reducer, measurement-branch patch).
   > - **Update (2026-12-06, #308, P308):** the non-G1 families against mimalloc on current `main`, one paired CI run (`47604837498`, `production`, THP `madvise`, nine repetitions, two jobs on two AMD EPYC hosts). Time ratios Sefer / mimalloc: small direct, churn and churn_write faster in 11 of 12 cells (0.269 to 0.885), the one loss `direct` 16 B 1.146 [1.130; 1.162] (the BT1 cell); RP2 owner phase 0.903, 0.937, 0.865 and 1.084 [1.063; 1.106] for 64 x 64 (the P281 gaps of up to 4.66 are not reproduced); MT macro `larson` and `mstress` at 1 and 4 threads 0.767 to 0.937, nowhere slower; **realloc chains with a copied payload are slower in all four growth cells**: `geometric_x2_4mib` 4.414 [4.193; 4.647], `geometric_x1p25_1mib` 3.825, `geometric_x1p5_1mib` 1.965, `shrink_grow_osc` 1.532 (a first run on an Intel host: 2.048, 2.834, 1.357, 1.077). Not measured: `calloc`, `alloc_zeroed`, aligned 64 B and 4096 B (no judge); resident-set columns of the MT and realloc families are unusable (the Python driver's resident set is in the child's `maxrss`). New open work: the large-realloc copy (task 310).
   > - **Evidence (#308, P308):** `docs/perf/P308_NONG1_STANDING.md`, `docs/perf/p308/` (raw records, tables, CSV, reducer, per-run helper, measurement-branch patch).
   > - **Update (2026-12-06, #311, P311):** `alloc_zeroed` (calloc shape) and aligned allocation against mimalloc, one paired CI run (`47614303900`, `production`, hosted AMD EPYC 9V74, THP `madvise`, nine repetitions, 504 launches, process per launch, direct `GlobalAlloc` calls). Time ratios Sefer / mimalloc: `alloc_zeroed` 16 B, 256 B and 4 KiB 0.632 to 0.992 (16 B and 256 B fresh at par), 1 MiB warm 0.859 and **1 MiB fresh 1.139 [1.111; 1.169]**, the only significant loss of fourteen cells; aligned 4 KiB (align 64 and 4096) 0.324 to 0.380; aligned 64 B at par (0.903 and 1.108, intervals contain 1). The 1 MiB loss is system time: 37632 minor faults and 0.0630 s system CPU for Sefer against 172 and 0.0075 s for mimalloc (fresh), Sefer user CPU lower; the cause of the faults is not established.
   > - **Evidence (#311, P311):** `docs/perf/P311_ZEROED_ALIGNED_STANDING.md`, `docs/perf/p311/` (raw records, tables, CSV, reducer, per-run helper, measurement-branch patch); judge `examples/p311_zeroed_aligned_judge.rs`.
   > - **Update (2026-12-06, #310 and #312, research notes):** two design-only notes, both NO-GO for code now. `docs/research/310_large_realloc_copy_design.md`: mimalloc also copies on a moved realloc (no `mremap` in the bundled sources), so the copied-realloc gap (P308: 1.5 to 4.4 times slower) is not a missing remap; the realloc gate runs all twelve cells in one process, so per-cell faults and system time are unknown (whole child: 1827 minor faults for Sefer against 115 for mimalloc). `docs/research/312_zeroed_1mib_faults_design.md`: the `alloc_zeroed` 1 MiB fresh loss of P311 (37632 minor faults against 172) is not attributed by `wait4`; the candidate causes are an explicit zero pass on a large-cache hit, pages returned to the kernel, and THP. **Next trigger:** a per-phase fault probe (`getrusage` around setup, timed region and teardown, Sefer large-cache and zero-pass counters) that settles both.
   > - **Update (2026-12-06, #313, P313):** the per-phase fault probe (`getrusage` at the phase boundaries, Sefer counters outside the timed region), one paired CI run (`47629027749`, hosted Intel Xeon Platinum 8370C, THP `madvise`, 216 launches). `alloc_zeroed` 1 MiB on this host: warm 1.030 [1.007; 1.054], fresh 1.055 [1.043; 1.067] (the AMD host of P311 gave 0.859 and 1.139). The faults fall inside the timed region and match the working set in 4 KiB pages (timed minor faults Sefer / mimalloc: warm 16130 / 26, fresh 33783 / 75); Sefer's counters show a large-cache hit and an explicit zero pass on every operation after the first blocks, user CPU is equal and system CPU differs; the cost is one-time per page. **Not established:** why mimalloc needs so few faults (huge-page residency is not recorded). Realloc chains on this host: Sefer faster or at par (x2 to 4 MiB cold 0.602, warm 1.042; x1.25 cold 0.684, warm 0.653); the P308 gaps do not reproduce here, and the x1.25 chain ends at 96256 B, so it is not a Large cell.
   > - **Evidence (#313, P313):** `docs/perf/P313_FAULT_PROBE.md`, `docs/perf/p313/` (raw records, report, reducer, per-run helper, measurement-branch patch); probe `examples/p313_fault_probe.rs`.
   > - **Update (2026-12-06, #314, P314):** the probe with `smaps_rollup` columns and the R34-23 realloc gate in one job on one host, three runs (`47640315322`, `47640477327`, `47640482432`; AMD EPYC 9V45, 7763, 9V45; THP `madvise`; 252 launches each). **mimalloc's working set is backed by huge pages and Sefer's is not** (`AnonHugePages` at the end of the phase, Sefer / mimalloc: `alloc_zeroed` 1 MiB warm 0 / 98304 KiB, fresh 0 / 143360 KiB; Sefer's timed faults are 4 KiB faults, 16129 or 16130 warm and 33782 or 33783 fresh against 25 and 74), the same on all three hosts. **The P308 realloc gap reproduces on all three AMD hosts, in the gate** (x2 to 4 MiB copied 4.862, 4.331, 5.150; x1.25 4.412, 4.467, 4.933; x1.5 2.012, 1.988, 2.350) **and in the probe** (x2 warm 2.481, 2.255, 2.606), and is absent on the Intel Xeon Platinum 8370C of P313: the gap is a property of the host type. `alloc_zeroed` 1 MiB ratios vary by host (warm 1.041, 1.253, 0.898; fresh 1.175, 1.348, 1.025). **Next:** test the lever the data points to without a product change: a probe arm configured with `huge_page_mode` Always and a 1 MiB block minimum, watching resident set and the wild and phase judges.
   > - **Evidence (#314, P314):** `docs/perf/P314_HUGE_PAGES_AND_GATE_SAME_HOST.md`, `docs/perf/p314/` (three runs: raw records, reports, cross-run summary and CSV, summary tool, measurement-branch patch); probe `examples/p313_fault_probe.rs`, reducer `docs/perf/p313/p313_reducer.py`.
   > - **Update (2026-12-06, #315, P315):** the probe arm `sefer-thp` (the same allocator configured with `huge_page_mode` Always and a 1 MiB block minimum) against default `sefer` and mimalloc, three runs on three host types (`47656198306` AMD EPYC 9V45, `47657411299` Intel Xeon 6975P-C, `47657415350` AMD EPYC 7763; THP `madvise`; 972 launches each); configuration verified on every `sefer-thp` launch. **Blocks of about 1 MiB: no effect** (advised bytes 0, faults and huge-page residency equal to the default arm, ratio to default 0.994 to 1.011), because the policy advises only the 2 MiB-multiple prefix of the payload span (`ThpAdvice::extent`). **The x2 chain up to 4 MiB: 1.4 to 2 times faster than the default arm** (cold 0.555, 0.798, 0.555; warm 0.515, 0.724, 0.506) with faults 489 against 1000 and one more huge page of resident set; against mimalloc warm 1.244, 0.852, 1.189 (the default arm is about 2.4 on the AMD hosts). The x1.25 chain (94 KiB) is unaffected and slower than mimalloc on the two AMD hosts only. **Open for the owner:** lower the default `huge_page_block_min_bytes` below 8 MiB (the wild and phase judges for the resident-set cost must run first), and a construction for blocks below 2 MiB.
   > - **Evidence (#315, P315):** `docs/perf/P315_THP_ADVICE_LEVER.md`, `docs/perf/p315/` (three runs: raw records, reports, cross-run summary and CSV, summary tool, measurement-branch patch); probe `examples/p313_fault_probe.rs` (arm `sefer-thp`), reducer `docs/perf/p313/p313_reducer.py`, note `docs/research/315_thp_small_large_lever.md`.
   > - **Update (2026-12-06, #317, research):** the x1.25 realloc chain (64 B to 96256 B, small segments) is slower than mimalloc on the two AMD hosts only (1.35 to 1.54) and faster on the Intel hosts (0.63 to 0.74); `moved` is 32 of 32 for all three arms, so in-place growth is not the difference, and growth inside the slot is not available (every step crosses a size class). **Strongest lead, unmeasured:** the timed phase of Sefer takes 143 (cold) or 128 (warm) minor faults in 4 KiB pages against 1 for mimalloc, whose timed phase gains one 2 MiB huge page; the AMD gap of run 1 (47 us per chain) is the cost of 143 faults at about 0.33 us each. **Open:** a fault-cost microprobe on both host types decides it; the default `huge_page_after_segments = 1` should already advise the first small segment, yet `AnonHugePages` of Sefer is 0 in these cells, and why is not established. Evidence: `docs/research/317_small_realloc_x125_gap.md`.
   > - **Update (2026-12-06, #318, P318):** the probe `examples/p318_first_touch_probe.rs` (no allocator; first touch of 143 fresh 4 KiB pages against one write into a fresh 2 MiB region with `MADV_HUGEPAGE`, with resident controls) ran in the same CI job as the P313 x1.25 cells, four runs on four hosts (`47692743365` AMD EPYC 7763, `47693326019` AMD EPYC 9V74, `47693330691` Intel Xeon 8573C, `47693336499` AMD EPYC 9V45; THP `madvise`). **On all three AMD hosts the preregistered rule is met:** the 143 small first touches cost 1.24, 2.07 and 3.03 times the cold gap of the chain (1 138 to 1 622 ns per touch on these hosted VMs). **The Intel clause is rejected:** one huge-page first touch costs 95 158 ns, the 143 small ones 202 858 ns, and mimalloc's chain is the slow one there (288 804 ns against 113 622 to 156 361 on AMD), cause not established. The first touch is 0.79 to 0.90 of the Sefer cold chain on every host; a calculation (not a measurement) puts the chain at 0.58, 1.05, 0.48 and 0.90 of mimalloc's if the small touches were replaced by one huge-page touch. Source reading: the chain lives in the unhinted primordial small segment, so `huge_page_after_segments` never fires for it. **Next:** the lever experiment (#319) that advises the primordial segment before its first touch, with the resident-set and start-time price measured on the same slot.
   > - **Evidence (#318, P318):** `docs/perf/P318_FIRST_TOUCH_COST.md`, `docs/perf/p318/` (four runs: raw records, reports regenerated with the fixed reducer and the CI reports, cross-run summary and CSV, summary tool, measurement-branch patch), probe `examples/p318_first_touch_probe.rs`, note `docs/research/318_small_segment_thp_hint.md`.
   > - **Update (2026-12-07, #316, P316):** the price of a lower `huge_page_block_min_bytes` measured with the judge of PR 422 (`g1_wild_judge`, arms `sefer`, `sefer_thp2`, `sefer_thp4`, `mi`; `wild`, `phase`, `large` and the controls `grow64`, `growmix`; seed 1, scale 1; THP `madvise` and `always`; three runs `47721785783` Intel Xeon 8370C, `47721790689` Intel Xeon 6975P-C, `47721795433` AMD EPYC 9V74; eight repetitions, 320 launches each). **The preregistered criteria reject it:** the time criterion (ratio at most 0.80, upper bound below 1) is met in none of 36 cells, the memory criterion (at most 1.10 and 64 MiB) is violated in 21, no cell passes. Under `madvise`, `sefer_thp2` gives no time gain on `wild` (1.027, 1.019, 0.982) and `phase`, makes `large` slower (1.197, 1.199, 1.026) and grows the peak resident set of `wild` by 54% (119 to 183 MiB) and of `large` by 29%; under `always` it brings back the regression of P290 (`wild` 123 to 1126 MiB, 1.61 and 1.64 times slower on the Intel hosts). **The default minimum of 8 MiB stays.** Open: a targeted construction for blocks that grow through realloc (advice only there), unmeasured.
   > - **Evidence (#316, P316):** `docs/perf/P316_LOWER_THP_MINIMUM_PRICE.md`, `docs/perf/p316/` (three runs: raw records, `smaps` snapshots, reports regenerated with the fixed reducer, cross-run summary and CSV, summary tool, measurement-branch patch), judge `examples/g1_wild_judge`, note `docs/research/316_thp_min_cost_judge.md`.
   > - **Update (2026-12-07, #322, P322):** the G1 scenarios over 16 odd seeds at scales 0.25 and 1, arms `sefer`, `mi`, `sys`, six paired repetitions per seed, seven CI runs on four host models (AMD EPYC 9V74, 9V45, 7763 and Intel Xeon 6975P-C; THP `madvise`), loss rule fixed in advance (point above 1.03 and the lower 95% bound above 1). **17 of 22 ensembles are losses and all 11 at scale 1; in every loss all 16 seeds are above 1.03, so the seed is not the cause.** At scale 1: `wild` 1.466 and 1.463 (AMD 9V74), 1.078 (Intel 6975P-C), `growmix` 1.178 and 1.270, `regrow` 1.283 and 1.098, `grow64` 1.225 and 1.188, `phase` 1.178 and 1.132; `wild` flips with the heap size on every host (0.944, 0.973 and 0.606 at scale 0.25). Against the system allocator both allocators are far ahead. The non-`wild` runs all landed on AMD hosts. **Next:** each loss goes to the profiling packet of #320 (`loss_id` in `docs/perf/p322/run*/losses.jsonl`), scale-1 heaps, not a substitute.
   > - **Evidence (#322, P322):** `docs/perf/P322_G1_SEEDS_VS_MIMALLOC.md`, `docs/perf/p322/` (seven runs: raw records, reports regenerated with the fixed reducer and the CI outputs, loss lists, cross-run board and CSV, driver, reducer, summary tool, measurement-branch patch), slot template `.github/workflows/p322-slot.yml.txt`, judge `examples/g1_wild_judge`, plan `docs/research/321_standard_benchmark_coverage.md`.
   > - **Update (2026-12-07, #322, P322 addendum):** four more runs of the same slot put the non-`wild` scenarios on two Intel models (Xeon Platinum 8573C, Xeon 6975P-C) and repeated AMD 9V74 and 9V45: 15 of 16 ensembles are losses, all 8 at scale 1 (Intel at scale 1: `grow64` 1.278, `regrow` 1.099 on the 6975P-C, `growmix` 1.118, `phase` 1.080 on the 8573C); with P322, 32 of 38 ensembles and all 19 at scale 1 on five host models. `grow64` on Intel does not shrink at scale 0.25 (1.308), so the heap size does not explain it. **Next:** the profiling packet (#320) for the scale-1 losses; `grow64` on Intel separately.
   > - **Evidence (#322, P322 addendum):** `docs/perf/P322B_G1_SEEDS_INTEL_COVERAGE.md`, `docs/perf/p322b/` (four runs, raw records, regenerated reports, board and CSV), summary tool `docs/perf/p322/p322_summary.mjs` (footer wording fixed).
   > - **Update (2026-12-07, #324, P324):** the G1 judge read `/proc/self/smaps` inside its timed region and the cost depends on how the allocator maps its memory (share of the old timed region in `wild` at scale 1: sefer 13.25% to 15.75%, mi 1.32% to 1.39%; `phase` at scale 1: sefer 2.49% to 2.81%, mi 0.41% to 0.45%; the other scenarios below 1%). The judge now excludes the sampler time from `ns_per_op` (`ns_per_op_raw` keeps the old definition). On AMD `wild` at scale 1 falls from 1.439 to 1.486 to 1.248 to 1.308 (still a loss), `wild` at scale 0.25 is a win (0.837 to 0.932), `phase` at scale 1 is 1.137 to 1.151; `grow64`, `growmix`, `regrow` do not move (at most 0.003). Earlier G1 numbers (P288 to P322) keep the old definition. **Next:** the corrected slot on Intel hosts; profile `wild` at scale 1 without the sampler (#320).
   > - **Evidence (#324, P324):** `docs/perf/P324_G1_JUDGE_SAMPLER_COST.md`, `docs/perf/p324/` (four runs, raw records, regenerated reports, sampler tables and loss board, `p324_sampler.py`), judge change `examples/g1_wild_judge/` (`enabled.rs`, `smaps.rs`).
   > - **Update (2026-12-07, #324, P324 addendum):** seven more runs of the corrected judge, three on Intel hosts (Xeon 6975P-C and Platinum 8573C): the sampler share of the old timed region in `wild` at scale 1 is sefer 5.18% to 5.45% and mi 0.55% to 0.60% on Intel (AMD 13.93% to 15.28% and 1.16% to 1.63%); corrected on Intel `wild` at scale 1 is 1.047 to 1.058 (raw 1.098 to 1.111) and `phase` 1.043 to 1.048 (raw 1.051 to 1.058), both small losses; `wild` at scale 0.25 is a win on Intel too. **Next:** profile `wild`/`phase` at scale 1 without the sampler (#320); Intel `grow64` separately.
   > - **Evidence (#324, P324 addendum):** `docs/perf/P324B_G1_JUDGE_INTEL_AND_REPEATS.md`, `docs/perf/p324b/` (seven runs, raw records, regenerated reports, sampler tables and loss board).
   > - **Update (2026-12-07, #320, P320):** the profiling slot works end to end (two AMD runs); Callgrind instructions per operation, Sefer against mimalloc: `grow64` 140.7%, `growmix` 116.8%, `wild` 106.7%, `regrow` 99.9%, `phase` 101.3%, `grow1k` 91.2%. The `grow64` and `growmix` gaps are slow paths (`find_segment_with_free_impl`, `flush_class_internal` — 47.22 Ir per operation in `growmix` —, `try_carve_batch`), the fast paths are within a few Ir of each other; `regrow`, `phase`, `grow1k` are not instruction-limited (page-fault regime). Tooling defects fixed (inverted stacks, perf script parsing, Callgrind extractor). **Next:** edits of the three slow paths judged by the Callgrind cells; source-line attribution; Intel profile.
   > - **Evidence (#320, P320):** `docs/perf/P320_G1_GAP_PROFILES.md`, `docs/perf/p320/` (tools, two runs: reports, tables, raw Callgrind outputs, summary), slot template `.github/workflows/p320-slot.yml.txt`, plan `docs/research/320_profiling_plan.md`.
   > - **Update (2026-12-07, #326, P326):** profiles without the judge's own smaps sampler (four runs: Intel Xeon Platinum 8370C, AMD EPYC 9V45, 7763 twice) and the Callgrind cache simulation with every hot load resolved to its source line. On AMD the gap is mostly user time (user share of the sample gap 91% to 97% in `wild`, 76% to 89% `phase`, 50% to 63% `regrow`, 54% to 64% `growmix`, 78% to 86% `grow64`; kernel Sefer / mi 1.04 to 1.47); on the Intel 8370C `wild` is a win (0.931) because mimalloc zeroes whole huge pages. Simulated last-level read misses Sefer / mi: `growmix` 6.376, `regrow` 2.934, `phase` 1.944, `grow64` 1.637 at instruction parity or better; they sit in first touches of segment-header lines: `find_segment_with_free_impl` `kind_at` (`scan.rs:475`) and the bin head (`:502`), `flush_run` bin head, live count and segment id (`alloc_core_small_magazine.rs:805/912/902`), `lane_second_accept` `kind_byte_at` (`dealloc_fast.rs:164`). Replaces the P320 label "page-fault regime". **That these misses carry the time is not established** (see P325); simulated conditional branch mispredictions Sefer / mi (Callgrind, run `47816906816`): `grow64` 5.122, `wild` 3.006, `growmix` 1.597, `phase` 1.343, `regrow` 0.825 (at most about a fifth of the `grow64` and `growmix` gaps by an order-of-magnitude estimate on a crude predictor model); hypotheses, not measured: set conflicts of headers 4 MiB apart, TLB reach. Intel 6975P-C and 8573C profiles are still missing.
   > - **Evidence (#326, P326):** `docs/perf/P326_G1_MEMORY_BOUND_SLOW_PATHS.md`, `docs/perf/p326/` (tools, derived tables `p326_tables.md`, run data), slot `.github/workflows/p326-slot.yml.txt`.
   > - **Update (2026-12-07, #325, P325):** software prefetch of the segment-header lines of the first 16 scan candidates (patch `docs/perf/p325/e.patch`, not in the product) is a **NO-GO**: four paired CI runs (AMD EPYC 9V74 twice, 9V45, Intel Xeon Platinum 8573C), 16 repetitions per cell, the patched binary is within the noise floor of the base binary in all 24 cells (largest disadvantage 0.0355 in `grow64`, largest advantage 0.0192 in `wild`), Callgrind Ir +3.1% in `grow64`, simulated misses unchanged. **Still open and unmeasured:** (K) `kind_at` of the `linear_scan` loop: the owner rejects moving it under `debug_assertions`/`misuse-checks`; the research of #328 (`docs/research/328_scan_integrity_options.md`) finds that every way of dropping the first touch moves the detection (a check only on the returned segment comes after the drain has read small metadata), recommends changing nothing now (the loop's loads are 7.32 active-walk cycles per operation in P327, a counter observation, not a share of the `growmix` time gap), and lists the options for a later counter result; (O) fewer header lines per run in `flush_run`. **Next:** hardware counters (cycles, instructions, branch misses, dTLB misses) on a host that has them for `regrow`, `phase`, `wild`, `growmix`; not the directory-trust or producer-summary routes (NO-GO, items 82 and R12-03).
   > - **Evidence (#325, P325):** `docs/perf/P325_SCAN_HINTS_NO_GO.md`, `docs/perf/p325/` (patch, tools, derived tables `p325_tables.md`, run data), slot `.github/workflows/p325-slot.yml.txt`.
   > - **Update (2026-12-07, #327, P327):** first hardware counters (local Intel Core i7-11800H, WSL2, user mode, five processes per cell): in `growmix` the dTLB active-walk cycles are +61.0 per operation, a descriptive 41% ratio against the +148.4 cycle gap (not a causal share: `walk_active` counts cycles with a walk in progress and overlaps the stall events; corrected 2026-12-08; completed walks 1.294 against 0.641 per operation, L3 misses equal), observed in the judge's `Run::free` (+27.3), `flush_class_internal` (23.45), `find_segment_with_free_impl` (7.32), `lane_bank_chance` (3.62); `wild`: branch mispredictions 2.9 times (+0.19 per operation); `grow64`: instructions; `phase` and `regrow` show no gap on this host. By source line the extra `growmix` walks are the per-block pass of `flush_run` (`alloc_core_small_magazine.rs:812` and its inlined arithmetic, 0.245 walks and 23.45 active-walk cycles per operation, a counter observation, not a time share: the deferred write of the free-list link finds the translation gone; reading from code and counters, not an experiment), the judge's block read (+0.216) and the cold segment-header reads (0.124). Prefetching the blocks of a flush was measured (four paired CI runs `47842427462`, `47842438424`, `47842449177`, `47842460422`, `docs/perf/p327/flush_prefetch/`): every timed cell at its noise floor, `grow64` +1.8% to +2.4% on three hosts — **NO-GO**, with the P325 result the page-walk reading is not confirmed by time. **Next:** only a structural test (linking the block at free time) or counters on a low-noise host with a PMU; (THP `always` on this host was tested and changes nothing: Sefer's segments are already huge-page backed under `madvise`); a compact per-heap side table for the hot per-segment fields (also serves #328); counters on another host with a PMU.
   > - **Evidence (#327, P327):** `docs/perf/P327_G1_HARDWARE_COUNTERS_LOCAL.md`, `docs/perf/p327/` (scripts, raw counters, derived tables `p327_tables.md`).
   > - **Update (2026-12-07, #323, P323):** the multithreaded standard shapes (xmalloc-test, cache-scratch, cache-thrash; 52 cells, 1, 2 and 4 threads, 16 odd seeds) on three hosts (AMD EPYC 7763 and 9V45, Intel Xeon 6975P-C): **no loss in any of 156 ensembles**; lowest point 0.327, highest 1.008 (an allocation-free control, the six `queue` cells per host are between 0.986 and 1.008). Time per unit of work only, at most 4 threads. **Next:** larson and mstress, a resident-set axis, larger thread counts.
   > - **Evidence (#323, P323):** `docs/perf/P323_MT_JUDGE_VS_MIMALLOC.md`, `docs/perf/p323/` (three runs: raw records, reports, board and CSV, driver, reducer, summary tool, measurement-branch patch), slot template `.github/workflows/p323-slot.yml.txt`, judge `examples/p321_mt_judge.rs` and `examples/p321_mt_judge/`, plan `docs/research/321_standard_benchmark_coverage.md`.
   > - **Correction (2026-12-08, #339):** the P323 judge's timer start included the workers' remaining setup — per-worker affinity pin, scratch and, in `cache-scratch`, the gift deallocation through the measured allocator — and the old `full_ns` stopped at the end barrier before the worker joins; in the xmalloc T=1 `local` baseline the recorded checksum was overwritten with the synthetic fold, masking the digest of the read bytes. All fixed in `examples/p321_mt_judge` (ready barrier → `t1` → start barrier → measured → end barrier; `full_ns` after all joins; synthetic fold only in the queue variant). The "0 LOSS / 156 ensembles" verdict covers only the actually measured window; the effect size is unknown and no prior win is declared false. **Next:** repeat on GitHub CI per the plan in `docs/perf/P323_MT_JUDGE_VS_MIMALLOC.md` §7 — first the 16 T=1 cells and the six near-1 `xmalloc:queue` controls per host (saved points 0.986–1.008), then the full 52-cell × 3-host confirmation.
   > - **Repeat done (2026-12-08, #346, P323B):** the corrected judge re-measured the full 52-cell grid on six CI runs over four CPU models (AMD EPYC 7763 x3, 9V45, Intel Xeon Platinum 8573C, 9V74): **0 LOSS in 312 ensembles**, no point reaches 1.03, queue controls 0.9920-1.0130; wins remain, the cache-scratch T=4 scale shifts (old window biased toward Sefer there). **Next:** Intel 6975P-C, larson and mstress, a resident-set axis (RSS). Evidence: `docs/perf/P323B_MT_JUDGE_CORRECTED_REPEAT.md`, `docs/perf/p323b/` (six runs with raw records, board `p323b_summary.md`/`.csv`, summary tool `p323b_summary.py`).
   > - **Update (2026-12-07, #319, P319):** the primordial-segment hint (`MADV_HUGEPAGE` on the first small segment; a patch only, not in the product) over nine slot runs on four host models (AMD EPYC 9V45, 9V74, 7763 and Intel Xeon 6975P-C; THP `madvise`): the cold x1.25 realloc chain is 0.074 to 0.112 of base on every host, the warm chain 0.400 to 0.606 on AMD but 1.053 and 1.114 on the Intel Xeon 6975P-C, which also pays `growmix` 1.042 (two runs) and +133 µs per process start. Every preregistered criterion passes in all five complete AMD runs and fails in both Intel runs; the other G1 scenarios are neutral (0.912 to 1.013), so the lever does not touch the P322 gap. **Recommendation:** not the default before an Intel profile explains the `growmix` difference. **Next:** Intel profile (#320), a third Intel sample, then the product decision.
   > - **Evidence (#319, P319):** `docs/perf/P319_PRIMORDIAL_HINT_LEVER.md`, `docs/perf/p319/` (nine runs with raw records and regenerated reports, board and CSV, driver, reducer with the list-permutation fix, summary tool, `lever_g.patch`, measurement-branch patch), slot template `.github/workflows/p319-slot.yml.txt`, research note `docs/research/319_primordial_hint_lever.md`.
   > - **Update (2026-12-07, #329, P329):** two constructions for the `alloc_zeroed` 1 MiB fault gap, measured on a branch (probe: eight runs of the whole-span advice, four runs of `medium-classes-wide`; G1: three runs of `medium-classes-wide`; AMD EPYC 7763, 9V45, 9V74). Whole-span advice: timed faults 16130 to 2 (warm) and 33783 to 265 (fresh), time against default 0.88-0.92 on 7763 and 1.07-1.12 on 9V74, resident set x1.96, still 4-15% behind mimalloc; the x2 realloc chain 0.52-0.65 of default on every host. `medium-classes-wide`: parity with mimalloc on the probe (0.944-1.020), but G1 fails the preset criteria (`wild` x4.40 peak RSS and +5.5-9.6% time, `phase` x2.11 and +2-10%, `large` x1.42 and +10-17%). **Recommendation:** no default change; the huge-page extent and the reservation origin become configuration (task #332), the small-block policy and threshold a separate configurable lever (task #333). Not measured: Intel hosts, more than one G1 seed, the cause of the `wild` time penalty.
   > - **Evidence (#329, P329):** `docs/perf/P329_PAGE_FAULT_LEVERS_1MIB.md`, `docs/perf/p329/` (raw records, regenerated probe reports, cross-run summary and CSV, summary tool `p329_summary.py`, measurement-branch patches).
   > - **Update (2026-12-07, #335, P335):** a magazine-free own-thread small free (measurement patch, `--cfg p335_direct`; three G1 runs, AMD EPYC 7763 and 9V74, 12 repetitions, seven scenarios) is a **NO-GO** as a mode: whole-process callgrind instructions 0.941 (`grow64`), 0.897 (`growmix`), 0.979 (`regrow`) of base, time 0.968-0.976 in `grow64` and 0.976-0.990 in `growmix`, but `wild` 1.281-1.285 and `phase` 1.193-1.219, peak RSS +1.7% and +2.5% there, and the gap to mimalloc is not closed (`grow64` 1.126-1.180 against 1.154-1.219). The prototype keeps the intrusive link write into the freed block (the open P1-box defect). **Recommendation:** do not offer a direct-free mode; the small-block gap has no cheap configurable lever (magazine depth is already at its physical cap of 16 for classes up to 4 KiB, the small-path threshold does not touch these sizes); closing it is structural work on the slow paths (P326). Not measured: Intel hosts, more than one seed and scale, remote-free and multithreaded shapes.
   > - **Evidence (#335, P335):** `docs/perf/P335_DIRECT_FREE_NO_GO.md`, `docs/perf/p335/` (three runs: raw records, callgrind counts, cross-run summary and CSV, summary tool `p335_summary.py`, measurement patch, slot text).
   > - **Update (2026-12-08, #342, P336):** the carve-first magazine refill (measurement-only cfg `p336_carve_first`; three G1 runs, AMD EPYC 9V74, 7763 and Intel Xeon 6975P-C, 12 repetitions) is a **NO-GO** as a knob or a default: time `x` / `b` 0.892-0.934 (`grow64`) and 0.965-0.980 (`grow1k`), whole intervals below 1, whole-process Callgrind Ir 0.922-0.972 of base with `find_segment_with_free_impl` Ir collapsing (the discovery pass is skipped on carve hits — carve runs before positive discovery re-use), but `wild` time 1.030-1.082 above the noise floor and **`wild` peak RSS 1.724-1.726x base** (numerator `vx`, denominator `vb`). A static review found the prototype merges carve `Ok(0)` and `Err(())` and returns to the old refill loop, which may repeat a carve after an earlier partial sidecar prepare — review evidence only, no correctness test (including `tests/r11_ph3a_magazine_refill_partial.rs`) was run with the cfg on. The committed `fn-*.txt` give per-function Ir, not discovery invocation counts, so the exact-count requirement was not verifiable (Ir is never called a call count). A knob candidate needs capacity-miss vs resource-failure distinction, a cadence fallback (e.g. every 64th refill) and tests. **Next:** the P336b exact-invalidating negative discovery cache was measured afterwards as P345 (see the P345 update below).
   > - **Evidence (#342, P336):** `docs/perf/P336_CARVE_FIRST_PROTOTYPE.md`, `docs/perf/p336x/` (three runs: raw records, machine.txt, bin hashes, callgrind fn listings, cross-run summary and CSV, summary tool `p336x_summary.py`, patch and slot `proto/`).
   > - **Update (2026-12-08, #344, P344):** the address-space VMA hypothesis is **closed negatively**. A uniform huge-page advice over the WHOLE raw small-segment reservation (measurement-only cfg `p344_uniform_advice`; three G1 runs, Intel Xeon 6975P-C, AMD EPYC 7763 and 9V74, 12 repetitions) collapses the total VMA count (`vma_total_count`, `b` -> `x`: `grow64` 660 -> 113, `growmix` 700 -> 81, `regrow` 372 -> 65, asserted within +/-2 per run) with peak RSS `x` / `b` 1.000 everywhere — but time `x` / `b` stays at the noise floor (0.985-1.011 across all cells; exactly three `x` / `b` intervals exclude 1, all isolated cells inside or beside the same-cell control band: `grow1k` of run 2 at 0.986, `growmix` of run 3 at 0.991, `regrow` of run 3 at 0.985). **NO-GO** as an acceleration: VMA fragmentation of the small-segment reservations is not a measurable cause of the G1 gap. Caveats recorded: `madvise` is a policy hint, not a guarantee of huge-page backing (`thp_hinted` is 0 in every timed record), and no control or `grow1k` smaps snapshots exist. The full VMA category (`hg`/`nh`/`neither`) and size-bucket tables are in the generated summary. This lever is not retried; the kernel-time and user-time leads of this item are untouched.
   > - **Evidence (#344, P344):** `docs/perf/P344_VMA_UNIFORM_ADVICE_NO_GO.md`, `docs/perf/p344x/` (three runs: raw records, machine.txt, bin hashes, `smaps/` snapshots, cross-run summary and CSV with the full VMA accounting, summary tool `p344x_summary.py`, patches and slot `proto/`).
   > - **Update (2026-12-08, #345, P345):** the exact-invalidating negative discovery cache (P336b; measurement-only cfg `p345_neg_cache`; three G1 runs, AMD EPYC 9V74, Intel Xeon 6975P-C and AMD EPYC 7763, 12 repetitions) activates (the CALL count of `find_segment_with_free_impl` falls in all 18 run/scenario/scale cells; whole-process Callgrind Ir 0.937-0.984 of base) with peak RSS `x` / `b` 1.000 in all 21 cells, but the time gain is small and host-dependent (`x` / `b` interval entirely below 1 in 5 of 21 cells, containing 1 in 16; `grow64` 0.961 / 0.972 / 1.002, `growmix` 0.995 / 0.963 / 0.997) and the cache is disabled once the segment directory materialises, so activation is partial at larger scales. **Not promoted:** no correctness test, invalidation proof (Loom/Miri) or production gate was run on the prototype; the small-class gap to mimalloc stays. The predecessor lever is the bounded scan-skip of P253 (update above).
   > - **Evidence (#345, P345):** `docs/perf/P345_NEGATIVE_DISCOVERY_CACHE.md`, `docs/perf/p345x/` (three runs: raw records, machine.txt, bin hashes, Callgrind instruction and call counts, cross-run summary and CSV, summary tool `p345x_summary.py`, patch and slot `proto/`).
   > - **Update (2026-12-09, #362):** P380 results (`P380_G1_SMALL_GAP_PROFILE_RESULTS.md`, runs `48270464109` timed and diagnostic, `48274767299` profile, at `d2ee8f7e`, one hosted EPYC 9V74 runner): no scenario reaches a paired upper bound <= 1.1 (sefer/mi: `grow64` 1.215, `growmix` 1.132, `regrow` 1.175, `wild` 1.308, `phase` 1.123, `large_dense` 2.970). The instruction count explains only `grow64` (Ir ratio 1.442) and `growmix` (1.139); in `regrow`, `wild`, `phase` and `large_dense` the Ir ratio is 0.909-1.031, so the gap there is time per instruction. The bank hit rate is 0.9196-1.0000 where the bank is probed and `grow64` flush makes 0 bank probes: not a lever. `grow64` allocator-side Ir is 2.025x mi's with 45.5% in three slow-path functions; the sefer fast path is inlined (the only calls in its listings are indirect dispatches to the other arms; no inlining lever). Next measurements: slow-path call counts per operation (`grow64`, `growmix`) and hardware counters on a host with a PMU for `regrow`, `wild`, `phase`.
   > - **Evidence (#362):** `P380_G1_SMALL_GAP_PROFILE_RESULTS.md`, `P380_G1_SMALL_GAP_PROFILE_RESULTS_summary.csv`, `p380/results/`, `p380/p380_results_digest.py`.
   > - **Update (2026-12-09, #362 call counts):** P380 table T7 (Callgrind `calls=` records, `P380_G1_SMALL_GAP_PROFILE_RESULTS.md`): in `grow64` sefer enters the refill path 31.2 times per 1000 operations (656 + 340 Ir per entry) and the flush 62.3 times (193 Ir per entry) against mimalloc's 7.8 slow-path entries, so the gap is entry frequency (a larger batch per entry is the structural lever; read the earlier flush-size and carve-first NO-GO results first); in `growmix` and `regrow` sefer enters its slow path less often than mimalloc and the gap is the cost per entry (about 600 and 500 Ir for the refill functions); `wild` and `phase` enter it about once per 1000 operations or less.
   > - **Evidence (#362 call counts):** `p380/results/profile/cg/` (raw Callgrind outputs and cell JSON), `p380/p380_results_digest.py`.
   > - **Update (2026-12-09, #369, P395):** research and design only: no code change and no new measurement. The whole self Ir of `find_segment_with_free_impl` in `grow64` (86,023,128 Ir; mean 656.3 Ir per call over 131,072 calls, 20.5 Ir per operation) is an UPPER bound for the per-class cursor lever (L2), about 42.6% of the whole-process Ir gap (201,705,903 Ir), before the cost of the check and of the invalidation; the cursor hit share per call site is not measured. Larger-batch storage for the refill surplus (L1: `BinTable`, depot, side table, segment freelist) neither enlarges the magazine batch nor removes the segment search, and the naive 16 to 32 slot magazine adds 6,272 B and breaks the `HeapCore` size pin of 9,472 B. No behavioral prototype is proposed. **Next:** a diagnostic with per-call-site cursor and flush counters (scalar and magazine paths apart, short refill, rescue) on CI, after the realloc counters of #366; then at most one group-count experiment (L3). The owner questions are listed at the end of the report.
   > - **Evidence (#369, P395):** `P395_SMALL_SLOWPATH_RESEARCH.md`, `P395_SMALL_SLOWPATH_RESEARCH_summary.csv`, `p395/` (digest tool `p395_digest.py`, generated tables and CSV).
   > - **Update (2026-12-10, #371, P371 measurement completed):** the P371 slow-path diagnostic slot (`p371/p371_slot.yml`) ran as GitHub Actions run `48477924696` from verified common slot commit `895ed7d5bdc17c1ae9d3bc153e1d0ac29f970949` (base `159172fd691adb9073f1d8586acb26fb389ed054`): ten jobs, all ten successful, each with successful build and run steps. The ten cells each contain ten zero-based repetitions (`rep` 0..9) and were independently built on different hosts with the instrumented features. Eight distinct binary SHA-256 values are expected for these independent per-cell builds, not an integrity failure; source identity is established by the common slot commit and run metadata. Counter-event and activation summaries are generated in the linked result report. Timing medians/ratios are non-paired across separate jobs/hosts and include instrumentation overhead; no cross-cell timing effect is claimed. The exact machine details were not captured in the uploaded artifacts. This is a completed measurement-only diagnostic, not a behavioral recommendation or owner decision; item 160 remains OPEN.
   > - **Evidence (#371, P371):** `P371_SLOW_PATH_DIAGNOSTIC_RESULTS.md` (generated digest block; CSV `P371_SLOW_PATH_DIAGNOSTIC_RESULTS_summary.csv`), slot `p371/p371_slot.yml`, digest tool `p371/p371_results_digest.py`, artifact notes `p371/results/README.md`, raw artifact copies `p371/results/` (`raw.jsonl` and `binary.sha256` per cell).
   > - **Update (2026-12-10, #384, owner decision / research only):** owner said “yes, need to understand; then consider options, possibly flags and new functionality under those flags.” Interpreted narrowly as permission for research/documentation only: no runtime work, default change, or new measurement is authorized here. P371 shows no-cursor magazine discovery for every counted `grow64`/`growmix` find, but the cause of aggregate cursor misses in `wild`/`phase` remains unknown and its event window has no same-window implementation-call identity. Prior discovery-avoidance results do not support a general time lever: P345 cut scale-0.03125 `grow64` `find_segment_with_free_impl` calls from 32,768 to 9 (99.9725% of base calls), yet time was small/host-dependent with 16/21 scenario/run intervals containing 1; P253 had no activation oracle and all six paired time intervals contained 1. P336 carve-first did improve `grow64` time on each of three separate hosts (x/b 0.934, 0.931, 0.892; each interval below 1), but `wild` regressed on each host (1.030, 1.031, 1.082) and peak process RSS rose by about 86.4 MiB (x/b 1.724–1.726), exceeding both P372 memory guards (ratio >1.10 and delta >64 MiB); static review also found an `Ok(0)`/`Err(())` correctness blocker. It is NOT accepted as a default or knob. **Recommendation:** keep the shipped positive cursor; diagnose search-loop visits and matched-window call identity before any cursor-time proposal, then require candidate-specific paired time and RSS evidence. P380's Ir ceiling is not elapsed-time evidence. This update records no new measurement or code authorization. **Evidence:** [`P417_SMALL_CURSOR_ABSENCE_RESEARCH.md`](P417_SMALL_CURSOR_ABSENCE_RESEARCH.md); `P345_NEGATIVE_DISCOVERY_CACHE.md:9-16`; `P253_REFILL_SCAN_SKIP_NOGO.md:14-41,55-64`; `P336_CARVE_FIRST_PROTOTYPE.md:9-14,35-40,50-52`; `p336x/p336x_summary.md:10-16,42-48`; `P372_G1_SMALL_GAP_LEVER_RANKING.md:95-96,476-504`; `P380_G1_SMALL_GAP_PROFILE_RESULTS.md:23-37,137-145`; P371 report above.
   > - **Update (2026-12-10, #386, P418, documentation only — no new measurement, no code change, no judge edit):** a standalone evidence inventory of the small-G1 gap was written with every campaign kept separate and every ratio's numerator/denominator named: [`P418_SMALL_G1_TIME_GAP_RESEARCH.md`](P418_SMALL_G1_TIME_GAP_RESEARCH.md). It anchors on P380 (`grow64` time 1.2151 [1.1900,1.2409] vs Ir ratio 1.442; `growmix` 1.1317/1.139; `regrow` 1.1745/0.963; `wild` 1.3080/1.031; `phase` 1.1233/0.998), separates P395's self-Ir figure (86,023,128 / 201,705,903 ≈ 42.6% — an Ir-gap share and upper bound, explicitly NOT a time share), and keeps P380 T4's whole-process cpu-clock sample profile and the separate T7 Callgrind call-count table (no PMU on hosted runners) distinct from P326's four cpu-clock runs and P327's single WSL2 Tiger Lake PMU run (descriptive counters, unusable paired timing). It corrects via the strongest source: the CF3 card here records the current `huge_page_after_segments` default as 1 (trajectory 16→4→1), so P237's unhinted-first-writes mechanism and P238's threshold sweep are HISTORICAL default-16 evidence, not the current tree. Campaign-level NO-GO/time evidence is inventoried (P253 scan-skip vs the distinct leaf-pool campaign, P335, P336, P344, P345, P319, P300, P325, P292, P371 with its missing machine metadata and non-paired instrumented timing). Mechanism map per scenario labels OBSERVED vs INFERRED/HYPOTHESIS with refuters; P380's user-time ratio is explicitly not attributed to page faults. A candidate-settings table (threshold trade, MaybeUninit Ir ceiling, L1 16→32 pin NO-GO, negative cache NO-GO, carve-first NO-GO as a default (opt-in design: P419), direct-free NO-GO, no leaf-pool candidate (the leaf-chunk pool at threshold 4 is an already shipped internal constant, not a user flag), no `LargeCacheConfig` proposal) records candidates only, with no promotion.
   > - **Slot draft (#386, manual-only, not dispatched):** `docs/perf/p418/p418_slot.yml` is an explicit `workflow_dispatch`-only draft, not linked from `.github/workflows` and not runnable without the instrumentation it names: one job per host, same clean timing binary with rotated sefer/mi labels plus a sefer-as-control label (base uses the same sefer arm), scenario matrix = the small five, clean paired timing strictly separated from labeled non-paired diagnostic runs (final user/sys split and minor-fault/RSS fields that already exist in the judge record — `user_ms`, `kernel_ms`, `faults` is minor-only on Linux per `metrics.rs`; segment-reservation deltas only if available, with the diag.rs wrapper-attempts caveat), `perf stat` events fail-closed on missing/multiplexed counters, and Callgrind Ir/calls only as a separate diagnostic. Per-phase minflt markers are flagged as a FUTURE, separately authorized judge addition or external wrapper — P404's `tail_phase_minflt` exists only for `large_dense`, so no small-scenario phase record exists today and the judge code is not touched here. P404/P410 lessons are carried over (one build per measurement role/binary, smoke before each series, host identity recorded, raw-record JSON handling, validation, no pooling, prereg/fail closed).
   > - **Recommendation (#386):** the one next step is a diagnostic-only P418 slot per the design above — same-host rotated base/mi observations with a base-as-control for attribution, prioritizing per-phase/minor-fault markers and the user/kernel split for all five small scenarios plus real PMU counters on a capable host, with P380-style clean paired timing in a separate uncontaminated arm; no behavior change pending results, and no slot dispatch now.
   > - **Evidence (#386):** `docs/perf/P418_SMALL_G1_TIME_GAP_RESEARCH.md` (evidence inventory, mechanism map, candidate table), `docs/perf/p418/p418_slot.yml` (manual-only draft slot, not dispatched), plus the committed campaign docs cited therein (P380, P372, P320, P324B, P326, P327, P237, P238, CF3, P253 both docs, P335, P336, P344, P345, P371, P395, P417, P292, P300, P325); judge record fields verified by read-only inspection of `examples/g1_wild_judge/metrics.rs` and `enabled.rs` (not modified).
   > - **Update (2026-12-10, #390, P424, local WSL2 measurement — measurement-only `bench`, no code or default changed):** the first direct `huge_page_after_segments` 1 versus 4 comparison on the current code (judge arm `sefer_pool`, 40 pairs per small scenario, one local host; source `main` at `59e921d75793043835c3bb86903f97b8a4d5c42b`). With 4 exactly three fewer small segments are hinted (12 MiB less huge-page-backed memory, about 2,900 more minor faults); time `t4/t1` intervals include 1 in all eight scenarios, peak RSS is equal or slightly lower with 4, no memory-rule violation. A negative control (default `sefer` arm, which does not consume `WJ_THP`, two builds) shows a build-to-build noise floor of about 10% (`grow64` 1.12 [1.03; 1.23]). Judge hazard: the default `sefer` arm prints `thp_req` but ignores it. Default stays 1. Report `docs/perf/P424_THP_AFTER_SEGMENTS_1_VS_4_LOCAL_WSL.md`, digest `docs/perf/p424/p424_digest.py`.
   > - **Update (2026-12-10, #389, P421 slot executed, measurement-only `bench` — no runtime code or default changed):** CI run `48570213359` (slot commit `54c32a5da58d4f6b22431a8eb6c92da8e0683e9e`, one job and host per scenario, 20 clean pairs plus 2 diagnostic repetitions per arm). Clean `sefer/mi`: grow64 1.25, growmix 1.28 (EPYC 9V45), regrow 1.10, wild 1.02 (Xeon 6975P-C), phase 1.16 (EPYC 7763) — the wild gap is host-dependent. Phase counters: in growmix the whole gap is user time in the free interval (about 118 ms against 62 ms; the fill is cheaper for sefer); in grow64 the user-time excess is split between fill (+25 to +39 ms) and free (+22 to +23 ms); system-time gaps are small, so first-touch kernel cost is not the main driver. Next: an instruction-level profile of the free interval (task #392). Report `docs/perf/P421_SMALL_G1_PHASE_DIAGNOSTIC_RESULTS.md`, digest `docs/perf/p421/p421_results_digest.py`.
   > - **Update (2026-12-11, task #398, P419 shipped-flag measurement — measurement-only, no runtime code or default changed):** the two dispatches (`48762551961` small; `48762560877` guards) measured seven separate scenario jobs, one host/job, 12 paired repetitions per arm. This supersedes P336 as the current measurement of the implemented flag; P336 remains prototype-only evidence and is not pooled with P419. P419 generated tables show candidate / feature-off-sefer time estimate 0.9267 [0.9018, 0.9523] in `grow64` (−7.33%, numerator candidate and denominator feature-off sefer) and 1.0218 [0.9952, 1.0491] in `wild` (+2.18%, interval includes 1). `wild` candidate median peak RSS is +72.6 MiB / ×1.5996 versus feature-off-sefer median, so its small-cell dual memory boolean is true. Candidate / mi remains above 1 in all five small scenarios; the preregistered `time_primary_ok` is false for all seven cells and every small activation oracle is positive. Guard `guard_ok` uses candidate / feature-off sefer AND candidate / feature-on carve0 intervals including 1; it is true for `large` and `vecgrow`, false for all small cells by scope. Full estimates, intervals, all four arms' RSS medians, per-rep oracle values and full validator verdicts are in the generated report block, not restated as a separate hand-built table. Hosts/builds differ from P336, so do not pool or equate them. This is measurement evidence only; the owner decision on retaining the opt-in flag and the default remains open. It does not close the overall G1 gap.
   > - **Evidence (#398, P419):** `docs/perf/P419_CARVE_FIRST_SLOT_RESULTS.md` (verbatim generated block), `docs/perf/P419_CARVE_FIRST_SLOT_RESULTS_summary.csv`, digest `docs/perf/p419/p419_results_digest.py`, archive provenance `docs/perf/p419/results/README.md` and `docs/perf/p419/results/`.
   > - **Update (2026-12-13, task #417b, P419 carve-first recheck — measurement-only: no runtime code and no default changed):** a second, independent measurement of the shipped opt-in flag (recheck CI runs `49105295716` small and `49105903658` guards; slot commit `572387673e696da987b2132c5f3db94ac239002a`, base main `442d0ffa8`), seven separate jobs, one host per job, no pooling, 12 paired repetitions per arm, entry through direct judge dispatch to allocator methods (not a `#[global_allocator]`), instrumentation overhead included. Digest-computed (not from CI `p419_summary.md`): `grow64` candidate / feature-off-sefer 0.9113 [0.9044, 0.9183] — criterion (1) (upper CI < 1) passes, criterion (2) (feature-off-sefer / mi control interval includes 1) fails (grow64 [1.2000, 1.2729] excludes 1), so the gate flag is false for that scenario's own computed reasons; per-scenario generated criterion details (actual interval and pass/fail flag for both criteria, no blanket cause asserted) are in the generated block — criterion (2) passes in guard `vecgrow` (control [0.9570; 1.0035] includes 1) and fails in the other six cells; `wild` 1.0279 [1.0108, 1.0452], this time entirely above 1 (the Before-PR-512 interval contained 1); `wild` candidate median peak RSS 193.7 vs 121.1 MiB = +72.7 MiB / ×1.6003, breaching both parts of the existing dual rule (ratio > 1.10 AND delta > 64 MiB) — the only small-cell breach (all RSS medians, MiB, ratios, deltas and both distinct dual-rule decisions are computed by the digest from the raw records' exact `peak_rss` bytes before rounding, never from the reducer's one-decimal RSS table). The Before-PR-512 (slot `11a212aac`, base `5c58fca1f...`) vs After-PR-512 (slot `572387673`, base `442d0ffa8...`) comparison table, the byte-identical generated block and the not-proven list are in the recheck report. No narrative above is closed or transferred; the owner decision on the opt-in flag and the default remains OPEN and the flag stays opt-in, default off.
   > - **Evidence (#417b, P419 recheck):** `docs/perf/P419_CARVE_FIRST_RECHECK_RESULTS.md` (contains only the generated marker block, whose bytes equal the companion's block bytes, verified on raw bytes), `docs/perf/P419_CARVE_FIRST_RECHECK_RESULTS_generated.md` (entire file byte-identical to the digest's normal stdout: four status lines + generated block; `--check-report` verifies both byte relationships read-only), `docs/perf/P419_CARVE_FIRST_RECHECK_RESULTS_summary.csv`, digest `docs/perf/p419/p419_recheck_digest.py` (canonical), archive `docs/perf/p419/results_recheck_20261213/` (per-cell `manifest.sha256` integrity).
   > - **Update (2026-12-10, #388/#420, P420 — carve-first flag staged implementation, documentation portion):** the opt-in flag was implemented under the `carve-first` Cargo feature (default OFF, NOT in `production`; implies `alloc-global + alloc-decommit + fastbin`) with the additive `SeferConfig` / `SeferAlloc::with_sefer_config` API (`.carve_first(bool)`, default `false`; no field added to `LargeCacheConfig`, per the P395 §6 literal-compatibility constraint) and process-level first-config-wins publishing. Scope: MAG refill miss only, before the first discovery; ordinary magazine hits and scalar calls carry no dispatch. Two-level owner decision recorded (P420 notes §6.3): feature level (cfg-excluded code; the default-off build is expected to be machine-identical, which is NOT yet proven: it needs the strict `ghost-zero-cost --require-ir` run without `--allow-declared-runtime` on CI) plus runtime-bool level (in an enabled build with the flag false, behavior and count are the pre-#388 default, but each magazine-miss sibling carries one cold `carve_first_enabled()` branch; `HeapCore` does not grow — the readback lives in the registry crate outside every heap struct). The P336 price stands unchanged and carries the mandatory README warning: `grow64` about 7–11% faster (x/b 0.892–0.934), `wild` 3–8% slower, `wild` peak RSS +86.4 MiB (×1.72) — a violation of both memory-rule thresholds, hence explicit opt-in only, no default change. **Verification of the realized win/cost is PENDING:** no fresh G1 measurement of the shipped implementation exists; the P336 figures are prototype evidence only, and the Stage-5 zero-cost/mode-verification gates have not been run in this documentation pass. Status of the G1 gap: unchanged — carve-first remains NO-GO as a default or knob for `wild`-shaped workloads, and this item's OPEN leads (kernel/user-time G1 gap) are untouched.
   > - **Correction (2026-12-11, task #398):** the P420 statement that shipped-flag G1 measurement was pending is superseded by the P419 measurement-only dispatches and report above. The implemented flag has now been measured in the seven P419 jobs; the owner/default decision remains open. The P336 figures remain prototype-only and are not a current shipped-flag estimate. See `P419_CARVE_FIRST_SLOT_RESULTS.md`, its summary CSV, digest, and results README.
   > - **Update (2026-12-10, #389, P421 — judge diagnostic implemented, slot made runnable, docs/slot/report are the documentation part, no new measurement):** the per-phase deltas come from the judge diagnostic now implemented in `examples/g1_wild_judge/` (`phase_diag.rs`, wired into `enabled.rs` and `scenarios.rs`): it is gated on `G1_PHASE_DIAG` equaling exactly `1` (plus an active scenario), reads cumulative `getrusage(RUSAGE_SELF)` counters (raw FFI, Linux only) at real phase boundaries, and appends one `phase_deltas` key to the RESULT JSON. The P418 draft slot was revised in place into a runnable manual-only `workflow_dispatch` slot that harvests that capture externally (raw stdout preserved per invocation; `grep '^{'` -> `sed` provenance injection, which strips any pre-existing `"rep"` key before injecting the slot `rep` so the transformed record never carries duplicate `rep` JSON keys -> `jq -e` verdict discarded, never appended -> original transformed record written). One dispatch = one scenario (choice among grow64/growmix/regrow/wild/phase) = one job/host, no cross-host pooling; ONE clean build (`production internals`) serves both captures — clean timing rows carry no diagnostic env and there are exactly 20 rotated paired sefer/mi rows per scenario on the same host; diagnostic runs are separate and non-paired (2 reps, arms rotated so each arm leads exactly once); strict smoke (one JSON object, expected arm/scenario, positive `peak_rss`, nonzero numeric `phase_deltas` on the diagnostic arm) doubles as the probe-cost measurement; `perf stat` runs only when the operator explicitly asserts a PMU-capable host and fails closed per event (nonzero exit, absent event, zero count, or multiplexing fails the job). The P418 decision-table semantics are preserved, now tied to the `phase_deltas` field names, with an explicit "Declaration: none" whenever phase deltas or PMU/Callgrind requirements cannot reconcile; no causal claim. A fail-closed validator/reducer (`docs/perf/p421/p421_slot_tools.py`) was run against the REAL P380/P410 result records; those legacy schemas carry no `phase_deltas` field and no phase-delta claim is made about them. Item 160 remains OPEN; the judge diagnostic source is implemented, the documentation part (design report, dispatch-only slot, validator) is complete, and no dispatch was made.
   > - **Evidence (#389, P421):** judge diagnostic source in `examples/g1_wild_judge/phase_diag.rs` (with wiring in `enabled.rs`/`scenarios.rs`; `G1_PHASE_DIAG=1`, `getrusage(RUSAGE_SELF)` boundary reads, `phase_deltas` output), `docs/perf/p418/p418_slot.yml` (revised runnable manual-only slot), `docs/perf/p421/p421_slot_tools.py` (fail-closed validator/reducer with real-record ingestion checks), `docs/perf/P421_SMALL_G1_PHASE_DIAGNOSTIC_DESIGN.md` (design report), `P418_SMALL_G1_TIME_GAP_RESEARCH.md` §4 (dated update note superseding the non-runnable claims for the slot), and the REAL legacy record trees `docs/perf/p380/results/**`, `docs/perf/p410/results/**` used for validator verification.
   > - **Correction (2026-12-10, #389 slot-review repair — appended; the two #389 entries above are preserved as written):** the previous #389 update misdescribed several points, now fixed in the slot/docs; no judge edit is needed or made by this worker. (1) The judge gate is BUILD-TIME `WJ_PHASE_DIAG` (`PHASE_DIAG = option_env!("WJ_PHASE_DIAG").is_some()`, the `WJ_THP` idiom), not a runtime `G1_PHASE_DIAG=1` env gate as written above; a clean build carries no hook code and its JSON has NO `phase_deltas` key. (2) The slot now uses TWO distinct builds (clean `production internals` with `WJ_PHASE_DIAG` unset at build time; diag built with `WJ_PHASE_DIAG=1` plus `production internals bench-internals alloc-decommit`), each in its own `CARGO_TARGET_DIR` — not "ONE clean build serves both captures". (3) One dispatch is a strategy MATRIX over ALL FIVE small scenarios producing one JOB PER SCENARIO on the `runner` input's host (one scenario/job/host, unpooled), not a single-scenario choice; the smoke in EVERY job loops over all five scenarios, both binaries and both arms. (4) Capture follows the P415-proven rep-first pattern exactly (`rec=$(grep -a '^{' "$raw" | sed "s/^{/{\"rep\":$rep,/")`, `jq -e` on `$rec` to /dev/null, `printf '%s\n' "$rec" >>` writes that exact record): ONLY `rep` is injected as the FIRST key — no `label`/`capture`/`order` fields; the judge RESULT JSON has no `rep` key of its own (verified in `enabled.rs`), so no duplicate keys and no last-wins reliance; the validator rejects any duplicate key. (5) The reducer infers capture mode from the clean/diag filename, pairs raw clean rows by filename with equal checksums inside each pair, and reads the diagnostic first-arm rotation from `diag_order.txt` (written by the slot) or filename rep parity — never from record fields. (6) The decision-table labels are source-exact (grow64 `post_last_allocation`/`post_last_free`/`window_end`; growmix `fill_complete`/`free_complete`/`window_end`; regrow `initial_fill`/`partial_free`/`second_fill`/`final_free`/`window_end`; wild/phase `mixed_ops_{from}_{to}` at every 100k cadence + `final_free_all` + `window_end`, fill/release null with a reason), the first interval is `baseline -> first boundary`, and the phase deltas are explicitly NOT the clean `ns_per_op` metric (grow64's `post_last_free` interval includes the smaps sampler; P324 `ns_per_op` excludes sampler time). (7) Honesty correction: the earlier report described a full capture-pipeline validation that had NOT actually run — the local sed attempt FAILED (`s/^{/` reported as unterminated-`s` in the local Windows shell). The repaired pipeline was executed with an exact `python -B -I` substitute on the real fixture `docs/perf/p410/fixture/one.out` (jq rc=0, `validate` rc=0, rep-first, zero duplicate keys) and on a real P380 grow64/sefer record (jq rc=0; slot `validate` correctly FAILS it for the legacy record's own duplicate keys); reducers pass on fixture sets built from the transformed real record; no cargo build/test/run, no binaries, no measurement was performed. Slot activation: owner one-shot branch copying the slot over `.github/workflows/g1-leafpool-paired.yml`, dispatch, never merged; `.github` untouched here.
   > - **Correction (2026-12-10, #389 slot-review cleanup — appended; all entries above preserved as written):** honesty fixes to the fixture-replay claims in correction (7) above, verified by re-execution this session. The FULL sed capture pipeline was NOT run anywhere: the local sed attempt failed (`s/^{/` unterminated-`s` in the local Windows shell), and the slot YAML (`docs/perf/p418/p418_slot.yml`) was only parse/`bash -n`-checked — it carries the exact P415 sed pattern verbatim but was not executed. The `python -B -I` `str.replace('{', '{"rep":N,', 1)` substitute WAS executed, on two inputs: (a) a real P380 grow64/sefer record (jq rc=0; slot `validate` correctly fails it, rc=1, on the legacy record's own duplicate keys — no legacy record was passed as a p421 record); (b) the P410 fixture `docs/perf/p410/fixture/one.out`, whose stored record is a verbatim P405 legacy record already carrying a root `"rep":1` key (the current judge emits no `rep` key — verified in `examples/g1_wild_judge/enabled.rs`). UNSTRIPPED replay (substitute applied directly) yields TWO `"rep"` keys: `jq -e '.rep == 3'` rc=1 and `p421_slot_tools.py validate` rc=1 (`duplicate JSON keys ['rep']`) — fail-closed as designed, so the slot pipeline must never be pointed at a legacy record with a preexisting `rep`. STRIPPED replay (fixture legacy `rep` removed first, then inject `{"rep":3,`) yields EXACTLY ONE `rep` key, `jq -e '.rep == 3 and .peak_rss > 0'` rc=0 and `validate` rc=0; the strip is a fixture-replay accommodation only — the real slot needs no strip. Item 160 remains OPEN.
   > - **Update (2026-12-11, #392, P425 free-path research — documentation only, no code, no measurement, no slot dispatch):** maps the committed own-thread small free path from `GlobalAlloc::dealloc` to `release_or_pool_empty_segment` with exact `file:line` from this tree (`src/global/sefer_alloc/global_alloc.rs:122`; `dealloc_fast.rs:50,117,135`; `dealloc_own_base.rs:487,559,638,709,777,833`; `alloc_core_small_magazine.rs:689,714,814,930`; `segment_table_impl.rs:826`; `alloc_core_small_pool_impl.rs:108,204`), and separates code-derived accounting from measured numbers: flush Ir/call 191.2/760.7 is P320 (scale 0.25, different run) and 193.5/707.7 is P380/P395 (scale 0.125, run 48274767299) — never combined; 253D's fixed 29 Ir/call + ≈30 Ir/run bookkeeping stays older-build evidence. Checks P421: the clean ratios 1.2454/1.2753 (grow64/growmix) are P421's EPYC 9V45 cells, not P380's (P380: 1.2151/1.1317 on EPYC 9V74, n=8, no pooling host); growmix's whole gap is free-interval user time (+55/+57 ms at ~118 vs ~62 ms, system equal); grow64 splits fill/free with free minflt 281 vs 1, and P421's grow64 free interval includes the smaps sampler the clean `ns_per_op` excludes. P380 T3 flush-lookup counters are proxy counters, not block/entry counts; P371 event populations are not avoided fractions. No vendored mimalloc source exists (mi is libmimalloc-sys 0.1.49/mimalloc 0.1.52 per committed artifacts). Future variants A–E are stated with cost/unknowns behind ONE owner-selected config flag + additive constructor (P395 §6 route; no `LargeCacheConfig` field additions; HeapCore 9472 B pin), expected Ir qualitative only; P218's V3 (1.45 M flush lookups removed, no time change) and P300 (coloring removed simulated misses, no CPU change) are the standing refuters on lookup- and miss-centric levers. A future one-window Callgrind confirmation is specified: no committed tool restricts Callgrind to a time window today — a collection toggle at the WJ_PHASE_DIAG boundaries plus an activation oracle and the P395 §5.1.1 same-window identity `find_calls_delta + rescue_delta == cg_impl_calls` are required before any interval-attributed Ir claim. GO/NO-GO: paired same-host sefer/mi 95% upper ≤ 1.1 per scenario (five small scenarios + `large`/`vecgrow` controls); peak-RSS breach only when ratio > 1.10 AND delta > 64 MiB. Carve-first (#388/P419 flag design, P336 NO-GO price incl. wild peak RSS 1.724–1.726x) is kept independent; no committed P420 report exists in this tree and no branch-collision claim is made; no committed #391 card exists — the committed idle-release material is the P416 Large-cache proposal (#383), kept strictly separate from the synchronous small-segment hysteresis pool (Mechanism 2). I1–I7 are named explicitly as sefer-region Handle invariants, untouched; allocator discipline is M1–M7 + P10/P12/P23 + R1-01. One recommended next step: the one-window confirmation slot (docs/slot only). Report `docs/perf/P425_SMALL_FREE_PATH_RESEARCH.md`.
   > - **Evidence (#392):** `docs/perf/P425_SMALL_FREE_PATH_RESEARCH.md` (free-path map with file:line, measured-vs-code accounting, claim checks, variants A–E, one-window plan, GO/NO-GO, owner questions); committed sources cited therein: `P421_SMALL_G1_PHASE_DIAGNOSTIC_RESULTS.md` §3–5, `P418_SMALL_G1_TIME_GAP_RESEARCH.md`, `P417_SMALL_CURSOR_ABSENCE_RESEARCH.md`, `P395_SMALL_SLOWPATH_RESEARCH.md` §3.3–3.5/§5.2/§6, `P380_G1_SMALL_GAP_PARITY_STUDY.md` §7, `P380_G1_SMALL_GAP_PROFILE_RESULTS.md` T1–T7, `P371_SLOW_PATH_DIAGNOSTIC_RESULTS.md`, `P372_G1_SMALL_GAP_LEVER_RANKING.md`, `P320_G1_GAP_PROFILES.md` §0/§2, `P218_SCATTERED_FREE_NULL.md` §5, `P253_G1_LEAFPOOL_LINUX.md`/`P253_REFILL_SCAN_SKIP_NOGO.md`, `P419_CARVE_FIRST_FLAG_DESIGN.md`, `P336_CARVE_FIRST_PROTOTYPE.md`, `P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md`, `docs/research/253D_flush_run_bookkeeping.md`, `docs/research/253C_flush_segment_lookup.md`, `docs/research/279_hot_segment_state_design.md`, `docs/INVARIANTS.md` (I1–I7 labeling note), `docs/verification/ghost-rules.json`; source files read in this tree as listed in the report §2–§4. NOTE: no committed `P384*` files exist; #384 evidence is P417 + the #387/#384 card lines above. Static checks only: `node scripts/verify-structure-limits.mjs`, `node scripts/verify-doc-inventories.mjs`, `node scripts/ghost_inventory.mjs --check` (receipts in the task handoff).
   > - **Update (2026-12-12, task #401, P426 — design and manual-only slot draft for the free-interval Callgrind one-window confirmation; NOT dispatched, no new measurement, no default or runtime change):** the P426 design (`docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_DESIGN.md`) specifies the one-window Callgrind confirmation P425 §9/§14 asked for: `--collect-atstart=no` plus `--toggle-collect` on two unique non-generic `#[inline(never)]` judge markers named exactly `callgrind_free_growmix_interval` and `callgrind_free_grow64_interval`, matched by wildcard substring of the mangled symbol (no `no_mangle`/FFI/unsafe seam required). P284 used this general idiom and documented inclusive callees — HISTORICAL PRECEDENT ONLY, not proof for this exact binary/build: optimized/LTO symbol identity (source release profile: thin LTO, one codegen unit), toggle entry/exit behavior, marker `calls=1` accounting, and inclusion/exit semantics remain UNVERIFIED until an owner-approved run's in-binary symbol audit/smoke. Rejected candidates: Valgrind client requests (FFI/unsafe seam + new dep absent in the judge), marker-file/slot watcher (cannot synchronously delimit in-process boundaries), and `--collect-atstart=no` alone (no close boundary). The judge-side hooks (two marker wrappers in `scenarios.rs` — growmix wraps shuffle + teardown, grow64 wraps its P421 `post_last_allocation`→`post_last_free` work — plus bracket/snapshot + JSON handoff in `enabled.rs` and a re-usable counter delta/snapshot in `slow_path_diag.rs` if needed) are described in the design but implemented by a SEPARATE code worker; no `src/` change and no ghost-rules update is expected (snapshot-only reads of the existing P371 13 counters and the seven `with_flush_lookup` counts, taken OUTSIDE the marker entry/exit; `mi` calls the same marker with null Sefer counters; P421 phase labels unchanged and marker boundaries exclude the P421 end-boundary hook). The manual-only slot draft `docs/perf/p426/p426_slot.yml` (derived from the p418 structure; `workflow_dispatch` only, no PR `if:`) runs `scenario: [growmix, grow64]`, one job per scenario on ONE selected Linux host, separate per-job records, never pooled; a clean `production internals` build (no `WJ_PHASE_DIAG`) supplies the separate 20-pair rotated clean series at scale 1, and the diagnostic build (`WJ_PHASE_DIAG=1` + `production internals bench-internals alloc-decommit`, matching P418/P421) supplies the Callgrind series at scale 0.125 (the P380 profile scale), 2 reps per arm with rotated first arm — four Callgrind outputs per job, never a time source; host/tool/build hashes recorded; raw Callgrind `.out` and judge JSON archived. Acceptance per (scenario, arm, rep), fail closed: exact marker symbol found once with `calls=1`, collected total Ir > 0, parser-confirmed Ir event units (no ns/time inference), sefer same-window exact identity `slow_find_segment_calls + slow_find_impl_forced_rescue_calls == cg_impl_calls` (P395 §5.1.1), `mi` with null Sefer counters and zero impl calls; absent/duplicate marker, calls 0/>1, zero Ir, missing diagnostic fields, identity mismatch, wrong scenario/arm/repetition/scale, or duplicate JSON keys all fail. The strict stdlib-only parser/digest `docs/perf/p426/p426_slot_tools.py` (run with `python -B -I`; selftest creates transient state in a temp directory only) reports all observed self-Ir by function inside the window across arms/reps, total Ir, and the UNITLESS per-window `sefer/mi` ratio, preserving explicit `Ir`/`calls`/`ops` units — Ir is an instruction count, NOT time; no new GO/NO-GO numeric bound is introduced (the inherited P425 §10 / P380 §7 bounds apply to a LATER runtime candidate only, and the design quotes them verbatim). The design also states what Callgrind cannot show (elapsed time, hardware stalls/cycles/cache/TLB causality, single-hot-cause guarantee, cross-host pooling, clean timing — the instrumented diagnostic build at profile scale 0.125 differs from the clean scale-1 series) and poses three numbered owner questions (profile both scenarios now vs growmix only; what to do if Ir excess is spread across many functions without arbitrarily selecting one; whether any part of the small G1 gap to mimalloc is closed or the result stays diagnostic-only).
   > - **Evidence (#401, P426 design/slot draft — no run artifacts exist yet):** `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_DESIGN.md`; slot `docs/perf/p426/p426_slot.yml` (manual dispatch only, never referenced by `.github/`); parser/digest/selftest `docs/perf/p426/p426_slot_tools.py` (selftest green via `python -B -I`, exit 0; negatives: missing marker, marker calls=2, zero collected Ir, bad same-window identity, unknown event unit without Ir, duplicate JSON key); synthetic fixtures `docs/perf/p426/fixture/cg_growmix_sefer_rep1.out`, `cg_growmix_mi_rep1.out`, `judge_growmix_sefer_rep1.json`, `judge_growmix_mi_rep1.json` (SYNTHETIC — selftest inputs, not measurements). References: P425 §§0, 5, 6, 8–10, 14; P421 §§2, 4 + the #389 slot-review corrections above; p418 slot structure and P380 §7 (`P380_G1_SMALL_GAP_PARITY_STUDY.md`), P380 §2 T2 (profile scale 0.125); P395 §5.1.1; judge functions/counters (`examples/g1_wild_judge/scenarios.rs`, `enabled.rs`, `slow_path_diag.rs` — described only, not edited here). Item 160 status unchanged: OPEN; nothing measured; no `.github/`, `src/**`, `crates/**` or Cargo file touched by this update.
   > - **Correction (2026-12-12, #401 accuracy pass — appended; the two #401 entries above are preserved as written):** three P426 documentation/parser/slot accuracy fixes plus the diagnostic-only judge hooks described above — no allocator runtime (`src/**`/`crates/**`), defaults, `.github/`, measurement or dispatch change, and no cargo build/test/run/bench, no Valgrind or executable-binary execution. (1) Judge changes ARE implemented: task #401's diagnostic-only hooks live in `examples/g1_wild_judge/scenarios.rs` (markers `callgrind_free_grow64_interval` / `callgrind_free_growmix_interval`), `enabled.rs` (same-window counter bracket + appended `free_interval_counters` JSON; window-end wiring) and `slow_path_diag.rs` (counter snapshot/delta + JSON emission + `callgrind_free_gate`); the earlier #401 text describing them as "implemented by a SEPARATE code worker" / "described only, not edited here" no longer reflects the tree. The P421 end-boundary hook (getrusage/smaps boundary work) sits OUTSIDE the Callgrind marker (runs after marker return), now stated as implemented in design §3. No `src/**`/`crates/**` change was ever part of #401. (2) Per-op normalization removed: the judge root `ops` field is the scenario's TOTAL alloc/free/realloc operation count, NOT a free-window operation count; the tools, slot and design §6/§9 previously labeled it "free-window ops" and divided interval Ir by it (Ir/op) — that claim and computation are gone. The digest now reports per-window function self-Ir, total Ir, impl calls, same-window counters, the UNITLESS per-window sefer/mi ratio, and prints the root `ops` value only as a separately labeled CONTEXT value (cross-rep agreement kept as a consistency check). The number of free operations inside the toggle window is NOT measured or inferred. (3) `impl_calls` presence tightened: the sefer impl symbol must appear in the profile's actual `calls=` CALL RECORDS (`profile.calls`); presence in self-Ir only without a call record now fails (previously returned 0 as "present"); `mi` may still have the symbol absent/zero. New negatives added for: impl symbol only in self-Ir (no `calls=` record), phase_deltas scenario mismatch, and phase_deltas not in the source `{scenario, phases: [{label}, ...]}` shape. Fixtures updated to the real P421 phase_diag source shape (`{"scenario":"growmix","phases":[{"label":"fill_complete"},{"label":"free_complete"},{"label":"window_end"}]}`); `_phase_labels` now validates the embedded scenario against the record's scenario and requires a list of objects with nonempty string labels. P425 §10 text/thresholds quoted verbatim and unchanged; no marker/Valgrind behavior is claimed verified. Selftest rerun via `python -B -I docs/perf/p426/p426_slot_tools.py selftest` (see task handoff for output). Item 160 status unchanged: OPEN; nothing measured; no `.github/`, `src/**`, `crates/**` or Cargo file touched by this update.
   > - **Correction (2026-12-12, #401 blocker-fix pass — appended; entries above preserved as written):** first-pass review blockers fixed in `docs/perf/p426/**` only (no measurement, no dispatch, no `.github/`/`src/**`/`crates/**`/Cargo change): (1) parser split into `docs/perf/p426/p426_callgrind.py` (385 lines; entry point stays `p426_slot_tools.py`, 885 lines; both <=1000) and extended to the real Callgrind grammar per P395 §"position-accurate" and the P253 `cob=` precedent: header `version:/creator:/pid:/cmd:/part:/desc:/positions:/events:/summary:/totals:`, body `ob=`, `fl=/fi=/fe=`, `cob=`, `cfi=/cfl=`, `fn=/cfn=` with compressed `(id)` names and `(id)` substitution back-references kept as literal text, `calls=<n> <target>` followed by the callee's INCLUSIVE cost line, unknown `word=` directive tags skipped, missing-Ir event headers still fail; (2) independent window oracle added (call graph from `cfn=/calls=`; marker unique + `calls=1`; every positive-self-Ir function must be the marker or reachable from it — positive caller self cost outside the window now fails; self-Ir sum == totals/summary; marker inclusive (self + direct inclusive call records) == total, tolerance 0; sanity bound 10^5..10^12 for real profiles, >10^3 for synthetic fixtures); positive fixtures fixed (caller self Ir 0, exact accounting: sefer rep1 42180, mi rep1 2040) and distinct rep2 fixtures added (43850 / 2180 — never a copied profile); new negatives: ambiguous marker substring, caller self cost, unreachable positive cost, sum mismatch, inclusive mismatch, sanity-bound violation, both zero-identity mismatch directions; (3) P395 §5.1.1 zero identity verified both ways: `0+0==0` with a `calls=0` record passes on a confirmed oracle window (new zero fixture `cg_growmix_sefer_zero.out` + `judge_growmix_sefer_zero.json`, SYNTHETIC FORMAT FIXTURES, not measurements), nonzero delta vs zero calls and zero delta vs nonzero calls fail; (4) digest reports each per-rep pair and the median OF THE PAIRED ratios (exactly named, unitless, Ir-not-time, one host/job); clean reducer keeps `(rep, ratio)` links and sorts only a copy; selftest asserts exact expected numbers incl. order of magnitude and runs the reducer on 20 synthetic pairs written in scrambled rep order (exact median 1.105) with swapped-pair negative. Selftest rerun `python -B -I docs/perf/p426/p426_slot_tools.py selftest`, exit 0; `rustfmt --check --edition 2021` on the three judge files and `capc 10 cargo check`/`clippy -D warnings` for both feature sets (`production internals`, `production internals bench-internals alloc-decommit`) rerun — no Rust change in this pass. Item 160 status unchanged: OPEN; nothing measured; no `.github/`, `src/**`, `crates/**` or Cargo file touched by this update.
   > - **Correction (2026-12-12, #401 verified-edits pass — appended; entries above preserved as written):** the blocker-fix pass counts and tool layout are stale after subsequent verified edits — its "parser 385 lines / entry point 885 lines" is an earlier historical note, superseded here. Current verified facts: `p426_callgrind.py` 658 lines, `p426_slot_tools.py` 606 lines, selftest `p426_selftest.py` 761 lines; format verified by a selftest parse-only smoke of the committed P380 `.out.gz` profile (99203483 Ir total, 1015 call records, 551 function keys, self-sum == summary/totals — a historical committed file used as a format check, NOT a new measurement). The parser handles the real grammar end to end: hex/plain (mangled) function names, compressed `(id)` names with fn and cfn sharing one substitution namespace, `ob=`/`cob=` object names, and omitted trailing zero event counters (cost lines shorter than the header event list). The window oracle intentionally does NOT attempt per-record inclusive equality: Callgrind inclusive costs are per-call-site and position-specific, so per-record equality cannot hold in general; the oracle keeps zero calls => zero cost, positive-self reachability from the marker, self-Ir sum == summary/totals, and marker inclusive == total. The clean reducer retains the exact `(rep, ratio)` pair links; synthetic median is exactly 1.105; digest pairwise median exact expected ratio 20.395574743658933 (unitless Ir/Ir, an instruction-count ratio, not time). All of the above verified in the final selftest run (exit 0). Item 160 status unchanged: OPEN; nothing measured, dispatched, committed or pushed; no `.github/`, `src/**`, `crates/**` or Cargo file touched by this update.
   > - **Correction (2026-12-12, #401 third-pass accuracy pass — appended; entries above preserved as written):** the earlier #401 notes contain now-stale claims, corrected by the final P426 tool/design behavior in `docs/perf/p426/**`: (1) the confirmed-window impl absence maps to ZERO even when the impl symbol appears only as a bare `cfn=` (compressed-name) reference without an explicit `calls=` directive — no `calls=0` record is required as an earlier note stated; (2) the marker oracle REQUIRES an explicit valid `calls=<n> <exact-position-list>` call record for the marker and fails with `marker call record absent` when it is missing — marker call records are mandatory-present, not optional; (3) unknown `word:`-colon header metadata is accepted by the parser, while a missing `Ir` event column still fails — not the reverse as an earlier note implied; (4) digest table keys are (object, function) and the digest table sum equals the profile total, with a dedicated collision fixture covering the keying; (5) the reducer's synthetic rep mapping is NONMONOTONIC by exact printed pairs and the clean reducer median is 1.095 — not the earlier-noted 1.105; a misnumbered-rep negative control covers this; (6) the current selftest and static checks pass; nothing measured, dispatched, or committed, and no Rust judge change was made in this third pass. Item 160 status unchanged: OPEN.
   > - **Update (2026-12-12, task #408, P426 slot executed — measurement-only: no runtime code and no default changed):** the manual-only P426 one-window Callgrind slot ran as GitHub Actions run `49034564215` (two scenario jobs, growmix and grow64; the FIRST dispatch `49034347935` was canceled at the Valgrind install step because a stale apt mirror served `libc6-dbg` as a 404; the one-shot branch `p426-slot-20261212` copied a workflow-only `apt-get update` + retry before the install, the only confirmed fix). Slot commit `66c2e30bb898a940d3840c2c957f85e275ec9ada`, based on `main` `76b4defbefa06b7aad89d19ad6cf9cb46922e097`; host CPU/OS/valgrind/rustc identity per job from `machine.txt`/workflow (`machine.txt` records no OS field; Linux is INFERRED from the slot workflow — GitHub Actions runner, proc/sys capture — and the exact distro/kernel is NOT recorded, so no recorded OS identity is claimed). One host per job, never pooled; the judge calls the allocators through its direct G1 judge call paths with no `#[global_allocator]`. Two distinct builds per scenario job: clean `production internals` (no bench-internals) and diagnostic `production internals bench-internals alloc-decommit` built with `WJ_PHASE_DIAG=1`; Callgrind comes only from the instrumented diagnostic build at scale 0.125, the timed series only from the clean build at scale 1 — the feature/scale gap is never bridged. Generated digest (fail-closed: every profile passed the independent window oracle, load_judge/check_arm identity, and the shared clean reducer; `--check-report` byte-verified): growmix total window Ir sefer 57339493 / mi 23714095 (both reps identical), median paired window-Ir ratio sefer/mi 2.417950; grow64 sefer 293691835 both reps, mi 182714329/182714216, median ratio 1.607383 — UNITLESS instruction-count ratios, never time. Per-cell (object, function) self-Ir tables — ALL observed (object, function) entries listed for each cell with no top-N truncation and no aggregate remainder row, shares shown as `self Ir / cell collected total Ir` with numerator and denominator attached, and redacted object display labels — are reported for ALL four cells of BOTH the growmix and grow64 jobs and sum exactly to each cell total; the judge frame (marker self plus `Run::free`, plus `free_all_body` where observed: growmix frame sum 15695904 Ir across all four growmix cells; grow64 observed marker+`Run::free` frame sum 117440559 Ir, with `free_all_body` NOT observed in grow64 and therefore absent, never zeroed) is reported in a SEPARATE per-job table and is never used as attribution; the `a_dealloc` self-Ir row is judge dispatch plus, for sefer, the inlined `SeferAlloc::dealloc` body (`#[inline(always)]`), so it is NOT judge-only work and the two arms' rows are not like-for-like. Clean paired ns_per_op series (20 rotated pairs per scenario, same host): growmix median 1.168754, geomean 1.170369 with 95% interval [1.163831, 1.176944]; grow64 median 1.217858, geomean 1.217148 with 95% interval [1.190205, 1.244701] (each interval belongs to the geometric mean, not to the median). Callgrind repeats may be identical (deterministic); 2 reps per arm are exact repeats, NOT inferential. The inherited P425 §10 / P380 §7 GO/NO-GO bullets are reproduced VERBATIM in the report's generated block, scoped to a FUTURE runtime candidate only and explicitly NOT applied; the script and report add no new thresholds. A reference-only mapping from within-window observed shares to the P425 §8 variants A–E (A segment sort/grouping in flush; B batch size; C deferred empty-segment accounting; D last-owner-segment cache; E latency/PMU evidence) is given with NO selection. No causal claim, no closure of the #362 G1 gap (this Callgrind localization alone does not close any part of the small-G1 gap to mimalloc), no instrumented clean run, no real application, no default or optimization conclusion. Item 160 remains OPEN.
   > - **Evidence (#408, P426):** `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md` (prose + verbatim generated block), `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS_summary.csv`, digest `docs/perf/p426/p426_results_digest.py` (byte-exact `--check-report` verified), archive provenance `docs/perf/p426/results/README.md` and `docs/perf/p426/results/` (grow64/, growmix/: verbatim callgrind/smoke/judge/machine/bin.sha256/marker files plus hash-audited gzip packs), slot `docs/perf/p426/p426_slot.yml`, design `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_DESIGN.md`. Relation to P421 (added to the report prose only): P421 observed a growmix free-window user-time excess of +55.2 ms and +57.3 ms (two P421 diagnostic repetitions); P426's instruction localization is consistent with investigating that same window, but these are distinct metrics and distinct campaigns — P426's Ir is instructions, not time, and no conversion, quantitative match, or causal link between the P421 ms deltas and any P426 Ir value is implied.
   > - **Update (2026-12-13, task #410 continuation, P427 flush-ablation design/slot/tooling — documentation half only, no code, no measurement, no dispatch):** design `docs/perf/P427_FLUSH_ABLATION_DESIGN.md`, manual-only workflow_dispatch slot draft `docs/perf/p427/p427_slot.yml` (never referenced by `.github/`; two scenario jobs growmix/grow64, one host per job; base arms `sefer`/`mi` only, the slot injects a NEW `slot_arm` label key onto repeated records: 20 rotated diagnostic scale-1 reps x OFF / OFF_CONTROL / ON / mi with ON = `WJ_FLUSH_ABLATE=1` diverted-and-replayed route and OFF_CONTROL a second OFF sample with env absent — no control env exists; clean full-scenario 20 paired sefer/mi series on the separate clean `production internals` build; scale-0.125 Callgrind sefer OFF/ON; preregistered rule for the diagnostic window ON/mi and OFF/mi: lower 95% CI bound > 1.10 (valid oracles) = whole flush removal INSUFFICIENT for window parity, CI crossing 1.10 or materially changed routes/RSS = UNKNOWN, upper <= 1.10 = headroom only, NOT a product win (diverted blocks are returned post-window); whole-scenario clean sefer/mi judged separately by the owner; RSS/routes as dual-rule risks), and the strict stdlib-only reducer/selftest `docs/perf/p427/p427_slot_tools.py` (reuses the P426 parser/window oracle and validator by import; validates the actual P461 JSON schema incl. flush_ablation exact fields, ON/OFF activation/equivalence oracles, OFF/ON free_op_count/free-order-digest/flush-event-fingerprint/per-class-vector equality; selftest is synthetic-fixture only and passes). Nothing measured, item Status above UNCHANGED.
   > - **Update (2026-12-13, task #410b, P427 slot executed — measurement-only: no runtime code and no default changed):** GitHub Actions run `49086600434` (growmix + grow64 scenario jobs; two earlier dispatches failed at smoke before measurement — `49083734699` on a `jq` backslash-in-single-quote INVALID_CHARACTER, fixed in `c3fc23dc0`; `49085531211` on a `phase_diag` vs `phase_deltas` root-key mismatch, fixed in `e72f79005`) measured slot commit `45437eb28ba98c43814e63bedd14bbbdeae88877` on PR 514 head `e72f79005f5f7f7ca8409bbee4e406082d6d00fd` (bench-prefixed measurement branch); reducer-only unit correction `b6c9ab2ef` (RSS byte/MiB scaling) followed the run with no measured-code change, and the stale unit labels in the CI log of the Reduce step are not a numeric source. One host per job, never pooled; both jobs AMD EPYC 9V74, 4 logical cores, rustc 1.100.1, Valgrind 3.26.0 (Linux inferred from the workflow; distro/kernel not recorded). The judge calls allocators directly with no `#[global_allocator]`; two builds per job (clean `production internals`; diagnostic `production internals bench-internals alloc-decommit` with `WJ_PHASE_DIAG=1`). Ablation semantics: ON diverts in-window flush calls and replays after the timer while buffer writes stay timed — a DESIGN-level upper bound on flush-removal gain only; an upper bound is not a confirmed product effect, and no product effect of flush removal is established here. Not a product mode and not a zero-work flush. Outcome per the preregistered rule (design §6, verbatim; the digest's generated rule phrase is canonical), printed for the measured ASYMMETRIC-diagnostic data only and NOT confirmed robust (see the #410b second-pass validity limitation below; these data are not evidence that flush is or is not a parity lever): growmix **INSUFFICIENT** for window parity as printed (ON/mi around 1.70 [1.69, 1.72]); grow64 **UNKNOWN** as printed, from an about +256 MiB RSS movement tripping the dual memory rule. Clean whole-scenario sefer/mi on this run is approximately 1.166/1.214 (P426: 1.169/1.218; P426 one-window Ir ratios 2.418/1.607 are instructions, not time) — narrative comparisons only, never pooled. Not established: cause of the overall G1 gap, any closure of the small-scenario gap to mimalloc (#362), any default or optimization decision. Item 160 remains OPEN; owner decision and next options (extend ablation to non-flush free-path costs, PMU cache/TLB counters, or accept and move on) stay open.
   > - **Evidence (#410b, P427):** `docs/perf/P427_FLUSH_ABLATION_RESULTS.md` (narrative + verbatim generated block), `docs/perf/P427_FLUSH_ABLATION_RESULTS_summary.csv`, digest `docs/perf/p427/p427_results_digest.py`, archive provenance `docs/perf/p427/results/README.md` and `docs/perf/p427/results/` (grow64/, growmix/), design `docs/perf/P427_FLUSH_ABLATION_DESIGN.md` (§6 rule), slot `docs/perf/p427/p427_slot.yml`.
   > - **Update (2026-12-13, task #410b second pass — documentation/raw-data only, still measurement-only):** **Validity limitation (found after the run):** the diagnostic arms were measured under ASYMMETRIC free-path diagnostics — `flush_ablate_begin` (`examples/g1_wild_judge/slow_path_diag.rs:532`) returns before `FREE_ORDER_ACTIVE=true` for `Arm::Mi | Arm::Sys` (`slow_path_diag.rs:534-536`) but sets it for sefer OFF/ON (`slow_path_diag.rs:541`), and every marker free calls `flush_diag_record_free_size` (`examples/g1_wild_judge/scenarios.rs:128`, `scenarios.rs:263`), which for sefer computes an FNV-1a digest over the size (8 dependent multiply steps, `slow_path_diag.rs:600-608`) plus a TLS counter increment (`slow_path_diag.rs:608`) while mi only reads the flag and returns (`slow_path_diag.rs:597-599`). That unmeasured cost sits inside the sefer OFF/ON `free_window_ns` but not mi, so ON/mi and OFF/mi overstate sefer window time by an unknown amount; the reducer-printed growmix INSUFFICIENT and grow64 UNKNOWN verdicts describe the measured (asymmetric) data, are NOT confirmed as robust, and these data cannot decide that flush removal is not a parity lever — nothing claims the ablation closes or does not close the gap. ON/OFF (≈0.89 growmix geomean) and OFF_control/OFF are sefer/sefer with matching diagnostics (asymmetry does not affect them semantically), but the ON/OFF ratio includes common checksum overhead — reasoned hypothesis only, NOT a measurement: without that shared overhead the clean window flush share would be no smaller (shared overhead dilutes the fraction); the overhead is not quantified. The clean sefer/mi series has no such diagnostic; Callgrind OFF/ON is symmetric (both sefer) and P427 has no mi Callgrind arm. Neutral next-step options (none selected) now include repeating the measurement with symmetric diagnostics (same digest on all arms and a control without digest). Archive changes: per-scenario `manifest.json` replaced by compact text `manifest.sha256` (one line per original: SHA-256, byte size, source, pack tag; ≤400 lines/job; digest validates both hash AND byte size against actual data — verbatim files, decoded pack entries, pack containers); all per-file `.sha256` sidecars and the executable binaries (`vj-clean.*.gz`, `vj-diag.*.gz`, their sidecars and original-byte sidecars) removed — binaries are NOT archived, identified only by SHA-256 in `bin.sha256` (exactly two lines, distinct clean/diag hashes per job) and reproducible from the slot commit; the clean/diag hashes differ between the two jobs (no cause claimed). Digest fixes: Callgrind growmix repeat-discrepancy now computed exactly as `abs(a-b)/mean(a,b)` with an independent recomputation assertion and printed numerator/denominator (≈0.0833%, previously mis-stated 0.0532% from a double division), and outlier analysis (`reps outside median ±20% of median`) is printed for all five report families (ON/mi, OFF/mi, OFF_control/OFF, ON/OFF descriptive, clean sefer/mi) in both scenarios — grow64 ON/OFF has reps 2, 11, 17 outside, median 0.943333, 0.942492 without them. Provenance wording corrected: one host per job, jobs not pooled; the identical host-name string in the two `machine.txt` files proves neither shared use nor distinct hosts; failed dispatches listed with slot commits (`f3b9e5b2c` run 49083734699 on `p427-slot-20261213`; `e21fa67ea` run 49085531211 on `p427-slot-b-20261213`) and their fixes, successful one-shot branch `p427-slot-c-20261213`. All generated numeric output remains produced from the raw archive by the digest script, never hand-edited.

   > - **Update (2026-12-19, task #520, P611 design merged — design only, PR 610; no code, no measurement, no default change; Status stays OPEN):** `docs/perf/P611_SMALL_FREE_NEXT_LEVER_DESIGN.md` analyzes the small free path at its constant free-until-flush cost and targets ONLY `growmix` (the single P608 scenario with a time upper bound above 1.10: 1.0925 [1.0818, 1.1033]); the free window itself is measured at parity (P448 growmix 0.651144) and free-side micro-edits are bounded at ≤ ~1.3 Ir/free (P592), so the ranked candidates are: C1 (rank 1) opt-in `flush-mix` — warm-root batched overflow flush resolving each run's root through the existing memo/bank chain instead of `flush_class_internal`'s generic per-run lookup; C2 (rank 2) the sanctioned ALLOC-side Stage-1 lever (this card's reopen condition 1); C3 (rank 3) same-segment MAJORITY half-flush — plausibly ≈0/negative for growmix's scattered shape, not recommended to build. Proposed cheap pre-implementation check (design §4.1, plan only, NOT yet run): a bench-internals Callgrind Ir diff on the existing growmix example, accepted only with ≥ ~20 Ir saved per overflow-flush event, no wild/phase Ir regression and an R30-8 activation-oracle counter pair; the P608-format slot runs only if the pre-check passes.
162. **[A] Dense Large-block gap — Sefer 1.8–3.1× slower than mimalloc on `large_dense` on all six hosts; no measured lever closes it within the per-cell RSS owner rule (≤ +10% median ratio OR ≤ +64 MiB median delta, both alternatives evaluated per cell).** (Filed 2026-12-08, task #354; `P353_G1_HUGE_PAGE_CONTROLS.md`.)

   > **Current state**
   > - **Status:** OPEN — P606 slot 1 measured NO `mi` parity on `large_dense` (best arm `p606_u256k`, parity upper 1.1427556064440232 > 1.10); P606 slot 2 (task #497) mechanically CONFIRMED H1 on one host; P607 (task #498) preregistered the next slot; measurement-only throughout, no runtime/default change.
   > - **Current number-or-verdict:** per the latest Updates below — P606 slot 1 (2026-12-18, task #496, `docs/perf/P606_SLOT1_COVERAGE_ARMS_RESULTS.md`): decision-table `large_dense` parity uppers `sefer_stack_b` 1.3745216229140007, `p606_u2` 1.2522409179432428, `p606_u1m` 1.2109355939890685, `p606_u256k` 1.1427556064440232 (best arm, still > 1.10), `p606_p256k` 1.4166536741489912; every arm wins ≥5% vs `sefer`; memory dual-rule breaches `large_dense` `p606_u1m` (ratio vs `mi` 1.105276) and `p606_u256k` (1.116363); `large`/`wild` timing verdicts UNKNOWN (control windows outside [0.98, 1.02]). P606 slot 2 (task #497, `docs/perf/P606_SLOT2_MECHANISM_RESULTS.md`): no timings; GENERATED decision table — `p606_u256k` none median 3264 KiB, share 0.0016 (rule (c) pass), `mi` 320 KiB; frozen-rules verdict H1 CONFIRMED on one host (AMD EPYC 9V45). P607 design (task #498): ONE slot re-using the P606 slot-1 machinery with cache budgets 1 GiB / 512 MiB / 256 MiB, headroom 512 MiB, a THP advised-bytes cap of 1 GiB, and one two-factor budget+cap arm; winner = time parity (upper <= 1.10) AND no memory violation (ratio > 1.10 AND delta > 64 MiB) on `large_dense`.
   > - **Next trigger:** the owner decision on the P607 outcome (below): no tested cache-budget/headroom/THP-cap combination on the u256k base closes BOTH time and memory on `large_dense`, and five arms print the frozen OUTCOME 3 next step ("next lever / kernel_ms analysis; if kernel_ms still dominates, the gap is not cache-addressable — escalate to a fault-path diagnostic"). Concretely: EITHER the owner names a user flag from the measured combinations (never a default), OR a NEW preregistered fault-path/kernel_ms diagnostic slot is designed (not a rerun of P607; the mechanism question needs its own question and host). The controlling Update is P607 results (2026-12-19, task #363) below.
   > - **Evidence:** P606 slot 1 `docs/perf/P606_SLOT1_COVERAGE_ARMS_RESULTS.md` (canonical; the former thin shim `docs/perf/P606_SLOT1_RESULTS.md` was removed on 2026-12-19, task #514), CSV `docs/perf/P606_SLOT1_RESULTS_summary.csv` (byte-identical mirror `docs/perf/P606_SLOT1_COVERAGE_ARMS_RESULTS_summary.csv`), digest `docs/perf/p606/p606_s1_digest.py`, archives + manifest `docs/perf/p606/results/`; P606 slot 2 `docs/perf/P606_SLOT2_MECHANISM_RESULTS.md`, CSV `docs/perf/p606/P606_S2_MECH_summary.csv`; P607 design `docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_DESIGN.md`.
   > - **Update (2026-12-19, task #513, P454 — installed `#[global_allocator]` timing evidence, PR 596; measurement-only, no runtime/default change; Status stays OPEN):** report `docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS.md` (+ `docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS_summary.csv`; timing run `50249790312`, phase guard run `50249795581`). The owner criterion "upper bound of the paired 95% CI of `sefer_rmmin1/sefer` <= 1.00" is MET on realloc_x2_warm (GENERATED `ratios_realloc_x2_warm`: `sefer_rmmin1/sefer 0.4720 [0.4671; 0.4768]`, CSV verdict `upper<=1.00:yes`) and NOT MET on the phase guard (GENERATED `ratios_phase`: `sefer_rmmin1/sefer 0.9985 [0.9932; 1.0039]`, CSV verdict `upper<=1.00:no`). Cross-allocator context: `sefer/mi` realloc_x2_warm 2.8921 [2.7837; 3.0047] (with the knob, `sefer_rmmin1/mi` 1.3650 [1.3129; 1.4191]); `sefer/mi` phase 1.1943 [1.1863; 1.2024]. The cause of the `sefer`/`mi` gap on warm x2 is not established by the report ("not investigated here"; follow-up task #506).
   > - **Update (2026-12-18, task #496, P606 slot 1 results — measurement-only, runtime/defaults unchanged; RESULT UNDER FLAG, no default change recommended; Status stays OPEN):** the re-run (CI run `50232980973`, slot commit `dc247043a3761bd9513dd84c2a022c4b3a1ebf26`, source `origin/main da6734625`, one host class per scenario — Intel Xeon 6975P-C AWS / AMD EPYC 9V74 / AMD EPYC 7763 / Intel Xeon Platinum 8573C — 8 arms × 20 clean + 5 diag reps) gives NO parity anywhere on `large_dense`: decision-table parity uppers `sefer_stack_b` 1.3745216229140007, `p606_u2` 1.2522409179432428, `p606_u1m` 1.2109355939890685, `p606_u256k` 1.1427556064440232 (best arm, still > 1.10), `p606_p256k` 1.4166536741489912; every arm wins ≥5% vs `sefer` on `large_dense` (win uppers 0.849173 / 0.773195 / 0.747641 / 0.704503 / 0.873924). Memory dual-rule breaches: `large_dense` `p606_u1m` (ratio vs `mi` 1.105276) and `p606_u256k` (1.116363); `large` `sefer_stack_b` (1.262628); `wild` `p606_u256k` (2.621634); `phase` `p606_u256k` (1.816505). `large`/`wild` timing verdicts UNKNOWN (their `sefer_control` windows fall outside [0.98, 1.02]) — honest frozen rule. The decision table's OUTCOME 3 strings are mechanical frozen-rule output, not claims that `p606_p256k` improves itself; the frozen digest does not compute arm-vs-`sefer_stack_b` comparisons and none were hand-computed. Mechanism is slot 2's question (CI run `50233738663`, still running at writing time; NOT in these results). Report `docs/perf/P606_SLOT1_COVERAGE_ARMS_RESULTS.md` (canonical; thin shim `docs/perf/P606_SLOT1_RESULTS.md`), CSV `docs/perf/P606_SLOT1_RESULTS_summary.csv` (byte-identical mirror `docs/perf/P606_SLOT1_COVERAGE_ARMS_RESULTS_summary.csv`), digest `docs/perf/p606/p606_s1_digest.py` (`--check`-verified), archives + manifest `docs/perf/p606/results/`.
   > - **Update (2026-12-18, task #497, P606 slot 2 mechanism results — diagnostic-only slot, NO timing of any kind, runtime/defaults unchanged; frozen-rules verdict H1 CONFIRMED; Status stays OPEN):** CI run `50233738663` (slot commit `2f5bd5d9eec8f4dfaafbfd59d624a27987919b62`), one host AMD EPYC 9V45, host THP `madvise`/`madvise` recorded in-record by the D6 oracle, 4 arms × 5 diagnostic reps on `large_dense` only. Report `docs/perf/P606_SLOT2_MECHANISM_RESULTS.md` (all numbers inside GENERATED digest markers), CSV `docs/perf/p606/P606_S2_MECH_summary.csv`. GENERATED `decision_table` (rule (c): none median ≤ 65536 KiB AND none share ≤ 0.10; share denominator is the WHOLE Rss pool per design erratum E2, not non-THP Rss): `sefer_stack_b` none median 562132 KiB, share 0.2829 — rule (c) fail; `p606_u256k` 3264 KiB, share 0.0016 — pass; `p606_p256k` 562128 KiB, rule (d) band `in_band` around the 562132 KiB base median — rule (c) fail; `mi` 320 KiB. The mechanical frozen-rules verdict is **H1 CONFIRMED**: the coverage lever (UsablePrefix extent + minimum 256 KiB) removed the flagless residue per rule (c) and the PayloadPrefix negative control stayed in band per rule (d). NOT established by this slot: the producer split between below-minimum flagless mappings and un-advised tails (`p606_u2`/`p606_u1m` are absent from the arm set); other hosts; THP=`always`; ANY timings — the slot computes no timing, so nothing in it supports or refutes a parity claim, and slot 1's `p606_u256k` timing residual against `mi` (parity upper in `docs/perf/P606_SLOT1_COVERAGE_ARMS_RESULTS.md`, a DIFFERENT host class — cross-slot comparison is CONTEXT ONLY) is NOT attributable to the non-THP memory residue by this slot's data. Do not repeat: slot 2 on the same host and THP mode is answered by this run — H1 is confirmed mechanically on one host, do not repeat slot 2 on the same host without a new question (oracle/machinery change, host THP mode `always`, or a changed arm set). Next step: see the updated Next trigger above (P607 design).
> - **Update (2026-12-18, task #498, P607 design — design/docs only, no measurements, no runtime/default change; Status stays OPEN):** `docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_DESIGN.md` preregisters, before any data, ONE slot re-using the P606 slot-1 machinery with a new arm list — base judges `sefer`, `sefer_control`, `p606_u256k` (re-run in the same slot), `mi`, plus six new arms on the u256k base: cache budgets 1 GiB / 512 MiB / 256 MiB, headroom 512 MiB, a THP advised-bytes cap of 1 GiB, and one two-factor budget+cap arm. Rules fixed before data: time parity = the upper of the paired 95% arm/`mi` interval <= 1.10; memory violation = ratio > 1.10 AND delta > 64 MiB; control window [0.98, 1.02] with up to two repeats, then UNKNOWN; winner = time parity AND no memory violation on `large_dense`. Decay/`release_after_idle` arms are dropped as empty-by-construction; hypotheses HA/HB/HC are marked derived, not measured.
   > - **Update (2026-12-19, task #520, P612 analytical review merged — analysis only, PR 609; no benchmarks, no code, no default change; Status stays OPEN):** `docs/perf/P612_LARGE_LEVERS_FATE_REVIEW.md` reviews the fate of `prefer_used_large_prefix` and the duplicated Large-cache best-fit. RECOMMENDATION (the decision is the owner's): KEEP `prefer_used_large_prefix` as an opt-in lever (cfg-excluded from `production`; its one isolated measurement P601 shows a positive-but-insignificant dense effect — prefix vs no-prefix intervals OVERLAP on `large_dense` — and a slightly unfavourable sparse-`large` guard price), and DO NOT merge the two best-fit implementations (`large_cache_best_fit` vs `large_cache_dense_best_fit`) until the P452-mandated standalone differential test exists, then a separate common-core extraction PR gated by the exact base/head `production` `ghost_zero_cost_probe.rs` proof (normalized `.text` + equal Callgrind Ir, `--require-ir`; `docs/perf/P452_EXPERIMENTAL_DIAGNOSTICS_AUDIT.md:84`).
   > - **Update (2026-12-19, task #363, P607 results — measurement-only, runtime/defaults unchanged; every lever stays under a flag; Status stays OPEN):** the slot (CI run `50549403130`, four jobs on four host VMs — large_dense/wild AMD EPYC 9V45 96-Core vs 7763 64-Core classes recorded per job in `host.txt`; hosts NOT pooled; 10 arms x 20 clean + 5 diag reps; control anchor PASS in 4/4 jobs — numerator = jobs whose `sefer_control`/`sefer` CI sits inside [0.98, 1.02], denominator = all 4 jobs — so no §8(a) re-dispatch and NO UNKNOWN time verdicts) gives NO parity and NO winner on `large_dense` (GENERATED `decision`/`session_rule` blocks of `docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md`): parity uppers vs `mi` `p606_u256k` 1.1209018374333202, `p607_b1g` 1.1426456693207383, `p607_b512m` 1.3059529569230048, `p607_b256m` 1.869266359401489, `p607_h512m` 1.1864867353073842, `p607_thp_cap` 3.0191624705192632, `p607_b1g_cap` 3.2583699644518616. Frozen outcomes: OUTCOME 3 ("improvement (upper <= 0.95 vs sefer) without parity -> partial: next lever / kernel_ms analysis; if kernel_ms still dominates, the gap is not cache-addressable — escalate to a fault-path diagnostic") for `p606_u256k`/`p607_b1g`/`p607_b512m`/`p607_b256m`/`p607_h512m` (win uppers 0.402587 / 0.410462 / 0.466539 / 0.676072 / 0.425836); "no parity and no >=5% win vs base on this arm (time part); outside the re-run u256k interval -> the knob moved time" for `p607_thp_cap`/`p607_b1g_cap` (win uppers 1.071356 / 1.156852). Memory dual rule (ratio > 1.10 AND delta > 64 MiB vs `mi`): BREACH on `large_dense` for `p606_u256k` (1.116334, +216.179688 MiB), `p607_b1g` (1.116320, +216.154297), `p607_h512m` (1.105019, +195.154297); no breach for `sefer` (1.055063), `p607_b512m` (1.080764), `p607_b256m` (1.072498), `p607_thp_cap` (1.096307), `p607_b1g_cap` (1.096288) — but those four still exceed the delta condition alone (150.082031 / 134.720703 / 178.964844 / 178.929688 MiB); the dual rule needs BOTH conditions, so no `large_dense` winner exists. Guards: every new arm pays "price, remains flag" on time vs `sefer` on `large`/`wild`/`phase` and breaches memory vs `mi` on `wild` (u256k-derived ~2.62, cap arms ~2.46) and `phase` (~1.82 / ~1.47); on `large` no new arm breaches memory. The archived `reducer.txt` of each job byte-matches a fresh frozen-reducer run on the archives (GENERATED `reducer` block, 4/4 MATCH). Report `docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md`, CSV `docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_RESULTS_summary.csv`, digest `docs/perf/p607/p607_results_digest.py` (`--check`-verified), archives + manifest `docs/perf/p607/results/`.
   > - **Update (2026-12-20, task #363, P614 large_dense residual gap readout from the archived P607 diagnostics — analysis-only, NO new measurement, NO code, NO dispatch, runtime and defaults unchanged; Status stays OPEN):** `docs/perf/P614_LARGE_DENSE_RESIDUAL_GAP_READOUT.md` (+ summary CSV, digest `docs/perf/p614/p614_diag_readout.py`, `--check`/`--selftest` verified; reads ONLY the committed `docs/perf/p607/results/p607-large_dense.tar.gz`, verified per-member against the manifest, mechanism[...] lines cross-checked against `diag.jsonl`) decomposes the residual of the best P607 arm from the n=5 diagnostic repeats of the same job (AMD EPYC 9V45; NOT timing evidence; ms fields 10 ms quantized): `p606_u256k` minus `mi` medians — kernel_ms delta 10 ms of an 11.820 ms wall residual (84.6%, numerator = kernel_ms median delta, denominator = ns_per_op median delta 1139.42 x ops median 10374), faults delta 848 (~11.8 us/fault implied), user_ms delta -10 ms within quantization; uncached `sefer` pays kernel_ms 400 [360..420] with faults 204428 [195019..214467]; the two cap arms pay 420-440 ms with faults 250004-250008 (the THP cap re-creates the fault storm). Preregistered verdict BEFORE any new measurement: **outcome X — kernel time dominates the residual**, consistent with the P607 design SS8(d) OUTCOME 3 escalation wording; next step = a NEW preregistered fault-path slot P615 (arms = existing `prefault_fresh_large`/`prefer_used_large_prefix` handles + candidate flags CAND-1/CAND-2 as experimental judge arms; substantial = >= 10% in time OR memory vs the `sefer`-base u256k arm, per the owner's 10% word; minimal judge edits; Cargo.toml untouched; P610-style collection emulation). Candidate flags inventoried with full documentation plans (rustdoc units/range/default/trade-off with cited numbers, README row, CHANGELOG, three tests, acceptance checklist; default = today's behavior; directions hypothesis, not measured): CAND-1 `fresh_large_prefault` (promote Handle A MADV_POPULATE_WRITE out of the `large-dense-levers` feature; hypothesis: fewer timed-window faults), CAND-2 `prefer_used_large_prefix` (promote Handle B prefix-preferring tie-break; hypothesis: fewer fresh mappings -> fewer faults); DO-NOT: any THP cap / tighter budget as a time lever (cap arms 3x parity uppers, ~250k faults). NOT established: causality beyond the 10 ms quantization, mimalloc internals, any CAND effect, installed-`#[global_allocator]` applicability. Do not repeat: re-deriving this readout from the same archive (use the script `--check`); rerunning P607 for the mechanism question.
   > - **Update (2026-12-20, task #523, P615 large_dense fault-path slot design — design/docs only, NO measurement, NO code, NO dispatch, runtime and defaults unchanged, `Cargo.toml` untouched; Status stays OPEN):** `docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md` preregisters the fault-path slot that the P614 outcome X escalation ordered (kernel_ms median delta 10 ms of an 11.820 ms wall residual = 84.6%, numerator = kernel_ms median delta, denominator = ns_per_op median delta x ops median; faults delta 848 — all from `docs/perf/P614_LARGE_DENSE_RESIDUAL_GAP_READOUT.md` GENERATED `delta` block). Answers with file:line: the judge CAN be built in the SAME features as the P607 slot (clean `production internals large-dense-levers`, diag `production internals bench-internals alloc-decommit large-dense-levers`, `docs/perf/p607/p607_slot.yml:74,83`) with NO `Cargo.toml` edit — p615 arms are registration strings + `Arm` variants + one new `p615_stack.rs` in the existing `g1_wild_judge` example (the p607 idiom, `examples/g1_wild_judge/arm.rs:810-815`). External readback and activation counters EXIST (P614's "no counters" is about the P607 record form, `P614:92`): `SeferAlloc::dbg_large_dense_publication`/`dbg_large_dense_readback`/`dbg_large_dense_counters` (`src/global/sefer_alloc/core.rs:728,714,744`) over the bench-internals P481 atomics (`crates/core/sefer-alloc-core/src/alloc_core/large_dense_flags.rs:62-110`) — the plan records them, it adds NO new dbg hook. Arms (exact order): `sefer`, `sefer_control`, `p606_u256k` (in-slot base), `p615_a` (u256k+Handle A), `p615_b` (u256k+Handle B), `p615_ab`, `mi`; scenarios `large_dense` + guards `large`/`wild`/`phase`; n=20 clean + n=15 diag repeats (raised from P607's 5 per the P614 low-power note). Frozen criteria: substantial = paired-95% UPPER bound <= 0.90 in time vs in-slot `p606_u256k` (win >= 10% even at the interval's pessimistic edge; point estimate <= 0.90 with upper > 0.90 = "indicative, below the bar" — reported as-is, no flag ordered, no re-dispatch), or memory median ratio <= 0.90 AND delta <= -32 MiB (noise floor: ~1.6% of the ~2 GiB peaks, above the sub-MiB P607 diag scatter); parity upper <= 1.10 is a SEPARATE slot-estimator (GM, t df) column; fault metrics are MECHANISM, never time evidence; letters A/B/C/D frozen (A = order documented flag implementation; B = narrow-regime flag; C = close both candidates, residual not in these handles; D = in-run contradiction with P607 -> owner re-scope). Documentation plan per candidate (CAND-1 `fresh_large_prefault`, CAND-2 `prefer_used_large_prefix`; P612 keeps B opt-in) frozen in design SS4. Code plan (registration + `p615_stack.rs` <= 1000 lines + `docs/perf/p615/` package with tools importing frozen P607/P601 estimators + collection emulator, the three P610 first-dispatch defects not repeated) is a SEPARATE task; flag promotion pays the EV-1 evidence-registry re-verification price only after outcome A/B. Do not repeat: no P607 rerun, no THP-cap arms, no post-dispatch arm additions, no host mixing.
   > - **Update (2026-12-20, task #527, P615 large_dense fault-path slot results — measurement-only, three CI runs of ONE slot definition; runtime and defaults unchanged, `Cargo.toml` untouched; Status stays OPEN):** report `docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md` (numbers ONLY in GENERATED blocks), companion CSV `docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS_summary.csv`, digest `docs/perf/p615/p615_results_digest.py` (default/`--check`/`--selftest`/`--pack --src`; imports the frozen `p615_slot_tools` and through it the frozen P607/P610/P601 machinery and P606/P607 rules; reproduces each job's archived `reducer.txt` BYTE FOR BYTE and reconciles it line by line, 12/12 jobs; `--check`-verified), deterministic archives + manifest + README `docs/perf/p615/results/` (12 archives, one per (run, job), 750 members each, 87730–96468 bytes — all under the 2 MiB tier bound, per-run files committed verbatim; judge binaries NOT committed, sha256 in `vj-*.sha256`). Identity: slot commit `1ba413c020305abe36ba3b650fc3b1b3cb766fd8` (tree `6a7cc3f23f2d46fe2b54fc077d5b90b0f01b320f`) vs source origin/main `81db2474713a918d70efd89d6b4d359a3c1feb1f` (PR #625 merge, tree `ac3e85695597af74aa5da8c7c1a394a35ae76e19`), TWO DISTINCT trees, carrier differs only in `.github/workflows/g1-leafpool-paired.yml`; three runs of the SAME slot definition: run 1 `50601403744` (primary, carrier/tag `p739-p615-slot-run1-20261220`), runs 2–3 `50602271899`/`50602935947` (carrier/tag `p740-p615-slot-run2-20261220` / `p741-p615-slot-run3-20261220`) — the two SS8(a) repeats launched because the run 1 wild control failed; one host per (run, job), hosts and runs NEVER pooled (large_dense same CPU class in all three runs; large/wild/phase changed host class); adopted scenario-verdict reading = primary dispatch run 1 with per-job control gating (wild: control failed in all three runs -> time UNKNOWN, memory decides; the alternative stricter reading is listed in the report and leaves every outcome unchanged). From the GENERATED `read` block (quoted verbatim): `large_dense: control anchor PASS in 3/3 runs (numerator = runs whose sefer_control/sefer CI sits inside [0.98, 1.02], denominator = all 3 runs); letter D FIRES in 3/3 runs — the in-run p606_u256k/mi parity CI is [1.075490,1.102110] (run1), [1.073444,1.100306] (run2), [1.075435,1.101944] (run3) against the P607 published upper 1.1209. Primary run 1 outcomes: p615_a C — no substantial effect by the SS3 time/memory rules; p615_b C — no substantial effect by the SS3 time/memory rules; p615_ab C — no substantial effect by the SS3 time/memory rules` — by design §3 outcome C both candidates (`fresh_large_prefault`, `prefer_used_large_prefix`) are closed as fault-path non-levers at this resolution, the flags are NOT ordered, no outcome changes any default, and the existing `p606_u256k` preset remains the best tested u256k variant. Run 1 substantial upper<=0.90: `p615_a` NO CI=[0.993826,1.026243]; `p615_b` NO CI=[0.991867,1.002019]; `p615_ab` NO CI=[0.993538,1.004127]; memory reverse rule NO (ratios 1.000008 / 0.996842 / 0.996824); parity vs mi upper<=1.10 run 1: `p615_a` NO CI=[1.078303,1.121119], `p615_b` PASS CI=[1.073692,1.097188], `p615_ab` PASS CI=[1.075701,1.099292]; memory dual rule vs mi BREACH run 1: `p606_u256k` (ratio 1.116319), `p615_a` (1.116327), `p615_b` (1.112794), `p615_ab` (1.112774) (breach in runs 2 and 3 as well). Guards (GENERATED `read` block): `large` primary run 1 `p615_a` under a flag (time upper CI=[1.572387,1.625496], memory ratio 1.621352 vs mi), `p615_b` within guard (time upper CI=[1.006317,1.013635], memory ratio 1.020723 vs mi), `p615_ab` under a flag (time upper CI=[1.575699,1.648669], memory ratio 1.615892 vs mi), run 2 same outcome, run 3 control UNKNOWN; `wild` control outside [0.98, 1.02] in 3/3 runs -> per SS8(a) after two repeats the time verdict is UNKNOWN and the memory rule decides: all three under a flag (run 1 ratios 2.624284 / 2.631975 / 2.635648 vs mi; same breach in runs 2–3); `phase` primary run 1 all within guard on time (`p615_a` CI=[0.991562,1.025636], `p615_b` CI=[0.991326,1.010566], `p615_ab` CI=[0.994654,1.014137]) and under a flag on memory (ratios 1.817632 / 1.816089 / 1.816885 vs mi), run 2 control UNKNOWN, run 3 same outcome. Mechanism (GENERATED `mechanism` block, description only, never time evidence): Handle A activated (prefault attempts = activations, refusals zero) yet the exact `faults` median stays effectively at the in-slot base's (the GENERATED `mechanism` block prints the per-run median deltas); Handle B activated (non-zero prefix cache hits and tie deviations) with no substantial effect; observation, not a cause. Letter D records the in-run contradiction with P607 in all three runs; the owner re-scopes before any flag decision. Card stays OPEN.
   > - **Update (2026-12-20, task #533, P620 large_dense public configuration parameter design — design/docs only, NO measurement, NO code, NO dispatch, runtime and defaults unchanged, `Cargo.toml` untouched; Status stays OPEN):** `docs/perf/P620_LARGE_DENSE_PUBLIC_PARAMETER_DESIGN.md` defines the public parameter for the dense Large recommended preset `u256k` and pre-registers everything its separate implementation task needs. (1) `u256k` in public terms — EXACT composition of the `p606_u256k` arm: `budget_bytes(2 GiB)` + `headroom_bytes(2 GiB)` + `huge_page_mode(Always)` + `huge_page_block_min_bytes(256 KiB)` + `huge_page_extent(UsablePrefix)` + the judge pool pin (baseline 4 segments / 16 MiB, adaptive ceiling 32 segments / 128 MiB under `small-pool-adaptive`; library default is 64 / 256 MiB — `small_segment_pool_config.rs:72-75` vs `examples/g1_wild_judge/thp.rs:202-217`), dense handles `false`; every component is an existing public setter with file:line in the design (chain: `examples/g1_wild_judge/p606_stack.rs:117-157,198-199`, `thp.rs:225-227`; setters `large_cache_config.rs:458,482`, `large_cache_config/thp.rs:42,65,101`, `small_segment_pool_config.rs:250,268,285,294`); since both dense handles are false the arm is reachable through plain `SeferAlloc::with_config` (`core.rs:356`) without the bench feature `large-dense-levers` (`core.rs:541`; the README marks the `with_dense_config(handles=false)` equivalence code-reading-only, `README.md:445-447`). (2) Form: one additive `pub const fn` on the existing config type (`LargeCacheConfig::large_dense()`), NOT a `Profile` value (its documented two-axis contract excludes THP/budget, `profile.rs:146-158`) and NOT a `SeferDenseConfig` method (bench-feature-gated); explicit knobs chained after the constructor win; first-config-wins tuple + per-heap first claim + `config_conflicts_total()` semantics unchanged; **NO `Cargo.toml` edit — but the `evidence-registry` CI job WILL go red: the `evidence-src-stale` rule (`scripts/verify-evidence-registry.mjs:420-452`) marks 10 strong rows whose scope dir `crates/core/sefer-policy` contains the edited `large_cache_config.rs` stale until the owner single end-of-series EV-1 re-verification (R4a-03, R4b-01, R4c-05, R4c-06, R4c-07, R6a-A10, R6a-E1, R6a-E2, R6a-E3, R6a-EX4; computed from `docs/evidence/source_scope.csv` x `registry.csv`); owner decision 2026-12-20: PRs that touch a `source_scope` file MAY be merged with the `evidence-registry` job red (`evidence-src-stale`) if all other checks are green; one heavy EV-1 cycle at the end of the series (task #534 keeps the stale-row list); the J13b whole-file sha256 pins cover only `advise_fresh_large.rs` and `thp_runtime.rs` (`scripts/j13b_static_reference.mjs:39-43`) and the constructor touches neither.** (3) Honest state (numbers ONLY from the P615 GENERATED `read` block, `P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md:502`): time parity vs `mi` NEVER met — in-run `p606_u256k`/`mi` parity CI [1.075490,1.102110] (run1), [1.073444,1.100306] (run2), [1.075435,1.101944] (run3), upper above the 1.10 bar in every run, one host class (Intel Xeon Platinum 8573C) — and letter D FIRES in 3/3 runs vs the P607 upper 1.1209018374333202 (`P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md:212`; P606 slot 1: 1.1427556064440232, `P606_SLOT1_COVERAGE_ARMS_RESULTS.md:169`); memory dual-rule BREACH vs `mi` on `large_dense` remains in every run (run 1 ratio 1.116319; P607 1.116334, +216.179688 MiB, `:165`) — the preset does NOT close the card's memory goal; guards keep the price (P607 time vs `sefer`: `large` upper 1.688639, `wild` 1.230667, `phase` 1.179111, `:81,:91,:101`; memory vs `mi`: `wild` +687.294922 MiB, `phase` +446.357422 MiB breach, `:185,:195`); `wild` time UNKNOWN on the P615 host class (control outside [0.98,1.02] in 3/3 runs); handles A/B closed as outcome C in 3/3 runs. (4) NO new measurement slot: the parameter is compile-time sugar over already-measured values (measured five times: P606 slot 1, P607 in-slot, P615 runs 1-3); the preregistered check is a preset==recipe equivalence test (field-by-field + resolved readback, R26-4 class) — no R30-8 oracle owed (no new code path). (5) Three counterfactual tests named (`tests/p620_large_dense_preset_values.rs` / `_default_unchanged.rs` / `_preset_first_wins_conflicts.rs`), Documentation plan per the P613 §3.5 checklist (rustdoc 9 items, README row + when-to-use, CHANGELOG, USER_FLAGS_AUDIT row, acceptance checklist). (6) Open owner question recorded, not decided: reading A (adopted; opt-in parameter, defaults unchanged) vs reading B (u256k as the default — contradicts the 2026-12-16 flag rule, `README.md:454-458`, and has no supporting evidence); any default switch is a separate small commit after its own measurement, never bundled. Implementation files listed in the design section 2.4; the single end-of-series EV-1 re-verification (task #534 keeps the list of rows going stale - the implementation records the 10 `evidence-src-stale` rows there) and the macOS checks stay the owner end-of-cycle work, NOT this parameter task.
   > - **Update (2026-12-20, task #537, P620 dense Large preset implementation — additive opt-in only, defaults unchanged; Status stays OPEN):** `LargeCacheConfig::large_dense()` implemented as one `pub const fn` (`crates/core/sefer-policy/src/large_cache_config/large_dense.rs`, child module of `large_cache_config.rs`; existing public setters only, no runtime code path, no `Cargo.toml` change): exactly the measured `p606_u256k` value — `budget_bytes(2 << 30)` + `headroom_bytes(2 << 30)`, `huge_page_mode(Always)`, `huge_page_block_min_bytes(256 << 10)`, `huge_page_extent(UsablePrefix)`, pool baseline 4 segments / 16 MiB plus adaptive ceiling 32 segments / 128 MiB under `small-pool-adaptive`, all other knobs default, dense handles `false`; explicit setters chained after it win. Defaults unchanged (`DEFAULT`/`new()`/`Profile`/`production` untouched); three counterfactual tests added (`tests/p620_large_dense_preset_values.rs`, `tests/p620_default_unchanged.rs`, `tests/p620_preset_first_wins_conflicts.rs`; not run locally, CI); rustdoc states the judge-layer-only scope, the one-host-class evidence, that time parity vs `mi` was never met and the memory dual-rule breach remains (P607 ratio 1.116334, +226,680,832 bytes / 216.179688 MiB; P615 ratios 1.116319 / 1.116327 / 1.116345 and byte deltas in the report), the guard prices / when-NOT-to-use, the `small-pool-adaptive` + `WJ_SMALL_POOL_ADAPTIVE_OFF` exact-reproduction scope, and the two conflict counters (`dbg_thp_tuple_conflicts` vs `config_conflicts_total()`); README Settings + Parameters rows and dense-recipes when-to-use / when-NOT paragraph plus `docs/USER_FLAGS_AUDIT.md` row added; `Cargo.toml`, `.github/**`, `examples/**`, `docs/perf/p6*/**` and the J13b-pinned `thp_runtime.rs` / `advise_fresh_large.rs` untouched. Evidence-registry `evidence-src-stale` rows (owner decision 2026-12-20: merge allowed with that job red; single end-of-series EV-1 at task #534): R4a-03, R4b-01, R4c-05, R4c-06, R4c-07, R6a-A10, R6a-E1, R6a-E2, R6a-E3, R6a-EX4.
   > - **Historical evidence:** `docs/perf/P429_LARGE_DENSE_LEVERS_RESULTS.md`, `docs/perf/P429_LARGE_DENSE_LEVERS_RESULTS_summary.csv`, digest `docs/perf/p429/p429_results_digest.py`, manifest `docs/perf/p429/results/manifest.json`, archives `docs/perf/p429/results/p429-large_dense.tar.gz` and `docs/perf/p429/results/p429-large.tar.gz`, design/slot `docs/perf/P429_LARGE_DENSE_LEVERS_DESIGN.md` and `docs/perf/p429/p429_slot.yml`; P455 research `docs/perf/P455_LARGE_DENSE_REMAINING_LEVERS_RESEARCH.md`, P502 context `docs/perf/P502_P380_LARGE_DENSE_FLAME_SPLIT.md`, and historical P410 result `docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md:53` (distinct run, physical host sameness unknown; ~1.78x is specifically `sefer_rmmin1/mi`, not P502 or P429). P429 local dense ratios do not establish cross-host historical gap reduction. Runner label/job layout known; physical host identity, CPU, kernel, and host sameness unknown. The pre-run P463 diagnostic plan (task #457) was documented in design `docs/perf/P463_LARGE_DENSE_TOUCH_DIAG_DESIGN.md`, manual-only slot `docs/perf/p463/p463_slot.yml`, and fail-closed reducer `docs/perf/p463/p463_slot_tools.py --selftest`; its then-empty report placeholder was superseded by the task #476 report.
   > - **Historical pre-P429 verdict (preserved):** Sefer `b` is 1.794–3.082 of mimalloc on `large_dense` on all six P353 hosts (every paired 95% interval wholly above 1), with faults ~204k vs ~1128 and kernel_ms medians 420–530 vs 70–205. Two independent measured reasons keep the item open. (1) The no-advice-on-alloc arms are a time regression on dense Large: `noadv`/`off` make `large_dense` 1.635–2.301× slower than base — they are RSS-neutral on `large_dense`, so this is a time reason, not an RSS-guard failure. (2) Separately, the 2/4 MiB threshold candidates recover only 8–11%/5–7% on `large_dense` against +29%/+19% `large` and +54% `wild` (2 MiB) median peak-RSS ratio, with median-of-medians peak-RSS deltas on `large` of about +153 MiB (2 MiB) and +99 MiB (4 MiB), so both guard alternatives (ratio > +10% and delta > +64 MiB) are exceeded on those cells; `wild` thp4 is RSS-neutral and passes via both alternatives. The `<2 MiB` huge-page eligibility explanation is hypothesis only (size-class advice bytes not measured).
   > - **Historical pre-P429 trigger context (preserved; superseded by P429):** medium-Large pool/arena with an RSS guard of ≤ +10% or +64 MiB per cell (`medium_large_arena` deferred by the P471–P473 research; any proposal must close the `large_dense` gap without regressing `large`, `wild` or the sparse-touch arms); the P422 escalation handling and the low-priority #426 `release_idle_current_thread()` proposal/check slot (treatment requires cache decrease (`before > 0`, `after < before`) AND confirmed native release bytes `> 0`; if treatment proof failure is known, status is `TREATMENT_NOT_ACTIVATED`, but if native confirmation is missing, status is `UNKNOWN`; the expected valid control status is `CONTROL_INACTIVE` only with stable cache (`after >= before`) and confirmed native bytes exactly `0`; any control cache decrease or native bytes `> 0` is `CONTROL_ACTIVATION_VIOLATION` and blocks the series; missing native confirmation is `UNKNOWN`; series `NOT_ACTIVATED` applies only when treatment failed proof or there is a control violation — see `docs/perf/P426_IDLE_RELEASE_EXPLICIT_CALL_DESIGN.md` and `docs/perf/p426/p426_idle_release_slot.yml`); and the historical two-level first-touch/repeat diagnostic slot sequence. Current post-P429 triggers are in the first block above.
   > - **Historical evidence (pre-P429 card, preserved):** `docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md`, generated `docs/perf/p353/p353_board.md` and `docs/perf/p353/p353_board.csv` (paired ratios and per-label medians for `large`/`large_dense`/`vecgrow`, six runs, 3888 records); P422 escalation/opt-in status: `docs/perf/P422_IDLE_RELEASE_RESULTS.md` (see also the #397/#399 updates below); P471–P473 research and the `prefault_fresh_large` / `prefer_used_large_prefix` knobs: item 162 of this index and task #427 (no committed `docs/perf` report files exist under those names; research/design only, no measurements); P455 research: `docs/perf/P455_LARGE_DENSE_REMAINING_LEVERS_RESEARCH.md`.
   > - **Older Update lines:** see `docs/perf/OPEN_ITEMS_ARCHIVE.md`, section "Card 162 — superseded Update lines (moved from OPEN_ITEMS.md on 2026-12-19)" (§ A162).

163. **[A] P358 — Auto/UsablePrefix large-THP arms measured on G1: owner decisions on documentation and the RSS guard remain open.** (Filed 2026-12-09; `P358_G1_AUTO_USABLE_PREFIX.md`.)

   > **Current state**
   > - **Status:** OPEN — the P358 campaign is completed as measurement-only; no runtime or shipped default changed and none is proposed here. Owner decisions remain open.
   > - **Current verdict:** Auto is faster and smaller than the default on the sparse `large` wave; Auto has no dense `large_dense` time gain (intervals wholly above 1 on run1/run2, containing 1 on run3) and its learned share_after stays at the initial full Q31 value on every dense telemetry record (the estimator's advised share, distinct from the anon_huge_peak / peak_rss resident share, whose dense values for `usable8`/`thp2` sit above the default and both Auto arms yet below mimalloc — exact figures in the generated board table); `usable8`/`thp2` are faster on the dense wave but violate the per-cell RSS owner guard on sparse `large` in every run (`thp2/b` also on `wild`, on the delta-arm boundary); no tested Sefer arm (default, Auto2, Auto4, usable8, thp2) gets within the owner's 1.1 mimalloc threshold on the dense wave; `auto2/b` on `wild` is wholly above 1 on run2 (AMD EPYC 9V45) and the Intel host run3, with run1 containing 1, passing the guard via the delta alternative alone. All numbers live in the generated report and board; this card states links, not figures. The dense `large_dense` gap against mimalloc is item 162, with its report [`P353_G1_HUGE_PAGE_CONTROLS.md`](P353_G1_HUGE_PAGE_CONTROLS.md) (PR #454, already in main).
   > - **Next trigger:** owner decisions on (a) which Auto/UsablePrefix recipes to document as opt-in candidates and for which program profiles (the report's documentation recommendations section is the draft), (b) whether the per-cell RSS rule (ratio <= 1.1 or delta <= 64 MiB) can be loosened for Large blocks, and (c) whether a separate medium-Large arena study is wanted. No implementation or default change is claimed or proposed.
   > - **Evidence:** `docs/perf/P358_G1_AUTO_USABLE_PREFIX.md` (with the generated block), `docs/perf/p358/p358_board.md` and `docs/perf/p358/p358_board.csv`, slot evidence `docs/perf/p358/` (three runs: raw records, machine.txt, digests, board script).

155. **[A] CI critical path after the Miri sharding — the full-run wall-clock did not shrink; check-matrix rows and aarch64 are the next lever.** (Filed 2026-11-17, revision 4 of `docs/plans/2026-11-15-workspace-restructure-plan.md`.)

   > **Current state**
   > - **Status:** OPEN — the TreeBorrows scenario change is verified in PR CI; a comparable full-run timing is still missing.
   > - **Current:** dispatch run `44980151837`: TreeBorrows job `137078737064` took 1905 s. At ~882 s, 10M basic blocks appeared in `Box::new -> carve_block_with_refill -> dealloc_small`. First COMPLETE was 1445.33 s after Running; grep echo followed 401.24 s later. Teardown spills after the marker; the remainder is unknown. UTC timestamps were added before Cargo, after `cargo | tee`, and after grep.
   > - **Current (PR #288):** after the TreeBorrows scenario change the longest seam job is `miri (fastbin, integrity nl7)`: 26 min 14 s (run `45010883065`, job `137172784045`) and 1580 s in dispatch run `44980151837`. Next in that run are `kani proofs` (16 min 17 s), `check-matrix (shard 3/3)` (10 min 47 s) and `miri (core, rest)` (9 min 11 s); the TreeBorrows job fell to 3 min 19 s. Item 156 records what the NL-7 job costs, what the code establishes and the rejected ladder edit.
   > - **Prospective assumption/estimate, not guaranteed or observed:** 256 B → 16 KiB Small class with unchanged oracles gives nominal 14,865 → 233 allocations if the first segment is the fresh primordial one. The three Miri jobs that run this scenario passed in PR #288 in 3 min 19 s, 4 min 2 s and 3 min 22 s, all green.
   > - **Verified in CI:** the scenario change is verified by PR CI (run `45010883065`, three green jobs); what is still missing is a comparable full run for the critical-path duration.
   > - **Next trigger:** measure a comparable full run in CI before any timing claim.
   > - **Evidence:** `docs/perf/CI_LONG_JOBS.md`; [dispatch run 44980151837](https://github.com/PHPCraftdream/sefer-alloc/actions/runs/44980151837); PR #260 (`19cbc5f8`), #261 (`cd316a3b`), and #262 (`dcccdcf3`). P2.5 row-sharded check-matrix and parallel aarch64 cells ran green in PR #283 CI `44940255958`; that is not a timing comparison; PR #288 CI `45010883065`.

156. **[A] Miri shard rebalance by measured target times — periodic, as data accumulates.** (Filed 2026-11-17, revision 4 of `docs/plans/2026-11-15-workspace-restructure-plan.md`.)

   > **Current state**
   > - **Status:** OPEN — periodic rebalance remains a separate, broader follow-up; the proposed NL7 split is rejected.
   > - **Current:** NL7 remains one target/job and the same libtest process (default parallel tests on one Miri interpreter host thread); run `44980151837`, job `137078736967`, reports aggregate `finished in 1494.92s`, not isolated test timings: the drop test printed `ok` at +286.41 s and the ladder at +1492.07 s. Estimate from the single-interpreter-thread model: 1209–1495 s (~20–25 min), with at most ~5 min saving for an extra job.
   > - **Current (PR #288):** NL7 remains one target/job in one libtest process, so its two tests share one Miri interpreter thread. The job took 26 min 14 s (run `45010883065`, job `137172784045`) and 1580 s in dispatch run `44980151837`; the test process reports `finished in 1485.42s` (1494.92 s in the dispatch run), with `large_buffers_dropped_by_another_thread` `ok` at +305 s and `single_thread_ladder_keeps_every_prefix` at +1483 s (+286.41 s and +1492.07 s in the dispatch run). These are positions inside one serialized process, not isolated test durations.
   > - **Established from the code:** in this job's feature set the Small/Large threshold is `SMALL_MAX` = 258 752 B, and the `cfg(miri)` ladder `[24, 100, 1000, 5000, 70_000, 300_000, 20_000, 120, 40]` over two rounds makes 8 transitions per round — four Small→Small grows, one Small→Large grow, one Large→Small shrink and two Small→Small shrinks — over about 2 592 604 bytes of the test's own fill/verify work across both tests.
   > - **Refuted:** that this time is proportional to those bytes. Inside one process the ladder:drop time ratio is 4.86 while the byte ratio is 1.16, so a large part of the cost is not fill/verify work; the logs do not split it between the byte loops and allocator work.
   > - **Rejected:** shortening the miri ladder's top rung to the shortest Large request (258 753 B). It removes at most 12.7 % of the byte volume — at most about 3 minutes of the 26 — and hard-codes `SMALL_MAX` into the test, so a class-table change would silently stop the ladder from crossing the threshold, which 300 000 absorbs with margin. The test file is unchanged.
   > - **Next trigger:** find the dominating non-byte component before touching the scenarios: the candidates are the 20 allocation/realloc/free operations of the two rounds, including the two Small→Large and two Large→Small transitions, and separating them needs a CI experiment with variants (round count, presence of the large steps). That is a separate task and only matters if NL-7 becomes the critical path again.
   > - **Evidence:** PR #262 (`dcccdcf3`); `scripts/verify-miri-sharding.mjs`; `.github/workflows`; CI run `44980151837`, job `137078736967`; PR #288 run `45010883065`, job `137172784045`.

157. **[A] P0.2 test-merge pilot verdict NO-GO (2026-11-17).** (Filed 2026-11-17; criterion fixed in `docs/perf/P0_2_TEST_MERGE_PILOT.md` BEFORE measurements.)

   > **Current state**
   > - **Status:** OPEN as a tracked follow-up; the pilot itself is decided NO-GO — P0.3/P0.4 stay CLOSED (plan §P0 Status lines, 2026-11-17).
   > - **Current-number-or-verdict:** FINAL VERDICT NO-GO. (a) PASS for the pilot itself (32/32 moved stems OK, binary count 32 → 1, saved 31); the absolute-inventory FAIL on current main (1515 → 1510, 5 lost, 1 added) is attributed by commit to unrelated post-pilot commits (`55658271`, `d6f129d0`, `58cadda2`). (b) DOES NOT HOLD on two grounds: thread-sanitizer median (whole-job) 96 s → 122 s = +27.08 % (n=5/n=3), and all four miri families `insufficient-runs` (n_after = 1 < 3). (c) PASS with one historical gap: the pilot omitted the README path rename, but P2.3 (`429d764b`) corrected both references to the existing `tests/regression_merged/regression_magazine_oracles.rs` (correctness item 284 CLOSED). This does not change the pilot verdict.
   > - **Next trigger:** (1) ≥ 2 more scheduled main runs on the sharded CI workflow to make the miri families decidable (items 155/156 track sharding health); (2) a GO attempt requires folding the tsan second `&&`-chained cargo invocation back into one command, or an owner-made FIRST revision of the criterion (no growth in ANY affected job).
   > - **Evidence:** `docs/perf/P0_2_TEST_MERGE_PILOT.md` § Verdict (2026-11-17) and § Measurements; dumps `docs/perf/p0_2_ci_runs/{before,after}/`; summary CSV `docs/perf/P0_2_TEST_MERGE_PILOT_summary.csv` (`scripts/ci-job-durations.mjs`); `docs/CORRECTNESS_OPEN_ITEMS.md` item 284.

152. **[L] G1-GR1 — cheaper discovery miss (lower directory threshold): NULL, below the magnitude rule.** (Filed 2026-11-02, `docs/perf/gr1/`.)

   > **Current state**
   > - **Status:** CLOSED as NULL (measured, not shipped); the summary-word variant of RP-2 (c) is not worth its invariant cost.
   > - **Current:** `grow64` на `main` @ `f4b45b1e` (Linux, callgrind, масштаб 0.1): промах дискавери `find_segment_with_free_impl` — 70 612 789 из 626 783 979 Ir (11.3 %) на 104 858 вызовов, то есть 673 Ir на промах: ниже `DIRECTORY_MATERIALIZE_THRESHOLD = 32` сегментов директории нет и каждый промах — линейный обход всех сегментов (≈28 итераций). Свип порога 32 / 16 / 8 / 4 (программный итог Ir, 6 сценариев): `grow64` 1.000 / 0.975 / 0.978 / 0.985, `grow1k` 1.000 / 0.978 / 0.980 / 0.987, `growmix` 1.000 / 0.982 / 0.983 / 0.986, `regrow`, `phase`, `wild` в пределах ±0.9 %. Парный ABBA по времени (15 повторов, масштаб 0.2, медиана отношений к порогу 32): порог 16 — `grow64` 0.931 (диапазон 0.70–1.28, меньше 1 в 10 из 15), `grow1k` 0.970 (0.62–1.64, 9 из 15), `growmix` 0.974 (0.82–1.17, 9 из 15); порог 8 — 0.957 / 0.989 / 0.990 (8, 9, 10 из 15). Диапазоны повторов шире эффекта, знаковая проверка не значима (9–10 из 15).
   > - **Next trigger:** возвращаться только вместе с решением владельца по Retain/RP-2(b) (там же снимается основной остаток дискавери) либо если появится форма с 16–31 сегментами, где время подтверждает выигрыш выше шума. Верхняя граница E2 (RP-2, 0.887–0.918 Ir) недостижима безопасно: после директории остаётся цикл по 64 словам класса (≈171 Ir на промах), summary-слово дало бы ещё ≈ 2.9 % Ir.
   > - **Evidence:** `docs/perf/gr1/ir.csv` (Ir по порогам и сценариям), `ab.jsonl` (сырые парные прогоны), `ident.txt` (sha256 бинарников), `grow64_incl.txt` (inclusive-профиль), `gr1_thr.sh`, `ab.sh`.

151. **[A] G1-D16R — bulk 16 B / 64 B burst (alloc 1024, free 1024): last two cells behind mimalloc; residual is the cost of per-block liveness tags.** (Filed 2026-11-02, `docs/perf/d16e/`.)

   > **Current state**
   > - **Status:** measured and decomposed on `main` @ `f4b45b1e`; no safe cheap lever left — closed as a structural residual unless the owner accepts a safety trade (see Next trigger).
   > - **Current:** парный `bench:table` (Windows, 3 процесса × 200 раундов, медианы минимумов): пачка 16 Б sefer 5.6 против mi 4.5 нс/пара (1.24× медленнее), 64 Б 7.8 против 6.0 (1.30×, разброс процессов sefer 6.0–7.8), 256 Б и 1024 Б быстрее в 1.35× и 1.82×; churn без записи и с записью — быстрее во всех 8 ячейках (1.07–3.50×). Linux, `b4_pmu_probe bulk 1024 × 16 Б`, 400 проходов: callgrind sefer 51 864 663 Ir против mi 38 484 110 (1.35×; 63.3 против 47.0 Ir на операцию вместе с обвязкой пробы); `perf stat` (4000 проходов) инструкции 512 527 652 против 380 087 286 (1.35×), циклы 111 818 428 против 93 235 316 (1.20×), IPC 4.58 против 4.08, ns/операция 2.937 против 2.487 (1.18×). Путь free (`dealloc_fast.rs`) ≈ 11 проверок по 1–2 Ir на каждую (строки 34–90), путь alloc — `hot.rs` 3.97 М Ir на 409 600 alloc; на разрыв в 13.38 М Ir приходится: запись и проверка тега живости (`live_tag.rs` 2.25 М + `state_byte.rs` 1.27 М в alloc, чтение state-байта 0.90 М + `live_tag.rs` 0.42 М в free = 4.84 М, около 36 % разрыва; оценка по строчной атрибуции callgrind). Остальное размазано по TLS-доступам и промежуточным вызовам; `ld_blocks_partial.address_alias` 756 322 против 673 049 (гипотеза 4K-алиасинга DZ-1 не подтверждена).
   > - **Next trigger:** тег живости — это проверка двойного free и чужого указателя; убрать или ослабить его — потеря безопасности, под мандат «без потери безопасности» не подходит; вернуться к вопросу, только если владелец решит делать опциональный режим без тега (измерить потолок ≈ −4.8 М Ir из 51.9 М, то есть ≈ 9 % Ir) либо появится новое сокращение пути alloc/free без потери проверок. DZ-1 (4K-алиасинг) закрыть как не подтверждённый, TR-1 свести к этой карточке.
   > - **NL-0 (2026-11-03, `bench`, `docs/perf/NL0_LIVENESS_CEILING.md`):** решение владельца — проверка живости нужна только для unsafe-кода и по умолчанию выключается (опция; в README/rustdoc явно). Аудит: на release-путях байт состояния читается только для отказа (free-полосы, guard, flush, reclaim дубликата sidecar); решений аллокатора для валидной программы он не определяет. Потолок (Linux, `b4_pmu_probe bulk`, 5 прогонов, медиана): A (без сравнения на free) Ir −2.60 % / время −1.4…−3.8 %; B (A + без записей state на горячих полосах) Ir −9.26 % / время −7.9 % (16 Б), −9.9 % (64 Б). Это потолок, не дизайн: прототип оставляет записи на холодных путях. Дальше: NL-0 часть 2 (носитель опции, набор снимаемых чтений/записей), NL-3 (loom/kani/miri/TSan/ASan/стресс/фаззинг ДО смены умолчания), NL-1.
   > - **NL-0 часть 2 (2026-11-03, `bench`, `docs/perf/NL0C_LIVENESS_CHECKS_CEILING.md`):** прототип C = B + без проверки границы `g >= bump` в free-полосах + без guard-ов flush + без отказа FREE/MAG в reclaim. Потолок Ir: bulk 16/64 Б −13.64 % (B −9.26 %), larson/mstress T=1/T=4 −6.0…−9.3 % (B −4.2…−6.3 %); время: bulk −8.5 % (16 Б), −10.8 % (64 Б), mstress T=1 −7.6 %; T=4 по времени шум (разброс базы 161–211 Mops), вывод по времени не делается. Важная находка: B при T=4 — настоящая просадка (larson 69–80 против 112–124 Mops, mstress 126–132 против 161–211, разброс узкий): записи state сняты, читатели остались, потеря наблюдается напрямую: тест NL-3 в release-ряде на B — 0.0 % переиспользованных адресов (0 из 1 835 008 для 16 Б) и рост на 8 сегментов, на неизменённом дереве 99.998 %; в debug B ловится refinement debug_assert полосы free. Конкретная строка (отказ reclaim по устаревшему MAG) остаётся гипотезой. Ограничение дизайна: записи и ВСЕ читатели state byte снимаются одним набором под флагом (включая цепочку `small_free_guard`); частичное снятие молча течёт — первый мутант для NL-3. C — потолок, не дизайн. Дальше: NL-1 (флаг, state byte одним набором), NL-4…NL-8 (каждая проверка отдельной ячейкой, порог ≥ 2 % Ir или ≥ 1.5 % времени).
   > - **NL-3 слой «случайный safe-churn» (2026-11-03, `test`, `tests/nl3_safe_xthread_churn_integrity.rs`):** только safe-код (`Vec<u8>` между 4 потоками по каналам, рост на месте, drop любым потоком), три seed-а; оракулы: паттерн по всему буферу, created == retired, рост сегментов после прогрева ≤ 8. Мутант A+B (draft PR #184, закрыт без мерджа): рост сегментов 48–52 против ≤ 8 на всех трёх seed-ах в ряду hardened tier, паттерн цел и буферы не потеряны — потеря чужих free видна только как рост сегментов; debug-ряды падают раньше на debug_assert AS-1. Release-шаг `test-xthread` был одной командой и останавливался на первом упавшем оракуле (на мутанте до churn-теста не дошёл) — разложен на три независимых шага. Осталось по NL-3: теневой debug-state, loom reclaim/teardown, kani, miri, TSan/ASan стресс, cargo-fuzz.
   > - **NL-1 (2026-11-03, `perf(opt-in)`, PR #188 смержен; `docs/perf/NL1_MISUSE_CHECKS_OFF.md`, `scripts/nl1_report.mjs`):** фича `misuse-checks` (входит в `production` и `hardened`; умолчание не менялось) снимает запись и чтение state byte одним набором в release-сборке. Замер на реальном bundle (main 6ff20803, одно дерево, ветка off = строка `production` без `misuse-checks`; Linux/WSL, ABBA, 10 образцов на ячейку): Ir -10.03 % (bulk, оба размера), -4.94 % / -4.91 % (larson T=1/T=4), -6.74 % / -5.74 % (mstress T=1/T=4); время: bulk 16 Б -10.40 %, 64 Б -7.28 %, larson T=1 -5.80 %, mstress T=1 -6.36 % (T=4 по времени без вывода: диапазоны образцов пересекаются). Три nl3-оракула и switch-тест в release на bundle без `misuse-checks` зелёные на CI. Дальше: NL-3 (loom #190, fuzz-цель #189 смержена, мутанты), затем ячейки NL-4…NL-8 (граница на free и т. д.) и NL-9.
   > - **NL-3 loom и теневой debug-state (2026-11-04, `test`, PR #190 смержен, PR #195):** loom-модели reclaim/teardown (`tests/loom_nl3_remote_reclaim.rs`, `tests/loom_nl3_owner_teardown.rs`) отвергают оба мутанта `bitmap_cut` (`bits = 0` и `bits |= 0`, draft PR #193/#194, закрыты): `prepublished_same_word_pair_preserves_both_outstanding_credits` красный у обоих, `teardown_credit_survives_cut_then_cross_thread_owner_drains_and_reuses_taken_block` красный у `|= 0`; обычные test-джобы на мутантах зацикливаются (вывод: отсечение bitmap держит всё остальное). Теневой debug-state (NL-3b): сборка без `misuse-checks` с debug assertions сохраняет байт, а пять byte-based отказов (small_free_guard, AllocCore dealloc_small, guard 2 flush, reclaim FREE и MAG) вызывают `StateByte::shadow_reject` и прерывают процесс — safe-код туда не попадает. Первый прогон CI нашёл 29 тестов с намеренным нарушением контракта в 14 файлах (теперь за `misuse-checks`, работают в рядах production/hardened) и один случайный двойной free в `regression_magazine_scan_bounds` (исправлен). Осталось по NL-3: UB-мутант для miri (#2519), реальный прогон fuzz-цели и её мутанты (#2521).
   > - **NL-3 miri-мутант и fuzz-цель в деле (2026-11-04, `test`/`ci`, PR #196 закрыт, PR #197 смержен, workflow `fuzz-target.yml`):** мутант «запись в блок после терминальной публикации» (`publish_foreign`) ловится в `miri (fastbin)` тестом `tests/nl3_safe_xthread_churn_integrity.rs`: `Undefined Behavior: Data race detected between non-atomic write on thread unnamed-2 and unnamed-4`. Fuzz-цель `safe_global_alloc_ops` (10 мин на main, 1 566 929 запусков, без падений) и три её мутанта (по 5 мин на своих ветках, dispatch `fuzz-target.yml`): `pattern_xor` — `assertion left == right failed: id 1 byte 0`; `skip_local_retirement` — `missing or duplicate retirement`; `realloc_copy_zero` — падение на проверке паттерна (`safe_global_alloc_ops.rs:27`). Слои NL-3 закрыты: оракулы, miri/TSan, loom, shadow debug-state, fuzz; kani не расширялся (решение: низкая ценность за ~20 мин CI на мутант). Дальше: ячейки NL-4…NL-8, затем NL-9.
   > - **NL-4…NL-8 (2026-11-04, `perf(opt-in)`, PR #199 смержен (NL-4), пакет NL-5/6/7/8 в PR; `docs/perf/NL46_REMAINING_GUARDS_OFF.md`):** границы free-полос, payload-start и bump в `small_free_guard`/`dealloc_small` (NL-4, замер отдельно: Ir −4.83 % bulk 16 Б, −2.26 % larson T=1, −3.12 % mstress T=1), span-guard flush (NL-5), геометрия записи reclaim (NL-6), `large_payload_mismatch`, `safe_payload_read_span` и interior-отказ Large free (NL-7) компилируются только с `misuse-checks` или debug assertions; сборка без фичи в debug прерывает процесс через `StateByte::shadow_reject`. По решению владельца NL-5…NL-8 не мерились по шагам (снятие проверки не может добавить инструкций): один итоговый замер в NL-9. Аудит NL-8: остальные `fatal` — переходы протокола жизненного цикла (CAS-заявка кредита Large/Small, release/cache-переходы, таблицы маршрутов), а не проверки контракта; `hardened`-ветки (layout-guard, `free_list_corrupted`) остаются под `hardened`, который включает `misuse-checks`; `debug_assert` в `pop_free`/refill не входят в release. Единственный найденный кандидат — производительская проверка класса в `SidecarBitmap::publish` (`classes.encoded(granule) == 0`, одна Acquire-загрузка карты классов на каждый чужой free; её держит ghost-правило `sidecar/publish-requires-issue` и loom-мутант `publish-unissued`): вынесен в NL-11 (потолок Ir/времени на MT, loom-ряды с фичей, перенацеливание правила), в этот пакет не входит. Новый оракул safe-кода: `tests/nl7_safe_large_realloc_integrity.rs` (рост/сжатие через все полосы размера, drop больших буферов другим потоком; release-ряды production и production без `misuse-checks`, miri, TSan). Дальше: NL-9 (смена умолчания, газирование тестов отказов, итоговый замер, реверификация evidence).
   > - **NL-9 (2026-11-04, `perf(runtime)`, PR #201; `docs/perf/NL9_DEFAULT_FLIP.md`, `scripts/nl9_report.mjs`, `docs/perf/nl9/`):** `production` больше не включает `misuse-checks`; `hardened` и явная фича его включают, debug-сборка держит проверки и прерывает процесс на срабатывании. Одно дерево (коммит `4dbe7f6e`), две сборки: Ir bulk 16/64 Б −14.39 %, larson T=1/T=4 −7.12 % / −6.83 %, mstress T=1/T=4 −9.67 % / −8.85 %; время bulk −11.86 % / −11.55 % (10 образцов на ячейку, ABBA), MT-ячейки по времени и RSS без вывода (диапазоны пересекаются). iai (106 бенчей, `docs/perf/NL9_IAI_summary.csv`, раздел NL-9 в `IAI_BASELINE.md`): Ir ниже в 72, равен в 33, выше в одном: `r19_prf01_joined_producer_same_word` +2.27 % (+3.0 Ir на чужой free, воспроизводится отдельным probe; причина — распределение регистров в цикле вызывающего: три spill-а вместо одного вокруг вызова, листинг в `docs/perf/nl9/raw/xfree_producer.{on,off}.s`; NL-12 закрыта без правки кода). Макрос `misuse_checks!` (NL-10) не делается: ghost-lint не читает тела макросов. Производительская проверка класса в `SidecarBitmap::publish` вынесена в NL-11 (ниже). Гейт `ghost-zero-cost` пропускает правку строки `production` в `Cargo.toml` при заявленном `perf(runtime)` (`scripts/ghost_diff.mjs`, 8 self-test кейсов).
   > - **NL-11 (2026-11-05, `perf(runtime)`, PR g1-nl11; `docs/perf/NL11_PUBLISH_CLASS_CHECK.md`, `scripts/nl11_report.mjs`, `docs/perf/nl11/`):** проверка `classes.encoded(granule) == 0` в `SidecarBitmap::publish` (отказ чужого free по никогда не выданной гранулe) компилируется только с `misuse-checks` или debug assertions. Потолок на дереве `827fd521` (production без `misuse-checks`, патч `nl11.patch`): окно из 4096 чужих free −8.49 % Ir (−9.0 Ir на free); larson T=2/T=4 −0.24 % / −0.11 %, mstress T=2/T=4 −0.18 % / −1.09 % Ir; по времени без вывода (дельта Ir ниже 0.5 % или диапазоны пересекаются). Снятие потребовало: зеркало `state_byte` в 10 тестах, включающих `remote_bitmap` (`#[path]`), gating `assert!(!publish)` в `loom_sidecar_bitmap_actual` и файлов `r12_01`/`r6_u21` по `misuse-checks`, шаг loom с `misuse-checks`, обновлённый мутант `publish-unissued` (checker с `misuse-checks`) в `ghost-rules.json`, строку `test-production-misuse-checks` с `alloc-stats`, реверификацию R0-21/R0-22.
   > - **J2 (2026-11-05, `bench`, `docs/perf/J2_PAIRED_TABLE_POST_NL11.md`, `scripts/j2_report.mjs`, `docs/perf/j2/`):** парная таблица на main `e57266fe` (3 процесса x 200 раундов, `production`): mimalloc впереди в 0 из 12 ячеек; самый узкий отрыв — bulk 16 Б 4.3 против 4.5 нс/пару (1.03x), остальные 1.29x…4.61x. Единственная ячейка проигрыша во всех текущих таблицах — диагностика `Churn + teardown` 1024 Б (46.4 против 23.0 и 22.4 нс/пару в двух criterion-прогонах, 2.02x и 2.07x медленнее). Это цена политики освобождения (1024 Б: 713 и 655 decommit/release за прогон, 0 на 16/64 Б), а не дефект: вопрос Retain (карточка 146, OWN-1 / RET-1, `CF1_POOL_SEGMENTS.md`).
   > - **J4 (2026-11-05, `bench`, `docs/perf/J4_MT_PAIRED_TABLE.md`, `scripts/j4_report.mjs`, `docs/perf/j4/`):** парная MT-таблица Sefer против mimalloc на main `c75c0e52` (`production`, larson/mstress, T = 1/2/4/8, один бинарник с обоими аллокаторами, порядок ABBA, 10 выборок на ячейку): mimalloc впереди в 0 из 8 ячеек, Sefer впереди с непересекающимися диапазонами в 5 из 8 (1.16x…1.52x), 3 ничьи (larson T=1, mstress T=1, mstress T=4). Условие возврата PN-1 (MT-проигрыш) не наступило; G2 по MT-ячейкам выполнено, оставшиеся ничьи — шум одного хоста.
   > - **J5 (2026-11-05, `bench`, `docs/perf/J5_WINDOWS_JUDGE_MAP.md`, `scripts/j5_report.mjs`, `docs/perf/j5/`):** карта судьи WG-1 (Windows, 12 блоков x 3 повтора) на main `875ddcd6`, `production`. **Поправка к J2/J4: «0 проигрышей» верно только для ячеек bulk/churn/MT; на семи сценариях судьи mimalloc впереди в 6 из 7 по целому интервалу:** wild 1.315, large 1.292, regrow 1.226, grow64 1.155, growmix 1.155, phase 1.046; grow1k 1.045 — ничья (0.975–1.119). Относительно WG-1 (main `338875ab`): grow64 1.212 → 1.155, regrow 1.352 → 1.226, growmix 1.328 → 1.155, wild 1.405 → 1.315, phase 1.141 → 1.046, large 1.223 → 1.292 (интервалы пересекаются). Критерий G1 по этим сценариям не выполнен; атрибуции на записи: wild/phase — free малых блоков в куче со многими живыми сегментами (`WILD1_GAP_DECOMPOSITION.md`), growmix — промахи по метаданным сегмента (GM-1), regrow — отдача опустошённых сегментов (`RET1_RETAIN_PROCESS_LEVEL.md`).
   > - **J6 (2026-11-05, `bench`, `docs/perf/J6_LINUX_JUDGE_MAP.md`, `scripts/j6_report.mjs`, `docs/perf/j6/`):** тот же судья WG-1 на Linux (WSL2, main `875ddcd6`, `production`, 12 блоков x 3). Проигрыш Sefer **шире, чем на Windows, в сценариях роста:** growmix 1.407, grow64 1.326, grow1k 1.320 (на Windows — ничья), regrow 1.316, phase 1.122, wild 1.113; `large` — Sefer впереди (0.105): на Linux проигрыш `large` из J5 (1.292) не воспроизводится, он специфичен для Windows. Общие для обеих платформ: grow64, regrow, growmix, wild, phase — их атрибуция (perf, callgrind) ведётся на Linux (J7).
   > - **J7 (2026-11-05, `bench`, `docs/perf/J7_GAP_SPLIT.md`, `scripts/j7_report.mjs`, `docs/perf/j7/`):** разрыв сценариев роста на Linux разложен. Время: grow64 +5.4 нс/оп = +115 мс user + 75 мс kernel (Sefer делает на 35 тыс. page fault больше и возвращает ОС ~0.9 ГиБ, которые mimalloc ещё держит — политика Retain); grow1k, regrow, growmix — kernel-разрыв не меньше user-разрыва. Инструкции (callgrind, масштаб 0.25, целый процесс): grow64 167 против 112 Ir/оп (+49 %), growmix 326 против 250 (+30 %), regrow 229 против 224 (+2 %: разрыв regrow — не инструкции). Строки: `find_segment_with_free_impl` вызывается раз на refill магазина (16 блоков) и стоит ~605 Ir на вызов; при материализованном каталоге (≥32 сегментов) ~350 из них — обход всех 64 слов каталога класса, почти нулевых в фазе роста (`scan.rs` ~526–533, `os::read_directory_class_words`). Следующий шаг J8: пропуск нулевых слов блоками (те же биты, тот порядок), потолок Ir на grow64/growmix/regrow, парный тест J6-таблицы до/после.
   > - **J8 (2026-11-05, `perf(runtime)`, GO по правилу prereg; `docs/perf/J8_DIRECTORY_ZERO_WORD_SKIP.md`, `scripts/j8_report.mjs`, `docs/perf/j8/`):** обход 64 слов каталога класса в `scan_directory_candidates` идёт блоками по 8 слов, нулевой блок пропускается одним OR (те же биты, порядок, счётчики). Путь подтверждён: discovery-функция grow64 при масштабе 0.5 605.1 → 354.4 Ir на вызов (−250.7, требовалось ≥200). Ir целого процесса: grow64 −3.31 %, grow1k −2.96 %, growmix −1.87 %, regrow −0.60 %, wild/phase/bulk ±0.05 %. Заявки по времени нет: интервалы парной кампании (12 блоков x 3) содержат 1 (grow64 1.021 [0.937–1.112]). Остаток разрыва роста — kernel/Retain и `try_carve_batch`/`flush_class_internal`.
   > - **J9 (2026-11-05, `bench`; `docs/perf/J9_POST_J8_JUDGE_MAP.md`, `scripts/j9_report.mjs`, `docs/perf/j9/`):** судья WG-1 на main `9c5f5494` (после J8), 7 сценариев x 12 блоков x 3 повтора, Windows и Linux/WSL2. Windows: mimalloc впереди в 5 из 7 (grow64 1.137, regrow 1.276, growmix 1.220, wild 1.280, large 1.253), ничьи grow1k и phase. Linux: mimalloc впереди в 6 из 7 (grow64 1.244, grow1k 1.329, regrow 1.326, growmix 1.410, wild 1.089, phase 1.107), Sefer впереди только в large (0.099, Windows-only проигрыш J5 там не воспроизводится). Против J5/J6 (875ddcd6) отношение Sefer/mimalloc не опустилось ни в одной из 14 ячеек (весь интервал ниже 1): J8 в пределах шума по времени, как и заявлено в J8; одна ячейка выше (Windows growmix 1.056 [1.003–1.112], одна из 14, ожидаемый ложный сигнал ~0.7). Контроль: арм mimalloc в J9 медленнее, чем в J5/J6, на 8–20 % в 10 из 14 ячеек (интервал выше 1; машина дрейфует между кампаниями), поэтому сравнение абсолютных ns/op между J5/J6 и J9 не используется, только отношение внутри прогона. Вывод для G1: разрыв роста остаётся (Linux 1.09–1.41, Windows 1.14–1.28), следующий рычаг — kernel/Retain (решение владельца, карточка 146) и `try_carve_batch`/`flush_class_internal`.
   > - **J10 (2026-11-05, `bench`, NULL: прототипа нет; `docs/perf/J10_GROWMIX_FREE_SIDE_CEILING.md`, `scripts/j10_report.mjs`, `docs/perf/j10/`):** сторона free/refill growmix разложена построчно (callgrind, main `fefcf970`). Поиск сегмента в таблице (`segment_table/hash.rs`, `segment_table_impl.rs`) — 27.6 Ir/op из 75.9 разрыва по Ir (36.4 %; 13.8 в `lane_miss`, 13.8 в `flush_class_internal`). Реалистичный рычаг — выход полосы по хеш-пробе (как WILD-2 для `own_cache`): потолок 13.3 Ir/op (4.1 % Ir Sefer, 17.6 % разрыва по Ir, около 5.6 % разрыва по CPU при допущении «user пропорционален Ir»), по времени не читается. Разрыв по CPU growmix на 68 % — ядро (85 из 125 мс, 37 349 лишних страничных ошибок). Вывод: Ir-рычаги не закрывают рост; решающий шаг — политика возврата памяти (Retain, решение владельца, карточка 146). Кандидат «выход по хеш-пробе» записан, не реализован.
   > - **J14 (2026-11-05, `bench`; кампания 2 по поправке 2: по букве NO-GO «benefit gate not met» из-за одной нечитаемой ячейки, по эффекту — прохождение с большим запасом; `docs/perf/J14_ADAPTIVE_LARGE_CACHE_PREREG.md` (раздел 7), `docs/perf/J14_ADAPTIVE_LARGE_CACHE.md` (кампания 1), `docs/perf/J14_ADAPTIVE_LARGE_CACHE_C2.md` (кампания 2), `scripts/j14_report.mjs`, `docs/perf/j14/`; код — opt-in фича `large-cache-adaptive`, PR #222):** кеш Large учится «привычке» (список выселенных спанов, гистограмма расстояний ошибок, запас = граница, покрывающая 90 %, не выше недавнего пика live; стартует как кеш `production`, тихие интервалы вдвое сжимают запас и отдают 3/4 избытка за шаг). Кампания 1 (NO-GO): бюджет 256 МиБ от `large-cache-extended` урезал кеш для 128 МиБ-спанов и не давал начаться обучению (x/base 1.88 на 16 x 128), запас не забывался (RSS 1188 МиБ). Кампания 2: тёплые раунды `many` 128 x 16 и 16 x 128 на скорости mimalloc на обеих платформах (Windows x/mi 1.17 и 1.05, Linux 0.96 и 0.96; x/base 0.014–0.038), холодный раунд и контроли без изменений, idle-RSS возвращается к полу headroom (244/275 МиБ при base 116/115); xt ≈ x. Единственный FAIL: Windows `many` 16 x 128 — A/A-интервал (0.949–1.000) не содержит 1 (правило «ячейка читаема»). Next: решение владельца — принять (эффект на порядки выше шума A/A) или один повтор ячейки по поправке 3; затем промоция/рантайм-политика и описание в README. **2026-11-25:** владелец принял ячейку; `large-cache-adaptive` переведён в `production` (задача #217, `docs/perf/P217_ADAPTIVE_PROMOTION.md`), README описывает новую политику.
   > - **J13 (2026-11-05, `bench`, historical whole-mapping record, superseded as current status by item154; formal RSS NO-GO and separate owner acceptance remain distinct; `docs/perf/J13_LARGE_BLOCK_THP_PREREG.md`, `docs/perf/J13_LARGE_BLOCK_THP.md`, `docs/perf/J13_LARGE_BLOCK_THP_C2.md`, `scripts/j13_report.mjs`, `docs/perf/j13/`; патч — тег `archive/g1-j13-thp`, `5a861a6f`):** кандидат: свежая Large-резервация от 8 МиБ получает `MADV_HUGEPAGE` (Linux, остальное без изменений). Причина двукратного холодного разрыва J11 подтверждена: страничные ошибки на 1 ГиБ 262 503 → 871, THP-память равна блоку, холодное время x/base 0.42–0.57 на всех ячейках от 16 МиБ (A/A в норме), относительно mimalloc (sefer/mi, холодное) 1.7–2.6 → 0.8–1.2. Кампания 1 по препрегу: NO-GO (T2: RSS `grow` +10/+16 МиБ при лимите +4; kill `edge`: 56 → 512 мкс). Поправка 1 (пределы по механизму: 2 МиБ RSS на частично тронутую hinted-резервацию, 2 мс на разреженное касание) написана после кампании 1, кампания 2 на новых данных: все выгодные ворота проходят, пять RSS-лимитов превышены на 2–142 КиБ (гранулярность медианы RSS) — по букве NO-GO. Стоимость: +2 МиБ RSS на hinted-блок (huge page с заголовком), разреженное касание блока до ~0.5 мс. Решение «включать ли по умолчанию» — за владельцем; код сохранён, не влит.
   > - **J11 (2026-11-05, `bench`; `docs/perf/J11_BIG_BLOCK_JUDGE_MAP.md`, `scripts/j11_report.mjs`, `docs/perf/j11/`, пример `examples/g1_big_judge.rs`):** большие блоки 1 МиБ–4 ГиБ (cycle, edge, grow, many; 15 ячеек x 12 блоков x 2 повтора, Windows и Linux/WSL2, main `ddc95e9a`). Windows: Sefer впереди по холодному времени в 13 из 15 ячеек (cycle 1 ГиБ 0.465, 4 ГиБ 0.513), mimalloc впереди в edge 4 ГиБ (1.550). Linux: mimalloc впереди в 10 из 15 (cycle 1 ГиБ 2.260, grow 1 ГиБ 1.828); у Sefer 262 503 страничных ошибки на 1 ГиБ против 847 у mimalloc — по одной на 4 КиБ, то есть крупные блоки не на THP (режим WSL2 `madvise`); причина не доказана, нужна проверка с подсказкой (кандидат J13). Повтор после free при рабочем наборе выше запаса large cache (`many` 128 x 16 МиБ): warm-отношение 47.6 (Windows) и 63.1 (Linux), Sefer отдаёт кучу ОС на free, mimalloc держит; end RSS 132 против 2054 МиБ. Единичный блок 4 ГиБ остаётся резидентным на момент выхода (4100 МиБ), угасание идёт от вызовов аллокатора, не от таймера. `grow` до 4 ГиБ у Sefer на Windows остановлен лимитом 7 ГиБ RSS, ячейка заменена на 2 ГиБ.
   > - **BT-POS и A0′ (2026-11-05, `bench`, NULL; `docs/perf/BT_POS_ABBA_POSITION_SHIFT.md`, `scripts/btpos_report.mjs`, `docs/perf/btpos/`):** две ABBA-серии кампании A0′ (прототип — тег `archive/g1-a0p`, `963071a2`, против `deea8691`) дали противоположные знаки (серия 1 −1.36 %, серия 2 +2.49 % по ns/пару Sefer, геометрическое среднее 12 ячеек) из-за позиции в порядке: неизменный mimalloc быстрее на средних позициях в обеих сериях (−1.91 % и −2.89 %). Оценка истинного эффекта по двум сериям +0.55 % по ns, +0.03 % по отношению Sefer/mimalloc внутри прогона — ниже порога 1.5 %: A0′ закрыта как NULL, кода нет. Предложенное правило для OWN-1: парное сравнение засчитывается только в обоих порядках (ABBA и BAAB) при одинаковом знаке и величине выше порога; одна серия — «позиционно смешано».
   > - **NL-2 (2026-11-05, `bench`, NULL; `docs/perf/NL2_LANE_BOUND_CEILING.md`, `scripts/nl2_report.mjs`, `docs/perf/nl2/`):** в сборке с `misuse-checks` охранник полосы `g >= bump >> 4` заменён константной границей `g >= FOOTPRINT` (без загрузки `bump`; отсев гранул за `bump` остаётся за нулевым state byte). Потолок на main `36f21c03`: Ir bulk 16/64 Б −1.74 %, larson T=1/T=4 −0.86 % / −0.37 %, mstress T=1/T=4 −1.16 % / −1.01 %; время bulk −0.46 % / −0.63 % (диапазоны пересекаются). Порог opt-in (≥ 2 % Ir или ≥ 1.5 % времени) не достигнут: NL-2 закрыта без правки кода, патч лежит в `docs/perf/nl2/patches/`.
   > - **Evidence:** `docs/perf/d16e/` (`cg.*.txt`, `incl.*.txt`, `stat.*.txt`, `top.*.txt`, `*.stdout`, `identity.txt` — sha256 бинарника `cc5cee7f…`), прогон `.rush`-скриптом `d16b.sh` на дереве `f4b45b1e` (команды: `valgrind --tool=callgrind … b4_pmu_probe bulk <sefer|mi> 1024 16 400`, `perf stat … bulk <…> 1024 16 4000`); парный `npm run bench:table:paired` на `f4b45b1e`.

150. **[A] G1-CF3 — transparent-huge-page threshold is a setting (`huge_page_after_segments`); default now 1 (P283).** (Filed 2026-11-02, `docs/perf/CF3_HUGE_PAGE_THRESHOLD.md`; default changed 4 → 1 2026-12-03, task p283.)

   > **Current state**
   > - **Status:** shipped: default 4 → 1 as `perf(runtime)` (task #283, 2026-12-03); исходная поставка — opt-in + свип + README «Transparent huge pages (Linux)». Траектория дефолта: 16 → 4 (2026-11-30, P238) → 1; это пересматривает выбор CF-3 и P238. Основание — полный цикл судьи RP2: порог 1 улучшает его против чистого контроля (первый прогон CI 47086453033 — во всех четырёх формах); в архивном замере на одной машине (`docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md` §4.2) полный цикл ниже в трёх из четырёх ячеек (0.82 / 0.94 / 0.84 от main при 4×64 / 16×64 / 16×1024, 64×64 без сдвига) при нейтральном росте (G1 CI 47087606531); фаза владельца этим порогом не улучшается (не выше 1.01 от main), её рычаг — пул (задача #282, влит PR 380).
   > - **Current:** `LargeCacheConfig::huge_page_after_segments(n)`: с n-го обычного малого сегмента процесса новый малый сегмент получает `MADV_HUGEPAGE`; дефолт **1** (был 16, затем 4); `0` — никогда; процесс-глобальная, побеждает первая конфигурация. Известные цены (G1-прогон 47087606531): `wild` 1.042× по времени против порога 4 и пик RSS 119 против 109 МиБ; до 2 МиБ лишнего RSS на легко тронутый hinted-сегмент. Исторический свип CF3 (n = 0/1/4/16/64/1024, Linux WSL2, дефолтный пул 4): minor page faults grow64 — 331 728 / 53 882 / 56 937 / 69 166 / 118 078, mimalloc 33 432. Сырые записи судьи RP2, редьюсер и числа — `docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md` и `docs/perf/p281/` (§4); записи G1-прогона 47087606531 в репозитории не заархивированы, его идентификатор — единственное доказательство цены `wild` и RSS.
   > - **Next trigger:** после слияния — контроль производственной таблицы бенчей (правило «production изменился»); возврат к 4 — только если `wild`-регрессия ~+4 % или lean-heap RSS +≤2 МиБ окажутся неприемлемыми в реальной нагрузке.
   > - **Evidence:** `docs/perf/CF3_HUGE_PAGE_THRESHOLD.md`, `docs/perf/CF3_HUGE_PAGE_THRESHOLD_summary.csv`, `docs/perf/CF3_HUGE_PAGE_THRESHOLD_mech_summary.csv`, `docs/perf/cf3/`, `scripts/cf3_report.mjs`, `tests/huge_page_after_config.rs`, `tests/huge_page_after_threshold.rs`, `tests/huge_page_after_never.rs`, `tests/th1_thp_hint_policy.rs`, `docs/perf/P238_G1_THP_THRESHOLD_LINUX.md`, `docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md`, `docs/perf/p281/`, CI-прогоны 47086453033 и 47087606531 (записи не заархивированы).

149. **[A] G1-CF1 — small-segment pool ("pocket") size: a retention knob; default 4 / 16 MiB unchanged.** (Filed 2026-11-02, `docs/perf/CF1_POOL_SEGMENTS.md`.)

   > **Current state**
   > - **Status:** measured, default unchanged (`bench` + README `docs(config)`); sizing rule и стоимость описаны в README, раздел «Tuning the small-segment pool».
   > - **Current:** судья `g1_wild_judge`, арм `sefer_pool` (сборочный параметр `WJ_POOL=N`, `pool_byte_cap` = N × 4 МиБ), N = 0/4/8/16/32/64/1024, 7 сценариев, Linux (9 повторов) и Windows (7 повторов), конфигурация подтверждена (`pool_res` = `pool_req`, `config_conflicts` = 0). Пул не обслуживает повторное использование внутри прогона: `seg_reserved` одинаков при любом размере в 6 сценариях из 7 (`phase`: −8 при 4, −13 при ≥ 8 из 1099), `seg_released` падает ровно на размер пула. Пик RSS не зависит от размера (6 из 7; `phase` +1–2 %); остаток RSS после прогона растёт ≈ 4 МиБ на сегмент (Windows grow64: 12 / 29 / 46 / 80 / 149 / 285 / 1172 МиБ; mimalloc 1031). Время Linux — шум раскладки бинарника (контрольная пара `sefer`/`p4` расходится до 2× по повторам), решают счётчики и число page faults. Время Windows: выигрыш только при пуле 1024 (к контролю `p4`: grow64 0.917 (0.84–1.00), grow1k 0.757 (0.70–0.84), regrow 0.794 (0.65–0.89)), размеры 8–64 внутри разброса контроля.
   > - **Next trigger:** решение владельца по удержке опустошённых сегментов (RET-1 / `Retain`, бюджет RSS, OWN-1) — пул 1024 это потолок той политики; судья формы «заполнить заново то, что освободили» (где пул > 4 может окупиться) — только если появится такая форма в реальной нагрузке.
   > - **Evidence:** `docs/perf/CF1_POOL_SEGMENTS.md`, `docs/perf/CF1_POOL_SEGMENTS_{linux,windows}_summary.csv`, `docs/perf/CF1_POOL_SEGMENTS_{linux,windows}_mech_summary.csv`, `docs/perf/cf1/`, `scripts/cf1_report.mjs`, `tests/pool_cap_read_back.rs`, `tests/small_segment_pool.rs`.

148. **[A] G1-DZ3 — route pin cache: non-sequential foreign free over 5+ segments missed every time; now direct-mapped (32 slots).** (Filed 2026-11-02, `docs/perf/DZ3_PIN_CACHE_DIRECT_MAPPED.md`.)

   > **Current state**
   > - **Status:** shipped as `perf(runtime)` (PR #161, CI зелёный); хвост m = 64 открыт.
   > - **Current:** кэш pin'ов маршрута чужого free был 4 слота с круговым вытеснением (PC-1: при m ≥ 5 сегментах циклический порядок — 0 попаданий, случайный 0.79 / 0.50 / 0.25). PC-2 (Linux): промах ≈ +440–460 Ir на free; время на free база / mimalloc 1.6–2.9× хуже при m = 5…64, последовательный порядок в 2.7–3.3× быстрее mimalloc. Изменение: 32 прямо-отображаемых слота (`(base / SEGMENT) & 31`), sweep мёртвых pin'ов с бюджетом 4 занятых слота за вызов; события ghost на тех же местах. Результат (дерево `f81db41b…`, 9 процессов): hit rate ≥ 0.99 при m ≤ 16 во всех порядках; ns на free база → изменение: m = 5 cyclic 74.0 → 29.4 (mi 40.6), m = 16 cyclic 83.5 → 30.8 (mi 48.6), m = 16 random 104.8 → 37.3 (mi 44.9); последовательный порядок 1.00–1.06 от базы, программные инструкции ±0.23 %. m = 64: не лечится (cyclic 89.4 → 101.8, random 169.9 → 163.7 нс; mi 43–58), шум ячейки 0.97–1.14. MT-контроль larson/mstress T=2,4: диапазоны перекрываются. Цена: потолок удержки мёртвых дескрипторов простаивающим потоком 1.16 → ≈9.3 МиБ (худший случай; одна константа `PIN_CACHE_SLOTS`, 16 слотов теряют m = 16 cyclic).
   > - **CF-2 (2026-11-02, `perf(runtime)`, значение по умолчанию не менялось):** число слотов стало настройкой — `LargeCacheConfig::route_pin_cache_slots(n)` (степень двойки, `4..=64`, процесс-глобальная, побеждает первая конфигурация; массив рассчитан на 64 слота, маска в TLS). Граница удержки теперь выбирается владельцем кода сборки (≈ 0.29 МиБ × слоты на простаивающий поток). Свип 4/8/16/32/64 (Linux): досягаемость кэша ≈ половина слотов (сегменты одного владельца лежат через 8 МиБ, индекс попадает только в чётные слоты); 64 слота обслуживают m = 32 (cyclic 33.2 нс против 100.4 у 32), меньше слотов, чем сегментов, — 2.6–3.0× хуже значения по умолчанию; по умолчанию остаётся 32. Путь попадания: ±1 Ir на free, время не отличимо. Первая версия (деление по модулю в sweep) была медленнее базы на 24–32 % в режиме промахов — исправлена, раздел E отчёта. Открыто: индекс, разводящий раскладку «через сегмент» (fold/хэш), удвоил бы досягаемость при тех же слотах за 1–3 инструкции на пути попадания — не оценивался; Windows не измерялся. `docs/perf/CF2_ROUTE_PIN_CACHE_SLOTS.md`, README «Foreign-free route pin cache».
   > - **Next trigger:** индекс с разведением раскладки «через сегмент» (оценить Ir/время/досягаемость на Linux и Windows); m ≥ 64 — другая структура (многоуровневый кэш / хэш по индексу сегмента из заголовка) только если такая форма встречается на практике.
   > - **Evidence:** `docs/perf/DZ3_PIN_CACHE_DIRECT_MAPPED.md`, `docs/perf/DZ3_PIN_CACHE_DIRECT_MAPPED_summary.csv`, `docs/perf/dz3/`, `scripts/dz3_report.mjs`, `tests/b4_r1_pin_cache.rs` (`foreign_free_cyclic_over_many_bases_hits`).

147. **[A] G1-RP2 — owner reclaim of a wave of foreign frees: the owner's second phase is 1.9–3.9× mimalloc and its longest call 11–58×.** (Filed 2026-11-02, `docs/perf/RP2_REMOTE_FREE_RECLAIM.md`.)

   > **Current state**
   > - **Status:** open (судья RP2 запущен на hosted Linux, P281; адаптивный пул в production — PR 380, P282; атрибуция фазы владельца — P284; Windows и RSS не измерялись).
   > - **Current:** P281 (2026-12-03, `bench`; `docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md`, `docs/perf/p281/`): чистый Sefer / mimalloc, Linux hosted, 9 повторов, парные отношения (больше 1 — Sefer медленнее). Базовый прогон 47123347965 (main, Xeon 8370C): волна 0.30–0.44, фаза владельца 1.54–4.66, полный цикл 1.14–1.78; самый долгий вызов фазы владельца в 28–108 раз дольше mimalloc и растёт с S (около 0.4–0.5 мс на сегмент); oracle подтвердил reclaim в 9 из 9 повторов каждой ячейки. Четыре варианта на одной машине, по два прохода (прогон 47135856760, Xeon 8573C): адаптивный пул (PR 378, голова `17947f2e`; влит как PR 380 после закрытия 378, `docs/perf/P282_ADAPTIVE_POOL_PRODUCTION_IAI_GATE.md`; замер на влитом коде не повторялся) снижает фазу владельца до 0.68–0.85 от main в трёх ячейках с оборотом сегментов (16×64, 64×64, 16×1024) и доводит её число страничных ошибок до уровня mimalloc (1860 против 1845, 7417 против 7385, 116 против 117); PR 377 убирает 2.76–2.88 тыс. ошибок заполнения на ячейку и снижает полный цикл, фазу владельца не меняет. После обоих PR фаза владельца 1.37 / 1.58 / 1.58 / 3.56 к mimalloc: остаток — CPU, не страничные ошибки. Сдвига самого долгого вызова ни от одного PR не утверждается. P284 (2026-12-03, `bench`; `docs/perf/P284_RP2_OWNER_PHASE_ATTRIBUTION.md`, `docs/perf/p284/`): в ячейках 64 B Sefer выполняет в фазе владельца 1.25–1.34× инструкций mimalloc (215.47 против 161.17 Ir на блок при 16×64), весь избыток — в refill (139.37 против 25.64 Ir на блок), горячий путь дешевле (74.00 против 133.94); время на инструкцию в 1.39–1.66× больше (64 B) и в 3.84× больше при 16×1024, где инструкций 0.61× от mimalloc, а времени 2.33×. THP не причина: с отключённым THP отношение к mimalloc остаётся 1.40–1.87. cache-sim с LL 32 МиБ (прогон 4): LL-промахов на блок у Sefer в 1.05 / 1.50 / 1.51 / 1.84× от mimalloc (4×64 / 16×64 / 16×1024 / 64×64); два дренажа Sefer дают `drain_segment_sidecar` 1.07 и 0.94 и `try_drain_freelist_batch` 0.96 и 0.91 промаха на блок (16×64 и 16×1024), как `mi_page_free_list_extend` у mimalloc (1.97 и 1.79), а разница — в цикле судьи: 1.25 промаха на блок Sefer против 0.25 (строки блоков после дренажа Sefer холодные; согласуется, не доказано). Сколько наносекунд стоят эти промахи, не установлено (на hosted runner нет счётчиков, симуляция считает промахи, а не простои).
   > - **Next trigger:** (b) через существующий пул — NO-GO по чтению кода (2026-12-03, #285; кода не менялось): пул хранит сегмент с регистрацией, committed pages, bump и per-class free-list, ссылки `next` лежат в самих блоках и записываются пер-блочным reclaim (`alloc_core_small_reclaim.rs`, запись free-list и state byte), поэтому пакетный сброс pending-битов и кредитов без этих записей теряет блоки, а сброс bump/free-list/class-кодов вместо них меняет контракт пула (virgin-состояние для нулевых выделений) и затрагивает правила P7, P8, P10 (`owner-drain/credit-retire-batch`), P11, P23 и loom-модели sidecar; замена `swap(0, AcqRel)` чтением с обнулением теряет публикацию (`tests/loom_sidecar_bitmap_actual.rs`). Позднюю валидную публикацию исключает не снимок сегмента, а нулевой `live_count` после погашения кредитов. Остаётся отдельный дизайн «reset-on-pool» для целиком свободного сегмента с доказательствами этих правил и учётом virgin-состояния — только если форма RP2 важна на практике; счётчики фазы владельца на машине со счётчиками, если такая появится; тот же судья на Windows. (d) порционное обслуживание — рычаг только для самого долгого вызова, отложен до решения о цели по нему.
   > - **Evidence:** `docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md`, `docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT_summary.csv`, `docs/perf/P282_ADAPTIVE_POOL_PRODUCTION_IAI_GATE.md`, `docs/perf/P284_RP2_OWNER_PHASE_ATTRIBUTION.md`, `docs/perf/P284_RP2_OWNER_PHASE_ATTRIBUTION_summary.csv`, `docs/perf/p284/`, `docs/perf/p281/`, `scripts/rp2_owner_phase_report.mjs`, `docs/perf/RP2_OWNER_PHASE_JUDGE_RUN.md`.
   > - **Status (2026-11-02, history):** open (измерено и разложено на Linux; правок нет; Windows и RSS не измерялись).
   > - **Current (2026-11-02, history):** форма «владелец выделяет S сегментов, 3 потока освобождают всё, join, владелец выделяет снова» (Linux, медианы 7 процессов). Фаза владельца sefer / mi: 16 сегм. × 64 Б 24.8 / 12.8 мс = 1.94, 64 × 64 Б 95.6 / 54.7 = 1.75, 16 × 1024 Б 7.9 / 2.0 = 3.95; самый долгий alloc 9.09 / 0.84 мс (16 × 64), 33.0 / 0.98 мс (64 × 64), 1.58 мс / 27 мкс (4 × 64). Сама волна free у sefer быстрее (2.8 / 7.9 мс); волна + фаза владельца 1.33 (16 × 64) и 2.29 (16 × 1024). callgrind фазы владельца: 264.6 против 124.5 Ir на блок = 2.13. Механизм по счётчикам (scratch-патч): один вызов `process_ingress` берёт все 16 уведомлённых слотов и дренирует каждый сегмент целиком; опустевшие: 4 в пул, 10 в ОС (кап 4); дальше 613 014 / 943 712 = 0.650 блоков владельца идут bump-carve из 10 заново зарезервированных сегментов, перед каждым refill — безрезультатный discovery (38 325 вызовов, 5 попаданий). Цена по функциям: дренаж 66.3 Ir на блок, промах discovery 546.9 Ir на вызов без дренажей, bump-carve 44.3 Ir на блок. Эксперименты (scratch): пул 8 — не помогает (1.085 по времени); не освобождать опустошённый дренажем сегмент (E1) — фаза 0.866 (16 × 64) и 0.671 (16 × 1024), пауза остаётся; пропуск discovery на 63 refill после промаха (E2, верхняя граница, небезопасно) — Ir фазы 0.918, время 0.931, Ir роста grow64 / grow1k 0.887 / 0.898.
   > - **Next trigger (2026-11-02, history):** решение владельца по удержке опустошённых сегментов (RET-1 / `Retain`, бюджет RSS) и по структурному варианту (b) «полностью свободный сегмент сбрасывается пакетно, а не по записям» (инварианты state-байт, BinTable, live_count, virgin/committed, cursor, пул; Loom + ghost-правило + `Invariant-Check:`), затем прототип под feature-флагом с оракулом активации и приёмкой по правилу величины на этой форме и на росте, larson, mstress, межпоточных ячейках. Дешёвая безопасная часть — summary-слово непустых слов directory вместо копии 512 Б на промах discovery (граница выигрыша — E2).
   > - **Evidence (2026-11-02, history):** `docs/perf/RP2_REMOTE_FREE_RECLAIM.md`, `docs/perf/RP2_REMOTE_FREE_RECLAIM_summary.csv`, `docs/perf/rp2/`, `scripts/rp2_report.mjs`.

146. **[A] G1-WJ1 — GiB-scale and wild seeded workloads (g1_wild_judge): growth and Large-span turnover behind mimalloc on Windows.** (Filed 2026-11-01, `docs/perf/G1_WJ1_WINDOWS_SPAN_RESERVE.md`.)

   > **Current state**
   > - **Status:** open. The Large-span part is resolved: J14 `large-cache-adaptive` is in `production` since task #217 (2026-11-25, owner decision, `docs/perf/P217_ADAPTIVE_PROMOTION.md`). The growth and scattered small-free part stays open.
   > - **Current:** P221 (2026-11-27, `bench`; `docs/perf/P221_SEGMENT_META_COLOR_NULL.md`, `docs/perf/p221/`): NULL — coloring the hot per-segment metadata of 4 MiB-aligned segments (64 line colors) changes no process-CPU cell on the real host (x/base intervals contain 1 in 24 of 24 cells; `growmix` user base/mi 1.465, x/mi 1.469). The P220 LL-miss excess is a conflict effect of the simulator geometry (96-way: Sefer DLmr 1.61 M → 0.41 M), not a measurable cost on the i7-11800H (hashed L3). Base/mi by CPU time is unchanged: `growmix` 1.216, `wild` 1.264, `regrow` 1.191 (kernel 1.449).
   > - **Next trigger:** a probe that changes the access pattern of the free side (per-segment header page touches — TLB reach — or fresh-block first writes), or hardware counters on another host; `regrow` kernel time is task #222.
   > - **Current (P220, history):** P220 (2026-11-26, `bench`; `docs/perf/P220_TEARDOWN_MISS_ATTRIBUTION.md`, `docs/perf/p220/`): by process CPU time (wall time under the 10 % cap is ~85 % throttle) base/mi is `growmix` 1.215 (user 1.378, kernel within noise), `wild` 1.273 (user 1.255), `regrow` 1.290 (kernel 1.453, user within noise). The allocator code itself is cheaper than mimalloc in the xperf profile; callgrind cache simulation of `growmix` gives Sefer 5.54x the LL read misses of mimalloc (1,613,864 / 291,185), concentrated in per-segment metadata reads on the free side (`flush_class_internal` 617 K, `find_segment_with_free_impl` 269 K, `lane_miss` 263 K) plus fresh-block first writes (557 K vs 237 K) and leaf promotion (254 K); mimalloc page metadata stays cached (`mi_free` ~2 K LL misses).
   > - **Next trigger (P220, history):** task #221 — a probe that spreads the hot per-segment metadata of 4 MiB-aligned segments across cache sets (aliasing hypothesis), judged by the cache simulation and by wild-judge CPU time; `regrow` separately needs the kernel side (segment release and re-touch).
   > - **Current (P218, history):** P218 (2026-11-26, `bench`, NULL; `docs/perf/P218_SCATTERED_FREE_NULL.md`, `docs/perf/p218/`) on main `d5e89119` (Windows, 12 blocks x min of 3, 10 % CPU cap, ratios only): resolving the memo miss with one table lookup (V1) and taking the flush segment from the address mask (V3) are both ties against base on `growmix` (1.034 / 1.001), `regrow` (0.946 / 0.966) and `wild` (1.072 / 1.156), every interval containing 1; base/mi 1.271 / 1.334 / 1.199. The oracle confirms both paths ran (V3 skipped the flush lookup for 1.45 M blocks in `growmix` with no time change), so the segment lookup is not where the teardown time goes.
   > - **Next trigger (P218, history):** a sampling profile of the `growmix`/`regrow` teardown, Sefer against mimalloc (owner consent required), to split the remaining cost between metadata cache/TLB misses over ~311 segments and other work; V1/V3 are not candidates any more.
   > - **Current (2026-11-25, history):** P217 on main `4e1f0b6e` (Windows, 12 blocks x min of 3, under a 10 % CPU cap — ratios only), sefer/mi: grow64 0.975, grow1k 1.031, phase 1.001 (parity), regrow 1.247, growmix 1.159, wild 1.250, large 1.401; with adaptive retention `large` x/mi 0.952 (0.803–1.128), x/base 0.655, `regrow`/`growmix`/`wild` unchanged. `WJ_PROF`: `growmix` 1040.8 of 1166.6 ms difference is the shuffled teardown free of small blocks (kernel +31.1 ms, so user-mode free work), `regrow` teardown +541.7 ms.
   > - **Next trigger (2026-11-25, history):** a lever for the scattered free of small blocks — each block of a 16-block magazine flush mostly sits in a different segment, so free and flush each pay a segment hash lookup; candidates: carry the segment root in the magazine entry so the flush skips the lookup, or bypass the magazine on a memo miss. Optionally an elevated sampling profile (owner consent). Acceptance: wild judge (`growmix`, `regrow`, `wild`) plus `bench:table` as a control.
   > - **Status (2026-11-01, history):** open (судья добавлен; первая правка — однократный reserve+commit выровненных спанов на Windows — влита как `perf(runtime)`).
   > - **Current (2026-11-01, history):** до правки sefer/mi по времени на Windows: grow64 1.82, grow1k 1.54, growmix 1.42, regrow 1.87, large 6.86, wild 1.84, phase 1.34; на Linux large и wild — выигрыш (0.11, 0.47). Причина large/wild: возврат ОС региона с отдельным `MEM_COMMIT` стоит ~270 мкс на 36 МиБ против ~4 мкс у региона из одного `RESERVE|COMMIT` (`examples/g1_vfree_probe.rs`). После правки: large 1.26, wild 1.21, phase 0.99, grow64 1.78, regrow 1.47, growmix 1.47. **TH-1 (Linux, `docs/perf/G1_TH1_LINUX_THP.md`):** причина проигрыша роста на Linux — страницы 4 КиБ (grow64: 166 K page faults против 17 K у mi); подсказка `MADV_HUGEPAGE` сегментам мелких блоков с 16-го резерва снижает время grow1k −38 %, grow64 −12…−14 %, regrow −21 %, growmix −4…−27 % (min), large/wild без изменений (подсказка не срабатывает), phase ±5 % при пиковом RSS 136 → 200 МиБ (mi 314); влито как `perf(runtime)`.
   > - **Next trigger (2026-11-01, history):** рост на Windows (THP нет; Linux после TH-1: grow64 1.34–1.42, grow1k 1.05–1.24, growmix 1.47–1.79, regrow 1.18–1.58 к mi) — синхронный возврат опустевших целиком тронутых сегментов (~0.7 мс; RSS sefer 30 МиБ против ~1 ГиБ у mi) и оборот магазина при защёлкнутом складе; отложенный возврат — решение владельца по политике RSS. large/wild — оборот 8 слотов кэша и регистрация маршрута на каждый кэшированный спан. Приём — дикий судья + bench:table как контроль.
   > - **WG-M0 (2026-11-01, `bench`):** потолок выигрыша от отказа от release в `free` (плечо `sefer_pool`: пул 1024 сегмента / 4 ГиБ, `seg_released` = 0 во всех запусках). Парная медиана sefer/mi → sefer_pool/mi (Windows, n = 12 пар): с AO-1 v2b grow64 1.285 → 1.034, grow1k 1.182 → 0.800, regrow 1.464 → 1.147; на базе grow64 1.833 → 1.590, grow1k 1.667 → 1.193, regrow 1.425 → 1.160; growmix не зависит от release (1.299 → 1.309 на базе, 1.294 → 1.256 с AO-1). Цена — RSS после полного free 1175 МиБ против 29 МиБ у sefer и 1031 МиБ у mi. Политика удержки (opt-in `Retain`) — решение владельца. `docs/perf/WG_M0_RELEASE_ATTRIBUTION.md`.
   > - **RET-1 замер A (2026-11-02, `bench`, `docs/perf/RET1_RETAIN_PROCESS_LEVEL.md`):** Windows, пул 4/16/64/1024, 9 повторов на сценарий, один процесс на запуск; время окна судьи и время процесса целиком (запуск–выход). Окно, пул 1024 к пулу 4 (медиана отношений по повторам): grow64 0.873, grow1k 0.779, regrow 0.840, growmix 1.005; процесс целиком: 0.946 / 0.966 / 0.969 / 0.982, диапазоны по повторам захватывают 1.0. От выигрыша окна на уровне процесса остаётся 42 % / 16 % / 19 % (grow64 / grow1k / regrow): остальное уходит в запуск и выход процесса с 1172 МиБ остаточной памяти. Вердикт: NULL для кода `Retain` (отложенный release не превращается в экономию); формула удержки пула задокументирована в README (PR #169).
   > - **WG-1 шаг 1 (2026-11-02, `bench`, `docs/perf/WG1_WINDOWS_MAP_AFTER_AO1.md`):** карта Windows sefer / mi на `main` @ `338875ab` после AO-1 и WILD-2 (12 блоков × минимум из 3): grow64 1.212 (1.186–1.239) против 1.730 до AO-1, grow1k 1.090 (1.039–1.144) против 1.490, regrow 1.352 (1.282–1.425), growmix 1.328 (1.253–1.408), wild 1.405 (1.337–1.477) против 1.520, phase 1.141, large 1.223; все ячейки выше 1.0. Крупнейшие остатки: wild, regrow, growmix.
   > - **WG-1 справедливая ось (2026-11-02, `bench`, `docs/perf/FAIRAXIS_WINDOWS.md`):** Windows, 7 сценариев, `sefer` и `mi` в одном бинарнике, два прогона (9 и 15 повторов), время окна судьи и время процесса целиком, user/kernel и page faults в конце. Прогон 2 (15 повторов), sefer / mi, окно → процесс: growmix 1.299 → 1.336, wild 1.501 → 1.433, regrow 1.247 → 1.156, grow64 1.274 → 1.129, grow1k 1.233 → 1.066, phase 1.113 → 1.108; диапазоны отношений по повторам широкие (в growmix 0.65–3.3). Разрыв growmix и wild остаётся на уровне процесса и лежит в user CPU (1.48 и 1.34 к mi), kernel и faults (+16–22 %) его не объясняют; рост и regrow сужаются из-за того, что mimalloc не возвращает память до выхода (остаток RSS 1031 против 29 МиБ). Гипотеза «объём памяти growmix» не подтверждена.
   > - **Модель полосы free / `own_cache` (2026-11-02, `bench`, `docs/perf/SEGMODEL_OWN_CACHE.md`):** счётная модель (memo → `own_cache` → hash-проба) на реальном потоке адресов судьи, Windows. `wild` (23 живых сегмента): hash-проба берёт 30.2 % free малых блоков при 16 слотах (WILD-2 в боевой сборке: 29 %), fold-индекс `k ^ (k>>4)` ничего не меняет (30.7 %; на Windows занято 13 из 16 слотов, предпосылка «чётные ключи» — это Unix), 32 слота дают 10.1 %, 64 — 6.5 %. `growmix` (311 сегментов): 94.7 % / 89.6 % / 79.7 % при 16 / 32 / 64 — кешем не достать. Вердикт: fold — NO-GO; размер — только по счёту, во времени не проверен и упирается в бюджет `HeapCore` (9208 из 9216 Б); кодового кандидата нет.
   > - **WG-LEAF (2026-11-01, `perf(runtime)`, PR #155 — влит как `c495edc9` по порядку этой карточки: судья — цель, `bench:table` — контроль без регресса; landing CI зелёный):** листья `ClassLeaves` выдаются из чанков по 16 (4 КиБ) вместо одного System-запроса на лист (64 вместо 1024 запросов и освобождений на полный сегмент). Судья Windows `leaf / base` (12 блоков, минимум из 3): grow1k 0.939 / 0.927 / 0.936 (основная кампания / первая версия в подтверждении / финальный коммит) — воспроизводится; grow64 0.971 / 0.960 / 0.985, regrow 0.967 / 0.966 / 0.980, growmix 1.005 / 0.965 / 0.967 — меньше и нестабильно; wild/phase/large нейтрально; Linux — без значимого эффекта. `bench:table` (контроль): новых проигрышей нет, наибольшая потеря +1.7 %, простое правило величины NO-GO (нейтрально). Находка ревью (шаг слота под loom) исправлена. `docs/perf/G1_LEAF_CHUNKS.md`.
   > - **LM-1 (2026-11-01, `bench`):** карта проигрышей на `main` @ `c495edc9` (после WG-LEAF, без AO-1). Судья Windows sefer/mi (12 блоков, минимум из 3): проигрыш во всех 7 сценариях — grow64 1.730, wild 1.520, grow1k 1.490, regrow 1.412, growmix 1.300, large 1.278, phase 1.143. `bench:table` (два набора): проигрыш в обоих только warm bulk 16 Б (1.250 / 1.260); churn+write 16 Б расходится (0.901 / 1.040). MT (6 запусков, медианы): larson T=1 1.098, mstress T=1 1.239, mstress T=4 1.138 — проигрыш; larson T=2/T=4 — выигрыш, mstress T=2 — паритет. Атрибуция `wild`/`phase`/`large` плечом `sefer_pool` НЕ удалась: `sefer_pool / sefer` ≈ 1 (интервалы включают 1), но оракул `seg_released` показывает, что плечо не убрало освобождения в этих сценариях (скорее всего Large-спаны; пул держит только пустые мелкие сегменты) — вывод «release не объясняет» делать нельзя. Открыто: рычаг для Large-спанов или таймеры по фазам. `docs/perf/LM1_LOSS_MAP.md`.
   > - **WILD-1 (2026-11-01, `bench`):** разрыв `wild`/`phase`/`large` разложен по корзинам (`WJ_PROF=1` в `g1_wild_judge`, 12 блоков, Windows и Linux WSL2). Windows `wild`: разница по времени sefer − mi 68.9 мс (59.7..78.1); free малых LIFO-пачек 42.5 мс (62 % = 42.5 / 68.9), alloc пачек 11.7 мс, free Large 4.1 мс, teardown 3.6 мс, realloc ≈ 0. `phase`: пачки 65.5 из 78.9 мс. `large`: 4.0 мс, из них free Large 4.2 мс (1.26 мкс против 0.21 мкс за вызов). Linux: тот же разрыв free пачек (41.2 из 42.1 мс), `wild` не выигрыш sefer. Механизм: на чистой куче те же пачки стоят sefer 1.25× mi за блок на free, в `wild` 2.37× (Windows) и 3.06× (Linux); полоса free принимает по memo одного сегмента и промахивается в 88.8 % свободных (3 804 795 / 4 285 881), цепочка после промаха 91.7 инструкции на вызов (callgrind), 29.3 % всех free доходят до хэш-пробы `own_cache` (16 записей; при 64 — 4.9 %). perf stat (Linux): инструкции 1.217×, промахи L1D 1.738×, такты 1.539× mimalloc. Конфликты множеств L1 симуляцией не подтверждены. Триггер возврата M1 выполнен: следующий шаг — WILD-2 (дешёвая вторая попытка при промахе memo, предрегистрация, парный судья, контроль `bench:table`). `docs/perf/WILD1_GAP_DECOMPOSITION.md`.
   > - **WILD-2 (2026-11-01, `perf(runtime)`, влит 2026-11-02 как PR #158, `02318333`, по решению владельца «влить, если есть измеренный выигрыш»; landing CI зелёный):** при промахе memo полосы free холодная `lane_second_chance` пробует `own_cache` (точное совпадение базы взводит memo) и выполняет те же шаги приёма полосы; остальное — прежняя цепочка; путь попадания в memo не тронут (C6: дизассемблер судьи отличается адресом и одной холодной заглушкой). Активация (T3): 2 424 451 / 3 804 795 = 63.7 % выходов memo в `wild` (порог 40 %). Callgrind (Linux, `wild` 0.3): free с промахом 25 495 319 → 20 719 427 Ir (−18.7 %), весь прогон 168 176 393 → 163 519 983 (−2.77 %); `phase` +0.0005 %, `burst` +0.002 %. Судья Linux, подтверждающая кампания (24 блока × минимум из 5): `wild` 0.963 (0.941–0.986), A/A 0.999 (0.973–1.026) → T2 PASS; кампания 1: 0.972 (0.941–1.004) → FAIL на волосок. Windows: `wild` 0.938 (0.856–1.028), A/A 0.939 (0.889–0.992) → нечитаемо; C1 `phase` 1.083 и `burst` 1.030 — KILL по букве prereg внутри шума (A/A 1.046 / 0.975); `bench:table` s1 GO, s2 NO-GO по одной ячейке (`direct 64 B` +13.4 %), которая между двумя запусками одной сборки скачет на десятки процентов; MT нечитаем по правилу разброса. Контроль раскладки (Поправка 3, выровненный код, Linux): избыток циклов `burst` +6.5 % (318.5 M / 299.1 M) и `phase` +2.6 % (2587.5 M / 2522.0 M) при равных инструкциях исчезает (`burst` 315.7 M / 314.1 M = 1.005, `phase` 2646.1 M / 2736.4 M = 0.967; судья `burst` 1.002, `phase` 0.981) — это раскладка кода; `wild` в судье 0.964 (0.936–0.993), а циклы `perf stat` для `wild` выигрыш не подтверждают (1.033 выровненный, 0.970 по умолчанию, разброс 5 запусков 1.23) — выигрыш держится на судье и Ir. Рекомендация: влить как малый `perf(runtime)` (`wild` −3.7 % на Linux по судье, −2.77 % инструкций, путь попадания не тронут), но Windows-гейты на нагруженной машине не разрешимы — решение владельца. Остаток: 29 % free в `wild` всё ещё доходят до хэш-пробы; вариант B (`OWN_CACHE_SIZE` 64) упирается в assert размера `HeapCore` (9208 из 9216 Б под `--all-features`) — отдельное решение. Перед слиянием: перепроверка строки R-Ph3b реестра доказательств на CI (`gate-run`). `docs/perf/WILD2_LANE_SECOND_CHANCE.md`.
   > - **WG-MLP предтест (2026-11-02, `bench`, `docs/perf/wgmlp/`): NO-GO.** Отдельная программа без аллокатора: таблица 87 МБ, случайные индексы, на free — загрузка байта состояния и запись в другую линию; одиночные против пачки 16 с prefetch (медиана 7 раундов, Windows). Пачка 16 / одиночные = 1.151–1.285 при work 4/10/30 (порог «не делать» — выше 0.6), пачка 64 — 1.136–1.146. Одиночные free уже перекрываются внеочередным исполнением (≈24 нс на free с двумя случайными линиями), пачка добавляет проход и ничего не выигрывает. Кольцо отложенного free не заводить; цена байта состояния остаётся документированной. Отдельно (находка D1, не новый замер): при перемешанном free склад держит блоки во всех сегментах growmix → release не происходит (0), конечный RSS 1332 МиБ, выше mi; лечения нет, ждёт кандидата.
   > - **Evidence:** `docs/perf/P217_ADAPTIVE_PROMOTION.md`, `docs/perf/P217_ADAPTIVE_PROMOTION_summary.csv`, `docs/perf/p217/`, `scripts/p217_report.mjs`, `docs/perf/WILD2_LANE_SECOND_CHANCE.md`, `docs/perf/WILD2_LANE_SECOND_CHANCE_summary.csv`, `docs/perf/wild2/`, `scripts/wild2_report.mjs`, `docs/perf/WILD1_GAP_DECOMPOSITION.md`, `docs/perf/WILD1_GAP_DECOMPOSITION_summary.csv`, `docs/perf/WILD1_GAP_DECOMPOSITION_bursts_summary.csv`, `docs/perf/wild1/`, `scripts/wild1_report.mjs`, `docs/perf/LM1_LOSS_MAP.md`, `docs/perf/LM1_LOSS_MAP_summary.csv`, `docs/perf/lm1/`, `scripts/lm1_report.mjs`, `docs/perf/G1_WJ1_WINDOWS_SPAN_RESERVE.md`, `docs/perf/G1_WJ1_WINDOWS_SPAN_RESERVE_summary.csv`, `docs/perf/G1_WJ1_WINDOWS_SPAN_RESERVE_probe_summary.csv`, `docs/perf/G1_WJ1_WINDOWS_SPAN_RESERVE_bt_summary.csv`, `docs/perf/G1_WJ1_WINDOWS_SPAN_RESERVE_mt_summary.csv`, `docs/perf/wj1/`, `examples/g1_wild_judge.rs`, `scripts/g1_wild_judge.mjs`, `scripts/wj1_report.mjs`, `docs/perf/G1_TH1_LINUX_THP.md`, `docs/perf/G1_TH1_LINUX_THP_summary.csv`, `docs/perf/th1/`, `scripts/th1_report.mjs`, `docs/perf/WG_M0_RELEASE_ATTRIBUTION.md`, `docs/perf/WG_M0_RELEASE_ATTRIBUTION_summary.csv`, `docs/perf/wgm0/`, `scripts/wgm0_report.mjs`, `docs/perf/G1_LEAF_CHUNKS.md`, `docs/perf/G1_LEAF_CHUNKS_summary.csv`, `docs/perf/leaf/`, `scripts/leaf_report.mjs`, `docs/perf/wgmlp/` (+ `summary.csv`), `scripts/wgmlp_report.mjs`.

145. **[A] G1-MT1 — larson/mstress at T=1 behind mimalloc; most of the larson gap was the harness.** (Filed 2026-10-30, `docs/perf/G1_MT1_HARNESS_SHIM.md`.)

   > **Current state**
   > - **Status:** open (харнесс исправлен в G1-MT1; R123 — первое лечение runtime, влито как `perf(runtime)`).
   > - **Current:** до исправления харнесса тело `alloc` sefer встраивалось в цикл бенча, `alloc_block` переставал инлайниться, и возврат `Block` через sret давал провал store-forward на каждом alloc (2.07 M на 2 M операций; у mimalloc 10.5 k). С прокладкой mi/sefer: larson T=1 1.343 → 1.069 (Linux), 1.444 → 1.221 (Windows); mstress T=1 1.077 → 1.140 (Linux), 1.337 → 1.268 (Windows). Профиль mstress T=1: весь разрыв во free (≈60 Ir против ≈21). R123 (`docs/perf/G1_R123_FREE_LANE.md`): кадр полосы free без сохранений и перестановок, тег LIVE с диапазоном вместо проверки класса, одна проверка kind+payload и граница по гранулам. Ir: mstress −8.2 %, larson −6.4 %. Путь приёма free: 62 → 49 инструкций (Linux), 72 → 55 (Win64). Парный bench:table GO в обоих наборах (gm −9.6 %, 0 проигрышей). malloc_macro sefer/mi при T=1: larson 0.936 → 0.995, mstress 0.833 → 0.880 (Windows).
   > - **After R123 + C1R (2026-11-01):** callgrind mstress T=1 sefer 71.7 M Ir против mimalloc 63.7 M; alloc у sefer дешевле (16.6 M против 22.5 M), free дороже (22.8 M против 10.4 M: 54.6 против 24.8 Ir на free, 418 135 free). Путь приёма — ≈48 инструкций, в основном проверки безопасности. C1R (`docs/perf/G1_C1R_DEPOT_FAST_LANE.md`): mstress T=1 −1.7 % Ir; malloc_macro sefer/mi 0.890 → 0.948.
   > - **Разложение T=1 (2026-11-02, `bench`, `docs/perf/MT1_T1_DECOMPOSITION.md`):** Linux, `main` @ `c0ee7dfb`. callgrind 300 000 шагов: mstress sefer / mi = 70 417 758 / 63 674 269 = 1.106, larson 68 719 216 / 64 158 764 = 1.071; WILD-2 на них не влияет (−130 и +142 Ir). Включительный Ir на вызов (с кадром shim): alloc 38.3 против 53.9, free 53.1 против 24.8 (418 135 пар) — пары дают 5 311 217 / 6 743 489 = 0.788 разрыва. Холодные события магазина НЕ разрыв: 3 377 405 против 2 813 303 Ir, разница 564 102 / 6 743 489 = 0.084 (парковок 20 757, пополнений 20 788, у mi `_mi_malloc_generic` 20 038). `perf stat` (медианы 7): mstress циклы 1.078 при инструкциях 1.108 (IPC 2.879 против 2.802) — разрыв это длина пути free, без простоев; larson циклы 1.166 при инструкциях 1.078 (IPC 3.085 против 3.337), ветвления/L1I/dTLB/L1D у sefer не хуже; около 0.28 цикловой разницы приходится на ресивер std `mpmc` (узлы канала выделяет тестируемый аллокатор), причина не найдена. Следующий шаг по larson: `perf record` с аннотацией ресивера в обоих плечах; по mstress — любое сокращение free только без потери проверок и по правилу величины.
   > - **Next trigger:** сохранения `rsi`/`rdi` на Win64 — три asm-эксперимента без результата (kind через match вместо `LANE_PS`, запись MAG до проверки ёмкости, `payload_offset` заголовка как граница: у Large не отсекает), не измерялись; снять их можно только новым полем заголовка или ослаблением передачи layout в `lane_miss` — решение владельца. Иначе — копирование 16 указателей в переливе склада. Приём — правило величины на парном bench:table + MT-контроль.
   > - **Evidence:** `docs/perf/MT1_T1_DECOMPOSITION.md`, `docs/perf/MT1_T1_DECOMPOSITION_summary.csv`, `docs/perf/mt1c/`, `scripts/mt1_t1_report.mjs`, `docs/perf/G1_MT1_HARNESS_SHIM.md`, `docs/perf/G1_MT1_HARNESS_SHIM_summary.csv`, `docs/perf/_raw_g1_mt1_*.log`, `scripts/g1_mt1_shim_report.mjs`, `docs/perf/G1_R123_FREE_LANE.md`, `docs/perf/G1_R123_FREE_LANE_summary.csv`, `docs/perf/G1_R123_FREE_LANE_mt_summary.csv`, `docs/perf/r123/`, `docs/perf/G1_C1R_DEPOT_FAST_LANE.md`, `docs/perf/c1r/`.

138. **[A] J1-CH — J1 churn kernels share one ring: the J1 churn losses are a cross-class regime, and sefer's per-op cost is flat.** (Filed 2026-10-30, `docs/perf/J1_CROSS_CLASS_ATTRIBUTION.md`.)

   > **Current state**
   > - **Status:** open (атрибуция готова; правок runtime нет).
   > - **Current:** churn16/64/256 в J1 делят одно кольцо — churn16 освобождает блоки 64/256 Б и выделяет 16 Б. Проба `inter`: sefer ≈21–24 тика и ≈108–112 Ir на alloc+free во всех режимах; mimalloc 17 тиков / 70 Ir (pair16), 17 / 96 (16↔64), 36 / 234 (churn 16 Б одного класса, где sefer быстрее в 1.7×). Промахи кэша, ветвления и TLB не причина; рычаг — Ir free (68–70 против 23–25). Проверены и отклонены FG-1/A, A-2, F-1, T-1 (карточки 139–143).
   > - **Next trigger:** первый шаг сделан — AS-1 (быстрая полоса free, дизайн A-S @ox) влит как `perf(runtime)`, см. «Recently resolved». Дальше по меморандуму @ox: B (типизированный класс `ClassIdx`, −2…−4 Ir на alloc и free), затем A-P (сравнения payload/bump следуют из инвариантов И1-prefix и И6; снимает слой защиты от будущего бага — решение владельца); приём — правило величины на парном bench:table + проба `inter`.
   > - **Evidence:** `docs/perf/J1_CROSS_CLASS_ATTRIBUTION.md`, `docs/perf/J1_CROSS_CLASS_ATTRIBUTION_summary.csv`, `docs/perf/j1ch/`, `scripts/j1ch_tables.mjs`, `scripts/g1_probe_pair_table.mjs`.

137. **[A] G1-SC — routed discovery scan quadratic in heap size: loses to mimalloc from ~512 MiB.** (Filed 2026-10-29, `docs/perf/G1_SC4_GROWTH_TIME.md`, `docs/perf/g1_scan/`.)

   > **Current state**
   > - **Status:** open (измерено; исправление — SC-6, дизайн A-exact от @ox в консультации SC-5).
   > - **Current:** SC-2: `full_scan_slots` ×3.77–3.94 на удвоение S (квадрат). SC-4 (рост, все блоки живы): до 64 сегментов SeferAlloc быстрее mimalloc в 1.3–2.8×; 64 Б — проигрыш с 128 сегментов (512 МиБ, ×1.40) и ×4.62 на 256 (1 ГиБ); 1 КиБ — ×1.55 на 256. Доля скана в Ir: 15 % (S=8) → 38 % (S=64).
   > - **Next trigger:** SC-6 — prereg + прототип исправления; приём по точкам SC-4 (S ≥ 128) без проигрыша на churn/pair/MT/RSS.
   > - **Evidence:** `docs/perf/g1_scan/SC_PREREG.md`, `SC4_PREREG.md`, `docs/perf/G1_SCAN_COUNT_summary.csv`, `docs/perf/G1_SC4_GROWTH_TIME_summary.csv`, `scripts/g1_scan_report.mjs`, `scripts/g1_sc4_report.mjs`, `scripts/g1_sc4_cg_share.mjs`.

104. **[A] B4 events — refill/flush событие в mstress стоит в 5–6 раз дороже, чем в larson.** (Filed 2026-10-20, `docs/perf/B4_EVENTS_COST.md`.)

   > **Current state**
   > - **Status:** open (диагностика готова, правки не начаты).
   > - **Current:** refill 1,535 Ir/событие в larson и 7,444 в mstress (≈100 и ≈483 Ir на блок), вызов `flush_class_internal` 1,828 и 11,066 Ir; на step — refill 14 / 99, flush 7 / 55 Ir. Крупнейшие строки mstress: повторное чтение next для `head_off` в commit-проходе, детекция run во flush, сам `flush_run`.
   > - **Next trigger:** после байта состояния (`b4-sbyte`) — по одному: слияние probe/commit drain (нужна формальная проверка «validate-всё-до-мутации»), run-детекция во flush по соседству вместо `segment_base_of_ptr`, условный store байта `ClassLeaves` (Loom + MT-замер), вынос сегмента из MAG-маркировки; каждое — callgrind mstress/larson и порог из отчёта.
   > - **Evidence:** `docs/perf/B4_EVENTS_COST.md`; `docs/perf/B4_EVENTS_COST_summary.csv`; `scripts/b4_events_table.mjs`; сырьё `docs/perf/_raw_b4_events_*.log(.gz)`.
   > - **Round 2026-10-20 (пакет B4-M, `docs/perf/B4_MICRO_PACK.md`):**
   >   - **S1 (вынос сегмента из MAG-маркировки) — ПРИНЯТ (GO).** `finish_magazine_refill` пишет одну LIVE-запись на выдаваемый блок вместо цикла MAG-маркировки с `segment_base_of_ptr`; `issue_state`-параметр на `try_drain_freelist_batch`/`try_carve_batch`. mstress −8 Ir/op (380→372), larson −1, batch-alloc −6 Ir/блок. Тест `tests/b4_micro_s1_refill_mag_bytes.rs`, мутант M-h красный.
   >   - **R3 (run-детекция flush по соседству `q == prev + block_size`) — ОТКЛОНЁН (NO-GO).** mstress +2 Ir/op к своей базе (372→374); flush-руны в mstress короткие, загрузка block_size + лишний cmp дороже экономии; итерация с hoist `step` — 375. Оценка из B4_EVENTS_COST (−1.8…−2.9 Ir/op) не подтвердилась (атрибуция: статья `magazine.rs` 36.9→40.1 Ir/op). Полностью откачен.
   >   - Следствие: **R2 закрывается S1** — цикл MAG-маркировки с `segment_base_of_ptr` на блок исчез из refill-пути.

1. **`contains_base`'s share of a real free's `Ir` — region judged likely
   exhausted (current share 8.8%, supersedes the original 18.6%).**

   > **Current state**
   > - **Status:** `flush_class` isolation measured (R28-1) — the "Next trigger" question below is ANSWERED; region judged likely exhausted for further micro-optimization at the per-block-cost scope (no 5th attempt opened).
   > - **Current number/verdict:** `contains_base`-only share of a real free's `Ir` = **8.8% (523/5,920)**, NOT the original 18.6% (R23-1). The item was then reframed: the routing prefix is NOT the free path's dominant cost — the magazine-overflow mechanic is. Bitmap-clear coalescing was tried twice (R24-3, R24-4) → both NO-GO; STAGE_CAP 512→64 is a GO (−4,065 Ir/call, R24-8); FLUSH_N sweep NO-GO (R25-3); STAGE_CAP=64 boundary re-confirmed clean N=16→1024 (R25-7); lazy `Option<[..]>` staging array NO-GO — crossover at N=17, the 4th consecutive NO-GO in this region (R26-7). **`flush_class(8 blocks)`'s own standalone Ir is now measured (R28-1, task #430): 449 Ir (56.1 Ir/block) — 77.3% of one overflow event's 581 Ir total, 90.3% of R24-2's ~487 Ir fused remainder estimate (reconciles to within 2.1%).**
   > - **Next trigger:** ANSWERED, not open. R28-1 isolated `flush_class` (the overflow's larger untried lever) and judged the region likely exhausted for further per-block-cost micro-optimization at this scope (see `R28_1_FLUSH_CLASS_ISOLATION_GATE.md` §5 for the full reasoning) — `flush_run`'s per-block work is already minimal/mostly-necessary (2 cheap guards + 1 M2 correctness guard + 1 freelist write + 1 bitmap write, metadata already hoisted per-run), and the compaction+push residual is now measured small (~48 Ir), so there is no hidden larger target left to chase in this immediate function family. Five consecutive NO-GO-or-exhausted findings now cover this region (R24-3/R24-4/R25-3/R26-7/R28-1). If a future round revisits magazine-overflow cost, the more promising angle (not explored by R28-1) is reducing HOW OFTEN overflow fires (workload-shape/`FLUSH_N`/`TCACHE_CAP` — already NO-GO'd once in R25-3) or a structural redesign of the fixed bitmap-clear+flush+compact+push sequence, not another per-block `flush_class` tuning attempt. ~~Separately, Tier-2-hash-probe-heavy workloads might show `contains_base` > 8.8% (open, not a proven floor).~~ **ANSWERED (2026-08-02, R32-10/task #501, F2):** this clause is now closed. A new `bench-internals`-gated Tier-1 hit/miss counter (`CONTAINS_BASE_TIER1_HITS`/`_MISSES`, `src/alloc_core/segment/segment_table/mod.rs`) plus a Large-heavy in-place-`realloc` rotation workload (`examples/r32_10_own_cache_tier1_thrash_gate.rs`) measured, DIRECTLY (not estimated): at the OLD `OWN_CACHE_SIZE=4`, a workload with as few as 4 concurrently-"hot" Large objects thrashes Tier-1 **completely** (0.00% hit rate, i.e. `contains_base`'s cost on that workload is dominated by the ~12.0 Ir Tier-2 path, not the ~8.2 Ir Tier-1 path this item's 8.8% figure is based on) — confirming the clause's suspicion was correct, not just theoretically possible. `OWN_CACHE_SIZE` was raised 4→16 in response (K≤8 now hits ~99.99%); K≥16 still thrashes at the new size too (the cache is direct-mapped, not associative, so K==cache-size alone does not guarantee distinct buckets). See `docs/perf/R32_10_OWN_CACHE_TIER1_THRASH_GATE.md` for the full sweep, both false-start designs this task ruled out en route, and the honest latency-null finding (the hit-rate win did not translate into a measurable wall-clock win on this harness).
   > - **Evidence:** `R22_17_CONTAINS_BASE_FREE_HOT_PATH_GATE.md` §7 (8.8%); `R23_3_HOT_PATH_ATTRIBUTION_GATE.md`; `R24_2_FREE_BY_MAGAZINE_STATE_GATE.md`; `R24_5_COLD_ALLOC_FREE_SPLIT_GATE.md`; `R24_8_DEALLOC_BATCH_INTERNALS_GATE.md`; `R26_7_LAZY_STAGE_ARRAY_GATE.md` (4th NO-GO; isolated zero-init = ~54 Ir, not ~581); `R28_1_FLUSH_CLASS_ISOLATION_GATE.md` (flush_class isolated at 449 Ir/8 blocks; region judged exhausted); `R32_10_OWN_CACHE_TIER1_THRASH_GATE.md` (the Tier-2-heavy clause, closed).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `A1`.

13. **R24-11 — `bench_global_alloc_churn_with_teardown`@1024B residual
    re-measured post-Mechanism-2: verdict (i) pool-cap-exceeded.**

   > **Current state**
   > - **Status:** both halves of the paired `pool_segments`/`pool_byte_cap` default-change decision (`(4, 16 MiB) → (8, 32 MiB)`) are now measured at the REAL config through the real `#[global_allocator]`; owner is R27-5/task #423's design (see Next trigger) pending a deployment-context decision. No production change made.
   > - **Current number/verdict:** latency — cap8 is **~22% faster** than cap4 at the real paired byte cap (R27-4/task #422: t=8.114 ≫ crit 2.101, sign 19/20, decommit calls 9→0 deterministic). Retention — cap8 genuinely retains **~+8 MiB/heap post-teardown** (~2 segments; ~4 MiB pooled/drainable + ~4 MiB committed-non-pooled), victim-activation-proven, scaling linearly to ~+255 MiB at 32 heaps, and does NOT decay during idle (R27-3/task #421; supersedes the earlier R26-1 "RSS-neutral" reading, which never proved cap-4 saturation at its lower-pressure probe batch size). This is a genuine, fully-quantified RSS-vs-throughput trade, not a free win.
   > - **Next trigger:** R27-5/task #423 designed (not implemented) an adaptive/process-wide pool budget as the alternative to a flat default change; verdict CONDITIONAL-GO-on-paper, recommendation is Option 1 — keep the 4/16 MiB default, document the 8/32 MiB throughput recipe (shipped as `Profile::Throughput` by R30-7/task #456; `Profile::Throughput` was later split by R31-9/task #473 into `SmallPoolPolicy::Throughput` + `LargeCachePolicy::Trimmed64MiB` — this recipe's small-pool half is now `SmallPoolPolicy::Throughput`, corrected 2026-07-31, R31-14a/task #483) — because the adaptive design's benefit is unproven under uniform-pressure workloads and its idle-shrink-back sub-problem is unsolved within the no-background-thread constraint. A reservation-only overflow-tier alternative was separately evaluated and NOT opened (item 15 in `[L]` below — trigger 2 measured, does not fire). Re-open ONLY if a future round has (a) a measured uneven-pressure victim workload, or (b) wants to revisit the flat 8/32 default-promotion decision itself.
   > - **Evidence:** `R24_11_TEARDOWN_RESIDUAL_ROOTCAUSE.md`; `R27_3_POOL_RETENTION_GATE.md` (retention, victim-activation-proven); `R27_4_REAL_DEFAULT_AB_GATE.md` (latency at the real paired config); `R27_5_ADAPTIVE_POOL_BUDGET_DESIGN.md` (the adaptive-design evaluation + Option-1 recommendation). Full dated round-by-round narrative (R25-5 → R26-1 → R26-2 → R26-3 → R27-1 → R27-2 → R27-3 → R27-4 → R27-5), including every intermediate correction and its raw-log citations, preserved in the archive below.
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `A13`.
   >
   > **Dated addition (2026-07-30, R31-2/task #465).** R30-7 (task #456)
   > already found the cap4-vs-cap8 latency win did not reproduce as a
   > statistically distinguishable effect on an 8-thread/4-size-mix
   > continuous-churn server-shaped workload, with the mechanism
   > (`decommit_calls_total`) bit-identical (40=40) between cap4 and cap8 —
   > leaving open whether cap8 simply wasn't large enough. R31-2 swept the
   > SAME workload shape through cap16 and cap32 and found the mechanism
   > delta STAYS ZERO all the way to cap 32 (`decommit_calls_total = 40` in
   > every one of 320 process launches across all four caps), at a tighter
   > ~4-5% minimum-detectable-effect than R30-7's own 18.8% — a clean
   > reject, not an underpowered null. **This does not change the Option-1
   > recommendation above** (keep the 4/16 MiB default, document the 8/32
   > MiB recipe — `SmallPoolPolicy::Throughput` as of R31-9/task #473's axis
   > split, `Profile::Throughput` at the time this note was written;
   > corrected 2026-07-31, R31-14a/task #483) — R27-4's original
   > single-threaded win is unaffected, and the recipe's `(8, 32 MiB)` value
   > is unchanged — but it materially narrows the recipe's known-applicable
   > scope: a caller
   > whose workload resembles R30-7/R31-2's 8-way-concurrent, mixed-size,
   > continuous-churn shape should not expect ANY tested small-pool cap
   > (8 through 32) to reduce decommit churn or improve latency, based on
   > this evidence. See `docs/perf/R31_2_POOL_CAP_THRESHOLD_SWEEP_GATE.md`
   > for the full sweep + a candidate (not proven) explanation.

81. **Ph6b — wall-clock оси A/B (bench-table, MT) остались INCONCLUSIVE: судья с глобальной A/A-полосой, WSL2-хост шумит сильнее предела.**

   > **Current state**
   > - **Status:** OPEN (низкий приоритет; блокирует только БЕЗУСЛОВНЫЙ GO по wall-clock, не работу) — детерминированные оси Ph6b (iai, фрагментация, trim-RSS) PASS, общий вердикт Ph6b — условный GO (2026-10-06).
   > - **Current number/verdict:** bench-table geomean C/B 0.9743 (≤ 1.05), MT geomean Mops C/B 1.1267 (≥ 0.95); две ячейки INCONCLUSIVE по шум-правилу: MT mstress T=8 (Mops C/B 0.6991) и `global_alloc_churn/*/1024B` (C/B 1.2405). Перемер оркестратора на тихой машине (MT 30+30, bench 60+60 чередующихся прогонов): значимых различий нет (p = 0.929 / 0.725), но bootstrap 95% CI для churn/1024B [0.855, 1.269] включает предел 1.10 — wall-clock на этом хосте эффект до +27% не исключает.
   > - **Next trigger:** владелец требует безусловный GO по wall-clock → повтор на нативной Windows или на тихом хосте с судьёй, сравнивающим каждую ячейку со СВОЕЙ полосой/мощностью (не с глобальным max по ячейкам) и 60+ прогонами на ячейку; либо новое подозрение на регрессию churn/1024B/MT T=8 из iai-атрибуции.
   > - **Evidence:** `docs/perf/PH6B_COST_AB.md` §3.2/§3.3/§7/§9; `docs/perf/PH6B_COST_AB_summary.csv`; `scripts/ph6b_cost_ab_table.mjs`, `scripts/ph6b_mt_rerun_table.mjs`, `scripts/ph6b_bt_rerun_table.mjs`; сырьё `docs/perf/_raw_ph6b_*.log`.

103. **[A] B4 judges — разрыв larson T=1 с mimalloc сидит в hit/push, refill — дорогое редкое событие.** (Filed 2026-10-20, `docs/perf/B4_JUDGES_LARSON.md`.)

   > **Current state**
   > - **Status:** open (диагностика готова, правки не начаты).
   > - **Current:** с честным полом харнесса собственная часть larson T=1 — sefer 182 против mimalloc 75 Ir/step; баланс объясняет 98.4 %: hit+push 179, refill 0.00882/step × ≈1587 Ir ≈ 14, flush ≈8 Ir/step (стоимость одного вызова flush уточнена в item 104: 456 Ir — это деление на число переполнений, а не вызовов). Гипотеза «хвост размеров 512 Б–8 КиБ» отвергнута (+1 Ir/op). mstress: события — 41 % собственной части (refill 101, flush 60 Ir/step).
   > - **Next trigger:** правки hit/push (байт состояния (в), микроприёмы X-null/X-span/X-c1) и удешевление события refill (три прохода: probe, commit, MAG-маркировка) — каждая со своим callgrind-замером; цель larson own ≤ 1.0× mimalloc.
   > - **Evidence:** `docs/perf/B4_JUDGES_LARSON.md`; `docs/perf/B4_JUDGES_LARSON_summary.csv`; `scripts/b4_judges_table.mjs`; сырьё `docs/perf/_raw_b4_judges_{floor,uniconst,xmix,balance}.log`.

**Placement note (2026-10-06, src-review round 14 remediation R14-05):** item 40 below was physically listed inside the `[D]` tier while carrying an `[A]` active label; moved here into the `[A]` tier per its existing label. Status, verdict, and trigger unchanged.

40. **R30_7 CSV-naming mismatch — `R30_7_SERVER_SHAPED_THROUGHPUT_PROFILE_AB_GATE.md`
    cites `R30_7_SERVER_SHAPED_THROUGHPUT_PROFILE_AB_summary.csv` (missing the
    `_GATE` suffix); same defect class as R32-4/R32-5 (F8), left unfixed when
    R33-11's check (h) surfaced it.**

    > **Current state**
    > - **Status:** [A] active — trivially fixable; filed because R33-11's
    >   `verify-gate-report.mjs` check (h) surfaced this third instance of the
    >   same-base-name defect class but R33-11 (task #516) declined to rename it
    >   unasked (it was pre-existing, not introduced by R32). The Round-33
    >   review's G4 [P3] notes the CHANGELOG rounded all three check (h) warnings
    >   off as "legitimate cross-references" when one of the three is not.
    > - **Current number/verdict:** `ls docs/perf/ | grep R30_7` shows exactly one
    >   report and one CSV whose basenames differ only by the missing `_GATE` —
    >   i.e. this is the report's OWN companion, misnamed (not a legitimate
    >   cross-reference to another report's CSV).
    > - **Next trigger:** rename `R30_7_SERVER_SHAPED_THROUGHPUT_PROFILE_AB_summary.csv`
    >   → `R30_7_SERVER_SHAPED_THROUGHPUT_PROFILE_AB_GATE_summary.csv` and update
    >   its two citations — a one-commit fix. The lowest-effort task in this index.
    > - **Evidence:** `docs/reviews/2026-08-03-round33-readonly-review.md` §6 G4;
    >   `docs/reviews/2026-08-04-release-stabilization-audit.md` (confirms the
    >   mismatch persists at audit time).

41. **R33-8's live-`git rev-parse HEAD` fallback silently emits the PARENT
    commit for a new report generated inside its own landing commit — a
    convention gap, not yet codified.**

    > *(Placement note, 2026-10-06, R14-05: this card previously sat physically
    > in the [D] tier while carrying an [A] status — the same placement defect
    > item 40 had. Only physical placement moved; status, verdict, and trigger
    > are unchanged.)*

    > **Current state**
    > - **Status:** [A] active — convention needs documenting; the one observed
    >   instance (R33-12's CSV `doc_commit` = parent `f51ec37`, corrected to
    >   landing `96ae245` in R34-2/task #521) is fixed, but the underlying
    >   mechanism will recur silently on every future same-commit report.
    > - **Current number/verdict:** R33-8 (task #513, commit `b537770`) replaced
    >   the loud `'UNFILLED_PLACEHOLDER_40_HEX'` sentinel with
    >   `process.argv[2] || execSync('git rev-parse HEAD')`. For HISTORICAL CSVs
    >   this is strictly better (15/15 re-derive CLEAN, Round-33 review §5). But
    >   for a NEW report generated inside its own landing commit, `git rev-parse
    >   HEAD` returns the pre-commit parent — a plausible 40-hex SHA that passes
    >   check (b) (40-hexness) and check (g) (sentinel-scan), so nothing detects
    >   the off-by-one. R33-12 was the first new report after the change and
    >   exhibited exactly this (`doc_commit` = `f51ec37` = parent of `96ae245`).
    > - **Convention (decided R34-2/task #521):** for a NEW report, the
    >   recommended sequence is R33-6's pattern — commit the harness/example
    >   FIRST (`5bd7c04`), measure at that HEAD, then commit the report — so
    >   `git rev-parse HEAD` at derive time is already the correct (harness)
    >   commit, not a pre-report parent. If a same-commit report is unavoidable,
    >   pass the eventual landing SHA explicitly as `argv[2]` in a follow-up
    >   correction commit (the old workflow, now without the sentinel). The one
    >   combination to avoid is a `landing_commit`/`doc_commit` column populated
    >   by the `git rev-parse HEAD` fallback inside a report's own landing commit
    >   — that is the off-by-one state.
    > - **Next trigger:** a future round either (a) codifies this convention in
    >   CLAUDE.md's R14-10 summary-CSV section (one sentence: "for a new report,
    >   commit the harness first or pass the SHA explicitly"), or (b) adds a
    >   check to `verify-gate-report.mjs` that flags a `doc_commit`/`landing_commit`
    >   equal to `HEAD^` (the parent) — cheap to compute, catches the exact
    >   off-by-one class.
    > - **Evidence:** `docs/reviews/2026-08-03-round33-readonly-review.md` §5 G3;
    >   R34-2/task #521's correction of `R32_3_REALLOC_REDUNDANT_CONTAINS_BASE_GATE_summary.csv`'s
    >   `doc_commit` (`f51ec37` → `96ae245`, via re-running
    >   `scripts/r32_3_realloc_redundant_contains_base_summary.mjs 96ae245…`).

101. **[A] B4 — частота discovery-вызовов на refill-miss НЕ устранена
    (`b4_find_segment_calls` до 368,604/проход в counters-сборке s7_cnt_12
    при штатных 550–700).** (Filed 2026-10-18, B4 MT collapse diagnosis.)

   > **Current state**
   > - **Status:** open.
   > - **Current:** после фиксов B4 остаётся O(сегменты) чтений bin-головы на
   >   каждый refill-miss; шторм частоты виден только в counters-сборке
   >   (в plain не измеряется). Стоимость одного вызова после фиксов 1+2
   >   радикально снижена (scan_words −143×), но сам частотный триггер
   >   (массовый refill-miss → discovery) не атрибутирован.
   > - **Next trigger:** если mt larson/mstress T=4 на чистой машине покажет
   >   остаточную деградацию против цели ADR ≥ 0.95 от mimalloc — направление
   >   B1 §6.3 / R7 (безблокировочный каталог/эпохи).
   > - **Evidence:** `docs/perf/B4_MT_COLLAPSE_DIAGNOSIS.md` §7a (строка 146);
   >   логи s7_cnt_12: `b4_find_segment_calls=368,604`, `b4_scan_words`
   >   ≤ 4,071,583 — −143× к s6_warm_01.

102. **[A] B4 frame tax — хвосты принятой цепочки N1-alloc/N8/N9/N4.** (Filed 2026-10-20, `docs/perf/B4_FRAME_TAX.md`.)

   > **Current state**
   > - **Status:** open.
   > - **Current:** (а) N9 на промахо-тяжёлой нагрузке thrash64 (64 сегмента) дороже базы на +4 Ir/free и +1 Ir/alloc (§9; на локальных нагрузках −7 Ir/free); (б) N7/N7b «refill наполовину» — NO-GO в этой форме (решение владельца после консультации rush reviewer + @oxx, 2026-10-20): к фактической базе N4 larson −9.2/−4.8, mstress −14.2/0 (не −87/−72 — те были к main `f93c1b52`), batch alloc +15/+5, batchl alloc +15/+6 — скалярный `GlobalAlloc`-путь, регресс реальный (`B4_FRAME_TAX.md` §4.3); (в) n4b «бит из указателя» на alloc-hit не измерен (оценка −2…−4 Ir); (г) Win64-часть налога кадра в WSL-callgrind не видна.
   > - **Next trigger:** (а) закрыто N9 v3 (B4-31, `docs/perf/B4_N9V3_EXACT.md`); (б) адаптивный N7a (refill наполовину только в смешанной фазе класса, гистерезис по overflow-flush) поверх S1/D1′, порог batch/batchl alloc ≤ +1…+2 Ir; (в) тот же раунд; (г) asm-трипвайр `w_alloc`/`w_free` для `x86_64-pc-windows-msvc` на CI.
   > - **Evidence:** `docs/perf/B4_FRAME_TAX.md` §4, §6, §9; `docs/perf/B4_FRAME_TAX_summary.csv`, `docs/perf/B4_FRAME_TAX_thrash64_summary.csv`; сырьё `docs/perf/_raw_b4_frame_*.log`.
   > - **Round 2026-10-20 (пакет B4-M, `docs/perf/B4_MICRO_PACK.md`):**
   >   - **N9 v3 — ПРИНЯТ (GO), B4-31.** Точный замер (`docs/perf/B4_N9V3_EXACT.md`): thrash64 free 84.3607 → 81.4298 Ir/op (Δ −2.93 при цели ≤ −2), alloc 22 → 22, EstCycles 93.3 → 90.3; CI iai A/B 77 ячеек — худшая +0.14 % (`dealloc_contains_base_probe_only_16b`), остальные ухудшения — фиксированные +6 Ir на ячейку; контроль mimalloc неизменен. Политика закреплена `tests/b4_micro_n9_memo_fill_policy.rs`.
   >   - **X-null — ЗАКРЫТ (GO).** is_null снят с горячего free (`global_alloc.rs`, `dealloc.rs`, `mem_impl.rs::canonical_block_of`), хвостовой guard в `publish_foreign` (`heap_core_xthread/routing.rs`). free −2 Ir на ao/aoc/batch/thrash64; mstress/larson в пределах int-допуска (дробно 372.66/281.54 против 372/281 у базы). Alloc-rt X-null/N9 подтверждён 49 (49.51 дробный по паре TOTALS 2 751 523→5 226 799) секцией «regenerated alloc-rt» в `_raw_b4_micro_mc_{xn2,n92}_aoc.log`. Тест `tests/b4_micro_xnull_null_free_noop.rs`, мутант красный (лог `_raw_b4_micro_mutant_xnull.log`, RC=101).
   >   - **X-span — ЗАКРЫТ (GO).** `canonical_block_of` (`mem_impl.rs`): не-Large off = `addr & (SEGMENT−1)`, `off >= span` остался в Large-ветке. free −3, mstress −4, thrash64 −5 Ir. Тест `tests/b4_micro_xspan_small_primordial_mask.rs`, 2 мутанта красные.
   >   - **X-c1 (таблица `SIZE2C1`, c+1) — ОТКЛОНЁН (NO-GO).** Сумма ao alloc+free не изменилась (136 при пороге ≤135) — LLVM и так сворачивал `+1` в encode; mstress +1. Итерация b не помогла. Полностью откачен; пункт сохранён с пометкой, чтобы гипотеза не переоткрывалась без новых данных.
   >   - Evidence: `docs/perf/B4_MICRO_PACK.md`; `docs/perf/B4_MICRO_PACK_summary.csv`; `scripts/b4_micro_pack_table.mjs`; сырьё `docs/perf/_raw_b4_micro_*.log(.gz)`.

135. **[A] WB-2 — разрыв тёплой пачки 16 Б с mimalloc: ≈ 1.35 ns быстрый путь + ≈ 1.2 ns переливы склада.** (Filed 2026-10-29, `docs/perf/WB2_BULK_GAP_ATTRIBUTION.md`.)

   > **Current state**
   > - **Status:** open (атрибуция готова, правок нет).
   > - **Current:** n-sweep на одном бинарнике: при n = 16 (без переливов) разрыв 1.35 ns/пару, при n = 1024 — 2.62; переливы стоят ≈ 1.2 ns/пару — больше, чем их ≈ 19 Ir. Потеря A-1 на churn+write 1024 Б объяснена 4K-алиасингом: `SIZE2CLASS_CEIL[64]` лежит на 13 mod 1024, в окне пользовательских записей (статическая проверка exe).
   > - **Next trigger:** правка, снижающая число или стоимость переливов (C1 из консультации WB-1) или быстрый free; любая правка горячих таблиц — только с закреплённой раскладкой (кандидат C2).
   > - **Evidence:** `docs/perf/WB2_BULK_GAP_ATTRIBUTION.md`, `docs/perf/wb2/`, `scripts/wb2_m1_bulk_sweep.mjs`, `scripts/wb2_m2_table_alias.mjs`.

132. **[A] BT-1 — парная таблица `bench:table:paired` расходится с criterion-таблицей README.** (Filed 2026-10-29, `docs/perf/BT1_PAIRED_BENCH_TABLE.md`.)

   > **Current state**
   > - **Status:** open (измерение готово, причины расхождения названы частично).
   > - **Current:** под `production` единственный явный проигрыш — тёплая пачка 16 Б (7.3 против 4.7 ns/пару, 1.54×); 64 Б 1.02–1.12×; churn 16/64 Б в пределах 1.08× медленнее … 1.29× быстрее. Сборка `bench:table` (`internals bench-internals`) поднимает каждую ячейку SeferAlloc на 1.3–3.4 ns/пару, mimalloc — не больше 0.6 ns; причина изолирована DZ-2 (`docs/perf/DZ2_BENCH_INTERNALS_HOT_COUNTER.md`): `lock inc` счётчиков Tier-1 в `canonical_base_of_mut` на каждом free; после правки (`tier1_bump`, Relaxed load+store) надбавка `bench-internals` 0.05–0.54 ns/пару вместо 1.7–3.7 (снято 25.49 из 28.12 ns/пару по 12 ячейкам, 91 %). Абсолютные числа criterion в основном выше (исключение — System, тёплая пачка 1024 Б) — не объяснено.
   > - **Next trigger:** WB-1 (тёплая пачка 16/64 Б) берёт парные числа под `production` как базу; остаток надбавки `bench-internals` (≤ 0.54 ns/пару) — искать флеймграфом (FG-1), если он мешает судье; criterion vs paired — не объяснено.
   > - **Evidence:** `docs/perf/BT1_PAIRED_BENCH_TABLE.md`; `docs/perf/bt1_paired/` (сырьё `.jsonl.gz`, `*.csv`, манифесты); `scripts/bench-table-paired.mjs`; DZ-2: `docs/perf/dz2/`, `scripts/dz2_verdict.mjs`.

### [D] Deferred designs — implement only if trigger/victim materializes

131. **[D] D1″ — sidecar с одной картой классов и ленивым обнулением по водяному знаку (C2 из D1′), запаркован с условиями входа.** (Filed 2026-10-29; `docs/perf/D1_PRIME_VERDICT.md`.)

   > **Current state**
   > - **Status:** DEFERRED. PR #94 (D1′ one-class map) и PR #96 (D1′ chunked sidecar) закрыты без слияния, оба NO-GO; данные — теги `archive/b4-oneclass` и `archive/b4-chunks`.
   > - **Current number/verdict:** C2 улучшал регистрацию по Ir (fixed 834 589 против 930 819 у A), но в PR #94 был NO-GO: гонка через безопасный API при `internals`, выпали `checked_granule` и fail-fast `high_water > SEGMENT`, нет Miri/Kani/CI iai, Linux churn/RSS хуже (p = 0.02 / 1e-4).
   > - **Next trigger:** только при выполнении всех условий входа до любого замера — E1 owner-only на уровне типов; E2 `checked_granule`; E3 fail-fast до клэмпа; E4 одна реализация без feature; E5 манифест и SHA до замеров. Затем фаза V (CI iai A/B по абсолютному Ir ≤ main + 2000 во всех ячейках, проба регистрации 30/60/120, время — эквивалентность ΔCI95 ≤ +1 %, RSS по smaps; пороги утверждаются до замеров) и фаза S (Loom с отрицательными контролями, Miri SB/TB, 5–6 Kani-харнессов, EV-1). Kill: любой FAIL фазы V или UB/RED фазы S закрывает D1″; не больше одного раунда вне протокола; потолок — 3 раунда.
   > - **Evidence:** `docs/perf/D1_PRIME_VERDICT.md`; `archive/b4-oneclass` (`docs/perf/B4_ONECLASS.md`, ADR `docs/design/2026-10-20-adr-oneclass-starts-map.md`); `archive/b4-chunks` (`docs/perf/D1_PRIME_CHUNKED_SIDECAR_GATE.md`).

2. **R17-10 — batched deferred reclaim (sub-design A + B).**

   > **Current state**
   > - **Status:** design-only, deferred.
   > - **Current number/verdict:** CONDITIONAL — sub-design A (batch the per-block decommit check) is independent and small; sub-design B (deferred cross-segment finalization) is conditional on a §5.1 stage-1 finding that a non-negligible fraction of `drain_dirty_segments` sweeps empty >1 segment.
   > - **Next trigger:** a future round chooses to implement sub-design A; sub-design B is gated on its §5.1 stage-1 finding (check BEFORE writing B's code).
   > - **Evidence:** `R17_10_BATCHED_DEFERRED_RECLAIM_DESIGN.md` §6 + §7 (lines 555–668).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `D2`.

3. **R11-7 page-run layer (R12-13 deferred; R34-26 re-confirmed with in-place-grow angle).**

   > **Current state**
   > - **Status:** NO-GO now; kept as a reusable CONDITIONAL-GO starting point.
   > - **Current number/verdict:** NEED-MORE-DATA, lean NO-GO — no demonstrated victim exists today. R34-26 (task #545, 2026-08-05) re-confirmed R12-13's finding that no workload/bench/example exercises the 256 KiB–2 MiB range with realistic patterns (larson/mstress sizes are 16 B–8 KiB; R29-5 found promotion is 0.054% of allocations), AND added the in-place-adjacent-run-grow angle: the page-run layer with a buddy/run bitmap CAN be designed to support in-place grow (the LCM arithmetic that blocked OPT-H in a 4 MiB segment — R22-6's 15 MiB chain — is satisfiable in a 16 MiB arena), but building a prototype without a real consumer violates the project's measured-pain standard. The architectural thesis (the medium-classes failure was in the carve/grow architecture, not the absence of size classes) is confirmed by R10-2 §4.2 and R22-6's closed-form proof.
   > - **Next trigger:** (1) a real profiling trace showing material alloc AND realloc volume in 256 KiB–2 MiB (the R29-5 0.054% bar this must clear), OR (2) a `MAX_SEGMENTS`-bound workload (thousands of simultaneously-live 1.25–2.0 MiB objects), OR (3) a change to the carve/grow model altering R22-6's LCM arithmetic. Any prototype must pass a realloc WIN gate (not merely parity) vs the Large baseline before `production` promotion is considered (R34-26 §8).
   > - **Evidence:** `R12_13_PAGE_RUN_LAYER_DEFERRED.md` §4 (lines 188–237); `R11_7_PAGE_RUN_LAYER_DESIGN.md` (full design); `docs/design/R34_26_PAGE_RUN_LAYER_DESIGN_GATE.md` (the in-place-grow design-gate, task #545).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `D3`.

4. **R14-7 expandable / chained `SegmentTable`.**

   > **Current state**
   > - **Status:** design-only, deferred.
   > - **Current number/verdict:** design-only — implement only when one of three triggers fires.
   > - **Next trigger:** (1) a workload needing >`MAX_SEGMENTS`−1 (4095) simultaneously-live Large objects, OR (2) a `MAX_SEGMENTS` raise stops being "cheap" by §1's criteria, OR (3) page-run (item 3) is pursued (then re-evaluate this doc's tagged-`SegmentId` widening alongside it).
   > - **Evidence:** `R14_7_EXPANDABLE_SEGMENT_TABLE_DESIGN.md` §5 (lines 374–391).
   > - **Round 6 (2026-10-15):** R6-CR-11 — past ~4094 simultaneously-live Large objects `alloc` returns null with free memory available, and the SAFETY comment on `unsafe impl GlobalAlloc` (`src/global/sefer_alloc/global_alloc.rs`) wrongly asserts "only null is true OOM"; R6-SEC-5 — externally reachable abort: 4095 joins with buffers > SMALL_MAX exhaust the slots → `handle_alloc_error`. Evidence: `docs/agent_reviews_round6/correctness_review.md` R6-CR-11 (R6-T17); `docs/agent_reviews_round6/api_security_review.md` R6-SEC-5 (R6-T08).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `D4`.

5. **R10-4 run-origin oracle (class-align carve).**

   > **Current state**
   > - **Status:** design-only, CONDITIONAL GO.
   > - **Current number/verdict:** CONDITIONAL GO — sound with a real density gain (wide classes 2/1/1 → 3/2/2), but only worth it if `medium-classes-wide` is pursued (itself NO-GO'd for `production` on a large-realloc regression).
   > - **Next trigger:** `medium-classes-wide` re-opened.
   > - **Evidence:** `R10_4_RUN_ORIGIN_ORACLE_DESIGN.md` §0/§7/§8.
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `D5`.

6. **R22-16 — remap-instead-of-copy for the medium→Large promotion memcpy
   (MediumExtent sub-path).**

   > **Current state**
   > - **Status:** design-only; verdict corrected in R23-4 (the original whole-NO-GO framing is superseded). MediumExtent's Stage-1 workload-shape trigger MEASURED in R29-5 (task #436) — result: NO VICTIM, item stays deferred.
   > - **Current number/verdict:** **NO-GO** for whole-segment remap (base-address stability, unaffected) and for Windows (separate section-object blocker); **CONDITIONAL-GO** for Linux sub-region remap pending a correctness prototype (still unrun — unaffected by R29-5). The MediumExtent one-object-per-segment redesign's own CONDITIONAL-GO precondition is now MEASURED and does NOT clear the bar: R29-5's realistic Vec-growth workload (4,000 small + 40 large objects + 20,000 background allocs) found promotions fire on only **0.054%** of total allocation activity (33/60,722) and **0.82%** of growth objects (33/4,040) ever promote even once — RARE by every denominator tried; aggregate bytes moved by promotion across the whole workload is only ~4.1 MiB (33 events × a fixed 128 KiB each — every single event lands in the SAME histogram bucket, a structural property of pure-doubling growth, not workload noise). Per the design doc's own "No victim, no implementation" rule: **NO VICTIM under this realistic workload shape** — MediumExtent stays deferred, not opened.
   > - **Next trigger:** a Linux sub-region `mremap` correctness prototype (adds the FFI surface + the "never free-list-push a remap-vacated offset" discipline §10.3 identifies) remains open for the 4b sub-region-remap direction specifically. MediumExtent (4a) has NO live trigger after R29-5 — it would need a DIFFERENT, more promotion-heavy workload shape to be shown material (a hypothetical future finding, not something R29-5 asserts) before its own Stage-1 precondition could be reconsidered.
   > - **Evidence:** `R22_16_PROMOTION_REMAP_DESIGN.md` §10 (the R23-4 correction; original §0–§9 preserved verbatim). `R29_5_PROMOTION_FREQUENCY_GATE.md` (the Stage-1 workload-shape measurement, task #436).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `D6`.

14. **R25-8 — run-encoded free batch (arithmetic free list).**

    > **Current state**
    > - **Status:** design-only, deferred (CONDITIONAL-GO).
    > - **Current number/verdict:** CONDITIONAL-GO — design is sound (arithmetic runs are exactly how mimalloc structures its per-page free lists) but the mechanism's natural target (the magazine-overflow free path, R24-5's 3.60× free-only gap, 61.5% overflow-attributable) does NOT satisfy its own contiguity precondition: the magazine is a LIFO stack in FREE-order, and `slots[0..FLUSH_N]` (the flushed 8) are arbitrary offsets, NOT offset-contiguous, so a `(first_off, count, stride)` run-descriptor cannot encode them without an O(n) offset-sort that would exceed the per-block savings. The M2 double-free guard (`AllocBitmap::mark_free`) cannot be eliminated for run-blocks (the bitmap is the only per-block free-state record when no node is materialized), collapsing the free-side win to just `Node::write_next` — the same "cheap hot-cache-line store" class R24-4 measured as a +14 Ir/block net REGRESSION to coalesce. The one genuinely new lever (none of the three prior NO-GOs touched it) is the ALLOC side: a contiguous run lets `drain_freelist_batch` skip the per-block `read_next` dependent load (the chain walk that path's own doc calls "irreducible, no way to hoist it" — true for a scattered list, FALSE for an arithmetic run).
    > - **Next trigger:** BOTH required — (a) R23-7's `dealloc_batch` promoted from P2/no-downstream-consumer (the ONLY shape with guaranteed contiguity, by `carve_batch` construction); the magazine-overflow path is explicitly OUTSIDE the conditional. AND (b) a Stage-1 Ir measurement on THAT consumer confirming the alloc-side `read_next` chain is the dominant remaining cost (the §4 judge is the instrument; run it ONLY after (a) fires).
    > - **Evidence:** `R25_8_RUN_ENCODED_FREE_BATCH_DESIGN.md` (full design doc, §3.1 the contiguity finding, §3.3 the double-free-boundary finding, §5 the verdict + triggers, §4 the isolated-victim-judge spec). Triggered by R25-3's NO-GO (`R25_3_FLUSH_N_SWEEP_GATE.md`) — the third NO-GO in this exact free-path/magazine-overflow region (after R24-3, R24-4).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `D14`.

15. ~~**R27-11 — reservation-only overflow tier for the small-segment pool
    (evaluated, NOT opened).**~~ **MOVED to `[L]` (task R29-3, #434) — trigger 2
    measured, does NOT fire; honest reject with evidence.**

    > **Current state**
    > - **Status:** CLOSED (R29-3, task #434) — trigger 2 measured and does NOT
    >   fire. Moved from `[D]` to `[L]` below (item 16) with the measured
    >   1.0-1.3% avoidable share as the documented reason.
    > - **Current number/verdict:** (1+2+3) avoidable = ~24K ns = **1.0-1.3%**
    >   of the segment-lifecycle cycle (across 2 saved runs); (4+5) irreducible
    >   page-fault cost = **98.7-99.0%**. Additionally, `MADV_DONTNEED` decommit
    >   costs ~196-217K ns — MORE than the entire avoidable overhead, so the
    >   reservation-only design would be a NET LOSS on Linux.
    > - **Evidence:** `docs/perf/R29_3_DECOMMIT_RESERVE_DECOMPOSITION_GATE.md`
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `D15`.

25. **R9-5 / R11-8 / R13-3 / R29-16 / R30-3 / R31-0 / R32-0 — `virgin-zero-skip`
    promotion decision — REOPENED: R30-3's NO-GO measured the wrong
    allocator layer (bare `AllocCore`, not the production `HeapCore`
    magazine). R31-0 (task #471) re-measured through the real production
    call chain (the BENEFIT side). R32-0 (task #490) closed the missing
    COST side (plain `alloc`, recycled `alloc_zeroed` cited from R31-0,
    `realloc`) in the SAME regime. Verdict: no blanket `production`
    promotion (data does not support one for the touch-heavy majority
    case), but a real, reproducible, mechanistically-explained win exists
    for a narrower touch-light/deferred-touch workload shape, and the
    worst-case cost on non-benefiting paths is confirmed negligible
    (~8% relative / ~1 ns absolute on the worst-case wall-clock cell) —
    still opt-in, pending explicit user sign-off for any composition
    change.**

   > **Current state**
   > - **Status:** REOPENED. R30-3 (task #452) built an activation-proven
   >   judge but drove it through a BARE `AllocCore` (`AllocCore::new()` +
   >   `core.alloc_zeroed`), never through `HeapCore`/`SeferAlloc`/a real
   >   `#[global_allocator]` — it measured the magazine-BYPASS substrate, not
   >   the actual `production + virgin-zero-skip` call chain
   >   (`HeapCore::alloc_zeroed` → `alloc_small_zeroed_via_magazine` → on a
   >   miss, `refill_magazine_slow_virgin`, which retains virginity across an
   >   entire freshly-carved MAGAZINE refill via `PerClass::virgin_mask` —
   >   see `tests/r13_3_magazine_virgin_hit_skips_zero.rs`). R30-3's own
   >   ~1-in-32 same-class-burst activation ceiling is a real, correctly
   >   diagnosed property of the bare-`AllocCore` FREE-LIST refill it used —
   >   it does not describe the magazine-backed production path, which was
   >   never exercised. R31-0 (task #471) rebuilt the judge through
   >   `HeapCore::alloc_zeroed` on freshly `HeapRegistry::claim()`'d heaps
   >   (never recycled) and measured 100% same-class-burst activation.
   > - **Current number/verdict:** Path-activation oracle (R31-0): **4/4
   >   retention-probe PASS** (per-size smoking-gun proof the magazine
   >   retains virginity across a refill, `dbg_tcache_virgin_mask`) + **24/24
   >   ON-binary activation cells PASS at 100.00% minimum** (both virgin and
   >   recycled scenarios, all 4 sizes × 3 touches). Native wall-clock: the
   >   `notouch` consumer category shows a **material, reproducible win of
   >   −89% to −98.6% across all 4 swept sizes**, stable in sign and rough
   >   magnitude across an independent repeat run — the cleanest measurement
   >   this layer permits, since it isolates the skipped `Node::zero` memset
   >   from page-fault noise. The `onebyte`/`full` touch categories remain
   >   SIGN-INCONSISTENT and noise-dominated (matching R30-3's own finding
   >   for its comparable touch-heavy cells) — no reproducible win there.
   >   Recycled (non-virgin control) scenario: small, sign-inconsistent
   >   deltas in both directions (7/12 ON-faster, 5/12 ON-slower) — no
   >   consistent regression reproduces R30-3's own noisy majority-direction
   >   finding on a differently-shaped recycled loop.
   > - **Verdict:** the `notouch` finding is a GO-supporting result for a
   >   NARROW, workload-shape-specific case (calloc'd buffers that are
   >   sparse or lazily touched) — **not** a blanket `production` promotion,
   >   since the touch-heavy majority case (a calloc'd buffer populated
   >   shortly after allocation) shows no reproducible win. Per this
   >   project's standing rule, no composition change was made without
   >   explicit user sign-off; the feature remains opt-in, now correctly
   >   characterized (genuinely ~100%-active on same-class bursts through the
   >   real production magazine, benefit concentrated in the
   >   touch-light/deferred-touch consumer shape) rather than the "structurally
   >   useless for any same-class burst" characterization R30-3 shipped.
   > - **Cost side (R32-0, task #490):** the BENEFIT side (above) was
   >   proven but the COST side — what does turning the feature ON cost on
   >   paths that collect NO benefit (plain `alloc`, recycled
   >   `alloc_zeroed`, `realloc`) — had never been measured, in violation of
   >   CLAUDE.md's same-workload-regime cost/benefit rule. R32-0 closed this
   >   gap at the SAME `HeapCore` layer/regime as R31-0. Source-confirmed
   >   (`heap_core_alloc.rs`/`heap_core_free.rs`/`heap_core_dealloc_batch.rs`)
   >   that every non-`alloc_zeroed` site the feature touches is a small,
   >   fixed, unconditional bitmask op (never a branch on content, never
   >   proportional to size); `realloc` itself has ZERO direct feature code
   >   (100% inherited from `alloc`/`dealloc`). Deterministic in-process gate
   >   (mean-of-15) could not resolve a signal this small against host noise
   >   (every cell flips sign run-to-run); a 20-pair wall-clock paired-AB via
   >   `paired-ab-runner.mjs` on the single worst-case cell (4 KiB
   >   recycled/steady-state-hit, 100% magazine-hit activation) DID resolve a
   >   real signal: t=-3.240 (crit=2.101), sign 17/20, **~8.2% relative /
   >   ~1 ns/round absolute cost, ON slower** — confirmed real against a
   >   same-vs-same control (t=0.101, noise). Recycled `alloc_zeroed` itself
   >   was NOT re-measured (R31-0 §3.2 already covers it: no material,
   >   consistent regression). **Verdict: GO on the cost side specifically —
   >   the worst-case cost (~8%) is two orders of magnitude smaller than the
   >   confirmed benefit (-89% to -98.6%)** — this does not change the
   >   blanket-promotion verdict above (R31-0's touch-heavy-majority gap is
   >   untouched by this finding) but removes cost as an open unknown for any
   >   future narrow-promotion decision. A known confound (`alloc_zeroed`'s
   >   magazine-hit arm pays an extra `stamp_segment_owner` call plain
   >   `alloc`'s hit arm does not, unrelated to `virgin-zero-skip`, filed as
   >   task #495) means R32-0's plain-`alloc` absolute-ns figures are not
   >   directly comparable to R31-0's `alloc_zeroed` absolute-ns figures —
   >   noted explicitly in R32-0 so this is not misread.
   > - **Confound resolved (R32-4, task #495):** the redundant
   >   `stamp_segment_owner` call was removed from
   >   `alloc_small_zeroed_via_magazine`'s magazine-hit arm after enumerating
   >   all three producers of a magazine-resident block and confirming none
   >   can place an unstamped segment's block there (same P4 guarantee plain
   >   `alloc`'s hit arm already relies on). Measured Ir saving: −12.00/hit
   >   (16-hit delta −192 Ir, WSL/callgrind, four plain-`alloc` kill-gate
   >   benches confirmed exactly flat). See
   >   `docs/perf/R32_4_ALLOC_ZEROED_MAGAZINE_HIT_STAMP_REMOVAL_GATE.md` and
   >   `docs/perf/R31_0_VIRGIN_ZERO_SKIP_PRODUCTION_LAYER_GATE.md`'s §9
   >   addendum (direction of bias: the confound was AGAINST the ON arm, so
   >   R31-0/R32-0's published GO verdicts are unaffected, if anything
   >   slightly conservative). R32-0's plain-`alloc` vs R31-0's `alloc_zeroed`
   >   absolute-ns comparability caveat above is now historical (described
   >   the pre-fix state at the time R32-0 was measured) — it is left
   >   as-is per the append-only convention, not deleted.
   > - **Next trigger:** if a future round wants to pursue promotion: (a) a
   >   caller-facing knob distinguishing sparse/lazily-touched calloc buffers
   >   from immediately-populated ones (§5's "recommended narrower framing" in
   >   the R31-0 report), since a blanket default would apply the proven
   >   `notouch` win uniformly to the touch-heavy majority where it does not
   >   reproduce; or (b) a larger sample count / quieter host to try to
   >   resolve the `onebyte`/`full` categories' sign-inconsistent noise into a
   >   real signal one way or the other. Cost is no longer a reason to defer
   >   (R32-0 confirms it negligible even in the worst-case arm).
   > - **Evidence:** `R9_5_VIRGIN_ZERO_SKIP_DESIGN.md` §11 (Stage 3, lines
   >   563–568); `R11_8_SMALL_VIRGIN_ZERO_SKIP_DESIGN.md` §8;
   >   `R13_3_VIRGIN_ZERO_SKIP_MAGAZINE_GATE.md` (original null finding);
   >   `R29_16_VIRGIN_ZERO_SKIP_CALLOC_GATE.md` (iai isolation §3 STILL VALID —
   >   3,067 vs 65,624 Ir, ~21.4×, confirms real skipped work, NOT a wall-clock
   >   speed claim; its own §4/§8 wall-clock portion is SUPERSEDED, kept
   >   append-only for history) + its summary CSV + raw logs;
   >   `R30_3_VIRGIN_ZERO_SKIP_NATIVE_GATE.md` (task #452, activation-proven
   >   but WRONG-LAYER judge — §8 dated correction now points to R31-0; its
   >   own Ir-level evidence, recycled-scenario, and lazy-commit-crossing
   >   discussions remain valid supplementary context) +
   >   `R30_3_VIRGIN_ZERO_SKIP_NATIVE_GATE_summary.csv` +
   >   `docs/perf/_raw_r30_3_off_eager.log` / `_raw_r30_3_on_eager.log` /
   >   `_raw_r30_3_off_lazy.log` / `_raw_r30_3_on_lazy.log` /
   >   `_raw_r30_3_off_eager_run2.log` / `_raw_r30_3_on_eager_run2.log`;
   >   **`R31_0_VIRGIN_ZERO_SKIP_PRODUCTION_LAYER_GATE.md`** (task #471, the
   >   corrected production-layer judge and the benefit-side operative
   >   verdict) + `R31_0_VIRGIN_ZERO_SKIP_PRODUCTION_LAYER_GATE_summary.csv` +
   >   `docs/perf/_raw_r31_0_off.log` / `_raw_r31_0_on.log` /
   >   `_raw_r31_0_off_run2.log` / `_raw_r31_0_on_run2.log`;
   >   **`R32_0_VIRGIN_ZERO_SKIP_COST_SIDE_GATE.md`** (task #490, the
   >   cost-side gate) + `R32_0_VIRGIN_ZERO_SKIP_COST_SIDE_GATE_summary.csv` +
   >   `docs/perf/_raw_r32_0_off.log` / `_raw_r32_0_on.log` /
   >   `_raw_r32_0_off_run2.log` / `_raw_r32_0_on_run2.log` /
   >   `_raw_r32_0_cost_probe_ab.log` / `_raw_r32_0_cost_probe_ab_same_vs_same.log`.
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `D25`.

26. **R12-9 — `small-segment-lazy-commit` (and the `alloc-lazy-commit` alias)
    deliberately left opt-in; deferral recorded only in R12-9 + a
    `Cargo.toml` comment, indexed nowhere until now.**

   > **Current state**
   > - **Status:** deferred promotion decision — deliberately NOT promoted;
   >   the decision EXISTS (unlike `virgin-zero-skip`'s never-run gate, item
   >   25) but was tracked only in `R12_9_PRIMORDIAL_LAZY_COMMIT.md` §6 and
   >   `Cargo.toml`, not in either index.
   > - **Current number/verdict:** R12-9 split the old `alloc-lazy-commit`
   >   into `primordial-lazy-commit` (GO, promoted into `production`) and
   >   `small-segment-lazy-commit` (explicitly NOT part of the
   >   recommendation). Stated reason: `small-segment-lazy-commit`'s
   >   decommit/recommit correctness surface on every pool eviction is
   >   "materially larger" than the primordial's one-time bootstrap
   >   reservation; R8-10 (task #223, `852828e`) measured
   >   empty→pool→reuse→refill cycles under this policy at 50–75× more
   >   commit/decommit syscalls before its admission-side fix. The fix is
   >   permanent, but the surface-size concern is qualitative, not a missing
   >   number — so this is a reasoned CONDITIONAL-keep-opt-in, not a
   >   never-decided gap.
   > - **Next trigger:** re-evaluate ONLY if a future round wants to quantify
   >   the net steady-state win/loss of `small-segment-lazy-commit` now that
   >   R8-10's admission fix is in place (the R8-10 regression was measured;
   >   the post-fix net effect on a long-lived small-segment churn workload
   >   was not).
   > - **Evidence:** `R12_9_PRIMORDIAL_LAZY_COMMIT.md` §6 (lines 231–238, the
   >   small-segment-lazy-commit exclusion bullet and the closing caveat: the
   >   sibling "full former `alloc-lazy-commit` behaviour" is "explicitly NOT
   >   part of this recommendation — its decommit/recommit correctness surface
   >   on every pool eviction remains materially larger and is left opt-in",
   >   followed by "This is a recommendation, not a decision — the orchestrator
   >   has NOT been asked to include `primordial-lazy-commit` in
   >   `production = [...]`"). [Sentence completed 2026-10-06, src-review round
   >   14 remediation R14-05, verified against the cited file's §6 lines
   >   231–238.]
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `D26`.

28. **R13-6 — `exact-span-large` CONDITIONAL-GO, not promoted; owner entry
    added R30-14 (task #463) to close a zero-owner gap `FEATURE_PROMOTION_STATUS.md`
    itself flagged.**

   > **Current state**
   > - **Status:** CONDITIONAL-GO, not promoted — R13-6 explicitly declined an
   >   unconditional GO. Previously tracked ONLY as a passing reference inside
   >   item 3's narrative (never as its own owned item) and in
   >   `docs/FEATURE_PROMOTION_STATUS.md`'s survey table — this is the first
   >   dedicated `OPEN_ITEMS.md` entry.
   > - **Current number/verdict:** the RSS win is real and large (15.8×→1.06×
   >   at 260 KiB, §2) and unregressed, but paired with `large-reserved-capacity`
   >   it is NET SLOWER than plain `production` on a doubling-cadence realloc
   >   workload — iai `realloc_grow`: **+102.3% instructions, +52.7% Estimated
   >   Cycles**, deterministic (§3.3) — which this project's own iai-authoritative
   >   policy treats as decisive over the smaller-magnitude wall-clock deltas.
   > - **Next trigger:** per R13-6 §7's own ordered list — (1) a follow-up
   >   investigating whether `LARGE_RESERVED_CAP_GROWTH_FACTOR` (fixed 2×) can be
   >   widened or made to compound across relocations, judged by the SAME
   >   pre-existing iai `realloc_grow` bench; (2) confirmation no
   >   `production`-shipped workload in this repo's own benches exhibits the
   >   doubling-cadence pattern at a user-visible scale; (3) cross-platform
   >   (real Linux/macOS, not just WSL2) confirmation the RSS win and the
   >   realloc regression hold their relative shape.
   > - **Evidence:** `R13_6_EXACT_SPAN_RESERVED_CAPACITY_PRODUCTION_GATE.md` §7
   >   (the CONDITIONAL-GO recommendation + the 3-condition GO path);
   >   `docs/FEATURE_PROMOTION_STATUS.md` (survey row).
   > - **Round 6 (2026-10-15):** R6-SEC-5 adds a new argument for promotion: without `exact-span-large` every Large ≥ SMALL_MAX reserves+commits in 4 MiB multiples (up to ~16× commit-charge amplification on Windows), on top of the hard 4095-live-Large limit → external abort. Evidence: `docs/agent_reviews_round6/api_security_review.md` R6-SEC-5 (R6-T08).
   > - **R6-T08 gate (2026-10-15, PR #44):** NO-GO on the pre-registered 8× bar. Linux runner, N × 260 KiB live: reserved address space per object A 8192 KiB vs B (`exact-span-large`) 4360 KiB (≈1.88×, not 8×); RSS identical; latency within ±6%; oracle `span_usable` 4194304 vs 270336. The remaining cost is the aligned reservation (A: 2 × SEGMENT of VA per object), not span rounding. Windows commit charge not measured. Follow-up trigger: measure the Windows commit axis, and evaluate trimming the aligned-reserve slack. Evidence: `docs/perf/R6_T08_LARGE_COMMIT_AMPLIFICATION_PREREG.md` §7, `docs/perf/r6_t08_runs/`.

51. **R828 — sefer-region structural levers (P-perf-1/2/4/5).**

   > **Current state**
   > - **Status:** measured, all DEFER except P-perf-2 (GO as opt-in).
   > - **Current number/verdict:**
   >   - **P-perf-1 (DenseRegion):** Iteration win is real (9.45× faster, 13.5µs vs 127.3µs mean per pass at 100k→10k live scale), churn regression is also real (2.9× slower, 60.8M vs 176.2M ops/sec). Tradeoff confirmed, not a free upgrade.
   >   - **P-perf-2 (batch/guard API):** Closure wrapper shows no reliable overhead vs manual guard (both single-digit-ns, within noise at this scale). One-shot penalty confirmed at 9.15× (materially smaller than the original audit's cited 31.6× or the first measurement attempt's DCE-inflated 59.3× — see report's zero-trust correction note). GO for opt-in convenience implementation; re-measure under a realistic workload before citing a multiplier in user docs.
   >   - **P-perf-4 (drop outside write-lock):** Real, large, reproducible benefit once the probe's race bug was fixed — contending reader blocked for the FULL baseline clear (~4,849.6ms mean) vs ~0.0019ms under two-phase. Semantic design questions (region_id/generation survival across the swap, panic safety, landing the fix inside `SyncRegion::clear()` itself) remain open and are the actual blocker for implementation, not the measurement.
   >   - **P-perf-5 (Sharding):** Not remeasured per task scope (defers to confirmed production bottleneck). Open design fork (Shape A vs B) unresolved.
   > - **Next trigger:** P-perf-1: production bottleneck on holey iteration identified; open design questions (handle identity, generic backing) resolved. P-perf-2: implementation task filed; naming convention decided; one-shot ratio re-measured under a realistic consumer workload. P-perf-4: region_id/generation survival + panic safety + landing-inside-`clear()` semantic design completed. P-perf-5: production bottleneck on concurrent readers identified; design fork resolved.
   > - **Evidence:** `docs/perf/R828_STRUCTURAL_LEVERS_GATE.md` (full report with verdicts and a zero-trust correction note documenting two methodology bugs found and fixed during review — a missing `black_box` that produced a fabricated "0ns/infinite speedup" result for P-perf-1, and a synchronization race that made the first P-perf-4 measurement meaningless); `docs/perf/_raw_r828_dense_iteration.log`, `R828_DENSE_ITERATION_summary.csv` (P-perf-1 data); `docs/perf/_raw_r828_batch_guard.log`, `R828_BATCH_GUARD_summary.csv` (P-perf-2 data); `docs/perf/_raw_r828_drop_outside_lock.log`, `R828_DROP_OUTSIDE_LOCK_summary.csv` (P-perf-4 data). Design docs: `docs/perf/SEFER_REGION_DENSE_AND_SHARDED_DESIGN.md`, `docs/perf/SEFER_REGION_BATCH_READ_API_DESIGN.md`. Harness commit: `54bfe96f7ae4649ae9813cc4b6908fae1d40aec0`.
   Full history: task #828 (this measurement round; no prior rounds). The harness's own first-draft measurement attempt (commit `efed284`, amended out) is not a valid citation — see the report's zero-trust correction note. **Task #832's closing review (`docs/reviews/2026-08-11-sefer-region-f1-f13-perf-closing-review.md`) found and fixed 8 label/attribution/wording defects in this item's own evidence** (report headers mislabeling constants/units, a backwards reading of the 8-reader contention data, R827's baseline arm conflating two costs F1 itself changed at once — since fixed with a third `shared_fetch_add` decomposition arm, a churn-mechanism attribution not exercised by the one-element workload measured, and 5 stale doc references) — **none of it changed any verdict above**, all four verdicts (DEFER/GO-opt-in/DEFER/DEFER) survive unchanged. One item from that review is deliberately NOT yet closed: **F-C8** — both this report and R827's cite a "derived by a small script" summary-CSV process, but no such script is committed anywhere in the tree (the probes' own printed summaries happen to make every cell independently checkable today, which is why no number was found wrong — but the reproducibility claim as stated is stronger than what's committed). Next trigger for F-C8: commit the ~30-line derivation script alongside the existing CSVs, or replace the "by a small script" phrasing in both reports with an accurate description of how the numbers are actually derivable (reading them off each probe's own raw-log summary section).

29. **R14-6 / R20-2 — `large-reserved-capacity` CONDITIONAL-GO, not promoted;
    owner entry added R30-14 (task #463) to close a zero-owner gap.**

   > **Current state**
   > - **Status:** CONDITIONAL-GO (R14-6 §5), contingent on `exact-span-large`
   >   (item 28); R20-2's later, more direct measurement found NO benefit on
   >   the specific axis it targeted. Previously tracked ONLY as a deferred
   >   growth-factor sub-finding inside item 8, never as its own owned item.
   > - **Current number/verdict:** R20-2's paired C1-vs-C4 comparison (§6.1)
   >   found `large-reserved-capacity`'s geometric growth headroom does **NOT**
   >   measurably reduce the medium→Large realloc-promotion cost on top of
   >   `medium-classes` alone (t=1.209 ≪ crit 2.101, sign test dead-even
   >   10/20) — **verdict NULL** for that specific axis, by mechanism (§6.2):
   >   `reserved_capacity` is set on the fresh Large segment AFTER the
   >   promotion memcpy already ran, so it structurally cannot cheapen that
   >   copy. Separately, `exact-span-large` (which this feature requires) DOES
   >   show a real, reproducible commit-charge win (~50.5→~23.9 MiB, §6.3) at
   >   identical hit rate — orthogonal to the realloc-time question, not
   >   invalidated by the NULL verdict.
   > - **Next trigger:** promotion is gated on `exact-span-large` (item 28)
   >   first clearing its own CONDITIONAL-GO path; even then, R20-2's NULL
   >   result means the specific "helps realloc-promotion cost" justification
   >   for `large-reserved-capacity` no longer applies — any future promotion
   >   case would need to rest on the commit-charge benefit alone (§6.3) or a
   >   different, unmeasured workload shape where the reserved headroom IS
   >   consulted before a promotion event.
   > - **Evidence:** `R14_6_ADAPTIVE_RESERVED_CAPACITY_GATE.md` §5 (original GO
   >   recommendation); `R20_2_C4_RESERVED_CAPACITY_HEADROOM_GATE.md` §6 (the
   >   NULL verdict + mechanism); `docs/FEATURE_PROMOTION_STATUS.md` (survey
   >   row).
   > - **R34-23 update (task #542):** a subprocess-isolated A/B on the
   >   `geometric_x2_4mib` realloc grow chain (64 B → 4 MiB, 16 doublings)
   >   found LRC does NOT improve in-place rate (path-activation oracle
   >   identical: 3 in-place + 13 declines per chain with and without LRC)
   >   and is 3.4× SLOWER (893 µs vs 261 µs median) — root cause: LRC implies
   >   `exact-span-large`, which shrinks initial `span_usable` from 4 MiB
   >   (SEGMENT-rounded) to page-exact, hurting large-cache reuse; the 4×
   >   reserved factor is outgrown within 2 doublings. **Verdict NO-GO for
   >   the geometric-realloc-grow axis** (consistent with R20-2's NULL for
   >   the promotion axis). See `R34_23_REALLOC_AND_VEC_GATE.md` §4.

30. **R14-5 — `large-cache-extended` CONDITIONAL-GO, not promoted; owner entry
    added R30-14 (task #463) to close a zero-owner gap. RE-VERIFIED R31-3
    (task #466): all six checkpoints still hold on current `HEAD`, A/B
    refreshed, two precondition gaps closed (N=1/2/4 timing, multi-heap RSS)
    — a promotion PROPOSAL now exists, pending explicit user sign-off.**

   > **Current state**
   > - **Status:** CONDITIONAL-GO (R14-5 §9), not promoted. R31-3 (task #466)
   >   independently re-verified all six R14-5 hardening checkpoints against
   >   present-day source, refreshed the turnover A/B, and closed the two
   >   precondition gaps a prior review named as missing (N=1/2/4
   >   narrow-working-set TIMING regression check, multi-heap RSS
   >   accounting) — both come back clean. A promotion PROPOSAL is now
   >   written (`R31_3_LARGE_CACHE_EXTENDED_REVERIFICATION_GATE.md` §5),
   >   explicitly NOT self-authorized, awaiting user sign-off.
   > - **Current number/verdict:** all six of R14-5's required hardening items
   >   STILL hold on current `HEAD` (budget-vs-materialisation ordering
   >   fixed, unchanged; finite default budget mechanism unchanged — the
   >   NUMERIC value moved 5x/1280 MiB → 1x/256 MiB per R17-9, already
   >   disclosed, confirmed current; N=1/2/4 hit-path and mixed-size/FIFO
   >   correctness tests still pass; the turnover-profile A/B REPRODUCES on
   >   current code at the current 256 MiB default, t=127.776 n=20 sign
   >   20/20, mechanism confirmed 33.3%→100%). NEW evidence (R31-3): the
   >   N=1/2/4 narrow-working-set TIMING question R14-5 §4 deferred is now
   >   measured — NO regression found; the extended cache measured FASTER at
   >   every N (t=7.1-17.8, sign 19-20/20), mechanistically explained by the
   >   base cache's own FIFO-eviction-and-refill cost during materialisation,
   >   not the wider scan bound itself. NEW evidence (R31-3): multi-heap RSS
   >   accounting at 1/8/32 concurrently-claimed heaps confirms the finite
   >   256 MiB default bounds per-heap retention with EXACT linear scaling
   >   (no shared/amortized-state surprise in the measured workload shape) —
   >   ~248 MiB/heap capped (ON) vs ~432 MiB/heap unbounded (OFF).
   > - **Next trigger:** R31-3's own §5 proposal — user explicit sign-off on
   >   promoting `large-cache-extended` (with its current, unchanged 256 MiB
   >   default budget), coordinated with R31-9/#473's `Profile` API rework
   >   (a named `Profile` variant may be the cleaner integration point than a
   >   blanket `production` composition change, since R13-8's static-live-set
   >   no-benefit caveat still applies) — if accepted, `npm run bench:table` +
   >   `npm run iai` must be re-run and committed in the SAME PR per
   >   CLAUDE.md's composition-change rule.
   > - **R31-9/task #473 update (2026-07-30):** `Profile`'s rework reserved,
   >   but deliberately did NOT implement, exactly the integration point this
   >   note anticipated — `LargeCachePolicy` is `#[non_exhaustive]` with a
   >   documented (not-yet-added, not-constructible) slot for a future
   >   `large-cache-extended`-backed variant, so if/when this item's sign-off
   >   trigger fires, it slots into that ONE axis without touching
   >   `SmallPoolPolicy` or requiring a `production` composition change. The
   >   user sign-off itself is still pending — this item stays open.
   > - **Evidence:** `R14_5_LARGE_CACHE_EXTENDED_HARDENING_GATE.md` §9 (the
   >   original CONDITIONAL-GO + the explicit GO condition);
   >   `R31_3_LARGE_CACHE_EXTENDED_REVERIFICATION_GATE.md` (the re-verification
   >   + refreshed A/B + two new regression gates + the promotion proposal) +
   >   its summary CSV + 9 raw logs; `docs/FEATURE_PROMOTION_STATUS.md`
   >   (survey row, not yet updated by R31-3 — a follow-up if promotion is
   >   accepted).

   > **CORRECTION — 2026-08-02 (task #489, ledger reconciliation after tasks
   > #487/#488): the N=1/2/4 narrow-working-set TIMING finding cited above
   > ("NO regression found ... extended cache measured FASTER") is INVALID
   > and its verdict is now the OPPOSITE — NO-GO. Do not read the paragraph
   > above as current evidence for that sub-question; this note supersedes
   > only the narrow-timing sub-finding, nothing else in this item's card.**
   > An independent review found the workload behind that finding
   > (`examples/_shared/r31_3_large_cache_extended_narrow_ab_workload.rs`)
   > had two defects, fixed in commit `ac7845d` (task #487): (1) a hardcoded
   > `2 * 1024 * 1024usize` segment constant claimed to equal
   > `SegmentLayout::SEGMENT` when the real constant is 4 MiB, silently
   > halving every one of the 9 materialisation-burst sizes; (2) no in-run
   > materialisation oracle — the ON arm's claim of having actually
   > widened to 40 slots was never checked inside the timed run itself, a
   > CLAUDE.md R30-8 path-activation-oracle violation. Fixing the oracle
   > surfaced a third defect: under the original 256 MiB default budget,
   > the ON arm's materialisation sizes (corrected to real 4 MiB units)
   > individually exceeded the budget for 3 of 9 sizes, so the ON arm never
   > actually widened to 40 slots at all — it silently measured the SAME
   > 8-slot code path as OFF. This is also why the previously-unexplained
   > `segments_reserved_total` contradiction (10 OFF vs 14 ON at N=4, flagged
   > by the R31/R32 review §3.2 "Ошибка 3") existed: a budget-rejection-driven
   > admission divergence between arms, not a real mechanism — task #488
   > (commit `4f89723`) proved this empirically: with the corrected workload,
   > `segments_reserved_total` grows by an IDENTICAL, hard-asserted delta
   > (exactly `MATERIALIZE_N`=9) in both arms at every N; the contradiction
   > does not reproduce. Task #488 then re-derived the narrow-timing verdict
   > from scratch, in matched state, with two complementary measurements:
   > (a) real-process A/B (`SeferAlloc` global allocator, n=20 paired
   > A/B/B/A) at N=1/2/4 — ON is measurably, reproducibly SLOWER at every N
   > (t=-11.6/-7.8/-13.5, all past crit=2.101, clean same-vs-same noise-floor
   > controls); (b) a decomposed scan-isolation microjudge (bare `AllocCore`,
   > worst-case fixed scan position, 8 vs 40 slots, cache-hit oracle) isolates
   > the `alloc_large` best-fit scan loop itself and shows a 5.01x ns/round
   > ratio (79.7 ns @ 8 slots vs 399.3 ns @ 40 slots, n=20 paired, t=-29.3).
   > **Verdict: NO-GO for "the widened O(40) scan bound is free/negligible
   > on a narrow working set"** — a real, reproducible, matched-state-proven
   > cost exists, small in absolute per-operation terms (order 100-500 ns per
   > alloc+dealloc pair at these N) but not noise. This does NOT touch or
   > reopen the turnover-win finding elsewhere in this same card (hit rate
   > 33.3%→100%, t=127.776, sign 20/20) — that used a different, unmodified
   > harness (`examples/paired_ab_large_cache_extended_{off,on}.rs`) never
   > touched by tasks #487/#488, and stands unaffected. This item's overall
   > **Status stays CONDITIONAL-GO / not promoted** (unchanged) — the
   > promotion sign-off this item's "Next trigger" names must now weigh a
   > confirmed narrow-working-set cost, not the withdrawn "free" claim. Full
   > re-derivation: `R31_3_LARGE_CACHE_EXTENDED_REVERIFICATION_GATE.md` §3.4
   > (documents the task #487 workload defects) and §8 (task #488's full
   > matched-state re-measurement, mechanism explanation, and verdict).
   > Follow-up promotion-policy work (how to weigh this cost against the
   > turnover win) is tracked separately as task #491, not by this item.
   >
   > **Merge note:** this correction also folds in and closes out the older,
   > separate `[L]` item 7 below ("R14-5 §4 — dedicated timing gate for
   > O(40) vs O(8) ... deferred, low-priority, no number attached yet"),
   > which asked for exactly the number this correction now supplies. The
   > two entries had drifted out of sync — item 30 (this one) read as
   > CLOSED with a "FASTER" number while item 7 still read as DEFERRED with
   > "no number attached yet" — a ledger contradiction identified by the
   > 2026-07-31 R31/R32 readonly review §4 ("P2: привести open-item ledgers
   > к единому состоянию") and task #489. Item 7 is left in place below,
   > struck through, per this file's append-only convention (see rule 2:
   > "Do NOT delete the entry"), pointing back here as the single current
   > source of truth for this question.

   > **UPDATE — 2026-08-02 (task #491): named opt-in policy shipped
   > (`LargeCachePolicy::DiverseTurnover`); process-wide retention story
   > resolved as DOC-ONLY, not a shared-budget mechanism.**
   > Two blockers were named for this item's promotion question: (1) the
   > scan-cost question (resolved NO-GO by task #488, folded in above), and
   > (2) the per-heap-not-process-wide RSS retention question. Task #491
   > closes (2) and ships the policy scaffolding this item's own "Next
   > trigger" anticipated, WITHOUT changing `production`'s composition or
   > `Profile::DEFAULT` (both remain untouched — this is additive):
   > - **Process-wide retention decision: DOC-ONLY (option 3b from the
   >   task brief), not a shared-budget mechanism (option 3a).** A
   >   process-wide shared budget was weighed and explicitly declined: it
   >   would be a brand-new cross-heap synchronization point on a path that
   >   has none today (the R17-9 design note in
   >   `src/alloc_core/config/large_cache_config.rs` already rejected this same
   >   option for the same reason when the 256 MiB default was chosen), and
   >   its own contention/coordination cost would itself need a real
   >   multi-thread A/B under genuine concurrent pressure before it could
   >   be trusted — a second gate-report-sized undertaking with no standing
   >   evidence yet to justify building speculatively, per this item's own
   >   evidence-first discipline. Building it "just in case" without that
   >   evidence would be exactly the kind of half-built, unmeasured
   >   mechanism CLAUDE.md's phased-delivery rules warn against. Instead,
   >   the linear per-heap worst case (`N heaps × 256 MiB`) is now stated
   >   explicitly, inline, everywhere a caller would encounter this policy
   >   before choosing it: `LargeCachePolicy::DiverseTurnover`'s own doc
   >   comment (`src/alloc_core/config/profile.rs`), the `Profile` module doc's
   >   new R31-3/task #491 section, and README's Named-profiles table —
   >   each states the 32-heap ≈ 7.75 GiB worst case by name, not just "no
   >   multi-heap RSS blow-up" (this item's own filed concern about R31-3's
   >   original phrasing being too soft).
   > - **Named opt-in policy:** `LargeCachePolicy::DiverseTurnover` (the
   >   filer's suggested name, unchanged) added to the existing
   >   `#[non_exhaustive]` `LargeCachePolicy` enum
   >   (`src/alloc_core/config/profile.rs`) — requires `large-cache-extended`
   >   compiled in to have any runtime effect (a `Profile` axis value
   >   cannot itself select a compile-time Cargo feature); without that
   >   feature, resolves byte-identical to `Default`. Its own doc comment
   >   states all three costs/benefits together (turnover win — §2; narrow
   >   cost — §8; per-heap-not-process-wide retention — §4), per this
   >   item's and CLAUDE.md's same-regime cost/benefit discipline. `#[non_exhaustive]`
   >   is preserved for a genuinely new axis point going forward.
   >   `production`'s feature list and `Profile::DEFAULT` are unchanged —
   >   this does not reopen or resolve this item's own promotion question,
   >   which stays CONDITIONAL-GO / not promoted, pending the SAME explicit
   >   user sign-off this item's "Next trigger" already named.
   > - **Test coverage:** `tests/profile.rs` extended from a 2×3 to a 2×4
   >   axis cross-product (`all_axis_combinations_resolve_independently`)
   >   plus a new dedicated test
   >   (`diverse_turnover_without_the_feature_matches_default`) proving the
   >   feature-OFF byte-identical-to-`Default` contract holds.
   > - **What was NOT done, and why:** the O(40) scan LAYOUT itself
   >   (compact occupancy bitmap / size-ordered index) was explicitly out
   >   of scope for this task (separate, already-filed backlog item —
   >   `docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md` finding F8,
   >   task #503) — this task is POLICY (when/how a user opts in), not
   >   scan-structure redesign.
   > - **Files:** `src/alloc_core/config/profile.rs` (`LargeCachePolicy::DiverseTurnover`
   >   + module-doc section), `tests/profile.rs` (2×4 cross-product +
   >   feature-OFF-parity test), `README.md` (Named-profiles table +
   >   DiverseTurnover disclosure paragraph), this entry.

31. **UNVERIFIED-BY-ME findings from the Round 30 full independent review
    (`docs/reviews/2026-07-30-r30-full-review.md` §5, P2-3 through P2-11) —
    measurement-methodology defects in Round 30's own gate reports and
    process docs, filed 2026-07-30 during the same round's P1 review-response
    task, not independently re-verified before filing.**

   > **Current state**
   > - **Status:** filed, not fixed or independently re-verified — flagged
   >   here at the review's own confidence/severity for a future round to
   >   check and either action or dismiss, mirroring the exact "filed, not
   >   fixed" pattern `docs/CORRECTNESS_OPEN_ITEMS.md` item 5 (and its
   >   sibling item 8, filed the same day for this review's P2-1/P2-2) uses
   >   for the correctness-side counterpart.
   > - **Current number/verdict:** nine sub-findings, as the review's own §5
   >   states them (this entry restates, does not re-derive):
   >   - **P2-3** — `R30_6_LARGE_CACHE_HEADROOM_AB_GATE.md` §0.1's idle-RSS
   >     claim ("`rss_idle_kib - rss_burst2_kib` is 0 or within single-digit
   >     KiB noise in every row") is false as written for all 36 CSV rows per
   >     the review's recomputation (`|rss_idle - rss_burst2|` ranges 16-28
   >     KiB at 1 thread up to 756-848 KiB at 32, plus one row the review
   >     reports as −1,574,932 KiB) — the review states the comparison is
   >     structurally wrong (`burst2` is measured AFTER the idle window, so a
   >     difference is expected) and that the claim the report actually wants
   >     (`rss_idle - rss_burst1 == 0`) IS satisfied in 33/36 rows per its
   >     recomputation. The review states the finding is right, only the
   >     cited arithmetic is not.
   >   - **P2-4** — R30-6's raw log row `67108864,64,32,2`
   >     (`rss_burst1_kib=1,580,920`, `rss_idle_kib=424`) is, per the review,
   >     a physically impossible sample (a 32-thread process cannot drop to
   >     424 KiB RSS across a 1.2s sleep) that is neither excluded nor
   >     flagged in the report; the review notes medians protect the §0.1
   >     headline so no conclusion changes, but suggests a sanity assertion
   >     in the harness.
   >   - **P2-5** — R30-6's headline ("64 MiB preserves the FULL measured
   >     hit-rate benefit... while RSS retention drops... ~7x smaller") per
   >     the review joins two findings from workloads at different cache
   >     occupancy (hit-rate parity measured at 48 MiB/burst, below where
   >     64 MiB's cap binds at all; the ~7x RSS saving is R29-13's, measured
   >     at 272 MiB/burst, where the cap DOES bind and hit-rate cost is
   >     unmeasured) — the review states the report body itself is honest
   >     about this, but that `Profile::Balanced`'s/`Profile::Throughput`'s
   >     shipped doc comments (`src/alloc_core/config/profile.rs:38-45,68-84`) and
   >     the README profile table carry the headline without the regime
   >     caveat.
   >   - **P2-6** — per the review, `Profile::Throughput`'s doc comment cites
   >     its "~22%" win but has no pointer to
   >     `R30_7_SERVER_SHAPED_THROUGHPUT_PROFILE_AB_GATE.md`'s null result
   >     from the SAME task/commit (README does disclose it; the API doc a
   >     caller reads at the call site does not, per the review).
   >   - **P2-7** — the review states `.github/workflows/ci.yml`'s `clippy`
   >     job header comment claims the `check-matrix` job would independently
   >     catch clippy-step drift, but `run-check-matrix.mjs`'s `--kind`
   >     filter excludes every `clippy` row by construction, so per the
   >     review no CI mechanism actually asserts the five hand-transcribed
   >     clippy steps match the manifest (local `npm run check` does, per
   >     the review's own reading of `check-all.mjs`).
   >   - **P2-8** — the review states
   >     `docs/design/R30_10_MEASUREMENT_HOOK_ISOLATION_DESIGN.md` §2.1's
   >     "160 total hooks" / §2.3's "all 160 hooks" is the CLASSIFIED total
   >     (`PURE_OBSERVERS` + `SAFE_MUTATORS` + `UNSAFE_HOOKS`) excluding the
   >     safe-and-`bench-internals`-gated hooks; the review's own Python
   >     reproduction of the tripwire's scanner over `src/`+`crates/` found
   >     179 total `pub fn dbg_*`/`pub unsafe fn dbg_*` definitions, and a
   >     "139 files touch all three buckets" figure the review recomputed as
   >     151. The review notes both discrepancies understate R30-10's own
   >     relocation-cost estimate, so its NO-GO decision is safe either way.
   >   - **P2-9** — the review states R30-14's landing commit message
   >     (`4c52c26`) claims removed OPEN_ITEMS.md lines are "byte-identical"
   >     to `OPEN_ITEMS_ARCHIVE.md` §A13, but its own diff of the 16 removed
   >     lines against the archive found none byte-identical anywhere; the
   >     review states the SUBSTANCE does hold (every load-bearing fact it
   >     checked is present in the archive and/or the rewritten card) — a
   >     wording defect in a commit message, not lost history, per the
   >     review.
   >   - **P2-10** — the review states
   >     `R30_6_LARGE_CACHE_HEADROOM_AB_GATE_summary.csv`'s `commit_sha`
   >     column holds a prose placeholder ("<see report header, this file is
   >     committed alongside...>") rather than the actual SHA, defeating the
   >     summary-CSV rule's point (a script should not need to parse prose);
   >     the review notes the report header itself does carry the real SHA
   >     (`97c2f07`, via follow-up `1272a52`), so this is a one-token fix.
   >   - **P2-11** — the review states `R30_7_SERVER_SHAPED_THROUGHPUT_PROFILE_AB_GATE.md`
   >     §0/§6 say "20 pairs, 40 process launches" when the raw log contains
   >     80 launches per comparison (40 per arm) — its sibling `R30_6_...`
   >     §1.6 states the equivalent correctly ("20 pairs = 80 process
   >     launches"); plus two smaller non-functional inaccuracies the review
   >     names in the same bullet (`scripts/check-matrix.mjs`'s JSDoc
   >     `@property` type not matching its actual object shape; a note that
   >     `R30_10_...`'s `awk` reproduction commands did reproduce correctly).
   > - **Next trigger:** independent re-verification of each sub-finding
   >   against its cited source (raw logs/CSVs for P2-3/P2-4/P2-8/P2-11, the
   >   cited `src/`/doc files for P2-5/P2-6, `ci.yml`/`run-check-matrix.mjs`
   >   for P2-7, the commit diff for P2-9, the CSV file directly for P2-10),
   >   then either apply the review's suggested fixes (each stated inline in
   >   the review's §5) or record a reasoned dismissal, in a future round.
   >   None of these block or change any P0/P1 verdict from Round 30 — the
   >   review's own text states none of the eleven P2s "threatens
   >   correctness."
   > - **2026-07-30 update (R31-12, task #476):** P2-3, P2-4, and P2-10
   >   independently RE-VERIFIED (not merely re-stated) against the raw
   >   sources and REPAIRED. P2-3: confirmed `rss_idle_kib - rss_burst2_kib`
   >   is `0` in **0 of 36 rows** (the wrong column pair, structurally —
   >   `burst2` is sampled after the idle window); confirmed the intended
   >   `rss_idle_kib - rss_burst1_kib` claim IS exact in **33 of 36 rows**.
   >   P2-4: confirmed row `67108864,64,32,2` is the ONLY row failing a
   >   `rss_burst1 - rss_idle <= rss_burst1/10 + 4096` sanity bound (drop of
   >   ~1.58 GiB across a pure-idle window with zero deallocation activity);
   >   confirmed excluding it changes no §0.1 headline (`burst2_hits_sum`
   >   median unchanged, 256 either way). P2-10: confirmed and fixed — the
   >   summary CSV's `commit_sha` header now reads the actual landing SHA
   >   (`97c2f07b`). All three repairs are append-only additions to
   >   `R30_6_LARGE_CACHE_HEADROOM_AB_GATE.md` §8 (new), derived by the
   >   checked script `scripts/r31_12_repair_r30_6_data.mjs`, not
   >   hand-transcribed. P2-5 independently RE-VERIFIED as accurate (see
   >   item 27's narrowed parity claim below, same task) — its stated fix
   >   (add the regime caveat to `Profile::Balanced`'s/`Profile::Throughput`'s
   >   doc comments in `src/alloc_core/config/profile.rs`) is NOT applied by this
   >   task (measurement/docs-only per this task's own scope; `profile.rs`
   >   is mid-rework under R31-9/task #473, which is the more coordinated
   >   landing point for that specific doc-comment edit — flagged as an
   >   explicit input to that task, not left silently unowned). **UPDATE
   >   (2026-07-30, R31-9/task #473): applied.** `Profile::Balanced`/
   >   `Profile::Throughput` no longer exist (split into `SmallPoolPolicy` /
   >   `LargeCachePolicy` axes); the regime caveat now lives on
   >   `LargeCachePolicy::Trimmed64MiB`'s doc comment, the axis value that
   >   replaced the old bundled 64 MiB setting. P2-6 through
   >   P2-9, P2-11 remain unverified by this task — still open for a future
   >   round per the original "Next trigger" above.
   > - **Evidence:** `docs/reviews/2026-07-30-r30-full-review.md` §5 (P2-1
   >   through P2-11 in full; P2-1/P2-2 filed separately in
   >   `docs/CORRECTNESS_OPEN_ITEMS.md` item 8 as the correctness-side
   >   counterpart, per this file's own scope boundary with that sibling
   >   index) — the review's own text is the only source cited here for the
   >   unverified sub-findings; P2-3/P2-4/P2-5/P2-10 additionally cite
   >   `R30_6_LARGE_CACHE_HEADROOM_AB_GATE.md` §8 (the 2026-07-30 addendum)
   >   and `scripts/r31_12_repair_r30_6_data.mjs` as independent verification.

**(Item 32 — the "wrong allocator layer" defect class — moved to "Recently resolved" below by task #1143, 2026-08-19, per R34-24: it was fully CLOSED with "Next trigger: none" but had been left in this active `[D]` tier with no closure pointer. Full text preserved there, inline, rather than in a new `docs/perf/OPEN_ITEMS_ARCHIVE.md` section — that file is out of this task's declared edit scope.)**

33. **[T, filed 2026-07-31, UNVERIFIED-BY-ME findings from the Round 31 full
    independent review (`docs/reviews/2026-07-31-r31-full-review.md` §7
    P2-1, P2-2, P2-3, P2-7, P2-8, P2-9, P2-10)]** The following seven P2
    findings were NOT independently re-verified before filing — flagged
    here at the review's own confidence/severity, for a future round to
    check and either action or dismiss, per this file's own convention
    (item 31 above is the direct precedent for this exact "filed, not
    fixed" pattern, one round earlier).

   > **Current state**
   > - **Status:** filed, not fixed or independently re-verified.
   > - **Current number/verdict:** seven sub-findings, as the review's own
   >   §7 states them (this entry restates, does not re-derive):
   >   - **P2-1** — R31-0's summary CSV is structurally ragged: 49 rows with
   >     24 fields under a single 24-column header, but 4 `retention` rows
   >     with only 16 fields interleaved mid-file with no section marker
   >     (the review's own `awk -F',' '{c[NF]++}'` recount) — `fmtRetention`
   >     emits against a `RETENTION_HEADER` constant defined in
   >     `scripts/r31_0_summary.mjs` but never actually written to the file,
   >     so a standard CSV reader mis-keys the 4 retention rows (e.g.
   >     `expected_hits` reads as `true`). Suggested fix per the review: emit
   >     two files, write the second header line, or pad to the wide schema.
   >   - **P2-2** — R31-0's CSV publishes a knowingly-vacuous statistic
   >     without marking it: all 24 OFF-binary rows carry `mean_act_pct`/
   >     `min_act_pct` of 100.00 or 0.00, derived from a counter the report's
   >     own §2.2 proves is never incremented on the OFF binary at all; only
   >     the separate `oracle=NA` column signals this, so a script reading
   >     just the percentage columns sees a meaningless "100% activation."
   >     Suggested fix per the review: emit `NA` in those two columns on the
   >     OFF arm too.
   >   - **P2-3** — R31-0 §3.3 cites four specific wall-clock percentages
   >     from a third, uncommitted, unreproducible ad-hoc re-run ("landed in
   >     the same −91%/−97%/−99%/−99% range"), explicitly labelled
   >     "corroborating, not part of the cited evidence set" — the review
   >     calls this honest (materially better than the R29-3 pattern
   >     CLAUDE.md's R30-9 rule was written against) but still four numbers
   >     in the report with no committed artifact behind them. Suggested fix
   >     per the review: commit the log, or drop the figures and keep only
   >     the qualitative statement.
   >   - **P2-7** — R31-1 misattributes "36 rows" to R30-6's own committed
   >     CSV ("confirmed directly by R30-6's own committed CSV... in every
   >     one of its 36 rows") when R30-6's committed CSV has 12 section-1
   >     data rows (each a median of 3 reps); the 36 rows live in the RAW
   >     LOG, which `scripts/r31_12_repair_r30_6_data.mjs:56` correctly cites
   >     as "36 rows in R30-6 raw log" — the claim is true of the raw log,
   >     wrong about the artifact named in R31-1's prose. Suggested fix per
   >     the review: cite the raw log, or say "12 CSV rows / 36 underlying
   >     arms."
   >   - **P2-8** — a unit error inside R31-3's summary CSV: one row's note
   >     reads "3280892/8 = ~410 MiB/heap" for a `rss_post_kib_per_heap`
   >     value of 410,112 — which is 400.5 MiB, not ~410 MiB (KiB
   >     misread as MiB in the note string); its two sibling rows
   >     (threads=1 "~403 MiB", threads=32 "~400 MiB") are correct per the
   >     review. Exactly the data-hygiene class R31-12/item 27 spent Round
   >     31 repairing in R30-6's report.
   >   - **P2-9** — immutable source identity is produced AFTER measurement
   >     in all four R31 gate reports (each cites its own landing commit
   >     SHA; all four provenance JSONs record `git_dirty: true` against the
   >     pre-task base) — the review states CLAUDE.md's R30-9 point 7
   >     requires the identity to be produced BEFORE measurement, from
   >     something that exists AT measurement time, and a landing commit
   >     assembled after the fact assumes without proving that the measured
   >     working tree equals the eventually-committed tree. The review calls
   >     this a round-wide inherited pattern, strictly stronger than the
   >     R27-3/R27-4 baseline the original rule was written against.
   >     Suggested fix per the review: one `git write-tree` (or `git diff |
   >     sha256sum`) immediately before each measurement run, cited alongside
   >     the landing SHA.
   >   - **P2-10** — intra-round doc drift: R31-2's own NEW comments
   >     reference `Profile::Throughput` (`Cargo.toml:1792`,
   >     `docs/perf/OPEN_ITEMS.md:123` as it existed when R31-2 landed),
   >     which R31-9 removed later in the SAME round — a fresh stale
   >     reference introduced and then outdated within one round, not
   >     inherited debt (the review separately notes `Cargo.toml:1774`
   >     carries the same stale reference inherited from R30-7). Cosmetic
   >     per the review.
   > - **Next trigger:** independent re-verification of each sub-finding
   >   against its cited source (the raw CSV files directly for P2-1/P2-2/
   >   P2-8, the report prose + raw logs for P2-3/P2-7, the provenance JSONs
   >   + `git log` for P2-9, `Cargo.toml`/`OPEN_ITEMS.md` grep for P2-10),
   >   then either apply the review's suggested fixes or record a reasoned
   >   dismissal, in a future round. None of these change any Round 31
   >   P0/P1 verdict per the review's own text (§0: "nothing shipped a wrong
   >   number").
   > - **Evidence:** `docs/reviews/2026-07-31-r31-full-review.md` §7 P2-1,
   >   P2-2, P2-3, P2-7, P2-8, P2-9, P2-10 (the review's own text is the
   >   only source cited here — this entry is a filing, not an independent
   >   confirmation). P2-4 through P2-6, P2-11, P2-12 are filed separately
   >   in `docs/CORRECTNESS_OPEN_ITEMS.md` item 9 as the correctness-side
   >   counterpart (P2-6 fixed directly, not filed), per this file's own
   >   scope boundary with that sibling index.
   > - **2026-07-31 update (R31-14a, task #483): P2-1, P2-2, P2-8, P2-10
   >   independently RE-VERIFIED (not merely re-stated) against the actual
   >   committed files and REPAIRED.**
   >   - **P2-1** — confirmed exactly: `awk -F',' '{c[NF]++}'` over
   >     `R31_0_VIRGIN_ZERO_SKIP_PRODUCTION_LAYER_GATE_summary.csv` before any
   >     edit reproduced 49 rows at 24 fields + 4 rows at 16 fields;
   >     confirmed in `scripts/r31_0_summary.mjs` that `RETENTION_HEADER` was
   >     defined but never written. Fixed by routing the 4 retention rows to
   >     their own file (`..._retention.csv`, under `RETENTION_HEADER`)
   >     instead of interleaving them into the 24-column file. Re-running the
   >     script against the already-committed raw logs (no re-measurement)
   >     regenerated both files; the script's own hard-assert (all 4
   >     `notouch`/virgin headline deltas within 0.1pp of the published
   >     report) PASSED — no data value changed. Dated correction appended to
   >     `R31_0_VIRGIN_ZERO_SKIP_PRODUCTION_LAYER_GATE.md` §7.
   >   - **P2-2** — confirmed exactly: the report's own §2.2 states
   >     `SMALL_ZERO_PASS_CALLS` is never incremented on the OFF binary; the
   >     pre-fix CSV's 24 OFF-binary rows nonetheless carried numeric
   >     `mean_act_pct`/`min_act_pct` (100.00 or 0.00) with only `oracle=NA`
   >     signaling the vacuity. Fixed in `scripts/r31_0_summary.mjs`:
   >     `fmtVirginRecycled` now emits `NA` in both columns whenever
   >     `oracle == "NA"`; all 24 ON-binary rows are unchanged. Same dated
   >     correction, `R31_0_..._GATE.md` §7.
   >   - **P2-8** — confirmed exactly: 410,112 KiB / 1024 = 400.5 MiB, not
   >     ~410 MiB; the CSV row's note string self-contradicted ("~410 MiB/heap
   >     (400.5 rounded)"). The report body itself (§4.2 table, §4.3 trend)
   >     already stated 400.5 MiB correctly — only the CSV note string was
   >     wrong. Fixed: the note string corrected in
   >     `R31_3_LARGE_CACHE_EXTENDED_REVERIFICATION_GATE_summary.csv` with an
   >     inline `CORRECTED 2026-07-31` marker (the `value`/`unit` columns were
   >     always correct, unchanged); dated correction also appended to
   >     `R31_3_LARGE_CACHE_EXTENDED_REVERIFICATION_GATE.md` §7.
   >   - **P2-10** — confirmed, with corrected scope: `grep -rn
   >     "Profile::Throughput" Cargo.toml docs/perf/OPEN_ITEMS.md` found the
   >     two live/prescriptive mentions the review named
   >     (`Cargo.toml:1792`/`1774`, `OPEN_ITEMS.md`'s item-13 "Next
   >     trigger"/dated-addition text) plus several MORE mentions inside this
   >     file's own already-dated historical narrative blocks (items 26/27's
   >     "Current state" quoting past report text, item 33's own restatement
   >     of the review) — those are legitimately preserved history describing
   >     what was true when written, not live stale references, and are left
   >     as-is. Fixed the two live spots: both `Cargo.toml` comments
   >     (R30-7's original + R31-2's own new one) now name
   >     `SmallPoolPolicy::Throughput`/`LargeCachePolicy::Trimmed64MiB` with
   >     an inline correction note; item 13's "Next trigger" and its R31-2
   >     dated-addition text similarly corrected in place (this file is an
   >     explicitly mutable living index per this file's own convention, so
   >     no dated-addendum gate-report ceremony was needed here — a direct
   >     in-place fix with a one-line "corrected" note was sufficient, same
   >     treatment R31-9 already gave this file's item 26/27 blocks for the
   >     identical rename). P2-3, P2-7, P2-9 remain open for a future round
   >     (tracked as task #484).
   > - **2026-07-31 update (R31-14b, task #484): P2-3, P2-7 independently
   >   RE-VERIFIED (not merely re-stated) against the actual committed
   >   reports and REPAIRED. P2-9 remains open (out of this task's assigned
   >   scope — task #484 was scoped to P2-3, P2-4, P2-5, P2-7, P2-11, P2-12
   >   only).**
   >   - **P2-3** — confirmed exactly: `docs/perf/R31_0_VIRGIN_ZERO_SKIP_PRODUCTION_LAYER_GATE.md`'s
   >     pre-fix §3/§5 prose cited four specific figures
   >     ("−91%/−97%/−99%/−99%") from a third ad-hoc re-run explicitly
   >     labelled "not saved as a cited raw log"; confirmed no such raw log
   >     exists alongside the two already-committed `_run2` pairs. Committing
   >     a log for a run that was never saved is not possible after the fact
   >     without re-measuring (which would produce a fourth number, not
   >     recover the original third run), so the qualitative-statement path
   >     was chosen per the task brief's own guidance. Fixed: both citations
   >     now state the third re-run "corroborated the same direction and
   >     order of magnitude" without restating the four specific
   >     percentages; the `_run2` figures that DO have a committed raw-log
   >     artifact are unchanged. Dated correction appended to
   >     `R31_0_VIRGIN_ZERO_SKIP_PRODUCTION_LAYER_GATE.md` §8.
   >   - **P2-7** — confirmed exactly: `grep -c '^[0-9]'
   >     docs/perf/R30_6_LARGE_CACHE_HEADROOM_AB_GATE_summary.csv` returns
   >     12 (section-1 data rows, each a median of 3 reps), not 36; the
   >     36-row count is real but lives in
   >     `docs/perf/_raw_r30_6_large_cache_headroom_ab_gate.log` (confirmed
   >     against `scripts/r31_12_repair_r30_6_data.mjs:56`'s own hard-assert
   >     `expected 36 rows in R30-6 raw log`), which R31-1's prose
   >     misattributed to "R30-6's own committed CSV." Fixed: the citation
   >     in `docs/perf/R31_1_LARGE_CACHE_HEADROOM_CROSSING_REGIME_GATE.md`
   >     now reads "R30-6's own raw log... 36 rows" with an inline
   >     correction marker; no measured value or verdict changed. Dated
   >     correction appended to
   >     `R31_1_LARGE_CACHE_HEADROOM_CROSSING_REGIME_GATE.md` §5.
   >   - P2-4, P2-5, P2-11, P2-12 (filed in `docs/CORRECTNESS_OPEN_ITEMS.md`
   >     item 9, not this file) were independently re-verified and fixed in
   >     the same task — see that file's own dated update for detail.

38. **R32-1 (task #492) — tiered/partial `trim_current_thread()` design
    (`TrimOptions`/`TrimReport`-shaped API: flush-tcache-only / drain-small-
    pool-to-a-target / trim-large-cache-to-a-budget-headroom, instead of the
    current all-or-nothing `evict_all` semantics).**

    Explicitly scoped OUT of task #492 (which shipped the passive no-bind
    resolver fix and the cost-side gate, both required deliverables) as an
    optional stretch goal too large to build soundly in the same task — per
    the task's own explicit instruction not to half-build a partial/unsound
    API rather than scope it down. No design doc, no code, no tests exist
    for this yet; `docs/design/R30_7_TRIM_SCAVENGE_API_DESIGN.md` §3.4
    already named a "headroom-floor variant" as explicitly out of scope at
    design time, so this item is that same identified gap, now also
    including the tcache-only/pool-to-target axes task #492's own brief
    named.

   > **Current state**
   > - **Status:** not started — no design doc, no code.
   > - **Current number/verdict:** N/A — nothing measured yet; this is a
   >   scope note, not a rejected idea.
   > - **Next trigger:** a future round chooses to spend a full task on the
   >   design-first pass (mirroring `R30_7_TRIM_SCAVENGE_API_DESIGN.md`'s own
   >   design-before-code discipline) — concrete signatures, explicit
   >   invariants for what "trim to a budget-headroom" means when the cache
   >   is already below that headroom, and an honest scope of what it does
   >   NOT claim, before any implementation.
   > - **Evidence:** `docs/perf/R31_10_TRIM_CURRENT_THREAD_RSS_GATE.md` §5
   >   (the cost-side gate task #492 DID complete — its ~83.3× cold-start
   >   penalty finding is the concrete motivating data a tiered
   >   API would exist to soften, since a partial trim could avoid paying
   >   the full re-materialisation cost when only partial headroom is
   >   actually needed).
   > - **BENCH-REVIEW CROSS-REF (2026-08-04, R34-2/task #521):** the
   >   `docs/reviews/2026-08-04-r32-r33-global-bench-readonly-review.md` §7
   >   names this item's exact API shape — `trim_current_thread_to_headroom(bytes)`
   >   — and quantifies the cliff it would soften: full `trim_current_thread`
   >   ≈ 24.2 ms pause for 4×32 MiB, next burst ≈ 65.2 ms vs ~0.8 ms without
   >   trim (R31-10's ~83× cold-penalty). Evidence needed to turn this into a
   >   real task: a design-first pass with a time/segment budget, oldest/largest-
   >   first release policy, explicit "released bytes / pause / refill penalty"
   >   telemetry, and a gate showing substantially less than the 24 ms / 65 ms
   >   cliff at controlled RSS — NOT another synthetic ceiling.

42. **R32-8's `DECAY_CLOCK_CHECK_STRIDE = 64` retention bound does NOT hold
    over consecutive sparse decay intervals — PARTIALLY RESOLVED by R34-11
    catch-up loop; peak gap still stride-bound.**

    > **Current state**
    > - **Status:** [D] partially resolved (label note 2026-10-06, src-review round 14
    >   remediation R14-05: the former "[P]" label was not a tier in this file's tier key,
    >   which defines only [A]/[D]/[L]; relabelled to [D] — deferred, implement only if
    >   the remaining adaptive-stride trigger materializes — as the most conservative
    >   existing tier preserving the item's scope and trigger) — R34-11 (task #530) added a bounded
    >   catch-up loop (`DECAY_CATCHUP_MAX_STEPS = 8`) that substantially reduces
    >   the gap persistence and final gap. The PEAK gap (4 segments at
    >   events=1) remains stride-bound (the throttled arm cannot read the clock
    >   until op 64 ≈ interval 30); closing the peak would require an adaptive
    >   stride, which is a separate, more complex change.
    > - **Current number/verdict (R34-11, task #530):** at events=1/interval
    >   (the R34-10 primary case), the catch-up loop drops the FINAL gap from
    >   3 → **1 segment** (67% reduction), persistence at ≥3 segments from
    >   95.0% → **72.5%** of the run, and total released from 1 → **3
    >   segments** (from 25% to 75% of the unthrottled arm's 4). R32-8's
    >   throughput benefit is preserved (67.6%, consistent with the original
    >   ~61% — the catch-up loop is never reached in high-throughput). See
    >   `docs/perf/R34_11_CATCHUP_DECAY_GATE.md` for the full gate report.
    > - **Remaining:** the peak gap of 4 segments (16 MiB) opens at interval 2
    >   and persists through interval 29 because the throttled arm cannot read
    >   the clock until op 64. An adaptive stride (read the clock more often
    >   when events are sparse) would close the peak; the catch-up loop alone
    >   cannot. Filed as a potential future task.
    > - **Evidence:** `docs/perf/R34_11_CATCHUP_DECAY_GATE.md`;
    >   `docs/perf/R34_11_CATCHUP_DECAY_GATE_summary.csv`;
    >   `examples/r34_11_catchup_decay_gate.rs`; source-identity tree
    >   `8b657703084f10aeadebe52f3302b63a965eac5a`.
    >   Prior (R34-10): `docs/perf/R34_10_SPARSE_DECAY_GATE.md`;
    >   `docs/perf/R34_10_SPARSE_DECAY_GATE_summary.csv`;
    >   `examples/r34_10_sparse_decay_gate.rs`; source-identity tree
    >   `bb67abc538d5570e45fba42d8613470838934a2f`.

48. **`aligned-vmem`: 64-bit Unix `reserve` over-reserves `align` bytes of VA per reservation.**

    > **Current state**
    > - **Status:** design-only, deferred — reasoned-but-unmeasured performance idea.
    > - **Current number/verdict:** NEED-MEASUREMENT — no measured victim exists today. On 64-bit Unix, `crates/aligned-vmem/src/os/unix.rs`'s `unix_reserve` (task #944/P-1 compiled out the exact-size fast path) usually over-reserves `size + align` bytes in one `mmap` call and keeps the whole mapping, except on Linux when `align == LINUX_HUGE_PAGE_SIZE` with huge pages requested, where an exact-size `MAP_HUGETLB` fast path avoids the over-reserve (kernel guarantees huge-page-aligned base). The cost of over-reserving is extra virtual address space held per reservation (cheap for small aligns like 4 KiB, larger for big aligns like 4 MiB). The 32-bit exact-size fast path (`try_reserve_aligned_exact` in `crates/aligned-vmem/src/os/unix.rs`) shows the shape of a possible fix: try an exact-size `mmap` first, check if the base is already `align`-aligned (hit), and fall back to the over-reserve on a miss. However, porting this to 64-bit is a real measured-tradeoff decision, not a one-line fix: on a miss, the fast path costs 3 syscalls (mmap + munmap + over-reserve mmap) vs the current flat 1 syscall. The break-even analysis between syscall savings (on hits) and retry cost (on misses) needs a real measured gate before implementation — the same class of question that led to the 32-bit fast path's own retreat-to-64-bit-removal (see `unix_reserve`'s own doc comment in `crates/aligned-vmem/src/os/unix.rs` for the documented reasoning).
    > - **Pool-cost addition (2026-08-18, task #1069, F9 half 1 of `docs/reviews/2026-08-17-aligned-vmem-fxx-audit.md`):** this card's VA-only pricing understates the case where Linux huge pages are actually GRANTED through the over-reserve path — every granted `align > LINUX_HUGE_PAGE_SIZE` request (the II-4 exact-size fast path covers only `align == 2 MiB`; II-4's fix is the closed MEDIUM that landed as commits `539e1ae`/`a088a0c`), plus an `align == 2 MiB` request whose fast-path attempt missed. `libc_mmap` passes no `MAP_NORESERVE`, and Linux reserves hugetlb pool pages for a private `MAP_HUGETLB` mapping's entire length at `mmap` time, so the whole `size + align` span — including the exactly-`align`-byte slack — is charged against the bounded `nr_hugepages` pool for the reservation's lifetime, not merely held as cheap VA. For `size == align == 4 MiB` that is 4 pool pages charged per segment for 2 needed (2×, II-4's own "up to 2x" arithmetic; the F9 audit's "roughly 33%" headline is arithmetically wrong — the slack is 50% of the charge in that shape). Still deliberately not changed, same verdict as above: a head/tail trim would be provably munmap-conformant for this case (the `unix_reserve` guard forces 2-MiB multiples and the kernel guarantees a 2-MiB-aligned base, so every trim boundary is huge-page-aligned), but re-adding trims partially reverses task #842's deliberate keep-whole-mapping soundness design, and the win is unmeasurable on any host this project has. The pool dimension is now documented at the code site (`unix_reserve`'s keep-whole-mapping comment) and in `reserve_aligned_huge`'s rustdoc.
    > - **Next trigger:** a round with access to a 64-bit Unix target and a reservation-heavy workload pattern that demonstrates `align`-amplified VA pressure is a real problem (not merely theoretical), measured via `aligned-vmem`'s `UNIX_EXACT_RESERVE_HITS`/`_ATTEMPTS` bench-internals counters to determine the actual hit rate of the huge-page exact-size path on 64-bit (these counters track the huge-page path on 64-bit, not the general over-reserve path). For the POOL dimension specifically, the trigger requires a hugetlb-configured host (`nr_hugepages > 0`).
    > - **CORRECTION (2026-08-19, task #1182) — the "no hugetlb host" premise above is STALE since task #1152; the compound trigger has NOT fired even though the host half now exists.** `.github/workflows/ci.yml`'s `aligned-vmem-hugetlb-real` job (tasks #1151/#1152, line 351) configures a real `nr_hugepages=64` pool (`echo 64 | sudo tee /proc/sys/vm/nr_hugepages`, line 409) and hard-asserts a real `MAP_HUGETLB` grant via a path-activation oracle before running `huge_pages.rs`/`decommit_capability.rs`/`reservation_decommit_contract.rs` — correctness item 59's Linux half (59a) is CLOSED for dispatch and kernel-acceptance on exactly this host (`docs/CORRECTNESS_OPEN_ITEMS.md` item 59a). So the HOST half of this card's compound trigger is satisfied. **But the WORKLOAD half is not:** every `reserve_aligned_huge` call in those three test files uses the shape `reserve_aligned_huge(size, size)` — `align == size`, never `align > size` — in a single call, never a loop (`grep -nE "for [a-zA-Z_]+ in |loop \{" crates/aligned-vmem/tests/huge_pages.rs crates/aligned-vmem/tests/decommit_capability.rs crates/aligned-vmem/tests/reservation_decommit_contract.rs` → zero hits, confirmed against those three files exactly — the job's own test list). The one test that reads `UNIX_EXACT_RESERVE_HITS`/`_ATTEMPTS` (`reserve_aligned_huge_exact_size_for_2mib_align`, `crates/aligned-vmem/tests/huge_pages.rs:214-259`) is a single-reservation path-activation sentinel (`assert_eq!(attempts, 1)`), not a hit-rate measurement over a reservation-heavy workload, and it never itself exercises `align > 2 MiB` (the shape the POOL-cost addition above is about). **Correction to an earlier draft of this bullet, caught in zero-trust review of task #1182 before it was committed:** that draft said the only 4 MiB test is Windows-only, which is FALSE. `huge_pages.rs:429`'s `reserve_aligned_huge_4mib_still_two_call_path` is indeed `#[cfg(all(windows, feature = "bench-internals", not(miri)))]` and irrelevant to the Linux pool — but `huge_pages.rs:99`'s `reserve_aligned_huge_ordinary_page_sized_request_succeeds` calls `reserve_aligned_huge(4 * MIB, 4 * MIB)` under NO `cfg` gate at all, so it DOES run in this job and DOES take the `align > 2 MiB` path, once. That does not move this trigger: one reservation, no counter read, no pool observation — the shape is exercised, nothing about it is measured, which is exactly the workload half that is missing. **Verdict: NOT FIRED.** The blocking condition changed from "no host to run this on" to "a host exists, but nothing run on it yet measures `align`-amplified VA/pool pressure under a reservation-heavy workload" — the trigger's workload half, unchanged from the original wording. Producing the missing measurement needs: (a) a new test/bench in the `aligned-vmem-hugetlb-real` job's test set (or a new job) that reserves many times with `align > size` (e.g. `align = 2 × size` or `align = 4 MiB, size = 4 MiB` per the pool-cost addition's own worked example) in a loop, and (b) reads `UNIX_EXACT_RESERVE_HITS`/`_ATTEMPTS` (VA/hit-rate dimension) and/or pool occupancy such as `/proc/sys/vm/nr_hugepages` free count or a `bench-internals` pool counter if one is added (POOL dimension) before and after. No such harness exists in the job's three test files as of this correction (`grep -nE "align.*2 \*|align > size|LINUX_HUGE_PAGE_SIZE \* 2" crates/aligned-vmem/tests/huge_pages.rs crates/aligned-vmem/tests/decommit_capability.rs crates/aligned-vmem/tests/reservation_decommit_contract.rs` → zero hits; the crate's other test files do use `align > size` shapes for unrelated ordinary-page tests, e.g. `smoke.rs:227` — none of those files run under the real hugetlb pool). This gap is also perf-index item 57's P1 (task #1188), filed the same task as this correction — #1188 is the natural owner of building that missing harness, not a new item here.
    > - **Evidence:** `unix_reserve` doc comment in `crates/aligned-vmem/src/os/unix.rs` (32-bit fast path gating), `try_reserve_aligned_exact` in `crates/aligned-vmem/src/os/unix.rs` (32-bit exact-size fast path implementation), `unix_reserve` in `crates/aligned-vmem/src/os/unix.rs` (64-bit over-reserve path). Filed from `docs/reviews/2026-08-16-aligned-vmem-fxx-prerelease-audit.md`, Part I finding 4 (P2-4); pool-cost addition from `docs/reviews/2026-08-17-aligned-vmem-fxx-audit.md` F9 (task #1069), which re-raises II-4's residual `align > 2 MiB` half.

### [L] Low-priority — "honest reject" with a documented revisit trigger

144. **[L] L-1a — cold `alloc_unbound` (the first-call bind leaves the hot `alloc` frame): NO-GO.** (Filed 2026-10-30, `docs/perf/MAGNITUDE_RULE_REGISTRY.md` rows 9–11.)

   > **Current state**
   > - **Status:** rejected (код под тегом `archive/l1a-alloc-unbound-measured`, ветка `g1-l1-frames`).
   > - **Current:** Ir: bulk −2.96 %, pair −1.45 %, churn −0.91 %. Парный bench:table на Windows, 3 набора: GO (gm −2.1 %), NO-GO (+1.6 %), NO-GO (+2.0 %); churn систематически +1…+5 %.
   > - **Next trigger:** только вместе с перестройкой кадра alloc, которая не задевает churn (карточка 140).
   > - **Evidence:** `docs/perf/l1/` (CSV и манифесты трёх наборов, `s*.mag.csv`), `scripts/g1_magnitude_verdict.mjs`, `scripts/g1_magnitude_registry.mjs`.

143. **[L] T-1 — linear class index up to 80 B (no SIZE2CLASS load): NO-GO.** (Filed 2026-10-30, `docs/perf/T1_TINY_CLASS_INDEX_PREREG.md` § Verdict.)

   > **Current state**
   > - **Status:** rejected (код под тегом `archive/t1-tiny-class-index-measured`).
   > - **Current:** парный bench:table: 4 WIN (churn и churn_write 16/64 Б, −3…−6.5 % в обеих парах) и 3 LOSS (тёплая пачка 16/64 Б +5…+9 %, churn_write 256 Б); проба: ветка `size <= 80` на free непредсказуема при смеси размеров по обе стороны 80 Б (+35 % на 16↔256).
   > - **Next trigger:** форма без ветки по размеру, которая всё равно убирает загрузку таблицы из цепочки до счётчика магазина.
   > - **Evidence:** `docs/perf/T1_TINY_CLASS_INDEX_PREREG.md`, `docs/perf/T1_TINY_CLASS_INDEX_summary.csv`, `docs/perf/t1/`, `scripts/t1_verdict.mjs`.

142. **[L] F-1 — lean small-free guard (metadata-offset reject on the mismatch branch): NO-GO.** (Filed 2026-10-30, `docs/perf/F1_LEAN_FREE_GUARD_PREREG.md` § Verdict.)

   > **Current state**
   > - **Status:** rejected (код под тегом `archive/f1-lean-free-guard-measured`).
   > - **Current:** вход `sefer_dealloc` сохраняет 1 регистр вместо 3; парный bench:table: 2 WIN (пачка 64 Б, churn 64 Б), 4 LOSS (пачка 16 Б +2.4 % в обеих парах, пачка 1024 Б, churn 256/1024 Б — там время sefer ровное, движется знаменатель mimalloc). Первый вариант с холодным вызовом добавлял 6 push и проигрывал везде.
   > - **Next trigger:** только в составе более крупной перестройки free (карточка 138).
   > - **Evidence:** `docs/perf/F1_LEAN_FREE_GUARD_PREREG.md`, `docs/perf/F1_LEAN_FREE_GUARD_summary.csv`, `docs/perf/f1/`, `scripts/f1_verdict.mjs`.

141. **[L] A-2 — plain `encode(c, LIVE)` store instead of the state-byte RMW at magazine issue: NULL.** (Filed 2026-10-30, `docs/perf/J1_CROSS_CLASS_ATTRIBUTION.md` §4.)

   > **Current state**
   > - **Status:** rejected as null (код под тегом `archive/a2-issue-store-measured`).
   > - **Current:** проба `inter`, 6 повторов ABBA: отношение sefer/mi в процессе не сдвинулось сверх шума (16↔64 1.348 → 1.331, остальные ячейки ±1 %); 41 % сэмплов `sefer_alloc` за RMW — это точка удержания retirement, а не цена.
   > - **Next trigger:** нет.
   > - **Evidence:** `docs/perf/j1ch/a2_probe_inter.csv`, `scripts/g1_probe_pair_table.mjs`.

140. **[L] FG-1/B1 — the cold TLS bind takes the config by reference (drops the 0x70 alloc frame): NO-GO by pre-registration.** (Filed 2026-10-30, `docs/perf/FG1_B1_COLD_BIND_BYREF_PREREG.md`.)

   > **Current state**
   > - **Status:** rejected (код под тегом `archive/fg1-b1-cold-bind-byref-measured`).
   > - **Current:** тёплая пачка 16 Б −2.5 %, но churn_write 256 Б хуже на 3 % в обеих парах — правило предрегистрации FAIL. По правилу величины (`docs/perf/MAGNITUDE_RULE_REGISTRY.md`) скрининг проходил: время sefer −2.4 %, согласованных потерь нет. Предрегистрированный перезамер на main (B1-R, две серии ABBA) показал эффект реальный, но малый: −0.5 % и −0.2 %. NO-GO по правилу величины.
   > - **Next trigger:** только в составе перестройки кадра alloc вместе с A-4a (задача WB-1/A-4a).
   > - **Evidence:** `docs/perf/FG1_B1_COLD_BIND_BYREF_PREREG.md`, `docs/perf/FG1_B1_COLD_BIND_BYREF_summary.csv`, `docs/perf/fg1/b1/`, `scripts/fg1_b1_verdict.mjs`; перезамер `docs/perf/FG1_B1R_RECONFIRM_PREREG.md`, `docs/perf/fg1/b1r/`, `scripts/g1_magnitude_verdict.mjs`.

139. **[L] FG-1/A — free class from the state byte (a K2 variant): NO-GO.** (Filed 2026-10-30, `docs/perf/J1_CROSS_CLASS_ATTRIBUTION.md` §4.)

   > **Current state**
   > - **Status:** rejected (код под тегом `archive/fg1-a-state-class-measured`).
   > - **Current:** −4.7 Ir на пару, но каждая churn-ячейка bench:table медленнее на 17–26 % (одна сборка на плечо): байт, только что записанный alloc, становится индексом загрузки счётчика магазина — та же зависимость store→load, что у K2 (карточка 126).
   > - **Next trigger:** нет — тот же механизм, что у K2.
   > - **Evidence:** `docs/perf/j1ch/fg1a_*`, `scripts/j1ch_tables.mjs`.

134. **[L] WB-1 B-1a — inline-цепочка переливов склада (depot_park/park_overflow/reload): NO-GO.** (Filed 2026-10-29, `docs/perf/WB1_B1_DEPOT_INLINE_PREREG.md` § Verdict.)

   > **Current state**
   > - **Status:** rejected (только атрибуты; откачено).
   > - **Current:** callgrind bulk 1024 × 16/64 Б 142.71/142.74 → 142.55/142.55 Ir/пару (−0.16…−0.19 при пороге −2); pair/churn без изменений. Время и iai не мерились.
   > - **Next trigger:** не переоткрывать как правку атрибутов; переливы (≈ 19 Ir/пару) стоят не в кадрах вложенных уровней.
   > - **Evidence:** `docs/perf/WB1_B1_DEPOT_INLINE_PREREG.md`, `docs/perf/wb1_b1/`.

133. **[L] WB-1 A-1 — классификация Layout одной загрузкой по потолочному индексу: NO-GO.** (Filed 2026-10-29, `docs/perf/WB1_A1_CLASS_FOR_LAYOUT_VERDICT.md`.)

   > **Current state**
   > - **Status:** rejected (код откачен в той же ветке).
   > - **Current:** −6 Ir/пару на тёплой пачке и −6.6 Ir/оп на pair/churn (callgrind), но парный замер против mimalloc провален дважды (без и с выравниванием кода): тёплая пачка 16 Б не ускорилась, churn+write 1024 Б медленнее на 17–27 % во всех четырёх парах прогонов (≈ +1.3 ns/пару). Механизм потери не исследован.
   > - **Next trigger:** только если найдётся механизм потери на churn+write 1024 Б и способ его снять; иначе не переоткрывать.
   > - **Evidence:** `docs/perf/WB1_A1_CLASS_FOR_LAYOUT_PREREG.md` (+ Addendum 1), `docs/perf/wb1_a1/`, `scripts/wb1_a1_verdict.mjs`.

7. ~~**R14-5 §4 — dedicated timing gate for O(40) vs O(8) Large-cache scan on a
   narrow working-set-after-burst shape.**~~

   > ~~**Current state**~~
   > ~~- **Status:** deferred, low-priority.~~
   > ~~- **Current number/verdict:** deferred — no number attached yet to the O(40) vs O(8) "cheap" claim for N=1/2/4.~~
   > ~~- **Next trigger:** a future review wants a number for the narrow working-set-after-burst shape (R13-8 already measured the 24-distinct-size turnover shape).~~
   > ~~- **Evidence:** `R14_5_LARGE_CACHE_EXTENDED_HARDENING_GATE.md` (lines 240–248).~~
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L7`.

   > **MERGED — 2026-08-02 (task #489, ledger reconciliation):** this item
   > asked for exactly the number item 30 (`[A]` section above) now
   > supplies — the requested N=1/2/4 narrow-working-set-after-burst timing
   > number for the O(40) vs O(8) scan bound now exists (task #488, commit
   > `4f89723`): **NO-GO, ON is measurably slower at every N**, not the
   > "cheap"/negligible outcome this item's phrasing anticipated as a
   > possibility. This item is no longer separately tracked as deferred —
   > item 30 above is the single current source of truth for this question
   > going forward (its own card carries the full corrected verdict, the
   > two prior invalid-numbers episodes, and the pointer to
   > `R31_3_LARGE_CACHE_EXTENDED_REVERIFICATION_GATE.md` §3.4/§8). Struck
   > through rather than deleted, per this file's append-only convention
   > (rule 2: "Do NOT delete the entry").

8. **R14-6 §1.1 — compounding reserved-capacity growth factor (beyond 4×).**

    > **Current state**
    > - **Status:** deferred, low-priority.
    > - **Current number/verdict:** deferred — the 4× reserved-capacity growth factor's real numbers are still enough.
    > - **Next trigger:** 4×'s real numbers ever stop being enough (would need new per-segment chain-identity state or a threaded hint through the shared `alloc_large_slow` path).
    > - **Evidence:** `R14_6_ADAPTIVE_RESERVED_CAPACITY_GATE.md` (lines 89–95).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L8`.

9. **R15-1 §7 — nonempty-summary-word optimisation for `drain_dirty_segments`.**

    > **Current state**
    > - **Status:** honest reject — NOT recommended now.
    > - **Current number/verdict:** the ceiling is below this task's own noise floor; not worth it.
    > - **Next trigger:** revisit ONLY if `MAX_SEGMENTS` is raised again by a large factor (toward item 4's expandable table) OR a much-higher producer-class fan-in than N=8 becomes a real target.
    > - **Cross-reference (added 2026-07-31, task #479):** this item's trigger
    >   is one instance of the shared "no realistic ≥64-segment / high-fan-in
    >   macro-bench exists" precondition that item 34 below consolidates
    >   across four independently-filed items (this one, X5/item 20,
    >   T10/item 22, R1/item 23) — see item 34 for the canonical statement;
    >   this entry's own history and evidence stay here unchanged.
    > - **Evidence:** `R15_1_MAX_SEGMENTS_DRAIN_SCAN_COST.md` §7 (lines 519–555).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L9`.

10. ~~**R9-9 — warm-batch-on-`SeferAlloc`-heap arm.**~~ **DONE (task R10-7,
    2026-07-21, commit `9611a56`).**

    > **Current state**
    > - **Status:** DONE — resolved by R10-7; deliberately left struck-through in place (not moved to "Recently resolved") so the original ask stays visible next to its closure.
    > - **Current number/verdict:** resolved — the fourth warm-batch arm R9-9 asked for (`batch_core_warm`/`scalar_core_warm` + `batch_tcache`) was built and measured against the real warm scalar path.
    > - **Next trigger:** none (closed).
    > - **Evidence:** `R10_7_BATCH_WARM_ARM.md` (closure); `R9_9_BATCH_BENCH_FOLLOWUP.md` (original ask).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L10`.

11. **R11-3 — joint threshold×pad-target sweep.**

   > **Current state**
   > - **Status:** low-priority, conditional.
   > - **Current number/verdict:** only relevant if `medium-classes-wide` promotion is re-opened.
   > - **Next trigger:** `medium-classes-wide` promotion re-opened.
   > - **Evidence:** `R11_3_REALLOC_SMALL_TO_LARGE_PROMOTION_DESIGN.md` (lines 483–485).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L11`.

12. **R22-6 — sub-16 KiB geometric-ladder OPT-H probe (optional, ~1 hour).**

    > **Current state**
    > - **Status:** low-priority, optional curiosity probe (~1 hour if ever revisited) — **CORRECTED (R34-review F2/task #548, 2026-08-05): the ratio this verdict cited is stale; still low-priority, but on weaker grounds than previously stated (see below).**
    > - **Current number/verdict:** the item's original reasoning ("the sub-16 KiB tail is already cheapest, so marginal payoff is small") rested on `realloc_grow_geometric` being **~40× faster than mimalloc** via OPT-G's Large in-place grow. R34-23 (`docs/perf/R34_23_REALLOC_AND_VEC_GATE.md`, task #542, same-round finding) re-measured that exact bench and found the ~40× figure (sourced from a 9.7 µs sefer number) "physically impossible" — a 2 MiB copy alone takes ~50-100 µs, and the chain's final grow step forces one. The corrected ratio is **~1.8× (criterion, ~238 µs sefer vs ~431 µs mimalloc) to ~2.1× (direct gate, ~210 µs vs ~444 µs)** — off by roughly 20× from what this card asserted. **Re-deriving the verdict, not just the number:** the corrected ratio *weakens* the original argument — a 40× margin over mimalloc plausibly meant sefer's realloc/move-leg machinery was already near-optimal, making a new sub-16 KiB fast path low-value by analogy; a ~2× margin means far less headroom has already been captured by existing mechanisms, so the analogy no longer supports "already cheapest, nothing to gain." That said, the verdict does **not** flip to high-value either: item 12's OWN decisive datum was never the OPT-G ratio, it is the sub-16 KiB ladder's Stage-1 hit rate, which the item's evidence explicitly says is "currently-unmeasured" (plausibly 20-50% by the LCM argument, but never actually run) — a different, independent gap that the OPT-G correction does not touch. Net: **downgrade from "confidently low-value" to "genuinely unmeasured, still low-priority pending that measurement"** — the honest posture is closer to NEED-MORE-DATA-if-ever-revisited than to a settled low-value reject; the ~1-hour-probe framing and optional/low-priority tier stand, but no longer because the payoff was shown small — because it was never measured and the stated reason to skip measuring it does not hold up.
    > - **Next trigger:** none named as *urgent* (still optional, low-cost) — unchanged from before this correction. If ever revisited, the probe is the same one already named: a Vec-push-shaped 16 B→16 KiB hot-buffer harness measuring the sub-16 KiB ladder's own Stage-1 hit rate directly (not inferred from the unrelated OPT-G/Large-grow ratio).
    > - **Evidence:** `R20_3_INPLACE_MEDIUM_GROW_DESIGN.md` §5.3 + this file's item-1 closure entry (the LCM argument distinguishing the two ladders) + `docs/perf/R34_23_REALLOC_AND_VEC_GATE.md` §5 (the ~40×→~1.8-2.1× correction that prompted this re-derivation).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L12`.

50. **Follow-up from commit 66b8508 (task #1030): aligned-vmem package gates appear AFTER root test rows, so a root-test failure masks them.**

   > **Current state**
   > - **Status:** OPEN — cheap clippy rows sit AFTER four expensive root test rows in `scripts/check-all.mjs`, so a root-test failure causes the script to stop before reaching the aligned-vmem gates, masking their failure state.
   > - **Current number/verdict:** structurally observable — the aligned-vmem group runs AFTER the four root-test rows (steps 8-11). If any root test fails, `npm run check` exits immediately and never reports whether the aligned-vmem clippy rows would have passed. The group is now **16 steps at runtime indices 12-27** (task #1047 grew it from 6 by adding a default-feature test row, a warnings-as-errors doc row and an optional semver row; task #1071 added the two invalidation cleans, a bench-internals-only cross-target clippy row and the mock clippy row; task #1082 added the mock test row — this card's "9 steps at indices 12-20" figure had itself gone stale, since #1071's six-step growth was never reflected here); the "14-19" figure this card carried until 2026-08-17 was doubly wrong — stale in size AND never right in position, since the group has sat at 12 onward, before the two PER_PR_ROWS rows, ever since commit 66b8508 introduced it.
   > - **Next trigger:** reorder the `steps` array in `scripts/check-all.mjs` so cheap clippy checks run BEFORE expensive test rows — placing the aligned-vmem clippy rows before the four root-test rows would unmask both failure classes in a single run.
   > - **Evidence:** commit 66b8508 body ("Two follow-ups this commit does NOT do, recorded so they are not lost: (1) the new group sits AFTER the four root test rows, so a root-test failure masks it -- cheap clippy rows would be better placed before expensive test rows"); `scripts/check-all.mjs` current structure (aligned-vmem steps at runtime indices 12-27, root-test steps at 8-11; re-derived from the `steps` array itself on 2026-08-18 for the 16-step group, not copied from the file's own header comment, which had the group's position transposed).
   Full history: this entry (filed 2026-08-16, task #1030 follow-up).

52. **Linux/Android huge exact-reserve failure followed by a second huge attempt — NULL verdict, twice. Recorded so a third review does not re-raise it.**

   > **Current state**
   > - **Status:** NULL — deliberately NOT changed, after two independent reviews raised it (R6-8 → task #1040, commit `84bc9ac`; R7-4 → task #1048, which re-confirmed the verdict rather than re-litigating it).
   > - **Current number/verdict:** the finding observes that for `huge && align == 2 MiB`, an exact `mmap(size, MAP_HUGETLB)` that returns NULL is followed by the general path's `mmap(size + align, MAP_HUGETLB)` before the ordinary fallback — two failing huge attempts per logical reserve on a host with no hugetlb pool. The premise "the second attempt is guaranteed to fail too" is FALSE in general: the two calls request DIFFERENT sizes (`size` vs `size + align`), so a fragmented or bounded pool can satisfy one and refuse the other. Skipping straight to the ordinary fallback would trade a rare-but-real success for one saved syscall on an already-cold path. Both reports state the premise without addressing this.
   > - **Next trigger:** a syscall-count or latency measurement ON A LINUX HOST WITH AND WITHOUT a configured hugetlb pool, showing the saved syscall outweighs the lost success case. Until such a measurement exists, the answer stays NULL.
   > - **CORRECTION (2026-08-19, task #1182) — "structurally unreachable... no hugetlb runner" is STALE since task #1152; not re-derived, see item 48's fuller correction above for the verified detail.** A WITH-pool host now exists in CI (`aligned-vmem-hugetlb-real` job, `.github/workflows/ci.yml:351`; correctness item 59a CLOSED for dispatch/kernel-acceptance). What is still missing is the MEASUREMENT itself, not the host: no test in that job's three test files counts syscalls or times the two-attempt sequence this card describes (`huge && align == 2 MiB` exact-mmap-NULL-then-larger-mmap) — every reservation in those files is a single non-looped call, confirmed by the same grep item 48's correction cites. WITHOUT-pool is trivially available on any default runner (the standing case before task #1151). **Verdict: NOT FIRED** — same reasoning as item 48: the host half of the blocker is gone, the measurement itself was never built. This is part of perf-index item 57's P3 (task #1189), which explicitly owns "Linux huge exact miss retries a larger huge `mmap`" as one of its three speculative-path candidates needing counters/measurement.
   > - **Evidence:** commit `84bc9ac`'s body (the counterexample, written out in full); `unix_reserve` in `crates/aligned-vmem/src/os/unix.rs` (the exact-size attempt and the over-reserve attempt, with their differing size arguments); `docs/reviews/2026-08-16-aligned-vmem-prerelease-audit-r6.md` § R6-8 and `...-r7.md` § R7-4 (the two raisings).
   > - **Duplicate record (2026-08-18, task #1069):** half 2 of finding F9 (`docs/reviews/2026-08-17-aligned-vmem-fxx-audit.md`, "the pool-exhausted path also pays a guaranteed-doomed extra syscall") re-raised this exact observation, repeating the "guaranteed to fail for the same reason" premise the counterexample above refutes — the third raising, as this entry's title anticipated. Recorded as a duplicate; no change, verdict stays NULL.
   > - **Duplicate record (2026-08-20, task #1214), the FOURTH raising — same question as R7-4/task #1048, confirmed by re-reading the rejection before writing this bullet.** `docs/reviews/2026-08-20-073908-aligned-vmem-publication-audit-Сол-кодекс.md` §P1 ("Повторный заведомо более дорогой `MAP_HUGETLB` после miss exact-fast-path") describes, in `crates/aligned-vmem/src/os/unix.rs` (cited there as roughly lines 134-168/202-235; re-checked this task against the current tree — `unix_reserve`'s exact-fast-path block now sits at approximately lines 139-179 and the general-path second `mmap(size + align)` attempt at approximately lines 210-237, drifted from the audit's cited numbers but the SAME function and the SAME two-call structure), exactly the mechanism this card already tracks: on a pool-less host, one logical `reserve_aligned_huge` request pays for two doomed `MAP_HUGETLB` syscalls before falling back to ordinary pages. The audit's own recommendation — remember the first refusal's cause and, for DURABLE errors (`ENOMEM`, unsupported/permission/configuration), skip straight to the ordinary fallback, keeping retry only for transient-error classes — is a refinement of the same "skip the second attempt" direction R6-8/R7-4/F9 already proposed and this card already rejected as NULL for not addressing the differing-size counterexample (`size` vs `size + align`, where a fragmented/bounded pool can satisfy one and refuse the other). The refinement does not change the verdict: distinguishing durable-vs-transient errno still requires the same syscall-count/latency measurement on a pool-less Linux host this card has asked for three times already (`Next trigger`, unchanged) — no such measurement was produced by this task either. **Verdict: NULL, unchanged, fourth time.** Recorded here rather than reopening the question, per this card's own title ("so a third [now fourth] review does not re-raise it").
   Full history: this entry (filed 2026-08-17, task #1048).

53. **R7-5 — 64-bit Unix `reserve` retains `size + align` of VA per reservation (aligned-vmem). INFO, deliberate trade-off, not a bug.**

   > **Current state**
   > - **Status:** OPEN as a recorded trade-off — deliberately NOT changed.
   > - **Current number/verdict:** the generic exact-size probe is compiled out on
   >   64-bit Unix (`#[cfg(all(unix, not(miri), target_pointer_width = "32"))]` on
   >   the exact-size helper, and the `#[cfg(target_pointer_width = "32")]` arm
   >   inside `unix_reserve`), so an ordinary 64-bit reservation keeps the whole
   >   over-reserved `size + align` mapping instead of trimming to `size`. That is
   >   syscall-optimal for the typical 64-bit case — one `mmap`, versus the exact
   >   probe's `mmap + munmap + over-reserve mmap` whenever the probe misses — at
   >   the cost of VA that a large `align` with many live reservations makes
   >   theoretically noticeable. The Linux huge exact-size exception does NOT
   >   cover this generic case.
   > - **Next trigger:** a 64-bit reservation-heavy workload measurement showing
   >   the VA pressure is real and outweighs the extra syscalls. The existing
   >   exact-path counters cannot answer it — they instrument the Linux huge
   >   attempt, not the generic 64-bit ordinary path — so a new counter or probe
   >   is part of the trigger. Needs a Linux host; structurally unreachable from
   >   this project's Windows dev host.
   > - **Evidence:** `crates/aligned-vmem/src/lib.rs`'s module doc — the sentence "On 64-bit
   >   Unix, the exact-size fast path is compiled out entirely" (the module doc
   >   stayed in `lib.rs` through task #1055's split; post-split update, task
   >   #1082) — and, in `crates/aligned-vmem/src/os/unix.rs` (post-split home of
   >   the implementation), `unix_reserve`'s 32-bit-gated exact arm and the
   >   `target_pointer_width = "32"` gate on the exact-size helper (cited by SYMBOL, not by line number: this round's own
   >   R7-9 finding is about stale line citations, and batch G's draft of this
   >   card cited `unix_reserve` at `:3258` when it is at `:3322` — both
   >   pre-split monolith line numbers, historical);
   >   `docs/reviews/2026-08-16-aligned-vmem-prerelease-audit-r7.md` § R7-5.
   Full history: this entry (filed 2026-08-17, task #1049).

54. **R7-10 — backend functions return unnamed tuples and `lib.rs` is monolithic (aligned-vmem). INFO, deferred to a future MAJOR.**

   > **Current state**
   > - **Status:** OPEN, deferred by decision — explicitly NOT for 0.2.0.
   > - **Current number/verdict:** one `lib.rs` holds the public API, three
   >   backends, the mock/cfg branches and the local FFI declarations. The
   >   private `RawReservation` struct already removes the `base`/`reservation`
   >   transposition risk AT CALL SITES (that is what its own doc comment says it
   >   exists for), but the backend boundary itself still hands back positional
   >   values. Not an error today; it raises audit cost and cfg-specific
   >   regression risk.
   > - **Post-split update (task #1082, 2026-08-18):** the "monolithic `lib.rs`"
   >   half of this item is now moot — task #1055 (commit `a4b8e50`) split the
   >   monolith into per-file modules (`src/os/*`, `src/api/*`,
   >   `src/reservation*.rs`, `src/bench_internals/*`), leaving `lib.rs` a
   >   ~210-line re-export surface, which also fulfils this card's own
   >   "split private `os_windows`/`os_unix`/`os_miri` modules" next trigger.
   >   The unnamed-tuple half REMAINS OPEN: the backend boundary
   >   (`reserve_aligned_raw` in `src/os/{unix,windows,miri}.rs`,
   >   `win_reserve_commit` in `src/os/windows.rs`) still returns positional
   >   tuples — exactly what `RawReservation`'s own doc comment in
   >   `src/api/internal.rs` still records ("the backend functions themselves
   >   still return unnamed tuples"). The deferral verdict is unchanged.
   > - **Next trigger:** planning a future major version — split private
   >   `os_windows`/`os_unix`/`os_miri` modules and return named raw results from
   >   the backend boundary. R7 states directly that mixing this refactor into
   >   0.2.0's release fixes is the wrong trade.
   > - **Evidence:** `crates/aligned-vmem/src/api/internal.rs` (post-split home
   >   of the struct, task #1082; `crates/aligned-vmem/src/lib.rs` at filing) —
   >   the `RawReservation` struct and
   >   its doc comment ("Private struct for raw reservation results from backend
   >   functions / Named to prevent transposing `base` and `reservation`"), cited
   >   by symbol: batch G's draft called those doc lines a "module doc" at
   >   `:1925-1931` and placed the struct at `:1924`, when the struct is at
   >   `:1932` (pre-split monolith line numbers, historical) and those lines are its OWN doc;
   >   `docs/reviews/2026-08-16-aligned-vmem-prerelease-audit-r7.md` § R7-10.
   Full history: this entry (filed 2026-08-17, task #1049).

49. **R4-5 — Windows huge-page speculative fast-path may miss expensively,
    and existing counters do not show syscall cost (aligned-vmem).**

    > **Current state**
    > - **Status:** deferred, low-priority — observability added; measurement of real-world alignment/privilege/size distributions on Windows workloads is required before any further speculative-window optimization.
    > - **Current number/verdict:** design-note filed — the `win_reserve_commit` fast-path threshold was extended to `GetLargePageMinimum()` to speculative-try large pages, but the existing `WINDOWS_RESERVE_COMMIT_SINGLE_CALLS`/`WINDOWS_RESERVE_COMMIT_TWO_CALL_PAIRS` counters only count SUCCESSFUL completions, not the syscall cost of failed large-page attempts. The retry fallback can incur up to two additional `VirtualAlloc` calls and one `VirtualFree` on alignment failure before falling through to the two-call path, but this syscall overhead was not observable. **Updated R5-4 (task #1028):** the failure surface is now split across TWO `bench-internals`-gated counters, because a single counter could not honestly cover both modes — `WINDOWS_LARGE_PAGE_RETRY_FAILURES` (`aligned_vmem::windows_large_page_retry_failures()`) counts ONLY the case where the initial large-page `VirtualAlloc` failed AND the ordinary-page retry ALSO returned NULL, and `WINDOWS_LARGE_PAGE_ALIGNMENT_FAILURES` (`aligned_vmem::windows_large_page_alignment_failures()`) counts the case where an allocation succeeded but returned a misaligned base, forcing a `VirtualFree` and fallthrough. Before R5-4 the second mode was documented as covered but never actually incremented (its guard tested `!huge_granted`, which is false exactly when the initial large-page attempt succeeded).
    > - **Next trigger:** measure real-world alignment/privilege/size distributions on target Windows workloads; ONLY if **the SUM of `WINDOWS_LARGE_PAGE_RETRY_FAILURES` and `WINDOWS_LARGE_PAGE_ALIGNMENT_FAILURES`** over `WINDOWS_RESERVE_COMMIT_SINGLE_CALLS` shows a material failure rate should the speculative window be narrowed or removed. Reading either counter alone under-reports the speculative window's true cost. The current threshold (`GetLargePageMinimum()`) remains in place — this is observability-only, not a premature optimization removal.
    > - **Evidence:** `docs/reviews/2026-08-16-aligned-vmem-independent-prerelease-audit-r4.md` (finding R4-5); `docs/reviews/2026-08-16-aligned-vmem-prerelease-audit-r5.md` (finding R5-4, which caught the never-incremented second mode); `crates/aligned-vmem/src/bench_internals/windows.rs` (post-split home, task #1082, of both counter declarations `WINDOWS_LARGE_PAGE_RETRY_FAILURES` and `WINDOWS_LARGE_PAGE_ALIGNMENT_FAILURES` and of accessors `windows_large_page_retry_failures()` / `windows_large_page_alignment_failures()`; the two distinct increment sites are in `win_reserve_commit` in `crates/aligned-vmem/src/os/windows.rs` — the both-returned-NULL branch and the post-call alignment check respectively; both counters are reset in `reset_bench_internals_counters()` in `crates/aligned-vmem/src/bench_internals/reset.rs`); `crates/aligned-vmem/tests/bench_internals_counters.rs` (diagnostic-surface + reset test); `crates/aligned-vmem/Cargo.toml` (bench-internals feature documentation).
    Full history: tasks #1022, #1028.

44. **R25-3 — `FLUSH_N` sweep (4/8/12/16) at fixed `TCACHE_CAP`=16.**

    > **Current state**
    > - **Status:** NO-GO, fully explored — all 4 swept values measured against all 5 required gates; none beats the current baseline (`FLUSH_N=8`).
    > - **Current number/verdict:** `FLUSH_N=16` shows the only gate-1 (bulk-free Ir) win (−1.5% at N=1024) but triggers the kill condition on gate 3 (oscillating live-set): 2.42× Ir regression, 20× refill-event-count regression (1→20 refills per 20 rounds), independently confirmed via both an Ir judge and a native tcache-hit-rate counter. `FLUSH_N=4`/`FLUSH_N=12` show no gate-1 win at all (+14.4%/+0.7%) with gate 2/3 also flat-or-worse.
    > - **Next trigger:** none named as promising — a genuinely different mechanism (not a half-flush-RATIO tuning) would be needed; R25-8's conditional run-encoded free-batch design study is the only currently-planned follow-up touching this region, and it is a different mechanism, not a FLUSH_N retune. If `FLUSH_N=16` (or any `FLUSH_N == TCACHE_CAP`) is ever revisited for any reason, first fix the independent `virgin_mask >>= FLUSH_N` compile-time overflow this task found at that exact boundary (release-profile-only; `cargo check` in dev profile does NOT catch it) — see the report §6.
    > - **Evidence:** `R25_3_FLUSH_N_SWEEP_GATE.md` (full report); `R25_3_FLUSH_N_SWEEP_GATE_summary.csv`.
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L44`. (Corrected task #1143, 2026-08-19: this pointer previously cited a nonexistent `§ L13`; the archive's own back-link comment at its `### L44` section — "Back-link: `docs/perf/OPEN_ITEMS.md`, item 44 ... 'R25-3 — `FLUSH_N` sweep ...'" — confirms `L44` is this item's correct archive section.)

16. **R27-11 — reservation-only overflow tier (MOVED here from `[D]` item 15;
    R29-3/task #434). Trigger (b) FIRED and ANSWERED by R32-13/task #504 —
    still does not open the design.**

    > **Current state**
    > - **Status:** honest reject — NOT recommended; trigger 2 measured and does NOT fire (Linux). Trigger (b) below (Windows) fired R32-13/task #504 and ALSO does not fire.
    > - **Current number/verdict:** LINUX (R29-3): (1+2+3) avoidable = ~24K ns = **1.0-1.3%** of
    >   the decommit→reserve segment-lifecycle cycle (across 2 saved runs); (4+5)
    >   irreducible page-fault cost = **98.7-99.0%**. Additionally, `MADV_DONTNEED`
    >   decommit costs ~196-217K ns — MORE than the entire avoidable overhead — so
    >   the reservation-only design would be a NET LOSS on Linux (per-page PTE walk
    >   of 1,006 pages > bulk VMA teardown of `munmap`). WINDOWS (R32-13, task
    >   #504, native measurement — first Windows-native artifact in this corpus):
    >   avoidable share is **4.3-4.8% (median 4.60%)** across 3 runs — LARGER than
    >   Linux's 1.0-1.3% (mechanistically explained: Windows pays 2 real syscalls
    >   per reserve+commit, `VirtualAlloc(MEM_RESERVE)` then `VirtualAlloc(MEM_COMMIT)`,
    >   plus a 2x VA over-reservation Linux's single eager `mmap` avoids) but STILL
    >   well under the 20% materiality threshold — page-fault cost dominates at
    >   95.2-95.7% on Windows too. A NEW finding along the way: on Windows,
    >   `VirtualAlloc(MEM_COMMIT)` costs ~2x MORE than `VirtualAlloc(MEM_RESERVE)`
    >   (median 9,133 ns vs 4,580 ns, consistent across all 3 runs) — the OPPOSITE
    >   of what a "reserve must search/carve, commit is just accounting" mental
    >   model would predict.
    > - **Next trigger:** trigger (a) (segment size shrinks dramatically) remains
    >   untested. Trigger (b) (Windows) is now CLOSED — fired, measured, does not
    >   change the verdict. No new trigger opened by R32-13; the design stays
    >   deferred on both platforms now measured.
    > - **Evidence:** `R29_3_DECOMMIT_RESERVE_DECOMPOSITION_GATE.md` (the
    >   Linux decomposition) + `R32_13_WINDOWS_RESERVE_COMMIT_DECOMPOSITION_GATE.md`
    >   (task #504, the Windows decomposition + reserve-vs-commit split +
    >   `_summary.csv` + `_raw_r32_13_run{1,2,3}.log`).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L16`.

17. **R29-10 — alloc-hit `clear_magazine` block's per-pop cost (R3's
    never-isolated honest-reject cost, finally measured).**

    > **Current state**
    > - **Status:** honest reject — measured & CLOSED; NOT recommended, no standalone follow-up.
    > - **Current number/verdict:** the alloc-hit RAD-5 E4 `clear_magazine` block (`segment_base_of_ptr` + `SegmentMeta::new` + `magazine_bitmap` + `clear_magazine`, runs on EVERY magazine hit under `production`) = **12.19 Ir/hit** (195 Ir / 16 hits; two independent `npm run iai` runs, byte-identical). Decomposition: **~9.03 Ir `segment_base_of_ptr`** (R23-1's isolated figure for the same function, reproduced byte-identical) + **~3.16 Ir** bitmap-RMW residual. That is **54.5% of a magazine hit** (the hit reproduced at R23-3's 22.4 Ir/op exactly).
    > - **Next trigger:** NONE (closed). R3's correctness NO-GO on *deferring* the clear stands (the 12.19 Ir is a fixed per-hit cost, not a tunable one), and the dominant sub-cost (`segment_base_of_ptr`, ~9 of the 12 Ir) overlaps item 1's R22-17 header-first-design open item — there is no NEW standalone lever specific to `clear_magazine`. The one theoretical lever (cache the segment base alongside the slot pointer in the tcache) is speculative, doubles magazine per-slot footprint, and per R26-7's Heisenberg lesson would need an in-context A/B on `small_churn_16b` — explicitly a SEPARATE task if ever pursued, NOT opened here.
    > - **Evidence:** `R29_10_ALLOC_HIT_CLEAR_MAGAZINE_ISOLATION_GATE.md` + `_summary.csv` + `_raw_r29_10_run1.log` / `_raw_r29_10_run2.log`; `IAI_BASELINE.md`'s R3 honest-reject (the origin — "no iai baseline was taken; there is nothing to measure", now corrected in place by a dated append-note).
    > - **Dated update (2026-10-06, R12-02):** the shipping `clear_magazine_on_issue` had drifted from this mask to a two-level `canonical_root_for(..).expect(..)` lookup (22.5625 Ir/hit). Restored to the mask, which is the 12.19 Ir baseline above (12.1875 Ir/hit, 195/16): `docs/perf/R12_02_MAGAZINE_MASK_GATE.md`. This item stays closed.
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L17`.

18. **X4 (2026-07-05) — two recycle experiments (`TCACHE_CAP` 16→32 and a 64-bit
    bloom signature gating the M2 scan), both rejected.**

    > **Current state**
    > - **Status:** honest reject — NOT recommended; both sub-experiments declined.
    > - **Current number/verdict:** **A — `TCACHE_CAP` 16→32: REJECT.** Every bench regressed, including the explicit target (recycle **+32,305** Ir; churn +22.3k; cold +25.3k; large +18.3k) — the bench shapes don't refill-miss enough to amortize a doubled cap (each refill/flush just got twice as large). Confirms the FASTBIN P6 sweep's "CAP=32+ materially worse". **B — 64-bit bloom signature gating the M2 in-magazine scan: REJECT (the won-front rule).** Recycle won big (−19,147 / −14,235; cold −8,733 / −6,997) but ALL THREE churn benches regressed ~+980 Ir — far past the ±10 hot-path kill threshold (on churn the just-popped block's signature bit is still set, so the gate never skips the scan and is pure overhead; churn is the won front, which the project does not trade).
    > - **Next trigger:** per B's own text — "If a future arc revisits this, the shape to try is a signature that is CLEARED on pop (pop knows the slot index; clearing exactly one bit is sound only with per-slot bits, not a shared bloom — i.e. a 16-bit occupancy mask keyed by slot, which is just the scan again)."
    > - **Evidence:** `docs/perf/IAI_BASELINE.md` "X4 honest-rejects (2026-07-05)" section (lines 219–244). Final tree after X4 = pristine `2a23878` (zero diff; nothing shipped).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L18`.

19. **X6 (2026-07-05) — clz `class_for` vs the 16 KiB `SIZE2CLASS` LUT.**

    > **Current state**
    > - **Status:** honest reject — NOT recommended.
    > - **Current number/verdict:** REJECT. A clz-based `class_for` (14-byte `CLZ_BASE` per-pow2-bucket table + ≤6-step forward scan — the 49-class geometry has 1–5 irregular classes per log2 bucket, no closed form), proven bitwise-identical to the LUT over 8,280,074 (size, align) pairs, measured: churn Ir 0 delta (the compiler const-evals `class_for` for the benches' fixed sizes), `realloc_grow` (the one dynamically-sized path) **+658 Ir** (clz+scan costs more than one indexed load), and **Estimated Cycles regressed on 10/11 benches** (churn +72…+208; recycle +72/+140; multiseg +76; only cold_64b −64). RAM hits unchanged (±4), so the LUT's 16 KiB footprint never surfaced as misses; the scan's extra loads did.
    > - **Next trigger:** per the section's own text — "If a future arc revisits, the trigger should be a REAL-application cache profile (not microbenches) showing SIZE2CLASS lines contending." (The clz implementation and the exhaustive differential test are recoverable from the source section's description.) **NARROWED (2026-08-03, F5/task #505):** the original wording is superseded — a "real-application cache profile showing SIZE2CLASS lines contending" overstates the risk, because the index (`(size-1) >> 4`) is dense from zero, so the table's hot region is exactly as small-size-dominated as the workload itself: sizes ≤1 KiB touch only 1 cache line, ≤4 KiB touch 4, ≤64 KiB touch 64 — the full ~15.8 KiB footprint is reached only by a workload dominated by *large, widely-scattered* small-class sizes (tens of KiB apart, spread across many distinct 1 KiB-wide index bands), and such a workload is inherently allocation-rate-limited elsewhere (each op already moves ≥16 KiB of payload, so one extra L2 hit on a class lookup is noise). The narrowed trigger: **"a real application whose size distribution is dominated by scattered ≥16 KiB small-class sizes"** — not any cache profile naming SIZE2CLASS, only one with that specific distribution shape. A hybrid variant (direct-indexed LUT for small sizes + clz-computed for large, mirroring mimalloc's `pages_free_direct[]` + `_mi_bin()` split) was considered and explicitly NOT recommended even if the trigger fires: per the density argument, the ~15.75 KiB the hybrid would remove is exactly the part that was never hot, so its expected win is ≈0, while it adds a branch on `size` to the hottest path in the allocator — the shape X4-B's "won-front" rule (item 18 above) already rejects.
    > - **Evidence:** `docs/perf/IAI_BASELINE.md` "X6 honest-reject (2026-07-05)" section (lines 246–268); `docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md` §F5 (2026-08-03, task #505 — re-assessment confirming REJECT still holds and "deader" than originally judged; trigger-narrowing rationale and the hybrid-variant analysis in full).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L19`.

20. **X5 (2026-07-05) — per-class segment-queue bitmap (cheapest variant).**

    > **Current state**
    > - **Status:** honest reject — NOT recommended *for the measured regime* (correctness-proven and recoverable; not a refutation of the idea).
    > - **Current number/verdict:** REJECT. The cheapest sound variant (a per-segment `u64` bitmap of non-empty classes, bit `c` set ⟺ `BinTable.head(c) != FREE_LIST_NULL`, maintained at every empty↔nonempty transition, consulted by `find_segment_with_free` instead of loading the BinTable head cache line) was implemented, correctness-proven by 8 dedicated regression tests (counterfactual-verified: disabling any one transition makes the invariant test FAIL), and measured: it regressed the designated judge (`multiseg_cold_256k` +273 Ir) AND the won front (the four churn benches **+9 Ir** each, just under the ±10 kill threshold; recycle +810; cold +400). Mechanism: at n=3 segments the maintenance RMW (load `free_classes`, OR/AND a mask, store) on every empty↔nonempty dealloc transition is a net cost, and the `free_classes` load sits in the SAME cache line as the header already read for `kind_at` — the "avoid a BinTable-line load" premise does not hold here (no extra cache line to avoid).
    > - **Next trigger:** per the section's own text — "a future arc that adds a ≥64-segment bench (or profiles a real application) may flip the verdict. The shape to revisit is the FULL per-class queue (skip non-matching segments entirely, not just a per-segment bit probe)." (The structural argument only materialises at n_segments ≫ 3, which no current bench models — `multiseg_cold_256k` spans only 3.)
    > - **Cross-reference (added 2026-07-31, task #479):** this item's
    >   "≥64-segment bench" trigger is now the CANONICAL wording for the
    >   shared precondition item 34 below consolidates across four
    >   independently-filed items (this one, T10/item 22, R1/item 23,
    >   R15-1/item 9) — see item 34 for the single cross-item statement; this
    >   entry's own history and evidence stay here unchanged.
    > - **Evidence:** `docs/perf/IAI_BASELINE.md` "X5 honest-reject (2026-07-05)" section (lines 270–365, full measurement table included there). Final tree after X5 = pristine `490974d` (zero diff; nothing shipped).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L20`.

21. **G1 (2026-07-10) — magazine double-free oracle fold into `AllocBitmap`.**

    > **Current state**
    > - **Status:** honest reject — NOT recommended; not implemented (zero diff for G1 specifically; task #50's other sub-parts landed independently).
    > - **Current number/verdict:** REJECT. Folding the in-magazine double-free scan into `AllocBitmap` requires *inverting* existing load-bearing optimizations at multiple call sites (not a free relabeling): `refill_class_bump_impl`'s freelist-drain leg + `refill_class_bump`'s bump-carve leg both call `mark_alloc` on a premise that becomes false once the destination can be the magazine instead of the user; `reclaim_offset_checked`'s cross-thread ring-drain path already runs `is_free(off)` PLUS a separate `is_in_magazine` O(count) scan specifically because today's bitmap is blind to magazine residency — folding residency into the bit would make `is_in_magazine` redundant, a real behavior change to the H1-adjacent cross-thread reclaim protocol. A single alloc can legitimately set up to 32 consecutive bits (1 requested + `REFILL_BATCH`=31 refilled), which the simple "set on push, clear on pop" framing did not account for. Measured: the magazine-hit benches targeted show **exactly 0.0 Ir/op delta** (no code changed). M2 counterfactual tests confirmed non-vacuous (temporarily broke → went RED as expected).
    > - **Next trigger:** per the section's own text — "the shape to try is NOT a simple bit redefinition but a design that (a) audits and updates every `mark_alloc`/`mark_free` call site's semantics consistently (the four sites named, at minimum), and (b) resolves whether `is_in_magazine`'s separate scan in `reclaim_offset_checked` becomes provably redundant or must be kept for the cross-thread case specifically — that analysis was not completed here … and is the actual blocker, not a fundamental soundness objection to the idea."
    > - **Evidence:** `docs/perf/IAI_BASELINE.md` "G1 honest-reject (2026-07-10)" section (lines 530–591).
    > - **Cross-reference (added 2026-08-02, task #497):** the non-semantics-
    >   changing sibling this item's own "next trigger" implicitly ruled out
    >   as sufficient (a shared-storage form that keeps both oracles'
    >   semantics independent) WAS attempted — see item 45 below (F1b,
    >   `docs/perf/R32_6_DUAL_BITMAP_GATE.md`). It confirmed the correctness
    >   distinction from G1 is real (no semantics inversion, all four named
    >   call sites unaffected in meaning) but was independently rejected on
    >   MEASURED COST: every bitmap-touching bench regressed past the ±10 Ir
    >   kill gate. So G1's specific semantics objection is closed as "not the
    >   only blocker in this region" — a correctness-safe merge is possible,
    >   it is simply not cheap enough to ship, for a different, orthogonal
    >   reason (single-plane call-site addressing cost).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L21`.

22. **T10 (2026-07-12) — per-class "last found segment" hint for `find_segment_with_free` (NO-GO, reverted).**

    > **Current state**
    > - **Status:** NO-GO, honest reject — reverted (one orthogonal sub-finding KEPT; see below).
    > - **Current number/verdict:** NO-GO. A per-class `find_hint: [u16; SMALL_CLASS_COUNT]` "last found segment" hint (verified pre-check at scan top, written ONLY on a successful full scan — zero hot-path maintenance) failed the churn kill gate (±10 raw Ir, X4-B precedent): the `[u16; 49]` array init at `AllocCore::new` costs a constant **+44 Ir on every heap construction** (isolated cleanly by `large_alloc_free_cycle`'s raw delta — that bench touches no small class, so its entire +44 Ir IS the array init), and the four churn benches landed at **+46 raw Ir** (~5× the threshold). Cold/recycle landed flat (+0.1 Ir/op) — far below the −15…−25 Ir/op GO target; the O(n) scan at n=3 is 3 cache-hot iterations. Only the two multi-segment judges moved (`multiseg_cold_256k` −4.2 Ir/op, `seg_cycle_decommit_256k` −6.6 Ir/op) — the SAME figures X5/R1 reached.
    > - **Next trigger:** per the section's own text — "A future arc that adds a ≥64-segment bench (or profiles a real application with 100+ long-lived small segments) may flip this verdict; the correctness-proven hint shape is recoverable from this entry's description. The shape to revisit is the FULL per-class queue (skip non-matching segments entirely), since a per-class hint alone already loses to the bootstrap cost at n=3." NOTE (kept sub-finding): T10's other, lower-risk sub-finding (`class_for` align>16 jump-ahead walk over `SIZE2CLASS`, perf#9) is **KEPT** — orthogonal to this NO-GO, pure integer arithmetic, correctness-pinned by `tests/size_classes_slow_path_equivalence.rs`.
    > - **Cross-reference (added 2026-07-31, task #479):** consolidated with
    >   X5/item 20, R1/item 23, and R15-1/item 9 under the single shared
    >   "≥64-segment macro-bench" precondition — see item 34 below for the
    >   canonical cross-item statement; this entry's own history and
    >   evidence stay here unchanged.
    > - **Evidence:** `docs/perf/IAI_BASELINE.md` "T10 honest-reject (2026-07-12)" section (lines 1088–1204, full measurement table included there).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L22`.

23. **R1 (2026-07-13) — per-segment availability hint for `find_segment_with_free` (NO-GO, clean revert).**

    > **Current state**
    > - **Status:** NO-GO, honest reject — clean revert (working tree byte-identical to pre-experiment).
    > - **Current number/verdict:** NO-GO — the **fourth independent attempt** at this scan (after X5's per-segment bitmap and T10's per-class hint array). A single verified pre-check hint (`find_hint_slot: u32`, init `u32::MAX` = none, written on successful full scan, zero hot-path maintenance, sound-by-construction false-positive-only failure mode) PASSED the churn kill-gate (±10 Ir) at **+3 raw Ir** (the best of all three attempts — better than T10's +46 and X5's +9), but MISSED the cold/recycle target by a wide margin (+0.0…+0.1 Ir/op vs the campaign's −15…−25 Ir/op GO target): those benches fit entirely in the primordial segment (n=1, a one-iteration scan), so no scan optimization of any shape can help them. Only the two multi-segment judges moved (`multiseg_cold_256k` −4.3 Ir/op, `seg_cycle_decommit_256k` −6.6 Ir/op) — the SAME −4.3/−6.6 T10 already reached and was rejected for.
    > - **Next trigger:** per the section's own text — "A future arc that adds a genuine ≥64-segment bench (or profiles a real long-lived-process workload with 100+ simultaneously-live small segments) is the prerequisite for re-opening R1/X5/T10 — not a new algorithmic attempt at the current bench scale. The correctness-proven hint shape here (verified pre-check, zero hot-path cost, sound-by-construction false-positive-only failure mode) is the recommended starting point if that day comes." The structural barrier (every current bench models ≤3 live segments) is now confirmed a fourth time (X5, T10, R1's design-time Tier-A analysis, and this measured result).
    > - **Cross-reference (added 2026-07-31, task #479):** this item's own
    >   text already names X5/T10 as sharing this precondition; item 34 below
    >   makes that explicit as a standalone consolidated entry and adds
    >   R15-1/item 9 as a fourth instance of the same family — see item 34
    >   for the single cross-item statement; this entry's own history and
    >   evidence stay here unchanged.
    > - **Evidence:** `docs/perf/IAI_BASELINE.md` "R1 honest-reject (2026-07-13)" section (lines 1285–1354, full measurement table included there).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L23`.

24. **R5-R2b (2026-07-14) — the wall-clock churn regression signal is NOT an algorithmic/Ir regression (honest reject of the regression hypothesis).**

    > **Current state**
    > - **Status:** honest reject of the "algorithmic regression" hypothesis — the planned IAI-based bisection is moot by construction (closed without a source change).
    > - **Current number/verdict:** R5-R2 (the parent finding, `docs/perf/R5_R2_CHURN_REGRESSION_PAIRED_AB.md`) used a rigorous paired A/B wall-clock protocol (20 alternating process-level reps, paired t-stat 3.94–5.27, sign test 17–19/20) to confirm a REAL, non-noise ~14–29% wall-clock slowdown on `global_alloc_churn`/SeferAlloc between baseline `e6b9b3a` and then-`HEAD`. R5-R2b re-measured the SAME window with `npm run iai` (the project's designated deterministic judge) and found `Ir` got FASTER, not slower: `small_churn_16b`/`churn_256b` 42,880 → 34,036 (−8,844 / **−20.6%**), `churn_write_256b` −20.3%; `EstCycles` and RAM hits moved the same direction by a similar/larger margin (e.g. `churn_256b` RAM hits 4,870 → 781). `Ir` is deterministic (byte-identical back-to-back at the same commit), so there is no `Ir` regression in this window to bisect.
    > - **Next trigger:** **no revisit trigger for the closed hypothesis** (it was refuted, not deferred). The section explicitly calls the one adjacent open thread — a possible Windows-native effect invisible to Ir (real page-fault/`VirtualAlloc`/decommit costs, TLB behavior, ASLR/base-address-dependent cache conflicts, or a codegen divergence between the `x86_64-pc-windows-msvc` and WSL/Linux target triples, since R5-R2's wall-clock numbers came from a native Windows release build while `npm run iai` drives a Linux/Valgrind-simulated binary) — a "NEW investigation, not a continuation of R5-R2b's now-closed algorithmic-regression hypothesis", which would need Windows-native tooling (ETW / a Windows perf-counter harness) this project does not currently have wired up.
    > - **Cross-reference (2026-08-03, R32-13/task #504):** R32-13 supplies
    >   the first real Windows-native OS-interface (`VirtualAlloc`/`VirtualFree`)
    >   measurement since this item was filed, decomposing a fresh-segment
    >   reserve/commit/decommit/release cycle and finding the avoidable
    >   (non-page-fault) share is 4.3-4.8% on Windows (vs 1.0-1.3% on Linux,
    >   R29-3) — a real, mechanistically-explained difference (2 Windows
    >   syscalls per reserve+commit + 2x VA over-reservation vs Linux's single
    >   eager `mmap`), but measured on a DIFFERENT workload regime (fresh
    >   4 MiB segment cycles, not small-object churn) from this item's own
    >   `global_alloc_churn` signal. **Explicitly NOT claimed to explain this
    >   item's signal** — per the survey that triggered R32-13
    >   (`docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md` F11:
    >   "I am not claiming this finding explains that... I am pointing out
    >   that the Windows OS-interface layer is the single largest unmeasured
    >   surface in this codebase") — recorded here only as the first
    >   quantified data point on that surface, not a resolution of this
    >   item's still-open Windows-native investigation.
    > - **Evidence:** `docs/perf/IAI_BASELINE.md` "R5-R2b honest-reject (2026-07-14)" section (lines 1356–1430); parent `docs/perf/R5_R2_CHURN_REGRESSION_PAIRED_AB.md` (the wall-clock finding this entry closes); `docs/perf/R32_13_WINDOWS_RESERVE_COMMIT_DECOMPOSITION_GATE.md` (task #504, the cross-reference above).
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L24`.

34. **The ≥64-live-segment macro-bench precondition — harness NOW EXISTS
   (R32-9/task #500, 2026-08-02) but does not yet model the fragmented/holey
   multi-class Small-directory state the four items actually need
   (R34-2/task #521 cross-ref, 2026-08-04). ONE canonical precondition for
   FOUR independently-filed items (X5/item 20, T10/item 22, R1/item 23,
   R15-1/item 9), consolidated here per the R30-post-response review's own
   observation that they all wait on the identical thing (filed 2026-07-31,
   R31-7d1+R31-13/task #479).**

   > **Current state**
   > - **Status:** [L] low-priority — the shared macro-bench harness NOW
   >   EXISTS (`benches/macro_multiseg_steady_state.rs` +
   >   `examples/r32_9_macro_multiseg_steady_state_ab_gate.rs`, R32-9/task
   >   #500, 2026-08-02 — see the dated UPDATE below), so this item's own old
   >   "does the missing artifact exist" blocking question is RESOLVED. The
   >   harness does NOT yet model the fragmented/holey multi-class Small-
   >   directory state X5/T10/R1/R15-1 actually need (R34-2/task #521 cross-
   >   ref below), and none of the four mechanisms has been re-judged under
   >   it — so the item stays open as "precondition met, re-judgment not yet
   >   done", NOT as "structural blocker / no harness". Cross-referenced FROM
   >   items 9, 20, 22, 23 below, which each keep its own full independent
   >   history untouched (append-only) and points HERE for the shared
   >   precondition instead of separately restating it.
   > - **Current number/verdict:** four independent NO-GO/deferred findings,
   >   spanning three separate scan/hint mechanisms plus one drain-scan
   >   design study, all bottomed out on the SAME structural wall: every
   >   bench this project currently runs models **at most 3 simultaneously
   >   live small segments** (`multiseg_cold_256k` — the widest one — spans
   >   only 3), so any optimization whose payoff scales with segment COUNT
   >   (a per-segment/per-class scan, hint, or queue) is structurally
   >   invisible to measurement here regardless of its real-world value:
   >   - **X5 (item 20)** — per-class segment-queue bitmap: REJECT at n=3
   >     (maintenance RMW cost dominates; no cache line actually avoided at
   >     this scale). Its own text: "a future arc that adds a ≥64-segment
   >     bench... may flip the verdict."
   >   - **T10 (item 22)** — per-class "last found segment" hint: NO-GO (the
   >     `[u16; 49]` init cost alone exceeds the churn kill-gate at n=3; only
   >     the two multi-segment judges moved, and only by the same
   >     −4.2/−6.6 Ir/op X5 and R1 also found). Its own text: "a future arc
   >     that adds a ≥64-segment bench (or profiles a real application with
   >     100+ long-lived small segments) may flip this verdict."
   >   - **R1 (item 23)** — per-segment availability hint: NO-GO, the
   >     FOURTH independent attempt at this exact scan, explicitly framed as
   >     confirming the barrier "a fourth time (X5, T10, R1's design-time
   >     Tier-A analysis, and this measured result)." Its own text is the
   >     most direct statement of the shared precondition: "a future arc
   >     that adds a genuine ≥64-segment bench (or profiles a real
   >     long-lived-process workload with 100+ simultaneously-live small
   >     segments) is the prerequisite for re-opening R1/X5/T10 — not a new
   >     algorithmic attempt at the current bench scale."
   >   - **R15-1 (item 9)** — nonempty-summary-word optimisation for
   >     `drain_dirty_segments`: honest reject, ceiling below the task's own
   >     noise floor at the current scale. Its own trigger is worded
   >     slightly differently (`MAX_SEGMENTS` raised by a large factor, OR a
   >     much-higher producer-class fan-in than N=8) but is the SAME family
   >     of precondition — a macro-bench with far more live segments/higher
   >     fan-in than any current bench models — not an independent,
   >     unrelated trigger.
   >   Three of the four (X5, T10, R1) use IDENTICAL "≥64-segment" wording
   >   independently arrived at across three separate rounds (2026-07-05,
   >   2026-07-12, 2026-07-13) — strong convergent evidence this is one real
   >   gap, not four coincidentally-similar ones. `docs/reviews/2026-07-30-fm-acceleration-review.md`
   >   §2.3, §4 item 5, and §5 action 7 independently name this same
   >   consolidation as worth doing ("four of them wait on ONE AND THE SAME
   >   nonexistent artifact... worth recording as a standalone item, not
   >   four unconnected triggers").
   > - **Next trigger (the ONE shared precondition all four items above now
   >   point to):** a macro-bench (or a profile of a real long-lived
   >   application) that models **≥64 simultaneously-live small segments**
   >   in a long-lived-process shape (R1's phrasing: "100+
   >   simultaneously-live small segments"), built as its own scoped task —
   >   NOT attempted by this entry, which is a docs/index reorganization
   >   only, per this task's explicit instruction. Building that one
   >   macro-bench either (a) reopens all four items for a fresh
   >   re-attempt at their respective mechanisms under conditions where the
   >   payoff would finally be visible, or (b) if the mechanisms still show
   >   no material win at realistic scale, closes the whole family
   >   permanently with one measurement instead of leaving four separate
   >   "someday" triggers that a future round could re-open one at a time
   >   without ever seeing the full multi-segment picture. Scoping the
   >   macro-bench itself (workload shape, segment-count target, whether it
   >   is a criterion bench vs. a `paired-ab-runner.mjs` process-level judge,
   >   which of the four mechanisms to re-attempt first) is deliberately left
   >   to whichever future round takes this on — out of scope for this
   >   consolidation task.
   > - **Evidence:** `docs/perf/IAI_BASELINE.md` "X5 honest-reject
   >   (2026-07-05)" / "T10 honest-reject (2026-07-12)" / "R1 honest-reject
   >   (2026-07-13)" sections; `R15_1_MAX_SEGMENTS_DRAIN_SCAN_COST.md` §7;
   >   `docs/reviews/2026-07-30-fm-acceleration-review.md` §2.3 ("Нет
   >   бенча с ≥64 живыми сегментами..."), §4 item 5, §5 action 7.
   > - **UPDATE (2026-08-02, R32-9/task #500): the missing artifact now
   >   EXISTS.** `benches/macro_multiseg_steady_state.rs` (Linux-only
   >   `iai-callgrind` bench, same platform-gating shape as
   >   `benches/perf_gate_iai.rs`) and its portable wall-clock companion
   >   `examples/r32_9_macro_multiseg_steady_state_ab_gate.rs` both
   >   establish an 80-segment floor (>= 64, oracle-verified via the new
   >   `HeapCore::dbg_table_count`, `src/registry/heap_core_diag.rs`) held
   >   live through a steady-state mixed Small+Large churn region, in
   >   single-thread (`multiseg_steady_state_1t`) and 4-thread
   >   (`multiseg_steady_state_mt4`) variants. Full design, path-activation
   >   oracle rationale, and first smoke-test numbers (wall-clock only — no
   >   Linux host was available to obtain real `Estimated Cycles`/RAM-hit
   >   numbers this task; that remains for a Linux-side follow-up) in
   >   `docs/perf/R32_9_MACRO_MULTISEG_STEADY_STATE_HARNESS.md`. Per that
   >   report's own §1: this DIRECTLY satisfies X5/T10/R1's own stated
   >   ">=64-segment bench" trigger; R15-1's trigger is only PARTIALLY
   >   satisfied (the live-segment-count half, not its separate
   >   producer-class-fan-in half — see that report's §1 for the
   >   distinction). No mechanism was re-attempted under the new harness in
   >   this task (infrastructure-only, per this task's own scope).
   >   This item stays open (a macro-bench existing is not the same as
   >   X5/T10/R1/R15-1 being re-judged and closed) but its own blocking
   >   precondition — "does the missing artifact exist" — is now resolved.
   > - **CORRECTION (2026-08-02, R32-10/task #501):** this item's own text
   >   said "#501 (`OWN_CACHE_SIZE`, F2) is the next task expected to
   >   actually use it" — that expectation did NOT hold. F2's own workload
   >   requirement (repeated in-place `realloc`/probe traffic on K
   >   concurrently-LIVE Large objects, never freed) is structurally
   >   DIFFERENT from this item's `macro_multiseg_steady_state` harness
   >   (whose churn step frees+reallocates only ONE Large object per round,
   >   rotating through the large-cache's slots — nowhere near enough
   >   simultaneously-"hot" bases to exercise `OWN_CACHE_SIZE` thrashing).
   >   R32-10 built a SEPARATE, purpose-built K-sweep harness instead
   >   (`examples/r32_10_own_cache_tier1_thrash_gate.rs`) — see
   >   `docs/perf/R32_10_OWN_CACHE_TIER1_THRASH_GATE.md` §2 for the full
   >   reasoning (including two false starts that tried adapting a
   >   free+realloc rotation shape closer to this item's harness and found
   >   it structurally incapable of showing any `OWN_CACHE_SIZE` effect).
   >   This item's X5/T10/R1/R15-1 family remains the correct target for
   >   `macro_multiseg_steady_state`; F2 was never actually in its scope.
   > - **BENCH-REVIEW CROSS-REF (2026-08-04, R34-2/task #521):** the
   >   `docs/reviews/2026-08-04-r32-r33-global-bench-readonly-review.md` §8
   >   independently confirms the harness does not yet satisfy the SPECIFIC
   >   state requirement — the R32-9 harness models 80 dedicated **Large**
   >   segments + one Small churn class, not the "64+ live **Small** segments
   >   with holes, multiple classes, controlled directory misses / remote frees /
   >   pool transitions" shape X5/T10/R1/R15-1 actually need. So the harness
   >   EXISTS (resolving this item's own old "does the missing artifact exist"
   >   question) but has not yet re-judged any of the four mechanisms. Evidence
   >   needed to turn this into a real re-judgment task: a variant of the harness
   >   that establishes ≥64 simultaneously-live SMALL segments across several
   >   classes with inter-class holes, under `production` features, profile-first
   >   then A/B.

35. **`batch-api` real-downstream-consumer scouting pass #2 — R23-7's
    NO-CONSUMER decision RECONFIRMED (2026-07-31, R31-7d1+R31-13/task #479);
    no new candidate found, no public API expanded, no further batch
    micro-tuning done.**

   > **Current state**
   > - **Status:** RECONFIRMED — same verdict as R23-7 (`docs/perf/R23_7_BATCH_API_CONSUMER_STATUS.md`,
   >   task #376, 2026-07-27), independently re-checked against the CURRENT
   >   tree rather than assumed still true. Triggered by
   >   `docs/reviews/2026-07-30-r30-post-response-readonly-review.md`'s "What
   >   can still be accelerated strongly" item 4 + "Recommended next wave"
   >   item 6, which explicitly asked whether a real downstream owner (object
   >   pool, arena, ECS/storage slab, runtime task allocation, or any crate
   >   already allocating/freeing homogeneous groups) has emerged since R23-7 —
   >   NOT a request to reopen R23-7's decision itself.
   > - **What was checked (against the tree at this task's start, `HEAD` =
   >   `0a34ba1`):**
   >   1. **In-tree growth since R23-7.** Grepped every `src/`, `crates/`,
   >      `examples/` file for `.alloc_batch(`/`.dealloc_batch(` call sites
   >      outside the API's own definition/forwarding/test files — the only
   >      call sites remain `src/global/sefer_alloc.rs`'s four forwarding
   >      calls into `HeapCore::alloc_batch`/`dealloc_batch` (the
   >      `#[doc(hidden)]` registry layer) and the `fallback::with_heap` path
   >      — structurally identical to R23-7's own §2 finding, not a new
   >      caller.
   >   2. **Every current `crates/` workspace member read for a
   >      homogeneous-group alloc/free shape**, since three (`region`,
   >      `ring-mpsc`, `tagged-index-stack`) postdate or were not enumerated
   >      in R23-7's own file list: `region` is a `slotmap`-backed handle
   >      store (`slotmap::SlotMap` does its own internal storage
   >      management, never calls into `SeferAlloc::alloc_batch`); `ring-mpsc`
   >      is `no_std` + allocation-free by design (fixed-capacity ring,
   >      caller-supplied or owned-array backing, no heap allocation at all
   >      in its hot path); `tagged-index-stack` is `no_std` +
   >      `#![forbid(unsafe_code)]` + explicitly allocation-free (a bare
   >      index recycler with no backing storage of its own) — its own doc
   >      comment MENTIONS "object pools, entity-component stores" as
   >      prior art this primitive is *for*, but the crate itself is not
   >      such a consumer; it is infrastructure a future consumer could be
   >      built on, not one that exists today. None of the three calls
   >      `alloc_batch`/`dealloc_batch`, or would naturally: none owns a
   >      homogeneous-group allocate/free lifecycle that isn't already
   >      served by its own fixed/caller-supplied storage.
   >   3. **R23-7's own three named falsifiability triggers, re-checked
   >      individually:**
   >      - **Trigger 1 (a real internal consumer emerges)** — NOT fired. No
   >        bulk-deserialize path, batch node-construction step, or
   >        `Vec::with_capacity`-style bulk-reservation helper exists or is
   >        seriously scoped anywhere in this tree.
   >      - **Trigger 2 (a downstream project adopts/requests batch-shaped
   >        allocation)** — NOT fired; no issue/PR/reported workload of that
   >        shape exists in this repository to check against (this is a
   >        library repo, not one with a live external-user feedback
   >        channel visible in-tree).
   >      - **Trigger 3 (`dealloc_batch` gets batch-optimized)** — this ONE
   >        trigger DID fire, but earlier and for an unrelated reason:
   >        R24-8 (task #386, `docs/perf/R24_8_DEALLOC_BATCH_INTERNALS_GATE.md`)
   >        already amortizes `dealloc_batch`'s magazine-overflow flush into
   >        batched `AllocCore::flush_class` calls (`src/registry/heap_core_dealloc_batch.rs`,
   >        confirmed by reading `dealloc_batch_small`'s current body — the
   >        `STAGE_CAP`-chunked staging buffer flushes via `flush_class`, not
   >        a per-block loop). This closes trigger 3's MECHANISM condition,
   >        but per trigger 3's own text the point of firing it was to make
   >        "worth re-measuring end-to-end" — and there is still no end-to-end
   >        consumer to measure it against. A mechanism improving in isolation
   >        does not manufacture the missing caller; this is the same
   >        Box/Vec-path-gains-nothing-without-adoption point R23-7 §2's
   >        headline and the R30-post-response review's own item 4 both make.
   > - **Verdict:** **NO new candidate found. R23-7's decision stands,
   >   unchanged, reconfirmed by independent re-check rather than assumed.**
   >   Per this task's explicit scope, the public `batch-api` surface was NOT
   >   expanded and no further batch micro-tuning was performed under either
   >   outcome — this entry is a scouting-pass record, not an implementation
   >   task.
   > - **Next trigger:** unchanged from R23-7 §4 — any ONE of: (1) a real
   >   in-tree consumer is implemented or seriously scoped; (2) a downstream
   >   user demonstrably requests/adopts batch-shaped allocation with a
   >   concrete size/batch distribution; (3) [ALREADY FIRED, see above —
   >   retained here only as a historical marker, not an open sub-trigger].
   >   If a future round finds a real candidate under (1) or (2), the
   >   required judge per the R30-post-response review's own framing is
   >   **end-to-end latency AND retained memory** for the actual downstream
   >   workload — not another allocator-only micro-timing arm (R8-7/R9-9/
   >   R10-7's per-op-in-isolation numbers already answer the mechanism
   >   question; what would be new is the adoption's real effect on the
   >   consumer's own workload).
   > - **Evidence:** `docs/perf/R23_7_BATCH_API_CONSUMER_STATUS.md` (the
   >   original decision + falsifiability clause, re-confirmed rather than
   >   re-derived here); `docs/reviews/2026-07-30-r30-post-response-readonly-review.md`
   >   "What can still be accelerated strongly" item 4, "Recommended next
   >   wave" item 6 (the trigger for this reconfirmation);
   >   `docs/perf/R24_8_DEALLOC_BATCH_INTERNALS_GATE.md` (trigger 3's actual
   >   firing, pre-dating this task); `src/global/sefer_alloc.rs`,
   >   `src/registry/heap_core_dealloc_batch.rs`, `crates/sefer-region/src/region.rs`,
   >   `crates/ring-mpsc/src/lib.rs`, `crates/tagged-index-stack/src/lib.rs`
   >   (the files read for this reconfirmation).
   > - **BENCH-REVIEW CROSS-REF (2026-08-04, R34-2/task #521):** the
   >   `docs/reviews/2026-08-04-r32-r33-global-bench-readonly-review.md` §6
   >   reiterates this item's own verdict — the batch mechanism gives 1.5–2.1×
   >   on warm AllocCore but only 1.1–1.6× through the production surface, and
   >   "Большой практический выигрыш появится только при реальном потребителе."
   >   Evidence needed to turn this into a real task (the bench review's
   >   framing, not a new trigger): ONE end-to-end consumer pilot — integration
   >   into an arena/slab/object-pool, batch 8–64 with mixed lifetimes and
   >   partial failure, measured end-to-end latency/throughput AND RSS — not
   >   another allocator-only micro-timing arm. The API stays `#[doc(hidden)]`
   >   until a proven consumer exists.

27. **R29-13 — large-cache `headroom_bytes` (default 256 MiB/heap) idle-RSS
    floor measured for the first time; confirmed-by-design, no action taken.
    R30-6 (2026-07-30) closed the "missing benefit-side" trigger this item
    named — see the dated update below. R31-1/R31-12 (2026-07-30, same
    round) NARROWED R30-6's parity claim to "parity at a 64 MiB rounded
    working set" after confirming that claim's workload actually sat AT the
    64 MiB boundary, not below it — see the dated updates below.**

    > **Current state**
    > - **Status:** retention cost CONFIRMED (R29-13); benefit side ALSO measured (R30-6) — a real, evidence-backed candidate headroom value (64 MiB) was identified and is now SHIPPED (not as a default change — `SeferAlloc::new()`'s 256 MiB default is untouched) as the `headroom_bytes` for both `Profile::Balanced` and `Profile::Throughput` (R30-7/task #456, `src/alloc_core/config/profile.rs`).
    > - **Current number/verdict (retention, R29-13):** the shipped 256 MiB default headroom converges, under maximum FORCED decay pressure (`dbg_force_decay_tick` looped to a fixed point), to a **measured floor of ~238–241 MiB/heap retained** (12.4–12.5% of an 8×34 MiB / 288 MiB fill reclaimed, the rest permanently held). Under PURE IDLE (100 ms/1 s/2 s, zero allocation activity), the idle delta is **exactly 0 KiB in all 36 measured arms** (4 headroom values × 3 thread counts × 3 reps) — idle reclaims nothing at ANY headroom setting, not only at 256 MiB. The natural fill/teardown workload never drives even one real decay tick regardless of headroom (`maybe_decay_large_cache`'s first-call timer-priming rule means a tight teardown loop never lets the 1000 ms interval elapse mid-loop) — this is read from source, not inferred, and matches the doc's "does not decay below this level" claim precisely once forced convergence is used to actually observe the floor.
    > - **Current number/verdict (benefit, R30-6, 2026-07-30):** at a representative 48 MiB/burst mixed small+large workload (burst→idle(1200ms, > the 1000ms decay interval)→burst, so a real non-forced decay tick can fire), **64 MiB headroom achieves the IDENTICAL 100.0% hit rate as 256 MiB** (byte-exact across 1/8/32 threads: 8/8, 64/64, 256/256) — the 256 MiB default buys ZERO measured hit-rate benefit over 64 MiB at this scale, while R29-13's own retention floor for 64 MiB (~34-37 MiB/heap) is ~7× smaller than 256 MiB's (~238-241 MiB/heap). 16 MiB and 0 MiB both cost a real, reproducible **12.5-percentage-point hit-rate loss** (87.5% vs 100.0%, exact across all thread counts, not noise) — NOT a free reduction. Latency: through the REAL `#[global_allocator]` (`paired-ab-runner.mjs`, A/B/B/A, n=20 pairs), **no headroom value in {0, 16, 64} MiB shows a statistically significant latency difference from 256 MiB** in this workload (all `|t| < crit(p<0.05)=2.101`; same-vs-same control confirms the harness is not manufacturing a false positive).
    > - **PARITY CLAIM NARROWED (2026-07-30, R31-12/task #476):** independently
    >   confirmed, by reading `AllocCore::alloc_large`'s rounding arithmetic
    >   (`src/alloc_core/large/alloc_core_large.rs:127-194`, whole-`SEGMENT` rounding,
    >   `SEGMENT = 4 MiB`) against R30-6's OWN committed CSV
    >   (`burst1_used_max_bytes = 67108864` = exactly 64 MiB in all 36 rows,
    >   not the 48 MiB the report's prose names), that R30-6's "8 x 6 MiB = 48
    >   MiB" workload actually rounds to a **64 MiB working set** — i.e. R30-6
    >   measured EXACTLY AT the 64 MiB headroom boundary, not below it. The
    >   64-vs-256 MiB tie is therefore **parity at a 64 MiB rounded working
    >   set specifically, NOT general throughput/hit-rate equivalence between
    >   64 MiB and 256 MiB headroom.** R31-1 (task #464, same round,
    >   `docs/perf/R31_1_LARGE_CACHE_HEADROOM_CROSSING_REGIME_GATE.md`)
    >   measured hit rate at two burst sizes that GENUINELY exceed 64 MiB
    >   (128 MiB and 288 MiB, the latter at R29-13's own 34 MiB/object size)
    >   and found the tie BREAKS: 64 MiB headroom costs the same real,
    >   reproducible 12.5-percentage-point hit-rate loss (87.5% vs 100.0%)
    >   that 16 MiB/0 MiB already paid in R30-6, exact and identical at
    >   1/8/32 threads and at both crossing-regime sizes. `Profile::Balanced`
    >   and `Profile::Throughput` (R30-7/task #456, shipped BEFORE this
    >   narrowing) both carry 64 MiB headroom in their doc comments citing
    >   R30-6's now-narrowed parity claim without this regime caveat — see
    >   `src/alloc_core/config/profile.rs:38-45` — flagged here as an input for
    >   R31-9/task #473 (already reworking `Profile`'s doc comments) to
    >   incorporate, not fixed by this measurement-only task.
    > - **Next trigger:** R31-9/task #473 should add the regime caveat (64
    >   MiB headroom preserves full hit-rate parity ONLY up to ~64 MiB burst
    >   occupancy; past that, it costs the same measured 12.5-percentage-point
    >   hit-rate loss as 16 MiB) to `Profile::Balanced`'s/`Profile::Throughput`'s
    >   doc comments and the README profile table. Re-open the underlying
    >   256 MiB SeferAlloc::new() default question only if a future round
    >   wants to change it (not attempted by either measurement task, R30-7,
    >   or R31-1/R31-12).
    > - **CLOSED (2026-07-30, R31-9/task #473):** the trigger fired.
    >   `Profile` was restructured from the flat `{Rss, Balanced, Throughput}`
    >   enum into two independent axes; the old bundled 64 MiB value is now
    >   `LargeCachePolicy::Trimmed64MiB`, whose doc comment
    >   (`src/alloc_core/config/profile.rs`) states the regime caveat explicitly:
    >   "parity...at a 64 MiB rounded working set" + "R31-1...measured BEYOND
    >   that boundary and found the tie BREAKS." README's "Named profiles"
    >   section table carries the same caveat. No further action needed on
    >   this specific trigger; the underlying 256 MiB `SeferAlloc::new()`
    >   default remains unchanged, as this item's own trigger scoped it.
    > - **Evidence:** `docs/perf/R29_13_LARGE_CACHE_RETENTION_GATE.md` (retention) + `docs/perf/R30_6_LARGE_CACHE_HEADROOM_AB_GATE.md` (benefit, + its 2026-07-30 §8 addendum) + `docs/perf/R31_1_LARGE_CACHE_HEADROOM_CROSSING_REGIME_GATE.md` (crossing-regime benefit) + all three reports' `_summary.csv`/`_raw_*.log` companions.
   Full history: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `L27`.

36. **[T, filed 2026-07-31, UNVERIFIED-BY-ME findings from the Round 32 full
    independent review (`docs/reviews/2026-07-31-r32-full-review.md` §11
    P2-2, P2-3, P2-4, P2-5, P2-10)]** Five P2 findings against the round's
    new perf-report tooling (`scripts/capture-measurement-identity.mjs`,
    `scripts/verify-gate-report.mjs`), all against the R31-10 gate report's
    own first real use of that tooling — NOT independently re-verified
    before filing, per this file's own "filed, not fixed" convention (items
    31/33 are the direct precedent). Note: the review's P2-9 (a mechanism
    misattribution in `docs/perf/R31_10_TRIM_CURRENT_THREAD_RSS_GATE.md`
    §0.3) was independently re-verified and fixed directly in the same
    session that filed this item (see that report's own §4 dated
    correction) — NOT included here.

   > **Current state**
   > - **Status:** filed, not fixed or independently re-verified.
   > - **Current number/verdict:** five sub-findings, as the review's own §11
   >   states them (this entry restates, does not re-derive):
   >   - **P2-2** — `scripts/capture-measurement-identity.mjs`'s printed
   >     recovery command (`git show <tree>: -- <path>`) is invalid: git
   >     silently ignores the `-- <path>` and prints the root tree listing,
   >     exiting 0 — a worse failure mode than an error. This exact string
   >     shipped verbatim into `docs/perf/R31_10_TRIM_CURRENT_THREAD_RSS_GATE.md`.
   >     Suggested fix per the review: `git show <tree>:<path>` (no `--`,
   >     verified working by the review).
   >   - **P2-3** — the helper's two identity forms (`treeSha` from
   >     `git write-tree`, i.e. the INDEX; `patchSha256` from `git diff HEAD`,
   >     i.e. the WORKING TREE) are computed from different snapshots, so
   >     they can describe different content if the index and working tree
   >     differ at capture time. R31-10's published `patch_sha256` does not
   >     reproduce via the obvious route. The helper's own
   >     `patchReproduceCommand` also instructs `git apply <saved-patch>`
   >     but the script never saves the patch. Mitigating: the primary form
   >     (tree SHA) is valid and was verified end-to-end by the review — only
   >     the secondary/weaker form is broken.
   >   - **P2-4** — `verify-gate-report.mjs`'s check (d) (prose↔CSV headline
   >     cross-check, R31-5b's headline feature) SKIPped on R31-10's own
   >     report and on 66 of 88 reports corpus-wide, because
   >     `HEADLINE_KEYWORD_RE` requires a headline keyword on the SAME line
   >     as the number, and is unit-agnostic (would likely have false-WARNed
   >     on R31-10's MiB-vs-KiB unit mismatch had it matched at all).
   >     Suggested fix per the review: anchor on a `## Headline`-shaped
   >     section instead of same-line keywords, and add a KiB↔MiB
   >     normalisation pass.
   >   - **P2-5** — check (e) (allocator layer under test) WARNs on 86 of 88
   >     reports, check (f) on 24 — a gate that warns on nearly every input
   >     trains readers to ignore it, and a genuinely new WARN is
   >     indistinguishable from the ~350 pre-existing ones. Suggested fix per
   >     the review: extend the existing (b)/(c) retroactive-exemption
   >     mechanism to (e)/(f), or scope them to reports created after the
   >     rule commit (the pattern `verify-commit-prefixes.mjs` already uses
   >     via `merge-base --is-ancestor`).
   >   - **P2-10** — R31-10's summary-CSV provenance header
   >     (`# commit_sha=`/`# tree_sha=`/`# patch_sha256=`/`# captured_at=`/
   >     `# platform=`) was typed by hand in `examples/r31_10_trim_rss_gate.rs`
   >     rather than emitted by `capture-measurement-identity.mjs --json`,
   >     which already produces these fields machine-readably — exactly
   >     where P2-3's one unverifiable number (the patch hash) sits.
   >     Suggested fix per the review: wire the probe to consume the
   >     helper's own JSON output instead of hand-typing the header.
   > - **Next trigger:** any future task that touches
   >   `scripts/capture-measurement-identity.mjs` or
   >   `scripts/verify-gate-report.mjs` should fix the sub-finding(s) it
   >   touches in the same pass; otherwise a dedicated small tooling-fix task.
   > - **Evidence:** `docs/reviews/2026-07-31-r32-full-review.md` §11
   >   (P2-2 through P2-5, P2-10) — the review's own source, not
   >   independently re-derived by this filing.

   > **RESOLVED — 2026-08-02 (task #493).** All five sub-findings fixed
   > directly in `scripts/capture-measurement-identity.mjs` and
   > `scripts/verify-gate-report.mjs`, independently re-verified by the
   > orchestrator (not just the implementing agent's claim):
   > - **P2-2** — `recoverCommand` now omits `--` (`git show <tree>:<path>`);
   >   personally confirmed via `node scripts/capture-measurement-identity.mjs
   >   --json` and a live `git show <treeSha>:<path>` run.
   > - **P2-3** — `patchSha256` is now `git diff <headSha> <treeSha>` (two
   >   tree-ish objects), never `git diff HEAD` (the live working tree) — the
   >   two forms cannot diverge by construction. The script also now saves
   >   the patch to `docs/perf/_raw_identity_<tree-prefix>.patch`
   >   (`.gitignore`d by a new rule added in the same commit, matching the
   >   existing `_raw_*.log` policy) so `patchReproduceCommand` names a real
   >   file. Personally ran `--patch-hash` and confirmed the file was written
   >   and its hash matched the empty-diff case exactly (nothing was staged
   >   at capture time).
   > - **P2-4** — `extractHeadlineNumbers` now also scans a forward paragraph
   >   window (not just the same line), and `matchesWithRounding` is now
   >   unit-aware (KiB/MiB/GiB normalized to bytes via the CSV column
   >   header's own unit suffix, with the original bare-number match kept as
   >   a fallback).
   > - **P2-5** — checks (e)/(f) are now scoped NON-RETROACTIVELY (same
   >   `git merge-base --is-ancestor` technique `verify-commit-prefixes.mjs`
   >   already uses), keyed to the exact commit each check's CLAUDE.md rule
   >   landed at. Personally re-ran the full scan: the terminal verdict went
   >   from a bare `FAILED`/`ALL GREEN` (masking up to ~350 WARNs) to
   >   `PASS WITH 38 WARNINGS (d=28, e=1, identity=9)` — a >90% reduction,
   >   and the line itself now always states the count instead of going
   >   silent when WARNs are outstanding.
   > - **P2-10** — documented (not retrofitted — out of scope per the task's
   >   own instruction) as the intended flow for any NEW derive script going
   >   forward; `scripts/r31_10_derive_cost_report_data.mjs` and
   >   `scripts/r32_0_derive_report_data.mjs` (both landed just before this
   >   fix) still hand-type their provenance header and are not retrofitted.
   > **One live bug caught during this verification pass, not by the
   > implementing agent:** the full-corpus re-scan initially reported
   > `FAILED`, not the expected `PASS WITH N WARNINGS` — `verify-gate-report.mjs`
   > check (b) correctly caught a genuine pre-existing defect, unrelated to
   > this task's own diff: `R32_0_VIRGIN_ZERO_SKIP_COST_SIDE_GATE_summary.csv`'s
   > `landing_commit` was a 7-char short SHA, not 40-hex (the same recurring
   > bug class fixed three other times this session — R31-8, R31-10 cost
   > gate, and now this). Fixed in a separate commit
   > (`docs(perf): fix R32-0's landing_commit...`) before this task's own
   > commit landed, confirmed via a normalized diff that no other CSV value
   > changed.

37. **Three reports cite raw logs that were never committed — discovered by
    `scripts/verify-gate-report.mjs`'s first two CI runs (check (c) is
    FAIL-capable; each pushed the round's landing commit through CI red).**
    `R10_7_BATCH_WARM_ARM.md` (created commit `9611a56`, 2026-07-21) cites
    `_raw_r10_7_warm_arm.log`, `_raw_r10_7_tcache_isolated.log`,
    `_raw_r10_7_d_vs_f.log`, `_raw_r10_7_tcache_arm.log` in its own §5;
    `R8_9_MEDIUM_CLASSES_VERDICT.md` (created `9afba66`) cites
    `_raw_baseline_off.log`, `_raw_medium_on.log`,
    `_raw_baseline_off_reduced.log`, `_raw_medium_on_reduced.log`;
    `R9_3_MEDIUM_CLASSES_PRODUCTION_GATES.md` (created `c8f5f32`) cites
    `_raw_iai_production.log`, `_raw_iai_medium.log`,
    `_raw_criterion_production.log`, `_raw_criterion_medium.log`,
    `_raw_firstalloc_production.log`, `_raw_firstalloc_medium.log`. None of
    these 14 logs were ever committed under `docs/perf/` — all three reports
    only appeared to pass locally because the missing files happened to exist
    on the local machine as untracked scratch files left over from whenever
    the reports were originally written (confirmed by temporarily moving them
    aside and re-running the script locally: still `ALL GREEN` without them,
    reproducing exactly what a clean CI checkout sees). The first CI run's
    FAIL for R10_7 was fixed alone in the first response commit; only after a
    SECOND CI run did R8_9/R9_3 surface, because they sort after `R10`–`R23`
    lexicographically and a `head -300`-truncated log inspection during the
    first response never reached them — a process gap (truncated evidence
    inspection), not a difference in the underlying defect. All three
    verified to predate the raw-log-is-scratch-by-default policy (R13-10/task
    #280, commit `1a2dd7d`) via `git merge-base --is-ancestor <creation-sha>
    1a2dd7d` (exit 0 for all three) — pre-existing debt the new script
    surfaced, not a new defect. Resolved by adding all three to
    `scripts/verify-gate-report.mjs`'s `RETROACTIVE_EXEMPT` map (check `c`),
    same mechanism already used for `R15_1_MAX_SEGMENTS_DRAIN_SCAN_COST`.

   > **Current state**
   > - **Status:** resolved (exempted, not regenerated — the underlying raw
   >   logs are not reproducible from anything committed; a true re-run of
   >   each report's harness would be a fresh measurement, not a recovery).
   >   Cross-checked exhaustively against `git ls-files docs/perf` (not local
   >   disk state) — no other report in the corpus has this defect.
   > - **Evidence:** `scripts/verify-gate-report.mjs`'s `RETROACTIVE_EXEMPT`
   >   entries for `R10_7_BATCH_WARM_ARM`, `R8_9_MEDIUM_CLASSES_VERDICT`,
   >   `R9_3_MEDIUM_CLASSES_PRODUCTION_GATES`.

45. **F1b (2026-08-02, task #497) — merge `AllocBitmap`/`MagazineBitmap` into
    one 2-bit-per-granule `DualBitmap` (honest reject, correctness-sound,
    cost-rejected).**

    > **Current state**
    > - **Status:** honest reject — NOT recommended; not implemented (zero
    >   diff — the working tree was reverted to the base commit's exact
    >   state after measurement).
    > - **Current number/verdict:** REJECT. Implemented, correctness-verified
    >   (full test tree green under `--features production` and
    >   `--all-features`, miri-verified on `regression_virgin_bitmap_skip.rs`,
    >   the four named pinned counterfactuals all green), then measured:
    >   **every bitmap-touching bench regressed**, the three churn kill-gates
    >   (`small_churn_16b`/`churn_256b`/`aligned_churn_640b_a128`) by
    >   +189…+254 raw Ir — 20-25× past the ±10 kill threshold —
    >   `cold_alloc_free_256x16b`/`recycle_alloc_free_256x16b` by +899/+2,111.
    >   The bootstrap-proxy bench (`large_alloc_free_cycle`, never touches the
    >   small-class bitmaps) measured an EXACT 0 delta, ruling out a
    >   process-bootstrap-codegen-shift explanation (the R32-5 pattern) — this
    >   is a genuine per-operation cost increase. Root cause: the survey's
    >   analysis correctly predicted a win at the TWO call sites that read
    >   both oracles together (the free path's dual-oracle read), but did not
    >   weigh the aggregate cost the SAME storage change imposes on the far
    >   more numerous SINGLE-plane call sites (`pop_free`, `carve_batch`,
    >   `drain_freelist_batch`, `flush_run`, `reclaim_offset*`) — the new
    >   4-granules-per-byte packing needs one more arithmetic step
    >   (`pair_shift = (granule & 3) << 1`) to locate a bit within a byte than
    >   the old 8-granules-per-byte layout's plain `bit & 7`, paid by every
    >   single-plane touch, which outweighs the two-call-site saving.
    >   Correctness distinction from G1 (item 21 below) CONFIRMED real: this
    >   design kept both oracles' semantics and every call-site meaning fully
    >   independent (only storage/addressing shared), so it is rejected
    >   purely on measured cost, not on G1's semantics problem.
    > - **Next trigger:** per the report's own text — "a variant that keeps
    >   the two bitmaps SEPARATE in storage/addressing (F1's pure-locality
    >   interleaving form, NOT F1b's bit-packing form) would not pay this
    >   per-call arithmetic tax... The survey's own F1 entry... is the correct
    >   starting point for that alternative, not a further-refined F1b." F1's
    >   own blocker (needs the missing ≥64-live-segment macro-benchmark to
    >   show a pure cache-locality effect — item 34 above / task #500) still
    >   applies to that alternative.
    > - **Evidence:** `docs/perf/R32_6_DUAL_BITMAP_GATE.md` (full report),
    >   `docs/perf/_raw_r497_dualbitmap_before_production.log` +
    >   `docs/perf/_raw_r497_dualbitmap_after_production.log` (raw logs),
    >   `docs/perf/R32_6_DUAL_BITMAP_GATE_summary.csv` (checked-script-derived
    >   summary, `scripts/r497_dualbitmap_summary.mjs`).

39. **F13 (2026-08-03, task #505) — three areas checked and found thin/already-
    minimal/out-of-scope: (a) over-alignment classification, (b) TLS/registry
    binding on the ordinary path, (c) NUMA. Recorded as a NEGATIVE RESULT —
    do not re-derive.**

    > **Current state**
    > - **Status:** dead / negative result, recorded deliberately (per this
    >   file's own convention that an un-recorded conclusion gets re-derived
    >   — see item 34's four-item consolidation and item 24's R25-9
    >   re-verification-of-a-stale-reflag for two prior instances of exactly
    >   this failure mode). None of the three sub-findings is a task; nothing
    >   was implemented; this entry exists purely so a future round does not
    >   re-walk this ground from scratch.
    > - **Current number/verdict — three independent sub-verdicts:**
    >   - **(a) `Layout` alignment > `MIN_BLOCK` (=16) on the classification
    >     hot path — verdict THIN, not worth a round.**
    >     `crates/size-classes/src/lib.rs:353-384` (`class_for`) and
    >     `src/alloc_core/platform/size_classes.rs:74` (`SMALL_ALIGN_MAX = 16`): any
    >     request with `align > 16` (common — e.g. crossbeam/tokio's 64/128-byte
    >     cache-padded types) misses the O(1) fast path and enters a
    >     divisibility walk. This walk was **already optimized once** — item
    >     22 (T10)'s own KEPT sub-finding (perf#9) is exactly this walk,
    >     already moved from step-by-1 scan to a bitmask-round-up jump, and
    >     is correctness-pinned by `tests/size_classes_slow_path_equivalence.rs`.
    >     The remaining walk is typically 1-2 iterations (one table load, one
    >     `block & (align-1)` test, one lookup). A further 1-entry
    >     `(size, align) → class` memo was considered and rejected: it adds a
    >     branch to the hottest path in the allocator, exactly the shape
    >     X4-B's won-front rule (item 18 above) rejects. C1 (0.3.0) already
    >     captured the LARGE win in this area (before it, `align > 16`
    >     requests bypassed the magazine entirely on both alloc and free).
    >   - **(b) TLS binding / `HeapRegistry` on the ordinary alloc/free path —
    >     verdict ALREADY MINIMAL.** `src/global/tls_heap.rs`'s three
    >     resolvers (`current_for_alloc`, `current_for_alloc_with_config`,
    >     `current_for_dealloc`) each reduce to **one `LOCAL.try_with` load
    >     plus one unsigned compare** (the Э2/task #145 trick collapses the
    >     `null`/`TORN` sentinels into a single
    >     `p.addr().wrapping_sub(1) < usize::MAX - 1` branch). `LOCAL` is a
    >     `const`-initialised `Cell<*mut HeapCore>` with no `Drop`, the
    >     configuration where std's `thread_local!` lowers to a direct
    >     `#[thread_local]` static access with no lazy-init check and a
    >     statically-dead `Err` arm. `HeapRegistry` is untouched after the
    >     first bind (`bind_slow`/`claim` are `#[cold]`, once per thread).
    >     R6-OPT-P0-1 already removed the one remaining real cost (a
    >     bind-less thread's `dealloc` used to claim a whole registry slot +
    >     commit a 4 MiB primordial segment just to free one foreign
    >     pointer). **Nothing further found.** **One loose end, NOT an open
    >     task — cheap and optional if a future round wants it:** whether
    >     Windows-MSVC's lowering of `LOCAL.try_with` is genuinely the direct
    >     `#[thread_local]` form or carries a per-access indirection was NOT
    >     verified read-only; a `cargo asm` / disassembly check of
    >     `SeferAlloc::alloc`'s prologue on `x86_64-pc-windows-msvc` would
    >     settle it in minutes, worth doing once given item 24's standing
    >     unexplained Windows wall-clock signal (R32-13/task #504, F11,
    >     found the reservation-path share of that signal small — 4.3-4.8%
    >     — leaving the TLS-access-shape question still genuinely open as a
    >     cheap check, not as a backlog item).
    >   - **(c) NUMA — verdict OUT OF SCOPE for `production`.** `crates/numa-shim/`
    >     (833 lines) + `src/alloc_core/platform/numa.rs` (125 lines) exist as the
    >     in-crate seam, but `numa-aware` is **not part of `production`**, so
    >     every NUMA-touching site compiles out of the shipped configuration
    >     entirely. Within the feature, the one plausibly-hot cost
    >     (`numa::current_node()` per large allocation) is already cached
    >     with a bounded refresh period (`AllocCore::current_node_cached`,
    >     R11-5/R12-5) and invalidated at `claim`. This area has already had
    >     **one round wasted on re-raising a settled item**
    >     (R10-6/R11-6's `class_nonempty_by_node` work, closed, then
    >     independently re-verified still-closed by R25-9 against a stale
    >     re-flag — see this file's "Recently resolved" trail) — this
    >     sub-entry exists to prevent a third pass at the same ground.
    > - **Next trigger:** nothing, except the one optional cheap check named
    >   in (b). For (a), the trigger would be a **measured** real workload
    >   whose allocation mix is dominated by `align > 16` requests — a
    >   workload-shape finding, not a fresh code reading. (b) and (c) have no
    >   stated trigger beyond the one optional disassembly check.
    > - **Evidence:** `docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md`
    >   §F13 (full reasoning for all three sub-findings); item 22 (T10) above
    >   for (a)'s already-optimized-once history; item 24 (R5-R2b) above and
    >   `docs/perf/R32_13_WINDOWS_RESERVE_COMMIT_DECOMPOSITION_GATE.md` for
    >   (b)'s cited Windows wall-clock context; this file's "Recently
    >   resolved" trail (R10-6/R11-6, re-verified by R25-9) for (c).

43. **F7 (2026-08-05, task #551) — `docs/perf/r34_23_runs/` was a tier-2
    artifact-storage-policy violator; the more general glob-based-policy gap
    it exposed is not yet closed — RESOLVED for the specific file, open for
    the general gap.**

    > **Current state**
    > - **Status:** the specific violation is CLOSED (this task); the
    >   general policy gap it exposed is a documented, low-priority,
    >   trigger-bearing residual, not an open task.
    > - **Current number/verdict:** `ba716a0` (R34-23/task #542) created
    >   `docs/perf/r34_23_runs/` with no matching `.gitignore` rule (unlike
    >   the sibling `docs/perf/paired_ab_runs/` and `docs/perf/r34_7_runs/`
    >   directories, both of which ARE ignored under the same
    >   scratch-by-default policy) — so its two JSON files landed as
    >   ordinary tracked files rather than through the deliberate
    >   `git add -f`-when-cited gate. One of the two,
    >   `2026-08-04T22-03-44-381Z_direct_raw.json` (263,907 bytes ≈ 258
    >   KiB), exceeded the 200 KiB tier-2 force-add ceiling that R34-24
    >   (`4ba188a`, same round) set a few commits later. `9b06b56` found and
    >   honestly named this as "the first real tier-2 case" in CLAUDE.md's
    >   artifact-storage-policy text, but did not apply tier-2's required
    >   remedy (truncate or gzip) and did not index the deviation here —
    >   flagged as finding F7 (P3) by the Round-34 independent readonly
    >   review (`docs/reviews/2026-08-05-round34-readonly-review.md` §6).
    >   **Remediated in this task (#551):** the 258 KiB file is
    >   gzip-compressed to `docs/perf/r34_23_runs/2026-08-04T22-03-44-381Z_direct_raw.json.gz`
    >   (8,674 bytes, ~30× smaller, well under the 200 KiB ceiling;
    >   byte-identical roundtrip verified via `gunzip`/`diff` before the
    >   uncompressed original was removed from the tree). Gzip was chosen
    >   over truncation per CLAUDE.md's own tier-2 guidance ("choose (b)
    >   when the full log is genuinely needed") because the file is 1,080
    >   uniform per-sample records (30 samples × cells) that the report's
    >   own summary CSV derives from IN FULL — truncating to a cited excerpt
    >   would lose the derivation's reproducibility, not just trim
    >   boilerplate. `docs/perf/R34_23_REALLOC_AND_VEC_GATE.md` §6's
    >   artifact table is updated to cite the `.gz` path with a
    >   decompression note. The sibling `2026-08-04T22-03-52-053Z_vec_raw.json`
    >   (69,045 bytes ≈ 67 KiB) was already under the 200 KiB ceiling and
    >   needed no change. A `.gitignore` rule for `/docs/perf/r34_23_runs/`
    >   was added for consistency with `paired_ab_runs`/`r34_7_runs` (does
    >   not untrack the already-committed files; only prevents future files
    >   in that directory from bypassing the force-add gate).
    > - **Residual, general gap — NOT closed by this task, filed here as the
    >   reopening trigger:** CLAUDE.md's artifact-storage-policy tiers are
    >   keyed on the `_raw_*.log` **filename glob**, which is exactly why the
    >   R34-24 compliance census ("256/256, all under the ceiling") could not
    >   see `r34_23_runs/*.json` — it does not match that glob, and the
    >   census script never scanned for it. This is a naming-based blind
    >   spot in the policy itself, not just in one directory's missing
    >   `.gitignore` entry: any future report that writes a large raw
    >   artifact under a directory/filename convention other than
    >   `_raw_*.log` (as R34-23's harness scripts did) will again be
    >   invisible to the census by construction. Re-keying the policy on
    >   file size/role rather than filename was explicitly weighed as part
    >   of this task and deliberately deferred — a single-file remediation
    >   task is the wrong scope for a policy rewrite in CLAUDE.md, and the
    >   two concrete instances so far (`r34_7_runs`, `r34_23_runs`) were both
    >   closed by adding a `.gitignore` rule + fixing the one file, which is
    >   cheaper than a policy generalization with only two data points.
    > - **Next trigger:** if a THIRD tier-2/tier-3-sized raw artifact turns up
    >   outside the `_raw_*.log` naming convention (i.e., another
    >   `docs/perf/<task>_runs/`-shaped directory, or any other
    >   non-`_raw_*.log` large committed artifact), treat that as the signal
    >   to stop patching one directory at a time and instead re-key
    >   CLAUDE.md's artifact-storage-policy compliance census onto file
    >   size/role (e.g. `find docs/perf -type f -size +200k`, independent of
    >   filename) rather than the `_raw_*.log` glob.
    > - **Evidence:** `docs/reviews/2026-08-05-round34-readonly-review.md` §6
    >   (finding F7); `ba716a0` (creates the directory, task #542); `9b06b56`
    >   (names the tier-2 case, task #543); this task's commit (gzip fix +
    >   `.gitignore` rule + this entry, task #551).

47. **PERF-1 (aligned-vmem, 2026-08-14/15, task #957) — Windows single-call
    huge-page path pays a guaranteed-failing `VirtualAlloc(MEM_LARGE_PAGES)`
    syscall when `size` is not a multiple of `GetLargePageMinimum()`.**
    **Second doomed-syscall class added 2026-08-16 (task #960, pre-publish
    audit finding 4): the same path's unconditional ordinary-page retry pays
    a second doomed syscall whenever the first `MEM_LARGE_PAGES` call fails
    for a reason that dooms the retry too (e.g. `ERROR_NOT_ENOUGH_MEMORY`).
    Two classes, two DIFFERENT cut-off mechanisms — see card.**

    > **Current state**
    > - **Status:** deferred — documented here, not implemented this round.
    > - **Current number/verdict:** NOT MEASURED (no benchmark run this
    >   round; this is a code-reading-only finding from an independent review
    >   of `aligned-vmem`'s round-3 fix pass, not a gate report). `crates/aligned-vmem/src/os/windows.rs`'s
    >   `win_reserve_commit` (post-split home, task #1082; called from `try_reserve_aligned_huge` with
    >   `extra_commit_flags = MEM_LARGE_PAGES`, always through the single-call
    >   fast path since huge-page requests use `align <= WIN_ALLOCATION_GRANULARITY`)
    >   issues `VirtualAlloc(NULL, commit_len, MEM_RESERVE | MEM_COMMIT | MEM_LARGE_PAGES, ..)`
    >   unconditionally, then on failure retries once without the large-page
    >   flag. `GetLargePageMinimum()` (the Windows API that reports the actual
    >   minimum large-page size — typically 2 MiB on x86_64, but not
    >   guaranteed cross-arch/cross-SKU) is never called anywhere in the
    >   crate (confirmed by grep — zero matches; filing-time state — task
    >   #1028 later added a threshold call, see the Evidence post-split
    >   note). Windows large-page
    >   allocations fail outright unless `size` is an exact multiple of that
    >   value, so any `reserve_aligned_huge(size, ..)` call whose `size` is
    >   not a multiple of the true large-page minimum pays one syscall that
    >   is guaranteed to fail (by page-size mismatch, not transient OS
    >   refusal) before falling back to the ordinary-page retry — a
    >   deterministic wasted syscall on every such call, not just an
    >   occasional privilege-related miss.
    > - **Second doomed-syscall class (added 2026-08-16, task #960,
    >   pre-publish audit finding 4; same code site, DIFFERENT cut-off
    >   mechanism, NOT covered by the class-1 pre-check):** the ordinary-page
    >   retry in `win_reserve_commit`'s single-call path (the
    >   `if extra_commit_flags != 0` branch inside the `None` arm of
    >   `match NonNull::new(p ...)`) runs UNCONDITIONALLY after ANY failure
    >   of the first `VirtualAlloc(.. | MEM_LARGE_PAGES)` call — including a
    >   genuine `ERROR_NOT_ENOUGH_MEMORY` refusal, where the retry asks the
    >   same pressured system for the SAME byte count again and almost
    >   certainly fails too: two doomed syscalls instead of one exactly in
    >   the regime (memory pressure) where a huge-pages consumer is worst
    >   off. Unlike class 1, `size` here can be a perfect multiple of
    >   `GetLargePageMinimum()`, so the cached divisibility pre-check cannot
    >   cut this class — it is only reachable by inspecting the FIRST call's
    >   error code (captured immediately after the failed syscall, per task
    >   #713's `GetLastError` discipline) and retrying only on causes a
    >   plain-page retry can plausibly cure (missing large-page privilege,
    >   `ERROR_PRIVILEGE_NOT_HELD`, or an invalid-parameter class) — never on
    >   `ERROR_NOT_ENOUGH_MEMORY`. **Two classes, two mechanisms:** class 1 =
    >   cached `GetLargePageMinimum()` divisibility pre-check (no syscall);
    >   class 2 = error-code discrimination between the two calls. Closing
    >   ONE does NOT close the other — a future implementation must not
    >   treat the size pre-check as covering both. Same deferral rationale
    >   as class 1: the error-code check edits the same hardened fast path
    >   (`V-6`/`V-7`/`V-8`/`V-32`/`H2C6`) and needs the same dedicated
    >   Windows-covered round.
    > - **Why deferred, not implemented:** two designs were weighed. (a) A
    >   cached pre-check — call `GetLargePageMinimum()` once (cache the
    >   result the same way `page_size()` already caches `query_os_page_size()`),
    >   then skip straight to the ordinary-page path (or return early) when
    >   `size % large_page_minimum != 0`, instead of paying the doomed
    >   syscall. (b) Leave as-is and document. (a) is the real fix but
    >   touches the same `win_reserve_commit` fast path multiple prior
    >   rounds (`V-6`/`V-7`/`V-8`/`V-32`/`H2C6`) have already hardened with
    >   care around exact alignment/fallback semantics — a change there needs
    >   its own dedicated round with Windows CI coverage to verify the
    >   pre-check doesn't itself introduce a new false-skip (e.g. wrongly
    >   short-circuiting a `size` that IS a valid multiple due to a caching
    >   bug), not a bundled hygiene-pass task. The cost is also bounded and
    >   one-time-per-call (one extra failing syscall, not a loop or
    >   per-byte cost), and `reserve_aligned_huge` is documented as
    >   best-effort or already off the hot allocation path for typical
    >   callers (large upfront segment reservations, not per-allocation),
    >   making this a real but low-urgency inefficiency rather than a
    >   correctness bug.
    > - **Next trigger:** a measured wall-clock/syscall-count gate showing
    >   `reserve_aligned_huge` is called with non-multiple-of-large-page-minimum
    >   `size` on a hot path in a real downstream consumer, OR a future round
    >   already touching `win_reserve_commit`'s fast path for another reason
    >   (natural place to fold in BOTH cut-off mechanisms without a
    >   dedicated Windows-only round), OR (class 2 specifically) evidence
    >   that real consumers hit `ERROR_NOT_ENOUGH_MEMORY`-shaped first
    >   failures where the retry also fails.
    > - **Evidence:** `crates/aligned-vmem/src/os/windows.rs`'s `win_reserve_commit`
    >   (single-call fast path, `extra_commit_flags` branch; post-split home,
    >   task #1082) and `try_reserve_aligned_huge` in
    >   `crates/aligned-vmem/src/api/reserve_aligned_huge.rs` (its
    >   `MEM_LARGE_PAGES` caller); confirmed
    >   via `grep -rn GetLargePageMinimum crates/aligned-vmem/src/` returning zero
    >   matches as of this entry. (Post-split update, task #1082: that grep is
    >   no longer zero — task #1028/R5-4's speculative-window extension (item
    >   49) added a `GetLargePageMinimum()` call as the fast-path ALIGNMENT
    >   threshold in `src/os/windows.rs`. The class-1 finding is unaffected:
    >   that call is a threshold comparison, not the size-divisibility
    >   pre-check this card proposes — no such pre-check exists.) Class 2: the unconditional retry is the
    >   `if extra_commit_flags != 0` branch inside the `None` arm of the
    >   single-call path's `match NonNull::new(p ...)` (the retry's own
    >   failure surfaces as `VmemError::last_os_error()`); added to this
    >   card by task #960 (aligned-vmem 0.2.0 pre-publish audit,
    >   2026-08-16, finding 4).

55. **[D] Two wall-clock gaps vs mimalloc measured on a quiet host, and the
    profiling plan to attribute them — DEFERRED by the owner, nothing
    measured yet.** (Filed 2026-08-18. Full plan: `docs/perf/PROFILING_NEXT_STEPS_PLAN.md`.)

    - **Status:** OPEN / DEFERRED — owner explicitly parked this. No arm has
      been run; the plan file carries no measured numbers and therefore owes
      no raw logs or summary CSV (it is a plan, not a gate report). The
      moment any arm runs, its output becomes a gate report and inherits the
      full evidence obligations.
    - **Current-number-or-verdict:** `bench_direct_alloc` 16 B — **3.28×
      slower** than mimalloc (36.7 vs 11.2 ns/pair);
      `bench_global_alloc_churn_with_teardown` 1024 B — **2.25× slower**
      (99.0 vs 43.9 ns/pair). Both from the QUIET-host `npm run bench:table`
      run of 2026-08-18; the same day's earlier run is VOID (taken under a
      concurrent full gate; its own control-arm drift guard fired at
      `mimalloc median -25.20%, System median -27.70%`). Correction recorded
      in the plan file: on the loaded run the teardown gap read 1.40× and
      appeared to be mostly shared physics — on the quiet host our
      256 B→1024 B jump is ×3.22 vs mimalloc's ×1.97, so **pool-cap
      exhaustion is the dominant term, not a residual**. Everything else is
      at or ahead of parity (`bench_churn_alloc` 1024 B is 8.46× FASTER).
    - **Next trigger:** any decision to attack either gap; any revival of the
      pool-cap lever (which must repeat R26-1's subprocess-per-arm isolation
      + resolved-cap hard assert — R25-5's un-isolated "cap 4→8 wins on
      latency AND RSS" did not reproduce on the RSS axis); any refresh of
      `docs/PROFILE_FLAMEGRAPHS.md`, whose recipe stands but whose findings
      predate the segment pool and the large cache.
    - **Evidence:** `docs/perf/PROFILING_NEXT_STEPS_PLAN.md` (the plan, the
      tool-per-question split, and the three constraints that decide whether
      a flamegraph run is worth anything — chiefly that profiling criterion
      spends ~84% of CPU in criterion's own KDE statistics unless
      `--profile-time` is used); `benches/global_alloc.rs`'s own
      `decommit_calls` / `segments_released_total` stderr deltas and the
      zero-rule in its module doc; `docs/PROFILE_FLAMEGRAPHS.md` §0/§1/§5.

56. **[A] An unexplained ~10-13% `Ir` regression is real, unattributed, and
    now unmonitored — the nightly gate that found it was red for 13 nights
    and has been switched off.** (Filed 2026-08-18, task #1090.)

    - **Status:** CLOSED (RESOLVED 2026-09-01, task #1091). Fully attributed
      by dual bisect + counterfactual + 2N decomposition against committed
      raw logs: `5df56d3` (repr(C) PerClass, one-time +759 Ir/`HeapCore`,
      zero per-op) + `5289c66` (OWN_CACHE_SIZE, whose +3/`contains_base`-call
      residual is the gate's own `bench-internals`-gated Tier-1 counters —
      a measurement artifact, compiled out of plain production). Verdict:
      outcome (b) accepted-cost + (c) measurement-artifact; NO production
      regression to fix. Full report + asserted summary CSV:
      `docs/perf/R56_ITEM56_IR_REGRESSION_ATTRIBUTION.md` /
      `R56_ITEM56_IR_REGRESSION_ATTRIBUTION_summary.csv`
      (`scripts/item56_report_summary.mjs`).
    - **Next trigger:** none for the regression itself. The separately-tracked
      gate decisions remain open elsewhere: any re-enable of a nightly
      trigger must first fix the workflow self-lock recorded in the archived
      card below; the owner decision on keeping `bench-internals` out of the
      judge's feature set is recommendation (ii) of the report.
    - **Evidence:** the committed `_raw_item56_*` log set (endpoints, 8+7
      bisect steps, 2 counterfactuals), the endpoint CSV, and the report
      above; historical narrative archived at
      `docs/perf/OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure
      trail".

    Full history (the complete 2026-08-18 card, including the self-lock
    analysis and the retracted rustc-bump hypothesis, is archived at
    `docs/perf/OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure
    trail", item 56).

57. **[A] `aligned-vmem` third-audit perf candidates (P1/P3) — owners assigned,
    nothing measured yet; P2 has no separate owner (absorbed into #1180).**
    (Filed 2026-08-19, task #1182, from
    `docs/reviews/2026-08-19-2148-aligned-vmem-publication-audit-Сол-кодекс.md`
    §"Производительность", revision `000c076`.)

    - **Status:** OPEN — P3(b) measured task #1189, real numbers on this
      project's Windows dev host; P3(a)/(c) confirmed already instrumented
      (counters exist, no code change needed) but still need a Linux host to
      actually read the numbers off; **P1 (#1188): HARNESS BUILT, NOT YET
      MEASURED** — this task built the missing `align > 2 MiB`
      reservation-heavy workload and wired it into
      `aligned-vmem-hugetlb-real`'s test set and sentinel set, but this
      project's dev host is Windows (no HugeTLB pool), so the harness has
      never actually executed against a real pool — see the task #1188
      update below for exactly what is proven by construction/cross-compile
      today vs. what is still unmeasured pending the harness's first green
      CI run on Linux.
    - **[task #1189] P3(b) update — a real Windows-native profile was run,
      not just a design read.** `examples/v1189_windows_large_page_native_profile.rs`
      (new, `bench-internals`+`huge-pages`-gated, measurement-only — no
      `win_reserve_commit` dispatch logic changed) sweeps
      `reserve_aligned_huge(2 MiB, 2 MiB)` and `(4 MiB, 4 MiB)` and reads the
      existing `WINDOWS_LARGE_PAGE_ALIGNMENT_FAILURES`/`_RETRY_FAILURES`/
      `_PLAIN_FALLBACK_SUCCESSES`/`WINDOWS_RESERVE_COMMIT_SINGLE_CALLS`/
      `_TWO_CALL_PAIRS` counters this project already had (no new counters
      needed for P3(b) — confirmed by grep before writing the example, see
      Evidence). Executed on this task's own dev host (unprivileged — `cmd
      /c "whoami /priv"` lists no `SeLockMemory` line, confirming the
      account genuinely lacks the privilege, not merely untested for it):
      at `size=align=2 MiB` (8 iters), 8/8 reservations succeeded, ALL 8
      via the two-call path (`two_call_pairs=8`, `single_call=0`), with
      BOTH `large_page_alignment_failures=8` AND
      `large_page_plain_fallback_successes=8` — i.e. every call's initial
      `MEM_LARGE_PAGES` `VirtualAlloc` failed (expected,
      `ERROR_PRIVILEGE_NOT_HELD`), the unconditional ordinary-page retry
      succeeded, and THAT retry's own base then failed the 2 MiB alignment
      check `win_reserve_commit`'s single-call fast path requires — both
      counters legitimately fire for the same call (`src/os/windows.rs`'s
      `win_reserve_commit`, the alignment check applies to `base`
      regardless of which of the two `VirtualAlloc` calls produced it; see
      the example's own module doc for the full trace). `large_page_retry_failures=0`
      throughout (the ordinary-page retry never itself failed — no OOM
      induced). At `size=align=4 MiB` (> `GetLargePageMinimum()`), the
      fast-path condition `align <= GetLargePageMinimum()` is false, so
      none of the large-page counters fire at all (`0` across the board) —
      confirms the fast path is condition-gated, not size-gated, matching
      `tests/huge_pages.rs`'s existing
      `reserve_aligned_huge_4mib_still_two_call_path`. A larger 2 MiB batch
      (32 iters) reproduced the same 32/32 pattern proportionally. **What
      this measurement settles:** on an UNPRIVILEGED host (the default
      regime for every downstream consumer, not an edge case), every 2 MiB
      `reserve_aligned_huge` call pays exactly the two doomed-syscall-
      adjacent events item 47 already named (one failed `MEM_LARGE_PAGES`
      call, one alignment-driven release-and-fallthrough) before landing on
      the two-call path — real, reproducible, 100% of calls in this run,
      not a rare edge case. **What it does NOT settle:** whether this cost
      is material against a REAL downstream workload's call frequency (the
      report's own P3(b) framing — "needs a Windows-native profile", which
      this is, not "needs a production verdict", which this is not), and
      the PRIVILEGED regime (`SeLockMemoryPrivilege` granted) is entirely
      unmeasured — this example deliberately does not attempt to acquire
      that privilege (needs administrator rights not assumed available).
      Raw output: `docs/perf/_raw_r1189_windows_large_page_native_profile.log`;
      summary: `docs/perf/R1189_WINDOWS_LARGE_PAGE_NATIVE_PROFILE_summary.csv`
      (task #1195/OX6-M6: the CSV now carries its own `#`-comment metadata
      header — commit SHA, feature set, CPU/OS — as the machine-readable
      mirror of this paragraph, so the two cannot silently drift apart).
      Measured against `main` @ `2828e046706593d805bc08d2ba6e1e5a7a0bb82d` +
      this task's own then-uncommitted working tree. **Immutable source
      identity, supplied by the operator at merge time (R29-6 option 2, git
      object SHAs): the measured crate source is tree
      `726e2bb84588e40fb4aaf1cd163626e3521f7adc` (`crates/aligned-vmem/src`)
      and the probe is blob `9c98d8bbb8b5dbffa505e0b119e0b5a46b502518`
      (`crates/aligned-vmem/examples/v1189_windows_large_page_native_profile.rs`);
      `git cat-file -p <sha>` reproduces exactly what ran.** Both were
      computed from the staged index of the commit landing this card and
      are unaffected by the doc-only edits its review added. The agent
      itself could take neither — the shared-workspace rule forbids it any
      git write — and honestly recorded the weaker "base SHA + description"
      form the R29-6 rule calls the last resort; that gap is closed here
      rather than left standing. `rustc
      1.97.0 (2d8144b78 2026-07-07)`, `cargo 1.97.0`, `--release` build.
    - **[task #1189] P3(a)/(c) update — already instrumented, no counter
      gap; still no Linux host to read the numbers off.** Re-confirmed by
      grep before this task changed anything
      (`grep -n "fetch_add" crates/aligned-vmem/src/os/unix.rs`): P3(a)
      (Linux huge exact-size miss retrying a larger huge `mmap`) is exactly
      the path `UNIX_EXACT_RESERVE_ATTEMPTS`/`_HITS` already instruments
      (item 52's own card, `unix_reserve`'s `huge && align ==
      LINUX_HUGE_PAGE_SIZE` fast-path block) — no new counter was needed or
      added. P3(c) (the generic 64-bit Unix over-reserve trading one
      syscall for a larger VA span) has NO dedicated counter and none was
      added here either — deliberately: the report's own P3(c) wording
      ("no generic retry without workload evidence") does not ask for a
      retry to be built, only that one not be added speculatively: the
      absence of a counter is not a coverage gap for a code path that (per
      item 53's own card) is a settled, recorded trade-off, not a
      candidate for change. Both (a) and (c) still need a Linux host to
      produce real numbers — this task ran entirely on the Windows dev
      host this project's CI/dev environment provides (confirmed:
      `crates/aligned-vmem/tests/huge_pages.rs`/`decommit_capability.rs`'s
      real-HugeTLB tests are `#[cfg(any(target_os = "linux", target_os =
      "android"))]` and did not execute here) — this is the same
      structural gap items 48/52/53 already record ("structurally
      unreachable from this project's Windows dev host"), unchanged by
      this task. Next trigger for (a)/(c): a Linux CI run (the
      `aligned-vmem-hugetlb-real` job already exists) that loops
      `reserve_aligned_huge`/`reserve_aligned` calls and reads
      `unix_exact_reserve_attempts()`/`_hits()` off — no such loop exists
      in that job's test files today (confirmed by item 48/52's own grep,
      not re-run by this task).
    - **Current-number-or-verdict:**
      - **P1 (report lines 163-167) → task #1188.** On 64-bit Unix, the exact
        huge fast path only fires at `align == 2 MiB`; a request with
        `align > 2 MiB` takes the general `mmap(size + align)` path and keeps
        the whole mapping. Worked example from the report: `size == align ==
        4 MiB` reserves 8 MiB — four 2-MiB huge pages for two needed. Against
        a bounded, pre-allocated HugeTLB pool (not cheap VA) that is up to 2×
        occupancy per such reservation. Trimming head/tail to whole huge pages
        post-hoc would cut steady-state occupancy but not the admission cost
        of the initial oversized `mmap`; the report's own recommendation is to
        measure pool occupancy, fallback rate, and extra-syscall cost on the
        real-HugeTLB runner before attempting an exact-size/aligned strategy.
        This is the same `align > 2 MiB` pool-cost dimension item 48 above
        already tracks (`docs/perf/OPEN_ITEMS.md` item 48's 2026-08-18 "Pool-
        cost addition"); #1188 is that dimension's implementation owner.
      - **[task #1188] Harness built for all three requested axes; ZERO
        numbers produced — this project's dev host cannot run a real
        HugeTLB pool.** Per this card's own PR-review-flagged correction
        (task #1182, above, this same card): before this task, no test in
        `aligned-vmem-hugetlb-real`'s three test files ever exercised
        `align > size`, and never in a loop — every call was a single
        non-looped `(size, size)` reservation. This task added
        `ci_hugetlb_real_pool_align_greater_than_2mib_amplifies_pool_charge_and_skips_exact_path`
        (`crates/aligned-vmem/tests/decommit_capability.rs`), a 4-iteration
        loop at `size == align == 4 MiB` (item 48's own worked example),
        wired into `.github/workflows/ci.yml`'s `aligned-vmem-hugetlb-real`
        job (both the shared multi-test invocation and its own isolated
        `--exact ... -- --nocapture` marker invocation, following the
        established task #1174/#1189 CI-mechanics pattern) and into
        `scripts/verify-ci-sentinels.mjs`'s tracked sentinel set
        (`MIN_SENTINEL_COUNT` 45 → 47; full re-derivation in
        `docs/CORRECTNESS_OPEN_ITEMS.md` item 87's card). **Per-axis
        design, following the assert-vs-observation precedent task #1174
        already established for this same job (see that test's own doc
        comment for the "shared kernel-global counter → printed
        observation, this-process-own counter → hard assert" split this
        task reused verbatim):**
        - **Fallback rate** — hard-asserted. `align = 2 * LINUX_HUGE_PAGE_SIZE`
          never satisfies the exact-size fast path's `align ==
          LINUX_HUGE_PAGE_SIZE` guard, so `UNIX_EXACT_RESERVE_ATTEMPTS`/
          `_HITS` (this process's own counters, per item 52's existing
          instrumentation) must stay at 0 across the whole loop — 0-of-N IS
          the fallback rate this fixed shape produces, deterministic given
          `align`, so a hard assert is sound (not host-dependent the way
          `is_huge()` itself is).
        - **Syscall cost** — hard-asserted, via the pre-existing
          `UNIX_MUNMAP_ATTEMPTS` counter (task #1189's addition): the
          over-reserve path keeps the whole mapping (no head/tail trim,
          `unix_reserve`'s own documented design), so N reservations
          released together must show a `UNIX_MUNMAP_ATTEMPTS` delta of
          exactly N — pins the crate's documented "1 mmap, 0 extra munmap
          per reservation" closed-form cost as an executable invariant, not
          just a doc comment.
        - **Pool occupancy** — deliberately NOT asserted, `HugePages_Free`
          before/after logged by the CI step itself (best-effort
          observation only), because it is a kernel-global counter shared
          with the job's other huge-page tests — the identical reason task
          #1174 (`docs/CORRECTNESS_OPEN_ITEMS.md` item 87's card, and that
          test's own doc comment in `decommit_capability.rs`) already gives
          for not hard-asserting it. No new occupancy counter was added; the
          existing `/proc/meminfo` read (already used by task #1174's
          bracket) was reused with its own before/after log lines around
          this test's isolated invocation.
        - **Honesty boundary, stated explicitly in the test's own doc
          comment:** this does not measure whether head/tail trimming would
          reduce STEADY-STATE occupancy (the report's own §P1 text already
          says a trim would not remove the ADMISSION cost this test's
          syscall-count/fallback-rate assertions bound), and does not
          measure whether this amplified request size ever tips into a REAL
          OS-level refusal (pool exhaustion) — that depends on the pool's
          remaining headroom, which is exactly the occupancy axis left as
          an observation, not an assert.
        - **What is proven today vs. what is still unmeasured:** the test
          compiles and passes `cargo clippy -p aligned-vmem --target
          x86_64-unknown-linux-gnu --all-targets --all-features -- -D
          warnings` and `cargo check --target
          {x86_64-unknown-linux-gnu,aarch64-linux-android}` under `huge-pages
          bench-internals` (cross-compiled from this task's Windows host —
          verified this task, not assumed), and the `is_huge()` tripwire
          guarantees the test cannot pass without a REAL `MAP_HUGETLB`
          grant. **But it has never actually EXECUTED against a real
          HugeTLB pool** — no host available to this task has one. The
          fallback-rate/syscall-cost numbers this test would produce (0
          exact-path attempts, exactly 4 munmap attempts) are the
          DETERMINISTIC, code-structural prediction from reading
          `unix_reserve`'s dispatch logic, not an executed measurement — the
          `HugePages_Free` occupancy delta specifically CANNOT be predicted
          from source reading (it depends on the runner's actual pool state
          and concurrent job activity) and is genuinely unknown until the
          `aligned-vmem-hugetlb-real` job runs this change in CI for the
          first time. This card should NOT be read as "P1 measured" until
          that first green run's log is cited here with real
          `HugePages_Free` before/after numbers.
        - Raw log / summary CSV: not applicable this task — no execution
          happened, so there is no raw log to cite (per this repository's own
          artifact-storage-policy rule: a report whose verdict rests on no
          executed measurement owes no raw log). The CI job's own
          `$RUNNER_TEMP/vmem-hugetlb-real*.log` files ARE the eventual raw
          evidence once the job runs; they are ephemeral CI artifacts, not
          committed to this repo (consistent with every prior
          `aligned-vmem-hugetlb-real` sentinel test — none of tasks
          #1152/#1162/#1164/#1174/#1189 committed a raw log for this job
          either, since the job's own CI run log is the durable record).
      - **P2 (report lines 169-171) — no separate owner.** Safe
        `Reservation::try_decommit` reads page size and validates the range;
        free `try_decommit` and infallible `decommit` each repeat part of
        that work. Cheap next to the syscall itself but nonzero for
        empty/invalid/skipped calls. The report's own recommendation —
        merge into one private dispatch with a single `page_size` snapshot —
        is ABSORBED into task #1180 (the `DecommitOutcome` phase already
        unifying this dispatch for `docs/CORRECTNESS_OPEN_ITEMS.md` item
        90/91's M4); not filed as a standalone perf task.
      - **P3 (report lines 173-177) → task #1189.** Three speculative
        platform paths. **CORRECTED by task #1189's own update above: "none
        with activation counters today" was true of the ORIGINAL filing
        text (task #1182 had not yet re-checked the source), false as a
        current state — (a) and the huge-exact half already had counters
        before #1189 touched anything (`UNIX_EXACT_RESERVE_ATTEMPTS`/`_HITS`);
        only C2 (the release oracle) and the actual Windows-native
        measurement for (b) were real gaps #1189 closed.** (a) Linux huge
        exact-size miss retries a larger huge `mmap` before the ordinary
        fallback — may help under transient fragmentation, so item 52 above
        already rejects removing it without counters; (b) Windows large-page
        request can pay a failed large allocation, an ordinary retry, a
        release from misalignment, and a two-call fallback — needs a
        Windows-native profile of the existing counters (cross-reference item
        47 above, the two doomed-syscall classes on the same path) —
        **MEASURED by task #1189, see the update above**; (c) the
        generic 64-bit Unix over-reserve deliberately trades one syscall for
        a larger VA span — no generic retry without workload evidence (item
        48 above). #1189 also owns the report's companion coverage gap C2
        (no direct oracle on HugeTLB release: `UNIX_MUNMAP_FAILURES` is never
        checked around `Drop` in the real-HugeTLB CI job) — **CLOSED by task
        #1189**: added `UNIX_MUNMAP_ATTEMPTS`/`WINDOWS_VIRTUALFREE_RELEASE_ATTEMPTS`
        (mirroring the existing `UNIX_MADVISE_ATTEMPTS`/`WINDOWS_VIRTUALFREE_DECOMMIT_ATTEMPTS`
        pattern) plus real attempt/success-delta tests around a single
        `Drop` in `tests/smoke.rs` — see
        `docs/CORRECTNESS_OPEN_ITEMS.md` item 87's own sibling record (this
        task did not create a new correctness-index card for C2, since it
        is closed, not open-and-tracked; see this task's own final report
        for the full reasoning) for the counter/test detail, not duplicated
        here.
    - **Next trigger:** C2 closed (task #1189); P3(b) measured on Windows
      (task #1189) — a future round may still want a PRIVILEGED-host
      re-measurement of P3(b) if `SeLockMemoryPrivilege` ever becomes
      available in this project's CI/dev environment, but that is a
      "nice to have new data point", not a blocking gap. P3(a)/(c) still
      need a Linux host to read the already-existing counters off — no
      such host was available to task #1189. **P1 (task #1188): harness
      built and wired into CI, but genuinely unmeasured — next trigger is
      the FIRST GREEN RUN of `aligned-vmem-hugetlb-real` after this
      change lands, which will print real `HugePages_Free` before/after
      numbers around `ci_hugetlb_real_pool_align_greater_than_2mib_
      amplifies_pool_charge_and_skips_exact_path`'s isolated invocation —
      a future task should read that CI run's log and record the actual
      pool-occupancy delta here, turning this from "harness ready" into
      "P1 measured".** #1180 landing closes P2's absorption.
    - **Why this index, not only `docs/CORRECTNESS_OPEN_ITEMS.md`:** this
      material is a perf finding from a `docs/reviews/*` audit that a
      correctness-index card (item 90's "3 perf candidates" header count,
      item 91's full ownership record) already cross-references but never
      placed here, despite this index's own Scope covering exactly this case
      ("perf gate report explicitly flags them as a follow-up" — the
      correctness index's item 90/91 do the flagging). `docs/perf/OPEN_ITEMS.md`
      was untouched by the commit range that landed items 89-91
      (`git diff 967b821..000c076 --stat` does not list this file), which is
      the gap this entry closes. Full ownership narrative, independence
      caveat, and cross-references to M1-M4/#1172/#1173/#1174/#1180 live in
      `docs/CORRECTNESS_OPEN_ITEMS.md` item 91 — not duplicated here.
    - **Evidence:** `docs/reviews/2026-08-19-2148-aligned-vmem-publication-audit-Сол-кодекс.md`
      lines 163-177 (§P1-P3, re-read this task); `docs/CORRECTNESS_OPEN_ITEMS.md`
      items 90 and 91 (owner assignments, independence caveat); item 48 above
      (the pre-existing `align > 2 MiB` pool-cost card P1 restates); item 52
      above (the Linux speculative-retry NULL verdict P3(a) restates); item 47
      above (the Windows doomed-syscall classes P3(b) relates to). **Task
      #1189's own additions:** `crates/aligned-vmem/examples/v1189_windows_large_page_native_profile.rs`
      (the measurement, real execution, re-run twice on this task's own dev
      host with identical counts both times); `docs/perf/_raw_r1189_windows_large_page_native_profile.log`
      (raw stdout, under the 200 KiB tier-1 ceiling, committed verbatim per
      the raw-log policy); `docs/perf/R1189_WINDOWS_LARGE_PAGE_NATIVE_PROFILE_summary.csv`
      (machine-readable companion); `cmd /c "whoami /priv"` (re-run this
      task, confirms no `SeLockMemory` privilege line — the unprivileged
      regime is genuine, not merely untested); `grep -n "fetch_add"
      crates/aligned-vmem/src/os/unix.rs` (re-run this task, confirms
      `UNIX_EXACT_RESERVE_ATTEMPTS`/`_HITS` were the ONLY unix.rs counters
      before this task's C2 edit added `UNIX_MUNMAP_ATTEMPTS` alongside the
      pre-existing `UNIX_MUNMAP_FAILURES`); `crates/aligned-vmem/src/bench_internals/{unix,windows,mod,reset}.rs`
      and `crates/aligned-vmem/tests/smoke.rs`'s
      `unix_munmap_release_is_attempted_exactly_once_and_does_not_fail` /
      `windows_virtualfree_release_is_attempted_exactly_once_and_does_not_fail`
      (the C2 attempt/success oracle; the Windows one executed and green on
      this task's own dev host, 45/45 passed in `tests/smoke.rs`; a
      counterfactual removing the `WINDOWS_VIRTUALFREE_RELEASE_ATTEMPTS`
      increment was run and confirmed the test goes red, then reverted).
    - **[Filed 2026-08-20, task #1214, from
      `docs/reviews/2026-08-20-073908-aligned-vmem-publication-audit-Сол-кодекс.md`
      §"Возможности ускорения" P1-P3] Fourth independent audit restates all
      three perf candidates — cross-referenced to their existing owners
      rather than filed as new cards.**
      - **P1 (durable-vs-transient errno refinement) is the SAME question as
        item 52's NULL verdict (R6-8/R7-4/F9), now raised a fourth time —
        recorded as a fourth duplicate on item 52's own card above, not
        duplicated here. Verdict unchanged: NULL.**
      - **P2 (`align > 2 MiB` pool amplification) is the SAME measurement
        task #1188 already built and left unmeasured (this card's own P1
        sub-entry above, and item 48's pool-cost addition) — no new card,
        cross-referenced only. The audit's own text acknowledges this
        directly ("Новый harness (`decommit_capability.rs:1390+`) хорошо
        фиксирует существующую форму и syscall count") — confirming, not
        contradicting, task #1188's "harness built, zero numbers yet"
        status recorded above.**
      - **P3 (Windows unprivileged large-page cascade) is the SAME gap as
        `docs/correctness-open-items/TRACKED_platform_contracts.md` item 59b (Windows half of
        item 59) and this card's own P3(b)/C3 sub-entries above — ONE hole
        with two facets (a performance-cost facet, tracked here; a
        CI-coverage facet, tracked on 59b), not two separate holes. A
        profiling example already exists for the UNPRIVILEGED regime
        (`examples/v1189_windows_large_page_native_profile.rs`, task #1189,
        described in full above); no privileged-mode CI run exists for
        either facet. A future privileged-runner task closes both this
        card's P3(b) "next trigger" and item 59b's "next trigger" together —
        they are the same runner requirement, not two.**
      - **THE GATE DECISION, recorded explicitly per this task's own
        instruction not to leave it implied:** the audit recommends NOT
        admitting P1-P3 into the MANDATORY correctness gate, provided their
        current cost is explicitly documented (which it now is: P1 on item
        52's card, P2 on this card's own P1/P2 sub-entries and item 48, P3
        on this card's P3(b) sub-entry and item 59b). **Agreed, for the same
        reason item 52 has stood at NULL three times already: none of the
        three candidates has a measurement that shows the proposed change
        is a net win — P1's premise is affirmatively false in the general
        case (item 52's counterexample), P2 and P3(a) have a harness but
        zero executed numbers (task #1188), and P3(b)'s one real measurement
        characterizes the UNPRIVILEGED cascade's shape but does not by
        itself justify a code change (the report's own P3 text asks for
        measurement first, not a specific fix). Gating a mandatory release
        check on an unmeasured or already-refuted premise would block
        publication for a change nobody has shown is correct to make. This
        is not a "will never fix" verdict — each candidate's own card above
        states its own next trigger (a real measurement on the relevant
        host) that would reopen the question with evidence.**

58. **[A] `aligned-vmem` eighth-audit perf candidates (P1-P4) — filed, none
    measured.** (Filed 2026-08-23, task #1259, from
    `docs/reviews/2026-08-23-152224-aligned-vmem-readonly-review-oh.md`
    §2, revision `743b27a`.)

    - **Status:** OPEN — reading-level observations only, no harness built,
      no number measured for any of the four. Checked against this index
      first (per the report's own §2 preamble): P1/P2/P3 have zero prior
      mentions here; P4 is adjacent to items 48/53 (the Unix over-reserve
      slack) but a different axis (mapping protection, not VA/pool cost).
    - **Current-number-or-verdict:** all four unmeasured; no verdict yet.
    - **Next trigger:** a `bench-internals` path-activation harness for
      whichever candidate is picked up first, per this file's own rule
      (CLAUDE.md's R30-8 entry-point/path-activation-oracle convention) —
      none of P1-P4 may be presented as a proven speedup without one.
    - **P1 — Windows `VirtualAlloc2` + `MEM_ADDRESS_REQUIREMENTS` (the
      largest candidate in the report): for `align > WIN_ALLOCATION_GRANULARITY`
      (64 KiB) — every 2/4 MiB allocator segment, the crate's own headline
      case — `win_reserve_commit` (`src/os/windows.rs:56`) takes 2 syscalls
      and holds `size + align` bytes of VA. `VirtualAlloc2` (Windows 10
      1803+) can return an exactly-`align`-aligned reservation in 1 syscall
      with zero over-reserve, and would make `reservation_len()` honest for
      this path (it currently spends three rustdoc bullets explaining why
      it under-reports). Cost: keeping pre-1803 support needs runtime
      `GetModuleHandle`/`GetProcAddress` resolution cached in an atomic,
      plus the existing two-call path retained as fallback — real new
      machinery in the file this crate's `unsafe` lives in. Not a 0.2.0
      change; a well-shaped 0.3.0 one, needing its own path-activation
      oracle (resolved-vs-fallback counter) before any number is quotable.
    - **P2 — `GetLargePageMinimum()` is a live FFI call per huge reservation,
      for a process-constant.** `win_reserve_commit:105-111` calls it on
      every `reserve_aligned_huge`; the value cannot change during process
      lifetime. This crate already caches the analogous `GetSystemInfo`
      answer (`PAGE_SIZE_CACHE`, `src/page_size.rs:21`) for exactly this
      reason. Item 47's evidence block mentions `GetLargePageMinimum` but
      only for a DIFFERENT proposal (a size-divisibility pre-check) that
      does not exist — the caching question itself was not previously
      filed. Small expected value, not on a hot path (huge reservations are
      large upfront segments) — a while-you-are-in-there item, not a round
      of its own.
    - **P3 — Linux: no `MAP_NORESERVE` on the ordinary (non-huge) over-reserve,
      so strict-overcommit hosts (`vm.overcommit_memory=2`, common in
      hardened containers) are charged for slack the crate's own design
      guarantees is never touched.** `libc_mmap` (`src/os/unix.rs:1033`)
      passes no `MAP_NORESERVE`; the hugetlb half of this is already
      documented (task #1069's comment, `reserve_aligned_huge`'s rustdoc) —
      the ordinary half is not. **Flagged as a question, not a
      recommendation**: `MAP_NORESERVE` moves the failure point from `mmap`
      (a clean `None`/`Err`) to first touch (SIGSEGV/OOM-killer) — a
      materially worse failure mode for an allocator, needing its own owner
      decision. A narrower variant (`MAP_NORESERVE` only on the slack via a
      second mapping) reintroduces the head/tail split task #842
      deliberately removed for soundness, so it is not obviously better
      either.
    - **P4 — Unix: the over-reserve slack is mapped `PROT_READ|PROT_WRITE`,
      so an out-of-bounds write into it silently succeeds where Windows
      faults.** Not a safety defect (the slack is inside the crate's own
      reservation, released with it) — a debuggability/platform-parity
      asymmetry: Windows's two-call path commits only `[base, base+size)`,
      so an off-by-one write past `as_ptr() + len()` raises
      `STATUS_ACCESS_VIOLATION` immediately; the identical Unix write lands
      in mapped, writable slack and succeeds silently, up to `align` bytes
      past the usable span — the same platform-divergence shape the README
      already documents for decommit (README line 191). Closing it needs
      `mprotect(PROT_NONE)` on head and tail (extra syscalls on the reserve
      path, partially reversing task #842's one-`munmap` design). Most
      likely disposition per the report: a sentence in
      `Reservation::as_ptr`'s validity section, not a code change — not
      actioned by this filing task, left for whoever picks up P4.
59. **[A] `numa-shim` Sol-codex publication-audit perf candidates (P1-P5) —
    filed, none measured; the source report explicitly ran no tests or
    benchmarks, so every one of these is an unmeasured candidate only, never
    quotable as a result.** (Filed 2026-08-23, task #1271, from
    `docs/reviews/2026-08-23-164206-numa-shim-publication-audit-Sol-codex.md`
    §"Производительность", revision `356fb44`.)

    - **Status:** OPEN — reading-level observations only, no harness built, no number measured for any of the five; the report itself states "Ни один speedup в этом отчёте не заявляется как измеренный". Task #1310 (2026-08-24) structurally implemented P1's reverse-index candidate: `cpu_to_numa_node_checked` is now a single O(1) array probe over an `[u8; 8192]` reverse index built once at init, replacing the O(nodes × cpumap-bytes) per-lookup re-parse — a complexity change only; NO wall-clock number claimed or measured; the remaining open question is the report's `getcpu(2)`-vs-sysfs+reverse-index A/B, still unmeasured.
    - **Current-number-or-verdict:** all five unmeasured; no verdict yet.
    - **Next trigger:** per-candidate, below — none of P1-P5 may be
      presented as a proven speedup without the path-activation/measurement
      discipline this file's own rules require (CLAUDE.md R30-8 and the
      entry-point rule).
    - **P1 — hot path after the topology cache is still not O(1).**
      `cpu_to_numa_node` walks up to 64 node entries and re-runs the cpumap
      parser for each mask on every call (`src/lib.rs:733-740`) — O(nodes ×
      mask bytes) of pure-Rust work per `current_node()`, even though the
      cache already eliminated the repeated sysfs `open/read/close`. For an
      allocator/latency-sensitive caller the report names `getcpu(2)` or a
      pre-built reverse CPU→node index as candidates. **Structurally improved by task #1310 (2026-08-24): lookup is now a single O(1) array probe over an `[u8; 8192]` reverse index built once at init, replacing the O(nodes × cpumap-bytes) per-lookup re-parse — complexity change only; still no wall-clock measurement.** Next trigger: measure the `getcpu(2)`-vs-sysfs+reverse-index A/B (the report's own recommended-order item 7 defers exactly this measurement until after the correctness/release gates).
    - **P2 — cold start is expensive and uses a large stack frame.** The
      first Linux call performs up to 64 sysfs `open/read/close` triples
      and initializes a `Topology` of roughly 64 KiB on the stack
      (`NODE_CPUMAP_BUF_LEN = 1024` × 64 plus lengths). The allocation-free
      redesign correctly removed the reentrant `OnceLock`/global-allocator
      hazard, but cold-path cost and stack footprint are part of the API's
      observable behavior. **Structurally improved by task #1310 (2026-08-24): the init frame is now ~8 KiB index + 4 KiB scratch instead of a ~64.5 KiB `Topology`; cold-start syscall count (up to 64 open/read/close triples) unchanged; still unmeasured.** Reading `/sys/.../node/online` once, or direct
      `getcpu(2)`, may shorten the path. Next trigger: a measured
      cold-start latency + peak-stack-cost probe before any redesign.
    - **P3 — `CURRENT_NODE_SLOT: RefCell<u32>` could be a `Cell<u32>`** (the
      mock backend only reads/replaces the slot wholesale,
      `src/lib.rs:177-198`, so no borrow flag is needed). This OVERLAPS
      correctness item 45
      (`docs/correctness-open-items/TRACKED_misc.md` — the
      RefCell-vs-Cell / panicking-borrow observation, including its perf
      side): that card owns the finding; this card only records the perf
      angle and does NOT duplicate or re-file it, and no second
      correctness card is created. Next trigger: correctness item 45's own.
    - **P4 — the Windows two-call reserve path already fixed its main
      commit-charge defect** (reserves `size + align`, commits only
      `size`); any further syscall-count reduction needs measurement and
      must NOT reinstate the previous over-consumption. Adjacent to
      `aligned-vmem` item 58's P1 (`VirtualAlloc2` one-syscall candidate)
      but in `crates/numa-shim`'s own Windows virtual-NUMA code, a
      different code path — cross-reference only, not the same item. Next
      trigger: a syscall-count + commit-charge A/B that hard-asserts
      commit stays at `size`.
    - **P5 — mock's TLS/recording machinery still costs something whenever
      it is compiled in, even when it is not the active backend** — one
      more argument for separating the test seam from the Cargo feature.
      This is the perf shadow of tracked item 42
      (`docs/correctness-open-items/ACTIVE.md` item 42, the
      `mock = []` non-additive feature-unification hazard) as re-raised by
      the same report's F2 (task #1264, see
      `docs/correctness-open-items/TRACKED_publish_readiness.md` item on
      the Sol-codex audit): the seam-vs-feature decision is owned THERE,
      not here. Next trigger: task #1264's owner decision; if the seam is
      separated, measure feature-on vs feature-off cost then.

60. **[A] `numa-shim` Windows `reserve_aligned_numa`: one-call
    `MEM_RESERVE | MEM_COMMIT` fast path when `align <=`
    `WIN_ALLOCATION_GRANULARITY` (64 KiB) — candidate only, NOT
    implemented, NOT measured.** (Filed 2026-08-24, task #1313, from the
    fifteenth review
    `docs/reviews/2026-08-24-170047-numa-shim-publication-audit-Sol-codex.md`
    finding F9 — the review's OTHER F9 half; the pointer-provenance half
    (`.addr()`/`.with_addr()` replacing the integer pointer round-trip in
    the two-call fallback) landed in the same task as a pure refactor with
    byte-identical computed addresses and no perf claim.)

    - **Status:** OPEN — candidate, reasoning only. No fast path built, no
      harness built, no number measured; nothing here may be quoted as a
      speedup.
    - **Current-number-or-verdict:** unmeasured. Reasoning: for the common
      `align <= WIN_ALLOCATION_GRANULARITY` (64 KiB) case, a kernel-chosen
      `VirtualAllocExNuma(NULL, ...)` base already satisfies the alignment
      (Win32 returns allocation-granularity-aligned bases), so the current
      two-call sequence — `MEM_RESERVE` of `over = size + align`, then a
      separate `MEM_COMMIT` of `size` at the aligned sub-range — pays one
      extra syscall plus up to `align` bytes of transient VA slack that a
      single `MEM_RESERVE | MEM_COMMIT` call of exactly `size` would not.
      Microsoft's documented `nndPreferred` contract records the NUMA
      preference when creating a NEW VA region (reserved or committed),
      which the one-call form is — the same argument that made `node`
      load-bearing on the reserve call of the existing two-call path (task
      #778/F2) makes the one-call form NUMA-correct. Prior art to copy the
      SHAPE of (not the code): sibling `aligned-vmem`'s own Windows
      reservation (`crates/aligned-vmem/src/os/windows.rs`) already
      implements exactly this fast path — a single
      `MEM_RESERVE | MEM_COMMIT` call guarded by an UNCONDITIONAL
      release-build runtime alignment check on the returned base (its task
      #917/H2C6 note: the 64 KiB-granularity premise is reasoned from
      Microsoft docs, never verified at the point of use — the check must
      stay a real runtime check, not a `debug_assert`, per CLAUDE.md's
      R26-4 rule), releasing and falling through to the over-reserve path
      on mismatch.
    - **Next trigger:** measure FIRST, then A/B, before any landing. (1)
      Measure the current two-call path's real cost at the layer the
      crate's consumers actually ship at (the entry-point rule: through the
      public `reserve_preferred_on_node` → `aligned_vmem::Reservation`
      adoption, not a bare internal probe) on a real Windows host. (2) Build
      the one-call variant behind the same unconditional runtime alignment
      check, and hard-assert its observable behavior matches the two-call
      path byte-for-byte across the edge cases the existing over-reservation
      tests already cover — commit-charge of exactly `size` (the task #724
      double-commit regression this same function once had is the canonical
      failure mode) and `VirtualQuery` state beyond `[base, base + size)`
      reporting `MEM_RESERVE`, which is exactly what
      `reserve_preferred_on_node_commits_only_the_requested_span_not_the_whole_over_reservation`
      asserts. (3) A/B the two arms with a per-arm path-activation oracle
      (R30-8: prove the labelled path actually ran, e.g. syscall-count
      evidence per arm; R26-4 config evidence if any knob is swept).
      Cross-references: deepens item 59 P4's trigger (same subject, first
      audit's card — P4's "syscall-count + commit-charge A/B that
      hard-asserts commit stays at `size`" is incorporated in (2)+(3)
      above); adjacent to item 58 P1 (aligned-vmem `VirtualAlloc2`
      one-syscall candidate — different API, different crate,
      cross-reference only, not the same item).

61. **[D] `tagged-index-stack` store-elision candidate in the `push_index`
    retry loop.**

    - **Status:** OPEN — instrument-ready, measurement-only; no production
      change.
    - **Current-number-or-verdict:** `store_elided` changes only
      `push_index_impl`: x86 `62 → 71` (+14.5%), AArch64 default `78 → 77`
      (−1.3%), and AArch64 `+lse` `71 → 69` (−2.8%). The relevant static
      CAS/`stlr` site count is `2 → 1`, not a runtime-frequency result. Its
      deterministic tag-only oracle is exact: push retries `= 1`, pop retries
      `= 0`, and `store_next` calls `base/links_relaxed/store_elided`
      `= 3/3/2`. The current codegen receipt is source-input-identical to the
      source HEAD `b6b33c5665567dd21106efa749f9d5a5303db57c`, tree
      `13b2b5f4848e05b020ef27ec51d29a3f589c474f`, source-input digest
      `0f16a1bf7f48da2d6dedb6e879532c74ddb036e4a5a7808cc875ad46c4528a4d`,
      artifact commit `e4ad8523f310b488c1f91b23a8129e577b28ea66`, and host receipt hash remains
      `cc1db78be23882bb367b3e2120eefe377396f30046fbcb8f7362240849af72f7`.
      The current bundle is codegen-only: item 61 is instrument-ready, but
      natural ARM has not been executed. Matrix/static deltas are unchanged
      from artifact `0203577`.
    - **Next trigger:** include `base`, `links_relaxed`, and `store_elided` in
      the native-arm64 wall-clock leg with at least 6 samples and a sample
      count multiple of 3, using the exact thin-LTO/1CGU/no-incremental
      profile, source-input identity, and honest target host. After production
      timing, run the separate `natural_workload` cfg with the same threads and
      window; it is never timing evidence. Require
      `natural_push_attempts = ops_total + push_retries`,
      `natural_store_next_calls = attempts`/`natural_store_elisions = 0` for
      `base` and `links_relaxed`, and stores `< attempts`/elisions `> 0` for
      `store_elided`. No hot-path change before a gate report.
    - **Evidence:** `docs/perf/TIS_LINK_ORDERING_WEAK_CAS_GATE.md`; source-input
      identity `b6b33c5665567dd21106efa749f9d5a5303db57c` / tree
      `13b2b5f4848e05b020ef27ec51d29a3f589c474f` / digest
      `0f16a1bf7f48da2d6dedb6e879532c74ddb036e4a5a7808cc875ad46c4528a4d`;
      current codegen artifact commit `e4ad8523f310b488c1f91b23a8129e577b28ea66`; and the historical ODB/HS
      trail `c00087f`, `393f81e`, `b01580f`, `133d842`.

62. **[D] `tagged-index-stack` link-cell ordering (P3-1) wall-clock A/B.**

    - **Status:** OPEN — measurement-only; production Acquire/Release links
      and strong CAS remain unchanged.
    - **Current-number-or-verdict:** authoritative codegen is source-input
      identical to source HEAD `b6b33c5665567dd21106efa749f9d5a5303db57c`,
      tree `13b2b5f4848e05b020ef27ec51d29a3f589c474f`, source-input digest
      `0f16a1bf7f48da2d6dedb6e879532c74ddb036e4a5a7808cc875ad46c4528a4d`,
      rustc `1.97.0` / LLVM `22.1.6`: exact x86 matrix 20 rows and AArch64
      matrix 40 rows. x86 `links_relaxed` is identity; AArch64 removes link
      `ldar`/`stlr` only in the Relaxed candidate. Item 63 remains a static
      NULL, and `cas_weak` and `pop_success_relaxed` retain their identity
      results. The current artifact commit is `e4ad8523f310b488c1f91b23a8129e577b28ea66`; the host receipt
      hash remains `cc1db78be23882bb367b3e2120eefe377396f30046fbcb8f7362240849af72f7`.
      The current host receipt is local Windows x64 with topology and governor
      unavailable; the AArch64 rows are cross-target codegen only.
      Matrix/static deltas are unchanged from artifact `0203577`; no ARM timing
      claim is inferred.
      Native ARM timing is still OPEN, with no wall-clock verdict.
    - **Next trigger:** explicit `workflow_dispatch` of
      `tis-weak-memory-wallclock-gate` on native arm64; it must time the three
      production variants with the exact profile, at least 6 samples and a
      sample count multiple of 3, from one checkout/toolchain and honest
      target host. The deterministic tag-only oracle must be exact; after
      production timing, run the separate same-threads/same-window
      `natural_workload` cfg only as a path/counter oracle, never as timing
      evidence. Require the canonical host receipt and exact SHA/base64
      raw↔CSV linkage, stable across fresh legs and immediately before/after
      timing.
    - **Evidence:** `docs/perf/TIS_LINK_ORDERING_WEAK_CAS_GATE.md` and its two
      current codegen CSVs/raw logs/asm; source HEAD `b6b33c5665567dd21106efa749f9d5a5303db57c`,
      tree `13b2b5f4848e05b020ef27ec51d29a3f589c474f`, digest
      `0f16a1bf7f48da2d6dedb6e879532c74ddb036e4a5a7808cc875ad46c4528a4d`;
      artifact commit `e4ad8523f310b488c1f91b23a8129e577b28ea66`; and historical ODB/HS commits `c00087f`,
      `393f81e`, `b01580f`, `133d842`.

64. **[A] R1-01 free-side magazine budget (`FREE_PARK_CAP`) shipped in `production` without a measured gate.**

    - **Status:** OPEN — correctness/RSS fix shipped as `perf(runtime)` in commit `d61d6d21`; no speed or RSS number measured.
    - **Current-number-or-verdict:** none measured. Own-thread `dealloc` now parks a small block in the magazine only while `count < FREE_PARK_CAP[class]` (the same byte budget as D3 refill, `refill_n_for_class`); past that, the block goes straight to `flush_class`. Classes up to 4 KiB keep the full 16-slot magazine; larger classes now reach the substrate sooner on free. The review's own measurement (before the fix) was 16 parked blocks of class 47, `parked_bytes = 3,311,872`, and up to about 17.6 MiB parked per thread across the ten classes above 32 KiB.
    - **Next trigger:** the next round that touches the small free path, or any `small_churn` regression. Review hypothesis H2: iai `small_churn_*` on 64 KiB–253 KiB classes plus RSS after "burst then idle", A/B against `d61d6d21^`, with a path-activation oracle (`dbg_tcache_count` at or below the cap, `flush_class` calls counted).
    - **Evidence:** `docs/reviews/2026-09-28-005939-src-review-oxx-round-1.md` §R1-01 and §5 H2; `tests/regression_r1_01_magazine_free_budget.rs`.

65. **[D] R1-03 / H1 — reuse pooled empty small segments as carve targets on `reserve`.**

    - **Status:** OPEN — same-class pool-versus-carve design question survives the terminal cutover; the old ring-drain-specific path does not.
    - **Current-number-or-verdict:** not measured. The review observed a fresh 4 MiB reservation (`r1=3 → r2=4`) while a committed empty segment sat in the pool (`pooled_after=1`) after a 16 B → 48 B class switch. The cost is up to `pool_cap × 4 MiB` of committed but unusable RSS plus extra reserve syscalls and page faults on class-switching workloads.
    - **Next trigger:** a class-switching workload (phases 16 B → 48 B → 200 B, producer→consumer pipelines) that shows extra `segments_reserved_total` or RSS. Gate: `segments_reserved_total`, commit/RSS (`proc-memstat`), p99 alloc, with a "pool-pop-as-carve" counter as the path-activation oracle. Re-init cost is about two 32 KiB bitmap memsets plus bump/BinTable reset (`payload_virgin=false`).
    - **Evidence:** review §R1-03 and §5 H1; `tests/r1_03_pool_docs_contract.rs`.

66. **[L] R1-06 — the fallback `LockGuard` backoff threshold (`LOCK_TIGHT_SPINS = 64`) is uncalibrated.**

    - **Status:** OPEN — low priority; cold path (fallback heap only: TLS teardown or registry exhaustion).
    - **Current-number-or-verdict:** chosen by reasoning, not measurement: 64 tight `compare_exchange` + `spin_loop` attempts, then `std::thread::yield_now()` per attempt (a plain spin under `no_std`). Shipped in commit `f0715594` together with the fix that stops the stall-retry loop from running under the lock.
    - **Next trigger:** a workload that shows fallback lock contention (many threads in TLS teardown at once). Measure lock-wait time and CPU across a threshold sweep before changing the constant.
    - **Evidence:** review §R1-06; `src/global/fallback.rs` `LOCK_TIGHT_SPINS`; `tests/r1_06_fallback_skips_stall_retry_under_lock.rs`.
   > - **Round 6 (2026-10-15):** R6-SEC-4 — after MAX_HEAPS=4096 live threads, each allocation of a surplus thread repeats bind→claim (`reuse_hint.swap` + `saturation.fetch_or`) and lands on the fallback spinlock; any `publish_claimable` clears saturation → full rescan. The threshold is not in the README "Honest limitations". Evidence: `docs/agent_reviews_round6/api_security_review.md` R6-SEC-4 (R6-T07).

67. **[L] R1-11 / H8 — `#[inline(always)]` on large cold bodies.**

    - **Status:** OPEN — not measured.
    - **Current-number-or-verdict:** `drain_heap_overflow` was removed by terminal-sidecar cutover. `dealloc_own_thread_with_base` remains the only named current candidate; no `cargo bloat` or iai numbers exist for this snapshot.
    - **Next trigger:** a current-tree code-size or i-cache investigation of the remaining function, with `cargo bloat` plus iai `Ir` A/B and a path-activation oracle.
    - **Evidence:** review §R1-11 and §5 H8.

68. **[A] oxx R2-01 — finalizing an emptied `small_cur` at cursor switch shipped without an RSS/commit gate.**

    - **Status:** OPEN — correctness/RSS fix shipped as `fix` in commit `969933b9`; nothing measured.
    - **Current-number-or-verdict:** functional evidence only. Before the fix, each size-class phase switch could leave one orphaned segment committed (4,194,304 B each; three after seven class switches), outside `pool_segments` and out of reach of trim. After it, `small_empty_orphan.count == 0` on both the standalone `AllocCore` and `HeapCore` paths (`tests/oxx_r2_01_orphaned_cursor_finalized.rs`). The cost is one extra O(1) check per `reserve_small_segment`, a cold path.
    - **Next trigger:** the next RSS/commit round, or a phase-switching workload report. Review hypothesis H1: phases that switch size class, measuring commit/RSS through `proc-memstat`, with `small_empty_orphan.count` and `segments_released_total` as the path-activation oracle, A/B against `969933b9^`.
    - **Evidence:** `docs/reviews/2026-09-28-154558-src-review-oxx-round-2.md` §R2-01 and §5 H1.

69. **[A] oxx R2 H2 — empty-current cold trim implemented; RSS/cold-restart gate remains open.**

    - **Status:** OPEN — implementation shipped; performance/retention tradeoff not measured.
    - **Current-number-or-verdict:** `766442ef` implements zero-credit current Small release after moving the cursor to Primordial. The current segment with live credits remains mapped; re-claim/reallocation after cold trim is covered by behavioral tests. No RSS or first-allocation latency improvement is claimed.
    - **Next trigger:** a trim/RSS round. Measure in the `R31_10_TRIM_CURRENT_THREAD_RSS_GATE` setup: RSS after trim against first-alloc latency after trim.
    - **Evidence:** original review §5 H2; `766442ef`, `9b7dbbca`; `tests/r7_cold_small_trim_current.rs` and `tests/r7_cold_small_trim_directory.rs` passed locally during round-8 owner-sweep integration (2026-09-30).

70. **[D] oxx R2 H3 successor — measure terminal-sidecar foreign-publish contention.**

    - **Status:** OPEN — original coarse-dirty-bit hypothesis is superseded; current sidecar contention and memory cost are unmeasured.
    - **Current-number-or-verdict:** the old `class-aware-dirty` feature and `heap_core_xthread/overflow.rs` producer are removed. Current Small/Primordial foreign publication is `SmallSidecar::publish` through a pinned directory route; its 32 KiB pending bitmap and 256 KiB class table per fully materialized segment are logical bytes, not RSS. No speedup or regression number exists for this cutover.
    - **Next trigger:** after correctness acceptance, measure current `GlobalAlloc` fan-in latency, HITM (`perf c2c` on Linux), iai `Ir`, and RSS/commit against an immutable prior source identity; prove the sidecar route is active. Do not reuse the old dirty-map verdict.
    - **Evidence:** historical review §5 H3; current `src/registry/segment_route/small_sidecar.rs`, `src/registry/heap_core_xthread/routing.rs`, `docs/REMOTE_FREE_SIDECAR_REVISION_2026-09-29.md`.

71. **[L] oxx R2-03 / H4 — `dealloc_batch` no longer binds a heap; the latency and RSS effect is unmeasured.**

    - **Status:** OPEN — low priority; `batch-api` is opt-in (`experimental`). Fixed in commit `6a30583d`.
    - **Current-number-or-verdict:** functional evidence only. A never-bound worker's `dealloc_batch` no longer claims a registry slot (`heaps_claimed_high_water` unchanged; it was +1 before the fix). No p99 or RSS numbers.
    - **Next trigger:** a `batch-api` performance round. Measure p99 of the first `dealloc_batch` and RSS for N consumer threads, A/B against `6a30583d^`.
    - **Evidence:** review §R2-03 and §5 H4; `tests/oxx_r2_03_dealloc_batch_current_for_dealloc.rs`.

72. **[D] fxx R2 §4.1 — `finish_magazine_refill` walks the refilled blocks twice.**

    - **Status:** CLOSED — code removed (R6-T01, round 6 2026-10-15); the stamp-dedupe pass and the owner stamp are gone, leaving a single `mark_magazine` pass; the iai A/B gate PASSed on the PR (`docs/perf/R6_T01_OWNER_STAMP_REMOVAL_GATE.md`).
    - **Current-number-or-verdict:** `src/registry/heap_core/alloc/hot.rs` `finish_magazine_refill` computed `segment_base_of_ptr(p)` for the stamp dedupe in one loop, then again for `mark_magazine` in a second loop. One pass saves `n - 1` mask operations plus loop overhead per refill (`n <= 16`), on the miss path only. The review expected a sub-percent effect.
    - **Next trigger:** none — closed by R6-T01; full closure narrative in `docs/perf/OPEN_ITEMS_ARCHIVE.md` § 72.
    - **Evidence:** `docs/reviews/2026-09-28-201530-src-review-fxx-round-2.md` §4.1.
   > - **Round 6 (2026-10-15):** R6-PF-1 absorbed and closed this item — the `owner_state` stamp written in production had no production reader (the only reader is the test-only `dbg_owner_id_for`); with the stamp removed (R6-T01) a single pass (`mark_magazine`) remains. Evidence: `docs/agent_reviews_round6/performance_review.md` R6-PF-1; closure narrative `docs/perf/OPEN_ITEMS_ARCHIVE.md` § 72.

73. **[L] xs R3 "optimization ideas" — region write-path copies and `ShardedRegion` length query.**

    - **Status:** OPEN — hypotheses only; nothing measured, no speedup claimed.
    - **Current-number-or-verdict:** the review names three candidates. (a) `LockFreeRegion` clones the snapshot page table and a full slot page on each successful write (`src/concurrent/lock_free/lock_free_region.rs`); a more granular persistent structure would copy less but cost read time and complexity. (b) `ShardedRegion::len`/`is_empty` visit every shard; a shared count would make `len` O(1) but adds an RMW contention point and does not give snapshot semantics (see P3-1). (c) Fallback-heap lock serialization under registry exhaustion is item 66's subject, not a new one. Both regions are outside the `production` allocator path.
    - **Next trigger:** a write-heavy or query-heavy region benchmark showing the cost. Gate: A/B of write throughput and query latency in the same workload regime; merge only on a measured win.
    - **Evidence:** `docs/reviews/2026-09-28-232143-src-review-xs-sol-round-3.md` "Optimization ideas".
    - **Added by xxs round 5:** (d) `AllocStats` `stats()` walks every materialised registry slot to sum hit counters (`src/global/sefer_alloc/diag.rs`, `src/registry/heap_registry/counters.rs`); a frequent scrape with many slots could favor process-wide aggregates, weighed against extra atomics on the alloc hot path. (e) every remote `EpochRegion` evict takes one shared `Mutex<Vec<u32>>` (`src/concurrent/epoch/epoch_region.rs`); batching or a bounded MPSC queue is the alternative. (f) `LockFreeRegion` copies the whole page-pointer `Vec` on each write. Evidence: `docs/reviews/2026-09-29-091221-src-review-xxs-sol-round-5.md` "Идеи для измеряемой оптимизации". Still nothing measured.

74. **[L] `scripts/paired-ab-runner.mjs` builtin `sefer` arm builds `--features alloc-global`, not `production`.** (Filed 2026-09-29, R5-01 design consultation.)

    - **Status:** OPEN — measurement-hygiene gap; it now includes `alloc-xthread` (R5-01), so old no-xthread numbers are reproducible only on pre-R5-01 SHAs.
    - **Current-number-or-verdict:** the arm and `scripts/dealloc-only-bench.mjs` (`FEATURES='alloc-global'`) measure a configuration that is not what ships as `production` (no `fastbin` magazine). Numbers taken with them are not production evidence.
    - **Next trigger:** the next process-level A/B round: pick `production` (or record the feature set per arm as the R26-4 rule requires) before citing a verdict.
    - **Evidence:** `scripts/paired-ab-runner.mjs` `seferConfig()`; R5-01 consultation notes.

78. **[L] xs R11 unconfirmed hypotheses (not P-graded) — maintenance trim latency, Small route sidecar footprint, pending-Large hint.** (Filed 2026-10-01.)

    - **Status:** OPEN — hypotheses only; nothing measured, no win claimed, no defect confirmed.
    - **Current-number-or-verdict:** (a) `background_maintenance_step` (`src/registry/heap_core/state/ownership.rs:118-142`) bounds only ingress cuts, then runs the full cold-retention trim; in a heavily populated fallback pool one worker visit may perform many OS releases. No maintenance-latency SLA is promised, no pool occupancy or syscall cost measured; the thread-recycle path trims before a FREE-heap lease. A measurement/design question, not a liveness defect. (b) A compact Small route sidecar (current type 288 KiB per route) could trade memory for more atomics, indirections or remote-publication work; the best representation and any throughput/RSS win are unknown. (c) A pending-Large hint/queue replacing the O(L) scan must not lose a paused publisher nor release a reservation before its terminal credit transfers; no safe protocol is proved. Constraint (c) is a correctness precondition on any such perf change, recorded here because this index is its only owner.
    - **Next trigger:** (a) a maintenance-latency measurement on a populated fallback pool with release-syscall counts; (b) a memory-versus-CPU A/B with a per-route byte budget in an `internals` diagnostic; (c) a publication/retirement proof before any lossy hint replaces the sweep. Each gate: same workload regime plus path-activation evidence (R30-8 rule).
    - **Evidence:** `docs/reviews/2026-09-30-232702-src-review-xs-sol-round-11.md` "Unconfirmed hypotheses and unmeasured ideas".
    - **Cross-reference (2026-10-06):** the directory-side sibling of (c) — whether a routed core may trust a negative directory answer — was item 82 (closed 2026-10-14, archive § `82`).

83. **[L] oxx R16 H1 — a Large `realloc` that shrinks always moves and copies.** (Filed 2026-10-08, src review round 16; measured 2026-10-08.)

    - **Status:** NO-GO under the pre-registered gate (commit `edf882cf`, `bench`); no runtime change shipped (`git diff -- src` empty). Kept as an `[L]` revisit item, not closed: the target axes were strongly favourable, but the existing control failed.
    - **Current-number-or-verdict:** candidate B kept a Large block in place on `realloc` while `new_eff * 2 >= old_eff`, rewriting only `large_size` (no tail decommit). Measured on `HeapCore::realloc` (`production bench-internals internals`), callgrind Ir with frozen snapshots and A = C0 identity, RSS in 9 fresh processes per arm and scenario. 8 -> 6 MiB: -694401 Ir (14729652/15424053), median RSS 10555392/16855040 B. 8 -> 4.5 MiB: -521409 Ir (13156788/13678197), median RSS 10547200/15282176 B. 20-cycle 8 <-> 6 MiB lifetime VmHWM maximum 10563584/16863232 B. Below-half shrink, growth, equal size and all five prefix controls moved by at most 3 Ir. The existing control `realloc_grow` moved -14 Ir against T = max(10, max |C0 - A1|) = 12, so the two-sided control gate computes NO-GO. A1=A2 and B1=B2 establish within-binary repeatability only; C0-A1=+12 Ir and B1-A1=-14 Ir are comparable in magnitude, so the cross-binary delta cannot be attributed to the code change. Not measured: wall-clock, a real `#[global_allocator]`, `Vec` throughput, non-Linux, `numa-aware`, `exact-span-large`/`large-reserved-capacity`, multi-threaded or foreign-realloc workloads.
    - **Next trigger:** a revisit needs (1) an owner decision that `realloc` may keep the address on a Large shrink that retains at least half the size (an observable behaviour change; payload content and `Layout` contracts are unchanged); and (2) a fresh preregistration with a control strategy justified before measurement, including enough same-source control samples and/or a control built from the candidate source to resolve the observed ±12/−14 Ir scale. Do not infer a code-shape effect from the existing control delta. A post-hoc re-reading of this result does not qualify.
    - **Evidence:** `docs/perf/R16_PERF83_LARGE_SHRINK_INPLACE_GATE.md` (+ `_summary.csv`, `_identity.json.gz`, `docs/perf/_raw_r16_perf83_{A1,A2,B1,B2,C0,rss}.log`); `scripts/r16_perf83_iai.mjs`, `scripts/r16_perf83_gate_table.mjs`; `tests/r16_perf83_activation.rs`; `examples/r16_perf83_large_shrink_rss.rs`; `docs/reviews/2026-10-08-src-review-oxx-round-16.md` §4 H1 and appendix A (W3).
   > - **Round 6 (2026-10-15):** R6-CR-3 adds a failure aspect — a shrinking realloc under memory pressure returns null even though in-place shrink is trivial. Task R6-T29. Evidence: `docs/agent_reviews_round6/correctness_review.md` R6-CR-3.

88. **[L] oxx R17 OPT-01…13 — unmeasured optimisation proposals from the round-17 performance review (no P-level).** (Filed 2026-10-11.)

    - **Status:** OPEN — proposals only; none is a defect and none may be promoted from an estimate.
    - **Current-number-or-verdict:** OPT-02 summary word was decided under item 82 (NO-GO for C′, C'' and C‴; closed 2026-10-14, archive § `82`); OPT-01 owner load before the empty-word swap (owner-side only, no producer change) was filed with item 82 but never gated on its own, so it is unowned again; OPT-06 retained Large route was item 86 (closed 2026-10-12, archive § `86`); OPT-13 several registry reuse hints was item 87 (closed 2026-10-15, shipped, archive § `87`); OPT-07 foreign-free RMW/TTAS/padding belongs to item 70. OPT-04 System.alloc instead of alloc_zeroed SHIPPED as NULL (−1 Ir/process, no speedup claimed) and OPT-05 route once per drain batch NO-GO (2026-10-16, R6-T40, `docs/perf/R6_T40_OPT04_OPT05_GATE.md`): OPT-05 saved 38 Ir per drained block on `recycle_*` (−9728 / 193028 = −5.04 %) but added ~113 Ir per refill elsewhere (`cold_alloc_only_256x16b` +1807 / 102838 = +1.76 %), so it was reverted; OPT-05 stays open for a variant without the per-refill fixed cost. OPT-03 zero-credit skip before drain, OPT-08 alternative to variable divisibility, OPT-09 reverse physical `PerClass` stack, OPT-10 maintenance budget by non-empty cuts, OPT-11 do not repeat the Large sweep inside one `realloc`, OPT-12 class-aligned leaves / carving by class remain open.
    - **Next trigger:** each proposal needs its own preregistered gate (entry point, activation oracle, regime) before any promotion; an OPT-05 retry must first attribute the ~113 Ir per-refill fixed cost (the empty-list early return precedes the route lookup) and pass the same `perf_gate_iai` A/B; revisit when a profile or iai attribution points at the corresponding path.
    - **Evidence:** `docs/reviews/2026-10-08-src-review-oxx-round-17-performance.md` §3; `docs/reviews/2026-10-08-src-review-xxs-round-17-P5.md` Appendix A.

89. **[L] R20 P1-6 — `mimalloc_bootstrap_proxy` is not Ir-deterministic under the gate harness.** (Filed 2026-10-14, `docs/perf/R20_PRF01_C3_RUN01_REPORT.md` §3.)

    - **Status:** OPEN — observed once; cause not established.
    - **Current-number-or-verdict:** in run 38607822194, A1, A2, B1 and C0 measured 13 050 Ir and B2 measured 13 530 (+480), with the same binary as B1 (sha256 `0e4993e2…8262`). The cell is one 4 MiB `MiMalloc` alloc/free (`benches/perf_gate_iai.rs` `mimalloc_bootstrap_proxy`) and does not call SeferAlloc. Under the exact-zero mimalloc rule it failed mode 1 of the C‴ gate; the verdict was NO-GO on mode 2 regardless. Hypothesis, untested: mimalloc's OS path for an aligned 4 MiB request depends on the address the kernel returns (over-allocate and trim when unaligned), which can differ between processes.
    - **Next trigger:** before the next gate that judges mimalloc cells with exact zero, run this cell repeatedly on one binary in CI and record the distribution. If it varies, change the rule by a pre-measurement prereg amendment citing that evidence (or remove the address dependence, e.g. warm mimalloc's arena outside the measured call); never relax it after seeing candidate data.
    - **Evidence:** `docs/perf/R20_PRF01_C3_RUN01/summary.csv` (rows `mimalloc_bootstrap_proxy`), `docs/perf/R20_PRF01_C3_RUN01/report_tables.md` (mimalloc table).

94. **[L] R6-PF-6 — HYPOTHESIS: a likely bounds check on `slots[i]` (`count: u8`) on magazine hit/push (`hot.rs:237,286`, `dealloc_own_base.rs:404,416`).** (Filed 2026-10-15, round-6 src review.)

   > **Current state**
   > - **Status:** OPEN — code change landed with R6-T13 (PR #49), asm not checked.
   > - **Current number/verdict:** magazine slot indices are masked with `TCACHE_CAP - 1` (const-asserted power of two); whether the unmasked index had a bounds check was never confirmed with `cargo asm`.
   > - **Next trigger:** `cargo asm` of `HeapCore::alloc` and `dealloc_own_thread_with_base` on main; if no bounds check existed before the mask, record this as NULL.
   > - **Evidence:** `docs/agent_reviews_round6/performance_review.md` R6-PF-6; task R6-T13.

96. **[L] R6-PF-8 — variable-length `Node::zero`/`write_bytes` emit a memset call in small `alloc_zeroed`; use a fixed loop of 16-byte stores.** (Filed 2026-10-15, round-6 src review.)

   > **Current state**
   > - **Status:** OPEN — tracked; queued as round-6 task R6-T39 (docs/agent_reviews_round6/SUMMARY.md).
   > - **Current number/verdict:** needs a cell with `black_box(size)`: the existing constant-layout cell cannot see the effect (estimate, not measured; the round-6 reports are static reads).
   > - **Next trigger:** task R6-T39.
   > - **Evidence:** `docs/agent_reviews_round6/performance_review.md` R6-PF-8; task R6-T39.

97. **[L] R6-PF-9 — the worker CAS FREE→MAINTENANCE has no TTAS; `state`/`generation` share a cache line with the start of `HeapCore`, so every 10 ms pass invalidates it (RFO).** (Filed 2026-10-15, round-6 src review.)

   > **Current state**
   > - **Status:** PARTIAL — the TTAS half landed with R6-T03/T24/T37/PF-9 in PR #41 (`4d12e199`); the native c2c false-sharing axis this card asked about is not measured.
   > - **Current number/verdict:** TTAS/backoff landed for the worker CAS path; no perf c2c evidence confirms or refutes the RFO claim.
   > - **Next trigger:** a native perf c2c / false-sharing measurement on the maintenance pass; do not close without it.
   > - **Evidence:** PR #41 `4d12e199` (PF-9 limb); `docs/agent_reviews_round6/performance_review.md` R6-PF-9. No bench run in this audit.

100. **[L] R6-T27 follow-up — fallback-heap RSS under sustained fallback load is not measured.** (Filed 2026-10-15, R6-T27.)

   > **Current state**
   > - **Status:** OPEN — tracked.
   > - **Current number/verdict:** none measured. Since R6-T27 the maintenance worker trims the shared fallback heap only after 100 consecutive quiet visits (~1 s); before, it trimmed every 10 ms pass. Retention while fallback stays busy is therefore bounded by the idle window, not by the pass period. No existing probe combines forced fallback load with an RSS reading: `examples/rss_probe.rs` runs on registry heaps, `examples/task1995_bind_less_cold_arm_census.rs` forces fallback but records latency and lock deltas only.
   > - **Next trigger:** a fallback-profile RSS report, or a change to the fallback idle policy (`FALLBACK_IDLE_VISITS` in `src/global/maintenance_service.rs`).
   > - **Evidence:** `tests/r6_t27_fallback_worker_ingress_only.rs`; task R6-T27.

108. **[L] B4-30 phase 2 — in-place `HeapCore` construction (remove the by-value copy from the first-allocation stack frame).** (Filed 2026-10-21, B4-30 phase 1 rev2, chunk D. Number chosen ≥108 due to possible conflicts with parallel branches.)

<!-- B4-30-CARD-START -->
   > **Current state**
   > - **Status:** OPEN `[L]` — fix7: the contract is a fixed per-(OS, profile) DIFFERENTIAL budget (`need = fs − fc + stride`, control = eat-only boundary in its own allocator-free frame, floor-tolerant), self-measured by every run on the current toolchain; enforcement gated by `SEFER_B4_30_ENFORCE=1` and observable via the enforce-only markers `[b4-30] enforced scenario=<s>`. Phase 2 trigger remains open.
   > - **Current verdict:** Budgets (rule: `ceil_1024(worst differential) + max(4096, ceil1024(0.25 × worst))`, asserted by the generator against the test's `BUDGET_*` constants):
   >   - windows debug = 87040 bytes, windows release = 19456 bytes, linux debug = 86016 bytes, linux release = 17408 bytes.
   > - Mutants (table DERIVED from the committed logs `docs/perf/b4_30_probes/b4_30_fix7_mut_v*.log`, patches `b4_30_fix7_mut_v1.patch`/`v4.patch`, byte-exact src rollback per run): v1 — pad `size_of::<HeapCore>()` in `GlobalAlloc::alloc` (inline(always) envelope): RED on 4 of 8 cells; v4 — an extra by-value `HeapCore` copy in `claim_impl` before the slot write (the real construction site): RED on 6 of 8 cells. Cells without RED have margin = budget − need larger than the copy size — the gate does not claim detection there; the compile-time proxy pins SIZE only, not the NUMBER of by-value copies (proxy margin is 8 bytes: HeapCore 9208 vs threshold 9216 — any growth >= 16 bytes reds the r34_18 doc check in someone else's PR; until fix8 the measurement-logic pin was enforced by no CI gate, now by scripts/verify-b4-30-pin.mjs in docs-consistency).
   > - **Rebase procedure on stable-toolchain drift (one PR, in-repo):** (1) re-measure all 8 cells with ENFORCE unset, ≥2 full runs per cell, raw logs committed; (2) rebuild the evidence CSV with `scripts/b4_30_fix7_evidence.mjs`; (3) update the `BUDGET_*` constants per the generator output (the masked-logic pin is unchanged by value-only edits); (4) run all cells with `SEFER_B4_30_ENFORCE=1` green and regenerate the derived files.
   > - **Next trigger:** a target platform with a small guaranteed stack, or any change to the HeapCore construction path.
   > - **Evidence:** docs/perf/B4_30_STACK_CONTRACT.md, B4_30_STACK_CONTRACT_summary.csv, B4_30_STACK_CONTRACT_table.generated.md; docs/perf/b4_30_probes/b4_30_fix7_budget_evidence.csv, b4_30_fix7_run_manifest.csv, b4_30_fix7_mut_v*.log/.patch, b4_30_fix7_inline_check.s; docs/perf/_raw_b4_30_fix7_*.log; tests/b4_30_first_alloc_min_stack.rs; CI-gap card: docs/correctness-open-items/TRACKED_ci_gate_coverage.md (253).
   > <!-- B4-30-CARD-NUMBERS-START -->
   > - Headline: budgets win-debug=87040 bytes, win-release=19456 bytes, linux-debug=86016 bytes, linux-release=17408 bytes; worst differentials windows/debug=69040, windows/release=14448, linux/debug=67776, linux/release=12576 bytes.
   > <!-- B4-30-CARD-NUMBERS-END -->
<!-- B4-30-CARD-END -->

112. **[A] J1′ — single-process interleaved native judge (sefer vs mimalloc): sefer is slower on every admitted kernel, worst on bulk/churn.** (Filed 2026-10-25, `docs/perf/B4_INTERLEAVE_JUDGE.md`. Number chosen ≥108 due to possible conflicts with parallel branches.)
   > **Current state**
   > - **Status:** OPEN `[A]` — v1 results delivered and calibrated (no runtime change); protocol superseded by v2 (process as the unit of replication), v2 phase 2 executed 2026-10-26 (see the v2 result line). v1 numbers are compressed by the `lock inc` call counter and do NOT account for between-process spread.
   > - **Current verdict (v1, superseded as headline):** 20000 blocks per mode, ABBA/BAAB exact, activation oracle 0 mismatches. A/A passes (|median| ≤ 1 %, CI half-width ≤ 1 %) on 9 of 11 kernels, largest admitted half-width 0.00351. t_mimalloc / t_sefer: pair16 0.8930, pair64 0.9117, larson-mix 0.9110, churn1024 0.7917, churn256 0.6936, bulk64 0.5889, churn64 0.5455, churn16 0.5300, bulk16k 0.4276 — all `MIMALLOC_FASTER`. Not admitted: vec512 (point 1.8171), pair_rt (point 1.0866).
   > - **v2 result (ИЗМЕРЕНО 2026-10-26, 20 processes × 2000 blocks, commit `af6c5a24`):** admitted 8 of 11; SEFER_FASTER on pair_rt (t_mi/t_sefer 1.382) and vec512 (1.169); MIMALLOC_FASTER on pair64 0.926, larson 0.841, pair16 0.792, churn256 0.558, churn16 0.442, bulk16k 0.409; not admitted: bulk64, churn64, churn1024 (A/A outside 1 %). Table: docs/perf/B4_INTERLEAVE_JUDGE.md, section «Результаты v2».
   > - **v2 protocol (ИЗМЕРЕНО on branch `b4-ablate`):** null copy-vs-itself on identical code gave +0.46 % and −1.83 % on churn16 with in-process CI half-width ≈ 0.1 %, while separate processes showed up to +17 % — between-process spread dominates. v2: 20 processes × 2000 blocks, distinct order seeds, median over blocks within a process, then median over processes, bootstrap 95 % over processes. Report: docs/perf/B4_INTERLEAVE_JUDGE.md § "v2" (результаты v2 пусты до прогона фазы 2).
   > - **Open sub-item (P2):** the correctness test's simulation section does not check `run_block`'s own four portions against the same execution (the judge's runtime oracle does, 0 mismatches) — see the report's "Known limitation".
   > - **Next trigger:** re-judge every runtime candidate under the v2 protocol (the depot, item 117, was judged and shipped — closed 2026-10-26; B1 flush/free, item 118, shipped — closed 2026-10-27; B2 drain, item 120, shipped — closed 2026-10-27; U31 scan deferral, item 90, shipped — closed 2026-10-27); churn attribution — inter-class transfer (item 116).
   > - **Evidence:** docs/perf/B4_INTERLEAVE_JUDGE.md, docs/perf/B4_INTERLEAVE_JUDGE_summary.csv, docs/perf/b4_interleave_p2/, docs/perf/B4_ABLATE_CHURN.md (v2-protocol report, copy of branch `b4-ablate`@734dd363), examples/b4_interleave_judge/, examples/_shared/b4_interleave_core.rs, scripts/b4_interleave_{run,table}.mjs, tests/b4_interleave_judge_correctness.rs.

113. **D0 depot provenance — NO-GO by pre-registration (absorb gate missed).** (Filed 2026-10-25; archive on a local branch.)
   > **Current state**
   > - **Status:** NO-GO by the pre-registered absorb gate; archive lives on a local branch (report not in main). Owner question (K=4) open.
   > - **Current verdict:** mstress T=1 K=2 absorb 49512/101872 = 48.6 % < 50 % pre-registered threshold — gate failed. K=4 absorb 73.5 % — open question to the owner whether the threshold should be revisited.
   > - **Next trigger:** owner decision on the K=4 absorb question (73.5 %) and whether the 50 % gate is re-registered; otherwise D0 stays NO-GO.
   > - **Evidence:** local archive branch (mstress T=1 K=2 absorb 49512/101872 = 48.6 %; K=4 absorb 73.5 %); related context in main: docs/perf/B1_DEPOT_PROTOTYPE.md.

114. **A1 attribution — directional: bulk = drain+flush instructions; churn ≠ instructions.** (Filed 2026-10-25.)
   > **Current state**
   > - **Status:** OPEN `[A]` — attribution direction fixed by measurement, detailed account pending.
   > - **Current verdict (directional):** on bulk the gap is instructions on the drain+flush path (Ir/op, callgrind); on churn sefer has FEWER instructions than mimalloc (84.65 vs 134.21 Ir/op, D1/LL misses ≈ 0) yet is slower in wall-clock — the churn gap is NOT instructions. Superseded in part by item 116: the judge's churn kernels share one slot ring, so their gap is inter-class transfer (drain + flush), the same mechanism as bulk.
   > - **Next trigger:** process-replicated time measurement on churn (v2 protocol, item 112) plus targeted latency experiments (dependent-load chains, store-forwarding).
   > - **Evidence:** docs/perf/B4_ABLATE_CHURN.md (intro + docs/perf/b4_ablate/asm_notes.md; copy of branch `b4-ablate`@734dd363).

115. **A2 ablation campaign — done; methodological result: between-process spread, process as the unit of replication.** (Filed 2026-10-25, branch `b4-ablate`@734dd363, report copied to main.)
   > **Current state**
   > - **Status:** DONE (measurement); no runtime change. Headline result is the protocol, not a single ablation verdict.
   > - **Current verdict:** no checked single own-free/alloc step explains the churn gap with mimalloc (largest admitted single step ab06 −2.28 % = 0.35 ticks of 15.70; sum of admitted churn64 savings 0.51 of 17.7 ticks — ИЗМЕРЕНО). Methodological result: between-process spread (null copy-vs-itself +0.46 %/−1.83 % at in-process CI ≈ 0.1 %; separate processes up to +17 %) forces process replication: 20 processes × 2000 blocks, median per process, bootstrap over processes. Ad-hoc sefer-vs-mimalloc in the same binary (20×2000): t_mimalloc/t_sefer churn16 0.532, churn64 0.481, pair16 0.809.
   > - **Next trigger:** v2 phase-2 runs on the full kernel set (item 112); candidate fix for inter-class transfer (items 116/117).
   > - **Evidence:** docs/perf/B4_ABLATE_CHURN.md, docs/perf/B4_ABLATE_CHURN_summary.csv, docs/perf/b4_ablate/ (patches, asm_notes.md, v2/), scripts/b4_ablate_*.mjs (branch `b4-ablate`@734dd363).

116. **A3 cross-class transfer — churn in the judge is partly inter-class block migration.** (Filed 2026-10-25, branch `b4-pmu`@32eed166, probe + raw copied to main.)
   > **Current state**
   > - **Status:** DONE `[A]` (measurement); no runtime change.
   > - **Current verdict:** single-class churn L=256: sefer 21–22 ticks/op, mimalloc 39–40 (sefer ≈ 1.9× faster, ИЗМЕРЕНО). Mixed 16/64 over ONE ring, portions of 128: sefer 33–38, mimalloc 18–20 — direction flips, because the churn16/churn64 kernels share the CHURN_SLOTS ring and every migrated block passes magazine → reset → refill → issue in sefer. perf: sefer IPC ≈ 4.7 single-class; ~1/3 of sefer time on the mixed run is `try_drain_freelist_batch` + `flush_class_internal` (perf annotate, ОЦЕНКА).
   > - **Next trigger:** judge fix candidate — depot (item 117) or class-partitioned rings; re-measure churn under the v2 protocol.
   > - **Evidence:** docs/perf/B4_A3_CROSS_CLASS.md, docs/perf/b4_pmu/_raw_*.txt, examples/b4_pmu_probe.rs, scripts/b4_pmu_summary.mjs (raw measured on branch `b4-pmu`@32eed166; run scripts live there).

119. **[L] M1 — address-indexed segment map instead of the own_cache hash on free: honest reject for the judge kernels.** (Filed 2026-10-27, `docs/perf/M1_SEGMENT_MAP_ASSESSMENT.md`.)
   > **Current state**
   > - **Status:** NO-GO for G1 (judge kernels), no prototype; revisit only on the trigger below.
   > - **Current verdict (ИЗМЕРЕНО, callgrind exec counts, main after B1):** free checks the heap's last-segment memo first (one compare); own_cache is reached only on a memo miss — 36/1,310,720 at most on judge-like loads (bulk in order up to 16 MiB, random churn 768 × 512 B and 256 × 1024 B), upper bound of M1's saving 0.0004 Ir/free. Control (16 MiB live, random free order): 1,715,333/2,462,144 = 69.7 % misses at 15.1 Ir per miss (10.5 Ir/free). The ADR v2 §2.1 estimate (own_cache 10 Ir per free, −3…−4 Ir) predates the N9 memo.
   > - **Next trigger:** a target workload with more than one segment of live blocks freed out of order, where the J1′ judge shows a free-path gap to mimalloc.
   > - **Evidence:** docs/perf/M1_SEGMENT_MAP_ASSESSMENT.md, docs/perf/M1_SEGMENT_MAP_ASSESSMENT_summary.csv, docs/perf/m1_segment_map/_raw_m1_memo_miss.txt, scripts/m1_memo_miss_report.mjs.

121. **[L] GR-1 — magazine flush without the per-block span/state-byte re-checks: honest reject (NO-GO on time).** (Filed 2026-10-27, `docs/perf/GR1_MAG_FLUSH_GATE.md`.)
   > **Current state**
   > - **Status:** NO-GO by the pre-registration; the re-checks stay in production.
   > - **Current verdict (ИЗМЕРЕНО):** J1′ v2 net of null, 20 processes: bulk64 slower 1.023× (CI +1.72…+2.51 %), bulk16k slower 1.035× (CI +2.58…+4.56 %); faster pair16, churn1024 1.014×, larson 1.014×; 6 kernels equal. Callgrind: growth16 −9.0 % Ir at n = 131072 (27 268 129 → 24 810 596), bulk flush 48.3 → 27.9 Ir per pair (−42 %), total −7.5 %. Fewer instructions, more time on bulk.
   > - **PMU look (ИЗМЕРЕНО 2026-10-28, `docs/perf/G1_IDEAS.md` §5, on top of K1):** bulk16k instructions 0.912×, cycles 0.966×, but `exe_activity.bound_on_stores` 5.156× and `resource_stalls.sb` 4.533× (mixed 256/1024: 2.939× / 2.887×); frontend counters not worse. The variant's flush is store-buffer bound, not a code-layout effect — the trigger below is NOT met.
   > - **Next trigger:** a flush variant that removes STORES per block (not loads), or a judge kernel where flush Ir dominates time.
   > - **Evidence:** docs/perf/GR1_MAG_FLUSH_GATE.md, docs/perf/GR1_MAG_FLUSH_GATE_summary*.csv, docs/perf/gr1_mag_flush/ (pre-registration, patch, raw callgrind, JSONL manifest), scripts/gr1_mag_flush_gate_report.mjs (raw measured on branch `gr1-meas`@23141261).

122. **[L] U32 — `try_carve_batch` issuing its bump run per leaf instead of per block: honest reject (NO-GO on time).** (Filed 2026-10-28, `docs/perf/U32_CARVE_RANGE_GATE.md`.)
   > **Current state**
   > - **Status:** NO-GO by the pre-registration (v1 and v2); the per-block leaf check stays in production.
   > - **Current verdict (ИЗМЕРЕНО):** growth16 process judge, n = 131072: v1 (`div_ceil` per leaf) slower +4.18 % (CI +1.36…+6.82 %, 40 pairs), v2 (stepping count) +0.60 % (CI −0.85…+2.09 %, 120 pairs); nulls −2.80 % [−4.59, 4.51] and −0.28 % [−2.65, 1.64]. Alloc-phase median up ≈4 % in both. Callgrind: v1 −9.13 % Ir (27 268 133 → 24 778 802), v2 −3.53 % (→ 26 304 242); growth16 Sefer/mimalloc 2.23× → 2.15× (v2) by Ir only. Second case after GR-1 (item 121) of fewer instructions without less time.
   > - **Next trigger:** PMU counters (cache misses, page faults) on the growth16 probe show the fresh-heap alloc phase is bound by carve instructions rather than first-touch/metadata misses, or a carve-dominated judge kernel exists where Ir tracks time.
   > - **Evidence:** docs/perf/U32_CARVE_RANGE_GATE.md, docs/perf/U32_CARVE_RANGE_GATE_summary.csv, docs/perf/u32_carve_range/ (pre-registration, both patches, judge JSONL, callgrind logs), scripts/u32_gate_report.mjs (raw measured on branches `u32`@bb8aacab and `u32-meas`@d9189f4d).

123. **[L] B4-25 — remote frees of the refill class straight into magazine/depot, bypassing the bin: not prototyped (ceiling below the judge's resolution).** (Filed 2026-10-28, `docs/perf/B4_25_REMOTE_CEILING.md`.)
   > **Current state**
   > - **Status:** NO-GO by ceiling; no prototype, production unchanged. Trigger check, not a pre-registered merge gate.
   > - **Current verdict (ИЗМЕРЕНО, callgrind, main `75e35ef3` + probe, `b4-25`@`a82ac944`):** the whole remote-reception path (publish, scan, reclaim into the bin) adds at most 0.74 % Ir per thread over its T=1 level (mstress T=4: 132 308 / 17 943 810; mstress T=2 0.73 %, larson 0.55 % / 0.43 %); B4-25 removes only the bin `next` write/read part of it. Sefer/mimalloc Ir ratio does not grow with T (mstress 1.53× → 1.47× → 1.50×, larson 1.26× → 1.21× → 1.15×): the MT gap is the single-thread gap. Path active: `HeapCore::publish_foreign` calls 0 at T=1, 4 999 / 9 790 (mstress T=2/4), 3 126 / 5 457 (larson).
   > - **Next trigger:** a time measurement (process judge or PMU) shows the Sefer/mimalloc gap growing with T on a workload with remote frees, i.e. a cross-core cost callgrind cannot see.
   > - **Evidence:** docs/perf/B4_25_REMOTE_CEILING.md, docs/perf/B4_25_REMOTE_CEILING_summary.csv, docs/perf/b4_25_ceiling/ (raw callgrind log with ORACLE lines, run and oracle scripts), scripts/b4_25_ceiling_report.mjs, examples/b425_mt_probe.rs.
124. **[A] G1 contemplation — on the judge's kernel shapes sefer's time gap to mimalloc is extra instructions on the free and magazine-transfer paths, not cache misses.** (Filed 2026-10-28, `docs/perf/G1_IDEAS.md`.)
   > **Current state**
   > - **Status:** OPEN `[A]` — measurement done, candidates K1–K3 ranked; no runtime change.
   > - **Current verdict (ИЗМЕРЕНО, perf stat + callgrind, probe `examples/b4_pmu_probe.rs` modes `bulk`/`mixed`, main `37780bc7` + probe, `g1-pmu`@`dfb89621`, WSL i7-11800H):** cycles/op sefer/mi track instructions/op — bulk16k 2.006× / 2.452×, bulk64 1.340× / 1.501×, pair16 1.200× / 1.313×, mixed 16/64 1.433× / 1.343×, mixed 256/1024 1.902× / 1.882×; single-class churn16 0.547× / 0.559× (sefer faster). IPC ≈ 4.5 both, stalls a few % of cycles. Per call (pair16): free ≈ 65 Ir vs ≈ 25, alloc ≈ 37 vs ≈ 44. bulk16k: magazine → bin → magazine transfer ≈ 92 Ir per alloc+free pair; drain re-stores the unchanged `ClassLeaves` class code ≈ 15–20 Ir per block.
   > - **Next trigger:** K1 (drain without the redundant class-code re-issue) judged by J1′ v2 against main and against mimalloc; K2 (free class from the state byte) needs an owner decision (wrong-Layout free becomes a free into the true class instead of a silent no-op).
   > - **Evidence:** docs/perf/G1_IDEAS.md, docs/perf/g1_pmu/ (raw perf stat and callgrind logs, run scripts, `G1_PMU_table.md`, `G1_PMU_summary.csv`), scripts/g1_pmu_summary.mjs, examples/b4_pmu_probe.rs.

126. **[L] G1-K2 — free class from the state byte instead of `class_for(layout)`: honest reject (NO-GO by PMU, latency).** (Filed 2026-10-28, `docs/perf/G1_IDEAS.md` §6.)
   > **Current state**
   > - **Status:** NO-GO before the judge; prototype on branch `g1-k2`@`a707eb13`, production unchanged. Design chosen with @oh and the rush reviewer: option (b), non-`hardened` only; `hardened` and the batch free keep the exact Layout check.
   > - **Current verdict (ИЗМЕРЕНО, perf stat, b4_pmu_probe, K2 vs K1, sefer arm, 3 repeats):** instructions −6 … −10 % on every shape, cycles bulk64 0.904×, mixed 256/1024 0.954×, bulk16k 0.969×, but pair16 1.140× (ns/op 1.162×, 3/3 repeats slower) and churn16 1.052×. The state byte just written by alloc becomes the index of the magazine count load: store→load latency on the critical path. The pre-registered "pair16 ≤ +1 %" bar cannot pass.
   > - **Next trigger:** a variant that keeps the Layout class as the (parallel) index and uses the byte only for the reject branch while still cutting `class_for` instructions (e.g. saturating SIZE2CLASS sentinel instead of the bounds-check branch, no redundant `.max(MIN_BLOCK)`), judged by J1′ v2.
   > - **Evidence:** docs/perf/G1_IDEAS.md §6, docs/perf/g1_pmu/k2/ (raw perf stat and callgrind logs, compare table and CSV), scripts/g1_fe_compare.mjs.

128. **[L] G1-K6 — flush without the per-call `recycled_bases` zeroing and the `prev_ptr` stack spill: NO-GO by ceiling (below the layout-noise floor).** (Filed 2026-10-28, `docs/perf/G1_IDEAS.md` §7.)
   > **Current state**
   > - **Status:** NO-GO before the judge; patch `docs/perf/g1_pmu/k6/k6_flush_stores.patch` (over `g1-k5`@`2bc830cc`), production unchanged.
   > - **Current verdict (ИЗМЕРЕНО, perf stat, b4_pmu_probe, sefer arm, 7 interleaved repeats, judge alignment flags):** instructions change only on bulk16k (0.990×), cycles there 0.993×; the control shapes that never call flush (pair16, mixed — instructions 1.000×) move +2.5 … +5.3 % in cycles from code layout alone, more than the whole K6 effect (+8.5 % on pair16 without alignment flags).
   > - **Next trigger:** none for K6. Method note: a probe A/B must carry a control shape that does not execute the changed code; its shift is the noise floor (also the likely cause of the bulk64 null-copy artifact in items 125/127).
   > - **Evidence:** docs/perf/G1_IDEAS.md §7, docs/perf/g1_pmu/k6/ (raw perf stat logs aligned/unaligned, compare tables and CSVs, `fe_pair.sh`, `build_only.sh`, patch).

129. **[A] G1-P0 — the magazine <-> segment transfer sets bulk16k time: "transfer = 0" ceiling is 1.75× (measured, not shipped).** (Filed 2026-10-28, `docs/perf/G1_IDEAS.md` §9.)
   > **Current state**
   > - **Status:** OPEN `[A]` — ceiling measured; shippable form not chosen; production unchanged.
   > - **Current verdict (ИЗМЕРЕНО, J1′ v2 ablation net of null, 20 × 2000, pre-registered `g1_pmu/p0/G1_P0_PREREG.md`):** class-64 depot K = 1024 → bulk16k effect −56.13 [−56.62, −54.74] in the script's 100·ln units (time ratio 0.5705, 1.75× faster), churn64 −5.90, bulk64 −2.76, no kernel slower beyond pair64 +0.07. Main judge vs mimalloc on that tree: bulk16k t_mi/t_sefer 0.8729, larson 1.0293.
   > - **Next trigger:** a shippable form (a new budgeted-depot design or a body-write-free free set) chosen with @oh and the rush reviewer; per-thread retention budget is the owner's decision; then a perf(runtime) gate with RSS measured. The first form, G1-K7 (budgeted depot overflow), ships under an owner exception to its rule 2a (item 130).
   > - **Evidence:** docs/perf/G1_IDEAS.md §9, docs/perf/g1_pmu/p0/ (prereg, patch, manifests, vs-null table and CSV, vs-mimalloc generator output, PMU and callgrind raws).

## Recently resolved (closure trail — do not re-list as open)

- **Item 166 (task #501) — P451 sharded-region recovery cost CLOSED (2026-12-19):** decision `linear_scan_acceptable_for_these_workloads`, threshold `max_extra_ns_per_pair` 50.0 (`source=default`), one CI job on one runner (`ubuntu-24.04`); report `docs/perf/P451_SHARDED_REGION_RECOVERY_COST_RESULTS.md`; full narrative: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § A166.
- **Item 161 (task #475) — large-realloc-copy default decision CLOSED (2026-12-16):** default unchanged, `huge_page_realloc_min_bytes` stays an opt-in user control under the owner rule of 2026-12-16. Full narrative: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § 161.
- **P336 (task #342) — carve-first magazine refill: NO-GO as a knob or a default (2026-12-08).** Item 160 stays OPEN. Report: `docs/perf/P336_CARVE_FIRST_PROTOTYPE.md`; data: `docs/perf/p336x/`.
- **P344 (task #344) — uniform huge-page advice over the whole raw reservation: NO-GO as an acceleration, VMA hypothesis closed negatively (2026-12-08).** Item 160 stays OPEN. Report: `docs/perf/P344_VMA_UNIFORM_ADVICE_NO_GO.md`; data: `docs/perf/p344x/`.
- **P345 (task #345) — exact-invalidating negative discovery cache: measured, not promoted (2026-12-08).** Item 160 stays OPEN. Report: `docs/perf/P345_NEGATIVE_DISCOVERY_CACHE.md`; data: `docs/perf/p345x/`.
- **P350 (task #352) — G1 realloc-move arms measurement task closed (2026-12-08); item 161 remains OPEN for the owner decision and `large`-control question.** Report: `docs/perf/P350_G1_REALLOC_MOVE_ARMS.md`; generated board: `docs/perf/p350/p350_board.md` and `docs/perf/p350/p350_board.csv`.

- **#223/#225 combined measurement (Task #224, 2026-11-29):** both `perf(runtime)` changes were already merged; Task #224 compares base, post-#223 repeats/control, and the designated post-#225 run without attributing the combined delta to one commit. Report: `P224_COMBINED_MEASUREMENT_REPORT.md`; residual cold gap remains open in item 158.

- **J14 — adaptive Large-cache retention: promoted into `production` 2026-11-25 (task #217, owner decision accepting campaign 2's one unreadable Windows A/A cell).** Report: `docs/perf/P217_ADAPTIVE_PROMOTION.md`; campaign record: `docs/perf/J14_ADAPTIVE_LARGE_CACHE_C2.md`. Item 146 stays open for its small-free part.

- **Item 154 — G1-J13b bounded Large THP: CLOSED 2026-11-24 by owner decision, explicitly not GO; campaign not performed.** Supported-Linux Always default for fresh Large requests ≥8 MiB shipped in PR #231 (source `3fd1fb96a711c77509d5a5c534b33221d9fa493f`); full closure narrative and historical record: `docs/perf/OPEN_ITEMS_ARCHIVE.md` § A154.

- 2026-11-17 — CI measurement/sharding work of the P1 landing session closed: PR #258 (`a3194012`, TEST_SELECTION=enforce impact report `docs/perf/TEST_SELECTION_ENFORCE_IMPACT.md`), PR #260 (`19cbc5f8`, long-job measurements `docs/perf/CI_LONG_JOBS.md`), PR #261 (`cd316a3b`, miri target sharding), PR #262 (`dcccdcf3`, shard rebalance) — all merged; follow-ups filed as items 155/156. (Not previously indexed as open items; recorded here as the session closure trail.)

- 2026-11-17 — docs-only P0.2 verdict round: the pilot verdict NO-GO was recorded in `docs/perf/P0_2_TEST_MERGE_PILOT.md` (Measurements filled from committed run dumps + § Verdict (2026-11-17)), plan §P0 Status lines updated, item 157 filed (README stale path pin filed as correctness item 284). Nothing closed.

- **Item 153 — G1-AO1 magazine refill issued in ascending address order: shipped `perf(runtime)` on the owner's rule "merge only a clear win", closed 2026-11-02** (PR #153; v2b wall-clock campaign 3 on `main` `eb95709d`: grow64 Windows 0.750 (0.710–0.793), Linux 0.695 (0.628–0.769), grow1k Windows 0.770 (0.740–0.802), A/A clean, no cell killed; judge gate by the preregistration still reads HOLD for interval width. `bench:table`, three paired sets: sefer-time gm −0.4 % / −0.3 % / −0.0 %, 0 new LOSS cells; one repeatable cost — direct 256 B about +2.6 % of sefer time (five of six pairs above zero), set 1 largest agreed loss +3.4 % vs the +3 % line.) Report `docs/perf/AO1_ASCENDING_ISSUE.md`; the pre-merge card is archived at `docs/perf/OPEN_ITEMS_ARCHIVE.md` § "153 — G1-AO1".
- **Item 136 — WB-3 C1 depot fast lanes (park_simple / reload_simple): reopened by the owner on 2026-11-01 and shipped `perf(runtime)` on top of R123, closed 2026-11-01** (PR #149; paired bench:table GO in both ABBA sets under the magnitude rule, sefer time gm −1.8 % / −2.1 %, 0 losing cells, direct 64 B −13.9 % / −7.8 %; callgrind bulk 16/64 B −4.8 %, mstress T=1 −1.7 %). Report `docs/perf/G1_C1R_DEPOT_FAST_LANE.md`; the 2026-10-29 NO-GO card is archived at `docs/perf/OPEN_ITEMS_ARCHIVE.md` § "136 — WB-3 C1".
- **Item 144 — AS-1 accept-only fast lane for own-thread small frees: GO, shipped `perf(runtime)`, closed 2026-10-30** (design A-S from the @ox consultation; paired bench:table, two pre-registered ABBA sets under the magnitude rule: sefer-time geometric mean −5.8 % and −4.0 %, no agreed loss; warm batch 64 B 1.081 → 0.94 against mimalloc; MT within noise, callgrind −3.4 % / −6.6 % Ir; `docs/perf/AS1_FAST_FREE_LANE_PREREG.md`).
- **Item 130 — G1-K7 budgeted depot overflow above the K5 floor (default 1 MiB per heap): shipped `perf(runtime)` under two owner exceptions, closed 2026-10-29** (PR #128; rule 1 bulk16k K7/K5 1.675 against mimalloc, churn64 1.081, churn1024 1.047; rule 3 RSS no loss; owner exceptions to rule 2a — pair16 +0.62 %, pair64 +0.73 % — and rule 4 — 8 benches, at most +430 Ir; `docs/perf/b4_ablate/G1_K7_PREREG.md` Addenda 6–10). Полное повествование закрытия — `docs/perf/OPEN_ITEMS_ARCHIVE.md` § A130.
- **D1′ (B4-23) — one-class map (PR #94) and chunked sidecar (PR #96): NO-GO, closed 2026-10-29** (owner approved the @oh council plan). F1 failed its pre-registered gate (slope +19k, fixed +43k, Windows wall +5.4 %); the chunked candidate lost installed-global larson (×1.281 at T=4, ×1.191 at T=8) and dense16 (×2.479). C2 is parked as D1″ (item 131). Report `docs/perf/D1_PRIME_VERDICT.md`; evidence tags `archive/b4-oneclass`, `archive/b4-chunks`.
**Full write-ups moved to the archive (R29-6, task #437).** Each entry below
is a one-line pointer; the complete closure text (root cause, verification,
files changed) lives in `docs/perf/OPEN_ITEMS_ARCHIVE.md` §
"Recently resolved — full closure trail", in the same order as below.

- **Item 125 — G1-K1 drain without the redundant ClassLeaves class-code re-issue: GO, shipped `perf(runtime)`, closed 2026-10-29** (PR #125, landing `4bb7948b`, CI run 40797094066 green; net of null bulk16k faster 1.071×, churn256 1.064×, churn1024 1.060×; bulk64 1.018× slower within the pre-registered +2 % tolerance). Полное повествование закрытия — `docs/perf/OPEN_ITEMS_ARCHIVE.md`.
- **Item 127 — G1-K5 magazine depot for classes 240..1024 B (K = 2): GO, shipped `perf(runtime)`, closed 2026-10-29** (PR #126, landing `10635968`, CI run 40831025762 green; net of null churn1024 faster 1.110×, churn256 1.090×, larson 1.080×; bulk64 1.016× slower within the +2 % tolerance). The shared bulk64 null-layout sub-item is taken up by the G1-K7 layout control U (Addendum 6, PR #128). Полное повествование закрытия — `docs/perf/OPEN_ITEMS_ARCHIVE.md`.
- **Item 117 — B1-D magazine depot (Bonwick): GO, shipped `perf(runtime)`, closed 2026-10-26** (PR #100, landing `02b1f144`, CI run 40369754081 green; net of null bulk64 faster 1.778×, churn64 1.481×, no kernel slower). Полное повествование закрытия — `docs/perf/OPEN_ITEMS_ARCHIVE.md` § A117.
- **Item 118 — B1 single-pass flush runs + cold full-magazine free tail: GO, shipped `perf(runtime)`, closed 2026-10-27** (PR #102, landing `18adf602`, CI run 40420170627 green; net of null bulk16k faster 1.091×, pair16 1.040×, 9 of 11 kernels faster, none slower). Полное повествование закрытия — `docs/perf/OPEN_ITEMS_ARCHIVE.md` § A118.
- **Item 120 — B2 one-pass freelist drain: GO, shipped `perf(runtime)`, closed 2026-10-27** (PR #105, landing `7fdf1768`, CI run 40448993969 green; net of null churn1024 faster 1.133×, churn256 1.062×, bulk16k 1.036×, 7 of 11 kernels faster, none slower). Полное повествование закрытия — `docs/perf/OPEN_ITEMS_ARCHIVE.md` § A120.
- **Item 90 — U31 owner-side deferral of the routed discovery scan's sidecar drains: v2 GO, shipped `perf(runtime)`, closed 2026-10-27** (PR #108, landing `6e64d47c`, CI run 40487577871 green; growth16 n=131072 Ir 102.8M → 27.3M, faster 3.771×; time faster 2.932×; no J1′ kernel and no MT cell slower; MT RSS 0.975). Полное повествование закрытия — `docs/perf/OPEN_ITEMS_ARCHIVE.md` § A90.

- **Item 105 — B4-MT X-notown (256-битный notown-фильтр SegmentTable): NO-GO, closed 2026-10-20** (thrash64 w_free +5 Ir > +2; src откачен). Полное повествование закрытия — `docs/perf/OPEN_ITEMS_ARCHIVE.md` § A105.

- **Item 106 — B4-MT X-pin (heap-route-pin-cache): NO-GO, closed 2026-10-20** (второе ревью запретило lazy Box на пути чужого free; решающий замер mt-xp4 показал потолок выгоды 0.16–0.33% Ir/op ≪ порога +2% и достаточность существующего R1 TLS-кэша). История mt-xp3/mt-xp4 сохранена в `docs/perf/B4_MT_PIN_NOTOWN.md` §11; полное повествование закрытия — `docs/perf/OPEN_ITEMS_ARCHIVE.md` § A106.

- **R6-PF-4 / item 92 — Tier-1 `own_cache` parallel key/root arrays.** Closed 2026-10-16, R6-T11: `own_cache` became a (key, root) pair array with a sentinel key (`docs/perf/R6_T11_OWN_CACHE_PAIR_LAYOUT_GATE.md`). Full closure: the `92` entry in `docs/perf/OPEN_ITEMS_ARCHIVE.md`.

- **R6-PF-5 (+R17-OPT-08) / item 93 — per-record segment invariants in owner-drain.** Closed 2026-10-16, NO-GO (R6-T12): the per-scan context with one `sub_live(k)` and a reciprocal raised `Ir` on every drain cell (`growth16_n` +26608 of 19241175, `r19_prf01_publication` +1425 of 3621539); not merged (`docs/perf/R6_T12_OWNER_DRAIN_CONTEXT_GATE.md`). Full closure: the `93` entry in `docs/perf/OPEN_ITEMS_ARCHIVE.md`.

- **R6-PF-3 / item 91 — full Large-sweep on every Large alloc.** Closed 2026-10-16, R6-T10: a bounded 4-slot rotating probe on Large alloc, as `alloc_batch` already did (`docs/perf/R6_T10_LARGE_SWEEP_PROBE_GATE.md`). Full closure: the `91` entry in `docs/perf/OPEN_ITEMS_ARCHIVE.md`.

- **R6-PF-7 / item 95 — runtime `div` on every refill miss.** Closed 2026-10-16, R6-T39: the refill count comes from `FREE_PARK_CAP` (`docs/perf/R6_T10_LARGE_SWEEP_PROBE_GATE.md`). Full closure: the `95` entry in `docs/perf/OPEN_ITEMS_ARCHIVE.md`.

- **R6-PF-10 / item 98 — Large own-free re-resolved its root.** Closed 2026-10-16, R6-T39: the `OwnedBlock` root is passed to `dealloc_at_base`. Full closure: the `98` entry in `docs/perf/OPEN_ITEMS_ARCHIVE.md`.

- **R6-CR-6 (perf aspect) / item 99 — cold trim resets the segment directory.** Closed 2026-10-16, R6-T32: lazy directory materialization/rebuild after cold trim (implementation `d69266b7`, `docs/perf/R6_T31_T32_POOL_DECAY_DIRECTORY_REBUILD_GATE.md`). Full closure: the `99` entry in `docs/perf/OPEN_ITEMS_ARCHIVE.md`.

- **fxx R2 §4.1 / item 72 — `finish_magazine_refill` walked the refilled blocks twice (stamp-dedupe pass + `mark_magazine` pass).** Closed 2026-10-15, R6-T01: `stamp_segment_owner` and `last_stamped_segment` removed — the `owner_state` header word has no production reader — leaving a single `mark_magazine` pass; the iai A/B gate PASSed on the PR (`docs/perf/R6_T01_OWNER_STAMP_REMOVAL_GATE.md`). Full closure: the `72` entry in `docs/perf/OPEN_ITEMS_ARCHIVE.md`.

- **R17-PRF-04 / item 87 — fresh-first registry claim materialised extra heaps under barrier-wave thread churn.** Closed 2026-10-15, GO (deterministic; native deferred) and shipped as `perf(runtime)`: ReuseFirst spills the displaced reuse hint into a FREE-slot bitmap. The official v2 gate (run 38682260617, B `50c90221` over A `3cc870a9`) shows waves at 12962/558283 = 0.0232 of A (L1) and 82133/740979 = 0.1108 (L2), with L2 price +112/789560 per cold window, +112/113072 per recycled window and +192/28870 per release window, all under 1%. Run01 (38652419070) is recorded as INVALID under v1. Report `docs/perf/R20_PRF04_HEAP_REUSE_RUN02_REPORT.md`; native axes deferred to a quiet bare-metal host; see `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `87`.

- **R12-03(b) / O-4 / PRF-01 / item 82 — remote-free discovery summary and trust in a negative directory answer.** Closed 2026-10-14, NO-GO (owner decision "удаляем и флаг и функционал"): the C‴ default-path gate (run 38607822194, B `157d6c66` over A `02806ba7`) passed the benefit cells (multiseg B/A 316378/4023043 = 0.079) but failed the producer price (+33280/4096 = +8.125 and +65536/4096 = +16 Ir per remote free against +6 / +10) and construction (+42 Ir against 0 + T_s 10); C‴ (PR #29) is not merged and the `RemoteFreeDiscovery` flag fallback is not built; with R19 C′ and R20 C'' all three producer-marked summaries are rejected and directory authority remains false; report `docs/perf/R20_PRF01_C3_RUN01_REPORT.md`; see `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `82`.

- **R17-PRF-03 / item 86 — the Large cache drops and re-registers the directory route on every deposit/hit cycle.** Closed 2026-10-12 (variant c; owner decision "do as the arbiter recommended"): candidates B (`217c5339`) and B2 (`82992739`) stay NO-GO and unmerged; the activation measurement (`docs/perf/R20_PRF03_LARGE_HIT_ACTIVATION.md`) found 0 Large requests in the repository benches and 0 changed-payload hits on four typical synthetic Large shapes (80 of 2282 requests only on the deliberately adversarial alternating-alignment shape), so a redesign whose only purpose is to remove the R3 penalty has no demonstrated value; reopen only on real application traces with frequent Large cache hits on a quiet multi-thread host; see `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `86`.

- **R17-PRF-02 / item 85 — own-thread free resolved the segment root twice.** Closed R19 (2026-10-11): `OwnedBlock` {root, block} witness shipped as `perf(runtime)`; deterministic iai on `HeapCore` (base `042e88fb`, two identical repeats per arm): production push 69 -> 52 Ir (-17 of 69, -24.6 %), churn 84 -> 70 Ir per pair (-14 of 84, -16.7 %); wall-clock not measured. The first gate returned NO-GO (symmetric Large band), the gate was re-registered (R19-PRF02-R) and B passed; the Unknown-only C-prime attempt was rejected (+11 Ir/push). Full closure: the `85` entry in `docs/perf/OPEN_ITEMS_ARCHIVE.md`.

- **R17-CQ-01 / R17-CON-02 / R17-SEC-04 — hardened generation table with no runtime reader.** Closed R18-3 (2026-10-09): removed the table, layout bytes, writers, and table-only tests after confirming there was no runtime consumer; no RSS/Ir result is claimed. Full closure: the `R17-CQ-01 / R17-CON-02 / R17-SEC-04` entry in `docs/perf/OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail".

- **oxx R16 H2 (item 84) — magazine overflow-flush and `flush_all_tcache` resolved each slot's root through the segment table instead of the segment-base mask.** Closed 2026-10-08, GO, commit `b707d196` (`perf(runtime)`; harness and report `87f486a2`, `bench`): overflow event -146 Ir (65270/65416), 32-slot overflow -292 Ir (dose-response exact, 2 x 146), `flush_all_tcache` of 16 blocks -260 Ir (53949/54209), every control within T = 12 Ir, deterministic callgrind Ir only (no wall-clock, no RSS); `docs/perf/R16_PERF84_FLUSH_ROOT_MASK_GATE.md`.
- **fxx R12-02 / O-1 — `clear_magazine_on_issue` used a table lookup instead of the segment-base mask.** Closed 2026-10-06, commit `7232598b` (`perf(runtime)`): per-hit 22.5625 -> 12.1875 Ir (361/16 -> 195/16), `small_churn_16b` -1.082% (630/58,201 Ir), deterministic iai only; `docs/perf/R12_02_MAGAZINE_MASK_GATE.md`.
- **fxx R12-05 / O-2 — unbounded Large sweep on `alloc_batch` misses and in `alloc_batch_large` (residual of R11 P3-1).** Closed 2026-10-06, commit `2600b337` (`perf(opt-in)`, `batch-api`): bounded probe + one rescue sweep like the scalar path; 64 active Large routes -> 4 inspections per Small batch miss instead of 64; `realloc` deliberately keeps its full sweep (no measured cost); `docs/perf/R12_05_BATCH_LARGE_BOUNDED_GATE.md`.
- **80** — скан pending-bitmap с первого слова payload (патч S): влит `18d76472` (2026-10-05); см. `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `80`.
- **79** — PG-2/PG-3 off-body учёт свободных блоков: NO-GO, путь (б) (2026-10-05); см. `docs/perf/OPEN_ITEMS_ARCHIVE.md` § `79`.
- **Ph3a — Small issuance as a prepare→commit `IssueTransaction` witness.** Closed 2026-10-02, commits `faf253e9` + `3962933b` (release-only `inline(always)` по iai): карта входов не нашла ни одного фаллибл-шага после мутации; мутанты (a)/(b)/(c) красные по нужным причинам; iai в порогах (hot −0.354% Ir, refill до −2.670% EstCycles); Miri paused ожидаемо красный на прежнем месте (`node.rs:90`), TB-нога и Loom — NOT_RUN, зона Ph3c. См. `docs/reviews/2026-10-02-ph3a-issue-transaction-receipt.md`.
- **#114 — scalar `issue_prepared` (prepared-only scalar Small issue commit): NO-GO, not merged.** Closed 2026-11-24, no code change. The candidate (tag `archive/wip/scalar-issue-prepared`) let `RouteSlots::issue_small` commit through a new `SmallSidecar::issue_prepared` that skips the repeated `prepared()` check and the re-prepare inside `RouteRegistration::issue_small`, keeping the offset/alignment/class checks and the Acquire/Release ordering of `SidecarBitmap::issue`. It is off the shipping hot path: `production` includes `fastbin`, whose magazine refill drains the free list through the batched `try_drain_freelist_batch`/`IssueRun` commit (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:366,402`, `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs:519`); the scalar commit is reached only by the non-fastbin `alloc_small` path and the `find_segment` class cursor (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs:110-275`, `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/class_cursor.rs:165,223`). No path-activated Ir A/B exists for the production profile, none was run, and no number or win is claimed. The doc comment at `alloc_core_small_magazine.rs:91-105` still says the refill drains via `pop_free`; it is stale. Reopen if the production refill moves onto the scalar commit, or if the owner decides to optimise a non-fastbin profile (then measure with a path-activated Ir A/B in that profile).
- **Ph3b — kind-aware входы выдачи/освобождения (единый `BlockKind`).** Closed 2026-10-02, commit `fa88c95f`: единственный красный мутант — (a) (kind не консультируется; под `medium-classes`, паника на `tests/r11_ph3b_kind_aware_entries.rs:1052`); мутанты (b)/(c) нативно зелёные — исход идентичен (гигиена, не контрфактуал); закрытое production-расхождение (физический Large со small-Layout под plain production шёл в magazine-push) покрыто красным (a); iai в порогах, Miri-красный не сдвинулся. См. `docs/reviews/2026-10-02-ph3b-kind-aware-entries-receipt.md`.
- **xs R11 P4-3 — `ShardedRegion` shard binding keyed by thread, not region instance (ex-item 77).** Closed 2026-10-01, commit `0ce2ecd1` (`perf(opt-in)`, `experimental` only): per-thread table keyed by a never-reused region id (8 entries, FIFO); witness counts the claimed shard and removal path, red on the old code.
- **xs R11 P4-2 — `LockFreeRegion` RCU writes clone the whole page table (ex-item 76).** Closed 2026-10-01, commit `1230ee86` (`perf(opt-in)`, `experimental` only): persistent 16-ary trie, page-`Arc` clones per write <=16 at P=16/256/4096 (was P); read cost not measured.
- **xs R11 P4-1 — sorted route arrays make a one-shard wave quadratic (ex-item 75).** Closed 2026-10-01, commit `17ba38ae` (`perf(runtime)`, route directory is on the `alloc-global` path): 64-cell blocks under a block index; moved cells for 1024 same-shard keys 524792 -> 49035 (register) / 523776 -> 17361 (remove); lookup A/B directional up to +5-12% at n>=1024, not a release GO.
- **R9-9 §5 — warm-batch-on-`SeferAlloc`-heap arm (this index's own item 10).** DONE (task R10-7, 2026-07-21, commit `9611a56`) — built the fourth warm-batch arm plus a realistic tcache-aware design; warm-batch beats warm-scalar by 1.3x-3.3x.
- **R22-readonly-review §4.6 — batch API real downstream consumer?** DONE — decision recorded, not measured further (task #376/R23-7, 2026-07-27); no in-tree production caller confirmed, falsifiability clause recorded.
- **R18-7 §3b — add a `mimalloc` comparison arm to `perf-gate.yml`/`perf_gate_iai.rs`.** Implemented by R22-15 (task #366), 2026-07-26; corrected by R23-2 (task #371), 2026-07-27 — direction flips on hot-churn (0.896, SeferAlloc cheaper) once the asymmetric bootstrap proxy is removed.
- **Product fate of `medium-classes` — should it ship, in any form?** Resolved by R22-18 (task #369), 2026-07-26 — decision recorded: (b) a named opt-in workload profile, not ship-in-production, not reject-and-remove.
- **R10-2 §5 #1 — in-place medium-class grow within a segment (OPT-H).** Closed by R22-6 (task #357), 2026-07-26, with a closed-form LCM arithmetic proof (NO-GO on the medium ladder specifically; does not foreclose the sub-16 KiB ladder, see `[L]` item 12).
- **R18-9 §9 — execute the §3 coordinated Large-policy matrix, cell C4.** Resolved by R20-2 (task #347), 2026-07-26 — NULL verdict; reserved-capacity headroom does not reduce the structural promotion-copy cost.
- **R18-7 §6 (docs fix) — correct the stale "pending the Linux Ir gate" wording.** Resolved by R20-1 (task #346), 2026-07-26 — added "(Resolved: ...)" notes in `CHANGELOG.md`/`docs/ALLOC_BENCH.md`.
- **R14-4 §6 item 2 — "re-run `scripts/r10_2_medium_gate.mjs` once R14-5 lands."** Resolved by R18-2 (task #331), 2026-07-26 — re-run confirms structural promotion-copy cost, not the leak R17-4 fixed.
- **R14-4 §6 item 1 — pad-target probe commit-cost discrepancy.** Resolved by R17-4 (task #321, commit `1b761f4`) — fixed a fastbin magazine dealloc-dispatch bug keyed on size instead of segment kind.
- **PERF_PLAN_beat_mimalloc_small_medium — "can we beat mimalloc at cold 16 B?"** Resolved by R18-7 (task #335) — the plan's named eurekas are exhausted; residual gap is honest per-block cost or unverifiable without the cross-allocator `Ir` number.
- **R10-6 — NUMA node-aware bit selection for the segment directory.** Resolved by R11-6 (task #234) — added `class_nonempty_by_node`; re-verified still-resolved by R25-9 (task #403), 2026-07-28, against an independent review's stale re-flag.
- **R29 post-round readonly review — perf-report methodology findings (this index's own former item 28).** Resolved by R30-4 (task #453), 2026-07-30 — all 8 sub-findings (a)-(h) independently re-verified: 5 CONFIRMED (dated corrections appended to the affected reports), 2 PARTIAL (corrected/narrowed framing), 1 REFUTED (R29-16's 21.4× Ir ratio is expected Callgrind behavior for a bulk memset, not an artifact).
- **F4 (`docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md`) — `PerClass` missing `#[repr(C)]`, documented one-cache-line magazine layout not in effect.** Opened and resolved same-round by R32-5 (task #496), 2026-08-02 — added `#[repr(C)]` + field reorder (`count`, `virgin_mask`, `slots`) plus compile-time `offset_of!` pins; `count` moved from offset 128 to offset 0 (`slots` now at offset 8), struct size unchanged (136 B). Isolated magazine hit/push Ir delta measured at exactly 0 in both feature configs (matching the survey's own "expect 0 Ir" prediction) — landed as a documentation/layout-correctness fix (`fix(perf)`), not a measured speedup. See `docs/perf/R32_5_PERCLASS_REPR_C_LAYOUT_FIX_GATE.md`.
- **F12 (`docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md`) — large-cache HIT arm rewrites the whole ~144-byte `SegmentHeader` when only 4 fields genuinely change.** Opened and resolved same-round by R32-7 (task #498), 2026-08-02 — replaced `Node::write_struct` with 4 targeted field writes (`set_magic_at`/`set_large_size_at`/`set_large_align_at`/`set_bump_at`); falsification `debug_assert_eq!` never fired (kept as a permanent pin); UBFIX-6's unregistered-window safety argument independently restated and confirmed to hold for the narrower write shape; `size_of::<SegmentHeader>() == 144` compile-time pin added. Discovered en route that the survey's own claim — `large_alloc_free_cycle` "already exercises exactly this alloc→cache-deposit→alloc-hit cycle" — was WRONG (that bench is a single alloc+free, never a cache hit); built a new bench pair (`large_cache_prefill_only_4mib`/`large_cache_hit_only_4mib`) plus a public-API path-activation oracle (`examples/r32_7_large_cache_hit_activation_oracle.rs`) instead. Measured **−32 Ir/hit (8.5% of the hit arm's own marginal cost)**, all kill-gates flat — small, real, `perf(runtime)` (the large-cache hit arm is reachable through `production`'s always-on `alloc-decommit`). See `docs/perf/R32_7_LARGE_CACHE_HIT_TARGETED_HEADER_WRITE_GATE.md`.
- **F9 (`docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md`) — `maybe_decay_large_cache`'s `Instant::now()` fast-path guard is a cliff that `LowHeadroom`/`Trimmed64MiB` are designed to sit on the wrong side of.** Opened and resolved same-round by R32-8 (task #499), 2026-08-02 — measurement-first per the survey's own posture: built a confound-free A/B (fixed headroom, a new `bench-internals`-gated `FORCE_DECAY_CLOCK_READ` switch isolates the clock-read cost from any headroom-driven hit-rate confound, per CLAUDE.md's R30-6/R31-1 same-regime rule) plus a path-activation oracle (`MAYBE_DECAY_GUARD_PASSED`). **Confirmed the effect reproduces**: ~74-138 ns/call raw clock-read cost (5 independent runs), consistent with task #95's own ~105 ns/call historical anchor. Shipped the survey's own structural fix: a monotonic op-counter (`large_cache_decay_op_count`, `DECAY_CLOCK_CHECK_STRIDE = 64`) throttles clock reads to ~1-in-64 once past headroom, trading decay-tick GRANULARITY (ticks may fire up to ~63 large ops late, never early) for fewer clock reads; `dbg_force_decay_tick` explicitly bypasses the stride so its pre-existing deterministic "each call produces exactly one decay step" contract (depended on by `tests/large_cache_decay.rs` and R29-13's forced-convergence measurement) is unchanged. Measured the fix's own benefit in the exact above-headroom regime `LowHeadroom`/`Trimmed64MiB` target: **61-73% reduction** in `maybe_decay_large_cache`'s elapsed contribution (3 independent runs), guard-passed call count down 128× (byte-identical across all runs) in the specific single-object workload measured (mechanism explained in the report, not assumed generalizable). Updated `LowHeadroom`'s/`Trimmed64MiB`'s doc comments (`src/alloc_core/config/profile.rs`) to disclose the (reduced but nonzero) residual cost alongside their existing RSS-vs-hit-rate tradeoff documentation. Discovered a pre-existing, unrelated flaky test during verification (`xthread_large_free_tiny_size_huge_align_is_reclaimed`, confirmed to reproduce on the commit before this task's changes) — filed as item 14 in `docs/CORRECTNESS_OPEN_ITEMS.md`. See `docs/perf/R32_8_LARGE_CACHE_DECAY_CLOCK_READ_GATE.md`.
- **F2 (`docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md`) — `OWN_CACHE_SIZE = 4` is a 4-entry direct-mapped Tier-1 ownership cache that a Large-heavy workload thrashes by construction; this also answers item 1's own last-open clause below.** Opened and resolved same-round by R32-10 (task #501), 2026-08-02 — built the missing instrument first (a `bench-internals`-gated process-wide Tier-1 hit/miss counter pair, `CONTAINS_BASE_TIER1_HITS`/`_MISSES`, inside `SegmentTable::contains_base`), then a Large-heavy workload to drive it. **Two false starts, both self-caught by the harness's own path-activation oracles before any wrong number was published**: a free+realloc rotation turned out to be structurally incapable of showing ANY `OWN_CACHE_SIZE` effect, for two compounding reasons — (1) a pre-existing redundant SECOND `contains_base` call inside `AllocCore::dealloc`'s Large fallthrough always turns into a guaranteed hit, and (2) every Large free unconditionally calls `unregister`, which evicts the base's OWN cache slot at the end of the very call that warmed it, so a repeatedly-freed base's cache entry can never survive to its next visit regardless of cache size. The CORRECT shape — repeated in-place `realloc` (same size, no free, no unregister) rotating across K concurrently-LIVE Large objects — measured **0.00% Tier-1 hit rate at `OWN_CACHE_SIZE=4` for EVERY tested K (4 through 64), including K=4**, rising to **99.99% at `OWN_CACHE_SIZE=16` for K∈{4,8}** (K≥16 still thrashes at cache=16 — direct-mapped, non-associative, so K==cache-size does not guarantee distinct buckets). Shipped `OWN_CACHE_SIZE` 4→16 plus a new compile-time power-of-two pin. **Latency (ns/op) delta was an HONEST NULL** — both before/after arms sit in the same ~24-29 ns/op noise band despite the dramatic hit-rate delta, consistent with OPEN_ITEMS item 1's own ~4 Ir component-cost pricing (Tier-1 hit ~8.2 Ir vs Tier-2 miss ~12.0 Ir) being small against `realloc`'s whole cost. `perf(runtime)` — `alloc-xthread` (which makes `contains_base` the always-on ownership check) is in `production`. Standing ±10 raw-Ir churn kill gate NOT run (no Linux/Valgrind on this dev host, same constraint task #500 documented) — argued, not measured, to stay flat (the change is a per-heap struct-size constant + `bench-internals`-gated counter increments only). **CORRECTED same-day (2026-08-02, zero-trust review of this task): the "no Linux/Valgrind" excuse was wrong — WSL was available on this machine.** Re-measured: the raw kill gate does NOT stay flat (+227 to +1,578 Ir), but decomposes cleanly into a benign one-time `OWN_CACHE_SIZE` bootstrap cost (36-43 Ir, near-constant regardless of bench shape — same signature as task #496's `PerClass` finding) plus a `bench-internals`-only Tier-1 counter cost (191-1,535 Ir, scales with call count, never ships in real `production`). See `docs/perf/R32_10_OWN_CACHE_TIER1_THRASH_GATE.md` §5.2 for the full three-arm decomposition and its self-asserting derive script.
- **F10 (`docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md`) — `RemoteFreeRing::push` reads the consumer's `head` cache line (cross-core coherence miss) on every cross-thread free, even though PERF-PASS-4 (task #52) already split it onto its own line.** Opened and resolved same-round by R32-11 (task #502), 2026-08-02 — implemented the survey's proposed shadow/cached-head fix (`cached_head: AtomicU32` in the ring's existing 56 B of unused cursor-block padding, offset 72, `CURSOR_BLOCK`/`FOOTPRINT` unchanged), formally verified correctness (a soundness argument proving a stale-low shadow can never cause a missed overflow/lost entry/premature slot reuse, restated in the module doc + this report's §1; a new `RingModelShadow`/`RingModelShadow1` loom model — 3 new tests among 8 total in `tests/loom_remote_ring.rs`, including a `#[should_panic]` counterfactual proving the real implementation's "always re-derive on the slow path" design is load-bearing; a new `tests/remote_ring_shadow_head.rs`, 3 tests) — **caveat added 2026-08-05 (Sol release readonly review, finding F7): "formally verified" here means verified under the Rust memory model plus a bounded-staleness scheduler/time assumption (the shadow refresh's `head`-load-then-`cached_head`-store window must not see ~2^32 real drain advances), not a proof holding under the abstract memory model alone — see `docs/perf/R32_11_REMOTE_RING_SHADOW_HEAD_GATE.md` §11 and `src/alloc_core/segment/remote_free_ring/mod.rs`'s module doc for the full statement** — then built the missing cross-thread producer/consumer wall-clock harness (`examples/r32_11_remote_ring_shadow_head_gate.rs` — none existed in this project before). **Two false starts in the harness itself, both self-caught before a wrong number was published**: (1) an owner-thread-alloc/free-churn drain design showed 91% ring-overflow instead of near-0% (fixed with a new `bench-internals`-gated `SeferAlloc::dbg_drain_current_thread_rings` direct-drain hook); (2) a naive "owner never drains" adversarial design triggered `push_with_overflow_retry`'s stalled-round retry storm instead of measuring `push` itself (8,000 pushes took 5.4 SECONDS; fixed with a slow-bounded-cadence drain instead of zero). **A THIRD false result, this time in the actual before/after measurement**: the first complete comparison showed the fix making things SLOWER (t=-13.3, sign test 20/20, reproduced 3×) — root-caused to the harness's OWN path-activation oracle counters (`DBG_RING_PUSH_SHADOW_FAST`/`_SLOW`, needed to prove regime activation) adding a locked RMW to every push, contaminating the timing; fixed with a two-build-mode harness (oracle-bearing build proves the regime SEPARATELY, a `bench-internals`-free timing-only build — reaching the identical drain via `global::tls_heap::current_for_trim` + `HeapCore::dbg_drain_all_rings` directly — supplies the cited numbers). **Corrected measurement: favorable regime (owner drains promptly) −30% to −36% ns/push, 3/3 independent trials statistically significant, sign test 0/20 (before-faster) every time. Adversarial regime (owner drains rarely) −1% to −38% ns/push, direction consistent across all 5 trials (sign test always favors after), 3/5 trials reach t-test significance — the other 2 were captured under confirmed concurrent host contention (shared dev machine, not a dedicated benchmark box) that inflated variance enough to fail the magnitude-sensitive t-test despite a still-lopsided (28/30) sign test.** `perf(runtime)` — `alloc-xthread` is in `production`'s default feature set. See `docs/perf/R32_11_REMOTE_RING_SHADOW_HEAD_GATE.md` for the full soundness argument, both harness false starts, the measurement-instrument-contamination finding, and the complete multi-trial evidence table.
- **F8 (`docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md`) — every large-cache scan walks a 56-byte-per-slot array-of-structs to read one 8-byte field; the survey splits its fix into a low-risk occupancy bitmask (sub-change (2)) and higher-risk `usable_size`/`seq` sidecars (sub-changes (1)/(3)) and explicitly recommends measuring the bitmask alone first.** Opened and resolved same-round by R32-12 (task #503), 2026-08-02 — **shipped the bitmask ALONE, per the survey's own "may be the whole shippable subset" framing; did NOT build the sidecars.** `AllocCore::large_cache_occupied: u64` replaces `large_cache_find_free_slot`'s linear `.position(|s| s.is_none())` scan with `trailing_ones()`; correctness argument is a complete two-site enumeration (`large_cache_slot_set`/`large_cache_slot_take` are the ONLY two functions in the crate that ever write a slot, verified by grep — every other mutation path funnels through one of these two) plus a falsification-first invariant test (`tests/large_cache_occupancy_bitmask_invariant.rs`, 4 tests, green under both `alloc-decommit` alone and with `large-cache-extended`) that caught two of its OWN false assumptions about admission-loop/budget-default behavior before either was mistaken for a bitmask bug. **Measured separately, same-regime discipline (cache genuinely near-full, 7/8 base slots permanently occupied, worst-case scan position):** native wall-clock A/B at `scan_bound=8` (production's actual base cache size) is a **confirmed noise-band NULL** (t=0.492 vs crit=2.101, 20-pair paired A/B/B/A) — exactly the survey's own honest prediction that an 8-element scan is already cheap enough to sit below a process-level timer's noise floor; same-vs-same control confirms harness sanity (t=-0.394). The Ir axis (much lower noise floor, via WSL/Valgrind, a new dedicated `large_cache_free_slot_search_{prefill,cycle}_only` iai-callgrind bench pair using R23-3's shared-prefix-subtraction pattern) shows the REAL, small, correctly-signed win the wall-clock probe couldn't resolve: **−5.0 Ir per admission** (−40 Ir over 8 rounds, prefill arm byte-identical before/after confirming the shared-prefix isolation). Standing ±10 raw-Ir churn kill gate stays flat (+1 to −6 Ir across the 5 small-object benches, well within bound). **Sidecars (1)/(3) deliberately NOT built**: the measured win at production's actual N=8 is real but small (Ir-only, invisible in wall-clock), while the sidecars would introduce a genuine REPLICATED-field hazard (`usable_size`/`seq` duplicated between `CachedLarge` and new parallel arrays) needing the SAME lockstep-maintenance discipline the survey names as the exact failure mode that killed X5 (`[L]` item 20 above: "at n=3 the maintenance RMW on every transition is a net cost") — not justified by a win this small at this scan width, and no current production workload regime drives N large enough to plausibly change that calculus. `perf(runtime)` — `alloc-decommit` is in `production`'s default feature set. See `docs/perf/R32_12_LARGE_CACHE_OCCUPANCY_BITMASK_GATE.md` for the full correctness enumeration, both false-start test fixes, and the complete Ir/wall-clock evidence tables.
- **F5 (`docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md`) — the 16 KiB `SIZE2CLASS` LUT is not the cache problem item 19 (X6)'s original revisit trigger implied; re-assessment only, no code change.** Opened and resolved same-round by task #505, 2026-08-03 — docs-only re-assessment of item 19 (X6) above: confirmed REJECT still holds ("confirmed dead, and deader"), and narrowed item 19's own revisit trigger from "a real-application cache profile showing SIZE2CLASS lines contending" to "a real application whose size distribution is dominated by scattered ≥16 KiB small-class sizes" — see item 19's own current-state card for the full density argument (the LUT's index is dense from zero, so its hot region is exactly as small-size-dominated as the workload). No `src/`/`benches/`/`examples/`/`tests/` change; `docs(perf)`.
- **R-V20-849 — Unix exact-reserve hit rate (aligned-vmem) — this index's own former item 46.** Resolved by `aligned-vmem` round 2 task #944 (P-1), 2026-08-14 — the item's own "next trigger" ("re-evaluate whether the fast path should be kept, disabled, or gated on a 32-bit target check") is exactly what shipped: `try_reserve_aligned_exact` is now `#[cfg(target_pointer_width = "32")]`-only, removed entirely on 64-bit. The item's own S12 sub-note (an unmeasured `mmap` hint-retry mechanism for the fast path's miss cost on Linux/macOS) is a SEPARATE, still-open idea, independently re-flagged (without knowledge of this item, per that review's isolation rules) as finding P-2 in `docs/reviews/2026-08-14-aligned-vmem-pre-release-review-round2.md` — see `CHANGELOG.md`'s round-2 entry, "deliberately deferred" paragraph, for P-2's current disposition (still needs a fresh measurement, not implemented). Full text (including the S12/T10 sub-notes) archived at `docs/perf/OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail".
- **F13 (`docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md`) — three areas checked and found thin/already-minimal/out-of-scope (over-alignment classification, TLS/registry binding, NUMA); negative result recorded so a future round does not re-derive it.** Opened and resolved same-round by task #505, 2026-08-03 — recorded as new item 39 `[L]` above with all three sub-verdicts and the reasoning needed to avoid re-deriving them; the one loose end (a Windows-MSVC `cargo asm` check of `LOCAL.try_with`'s lowering) flagged as a cheap optional future check, not a backlog task. No `src/`/`benches/`/`examples/`/`tests/` change; `docs(perf)`.
- **Task #1088/L11 precedent — inverted R30-12 prefixes on `a828ebc` (bare `fix:`) vs `b98edb0` (`fix(perf)`) — this index's own former item 57.** Closed 2026-08-18 (OH3 wave, readonly-review finding L5) — record-only by design: history is non-retroactive under R30-12, neither commit is amended, and the recorded card WAS the whole remediation (`Next trigger: none mechanical`), yet its `[L]` header kept presenting it as an open item at every round-start read — the exact structural defect CLAUDE.md's R34-24 rule names. Status updated to CLOSED, full precedent text (including the "why the lint cannot catch this class" reasoning — still the instrument to consult before writing any perf-family commit subject) archived at `docs/perf/OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail".

**Round-32 independent review (`docs/reviews/2026-08-03-round32-readonly-review.md`) — perf-scope findings F4/F5/F6/F8/F9/F10/F11, all closed by Round 33 (tasks #510–#517). Filed 2026-08-04 (R34-2/task #521) — Round 33 never touched this index (Round-33 review finding G5 [P2]), so these closures were recorded nowhere durable until now.**

- **F4 [P2] — R32-10 ships a `production` default change (`OWN_CACHE_SIZE` 4→16) on the weakest latency evidence in the round (null asserted, not demonstrated; no dispersion statistic, no same-vs-same control).** Closed by R33-5 (task #510, commits `81d24f9` + `b3b18bb`) — re-ran the latency axis through 20-pair A/B/B/A at all 7 K values with same-vs-same controls: max `|t|` = 1.729 vs crit = 2.101, no K significant, no sign test more lopsided than 13/7, all 14 same-vs-same controls non-significant. Honest null confirmed (the K=4 direction even reversed relative to §4.1's original single-run +8.8%, proving that was noise). See `docs/perf/R32_10_LATENCY_NULL_PAIRED_AB_GATE.md` + its summary CSV + derive script.
- **F5 [P3] — R32-10 §5.2's `isolate` arm provenance cross-reference points at §8's note about a DIFFERENT arm (the `OWN_CACHE_SIZE=4` "before" scratch edit, not the counter-disable scratch edit).** Closed by R33-9 (task #514, commit `454149e`) — appended a dedicated R29-6 exemption note for the isolate arm's unrecoverable scratch edit into §8, so the §5.2 cross-reference now lands on a note about the correct arm.
- **F6 [P3] — derive scripts are not idempotent against their own committed artifacts (`landing_commit = 'UNFILLED_PLACEHOLDER_40_HEX'`, filled by hand in a follow-up commit, so re-running the checked script destroys the column).** Closed by R33-8 (task #513, commit `b537770`) — derive scripts now take the landing SHA as `argv[2]` or fall back to `git rev-parse HEAD`; all 15 round-trippable (Round-33 review §5 re-verified 19/19 scripts CLEAN against committed raw data). The smaller residual — `git rev-parse HEAD` silently emits the PARENT for a new report generated inside its own landing commit — is filed as item 41 below.
- **F8 [P3] — two Round-32 reports break the same-base-name summary-CSV rule (`R495_STAMP_REMOVAL_GATE_summary.csv` and `R496_PERCLASS_REPR_C_LAYOUT_FIX_GATE_summary.csv` named by task-number, not report basename).** Closed by R33-11 (task #516, commits `998d373` + `f51ec37`) — renamed both to match their report's own basename; added `verify-gate-report.mjs` check (h) to catch the class going forward. (A third pre-existing instance — `R30_7_…_AB_summary.csv` missing the `_GATE` suffix — was surfaced by check (h) but left unfixed; filed as item 40 below.)
- **F9 [P2] — R32-8's decay-clock-throttle measures the BENEFIT (ns/call saved in a high-throughput regime) but argues the COST (retention in a low-throughput regime) qualitatively, violating CLAUDE.md's same-regime cost/benefit rule.** Closed by R33-6 (task #511, commits `5bd7c04` + `8a04452`) — built a subprocess-per-arm retention-cost harness with hard-asserted config evidence + path-activation oracle; measured the retention cost is bounded at ≤1 segment per missed interval in the low-throughput regime. See `docs/perf/R33_6_DECAY_THROTTLE_RETENTION_COST_summary.csv`.
- **F10 [P3] — R32-3 is the round's only `perf(runtime)` shipping change with no gate report, no CSV, no raw log (verdict-resting numbers existed only in the commit message).** Closed by R33-12 (task #517, commit `96ae245`) — backfilled `docs/perf/R32_3_REALLOC_REDUNDANT_CONTAINS_BASE_GATE.md` + `_summary.csv` + two `_raw_*.log` files + checked derive script; reproduces the original commit message's numbers exactly (−120 Ir `realloc_grow`, four kill-gates byte-exact at 0 delta). NOTE: the CSV's `doc_commit` column was initially the PARENT of the landing commit (R33-8's `git rev-parse HEAD` fallback, see item 41); corrected to `96ae245` in R34-2.
- **F11 [P2] — Round 32 has no `### Round 32` heading in CHANGELOG.md; a bolded "Runtime improvements this round: 0" sits directly above eight runtime improvements.** Closed (PARTIALLY) by R33-7 (task #512, commit `182b222`) — split Round 32's runtime improvements into their own `#### Runtime improvements` subsection with an accurate "Runtime improvements this round: 7" line. RESIDUAL (Round-33 review G6 [P3]): Round 31's section still carries the same collision shape ("Runtime improvements this round: 0" two lines above a heading listing R31-10's promoted runtime improvement), and Rounds 31/32 are out of section order (`grep -n "^### Round"` gives 33, 31, 32, 30…). The residual is filed in `docs/CORRECTNESS_OPEN_ITEMS.md` (reporting-honesty/process scope).
- **Item 32 — the "wrong allocator layer" defect class: a gate report must name the exact entry point under test and why that layer is decision-relevant (P1-3, `docs/reviews/2026-07-31-r31-full-review.md` §7).** CLOSED — codified as a standing CLAUDE.md rule (see "Active rules"), not a pending remeasurement; moved here by task #1143 (2026-08-19) per R34-24 — the card's own Status already read "CLOSED this round" with "Next trigger: none" but had been left sitting in the `[D]` tier (a tier defined as "implement only if trigger/victim materializes", which does not describe a rule-codification with no further action) with no "Recently resolved" pointer, the exact stale-tier-placement defect the R34-24 rule targets. Third instance of one meta-pattern: R25-5 measured the wrong CONFIG (→ R26-4 rule); R29-16 measured the wrong CODE PATH (→ R30-8 rule); R30-3 measured the wrong LAYER (→ this rule) — R30-3 (task #452) satisfied every rule that existed at the time, including R30-8's own path-activation oracle, and still shipped a wrong NO-GO verdict because it measured `AllocCore::alloc_zeroed` (bypassing the magazine) instead of `HeapCore::alloc_zeroed` (the chain `SeferAlloc`'s `#[global_allocator]` actually uses, retaining virginity across a magazine refill via `PerClass::virgin_mask`). Caught and reopened in R31-0 (task #471, commit `dece4a7`; see this file's item 25). See `docs/perf/R31_0_VIRGIN_ZERO_SKIP_PRODUCTION_LAYER_GATE.md`.
- **Item 56 — the unexplained ~10-13% Ir regression (range `42d8d223..42d42061`).** CLOSED (RESOLVED 2026-09-01, task #1091) — attributed by dual bisect to `5df56d3` (repr(C) PerClass, one-time +759 Ir/`HeapCore`, zero per-op cost, 15.49 Ir/PerClass) + `5289c66` (OWN_CACHE_SIZE 16, whose +3/`contains_base`-call residual is the gate's own `bench-internals`-gated Tier-1 hit/miss counters — a measurement artifact compiled out of plain production); counterfactuals A/A' confirm nothing else in the 153-commit range contributed beyond jitter; verdict (b) accepted-cost + (c) measurement-artifact, no production fix. See `docs/perf/R56_ITEM56_IR_REGRESSION_ATTRIBUTION.md` (+ its asserted summary CSV and derive script).
- **Item 63 — `tagged-index-stack` `pop_index` CAS-success Relaxed candidate.** RESOLVED (2026-09-06, source HEAD `b6b33c5665567dd21106efa749f9d5a5303db57c`, tree `13b2b5f4848e05b020ef27ec51d29a3f589c474f`, digest `0f16a1bf7f48da2d6dedb6e879532c74ddb036e4a5a7808cc875ad46c4528a4d`, artifact commit `e4ad8523f310b488c1f91b23a8129e577b28ea66`; earlier implementation commits `c00087f`, `393f81e`, `b01580f`, `133d842` remain historical/intermediate) — `pop_success_relaxed` is byte-identical to `base` for all four functions on x86 and AArch64 default/`+lse`; NULL, with production `Acquire` retained for proof clarity and no current codegen cost. Full closure: `docs/perf/OPEN_ITEMS_ARCHIVE.md` “Recently resolved — full closure trail”.

### Cross-reference — `docs/perf/SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md`, all 14 findings (added task #505, 2026-08-03)

The survey's own summary/prioritized punch list (its own §"Summary / prioritized
punch list") ranked 14 entries (F1-F13 plus sub-finding F1b). All 14 now have a
permanent home in this index or in `docs/CHANGELOG.md`; this table is the
single place a reader can confirm that without re-reading the ~1,490-line
survey doc. Every commit SHA below is the full 40-character form, verified
against `git log --format=%H` (never `--oneline`'s abbreviated form), not
transcribed from memory or from a prior task's prose.

| Finding | One-line description | Disposition | Task # | Commit SHA (full) |
|---|---|---|---|---|
| F1 | Two per-segment bitmaps (alloc/magazine) laid out 32 KiB apart — pure-locality interleave | Superseded by F1b's strictly stronger form (never separately attempted); F1b's own "next trigger" leaves F1's pure-locality variant open, still blocked on the ≥64-segment macro-bench (item 34) | — (superseded, not actioned) | — | — |
| F1b | Single 2-bit-per-granule `DualBitmap` merging `AllocBitmap`+`MagazineBitmap` | Rejected-with-evidence — implemented, correctness-verified, then measured: every bitmap-touching bench regressed 20-25x past the ±10 Ir kill gate (per-call packing-arithmetic tax on single-plane call sites outweighs the two-call-site saving) | #497 | `2dfeaa30944fb73dedd2365bb90c41ff4c198c5d` |
| F2 | `OWN_CACHE_SIZE = 4` direct-mapped Tier-1 ownership cache thrashes under a Large-heavy workload | Shipped — raised 4→16 + built the Tier-1 hit/miss counter; hit-rate win confirmed (0.00%→99.99% at K∈{4,8}), latency delta an honest null (noise-band) | #501 | `5289c661877462f3caf6c4e136ad3c163f6fe15b` |
| F3 | `Ir` is structurally blind to cache/coherence effects; 6+ items blocked on one missing ≥64-segment macro-bench | Shipped (infrastructure) — built `benches/macro_multiseg_steady_state.rs` + `examples/r32_9_macro_multiseg_steady_state_ab_gate.rs`, 80-segment floor, oracle-verified; item 34 updated in place (macro-bench now exists; X5/T10/R1/R15-1 not yet re-judged under it) | #500 | `2ea920b98fbf5f75b9a92d74ed32fd8e96d04c65` |
| F4 | `PerClass` missing `#[repr(C)]` — documented one-cache-line magazine layout not actually in effect | Shipped — `#[repr(C)]` + field reorder, `count` moved offset 128→0, struct size unchanged (136 B); Ir delta measured at exactly 0 (matches survey's own prediction); `fix(perf)` (layout-correctness, not a measured speedup) | #496 | `5df56d376735933b3fb6c0097f5984771afab276` |
| F5 | 16 KiB `SIZE2CLASS` LUT is not the cache problem item 19 (X6)'s trigger implied | Docs-only re-assessment — REJECT re-confirmed; item 19's revisit trigger narrowed | #505 | `02f874b40ed2bad12260ea0fa1f559bf57ee4a72` |
| F6 | `realloc` move leg + `try_promote_to_large` re-derive `base` and re-run `contains_base` already proven earlier in the same call | Shipped — both call sites use `dealloc_own_thread_with_base`/`dealloc_own_thread` directly; correctness argument (live-segment enumeration) stated explicitly; judged by the pre-existing `realloc_grow` iai bench | #494 | `5d72bc633193938181e2d06f8c584617ebaecf42` |
| F7 | `alloc_zeroed`'s magazine-hit arm pays a `stamp_segment_owner` plain `alloc`'s hit arm deliberately omits — also an R31-0 A/B confound | Shipped — stamp removed after enumerating all magazine-block producers; R31-0's ON/OFF asymmetry corrected in place (item 25 above, "Confound resolved" note) | #495 | `cd5c634a29aba2e57a1a91ab84a9db42dbbbf023` |
| F8 | Large-cache scans walk a 56 B/slot array-of-structs to read one 8-byte field | Shipped, partial — occupancy-bitmask sub-change (2) only (survey's own recommended "shippable subset"); sidecars (1)/(3) deliberately NOT built (replicated-field hazard, X5's failure mode); −5.0 Ir/admission measured, wall-clock a confirmed noise-band null | #503 | `e88390bc88c863c8861d8bdda26fb49269cf9a89` |
| F9 | `maybe_decay_large_cache`'s `Instant::now()` guard is a cliff `LowHeadroom`/`Trimmed64MiB` are designed to sit on the wrong side of | Shipped — confirmed ~74-138 ns/call clock-read cost; shipped a stride-throttle (`DECAY_CLOCK_CHECK_STRIDE = 64`) trading decay-tick granularity for fewer clock reads; 61-73% reduction measured in the exact above-headroom regime; profile doc comments updated | #499 | `74345b8b3323f071b8bc45d38035163c3ac0ffef` |
| F10 | `RemoteFreeRing::push` reads the consumer-dirtied `head` line on every cross-thread free (one step short of PERF-PASS-4's own cache-line split) | Shipped — shadow/cached-head added in existing padding; formally verified subject to a bounded-staleness scheduler assumption (loom model + counterfactual; see §11 of the gate report for the caveat added 2026-08-05); new producer/consumer wall-clock harness built; −30% to −36% ns/push in the favorable regime, direction-consistent in the adversarial regime | #502 | `d38bf73c63fa989eace81e659a3844b98f6656c5` |
| F11 | Windows segment reservation over-reserves 2× VA, no aligned-reservation fast path; Unix fast-path hit rate unmeasured | Rejected-with-evidence (step 3 declined) — Unix/Windows counters shipped; first Windows-native reserve/commit decomposition found the avoidable share 4.3-4.8% (well under materiality), page-fault cost still dominant (~95.4%); `VirtualAlloc2` explicitly declined | #504 | `f6c3a61e1e0ac06916327a1f41162f0bed908c93` |
| F12 | Large-cache HIT path rewrites the whole ~144-byte `SegmentHeader` when only ~5 words changed | Shipped — replaced full `write_struct` with 4 targeted field writes; UBFIX-6's unregistered-window safety argument restated and holds; −32 Ir/hit (8.5% of the hit arm's marginal cost), kill-gates flat | #498 | `eb2463a449ca3497ce2761ee32f95cdc63bac321` |
| F13 | Over-alignment classification, TLS/registry binding, NUMA — three areas checked and found thin/minimal/out-of-scope | Negative result, docs-only — recorded as new item 39 `[L]` above; one optional cheap future check flagged (Windows-MSVC `cargo asm`), not a backlog task | #505 | `02f874b40ed2bad12260ea0fa1f559bf57ee4a72` |

Two rows have no "shipped/rejected" disposition because none applies: **F1**
was never separately attempted (superseded in the survey's own text by F1b
before any task targeted it — task #497 built F1b, not F1); its pure-locality
form remains blocked on the same ≥64-segment macro-bench precondition as item
34. **F3**'s disposition is "shipped (infrastructure)", not "shipped
(runtime)" — it built the missing measurement harness itself, per its own
scope; no mechanism was re-attempted under it in the same task, so item 34
(the four items F3's own text says it should unblock) stays open.
