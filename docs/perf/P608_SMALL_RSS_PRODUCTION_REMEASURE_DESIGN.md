# P608 — Production-default small-RSS remeasure vs mimalloc and System (design)

- **Date:** 2026-12-18
- **Task:** #508 (parent #502; card 164 in `docs/perf/OPEN_ITEMS.md:124-139`)
- **Status:** DESIGN — preregistered before any data. No measurements, no dispatch, no code change, no slot spent, no runtime/default change.
- **Base:** origin/main at the current worktree branch `p701-small-rss-remeasure-design-20261218` (post-PR #566: `compact-segment-prefix` is part of the `production` feature bundle, `Cargo.toml:561`).

---

## 1. Question and why a remeasure is required first

Card 164 tracks the owner's 2026-12-12 dual peak-RSS rule — **violation iff median peak-RSS ratio > 1.10 AND median delta > 64 MiB (both conditions)** — applied to production-default Sefer vs mimalloc (`docs/perf/OPEN_ITEMS.md:127`). The breach was measured in `grow64` / `growmix` / `regrow`, but **every breach measurement predates PR #566** (merged 2026-12-16T04:37Z), which put `compact-segment-prefix` into `production`:

- P595 same-VM A/B (run `49700706612`, one job, one VM, D/C/mi arms): the default arm D — production **without** compact at that pre-#566 tree — breached in all three scenarios (`grow64` +141.9, `growmix` +142.5, `regrow` +72.2 MiB), while arm C — production+compact, the layout that is production **today** — breached nowhere (`grow64` +75.9, `growmix` +64.5, `regrow` +34.3 MiB) (`docs/perf/P595_PRODUCTION_COMPACT_AB_RESULTS.md:155-163`; exact byte medians `docs/perf/OPEN_ITEMS.md:128`).
- P593 standing runs (two independent runs on different hosts): the default run `49698557636` (production, pre-#566) still breaches in `grow64`/`growmix`/`regrow`; the compact run `49698603825` breaches nowhere (`docs/perf/P593_STANDING_COMPACT_RESULTS.md:144-158`).

The card states explicitly: **"NO post-merge, same-VM production-default measurement has been taken"** (`docs/perf/OPEN_ITEMS.md:128`). Arm C is not exactly today's main (different slot commit, and C was an explicit opt-in flag at its tree, not the default feature bundle), and P595/P593 each used a single host. So the parent task #502 ("establish the cause of the excess") is **blocked**: before diagnosing a cause, the effect itself must be re-measured on the CURRENT default. If the current default no longer breaches, there is no effect to explain.

**Question (single, falsifiable):** does the current production-default Sefer build at HEAD main violate the dual rule against mimalloc (and, context, against Rust System) in any G1 scenario on one same-VM paired run?

## 1.5 Prior art

| ID | What it established | Relevance to P608 |
|---|---|---|
| P419 | First breach measurement of feature-off sefer vs mi in grow64/growmix/regrow (run `48762551961`, 12 paired reps): grow64 1303.9180 / 1162.0488 MiB = x1.1221, +141.8692; growmix 1306.9082 / 1162.4121 = x1.1243, +144.4961; regrow 660.9551 / 588.7656 = x1.1226, +72.1895 — all three exceeded both parts of the dual rule; the other four scenarios were BELOW mi (wild 121.0781 vs 422.9434, phase 312.5742 vs 544.9062, large 527.8613 vs 1228.2891, vecgrow 289.2148 vs 302.0234 MiB) (`docs/perf/OPEN_ITEMS.md:129`). | defines the expected breach set; scenario table baseline |
| P504 | Compact prefix measured on/b vs mi: grow64 1.0653 / +75.9, growmix 1.0571 / +66.4, regrow 1.0584 / +34.4 — no breach in any cell (`docs/perf/OPEN_ITEMS.md:132`). | the effect compact removes |
| P593 | Standing default-vs-compact, two runs, different hosts, never pooled: default run breaches grow64/growmix/regrow, compact run breaches nowhere (`docs/perf/OPEN_ITEMS.md:135`; `docs/perf/P593_STANDING_COMPACT_RESULTS.md:144-158`). | slot template; evidence packaging pattern |
| P594 | P504-protocol repeat on a pre-#566 main slot; 320 raw records, eight-job matrix, no host identity in artifacts (`docs/perf/OPEN_ITEMS.md:136`). | warning: the eight-job matrix shape forfeits same-VM pairing — P608 deliberately uses the ONE-job shape instead |
| P595 | Same-VM D/C/mi A/B, 392 records: D breached all three, C breached nowhere (`docs/perf/P595_PRODUCTION_COMPACT_AB_RESULTS.md:155-163`). | closest machinery; D is NOT the current default |
| P583 | Standing protocol with mi AND sys comparators, 392 executions, one host (`docs/perf/OPEN_ITEMS.md:177`). | the sys-arm precedent P608 reuses |

## 2. Pre-registration (fixed before any data)

### 2.1 Arms

| Arm | Definition | Purpose |
|---|---|---|
| `sefer` | `cargo build --release --example g1_wild_judge --features production` at HEAD main — **exactly as is**, no extra features, no feature removals | the measured subject: today's default |
| `mi` | the judge's existing `mi` arm (mimalloc 0.1.52 in `Cargo.lock`) | the rule's comparator |
| `sys` | the judge's existing `sys` arm (Rust System allocator) | context comparator (System-vs-other statements are out of scope of P595, `docs/perf/P595_PRODUCTION_COMPACT_AB_RESULTS.md:24-33`; P593/P583 measured it, `docs/perf/P593_STANDING_COMPACT_RESULTS.md:145`) |

**The optional `production`-minus-compact arm is DROPPED, deliberately.** Rationale: that arm is exactly P595's D arm, already measured on one VM (`docs/perf/P595_PRODUCTION_COMPACT_AB_RESULTS.md:155-163`) and re-measured in P593's default run (`docs/perf/P593_STANDING_COMPACT_RESULTS.md:144-156`); re-running it adds a second build to the slot and re-measures an established quantity for no new decision. If a same-VM bridge back to P595 D is ever needed, the archived P595 package serves; the card's own gap is only about the CURRENT default (`docs/perf/OPEN_ITEMS.md:128`).

### 2.2 Scenarios, sample, pairing

- All **seven** G1 scenarios: `grow64`, `grow1k`, `growmix`, `regrow`, `large`, `wild`, `phase` — the rule must be checkable everywhere, not only where it once breached (P419 measured the other four below `mi`, `docs/perf/OPEN_ITEMS.md:129`).
- **One CI job, one VM**: ABBA blocks per scenario × 7 rounds, seed 1, scale 1, 392 records — the P583/P595 standing protocol shape (`docs/perf/OPEN_ITEMS.md:177`, run `49570536264`: "seven scenarios/one host and run each, 392 executions"). Comparisons are within-run only; hosts are never pooled and cross-host figures are never derived.
- Judge layer: direct `GlobalAlloc` calls via `g1_wild_judge` (`docs/perf/P595_PRODUCTION_COMPACT_AB_RESULTS.md:20-27`) — the same layer as every comparator run above; no `#[global_allocator]` chain is measured and none is claimed.

### 2.3 Memory rule (exact formulas, unchanged)

Per scenario: ratio = median(peak_rss[sefer]) / median(peak_rss[comparator]); delta = median(peak_rss[sefer]) − median(peak_rss[comparator]); **breach iff ratio > 1.10 AND delta > 64 MiB**; bytes compared exactly, MiB display only. This is the same estimator as P595's digest (`docs/perf/p595/p595_results_digest.py:35` — `RATIO_MAX, DELTA_MAX = 1.10, 64 * 1024 * 1024`, medians over all records of the arm in the scenario) and P606's rule (`docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_DESIGN.md:57`).

### 2.3.1 Estimator details and scope notes

- The median is taken over ALL records of the arm in the scenario (P595 digest wording: "Medians over all records of the arm in the scenario (D: 28, C: 14, mi: 14)", `docs/perf/p595/p595_results_digest.py:323`) — not a median of per-round paired ratios (that different estimator is the published P421 1.122, `docs/perf/OPEN_ITEMS.md:129`).
- `grow1k` replaces P419's `vecgrow` because the current seven-scenario judge set (the archived slot's `scenarios=(grow64 grow1k growmix regrow large wild phase)` list) is the standing G1 battery used by P583/P595; `grow1k` was measured at +77.3 MiB / no breach pre-#566 (`docs/perf/P595_PRODUCTION_COMPACT_AB_RESULTS.md:158`).
- `sys` figures are REPORTED but never gate the outcome: the owner rule of 2026-12-12 names mimalloc as the comparator (`docs/perf/OPEN_ITEMS.md:127`); System is context, as in P593 (`docs/perf/P593_STANDING_COMPACT_RESULTS.md:145`).
### 2.4 What is NOT measured

- **Time is secondary**: wall-clock `ns_per_op` is recorded by the judge machinery but no time verdict, no CI bound, and no parity claim is made in this task; card 164 is a memory-rule card.
- Guest-vs-host comparisons are never mixed; no cross-run, cross-host, or cross-slot comparison is made.
- No causal attribution of any kind — if a breach remains, its cause belongs to the separate #502 task (segment structure / sidecar residency), which this design only scopes, not executes.
- No default or feature change; the slot must build `production` **as is at HEAD** — adding or removing any feature flag by hand is a protocol violation (P595's D/C split must not be silently reintroduced).

### 2.5 Outcomes and actions

| Outcome | Observation | Verdict | Next action |
|---|---|---|---|
| **A** | No scenario breaches the dual rule (vs `mi`; `sys` recorded as context only) | card 164's "current default violates" premise is FALSE post-#566 | close-able evidence package (results doc + digest + archive per the P593/P594/P595 packaging pattern); card 164 updated by the parent; #502 cause task has no current effect to chase — stays closed unless a future default change re-introduces it |
| **B** | `grow64`/`growmix`/`regrow` (or any scenario) breaches vs `mi` | current default violates; effect confirmed on today's tree | proceed to #502 causal diagnostics, scoped by this design §3.4 (specific measurements listed there); no code change from this task |
| **C** | Breach in some but not all of the previously breaching scenarios | partial | same as B for the breaching scenarios; the non-breaching ones are recorded as remitted, and #502's scope shrinks to the breaching set only |

Outcome B/C do NOT authorize any default change — the cause task remains measurement/diagnosis, per the card's Next trigger (`docs/perf/OPEN_ITEMS.md:130`).

## 3. What to reuse from the archive tags (minimal delta)

### 3.1 Existing machinery (verified read-only)

- **Slot yaml**: `git show archive/p595-ab-compact-20261216:.github/workflows/g1-leafpool-paired.yml` — a manual `workflow_dispatch` slot (name `p595-standing-default-vs-compact-slot`, `timeout-minutes: 90`) with the provenance step (dirty-checkout guard, forbidden-judge-env guard, `commit.txt`/`tree.txt`/`rustc.txt`/`host.txt`/`lscpu.txt`/`thp.txt`/`libc.txt`/`mimalloc-version.txt` identity capture, per-binary sha256) and the serial ABBA collection with a 392-record journal assertion. The same file at `archive/p593-standing-default-20261216` is the P583 standing-vs-system slot (`p583-standing-vs-system-slot`, `timeout-minutes: 60`) — **this is the closest ancestor for P608**: it builds ONE production binary and runs the arms `sefer` / `mi` / `sys` in ABBA blocks over the seven scenarios.
- **Reducer/digest**: `docs/perf/p593/p593_results_digest.py` (692 lines) already implements P583 reducer semantics — per-round ratio of block means, GM over 7 rounds, t CI df=6, RSS medians, dual rule — plus a synthetic-values/mutated-render selftest (`docs/perf/p593/p593_results_digest.py:460-493`); `docs/perf/p594/p594_results_digest.py` (783 lines) is the P504-protocol variant with the same selftest discipline (`docs/perf/p594/p594_results_digest.py:471-537`); `docs/perf/p595/p595_results_digest.py` (891 lines) adds the derived-parity and citation-audit machinery and a `--selftest` CLI flag (`docs/perf/p595/p595_results_digest.py:867-877`).
- **Packaging pattern**: report + `*_summary.csv` + `results/*.tar.gz` + `results/manifest.sha256.json` per package, every table generated by one digest from the archive only (`docs/perf/OPEN_ITEMS.md:139`).

### 3.2 Minimal delta for the new slot (`docs/perf/p608/p608_slot.yml`, not executed here)

Starting from the P593 standing-default yaml and changing only:

1. Slot name and artifact name → `p608-*`.
2. **Delete nothing else**: the P593 slot already builds exactly one binary — `cargo build --release --example g1_wild_judge --features production` — which at HEAD main now includes `compact-segment-prefix` via `Cargo.toml:561`. **The build line stays byte-identical; no feature flag is added or removed.**
3. Copy the digest `docs/perf/p593/p593_results_digest.py` to `docs/perf/p608/p608_results_digest.py`; change only its embedded slot/run identity constants and expected record counts; keep the dual-rule constants (`RATIO_MAX, DELTA_MAX = 1.10, 64 * 1024 * 1024`) and the selftest untouched.

### 3.3 Post-dispatch oracle — prove the arm really is the current default

- `target/p608/builds.txt` (or equivalent identity file) must record the build features string exactly `production`, and `Cargo.toml:561` at the slot commit (`commit.txt`) must list `compact-segment-prefix` inside the `production` bundle — checked by the digest before any table is rendered.
- **Record-level oracle**: `compact-segment-prefix` changes the payload start to 8192 B (compact-on records carry payload start 8192 B; the pre-#566 default carried 270336 B — `docs/perf/P594_P504_RERUN_RESULTS.md:12`, `docs/perf/OPEN_ITEMS.md:128`). The digest must assert the payload-start field of the sefer records equals the compact value; a payload start of 270336 B means the arm was NOT built as the current default and the run is void.
- Dirty-checkout guard: the slot's own `test -z "$(git status --porcelain)"` must hold (archived P595 yaml, provenance step).
- **Risk (explicit):** the single largest threat to validity is a slot that re-enables or disables a feature by hand, recreating P595's D/C ambiguity. The build line must be reviewed verbatim against `Cargo.toml:561` before dispatch, and the payload-start oracle above is the mechanical backstop.

### 3.4 If outcome B/C — the #502 diagnostic scope this design pre-lists (not executed)

Causal diagnostics would reuse the P595 same-VM two-build machinery to compare segment/sidecar structure arms (per card: "segment structure / sidecar residency", `docs/perf/OPEN_ITEMS.md:130`): (i) `seg_reserved_at_fill` segment-count oracle per the #443 model (used in P504/P594, `docs/perf/OPEN_ITEMS.md:132-136`); (ii) smaps-based sidecar-residency breakdown per the P604 diagnostic machinery; (iii) a compact-off/compact-on same-VM delta run to bound how much of a remaining breach compact already removes (P595 C/D ratio per scenario, `docs/perf/P595_PRODUCTION_COMPACT_AB_RESULTS.md:155-163`, as the reference). This list is hypothesis-scoping only — none of it runs under task #508.

## 4. Implementation checklist (NOT executed in this PR)

1. Create `docs/perf/p608/p608_slot.yml` (copy of the archived P593 standing-default yaml with §3.2 deltas).
2. Create `docs/perf/p608/p608_results_digest.py` (copy of the P593 digest with identity deltas; selftest intact).
3. Owner go → dispatch one manual run; on completion: download the artifact, verify `manifest.sha256.json`, run the digest `--selftest` then `--check`, write `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md` + `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS_summary.csv` per §2.5, then the parent updates card 164 and CHANGELOG in its own step.
4. Ready-to-dispatch = (a) slot yaml reviewed against §3.2/§3.3 (build line byte-identical to `--features production` at HEAD), (b) digest selftest passes on synthetic fixtures covering pass and fail cases of the dual rule, (c) this design's outcome table accepted by the owner.
- **CI-time estimate (hypothesis, not measured):** no archived wall-clock duration for a full standing run was found in the committed reports (`grep` for minutes/duration over the three reports returned nothing); the only anchors are the slot timeouts — `timeout-minutes: 90` (archived P595 yaml) and `timeout-minutes: 60` (archived P593 yaml) — so a single-job budget of ≤ 90 minutes is a planning bound, NOT an observed duration.

## 5. Do not repeat / revisit trigger

- **Do not** re-run P595's D (production, compact-off) arm: measured twice already (P595 run `49700706612`, P593 run `49698557636`); re-measuring it answers no open card.
- **Do not** pool hosts or derive cross-host figures: P593's two runs are on different hosts and never pooled (`docs/perf/OPEN_ITEMS.md:135`); P595 is one VM (`docs/perf/OPEN_ITEMS.md:137`).
- **Do not** present pre-#566 D numbers as current-default numbers (`docs/perf/OPEN_ITEMS.md:128` — explicit prohibition) or cite arm C as "current main".
- **Do not** treat any time ratio from this run as a verdict: card 164 is memory-only; time claims belong to separate, preregistered tasks.
- **Do not** diagnose causes inside this task: if outcome B/C, the cause work is #502 with the §3.4 scope, separately preregistered.
- **Revisit trigger:** a change to the `production` bundle (`Cargo.toml:561`) after this run's slot commit invalidates the measurement as "current default" — remeasure before any closure claim; a second-host replicate is required before any statement stronger than "on the measured VM".

---

## Appendix A — the numbers this design must move (quoted, not recomputed)

From `docs/perf/P595_PRODUCTION_COMPACT_AB_RESULTS.md:155-163` (run `49700706612`, one VM; D = pre-#566 production, C = production+compact; "D median RSS / mi median RSS (bytes)" as printed):

| Scenario | D/mi ratio | D-mi (MiB) | D/mi breach | C/mi ratio | C-mi (MiB) | C/mi breach |
|---|---:|---:|---|---:|---:|---|
| grow64 | 1.1222 | +141.9 | BREACH | 1.0653 | +75.9 | no breach |
| grow1k | 1.0742 | +77.3 | no breach | 1.0091 | +9.5 | no breach |
| growmix | 1.1226 | +142.5 | BREACH | 1.0555 | +64.5 | no breach |
| regrow | 1.1227 | +72.2 | BREACH | 1.0583 | +34.3 | no breach |
| large | 0.4297 | -700.4 | no breach | 0.4281 | -702.4 | no breach |
| wild | 0.2831 | -301.7 | no breach | 0.2739 | -305.5 | no breach |
| phase | 0.5740 | -233.0 | no breach | 0.5415 | -250.7 | no breach |

Exact byte medians for the three breaching D cells: grow64 1367199744 / 1218359296, growmix 1368324096 / 1218879488, regrow 692979712 / 617259008 bytes; the exact recomputed grow64 D/mi median delta is +141.9453125 MiB (+141.9 at one decimal) (`docs/perf/OPEN_ITEMS.md:128`). The P593 standing default run independently reproduces the same breach pattern on a different host (`docs/perf/P593_STANDING_COMPACT_RESULTS.md:144-156`). **Every cell in this appendix is a prior measurement at a pre-#566 tree; none of it is a current-default figure, and none of it is re-derived here.**

---

## Appendix B — evidence-package shape for the results step (per the P593/P594/P595 pattern)

When the run completes (a later task, not this design PR), the package must contain, mirroring `docs/perf/OPEN_ITEMS.md:139`:

- `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md` — GENERATED tables from the digest only, the §2.5 outcome table filled per scenario, and the §3.3 oracle results (build-features string, payload-start value, dirty-checkout status) printed as first-class rows.
- `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS_summary.csv`.
- `docs/perf/p608/results/p608-<run_id>.tar.gz` (< 2 MiB, no binaries, no stderr) + `docs/perf/p608/results/manifest.sha256.json`.
- The digest `docs/perf/p608/p608_results_digest.py` asserting rendered-table arithmetic and rejecting mutated rendered cells, invocable as `python -B -I <digest> --selftest` / `--check` (the P595 digest's `--selftest` CLI precedent, `docs/perf/p595/p595_results_digest.py:867-877`).
- Card-164 and CHANGELOG updates belong to the PARENT step, not to the results PR (same split as task #482).

---

*Every number above is quoted from a committed report, card, or CSV with its file cited; nothing is recomputed here. Items marked "hypothesis, not measured" are planning estimates only. No runtime/default change; no slot spent.*