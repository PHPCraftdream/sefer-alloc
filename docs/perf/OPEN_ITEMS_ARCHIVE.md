# Open items — archived closure narratives

**Purpose.** This file holds the full dated historical narrative bodies for
every item tracked in `docs/perf/OPEN_ITEMS.md` — the round-by-round
"here's what happened, here's the correction" prose that used to sit
inline under each item's current-state card. It was split out by R29-6
(task #437) because `OPEN_ITEMS.md` had grown past 1,000 lines and CLAUDE.md
mandates reading it end-to-end at the start of every round — the interleaved
narrative made that read progressively more expensive without adding any
CURRENT-STATE information (the current-state card already carries the latest
correct headline). **No text was deleted or reworded in this split** — every
paragraph below is byte-identical to what previously lived inline in
`OPEN_ITEMS.md`, only relocated. Item numbers and tier letters are unchanged
in the source file; this archive organizes by the same `<tier-letter><item-
number>` pairing so a reader can jump straight from an `OPEN_ITEMS.md` item
to its full history here.

**How to use this file.** Each `OPEN_ITEMS.md` item's current-state card ends
with a line `Full history: OPEN_ITEMS_ARCHIVE.md § <anchor>` pointing at the
matching `###` heading below. Going the other direction, every section here
opens with a back-link to its item in `OPEN_ITEMS.md`.

**Convention.** This file is purely an archival extension of
`docs/perf/OPEN_ITEMS.md` — it does NOT have its own independent "round
start" reading requirement (CLAUDE.md's "Phased delivery" mandates reading
`OPEN_ITEMS.md` end-to-end; this file is consulted on demand, when a
specific item's full history is needed). When `OPEN_ITEMS.md` gains a new
dated update paragraph for an existing item, append it to that item's
section here (not inline in `OPEN_ITEMS.md`) and leave only the current-state
card's headline updated in the main file, per that file's own "append-only,
don't rewrite" convention.

---

## Table of contents

- [[A] Active / high-value — item 1: `contains_base`'s share of a real free's `Ir` — measured MATERIAL](#a1)
- [[A] Active / high-value — item 154: G1-J13b bounded Large THP measurement system closure](#a154)
- [[A] Active / high-value — item 160: P253 refill scan-skip measured NO-GO (2026-12-02, #275) — the overall Linux G1 gap stays OPEN](#a160)
- [[A] Active / high-value — item 162: Dense Large-block gap — superseded Update lines (moved 2026-12-19)](#a162)
- [[A] Active / high-value — item 164: P419 small-scenario peak-RSS — superseded Update lines (moved 2026-12-19)](#a164)
- [[A] Active / high-value — item 165: P609 realloc x2 warm gap — superseded Update lines (moved 2026-12-22)](#a165)
- [[A] Active / high-value — item 166: P451 sharded-region recovery cost — closure narrative (moved 2026-12-19)](#a166)
- [[A] Active / high-value — item 167: P610 memory-return knobs vs System — superseded Update lines (moved 2026-12-22)](#a167)
- [[A] Active / high-value — item 168: P613 peak-RSS retention share — superseded Update lines (moved 2026-12-22)](#a168)
- [[A] Active / high-value — item 13: R24-11 — `bench_global_alloc_churn_with_teardown`@1024B residual](#a13)
- [[D] Deferred designs — item 2: R17-10 — batched deferred reclaim (sub-design A + B).](#d2)
- [[D] Deferred designs — item 3: R11-7 page-run layer (R12-13 deferred).](#d3)
- [[D] Deferred designs — item 4: R14-7 expandable / chained `SegmentTable`.](#d4)
- [[D] Deferred designs — item 5: R10-4 run-origin oracle (class-align carve).](#d5)
- [[D] Deferred designs — item 6: R22-16 — remap-instead-of-copy for the medium→Large promotion memcpy](#d6)
- [[D] Deferred designs — item 14: R25-8 — run-encoded free batch (arithmetic free list).](#d14)
- [[D] Deferred designs — item 15: ~~R27-11 — reservation-only overflow tier for the small-segment pool](#d15)
- [[D] Deferred designs — item 25: R9-5 / R11-8 / R13-3 — `virgin-zero-skip` promotion decision is](#d25)
- [[D] Deferred designs — item 26: R12-9 — `small-segment-lazy-commit` (and the `alloc-lazy-commit` alias)](#d26)
- [[L] Low-priority — honest reject — item 7: R14-5 §4 — dedicated timing gate for O(40) vs O(8) Large-cache scan on a](#l7)
- [[L] Low-priority — honest reject — item 8: R14-6 §1.1 — compounding reserved-capacity growth factor (beyond 4×).](#l8)
- [[L] Low-priority — honest reject — item 9: R15-1 §7 — nonempty-summary-word optimisation for `drain_dirty_segments`.](#l9)
- [[L] Low-priority — honest reject — item 10: ~~R9-9 — warm-batch-on-`SeferAlloc`-heap arm.~~ DONE (task R10-7,](#l10)
- [[L] Low-priority — honest reject — item 11: R11-3 — joint threshold×pad-target sweep.](#l11)
- [[L] Low-priority — honest reject — item 12: R22-6 — sub-16 KiB geometric-ladder OPT-H probe (optional, ~1 hour).](#l12)
- [[L] Low-priority — honest reject — item 44: R25-3 — `FLUSH_N` sweep (4/8/12/16) at fixed `TCACHE_CAP`=16.](#l44)
- [[L] Low-priority — honest reject — item 16: R27-11 — reservation-only overflow tier (MOVED here from `[D]` item 15;](#l16)
- [[L] Low-priority — honest reject — item 17: R29-10 — alloc-hit `clear_magazine` block's per-pop cost (R3's](#l17)
- [[L] Low-priority — honest reject — item 18: X4 (2026-07-05) — two recycle experiments (`TCACHE_CAP` 16→32 and a 64-bit](#l18)
- [[L] Low-priority — honest reject — item 19: X6 (2026-07-05) — clz `class_for` vs the 16 KiB `SIZE2CLASS` LUT.](#l19)
- [[L] Low-priority — honest reject — item 20: X5 (2026-07-05) — per-class segment-queue bitmap (cheapest variant).](#l20)
- [[L] Low-priority — honest reject — item 21: G1 (2026-07-10) — magazine double-free oracle fold into `AllocBitmap`.](#l21)
- [[L] Low-priority — honest reject — item 22: T10 (2026-07-12) — per-class "last found segment" hint for `find_segment_with_free` (NO-GO](#l22)
- [[L] Low-priority — honest reject — item 23: R1 (2026-07-13) — per-segment availability hint for `find_segment_with_free` (NO-GO, clean](#l23)
- [[L] Low-priority — honest reject — item 24: R5-R2b (2026-07-14) — the wall-clock churn regression signal is NOT an algorithmic/Ir regr](#l24)
- [[L] Low-priority — honest reject — item 27: R29-13 — large-cache `headroom_bytes` (default 256 MiB/heap) idle-RSS floor measured for](#l27)
- [[L] Low-priority — item 82: fxx R12-03(b) / O-4 — доверие отрицательному ответу директории при маршрутизированной таблице.](#l82)

---

## [A] Active / high-value

### A160

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 160.*

**Measured update, 2026-12-02, task #275 — P253 refill scan-skip lever (ii), separate from the leaf-chunk pool of #238 source A; item 160 stays OPEN.** The lever under measurement added the bounded negative-scan cadence of the materialised directory to the NULL-sidecar arm of `find_segment` (measurement-branch commit `83b7cc2654a2028e845792d8611b6821e3f2a202`, never merged): when the sidecar is NULL and the discovery is routed, armed, non-rescue and non-NUMA, 63 consecutive negative discoveries skip the O(S) linear scan and every 64th runs it (`DIRECTORY_MISS_FULL_SCAN_PERIOD = 64`), re-running `maybe_materialize_directory`; the ingress poll (SC-6) precedes every early `None`. Measured on run `46887387229` of `g1-leafpool-paired.yml` (paired rotated arms base/head/ctl/mi, 12 repetitions, six G1 scenarios, Callgrind cache simulation, scale 1, AMD EPYC 9V74): the paired head/base time ratio (geometric-mean of per-repetition log ratios; Student-t 95% interval, n = 12) contains 1 in ALL six scenarios — grow64 0.997 (0.968-1.027), grow1k 0.987 (0.975-1.000), growmix 0.999 (0.972-1.028), regrow 1.003 (0.977-1.030), wild 1.008 (0.988-1.029), phase 1.005 (0.992-1.018) — and the `ctl/base` noise floor also contains 1 everywhere, which is the observed control result and does not by itself establish the run's detection sensitivity. Callgrind Ir/op falls slightly in the four growth scenarios: grow64 144.96 -> 142.66 (-2.29, -1.58% of base Ir/op 144.96), grow1k 153.60 -> 151.31 (-2.30, -1.49% of base Ir/op 153.60), growmix 276.98 -> 274.96 (-2.02, -0.73% of base Ir/op 276.98), regrow 197.49 -> 194.81 (-2.69, -1.36% of base Ir/op 197.49); wild 166.00 -> 166.00, phase 151.23 -> 151.18. Peak RSS and page faults are unchanged to displayed precision (median of 12; one-count fault differences only). Verdict: NO-GO. **Honest limit:** the artifact carries NO path-activation oracle — there is no per-arm skip counter, and Callgrind totals/function annotations do not prove the skip branch fired; the source code states how the skip is INTENDED to trigger, which is intent, not activation evidence. Any future GO attempt must add a counter oracle (e.g. `directory_miss_streak` observability under `bench-internals`) and assert activation before trusting timings. Provenance note: the measured identity is commit `83b7cc2654` + crates tree `f460d1565f402ed43ad79b6e0e997ed6db36ead7` (machine record), base commit `a44ae3c65927e4bdaaab267f96d02cc12c787a9b`; the base `crates` tree hash `4619f2775e7e84c25781e46fb517b4e0af39f348` was obtained READ-ONLY with `git ls-tree a44ae3c... crates` — the artifact's `base-tree.txt` is a change list, not a tree hash, and never claimed otherwise. Evidence: `docs/perf/P253_REFILL_SCAN_SKIP_NOGO.md` (+ `_summary.csv`, `_raw.jsonl`, `_machine.txt`, `_base_tree.txt`, `_bin.sha256`, `_46887387229_callgrind_stdout.jsonl`, `_46887387229_callgrind_totals_excerpt.txt`) derived by `scripts/p253_refill_scan_skip_report.mjs`.

### A154

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 154, “Recently resolved”.*

**Historical reconciliation (2026-11-11; superseded).** The following former current-state paragraph described #107 as awaiting verification. It is preserved verbatim as history, not current status. The supported-Linux Always default for fresh Large requests ≥8 MiB shipped in PR #231, source `3fd1fb96a711c77509d5a5c534b33221d9fa493f` (merge commit `d84d3986c3b8df059e0e28966a9031614fa2f44c`).

> **Current-state reconciliation (2026-11-11; #107 implementation, verification pending).** HEAD `bad95849` merges PR #226 (VM foundation), #225 (J13b runtime), #227 (landing-history repair), and #228 (closure); this worktree is no longer a stacked/unmerged branch. The static J13 candidate PR #224 did not land in current main. Auto learning is accepted on exact `6c2ba419` (CI `42512485612`), but full judge runtime-row admission remains disabled. No full Auto/budget campaign or GO exists. The separately authorized limited current-range Always/Off study is now measured on `573cb7c2`: run43014496362 completed960children and generated the checked report at `docs/perf/j13_limited_20261111/J13_LIMITED_ALWAYS_OFF.md`; PR #229 published that evidence and the owner accepted the sparse-edge/CACHE costs, approving supported-Linux default Always at requested sizes >=8 MiB in #107. The default implementation is in this package; its Small-path verification and exact landing acceptance remain required. J13 campaign 2's historical RSS NO-GO (five limits exceeded by 2–142 KiB) and owner acceptance exception remain distinct, recorded in immutable `7ae557aa:docs/perf/J13_OWNER_DECISION.md`; those old misses are not an automatic veto for materially-new-problem review of current range Always. The owner-approved limited Always-vs-Off first-PR delivery direction is registered at `docs/perf/J13_LIMITED_STUDY_PREREG.md`, with a separate dated2026-11-11 owner execution amendment, not a replacement for the broader campaign. The remaining product question is disposition of materially new regressions; no new numeric gate is implied. Header status is 144 bytes with Ir cost UNKNOWN (item 264); faults/AnonHugePages are corroboration only, not exact attribution or standalone speed proof.

**Owner closure (2026-11-24): CLOSED — record, not GO.** The owner decided to close the complete J13b measurement system backlog: authentic binary builder, backend adapters, judge runtime-row admission, and full Auto/budget campaign. The campaign was not performed; no new run numbers or performance verdict are asserted. This is not a GO for Auto or for the measurement system. Auto remains opt-in without GO. A future real need (for example, a proposal to make Auto the default) restarts from decomposition against then-current main.

The six incomplete builder draft files are preserved under tag `archive/j13b-paused-20261110`, commit `8295860d` on origin. They passed format checks only and were never accepted. This is not builder provenance or campaign evidence.

**Preserved prior item-154 narrative:**

> 154. **[A] G1-J13b — bounded Large THP: configuration, bounded controls and Auto learning implemented; full judge admission and campaign remain incomplete.** (Filed 2026-11-05, `docs/perf/J13B_BOUNDED_THP_PREREG.md`.)
>
>    > **Current state**
>    > - **Status:** OPEN — merged into main by PRs #226 (VM foundation), #225 (J13b runtime), #227 (landing-history repair), and #228 (closure), HEAD `bad95849`; no longer stacked or unmerged. The limited Always/Off study is measured: run43014496362,960children on `573cb7c2`, A/A readable in10/10cells, checked raw/CSV/report in `docs/perf/j13_limited_20261111/`. No full Auto/budget campaign or GO is claimed. The owner accepted sparse-edge/CACHE costs and approved the #107 supported-Linux Always default; this package implements it, with Small-path verification and exact landing CI still gating delivery.
>    > - **Current:** #47 budget/configuration, #48 controls/sampling and Task49 estimator are implementation-verified on their exact CI receipts, including the runtime learner (`6c2ba419`, CI `42512485612`); this does not measure cost/benefit. Controls are bounded per aligned request cohort, not arbitrary sliding windows or frees. Remote reclaim remains UNKNOWN/invalidated; sampling/group correlation and narrow fresh-Large eligibility remain limitations. The advice budget bounds advised bytes, not process RSS. Current header is statically pinned at 144 bytes; its Ir effect remains UNKNOWN (correctness item 264). J13 campaign 2's historical 2–142 KiB RSS-limit NO-GO was accepted by owner exception in immutable `7ae557aa:docs/perf/J13_OWNER_DECISION.md`; those old misses are not an automatic veto for materially-new-problem review of current range Always.
>    > - **2026-11-08 #48 (this worktree):** control sampling is now source-integrated (fresh-path `Auto` cohort-of-8 selection, owning `MADV_NOHUGEPAGE` premise, owner-free sampling of at most 16 × 2 MiB payload base pages, realloc/cache-reuse invalidation, conservative UNKNOWN consumption of remote owner reclaim; still no learner). Exact-source native CI acceptance is verified: all fifteen binaries executed one passing test each in check-matrix, including all six dedicated activating rows; ghost selftest passed 209 cases / 310 mutants and the ten-commit trailer range had zero red. Nothing ran locally and no performance measurement exists. The fifteen control test binaries pin installed-GlobalAlloc activation, remote-UNKNOWN consumption, moving realloc, OOM-shrink fallback accounting, the fresh premise and fault-injection recovery; six binaries have dedicated matrix rows (premise-recovery, sampler-recovery, concurrent-ordinal, reserved-capacity-invalidation, oom-shrink-invalidation, ticket-log-capture-bounds), backed by 8-field reason-separated telemetry. The concurrent-ordinal binary establishes ticket uniqueness and per-cohort placement from the bounded bench-internals ticket log's ACTUAL `(ordinal, decision)` records (captured multiset == consumed window with pairwise-distinct tickets; every captured decision equals the pure `dbg_thp_control_decision_at` at that ticket; per-cohort census over the actual decisions; closure against telemetry selections == 8; unsupported capture is rejected by the diagnostic hook (`None` unless the raw cursor is within the 128-entry cap and every consumed entry carries the valid bit; the capture-bounds binary discriminates unconditional acceptance, the 2^62 packing threshold, the marker-0 entry, and the over-cap gate through pure production hooks plus a real 129-record window)); the ordinal probe is only a boundary/totality check, and aggregate telemetry alone proves neither. Bounded alignment-slack owner geometry is accepted via a production-bound pure validator (`tests/j13b_control_owner_geometry.rs`), and the VM no-THP test now requires the kernel's smaps VMA-policy record as activation evidence with the mincore granularity oracle scoped to fault granularity.
>    > - **J13 historical decision:** campaign 2 remains preregistered NO-GO by its RSS limits (five exceeded by 2–142 KiB), but owner acceptance of the hint was an explicit exception recorded in immutable `7ae557aa:docs/perf/J13_OWNER_DECISION.md`; this does not establish reuse of those limits as a J13b automatic default veto. Fault counts/AnonHugePages are activation corroboration, not exact attribution or standalone speed evidence.
>    > - **Judge / product follow-up:** runtime report admission remains disabled; component receipts are not full judge acceptance. The limited Always-vs-Off study was separately authorized by the dated prereg amendment and executed as run43014496362. Its checked report and raw evidence are in `docs/perf/j13_limited_20261111/`; the owner subsequently approved #107 default promotion with the disclosed costs accepted, not a full Auto/budget campaign. Historical J13 RSS misses are not an automatic veto for current range Always. Preserve materially new regressions and the owner's explicit acceptance separately; no new numeric gate is implied.
>    > - **2026-11-12 adaptive Auto cadence (implemented, not measured):** explicit `Auto` now thins the fixed 1-in-8 candidates per request group to 1/(8·2^l), l = min(run/4, 5) (floor 1/256), raised by agreeing valid controls (within 1/8 of the estimate in force) and reset to 1-in-8 by the first disagreement; design `docs/perf/J13_AUTO_ADAPTIVE_CADENCE_DESIGN.md`, protocol P29. Still open and paused with the full-judge backlog: settle-based training completion (`run >= 8` instead of 96 valid within 1536 eligible), raw schema `j13b.raw.v5`, relabelling the static reference `f` as a fixed-1/8 control-matched reference, and the registered J13c measurement. Until then the existing judge/training executors pin cadence level 0 (`dbg_thp_cadence_pin`), so they still measure the fixed selector.
>    > - **2026-11-15 final comparative measurements under hard limits (measurement-only, no new owner decision):** the same two questions re-run on a different host under `wnice -p high -c 10` (hard 10% CPU cap, HIGH priority, job-free launch; measured commit `d093edd7`); report `docs/perf/FINAL_COMPARATIVE_BENCH_20261115.md` (CSVs `docs/perf/J13_FINAL_COMPARATIVE_20261115_summary.csv` and `docs/perf/FINAL_COMPARATIVE_BENCH_20261115_summary.csv`, raw `docs/perf/j13_final_20261115/`). WSL2 J13 Always/Off: cold cells from 8 MiB 0.37–0.46, below the threshold no difference, CACHE second life 0.3043 (0.2592–0.3574; Always faster on this host — the direction differs from the accepted study's 1.0231, cause not investigated), edge-128MiB 11.9x slower with Always (earlier 10.04) — inside the owner-accepted cost already disclosed for this cell. Windows `bench:table` self-check PASS 51/51; SeferAlloc behind mimalloc only in churn+teardown 1024B (1.40x slower) and manual_realloc_sim (1.14x). No new regressions requiring an owner decision; the report prose's CACHE claim was corrected (it said "no detectable difference", its CSV row says Always faster) and the Reading paragraph is now derived by the report script from the CSV with interval asserts.
>    > - **Prerequisites:** PR #224 (static J13 hint) remains historical and is not in current main. Preserve the completed study's immutable identity; do not rerun it. #107 default Always is owner-approved and implemented in this package; mandatory verification and actual landing acceptance are not inferred from that approval. Historical RSS misses do not revoke the product direction.
>    > - **Task49 state prerequisite (#60):** accepted on `91c875f3` by exact-source CI `42500341404` after personal source/log review: four native cell tests plus one forced-CAS rejection test, one actual-source Loom test, positive aarch64 executions, and semantic/trailer gates. This receipt covers the standalone cell, not the new runtime integration. See `docs/perf/round-manifests/J13B_LEARNING_CELL_MANIFEST.md`.
>    > - **Task49 runtime learning:** accepted on exact `6c2ba419` by CI `42512485612`; final PR checks 42 SUCCESS / 23 intended SKIPPED. Personal log review confirmed nonzero custom-gradient shrink/zero/recovery/reactivation/group, two-cohort budget, installed/concurrent/cache/remote and FI recovery/exclusion tests; native cell5+forced1, aarch64 cell5+forced1, actual-source Loom1, semantic214/316/0 and thirteen-commit protected range zero red. Valid owner controls alone feed coherent group cells; controls remain active at zero share. Defaults remain Off and cost remains unmeasured. See the runtime-learning manifest.
>    > - **Task54 artifact routing:** accepted on `be5fd14b` by CI `42517707507` SUCCESS, with 33 Node and 13 Rust tests positively executed, semantic selftest 214 cases / 316 mutants / zero failures and protected range 15 commits / zero red; final PR checks 42 SUCCESS / 23 intended SKIPPED. `base/base2/mi` share a historical artifact; `f` requires a separate static-control artifact. Manifest strings alone do not prove source-to-binary provenance or static behavior; runtime admission remains disabled.
>    > - **Task54 static reference (#66):** accepted on `ac8906cb` by CI `42526023632` SUCCESS, with 39 Node tests, 13 Rust workload tests and one activated static native PASS (zero ignored), unchanged production hashes, semantic selftest 214/316/0 and protected range 16/0; final PR checks 42 SUCCESS / 23 intended SKIPPED. Only the disposable copy enables Always controls and bypasses learning. Expected overlay dead-code and existing dependency warnings remain recorded. This is not full runtime-judge acceptance.
>    > - **Task54 owned buffers (#67):** accepted on `e1e98236` by CI `42534627862` SUCCESS, with actual native six System fixtures plus one isolated installed case and strict Miri six SB plus six TB passes (zero ignored). Exact flags/raw logs, 39 Node / 13 legacy Rust / one static native pass, production hashes, semantic selftest 214 cases / 316 mutants / zero failures and protected range 17 commits / zero red were personally checked; final PR checks 42 SUCCESS / 23 intended SKIPPED. This proves the byte owner on System and selected installed behavior, not whole allocator metadata; item 271 remains CONDITIONAL.
>    > - **Task54 OS producer (#68):** accepted on exact `1df76807c0186861f4574f7062186ae6ac4736f6` by CI `42550096032` SUCCESS after personal review: five native parser/witness cases plus one real epoch witness, six strict Miri cases, semantic selftest 214/316/0, linter mutants 10/10, protected range 20/0 and final PR checks 42 SUCCESS / 23 intended SKIPPED. Correctness item 273 is CLOSED; earlier failed attempts remain failures. The approximate OS gauge is not clamped and has no inferred precision tolerance; original signal gaps and numeric performance gates remain unchanged. Own-child clear_refs=5 resets only VmHWM; unavailable fields never become zero. This is not a physical-maximum proof or performance result.
>    > - **Task54 operation core (#69):** accepted on exact `6fe91c04214eca5d439574bc61cd65cfc42227ef`, CI `42559717731` SUCCESS; final PR checks 42 SUCCESS / 23 intended SKIPPED. Personally checked six System/failure fixtures, one release-optimized facade activation case and six actual-source cases under each strict SB/TB model, zero ignored and exact flags checked; retained suites/source hashes and semantic214/316/0, linter10/10, protected21/0 passed. Operation sums/requested traffic/executor wall are not complete child time, mapping/advice bytes or RSS. Full actor/training/accounting/admission integration remains open.
>    > - **Task54 persistent actors (#70):** accepted on exact `eeddec9174a1d6bf26c0bd501293ed0948cdade7`, CI `42564775476` SUCCESS; final PR checks 42 SUCCESS / 23 intended SKIPPED. Personally checked six System actor fixtures, one release-native owner/remote oracle and six actual-source cases under each strict SB/TB model, zero ignored with exact flags checked. Retained suites/source hashes passed; semantic selftest 214 cases / 316 mutants / zero failures, linter mutants 10/10 and protected range 22 commits / zero red. Full training/window/accounting and runtime admission remain open.
>    > - **Task54 single-control intervals (#71):** accepted on exact `36a948879814ffee6c732b80352bc68f5559f2a1`, CI `42570003841` attempt 2 SUCCESS; final PR checks 42 SUCCESS / 23 intended SKIPPED. Personally verified eight pure cases, one actual release-native oracle (zero ignored), source hashes, semantic selftest 214 cases / 316 mutants / zero failures, linter mutants 10/10 and protected range 23 commits / zero red. Attempt 1's only failure was HTTP 504 downloading Kani's bundle before any proof; a targeted rerun executed all 22 retained harnesses successfully, zero failures, without code/gate changes. The earlier failure remains recorded. This does not formally prove the decoder or complete the judge.
>    > - **Task54 owner-return training (#72):** concrete Auto executor authored with unchanged target 96 / cap 1536, alternating persistent actors, counted setup, actual tuple/cache readbacks and raw selected-control records. One-request closure handles arbitrary phase ordinals without padding; the old complete-cohort API remains. Accepted on exact `bd732556ff7ab33fa2a9808adaabfd8bc576558e`, CI `42593929586` SUCCESS (42 SUCCESS / 23 intended SKIPPED): personally reviewed eleven decoder passes, extended native interval one pass, real smaller-request training/FI-cap one pass and strict Miri early-model-rejection one pass, all zero ignored. Retained source hashes, semantic214/316/0, linter10/10, protected24/0 and Kani22/0 passed; retained Kani is not a trainer proof. No registered campaign, runtime admission or exact advice-lifetime claim.
>    > - **Task54 adaptive OS windows (#74):** complete phased/mixed executor authored with independent OS epochs, accepted owner-return training, real owning actor batches, live whole-process RSS/AnonHugePages before retirement, joined terminal probes, actual geometry/configuration and separate operation/executor/full-envelope timing. Accepted on exact `073e03d75e0b35798e60c0057938bf26f69a3abc`, CI `42604504523` SUCCESS (42 SUCCESS / 23 intended SKIPPED): personally reviewed smaller-request release-native sequence 1 PASS and strict model-rejection guard 1 PASS, zero ignored; retained suites/hashes, semantic214/316/0, linter10/10, protected26/0 and Kani22/0 passed. No bucket-attributed co-resident RSS, exact advice-lifetime claim, runtime admission or campaign.
>    > - **Advice lifetime accounting core (#76, prerequisite of #75):** bounded allocation-free integer metadata ledger authored behind VM `bench-internals`; no runtime/native hooks, new unsafe or atomics. Accepted total/current/accounting-peak/released bytes are separate from charge/RSS and exact kernel-time peaks. Duplicate/overlap/geometry/capacity/overflow/unknown outcomes permanently reject snapshots; unknown release retains its entry. Pure core accepted on exact `7c141e5a659b9557a8e45edcf2bef988ad9578d0`, CI `42616787020` SUCCESS (45 SUCCESS / 20 intended SKIPPED): personally reviewed seven release-native and seven strict Miri event-stream fixtures, zero ignored; semantic214/316/0, linter10/10, protected28/0 and retained Kani22/0 passed. Real producer/concurrency closure remains #75, not established by the pure core.
>    > - **Native advice capture (#78):** component accepted on exact `93f990173e37bdaab7334b58f2876ba6649e24c4`, CI `42693008438` attempt 2 SUCCESS; final45SUCCESS/20intendedSKIPPED. Native9children/static/original oracles, VMstream9/replay9, strictMiri10/9/earlyguard1 zeroignored, semantic237/340/0, protected33/0 and retainedKani22/0 personally reviewed. The macOS runner-acquisition cancellation was retried on the same source and all platform steps passed. The actual verification-suffix text/Ir proof is preserved in the derived zero-cost receipt; it is not whole-PR runtime identity or a performance GO. Bounded 65536-slot scalar capture, genuine fresh/advice and original legacy/checked/FI release emitters, thread-affine Large source classification, and conservative canonical replay handle delayed post-munmap callbacks without treating unrelated VM results as Large retirement. Slot storage is 4 MiB plus reported metadata and per-thread scalar context; observer cost is not subtracted. Unknown/missing/ambiguous outcomes never repair evidence; accounting peak is not a simultaneous-kernel-VMA peak. Exact-source native/model/semantic component CI is accepted; #79 window binding and #62/#63 identities/admission remain open. See the judge manifest for exact scope.
>    > - **Per-window accounting (#81):** pure projection accepted on exact `782545ac0edc82ff4baae3476b3f6030c8c3264c`, CI `42706389108` SUCCESS (45SUCCESS/20intendedSKIPPED). All seven release-native and seven strict Miri window bodies passed, zero ignored; semantic237/340/0, protected35/0, retainedKani22/0 and actual verification-suffix text/Ir identity passed. Incoming ownership seeds local peaks; cumulative before/after and canonical raw positions remain distinct. Raw proof and derived summary are in `J13B_TASK81_ZERO_COST_RECEIPT.md`. Actual native window orchestration/reconciliation/cost scopes are accepted in #82 below; full runtime admission remains open.
>    > - **Native advice windows (#82/#79/#75 scope):** accepted on exact `95ee28efa2e3a956428e71348226121d3b98e0b3`, CI `42724018048` SUCCESS (45SUCCESS/20intendedSKIPPED). All four native child cases and extended phased/mixed body passed; strict window7/controller/adaptive model guards passed, zero ignored; semantic237/340/0, protected37/0, retainedKani22/0 and actual verification-suffix identity passed. Raw proof and derived report are in `J13B_TASK82_ZERO_COST_RECEIPT.md`. Captured accepted quantities, incoming cache ownership, local canonical accounting peaks and observer-inclusive window scopes are provided without changing allocator policy; exact kernel maxima, complete child/adapters/identities and row admission are not inferred.
>    > - **Bounded artifact dispatch (#83):** accepted on exact `21c9e51066d0493f69f3688cd9f45ffcebc503c6`, CI `42735977436` SUCCESS (45SUCCESS/20intendedSKIPPED). Seven release and seven strict Miri parser bodies plus seven actual child-refusal cases passed, zero ignored; semantic237/340/0, protected39/0 and retainedKani22/0 passed. Raw suffix proof and derived report are in `J13B_TASK83_ZERO_COST_RECEIPT.md`. This validates shape/routing only: valid labels still refuse payload and cannot claim source/binary/config/mechanism facts. Build/host/executable identity84, execution85 and static/historical/reference capabilities86 remain open.
>    > - **Compiled metadata consistency (#87):** accepted on exact `6c8d0c15e42a186ed49eeb4cf27d5877becf467c`, CI `42746622988` SUCCESS (45SUCCESS/20intendedSKIPPED). Seven release and seven strict Miri bodies plus seven compiled-fixture and retained unsealed refusal cases passed, zero ignored; semantic237/340/0, protected41/0 and retainedKani22/0 passed. Raw proof and derived report are in `J13B_TASK87_ZERO_COST_RECEIPT.md`. This matches compile-time declarations only; actual executable/host facts (#88) and trusted builder provenance (#89) are still required, and valid metadata never enables payload or admission.
>    > - **Native-facts helper and CI composition (#88/#90):** helper components accepted on exact `d5c61f44d6d1fa0e72884cea5ef91397c03c69bb`, CI42762365242 SUCCESS59/4. Seven native and seven strict Miri bodies passed/zero ignored; actual executable/host Node oracle passed. The 954-line workflow/51 composites preserve60 jobs and230 sentinels; both initial failures were fixed and their real guards executed. Generated receipts preserve primary logs/JSON and derived summaries. This is helper-only, not child identity/provenance/payload/admission or campaign evidence.
>    > - **Next trigger:** complete #107 exact-source tests, the owner-specified existing IAI base/candidate verification and actual landing CI. PR #229 evidence and PR #230 infrastructure/encoding recovery are merged and their landing is green; the owner's default decision is already affirmative. Read `docs/perf/j13_limited_20261111/J13_LIMITED_ALWAYS_OFF.md`, including sparse-edge and CACHE costs. Do not repeat the completed960-child study. Full-builder identity, adapters, and admission remain requirements only for the later full J13b campaign, not shipping or the narrow study.
>    > - **Evidence:** `docs/perf/J13B_BOUNDED_THP_PREREG.md`; `docs/perf/round-manifests/J13B_BUDGET_MANIFEST.md`; `docs/perf/J13B_JUDGE_README.md`; `tests/j13b_thp_*.rs`; correctness items 262–267, 272; immutable historical decision `7ae557aa:docs/perf/J13_OWNER_DECISION.md`. Historical J13 measurements are not J13b results.

---


### A1

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 1 (`[A] Active / high-value` tier) — "**`contains_base`'s share of a real free's `Ir` — measured MATERIAL"*


   R22-17 (task #368), 2026-07-26: `HeapCore::dealloc_routing`'s
   own-thread ownership probe (`SegmentTable::contains_base`, a two-tier
   4-entry-cache-then-hash-probe check) accounts for 18.6% of a real free's
   instruction count on a single-hot-segment churn workload (Tier-1 cache-hit
   case — a conservative/lower-bound estimate; a workload spanning more than
   `OWN_CACHE_SIZE` (4) concurrently-hot segments would show a LARGER share).
   Clears the "double-digit percentage" bar for a future design task. A
   header-first alternative (mirroring mimalloc's pointer-mask + one
   header-field read) is sketched but explicitly NOT implemented: it inverts
   `contains_base`'s current liveness-before-dereference ordering guarantee,
   and no way was found in this task's scope to make a bare header read safe
   against a foreign/use-after-decommit pointer without some other
   liveness proof that itself costs something — an open question for
   whoever designs this next, not an assumed-solved prerequisite. Evidence:
   `R22_17_CONTAINS_BASE_FREE_HOT_PATH_GATE.md` (full report, §4 for the
   design sketch + the soundness caveat).
   **2026-07-27 update (superseded by the 2026-07-27 DONE update directly
   below — kept for the historical trail, not the current number):** an
   independent read-only review
   (`docs/reviews/2026-07-26-r22-readonly-review.md` P1) found the "18.6%"
   figure is NOT an isolated `contains_base` measurement — the probe arm
   (`benches/perf_gate_iai.rs:232-239`) calls `dbg_segment_base_of_ptr` +
   `dbg_contains_base` as two separate non-inlined function calls plus
   `black_box`, so the reported share is really
   `(segment_base_of_ptr + contains_base + call-boundary overhead)`, an
   upper envelope, not a precise isolated cost; the "conservative lower
   bound" framing above is unproven either direction. Queued for
   correction: task #370 (R23-1) will add a `segment_base_of_ptr`-only
   arm to isolate the true `contains_base`-only share before this item's
   number is cited further.
   **2026-07-27 update — DONE (task #370, R23-1):** added
   `dealloc_segment_base_of_ptr_probe_only_16b`, an isolated arm calling ONLY
   `dbg_segment_base_of_ptr` (never `dbg_contains_base`), following the same
   shared-prefix-subtraction pattern as the existing three arms. Measured
   `npm run iai` (two independent runs, byte-identical Ir): raw Ir 7,581 →
   loop-only 578 (7,581 − 7,003 prefix) → 9.03 Ir/call. Decomposition:
   `contains_base_only_ir = composite_probe_loop_ir (1,101) −
   base_only_loop_ir (578) = 523`, i.e. **`contains_base`'s isolated share of
   a real free's `Ir` is 523 / 5,920 = 8.8%** (not 18.6% — the original
   figure was the sum of this 8.8% plus `segment_base_of_ptr`'s own 9.8%
   (578/5,920) plus zero separately-isolable residual, since 578 + 523 =
   1,101 exactly). **Cite 8.8% going forward, not 18.6%.** 8.8% still clears
   a MATERIAL (non-negligible) bar, so §4's header-first design-sketch
   discussion in the report remains valid — it was never contingent on the
   exact percentage. The "conservative lower bound" claim from the original
   report is retracted as unproven in either direction (per the review);
   whether Tier-2-hash-probe-heavy workloads would show MORE than 8.8% is an
   open question, not a proven floor. Full arithmetic, raw logs, and updated
   summary CSV: `R22_17_CONTAINS_BASE_FREE_HOT_PATH_GATE.md` §7 (the
   correction section) + `R22_17_CONTAINS_BASE_FREE_HOT_PATH_GATE_summary.csv`
   (R23-1 rows) + `docs/perf/_raw_r23_1_contains_base_isolation_full.log` /
   `_raw_r23_1_contains_base_isolation_rerun1.log`. Original 18.6% figure and
   its history preserved verbatim in the report per this file's own
   "do not delete, only correct the interpretation" convention.
   **2026-07-27 update — DONE (task #372, R23-3):** the read-only review's
   own P0 recommendation (`docs/reviews/2026-07-26-r22-readonly-review.md`
   §4.1/§6, "R23-3: split hot alloc / hot free / cold alloc / cold free")
   is executed: a fuller orthogonal decomposition of the WHOLE hot alloc/free
   path, not just the routing prefix this item's history covers.
   **Headline finding: the routing prefix (`contains_base` 8.8% +
   `segment_base_of_ptr` 9.8% = 18.6% combined) is NOT the dominant free-path
   cost.** The own-thread free BODY that runs once ownership is confirmed
   (the M2 double-free oracle checks fused with the magazine push,
   `dealloc_own_thread_with_base`) is **80.8% of a real free's `Ir`** — more
   than 4x the routing prefix's combined share, and previously un-isolated.
   Investigated whether Tier-1 vs Tier-2 `contains_base` can be split by
   workload shape (touching >`OWN_CACHE_SIZE`=4 segments): found this is NOT
   portably forceable (`cache_index` depends on OS-assigned segment
   addresses, not anything this allocator or a benchmark controls), and
   built a direct-call hook (`dbg_hash_contains_only`) instead — Tier-2's
   own cost, IF it fired, is 13.0% of this workload's total (vs Tier-1's
   8.8%), but this gate's own single-hot-segment workload never actually
   exercises Tier-2 in the real routing path. On the alloc side, the
   magazine-hit pop is 22.4 Ir/op (32.4% of `small_churn_16b`'s combined
   alloc+free marginal cost). On the cold path: pure bump-carving
   (standalone, no magazine/refill/BinTable-push) is 23.05 Ir/op; the
   freelist-pop round of `recycle_alloc_free_256x16b` (isolated via
   shared-prefix subtraction against the existing `cold_alloc_free_256x16b`
   row — no new bench arm needed) is 188.2 Ir/op, comparable to (slightly
   below) virgin-carve's own 203.86 Ir/op full-path marginal (R23-2) — i.e.
   recycle is NOT the costlier-than-carving mechanism a purely
   mechanism-level read would suggest once matched to the same full-path
   denominator. **Two self-caught methodology bugs disclosed in the report,
   not silently fixed:** a missing `#[inline(always)]` on a new hook
   initially inflated the own-thread-body measurement past the total free
   loop's own cost (impossible for a sub-component); and two N/2N bench
   pairs (magazine-hit, recycle-pop) were invalid because doubling the loop
   count doubled a whole setup+signal cycle, not the isolated signal alone
   — both replaced with shared-prefix subtraction (one new pair of arms;
   the other needed no new arm since an existing bench row already served
   as the shared prefix). **Recommendation for the next remediation task:
   the own-thread free body (M2 oracles + magazine push), 80.8% of the free
   path, not cold-carve/recycle** (which, per this task's finding, is
   roughly on par with virgin-carve once matched apples-to-apples) — this
   revises R22-15/R23-2's "cold-carve/recycle is the main remaining
   candidate" framing. Measurement only, no remediation attempted. Full
   decomposition, honest "not cleanly isolable" notes, and the ranked
   table: `R23_3_HOT_PATH_ATTRIBUTION_GATE.md` (full report) +
   `R23_3_HOT_PATH_ATTRIBUTION_GATE_summary.csv` +
   `docs/perf/_raw_r23_3_hot_path_attribution_run1.log` /
   `_raw_r23_3_hot_path_attribution_run2.log`.
   **2026-07-27 update — CORRECTED (task #379, R24-1):** the R23-3 DONE note
   directly above (and R23-3's own report §0) name the measured 74.70 Ir/free
   (80.8%) as "the own-thread free body: M2 oracles + magazine push (fused)"
   and frame it as the dominant cost of an ordinary hot free. That framing is
   wrong: the bench arms free 64 DISTINCT pointers in one sequential pass,
   which hits the magazine overflow arm (`cnt == TCACHE_CAP = 16`) six times
   — so 74.70 Ir/free is an average over 58 non-overflow pushes AND 6
   overflow events (bitmap-clear pass + `flush_class` on 8 blocks each +
   8-pointer compaction), i.e. a 64-block batch-free-with-overflow workload,
   NOT an isolated "M2 oracles + magazine push" cost and NOT representative
   of the interleaved `small_churn_16b` hot pair. Cross-check: 22.38 (alloc
   hit) + 92.50 (this free) = 114.88 > the entire 69.0 Ir hot pair —
   impossible if 92.50 were the free half of that pair; the workloads measure
   different magazine states. **Corrected characterization:** the free path's
   real dominant cost is NOT isolated by R23-3; whether the cheap non-overflow
   push or the overflow event dominates ordinary hot free is unmeasured. The
   actual next step is the follow-up measurement split **R24-2 (task #380)**,
   NOT immediate remediation of a still-incorrectly-named mechanism. Full
   arithmetic and the falsified "consistent with the free-path table"
   sentence: `R23_3_HOT_PATH_ATTRIBUTION_GATE.md` §9 (the correction section;
   original §0–§8 preserved verbatim).
   **2026-07-27 update — DONE (task #380, R24-2):** the magazine-state split
   R24-1 queued is executed. The free path's two magazine states are now
   cleanly isolated. **Headline finding: overflow is a BATCH phenomenon;
   ordinary interleaved hot free has NO overflow at all.** Cheap non-overflow
   push ≈ 43–44 Ir/full-free (one via dedicated n8→n9 pair, confirmed by
   16-push amortization); as R23-3's "cheap arm" scope (oracle+push, routing
   subtracted) ≈ 26 Ir. One overflow event = 571 Ir = **12.9× a cheap push**
   (the 17th free alone, via n16→n17 pair). The overflow's ONE cleanly-isolable
   sub-cost — the 8-block bitmap-clear pass (`heap_core_free.rs:762-768`,
   R24-3's exact target) — is **84 Ir** via a new hook
   (`dbg_overflow_bitmap_clear_pass`; re-gated `bench-internals` and made
   `unsafe fn` by R25-1/task #395 after a soundness review — see
   `src/registry/heap_core_diag.rs`'s doc comment on that function; the
   measured Ir figure itself is unaffected, only the hook's type/gate
   changed); the remaining ~470 Ir (flush_class + 8-
   pointer compaction + final push) is fused in one straight-line block with no
   workload-level separation point, reported as a single non-isolable remainder
   per the "measured, not spun" convention (a flush_class-standalone hook would
   run a mechanism production never runs outside the overflow arm — Heisenberg
   risk). **Reconciliation:** R23-3's 74.70 Ir/free decomposes as
   (58×25.8 + 6×553.8)/64 = 75.30 (0.8% reconstruction) — i.e. **~69% overflow
   + ~31% cheap push** within the own-thread body, NOT the "fused oracle+push"
   the original §0 named. N-sweep (N=1/8/16/17/32/64): per-free cost is FLAT at
   ~44 Ir for N≤16 (zero overflow), steps to 75 at N=17 (first overflow),
   climbs to 93 at N=64; overflow is **57.9% of the N=64 batch** (6 events =
   9.4% of the frees). **Interleaved comparison:** ordinary interleaved hot
   free (`small_churn_16b` shape) ≈ 46.6 Ir/free (69.0 pair − 22.38 alloc-hit),
   matching the isolated cheap push within refill amortization — the 92.50
   Ir/free batch figure is NOT ordinary hot free. **Prioritization implication
   for R24-3 (flush_magazine_class bitmap-clear merge): saves 8.5% of
   batch-free cost (6×84/5920), 0% of ordinary interleaved hot free (overflow
   never fires there).** One new safe `#[doc(hidden)]` hook added (for R24-6
   tracking: lives in the production unsafe-audit surface, gate
   `alloc-global + fastbin`); 7 new bench arms. Measurement only, no production
   behavior changed. Full decomposition, honest "not cleanly isolable" notes,
   the N-sweep table, and the 74.70 reconciliation:
   `R24_2_FREE_BY_MAGAZINE_STATE_GATE.md` (full report) +
   `R24_2_FREE_BY_MAGAZINE_STATE_GATE_summary.csv` +
   `docs/perf/_raw_r24_2_run1.log` / `_raw_r24_2_run2.log`.
   **2026-07-27 update — NO-GO (task #381, R24-3):** the `flush_magazine_class`
   merge was implemented (shape (a): unconditional clear loop inside `flush_run`,
   opt-in via a new `flush_magazine_class` wrapper; `dealloc_batch` unchanged via
   `flush_class` → `flush_class_inner(..., false)`), correctness-verified (full
   test suite green; 3 new counterfactual tests including the M2-hazard mutation
   passed), but the Ir gate measured a **+37 Ir/overflow-event REGRESSION**
   (expected: -84 Ir improvement). Root cause: the pre-pass was a fixed-length
   loop (`FLUSH_N` = 8, `const`) that the compiler fully unrolls and CSE's with
   `flush_class`'s run-grouping (which calls `segment_base_of_ptr` on the same 8
   pointers); the merged clear loop inside `flush_run` is dynamic-length
   (`run: &[*mut u8]`) and cannot be unrolled, adding loop overhead that exceeds
   the saved CSE'd cost. **The standalone-measured 84 Ir (R24-2) overstated the
   real in-context cost** — the exact Heisenberg risk R24-2 §5.1 warned about.
   All production code reverted; tree clean at HEAD (`3bc9c91`). **R24-4 (task
   #382, bulk-mask primitives) remains BLOCKED** — the 84 Ir is not actionable as
   a savings target. Full evidence and root cause:
   `R24_3_FLUSH_MAGAZINE_CLASS_GATE.md` +
   `R24_3_FLUSH_MAGAZINE_CLASS_GATE_summary.csv` +
   `docs/perf/_raw_r24_3_merged_run1.log`.
   **2026-07-27 update — NO-GO (task #382, R24-4):** the bulk-mask primitive
   (`SegmentBitmap::clear_many`/`set_many` accumulator + domain wrappers) was
   implemented, fully correctness-verified (unit test 10/10 + mutation-nonvacuous;
   single- AND multi-segment `alloc_batch` integration tests + mutation-nonvacuous;
   clippy clean on `""`/`production`/`--all-features`), and applied at site #1
   (`heap_core_alloc.rs`'s `alloc_batch` deferred-clear — the loop whose own
   comment named the primitive as "the natural follow-up"). The in-context Ir
   gate — the SAME `alloc_batch_drain*` arm measured BEFORE (old per-block loop)
   vs AFTER (bulk clear), NOT a standalone hook, under `production batch-api`
   (`alloc_batch` is `fastbin + batch-api`, NOT in `production`; no in-tree
   production caller per R23-7) — measured a **+14 Ir/block REGRESSION**
   (`alloc_batch_drain15_16b` 3,685→3,894 = +209 Ir; `alloc_batch_drain8_16b`
   3,640→3,752 = +112 Ir), scaling linearly with drain count. All reference arms
   byte-identical (same toolchain). **Root cause:** the bulk primitive's
   per-offset bookkeeping (a stack-array store + the accumulator's
   compare/branch/accumulate) costs more in-context than the HOT-CACHE-LINE RMWs
   it coalesces (each ~3–4 Ir; the "8 consecutive 16 B blocks = 1 byte" ceiling
   treated an RMW as a costly unit, but here it is cheap). This is the SAME
   Heisenberg CLASS as R24-3 (operation-count ceiling ≠ in-context instruction
   cost) via a DIFFERENT mechanism — site #1's loop IS dynamic-length (R24-3's
   constant-unroll trap does not apply), yet a different risk materialized: the
   bulk replacement's own per-offset overhead. **"Dynamic-length loop" was
   necessary but NOT sufficient** to avoid the class. Site #2
   (`flush_all_tcache` teardown) was NOT attempted (per the "STOP at first-site
   regression" gate; it uses the same hot bitmap and would likely reproduce).
   All `src/`/`tests/`/`benches/`/`ARCHITECTURE.md` changes reverted; tree
   byte-identical to HEAD (`e530a9f`). **Two bitmap-clear NO-GOs in a row
   (R24-3, R24-4) indicate per-segment bitmap-clear loops are already efficiently
   compiled and NOT a fruitful target for RMW-coalescing primitives; the
   arithmetic ceiling should not be cited as a savings target for these sites
   without a fresh in-context measurement.** Full evidence and root cause:
   `R24_4_BULK_MASK_PRIMITIVES_GATE.md` +
   `R24_4_BULK_MASK_PRIMITIVES_GATE_summary.csv` +
   `docs/perf/_raw_r24_4_baseline.log` / `_raw_r24_4_after.log`.
   **2026-07-27 update — DONE (task #383, R24-5):** `cold_alloc_free_256x16b`'s
   ~2× cold-gap headline (R23-2: SeferAlloc 203.86 vs mimalloc 101.81 Ir/op) is
   now split into its alloc-only and free-only halves, localizing where the gap
   actually lives. **Outcome (a) confirmed: the gap is OVERWHELMINGLY in the
   FREE half.** Per-half ratios (mimalloc's own split built alongside via three
   new `mimalloc_cold_alloc_only` arms so the comparison is alloc-vs-alloc /
   free-vs-free, not full-round-only): alloc-only Sefer 91.05 vs mi 71.81 =
   **1.27×**; free-only Sefer 108.77 vs mi 30.24 = **3.60×**. The full-round
   2.0× is a BLEND masking how lop-sided the gap is (R23-2's "2.002×" is the
   average of a 1.27× alloc gap and a 3.60× free gap — NOT a uniform gap).
   **R24-2 reconciliation HOLDS within 2.6%:** the free half at N=256 is
   exactly the overflow mechanic R24-2 isolated at N≤64 — `floor((256-17)/8)+1
   = 30` overflows (period 8, `FLUSH_N=8`) × 571 Ir + 226 cheap × 44.25 =
   27,130.5 predicted vs 27,846 measured; **overflow is 61.5% of the free-half
   cost** (vs 57.9% at N=64 — the share grows as overflows accumulate). The
   task brief's own "~15 overflows at N=256" estimate was an under-count (R24-2's
   confirmed period-8 pattern implies 30; the "~15" model would miss by 31%).
   The two refill numbers: virgin ≈ 1099 Ir/event, recycled ≈ 961 Ir/event
   (both DERIVED via `c_pop=22.38` from R23-3, NOT directly isolated — fused
   with the pop, no standalone-refill hook added to avoid the R24-2 §5.1
   Heisenberg risk); recycled is 12.5% CHEAPER than virgin (freelist-drain
   skips the commit-frontier-grow), and round-2 alloc+free sums to 188.20
   Ir/op — matching R23-3's independently-published round-2 total EXACTLY.
   `carve_batch_only_16b` (23.05 Ir/block, reproduced R23-3) is the pure-carve
   primitive FLOOR, NOT a refill (the real `refill_magazine_slow` is ~3× it —
   carve + magazine-load + P4 stamp-dedupe + 15 `mark_magazine` RMWs + 2
   drains). **Caveat the task's own framing was prescient about: the root cause
   (free-side overflow) is now understood, but the two approaches already tried
   — R24-3 (flush_magazine_class bitmap-clear merge) and R24-4 (bulk-mask
   primitive), both targeting the overflow's 84-Ir bitmap-clear sub-cost —
   measured NO-GO regressions. The overflow's larger UNTRIED lever is
   `flush_class` itself (~487 Ir/event, the non-isolable remainder R24-2 §5.1
   flagged), NOT further bitmap-clear work; a flush_class isolation measurement
   would be the next measurement task.** Measurement only, zero `src/` changes,
   **zero new hooks** (pure shared-prefix subtraction + N/2N; nothing for R24-6
   to track); 7 new bench arms (50 total). Full decomposition, the three-outcome
   verdict table, and the 30-overflow reconciliation arithmetic:
   `R24_5_COLD_ALLOC_FREE_SPLIT_GATE.md` (full report) +
   `R24_5_COLD_ALLOC_FREE_SPLIT_GATE_summary.csv` +
   `docs/perf/_raw_r24_5_run1.log` / `_raw_r24_5_run2.log` (byte-identical `Ir`
   across both runs; 12 reference arms reproduced R23-2/R24-2/R23-3 exactly).
   **2026-07-28 update — DONE (task #384, R24-6), CLOSES the "for R24-6
   tracking" note above (R24-2's `dbg_dealloc_own_thread_with_base` entry)
   and the R23-3-era review flag that motivated this task:** re-scoped
   narrowly after a first attempt (via a different tool) tried to gate
   essentially every `dbg_*` hook in the crate, exploded into a 130+-file
   diff, and was reverted (nothing committed). The actual short list of
   `unsafe fn dbg_*` hooks BOTH marked `unsafe fn` (tier-2 `#[allow(unsafe_code)]`)
   AND reachable from plain `--features production` alone (their own `#[cfg]`
   gate is a subset of `production`'s feature list) is **4 items**, all in
   `src/registry/heap_core_diag.rs` / `src/alloc_core/alloc_core_small_reclaim.rs`:
   `HeapCore::dbg_dealloc_own_thread_with_base` (R23-3, task #372 — NEW, the
   direct motivator), `HeapCore::dbg_push_coarse_only_entry` (R13-1, task
   #271 — pre-existing), and `HeapCore::dbg_push_to_ring` /
   `AllocCore::dbg_push_to_ring` (R6-MS-4 — pre-existing, the oldest tier-2
   entries in the file). **Split decision, not uniform:** the first two each
   have exactly ONE call site (`benches/perf_gate_iai.rs` and
   `tests/class_aware_dirty_oom_latch.rs`) and are now gated behind a new
   `bench-internals` Cargo feature (Option A) — `production` alone no longer
   compiles them in. `dbg_push_to_ring` (both variants) was LEFT AS-IS
   (Option B, doc-only): it has ~20 existing callers across the whole
   `alloc-xthread` test suite (pre-existing R6-MS-4 debt, not the new
   regression), so re-gating it would reproduce the same disproportionate
   diff explosion the reverted first attempt hit, for a documentation-
   precision concern rather than a real production-surface change. Doc notes
   added at both `dbg_push_to_ring` definitions plus a new "R24-6 note"
   paragraph in README.md's "Where unsafe lives" section explaining the
   split. **Verification:** the tier-2 unsafe-audit grep
   (`grep -rnE '^\s*#!?\[allow\(unsafe_code\)\]' src/ crates/`) count is
   UNCHANGED (still counts the `#[allow(unsafe_code)]` line regardless of
   what `#[cfg]` surrounds it — textual, feature-gate-blind by construction,
   confirmed correct before this task started rather than assumed), so
   README's **61** tier-2 figure needed no update and
   `tests/no_stale_doc_references.rs`'s
   `readme_unsafe_inventory_counts_match_reality` tripwire passes untouched.
   Files touched: `Cargo.toml` (new `bench-internals` feature +
   `perf_gate_iai`'s `required-features`), `src/registry/heap_core_diag.rs`
   (2 `#[cfg]` gates widened + 2 doc notes), `src/alloc_core/alloc_core_small_reclaim.rs`
   (1 doc note), `benches/perf_gate_iai.rs` (1 arm's `#[cfg]` widened),
   `tests/class_aware_dirty_oom_latch.rs` (file-level `#![cfg]` widened),
   `.github/workflows/perf-gate.yml` + `.github/workflows/ci.yml` +
   `scripts/check-all.mjs` (feature strings updated so the two re-gated hooks
   keep running under CI/`npm run check`), `README.md` (feature table row +
   "Where unsafe lives" note). No `Cargo.toml`/crate version bump.
   **2026-07-28 update — DONE (task #386, R24-8):** two independent
   investigations into `dealloc_batch` internals. **Inv 1 (ownership cache):
   NO-GO** — a `last_base`/`last_is_owned` cache to skip redundant
   `contains_base` probes measured +3/−44 Ir (inconsistent sign — codegen noise,
   not a real win); the Tier-1 `own_cache` hit is already a single compare, so
   the cache trades one compare for another plus register pressure. Same
   Heisenberg class as R24-3/R24-4. **Inv 2 (STAGE_CAP reduction): GO** —
   LLVM-IR proof confirmed the 4096-byte staging-array zero-init is NOT elided
   (array address escapes into `flush_class`, blocking DSE); reducing STAGE_CAP
   512→64 saves a constant **−4,065 Ir/call** (−47.7% of a 16-block batch-free).
   Implemented with correctness test (`r24_8_dealloc_batch_multi_flush.rs`,
   mutation-confirmed) + 2 new iai arms. Full evidence:
   `R24_8_DEALLOC_BATCH_INTERNALS_GATE.md` +
   `R24_8_DEALLOC_BATCH_INTERNALS_GATE_summary.csv` +
   `docs/perf/_raw_r24_8_baseline.log` / `_raw_r24_8_inv1_after.log` /
   `_raw_r24_8_inv2_stage64.log`.
   **2026-07-28 update — DONE (task #401, R25-7):** the N>64 evidence gap the
   R24 readonly review's P4 flagged (R24-8 measured only N≤64, both of which
   fit in a single flush at either STAGE_CAP — the multi-flush path R24-8
   *introduced* was never measured for Ir) is closed by a real A/B sweep at
   N = 80/81/128/200/512/1024 (six new iai arms) under both STAGE_CAP=64
   (current) and STAGE_CAP=512 (the value R24-8 changed from). **Verdict:
   CONFIRMED CLEAN — STAGE_CAP=64 beats STAGE_CAP=512 at EVERY measured N on
   both Ir (+2,539 to +4,065) and Estimated Cycles (+6,076 to +8,168).** No
   crossover in range. The ΔIr shrinks linearly as N grows (STAGE_CAP=64 does
   more intermediate flush_class calls), at exactly **+109 Ir per extra
   intermediate flush** (linear fit verified to the unit at all 5 multi-flush
   data points: 4065−ΔIr = 109×extra_flushes). Crossover projects at
   **N≈2,700** — far beyond the "tens to low hundreds" R23-7 frames as this
   project's realistic batch size. `git diff HEAD -- src/` is empty (STAGE_CAP
   kept at 64); only 6 new bench arms added (reusable regression infra, same
   precedent as R24-2/R24-8/R25-3). Full evidence:
   `R25_7_STAGE_CAP_BOUNDARY_GATE.md` +
   `R25_7_STAGE_CAP_BOUNDARY_GATE_summary.csv` +
   `docs/perf/_raw_r25_7_stage64.log` / `_raw_r25_7_stage512.log`.
   **2026-07-28 update — NO-GO (task #416, R26-7):** the R25 readonly review's
   suggested prototype — replace `dealloc_batch_small`'s eager
   `[*mut u8; STAGE_CAP]` (512 B zero-init on EVERY call) with a lazily-
   materialized `Option<[*mut u8; STAGE_CAP]>` (materialized only on the first
   overflow block) — was built as a `bench-internals`-gated A/B sibling
   (byte-for-byte copy of `dealloc_batch`/`dealloc_batch_small`, ONLY the `stage`
   representation changed) and measured at N=0/1/8/16/17/64/81/200/1024 via a
   single-binary iai A/B (eager and lazy arms in ONE callgrind pass — cleaner
   than R25-7's two-run protocol since both are functions in the same binary).
   **Verdict: NO-GO — crossover at N=17 (the first overflow block).** The
   hypothesis was DIRECTIONALLY correct (lazy IS cheaper when never materialized:
   ~53 Ir / ~1–2% win, constant across N=0/1/8/16) but the win is tiny AND is
   immediately dominated by per-overflow-block `Option`-discriminant-check
   overhead the moment the magazine overflows: lazy is +55 Ir at N=17, growing
   linearly at ~3 Ir/overflow-block to +3,076 Ir (+1.67%) at N=1024. Realistic
   batch sizes (tens–low hundreds per R23-7) are ALL in the loss regime. **Key
   calibration finding:** the direct A/B isolates the 64-entry (512 B) stack
   zero-init at **~54 Ir (N=0)** — NOT the ~581 Ir a linear extrapolation from
   R24-8/R25-7's 4,065 (the 512-vs-64 array-SIZE delta) would predict; that 4,065
   measured two different array sizes in a shared codegen, not the isolated
   64-entry init (the ~10× Heisenberg gap the direct A/B surfaces — same lesson
   as R24-2 §5.1 / R24-3 / R24-4). **This is the 4th consecutive NO-GO in this
   exact region (R24-3/R24-4/R25-3/R26-7)**, all the "added per-block bookkeeping
   costs more than the one-time savings" class — R26-7 entered it through a
   different door (a FIXED per-call cost, not per-block work), confirming the
   class now spans both cost axes. `dealloc_batch_small` is byte-identical to
   HEAD; the lazy variant stays as `bench-internals`-gated experimental bench
   infra (same retained-arm precedent as R25-7). Full evidence:
   `R26_7_LAZY_STAGE_ARRAY_GATE.md` +
   `R26_7_LAZY_STAGE_ARRAY_GATE_summary.csv` +
   `docs/perf/_raw_r26_7_lazy_stage.log`.
   **2026-07-29 correction (R27-6, task #424):** the retained lazy
   implementation (`dbg_dealloc_batch_lazy` / `dealloc_batch_small_lazy`) and
   its 9 iai bench arms were REMOVED from the tree — retaining a full duplicate
   copy of correctness-sensitive unsafe shipping code as a bench-only duplicate
   creates logic-drift risk with no compensating benefit (the arms measured the
   COPY, not the shipping code). The 4 eager baseline arms
   (`dealloc_batch_fresh_{0,1,8,17}_16b`) measuring the SHIPPING
   `dealloc_batch` were retained (genuine N-grid gap fill below N=16). The
   measurement remains valid; the code is recoverable at commit `8679105`.
   **2026-07-29 update — DONE (task #428, R27-10):** the bitmap-clear
   isolation hook `HeapCore::dbg_overflow_bitmap_clear_pass`
   (`src/registry/heap_core_diag.rs`, R24-2/task #380; re-gated + made
   `unsafe fn` by R25-1/task #395) and its single iai bench arm
   (`dealloc_overflow_bitmap_clear_only_16b`, the 84-Ir/7,451 isolation in
   `R24_2_FREE_BY_MAGAZINE_STATE_GATE.md` §3/§4) were REMOVED. The four
   consecutive NO-GOs above (R24-3/R24-4/R25-3/R26-7) made the hook dead
   measurement infrastructure, and its only caller left a temporary
   magazine-state invariant broken on return (R26 readonly review P2) —
   deleted rather than keep an `unsafe fn` with an implicit process-isolation
   precondition. The measurements stay valid historical evidence at their
   commits; the hook/arm are recoverable in git history. This is a code
   cleanup, NOT a new verdict on the region (still open — next lever is
   `flush_class` isolation per the card above).
   **2026-07-29 update — DONE, MEASUREMENT-ONLY (task #430, R28-1):**
   `flush_class`'s own standalone Ir cost — the ~487 Ir "non-isolable
   remainder" R24-2 §5.1 flagged (`flush_class` + the 8-pointer compaction
   shift + the final magazine push, fused with no workload-level separation
   point at the time) — is finally isolated. A new `bench-internals`-gated
   `pub unsafe fn` hook (`HeapCore::dbg_flush_class_only`,
   `src/registry/heap_core_diag.rs`, gated `bench-internals` **from
   creation**, per CLAUDE.md's benchmark-hook rule — the positive
   `dbg_dealloc_own_thread_with_base` pattern, not the R24-2-era
   safe-`pub-fn`-then-retrofit mistake R25-1 had to fix) calls the real
   `AllocCore::flush_class` standalone on 8 live blocks. Two new bench arms
   (`dealloc_flush_class_only_16b_prefix` / `dealloc_flush_class_only_16b`),
   shared-prefix subtraction, two independent `npm run iai` runs
   (byte-identical Ir): **`flush_class(8 blocks)` = 449 Ir (56.1 Ir/block)**.
   Reconciliation: one overflow event re-measured today at 581 Ir (vs R24-2's
   571 — ~10 Ir/1.8% cross-round drift, unrelated code churn over 5 rounds);
   subtracting the historical 84 Ir bitmap-clear figure (mechanism unchanged
   post-R27-10, just no longer behind a standalone hook) gives a 497 Ir
   remainder, reconciling with R24-2's 487 Ir estimate to within 2.1%.
   `flush_class` alone is 90.3% of that remainder (449/497); compaction +
   final push is a small derived residual (~48 Ir, 9.7%). **Verdict: the
   region is judged likely exhausted for further per-block-cost
   micro-optimization at this scope** — `flush_run`'s per-block work (2
   cheap guards, 1 M2 correctness guard, 1 freelist write, 1 bitmap write,
   with metadata already hoisted once per same-segment run) has no
   un-hoisted cost left to cut without weakening the M2 double-free guard or
   the Э8 run-batching invariant, and the compaction+push residual is now
   confirmed small rather than a hidden larger target. No 5th optimization
   attempt was opened — this measurement's value is closing out the "Next
   trigger" question, joining the 4 prior NO-GOs in this region
   (R24-3/R24-4/R25-3/R26-7) as a 5th data point that the immediate overflow
   arm is tightly compiled. If a future round revisits magazine-overflow
   cost, the more promising angle is reducing how often overflow fires or a
   structural redesign of the fixed bitmap-clear+flush+compact+push
   sequence, not further per-block `flush_class` tuning. No production
   change (`AllocCore::flush_class`/`flush_run` byte-identical; the new hook
   calls the existing function verbatim). Evidence:
   `R28_1_FLUSH_CLASS_ISOLATION_GATE.md` +
   `R28_1_FLUSH_CLASS_ISOLATION_GATE_summary.csv` +
   `docs/perf/_raw_r28_1_run1.log` / `_raw_r28_1_run2.log`.


---

### A13

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 13 (`[A] Active / high-value` tier) — "**R24-11 — `bench_global_alloc_churn_with_teardown`@1024B residual"*

   > - **2026-07-28 (R26-3, task #412) — latency axis CONFIRMED through the REAL `#[global_allocator]`:** R25-5/R26-1 measured the latency/decommit axis via an `AllocCore::new_with_config` bypass; R26-3 re-confirms it through the *un-bypassed* production entry point with an A/B/B/A alternating-process paired judge (20 pairs, `scripts/paired-ab-runner.mjs`): cap8 is statistically-significantly faster than cap4 (paired t=12.212 ≫ crit 2.101, sign test 20/20 favoring cap8; mean Δ=23.667 ms ≈ 16% faster at cap8), and the decommit cliff reproduces *deterministically* at the process level (cap4 `decommit_calls_total=9` in all 40 launches; cap8=0 in all 40). A same-vs-same control (cap4 vs cap4) shows t=−0.282 (well under crit), 8/12 sign split — harness honest. The per-run decommit count (9) is lower than R25-5's bypass (~20); the direction and the 4→8 cliff reproduce exactly (see `R26_3_PRODUCTION_TEARDOWN_AB_GATE.md` §2 for the hypothesis). **No production change** (`DEFAULT_POOL_SEGMENTS` stays 4); the promote-4→8 decision remains pending. Evidence: `R26_3_PRODUCTION_TEARDOWN_AB_GATE.md` + `R26_3_PRODUCTION_TEARDOWN_AB_GATE_summary.csv` + `docs/perf/_raw_r26_3_production_teardown_ab.log` + `docs/perf/paired_ab_runs/2026-07-28T16-25-31-476Z.json`.
   > - **2026-07-28 (R26-9, task #418) — CLOSED without a design attempt.** R26-9's own explicitly-recorded conditional gate: "design (not implement) an adaptive/process-wide pool budget, ONLY if R26-1's corrected RSS gate exposes a real cap-8 memory penalty." R26-1's corrected data does NOT expose a cap-8 penalty — it is RSS-NEUTRAL (identical to cap=4 at every thread count measured, §0/§3 of `R26_1_POOL_CAP_RSS_SUBPROCESS_GATE.md`). There is no cap-specific RSS cost for an adaptive/process-wide budget to manage relative to the current fixed cap=4 default; the case for such a design would have to rest on the linear-in-thread-count multi-thread scaling ALONE, but that scaling is present IDENTICALLY at every cap including the current default (R25-5's original finding, reconfirmed unchanged by R26-1) — it is not something raising `pool_segments` introduces or worsens, so it is not a NEW finding this task's gate was scoped to react to. Dispatching a design task against a gate its own trigger condition explicitly does not meet would be speculative work, the same reasoning R25-6's original closure (and R25-9's) already established this project's practice for. If the multi-thread linear-scaling concern itself (independent of any cap-8-specific penalty) is judged worth a design in a future round, that would be a new task with its own trigger, not a reinterpretation of this one's.

   R24-10 (task #388) established the *mechanism* behind the 1024B teardown
   residual (the segment decommit/release/re-reserve lifecycle Mechanism-2's
   pool was built to absorb) but did not re-measure this specific bench's 1024B
   number against mimalloc *after* Mechanism-2 landed, nor decide which of three
   candidates (i cap-exceeded / ii decay / iii batch-flush) dominates the
   *current* residual. R24-11 found that **neither this perf index nor the
   correctness sibling had tracked "was Mechanism-2's effectiveness against
   this bench's 1024B number ever re-measured after it landed"** — exactly the
   silently-dropped-follow-up class the CLAUDE.md "Phased delivery" convention
   (R18-8 / R22-3 lessons) exists to prevent; this entry closes that gap.
   Measured verdict: **(i)** — the 4-segment / 16 MiB per-thread pool cap
   (`small_segment_pool_config.rs`, default `pool_segments=4`,
   `pool_byte_cap=16 MiB`) is exceeded by this bench's full-teardown-every-
   iteration shape at 1024B (248 decommit/release events), where smaller sizes
   fit in one segment and never trip the cap (0 events, parity with mimalloc).
   The pool cap exists to bound retained RSS, so raising it is an RSS-vs-
   throughput trade requiring an RSS gate — **flagged as the next step, NOT
   attempted in R24-11** (no default changed, no production file touched). The
   bench's doc comment was simultaneously rewritten from its stale "until
   task #51 lands Mechanism-2" framing to its current **regression-canary**
   role (it is the only churn bench that times teardown inline; both siblings
   use `ChurnTeardownGuard`). Full evidence, the cross-size teardown-cost
   decomposition, and the per-event-cost caveat:
   `R24_11_TEARDOWN_RESIDUAL_ROOTCAUSE.md`.

   **R25-5 (task #399) — the sweep itself.** Ran `pool_segments` = 4/8/16/32
   with a generous 256 MiB `pool_byte_cap` against the exact
   `bench_global_alloc_churn_with_teardown`@1024B shape, per the two-axis
   ("do not promote from the single-thread latency result alone")
   constraint the R24 readonly review's P2 section and this item's own
   "Next trigger" both required. A new standalone probe
   (`examples/r25_5_pool_cap_sweep_probe.rs`) was needed rather than
   extending the criterion bench directly (only Sefer has a `pool_segments`
   knob, not mimalloc/System) — it copies `bench_global_alloc_churn_with_teardown`'s
   `churn_prefill`/`churn_step`/`churn_teardown` primitives byte-for-byte and
   measures the latency/decommit axis via `AllocCore::new_with_config`
   directly (mirroring `pool_cap_sweep_spread_and_drain`'s own established
   pattern) and the RSS axis via `SeferAlloc::with_config` on N concurrent
   OS threads (mirroring `first_alloc_process.rs`'s N-concurrent-heap RSS
   pattern), reading peak RSS/commit through `proc_probe::snapshot()`
   (this project's established same-instant memory probe). **A real
   methodology pitfall was caught and fixed mid-task**: a naive sequential
   prefill→churn→teardown loop measured ZERO decommits at every swept
   value including the cap=4 baseline — directly contradicting R24-11's own
   248-decommit finding — because criterion's actual
   `iter_batched(.., BatchSize::SmallInput)` semantics batch MANY `setup`
   calls concurrently-live before timing `routine` (`criterion-0.5.1/src/bencher.rs:236`),
   a fundamentally different memory-pressure shape than one cycle at a
   time; the probe was fixed to reproduce that exact batched-setup shape,
   after which the decommit signal reproduced correctly (verified via
   `AllocCore::dbg_pool_cap()`/`dbg_pooled_count()` self-checks — closing
   R24-11 §1's own documented `SeferAlloc`-reachability gap for this
   counter). **Result:** cap=4→8 eliminates the entire decommit residual
   (20→0 in R25-5's own harness units) at LOWER RSS/commit cost (cap=4's
   residual decommit-then-reserve churn itself costs real RSS/commit that
   steady-state cap≥8 avoids); cap=16/32 add nothing further at either axis
   (this workload's demand tops out at 6-7 concurrently-touched segments,
   confirmed via the self-verifying diagnostic). The multi-thread (8T/32T)
   axis confirms the review's warned-about linear-in-thread-count RSS
   multiplication IS present (~8× at 8 threads, ~32× at 32 threads,
   relative to the 1-thread delta) but that multiplication is present
   IDENTICALLY at every swept cap including the current default — cap=8
   does not make it worse, and in fact its per-thread footprint is smaller
   than cap=4's. **Verdict: GO-CANDIDATE for `pool_segments=8`**, flagged
   for a future default-raise decision (task brief's explicit constraint:
   measure and report, do not change the default in this task). Full
   evidence, the batching-pitfall counterfactual, and the RSS-cost
   mechanism explanation: `R25_5_POOL_CAP_SWEEP_GATE.md`.

   **2026-07-28 (R26-2, task #411) — CORRECTION.** The R25-5 paragraph above
   claims cap 4→8 wins on BOTH the latency/decommit axis AND the RSS/commit axis
   simultaneously with no tradeoff. That claim is NOT proven: only the
   latency/decommit axis is confirmed. The RSS axis is invalidated (not merely
   uncertain) by a methodological bug — `examples/r25_5_pool_cap_sweep_probe.rs`'s
   `measure_rss_axis` ran the cap 4/8/16/32 arms and 1/8/32 thread counts
   sequentially in ONE `--release` process, but the registry's slot lifecycle
   (`src/registry/heap_registry.rs`) means an already-materialised slot keeps its
   first-claim config: `claim_with_config` (~:209, first materialisation
   ~:226-246; re-claim ~:247-300 "silently wins"), `recycle` (~:342) returns
   slots to `free_slots` on thread exit, `pick_slot` (~:316-322) pops them first,
   and the only always-compiled mismatch signal is the `CONFIG_CONFLICTS` counter
   (~:263) — the `debug_assert!` (~:285) is compiled out of `--release`. So rows
   labelled cap=8/16/32 may have executed under cap=4. The latency/decommit axis
   is unaffected: it uses `AllocCore::new_with_config` directly (no registry) and
   self-verifies via `assert_eq!(resolved_cap, pool_segments)`. Full detail, the
   list of now-unreliable vs still-reliable report sections, and the re-stated
   (latency-axis-only) GO-CANDIDATE: `docs/perf/R25_5_POOL_CAP_SWEEP_GATE.md` §8.
   Remeasurement is tracked as task #410 (R26-1, subprocess-per-arm isolation);
   R25-6's closure (which rested entirely on the "wins on both axes, no tradeoff"
   claim) is reopened and tracked as task #418 (R26-9), conditional on #410.

   **2026-07-28 (R26-1, task #410) — RSS AXIS REMEASURED (subprocess-per-arm).**
   The remeasurement the R26-2 correction pointed to is now complete. A new
   probe (`examples/r26_1_pool_cap_rss_subprocess_probe.rs`) runs each
   `(pool_segments, thread_count, repetition)` tuple in its OWN freshly-spawned
   OS process, eliminating the registry-slot-reuse bug by construction. Each
   child claims heaps via `HeapRegistry::claim_with_config` (not `SeferAlloc`,
   sidestepping its private TLS), then hard-`assert!`s BOTH (i) every claimed
   heap's `HeapCore::dbg_pool_cap()` (new thin delegation added to
   `src/registry/heap_core_diag.rs` this task) equals the requested
   `pool_segments`, AND (ii) `config_conflicts_total()` delta is exactly 0 —
   per the review's "Required correction" recipe. All 36 child runs (4 caps ×
   3 thread-counts × 3 reps) passed both self-checks. **Result: the R25-5
   "cap 4→8 wins on RSS too (lower RSS)" claim does NOT reproduce.** Under
   isolation, all four caps produce statistically identical RSS at every thread
   count (cap=4 1T=13,368 KiB vs cap=8 1T=13,372 — 0.03% diff; cap=4 32T=
   423,448 vs cap=8 32T=423,444 — identical). The inter-cap difference at every
   cell is smaller than the intra-cap spread across 3 reps. R25-5's dramatic
   "cap=8 is 34% cheaper on RSS at 8T" was an artifact of cap=8's threads
   silently reusing cap=4's already-committed segments (measuring incremental-
   over-warm, not fresh footprint). **Re-stated verdict:** the GO-CANDIDATE
   for `pool_segments=8` survives on the latency/decommit axis ALONE
   (eliminates 20 decommits/run at RSS-NEUTRAL cost — no RSS benefit, but also
   no RSS penalty). The "wins on BOTH axes simultaneously, no tradeoff"
   framing is refuted for the RSS axis. The DEFAULT-CHANGE decision remains
   pending — the corrected case is positive but weaker than R25-5's
   invalidated "faster AND cheaper." Full evidence:
   `R26_1_POOL_CAP_RSS_SUBPROCESS_GATE.md` +
   `R26_1_POOL_CAP_RSS_SUBPROCESS_GATE_summary.csv` +
   `docs/perf/_raw_r26_1_pool_cap_rss_subprocess_probe.log`.

   **2026-07-28 (R27-1, task #419) — CORRECTION: the pending DEFAULT-CHANGE decision was phrased as a one-knob no-op.** Every prior paragraph in this entry phrased the pending decision as "promote `DEFAULT_POOL_SEGMENTS` 4→8". That phrasing is a literal NO-OP: `AllocCore::new_with_config` resolves the effective pool cap as `min(pool_segments, pool_byte_cap / SEGMENT)` (`src/alloc_core/alloc_core.rs:837-839`), and the current `DEFAULT_POOL_BYTE_CAP = 16 MiB` (`src/alloc_core/small_segment_pool_config.rs:117`, with `SEGMENT = 4 MiB`) already resolves to `16 MiB / 4 MiB = 4`, so `min(8, 4) = 4` — editing ONLY `DEFAULT_POOL_SEGMENTS` from 4 to 8 leaves the allocator's behaviour byte-identical. To obtain an effective default cap of 8 the decision must change BOTH knobs: `(pool_segments, pool_byte_cap) = (4, 16 MiB) → (8, 32 MiB)`, which doubles the documented maximum retained committed pool memory per materialised heap (16 MiB → 32 MiB; at 32 concurrent heaps, up to 1 GiB) — an RSS-vs-throughput trade, not the cost-free change the one-knob phrasing implied. None of the R25/R26 A/B arms (R25-5, R26-1, R26-3 — all run at a generous 256 MiB `pool_byte_cap` precisely so the byte ceiling would never bind) ever measured the one-constant default edit the docs proposed; they measured the EFFECTIVE cap (an explicit config with both knobs raised together), so their latency/decommit GO-CANDIDATE survives, but the *default-promotion* task was never actually measured as written. This is purely a task-framing correction — no `src/` default is changed in R27-1. Note also that `SmallSegmentPoolConfig` is builder-only today (`SmallSegmentPoolConfig::new().pool_segments(n).pool_byte_cap(bytes)`); there is NO named preset constant, so any future "throughput recipe" (8/32, 16/64) is documentation guidance, not a shippable constant, unless a later task adds one. Verified by a new test (`tests/small_segment_pool.rs::paired_knob_promotion_is_not_a_noop`) asserting `(pool_segments=8, pool_byte_cap=32 MiB)` resolves to 8 while the malformed `(pool_segments=8, pool_byte_cap=16 MiB)` resolves to 4.

   **2026-07-28 (R27-2, task #420) — CORRECTION: R26-1's "RSS-NEUTRAL" verdict and R26-9's closure rest on an incomplete premise; both are REOPENED.** The Status/Current-number/Next-trigger headline bullets above were updated this round (they are this entry's designed-mutable summary; the historical narrative below is preserved unchanged per the append-don't-rewrite convention) to stop carrying the "RSS-neutral, no cap-specific RSS cost" framing, because two independent reasons show that framing is false:

   **(a) R26-1's RSS probe never proved victim activation.** `examples/r26_1_pool_cap_rss_subprocess_probe.rs:124` sets `RSS_BATCH_SIZE = 50`, i.e. `50 × 256 × 1024 bytes ≈ 12.5 MiB` logical prefill — this fits inside the current 4-segment/16 MiB retention region. The probe records `verified_cap` and `config_conflicts_delta` (proving it RAN cap 8, not that it USED slots 5–8) but records NO `dbg_pooled_count` / pool-occupancy high-water mark and NO decommit counters, and asserts nothing about whether cap 4 was ever saturated or whether cap 8 ever retained a 5th segment. Its "demand tops out at 6 segments" framing was measured on the SEPARATE `LATENCY_BATCH_SIZE=120` axis (the R25-5/R26-3 latency probe), not this RSS axis's batch-50 workload — the demand proof does not transfer across different batch sizes. So identical peak-live-set RSS across caps 4/8/16/32 in R26-1's table is EXPECTED regardless of whether a real retention cost exists, because the extra capacity was never proven to be exercised.

   **(b) R26-3's own committed raw log directly contradicts "no cost."** `grep 'rss_after_kib=' docs/perf/_raw_r26_3_production_teardown_ab.log` shows cap8 arms reporting `rss_after_kib=34576` (~33 occurrences) and cap4 arms reporting `rss_after_kib=30476` (~32 occurrences), a deterministic, repeatable **+4,100 KiB ≈ exactly one 4 MiB segment** retained after teardown, at the pressure-producing batch-120 workload (the SAME workload R26-3 uses for its latency claim, and the one whose "demand tops out at 6 segments" finding actually holds). This is a real, measured retention cost sitting in this project's own committed evidence, and it directly contradicts the "no cap-specific RSS cost" framing task #418 used to close the adaptive-design task.

   **Peak-live-set RSS is also the wrong sole metric for a retention policy** — the pool's actual trade-off appears AFTER teardown (does the cache stay warm/committed while the live working set is gone), which is exactly the axis R26-1's probe never measured (it took only one peak-during-load snapshot) and R26-3 happens to expose as a side effect of its own instrumentation. Per the review's project-improvement #6 (`docs/reviews/2026-07-28-r26-readonly-review.md`), this is fixed by correcting the mutable current-state HEADLINE bullets (done above) rather than leaving the misleading "RSS-neutral, no adaptive trade-off" headline active with only a caveat appended below. The R25-5/R26-2/R26-1/R27-1 narrative paragraphs and the R26-3/R26-9 card bullets are all preserved unchanged (append-only); this R27-2 paragraph is the correction. **Accordingly: the R26-9 closure bullet above ("2026-07-28 (R26-9, task #418) — CLOSED without a design attempt", in the current-state card) is now known to rest on an incomplete premise — its "there is no cap-specific RSS cost" justification is contradicted by R26-3's own committed raw log — and is REOPENED, tracked as task #423 (R27-5), which redoes the adaptive-design evaluation once task #421 (R27-3)'s proper retention gate lands.** Docs-only; no `src/`/`examples/`/`benches/` file touched; no re-measurement attempted (that is task #421 / R27-3, not this task).

   **2026-07-29 (R27-3, task #421) — DONE: the proper RETENTION gate has landed; the cap-specific RSS cost is now QUANTIFIED and victim-activation-PROVEN.** This closes the measurement debt R27-2 flagged. A new probe (`examples/r27_3_pool_retention_gate.rs`) runs each `(pool_segments, pool_byte_cap, thread_count, repetition)` = `(4,16MiB)/(8,32MiB)` × `1/8/32` × 3 reps (18 child processes, subprocess-per-arm isolation) at the **pressure-producing batch 120** (NOT R26-1's batch 50), recording peak-live AND post-teardown AND post-idle (100ms/1s/2s) RSS/commit, final AND high-water `dbg_pooled_count` per heap, decommit/release/reserve counters, and an explicit `dbg_drain_small_pool` reclaimability demonstration. Every arm hard-asserted the R26-4 config-identity contract (`verified_cap == pool_segments`, `config_conflicts_delta == 0`, `process_identity = subprocess`); all 18 passed. **Victim activation PROVEN for both arms** (the counterfactual R26-1's batch-50 RSS axis lacked): cap-4 arms asserted `decommit_delta > 0` (measured 274/1226/1446 at 1/8/32T — the 6-segment demand provably overflows the 4-segment pool); cap-8 arms asserted `pooled_hw_max > 4` (measured 6, retention beyond cap-4's bound) AND `decommit_delta == 0` (cap 8 absorbs the demand). **Result: cap 8 DOES retain more than cap 4 — REAL and PROVEN, not RSS-neutral.** Post-teardown RSS Δ (cap8−cap4, median): 1T=+8,096 KiB; 8T=+65,560 KiB; 32T=+261,424 KiB — **~+8 MiB/heap (~2 segments), scaling linearly** (8,096 / 8,195 / 8,170 per heap). It decomposes into ~+4 MiB/heap pooled (5 vs 4 segments, drainable via `dbg_drain_small_pool`, proven by the post-drain RSS drop) + ~+4 MiB/heap committed-non-pooled (residual after drain). **Decay (§3): the small-pool decay shares the large-cache 1000ms interval but is EVENT-DRIVEN (fires only on `reserve_small_segment`, no background thread) — pure idle does NOT reclaim it; RSS and `dbg_pooled_count` are flat across the 2s idle window (empirically confirmed, `pooled_predrain == pooled_final`); the retention persists until explicit drain / thread-exit.** This is materially larger than R26-3's +4,100 KiB side-channel observation (a lower bound from a non-controlled measurement; cap8's absolute ~34.7 MiB matches R26-3's 34.6 MiB closely, but this gate's cleaner subprocess-isolated cap4 measures 26.7 MiB vs R26-3's 30.5 MiB). **Implications:** the paired default-change (R27-4/#422) is now a quantified trade (eliminate 20 decommits/run at ~+8 MiB/heap, ~+255 MiB at 32 heaps); R26-9's closure condition ("ONLY if R26-1 exposes a real cap-8 penalty") is now MET, so R27-5/#423 (adaptive/process-wide budget re-evaluation) proceeds — and the idle-no-decay finding means an adaptive design wanting idle reclamation cannot rely on the existing decay interval (needs an active drain/scavenge). **No production change** (`DEFAULT_POOL_SEGMENTS`/`DEFAULT_POOL_BYTE_CAP` remain `4`/`16 MiB`; no `src/` file touched at all). Evidence: `R27_3_POOL_RETENTION_GATE.md` + `R27_3_POOL_RETENTION_GATE_summary.csv` + `docs/perf/_raw_r27_3_pool_retention_gate.log`.

   **2026-07-29 (R27-4, task #422) — DONE: the LATENCY half of the paired-default decision is measured at the REAL byte cap through the REAL `#[global_allocator]`; the latency win SURVIVES.** This is the missing measurement R27-1 flagged: every prior A/B (R25-5, R26-1, R26-3) measured `pool_segments=4` vs `8` at a generous 256 MiB `pool_byte_cap` ceiling nobody would ship; the REAL default change is the PAIRED `(pool_segments, pool_byte_cap) = (4,16 MiB) → (8,32 MiB)` (task #419), and nothing had measured THAT exact pair through the real un-bypassed entry point. Two new example binaries (`examples/r27_4_real_default_ab_cap4.rs` / `_cap8.rs`) install a REAL `#[global_allocator]` `SeferAlloc` via the const-fn `with_config` path with the actual byte caps (16/32 MiB) and run the exact churn-with-teardown@1024B shape, judged by the runner's documented real-claim default of 20 A/B/B/A pairs (80 process launches). The byte cap resolves to the SAME effective cap as R26-3's 256 MiB arms (`min(4,4)=4`, `min(8,8)=8` — `pool_byte_cap` is consumed ONLY by that `min()`, `src/alloc_core/alloc_core.rs:839`), so the win was expected to reproduce; it does, which closes the "never measured at the actual shipping config" gap. **Verdict: cap8 is statistically-significantly faster than cap4 at the REAL paired default** (paired t=8.114 ≫ crit 2.101, sign test 19/20 favoring cap8, zero ties; mean Δ=21.404 ms, cap4 mean 96.71 ms vs cap8 mean 75.31 ms ≈ **22% faster** at cap8), and the decommit cliff reproduces deterministically (cap4 `decommit_calls_total=9` in all 40 launches; cap8=0 in all 40). A same-vs-same control (cap4 vs cap4) shows t=−0.434 (well under crit), 11/9 sign split — harness honest. **Methodological note: these binaries fix R26-3's warm-up-placement timing bug from the start** — the warm-up batch runs BEFORE `t0` so `elapsed_ns` covers exactly 8 timed batches × 120 cycles = 960 cycles (NOT R26-3's 9/1080, where `t0` preceded the warm-up and timed all 9); this is why R27-4's absolute ms are NOT directly comparable to R26-3's raw ms, though the per-batch delta is constant (R26-3: 2.63 ms/batch; R27-4: 2.68 ms/batch — within noise). **Combined latency+retention picture for the pending default decision:** the trade is now fully quantified on BOTH axes at the REAL config — cap8 trades ~+8 MiB/heap post-teardown retention (R27-3, cited directly: ~+4 MiB pooled/drainable, ~+4 MiB committed-non-pooled, linearly scaling to ~+255 MiB at 32 heaps, does not decay during idle) for ~22% lower latency and a fully-eliminated decommit churn, both measured at the REAL config through the real entry point. Whether that trade is net-positive is the deployment-context judgment a SEPARATE decision task makes — this task is measurement-only (no `src/` default changed; `DEFAULT_POOL_SEGMENTS`/`DEFAULT_POOL_BYTE_CAP` remain `4`/`16 MiB`). Evidence: `R27_4_REAL_DEFAULT_AB_GATE.md` + `R27_4_REAL_DEFAULT_AB_GATE_summary.csv` + `docs/perf/_raw_r27_4_real_default_ab.log` + `docs/perf/paired_ab_runs/2026-07-28T23-55-35-517Z.json` (main) + `docs/perf/paired_ab_runs/2026-07-28T23-56-02-705Z.json` (control).

   **2026-07-29 (R27-5, task #423) — DONE (DESIGN-ONLY): the adaptive/process-wide pool-budget design is written; recommendation is Option 1 (keep the paired 4/16 MiB default, document an 8/32 MiB throughput recipe), NOT the adaptive design.** R26-9's closure condition ("ONLY if a corrected RSS gate exposes a real cap-8 memory penalty") was met by R27-3 (task #421): cap 8 retains ~+8 MiB/heap post-teardown, scaling linearly to ~+255 MiB at 32 heaps, victim-activation-proven, and does not decay during idle. The design (`docs/perf/R27_5_ADAPTIVE_POOL_BUDGET_DESIGN.md`) develops the review's adaptive-growth sketch in full (per-heap `effective_pool_cap` grown on the cold `reserve_small_segment`/`release_or_pool_empty_segment` path after a calibrated cap-full-event threshold derived from R27-3's 274/1226/1446 decommit counts; a process-wide `GROWTH_TOKENS_REMAINING` atomic touched ONLY on that cold path + trim, satisfying the no-hot-path-atomic hard constraint; decline-on-budget-exhaustion; reset-on-recycle in `trim_for_recycle`), then critiques it honestly against R27-3/R27-4's data: (1) the latency win is BINARY (cap ≥ demand ⇒ 0 decommits, else N), so a global budget that grows only SOME heaps yields a bimodal fleet worse-aggregate than cap-8-for-all; (2) under the uniform-pressure workloads this project has measured (every heap saturates cap 4), the budget is either never binding (= cap-8-for-all = Option 2 with extra steps) or splits the win — the budget only helps under UNEVEN pressure, and no committed workload exhibits that shape; (3) the idle-shrink-back sub-problem is UNSOLVED within this project's documented no-background-thread anti-precedent (R27-3 proved idle does not decay the pool), so a once-grown heap stays grown until thread-exit — for long-lived thread pools this converges to cap-8-for-all's retention footprint anyway. Verdict: CONDITIONAL-GO-on-paper / RECOMMEND-OPTION-1 — the design is deferred (matching R17-10/R25-8's convention) until a measured uneven-pressure victim + a stage-1 counter calibration justifies the heuristic, and Option 1 (document the recipe) is the recommendation for THIS round because it is near-zero complexity, preserves the safety-first default for memory-constrained/high-thread-count deployments, and makes the 22% latency win discoverable via a one-line builder opt-in with fully-measured numbers. Option 2 (promote 8/32) is held as a credible alternative if future deployment evidence shows throughput dominates the general-purpose case. **No `src/` file touched (design-only); no default changed** (`DEFAULT_POOL_SEGMENTS` / `DEFAULT_POOL_BYTE_CAP` remain `4` / `16 MiB`); no commit made (tree left unstaged for review). Evidence: `docs/perf/R27_5_ADAPTIVE_POOL_BUDGET_DESIGN.md` (synthesizes R27-3's retention data + R27-4's latency data; no re-measurement).

   **2026-07-29 (R27-11, task #429) — EVALUATED, NOT OPENED: the reservation-only
   overflow tier conditional (`docs/reviews/2026-07-28-r26-readonly-review.md`'s
   "conditional alternative") was checked against its own two required triggers.**
   Trigger 1 (committed retention cost unacceptable for a default) **fires** —
   already established by R27-3/R27-4 above, and independently corroborated by
   R27-5's unrelated design route reaching the same "keep the conservative
   default" conclusion. Trigger 2 (an isolated cost breakdown showing OS-reserve +
   segment-table-setup + metadata-reinit is a MATERIAL fraction of the segment
   lifecycle cost, AFTER the unavoidable recommit/page-fault cost is accounted
   for) is **unmeasured** — no report in this project's history decomposes the
   decommit→reserve churn cost into those two shares; R27-4 measured only the
   aggregate win from eliminating the churn entirely. Per the task's own explicit
   rule ("do NOT start unless BOTH triggers fire" / "if trigger 2 fails, this
   design must not be opened"), an unmeasured trigger cannot be treated as fired,
   so **no design document was written and no `src/` file was touched.** Filed as
   item 15 in the `[D]` "Deferred designs" tier below (was previously an unfiled
   review idea) with the exact Stage-1 cost-breakdown measurement a future round
   would need to run to actually resolve trigger 2, so this does not become a
   silently-dropped follow-up. Evidence: item 15 in `[D]` below.

   **2026-07-29 (R29-3, task #434) — DONE: trigger 2 MEASURED and DOES NOT FIRE;
   item 15 moved from `[D]` to `[L]` (honest reject with evidence).** This is the
   measurement R27-11 deferred. A new probe (`examples/r29_3_decomposition_gate.rs`)
   decomposes one decommit→reserve segment-lifecycle cycle into its component costs
   using wall-clock `std::time::Instant` around the existing production code paths
   (`os::Segment::reserve`, `os::release_segment`, `os::decommit_pages`,
   `SegmentTable::register`/`recycle`, `SegmentMeta`/`SegmentHeader` init) — NOT iai,
   because callgrind is structurally blind to the kernel-time-dominated costs (OS
   syscalls + page faults) this split hinges on (the existing `large_alloc_free_cycle`
   iai arm reports only 3,308 Ir for a 4 MiB round-trip costing ~50-200 µs real; the
   supplementary `decomp_*_8x` arms added in this task show the same undercounting).
   **Result: (1+2+3) avoidable = ~24K ns = 1.0-1.3% of the cycle (across 2 saved
   runs); (4+5) irreducible (page faults) = ~2,102-2,154K ns = 98.7-99.0%.**
   Page-fault cost dominates by two orders of magnitude. Additionally, the decommit
   syscall itself (`MADV_DONTNEED` page-table walk for 1,006 pages) costs
   ~196-217K ns — an order of magnitude MORE than the entire avoidable overhead,
   meaning the reservation-only design would be a NET LOSS on Linux. Per the task's
   own explicit verdict rule (avoidable > 20% → trigger 2 fires), trigger 2 does NOT
   fire. Item 15 moved from `[D]` to `[L]` with the measured 1.0-1.3% avoidable
   share as the documented reason. Evidence:
   `docs/perf/R29_3_DECOMMIT_RESERVE_DECOMPOSITION_GATE.md`.

   **2026-07-29 (R29-4, task #435) — DONE: the R27-3 "committed-non-pooled"
   residual IS reconciled — to the `small_active` state.** The R28 readonly
   review (`docs/reviews/2026-07-29-r28-readonly-review.md` lines 183–213)
   flagged that ~+4 MiB/heap of the post-drain retention delta was real but
   not accounted to a mechanism (inferred by RSS subtraction, never reconciled
   to a tracked counter). This task built a per-segment-state reconciliation
   hook (`AllocCore::dbg_segment_state_reconciliation`, `bench-internals`-gated
   safe `pub fn`) that classifies every registered segment into exactly one of
   seven mutually-exclusive states and totals committed/reserved bytes per
   state. Re-running R27-3's retention shape with it active: **the residual
   IS fully reconciled.** Post-teardown Δ = +2 segments (+8,192 KiB):
   +1 `small_pooled` (+4,096 KiB, the pooled tier — drainable) + +1
   `small_active` (+4,096 KiB, the residual — NOT drainable). Post-drain Δ =
   +1 segment (+4,096 KiB) = entirely `small_active`. The mechanism: the extra
   `small_active` segment retains `live_count > 0` because magazine-resident
   (tcache) blocks keep its live count nonzero (freed-to-magazine blocks don't
   decrement `live_count`, so the segment was never pool/release-eligible —
   exactly why drain doesn't reclaim it). The "registered-empty-but-not-pooled"
   state the review hypothesised has count = 0 at every measurement point
   (structurally empty: `release_or_pool_empty_segment` either pools or
   releases, never leaves a segment registered-but-empty). The reconciliation
   identity `sum(per-state count) == table count()` holds exactly at all four
   measurement points (hard-asserted). Evidence:
   `docs/perf/R29_4_SEGMENT_STATE_RECONCILIATION_GATE.md` +
   `R29_4_SEGMENT_STATE_RECONCILIATION_GATE_summary.csv` +
   `docs/perf/_raw_r29_4_reconciliation_run1.log` / `_run2.log`.


---

### A105

*Back-link: `docs/perf/OPEN_ITEMS.md` § "Recently resolved" (one-line pointer;
item 105 removed from the `[A]` Active tier). Full closure narrative,
byte-preserved from the former inline card.*

**105 — B4-MT X-notown — 256-битный notown-фильтр SegmentTable: NO-GO (thrash64 w_free +5 Ir > +2), src откачен.** (Filed 2026-10-20, `docs/perf/B4_MT_PIN_NOTOWN.md` §4.)

   > **Current state**
   > - **Status:** closed — NO-GO (история: итерация mt-xn → mt-xn2, обе мимо thrash64-гейта; `src/`-правки полностью откачены, остался только сырой лог и этот отчёт).
   > - **Current:** foreign free −7 Ir (136→129, −5.1% ИЗМЕРЕНО) и notown-оракул 100000/100000 = 1.0 (≥95% PASS) — механизм работает; единственный драйвер NO-GO — thrash64 w_free 108 против 103 (+5 ИЗМЕРЕНО > +2 допуска), чисто инструкционная цена гейта на OWN Tier-1-промахе (D1m без изменений); mt-xn2 (независимые битовые диапазоны) не изменил число.
   > - **Next trigger (дизайн-триггер):** редизайн «гейтить только не-владельца региона адресного пространства» (per-heap foreign-bias flag), убирающий per-miss работу гейта с OWN-пути — вне одной итерации; переоткрывать только с новым замером полного судейского набора.
   > - **Evidence:** `docs/perf/B4_MT_PIN_NOTOWN.md` §3/§4; `docs/perf/B4_MT_PIN_NOTOWN_summary.csv`; `scripts/b4_mt_pin_notown_table.mjs`; сырьё `docs/perf/_raw_b4_mt_xn.log` (diff-хэши `43c72c4f…`, mt-xn2 `003391ac…`).

---

### A106

*Back-link: `docs/perf/OPEN_ITEMS.md` § "Recently resolved" (one-line pointer;
item 106 removed from the `[A]` Active tier). Full closure narrative,
byte-preserved from the former inline card with the review-fix corrections
(mt-xp4v3 log, ОЦЕНКА labeling, §11 references).*

**106 — B4-MT X-pin — heap-route-pin-cache: NO-GO (отозван после второго ревью: Box запрещён + mt-xp4 показал достаточность R1 TLS-кэша).** (Filed 2026-10-20, `docs/perf/B4_MT_PIN_NOTOWN.md` §5/§11.)

   > **Current state**
   > - **Status:** closed — NO-GO (2026-10-20; GO §5 ОТМЕНЁН вторым ревью и решающим замером mt-xp4; `src/` = base A `2730d02a`, все X-pin правки откачены, файлы `heap_route_pin_cache.rs`/`tests/b4_xp_heap_pin_cache.rs` удалены из дерева).
   > - **Current:** итог NO-GO. Главное основание — ПОТОЛОК ВЫГОДЫ (ОЦЕНКА по измеренным частотам и измеренной цене попадания): доля чужих free на step при T≥2 = (hits+misses)/(steps·T) = 0.0488–0.0625 (ИЗМЕРЕНО счётчиками, mt-xp4v3) × измеренная экономия на чужой free 14 Ir (mt-xp2) / 16 Ir (mt-xp3) = 0.68–1.00 Ir/step = 0.16–0.33% Ir/op — на порядок ниже порога принятия mt-bench (+2%); оценка выгоды по измеренным частотам и измеренной цене попадания — доли процента Ir/step; это оценка, а не доказанный предел. Затем безопасность (Box на пути чужого free запрещён: реентрантность + fallback-детлок; TLS-вариант дешевле по выгоде; HeapSlot требует кодовых доказательств) и бюджет 9216 (headroom 8 Б под --all-features). hit-rate R1 ≥ 0.999 — довод о пренебрежимости ПОТЕРЬ НА ПРОМАХАХ (макс. 0.0104% Ir/op, ОЦЕНКА), а НЕ «кэш не нужен»: X-pin экономил цену ПОПАДАНИЯ, не промаха. larson/mstress T=1 flat ничего не доказывают — при T=1 чужих free в трассе нет. Полный разбор — `docs/perf/B4_MT_PIN_NOTOWN.md` §11.
   > - **Review-fix update (2026-10-20, mt-xp4 NO-GO, `docs/perf/B4_MT_PIN_NOTOWN.md` §11):** второй ревью (СТОП-находка) запретило lazy Box навсегда (реентрантная аллокация внутри free + детлок fallback-LockGuard, `realloc.rs:512` → `fallback.rs:539`). Решающий замер mt-xp4 (R30-8): hit-rate СУЩЕСТВУЮЩЕГО R1 TLS-кэша на реальных larson/mstress T=2/T=4 = 0.9992–0.9998 (≥0.95), потери на промахах — максимум 0.0104% Ir/op (ОЦЕНКА по измеренной частоте промахов и измеренной цене 830 Ir) — потери на промахах существующего R1-кэша пренебрежимы (довод о потерях, НЕ «кэш не нужен»: X-pin экономил цену ПОПАДАНИЯ — главное основание NO-GO теперь потолок выгоды, см. Status/Current выше). **Вердикт изменён на NO-GO**: все X-pin src-правки откачены к `2730d02a` побайтово (`git diff 2730d02a -- src tests` пуст, diff-хэш `61bc39ed…`); `heap_route_pin_cache.rs`/`tests/b4_xp_heap_pin_cache.rs` удалены; r34_18: 7872/9208 Б ≤ 9216; Loom 4+2 зелёные; clippy PER_PR_ROWS зелёные; verify-*.mjs зелёные (кроме evidence-registry). Честный механизм evidence-registry RED: верификатор сравнивает src-scope строк с committed HEAD = `f0c0c623`, который ещё СОДЕРЖИТ X-pin src (M/D относительно `2730d02a` — это расхождение HEAD↔рабочей копии, а не «тот же RED на 2730d02a»); поэтому 9 evidence-src-stale RED-строк (R4a-01/02/05, R4c-02/03/05/06/07/09) объясняются содержимым HEAD, а проверка «совпадает ли с базой» будет валидной только ПОСЛЕ коммита оркестратором. Бюджет 9216 на месте, подъём не потребовался.
   > - **Next trigger:** переоткрыть можно только с НОВЫМ замером (новый сырой лог с идентичностью источника) и решением владельца о budget/безопасности (например, легального HeapSlot-доказательства); см. §11 `docs/perf/B4_MT_PIN_NOTOWN.md`.
   > - **Evidence:** `docs/perf/_raw_b4_mt_xp4_tls.log` (mt-xp4v3: `set -euo pipefail`, tee внутри WSL, конфигурационные строки `steps=… workload=… T=…` и identity-строки вычислены скриптом — sha256 tar-файла и файла пробы); `docs/perf/b4_mt_probes/` (исходники проб и обёрток + README с полной воспроизводимостью); `docs/perf/B4_MT_PIN_NOTOWN.md` §11; `scripts/b4_mt_pin_notown_table.mjs` (таблица mt-xp4: hit/miss ИЗМЕРЕНО, потолок выгоды и цена промахов ОЦЕНКА); `docs/perf/B4_MT_PIN_NOTOWN_summary.csv` (строки `xp4_*`, `verdict_x_pin=NO-GO`).

---

### A117

*Back-link: `docs/perf/OPEN_ITEMS.md` § "Recently resolved" (one-line pointer;
item 117 removed from the main index). Former inline card byte-preserved
below, followed by the closure record.*

117. **B1-D depot prototype (K full magazines per class) — measured, production pending owner budget decision.** (Filed 2026-10-25, branch `b4-ablate`@734dd363, report copied to main.)
   > **Current state**
   > - **Status:** GO at the DP-5 gate (2026-10-26, attempt 2; attempt 1 NO-GO on bulk16k, fixed by gating the cold depot calls); DP-6 (PR, CI, merge) pending. Production code: branch `b4-depot`.
   > - **Current verdict:** production depot net of null (20 processes × 2000 blocks): bulk64 faster 1.778×, churn64 1.481×, churn16 1.278×, larson 1.099×, pair16/pair64 1.004×/1.003× faster, bulk16k 1.008× faster, no kernel slower; vs mimalloc bulk64 0.445 → 0.778, churn64 0.555 → 0.748 (t_mi/t_sefer; mimalloc still faster on 9/11).
   > - **Next trigger:** DP-6 — PR from `b4-depot`, CI green on the landing SHA (incl. Miri/Kani/Loom depot rows and the EV-1 reverify of R-Ph3a-native), then close this card.
   > - **Evidence:** `docs/perf/B1_DEPOT_PRODUCTION_GATE.md` (+ `_summary.csv`, `b1_depot_gate/`), `docs/design/2026-10-26-depot-design.md`, `docs/perf/B1_DEPOT_PROTOTYPE.md`.

   > **Closure (2026-10-26):** CLOSED — GO, shipped as `perf(runtime)`. PR #100 (`b4-depot` → `main`) merged; landing SHA `02b1f14426d33656980fcf3b1e98e383b81eb061`, CI run 40369754081 success (57 jobs), PR head `d7c69f8b` green on 66 checks incl. Miri SB/TB depot rows, Kani `depot_proofs` and the Loom depot model. The depot made 25 evidence rows src-stale (R-Ph3a-native, R-Ph3b, R4a/R4b/R4c, R6a-M8); all 25 were reverified through the EV-1 runner (run 40351392508, E0 PASS at `54cc330a`) in the same PR. Not measured: the depot's RSS/commit cost (8 KiB of pointers per slot, +512 KiB virtual per 64-slot chunk — ОЦЕНКА by layout, not a measurement). Related open question: item 113 (D0, K=4) is subsumed by the depot but awaits the owner's formal closure.

---

### A118

*Back-link: `docs/perf/OPEN_ITEMS.md` § "Recently resolved" (one-line pointer;
item 118 removed from the main index). Former inline card byte-preserved
below, followed by the closure record.*

118. **[A] B1 — single-pass flush runs + cold full-magazine free tail: GO, shipping `perf(runtime)`.** (Filed 2026-10-26, `docs/perf/B1_FLUSH_FREE_GATE.md`.)
   > **Current state**
   > - **Status:** GO by pre-registration (`docs/perf/b1_flush_free/B1_PREREG.md`); code in the same PR as this card (`07fe2907`). Close after CI is green on the landing SHA.
   > - **Current verdict (ИЗМЕРЕНО, J1′ v2 ablation net of null, 20 processes × 2000 blocks):** b1ac faster on 9 of 11 kernels, slower on none — bulk16k 1.091×, pair_rt 1.044×, pair16 1.040×, pair64 1.039×, churn16 1.048× (null imprecise), churn64 1.037×, churn1024 1.026×, churn256 1.017×, larson 1.017×; bulk64 and vec512 equal. Callgrind bulk 64 B: 303.7 → 287.9 Ir per alloc+free pair (free −6.0, flush −9.8). Against mimalloc (main judge, `07fe2907`): sefer faster on pair_rt 1.446×, larson equal (CI has 0), mimalloc still faster on 8 of 11 (bulk16k 2.187×, churn16 1.720×).
   > - **Next trigger:** after landing — close this card; the next bulk targets are the drain (`try_drain_freelist_batch`, 63.1 Ir/pair) and the per-refill sidecar checks (U31).
   > - **Evidence:** docs/perf/B1_FLUSH_FREE_GATE.md, docs/perf/B1_FLUSH_FREE_GATE_summary.csv, docs/perf/B1_FLUSH_FREE_GATE_summary_callgrind.csv, docs/perf/b1_flush_free/, scripts/b1_flush_free_gate_report.mjs, tests/b1_flush_run_accounting.rs.

   > **Closure (2026-10-27):** CLOSED — GO, shipped as `perf(runtime)`. PR #102 (`b1-flush-free` → `main`) merged; landing SHA `18adf60256b600691774b49a91c393f7fce5a4d1`, CI run 40420170627 success; PR head `2df24be3` green (CI run 40398861188). B1-c made R-Ph3b src-stale (`dealloc_own_base.rs`); reverified through the EV-1 runner (run 40390357161, E0 PASS at `d69137ce`) in the same PR. Not measured: MT kernels (remote frees) and RSS — B1 changes no storage.

---

### A120

*Back-link: `docs/perf/OPEN_ITEMS.md` § "Recently resolved" (one-line pointer;
item 120 removed from the main index). Former inline card byte-preserved
below, followed by the closure record.*

120. **[A] B2 — one-pass freelist drain: GO, shipping `perf(runtime)`.** (Filed 2026-10-27, `docs/perf/B2_DRAIN_GATE.md`.)
   > **Current state**
   > - **Status:** GO by pre-registration (`docs/perf/b2_drain/B2_PREREG.md`); code in the same PR as this card (`dbf4f3b0`). Close after CI is green on the landing SHA.
   > - **Current verdict (ИЗМЕРЕНО, J1′ v2 ablation net of null, 20 processes × 2000 blocks):** faster on 7 of 11 kernels, slower on none — churn1024 1.133× (null imprecise), churn256 1.062×, bulk16k 1.036×, churn64 1.018×, churn16 1.016×, larson 1.014×, pair_rt 1.003×; pair16, pair64, bulk64, vec512 equal. Callgrind bulk 64 B: drain 63.1 → 53.9 Ir per alloc+free pair (total 287.9 → 278.7). Against mimalloc (main judge, `dbf4f3b0`): sefer faster on pair_rt 1.437× and vec512 1.182×; mimalloc faster on 9 of 11 (bulk16k 2.104×, churn16 1.664×). Contract change on the spill-OOM path only (refusal after the first block → short drain).
   > - **Next trigger:** after landing — close this card. Remaining bulk/churn gap: free 68 + 7, flush 48.3, drain 53.9, alloc 42.3 Ir/pair vs mimalloc ~126 total; per-refill sidecar checks (U31).
   > - **Evidence:** docs/perf/B2_DRAIN_GATE.md, docs/perf/B2_DRAIN_GATE_summary.csv, docs/perf/B2_DRAIN_GATE_summary_callgrind.csv, docs/perf/b2_drain/, scripts/b2_drain_gate_report.mjs, tests/r11_p3_small_sidecar_preflight.rs.

   > **Closure (2026-10-27):** CLOSED — GO, shipped as `perf(runtime)`. PR #105 (`b2-drain-prod` → `main`) merged; landing SHA `7fdf1768384a91a961aa0ba427f6a580693512e2`, CI run 40448993969 success; PR head `debf46c5` green (CI run 40437573502, incl. Miri core/fastbin, the hardened tier and all-features). B2 made R-Ph3a-native src-stale (`alloc_core_small_impl.rs`); reverified through the EV-1 runner (run 40432408954, E0 PASS) in the same PR. A hardened-only defect found during the PR (the Floyd slow pointer re-validated already-issued blocks) was fixed before landing; the cycle death tests stay green. Not measured: MT kernels with remote frees and RSS — B2 changes no storage.

---

### A90

*Back-link: `docs/perf/OPEN_ITEMS.md` § "Recently resolved" (one-line pointer;
item 90 removed from the main index). Former inline card byte-preserved
below, followed by the closure record.*

90. **[A] U31 (R6-PF-2) — owner-side deferral of the routed discovery scan's sidecar drains: v2 GO, shipping `perf(runtime)`.** (Filed 2026-10-15, round-6 src review; U31 gate 2026-10-27, `docs/perf/U31_SCAN_BACKOFF_GATE.md`.)

   > **Current state**
   > - **Status:** GO by pre-registration (`docs/perf/u31_scan_backoff/U31_PREREG.md`, amendments 1–3) for v2; code in the same PR as this card (`e25e7729`). Close after CI is green on the landing SHA. v1 (`37bf5a10`, window after one empty scan, 1/8) was NO-GO on threshold 5 (MT peak RSS 1.094 [1.028, 1.163] over 100 quads).
   > - **Current verdict (ИЗМЕРЕНО, base main `29b82b7d`):** growth16 n=131072 Ir 102 833 374 → 27 271 824 (faster 3.771×; vs mimalloc slower 2.232×, was 8.42×); time over 100 ABBA process quads faster 2.932× [0.338, 0.347] (alloc loop 4.956×); J1′ v2 ablation net of null — no kernel past its threshold (bulk64 +0.83 %, bulk16k +0.67 %; larson imprecise, its 40-process replication −0.54 % [−1.16, +0.06]); MT `ph6b_mt_ab` no cell slower, larson T8 faster 1.072×, mstress T8 1.045×; MT peak RSS 0.975 [0.935, 1.019], growth16 1.001, segments 10 = 10. Oracle: discovery drains 8192 → 128 (deferred 8064), words 8 390 656 → 34 287. No producer, atomic or `unsafe` change, so no new loom/kani model: a deferred drain only leaves a published word for a later owner drain (liveness pinned by `tests/u31_sidecar_defer_window.rs`).
   > - **Next trigger:** after landing — close this card. Remaining growth16 gap vs mimalloc (2.23× Ir): attribute the non-scan part of the refill/carve path.
   > - **Evidence:** `docs/perf/U31_SCAN_BACKOFF_GATE.md`, `docs/perf/U31_SCAN_BACKOFF_GATE_summary.csv`, `docs/perf/u31_scan_backoff/`, `scripts/u31_scan_backoff_report.mjs`, `tests/u31_sidecar_defer_window.rs`; trigger — `docs/perf/B4_U31_TRIGGER.md`; origin — `docs/agent_reviews_round6/performance_review.md` R6-PF-2.

   > **Closure (2026-10-27):** CLOSED — v2 GO, shipped as `perf(runtime)`. PR #108 (`u31` → `main`) merged; landing SHA `6e64d47c45f2bbebf44af4924091a829022aac32`, CI run 40487577871 success; PR head `8a95cb93` green (31 checks, incl. Miri, loom, kani, TSan). U31 made R-Ph3a-native, R-Ph3b and R4c-08 src-stale; reverified through the EV-1 runner (run 40471983792, E0 PASS) with receipts in the same PR. Remaining growth16 gap vs mimalloc (2.23× Ir) is outside the scan: carve and flush (task U32).

### A130

*Back-link: `docs/perf/OPEN_ITEMS.md` § "Recently resolved" (one-line pointer;
item 130 removed from the main index). Former inline card byte-preserved
below, followed by the closure record.*

130. **[A] G1-K7 — budgeted depot overflow above the K5 floor (default 1 MiB per heap; the shippable form of item 129): ships under the owner's exception to rule 2a (Addendum 7); rules 3–5 gate the merge.** (Filed 2026-10-29, `docs/design/2026-10-28-depot-budget-design.md`; pre-registration and verdict `docs/perf/b4_ablate/G1_K7_PREREG.md` (Addenda 6–9), `docs/perf/b4_ablate/G1_K7_A6_VERDICT.md` on `g1-k7-meas`.)
   > **Current state**
   > - **Status:** OPEN `[A]` — rule 1 holds, rule 2a fails on pair16/pair64 and is waived for v5 only by the owner (Addendum 7: «правило не снято. Тут просто разумное исключение. Трейдоф в нашу пользу»), rule 3 (RSS) PASS; rule 4 (iai against K5 `2bc830cc`, gate-run on PR #128) pending; PR #128 not yet merged.
   > - **Current verdict (ИЗМЕРЕНО, v5):** run 2 (16 runs, t_mi/t_sefer) bulk16k K7/K5 1.675 (0.496 → 0.831), churn64 1.081, churn1024 1.047, no run-2 loss; run 1 GL1 bulk64k −9.88 %, GL2 bulk16k_32 −26.82 %; run-1 losses pair16 E_v +0.62 % [0.47, 0.73], pair64 +0.73 % [0.61, 0.79] (D > 0). Run 3 RSS: no loss at E = 0 / 512 KiB / 1 MiB / 2 MiB on W1–W5 and W4; v5 over K5 at most +284 KiB (allowance 2312 KiB), ≤ 60 KiB after thread exit.
   > - **Next trigger:** rule 4 iai result; GO → `bench:table` refresh, README measurements, merge #128 as `perf(runtime)`, card to resolved, then the Kani follow-up PR (`g1-k7-kani`, И-O1/И-O2).
   > - **Open sub-item (C.2):** an overflow reload skips the segment refill, and with it the Small remote-free discovery that runs there (`src/registry/heap_core/alloc/hot.rs`, refill paths); every 8th overflow reload runs only the bounded Large-sidecar check (`depot_paths.rs`, `reload_overflow`). Long overflow reload series can delay Small remote-free reclamation (latency/RSS, not a leak). Fix only on a measured effect.
   > - **Evidence:** `docs/perf/b4_ablate/` (prereg, verdict, `a6/` logs, CSVs, raw manifest, `a6/run3/`), tags `archive/g1-k7-meas`, `archive/g1-k7`; tests `tests/g1_k7_depot_overflow*.rs`.

   > **Closure (2026-10-29):** CLOSED — shipped as `perf(runtime)` via PR #128 (squash landing `9fd4c9fb5c15093de79678075138a402beca8670`, main CI run 40921322531). Rule 1 held; rule 2a (pair16 E_v +0.62 % [0.47, 0.73], pair64 +0.73 % [0.61, 0.79]) and rule 4 (dealloc_flush_all_tcache_16b +430, seg_cycle_decommit_256k +421, multiseg_cold_256k +157, cold_alloc_only_256x16b n/2n/4n +31/+87/+151, realloc_grow +48, medium_class_dealloc_churn_16b +25 Ir after the bootstrap proxy) failed and were each waived by the owner for v5 only, after the full trade-off table (Addenda 7 and 10); rule 3 (RSS) passed (at most +284 KiB, ≤ 60 KiB after thread exit); rule 5 evidence in run 3 and P3/P4. iai A/B: gate-run CI run 40901604462 (`docs/perf/b4_ablate/a6/run4/`). Follow-ups: the Kani harnesses И-O1/И-O2 (branch `g1-k7-kani`), the fixed costs (flush-all, segment release, per-heap bootstrap, segment-refill check) and sub-item C.2.

---

### A162

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 162.*

**Card 162 — superseded Update lines (moved from OPEN_ITEMS.md on 2026-12-19).** The lines below are byte-identical to the lines that previously sat inline under item 162 in `docs/perf/OPEN_ITEMS.md` (including the superseded card-body Status / Current-number-or-verdict / Next-trigger / Evidence lines they replace); they were relocated verbatim, nothing reworded. Lines still relied on by the current card (P606 slots 1-2, P607 design, historical pre-P429 evidence) remain in `OPEN_ITEMS.md`.

   > - **Update (2026-12-16, task #476, P463 slot executed, measurement-only):** run `49735298774`, immutable measured slot commit `a3765bc0bae63d7d19370f369c56d51309eebda4`, based on main source `3c16a95c4681af3742a114990db53f79f488fa83`; 10 reps/arm. Generated medians: corrected judge time 44,210.8245 ns/op (`sefer`) vs 12,620.6295 ns/op (`mi`); judge system time 420 ms vs 70 ms; whole-judge `user_ms` 80.0 vs 60.0 and `faults` 203,928.0 vs 1,091.5; initial-wave minor faults 73,052 vs 594 and first-replacement minor faults 68,855.5 vs 257. Generated system-time-difference / corrected wall-gap is 350,000.0/327,716.7 µs = 106.80%, descriptive only across different boundaries. `phase_status=VALIDATED`, `address_status=BLOCKED_UNKNOWN_TRACE`, `causal_decision=NONE`; no address/cache attribution or repeat-touch share. Archive-derived RSS medians (bytes; MiB in report) and phase sums: sefer `peak_rss` 2,036,736,000 bytes (1,942.3828 MiB), `end_rss` 593,412,096 (565.9219 MiB), `anon_huge_peak` 1,289,748,480 (1,230.0000 MiB), `anon_huge_end` 360,710,144 (344.0000 MiB); `anon_huge_peak/peak_rss` = 63.32% (1,289,748,480 / 2,036,736,000 bytes). Sefer replacement-phase fault share = 1,307,541 / 2,038,066 = 64.16%; system-time share = 2,487,655 / 4,154,300 µs = 59.88%. Numerators sum the five replacement intervals across ten reps; denominators sum all eight phase intervals across ten reps. These phase sums are distinct from whole-process judge `faults`/`kernel_ms` medians. Status remains OPEN; runtime/defaults unchanged. See report, generated CSV, digest, archive, and manifest below.
   > - **Evidence (task #476, P463):** report `docs/perf/p463/P463_RESULTS.md`, generated CSV `docs/perf/p463/P463_RESULTS_summary.csv`, digest `docs/perf/p463/p463_results_digest.py`, archived raw artifacts `docs/perf/p463/results/p463-large_dense.tar.gz`, and manifest `docs/perf/p463/results/manifest.json`.
   > - **Update (2026-12-16, task #475, owner decisions #382/#383/#385 under the owner rule of 2026-12-16 ("try everything; a change that wins on one parameter and loses on another ships as a user flag; decide the remaining questions yourself")):** every measured large_dense lever that wins on one parameter and loses on another stays an opt-in user control and no default changes: `huge_page_block_min_bytes` (#382, P415: 4/2 MiB minimum faster on `large_dense` but slower and +99/+153 MiB peak RSS on `large`), `huge_page_realloc_min_bytes` (item 161, closed), feature `large-cache-idle-release` (#383, P416/P422) and feature `large-dense-levers` (P429: prefault dense 0.936, sparse 3.545). The P463 phase-accounting slot is authorized by the same rule and was dispatched as CI run `49735298774` (task #476, throwaway branch `p599-p463-slot-20261216` off main `3c16a95c4`); its results update this card. Item status stays OPEN: no lever reaches parity with `mi`.
   > - **Update (2026-12-16, task #480, P600 — authorized stack measurement preregistration; design/slot/reducer only, not measured or dispatched):** P600 preregisters a controlled stack of existing opt-in levers; it makes no product/default change and does not supersede P429/P415/P381 evidence. Item 162 remains OPEN, with the current measured verdict and next trigger unchanged. Design: `docs/perf/P600_STACKED_DENSE_LEVERS_DESIGN.md`; manual-only slot: `docs/perf/p600/p600_slot.yml`; strict reducer: `docs/perf/p600/p600_slot_tools.py`.
   > - **Update (2026-12-16, task #480, P600 slot measured — measurement-only, runtime/defaults unchanged; Status stays OPEN):** the second real slot run is CI run `49799437616`, slot commit `77708ca03995f21eb0ca77597a85ba249c04532b` (parent `9b060e98c`, head of PR 570 at dispatch; one-shot branch `p604-p600-slot2-20261216`, never merged); the first run `49778679415` stopped on a format error and contributes no numbers. Reduced with the post-run reducer `051f8283841ff034639c9b50ee2b71f7f4cea36d`; report `docs/perf/P600_STACKED_DENSE_LEVERS_RESULTS.md` with generated tables, digest `docs/perf/p600/p600_results_digest.py`, generated CSV `docs/perf/p600/P600_RESULTS_summary.csv`, archives + manifest `docs/perf/p600/results/`. Dense `large_dense` (Xeon Platinum 8573C; one host per scenario, guard CPUs differ): all three stacks meet the ≥5% win criterion vs `sefer` (20/20 clean pairs, upper CI ≤ 0.95: stack A 0.894388, B 0.844761, C 0.836428) but none reaches `mi` parity (upper CI > 1.10: 1.497550/1.407350/1.394350). Controls pass on `large_dense` and `wild`; `large` and `phase` controls fall outside [0.98, 1.02] → their timing verdicts are UNKNOWN per preregistration. Every stack/sefer guard CI on `large`, `wild`, `phase` is "price, remains flag". Memory dual rule (ratio > 1.10 AND delta > 64 MiB) breaches only on sparse `large` (prefault + all stacks); no dense breach. Additivity contrast is nonzero on `large_dense`/`large`/`wild` and spans 0 on `phase`; per-arm mechanism oracles: prefault accepted == eligible with 0 refusals, stack C independent P381 == P481 prefix hits, retention accounting ACTIVE for all stack reps except `wild` stack A (UNKNOWN); `phase` never exercises THP advice. The dense gap to `mi` remains, so item 162 stays OPEN; **next trigger: round 2 without prefault — arms `sefer_cache2g`, `sefer_thp2_cache2g`, plus the used-prefix lever; design to be produced separately** and must reference this report without reusing its host pairing.
   > - **Update (2026-12-16, task #481, P601 design + manual-only slot — measurement-judge arms plus design/manual slot/tools preparation; PREPARES the round-2-without-prefault measurement and does NOT claim it ran; no allocator runtime (`src/**`/`crates/**`) or default changed, no measurements, no dispatch, no closure; Status stays OPEN):** the round-2 design named by the P600 next trigger is preregistered as `docs/perf/P601_DENSE_NO_PREFAULT_DESIGN.md` (question, exact arms `sefer`, `sefer_control`, `sefer_thp2`, `sefer_cache2g`, `sefer_thp2_cache2g`, `sefer_thp2_cache2g_prefix`, `sefer_stack_b` (P600 stack B, retained unchanged as bridge), `mi` in exact order; scenarios `large_dense` primary plus `large`/`wild`/`phase` guards, one job/host per scenario, fail-fast false; 20 clean + 5 diagnostic reps with ABBA; separate clean/diag CARGO_TARGET_DIRs outside the artifact OUT). Preregistered criteria: dense parity vs `mi` upper ≤ 1.10; ≥5% win vs `sefer` upper ≤ 0.95; guards upper vs `sefer` ≤ 1.00 else exactly "price, remains flag"; memory breach only if ratio > 1.10 AND delta > 64 MiB; `sefer_control`/`sefer` interval entirely [0.98,1.02] else timing UNKNOWN; additivity `log(thp2_cache2g)−log(thp2)−log(cache2g)+log(sefer)`; THP advice required > 0 for THP-enabled arms in `large_dense`/`large`/`wild` and exactly 0 in `phase`. Manual-only disposable slot `docs/perf/p601/p601_slot.yml` (docs tree only, never wired into `.github/`; no nested heredoc Python — all Python invoked as committed scripts; host identification uses grep/sed, no awk). The paired reducer and offline emulator artifacts `docs/perf/p601/p601_slot_tools.py` and `docs/perf/p601/p601_shell_emul.py` are now present: their synthetic-fixture selftest and archived-P600-format validation checks passed. Nevertheless the slot remains unrun and NOT dispatchable without manual owner action. This entry records preparation only: P601 has not been run, contributes no numbers, and does not alter the measured verdict, next trigger, or any historical narrative above.
   > - **Update (2026-12-16/17, task #481, P601 slot measured and results archived — measurement-only, runtime/defaults unchanged; RESULT UNDER FLAG, no default change; Status stays OPEN):** the round-2-without-prefault slot ran as CI run `49927553310` (slot commit `282e3548a51ab8a5bad74477743bdf15a14c1248`, source tree `4c181174f49f7b577781b9c7032018908bea0f28`, measured 2026-12-17); the first dispatch, run `49908764115` (slot commit `6d30e7c54a4d460f97be2a068d2b431b17aca582`), failed in the reducer with `missing thp_config` because the judge list omitted two arms — fixed in PR 575, and its data contributes NO mechanism evidence. Each scenario ran on a DIFFERENT host/CPU class (`large_dense` AMD EPYC 7763 Azure, `large` Intel Xeon 6975P-C AWS, `wild` Intel Xeon 6975P-C AWS on a different VM, `phase` AMD EPYC 9V45 Azure), so no cross-scenario comparison is valid. Controls pass on `large_dense`/`large`/`wild`; `phase` control CI [0.978665, 1.061167] leaves [0.98, 1.02] → ALL `phase` timing verdicts UNKNOWN (its memory stays valid). Dense `large_dense`: all five P601 arms win ≥5% vs `sefer` (uppers ≤ 0.95: thp2 0.840339, cache2g 0.883814, thp2_cache2g 0.749627, thp2_cache2g_prefix 0.744857, stack_b 0.738311) but NONE reaches `mi` parity (derived arm/`mi` uppers ≈ 2.43–2.91, far above 1.10) — the dense gap to `mi` remains, so item 162 stays OPEN. Guards: `sefer_cache2g` on `large` is within guard [0.863562, 0.911627]; every other arm on `large`/`wild` is "price, remains flag". Memory dual rule: exactly ONE breach anywhere — `large` × `sefer_stack_b`, ratio 1.262713, delta +351854592 bytes (+335.554688 MiB), both parts hold; no breach on any non-prefault arm in any scenario. Activation oracles: cache retention ACTIVE in all reps for cache2g arms, THP advice > 0 for thp2 arms in `large_dense`/`large`/`wild` and exactly 0 in `phase`, prefault eligible == accepted with 0 refusals and prefix hits > 0 where the diagnostics are active, prefault/prefix verified OFF on all non-stack/non-prefix arms. Additivity of thp2 × cache2g on `large_dense`: mean log contrast +0.0092790052, CI [−0.000176652059, +0.0187346625] — spans 0, consistent with additive. Owner rule of 2026-12-16 applied strictly to the data: `sefer_cache2g` (dense win, `large` within guard, no memory breach) qualifies as a user profile; the thp2 stacks win more dense time but pay guard time on `large`/`wild` — user flags; no default change. Report `docs/perf/P601_DENSE_NO_PREFAULT_RESULTS.md` (all tables inside GENERATED digest markers), CSV `docs/perf/P601_DENSE_NO_PREFAULT_RESULTS_summary.csv`, digest `docs/perf/p601/p601_results_digest.py`, archives + manifest `docs/perf/p601/results/` (p601-{large_dense,large,wild,phase}.tar.gz + manifest.json), design `docs/perf/P601_DENSE_NO_PREFAULT_DESIGN.md`; PRs 573 (design/slot, task #481) and 575 (judge-list fix).
   > - **Update (2026-12-17, replicate):** see `docs/perf/P601_REPLICATE_RESULTS.md` (measurement-only re-run of the same slot on different hosts; package `docs/perf/p601/results_run2/`, generated CSV `docs/perf/P601_REPLICATE_RESULTS_summary.csv`). Dense wins and the `large` protection confirmed; `wild`/`phase` replicate timings UNKNOWN; no `mi` parity — current state and trigger above.
   > - **Update (2026-12-17, task #486, P602 attribution — archive-only analysis, no new measurements, no runtime change; Status stays OPEN):** the residual `large_dense` sefer-vs-mimalloc gap was attributed from the two EXISTING P601 archive packages (first run 49927553310, AMD EPYC 7763; replicate 49977963216, Intel Xeon Platinum 8573C) by `docs/perf/p602/p602_attribution_digest.py` (stdlib-only, in-memory tar reads, sha256-verified against both manifests, fails closed on missing records/NaN/sha mismatch). Verdict (OBSERVATION, whole-process diagnostics, n=5, hosts unpaired, CPU-time clock-tick granularity on `user_ms`/`kernel_ms`): the residual cost is dominated by the KERNEL/PAGE-FAULT class on BOTH hosts — the kernel share of the arm-vs-`mi` whole-process delta exceeds the user share for every sefer-family arm, the user share stays small, and the diagnostic fault medians of the lever arms are far above `mi` while the base arms `sefer`/`sefer_control` carry the largest fault medians on `large_dense` (on `large`/`wild`/`phase` the largest fault medians belong to `sefer_stack_b`; per-arm values in the report's GENERATED `q1` block) (no hand-computed ranges here; exact min–max per run and per arm group — five lever arms vs the base arms, each with named numerator/denominator — are in the GENERATED `ranges` block of the report, per-arm values in its GENERATED `q1`/`q2`/`q3` blocks). This is consistent with P463's prior phase breakdown, which itself declines attribution (`causal_decision=NONE`). The data do NOT support choosing one specific next lever experiment (the counters locate the cost class but cannot discriminate between the THP-threshold, cache-budget, prefix, or prefault-populate levers within the sparse-scenario memory rules), so the **Next trigger line above is UNCHANGED**. Report `docs/perf/P602_DENSE_RESIDUAL_GAP_ATTRIBUTION.md` (all tables inside GENERATED digest markers), CSV `docs/perf/P602_DENSE_RESIDUAL_GAP_ATTRIBUTION_summary.csv`, digest `docs/perf/p602/p602_attribution_digest.py`.
   > - **Update (2026-12-17, task #487, P603 THP-backing design — design/docs only, no measurement, no runtime change; Status stays OPEN):** `docs/perf/P603_DENSE_THP_BACKING_DESIGN.md` preregisters the CHEAPEST experiment: the judge's EXISTING diagnostics (D1 `tail_census` and the D6 host-THP reader, `tail_diag.rs:77-93` and `:524-528`/`:530-553`, gate `G1_TAIL_DIAG=1`) on the arms P404 never census-measured (`sefer_thp2`, `sefer_thp2_cache2g`, `sefer_thp2_cache2g_prefix`, `sefer_stack_b` — P404 §1 measured only `b`=`sefer`/`cache2g`=`sefer_cache2g`/`mi`, P404:12; `sefer` and `mi` run in-slot as comparators — 6 arms × 5 diagnostic reps, one host, `large_dense` only, no timing claims, zero judge-code change; a minimal D1 flag-conditional-Rss extension in `tail_diag.rs` is a registered FALLBACK only), with an executable `rss_gap_pct` oracle (P404:39 pattern: ≤ 5% in every rep; committed medians 0.008% / 0.007% / 0.001%) and a decision table PARAMETERIZED BY HOST MODE (P303:11/:15 the shipped pin is neutral under `madvise` except `large` 1.018 [1.004; 1.033] and was never measured on dense; P316:10 under `always` a 2 MiB minimum restores the wild 123 → 1126 MiB regression; "lower min_bytes" is already measured — P353/P415/P601 thp2 arms). Stated explicitly: `p381_cache_hits` median 0 for `sefer_thp2` (P602 GENERATED `q1`) is a NOT-INSTRUMENTED counter (`diag.rs` `_ => 0` for `Arm::SeferThp2`), not a measurement of zero cache hits; identical `seg_reserved` (226, 204–234) for `sefer`/`sefer_control`/`sefer_thp2` is a descriptive association, not proof. Variant A (no new code) resolves host-mode gating, row e and a bin-level a1 (intra-run — `sefer` runs in the same slot); rows b/c/d and the Rss-weighted a1 need Variant B (aggregate bins carry no flag-keyed Rss/AnonHugePages, `tail_diag.rs:152-157`). **Next trigger above is unchanged; P603 §9 holds the host-mode-parameterized decision table.**
   > - **Update (2026-12-17, task #488, P603 results — measurement-only, runtime/defaults unchanged; verdict row e TRIGGERED; Status stays OPEN):** the P603 Variant A slot ran as CI run `50117621614` (slot commit `56a2a445a6df610449c1e363d6d278d0005fef36`, parent `origin/main` `72fa3ac5d` (differs from the parent only by the carrier workflow copy; recorded tree `6c1f34034e46830415100eaae4b1891fe4ee05a8` is the SLOT-COMMIT tree, not the origin/main tree), one host AMD EPYC 7763 Azure VM `runnervmee2he`, kernel Linux 7.0.0-1024-azure, `ubuntu-latest`, carrier `p656-p603-run1-20261217`, archive tag `archive/p656-p603-run1-20261217`), all steps of the single job succeeded (CI run `50117621614`, conclusion success); archived by `p603_results_digest.py --pack` (manifest `identity` block extended manually post-pack; a re-`--pack` would drop those keys) as `docs/perf/p603/results/p603-large_dense.tar.gz` + `manifest.json` with byte-sidecars in `docs/perf/p603/results/` (no binaries; the seven text sidecars pinned by `docs/perf/p603/results/sidecars.sha256`). D6 recorded `enabled=madvise`, `defrag=madvise` in every record; the D5 `rss_gap_pct` oracle passed in every rep (worst arm median 0.008%). Digest verdict (GENERATED `decision_table`): **row e TRIGGERED** — no dominant non-THP bucket on any thp arm (top bucket `ge_16mib` carries only 44.0/48.7/48.8/48.0% of non-THP Rss, each below the preregistered 0.50); **a1 NOT SUPPORTED at bin level (0/4)** — the `4_8mib` nh-pin population vanished under the thp arms (nh 91 → 0); **a2/b/c/d UNDECIDABLE-under-Variant-A**. Descriptive (report, GENERATED `d1_bins`): total non-THP Rss `sefer` 760384 KiB vs 561260/591976/577056/601156 KiB on the thp arms, `mi` 316 KiB; residual spread across bins ≥ 4 MiB. Report `docs/perf/P603_DENSE_THP_BACKING_RESULTS.md` (all tables inside GENERATED digest markers), CSV `docs/perf/P603_DENSE_THP_BACKING_RESULTS_summary.csv`, digest `docs/perf/p603/p603_results_digest.py`. Next trigger unchanged: a resolving slot needs per-VMA records (Variant B §7.3, own preregistration); Variant A is NOT to be repeated; item stays OPEN (the dense gap to `mi` is not the subject of this diagnostic).
   > - **Update (2026-12-18, task #490, P604 results — measurement-only, runtime/defaults unchanged; preregistered §8 verdict none-dominant TRIGGERED; Status stays OPEN):** the P604 Variant B slot ran as CI run `50183747233` (slot commit `a6c0f34a71bf14e40e317db956bdded1726660cd`, source `origin/main` `a614529bc`; SLOT-COMMIT tree `138c101f32cd4fbe2fab8f861e485a2f5298efe8` and SOURCE tree `9ca9c60ca4fb2cb201b06938589ae745ec815e2c` recorded separately; Intel Xeon 6975P-C AWS host — a DIFFERENT host class than the P603 slot, so cross-slot numeric comparison is context only; 6 arms × 5 diagnostic reps, no timing). The preregistered per-VMA cross-table attributes the thp arms' non-THP residual ENTIRELY to the no-flag class: class `none` = 100.00% of non-THP Rss on all four thp arms (total non-THP Rss medians 542568 / 562160 / 544940 / 562144 KiB), `nh` 0.00%, `hg` ≈ 0 (20 KiB = 0.00%), THPeligible = 0, dual-flagged 0; K examples (median rep) are large anonymous no-flag VMAs, start/size multiples of 2 MiB, immediately after an hg VMA, partially resident; `sefer` is nh-dominant (74.18% of 726732 KiB); `mi` 320 KiB with a 1 GiB hg VMA fully huge. Decision table: none-dominant TRIGGERED (4/4 ≥ MIN_ARMS = 2, DOMINANT_SHARE 0.50); hg/nh/tie NOT TRIGGERED. All §7 oracles passed in every rep; the archive digest byte-matches the slot's Digest step output except the expected `Data source:` line. Report `docs/perf/P604_DENSE_THP_VMA_DETAIL_RESULTS.md` (all numbers inside GENERATED markers), CSV `docs/perf/P604_DENSE_THP_VMA_DETAIL_RESULTS_summary.csv`, digest `docs/perf/p604/p604_results_digest.py`, archive + manifest `docs/perf/p604/results/` (`p604-large_dense.tar.gz`, 31 members, no binaries; byte-sidecars pinned by `sidecars.sha256`). H8 (2 MiB-suffix truncation) and H10 (no-flag Large spans) are NOT separated at this resolution (design §4; K sizes/starts all 2-MiB multiples, so the suffix criterion is unreachable on this data). Next step CHANGED: first the code-reading task (Large paths without advice), then the candidate-lever pricing — see the updated Next trigger above. Status stays OPEN.
   > - **Update (2026-12-18, task #491, P605 Large advice-coverage code reading — code-read/docs only, no measurements, no runtime/default change; Status stays OPEN):** `docs/perf/P605_LARGE_ADVICE_COVERAGE_CODE_READING.md` maps every Large-span path (OBSERVED, file:line in the doc): MADV_HUGEPAGE is applied only to `[0, given)` of a FRESH Large reservation when `align < SEGMENT` (`given` = floor-to-2-MiB of the span), requests below the minimum (2 MiB on the thp arms) early-return with no advice and NO nh pin, the biased/NUMA paths apply no advice (unreachable in `large_dense`), and cache reuse/deposit changes no advice. The dominant producer hypothesis H1 — kernel-merged flag-less below-minimum 4 MiB mappings plus flag-less `[given, usable)` tails — is HYPOTHESIS: consistent with every P604 K-list row, unrefuted but not confirmed. Next step changed to P606 (see Next trigger).
   > - **Update (2026-12-18, task #492, P606 coverage-lever arms design — design/docs only, no measurements, no runtime/default change; Status stays OPEN):** `docs/perf/P606_COVERAGE_LEVER_ARMS_DESIGN.md` preregisters, before any data: arms `p606_u2`/`p606_u1m`/`p606_u256k`/`p606_p256k` (negative control) as minimal deltas on `sefer_stack_b`; two sequential slots — P601-machinery judge (paired 95% CI vs `mi`, n=20; time/memory) and P604-machinery smaps cross-table (n=5; mechanism); rules fixed: time parity upper 95% ≤ 1.10, memory breach ratio > 1.10 AND delta > 64 MiB, "residual disappeared" = class `none` ≤ 64 MiB AND share ≤ 0.10; no new runtime code needed.
   > - **Update (2026-12-18, tasks #493/#494, P606 implementation — judge arms + slot packages, no runtime/default change, `enabled.rs` untouched; Status stays OPEN):** the four judge arms (`p606_u2`/`p606_u1m`/`p606_u256k`/`p606_p256k`) and both slot packages are implemented and frozen per the design's §13 checklist, with errata to the preregistered text appended as Appendix D of `docs/perf/P606_COVERAGE_LEVER_ARMS_DESIGN.md` (slot-1 arm list is 8 arms including `sefer_control`; rule-(c)(2) share denominator is the whole cross-table Rss pool; the 2 GiB figure is the Large cache budget, not a THP-advice budget — THP budget 0, so no exhaustion confound); package `docs/perf/p606/` (slot 1 `p606_slot1.yml`, digests/rules/fixtures/emulator). Next trigger refined: slot 1 dispatches after the implementation PR merges, then slot 2 per §7.2 sequencing.
   > - **Update (2026-12-18, task #495):** attempt 1 of P606 slot 1 (CI run `50216147589`) was an INFRASTRUCTURE failure (fail-closed reducer on the record shape + phase activation oracle), fixed; re-dispatch follows.
   > - **Update (2026-12-17, task #489, P604 Variant-B design — design/docs only, no measurement, no judge-code change, no slot dispatched; Status stays OPEN):** `docs/perf/P604_DENSE_THP_VMA_DETAIL_DESIGN.md` preregisters the per-VMA follow-up to the P603 Variant A census: a cross-table in the `parse_smaps` fold of `examples/g1_wild_judge/tail_diag.rs` keyed D1 bin × flag class {hg,nh,none} (nh priority on dual flags, dual count a scalar) × THPeligible {0,1,unknown} (≤ 45 cells, sparse emission), values = VMA count, Σ Rss, Σ AnonHugePages, per-cell hg-class AnonHugePages==0 counter, plus a K=8…16 largest-non-THP-Rss example list (prev-hg descriptive only). The suffix of an advised span takes ONLY values {0, 2, 4} MiB (`alloc_core_large.rs:299-308,721-722`; `advise_fresh_large.rs:230-233`; `thp_advice.rs:23,45,65`), so suffix VMAs live only in the `2_4mib`/`4_8mib` bins whose whole non-THP Rss is ≤ ≈15% of the arm's non-THP Rss on the thp arms (P603 results:110,120,130,140 — printed shares 15.29/12.29/13.66/13.63%); a suffix-majority threshold ≥ 0.30 is therefore unreachable on the P603 data, bounded by the bin shares printed there (P603 results:110,120,130,140), and would trigger only through VMA merging (P303:12,124; P603 results:31,35). The design instead resolves P603 §9 rows b and d directly by an exhaustive three-class non-THP-Rss partition (shares sum to 1) under a preregistered majority rule (class ≥ 0.5 on ≥ 2 of 4 thp arms, `p603_digest_rules.py:40-42` pattern); `none` ≈ H8∪H10 (not separated at this resolution — split deferred to the K-list, suffix-size classification and a future advice-telemetry slot), `hg` ≈ H9, `nh` ≈ residual pin; THPeligible=0 stays descriptive with no threshold; a fail-closed `start >= prev_end` VMA-order check is required (current `tail_diag.rs` does not check it). Exact a1 wording everywhere: nh 0 (0–0) in every bin ≥ 2 MiB, `lt_2mib` nh = 2 (2–2) with Rss medians 140/332/88/292 KiB (P603 results:108,118,128,138). Judge edit confined to `tail_diag.rs` (864 lines, limit 1000, ≈115 of the 136-line headroom; `enabled.rs` exactly 1000 — untouched); slot = copy of `docs/perf/p603/p603_slot.yml`, same 6 arms × 5 reps, D6 in-record, no timing. Implementation is a separate future preregistered task; item stays OPEN.
   > - **Update (2026-12-09, #363, P381):** the `LargeCacheConfig` budget/headroom slot (CI run `48385401982`, disposable branch `p381-slot-20261209` off main `1500bad871872641123ec854ff04a60d72ed58bc`, commit `8ef13d7c3eecd926b060a74ca099609b5cb990a4`, five green jobs, one host per scenario, 10 pairs, direct-call judge, seed 1 / scale 1; code and defaults unchanged) is **NO-GO on dense**: all three cache arms fail the `large_dense` vs-`mi` ≤ 1.10 criterion (CI-high 3.169837 / 2.680370 / 2.517218 for 512m/1g/2g; point ratios 2.909919 / 2.457663 / 2.313393) and all three labels fail the global all-five GO (0/5, 2/5, 2/5), though local passes exist (`large` and `wild` for 1g/2g) with partial measured time improvements vs `b` (`large_dense` 0.850913 / 0.800963; `large` 0.882972 / 0.817549, CIs in the generated tables) — an improvement, **not parity** and no gap-closure claim. Peak-RSS owner rule (ratio > 1.10 AND delta > 64 MiB) has no breach anywhere in this slot; separately, post-run end-RSS retention vs `b` is +107.549/+372.193 MiB on `large` and +444.564/+1393.900 MiB on `large_dense` for 1g/2g (informational, not the §5 peak guard). Observed dense fields only, no causal claim: faults medians 203913 (`b`) vs 1130 (`mi`), cache arms 208038/190085/190086; `kernel_ms` 390 vs 80, treatments 405/350/340; dense hits 3819/3815/3847/3847; `seg_released` 165/176/94/5.
   > - **Evidence (P381):** `docs/perf/P381_DENSE_LARGE_PARITY_RESULTS.md`, `docs/perf/P381_DENSE_LARGE_PARITY_RESULTS_summary.csv`, digest `docs/perf/p381/p381_results_digest.py`, generated tables `docs/perf/p381/p381_tables.generated.md`, result artifacts `docs/perf/p381/results/` (per-scenario raw records, machine.txt, status.txt).
   > - **Update (2026-12-10, task #364, P410 design + unmeasured manual-only slot draft — no new measurements, no closure; superseded in implementation status by task #410, see below):** the item-162 `large_dense` gap is the reason the P410 realloc-move-minimum proposal keeps its global default untouched: the design's guard matrix requires exactly one job per `large` / `large_dense` / `wild` / `phase` / `vecgrow` with the no-regression upper <= 1.00 criterion (default; a preregistered <= 1.02 needs written justification in the slot YAML header before dispatch) and the dual RSS rule (ratio > 1.10 AND delta > 64 MiB) in every job, so any realloc-move minimum must close the realloc-chain lead WITHOUT regressing the dense gap cells or tripping this guard. The manual-only slot draft is `docs/perf/p410/p410_slot.yml`; the design is `docs/perf/P410_REALLOC_MOVE_THP_MIN_DESIGN.md`. The item's status is UNCHANGED — **OPEN** on the owner decision and the medium-Large research trigger; P410 neither measures nor closes it. (2026-12-10, task #410: the P410 knob `huge_page_realloc_min_bytes` is now software-implemented but unmeasured; the guard rationale above — no-regression <= 1.00 upper bound plus the dual RSS rule in every job — is exactly why the item stays open until such a measurement exists.)
   > - **Update (2026-12-10, task #383, design only — no code, no measurements, no closure; status remains OPEN):** `docs/perf/P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md` proposes opt-in owner-path release after a quiet wall-clock interval, incrementally evicting one FIFO whole span on a later owner Large operation; no worker thread or HeapCore growth, and no benefit is claimed. P381 cache1g/cache2g set `headroom = budget`, so the current decay target prevents release at/below that floor; the proposal must override it to affect retention, trading future cache hits for fresh reservations. P381 remains direct-call evidence (no `#[global_allocator]`), one Linux host per scenario, 10 paired runs, scale1/seed1: `large_dense` time vs `b` 0.850913 [0.811337, 0.892421] and 0.800963 [0.755395, 0.849280], but vs mimalloc 2.457663 [2.253461, 2.680370] and 2.313393 [2.126073, 2.517218] (not parity). Peak rule ratio>1.10 AND delta>64MiB: cache1g +17.328MiB / 1.008913 and cache2g +17.400MiB / 1.008950, neither breach; end RSS is separate: +444.564MiB / 1.783139 and +1393.900MiB / 3.455477. No new performance measurements or implementation-level zero-cost checks were run; the document consistency checks are reported for this task.
   > - **Evidence (P416/P381):** `docs/perf/P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md`; `docs/perf/P381_DENSE_LARGE_PARITY_RESULTS.md`; `docs/perf/p381/p381_tables.generated.md`; `docs/perf/P381_DENSE_LARGE_PARITY_RESULTS_summary.csv`; `docs/perf/p381/p381_results_digest.py`; `docs/perf/p381/results/` (per-scenario records/artifacts).
   > - **Next trigger (updated 2026-12-11, task #397, measurement-status refresh; supersedes the 2026-12-10 #383/#391 wording below):** the P416 proposal was accepted and its implementation/measurement task exists (#391): the feature/API, runtime, tests and the preregistered `docs/perf/p422/p422_slot.yml` slot — with per-arm requested+resolved config, conflict delta, process/thread isolation, an activation oracle counting whole spans/bytes confirmed natively released, active no-idle and next-burst-reuse controls, and preregistered GO/NO-GO bounds — are present in the worktree, and the implementation and judge compile paths now exist. The P422 measurement ask is now FULFILLED: the slot ran as CI run `48713206832` and the results are reduced in `docs/perf/P422_IDLE_RELEASE_RESULTS.md` (see the #397 update below). Remaining P422 measurement-status trigger: the owner must decide how to handle the FAILED post-pause single-op upper bound (all three treatments' 95% intervals lie above the preregistered 2.00 escalation bound) against the opt-in `large-cache-idle-release` tradeoff — the dense-phase criterion is met, the double memory guard is clean, and the release oracle is confirmed, but per the preregistration this is an ESCALATION, not a GO; no decision is recorded here, and the feature stays strictly opt-in and off by default. The required feature-off zero-Ir (`ghost-zero-cost --require-ir`) proof remains OUTSTANDING. If autonomous release during a live owner's complete inactivity is required, this design is insufficient; consider explicit caller-poll design, not an implicit worker.
   > - **Update (2026-12-09, task #363 continuation, P400 stage 2 rev F, model only — no new measurements):** the machine-independent `large_dense` fault model was corrected (exact RNG replay N = 187, ops = 10374, matching every judge record; payload offset 4096; cache-hit reuse carries the slot's physical `usable_size` per bug #134; exact touched-page/window residency with no window/page double counting; `_touch` returns UPDATED slot residency — rev C discarded it). **Rev D corrections:** (a) Small/Large route split — `SMALL_MAX = 258752` for this build (no `medium-classes`; `size_classes.rs:248`, value per `crates/primitives/size-classes/src/lib.rs:157-162`), `SMALL_ALIGN_MAX = 16`, so 1,147 of 5,187 requests (163,213,312 of 27,802,947,584 touched bytes = 5.9%) take the Small path and are NOT modeled; the model covers 4,040 Large-route allocations only. (b) Sub-8 MiB fresh Large mappings are MADV_NOHUGEPAGE-pinned, not "left alone": with `large-reserved-capacity` OFF, `reserved_capacity == usable` (`alloc_core_large.rs:616-630`), so `advise_fresh_large.rs:169-183`'s 12 MiB gate fails for every sub-8 MiB request → per-4 KiB faults under EVERY hypothesis. (c) Production cache is 8 + 248 slots (256 total) with `active` starting 0 and wall-clock adaptive growth also under explicit budgets (`large_cache_extended.rs:120-138, 194-200`; `large_cache_adaptive.rs:239-260, 277-307`) — NO cache variant is the exact policy; (d) the measured `faults` counter is the WHOLE-PROCESS lifetime minor-fault count (`/proc/self/stat` field 10, `metrics.rs:97-113`), so the comparator is DELIMITING ONLY, not a full-run identity; (e) the mimalloc artifact is v3 (libmimalloc-sys 0.1.49 `build.rs:8-12`), `MADV_HUGEPAGE` gated by `allow_thp` AND size/alignment divisible by 2 MiB (`prim/unix/prim.c:414-425`, `os.c:80-84`) — no mi counter model. Model cache outputs vs P381 oracle (aggregate fields, no trajectory claim): `b` hits 3852 model vs 3819 oracle, releases 0 vs 165, used_post 2,109,734,912 vs 591,396,864 (adaptive decay not reconstructed); `cache1g` hits 3852 vs 3847, releases 87 vs 94, used_post exactly 1,069,547,520 both — aggregate agreement noted, exact trajectory NOT claimed. **Delimiting arithmetic (rev F figures):** H1 idealized-retention ceiling 182,475 events (0.895× of the measured 203,913 median) and 0.960× for `cache1g`; H2 136,564 (0.670×) and H3 136,528 are further out; per rev E/F ALL comparisons are cache-affected (the cached VMA advice state persists across reuse and hit behavior is HISTORY-DEPENDENT) and are EXCLUDED from the predeclared ±25% arithmetic entirely; H3−H2 = −4 events (4/1643317 ≈ 0.0002%, geometry statement only). **Rev E correction:** the H2/H3 poles previously counted sub-8 MiB fresh Large mappings as huge-backed (e.g. `h2_windows_exact(3 MiB)` = 2 windows); those mappings are MADV_NOHUGEPAGE-pinned (source-derived, (b) above) and fault per touched 4 KiB page under EVERY hypothesis, so both poles now return `touch_pages_count(size)` below the 8 MiB threshold and H3's ideal geometry applies only to eligible (≥ 8 MiB) mappings — H2/H3 fresh totals rise from 15,432/15,423 to 1,643,317/1,643,313, idealized-retention ceiling totals from 1,005 to 136,564. **Rev E policy-carry + Rev F pinned-hit fixes:** on a cache hit the SLOT's carried mapping policy (NH pin / original advised extent) applies — `advise_fresh_large` never re-runs on the hit path — with `cache_policy_divergent_hits` / `cache_extent_limited_hits` reported (H1 ceiling: 707 divergent, 215 extent-limited of 3,852 hits); and a PINNED mapping has NO huge resident windows, so `_slot_residency`'s pinned branch enumerates EVERY touched root 4 KiB page `[PAYLOAD_OFFSET//PAGE, +touch_pages_count(size))` (the previous `touched_ranges` page set alone omitted pages of fully-touched windows) — asserted by synthetic (4e): pinned 6 MiB fresh (usable 8 MiB) → deposit → 7 MiB hit on the SAME 8 MiB physical span faults exactly 256 = 1792 − 1536 new 4 KiB pages, pin carried, H1 and H2 (shrinking 6→5 MiB case faults 0). Net effect: H1 ceiling 174,043 → 182,475 events (reuse 86,660 → 95,092), H3 ceiling 136,564 → 136,528 (reuse 64,547); H2 unchanged. **Verdict: NOT DECIDABLE — no prototype.** Diagnostics D1–D6 (mapping census with `hg`/`nh` VmFlags, advice ledger, minflt phase split, cache+adaptive counters, smaps-rollup residency, host THP mode + khugepaged stats) and one preregistered CI slot specified; lever rows (a)–(f) with numeric ceilings only where a valid model exists, otherwise "not bounded; peak RSS unknown; requires measurement"; no flag/knob recommended; HeapCore 9464/9472 B (8 B headroom) forbids new fields. Report `docs/perf/P400_LARGE_DENSE_THP_TAIL_RESEARCH.md`, script `docs/perf/p400/p400_model.py`, generated `docs/perf/P400_LARGE_DENSE_THP_TAIL_RESEARCH_summary.csv`.
   > - **Draft design/update (2026-12-09, #363, P404, no measurement):** draft design `docs/perf/P404_LARGE_DENSE_TAIL_DIAGNOSTIC_DESIGN.md` and the manual-only slot `docs/perf/p404/p404_slot.yml` add a `large_dense` tail diagnostic (D3 minor-fault phase split via `/proc/self/stat` minflt, D1 anonymous-VMA size census from `/proc/self/smaps`, D5 `smaps_rollup`, D6 host THP incl. the `collapse_failed` P400-alignment extension; all at the existing `sample_smaps` cadence, `G1_TAIL_DIAG=1` gated, Linux-only, fail-closed, appended `tail_*` JSON keys only). P400 sync status: the design re-reads P400 §§0/5/6 (present after the main merge) and REMOVES the earlier "P400 absent" claim; it reproduces P400's NOT DECIDABLE verdict and the exact H1/H2/H3 definitions, and documents P404 as a D1/D5-scoped-to-`live_peak` SUBSET (intentional cost scope) with D2/D4 omitted, so the P400-prerequisite exact-policy cache trajectory (oracle-matched hits/releases) is NOT available from this slot and no H1/H2/H3 hypothesis may be declared identified from its reduced evidence; the slot reducer prints `Declaration: none` and states nothing identified. Mirror validation status: draft — `docs/perf/p404/p404_smaps_parse_check.py` is an independent PYTHON mirror of the pure `parse_smaps` Rust parser (NOT a Rust test), executed only as `python -B -I docs/perf/p404/p404_smaps_parse_check.py` with hand-calculated synthetic cases (anonymous without pathname, `[anon:mimalloc]`, `[anon_shmem:...]`, `[anon:name with space]`, named specials, file-backed paths, hg/nh/none; passing at draft time). Draft only: the slot has not been dispatched and no fault-decomposition measurement exists.
   > - **Update (2026-12-10, #363, P404 slot executed, measurement-only `bench` — no runtime code or default changed):** the preregistered P404 diagnostic slot ran (CI run `48452659707`, slot commit `104648904bfb1d48b95e8439593fb471dba54e9c` off main `89bba6035f7317cae6b83f4d85244d0c14c2bac4`, one job/scenario/host, AMD EPYC 9V74, 4 logical cores, THP `madvise`/`madvise`, khugepaged collapsed/full_scans both 0; ten reps per label `b`/`cache2g`/`mi`, seed 1, direct `a_alloc`/`a_dealloc` judge paths in `examples/g1_wild_judge/dispatch.rs`, `G1_TAIL_DIAG=1`, no `#[global_allocator]`; the job's empty `status.txt` was deliberately not copied). **No owner decision taken; the measured slot provides a diagnostic response only, no hypothesis is identified, and the dense-speed/sparse-memory trade-off questions stay pending.** Observed medians: `b` census Rss 1,991,040 KiB with AnonHuge 1,261,568 KiB (63.4%); everything ≥16 MiB fully huge-backed (Rss = AH, e.g. `mi`'s two mappings at 1,849,344 KiB), while the 4–16 MiB groups carry the non-THP residency (4–8 MiB non-THP 407,238 KiB, 8–16 MiB 318,804 KiB; `cache2g` has larger non-THP Rss, 751,334 vs 729,472 KiB, and a different fault-phase profile); phase fault sums cover the full-record fault medians 203,863/204,021.5 = 99.92% (`b`), 190,038/190,198 = 99.92% (`cache2g`), 979.5/1139 = 86.00% (`mi`), with debt concentrated in initial_wave/replacement phases and `final_frees` = 0 in all medians. Compatibility with the P400 §2 H1/H2/H3 definitions only — nothing confirmed: D2/D4 (cache advice ledger / oracle) are absent, D1/D5 exist only at `live_peak`, so the data do not uniquely validate or falsify any pole and the digest declares nothing. Upper counterfactual (generated numbers only, not counter attribution): making all mid-bin non-THP Rss huge-backed would bound `b`'s mid-bin faults at 363,020 2-MiB equivalents vs the measured phase sum 203,863 (and `mi`'s own 979.5). Memory context from the P381 generated rows: sparse `large` peak RSS `b` ≈ 527.828 MiB vs `mi` ≈ 1228.240 MiB (≈ +700 MiB for `mi`), so a global huge-page policy for the 4–16 MiB groups would likely be faster on dense but violate the sparse memory budget; interim recommendation opt-in only (flag or adaptive touch-density policy — undesigned), and the open question is whether the balance trade-off is accepted under the item-162 guard (ratio > 1.10 AND delta > 64 MiB). Not established: causality, cache oracle, other hosts/seeds/scales, the full minflt path; no theorem that non-THP Rss equals faults.
   > - **Evidence (P404):** `docs/perf/P404_LARGE_DENSE_TAIL_DIAGNOSTIC_RESULTS.md` (with the verbatim generated block), digest `docs/perf/p404/p404_results_digest.py` (run as `python -B -I docs/perf/p404/p404_results_digest.py`, or with `--check-report docs/perf/P404_LARGE_DENSE_TAIL_DIAGNOSTIC_RESULTS.md` to regenerate and verify the report's embedded generated block byte-for-byte), generated `docs/perf/p404/p404_tables.generated.md`, result artifacts `docs/perf/p404/results/` (`raw.jsonl`, `machine.txt`, `p404_summary.md`, `smoke.txt`, `bin.sha256`, `libmimalloc-sys.txt`), design `docs/perf/P404_LARGE_DENSE_TAIL_DIAGNOSTIC_DESIGN.md`, model `docs/perf/P400_LARGE_DENSE_THP_TAIL_RESEARCH.md`.
   > - **Update (2026-12-10, task #382):** Owner-accepted guidance: callers choose `huge_page_block_min_bytes` for dense requests, with the separate `huge_page_realloc_min_bytes` available for fresh realloc-move destinations; this stage improves the user documentation, not the defaults or implementation. P404 is accepted as a diagnostic at `live_peak` only, not per-replacement or causal evidence. P415's review recommends deferring a max/range knob because existing evidence cannot show it would reduce sparse RSS while preserving dense benefit; the manual-only draft `docs/perf/p415/p415_slot.yml` remains undispatched. This records the accepted policy/documentation decision only: **item status stays OPEN**, with its existing narrative and next trigger unchanged. Evidence: `docs/perf/P415_HUGE_PAGE_SIZE_KNOBS_REVIEW.md`, `docs/perf/p415/p415_slot.yml`, `P353_G1_HUGE_PAGE_CONTROLS.md`, `P404_LARGE_DENSE_TAIL_DIAGNOSTIC_RESULTS.md`.
   > - **Update (2026-12-10, task #391, docs chunk — documentation only; no measurements, no closure; item status stays OPEN):** the opt-in owner-idle-release surface (P416 design) is now user-documented in `README.md` (Large-cache profiles section + a `large-cache-idle-release` Features-matrix row; manifest key count in the docs-only inventory note updated 33 → 34) and the mode semantics are recorded as documented, NOT as measured: `LargeCacheConfig::new().release_after_idle()` selects `LargeCacheMode::IdleRelease` (feature `large-cache-idle-release`: off by default, not in `production`, cfg-unavailable under `large-cache-adaptive` or `numa-aware`); per-heap, owner-event-driven only — the first qualifying Large owner event after a full quiet interval (`decay_interval_ms`, default 1000 ms) releases at most one FIFO-oldest whole span even at/below the headroom floor; zero `decay_interval_ms` under IdleRelease is clamped to the default 1000 ms at config resolution (`resolved_decay_interval`, infallible, no `Result`); `Lazy` keeps its zero semantics and the runtime zero guard/counter is defensive-only for impossible internal corruption; THP ledger refund is success-only; eviction uses the recorded whole-reservation geometry (`exact-span-large` respected). Honest costs stated: enabled-mode `Lazy` pays one unmeasured mode-comparison on the existing Large decision point; IdleRelease clocks every eligible event (not free); the feature-off zero-Ir proof is REQUIRED, NOT PROVIDED — no `ghost-zero-cost --require-ir` run has happened, so no zero-cost claim may be made until CI. **Implementation status (partial — implemented and evidenced in-source, UNMEASURED, no closure):** the feature/API, the runtime, the tests, the G1 idle protocol, the per-PR check-matrix rows (`check-g1-wild-judge-idle-nonadaptive`, `check-idle-release-cfg-gate-numa`, `test-large-cache-idle-release-nonadaptive`, `test-large-cache-idle-release-exact-span`, and the two production-bundle pins `check-production-idle-release` / `check-production-idle-release-exact-span` in `scripts/check-matrix.mjs`) and the manual P422 slot preregistration below are present in this worktree; nothing has been measured and no claim or closure is made. **P422 slot preregistration (present, manual-dispatch-only, NOT executed — no measurements):** the preregistered pair was set before any dispatch: dense-phase ns_per_op 95% interval upper ≤ 1.10 and post-pause one-op 95% interval upper ≤ 2.00 (an above-2.00 post-pause result is escalated, not a GO), plus the independent dual RSS guard on peak and post-pause RSS, each breach iff median ratio > 1.10 AND median delta > 64 MiB; activation is cause-verified by the activation oracle per P416 §8. The preregistration lives under `docs/perf/p422/` (`p422_slot.yml` with `p422_slot_validator.py` and `p422_slot_reducer.py`, plus `fixture/`) — not `.github`; `.github/workflows/ci.yml` is unchanged, so the slot is not linked from any workflow and no dispatch has occurred. The two production-bundle pins are `check` rows (warnings denied), not `clippy` rows, so the hand-listed clippy job of ci.yml and `tests/ci_clippy_matrix_consistency.rs` stay consistent and no `.github` edit is needed. The slot has jobs `large_dense_idle1`, `large_dense_idle1_nopause`, and a same-build nonadaptive `large_dense`; the idle scenario's arms are `sefer`, `sefer_idle1`, `sefer_cache1g_idle1`, `sefer_cache2g_idle1`, `mi`, and the third job's baseline arms are `sefer`, `sefer_cache1g`, `sefer_cache2g`, `mi`. `large-cache-adaptive` is excluded from the build, so the cache1g/cache2g idle arms are NOT an exact reproduction of the P381 adaptive-slot regime. The draft follows the P381 protocol: the exact unchanged P381 `large_dense` workload, then a fixed 1500 ms quiet pause (own timing field, never charged to op time), then exactly one post-pause 8 MiB Large operation, with cache+RSS snapshots at three checkpoints, a no-pause control (`large_dense_idle1_nopause`) with a fail-closed zero-idle-release judge oracle. Nothing is measured and item 162 is NOT closed by this chunk. Evidence: `docs/perf/P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md`, `docs/perf/P422_IDLE_RELEASE_IMPLEMENTATION_NOTES.md`, `README.md`.
   > - **Update (2026-12-10, #385, P415 slot executed, measurement-only `bench` — no runtime code or default changed):** CI run `48550673375` (slot commit `56e52eedf3acdd5b1cca5e9442506ed941fd4f7b`, one job and host per scenario, 20 paired repetitions, arms `sefer`/`sefer_thp4`/`sefer_thp2`/`mi`). `large_dense`: a 4 MiB / 2 MiB global minimum is faster than `sefer` by about 8% / 13% (intervals exclude 1) at identical peak RSS, but `sefer` stays about 2.8 times `mi` on that host (about 2.5 times with a 2 MiB minimum), so size alone is not a route to parity. `large`: the same minima are slower by about 12% / 17% and add about 99 / 153 MiB of peak RSS, violating the memory rule. Default unchanged; the user-set size remains the control. Report `docs/perf/P415_HUGE_PAGE_SIZE_THRESHOLDS_RESULTS.md`, digest `docs/perf/p415/p415_results_digest.py`.
   > - **Update (2026-12-11, task #397, P422 slot executed, measurement-only `bench` — no runtime code and no default changed; item status stays OPEN, no owner decision taken):** the preregistered P422 idle-release slot ran (CI run `48713206832`, slot commit `3530994585bdf65a5b61be065bb910f4b741e7ae` off main `4de422a44ea328f6e92a7c801269950c8c03fea1`, manual dispatch, not merged; exactly three independent jobs, one host + one build each, nothing pooled: `large_dense_idle1` 7 arms x 10 reps on AMD EPYC 7763, `large_dense_idle1_nopause` control C on AMD EPYC 9V74, `large_dense` baseline context on Intel Xeon Platinum 8573C, all Linux GitHub runners, THP `madvise`, 4 logical cores). Explicit non-production feature set (no `production`, no `large-cache-adaptive`, no `numa-aware`): alloc-global alloc-xthread alloc-decommit fastbin alloc-segment-directory primordial-lazy-commit small-pool-adaptive large-cache-extended large-cache-idle-release internals bench-internals; direct judge allocator entry points, no `#[global_allocator]`. Every figure recomputed from the committed raw records by `docs/perf/p422/p422_results_digest.py` (never from the in-slot summary). Paired same-profile treatment/control per rep, geometric mean of log ratios, two-sided 95% Student-t df = 9 (critical t = 2.262157). Observed: dense-phase ns_per_op passes the preregistered upper <= 1.10 for all three treatments (point ratios 0.9992/0.9974/0.9915 vs their same-profile Lazy controls); post-pause single-op upper <= 2.00 FAILS on all three (4.2553 [3.7099; 4.8810], 7.4240 [6.6829; 8.2474], 6.9569 [6.1562; 7.8618]) — an ESCALATION, not a GO (absolute paired medians, digest-emitted: ~0.63-0.98 ms/op treatment vs ~0.13-0.14 ms/op same-profile control after a real 1500 ms pause; the SEPARATE no-pause control job on a different host reports zero whole-run idle-cause release events across all arms, digest-computed — no cross-job timing comparison is valid). Double memory guard: no breach anywhere (peak and post-pause RSS median ratio 1.0000, delta 0.0 MiB vs same-profile controls). Release oracle: 10/10 confirmed native idle releases in the single-op window per treatment (judge fail-closed; control C has zero whole-run idle events on every arm); the op-window confirmed-event population and the whole-run attempted population are reported separately and never combined; attempted usable bytes over op-window attempts are 41,943,040 / 10 (sefer_idle1) and 83,886,080 / 10 (cache1g, cache2g) — attempt coverage, not released bytes. Requested config == resolved readback on every record, `interval_zero_conflicts_delta` = 0; `mi` has no sefer heap and null config. Geometry caveat holds: the idle build excludes `large-cache-adaptive` (8 base slots + up to 32 extended sidecar = 40 when materialized) vs the P381 adaptive baseline (248 additional, up to 256), so the cache1g/cache2g arms are NOT a same-slot-geometry reproduction of P381 and no causal or cross-build generalization is made. The dense gap to mimalloc is NOT closed: in the baseline context job on the same non-adaptive build `mi` is 0.4112 [0.4023; 0.4204] of `sefer` on dense ns_per_op. The feature-off zero-Ir (`ghost-zero-cost --require-ir`) obligation of P416 §7 remains OUTSTANDING and is not provided by this slot.
   > - **Update (2026-12-12, task #399, P422 ck3 comparison — documentation and digest only; no measurements, no default change, status remains OPEN):** the generated digest now distinguishes ck2 (after pause, before the operation) from ck3 (after operation, before free) in the paused `large_dense_idle1` job. The paired statistic is `(ck3 - ck2)_treatment - (ck3 - ck2)_control`, not a treatment/control comparison at ck2 alone. Raw-derived median paired changes are -3.8 MiB (`sefer_idle1`), -7.6 MiB (`sefer_cache1g_idle1`) and -7.6 MiB (`sefer_cache2g_idle1`); each has 10/10 negative paired repetitions, equivalent to -1.63% (-3.80 / 232.93 MiB control ck2), -1.71% (-7.56 / 441.62 MiB), and -1.71% (-7.56 / 441.62 MiB). These describe lower net RSS change for the entire 8 MiB allocate/write operation, not released bytes. One confirmed native OS release occurs per treatment rep and zero in controls. The no-breach memory guard does not establish no benefit; the paired operation estimate is separate. Limits: one operation per repetition, one host for paused job, instrumented direct-call judge without `#[global_allocator]`, non-production build excluding `large-cache-adaptive`; not production evidence. First-op timing stays at 4.26/7.42/6.96x vs control and upper <= 2.00 remains not passed; preregistered criteria/timing are unchanged. No default conclusion: owner decides whether the first-op price is worth ~4–8 MiB lower net RSS change per event and whether IdleRelease should remain strictly opt-in. Recommendation pending decision: keep it strictly opt-in. Evidence links below point to the updated generated report and digest; no closed narrative is transferred.
   > - **Evidence (P422):** updated interpretation and generated ck1/ck2/ck3 paired table in `docs/perf/P422_IDLE_RELEASE_RESULTS.md`; generated `docs/perf/P422_IDLE_RELEASE_RESULTS_summary.csv`; digest `docs/perf/p422/p422_results_digest.py` (`python -B -I ...` regenerates CSV/report block; `--check-report` verifies the generated block byte-for-byte); committed raw `raw.jsonl.gz` records, host identity/hash audit in `docs/perf/p422/results/`; slot preregistration `docs/perf/p422/p422_slot.yml`.
   > - **Correction (2026-12-10, #394, P425 — documentation and digest only):** the P404 page equivalents were 1024 times too large (KiB multiplied by 1024 before dividing by the page size in KiB; the self-test pinned the error). Corrected: `b` non-THP Rss = 181,621 pages of 4 KiB = 89.02% of its fault median (204,021.5); 4-16 MiB bound 181,510 pages of 4 KiB versus about 354.5 of 2 MiB. Rss, AnonHugePages and measured minflt are unaffected. Corrected reading (compatibility, not attribution): most of the `large_dense` fault debt of `sefer` is consistent with 4 KiB faults on mid-size mappings without huge pages, which agrees with P415 (lower minimum -> 17-25% fewer faults). Report `docs/perf/P404_LARGE_DENSE_TAIL_DIAGNOSTIC_RESULTS.md` (correction note at the top).
   > - **Status:** OPEN — P429 (#449) measured two opt-in levers; no product code/default changed.
   > - **Current number-or-verdict:** Dense `large_dense` gap to `mi` measured on two UNPAIRED single host classes: direct paired arm/`mi` CI uppers 1.387735–1.558390 on Intel Xeon Platinum 8573C (P601 replicate) and 2.382975–2.859457 on AMD EPYC 7763 (P601 first run; that report also publishes derived context-only bounds 2.430–2.906, a different quantity) — no arm near the 1.10 parity bound in either run. Dense levers (thp2, cache2g, thp2_cache2g, thp2_cache2g_prefix, stack_b) replicate the first-run ≥5 % wins; the `large` `sefer_cache2g` protection is confirmed on both host classes; `wild`/`phase` replicate timings are UNKNOWN (controls out of tolerance). P604 (2026-12-18) localized the residual of the thp arms on `large_dense` to the no-flag VMA class: class `none` carries 100.00% of the non-THP Rss on all four thp arms (medians 542568 / 562160 / 544940 / 562144 KiB), nh 0.00%, hg ≈ 0 (20 KiB), THPeligible = 0; `sefer` without the lever is nh-dominant (74.18%); `mi` 320 KiB; the preregistered §8 rule fired none-dominant TRIGGERED (4/4 thp arms ≥ MIN_ARMS = 2). No default change; item stays OPEN. P605 code reading (2026-12-18, `docs/perf/P605_LARGE_ADVICE_COVERAGE_CODE_READING.md`) establishes from code (OBSERVED, file:line there): MADV_HUGEPAGE covers only `[0, given)` of a FRESH Large reservation at `align < SEGMENT` (`given` = floor-to-2-MiB of the span), requests below the minimum (2 MiB on the thp arms) early-return with no advice and no nh pin, the biased/NUMA paths apply no advice (unreachable in `large_dense`), and cache reuse does not change advice; the producer mapping of the no-flag residual (H1: kernel-merged flag-less below-minimum 4 MiB mappings + flag-less `[given, usable)` tails) stays HYPOTHESIS — consistent with every P604 K-list row, unrefuted but not confirmed. P606 slot 1 (2026-12-18, task #496, `docs/perf/P606_SLOT1_COVERAGE_ARMS_RESULTS.md`): the best large_dense time arm vs `mi` is `p606_u256k` with parity upper 1.1427556064440232 — still > 1.10, no parity; memory breach on `p606_u1m`/`p606_u256k` in `large_dense` (ratio 1.105276 / 1.116363); no default change; Status OPEN.
   > - **Next trigger:** do NOT repeat P601 for `mi` parity — closure needs a lever-configuration change (THP threshold, Large-cache budget/headroom, prefix preference, stack bridge, or the judge's dense workload), not a re-measurement. UPDATED by P604 (2026-12-18): the next step is now (1) a CODE-READING task enumerating the Large-span paths that map/extend a span WITHOUT policy advice (the candidate producers of the P604 no-flag residual; candidates, not facts), then (2) pricing the candidate lever "cover no-flag extents with advice" against P415/P316 and this card's memory rule (P415:35: `large` RSS price sefer_thp2 +153.0 MiB VIOLATION — a lever that wins on one parameter and loses on another is a user flag). Reopen-only conditions unchanged: the lever configuration changes; a host passes the [0.98, 1.02] control window for `wild` and `phase` (they are UNKNOWN in the replicate); or a cross-host generalization is needed, which requires a new preregistered slot with per-host pairing. FURTHER UPDATED by P605 (2026-12-18): step (1) is DONE (the code-reading doc above); the next step is now P606 (`docs/perf/P606_COVERAGE_LEVER_ARMS_DESIGN.md`, task #492): a coverage experiment using EXISTING user handles — `huge_page_block_min_bytes` below 2 MiB + `thp_extent(UsablePrefix)` — on the thp2+cache2g stack, new judge arms only, no new runtime code; verdict per this card's rules (time to `mi` parity ≤ 1.10; memory: ratio > 1.10 AND delta > 64 MiB → violation). NEXT STEP (task #492): implement the judge arms and the two slots (rush) per the design's §13 checklist. FURTHER UPDATED by P606 slot 1 results (2026-12-18, task #496): slot 1 is DONE (report above; no parity, memory-priced coverage arms); the triggers are now (i) slot-2 mechanism results (CI run `50233738663`) on the same card rules, and (ii) the user-flag path (`huge_page_cover_whole_span` candidate name) and/or a NEW preregistered slot combining `p606_u2`/`p606_u1m`/`p606_u256k` with the remaining P601 stack levers (design outcome 3) — not a rerun of slot 1. FURTHER UPDATED by P606 slot 2 results (2026-12-18, task #497): trigger (i) is DONE — H1 CONFIRMED mechanically on one host (report above); the next step is now the P607 design (rush): a NEW preregistered slot combining `p606_u256k` with the Large cache budget/headroom and the remaining P601 stack handles — not a rerun of slot 1 or slot 2. FURTHER UPDATED by P607 design (2026-12-18, task #498, `docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_DESIGN.md`): the next step is now the implementation of the P607 arms and slot package (rush) per that design, then dispatch — not a repeat of P606 slots 1 or 2.

### A164

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 164.*

**Card 164 — superseded Update lines (moved from OPEN_ITEMS.md on 2026-12-19).** The lines below are byte-identical to the lines that previously sat inline under item 164 in `docs/perf/OPEN_ITEMS.md` (including the superseded card-body Status / Latest-measurement / Historical / Next-trigger / Evidence lines they replace); they were relocated verbatim, nothing reworded. The controlling P608 results Update (2026-12-19, task #511) remains in `OPEN_ITEMS.md`.

   > - **Status:** OPEN — owner decision 2026-12-12: the dual peak-RSS rule (median ratio > 1.10 AND median delta > 64 MiB) applies to production-default Sefer vs mimalloc, not only to candidate vs feature-off sefer. PR #566 (merged 2026-12-16T04:37Z) later changed the production layout: the `compact-segment-prefix` feature is now included in `production`. The cause of the sefer-vs-mimalloc resident-set excess remains unresolved, with no causal explanation; the follow-up is a separate task on the cause (segment structure / sidecar residency). The separate P504 measurement is COMPLETE (measurement-only, 2026-12-15); nothing P504-related is awaiting dispatch.
   > - **Latest same-host measurement (P595 D/mi, pre-PR566; NOT current-default measurement):** one job, one host (AMD EPYC 7763 VM `runnervm5g69j`, CI run `49700706612`), median peak RSS in bytes of `production` default sefer (D) against `mi`, same VM / within-run status only (P595, D/C/mi arms; ratio = median D / median mi, delta = median D − median mi): `grow64` 1367199744 / 1218359296 bytes = 1303.86328125 / 1161.91796875 MiB, ratio 1.12216465905, +141.9453125 MiB BREACH; `growmix` 1368324096 / 1218879488 bytes = 1304.935546875 / 1162.4140625 MiB, ratio 1.12260819012, +142.521484375 MiB BREACH; `regrow` 692979712 / 617259008 bytes = 660.876953125 / 588.6640625 MiB, ratio 1.12267249731, +72.212890625 MiB BREACH — all three exceed both parts of the dual rule (ratio > 1.10 AND delta > 64 MiB). **These numbers are for the OLD slot configuration**: D is `production` at the measured slot tree, which PREDATES the PR #566 merge (compact OFF there, payload start 270336 B); PR #566 subsequently made C's layout the production layout, and NO post-merge, same-VM production-default measurement has been taken — D must NOT be called today's default and these figures must NOT be presented as current-default numbers. Compact (C) breaches nowhere in the same run (`grow64` +75.9, `growmix` +64.5, `regrow` +34.3 MiB). `compact-segment-prefix` IS in production since PR #566 (merged 2026-12-16T04:37Z); it is no longer described as opt-in for new production. **There is NO `System` arm in P595** (verified from the immutable workflow tag/archive, `git show archive/p595-ab-compact-20261216:.github/workflows/g1-leafpool-paired.yml`: the measurement slot's blocks are only D,mi,mi,D and D,C,C,D; the archive order has only the labels D, C, mi) — comparisons in this run are only D, C, mi, and any System-vs-other statement is out of scope of P595. These are within-run statuses only; no cause is proved and the cause task remains the Next trigger.
   > - **Historical / context (P419, superseded as "current" by P595):** per single job (one host each), median peak RSS in MiB of feature-off `sefer` against `mi` (P419, CI run `48762551961`, 12 paired repetitions): `grow64` 1303.9180 / 1162.0488 = ×1.1221, +141.8692 MiB; `growmix` 1306.9082 / 1162.4121 = ×1.1243, +144.4961 MiB; `regrow` 660.9551 / 588.7656 = ×1.1226, +72.1895 MiB — all three exceeded both parts of the dual rule then as well. P421 `grow64` (CI run `48570213359`, 20 pairs): median peaks 1303.9 / 1161.9 MiB = ×1.1222, +142.0 MiB (the published 1.122 there is the median of paired ratios, a different estimator). In the other P419 scenarios sefer was below `mi` (`wild` 121.0781 against 422.9434, `phase` 312.5742 against 544.9062, `large` 527.8613 against 1228.2891, `vecgrow` 289.2148 against 302.0234 MiB). The then-opt-in `carve-first` candidate did not move the growth-scenario figures (candidate minus feature-off sefer: `grow64` +0.0625, `growmix` −1.8398, `regrow` +4.5547 MiB).
   > - **Next trigger:** the separate owner-approved task establishing the cause of the sefer-vs-mimalloc resident-set excess in `grow64` / `growmix` / `regrow` (segment structure / sidecar residency), measured per single job under the dual rule; no default or code change is authorized by this item. Also diagnose conditional detector with order off, then decide whether opt-in is appropriate (`docs/perf/P453_CONDITIONAL_CARVE_FIRST_DESIGN.md`). The P504 measurement was COMPLETE (measurement-only, `OVERALL: NO-GO`, 2026-12-15, see the dated Update below); at P504 time no promotion/default action was proposed (that separate owner decision was later made by PR #566); no further P504-protocol measurement is pending. The P608 remeasure is IN (Update 2026-12-19 below: preregistered outcome SS2.5 = A vs `mi`, no breach in any of the seven scenarios; the card's "current default violates vs mi" premise did NOT confirm post-#566), so the causal diagnostics (#502) have no current effect to chase against `mi`; the item awaits the OWNER'S decision whether `System` gates the session rule or stays context (against `sys` the dual rule breaches in `growmix`/`regrow`/`large`/`wild`/`phase` per `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md`; report section "Decision for the owner").
   > - **Evidence:** `docs/perf/p419/results/{grow64,growmix,regrow}/raw.jsonl.gz` and `docs/perf/P419_CARVE_FIRST_SLOT_RESULTS_summary.csv` (matching columns: `sefer_feature_off_median_peak_rss_MiB`, `mi_feature_on_median_peak_rss_MiB`); `docs/perf/p421/results/grow64-48570213359/raw_clean.jsonl.gz` and `docs/perf/P421_SMALL_G1_PHASE_DIAGNOSTIC_RESULTS.md` (published 1.122 = median of paired ratios, `docs/perf/p421/p421_results_digest.py`); conditional-detector design: `docs/perf/P453_CONDITIONAL_CARVE_FIRST_DESIGN.md`; P504 measured results: `docs/perf/P504_COMPACT_PREFIX_RESULTS.md`, `docs/perf/P504_COMPACT_PREFIX_RESULTS_summary.csv`, `docs/perf/p504/results/p504-49612174155.tar`, `docs/perf/p504/results/manifest.sha256.json`, `docs/perf/p504/p504_results_digest.py`.
   > - **Update (2026-12-15, P504 — measurement-only, status stays OPEN):** P504 measured (CI run `49612174155`, slot commit `3bae6e172278e4c05ebeae7efa66b640a98d282c`, base main `abac984f26bc37933d7c429bf96b0ca19e2791e0`, one hosted job per scenario, hands compared only within a scenario; `g1_wild_judge` direct `SeferAlloc` calls, NOT `#[global_allocator]`; `production internals bench-internals` plus the compact feature ON only in the `on` hand; aggregate job image metadata Ubuntu 26.04.1 LTS). Reducer verdict `OVERALL: NO-GO` — a valid collected-data outcome of the predeclared criteria, not evidence of a regression. Time on/b paired GM [95% CI]: `grow64` 0.9898 [0.9732, 1.0067], `growmix` 0.9796 [0.9656, 0.9938], `regrow` 0.9912 [0.9846, 0.9978]; point GM/median pair ratios below 1.00 in all eight scenarios, but the 95% upper bound crosses 1.00 in `grow64`, `wild`, `phase`, `large`, `large_dense` — those five cells fail the predeclared time criterion (upper <= 1.00) and produce the NO-GO; a point estimate below 1.00 is not called a speedup. on/mi peak RSS median ratio / signed delta MiB against the dual owner rule (ratio > 1.10 AND delta > 64 MiB): `grow64` 1.0653 / +75.9, `growmix` 1.0571 / +66.4, `regrow` 1.0584 / +34.4 — no breach in any cell (b/mi shoulder: `grow64` 1.1221 / +141.9, `growmix` 1.1243 / +144.5, `regrow` 1.1227 / +72.2, BREACH — context only, not an additional gate). Segment-count oracle (#443 model, `seg_reserved_at_fill`, all 10 reps per hand): `grow64` 274/257, `growmix` 311/292, `regrow` 156/146 — all `b`/`b2`/`on` rows match. b2 A/A diagnostic only, no thresholds (widest CI `wild` 0.2025). The `compact-segment-prefix` feature remains opt-in and NOT in `production`; the default is unchanged; promotion/default is a separate owner decision — **Next trigger:** that owner decision, plus the unchanged P419 cause task above. Evidence: `docs/perf/P504_COMPACT_PREFIX_RESULTS.md`, `docs/perf/P504_COMPACT_PREFIX_RESULTS_summary.csv`, archive `docs/perf/p504/results/p504-49612174155.tar` (per-member deterministic gzip; the aggregate member holds only the canonical reducer stdout extracted from the CI aggregate log, not the raw log), `docs/perf/p504/results/manifest.sha256.json`, digest `docs/perf/p504/p504_results_digest.py`.
   > - **STALE-CLAIM CORRECTION (2026-12-16, PR #566 merged):** the 2026-12-15 P504 update above states "The `compact-segment-prefix` feature remains opt-in and NOT in `production`". That was true at P504 time but is STALE since PR #566 (task #473) merged `compact-segment-prefix` into the `production` feature set (merged 2026-12-16T04:37Z): the feature IS in production now and the default release layout changed accordingly. This correction does not reopen any P504 verdict.
   > - **Update (2026-12-16, task #482, P593/P594/P595 — measurement-only evidence packaging, status stays OPEN):** three raw-data evidence packages for the compact feature were archived and digested; no runtime or default change, no cause established, all intervals within-run-only.
   >   - **P593 standing default-vs-compact (two independent CI runs on DIFFERENT hosts; never pooled, never compared causally):** both slot commits predate the PR #566 merge (read-only ancestry: parents of both are the PR #565 merge `4315151`, and both precede merge `3c16a95c`, 2026-12-16T04:37Z); the compact run's `production+compact-segment-prefix` passport is an explicit opt-in at its slot tree, not the later production default, so the default-vs-compact contrast is NOT a same-source causal comparison. Runs: run `49698557636` (slot tag `archive/p593-standing-default-20261216`, commit `b3645915ed968ad66a5a8de3056d04c8b2ef9ca4`, tree `fe07e920dbbba7778d477847dae0f6683d93c11b`, features `production`, AMD EPYC 9V74) and run `49698603825` (slot tag `archive/p593-standing-compact-20261216`, commit `fef16b0c51eb57af52de6bb50f04d351f4f98329`, tree `2bc05c07a1b6d029088570c707378dadf61550dc`, features `production+compact-segment-prefix`, Intel Xeon 6973P-C); both passports `tree_clean=true, seed=1, scale=1`, Cargo.lock SHA-256 `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4` at both tags. P583 reducer semantics (per-round ratio of block means, GM over 7 rounds, t CI df=6, RSS medians, dual rule). In the compact run sefer-vs-mi breaches the dual rule in NO scenario (small-scenario deltas `grow64` +75.9, `growmix` +64.5, `regrow` +34.3 MiB — exactly the "same memory numbers" PR #566 cites for the standing host); in the default run `grow64`/`growmix`/`regrow` still breach.
   >   - **P594 P504-protocol repeat on a pre-PR566 main slot** (run `49699640972`, slot tag `archive/p594-p504-main-20261216`, commit `4589752e4a823f7cf64bbf3ca3f6276b4534ea75` — parent is the PR #565 merge `4315151` and it PREDATES the PR #566 merge `3c16a95c` of 2026-12-16T04:37Z, verified read-only; tree `c78bd2134c01ae36bf74ab695af832efa2e5c325`; host not captured in the artifacts). The immutable P594 slot was prepared from then-current main after P590/P591 but BEFORE the PR #566 merge, so production at this slot did NOT yet include `compact-segment-prefix`; the `on` arm enables the feature explicitly (compact-on, payload start 8192 B in its records). 320 raw records (8 scenario files x 4 hands x 10 reps; none dropped, none imputed); paired t df=9 on `on/b`; #443 segment-count oracle `grow64` 274/257, `growmix` 311/292, `regrow` 156/146 all match; no GO/NO-GO decision is made here (the P504 NO-GO belonged to the original run). Time-criterion counts are labelled per run: this repeat has 2 of 8 cells with the 95% upper bound above 1.00 (`large` 1.0033, `large_dense` 1.0180) versus 5 of 8 in the ORIGINAL P504 run (grow64, wild, phase, large, large_dense, per the committed P504 report table) — both 2/8 and 5/8 are CELL COUNTS (numerator = scenarios whose 95% upper bound exceeds 1.00, denominator = the eight scenario cells), never host figures: the eight cells are eight separate jobs, never pooled or counted as one host — the original P504 NO-GO is NOT replaced or re-opened. The P504 slot yaml runs the eight scenarios as an EIGHT-job matrix, each on `ubuntu-latest`; the archive has no `host`/`lscpu` member and no per-scenario host identity, so every CPU identity is UNKNOWN from the archived artifact and the eight cells are never pooled as one host; the archive has no CI job log, so the full gate output's warning count is not recorded.
   >   - **P595 same-VM compact A/B** (run `49700706612`, slot tag `archive/p595-ab-compact-20261216`, commit `c78ed1c27aa01fa6cce72b2dc9b4fe7b4548043f` — parent is the PR #565 merge `4315151` and it PREDATES the PR #566 merge `3c16a95c`, verified read-only; tree `1572d11482cd88b26f617c5ecbf1a38b2c4a482a`, host `runnervm5g69j`, AMD EPYC 7763; one job, D/C/mi arms, 392 records). At the measured slot tree D = `production` with compact OFF (pre-PR566) — D must not be described as today's post-PR566 default; C = explicit `production+compact-segment-prefix` on the same source and VM; PR #566 subsequently merged that layout into production. Dual rule vs mi: default (D) breaches in `grow64` (+141.9 MiB recomputed), `growmix` (+142.5), `regrow` (+72.2); compact (C) breaches nowhere (`grow64` +75.9, `growmix` +64.5, `regrow` +34.3). **PR #566 citation audit against the recomputed raw data: 18 of 19 cited numeric claims MATCH; the remaining one is the rounding-level `grow64` D/mi discrepancy (the 19 is a count of cited claims — 7 C/D time cells + 6 C/mi derived cells + 6 memory deltas — NOT all C/mi claims carry intervals: `large` C/D 0.9976 and the point-only C/mi cells `grow64`, `grow1k`, `wild`, `phase` are cited as bare points, so they match on their point estimate alone); the `large` C/D citation is POINT ONLY and matches its recomputed POINT (no interval match is claimed for it); SEPARATELY, `large` C/mi was NOT cited in PR #566 at all — it appears in the report only as a recomputation, excluded from the 19-claim denominator. One rounding-level discrepancy — `grow64` D/mi signed delta claimed +142.0 MiB (also printed at `CHANGELOG.md` unreleased-section line 12), recomputed +141.9453125 MiB (+141.9 at one decimal); both citations are kept, the difference is rounding-level only, and the breach conclusion is unchanged.** Derived C/mi parity (per-round C/D x D/mi products, df=6, criterion CI upper <= 1.10, parity COMPUTED with the product invariant asserted by the digest) across ALL SEVEN scenarios: the 3/7 count is an explicit numerator/denominator of the computed criterion — numerator 3 of denominator 7 scenarios in parity (`grow1k` upper 0.9387, `regrow` upper 1.0822, `large` upper 0.6850); `growmix` (PR-quoted CI upper 1.1192, which is ABOVE the 1.10 threshold), `grow64` (1.2297), `wild` (1.2779), `phase` (1.1574) exceed 1.10; the PR body's explicit parity sentence names ONLY regrow and grow1k ("are in parity") against the above-threshold scenarios it lists, and `large` C/mi is OMITTED only from the PR body's C/mi citation/parity list and its citation table (the `large` C/D point 0.9976 IS cited, point-only) — it appears here only as a recomputation. The 3/7 all-seven parity count is the computed criterion requested as the evidence standard, NOT a statement of what the PR body claims. Neither archive contains a CI job log, so the full gate output's warning count is not recorded.
   >   - The P419 cause question (why the default build exceeds the dual rule in `grow64`/`growmix`/`regrow` vs mi) is NOT answered by any of these packages; that cause task remains the Next trigger and the item remains OPEN.
   > - **Evidence (#482):** `docs/perf/P593_STANDING_COMPACT_RESULTS.md` + `docs/perf/P593_STANDING_COMPACT_RESULTS_summary.csv` + `docs/perf/p593/p593_results_digest.py` + `docs/perf/p593/results/p593-standing-49698557636-49698603825.tar.gz` + `docs/perf/p593/results/manifest.sha256.json`; `docs/perf/P594_P504_RERUN_RESULTS.md` + `docs/perf/P594_P504_RERUN_RESULTS_summary.csv` + `docs/perf/p594/p594_results_digest.py` + `docs/perf/p594/results/p594-49699640972.tar.gz` + `docs/perf/p594/results/manifest.sha256.json`; `docs/perf/P595_PRODUCTION_COMPACT_AB_RESULTS.md` + `docs/perf/P595_PRODUCTION_COMPACT_AB_RESULTS_summary.csv` + `docs/perf/p595/p595_results_digest.py` + `docs/perf/p595/results/p595-49700706612.tar.gz` + `docs/perf/p595/results/manifest.sha256.json` (each archive < 2 MiB, no binaries, no stderr; every generated table produced by the one digest from the archive only; each digest runs `python -B -I <digest> --selftest` / `--check`; each digest now asserts rendered-table arithmetic before returning — every printed ratio equals the displayed numerator/denominator medians, deltas the signed median difference, breach/parity labels the dual rule or CI threshold, the derived P595 C/mi equals the C/D x D/mi product, and every CSV cell matches the recomputation — with a synthetic-values plus mutated-rendered-cell rejection selftest).
   > - **Update (2026-12-18, task #508, P608 design — design/docs only, no measurements, no dispatch, no runtime/default change; Status stays OPEN):** design `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_DESIGN.md` preregisters a remeasure of the CURRENT production default (built exactly as is at HEAD, post-PR #566) against `mi` — with `sys` as context only — on ONE VM over the seven G1 scenarios, because every breach measurement predates PR #566; the memory rule is unchanged (ratio > 1.10 AND delta > 64 MiB); preregistered outcomes A (no breach — the card becomes close-able with that evidence package) / B, C (a breach remains — causal diagnostics per the design's §3.4 list, no default change); the slot is a minimal delta from the archived P593 standing package, with the digest oracle "arm = current default" (build features exactly `production`, payload start 8192 B); the CI-run duration is NOT known (hypothesis, not measured).


**Card 164 — superseded lines (moved from OPEN_ITEMS.md on 2026-12-22, task #562).** The lines below are byte-identical to the lines that sat under item 164 in `docs/perf/OPEN_ITEMS.md`: the title, the four current-state lines and the Update lines about finished work.

   > 164. **[A] P419 — small-scenario peak-RSS rule breach of sefer vs mimalloc in `grow64` / `growmix` / `regrow` (ratio > 1.10 AND delta > 64 MiB); the owner's 2026-12-12 decision extends the dual memory rule to sefer-vs-mimalloc comparisons.** (Filed 2026-12-12; `P419_CARVE_FIRST_SLOT_RESULTS.md` + the P421 standing series.)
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
   > - **Update (2026-12-21, task #548, P621 ghost-lint R2 rules + fixtures — catalog/fixtures/docs only, no production code, no behavior/default/`production` change, no measurement, no dispatch; Status stays OPEN):** added R2 rules `p621/mode-publish` (`publish_mode_impl`, the shared settle behind the atomic-free `publish_carve_first_mode` forwarder), `p621/mode-default-if-unset`, `p621/mode-query`, `p621/mode-readback`, `p621/predictor-observe` (`observe_refill_result`) and `p621/predictor-reset` (`note_reset`) to `docs/verification/ghost-rules.json`, with selftest fixtures under `tests/ghost_lint_fixtures/p621_*` (accepted excerpt plus mutants for weakened/changed ordering, second settle, extra write, missing write); `publish_carve_first_mode`/`clear_heap` are atomic-free forwarders covered through their callees and `would_verdict`/`cond_miss_begin` are read-only observe-only diagnostics with no rule; P621 prod list/reason and generated `docs/verification/GHOST_INVENTORY.md` updated; ghost-lint binary not built locally (CI `ghost-guard` verifies `check`/`selftest`).
   > - **Update (2026-12-21, task #555, P622 carve-first D0 diagnostic slot code package — code + tooling + workflow, NOT dispatched, NO measurement, runtime and defaults unchanged; Status stays OPEN):** task #555 implemented the code package per `docs/perf/P622_CARVE_FIRST_D0_DIAGNOSTIC_SLOT_DESIGN.md` sections 2-8: judge per-phase D0 capture (`examples/g1_wild_judge/p622_d0_diag.rs` hooked from `phase_diag::mark` boundary / `pre_timer_diag::begin` / `record_tail::print_record` appending the `,"p622_d0":{...}` JSON fragment (Linux; `null` non-Linux), `grow1k` added to the phase diag in `phase_diag.rs` gated by the new flag, census accessor `SeferAlloc::dbg_current_segment_state_reconciliation` in `src/global/sefer_alloc/sefer_config.rs`, fail-closed exit 2 on counter decrease / missing boundary snapshot / truncated phase list; capture gated by the NEW build-time flag `WJ_P622_D0_DIAG` on top of `WJ_PHASE_DIAG` and `internals` + `bench-internals` — older `WJ_PHASE_DIAG`-only builds stay byte-identical and an arm outside the D0 arm list fails closed in `begin`), `docs/perf/p622/` tooling (`p622_slot_tools.py` validate/reduce/absorb/smoke/machine/source-audit + `--selftest`/`--emul`, reusing the frozen `p622_outcome_fold_check.py`; `p622_ir_check.py` INCLUSIVE Ir of the whole cold refill path rooted at `refill_magazine_miss` per eligible miss over callgrind profiles (predictor self Ir descriptive only); `p622_slot_fixtures.py` + 19 SYNTHETIC not-measured fixtures; `p622_slot_shell_emul.py` running the real yml blocks against a stub judge; README), manual-only `.github/workflows/p622_slot.yml` (`workflow_dispatch` only; 6 one-scenario jobs x 39 records = 234; a wild-job-only Callgrind step per design addendum §11 producing paired callgrind profiles, `ir-record-*.json` and `ir_check.json` inside the uploaded artifact; feature-on block order 3->4->5 x 5 reps; 12 alternating anchor passes 1->2 / 2->1; machine snapshot in `$RUNNER_TEMP` before checkout (P624 lesson); `set -euo pipefail`; retention 30 days), L0 read from records (`carve_cond_streak_l0`, never hardcoded in the analysis; provisional 4 in `carve_cond_predictor.rs`, owner sign-off pending), and four explicit gaps NOT substituted (W event order; B would-be-window replay; the two section 2.4 counters "forced reuse-first opportunities" / "would-be window consumption"; `CARVE_COND_SERVES`). These gaps do NOT enter the (a)-(d) stop rule or the fold verdict: W and B are the design-section-3.2 constants frozen only on the CONTINUE branch (design section 4 rule 2, owner sign-off section 8 item 2); the stop rule uses S_small, FP/FN, margin, source audit and Ir only. No dispatch, no measurement, no default change, `production` unchanged.

### A165

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 165.*

**Card 165 — superseded Update lines (moved from OPEN_ITEMS.md on 2026-12-22).** The lines below are byte-identical to the lines that previously sat inline under item 165 in `docs/perf/OPEN_ITEMS.md` (including the superseded card title and the card-body Status / Current-number-or-verdict / Next-trigger / Evidence lines); they were relocated verbatim, nothing reworded. The P624 closure Update (task #553) and the do-not-repeat line remain in `OPEN_ITEMS.md`.

165. **[A] P609 — realloc x2 warm gap of sefer against mimalloc through the installed `#[global_allocator]`: cause not established; the P609 diagnosis design (PR 605) preregisters a 4-arm slot with frozen criteria C1–C5.** (Filed 2026-12-19, task #517; `P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md`; underlying evidence `P454_P410_GLOBAL_ALLOCATOR_RESULTS.md`.)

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

---

### A166

*Back-link: `docs/perf/OPEN_ITEMS.md` — "Recently resolved" trail, item 166 (closed 2026-12-19).*

**Card 166 — [A] P451 — sharded-region recovery cost at eight/nine/sixteen live regions: measured once; decision `linear_scan_acceptable_for_these_workloads` under the default threshold.** (Filed 2026-12-19, task #501; `P451_SHARDED_REGION_RECOVERY_COST_RESULTS.md`.)

*Closure narrative (2026-12-19, task #501): moved verbatim from the `[A]` tier of `docs/perf/OPEN_ITEMS.md` per the CURRENT-STATE rule (the card was filed and closed the same day); ONE sentence was added to the end of the Next-trigger line (host-identity collection as the prerequisite of any second-host replicate); nothing else was reworded.*

   > **Current state**
   > - **Status:** CLOSED — the preregistered decision question of the P451 design is answered for these workloads on the measured runner: `linear_scan_acceptable_for_these_workloads` (verbatim from the GENERATED `decision` block of the report). Explicit basis for closure: the receipt-fixed threshold was applied exactly as preregistered, both paired medians fall under it, the design's revisit triggers are recorded below, and no runtime or default change was made or authorized (report first line: "measurement-only; runtime and defaults unchanged; `perf(runtime)` is not used").
   > - **Current verdict (numbers verbatim from the GENERATED blocks of the report):** CI run `50537950090` (one job, runner label `ubuntu-24.04`), threshold `max_extra_ns_per_pair = 50.0` ns/pair (`source=default`, fixed in the receipt BEFORE measurement; a proposed value, NOT a measured quantity); median paired deltas `9` −2.0631510416666643 / `16` +3.6178385416666643 ns/pair; margins `52.063151041666664` and `46.382161458333336` ns/pair (margin = threshold − median); per-region medians `8` 78.5640 / `9` 76.2376 / `16` 82.4622 ns/pair (12 samples each); `complete_cycles` 12; the digest's recomputed reduction JSON matches the archived `p451-reduction.json` byte for byte. HOST IDENTITY GAP: the slot collects no host identity — only the runner label `ubuntu-24.04` and the `stable` toolchain are known; no CPU model is claimed.
   > - **Next trigger (revisit only):** a change to the `ShardedRegion` recovery path (`claim_or_get_shard`) or to the per-thread region-binding cache in `crates/containers/sefer-concurrent`; a change of the threshold default or a differently preregistered threshold; a different set of live-region counts. Do NOT re-run the same slot on the same configuration; do NOT pool hosts; a second host (with identity collection added to the slot) is required before any statement stronger than "on the measured runner". Adding host-identity collection (lscpu, kernel, THP, rustc) to the slot is a prerequisite of any second-host replicate.
   > - **Evidence:** `docs/perf/P451_SHARDED_REGION_RECOVERY_COST_RESULTS.md` (every table GENERATED by `docs/perf/p451/p451_results_digest.py`, which imports the frozen `p451_slot_tools.py` and byte-checks the recomputed reduction against the archived `p451-reduction.json`), `docs/perf/P451_SHARDED_REGION_RECOVERY_COST_RESULTS_summary.csv`, `docs/perf/p451/results/p451-50537950090.tar.gz` + `docs/perf/p451/results/manifest.sha256.json` + `docs/perf/p451/results/README.md`.

---

### A167

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 167.*

**Card 167 — superseded Update lines (moved from OPEN_ITEMS.md on 2026-12-22).** The lines below are byte-identical to the lines that previously sat inline under item 167 in `docs/perf/OPEN_ITEMS.md` (including the superseded card title and the card-body Status / Current-number-or-verdict / Next-trigger / Evidence lines); they were relocated verbatim, nothing reworded. The P610 results Update (task #521, run 50579209460) remains in `OPEN_ITEMS.md`.

167. **[A] P610 — closing the sefer-vs-System peak-RSS gap by configuring the existing memory-return engine (design): the owner's 2026-12-19 decision — the memory gate is mimalloc (P608 = A), the System comparison is addressed by configuration.** (Filed 2026-12-19, task #520; `P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_DESIGN.md`, PR 612; underlying evidence `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md`.)

   > - **Status:** OPEN — design only merged (PR 612): no measurements, no dispatch, no code; runtime and defaults unchanged. The owner's 2026-12-19 decision (relayed by the parent task, design §1): the memory gate is mimalloc — P608 returned the preregistered outcome A with no dual-rule violation vs `mi` in any scenario — and the sefer-vs-Rust-System gap is addressed by CONFIGURATION: "we have a smart engine with flags: how fast to give memory back and up to what threshold; it is all thought through and configurable; if needed, additional config flags can be added". The P608 confound note is the standing hypothesis this design tests by configuration: "`sys` (Rust System) returns memory to the OS immediately; a higher sefer-vs-`sys` peak reflects MEMORY-RETENTION POLICY, not a proven defect — this is a HYPOTHESIS marker, not a conclusion" (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:225`). Card 164 (P419) keeps the companion record of the same decision: gate = mimalloc, the System comparison closes through the existing engine's settings, tracked here.
   > - **Current number-or-verdict:** against `sys` the owner's dual rule breaches in five scenarios (numbers quoted verbatim from the P608 GENERATED `outcome` block, `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:106,108,110,112,114`): `growmix` 1.1461 / +156.4 MiB, `regrow` 1.1488 / +80.7, `large` 25.2256 / +505.2, `wild` 3.2248 / +79.7, `phase` 1.5848 / +109.3; controls `grow64` 0.8775 / −172.8 and `grow1k` 1.0008 / +0.9 do not breach (`:72,74`). The design inventories 18 existing memory-retention/return knobs (design §2, rows 1–18, including the read-back/activation oracles) and maps the five breaches onto retention mechanisms as HYPOTHESES, not measured (design §3.1–3.5): `large` = Large-cache `headroom_bytes` floor + learned adaptive extra (the same retention is sefer's time WIN there: vs mi 0.5506, `:186`); `growmix`/`regrow` = adaptive small-pool retention + depot magazines; `wild`/`phase` = mixed headroom-scale retention; sefer EVENTUALLY returns memory (`regrow` sefer end 193.9 MiB vs sys 526.3, `:208-209`) — the gap is concentrated at PEAK. The design's working hypothesis is that ALL FIVE breaching scenarios close through existing knobs (marked hypothesis, not measured); where NO existing knob exists it reserves two opt-in flag proposals, form only (design §3.7.1/3.7.2): immediate payload decommit of cached Large blocks while KEEPING the slots, and a peak-following release rate for the adaptive small-pool target — each only if the slot measurement shows a gap, each its own design + implementation + gate task; explicitly NOT proposed: a process-wide cross-heap retention budget (design §3.7.4).
   > - **Next trigger:** implement the P610 slot (task #521): judge `Arm` variants `sefer_lean_pool` (`SmallSegmentPoolConfig::adaptive_pool_segments(4)` / `adaptive_pool_byte_cap(16 MiB)`, public builders only) and `sefer_lean_large` (`budget_bytes(64 MiB)` = `headroom_bytes(64 MiB)`, the P381 recipe pattern) plus `docs/perf/p610/p610_slot.yml` in the frozen P608 slot format, then dispatch and package the results (design §4.6). Frozen decision criteria (design §4.4, before any data): "lean closes System" for scenario S iff (memory vs sys) ratio ≤ 1.10 OR delta ≤ 64 MiB AND no `mi` breach; time guard lean-vs-mi upper ≤ 1.10 compared only within the same job; outcomes A (closes sys in all five, no mi breach, time guard), B (closes in some — per-scenario flag recommendation), C (closes in none — the §3.7 flag becomes the follow-up task); NO outcome authorizes a default change. Do-not-repeat/revisit (design §6): do NOT re-measure P608 itself; the design's "do not run the slot until the owner confirms `sys` is in scope" condition is ANSWERED by the 2026-12-19 decision (gate = mimalloc, System via configuration); do not add arms after dispatch; do not pool hosts; any change to `production`, the judge's arm registry or a knob's default before dispatch requires re-reading the §2 inventory and re-freezing §4.4; if outcome C repeats across both lean arms for a scenario, the follow-up is the §3.7.1 flag's own design task, not another sweep of the same knobs.
   > - **Evidence:** design `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_DESIGN.md` (PR 612); every number quoted from `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md` (GENERATED by `docs/perf/p608/p608_results_digest.py`) and its summary CSV/archive.
   > - **Update (2026-12-20, task #521):** first dispatch (run 50568494291, carrier tag archive/p729-p610-slot-run1-20261220) VOID by a collection-step defect before any measurement: raw file with the judge's RESULT preamble rejected by the one-line check; no data used; fixed in this PR; Status stays OPEN.
   > - **Update (2026-12-20, task #522 — docs only, runtime and defaults unchanged; Status stays OPEN):** owner decision: P610's outcome C (both lean arms close `sys` in NONE of the five breaching scenarios — `P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md:113-114`) is passed into P613 (card 168 below) — the next step is NOT another knob sweep but the preregistered peak-RSS retention-share measurement (boundary arms `budget_bytes(0)` / pool `Some(0)` / both off, with the two P610 arms carried as within-run anchors for the outcome-D comparison) that upper-bounds what the §3.7.1/§3.7.2 flags could ever return, and how much of the peak is structural (live set + touched pages + class/segment commit). Owner addendum (2026-12-20, by sense): "a 10% difference is already a good difference; if there is something tunable, we take it out into a flag; every flag must have detailed documentation" — the P613 design freezes the threshold accordingly (>= 10% AND a 16 MiB noise guard, K = 2 scenarios or 2 mechanisms; outcome A/B default = flags, several allowed, each with a mandatory Documentation plan). Defaults unchanged.
   > - **Update (2026-12-20, task #529 — one sentence; Status stays OPEN):** the P613 peak-RSS retention-share data was obtained (run 50606584080) and packaged as card 168's results package — see card 168 for the outcome letter (D), the boundary-arm/anchor/decomposition numbers and the recorded owner decision (the §3.7.1 flag configurable with DEFAULT ON, design ordered as the separate task P619); this card stays OPEN.

---

### A168

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 168.*

**Card 168 — superseded Update lines (moved from OPEN_ITEMS.md on 2026-12-22).** The lines below are byte-identical to the lines that previously sat inline under item 168 in `docs/perf/OPEN_ITEMS.md` (including the superseded card title and the card-body Status / Current-number-or-verdict / Next-trigger / Evidence lines); they were relocated verbatim, nothing reworded. The P619 results Update (task #541) and the P623 Update (task #544) remain in `OPEN_ITEMS.md`.

168. **[A] P613 — peak-RSS retention share and the §3.7.1 flag worth (design): how much of the sefer peak is retained-but-free memory, upper-bounded by boundary arms, "worth having" decided per the owner's 10% bar.** (Filed 2026-12-20, task #522; `P613_PEAK_RSS_RETENTION_SHARE_DESIGN.md`; underlying evidence `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md` + `P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md`.)

   > - **Status:** OPEN — design only (this PR): no measurements, no dispatch, no code; runtime and defaults unchanged. Created per the owner's 2026-12-20 decision passing P610's outcome C forward, plus the same-day addendum: "it is good to explore and, if there is something tunable, possibly surface several flags. A 10% difference is already a good difference. If there is something tunable, we take it out into a flag. Every flag must have detailed documentation."
   > - **Current number-or-verdict:** P610 (card 167, run 50579209460) returned outcome C for BOTH lean arms (`sefer_lean_pool` and `sefer_lean_large` close `sys` in none; `sefer_lean_pool` stays within ±0.05% of `sefer` in growmix/regrow/large/wild/grow1k and −0.74% in phase; `sefer_lean_large` −47.65% in `large`, −6.79% in `wild`, −0.94% in `phase` — GENERATED blocks of `P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md:204-205`), with both knobs RESOLVED as requested (R26-4 conflicts == 0 336/336) and R30-8 counters active — so the tested knobs acted but the peaks did not move in growmix/regrow/grow1k. The P613 design decomposes peak RSS (kernel `VmHWM` via `proc-memstat`, `crates/platform/proc-memstat/src/status_convert.rs:81`) into live set + allocator overhead + retained-but-free + OS effects, and derives the live set FROM CODE (deterministic generators, seed 1 / scale 1): `grow1k` exactly 1 GiB (`examples/g1_wild_judge/workloads.rs:50-53`; `scenarios.rs:192-195`), `growmix`/`regrow` `[target, target+4,096 B)` (`scenarios.rs:358-359`; `regrow` refills to ~512 MiB total, `workloads.rs:62-95`), `wild`/`phase` ≤ 256 MiB + one overshoot slot (`enabled.rs:184-185`) — with the end-touch caveat (`run.rs:92-95`) that makes peak-minus-live a lower bound of held memory. Pre-registered slot (BEFORE data): SIX sefer-family arm blocks in the fixed order (`sefer`, `sefer_lean_pool`, `sefer_lean_large`, `sefer_cache_off`, `sefer_pool_off`, `sefer_floor`) — the two P610 arms are WITHIN-RUN ANCHORS for outcome D (NOT a re-sweep, no new conclusion about them from this slot), plus comparators `sys`/`mi`; boundary arms `sefer_cache_off` (`budget_bytes(0)` — memory upper bound of §3.7.1, time upper bound of its cost, slot-reuse caveat), `sefer_pool_off` (`pool_segments(Some(0)).pool_byte_cap(Some(0))` — §3.7.2 bound), `sefer_floor` (both off — the retention ceiling; the residual is structural, unreachable by ANY retention flag); six scenarios (five breaching + grow1k control), 7 ABBA rounds, ONE VM, one job, 2016 records (6 scenarios × 7 rounds × 2 comparators × 6 arm blocks × 4), features exactly `production internals bench-internals` (the P610 preregistered deviation), R26-4/R30-8 oracles fail-closed, live bytes published from the existing `Run.live` tracker at existing sampler boundaries only.
   > - **Next trigger:** implement the P613 slot as a SEPARATE task (new `examples/g1_wild_judge/p613_stack.rs` on the `p610_stack.rs` pattern — P610 anchor constants REUSED, not duplicated — + registration lines in `arm.rs`/`dispatch.rs`/`enabled.rs`/`p429_diag.rs`; NO `Cargo.toml` change; `docs/perf/p613/` package on the `p610/` pattern incl. the RESULT-preamble collection contract), then the owner dispatches. Frozen criteria (design §3, BEFORE data): substantial = median peak reduction >= 10% (the owner's bar) AND >= 16 MiB (noise guard; 64 MiB explicitly rejected as too strict for `wild`-scale peaks) vs `sefer`, in >= 2 of 5 breaching scenarios OR 1 scenario + the second mechanism; outcomes: A/B = flags BY DEFAULT (§3.7.1 decommit-keeping-slots, §3.7.2 adaptive-pool release rate, plus any decomposition-exposed tunable — decay rate/interval, depot budget, route-pin slots), several allowed, each with the mandatory §3.5 Documentation plan (rustdoc with units/clamp/default/trade-off figures, README row + "when to use", CHANGELOG, default/boundary/config-conflict tests, acceptance checklist); C = structural residual → a DIFFERENT lever class, no retention flag; D = contradiction with the P610 arms, checked WITHIN this run against the anchor blocks (never against the published P610 figures of another run/host) → reconcile first. Time columns informational (GM of block-mean log ratios, Student-t df = 6 — the slot's estimator, not the owner's pairwise wording). NO outcome changes a default.
   > - **Evidence:** design `docs/perf/P613_PEAK_RSS_RETENTION_SHARE_DESIGN.md`; every quoted figure from the GENERATED blocks of `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md` and `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md` (digests `docs/perf/p608/p608_results_digest.py`, `docs/perf/p610/p610_results_digest.py`; archives under `docs/perf/p610/results/`).
   > - **Update (2026-12-20, task #529, run 50606584080 — measurement-only results package; Status stays OPEN):** the P613 slot ran on one host (`runnervmee2he`, `INTEL(R) XEON(R) PLATINUM 8573C`, THP madvise — GENERATED `host` block), one job; slot commit `46bf5714478b482d789610900b757efeed6f0ece` (tree `244552f87f8e1c2058215f7f7e205afb127fe044`), carrier `p743-p613-slot-run1-20261220` (tag `archive/p743-p613-slot-run1-20261220`); source origin/main `7bd3b47dff1a06f9b4527255e6d5c4a386818f50` (PR #627 merge, tree `8fd6fcf0fe6e89a9735b57f5603b583e0735eac4`) — TWO DISTINCT trees, carrier differing from the source ONLY in `.github/workflows/g1-leafpool-paired.yml`; numbers below verbatim from the GENERATED blocks of `docs/perf/P613_PEAK_RSS_RETENTION_SHARE_RESULTS.md` (digest `docs/perf/p613/p613_results_digest.py`; archive + manifest `docs/perf/p613/results/`; report GENERATED `oracles` block: payload start 8192 B 1008/1008 sefer-family records, boundary R26-4 504/504, anchor R26-4 336/336, inverted R30-8 cache 336/336 and pool 336/336, positive bind 168/168, live_bytes 504/504, smaps_errors 0 2016/2016; slot render matched the archived `p613_reduced_summary.txt` byte for byte). OUTCOME (GENERATED `read` block, quoted verbatim): "**outcome letter (design SS3): D; D fired: sefer_cache_off substantial in large, wild but sefer_lean_large is not.**" — D form (a); D form (b) not fired (0/10); H3 guard: "no boundary arm lowers the grow1k control (OK)". Boundary arms vs sefer (GENERATED `read` block, quoted): sefer_cache_off "SUBSTANTIAL (design SS3) vs sefer in large, wild (large: vs mi -72.80% (-382.9 MiB), vs sys -72.80% (-382.9 MiB); wild: vs mi -19.26% (-22.2 MiB), vs sys -19.28% (-22.2 MiB))"; sefer_floor "SUBSTANTIAL (design SS3) vs sefer in large, wild (large: vs mi -72.81% (-383.0 MiB), vs sys -72.81% (-383.0 MiB); wild: vs mi -19.24% (-22.2 MiB), vs sys -19.25% (-22.2 MiB))" (indistinguishable from sefer_cache_off there — GENERATED `boundary` block); sefer_pool_off "not substantial in any breaching scenario"; anchor sefer_lean_large "SUBSTANTIAL (design SS3) vs sefer in large (large: vs mi -47.65% (-250.6 MiB), vs sys -47.66% (-250.7 MiB))" and NOT substantial in wild ("wild: vs mi -6.71%, vs sys -6.78%" — below the bar); anchor sefer_lean_pool "not substantial in any breaching scenario"; growmix/regrow/grow1k: "max |deviation| across all 6 sefer-family arms and both comparators: 0.01%; none is substantial there". RETENTION SHARE (GENERATED `read` block decomposition lines, quoted; retained = sefer − floor, structural = floor − live, System overhead = sys − live; all-record medians): large "DERIVED retained = sefer - floor = 401571840 B (383.0 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = 72.8091%; DERIVED gap closure (sefer - floor)/(sefer - sys) = 39216/51727 = 75.8134%; DERIVED structural residual = floor - live = -989387272 B (-943.6 MiB); DERIVED System overhead = sys - live = -1117499912 B (-1065.7 MiB). [END-TOUCH caveat SS1.1: live bound NOT tight]" — and live_bytes 1139356168 B EXCEEDS the SS1.1 fill-interval upper end by 32059912 B (GENERATED `decomposition` block note); wild "DERIVED retained = sefer - floor = 23302144 B (22.2 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = 19.2554%; DERIVED gap closure (sefer - floor)/(sefer - sys) = 5689/20369 = 27.9297%; DERIVED structural residual = floor - live = -172698463 B (-164.7 MiB); DERIVED System overhead = sys - live = -232827743 B (-222.0 MiB). [END-TOUCH caveat SS1.1: live bound NOT tight]"; phase "DERIVED retained = sefer - floor = 12933120 B (12.3 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = 4.1631%; DERIVED gap closure (sefer - floor)/(sefer - sys) = 6315/55963 = 11.2842%; DERIVED structural residual = floor - live = 29076921 B (27.7 MiB); DERIVED System overhead = sys - live = -72602183 B (-69.2 MiB). [END-TOUCH caveat SS1.1: live bound NOT tight]"; growmix "DERIVED retained = sefer - floor = 4096 B (0.0 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = 0.0003%; DERIVED gap closure (sefer - floor)/(sefer - sys) = 2/80049 = 0.0025%; DERIVED structural residual = floor - live = 212923623 B (203.1 MiB); DERIVED System overhead = sys - live = 48987367 B (46.7 MiB)"; regrow "DERIVED retained = sefer - floor = -20480 B (-0.0 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = -0.0031%; DERIVED gap closure (sefer - floor)/(sefer - sys) = -5/20683 = -0.0242%; DERIVED structural residual = floor - live = 116572044 B (111.2 MiB); DERIVED System overhead = sys - live = 31833996 B (30.4 MiB)"; grow1k "DERIVED retained = sefer - floor = -14336 B (-0.0 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = -0.0013%; DERIVED gap closure (sefer - floor)/(sefer - sys) = -7/432 = -1.6204%; DERIVED structural residual = floor - live = 29046784 B (27.7 MiB); DERIVED System overhead = sys - live = 28147712 B (26.8 MiB)". Time (INFORMATIONAL ONLY, GENERATED `boundary` block): sefer_cache_off vs mi time GM 1.9570 [1.9168, 1.9980] in large and 1.3836 [1.3547, 1.4131] in wild — an UPPER bound of the §3.7.1 flag cost (the arm also destroys slot reuse); no time verdict. **Owner decision (2026-12-20, relayed by the parent task): the §3.7.1 flag (immediate payload decommit of cached Large blocks while KEEPING the slots) will be made configurable, DEFAULT ON; its design is ordered as a separate task (P619); this package only records the measured data — the letter D stands as computed and is not overridden.** Next triggers: the P619 §3.7.1 flag design task (Documentation plan = design §3.5 verbatim); the D reconciliation analysis (design §3: D = stop and reconcile) — the dose-dependence reading (anchor budget vs boundary budget, GENERATED `mechanisms` block) is a CONDITIONAL hypothesis, not the letter; NO outcome changes any default.
   > - **Update (2026-12-20, task #532 — docs only, no code, no measurement, no dispatch; runtime and defaults unchanged BY THIS PR; Status stays OPEN):** `docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_FLAG_DESIGN.md` designs §3.7.1 as a PUBLIC configuration parameter, DEFAULT ON — the owner's 2026-12-20 decision (by sense): the flag becomes configurable with default ON, the single conscious exception to the "no default changes" rule; every flag ships with detailed documentation; a 10% difference is already a good difference; the heavy EV-1 run and macOS checks stay with the owner at the end of the series. Design pins (all code claims with file:line, read in this worktree): the deposit keeps pages committed today (`mem_impl.rs:588-597`, `alloc_core_impl.rs:222`); the flag decommits the reservation-relative payload range `[reservation_back + payload_offset, reservation_back + span_usable)` via `os::decommit_pages` (`os.rs:51-55`) at BOTH deposit sites (own-thread `mem_impl.rs:587`, owner-side `alloc_core_large.rs:953`) while keeping slots/VA/byte-accounting/decay unchanged; platform semantics Linux `MADV_DONTNEED` transparent re-fault+zero / Windows `MEM_DECOMMIT` needing `os::recommit_pages` (`os.rs:74-78`) on hit with a mandatory `false`-fallback (release + `alloc_large_slow`/null; small-pool `Honest OOM` precedent `alloc_core_small_impl.rs:732-746`) / Darwin-BSD-miri-mock no-op by the const query `Reservation::decommit_reclaims_and_zeroes()` (`reservation.rs:349-362`); freshness stays `false` on hits (`alloc_core_large.rs:522`) so calloc keeps its explicit zeroing (`hot.rs:748-766`); THP is fresh-only (`advise_fresh_large.rs:48-49`) so decommitted reuse is THP-cold. Config form: a public `LargeCacheConfig` field `decommit_cached_payload: Option<bool>` + `const` setter + resolved/dbg readbacks + ONE constant `DEFAULT_DECOMMIT_CACHED_PAYLOAD` (task #410 field precedent; NO `Cargo.toml` change, BUT the `evidence-registry` CI job goes red (`evidence-src-stale`, `verify-evidence-registry.mjs:420-452`: 14 strong-status rows incl. the 10 PR 631 reddened; owner policy 2026-12-20: merge with the red job if the rest is green, heavy EV-1 at task #534); the additive-wrapper shape rejected because default-ON must reach `new()`/`with_config(DEFAULT)`); first-config-wins via the existing per-heap machinery, conflict counter `config_conflicts_total()`; runtime home `LargeCacheDecayConfig` (`alloc_core_impl.rs:197-218`) + `LargeCacheRuntimeConfig` readback (`diag.rs:28-54,359`). Preregistered slot (BEFORE data): arms `sefer` (off; the implementation lands default OFF) / `sefer_control` / `sefer_decommit_on` / `sefer_cache_off` (P613 boundary constant reused as within-run bound) / `mi` / `sys`; ALL SIX G1 scenarios; 7 ABBA rounds × 4 arm blocks × 2 comparators × 4 records = 1344 records, one job, one host, features exactly `production internals bench-internals`, up to two control re-dispatches; criteria: on/off time upper ≤ 1.10 (improvement ≤ 0.90, the conservative-upper lesson of P615), `arm/mi` upper ≤ 1.10 (owner's goal; today's margins `large` ~0.54 / `wild` ~1.06 from the P613 package, PR 630, run 50606584080), memory substantial ≥ 10% AND ≥ 16 MiB vs `sefer` + dual rule vs mi and sys; letters with frozen precedence Z' > D > A/B/C: Z' (oracle failure → nothing decided) / D (in-run contradiction with this run's `sefer_cache_off` boundary block → reconcile first) / C (no substantial memory win anywhere → opt-in, flip cancelled, even if a time guard also fails) / A (≥2 scenarios substantial AND all time guards pass → default ON justified) / B (≥1 substantial scenario but not A: exactly one scenario, or any time-guard violation or time UNKNOWN → report plainly, decision returns to the owner, NO silent default-ON); R26-4 resolved-flag readback + conflicts==0, R30-8 via a NEW bench-internals counter `LARGE_PAYLOAD_DECOMMITS` (> 0 on-arm, == 0 off-arm; new counter because none exists for Large payloads today — `SMALL_PAYLOAD_DECOMMITS` is small-only, `counters.rs:208-213`; the judge is single-threaded, so the remote-free deposit/full-drain path is not exercised by the slot). STAGED ORDER (the design's core proposal): design → implementation PR with `DEFAULT_DECOMMIT_CACHED_PAYLOAD = false` → slot → ONLY THEN the flip commit (constant `= true`, `perf(runtime)`, CI-run `bench:table` + `iai` + README/IAI_BASELINE refresh + raw logs + round manifest, CLAUDE.md:237-243,1039-1069,503-528) on outcome A + owner sign-off; B/C leave the default OFF. Implementation files named (§2.4, incl. the 1000-line-cap splits: `mem_impl.rs`/`alloc_core_large.rs`/`counters.rs`/`diag.rs` are at the cap; `large_cache_config.rs` at 934): `large_cache_config.rs`, `alloc_core_impl.rs`, `lifecycle.rs`, `alloc_core_large_cache_eviction.rs`, `mem_impl.rs`, `alloc_core_large.rs`, `counters.rs` (+`LARGE_PAYLOAD_DECOMMITS`), `diag.rs`, `decomp_hooks.rs` census note, judge `p619_stack.rs` + `arm.rs`/`dispatch.rs`/`enabled.rs`/`p429_diag.rs`, slot package `docs/perf/p619/`, six test files (or five + the documented Windows recommit-false gap), full P613 §3.5 Documentation plan; hash-pinned `advise_fresh_large.rs`/`thp_runtime.rs` must NOT be touched; full-drain decommit latency named (the single-threaded judge does not exercise it). NO code, NO measurement, NO default change in task #532 itself.
   > - **Update (2026-12-20, task #536 — implementation landed; default stays OFF; Status stays OPEN):** P619 implementation: public `LargeCacheConfig::decommit_cached_payload: Option<bool>` + `const fn` setter + `resolved_decommit_cached_payload()` / `dbg_resolved_decommit_cached_payload()` + `DEFAULT_DECOMMIT_CACHED_PAYLOAD = false` (the default flip remains a separate commit after this slot + owner sign-off; `production` behavior is byte-identical with the flag untouched); the resolved bool rides `LargeCacheDecayConfig` (first-config-wins + `config_conflicts_total()`) and `LargeCacheRuntimeConfig::decommit_cached_payload`; both deposit sites decommit the payload range while keeping slots (`Reservation::decommit_reclaims_and_zeroes()`: Linux/Android lazy re-fault, Darwin/BSD/miri/mock no-op), `LARGE_PAYLOAD_DECOMMITS` + `dbg_large_payload_decommit_count` observe it, and the Windows hit path recommits before writes with a refused-recommit release + `alloc_large_slow` fallback (Linux-CI-testable via the reviewed `dbg_set_inject_large_recommit_fail` seam); freshness stays `false`. Six counterfactual `tests/p619_*` files, README + `USER_FLAGS_AUDIT.md` + CHANGELOG docs, no `Cargo.toml`/`advise_fresh_large.rs`/`thp_runtime.rs` edits. Next step: P619 measurement slot (then the flip decision).
   > - **Update (2026-12-20, task #538 — slot package only; NOT dispatched; no measurement, no results, no default change; Status stays OPEN):** `docs/perf/p619/` ready for the owner's manual dispatch (design §3): `p619_slot.yml` (manual-only `workflow_dispatch`, inputs `runner` and `seed`, one job/one host, features exactly `production internals bench-internals`, arms `sefer`/`sefer_control`/`sefer_decommit_on`/`sefer_cache_off` + `mi`/`sys`, all six G1 scenarios x 7 ABBA rounds = 1344 clean records + 120 diagnostic repeats, RESULT-preamble raw contract, block-local positions 1..4, `order.txt` with the arm block, binary identity by basename), `p619_slot_tools.py` (validate/reduce/selftest; imports the frozen P613/P610 formulas, adds the on/off UPPER-bound time estimate, letters Z' > D > A/B/C, SS8(a) control procedure, yml contract check), `p619_slot_shell_emul.py`, synthetic fixtures (pass/one_scenario/breach/outd/void/zprime) and README. Judge: new `examples/g1_wild_judge/p619_stack.rs` (const config single source of truth, fail-closed R26-4 requested/resolved `decommit_cached_payload` + conflicts==0, R30-8 `LARGE_PAYLOAD_DECOMMITS`/`P381_LARGE_CACHE_HITS` deltas, reads after the timer) + registration lines only in `arm.rs`/`dispatch.rs`/`enabled.rs`/`p429_diag.rs` (`sefer_decommit_on` new; `sefer_control` = `sefer` relabelled; P613 `sefer_cache_off` reused untouched). No dispatch, no results, no default change. Next: owner copies `p619_slot.yml` to a one-shot branch and dispatches (then the §3.4 letter and the staged flip decision).

---

## [D] Deferred designs

### D2

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 2 (`[D] Deferred designs` tier) — "**R17-10 — batched deferred reclaim (sub-design A + B).**"*


   Design-only; proposes a future-round implementation + dual-axis wall-clock
   gate. Sub-design
   A (batch the per-block decommit check) is independent and small; sub-design B
   (deferred cross-segment finalization within one `drain_dirty_segments` sweep)
   is CONDITIONAL on a §5.1 stage-1 finding that a non-negligible fraction of
   sweeps empty >1 segment — check BEFORE writing B's code. Evidence:
   `R17_10_BATCHED_DEFERRED_RECLAIM_DESIGN.md` §6 + §7 (lines 555–668).


---

### D3

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 3 (`[D] Deferred designs` tier) — "**R11-7 page-run layer (R12-13 deferred).**"*


   NO-GO now; the complete design remains a reusable CONDITIONAL-GO starting
   point IF a real workload
   materializes that allocates thousands of simultaneously-live 1.25–2.0 MiB (or
   larger uniform-size) objects and is measured `MAX_SEGMENTS`-bound or
   OS-reservation-syscall-bound (not RSS-bound — that is solved wherever
   `exact-span-large` is enabled). No demonstrated victim exists today.
   Evidence: `R12_13_PAGE_RUN_LAYER_DEFERRED.md` §4 (lines 188–237).


---

### D4

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 4 (`[D] Deferred designs` tier) — "**R14-7 expandable / chained `SegmentTable`.**"*


   Design-only; implement ONLY when (1) a real workload
   needs >`MAX_SEGMENTS`−1 (4095) simultaneously-live
   Large objects, OR (2) a future `MAX_SEGMENTS` raise stops being "cheap" by
   §1's criteria, OR (3) page-run is pursued (then re-evaluate this doc's
   tagged-`SegmentId` widening alongside it — both touch the same header field).
   Evidence: `R14_7_EXPANDABLE_SEGMENT_TABLE_DESIGN.md` §5 (lines 374–391).


---

### D5

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 5 (`[D] Deferred designs` tier) — "**R10-4 run-origin oracle (class-align carve).**"*


   DESIGN-ONLY, CONDITIONAL GO. Sound and real density gain (wide classes
   2/1/1 → 3/2/2), but only worth it
   if `medium-classes-wide` is pursued — which is itself NO-GO'd for
   `production` (large realloc regression). Re-evaluate only if wide classes are
   re-opened. Evidence: `R10_4_RUN_ORIGIN_ORACLE_DESIGN.md` §0/§7/§8.


---

### D6

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 6 (`[D] Deferred designs` tier) — "**R22-16 — remap-instead-of-copy for the medium→Large promotion memcpy"*


   DESIGN-ONLY. **Status pending correction (task
   #373/R23-4):** the design doc as committed verdicts NO-GO for
   remap-in-place under the current shared-segment model, reasoning that a
   promotion-time "is anyone else sharing my pages" check is unsolved — an
   independent review (`docs/reviews/2026-07-26-r22-readonly-review.md` P1)
   found, and I personally re-verified against `carve_block`'s bump-
   monotonicity (`src/alloc_core/alloc_core_small.rs`) and the empty-segment-
   only reset (`decommit_empty_segment_impl`,
   `src/alloc_core/alloc_core_small_pool.rs`), that this specific blocker is
   based on a flawed premise: a live carved block's byte range is provably
   exclusive for its entire live lifetime, so no promotion-time check is
   actually needed for LINUX sub-region remap specifically. The
   base-address-stability blocker for WHOLE-segment remap is real and
   unaffected. Task #373 will correct the document's verdict (expected:
   NO-GO for whole-segment remap stands; Linux sub-region remap becomes
   CONDITIONAL-GO pending a correctness prototype) — do not cite this
   item's current NO-GO framing until that correction lands. Separately, the
   MediumExtent one-object-per-segment redesign (a different, larger-scope
   mechanism reusing the `SegmentKind::Large` pattern) remains its own
   CONDITIONAL-GO, gated on a still-unrun Stage-1 workload-shape measurement
   (what fraction of medium allocations actually cross the promotion
   threshold). Evidence: `R22_16_PROMOTION_REMAP_DESIGN.md` (full report,
   §4/§6 for the two candidate directions and verdict, pending correction).
   **2026-07-27 update — DONE (task #373, R23-4):** the correction landed.
   Independently re-verified §2.4's blocker against the CURRENT source (not
   just re-trusting the flagged premise): `carve_block`
   (`alloc_core_small.rs:1429-1557`) and `carve_batch` (`:1608-1721`) are
   both monotonically forward-only bump advances, and a full `grep -rn
   "set_bump" src/` found the ONLY backward reset
   (`decommit_empty_segment_impl`, `alloc_core_small_pool.rs:751,812`) is
   reachable, on every production path, only after
   `dec_live_and_maybe_decommit` has confirmed the WHOLE segment's
   `live_count == 0` — so a live medium block's byte range is provably
   exclusive for its entire lifetime, exactly as this update's prior
   paragraph expected. §2.4's neighbor-liveness blocker is retracted;
   §3.1-3.3's base-address-stability blocker for whole-segment remap is
   confirmed independent and unaffected. **New finding beyond what was
   expected going in:** traced `try_promote_to_large`
   (`src/registry/heap_core_free.rs:1276-1343`) and found today's
   memcpy-based promotion frees the source block through the perfectly
   ordinary `dealloc` → `BinTable` free-list path (medium classes share the
   same `BinTable`/`SMALL_CLASS_COUNT` indexing as small classes,
   `size_classes.rs:138,165,95-111`) — so the "permanent hole" bookkeeping
   concern §3.3 originally flagged is **only partially solved by
   monotonicity**: bump will never re-carve a vacated span (solved), but
   nothing stops that span's offset from being pushed onto `BinTable` and
   reissued via ordinary free-list reuse (NOT solved — this is a new design
   discipline a remap implementation must observe, not a currently-existing
   blocker). Also disclosed, not silently fixed: a `#[doc(hidden)]`
   test-only hook (`dbg_force_decommit_retain_for`,
   `alloc_core_small_pool.rs:694-707`) resets bump without itself checking
   `live_count` (trusting its one test caller to have emptied the segment
   first) — unreachable from any production alloc/dealloc/realloc path, so
   it does not weaken the production-path argument, but is exactly the kind
   of edge case this task was told to look for and report honestly rather
   than paper over. **Revised verdict:** NO-GO for whole-segment remap
   (base-address stability, unaffected) and NO-GO for Windows specifically
   (a third, separate blocker — placeholder-VA/`MEM_REPLACE_PLACEHOLDER`
   only moves section-object-backed mappings, and `crates/aligned-vmem` uses plain
   anonymous `VirtualAlloc` with no section handle, §1.2 — untouched by
   this correction); **CONDITIONAL-GO for LINUX SUB-REGION remap
   specifically**, pending a correctness prototype that adds the `mremap`
   FFI surface AND builds the still-missing "never free-list-push a
   remap-vacated offset" discipline §10.3 identifies as the one remaining
   unbuilt piece. A DESIGN-ONLY (not implemented) sketch of that prototype's
   minimal scope (Linux-only, page-aligned medium block only, exact-span
   remap, new Large/extent registration, vacated-range exclusion from
   `BinTable`, mandatory memcpy fallback on any remap error) is recorded.
   Full derivation: `R22_16_PROMOTION_REMAP_DESIGN.md` §10 (the correction
   section) — original §0-§9 content preserved verbatim per this project's
   "append, don't rewrite" convention.
   **2026-07-29 update — MediumExtent's Stage-1 trigger MEASURED, NO VICTIM
   (task #436, R29-5):** ran the §5.1 workload-shape measurement this design
   doc specified but never itself executed. New `bench-internals`-gated
   diagnostic counters (`PROMOTION_COUNT`/`PROMOTION_BYTES_SUM`/
   `PROMOTION_BYTES_MIN`/`PROMOTION_BYTES_MAX`/`PROMOTION_BYTES_HIST`,
   `src/alloc_core/alloc_core.rs`, read via `AllocCore::dbg_promotion_*`)
   record every `try_promote_to_large` event's copied-byte count. A new
   example (`examples/r29_5_promotion_frequency_gate.rs`) drives a realistic
   `Vec::push`-shaped doubling-growth workload — 4,000 small-population
   objects (ceiling uniform in `[64B, 64KiB)`, never crossing the 256 KiB
   threshold by construction), 40 large-population objects (ceiling uniform
   in `[64B, 2MiB)`, a conservative 100:1 small:large ratio), plus 20,000
   background never-grown allocations so the denominator reflects realistic
   allocator traffic, not just the two growth populations in isolation.
   **Result:** promotions fire on 0.054% of total allocation activity
   (33/60,722) and 0.82% of growth objects (33/4,040) ever promote even
   once; RARE by every denominator tried. The AGGREGATE bytes moved by all
   33 promotion events combined is only ~4.1 MiB — small, because promotion
   fires at most once per growth trajectory (subsequent grows ride the
   Large-path in-place OPT-G fast path for free) and few objects ever reach
   it. Every single promotion event copied exactly 131,072 B (128 KiB) — a
   structural consequence of pure-doubling growth always visiting exactly
   that value as the last medium-size step before crossing the 256 KiB
   threshold, not measurement noise (confirmed reproducible: two independent
   runs with the same seed produced byte-identical results). Applying the
   design doc's own "No victim, no implementation" rule: **NO VICTIM** under
   this realistic workload shape. MediumExtent (4a) stays deferred — this
   task does not open a follow-up design/prototype task per its own brief,
   even though the verdict is a clean reject-on-frequency-grounds; a
   sufficiently different, more promotion-heavy workload shape COULD in
   principle move this finding, but that is not asserted here, only left as
   a theoretical door R29-5 did not need to close. Full derivation, raw
   logs, and the summary CSV: `R29_5_PROMOTION_FREQUENCY_GATE.md` +
   `R29_5_PROMOTION_FREQUENCY_GATE_summary.csv` +
   `_raw_r29_5_run1.log`/`_raw_r29_5_run2.log`. The 4b (Linux sub-region
   remap) CONDITIONAL-GO is UNCHANGED by this update — its own trigger (a
   correctness prototype) is an orthogonal question this task did not touch.


---

### D14

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 14 (`[D] Deferred designs` tier) — "**R25-8 — run-encoded free batch (arithmetic free list).**"*


    Design-only; triggered by R25-3's NO-GO (the third consecutive NO-GO in
    the magazine-overflow free-path region, after R24-3's `flush_magazine_class`
    merge and R24-4's bulk-mask primitives). Explores a run-descriptor
    alternative to the intrusive per-block free list: record
    `(segment, first_offset, count, stride)` for a homogeneous contiguous
    batch, allocate FROM it arithmetically (no free-list walk while the run is
    intact), materialize ordinary free-list nodes only on split/escape.
    CONDITIONAL-GO: the design is sound, but the magazine-overflow free path
    (the region that motivated the study) fails the run-descriptor's own
    contiguity precondition (the magazine is LIFO in FREE-order, not
    offset-order), and the M2 double-free guard forces `mark_free` to stay
    per-block — so the free-side win collapses to a single hot store R24-4
    already proved net-negative to coalesce. The one new lever is the alloc
    side (`read_next` chain elimination), reachable only via a contiguous-batch
    consumer that does not exist today (R23-7's `dealloc_batch`, P2).
    Implement ONLY if BOTH triggers fire: (a) a real contiguous-batch consumer
    emerges, AND (b) a Stage-1 Ir measurement on it confirms the `read_next`
    chain is the dominant remaining cost. No `src/` change; design doc only.


---

### D15

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 15 (`[D] Deferred designs` tier) — "~~**R27-11 — reservation-only overflow tier for the small-segment pool"*

    >   (the decomposition gate); see item 16 in `[L]` for the full honest-reject
    >   entry.

    The idea: a SECOND tier beyond the four committed hot segments — decommit
    the payload pages but retain the VA reservation and segment-table
    identity for a short window, recommit on reuse, release on decay or
    budget pressure. This is explicitly NOT a replacement for the hot
    committed pool (that shape was already correctly rejected elsewhere in
    this project); it would only be worth building if avoiding the
    reserve/release + metadata-reinit cost (as opposed to the unavoidable
    recommit/page-fault cost) is itself a material win. **Evaluated this
    round and NOT opened**: trigger 1 (retention cost too high for a default)
    fires — R27-3/R27-4 measured it directly, and R27-5's independent design
    task reached the same "keep the conservative default" conclusion by a
    different route. Trigger 2 (the reserve/setup/metadata-reinit cost is a
    material fraction of the segment-lifecycle cost, isolated from
    recommit/page-fault) has never been measured by any report in this
    project's history — R27-4 measured the AGGREGATE win from eliminating
    decommit→reserve churn, not its internal cost breakdown. Since both
    triggers are required and one is unmeasured (not "failed," genuinely
    unknown), opening the design now would violate the task's own explicit
    conditional-entry rule. No design doc written; no `src/` change. The next
    trigger is a bounded, cheap Stage-1 measurement, not a full design.


---

### D25

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 25 (`[D] Deferred designs` tier) — "**R9-5 / R11-8 / R13-3 — `virgin-zero-skip` promotion decision is"*

   >   563–568) + §8 (analytical win ceiling);
   >   `R11_8_SMALL_VIRGIN_ZERO_SKIP_DESIGN.md` §8 (independent re-verification,
   >   same CONDITIONAL-GO); `R13_3_VIRGIN_ZERO_SKIP_MAGAZINE_GATE.md` (the
   >   only post-design measurement, explicitly NOT a promotion verdict);
   >   `Cargo.toml:737–744` (feature def + the dangling "see this task's own
   >   report for the GO/CONDITIONAL-GO/NO-GO recommendation" pointer, which
   >   points at a recommendation that does not exist).

   Surfaced by the R28 independent review §3.2
   (`docs/reviews/2026-07-29-oh-acceleration-code-project-review.md`): a
   pending shipping decision was living ONLY inside a `Cargo.toml` comment —
   exactly the failure mode `docs/CORRECTNESS_OPEN_ITEMS.md`'s own stated
   purpose (lines 46–50) says its sibling indexes exist to prevent. The full
   non-production-feature survey this item was extracted from lives in
   `docs/FEATURE_PROMOTION_STATUS.md`. This task (R29-12, #443) is
   docs/indexing only — it does NOT run the missing measurement and does NOT
   change `production`'s composition.

   **2026-07-29 update (R29-16, task #447):** the missing Stage-0/Stage-3
   measurement this item named as its "Next trigger" was run. New arms
   `benches/perf_gate_iai.rs::alloc_zeroed_calloc_{virgin,recycled}_64k[_prefix]`
   (iai, paired-prefix subtraction, `alloc-core + alloc-decommit +
   virgin-zero-skip + bench-internals`, Linux/WSL only) isolate ONE
   `alloc_zeroed(64 KiB)` call's own Ir cost on a genuinely virgin
   bump-carved block vs. a genuinely recycled/dirty free-list-popped block.
   Result (2 byte-identical runs): virgin = 3,067 Ir, recycled = 65,624 Ir
   (~21.4× ratio) — a real, large, deterministic confirmation that the
   feature skips a substantial memset exactly as designed. New wall-clock
   bench `benches/r29_16_virgin_zero_skip_calloc_wallclock.rs` (mirrors
   R13-3's own was/now structure) at the SAME 64 KiB size found NO clean
   ON/OFF separation across repeated reps, with a specific, source-verified
   explanation: `production`'s default composition commits ordinary
   Small-segment pages eagerly (`primordial-lazy-commit` on,
   `small-segment-lazy-commit` off), so a fresh 64 KiB span's OS first-touch
   page-fault cost is paid either way, masking the software-level saving at
   the wall-clock level even though Ir proves it is real. No new
   `bench-internals` hook was needed — both scenarios were built entirely
   from already-shipped, already-safe `AllocCore::alloc`/`alloc_zeroed`/
   `dealloc` plus pre-existing `#[doc(hidden)]` read-only diagnostics
   (`dbg_layout_class_for`/`dbg_block_size`). No production default was
   changed. Full report: `docs/perf/R29_16_VIRGIN_ZERO_SKIP_CALLOC_GATE.md` +
   `_summary.csv` + six `_raw_r29_16_*.log` files (see that report's §7 for
   exact reproduction commands). `docs/perf/R13_3_VIRGIN_ZERO_SKIP_MAGAZINE_GATE.md`
   received a dated append-only addendum recording the same result in place
   (its original "no significant difference" finding was NOT rewritten).

   **2026-07-29 correction (same day, independent readonly review,
   `docs/reviews/2026-07-29-r29-readonly-review.md` finding P1-4):** the
   wall-clock "eager page-commit" explanation above is UNCONFIRMED. The
   "virgin" scenario's own `criterion` closure frees its whole batch at the
   end of each `b.iter()` call; every iteration after the first therefore
   pops a RECYCLED block off the free list (`alloc_small_with_virgin` checks
   the free list BEFORE the bump-carve path where the skip fires,
   `src/alloc_core/alloc_core_small.rs:274-297`) — the scenario never
   repeatedly exercises the virgin path it claims to measure, which is a
   simpler and more direct explanation for the observed lack of ON/OFF
   separation than eager page-commit. The Stage 1 Ir isolation (21.4×) is
   UNAFFECTED (single-shot Callgrind arms, not a reused closure). See
   `R29_16_VIRGIN_ZERO_SKIP_CALLOC_GATE.md` §8 for the full correction and
   `docs/perf/OPEN_ITEMS.md` item 25's current-state card for the updated
   next-trigger (fix the bench, then re-run, before any promotion decision).

   **2026-07-30 resolution (R30-3, task #452):** the wall-clock bench was
   rebuilt from scratch, not patched — `benches/r30_3_virgin_zero_skip_native_gate.rs`,
   a custom `Instant`-timing-loop harness (Criterion has no first-class
   channel to report custom per-cell oracle data alongside timing, so this
   follows the project's existing `heap_fanin_persistent.rs`/
   `directory_threshold_probe.rs` precedent instead) carrying a
   PATH-ACTIVATION ORACLE built from the pre-existing
   `AllocCore::dbg_small_zero_pass_count()` counter — no new hook needed.
   The oracle caught a real design bug during THIS task's own development
   (a first attempt at a 16-block virgin batch measured only 6.25%
   virgin-path activation and was rejected by the gate before any number
   could ship): `carve_block_with_refill`'s unconditional 31-block refill
   (Phase 9 amortisation, `src/alloc_core/alloc_core_small.rs:346-376`)
   means any same-class multi-block burst pops recycled blocks off the
   free list for all but the first call, capping virgin activation at
   ~1-in-32 regardless of batch size. Fixed to a single-call-per-fresh-heap
   shape (`VIRGIN_BATCH = 1`, `VIRGIN_REPS = 50`); the corrected judge
   passes its own oracle at 100.00% minimum activation on all 48 ON-binary
   cells (both eager and lazy small-segment commit). Native wall-clock
   result: virgin-scenario OFF-vs-ON deltas are sign-inconsistent and not
   distinguishable from this host's own same-binary run-to-run noise;
   recycled-scenario deltas show a small but direction-consistent
   regression (ON slower on 48/48 cells) attributed to the feature's own
   extra dispatch bookkeeping on its non-virgin path. **Verdict: NO-GO for
   `production` promotion** — no calloc-heavy workload demonstrates a
   material, noise-distinguishable wall-clock win at this sample size/host,
   and the structural ~1-in-32 refill-batch dilution independently narrows
   the feature's realistic victim profile. Recommendation: keep
   `virgin-zero-skip` opt-in, documented as a narrow-profile feature (only
   useful for one-call-per-class-per-heap or cross-class calloc patterns,
   not same-class calloc bursts). Full report:
   `docs/perf/R30_3_VIRGIN_ZERO_SKIP_NATIVE_GATE.md` + `_summary.csv` + six
   `_raw_r30_3_*.log` files (see that report's §1 for exact reproduction
   commands). This closes item 25's outstanding next-trigger; no further
   action is pending unless a future round wants to pursue the higher-
   sample-count / different-workload-shape follow-ups named in that
   report's §6.


---

### D26

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 26 (`[D] Deferred designs` tier) — "**R12-9 — `small-segment-lazy-commit` (and the `alloc-lazy-commit` alias)"*

   >   explicit "not part of this recommendation" scope-out);
   >   `Cargo.toml:685–704` (the `small-segment-lazy-commit` feature def with
   >   the same reasoning); `Cargo.toml:635–656` (`alloc-lazy-commit` = pure
   >   `["primordial-lazy-commit", "small-segment-lazy-commit"]` alias, so its
   >   promotion status reduces entirely to `small-segment-lazy-commit`'s —
   >   `primordial-lazy-commit` is already in `production`).

   `alloc-lazy-commit` is a pure combinator alias (no `#[cfg]` in `src/`
   tests its own name; it just turns on both sub-features), so it has no
   independent promotion decision — its status IS `small-segment-lazy-commit`'s
   status. Surfaced by the R28 independent review §3.2; full survey in
   `docs/FEATURE_PROMOTION_STATUS.md`. Docs/indexing only (R29-12, #443): no
   `src/`/`Cargo.toml` feature change, no `production` re-composition.


---

## [L] Low-priority — honest reject

### L7

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 7 (`[L] Low-priority — honest reject` tier) — "**R14-5 §4 — dedicated timing gate for O(40) vs O(8) Large-cache scan on a"*


   Deferred "if a future review wants a
   number attached to the 'cheap' claim" specifically for N=1/2/4 (R13-8 already
   measured the 24-distinct-size turnover shape). Evidence:
   `R14_5_LARGE_CACHE_EXTENDED_HARDENING_GATE.md` (lines 240–248).


---

### L8

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 8 (`[L] Low-priority — honest reject` tier) — "**R14-6 §1.1 — compounding reserved-capacity growth factor (beyond 4×).**"*


    Deferred "if 4×'s real numbers ever stop being enough"; would need new
    per-segment chain-identity state or a threaded hint through the shared
    `alloc_large_slow` path. Evidence:
    `R14_6_ADAPTIVE_RESERVED_CAPACITY_GATE.md` (lines 89–95).


---

### L9

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 9 (`[L] Low-priority — honest reject` tier) — "**R15-1 §7 — nonempty-summary-word optimisation for `drain_dirty_segments`.**"*


    Explicitly NOT recommended now (ceiling below this task's own noise floor).
    Revisit ONLY if `MAX_SEGMENTS` is raised again by a large factor (toward the
    R14-7 expandable table) OR a much-higher producer-class fan-in than N=8
    becomes a real target. Evidence: `R15_1_MAX_SEGMENTS_DRAIN_SCAN_COST.md` §7
    (lines 519–555).


---

### L10

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 10 (`[L] Low-priority — honest reject` tier) — "~~**R9-9 — warm-batch-on-`SeferAlloc`-heap arm.**~~ **DONE (task R10-7,"*


    Moved to "Recently resolved" below —
    left here struck through rather than deleted so the original ask stays
    visible next to its closure. R10-7 built exactly the fourth arm this
    item asked for (`batch_core_warm`/`scalar_core_warm`, Part 1) plus the
    realistic tcache-aware design (`batch_tcache`, Part 2) and measured both
    against the real warm `SeferAlloc` scalar path. Evidence:
    `R9_9_BATCH_BENCH_FOLLOWUP.md` (lines 334–343, the original ask);
    `R10_7_BATCH_WARM_ARM.md` (the closure). **Caught late** (2026-07-27,
    task #376/R23-7) — this item sat marked "open" in this index for two
    full rounds (R11 through R23) after R10-7 had already resolved it in
    the very next round after R9-9, because R10-7's own commit did not
    touch `OPEN_ITEMS.md` — the same "report lands, index not updated in
    the same commit" failure mode this file's own convention (§ "When you
    close an item") exists to prevent.


---

### L11

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 11 (`[L] Low-priority — honest reject` tier) — "**R11-3 — joint threshold×pad-target sweep.**"*


   The R11-3 probe fixed the
    pad-target at 2 MiB; "a joint threshold×pad-target sweep is future work."
    Only relevant if `medium-classes-wide` promotion is re-opened. Evidence:
    `R11_3_REALLOC_SMALL_TO_LARGE_PROMOTION_DESIGN.md` (lines 483–485).


---

### L12

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 12 (`[L] Low-priority — honest reject` tier) — "**R22-6 — sub-16 KiB geometric-ladder OPT-H probe (optional, ~1 hour).**"*


    Not a variant of the now-closed medium-ladder item (see "Recently resolved"
    below) — a DIFFERENT ladder with much friendlier LCM ratios. The
    geometric run below the medium classes steps by ~1.25× per class (e.g.
    16 KiB → 32 KiB doubles, giving `lcm(16 KiB, 32 KiB)/32 KiB` = ratio 2, i.e.
    roughly 50% of tail-adjacent carve positions clear OPT-H's alignment
    precondition, vs. the medium ladder's 1-in-3-to-1-in-30 ratios). A
    Vec-push-shaped 16 B→16 KiB hot-buffer harness would plausibly show a
    20–50% Stage-1 hit rate — a real, currently-unmeasured data point. BUT:
    this is also the size range where the move-leg OPT-H would avoid is
    already cheapest — `realloc_grow_geometric` (64 B→4 MiB) is already
    reported as **~40× faster than `mimalloc`** (9.7 µs vs 383 µs;
    `README.md:244-245`/`:639`) via the existing OPT-G in-place Large-grow
    mechanism — so the marginal payoff of also fast-pathing the sub-16 KiB
    tail is small even at a favorable hit rate. Recorded as optional,
    low-priority, roughly-one-hour-if-ever-revisited — explicitly NOT the
    "one remaining unexplored variant of an active high-value lever" (that
    framing is retired along with item 1's closure below; this is a
    low-value, low-cost curiosity probe, not a next step a round should plan
    around). Evidence: this file's own item-1 closure entry below (the LCM
    argument that motivates distinguishing the two ladders) +
    `docs/perf/R20_3_INPLACE_MEDIUM_GROW_DESIGN.md` §5.3 (the single-hot-buffer
    victim pattern, which applies equally to the geometric ladder).

    **⚠ CORRECTION (2026-08-05, R34-23 gate; filed as task #558, finding G4
    of `docs/reviews/2026-08-05-r34-review-remediation-readonly-review.md`)
    — the "~40× faster than `mimalloc`" figure above is wrong, not merely
    superseded, and the two README line-number pointers are dead.**
    `docs/perf/R34_23_REALLOC_AND_VEC_GATE.md` found the 9.7 µs/~40× figure
    physically impossible — the 64 B→4 MiB ×2 chain's final grow step (2
    MiB→4 MiB) exceeds the Large segment's committed `span_usable` and forces
    a real 2 MiB copy, which alone costs tens of µs at modern memory
    bandwidth. A path-activation-oracle re-verification found the real ratio
    is **~1.8× faster than `mimalloc`** (criterion: ~238 µs vs ~431 µs) to
    **~2.1× faster** (R34-23 direct gate: ~210 µs vs ~444 µs) — see
    `docs/perf/R34_23_REALLOC_AND_VEC_GATE.md` §0 and §5. Separately, the two
    README pointers this entry cited (`README.md:244-245`/`:639`) no longer
    point at related content as of this same session's edits: `:244-245` is
    now small-pool-latency prose and `:639` is a row of the `unsafe`-seam
    inventory table, neither about realloc. The corrected, live
    `realloc_grow_geometric` figures are at `README.md:918`, `:921-930`
    (the re-measurement note), and `:1203-1207`. This item's decision (low
    marginal payoff of a sub-16 KiB OPT-H fast path) is UNCHANGED by this
    correction — the corrected ~1.8–2.1× ratio is still the cheapest
    move-leg cost in this size range, so the "small marginal payoff even at
    a favorable hit rate" conclusion still holds; only the cited magnitude
    and the README pointers were wrong. Per this project's
    append-only-correction convention, the original text above is NOT
    rewritten — this note stands beside it as the current-truth pointer,
    matching the precedent set by `docs/ALLOC_BENCH.md`'s dated correction
    block for the same underlying figure (task #552, commit `d46c349` —
    reworded by the later G1/task #555 rebase to `a7d7395`; cited here by
    its original SHA since this note describes the state at time of
    writing, before that rebase ran). The live current-state card at
    `docs/perf/OPEN_ITEMS.md` item 12 (fixed by task #548, commit `73817ee`
    — likewise reworded by G1/task #555 to `5e75032`) already cites the
    corrected ratio; this note brings the archived history this file's own
    back-link points readers to into agreement with it.


---

### L44

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 44 (`[L] Low-priority — honest reject` tier) — "**R25-3 — `FLUSH_N` sweep (4/8/12/16) at fixed `TCACHE_CAP`=16.**"*


    Task #397, 2026-07-28. Swept the magazine-overflow half-flush constant
    `FLUSH_N` across `{4, 8 (baseline), 12, 16}` with `TCACHE_CAP` held fixed,
    gated on all 5 of: in-context Ir bulk-free sweep (N=17/32/64/256/1024),
    free-then-immediate-realloc burst Ir, oscillating live-set (8..24)
    boundary-stress Ir, ordinary interleaved-churn regression check, and a
    non-Ir refill-count/tcache-hit-rate cross-check (a new example,
    `examples/r25_3_flush_n_oscillating_probe.rs`, reusing the existing
    `alloc-stats` `tcache_hits` counter). The oscillating gate's refill-thrash
    finding at `FLUSH_N=16` (every overflow event during a shrink phase
    empties the magazine completely, so the immediately-following growth
    phase's first alloc is GUARANTEED to miss and pay the cold
    `refill_magazine_slow` path) is the third NO-GO in this exact free-path
    magazine-overflow code region this round cluster, after R24-3
    (`flush_magazine_class` bitmap-clear merge) and R24-4 (bulk-mask
    `clear_many`/`set_many` primitives) — all three confirm this region
    resists optimization by the mechanisms tried so far. `git diff HEAD --
    src/` is empty; the new bench arms (`benches/perf_gate_iai.rs`) and probe
    example are kept as reusable measurement infrastructure (R24-2
    precedent), since they measure whatever `FLUSH_N` the tree is currently
    built with rather than hardcoding a value.


---

### L16

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 16 (`[L] Low-priority — honest reject` tier) — "**R27-11 — reservation-only overflow tier (MOVED here from `[D]` item 15;"*

    >   decomposition gate); `R29_3_DECOMMIT_RESERVE_DECOMPOSITION_GATE_summary.csv`;
    >   `R27_3_POOL_RETENTION_GATE.md` + `R27_4_REAL_DEFAULT_AB_GATE.md` (trigger 1
    >   evidence — still fires); `R27_5_ADAPTIVE_POOL_BUDGET_DESIGN.md` §4.2.

    Moved from `[D]` item 15 (R29-3, task #434): the reservation-only overflow
    tier was a conditional design gated on BOTH triggers firing. Trigger 1
    (retention cost unacceptable for a default) fires (R27-3/R27-4). Trigger 2
    (avoidable overhead is a material fraction of the cycle) was unmeasured
    until R29-3. R29-3's wall-clock decomposition measured (1+2+3) avoidable at
    **1.0-1.3%** of the cycle — two orders of magnitude below the 20% materiality
    threshold. Page-fault cost (98.7-99.0%) dominates overwhelmingly. The design
    must NOT be opened; item moved here as an honest reject with the measured
    numbers as the documented reason.


---

### L17

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 17 (`[L] Low-priority — honest reject` tier) — "**R29-10 — alloc-hit `clear_magazine` block's per-pop cost (R3's"*


    This is the ALLOC-side sibling of item 1's free-side magazine-overflow
    decomposition cluster (R24-2 → R28-1): five rounds isolated free-path
    magazine sub-costs (`flush_class` 449 Ir, overflow 571 Ir, bitmap-clear 84 Ir,
    etc.), but ZERO measurement existed for this alloc-side sub-mechanism until
    R29-10, despite alloc and free executing equally often. The isolated 12.19
    Ir/hit is small in absolute terms (vs 449/571/4,065 Ir material costs),
    correctness-required (R3 NO-GO), and dominated by `segment_base_of_ptr`
    (already R22-17's open item) — so this item enters OPEN_ITEMS as a measured
    honest-reject, closed with the number attached (strictly more than R3
    achieved). R3's own text in `IAI_BASELINE.md` is preserved verbatim with a
    dated append-note pointing here.


---

### L18

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 18 (`[L] Low-priority — honest reject` tier) — "**X4 (2026-07-05) — two recycle experiments (`TCACHE_CAP` 16→32 and a 64-bit"*


    Transcribed from `IAI_BASELINE.md` (R29-11, task #442) — migration of a long-unindexed `honest-reject` (see the named-source note in this file's Scope). Verdict and revisit trigger copied verbatim/close-paraphrased from the source section; no re-measurement performed.


---

### L19

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 19 (`[L] Low-priority — honest reject` tier) — "**X6 (2026-07-05) — clz `class_for` vs the 16 KiB `SIZE2CLASS` LUT.**"*


    Transcribed from `IAI_BASELINE.md` (R29-11, task #442).


---

### L20

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 20 (`[L] Low-priority — honest reject` tier) — "**X5 (2026-07-05) — per-class segment-queue bitmap (cheapest variant).**"*


    Transcribed from `IAI_BASELINE.md` (R29-11, task #442). NOTE: this is the first of THREE independent attempts at the same `find_segment_with_free` scan barrier (X5 → T10 → R1, items 20/22/23 below); all three record the SAME structural barrier (every current bench models ≤3 live segments) — see R1's "confirmed a fourth time" note.


---

### L21

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 21 (`[L] Low-priority — honest reject` tier) — "**G1 (2026-07-10) — magazine double-free oracle fold into `AllocBitmap`.**"*


    Transcribed from `IAI_BASELINE.md` (R29-11, task #442).


---

### L22

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 22 (`[L] Low-priority — honest reject` tier) — "**T10 (2026-07-12) — per-class "last found segment" hint for `find_segment_with_free` (NO-GO, reverted).**"*


    Transcribed from `IAI_BASELINE.md` (R29-11, task #442). Second of three attempts at the scan barrier (after X5, before R1).


---

### L23

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 23 (`[L] Low-priority — honest reject` tier) — "**R1 (2026-07-13) — per-segment availability hint for `find_segment_with_free` (NO-GO, clean revert).**"*


    Transcribed from `IAI_BASELINE.md` (R29-11, task #442). Third and final of the three attempts at the scan barrier; together with X5 (item 20) and T10 (item 22) these share ONE next trigger (a genuine ≥64-segment bench).


---

### L24

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 24 (`[L] Low-priority — honest reject` tier) — "**R5-R2b (2026-07-14) — the wall-clock churn regression signal is NOT an algorithmic/Ir regression (honest rej"*


    Transcribed from `IAI_BASELINE.md` (R29-11, task #442). R5-R2's wall-clock signal itself remains a methodologically sound result — R5-R2b only establishes the difference is not an Ir/algorithmic regression (plausible-but-UNVERIFIED Windows-native cause noted above).

---

### L27

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 27 (`[L] Low-priority — honest
reject` tier) — "**R29-13 — large-cache `headroom_bytes` (default 256
MiB/heap) idle-RSS floor measured for the first time; confirmed-by-design, no
action taken.**"*

**2026-07-29 (R29-13, task #444).** Sourced from
`docs/reviews/2026-07-29-oh-acceleration-code-project-review.md` §1.2: Rounds
25–27 spent four tasks and three gate reports quantifying the small-segment
pool's `~+8 MiB/heap` post-teardown retention floor
(`R27_3_POOL_RETENTION_GATE.md` et al.), while the large-cache's default
headroom — 256 MiB/heap, 32x the small pool's 16 MiB byte cap — had never
been measured at all. This task built `examples/r29_13_large_cache_retention_gate.rs`,
mirroring R27-3's subprocess-per-arm-isolation + config-self-verification
methodology exactly, adapted to a LARGE-object workload (8 distinct 34 MiB
objects per thread, one per base large-cache slot, 272 MiB designed /
288 MiB measured fill per heap — chosen to exceed every headroom arm in the
sweep) and to long-lived, non-exiting threads (holding each heap alive
through post-teardown, post-idle, and post-drain measurement points, since
the whole point is measuring the floor BEFORE `HeapCore::trim_for_recycle`
would unconditionally reclaim everything at thread exit).

Swept `headroom_bytes` ∈ {0, 16 MiB, 64 MiB, 256 MiB} at thread counts
{1, 8, 32}, 3 repetitions each (36 child processes total, each in its own
freshly-spawned OS process). Every arm self-verified its resolved headroom
via a NEW thin `HeapCore::dbg_decay_config()` delegation (exposing the
pre-existing `AllocCore::dbg_decay_config`, which already returned
`(decay_rate_bp, decay_interval_ms, headroom_bytes)` but was not previously
reachable from `HeapCore`/`registry`) — read back from the allocator's own
diagnostic surface, not assumed, per CLAUDE.md's R26-4 config-sweep evidence
rule. `config_conflicts_total()` delta was 0 in every arm (fresh-process
isolation proven). Every arm hard-asserted admission
(`used_post_teardown_max > 0`) and, for non-zero-headroom arms, that the
post-teardown large-cache byte count never fell below the configured
headroom (trivially satisfied here since no decay tick ever fires during
the tight fill/teardown loop — see below).

**Headline result:** every one of the 36 arms showed **identical**
post-teardown `used_post_teardown_max = 301,989,888` bytes (288 MiB, the
page-rounded physical span size of 8 × 34 MiB requests) regardless of
`headroom_bytes` — because `maybe_decay_large_cache`'s first-call
timer-priming rule (`src/alloc_core/alloc_core_large_cache.rs:320-356`) means
the very first dealloc in a fresh heap only primes the 1000 ms decay-interval
timer without decaying, and every subsequent dealloc in the SAME tight
teardown loop (microseconds apart) also finds `elapsed < decay_interval` and
skips decay too — so headroom has NO visible effect on the immediate
post-teardown number; it only matters once decay actually gets a chance to
run. Across a full 2-second idle window (100 ms/1 s/2 s samples, zero
allocation activity), the idle delta was **exactly 0 KiB in all 36 arms** —
direct empirical proof that pure idle reclaims nothing at ANY headroom
setting (not merely at the 256 MiB default), because idle means
`maybe_decay_large_cache` is never even called, so the wall clock is never
sampled.

The headroom policy's actual effect was observed only via an EXPLICIT forced
decay-to-fixed-point (`dbg_force_decay_tick` — a new thin `HeapCore`
delegation exposing the pre-existing `AllocCore::dbg_force_decay_tick` —
looped until `dbg_large_cache_used()` (also newly exposed at the `HeapCore`
level via `dbg_large_cache_used`/`dbg_large_cache_slot_sizes`, both
pre-existing `AllocCore` accessors) stopped changing between iterations).
Converged floors: headroom 0/16 MiB → ~0.2–3.2 MiB/heap residual
(98.8–99.9% reclaimed — the whole-segment (~36 MiB) eviction granularity
overshoots a 16 MiB target to near-zero); headroom 64 MiB → ~34.2–37.2
MiB/heap (86.5–87.4% reclaimed — converges to roughly one retained segment);
**headroom 256 MiB (the shipped default) → ~238.2–241.3 MiB/heap, only
12.4–12.5% reclaimed** — roughly six retained ~36 MiB segments, by far the
largest absolute and proportional floor in the sweep, exactly matching the
doc's own claim (`large_cache_config.rs:46-48`, "the cache does not decay
below this level") once forced convergence is used to actually observe it.

**Verdict:** confirmed-by-design, NOT a bug. No default was changed
(`DEFAULT_HEADROOM_BYTES` remains 256 MiB) — the task was measurement-only.
Two small `src/` additions were both diagnostic-only, `bench-internals`-gated,
no production caller, no new `unsafe`, no raw-pointer parameter: four thin
`HeapCore` delegation wrappers in `src/registry/heap_core_diag.rs`
(`dbg_large_cache_used`, `dbg_large_cache_slot_sizes`, `dbg_decay_config`,
`dbg_force_decay_tick`) exposing four PRE-EXISTING `AllocCore` accessors,
following the exact established pattern already used by
`dbg_pooled_count`/`dbg_pool_cap`/`dbg_segment_state_reconciliation` in that
same file. This closes the measurement-asymmetry gap the source review
identified: the small pool and large cache retention floors are now BOTH
quantified with the same rigor (subprocess isolation, self-verified config,
admission proof, idle-vs-forced-drain distinction). What remains explicitly
NOT measured (a follow-on, not opened by this task): whether a smaller
headroom would cost anything on large-object churn throughput/hit-rate
through the real `#[global_allocator]` — the large-cache analogue of R27-4's
real-default A/B for the small pool. Full report:
`docs/perf/R29_13_LARGE_CACHE_RETENTION_GATE.md` +
`R29_13_LARGE_CACHE_RETENTION_GATE_summary.csv` +
`docs/perf/_raw_r29_13_large_cache_retention_gate.log`.

---

### L82

*Back-link: `docs/perf/OPEN_ITEMS.md`, item 82 (`[L]` tier) — "fxx R12-03(b) / O-4 — доверие отрицательному ответу директории при маршрутизированной таблице"*

*Note: the 2026-10-13/14 owner decision (C‴ redesign, recorded in the current card in `docs/perf/OPEN_ITEMS.md`) superseded the "owner decision pending" and "HUMAN question (redesign vs new owner budgets)" states below — those are RESOLVED; the narrative is retained verbatim as the pre-P1-1 historical record.*

**Pre-P1-1 historical card (the following four bullets are exact copies of the former inline item 82 card from HEAD; the preceding note clarifies that pending states are historical).**

    - **Status:** OPEN — R19 gated the summary-word candidate C′ (PRF-01, arm B `6a8c9d97` over `main` `0fffe021`): **rejected, not merged** — NO-GO by the frozen Ir criteria (hot controls +569 Ir each against T = 10; producer +36992/4096 = +9.03125 Ir per remote free against ≤ +6), although the benefit cells passed with large margin (multiseg B/A 454636/4026117 = 0.113, seg_cycle B/A 1118770/12368927 = 0.090, growth16 slope 2.144 ≤ 2.5); the frozen judge's own machine verdict is INCOMPLETE (native `p50Ns == 0` in 13 of 108 rows), kept as such. Report `docs/perf/R19_PRF01_C_PRIME_GATE_RUN01.md`; HUMAN question there (redesign vs new owner budgets). **R20 update (2026-10-13):** candidate C'' (`edf90675`) ran under the v2 protocol on CI (run 38431619600): NO-GO — benefit cells pass (multiseg B/A 382 467/4 022 898 = 0.095, seg_cycle 895 801/12 364 116 = 0.072, growth16 slope 2.105), producer price +53 376/4096 = +13.03 Ir per free against <= +6 and construction cell +641 Ir against 0 + T_s 10 both fail; native axis deferred. Report `docs/perf/R20_PRF01_SIDECAR_SUMMARY_V2_RUN01_REPORT.md`, data `docs/perf/R20_PRF01_SIDECAR_SUMMARY_V2_RUN01/`; owner decision pending (redesign / budgets / close). Earlier status: R18 measured the routed discovery scan but did not promote a production change. The prefilter branch requires both `bench-internals` and the dedicated `r18_sidecar_scan_bench` cfg; production and ordinary IAI without that cfg retain the original unconditional `AcqRel` swap with no R18 TLS read. No numeric GO threshold was registered.
    - **Current-number-or-verdict:** R19 run01 (arm B `6a8c9d97` over A `0fffe021`, `SeferAlloc` as `GlobalAlloc` -> routed `HeapCore`, deterministic Ir): benefit cells met (multiseg_cold_256k B/A 0.113, seg_cycle_decommit_256k B/A 0.090, growth16 slope 2.144; limits 0.25, 0.25, 2.5); the four hot controls each move +569 Ir against T = 10 and the producer pays +9.03125 Ir per remote free against <= +6, both failed; machine verdict INCOMPLETE. The +569 is identical across four different workloads, i.e. a fixed per-instance cost (+512 memset of the extra sidecar bytes, +32 `RouteScan::next_cut`, +25 `drain_segment_sidecar`), not a per-operation tax; the per-operation neutrality (the `small_churn_16b_2n` slope) was never in the PRF-01 inventory. Earlier measurement (R18/R35): direct `SeferAlloc` `GlobalAlloc::alloc/dealloc -> HeapCore`, one binary/two runtime modes, features `production bench-internals internals`, cfg/RUSTFLAGS `r18_sidecar_scan_bench`, and explicit empty `RUSTC_WORKSPACE_WRAPPER`; exact identities and three-scenario tables are in the R35 report. Every arm activated routed scanning (Growth/Cycles/Publication: 99/275/92 scans). Candidate mode skipped empty-word exchanges but retired 32 more Ir per scenario; lower estimated cycles are Callgrind's model, not native latency. Directory authority remains false: remote pending bits, paused publishers and per-instance routing still prevent trusting a directory miss.
    - **Next trigger:** keep candidate measurement-only until (1) the load/skip race has an actual-type or reviewed refinement proof for eventual publication consumption, and (2) a matched production-layer workload measures native owner/producer latency and contention/coherence in the same regime. Then make an explicit promotion decision; do not infer it from Callgrind cycles or old logs. Two reviews on 2026-10-12 (`docs/reviews/2026-10-12-prf-open-questions-reviewer-answers.md` §1 and §4): a reviewer proposed protocol v2 with a 3 % relative budget; the arbiter @ox rejected that budget as a post-hoc fit (it admits the already seen +569 Ir and +9.03 Ir/free) and recommends instead: fix the control geometry prospectively (per-operation neutrality by the N/2N slope, construction and first scan in a separate one-sided cell), keep the +6 Ir/free budget, consider a redesign C-double-prime (set the summary bit only when the pending word goes from zero to non-zero) and removing the redundant zeroing, or an explicit owner override with the price recorded; the owner pre-recorded consequence of failure (revert to A+B behind a native gate) stands unless the owner decides otherwise. Owner decision pending. The run01 retained evidence directory (raw profiles) was archived outside the repository and its worktrees removed on 2026-10-12; the hashes in `docs/perf/R19_PRF01_C_PRIME_RUN01/MANIFEST.txt` still verify any copy.
    - **Evidence:** `docs/perf/R19_PRF01_C_PRIME_GATE_RUN01.md` (+ `docs/perf/R19_PRF01_C_PRIME_RUN01/`), `docs/perf/R19_PRF01_PRODUCER_PREFLIGHT_B03.md`, `docs/perf/R19_PRF01_SIDECAR_SUMMARY_PREREG.md` (Amendments A, B); `docs/perf/R35_SIDE_CAR_SCAN_PREFILTER_GATE.md`, `R35_SIDE_CAR_SCAN_PREFILTER_GATE_summary.csv`, `docs/perf/r35_sidecar_scan_evidence_test_oracle_final/` and the cited root raw logs; `docs/reviews/2026-10-08-src-review-xxs-round-17-P2.md`, R18 execution follow-up; current cfg/bench-internals guards in `src/alloc_core/segment/remote_bitmap/bitmap_scan.rs`. Perf 70's producer-contention axis remains separate and OPEN.

**Supplemental R19 report §4 detail:** native `p50Ns == 0` occurred in 13 of 108 rows (arm A 4, AA 7, B 2, all at n = 1); the WSL2 clocksource quantization mechanism is inferred, not proved.

---

## Recently resolved — full closure trail

*Back-link: `docs/perf/OPEN_ITEMS.md` § "Recently resolved" (short summaries
only remain there; this is the full text, byte-identical to what previously
lived inline).*


- **R17-CQ-01 / R17-CON-02 / R17-SEC-04 — Hardened generation table. CLOSED 2026-10-09 (R18-3).** The write-only hardened metadata table was removed after source review found no runtime reader.
  - **Status:** The 256 KiB derived footprint, layout reservation, byte accessors, initialization/bump writers, module/export wiring, and table-only tests are gone. `docs/DURABILITY.md` no longer presents the X7 `u8` wrap as a live accepted runtime residual; historical X7 plans/reports remain historical.
  - **Evidence:** hardened freelist regressions passed 6/6 in debug and release; hardened batch-drain tests passed 3/3, production batch-drain tests 4/4, and `no_stale_doc_references` passed 31/31. Production-internals Clippy/check, hardened-test Clippy, Rustfmt (edition 2021), and the hook-safety scanner passed.
  - **Scope limit:** 256 KiB is closed-form `SEGMENT / MIN_BLOCK` geometry, not measured RSS. No Ir, RSS, or production-default improvement is claimed; `production` composition did not change.
  - **Next trigger:** none; any future generation consumer needs a separate design and evidence before adding metadata back.

- **oxx R16 H2 (item 84) — magazine overflow-flush and `flush_all_tcache` resolved each slot's root through the segment table instead of the segment-base mask.** **CLOSED 2026-10-08, GO, commit `b707d196`** (`perf(runtime)`); harness, activation receipt and report in `87f486a2` (`bench`).
  - **Status:** CLOSED — shipped. Production `perf(runtime)` change: `dealloc_own_thread_with_base`'s overflow branch and `flush_all_tcache` take `os::segment_base_of_ptr` with a `debug_assert!` that the segment table agrees (the R12-02 issue-side pattern), which also removed the two release `.expect`s tracked as correctness item 174.
  - **Current-number-or-verdict:** deterministic callgrind Ir on `HeapCore` (`production bench-internals internals`), frozen snapshots with A = C0 identity: `dealloc_free_only_16b_n17` 65270/65416 (-146 Ir, one overflow event), `_n32` 66913/67205 (-292 Ir, two events; dose-response exact, residual 0 of 292), `dealloc_flush_all_tcache_16b` 53949/54209 (-260 Ir, paired saving required > 24), `_n16` control (no overflow) 0; every other control within T = max(10, 12) = 12 Ir. Path activation: n16 = 0, n17 = 1, n32 = 2 overflow events, flush-all separate. Counterfactual mutants (flush-mask, flush-noop, overflow) red. The integrator re-measured independently (forced rebuild) and reproduced -146 / -292 / -260 Ir. Not measured: wall-clock, RSS.
  - **Next trigger:** none.
  - **Evidence:** `docs/perf/R16_PERF84_FLUSH_ROOT_MASK_GATE.md` (+ `_summary.csv`, `_identity.json`, `docs/perf/_raw_r16_perf84_{A1,A2,B1,B2,C0}.log` and three mutant logs); `scripts/r16_perf84_iai.mjs`, `scripts/r16_perf84_gate_table.mjs`; `tests/r16_perf84_activation.rs`; `benches/perf_gate_iai.rs` (`dealloc_flush_all_tcache_16b_prefix` / `dealloc_flush_all_tcache_16b`).

- **xs R11 P4-3 — `ShardedRegion` shard binding keyed by thread, not region instance (ex-item 77).** **CLOSED 2026-10-01, commit `0ce2ecd1`** (`perf(opt-in)`): per-region binding table, `tests/r11_p4_3_sharded_per_region_binding.rs` (claimed shard and removal path; red on the old code).
  - **Status:** OPEN — confirmed architecture/locality limitation (contention and a skipped remote-removal path), not a memory-safety defect (the mutex/CAS protocol keeps it correct); `experimental`; fix task in progress, nothing landed.
  - **Current-number-or-verdict:** one `MY_SHARD` TLS cell serves all `ShardedRegion<T>` values (`src/concurrent/sharded/sharded_region.rs:173`); `:310-320` trusts an in-range cached shard id without checking the region, and `:475-480` uses it to pick the owner-removal path. With two two-shard regions, thread A inserting into B reuses id 0 though B's shard 1 is free (two writers share B/0's mutex), and A's removal of a B/0 handle takes the owner path although B/0's token belongs to thread B. The module header's one-region-per-thread-pool assumption documents this but does not enforce it.
  - **Next trigger:** the fix task: region-keyed TLS binding with bounded per-thread storage, or an explicit binding token / method-level documentation if the single-region topology is kept. Gate: instrument path selection (A claims B's free shard 1; A's removal of a B/0 handle goes remote), not wall-clock; `get`/`remove` correctness alone stays green in both versions.
  - **Evidence:** `docs/reviews/2026-09-30-232702-src-review-xs-sol-round-11.md` P4-3.

- **xs R11 P4-2 — `LockFreeRegion` RCU writes clone the whole page table (ex-item 76).** **CLOSED 2026-10-01, commit `1230ee86`** (`perf(opt-in)`): persistent 16-ary page table, `tests/r11_p4_2_lock_free_write_clone_count.rs` (page-`Arc` clones per write <=16; red on the old code); read-path cost not measured.
  - **Status:** OPEN — confirmed asymptotic cost, not a measured regression; type is `experimental`, legacy/read-mostly, outside the `production` allocator path; fix task in progress, nothing landed.
  - **Current-number-or-verdict:** `src/concurrent/lock_free/lock_free_region.rs:107-113` clones `pages: Vec<Arc<Vec<Slot<T>>>>`; successful insert (`:362-366`) and remove (`:408-440`) both clone it under the writer mutex, so each write is Theta(P+64) even when one page is touched (`PAGE`=64, `:37-41`). M writes cost Theta(M*P); growth from empty to N slots costs Theta(N^2/64) table-pointer clones. Same family as item 73 (a)/(f), now with a concrete asymptotic witness.
  - **Next trigger:** the fix task. Gate: count page-`Arc` clones for one successful insert and remove at P=16 vs P=256 (must become sublinear) with stale-handle and drop-once tests green; do not trade away the lock-free read path without a workload-specific A/B. Alternative: document write-heavy steering and keep the contract.
  - **Evidence:** `docs/reviews/2026-09-30-232702-src-review-xs-sol-round-11.md` P4-2; item 73.

- **xs R11 P4-1 — sorted route arrays make a one-shard wave quadratic (ex-item 75).** **CLOSED 2026-10-01, commit `17ba38ae`** (`perf(runtime)`): chunked sorted blocks (64 cells) under a block index in `src/registry/segment_route/directory.rs`; witness `tests/r11_p4_1_route_shard_moves.rs` (moved cells, not time; red on the old code), model test vs `BTreeMap`, Miri on the model/witness/route tests; lookup A/B directional only.
  - **Status:** OPEN — confirmed asymptotic cost (source-level), not a measured regression; fix task in progress, nothing landed.
  - **Current-number-or-verdict:** `src/registry/segment_route/directory.rs:298-316` shifts every later pointer on insert/remove; registration (`:427-457`) and removal (`:496-506`) run under one shard mutex. With n Large routes hashed to one shard and keys registered in descending order (or removed in ascending order) the wave moves n*(n-1)/2 pointer cells under the lock, delaying unrelated foreign frees on that shard. Lookup stays O(log n) (`:266-285`). Worst-case arrangement; the real address distribution is OS-chosen and unmeasured. Scope: `alloc-global` / `internals` route API.
  - **Next trigger:** the fix task. Gate: count moved pointer cells (not elapsed time) on reverse-key registration of real page-aligned Large roots sharing a shard — must become subquadratic — plus the existing lookup / duplicate-registration / pin-after-unlink / final-free contract cases. A tree/hash/chunked-block index must be A/B'd against the sorted array on a lookup-heavy workload in the same regime before replacing it.
  - **Evidence:** `docs/reviews/2026-09-30-232702-src-review-xs-sol-round-11.md` P4-1.

- **R9-9 §5 — warm-batch-on-`SeferAlloc`-heap arm (this index's own item 10,
  above).** **DONE (task R10-7, 2026-07-21, commit `9611a56`).** R10-7 built
  the fourth arm R9-9 flagged as missing (`batch_core_warm`/
  `scalar_core_warm`) AND the realistic tcache-aware design (`batch_tcache`,
  draining the warm magazine + batch-refilling the remainder — the design a
  real `SeferAlloc`-based public API would actually ship) and measured both
  against the real warm `SeferAlloc` scalar path. Result: R9-9's
  "no-daylight-even-warmed" inference (§3.2 of that report) is **empirically
  refuted** — warm-batch beats warm-scalar by 1.3×-3.3× (the `AllocCore`
  ceiling arm) and the realistic `batch_tcache` design beats it by
  1.1×-1.6× at every measured (size, N) including N=8. Evidence:
  `R10_7_BATCH_WARM_ARM.md` (full report, §1-§3). **Caught late**
  (2026-07-27, task #376/R23-7): this closure sat unrecorded in this index
  for 12 rounds because R10-7's own commit did not update `OPEN_ITEMS.md`.

- **R22-readonly-review §4.6 — batch API: is there a real downstream
  consumer, and does the measured win translate to a real workload?**
  **DONE — decision recorded, not measured further (task #376/R23-7,
  2026-07-27).** Investigated whether a cheaper/more-realistic benchmark
  than what already exists (R8-7/R9-9/R10-7's batch-size sweep + real
  `SeferAlloc`-scalar comparison arms) could be built; concluded no —
  R10-7's `batch_tcache` arm already IS the realistic-consumer-shaped
  measurement the review asked for (goes through the warm magazine,
  compared against the real scalar entry point, swept across realistic
  batch sizes). Confirmed by grep: `alloc_batch`/`dealloc_batch`
  (`src/global/sefer_alloc.rs`) have exactly one call chain in `src/`
  (`SeferAlloc` → `HeapCore`, both under the `batch-api` feature, which is
  `["experimental", "alloc-core"]` and NOT part of `production`) — no
  in-tree production caller exists, confirming the review's premise
  exactly. Wrote a decision record (not a new benchmark) with an explicit
  falsifiability clause (three concrete triggers: a real internal consumer
  emerges; a downstream project adopts/requests batch-shaped allocation;
  `dealloc_batch` gets batch-optimized closing the R10-7 §2.4 gap). Evidence:
  `docs/perf/R23_7_BATCH_API_CONSUMER_STATUS.md` (full report).

- **R18-7 §3b — add a `mimalloc` comparison arm to `perf-gate.yml` /
  `perf_gate_iai.rs`.** Implemented by **R22-15 (task #366)**, 2026-07-26
  (commit `ff48029`): 7 new mimalloc `#[library_benchmark]` fns added to
  `benches/perf_gate_iai.rs`, each mirroring an existing SeferAlloc bench
  byte-for-byte; `scripts/iai.mjs` taught an arm-aware bootstrap constant so
  the two allocators' different one-time init costs are never conflated.
  Measured, deterministic result (byte-identical `Ir` across 3 independent
  runs): SeferAlloc retires **1.3x-2.4x more instructions per op than
  mimalloc** on every matched workload (1.326x on hot churn, up to 2.430x on
  cold-carve/recycle) — a real, honestly-reported, unfavorable gap, settling
  the 10-round wall-clock argument this item names. (This entry itself was
  left un-closed when R22-15 landed — its own commit did not touch
  `OPEN_ITEMS.md` — and was only moved here by R22-17/task #368 while adding
  a sibling item; a stale-open item sitting one round past its actual
  resolution, caught in passing rather than by a dedicated check.) Evidence:
  `R22_15_MIMALLOC_IR_ARM_GATE.md` (full report).
  **2026-07-27 update:** an independent read-only review
  (`docs/reviews/2026-07-26-r22-readonly-review.md` P1) found this ratio's
  bootstrap-subtraction is asymmetric across the two allocators
  (`large_alloc_free_cycle` = 3308 Ir is ~41% of Sefer's raw churn Ir;
  `mimalloc_bootstrap_proxy` = 13050 Ir is ~78% of mimalloc's raw churn
  Ir), making the 1.326x-2.430x figures two small remainders after two
  differently-sized subtractions — a real statistical fragility
  `scripts/iai.mjs`'s own comment already flags as an approximation
  designed for within-allocator regression tracking, not cross-allocator
  ratios. The DIRECTION of the gap (SeferAlloc costs more `Ir` than
  mimalloc) is not in doubt, but the exact multiplier is provisional.
  Queued for correction: task #371 (R23-2) will add a warm `N`-vs-`2N`
  matched-workload gate that cancels the bootstrap constant
  algebraically instead of subtracting an external proxy, and publish
  both figures side by side.
  **2026-07-27 update — DONE (task #371, R23-2):** added six `_2n`/`_4n`
  sibling bench arms (`small_churn_16b_2n`, `mimalloc_small_churn_16b_2n`,
  `cold_alloc_free_256x16b_2n`/`_4n`, and their mimalloc mirrors) and
  computed `c = (Ir(2N) - Ir(N)) / N` for both allocators, cancelling the
  bootstrap constant algebraically with no proxy bench needed. Measured
  `npm run iai` (5 independent runs across two build stages,
  byte-identical `Ir` throughout). **Correcting the "direction is not in
  doubt" claim directly above: it WAS in doubt, and on the hot-churn
  workload the direction flips.** Hot-churn ratio: 1.326 -> **0.896**
  (SeferAlloc's genuine marginal cost, 69.0 Ir/op, is LOWER than
  mimalloc's, 77.0 Ir/op — SeferAlloc is marginally CHEAPER on this
  workload once the asymmetric proxy is removed, not 1.3x costlier).
  Cold-carve ratio: 2.430 -> **~2.0-2.08** (a 3-point N/2N/4N linearity
  check found both allocators' marginal cost drifts down slightly,
  3.7%-7.4%, as batch size grows — not the segment-crossing failure mode
  the correctness caveat worried about, but a genuine small non-linearity
  reported honestly; the ratio stays near 2.0 regardless of which adjacent
  point-pair is used — direction unchanged here, magnitude reduced ~18%
  from 2.430). Isolation-mechanism investigation confirmed each
  `#[library_benchmark]` fn runs in its own fresh process under Callgrind
  (already documented three times in `benches/perf_gate_iai.rs`'s own
  comments), so no separate "warm-up" pre-loop was needed — the existing
  single-timed-loop pattern already bakes in the full bootstrap cost per
  bench by construction. The four remaining R22-15 pairs (`churn_256b`,
  both `recycle_alloc_free_256x*b` pairs) were NOT re-measured with N/2N
  arms in this task (scoped to the two required pairs plus a linearity
  extension) and remain unverified under this corrected method. Evidence:
  `R23_2_WARM_N_2N_MIMALLOC_GATE.md` (full report) +
  `R23_2_WARM_N_2N_MIMALLOC_GATE_summary.csv` +
  `docs/perf/_raw_r23_2_warm_n_2n_gate.log` /
  `_raw_r23_2_warm_n_2n_gate_rerun1.log`. Original 1.326x-2.430x figures and
  their history preserved verbatim in `R22_15_MIMALLOC_IR_ARM_GATE.md` per
  this file's own "do not delete, only correct the interpretation"
  convention (see that report's §9).
- **Product fate of `medium-classes` — should it ship, in any form?**
  Resolved by **R22-18 (task #369)**, 2026-07-26: **decision recorded, not
  merely deferred again.** After 4 independent NULL/NO-GO attempts across 3
  rounds to clear the realloc axis (R18-2's ~1,180×/~380× re-run, R20-2's
  NULL on reserved-capacity headroom, R21-2's 0%/0% OPT-H hit rate, R22-6's
  closed-form LCM proof that the medium ladder cannot support OPT-H
  structurally, and R22-16's design-level NO-GO on OS-level remap), this
  record recommends **(b) — a named opt-in workload profile**, not (a) ship
  in `production` (rejected — the realloc regression is real, large, and
  unanimous across every measurement) and not (c) reject-and-remove
  (rejected — the alloc/free win, ~31×/~211×, is real, thrice-reproduced,
  and never contradicted; removal would delete a genuine win to solve a
  problem a documentation commitment solves just as durably). Full evidence
  re-verification, the three-option tradeoff analysis, a stub for the
  workload-profile doc, and an explicit "what would count as new evidence to
  reopen this" falsifiability clause are in
  `docs/perf/R22_18_MEDIUM_CLASSES_FATE_DECISION.md`. This closes the
  recurring re-measurement cost the R22 plan synthesis
  (`docs/reviews/2026-07-26-r22-plan.md` §2.3 item 4) flagged — a future
  round should cite this record rather than re-measuring, absent one of the
  three narrowly-defined reopen triggers §5 of that document names.
- **R10-2 §5 #1 — in-place medium-class grow within a segment (OPT-H).**
  Closed by **R22-6 (task #357)**, 2026-07-26, with a closed-form arithmetic
  proof, not a further measurement. R21-2 (task #351) had already found a 0%
  Stage-1 hit rate on both available harnesses and left the entry open with
  the framing that "a genuinely un-promoted, walks-the-Small-ladder harness
  is the one remaining unexplored variant" — that framing is retracted here:
  OPT-H's own two preconditions make even a friendlier, purpose-built harness
  structurally incapable of a useful hit rate on the medium ladder, so no
  third harness would change the conclusion.

  **The arithmetic.** OPT-H's preconditions
  (`docs/perf/R20_3_INPLACE_MEDIUM_GROW_DESIGN.md` §2.1) require, for a grow
  from `old_class` to `new_class` at offset `off`: precondition 3
  (tail-adjacency — `off` is a carve position, hence a multiple of
  `block_size(old_class)`) AND precondition 4 (new-class alignment — `off`
  must ALSO be a multiple of `block_size(new_class)`). Together these force
  `off` to be a multiple of `lcm(block_size(old_class), block_size(new_class))`.
  The six medium classes are 256 / 320 / 384 / 512 / 768 / 1024 KiB
  (`src/alloc_core/size_classes.rs:106-111`, the `EXTRAS` array under
  `medium-classes`). Working in units of 64 KiB (256K=4u, 320K=5u, 384K=6u,
  512K=8u, 768K=12u, 1024K=16u; segment = 4 MiB = 64u) so all ratios stay
  integers, the per-transition `lcm` and the count of legal carve offsets
  within one 4 MiB segment satisfying precondition 5
  (`off + block_size(new_class) <= SEGMENT`) are:

  | transition | lcm (64 KiB units → MiB) | legal offsets in one 4 MiB segment |
  |---|---|---|
  | 256K→320K | lcm(4,5)=20u = 1.25 MiB | 2 (at 1.25, 2.5 MiB) |
  | 320K→384K | lcm(5,6)=30u = 1.875 MiB | 1 (at 1.875 MiB) |
  | 384K→512K | lcm(6,8)=24u = 1.5 MiB | 2 (at 1.5, 3.0 MiB) |
  | 512K→768K | lcm(8,12)=24u = 1.5 MiB | 2 (at 1.5, 3.0 MiB) |
  | 768K→1M | lcm(12,16)=48u = 3.0 MiB | 1 (at 3.0 MiB) |

  (`off = 0` is excluded from every row: that offset lies inside the
  segment's own metadata region — header/page map/bin table — never a legal
  carve position for a payload block, so it is not a candidate tail-adjacent
  offset regardless of the lcm arithmetic; the 4 MiB upper bound in
  precondition 5 is exact, but the lower bound of "legal offsets" starts at
  one `lcm` step in, not at the segment's raw start.)

  i.e. only a small, fixed handful of carve-order positions per segment ever
  clear precondition 4 for a single hop, no matter how the harness is built —
  this bounds the BEST CASE (a single hot buffer, tail-adjacent on every
  grow, per §5.3 of the design doc), not just the adversarial N=16 case R21-2
  measured. Chaining is worse: `lcm` across all six classes =
  `lcm(4,5,6,8,12,16)` = 240 units = 15 MiB, far exceeding the 4 MiB segment,
  so no offset supports a full six-stage walk. Even three consecutive stages
  (256→320→384) fail: `lcm(4,5,6)` = 60 units = 3.75 MiB is the only
  candidate offset within a 4 MiB segment, but the resulting 384 KiB grow
  then needs `off + 384 KiB = 3.75 MiB + 0.375 MiB = 4.125 MiB > SEGMENT
  (4 MiB)` — precondition 5 fails for that chained case. **The medium ladder
  allows at most one cross-class hop per segment lifetime under OPT-H's real
  preconditions, and only from a small fixed set of carve positions** — this
  is what the size-class table's own factorization mathematically predicts,
  independent of which harness is used to observe it. R21-2's 0% measurement
  is consistent with (not merely "not yet contradicted by") this bound.

  This closes item 1 as NO-GO on geometric grounds for the medium ladder
  specifically. It does NOT foreclose OPT-H as a mechanism (§2's soundness
  argument is untouched) nor the sub-16 KiB geometric ladder, which has much
  friendlier ratios — see the new [L]-tier item 12 above for that narrower,
  optional, low-priority probe. Evidence: `R20_3_INPLACE_MEDIUM_GROW_DESIGN.md`
  §2.1 (preconditions); `src/alloc_core/size_classes.rs:106-111` (`EXTRAS`);
  the LCM table above (re-derived independently for this closure, not copied
  from R20-3, which only worked one transition as an example); R21-2's
  `R21_2_OPT_H_STAGE1_HIT_RATE.md` (the empirical 0% that this arithmetic now
  explains rather than merely reports).
- **R18-9 §9 — execute the §3 coordinated Large-policy matrix, cell C4.**
  Resolved by **R20-2 (task #347)**, 2026-07-26: **NULL verdict.** Measured
  `production,medium-classes,exact-span-large,large-reserved-capacity` (C4)
  against the R10-2 realloc-heavy harness (W1), plus a direct, load-matched
  paired A/B/B/A comparison against C1 (`production,medium-classes` alone) —
  the decisive test showed no statistically resolvable difference
  (t=1.209 ≪ crit 2.101, sign test dead-even 10/20). Reserved-capacity
  headroom does NOT reduce the structural medium→Large promotion `memcpy`
  cost; this confirms R18-2 §10.7's mechanism-level prediction (the copy
  happens at promotion time, before the fresh Large segment's
  `reserved_capacity` is established, so headroom can only help a later grow,
  never the copy that created the promotion). A genuine but orthogonal
  finding: `exact-span-large` still roughly halves resident commit for this
  workload (~50.5 MiB → ~23.9 MiB) with an identical cache-hit-rate proxy —
  a memory win, not a realloc-speed win, and it does not move R10-2's kill
  gate. (Resolved: this entry originally said "the one remaining lever for
  R10-2's gate is unchanged: item 1 above (in-place medium-class grow), still
  not designed" — stale on two counts by the time R22-6 touched this file:
  (a) content-stale, since R20-3 designed that lever as OPT-H two commits
  after this entry was written, and R21-2 subsequently measured it; (b)
  reference-stale, since R22-6's own renumbering of the `[A]` tier (task
  #357, 2026-07-26) shifted what "item 1" refers to, so leaving the original
  wording untouched would have made it silently point at the WRONG item
  (the mimalloc arm) instead of OPT-H. Fixed in place — per this project's
  established convention of appending a resolution note to historical
  point-in-time prose rather than rewriting it, R20-1/task #346's precedent
  — rather than left for a separate pass. See the "R10-2 §5 #1" closure
  entry earlier in this same "Recently resolved" trail for OPT-H's own
  closure detail.) Recorded in
  `R20_2_C4_RESERVED_CAPACITY_HEADROOM_GATE.md` (full report) + companion
  `R20_2_C4_RESERVED_CAPACITY_HEADROOM_GATE_summary.csv`.
- **R18-7 §6 (docs fix) — correct the stale "pending the Linux Ir gate"
  wording.** Resolved by **R20-1 (task #346)**, 2026-07-26: added a short
  "(Resolved: ...)" note right after each stale "pending"-framed sentence in
  `CHANGELOG.md:4457`/`:4476` and `docs/ALLOC_BENCH.md:625`/`:688` (the header
  at `:688` covers the two bullet mentions at `:704`/`:708` in the same
  section) — original prose kept intact as the honest point-in-time record,
  per both files' historical/point-in-time nature. This entry's original
  citation (`CHANGELOG.md:4311`) was itself stale/wrong (that line is an
  unrelated M2-guard sentence); the line numbers above are re-verified against
  the file as it stands after this same fix.
- **R14-4 §6 item 2 — "re-run `scripts/r10_2_medium_gate.mjs` once R14-5 lands."**
  Resolved by **R18-2 (task #331)**, 2026-07-26: re-ran on `main` @ `912740f` for
  three feature compositions; `large-cache-extended` helps the realloc phase
  (~3.5×) but does NOT clear the 20% kill-gate (still ~380× slower). Root cause
  confirmed as structural promotion-copy cost, not the leak R17-4 fixed. Recorded
  in `R14_4_MEDIUM_REALLOC_PROMOTION_GATE.md` §6 item 2 + §7.1 + §10; companion
  summary `R18_2_MEDIUM_REALLOC_GATE_RERUN_summary.csv`.
- **R14-4 §6 item 1 — pad-target probe commit-cost discrepancy.** Resolved by
  **R17-4 (task #321, commit `1b761f4`)**: a fastbin magazine dealloc-dispatch
  bug keyed on `class_for(layout.size())` instead of segment `kind`; fixed in
  `src/registry/heap_core_free.rs`, pinned by
  `tests/r17_4_inplace_grown_large_dealloc_routes_by_kind.rs`.
- **PERF_PLAN_beat_mimalloc_small_medium — "can we beat mimalloc at cold 16 B?"**
  Resolved by **R18-7 (task #335)**: the plan's named eurekas are exhausted
  (every tautology already removed); the residual 16 B gap is either honest
  per-block page-map/fault work or unverifiable without the cross-allocator `Ir`
  number (→ open item #2 above). Recorded in
  `R18_7_MIMALLOC_GAP_STATUS.md` §1/§5.
- **R10-6 — NUMA node-aware bit selection for the segment directory.**
  Resolved by **R11-6 (task #234)**: added the node-indexed
  `class_nonempty_by_node` bitmap and wired the per-bucket scan so the
  directory-driven lookup is active under `numa-aware` too (local-first, then
  shared unknown bucket, then foreign real-node buckets ascending) — not
  "disabled, linear scan only" as R10-6 originally found. See
  `src/alloc_core/alloc_core_small.rs:554-571`'s own "R11-6 UPDATE" comment.
  **2026-07-28 note (R25-9, task #403):** the R24 readonly review
  (`docs/reviews/2026-07-28-r24-readonly-review.md`, "Conditional — NUMA
  directory") independently recommended "a node-indexed directory" as a
  still-open ~140× high-segment-count `numa-aware` cliff, citing R10-6's
  own pre-fix measurement. Re-verified against current source before acting
  on it: this is **already resolved by R11-6** (14 rounds earlier) — the
  cliff the review describes (O(S) linear scan under `numa-aware`) is
  exactly what `class_nonempty_by_node`'s node-indexed bitmap replaced. No
  work item opened; the review's recommendation was based on the
  pre-R11-6 report without checking whether it had since landed. Task
  #403 closed with this note as its resolution — no design work needed,
  no new trigger to track.
- **R29 post-round readonly review — perf-report methodology findings
  (`docs/perf/OPEN_ITEMS.md`'s former item 28).** Resolved by **R30-4 (task
  #453)**, 2026-07-30: all 8 sub-findings (a)-(h) independently re-verified
  against cited raw logs/source. Source reviews:
  `docs/reviews/2026-07-29-r29-readonly-review.md` and
  `docs/reviews/2026-07-30-r29-followup-readonly-review.md` §2.2-§2.6 (the
  followup review independently corroborated several of the same findings).
  5 of 8 CONFIRMED (dated correction sections appended to the affected
  reports, append-only, originals preserved), 2 of 8 PARTIAL (corrections
  appended with a narrower/corrected framing than either the original
  report or the review's paraphrase), 1 of 8 REFUTED (recorded here, not
  corrected in the report it concerns — the original report's number
  stands as originally published).
  **(a) REFUTED** — R29-16's "21.4× Ir" (3,067 vs 65,624 Ir) is NOT a
  "Valgrind artifact." `Node::zero` (`src/alloc_core/node.rs:135-144`) is a
  plain `write_bytes` memset; Callgrind's VEX-IR translation unrolls
  REP-prefixed string instructions and charges `Ir` once per loop
  iteration, so ~1 Ir/byte on a 64 KiB memset is EXPECTED Callgrind
  behavior, corroborated by R29-16's own L1/L2/RAM cache-line-touching
  signature (recycled arm: 1,157 L2 hits / 2,135 RAM hits vs. virgin arm's
  111/1,097). No correction needed to the 21.4× figure; a methodological
  Ir-vs-wall-clock caveat was appended to
  `R29_16_VIRGIN_ZERO_SKIP_CALLOC_GATE.md` §9 regardless.
  **(b) CONFIRMED (narrower framing)** — R29-3 §5's "net loss" headline
  overstates against the report's OWN A′−B numbers: both saved runs show a
  same-direction positive saving (5.1%, 1.7%), dismissed as "noise" without
  any stated variance/stddev in the document. Corrected framing:
  workload-sensitive / not currently a priority (not "mathematically
  negative for all shapes," and not "a clear win" either) — a
  touch-density sweep is the precondition for reopening.
  **(c) CONFIRMED** — `examples/r29_3_decomposition_gate.rs` computes
  `total.elapsed() / N` (arithmetic mean) at lines 100/113/150-151/179 and
  the report/example both label it "median of 200." Pure relabeling fix;
  underlying numbers unchanged; example source NOT touched.
  **(d) CONFIRMED** — Measurement B/A′ (`examples/r29_3_decomposition_gate.rs`
  lines 126-127/135-136/145-146/166-167/174-175) touch ALL ~1,006 payload
  pages every cycle — full touch density. §6's unconditional "(4+5)
  dominates" verdict is now scoped explicitly to full-touch density; at
  sparse touch density the fixed `MADV_DONTNEED` cost could dominate
  differently and reverse the ordering — unmeasured, named as the
  reopening precondition.
  **(e) CONFIRMED** — R29-13's cited sha256
  (`d40e8280b433892e17605b9b96c28baaebf852a8f3d70057ba64cd47ac0ec98`) is 63
  characters, not the required 64 (verified by direct count). A
  reconstruction attempt from the report's own base SHA (`34f3702`) forward
  to the landing commit (`894e9e3`) produced a DIFFERENT hash
  (`1c4ea5e1...`), confirming the original was computed over an
  uncommitted working-tree state that is not reconstructable from git
  history. Filed as an honest, permanent irreproducibility gap — NOT fixed
  with a fabricated replacement hash. First real-world application of the
  R29-6 immutable-provenance rule; exposed that the rule's
  weakest-justified option (ad-hoc patch+file concatenation) was used for
  a tree state that was never preserved as a resolvable git object,
  independent of the transcription error.
  **(f) CONFIRMED** — R29-16 cites no base SHA / immutable source identity
  anywhere (grep for `Base revision|sha256|Measured on|commit SHA|main @`
  returns zero matches in the file). Per CLAUDE.md's explicit
  non-retroactive carve-out, NOT retroactively reconstructed — noted as a
  known, permanent provenance gap in that historical report; the operative
  successor (`R30_3_VIRGIN_ZERO_SKIP_NATIVE_GATE.md`, task #452) already
  carries proper provenance and supersedes R29-16 for the promotion
  decision regardless.
  **(g) PARTIAL** — two distinct issues in R29-13: (1) line 8's "32x the
  small pool's 16 MiB byte cap" is a plain arithmetic error (256/16 = 16,
  not 32) — corrected to 16×/8× (cap=4/cap=8 byte caps), exact. (2) line
  344's "30x the small pool's proven ~8 MiB/heap retention" compares an
  ABSOLUTE quantity (238 MiB) to R27-3's cap8-minus-cap4 DELTA (~8 MiB),
  not an absolute retention floor — confirmed apples-to-oranges. No single
  unambiguous corrected ratio exists (R27-3 and R29-13 measure retention at
  different lifecycle points and against different baselines); two
  like-for-like absolute comparisons computed directly from each report's
  own §0 tables give ~7.6× (vs. small-pool cap=8 absolute, 31.23 MiB) and
  ~10.3× (vs. cap=4 absolute, 23.23 MiB) — both well below the retracted
  30× but not offered as *the* replacement headline. The review's own
  candidate "~12×" was NOT independently reproducible from either report's
  cited numbers under any reading tried.
  **(h) PARTIAL** — both cited ratios in R29-5 are arithmetically exact
  (33/60,722 = 0.054%; 33/40 = 82.5%, confirmed by direct computation). Not
  an arithmetic error — a framing gap: R29-5's own §1 already discloses the
  40-object population and that 33/40 promoted, but §0's headline table
  never computes or states 82.5%, and the "RARE" framing doesn't caveat
  that a promotion-heavy consumer workload could see a very different
  rate. Corrected framing added to R29-5 §9: promotion is a small fraction
  of THIS MIXED workload overall, but common (82.5%) among objects
  deliberately grown into the promotable region — this does NOT support
  rejecting Linux `mremap` for a promotion-heavy consumer workload. Item
  6's "stays deferred" disposition is unchanged.
  Evidence: dated correction sections appended (append-only) to
  `R29_3_DECOMMIT_RESERVE_DECOMPOSITION_GATE.md` §9,
  `R29_13_LARGE_CACHE_RETENTION_GATE.md` §9,
  `R29_16_VIRGIN_ZERO_SKIP_CALLOC_GATE.md` §9,
  `R29_5_PROMOTION_FREQUENCY_GATE.md` §9.

- **R-V20-849 — Unix exact-reserve hit rate (aligned-vmem, WSL2 only) — `docs/perf/OPEN_ITEMS.md`'s own former item 46.** Resolved by `aligned-vmem` round 2 task #944 (finding P-1), 2026-08-14.

  > **Current state**
  > - **Status:** re-evaluation required (finding V-1 invalidated prior cost model).
  > - **Current number/verdict:** 30-run aggregate on WSL2 (Hyper-V-backed kernel) found 4 MiB alignment hit rate = 272/480 = **56.6667%**, not the ~0.1% the review predicted. Other regimes: 4 KiB = 480/480 (100%), 64 KiB = 165/480 (34.375%), 1 MiB = 224/480 (46.6667%). **However**, the prior conclusion that "the exact-mmap fast path is very likely still a net win" is based on an invalidated cost model: it assumed the fast path breaks even at a 50% hit rate (from `SPEEDUP_OPPORTUNITY_SURVEY_2026-07-31.md` F11), but task #842 removed the two munmap trim calls from the over-reserve path. With the trims gone, the fast path costs 1 syscall on a hit vs 3 on a miss (expected cost `3 - 2p` vs a flat 1 without the fast path), which exceeds 1 for EVERY hit rate p < 1 — the break-even is 100%, not 50%. At real hit rates (34.4%-56.7%), the fast path incurs 87%-131% MORE syscall traffic than not having it at all. What the fast path still buys is address-space economy on 32-bit targets (exact-size mapping instead of `size + align`), not syscall savings.
  > - **Next trigger:** re-evaluate whether the fast path should be kept, disabled, or gated on a 32-bit target check. The pre-release review (task #920, finding V-1) flags this as requiring a fresh decision based on the corrected arithmetic; the old "very likely still a net win" conclusion no longer holds.
  > - **Evidence:** `docs/perf/R_V20_849_UNIX_EXACT_RESERVE_HIT_RATE.md` (full report), `docs/perf/_raw_r_v20_849_unix_exact_reserve_hit_rate.log` (30-run raw output), `docs/perf/R_V20_849_UNIX_EXACT_RESERVE_HIT_RATE_summary.csv`, `crates/aligned-vmem/src/lib.rs`:176-194 (updated fast-path rationale comment with corrected syscall-cost arithmetic).
  > - **Cross-reference (origin):** task #849 (commit `35d51e6`), `docs/reviews/2026-08-12-aligned-vmem-post-campaign-closing-review.md` finding W15, task #920 (this update, finding V-1).
  >
  > **Mechanism to include in a future remeasurement (round 6/task #883, review finding S12 — unmeasured, not a recommendation to implement, recorded so a future bare-metal remeasurement includes this mechanism):**
  > `docs/perf/ALIGNED_VMEM_VIRTUALALLOC2_VA_OPTIMIZATION_OPPORTUNITY.md` covers
  > Windows `VirtualAlloc2` and BSD `MAP_ALIGNED(n)` as fast-path mechanisms, but
  > neither covers Linux or macOS — the two platforms this item's own WSL2 numbers
  > above actually measure, where the 43-66% miss rate outside the page-size regime
  > (64 KiB = 34.375%, 1 MiB = 46.6667%, 4 MiB = 56.6667% hit) still costs 3 syscalls
  > (`mmap(size)` → `munmap` → `mmap(size + align)`) plus a permanent `align` bytes of
  > VA held for the reservation's lifetime on every miss. One mechanism not
  > considered anywhere in the existing design note: on a miss, before falling back
  > to over-reserve, retry `mmap(align_up(p, align), size, …)` with a
  > non-`MAP_FIXED` hint address. Both Linux and Darwin honour a hint address when
  > the range is free and silently ignore it otherwise, so the retry is sound by
  > construction (the existing alignment check already validates the result); cost
  > on a retry-hit is still 3 syscalls but the mapping is exact-size (no permanent
  > `align`-byte VA overhead), and cost on a retry-miss is one extra `mmap`/`munmap`
  > pair before the existing fallback. `UNIX_EXACT_RESERVE_ATTEMPTS`/
  > `UNIX_EXACT_RESERVE_HITS` and `examples/v20_849_unix_exact_reserve_hit_rate.rs`
  > already run the 30-independent-process methodology this item used; a third
  > counter for "hint retry hit" would produce a real number from the same harness.
  > **Plumbing gap (round 7/task #894, review finding T10 — not implemented,
  > recorded so a future implementer does not re-derive it on contact):** the
  > hint address `p` this mechanism wants to retry from is currently discarded
  > before the caller can see it — `try_reserve_aligned_exact`
  > (`crates/aligned-vmem/src/lib.rs`), on an alignment miss, munmaps the region and
  > returns `Err(VmemError::invalid_argument())` with no address, so its
  > caller `unix_reserve` has nothing to hint from; implementing S12 first
  > requires widening `try_reserve_aligned_exact`'s error channel (or return
  > type) to carry the missed address. The current munmap-before-return
  > ordering is fine/intentional (any future hint would necessarily target an
  > already-freed range) — worth stating explicitly so a future implementer
  > does not instead try to read the address before the munmap.
  > Full history: task #857 (this entry); S12 mechanism added task #883; T10
  > plumbing note added task #894.

  **Closed (`aligned-vmem` round 2, task #944/P-1, 2026-08-14):** the item's own "next trigger" above — kept, disabled, or gated on a 32-bit target check — is exactly what shipped. `try_reserve_aligned_exact` is now `#[cfg(target_pointer_width = "32")]`-only; `unix_reserve` always over-reserves on 64-bit. Justified by the same deterministic syscall-counting math this item's own "Current number/verdict" already established (expected cost `3 - 2p` exceeds the flat 1-syscall over-reserve cost for every hit rate `p < 1`), not a fresh empirical measurement — removing an always-pessimizing path cannot make things worse on 64-bit; the fast path is kept on 32-bit, where VA economy (this item's own stated remaining benefit) still matters. The S12 hint-retry mechanism directly above remains OPEN and UNIMPLEMENTED — it targets the miss cost of a fast path that still exists on 32-bit and would still apply there; on 64-bit the fast path this mechanism would improve no longer exists at all. Independently re-flagged (without knowledge of this item, per that review's isolation rules) as finding P-2 in `docs/reviews/2026-08-14-aligned-vmem-pre-release-review-round2.md` — see `CHANGELOG.md`'s round-2 entry for P-2's current disposition (still deferred, needs its own fresh measurement). See `CHANGELOG.md`'s `aligned-vmem` round 2 entry for the full task #944 verification.

- **Task #1088/L11 precedent — inverted R30-12 prefixes on `a828ebc` (bare `fix:`) vs `b98edb0` (`fix(perf)`) — `docs/perf/OPEN_ITEMS.md`'s own former item 57.** Recorded 2026-08-18 by task #1088 (finding L11); closed the same day by the OH3 wave's readonly review (finding L5) under CLAUDE.md's R34-24 current-state rule — see the closure note at the end of this entry.

    - **Status:** CLOSED (record-only remediation — no code change possible or needed; the recorded precedent below IS the remediation). History is explicitly non-retroactive (CLAUDE.md R30-12: "no historical commit message is retagged... it governs new commits going forward only"); neither commit is amended.
    - **Current number-or-verdict:** `a828ebc` ("fix: task #1077 — OPT-G reserved-capacity grow rounded to compile-time PAGE") changed OPT-IN SHIPPING code — `try_grow_large_reserved_capacity`, `#[cfg(feature = "large-reserved-capacity")]` in `src/alloc_core/alloc_core.rs`, a feature NOT in `production`'s composition — with an OBSERVABLE behaviour change on 16/64 KiB-page hosts (the in-place grow was a permanent silent no-op there before; it works after). Under R30-12 that is `perf(opt-in)` (opt-in code, observable change), or at minimum `fix(perf)` (opt-in code, invariant restore). It carries a bare `fix:`. Meanwhile `b98edb0` ("fix(perf): task #1081 — decomp hooks route through the runtime-page-safe boundary") — whose only change outside `bench-internals`-gated hooks is a single `debug_assert!` — carries the STRONGER `fix(perf)` prefix. The prefix ordering is inverted relative to the strength of the claims.
    - **Next trigger:** none mechanical — this is a judgement precedent, not a lint gap. Before writing any perf-family commit subject, check the diff's cfg context against the R30-12 table: which feature gate encloses the changed lines, is that feature in `production`, and is the change observable (→ `perf(opt-in)`) or invariant-restoring with no observable change (→ `fix(perf)`).
    - **Evidence:** `git show a828ebc` / `git show b98edb0` (subjects + diffs as described above); `scripts/verify-commit-prefixes.mjs` passes BOTH by design — `fix:` classifies as `'other'` (out of the lint's scope entirely) and `fix(perf):` passes direction-1 because the diff touches `src/`.

    **Why the lint cannot catch this class (considered and rejected, not omitted):** flagging `a828ebc`'s mislabel mechanically would require (1) cfg-context analysis of each `src/` hunk — which `#[cfg(feature = ...)]` block encloses the change, not derivable from the `git show --name-only` output the lint parses; (2) a Cargo.toml feature-graph lookup at that revision, to learn `large-reserved-capacity` is not in `production`; and (3) the human judgement call between `perf(opt-in)` (observable change) and `fix(perf)` (invariant restore, no observable change) — the exact distinction R30-12 leaves to judgement. The cheap heuristic ("bare `fix:`/`feat:` on any commit touching `src/` → WARN") fires on every ordinary memory-safety/correctness fix in `src/`, which the taxonomy legitimately allows as plain `fix` — a wall of false positives that would train readers to ignore the lint. This card is the instrument instead: the round-start read of this index surfaces the precedent exactly when a future round writes its next perf-family subject line.

    **Closure note (OH3 wave, finding L5, 2026-08-18):** the entry above was filed as item 57 in the `[L]` tier with `Status: RECORDED` and `Next trigger: none mechanical` — i.e. closed in substance from the moment it was filed, since by its own text nothing further would ever happen to it. That is the exact structural defect CLAUDE.md's R34-24 rule names: a card that reads as active while being closed, re-presented as an open `[L]` item at every future round-start read. Remediation is the R34-24 move itself: Status updated to CLOSED, the full narrative relocated here, and the main index keeping only the one-line pointer in its "Recently resolved" section. The instrument sentence above still holds in its new home — the round-start read is end-to-end (this index's own header rule 1), so the pointer line still surfaces the precedent when a future round writes its next perf-family subject; the full reasoning is one hop away, here.

- **Item 56 — an unexplained ~10-13% Ir regression, unattributed and unmonitored (nightly gate red 13 nights, then switched off) — `docs/perf/OPEN_ITEMS.md`'s own former item 56.** Filed 2026-08-18 (task #1090); resolved 2026-09-01 by task #1091 — attributed by dual bisect + counterfactual + 2N decomposition against committed raw logs. Verdict: outcome (b) accepted-cost for the bulk + (c) measurement-artifact for the per-op residual; NO production regression to fix. Full report: `docs/perf/R56_ITEM56_IR_REGRESSION_ATTRIBUTION.md`; asserted summary CSV `R56_ITEM56_IR_REGRESSION_ATTRIBUTION_summary.csv` via `scripts/item56_report_summary.mjs`.

  **Original card (2026-08-18, task #1090) — archived verbatim:**

    - **Status:** OPEN. The gate's automatic triggers were commented out in
      `.github/workflows/perf-gate.yml` by owner decision — no automatic perf
      runs on GitHub. `workflow_dispatch` remains the only trigger (a human
      must press "Run workflow"); it is kept because Actions rejects an `on:`
      block with no trigger at all. **The regression itself was NOT
      investigated and is NOT fixed** — only the alarm was silenced.
    - **Current-number-or-verdict:** run `32098094538` (2026-08-18) reported
      21 of 85 benches over the `Ir=10` limit, worst `large_alloc_free_cycle`
      +29.00%, with most churn arms clustered at +10…+13.8%. **Read these as
      a 13-day CUMULATIVE delta against a stale baseline, not a per-night
      regression** — see the self-lock below. Corroborating the frozen-base
      model: the count sat at exactly "60 without regressions; 25 regressed"
      on 08-08, 08-14, 08-16 and 08-17, moving only on 08-18.
    - **The self-lock (why it could never recover):** `IAI_CALLGRIND_REGRESSION`
      is set at workflow `env:` level, so it applies to the nightly
      `--save-baseline=main` run too — contradicting that step's own comment
      ("A main-branch / scheduled / dispatched run instead (re)RECORDS the
      baseline"). When the bench step exits non-zero, the next step
      `Save the main iai baseline` is SKIPPED (it has no `if: always()`;
      verified in run `32098094538`'s step list, where the sibling
      `Upload Callgrind artifacts` — which does have it — succeeded). So a
      failing run never records a new baseline, and the baseline is frozen at
      `42d8d223` (last green: run `30980354559`, 2026-08-05).
    - **Retracted hypothesis (do not re-derive):** an rustc bump was proposed
      as the cause, on the observation that mimalloc's C-compiled rows held or
      improved (`mimalloc_bootstrap_proxy` −3.55% `Ir`) while every Rust row
      rose. **Falsified by direct check** — `rustc 1.97.1 (8bab26f4f
      2026-07-14)` in BOTH the last green (`30980354559`) and the red
      (`32098094538`). The toolchain never moved; the regression is code, and
      the mimalloc observation now reads the opposite way (our code changed,
      the build environment did not).
    - **Local gate cannot substitute:** `npm run check`'s iai step asserts
      only that Ir was produced (`[iai] PASS — 85 bench(es) produced Ir`); the
      `Ir=10` threshold lives solely in the workflow `env:`. A 29% regression
      passes the local gate green. With the workflow off, **nothing anywhere
      now enforces an instruction-count threshold.**
    - **Next trigger:** any decision to attribute or fix the regression (task
      #1091 owns this); any move to re-enable a trigger (which must fix the
      self-lock first, or it reproduces the same red streak). Note the trap:
      fixing the self-lock by adding `if: always()` OVERWRITES the frozen
      baseline and destroys the only remaining reference point.
    - **CORRECTION — this is NOT GitHub-dependent and NOT deadline-bound.**
      An earlier draft of this card (and task #1090's notes) claimed
      attribution needs either the 30-day Callgrind artifacts or "a bisect on
      Linux+Valgrind, and this host is Windows". **That is false.**
      `scripts/iai.mjs` — the `npm run iai` judge already wired into
      `npm run check` — drives the whole `perf_gate_iai` bench through **WSL +
      Valgrind/Callgrind**, with its own Linux target dir (`/tmp/sefer-iai`)
      and the runner version pinned to `Cargo.toml`'s `^0.14`. Verified on
      this host: `valgrind-3.22.0`, cargo present in WSL, 16 cores. So both
      endpoints AND every bisect midpoint are measurable locally, offline,
      deterministically (Callgrind `Ir` is contention-independent), with no
      GitHub involvement at all — which also matches the owner's directive to
      stop loading GitHub with perf runs. The archived artifacts
      (`perf-gate-callgrind-30980354559`, expiring ~2026-09-04) are now only a
      convenience shortcut, not the critical path.
    - **Suspect range:** `42d8d223..42d42061`, 153 commits (the R34
      release-readiness remediation waves, which landed densely). Unread
      first-glance candidate by subject only, NOT a code-level conclusion:
      `3d57a26 fix(perf): close F1 — HeapCore stack-pressure budget didn't
      cover production medium-classes` — a stack-pressure budget sits on every
      alloc/dealloc path, which fits the near-uniform spread across churn arms.
    - **Evidence:** `.github/workflows/perf-gate.yml`'s own DISABLED header
      block; GitHub runs `30980354559` (green), `32098094538` (red);
      13 consecutive scheduled failures 2026-08-06 … 2026-08-18.

  **Closure findings (task #1091, 2026-09-01) — see the report for full detail; every number below is script-asserted against the committed raw logs:**

  - **Endpoints (WSL callgrind, `scripts/iai.mjs`, local rustc
    1.98.0-nightly bd08c9e71 2026-06-25; CI's rustc 1.97.1 codegen denominator
    explains CI's slightly larger headline pcts, +29.00%/+13.8% vs local
    +24.91%/+12.22% on the same arms):** `large_alloc_free_cycle` 3,308 →
    4,132 (+824/3,308 = +24.91%); `small_churn_16b` 8,051 → 9,035
    (+984/8,051 = +12.22%); 25 of 79 compared arms > +10%; every `mimalloc_*`
    arm exactly 0.00% (the control); 6 red-only arms (`large_cache_*`/
    `alloc_zeroed_magazine_*`, added in-range). The green endpoint is
    byte-identical to the recorded R22-15 baseline section of
    `IAI_BASELINE.md` (16,629 / 13,050 / 3,308 / 74.1 Ir-op / 1.326).
  - **Bisect 1** (predicate: BAD iff either probe ≥ green+5%): first bad
    commit **`5df56d3`** ("fix(perf): PerClass gains #[repr(C)]", R32-5,
    task #496) — trace 8,055/3,312 (GOOD at `62e217f`) → 8,810/4,080 (BAD at
    `03a6c55`/`5df56d3`).
  - **Bisect 2** (residual, threshold band GOOD ≤ 8,900 / BAD ≥ 8,980): first
    bad commit **`5289c66`** ("perf(runtime): OWN_CACHE_SIZE 4->16 + Tier-1
    hit/miss counter", R32-10, task #501) — 8,810 (GOOD at `ce3f44d`) → 9,037
    (BAD at `c9a3570`/`a3e3e18`/`5289c66`).
  - **Decomposition.** At `5df56d3`: churn +759 fixed per process (13,226 −
    8,810 = 4,416 = green's 12,467 − 8,051 2n-delta → zero per-op cost);
    759/49 = 15.49 Ir/PerClass; large +772. At `5289c66`: 2n-delta 4,608 =
    +192 over 64 extra pairs = +3.0 Ir/pair; fixed part +35..47
    (`own_cache [*mut u8; 16]` vs `[*mut u8; 4]` zero-init);
    `dealloc_contains_base_probe_only_16b` +239 vs
    `dealloc_hash_contains_only_probe_16b` (Tier-2 called DIRECTLY, bypassing
    `contains_base`) +47 fixed-only → the per-call cost sits INSIDE
    `contains_base` and is `5289c66`'s `#[cfg(feature = "bench-internals")]`
    `CONTAINS_BASE_TIER1_HITS`/`_MISSES` `AtomicU64::fetch_add` — and
    `scripts/iai.mjs` builds WITH `bench-internals`, so the gate's own
    instrument was compiled into the measured binary. Red endpoint ≡
    `5289c66` on all four regression-signal arms within ±11 Ir (2/11/2/8);
    honest scoping: green-present full-arm max dev +79 (`decomp_full_cycle_8x`,
    ~0.8%, jitter class, NOT fully attributed), red-only `large_cache_hit_`
    /`_prefill_only_4mib` +262/+232 attributed to the post-`5289c66`
    large-cache commits `eb2463a`/`e88390b` reshaping those paths.
  - **Counterfactuals.** A (tcache.rs reverted at `5df56d3`): 8,055 / 3,312 /
    4,343 — every arm within +4..5 Ir of green, 0 arms > +10%. A' (the four
    `5289c66` src files reverted): every arm byte-identical to the `5df56d3`
    level (max dev 1 Ir; `contains_base` probe 9,491 → 9,492).
  - **Mechanisms.** repr(C): standalone probe (`/tmp/probe_reprc/`) shows the
    `[PerClass;49]` array construction is memcpy-lowered differently under the
    two layouts (415,075 vs 560,560 Ir; delta in `__memcpy_avx_unaligned_erms`)
    — mechanism CLASS only (probe amplifies to ~2,969 Ir/element vs the real
    ~15.5 because its `black_box` forces a full copy per construction).
    Own-cache: asm A/B probe shows `OWN_CACHE_SIZE` 4 vs 16 emits an IDENTICAL
    7-instruction hit path (only `and $0x3` vs `and $0xf` differs) — the
    +3/call is purely the bench-internals counters (gate-only artifact).
    `5df56d3`'s own message SAW the +755 and attributed it to the
    `HeapCore::new()` init shift while quoting "0 Ir delta" from isolation
    arms; `5289c66` explicitly skipped the standing ±10 raw-Ir gate ("argued,
    not measured").
  - **Decision + follow-ups.** Accept the +759 (option for a future
    owner-approved micro-fix, NOT landed, untested: const-fold
    `[PerClass::new(); SMALL_CLASS_COUNT]` into a `const` item); owner decision
    on excluding `bench-internals` from the judge's feature set or gating the
    counters differently (report recommendation ii, tied to the separate
    threshold-restore/self-lock decision); process lessons recorded in report
    §9-iii. The nightly-trigger re-enable decision remains gated on fixing the
    workflow self-lock documented in the archived card above.

- **Item 63 — `tagged-index-stack` `pop_index` CAS-success ordering (`Acquire` → `Relaxed`) — `docs/perf/OPEN_ITEMS.md`'s former item 63.** Resolved 2026-09-06 by current run-25 source HEAD `5549e8db57b5ab6a8ba276c58dbfa6e23529413d`, tree `f7115e234e3a9093d0f8d0065a800a9ccf0a4f3d`, digest `8a3fc4f23c90da88215f63194dd4c810ceca0c3d49ba3ccfa6bcf67c51944889`, and artifact commit `1fff43a`; `c00087f`, `393f81e`, `b01580f`, and `133d842` are the ODB/implementation/intermediate trail.

  - **Status:** CLOSED — static codegen NULL; no production change.
  - **Current number-or-verdict:** the authoritative `pop_success_relaxed`
    variant is byte-identical to `base` for `load_next`, `store_next`,
    `push_index_impl`, and `pop_index_impl` on x86 and on AArch64 with both
    default and `+lse` features. The exact matrix is 20 x86 rows and 40
    AArch64 rows, using source HEAD
    `5549e8db57b5ab6a8ba276c58dbfa6e23529413d`, tree
    `f7115e234e3a9093d0f8d0065a800a9ccf0a4f3d`, and source-input digest
    `8a3fc4f23c90da88215f63194dd4c810ceca0c3d49ba3ccfa6bcf67c51944889`.
  - **Closure rationale:** the candidate is a genuine static NULL, not a
    timing result. The failure ordering remains `Acquire` and is load-bearing:
    a failed pop CAS observes a newer head before the retry reads that head's
    link. The memory-model proof is independent of whether the candidate and
    production lowerings coincide. Production retains success `Acquire` for
    proof clarity and no current codegen cost; the runner reopens the candidate
    if a future lowering diverges.
  - **Scope boundary:** this closure does not close item 62's link-ordering
    question or create a wall-clock verdict. Native ARM timing remains OPEN
    for `base`, `links_relaxed`, and the separate `store_elided` candidate.
  - **Evidence:** `docs/perf/TIS_LINK_ORDERING_WEAK_CAS_GATE.md`, the
    authoritative codegen CSVs/raw logs/assembly bundles, current source-input
    identity `5549e8db57b5ab6a8ba276c58dbfa6e23529413d` / tree
    `f7115e234e3a9093d0f8d0065a800a9ccf0a4f3d` / digest
    `8a3fc4f23c90da88215f63194dd4c810ceca0c3d49ba3ccfa6bcf67c51944889`, and
    artifact commit `1fff43a`; the earlier ODB/implementation
    commits remain in the historical trail above.

## 79 — PG-2/PG-3 off-body учёт свободных блоков (closure narrative, 2026-10-05)

79. **PG-2/PG-3 — off-body NextTable spike (Ph2 ADR): paused-witness зелёный, но iai вне пределов ADR — выбор геометрии off-body для Ph3c.**

   > **Current state**
   > - **Status:** OPEN — spike корректностно успешен, производительно забракован PG-3; наивная геометрия (1 МиБ NextTable на 4 МиБ сегмент) для Ph3c пересматривается. Спайк «not for merge», живёт в ветке `ph2-pg2` (коммит `8a028616`).
   > - **Current number/verdict:** paused-witness `miri_global_box_acceptance -- paused` зелёный на production/alloc-global в Miri SB+TB (4/4 клеток, COMPLETE); мутант (временный `Node::write_next` в `reclaim_sidecar_record`) красный ровно в `src/alloc_core/platform/node.rs:94`. MODEL-LIMIT (`tests/r11_pg2_model_limit.rs`): клетки (ii) reissue и (iii) Large красные в обеих моделях, как предсказал ADR; клетка (i) seg-release зелёная — ОТКЛОНЕНИЕ от пред-регистрации ADR, открыто (не подтверждает, что сценарий реально освобождает сегмент). PG-3 iai (85 бенчей, `production bench-internals`, callgrind): hot `small_churn_16b` ΔEstCycles +9.732% при пороге ADR ≤ +2%; refill `cold_alloc_free_256x16b_4n` +92.162% при пороге ≤ +5%; 31 из 85 бенчей ≥ +25% ΔEstCycles (пересчитано из `docs/perf/PG3_OFFBODY_SPIKE_IAI_summary.csv`); ~100% прироста локализован в `AllocCore::drain_segment_sidecar` (разброс записей по 1 МиБ таблицы вместо одной горячей строки). Hardened-тесты `regression_freelist_next_validation` (2 теста) красные на спайке и требуют переработки под off-body модель.
   > - **Next trigger:** выбор геометрии off-body для Ph3c (ADR предполагает однородные per-class leaves вместо наивной таблицы-слота на MIN_BLOCK); RSS-плечо ADR ≤ 1.05 (в спайке NOT_RUN); закрыть (i)-отклонение (доказать, что seg-release реально освобождает сегмент) и переписать hardened-тесты. Параллельно открытый P1 (установленный `Box` paused-witness красный на shipping `production`) — см. `docs/correctness-open-items/ACTIVE.md` item 162.
   > - **Evidence:** `docs/reviews/2026-10-01-adr-pg2-offbody-spike-receipt.md` (§4 клетки, §5 hardened, §10 отклонения); `docs/perf/PG3_OFFBODY_SPIKE_IAI.md` + `docs/perf/PG3_OFFBODY_SPIKE_IAI_summary.csv` (коммит `7d80d7e1`). Дизайн геометрии: `docs/design/2026-10-02-ph3c-offbody-geometry-design.md` (рекомендован кандидат B, проверка — микро-прототип `PH3C_LEAF_PROTO_IAI`).

   > - **Update 2026-10-02:** B и B2 (микро-прототип, `docs/perf/PH3C_LEAF_PROTO_IAI.md`, `cda836f2`) и B3 (`docs/perf/PH3C_B3_PROTO_IAI.md`, `cbceb311`) провалили пред-регистрированные фильтры — битовое семейство закрыто. Регрессия PG-3 при этом оказалась артефактом скана pending-bitmap (+1024 слова из-за 1 MiB таблицы перед payload), а не ценой off-body учёта. План (решение владельца): шаг 0 PG-3r (патч S, перемер PG-3 на обеих сторонах) → шаг 1 интегрированный спайк B3 с ценой корректности refill/flush (EstCycles ≤1.10 И Ir ≤1.20, hot ≤1.02) → конечная точка (б) (интрузивный slab + принятый известный дефект P1-box). Правила и пределы — `docs/design/2026-10-02-adr-addendum-ph3c-escalation.md`.

**Closure.** 2026-10-05: PG-3r (патч S) показал, что регрессия PG-3 — скан pending-bitmap, а не off-body учёт; B/B2 (микро-прототип, `cda836f2`), B3 (фильтр, `cbceb311`) и интегрированный B3 (шаг 0/1/1′: `c584a3ae`, `49057e12`) — NO-GO по пределам ADR/эскалации. Исполнен путь (б): `docs/design/2026-10-05-adr-addendum-ph3c-path-b.md`.

## 80 — скан pending-bitmap с первого слова payload (closure narrative, 2026-10-05)

80. **Скан pending-bitmap на refill-промахе без пропуска пустых слов (perf(runtime) кандидат, выявлен PG-3 атрибуцией).**

   > **Current state (на момент закрытия)**
   > - **Status:** OPEN — подтверждено измерением PG-3r (патч S: hot ΔIr −0.003…+0.017%, cold/recycle −0.46…−1.23%, A/A 0.000%); осталось внести как отдельный `perf(runtime)` коммит в `main` (патч — `docs/perf/PG3R_SCAN_PATCH_S.patch`).
   > - **Current number/verdict:** `drain_segment_sidecar` (`src/alloc_core/small/alloc_core_small/find_segment.rs`) и курсор `sidecar_drain.rs` проходили pending-bitmap от слова 0 до `high_water` по одному `swap(0, AcqRel)` на слово (1 слово = 1 KiB payload), включая пустые и слова метаданных: до 4096 атомарных swap (≈49k Ir) на полностью нарезанном сегменте.
   > - **Next trigger:** результат PG-3r (патч S: начинать скан с первого слова payload). Если ΔIr hot ≤ +0.5% и refill в пределах ADR — оформить как отдельный `perf(runtime)` с iai-гейтом; с Ph3c не смешивать.
   > - **Evidence:** `docs/design/2026-10-02-adr-addendum-ph3c-escalation.md` §1.1, §3, §6; `docs/perf/PG3_OFFBODY_SPIKE_IAI_summary.csv`.

**Closure.** 2026-10-05: триггер выполнен — PG-3r (`docs/perf/PG3R_SCAN_PATCH_IAI.md`) уложился в пределы (hot ΔIr ≤ +0.017%, refill/flush −0.46…−1.23%, A/A 0.000%), патч S влит отдельным `perf(runtime)` коммитом `18d76472` (скан и курсор ingress стартуют со слова `payload_start / (MIN_BLOCK * 64)`; слова ниже — нули по построению, т.к. выдача и reclaim отвергают смещения ниже `payload_start`); гейт импортов для наборов без `alloc-global`/`alloc-xthread` — `ccb668d4`. Мутант (+1 слово) краснит `r8_owner_sidecar_miss`; `tests/r9_bounded_background_maintenance.rs` ожидает позиции от START. Остаток исходной формулировки — пропуск ПУСТЫХ payload-слов (иерархический summary-bitmap) — не реализован и не открыт: в PG-3r-атрибуции он не выделялся как цена refill; новая карточка — только по такому измерению.

## 85 — own-thread free resolved the segment root twice (closure narrative, 2026-10-11)

85. **[L] oxx R17 PRF-02 — own-thread free resolves the segment root twice.** (Filed 2026-10-11, src review round 17; solution researched 2026-10-11.)

    - **Status:** OPEN — decision recorded, implementation scheduled (round 19, witness type `OwnedBlock`); not measured. No `perf(runtime)` claim until the gate below passes.
    - **Current-number-or-verdict:** `src/registry/heap_core_xthread/routing.rs` resolves `(base, block)` through `canonical_block_of`, then `dealloc_own_thread_with_base` resolves the same key again; the second lookup is a provable no-op on the three production callers (static analysis, not a run). Historical own-free cost, paired `dealloc_free_only_16b_n9 − n8`: 45 → 65 → 70 → 70 Ir across the committed logs; static estimate of the removable share is -11…-15 Ir per own free and of commit `36ba3758`'s new lower-bound check +4…6 Ir (both ESTIMATES, no committed iai log after `265a571a`). The old "free ≤ 50 Ir" target is not reachable without dropping mandatory guards (Ph3b, R1-01, SEC-01).
    - **Next trigger:** preregistered A/B iai gate on `HeapCore::dealloc` with three arms (before `36ba3758`, HEAD, HEAD + `OwnedBlock`), mimalloc control ΔIr = 0 and a path-activation oracle (Tier-1 lookup count = 1 per free); sketch in the research report §5.
    - **Evidence:** `docs/reviews/2026-10-11-solution-research-free-path-prf02.md`; `docs/reviews/2026-10-08-src-review-oxx-round-17-performance.md` R17-PRF-02; raw logs `docs/perf/_raw_task1999_alloc_zeroed_stub_gap_after_1982.log`, `_raw_ph6b_iai_base_run1.log`, `_raw_ph6b_iai_cand_run1.log`, `_raw_r16_perf84_A1.log`.

**Closure.** 2026-10-11 (R19): the witness type `OwnedBlock` {root, block} replaces the second mutable canonical lookup inside `dealloc_own_thread_with_base`; `dealloc_routing` and `realloc` resolve once and the body consumes the witness (realloc keeps it across the move and promotion tails). Magazine/bitmap guards, hardened Large handling and the Large substrate fall-through are unchanged; only `alloc-global` + `fastbin` builds lose the lookup.

Gate history. First gate (`docs/perf/R19_PRF02_OWN_FREE_SINGLE_RESOLVE_GATE.md`): B met the benefit thresholds but the preregistered symmetric Large control band (+-10) was exceeded in the favourable direction (-18/-21 Ir), so the gate returned NO-GO; C (Unknown rejection with a split boundary) measured +8 Ir/push, NO-GO. R19-PRF02-R (`docs/perf/R19_PRF02R_PREREGISTRATION.md`, preregistered before any new measurement, source identity pinned first) kept the benefit thresholds, added code-derived predictions for root resolutions (Large own free -1, realloc move tail -1, promotion tail -1, all other paths 0) and replaced the Large band by a one-sided one marked as rewritten after observation and not evidence. Result (`docs/perf/R19_PRF02R_REGATE.md`): GO.

Numbers (deterministic iai, first Instructions column, base `042e88fb`, two identical repeats per arm). Production axis: push 69 -> 52 Ir (-17 of 69, -24.6 %), churn 84 -> 70 Ir per pair (-896 of 64 pairs = -14, -16.7 % of 84). Instrumented axis: push 74 -> 53 (-21), churn 99 -> 80 per pair (-19). Large cycle -18/-21 Ir (control, favourable). mimalloc control 0/0. Root resolutions: Large own free 3 -> 2, realloc move tail 1 -> 0, promotion tail 1 -> 0, 16 small frees 32 -> 16, in-place realloc unchanged. Not measured: wall-clock, cross-thread and non-fastbin frees (unchanged by construction).

C-prime (B + Unknown-only rejection, the one attempt granted by the arbiter): push +11 Ir on both axes and raw churn +704..+1410, outside the preregistered [-3,+1] / +10 gates, NO-GO (`docs/perf/R19_PRF02C_RESULT.md`); candidate and hooks removed. The Unknown-kind rejection invariant stays open as a separate owner decision. Tests: `tests/heapcore_own_free_single_canonical_lookup.rs`, `tests/r19_prf02r_realloc_tail.rs` (both fail when the second lookup returns).

## 86 — PRF-03 retained Large route (closure narrative, 2026-10-12)

86. **[L] oxx R17 PRF-03 — the Large cache drops and re-registers the directory route on every deposit/hit cycle.** (Filed 2026-10-11, src review round 17; solution researched 2026-10-11.)

    - **Status:** NO-GO under the frozen criteria for both gated candidates (run 01 candidate B `217c5339`, run 02 candidate B2 `82992739`; judge verdicts INCONCLUSIVE because of native A/A noise, with the iai axis failed independently). Neither is merged (branches `r19-prf03-impl`, `r19-prf03-b2`). Reopen only through an owner-approved NEW preregistered protocol version for R3 and the controls — never a retroactive threshold fit (reviewer decision `docs/reviews/2026-10-12-prf03-run01-decision-reviewer.md`).
    - **Current-number-or-verdict:** one hit + return cycle costs, on the route side: 2 System allocations, 2 System frees, 2 shard-lock acquisitions, one global CAS on `next_incarnation` and one `refs.fetch_sub` (no foreign pin in the single-threaded bench, so both physical frees run inside the cycle). Hit minus prefill: 378 Ir (`_raw_task1999_...:678–679`, predates `RouteDirectory`) → 1 340 (`_raw_ph3a_iai_before.log:664–665`) → 1 303 (`_raw_r16_perf83_A1.log:125–126`); the route share is an ESTIMATE of 300–700 Ir and the growth must not be attributed to routes wholesale (no bisect). Correctness conditions for B: lookup answers "no route" for CACHED/INITIALIZING/RELEASED phases; reuse only when the payload address matches (it depends on `align`); route removed before `os::release_segment` on all five release paths; own free accepts LIVE and PENDING.
    - **Run 01 numbers (A `6904dced` vs B `217c5339`, deterministic Ir):** R1 hit-minus-prefill 1259 -> 824 (-435, threshold -200: met); R2 -564 of 109619; R3 (changed payload) +151 against T = 12: FAILED; 7 small-class controls +55..+113 against T = 10 (libc memcpy +48 / memset +7 attributed by function-level diff) and 2 mimalloc cells +7 against exact 0 (the same +7 memset, i.e. worktree-path/alignment noise, not B code): FAILED; 10 of 27 iai cells fail. Native (real `#[global_allocator]`): B faster on all six axes (ns/op -18.8/-26.2/-18.5 %, p99 -33.2/-57.1/-72.7 % at n = 1/4/8) but 3 of 6 axes have A/A noise above the frozen 5 % on a loaded host → INCONCLUSIVE, no speedup claimed.
    - **Run 02 numbers (A `7e7da281` vs B2 `82992739`, equal-length arm paths per amendment A3):** R1 1253 -> 760 Ir (-493: met); R2 -1181 of 109373; R3 +119 against T = 10: FAILED; 7 small-class controls are CHEAPER by 107..114 Ir (libc memcpy -101 and `new_with_config_and_owner` -13, a one-time construction saving) which still fails the two-sided |delta| <= T rule; all 13 mimalloc cells exactly 0 (the run-01 +7 was a path-shape confounder, now removed); 8 of 27 iai cells fail. Native: B2 faster on all six axes (ns/op -2.0/-33.9/-43.4 %, p99 0.0/-60.0/-85.7 % at n = 1/4/8) but 4 of 6 axes have A/A noise above 5 % on a loaded host → INCONCLUSIVE, no speedup claimed. Report: `docs/perf/R19_PRF03_B2_VS_A_GATE.md`.
    - **Next trigger:** none scheduled. HUMAN question: the retained route removes ~35-39 % of the instructions of a Large cache hit and is natively faster at N >= 4, but the frozen R3 rule (changed payload, B - A <= max(10, |C0 - A1|)) cannot hold for a design that must discard and re-create a parked route (+119..+151 Ir per nine cycles), and the two-sided control rule fails on unrelated one-time savings; an owner who wants the optimisation must approve a new protocol version with re-scoped R3/control bounds (with an independent justification) before a fresh gate. Correction (2026-10-12 review, `docs/reviews/2026-10-12-prf-open-questions-reviewer-answers.md` §2, checked against `benches/perf_gate_iai.rs` and `scripts/r19_prf03_large_route_retain_gate.mjs`): R3 is the cost of ONE changed-payload hit round (hit body = eight prefill rounds plus one round, minus the prefill body), so +119..+151 Ir is per round, not 'per nine cycles', and that 'cannot hold' is not proven for a design that keeps the reservation descriptor and replaces only the issue snapshot. The reviewer recommends such a redesign with R1/R3/control criteria unchanged. The arbiter @ox (same review §4) accepts it with changes: no rekey (the route key is invariant on the cache path), controls judged by the N/2N slope plus a separate one-sided construction cell, Loom/Miri on the actual types, a cheap Large-hit activation count before any work, and last priority; closing (c) is the fallback if hits are rare. Owner decision pending.
    - **Evidence:** `docs/perf/R19_PRF03_B2_VS_A_GATE.md` (+ `docs/perf/R19_PRF03_B2_run02/`), `docs/perf/R19_PRF03_B_VS_A_GATE.md` (+ `docs/perf/R19_PRF03_B_run01/`), `docs/perf/R19_PRF03_LARGE_ROUTE_RETAIN_PREREG.md` (A1, A2), `docs/reviews/2026-10-11-prf03-runner-decisions-ox.md`; `docs/reviews/2026-10-11-solution-research-large-route-prf03.md`; `docs/reviews/2026-10-08-src-review-oxx-round-17-performance.md` R17-PRF-03 / R17-OPT-06.

**Closure.** 2026-10-12, variant (c) of the arbiter fallback ("redesign only if frequent Large cache hits are shown, otherwise close with an archive reference and a hook re-evaluation"; owner decision: do as the arbiter recommended). Basis: `docs/perf/R20_PRF03_LARGE_HIT_ACTIVATION.md` (+ `_summary.csv`, `docs/perf/_raw_r20_prf03_large_hit_activation.log`, `scripts/r20_prf03_large_hit_activation_table.mjs`): the repository benches issue 0 Large requests; on four synthetic Large shapes changed-payload hits are 0 of 360, 600, 400 and 800 requests; the only nonzero count is the adversarial alternating-alignment shape (79 of 120), 80 of 2282 overall. The orchestrator re-ran the example and reproduced every number. The payload offset changes only when the requested alignment class crosses the page size, so the zeros are a mechanism confirmed by measurement, not evidence about real applications.

Reading and limits. R3 of the NO-GO verdicts is the cost of one changed-payload round (hit body = eight prefill rounds plus one round, minus the prefill body), so the earlier "per nine cycles" wording was a denominator error, and "R3 cannot hold" was never proved for a design that keeps the reservation descriptor. The closure does not claim the retained route is worthless: its R1 benefit (-435 / -493 Ir per hit) is small next to touching a buffer of at least 253 KiB and its multi-thread value was only directional on a noisy host. No real application traces were run.

Hooks. Main carries no PRF-03 source hook: candidates B and B2 live on `r19-prf03-impl` / `r19-prf03-b2`, the activation probe on `r20-prf03-activation` (`a5508d8b`); the R19 harness (`benches/support/r19_prf03.rs`, `large_cache_payload_*` iai cells, `scripts/r19_prf03_*`) stays as archived benchmark code.

Reopen trigger. Real application traces with frequent Large cache hits on a quiet multi-thread host; a new preregistered protocol must weight R3 by the measured changed-payload frequency and take its budgets from principle, never from the R19 numbers.

## 82 — PRF-01 discovery summary / trust in a negative directory answer (closure narrative, 2026-10-14)

82. **[L] fxx R12-03(b) / O-4 — доверие отрицательному ответу директории при маршрутизированной таблице: НЕ СЕЙЧАС.** (Filed 2026-10-06, round 12.)

    - **Status:** CLOSED 2026-10-14 — NO-GO (C‴ default-path gate, run 38607822194); owner rejected C‴ and the flag fallback. Pre-closure status: C'' NO-GO (R20 CI run 38431619600, recorded below); owner 2026-10-13/14 chose the C‴ redesign per the ox design, target = default-path behaviour WITHOUT a user flag if the cost gate passes; the `RemoteFreeDiscovery` flag (default `FullScan`) is only the fallback if the producer price fails; P1-1 contract/StateMachine docs (2026-10-14) record the proposal as gated (`docs/REMOTE_FREE_TERMINAL_PUBLICATION_CONTRACT.md` §13, `docs/CROSS_THREAD_STATE_MACHINES.md` §10).
    - **Current-number-or-verdict:** R20 v2 candidate C'' (`edf90675`, CI run 38431619600) NO-GO — benefit cells pass (multiseg B/A 382467/4022898 = 0.095, seg_cycle 895801/12364116 = 0.072, growth16 slope 2.105) but producer +53376/4096 = +13.03 Ir/free (budget ≤ +6) and construction +641 Ir (budget 0 + T_s 10) fail; native axis deferred; report `docs/perf/R20_PRF01_SIDECAR_SUMMARY_V2_RUN01_REPORT.md`, data `docs/perf/R20_PRF01_SIDECAR_SUMMARY_V2_RUN01/`. R19 C′ run01 NO-GO (arm B `6a8c9d97` over A `0fffe021`, `SeferAlloc` as `GlobalAlloc` -> routed `HeapCore`, deterministic Ir): benefit B/A 0.113 / 0.090 / slope 2.144 (limits 0.25 / 0.25 / 2.5), four hot controls +569 Ir each (T = 10) and producer +9.03125 Ir/free (budget ≤ +6) failed; machine verdict INCOMPLETE (native `p50Ns == 0` in 13 of 108 rows); the +569 is a fixed per-instance cost (+512 memset of the extra sidecar bytes, +32 `RouteScan::next_cut`, +25 `drain_segment_sidecar`), not a per-operation tax; the per-operation neutrality (the `small_churn_16b_2n` slope) was never in the PRF-01 inventory. R18 measured the routed discovery scan (Growth/Cycles/Publication: 99/275/92 scans; candidate mode retired 32 more Ir per scenario; lower estimated cycles are Callgrind's model, not native latency), no production promotion, no numeric GO threshold registered. Directory authority remains false: remote pending bits, paused publishers and per-instance routing still prevent trusting a directory miss. Design reference: `docs/reviews/2026-10-13-r20-prf01-remote-free-discovery-flag-design.md` — C‴ moves the summary into the dead prefix `pending[0..64)` of the same sidecar, keeps `lock or` as the linearization point (result unused), expected about +5 Ir/free, about 0 construction, +0 sidecar bytes.
    - **Next trigger:** tasks P1-2..P1-6 in order: (P1-2) actual-source Loom on real sources (`sidecar_bitmap.rs`, `bitmap_scan.rs`) incl. the current fixed protocol; (P1-3) strict trim from payload start + Gate S (`perf(runtime)`); (P1-4) preregistration of C‴ (freeze hashes before any candidate build); (P1-5) C‴ candidate; (P1-6) the DECIDING gate for the default no-flag path: benefit + price (the design's Gate P budgets, A = main): multiseg_cold_256k B/A ≤ 0.25; seg_cycle_decommit_256k B/A ≤ 0.25; growth16 slope ≤ 2.5; r19_prf01_publication net B ≤ A; producer same-word ≤ +6 Ir/free; producer distinct-words ≤ +10 Ir/free; construction 0 + T_s; hot families slope-neutral; sizeof Δ 0; merge of the default-path change only on GO. Gate Z (zero tax: off = main, all budgets 0, summary counters 0) belongs ONLY to the fallback RemoteFreeDiscovery flag path (task P1-7, outside this card's trigger chain). Gate S (strict trim from payload start) stays with P1-3. Standing 2026-10-12 review constraints: frozen control geometry; the +6 Ir/free budget stands; no post-hoc budget (the arbiter rejected the proposed 3 % relative budget as a post-hoc fit admitting the seen +569 Ir and +9.03 Ir/free). Run01 raw profiles were archived outside the repo (worktrees removed 2026-10-12); the hashes in `docs/perf/R19_PRF01_C_PRIME_RUN01/MANIFEST.txt` still verify any copy.
    - **Evidence:** `docs/perf/R19_PRF01_C_PRIME_GATE_RUN01.md` (+ `docs/perf/R19_PRF01_C_PRIME_RUN01/`), `docs/perf/R19_PRF01_PRODUCER_PREFLIGHT_B03.md`, `docs/perf/R19_PRF01_SIDECAR_SUMMARY_PREREG.md` (Amendments A, B); `docs/perf/R35_SIDE_CAR_SCAN_PREFILTER_GATE.md`, `R35_SIDE_CAR_SCAN_PREFILTER_GATE_summary.csv`, `docs/perf/r35_sidecar_scan_evidence_test_oracle_final/` and the cited root raw logs; `docs/perf/R20_PRF01_SIDECAR_SUMMARY_V2_RUN01_REPORT.md` (+ `docs/perf/R20_PRF01_SIDECAR_SUMMARY_V2_RUN01/`); `docs/reviews/2026-10-08-src-review-xxs-round-17-P2.md`, R18 execution follow-up; `docs/reviews/2026-10-12-prf-open-questions-reviewer-answers.md` (§1, §4); `docs/reviews/2026-10-13-r20-prf01-remote-free-discovery-flag-design.md`; current cfg/bench-internals guards in `src/alloc_core/segment/remote_bitmap/bitmap_scan.rs`. Perf 70's producer-contention axis remains separate and OPEN.


**Closure.** 2026-10-14, NO-GO. The P1-6 default-path gate for C‴ (summary in the dead prefix `pending[0..64)` of the same sidecar) ran as a PR check on draft PR #29 (run 38607822194; B = `157d6c668c4c01f07c61efc5a68563d5f131cc0d`, A = `02806ba73e0716d0989844c41ea7a3300c51570d`; acceptance verifier PASS, 234 anchored files). Benefit cells passed: multiseg 316378/4023043 = 0.079, seg_cycle 692476/12364261 = 0.056, growth16 slope 33016978/15943242 = 2.071, and publication net −4130792 Ir. The price failed: same-word producer +33280/4096 = +8.125 Ir per free (budget +6), distinct-word +65536/4096 = +16 (budget +10), strict trim and bounded maintenance +99 each (abs(Δ) ≤ T_s), construction +42 (0 + T_s 10). `mimalloc_bootstrap_proxy` B2 +480 on the same binary is a harness nondeterminism, filed as item 89. Owner decision the same day: "удаляем и флаг и функционал" — PR #29 closed unmerged, P1-7 (`RemoteFreeDiscovery` flag) dropped. Report: `docs/perf/R20_PRF01_C3_RUN01_REPORT.md` (+ `docs/perf/R20_PRF01_C3_RUN01/`).

Reading and limits. Three producer-marked summaries were gated: C′ +9.03, C'' +13.03, and C‴ +8.125 / +16 Ir per remote free. Each puts a summary-word access on every remote free, so the hot producer path pays for faster owner discovery. Native latency and contention were never measured (deferred). Directory authority stays false: remote pending bits, paused publishers and per-instance routing still prevent trusting a directory miss.

Hooks. Main carries no C‴ source hook: the candidate's `dbg_prf01_c3_*` oracle hooks and the paused-publish test hooks live only on `p1-5-c3-candidate` (`refs/pull/29/head` = `38193d47`). The C3 harness (prereg, judge, runner, verifier, cells, `examples/r20_prf01_c3_oracle.rs`) stays as archived benchmark code. P1-2 (actual-source Loom model) and P1-3 (strict trim from payload start) concern the shipped protocol and stay. The C‴ protocol text (`docs/REMOTE_FREE_TERMINAL_PUBLICATION_CONTRACT.md` §13, `docs/CROSS_THREAD_STATE_MACHINES.md` §10) is marked REJECTED.

Reopen trigger. Either a design that removes summary work from the producer path, for example the owner-side OPT-01 load-before-swap in item 88, or a measured application workload whose owner discovery cost justifies a principled new producer budget. Either way it needs a new preregistered gate; the frozen budgets are never refitted to these numbers.

## 87 — PRF-04 registry claim reuse (closure narrative, 2026-10-15)

87. **[L] oxx R17 PRF-04 — fresh-first registry claim materialises extra heaps under barrier-wave thread churn.** (Filed 2026-10-11, src review round 17; solution researched 2026-10-11.)

    - **Status:** CLOSED 2026-10-15 — GO (deterministic; native deferred), shipped via PR #28 (ReuseFirst, PRF-04 v2 gate run 38682260617). Pre-closure status: 2026-10-12 — candidate V4′ (`6951a9d0`, branch `r20-prf04-v4prime`, not merged) PASSES the deterministic claim-path Ir gate (frozen judge **GO**, `docs/perf/R20_PRF04_CLAIM_PATH_GATE.md`): +8 Ir at the start cell (budget 10), +8 Ir per cold claim (+0.02 %), +15 Ir per recycled claim+release pair (+0.46 %, budget +5 %), and in the wave state B takes N−1 claims from its free-slot set with zero new heaps while main bumps N−1 heaps (−34463 Ir, −91.40 % per claim); native axes (R-live, wave p99, idle commit) still unevaluated, need a quiet bare-metal host. Earlier verdict: NO-GO by the frozen rules for candidate V4 (run 02, quiet-ish host, `docs/perf/R19_PRF04_B_VS_A_GATE_RUN02.md`): BENEFIT met again (-99.2 %), KILL-2/KILL-3 not fired, KILL-1 (R-live first-call p50) FIRED on the median ratio (+19.08 %, 1429800 / 7494400 ns; A/A band 4.33 % <= 5 %). The same data show the R-live estimator cannot resolve 5 % at 40 processes per arm (paired t p = 0.969, 95 % bootstrap interval of the median difference [-402700, 3213150] ns contains 0). V4 NOT merged (branch `r19-prf04-v4`, `9ad4ccf6`).
    - **Current-number-or-verdict:** barrier waves K=32, W=128: arm A holds 3970 heaps and an idle commit-charge median of 5420187648 B; arm B (V4, commit `9ad4ccf6`) holds 45465600 B, a 99.2 % (5374722048 / 5420187648) reduction; first-allocating-call p99 -82.7 % (-3389200 / 4097600 ns), R-churn wall -1.6 % (-53711500 / 3278041500 ns) within its 4.6 % bound, R-live p50 -12.9 % (-1127750 / 8735600 ns) but its A/A band is 13.8 % against the 5 % limit, so the axis is INCONCLUSIVE and GO is not issued (owner decision, question 3). Derived by one script from 492 validated slots; raw samples not committed (tier 3).
    - **Next trigger:** OWNER decision on merging V4′ as a `perf(runtime)` change (gate report §6; native R-live +19.08 % of run02 stays a standing caveat for a quiet host). Earlier trigger text follows. HUMAN / arbiter decision, not a rerun: either accept NO-GO, or approve a NEW preregistered KILL-1 estimator (for example a confidence-interval or rank test with a preregistered process count, decided before new data; never a re-reading of run 01 / run 02) and rerun the unchanged schedule on a quiet host. The run-01 and run-02 verdicts are not replaced. Two reviews on 2026-10-12 (`docs/reviews/2026-10-12-prf-open-questions-reviewer-answers.md` §3 and §4): a reviewer proposed a NEW preregistered KILL-1 estimator (one-sided non-inferiority on the log ratio of per-process p50, 320 ABBA blocks per mode, cold / recycled / wave); the arbiter @ox accepts the direction (V4 stays unmerged) but rejects that estimator: on the committed run02 data the block SD is 0.97-1.33 against the required 0.20, so its power at 320 blocks is about 2-3.5 % (about 6300-11900 blocks per mode would be needed). Recommended instead: deterministic Ir of the claim path (first allocating call in a new thread through the real `GlobalAlloc`, cold and recycled, the owner 5 % as relative Ir fixed before the build) as the primary KILL-1, thread CPU time with K not above the hardware threads as the native check, wall-clock K64 only descriptive; separate `free_set` onto its own cache line and register `dbg_forget_free_slot_hint` in the dbg-hook tables before a new V4-prime gate. First priority of the three. Owner decision pending.
    - **Evidence:** `docs/perf/R19_PRF04_B_VS_A_GATE_RUN02.md` + `docs/perf/R19_PRF04_B_run02/` (+ `scripts/r19_prf04_live_dispersion.mjs`), `docs/perf/R19_PRF04_B_VS_A_GATE.md` + `docs/perf/R19_PRF04_B_run01/`; preregistration `docs/perf/R19_PRF04_GATE2B_PREREG.md`; phase 1 `docs/perf/R19_PRF04_THREAD_WAVE_GATE.md`; claim-path Ir gate `docs/perf/R20_PRF04_CLAIM_PATH_GATE.md` + `docs/perf/R20_PRF04_CLAIM_PATH_RUN01/` (preregistration `docs/perf/R20_PRF04_CLAIM_PATH_PREREG.md`); `docs/reviews/2026-10-11-solution-research-registry-claim-prf04.md`; `docs/reviews/2026-10-11-owner-questions-decisions-ox.md` question 3.

**Closure.** 2026-10-15. Candidate V4′ was not merged. Its successor ReuseFirst (hint spill into a FREE-slot bitmap; P4-2, PR #28) passed the official PRF-04 heap-reuse gate under protocol v2 (`docs/perf/R20_PRF04_HEAP_REUSE_PREREG.md` §7): GO (deterministic; native deferred), run 38682260617, B `50c902217d551f0c8df6e3cb1390756f37cdebdd` over A `3cc870a9b09353a96cf8c5250d9f479936f5e954`. Benefit: waves at 12962/558283 (L1) and 82133/740979 (L2) of A. Price at the shipping layer (L2): +7 Ir per cold claim, +7 per recycled pair and +12 per release, each under 1% of its A window. The added cost is exactly linear (delta deviation 0). Run01 (38652419070, B `942360b9`) stands as INVALID under v1: absolute-arm linearity failed identically in every arm (allocator state plus a harness front-drain), and the L1 per-work allowances sat below the shipping layer. v2 was written after run01 and discloses that. Report: `docs/perf/R20_PRF04_HEAP_REUSE_RUN02_REPORT.md` (+ `docs/perf/R20_PRF04_HEAP_REUSE_RUN02/`, `docs/perf/R20_PRF04_HEAP_REUSE_RUN01/`).

Hooks. The candidate adds the bench-internals observers `dbg_forget_free_slot_hint`, `dbg_free_slot_hint_popcount` and `dbg_registry_free_set_claims`, used by the shipped gate harness and tests. They stay, inventoried by `scripts/verify-dbg-hook-safety.mjs`.

Reopen trigger. A native A/B on a quiet bare-metal host (R-live, wave p99, idle commit) that contradicts the deterministic result.

## 72 — `finish_magazine_refill` double walk / owner-stamp removal (closure narrative, 2026-10-15)

72. **[D] fxx R2 §4.1 — `finish_magazine_refill` walked the refilled blocks twice.** (Filed 2026-09-28, fxx round-2 src review; closed 2026-10-15 as R6-T01, round 6.)

    - **Status:** CLOSED — code removed (R6-T01, round 6 2026-10-15); the stamp-dedupe pass and the owner stamp are gone, leaving a single `mark_magazine` pass; the iai A/B gate PASSed on the PR (`docs/perf/R6_T01_OWNER_STAMP_REMOVAL_GATE.md`).
    - **Current-number-or-verdict:** as filed, `src/registry/heap_core/alloc/hot.rs` `finish_magazine_refill` computed `segment_base_of_ptr(p)` in one loop (the stamp-dedupe check feeding `stamp_segment_owner`) and again in a second loop for `mark_magazine`; merging the passes saves `n - 1` mask operations plus loop overhead per refill (`n <= 16`), on the miss path only. The review expected a sub-percent effect.
    - **Evidence:** `docs/reviews/2026-09-28-201530-src-review-fxx-round-2.md` §4.1; `docs/agent_reviews_round6/performance_review.md` R6-PF-1.

**Why the double walk existed.** The first pass existed only to service the stamp dedupe (the OPT-C pattern): `stamp_segment_owner` skipped its conditional `owner_state` write when `segment_base_of_ptr(p)` matched the `last_stamped_segment` cache, so the refill pre-computed each block's segment base to feed that check before `mark_magazine` ran in a second pass over the same `n <= 16` blocks.

**Why the stamp had no production reader.** R6-PF-1 (`docs/agent_reviews_round6/performance_review.md`) could not find a production consumer of the `owner_state` owner id anywhere in `src/`: foreign frees resolve the owning heap through terminal descriptors and the route directory (`Entry.owner`, `canonical_root_for` — `src/registry/heap_core_xthread/routing.rs`), never by unpacking the header stamp. The only reader of the stamped value was the test-only diagnostic `dbg_owner_id_for` (`src/registry/heap_core/diag/queries.rs`). A value written on every refill miss but read by no production path is dead work; its maintenance cost (the extra `segment_base_of_ptr` pass) was the item's subject.

**What was removed (R6-T01).** `stamp_segment_owner` itself, the `last_stamped_segment` field backing the OPT-C dedupe, and the Large cache-hit `owner_state` reset (`src/alloc_core/large/alloc_core_large.rs`). The stamp-dedupe pass in `finish_magazine_refill` disappeared with them, leaving a single `mark_magazine` pass. The `owner_state` header word itself is kept INERT — initialized once by the header constructors, then never updated or read by any production path — to preserve the pinned 144-byte `SegmentHeader` layout; foreign-free routing is unaffected (route directory `Entry.owner` / `canonical_root_for`). The stamp-observer tests (`tests/heap_core_tcache_stamp.rs`, `tests/stamp_cache.rs`) were deleted in the same change; ownership assertions move to a non-panicking canonical-table membership probe (a `dbg_segment_registered_for`-style observer), not to a raw-root readback.

**Gate status.** The iai `HeapCore`/`SeferAlloc` A/B gate PASSed on the R6-T01 PR (`docs/perf/R6_T01_OWNER_STAMP_REMOVAL_GATE.md`): `cold_alloc_only_256x16b` −3652 of 113034 Ir, `recycle_alloc_only_256x16b` −7012 of 210316 Ir, `large_cache_hit_only_4mib` −298 of 57904 Ir; no cell of 106 regressed. Wall-clock is not claimed either way.

91. **R6-PF-3 — full Large-sweep on every Large alloc.** (Filed 2026-10-15, round-6 src review; closed 2026-10-16 as R6-T10.)

Every Large alloc swept all live Large sidecar slots and re-read each segment header for an abort check. R6-T10(a) turned the header re-read into a `debug_assert!` (`ActiveKindIndex` plus `claim_large_route`'s root check carry the invariant). R6-T10(b) made `HeapCore`'s Large alloc probe at most 4 slots through the persistent `large_hot_cursor`, the R12-05 shape `alloc_batch` already used; the rotating probe retires remote Large publications over successive allocs, and the full sweep stays on the refill rescue and trim paths. A first version that also swept fully on every Large cache miss broke the R12-05 bounded-probe tests and was removed. Gate: `docs/perf/R6_T10_LARGE_SWEEP_PROBE_GATE.md` — `large_cache_eviction_hit_only_41x4mib` −70333 of 298163 Ir; with 16 live Large objects a cache hit costs 1588 Ir instead of 2223 Ir. Test: `tests/r6_t10_large_sweep_invariant.rs`.

95. **R6-PF-7 — runtime `div` on every refill miss.** (Filed 2026-10-15; closed 2026-10-16 as R6-T39 PF-7.)

`refill_n_for_class(block_size(c))` was replaced by `FREE_PARK_CAP[c]`, which holds the same values. `tests/r6_t39_free_park_cap_equals_refill.rs` pins table values for representative classes. Gate: `docs/perf/R6_T10_LARGE_SWEEP_PROBE_GATE.md`.

98. **R6-PF-10 — Large own-free re-resolved its root.** (Filed 2026-10-15; closed 2026-10-16 as R6-T39 PF-10.)

Both own-thread Large free sites in `dealloc_own_base.rs` pass the `OwnedBlock` root to `AllocCore::dealloc_at_base` instead of re-resolving it. `tests/r6_t39_large_own_free_single_lookup.rs` pins one canonical lookup per free. Gate: `docs/perf/R6_T10_LARGE_SWEEP_PROBE_GATE.md`.

93. **R6-PF-5 (+R17-OPT-08) — per-record recomputation of segment invariants in owner-drain.** (Filed 2026-10-15, round-6 src review; closed 2026-10-16 as R6-T12, NO-GO.)

The review estimated ~10–20 Ir per reclaimed record from hoisting `kind_at`, payload start, `bump_of` and the metadata views to one computation per scan, batching `dec_live` into one `sub_live(k)`, and replacing `off % block_size` with a compile-time reciprocal. PR #58 built that candidate (`SidecarReclaim`, B `e88c3bce`) and the iai A/B gate measured it against `main` `d3941723`: no cell over threshold, but every drain cell went up — `r19_prf01_publication` +1425 of 3621539, `seg_cycle_decommit_256k` +3559 of 10359137, `multiseg_cold_256k` +1271 of 3389835, and `growth16_n` / `_2n` / `_4n` +26608 / +53232 / +106480, scaling with the work. The code was reverted in the same PR. Gate: `docs/perf/R6_T12_OWNER_DRAIN_CONTEXT_GATE.md`. Next trigger: none; the R6-T06 reciprocal divisibility helper (PR #57) is available if a cheaper shape is proposed.

92. **R6-PF-4 — Tier-1 `own_cache` keys and roots in two parallel arrays plus a `!is_null` check on every free/lookup.** (Filed 2026-10-15, round-6 src review; closed 2026-10-16 as R6-T11.)

- **Status:** CLOSED — R6-T11, PR #43, commit `26c1ae16`.
- **Current number/verdict:** `own_cache` became a (key, root) pair array with a sentinel key. A/B gate: Tier-1 probe −155 Ir; free/churn cells flat; cold/recycle carves +0.1–0.16%.
- **Next trigger:** None.
- **Evidence:** `docs/perf/R6_T11_OWN_CACHE_PAIR_LAYOUT_GATE.md`; `tests/segment_table_own_cache_pair_layout.rs`; PR #43. Test not run in this audit.

99. **R6-CR-6 (perf aspect) — every cold trim resets the segment directory.** (Filed 2026-10-15, round-6 src review; closed 2026-10-16 as R6-T32.)

- **Status:** CLOSED — R6-T32, PR #48, implementation `d69266b7`; task merge `2ffaa7ba`.
- **Current number/verdict:** `find_segment_with_free_impl` attempts directory materialization before fallback scanning, rebuilding lazily after cold trim. Combined T31/T32 iai gate PASSed its pre-set thresholds; informational/hot Small cells showed small costs.
- **Next trigger:** None for lazy directory rebuilding. T31's pool decay only runs on allocator activity; the gate does not measure RSS and a completely inactive thread retains up to its configured pool cap.
- **Evidence:** `tests/r6_t32_directory_rebuild_after_trim.rs`; `docs/perf/R6_T31_T32_POOL_DECAY_DIRECTORY_REBUILD_GATE.md`; `5fffd5a5` gate record. Test not run in this audit.

125. **[A] G1-K1 — drain without the redundant ClassLeaves class-code re-issue: GO, shipping `perf(runtime)`.** (Filed 2026-10-28, `docs/perf/G1_K1_DRAIN_GATE.md`.)
   > **Current state**
   > - **Status:** CLOSED 2026-10-29 — shipped `perf(runtime)` in PR #125, landing `4bb7948b`, main CI run 40797094066 green (GO by pre-registration, `docs/perf/g1_k1/G1_K1_PREREG.md`).
   > - **Current verdict (ИЗМЕРЕНО, J1′ v2 ablation net of null, 20 processes × 2000 blocks, `g1-k1-meas`@`afe594b4`):** faster on 7 of 11 — bulk16k 1.071× (CI −7.35…−6.41 %), churn256 1.064×, churn1024 1.060×, churn16 1.031×, churn64 1.014×, larson 1.009×, pair_rt 1.003×; pair16, pair64 equal; slower bulk64 1.018× (CI +1.54…+2.00 %, within the pre-registered +2 % tolerance) and vec512 1.005× (not admitted by the main judge). Callgrind: bulk16k −10.63 % Ir, mixed 256/1024 −8.97 %, bulk64 +0.02 %. Against mimalloc (`g1-k1`@`c0c4eacf`): bulk16k mimalloc faster 1.955× (was 2.104× in the B2 run, different runs).
   > - **Next trigger:** none for the item. Open sub-item: bulk64's +1.8 % comes with unchanged instructions and no drain call on that kernel (route Ir 0 in both variants) — re-check with PMU (frontend/DSB counters) if a later candidate also moves bulk64 without changing its instructions.
   > - **Evidence:** docs/perf/G1_K1_DRAIN_GATE.md, docs/perf/G1_K1_DRAIN_GATE_summary.csv, docs/perf/G1_K1_DRAIN_GATE_summary_callgrind.csv, docs/perf/g1_k1/, scripts/g1_k1_gate_report.mjs, tests/g1_k1_drain_class_code.rs.

127. **[A] G1-K5 — magazine depot for classes 240..1024 B (K = 2): GO, shipping `perf(runtime)`.** (Filed 2026-10-28, `docs/perf/G1_K5_DEPOT_GATE.md`.)
   > **Current state**
   > - **Status:** CLOSED 2026-10-29 — shipped `perf(runtime)` in PR #126, landing `10635968`, main CI run 40831025762 green (GO by pre-registration, `docs/perf/g1_k5/G1_K5_PREREG.md`).
   > - **Current verdict (ИЗМЕРЕНО, J1′ v2 ablation net of null, 20 processes × 2000 blocks, `g1-k5-meas`@`319517f7`):** churn1024 faster 1.110×, churn256 1.090× (CI −9.76…−6.49 %), larson 1.080×, churn16 1.030×; pair16, pair64, pair_rt, bulk16k, churn64, vec512 equal; bulk64 slower 1.016× (CI +1.15…+1.86 %, within the +2 % tolerance; instructions unchanged, the null copy's A/B is −1.71 % — same pattern as K1). Against mimalloc (`g1-k5`): larson mimalloc faster 1.019× (was 1.103×), churn1024 1.130× (was 1.288×). Parked-block bound per thread 64 256 → 241 408 B; RSS not measured.
   > - **Next trigger:** none for the item; shared open sub-item with item 125: bulk64's +1.6…+1.8 % with unchanged instructions in two consecutive ablations points at the null copy's layout on that kernel — check the harness (a second null build, or a swapped-slot null) before the next bulk64-sensitive gate.
   > - **Evidence:** docs/perf/G1_K5_DEPOT_GATE.md, docs/perf/G1_K5_DEPOT_GATE_summary.csv, docs/perf/G1_K5_DEPOT_GATE_summary_callgrind.csv, docs/perf/g1_k5/, scripts/g1_k5_gate_report.mjs, tests/heap_core_depot.rs.

## 136 — WB-3 C1 depot fast lanes (closure narrative, 2026-11-01)

The 2026-10-29 NO-GO card, verbatim. Reopened by the owner on 2026-11-01 after R123 left the depot as most of the warm-bulk gap; measured again on top of R123 and shipped (`docs/perf/G1_C1R_DEPOT_FAST_LANE.md`, PR #149).

136. **[L] WB-3 C1 — frameless depot fast lanes (park_simple / reload_simple): NO-GO.** (Filed 2026-10-29, `docs/perf/WB3_C1_DEPOT_FAST_LANE_PREREG.md` § Verdict.)

   > **Current state**
   > - **Status:** rejected (код под тегом `archive/wb3-c1-measured`, в main не попал).
   > - **Current:** `t(1024)` тёплой пачки ниже во всех 12 парах (−0.04…−0.60, обычно −0.2…−0.3 ns/пару, ≈ 3–4 %), но порог −0.3 ns/пару на 16 Б не пройден (медиана −0.26); 64 Б прошёл (−0.36); в парной таблице тёплая пачка 16 Б не быстрее. Регрессий в других ячейках нет.
   > - **Next trigger:** только по решению владельца принять выигрыш ниже порога (≈ 3–4 % на bulk при +250 строк, двух новых правилах P12 и перепроверке строки evidence R-Ph3b); иначе не переоткрывать.
   > - **Evidence:** `docs/perf/WB3_C1_DEPOT_FAST_LANE_PREREG.md`, `docs/perf/wb3_c1/`, `scripts/wb3_c1_sweep_verdict.mjs`.

## 153 — G1-AO1 magazine refill in ascending address order (closure narrative, 2026-11-02)

The pre-merge card, verbatim. Shipped on 2026-11-02 after the v2b wall-clock campaign 3 (`docs/perf/AO1_ASCENDING_ISSUE.md` §3–§4, PR #153).

153. **[A] G1-AO1 — выдача свежей нарезки магазина по возрастанию адресов: цель выполнена, судья по предрегистрации HOLD.** (Filed 2026-11-01, `docs/perf/AO1_ASCENDING_ISSUE.md`.)

   > **Current state**
   > - **Status:** open (кандидат `perf(runtime)`, ветка `g1-ao1`; решение за владельцем: третьей кампании по предрегистрации нет).
   > - **Current:** sefer выдавал пачки по 16 по убыванию (пила), что ломало предвыборку при обходе блоков в порядке выделения. Кампания 2 (v2, 12 блоков, минимум из 3 повторов): grow64 Windows 0.771 (ДИ 0.709–0.840), Linux 0.803 (0.764–0.845), grow1k Windows 0.736 (0.700–0.773); ни одна ячейка не нарушила порог +3 %, но у wild/growmix/regrow (обе ОС) и Linux grow1k верхняя граница ДИ выше +3 % (A/A как у них). Linux grow1k выигрыша не даёт (1.012). bench:table, два набора: gm по времени sefer −0.5 % / +0.4 %, наибольшая потеря +0.9 % / +2.6 %, новых проигрышей против mimalloc 0; по обычному правилу величины NO-GO, по исключению из предрегистрации проходит. callgrind: v2 +1.0 % Ir на grow64, v2b +0.03 %; g1_mt_one T=1 −0.001 %.
   > - **Next trigger:** решение владельца по HOLD (влить v2b / принять вторую кампанию / отказ); при вливании — wall-clock v2b не перемерен (только Ir), `malloc_macro` MT для v2 шумный.
   > - **Evidence:** `docs/perf/AO1_ASCENDING_ISSUE.md`, `docs/perf/AO1_ASCENDING_ISSUE_PREREG.md`, `docs/perf/AO1_ASCENDING_ISSUE_summary.csv`, `docs/perf/AO1_ASCENDING_ISSUE_campaign2_summary.csv`, `docs/perf/ao1/`, `scripts/ao1_report.mjs`, `scripts/ao1_controls_report.mjs`, `tests/ao1_ascending_issue_order.rs`.

## 161 — P337 large-realloc-copy default decision (closure narrative, 2026-12-16)

161. **[A] P337 — large-realloc-copy performance: narrow x2 result; default/threshold decision and G1 guard remain open.** (Filed 2026-12-08, task #349; `P337_JUDGE_ARMS_REALLOC_COPY.md`.)

   > **Current state**
   > - **Status:** CLOSED 2026-12-16 (task #475) — default decision taken under the owner rule of 2026-12-16 ("try everything; a change that wins on one parameter and loses on another ships as a user flag; decide the remaining questions yourself"): the default is unchanged and `huge_page_realloc_min_bytes` stays an opt-in user control (P410: cold `sefer_rmmin1/mi` 0.877, warm 1.043 [0.983; 1.107] includes 1, so it is not a uniform win). No further multi-host or threshold run is required for a default that does not change; the G1 guard question is moot for an opt-in knob.
   > - **Status (before closure):** OPEN — P350's, P353's, P405's and P410's measurement tasks are complete; the P410 software is implemented and the owner decision on the default remains open. P350's NULL verdict is specifically that advice activation was not observed in G1; actual moved-realloc counts and sizes are unknown. P353 measured the origin filter (`noadv`), mode `Off` and the 2/4 MiB thresholds across six runs: `noadv` is a large sparse-`large` win (0.146–0.357 of base on all six hosts) but a dense `large_dense` regression (1.635–2.283), so the advice-origin trade is not a general win and stays an owner decision. The broader owner decision remains unresolved. A measurement-only P410 **recheck** of the same slot configuration is recorded as evidence (no code/config/default/slot change; still opt-in): warm-x2 timing criterion met, guard no-regression criterion not met on any guard scenario; first run and recheck are different hosts, so their differences are descriptive only. Numbers live only in the report's generated block/CSV.
   > - **Current-number-or-verdict:** P337's narrow x2 result does not generalize to G1. P350 telemetry counts advice-wrapper attempts only and observed none; it does not establish whether any actual moving realloc of at least 1 MiB took place. P353 confirms the `rm1` hint activates only on `vecgrow` (36 of 324 rm1 records, median 11 attempts) with point estimates within about 3% of 1 where Sefer already leads mimalloc (0.907–0.971); the widest lower CI bound of the `rm1/b` vecgrow intervals reaches about 0.945, so the intervals do not exclude a larger effect than the point estimates show. See the generated P350/P353 report blocks and boards for computed numerical summaries. No across-host pooled estimate or G1 RSS-guard pass is claimed. P410 recheck: see `docs/perf/P410_REALLOC_MOVE_THP_MIN_RECHECK_RESULTS.md` for the criterion flags and its generated block/CSV for the numbers. Not a default recommendation.
   > - **Next trigger (updated 2026-12-10, #364, slot executed):** no measurement ask is pending — the preregistered P405 slot ran (run `48442638932`, results update below) and fulfilled the measurement ask (P405 measurement is DONE). The P410 measurement-only slot is now complete (runs A/B/C; see P410 result/evidence links and update below) and the P410 recheck measurement is complete too; no measurement ask is pending. The remaining open item is the **owner decision** on the default (keep opt-in, choose follow-up evidence, or otherwise) — not a measurement. Historical note, unchanged: the P353 threshold lever was closed with 2/4 MiB recovering only 8–11%/5–7% on `large_dense` against +29%/+19% `large` and +54% `wild` (2 MiB) median peak-RSS ratio, exceeding both guard alternatives on those cells (ratio above +10% and median delta above +64 MiB; item 162).
   > - **Evidence:** P337 `docs/perf/P337_JUDGE_ARMS_REALLOC_COPY.md`, `docs/perf/p337/p337_board.md` and `.csv`; P350 `docs/perf/P350_G1_REALLOC_MOVE_ARMS.md`, generated `docs/perf/p350/p350_board.md` and `docs/perf/p350/p350_board.csv`; P353 `docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md`, generated `docs/perf/p353/p353_board.md` and `docs/perf/p353/p353_board.csv`. P410 recheck: `docs/perf/P410_REALLOC_MOVE_THP_MIN_RECHECK_RESULTS.md`, `docs/perf/P410_REALLOC_MOVE_THP_MIN_RECHECK_RESULTS_summary.csv`, digest `docs/perf/p410/p410_recheck_digest.py`, archive `docs/perf/p410/recheck/` with SHA-256 manifest `docs/perf/p410/recheck/manifest.sha256`.
   > - **Update (2026-12-09, #366, P366):** the passive realloc observability counters (bench-internals only; direct-call judge `a_alloc`/`a_realloc`, no `#[global_allocator]`; slot commit `2c76a4ee75079956aa0ff064d0c4d90e781c5876`, run `48414519130`, reduced offline after all nine reducer jobs failed on mixed stdout — measurements themselves green, 5 reps x 9 cells, separate hosts so no time comparison) establish deterministic realloc counters for the specified P337 geometric chains (direct-call judge), but they do NOT establish the actual moved realloc counts in P350's G1 workloads — P350's G1 question stays open, along with the owner decision. The P337 x2 chain moves 13 of 16 reallocs per rep (3 in-place: steps 13–15, OPT-G Large grow-in-span inside the mapping promoted at step 12; step 16 exhausts the span), copying 2,359,232 B per chain; the x1.25 chain moves all 32 steps, all Small, copying 384,352 B. The `rm1` advice oracle activates on both x2 cells (5/5 records each), with advice attempts exactly 1 of the 2 Large ReallocMove moves per chain — the 262,144 B promotion destination sits below the 1 MiB minimum and returns before the attempt counter (`advise_fresh_large` gate before `note_fresh_advice_attempt`), so attempts count only >=1 MiB fresh reservations. Count/bytes only: no cross-arm time comparison, no causality, and no verdict on the #364 <= 1.1 warm-x2/x1.25 criteria is claimed.
   > - **Evidence (P366):** `docs/perf/P366_REALLOC_MOVE_COUNTERS_RESULTS.md`, `docs/perf/P366_REALLOC_MOVE_COUNTERS_RESULTS_summary.csv`, digest `docs/perf/p366/p366_results_digest.py`, generated tables `docs/perf/p366/p366_tables.generated.md`, raw artifacts `docs/perf/p366/results/` (`records.jsonl` / `smoke.json` / `machine.txt` per cell), slot draft `docs/perf/p366/p366_slot.yml`.
   > - **Update (2026-12-10, #364, P405 slot executed, run `48442638932`, HEAD `0377bfb91e4cb9b2dbbb7e6f6e766ca0d23fbcc8`):** the preregistered three-job slot ran and its raw evidence is merged (`docs/perf/p405/results/`, 120 measured records per scenario, 40 paired reps x 3 arms, one host per scenario: AMD EPYC 9V74 for cold x2, Intel Xeon 6975P-C for warm x2 and x1p25; all arms on one bench-internals build per job, so all times include instrumentation overhead and nothing is uninstrumented performance). Slot defect log: run 1 wrote the `jq` verdict output into `raw.jsonl` (artifacts superseded); run 2's validator required the nonexistent root `elapsed_ns` (fixed in the slot YAML to the actual fields `realloc_counters.realloc_wall_ns`, root `ns_per_op`, `peak_rss`) and its data was reduced OFFLINE by the digest, with the embedded PYVAL/PYRED extracted verbatim from the slot YAML and run unchanged on the real records — all pass and agree with the digest exactly. Owner timing criterion (sefer/mi upper 95% bound <= 1.10, primary metric `realloc_wall_ns/ops`, df 39, tcrit 2.022691): warm x2 **NOT met** — 1.1040 [1.0691; 1.1399]: the interval crosses 1.10 and its upper bound 1.1399 exceeds the 1.10 criterion (+10.40 %, numerator = point - 1, denominator = 1); x1p25 **met** — 0.2848 [0.2750; 0.2949] (sefer ~3.5x faster); cold x2 informational 1.5506 [1.4999; 1.6030]. Counter oracle held on every Sefer record (x2: 16 calls, 3 in-place, 13 moves — 11 Small + 2 Large ReallocMove — 2,359,232 B; x1.25: 32 calls, 32 Small moves, 384,352 B; rm1 x2 exactly 1 advice attempt, x1p25 exactly 0, ordinary sefer null; mi counters null). `sefer_rm1/sefer` (flag-choice evidence only): cold 0.5963 [0.5838; 0.6090], warm 0.7534 [0.7256; 0.7823], x1p25 0.9954 [0.9569; 1.0355]. Owner memory rule (ratio > 1.10 AND delta > 64 MiB vs sefer, per scenario, every arm): **no breach anywhere** — largest `mi` 3.93 with +15.6 MiB fails the AND; no win/loss coincides with a violation, so no breach escalation is triggered. The failing-chain candidates reflected by the counters only (no time attribution): the 13 moves per x2 chain (11 Small-class moves and 2 Large ReallocMove moves). The owner GO/NO-GO on the default is untouched and remains open; the slot's warm x2 miss means the preregistered owner goal is not achieved on that chain.
   > - **Evidence (P405):** `docs/perf/P405_REALLOC_TIME_SLOT_RESULTS.md` and `docs/perf/P405_REALLOC_TIME_SLOT_RESULTS_summary.csv`; digest `docs/perf/p405/p405_results_digest.py`, embedded validator/reducer replay helper `docs/perf/p405/p405_embedded_validation.py`, generated tables `docs/perf/p405/p405_tables.generated.md`, raw artifacts `docs/perf/p405/results/` (`raw.jsonl.gz` / `smoke.jsonl` / `machine.txt` / `bin.sha256` per scenario; `status.txt` was empty in every directory and is not copied).
   > - **Historical design/slot state (task #364, superseded by #410 implementation and #381 measurement completion):** the follow-up lead was preregistered as a docs design, `docs/perf/P410_REALLOC_MOVE_THP_MIN_DESIGN.md`: a DEDICATED advice minimum for `ReservationOrigin::ReallocMove` destinations (candidate 1 MiB, working name `huge_page_realloc_move_min_bytes`) while ordinary fresh allocations keep the shipped 8 MiB / `Both` default — isolating the minimum from the origins confounding that P353's `rm1` arm carries. The design is anchored in the observed invariants (explicit origin threading; origin filter before any pin/advice; the CONDITIONAL first-wins below-minimum `MADV_NOHUGEPAGE` pin; write-once first-config tuple separate from the Stage B two-bank seqlock setter; per-origin advice-attempt counters) and proposes NO default change. Two manual-dispatch-only slot drafts are specified in `docs/perf/p410/p410_slot.yml` (not linked from `.github`; at drafting time the judge had not yet implemented `sefer_rmmin1`): a timing slot (3 jobs: realloc_x2_cold / realloc_x2_warm / realloc_x1p25, 40 paired reps x arms sefer/sefer_rmmin1/sefer_rm1/mi; criterion pairs rmmin1/sefer upper <= 1.00 warm, rmmin1/mi context, rm1 evidence-only) and a guard matrix (exactly one job per large/large_dense/wild/phase/vecgrow, 10 paired reps x sefer/sefer_rmmin1/mi, no-regression upper <= 1.00 everywhere unless a scenario is preregistered at <= 1.02 with written justification BEFORE dispatch, dual RSS rule ratio>1.10 AND delta>64 MiB in every job). Capture pipeline corrected against the committed P405/P381 records: the validator/reducer key on the REAL keys `realloc_counters.realloc_wall_ns`, root `ns_per_op` and `peak_rss` (no root `elapsed_ns` exists on any committed record — the P405 run-2 defect), the jq verdict is always discarded and the raw record itself appended (P405 run-1 defect), modeled on the saved fixture `docs/perf/p410/fixture/one.out`. STATUS UNCHANGED: **OPEN** — the owner decision on item 161's default and on adopting/running the P410 slot remains open; nothing here closes 161 or 162.
   > - **Update (2026-12-10, task #381, P410 measurement-only completion, runs A/B/C):** the completed P410 evidence is summarized in `docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md` and `docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS_summary.csv`; raw/source artifacts are in `docs/perf/p410/results/` with a SHA-256/source-copy audit in its README. Runs A/B share slot HEAD `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69`; C is warm-x2-only at `b47bee5076d0a3f6d53230b0148f8862f0d71e8b`; base is `8006a4d6af0750c8dc18bfc0bc71cb5adde7b143`. C differs only in matrix scenario and activation-oracle scope for `grow64/growmix/regrow/wild/phase`. A's warm capture failed because the P371 oracle defect required cursor events in every scenario; the warmed measured chain does not refill, and the first smoke exited before JSON. This was fixed in a separate oracle-fix PR; C supplies the successful warm result. Timing `rmmin1/sefer` meets the upper <= 1.00 criterion on warm x2; cold x2/x1p25 upper flags are informational. The guard criterion applies to all five guard scenarios and passes only where the generated report marks that criterion yes; the owner decision remains open. The warm `rmmin1/mi` upper is slightly over the 1.10 parity reference; P405 comparison is different-host context only. Memory and guard `mi` breaches must be read against `sefer`, not as rmmin1 violations. This is measurement-only: default remains None/off; no code/default decision is made.
   > - **Evidence (P410 completed):** `docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md`, `docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS_summary.csv`, digest `docs/perf/p410/p410_results_digest.py`, source-copy/hash audit and raw records `docs/perf/p410/results/`.
   > - **Update (2026-12-10, task #410 continuation, judge activation — no measurements, no slot dispatch):** the `sefer_rmmin1` arm is now a measured arm in the judge (`examples/g1_wild_judge`): it is added to `telemetry_arm` (fresh-advice snapshot before the timer, `fresh_advice_telemetry` JSON appended — it deliberately still publishes NO `thp_config`, since the arm sets no explicit mode/min/extent/origins knobs), `realloc_diag::advice_applicable` is extended to it (true on the x2 chains, false on x1.25 — the shipped-default minimum it inherits stays 8 MiB for fresh allocations but the rmmin 1 MiB applies to ReallocMove destinations), and the x2 activation oracle now covers it with the rm1 shape (`realloc_advice_applicable=true` and EXACTLY 1 advice attempt per x2 chain, plus the Large ReallocMove-origin move delta; fail-closed exit 2 on mismatch or missing bench-internals conjunction). The slot validator `docs/perf/p410/p410_slot_validator.py` already encoded the rmmin1 oracle (x2 attempts=1/applicable=true; x1.25 attempts=0/applicable=false; ordinary sefer null/false; mi null/false) and needed no change. The `p410_slot.yml` NOTE claiming the judge does not yet implement the arm was removed; the slot remains manual-dispatch-only. STATUS UNCHANGED: **OPEN** — nothing measured; the owner decision on running the P410 slot remains open.
   > - **Update (2026-12-10, task #410, software implementation — no measurements, no slot dispatch, no default change):** the rmmin knob is now IMPLEMENTED end to end under its actual API name `huge_page_realloc_min_bytes` (NOT `huge_page_realloc_move_min_bytes`): `LargeCacheConfig` field + builder `.huge_page_realloc_min_bytes(N)` (part of the write-once first-wins tuple, `crates/core/sefer-policy/src/large_cache_config.rs` / `large_cache_config/thp.rs`), the `ThpTuple` six-word codec format v2 (presence flag in word-0 bit 22, value in `w5`; v1 five-word tuples decode identically, `crates/core/sefer-policy/src/policy/large_thp_runtime/thp_tuple.rs`), `HugePagePolicy` builder/accessor plus the versioned Stage B runtime setter's whole-tuple publication (`crates/core/sefer-policy/src/policy/large_thp_runtime/state/runtime_policy/huge_page_policy.rs` — it DOES carry the value; an earlier draft's "runtime setter is a non-goal" wording was wrong and is removed), and the advice call site (`advise_fresh_large.rs`: `(ReallocMove, Some(min)) -> min`, everything else -> `tuple.min_bytes`, resolved AFTER the origin filter and BEFORE the below-minimum pin decision — `None` is unset/inherits, `Some(0)` is valid, `Alloc` keeps the global minimum, and an origin filter excluding `ReallocMove` makes the knob inert). Tests added: `tests/p410_realloc_move_thp_min.rs`, `tests/p410_realloc_move_thp_min_above_size.rs`. The judge `sefer_rmmin1` arm exists (`examples/g1_wild_judge`, see the activation update above). STATUS UNCHANGED: **OPEN** — nothing is measured, no slot dispatched, no default changed; the owner decision on enabling the lever, the minimum value (1 MiB shipped in tests/judge; other values unmeasured) and the item-161 default all remain open.
   > - **Evidence (P410, #410 pre-measurement state):** `docs/perf/P410_REALLOC_MOVE_THP_MIN_DESIGN.md`, slot draft `docs/perf/p410/p410_slot.yml`, standalone validator/reducer `docs/perf/p410/p410_slot_validator.py` / `p410_slot_reducer.py`, capture fixture `docs/perf/p410/fixture/` (`one.out` derived from P405 warm-x2 records + `README.md`). No measurement at that historical update.

---

### A165

*Back-link: `docs/perf/OPEN_ITEMS.md` — "Recently resolved" trail, item 165 (closed 2026-12-23).*

*Moved verbatim from the `[A]` tier; only the Status line was extended. The missing owner decision named in the card was delegated by the owner on 2026-12-23.*

**Card 165 — [A] P609 — realloc x2 warm gap of sefer against mimalloc through the installed `#[global_allocator]`: cause not established; the P609, P617 and P624 slots have run, none is scheduled.** (Filed 2026-12-19, task #517; `P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md`; underlying evidence `P454_P410_GLOBAL_ALLOCATOR_RESULTS.md`.)

   > **Current state**
   > - **Status:** CLOSED (2026-12-23, task #584) — closed with the cause not established. The installed-allocator `realloc` x2 warm gap against mimalloc was looked at by three slots (P609, P617, P624); no slot is scheduled and none is worth a rerun. Revisit when the realloc path, the logic of a THP knob or the judge workload changes. Status before closing, verbatim: OPEN — the cause is not established. The P609, P617 and P624 slots have all run; the owner closed the P624 line without new dispatches (2026-12-21, task #553, kept below). No slot is scheduled. No recorded owner decision closes this card. Defaults unchanged: `huge_page_realloc_min_bytes` stays opt-in, the default remains None (`docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS.md:41`).
   > - **Current number-or-verdict:**
   >   - P609, warm x2, one host (AMD EPYC 9V74, run `50550668594`): `sefer/mi` 2.8516 [2.7625; 2.9435], `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer_hpbmin1/mi` 1.4602 [1.4139; 1.5081]. Cold x2 on another host (AMD EPYC 7763, run `50550691100`): `sefer/mi` 1.1843 [1.1548; 1.2145]. Both `sefer/mi` upper bounds are above 1.10. Source: `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS_summary.csv`. Criteria C1–C4 did not fire (C5 residual, `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md`).
   >   - P616 readout of the P609 archive: outcome Z, the data cannot split kernel time from user time (`docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md`).
   >   - P617: letter D in all three valid runs; no split letter (`docs/perf/P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_RESULTS.md`).
   >   - P624: D at Xeon 8573C, EPYC 7763 and EPYC 9V45; insufficient data at EPYC 9V74, Xeon 6973P-C and 6975P-C; no X/Y/Z' letter; Job R adequacy not established (`docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_RESULTS.md`). Its closure section says this D is Job W control-anchor noise, not a signal about the allocator, and that `realloc_x2_warm` is not part of the main G1 set.
   > - **Next trigger:** nothing to implement or dispatch — the P609 slot (task #516), the P617 slot and the P624 slot have run. Missing decision (owner): close this card as a side line outside the main G1 set with the cause recorded as not established, or keep it open and name the next question. Revisit when the realloc path, either THP knob's decision logic or the judge workload changes, or when a residual mechanism is proposed. If the line returns, the cheap step is a descriptive read of the 19 collected P624 Job R tasks with no new runs; the terms of any new slot are listed in the P624 report, section "Closure (owner questions answered)".
   > - **Evidence:** `docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS.md`; the P609, P617 and P624 designs and results and the P616 readout in `docs/perf/`; older Update lines are in the archive (pointer below).
   > - **Update (2026-12-21, task #553, P624 P617-v2 balanced-order CPU-class-stratified slot closure — docs-only, NO code, NO measurement, NO dispatch, runtime and defaults unchanged; Status stays OPEN because card 165 carries the wider P609/P616/P617/P619 line; линия P624 закрыта без новых диспатчей):** owner decision 2026-12-21 accepted on the researcher's conclusion (questions go to the researcher, not to the owner): (1) NO dispatches beyond the preregistered early stop — repeats never replace the primary task (`docs/perf/p624/p624_strata.py:188,226-227`), so the two classes whose primary Job W anchor is outside the window (`AMD EPYC 9V74 80-Core Processor`, `Intel(R) Xeon(R) 6973P-C`) can only get D on any new dispatch (once two valid Job W repeats exist the anchor guard at `p624_strata.py:232` passes and D(iv) fires at `p624_slot_analysis.py:202,230`), and `Intel(R) Xeon(R) 6975P-C` has no valid Job W task (`p624_strata.py:210-224`); hosted runners assign CPU classes randomly, so extra dispatches do not target a class; no preregistration amendment is needed. (2) The letter D is NOT redefined (the P617/P624 rule stays frozen): substantively D here is Job W control-anchor noise (control `sefer_control`/`sefer`, window 0.98..1.02 of width 0.0400 from `p624_slot_core.py:79` and `p624_slot_analysis.py:147-150`; computed by the package code from the archived raw records, in 3 of the 5 classes with a Job W anchor the anchor interval is wider than the whole window: 8573C 0.9729 [0.9498; 0.9966] width 0.0469, 7763 0.9814 [0.9602; 1.0030] width 0.0428, 6973P-C 0.9987 [0.9766; 1.0212] width 0.0446; 9V74 0.9818 [0.9633; 1.0008] width 0.0375, 9V45 0.9790 [0.9642; 0.9939] width 0.0297), not a signal about the allocator; D(i) and D(iii) do not fire in the three lettered classes, so no conclusion for or against the THP handles can be drawn from D. (3) Job R adequacy at the preregistered chain count is NOT established: the wall gate needs every arm median repeated-window wall >= 100 ms (`p624_slot_core.py:83`, `p624_slot_analysis.py:160`; minimum median wall 73.8 ms = `mi` at EPYC 9V45) and the absolute CI-width gate needs <= 0.20 (`p624_slot_core.py:84`, `p624_slot_analysis.py:162`; at EPYC 7763 the split interval [3.5607; 4.0412] is unambiguous by sign but its width 0.4805 exceeds the gate). Cheap route if the line returns: a descriptive read of the already-collected 19 Job R tasks with no new runs; any new slot would carry a revised D(iv), R=2048, the rule "interval entirely on one side of 0.50", the outcome "no split" and a stopping rule matching the letter conditions. (4) `realloc_x2_warm` is not part of the main G1 set; the P624 line is a side branch, and the main effort stays on the main-set G1 gaps (grow64, growmix, regrow, wild, phase and the memory gaps grow64/growmix/regrow). Report `docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_RESULTS.md` (+ `_summary.csv`, `docs/perf/p624/results/report.md`) gains one «Closure (owner questions answered)» section outside the GENERATED blocks; all P624 `--check`/`--selftest` checks PASS; no default, threshold or THP-knob change.
   > - **Do not repeat / revisit trigger (design §"Do not repeat"):** do NOT re-run P454's exact 3-arm config as a standalone question (`docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS.md:232`) — the P609 slot's `sefer_hpbmin1` arm and per-rep counter census are what make it a new preregistration, not a repeat; do NOT rerun `phase`; revisit when the realloc path, either THP knob's decision logic, or the judge workload changes, or when C5 fires and a residual mechanism is proposed.
   > - **Older Update lines:** see `docs/perf/OPEN_ITEMS_ARCHIVE.md`, section "Card 165 — superseded Update lines (moved from OPEN_ITEMS.md on 2026-12-22)" (§ A165).

---

### A167

*Back-link: `docs/perf/OPEN_ITEMS.md` — "Recently resolved" trail, item 167 (closed 2026-12-23).*

*Moved verbatim from the `[A]` tier; only the Status line was extended. The missing owner decision named in the card was delegated by the owner on 2026-12-23.*

**Card 167 — [A] P610 — closing the sefer-vs-System peak-RSS gap by configuring the existing memory-return engine: measured, the two tested knob sets close none of the five gaps; follow-up is card 168.** (Filed 2026-12-19, task #520; `P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_DESIGN.md`, PR 612; underlying evidence `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md`.)

   > **Current state**
   > - **Status:** CLOSED (2026-12-23, task #584) — answered. The memory gate is mimalloc, not `System`; the two tested knob sets close none of the five gaps to `System` and are not promoted. Revisit after a change to `production`, to the judge arms or to a knob default. Status before closing, verbatim: OPEN — measured. The P610 slot ran (outcome C for both lean arms) and the owner passed the result to P613 (card 168). The memory gate is mimalloc (owner decision 2026-12-19, `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_DESIGN.md`), so the System comparison is not a gate. This card has no closure rule and no recorded owner decision closes it.
   > - **Current number-or-verdict:**
   >   - P610, one host (AMD EPYC 7763, run `50579209460`): outcome C, neither `sefer_lean_pool` nor `sefer_lean_large` closes `sys` in any of the five scenarios. Ratio / delta MiB against `sys`, lean_pool and lean_large: `growmix` 1.1460 / +156.3 and 1.1461 / +156.4; `regrow` 1.1488 / +80.7 and 1.1487 / +80.7; `large` 25.2882 / +505.2 and 13.2483 / +254.6; `wild` 3.2223 / +79.6 and 3.0053 / +71.8; `phase` 1.5736 / +107.2 and 1.5704 / +106.6. No memory breach against `mi` for any arm (`docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md`).
   >   - P613, another host (Xeon 8573C, run `50606584080`): with the Large cache and the small pool both switched off (`sefer_floor`) the dual rule still breaches against `sys` in `growmix`, `regrow`, `large` and `phase`, not in `wild` (`docs/perf/P613_PEAK_RSS_RETENTION_SHARE_RESULTS.md`, boundary table).
   >   - Against `mi`, shipping build: no memory violation on the five CPU classes with a verdict (`docs/perf/P626_G1_STANDING_CPU_CLASS_RESULTS.md`).
   > - **Next trigger:** nothing to implement or dispatch — the P610 slot (task #521) has run; do not re-run it on the same configuration. Further retention work is card 168. Missing decision (owner): close this card as answered (System is not a gate and the tested knobs do not close the gap), or keep it for another knob set under its own preregistration. Revisit the measurement only after a change to the `production` bundle, to the judge's arm registry or to a knob's default (P610 report, "Do not repeat / revisit trigger").
   > - **Evidence:** `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_DESIGN.md`, `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md` (+ `_summary.csv`, `docs/perf/p610/results/`), `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md`; the P610 results line is kept below, older lines are in the archive.
   > - **Update (2026-12-20, task #521, run 50579209460 — measurement-only, results package; Status stays OPEN):** the P610 slot ran on one host (`runnervmee2he`, AMD EPYC 7763, THP madvise), one job, 1008 records (6 scenarios x 7 rounds x 2 comparators x 3 arm blocks x 4; slot commit `0f2302af607c50f09f67f7cc2f3665c9931b9b98`, tree `2092f1c9be46d9d43c849c86aba971a71960d2a4`, source PR #620 merge `f702d73c0af980e3c6621b612577679803c178b3`, tree `d53265a9b03919e721ad7fa49c667f306c143941` — TWO DISTINCT trees, carrier differing from the source ONLY in `.github/workflows/g1-leafpool-paired.yml`; numbers below verbatim from the GENERATED blocks of `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md`, digest `docs/perf/p610/p610_results_digest.py`, archive + manifest `docs/perf/p610/results/`). ORACLE: features exactly `production internals bench-internals`; payload start 8192 B on 504/504 sefer-family records; lean R26-4 336/336 lean records requested/resolved + conflicts==0; lean R30-8 56/56 `sefer_lean_large` records in large+wild with p381 hits > 0. OUTCOME (design SS4.4 letters, GENERATED `outcome`): **C for BOTH lean arms** — `sefer_lean_pool`: C — closes sys in none; time-guard upper > 1.10 in growmix, wild, phase; `sefer_lean_large`: C — closes sys in none; time-guard upper > 1.10 in growmix, large, wild, phase. Per-scenario vs sys (ratio / delta MiB, lean_pool/lean_large): growmix 1.1460/+156.3 and 1.1461/+156.4 — BREACH; regrow 1.1488/+80.7 and 1.1487/+80.7 — BREACH; large 25.2882/+505.2 and 13.2483/+254.6 — BREACH; wild 3.2223/+79.6 and 3.0053/+71.8 — BREACH; phase 1.5736/+107.2 and 1.5704/+106.6 — BREACH; control grow1k no breach for any arm (1.0008/+0.8); NO mi breach for any arm in any scenario. Descriptive (not causes): `sefer_lean_pool` within ±0.05% of `sefer` in growmix/regrow/large/wild/grow1k, OUTSIDE the band in `phase` (−0.74% vs mi / −0.72% vs sys — GENERATED `lean_vs_sefer_read` block); `sefer_lean_large` −47.65% vs sefer in `large` (551536640 → 288743424 B) at time GM vs mi 2.0222 [1.9943, 2.0504] (vs `sefer` 0.6744 — a time/memory trade-off, description only), −6.79% in `wild`, −0.94% in `phase`; mechanism table: both knobs RESOLVED as requested with conflicts==0 28/28 and R30-8 counters active where exercised (`sefer_lean_large` p381 hits 3022 large / 4450 wild / 1743 phase), yet closed NO sys breach — whether the residual peaks are held outside the two tested knobs is NOT established. Next trigger per design §6 (outcome C repeats across both lean arms for every breaching scenario): the §3.7.1 flag's own design task — not another sweep of the same knobs; NO outcome authorizes a default change; whether to proceed is the owner's decision.
   > - **Older Update lines:** see `docs/perf/OPEN_ITEMS_ARCHIVE.md`, section "Card 167 — superseded Update lines (moved from OPEN_ITEMS.md on 2026-12-22)" (§ A167).

---

### A168

*Back-link: `docs/perf/OPEN_ITEMS.md` — "Recently resolved" trail, item 168 (closed 2026-12-23).*

*Moved verbatim from the `[A]` tier; only the Status line was extended. The missing owner decision named in the card was delegated by the owner on 2026-12-23.*

**Card 168 — [A] P613 — peak-RSS retention share and the §3.7.1 flag worth (design): measured (letter D); the flag shipped as a mandatory explicit choice; the D contradictions are not reconciled.** (Filed 2026-12-20, task #522; `P613_PEAK_RSS_RETENTION_SHARE_DESIGN.md`; underlying evidence `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md` + `P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md`.)

   > **Current state**
   > - **Status:** CLOSED (2026-12-23, task #584) — the flag shipped as the mandatory choice `CachedPayloadDecommit { Keep, Release }`. The letters D of P613 and P619 stay recorded as not reconciled; no reconciliation is ordered. The macOS check of the flag moves to the closing macOS run (task #534). Status before closing, verbatim: OPEN — the P613 slot ran (letter D); the §3.7.1 flag was designed (P619), implemented (task #536) and measured (letter D in three of three runs); it is now the mandatory choice `CachedPayloadDecommit { Keep, Release }` with no default (P623, task #544, owner decision 2026-12-21, kept below). That decision supersedes the 2026-12-20 "default ON" decision and the staged flip plan (`docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_FLAG_DESIGN.md`, "Update 2026-12-21"). Neither D is reconciled and no recorded owner decision closes the card.
   > - **Current number-or-verdict:**
   >   - P613, one host (Xeon 8573C, run `50606584080`): letter D — `sefer_cache_off` is substantial in `large` and `wild`, `sefer_lean_large` only in `large`. `sefer_cache_off` against `sefer` (mi blocks): `large` -72.80% (-382.9 MiB), `wild` -19.26% (-22.2 MiB). `sefer_pool_off` is not substantial in any breaching scenario. Share of the `sefer` peak retained above the floor arm: `large` 72.8091%, `wild` 19.2554%, `phase` 4.1631%, `growmix` 0.0003%, `regrow` -0.0031% (`docs/perf/P613_PEAK_RSS_RETENTION_SHARE_RESULTS.md`).
   >   - P619, three runs: letter D in each. In `large` (run `50677677953`) the `Release` arm's median peak, 114212864 B, is below the `sefer_cache_off` arm's 149977088 B by 6.4841% of the `sefer` baseline. In the verdict run rep2 the time guards fail: on/off in `large`, arm/mi in `growmix` and `wild`. The report gives only a hypothesis for the contradiction (`docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_SLOT_RESULTS.md`).
   > - **Next trigger:** nothing to implement or dispatch — the P613 slot, the flag and the P619 slot are done, and there is no default to flip. Missing decision (owner): close the card with both letters D recorded as not reconciled, or order the reconciliations — for the P613 D, an analysis of its within-run anchors with no slot re-run (P613 report, a HYPOTHESIS, which also places it before further retention work on the `wild` axis); for the P619 D, a new preregistered slot (its report proposes a THP `never` arm, which cannot be added to the frozen P619 slot). The macOS check of the flag is left to the owner at the end of the series (P619 design).
   > - **Evidence:** the P613 and P619 designs and results in `docs/perf/` (+ `_summary.csv`, `docs/perf/p613/`, `docs/perf/p619/`); the P619 results line and the P623 line are kept below, older lines are in the archive.
   > - **Update (2026-12-20, task #541, P619 slot results — measurement-only, THREE CI runs of ONE slot definition per SS8(a); runtime and defaults unchanged, the default `DEFAULT_DECOMMIT_CACHED_PAYLOAD = false` is NOT flipped; Status stays OPEN):** report `docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_SLOT_RESULTS.md` (key numbers in GENERATED blocks; the handful of hand-written prose constants are checked by the digest --check), digest `docs/perf/p619/results/p619_results_digest.md` (from `p619_results_digest.py`), archive + manifest `docs/perf/p619/results/` (tag `archive/p756-p619-slot-run1-20261220`); runs `50677677953` (run1), `50678983706` (rep1), `50680152891` (rep2) — run1's control anchor fell outside [0.98, 1.02] in `regrow`, and rep1's anchors fell outside in `large`, `wild` and `grow1k`, so the SS8(a) control procedure re-dispatched the SAME slot definition TWICE (the second re-dispatch caused by rep1's anchor failures, not only run1's; same commit `19860973ff445b3e3f13fd216f6e625c60446c4e`, same tree). OUTCOME: **letter D (design SS3.4) in ALL THREE runs** — D form (a): the internal contradiction in `large`, where ON (`sefer_decommit_on`) median peak 114,212,864 B sits BELOW the `sefer_cache_off` boundary 149,977,088 B by a gap of 6.4841% of the sefer baseline 551,571,456 B — beyond the 5 bp noise band (`GENERATED:P619:d_keys_large`) — while both arms are "substantial vs sefer" in `large` and `wild`; per the frozen rule D = stop and reconcile before any flag/default conclusion, and this card awaits the OWNER'S DECISION on reconciling the D contradiction (no adjudication of why, no new conclusion about the P613 arms). R26-4 config identity 792/792 and R30-8 counter oracles pass in every run (`GENERATED:P619:oracles_*`); no new dual-rule breach created by ON. No default change.
   > - **Update (2026-12-21, task #544, P623 mandatory explicit choice — implementation; Status stays OPEN):** `decommit_cached_payload` is now a mandatory explicit `CachedPayloadDecommit { Keep, Release }` choice with no default anywhere (including `SeferAlloc::new(choice)`, `AllocCore::new(choice)`, `LargeCacheConfig::new(choice)`, `Profile::to_config(choice)`, `large_dense(choice)`, `SeferConfig::new(choice)`, `SeferDenseConfig::new(choice)`); removed `LargeCacheConfig::DEFAULT` / `impl Default for LargeCacheConfig` / `DEFAULT_DECOMMIT_CACHED_PAYLOAD` / `impl Default for SeferAlloc` / `SeferConfig` / `SeferDenseConfig`; `Keep` = former false (all existing callers migrated mechanically; behavior byte-identical; hot path unchanged), `Release` = former true; `.decommit_cached_payload(bool)` setter remains an explicit override; the staged flip plan in `docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_FLAG_DESIGN.md` §5–§6 is superseded by owner decision 2026-12-21 (see appended update in that design); docs README/CHANGELOG/USER_FLAGS_AUDIT/INTEGRATION updated; `tests/p623_mandatory_decommit_choice.rs` added, p619/p620 tests rewritten; owner decision 2026-12-20 evidence-registry merge policy remains.
   > - **Older Update lines:** see `docs/perf/OPEN_ITEMS_ARCHIVE.md`, section "Card 168 — superseded Update lines (moved from OPEN_ITEMS.md on 2026-12-22)" (§ A168).

---

### A164 — state before P638 (moved 2026-12-23)

*Back-link: `docs/perf/OPEN_ITEMS.md` item 164 (still OPEN). Moved verbatim when the P638 numbers replaced them.*

   > - **Current number-or-verdict:**
   >   - Memory of `production` against `mi`: no violation in any of the seven scenarios on Xeon 8573C, EPYC 7763, EPYC 9V74, Xeon 6975P-C and EPYC 9V45 (P626, 49 valid jobs); the same on the one host of P608.
   >   - Time against `mi`, rule: upper bound of the paired 95 % interval at most 1.10. P627 (24 valid jobs, a different link order in every round) replaces the P626 cells. `production` fails 14 of 28 cells on the four stop classes: `grow64`, `growmix`, `wild` and `phase` on EPYC 7763, 9V74 and 9V45, `regrow` on 9V74 and 9V45; no failure on Xeon 6975P-C or 8573C.
   >   - `production-fast` (compact-bank free lane plus the 64-slot magazine, grouped links and prefetch; opt-in, in main) fails 8 of 28: `grow64` and `wild` on all three AMD classes, `phase` on 9V74 and 6975P-C. No memory violation. The G1 goal is NOT MET for it. Adding `carve-first` leaves 7 of 28.
   >   - Levers on top of `production-fast` (P631, throwaway builds): NO DECISION by the frozen rules of both stages. Post hoc only (Intel host minimum lowered from 3 to 2), no cell is above 1.10 against `mi` for the Large-cache lever alone or for all taken levers together; the first keeps memory after the peak, and the class-record lever in the bundle is a probe that is wrong for frees from another thread.
   >   - Rare slow mode of `production-fast` in `phase` (P632): 140 of 2400 launches against 13 of 2400 of `production`, on five CPU classes; mechanism not established, it can come back with any edit.
   > - **Next trigger:** the levers taken after P631 on post-hoc answers go into `small-lane-batch` and `production-fast` (task #578: no groups for a contiguous run, one-line issue prefetch, bounded retention after the peak), then one confirming series of the P627 type. In that series, reopen P632 if the share of slow launches (above 1.15 x the median) of `production-fast` exceeds that of `production` by more than 5 percentage points (P632 measured 5.3 for the bundle as it was in main and 0.5 for it without groups on contiguous runs). `carve-first` does not join `production-fast`: on top of these levers it leaves `grow64` on EPYC 9V45 above the bound and slows `wild`; the conditional variant (P621, P622) is closed for the same reason (task #560). Speedups that cost memory do not go into `production`; they are switched on by `production-fast`. Do not re-run P608, P626, P627, P631 or P632 on the same build.
