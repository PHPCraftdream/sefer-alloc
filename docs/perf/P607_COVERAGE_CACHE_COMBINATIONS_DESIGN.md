# P607 — Coverage lever (u256k) + cache budget / remaining knobs (design)

- **Date:** 2026-12-18
- **Task:** #498 (parent #363; card 162 in `docs/perf/OPEN_ITEMS.md:322`)
- **Status:** DESIGN — preregistered before any data. No measurements, no dispatch, no code change, no runtime/default change.
- **Base:** origin/main `4ae307623` — all P604/P605/P606 work merged (P606 design, judge, slot-1 + slot-2 result packages, both PRs).
**Allocator layer under test:** **SeferAlloc — the real `#[global_allocator]` at the G1 judge layer** (G1 is the judge that prices allocator behavior for the shipping configuration, and the shipping path installs SeferAlloc as the process global allocator; the judge's dense-config handle `SeferAlloc::with_dense_config`, `src/global/sefer_alloc/core.rs:543-553`, configures that same shipped allocator type, so a verdict at this layer is a verdict about the layer users actually run). P606 measured the same allocator through direct calls; this experiment re-runs the winning arm **in the same slot as the P606 arms** so the machinery stays identical and no cross-slot comparison is attempted.
- All archived numbers below are **derived from archived P606 slot-1 records (manifest sha256-verified)** against `docs/perf/p606/results/manifest.json`, extracted under `.rush/p607_arch/` (nothing there was ever executed). Every such number is labeled "derived from archived records".

---

## 1. Summary

### 1.1 Where P606 left the question (observed, prior data)

- `p606_u256k` (UsablePrefix, minimum 256 KiB on the `sefer_stack_b` base) is the **best P606 arm** on `large_dense`: it beats `sefer` (upper 0.704503) and is the closest arm to `mi`, but its paired arm/`mi` upper bound is **1.1427556064440232** — above the 1.10 parity bound (`P606_SLOT1_COVERAGE_ARMS_RESULTS.md:169`, GENERATED decision block).
- Base `sefer` on `large_dense` sits at vs-`mi` upper **1.3745** in the same slot (GENERATED time block cross-table context; the exact per-cell value is in the GENERATED table of `P606_SLOT1_COVERAGE_ARMS_RESULTS.md:41-78`).
- **Memory violation on `large_dense`** for `p606_u256k`: ratio **1.116363**, delta **226738176 B = 216.234375 MiB** vs `mi` (GENERATED memory block; recomputed from the archives: 2175279104/1948540928 = 1.116363 — derived from archived records) — and violations on the guard scenarios `phase` and `wild` (GENERATED memory block; Appendix A).
- **Time verdicts UNKNOWN on `large` and `wild`**: the `sefer_control` anchor fell outside the [0.98, 1.02] window on both scenarios (GENERATED verdicts block; the control CI rows are printed in the GENERATED time table). P606 accepted this silently; §8(a) below pre-registers a procedure for it instead.
- **Slot 2 (mechanism, one host): H1 CONFIRMED** — rule (c) pass for `p606_u256k` (class-`none` median 3264 KiB, share 0.0016 vs base 562132 KiB, 0.2829) with `p606_p256k` in band; the flag-less residual vanished under the coverage lever (`P606_SLOT2_MECHANISM_RESULTS.md`, GENERATED `decision_table`).

### 1.2 Experiment question

The remaining knob families reachable through **existing user handles only** are the **Large-cache budget/headroom/decay knobs** (`LargeCacheConfig`) and the seven **`huge_page_*` THP knobs**. Question: can a one- or two-knob adjustment layered on `p606_u256k` (a) close the residual time gap to parity (≤ 1.10) on `large_dense`, and (b) pull the memory violation under the both-conditions rule — and what is the guard-scenario price under the owner flag rule?

### 1.3 What is preregistered

One slot, P606 slot-1 machinery re-used with a new arm list: base judges `sefer`, `sefer_control`, `p606_u256k` (re-run in the same slot), `mi`, plus up to six new arms. All decision rules are fixed in §8 before data. All predictions are **derived, not measured**.

---

## 2. Prior art

| ID | What it established | Date |
|---|---|---|
| P600 / P601 | Replication machinery: paired 95% CI judge, control-window discipline, stack arms; P601 replicate — no arm reaches `mi` parity (uppers 1.387735–1.558390 Intel), single breach `large`×stack_b (`P601_REPLICATE_RESULTS.md:23-26`). | 2026-12 |
| P603 | Host variability / threshold-reachability lesson: thresholds must be demonstrably reachable and rejectable; never pool hosts. | 2026-12 |
| P604 | Diagnostic slot machinery (smaps cross-table) + judge layers; none-dominant trigger pointed at the coverage lever. | 2026-12 |
| P605 | Code reading of the flag-less producers; §5 proposes `huge_page_cover_whole_span` (not implemented; largely superseded by P606's composition of existing handles) (`P605_LARGE_ADVICE_COVERAGE_CODE_READING.md:85-89`). | 2026-12 |
| P606 design | Coverage arms, decision rules, 1000-line budget discipline (`P606_COVERAGE_LEVER_ARMS_DESIGN.md`). | 2026-12 |
| P606 slot 1 | u256k best arm, upper vs mi 1.1428, memory breach large_dense + guards, UNKNOWN on large/wild (`P606_SLOT1_COVERAGE_ARMS_RESULTS.md`). | 2026-12-18 |
| P606 slot 2 | H1 CONFIRMED on one host — coverage erased the flag-less residual (`P606_SLOT2_MECHANISM_RESULTS.md`). | 2026-12-18 |
| P316 | Owner rejected lowering the minimum globally as a DEFAULT: 0/36 cells, memory violated in 21 (`P316_LOWER_THP_MINIMUM_PRICE.md:7`). | 2026-12 |
| P344 | NO-GO: single uniform advice on the raw small segment — time at the noise floor, VMA collapse (`P344_VMA_UNIFORM_ADVICE_NO_GO.md:1,9`). | 2026-12 |
| P415 | THP size thresholds: dense win at ~unchanged dense RSS but sparse-`large` RSS violations — lever stays a flag. | 2026-12 |
| Card 162 | Dense Large-block gap card, OPEN; per-cell RSS owner rule ≤ +10% ratio OR ≤ +64 MiB delta (`docs/perf/OPEN_ITEMS.md:322`). | 2026-12-08 |
| R26-4 / R30-8 | Evidence rules: derived arithmetic is never reported as measurement; release-stride/idle-release evidence quoted only from its own oracle lines (`alloc_core_large_idle.rs:54-56` for R30-8's stride). | standing |
| CLAUDE.md owner rule | "try everything; a lever that wins on one parameter and loses on another goes under a user flag without changing defaults" (2026-12-16). | standing |

---

## 3. Owner goal and decision framework

Per scenario, worded as in P606/P601:

- **Parity:** the upper bound of the paired 95% CI of the ratio arm/`mi` ≤ **1.10**.
- **Memory violation:** median peak-RSS ratio > 1.10 **AND** delta > 64 MiB — **both conditions**; bytes compared exactly, MiB display only.
- **Owner rule:** *"try everything; a lever that wins on one parameter and loses on another goes under a user flag without changing defaults."* Any arm that reaches parity while violating memory on a guard scenario is documented as a user flag with its price, never a default.

---

## 4. Established state (from GENERATED blocks only)

Everything in this section is read from the six GENERATED blocks of `P606_SLOT1_COVERAGE_ARMS_RESULTS.md` and the GENERATED blocks of `P606_SLOT2_MECHANISM_RESULTS.md`, plus archive recomputation labeled "derived from archived records".

- **Best arm:** `p606_u256k`, large_dense geomean ratio vs `sefer` 0.693418, interval [0.682507, 0.704503] — "win >=5%"; vs `mi` upper **1.1427556064440232** → no parity (GENERATED decision block `:169`).
- **Base gap:** `sefer` vs `mi` upper **1.3745** on large_dense (GENERATED time-table context).
- **Memory violations:** large_dense `p606_u256k` ratio 1.116363 / +216.234375 MiB (breach — both parts hold); `p606_u1m` 1.105276 / +195.630859 MiB; wild `p606_u256k` 2.621634 / +687.316406 MiB; phase `p606_u256k` 1.816505 / +446.408203 MiB; large `sefer_stack_b` 1.262628 / +335.435547 MiB (GENERATED memory block).
- **Time UNKNOWN on large and wild:** every large/wild row including `sefer_control` is UNKNOWN (control CI outside [0.98, 1.02]; GENERATED verdicts block).
- **Mechanism:** slot 2 H1_CONFIRMED on one host — for `p606_u256k` the flag-less residual vanished (rule (c) pass; `P606_SLOT2_MECHANISM_RESULTS.md` GENERATED `decision_table`).
- **Activation arithmetic (derived from archived records):** the residual time gap to `mi` on large_dense sits in kernel time (median kernel_ms `p606_u256k` 225 vs `mi` 195, and `sefer` 390), consistent with zeroing/fault work over the excess resident memory (+216 MiB).

### 4.1 Archive-derived median table (large_dense, host Intel Xeon 6975P-C, AWS; n=20 clean reps; `sefer` n=40 pooling `sefer_control`)

| arm | ns_per_op | faults | kernel_ms | user_ms | peak_rss MiB | anon_huge_peak MiB | end_rss MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| sefer (n=40) | 49605.9 | 204599.0 | 390 | 140 | 1960.9 | 1198.0 | 601.5 |
| sefer_stack_b | 40691.3 | 147650.5 | 300 | 130 | 2000.8 | 1424.5 | 1954.8 |
| p606_u256k | 33823.4 | 2547.5 | 225 | 120 | 2074.4 | 2067.4 | 2030.1 |
| mi | 30723.6 | 1614.5 | 195 | 120 | 1858.0 | 1853.6 | 1858.0 |

Every number above: **derived from archived records** (spot-recomputed in this worktree from `.rush/p607_arch/large_dense/clean.jsonl`: `p606_u256k` peak_rss median 2175279104 B, faults median 2547.5, ns_per_op median 33823.44, `mi` peak_rss median 1948540928 B — all match).

### 4.2 Guard peak RSS (derived from archived records)

| scenario | host | sefer MiB | sefer_stack_b MiB | p606_u256k MiB | mi MiB |
|---|---|---:|---:|---:|---:|
| large | AMD EPYC 9V74, Azure | 521.7 | 1612.7 | 1296.7 | 1277.0 |
| wild | AMD EPYC 7763, Azure | 113.7 | 348.6 | 1111.2 | 423.9 |
| phase | Xeon Platinum 8573C, Azure | 296.2 | 468.8 | 993.2 | 546.7 |

Full per-scenario arm tables: Appendix A.

---

## 5. Hypotheses (all derived, not measured)

### HA — the residual time gap lives in kernel time over excess resident memory; a smaller retained cache reduces BOTH memory and time

**Statement:** after coverage (u256k), the remaining large_dense gap to `mi` (upper 1.1428) is dominated by kernel_ms — zeroing and page-fault work on the ~+217 MiB of excess resident memory relative to `mi` (AnonHugePages-backed cache retention above what `mi` keeps). Lowering the cache budget/headroom from the 2 GiB scale (`p606_stack.rs:117-119`: `budget_bytes(2<<30).headroom_bytes(2<<30)`) toward ~256 MiB–1 GiB forces the allocator to keep fewer cached reservations resident, shrinking peak RSS toward `mi`'s 1858 MiB and with it the fault/zeroing load.
- **Confirms HA:** peak-RSS ratio vs `mi` falls below 1.10 or delta below 64 MiB **and** the paired vs-`mi` upper drops to ≤ 1.10, with kernel_ms moving toward `mi`'s 195 ms median.
- **Refutes HA:** memory falls (budget binds, fewer residents) but time does not improve — the gap is not resident-memory-driven; or memory does not move at all, meaning the excess is not cache-held (then HC is the live explanation).

### HB — too small a cache returns refaults and worsens time (time/memory trade-off axis)

**Statement:** below some budget the cache can no longer absorb the replacement churn of `large_dense` (5000·scale free/alloc rounds over a 1 GiB live set, `scenarios.rs:615-647`); freed mappings are released instead of cached (`alloc_core_large.rs:925-942` admission refusal) and replacements pay fresh-mapping + fault cost, worsening ns_per_op even as RSS falls.
- **Confirms HB:** a budget arm shows RSS improving but time ratio vs `mi` worsening monotonically as the budget shrinks (e.g. 512 MiB worse than 1 GiB), with faults rising.
- **Refutes HB:** the smallest budget arm shows no time degradation relative to the larger budgets — the trade-off edge is not reached at the tested budgets.

### HC — on wild/phase the dominant peak-RSS contributor is the coverage itself, not the cache, so guards need a different knob

**Statement:** on wild, `p606_u256k` peak RSS is 1111.2 MiB vs `sefer_stack_b` 348.6 MiB and `mi` 423.9 (derived from archived records) — coverage's full-span advice makes the 1%-tail (1–4 MiB) wild allocations huge-backed and resident, far above what any cache budget could explain; the cache knobs cannot fix a guard violation whose producer is the coverage advice geometry.
- **Confirms HC:** a guard-oriented arm (huge_page_* cap, §6 arm G1) cuts wild/phase peak RSS without touching large_dense behavior, while budget arms leave wild RSS ~unchanged.
- **Refutes HC:** budget arms move wild/phase RSS substantially — the guard excess is cache-held after all.

---

## 6. Knob semantics (verified, file:line)

### 6.1 Cache knobs — `crates/core/sefer-policy/src/large_cache_config.rs`

- **`budget_bytes`** — field `large_cache_config.rs:250` (`pub budget_bytes: Option<usize>`); builder `:458-460`; resolver `resolved_budget_bytes` `:849-856`: under the default chain an unset value resolves to `Some(DEFAULT_EXTENDED_BUDGET_BYTES)` — a **finite 256 MiB default** (`:99`, `:198`) — while only an explicit huge value keeps "unlimited" semantics. Allocator side: `lifecycle.rs:231` publishes it; the admission pre-check refuses to cache when `large_cache_used_bytes + usable_size` would exceed the budget (`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs:934-942`), releasing the mapping instead.
- **`headroom_bytes`** — field `:258`, builder `:482-484`; decay target: `run_decay_step` computes `excess = used − headroom` (`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache.rs:975`, non-adaptive branch).
- **`decay_interval_ms`** — field `:264`, builder `:517-519`; default `DEFAULT_DECAY_INTERVAL_MS = 1000` ms (`:102`); explicit 0 clamped to the default interval under `IdleRelease` at resolution (`:879-891`).
- **`decay_rate_percent`** — field `:274`, builder `:539-541`; clamped to [1, 100] (`:902-915`); release math `release = excess * rate_bp / 10_000` with FIFO `evict_at_least` (`alloc_core_large_cache.rs:978-992`).
- **`release_after_idle`** — builder `:586-588`; `IdleRelease` runtime releases EXACTLY ONE FIFO-oldest whole cached reservation per qualifying quiet interval, ignoring headroom (`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_idle.rs:24-33`).

### 6.2 The seven `huge_page_*` knobs

Field decls `large_cache_config.rs:308-351`; builders in `crates/core/sefer-policy/src/large_cache_config/thp.rs:42-141`; tuple resolver `resolved_thp_tuple` `thp.rs:170-198`; no numeric clamping (clamping lives in the advice-time geometry). `huge_page_budget_bytes` bounds ADVISED bytes, not RSS; `0` = unlimited (eligibility `let budgeted = tuple.budget_bytes != 0`, `advise_fresh_large.rs:237`). Publication rule: first explicit config wins whole, later configs ignored (`thp.rs:34-39`).

### 6.3 Activation handle

`SeferAlloc::with_dense_config` (`src/global/sefer_alloc/core.rs:543-553`) takes `SeferDenseConfig` (`src/global/sefer_alloc/sefer_config.rs:151-163`: `large_cache: LargeCacheConfig` `:154`, `prefault_fresh_large` `:158`, `prefer_used_large_prefix` `:162`), feature `large-dense-levers`, first-config-wins process-wide. The P606 stack builds its static allocators exactly this way (`p606_stack.rs:76-101`); new P607 arms are one-or-two-setter deltas on `P606::CONFIG_U256K` in a new stack file.

### 6.4 CRITICAL activation arithmetic (R29-16 warning)

Per-record walls (kernel_ms + user_ms medians, derived from archived records): large 40–150 ms, large_dense 315–530 ms, wild 170–360 ms, phase 570–785 ms. **Every per-record window is below the 1000 ms default `decay_interval_ms`** (`large_cache_config.rs:102`), and the interval gate refreshes and returns when elapsed < interval (`alloc_core_large_idle.rs:24-29`). Therefore **decay and idle-release arms CANNOT tick within the measured window at defaults** — any decay/`release_after_idle` arm would be empty-by-construction or require an activation oracle (e.g. an interval low enough to fire within ~300 ms, which changes shipped-semantics knobs mid-experiment). **Rule: such arms are dropped.** The `huge_page_*` knobs act per fresh allocation (first Large request of the run) and activate immediately; `budget_bytes`/`headroom_bytes` act at admission/decay-decision time and activate within the first records. **All P607 arms use budget/headroom/huge_page_* knobs only.**

---

## 7. Arms

One slot. Base judges: `sefer`, `sefer_control`, `p606_u256k` (**RE-RUN in the same slot** — hosts differ across runs; no cross-slot comparison is valid), `mi`. New arms (all deltas on `P606::CONFIG_U256K`, all existing user knobs, no new runtime code):

| # | Arm | Knob values (delta on u256k) | Tests | Prediction (derived, not measured) | Refutation condition |
|---|---|---|---|---|---|
| 1 | `p607_b1g` | `budget_bytes(1<<30)`, headroom stays 2 GiB | HA | RSS delta order-of-magnitude: cache residency above 1 GiB becomes unadmittable; large_dense excess vs mi (~+216 MiB) is cache-held, so peak RSS falls tens–~200 MiB toward 1858 MiB; faults fall slightly with smaller resident set; time ratio improves or stays flat | RSS does not move ⇒ excess is not cache-held (HA refuted) |
| 2 | `p607_b512m` | `budget_bytes(512<<20)` | HA + HB edge probe | Larger forced eviction; RSS closer to mi (order ~100–300 MiB down from u256k's 2074 MiB); time flat-to-better if HB's edge not reached | Time worsens materially while RSS falls less than arm 1 ⇒ HB edge near; attribution confused |
| 3 | `p607_b256m` | `budget_bytes(256<<20)` | HB | At/below the 256 MiB default budget; cache holds ≤ 256 MiB, replacements partially thrash (admission refusal releases instead of caching, `alloc_core_large.rs:934-942`): RSS down further (~1.9 GiB scale), faults UP, ns_per_op up — the HB trade-off curve point | No fault/time rise ⇒ HB not reached even at 256 MiB |
| 4 | `p607_h512m` | `headroom_bytes(512<<20)`, budget stays 2 GiB | HA (decay side) | Decay target 512 MiB ⇒ `excess = used − headroom` positive above 512 MiB, but ticks need ≥ 1 s wall: with per-record walls 315–530 ms and ~6.9 s summed per rep sequence, only a few ticks per run can fire — prediction: SMALL RSS effect (tens of MiB), possibly none; this arm measures how much of the excess is reachable via decay at all | Zero RSS movement ⇒ decay is inert in this window (expected); the budget, not headroom, is the operative knob |
| 5 | `p607_thp_cap` (guard-oriented) | `huge_page_budget_bytes(1<<30)` on the u256k tuple (advised-bytes cap; was unlimited/0) | HC | Coverage advice stops after 1 GiB of advised bytes ⇒ wild/phase peak RSS falls by the coverage-advised excess (wild: order ~500–700 MiB down from 1111 MiB toward stack_b's ~349 MiB); large_dense barely moves early (advice budget ≥ live set scale) but late-run advice is refused — time/RSS effect on large_dense is the measured unknown | Wild/phase RSS unchanged ⇒ guard excess is not advised-byte-driven (HC refuted) |
| 6 | `p607_b1g_cap` (two-factor) | `budget_bytes(1<<30)` + `huge_page_budget_bytes(1<<30)` | HA + HC interaction | Both levers at once: large_dense RSS falls (budget) and guard RSS falls (advice cap) in the same arm; prediction: large_dense ≤ arm 1's RSS with ~arm 1's time; wild/phase materially below u256k | Effects do not compose (guard RSS unchanged, or large_dense worse than arm 1) ⇒ the two knobs interact adversely |

Arms 1–3 form the budget dose-response; arm 4 isolates the decay-side knob (expected near-inert per §6.4, kept to make that falsifiable); arm 5 tests HC directly; arm 6 tests composition. **Scenarios:** `large_dense` primary; `large`, `wild`, `phase` as guards — `p606_u256k` violated memory on `wild` and `phase`, so under the owner rule the flag's price must be documented. Hosts differ per scenario — **never merge**.

---

## 8. Pre-registered decision rules (fixed before data)

### (a) Time — P606 slot-1 definitions verbatim

Parity iff the upper bound of the paired 95% CI of the arm/`mi` ratio ≤ **1.10**; dense-win iff upper ≤ 0.95; guards "price, remains flag" if the guard upper vs `sefer` > 1.00. `sefer_control` window **[0.98, 1.02]** (control CI must sit inside the window). **If the control falls outside the window on a scenario, that scenario's time verdicts are UNKNOWN — and, unlike P606, this is NOT accepted silently:** pre-registered procedure — (i) the affected scenario is re-dispatched up to **two additional repeats** within the same slot definition (same commit, same arm list) before any verdict is written; (ii) if the control still fails, the decision order is: report UNKNOWN, treat no time verdict on that scenario as decided, and let the memory rule alone decide the flag/default question for that scenario; (iii) control-failure events are recorded in the results doc as a first-class outcome, never folded into prose.

### (b) Memory violation

Median peak-RSS **ratio > 1.10 AND delta > 64 MiB** — both conditions; bytes exact, MiB display only.

### (c) Winner

"Winner" = time parity AND no memory violation on `large_dense`. Guard price is recorded separately per scenario and goes verbatim into the flag description; it never blocks the large_dense winner decision.

### (d) Outcome table (every arm)

| Observation | Verdict | Next step |
|---|---|---|
| Time parity AND no memory violation on large_dense | PARITY without memory price | winner; second-host replicate before any default discussion |
| Time parity but guard memory price (wild/phase/large violation) | PARITY with guard price | **user flag** — named, README-documented, no default change; price recorded in the flag description |
| Improvement (upper ≤ 0.95 vs sefer) without parity | partial | next lever / kernel_ms analysis: if kernel_ms still dominates, the gap is not cache-addressable — escalate to a fault-path diagnostic |
| No effect (≈ u256k baseline within CI) | HA refuted | HB/HC status decided by arms 3 and 5 respectively; if both also inert, the residual gap needs a new diagnostic, not another cache arm |

### (e) P603 lesson — threshold reachability

Selftests with controls are pre-registered so the thresholds (1.10 parity, [0.98, 1.02] control, 1.10 + 64 MiB memory) are demonstrably **reachable and rejectable** on synthetic fixtures before dispatch: a pass fixture (ratio 1.05, control 1.00, delta 10 MiB) and a fail fixture (ratio 1.15, control 1.03, delta 128 MiB) must each produce the mechanically correct verdict; the fixture generator must produce records in the **real record shape** (no `p600_stack`/`thp_config` fields for the new arms — P606 errata E5/E8) so the selftests are not vacuous. Fail-closed: a failing selftest blocks dispatch.

---

## 9. Slot design

**One slot**, re-using the P606 slot-1 machinery unchanged except arm lists: `docs/perf/p606/p606_slot1.yml` (new `--arms` line), `p606_s1_digest.py`, `p606_digest_rules.py`, `p606_s1_tools.py` (new arm lists at the hardcoded spots the fact sheet lists). Clean reps n=20, diag n=5, paired 95% t on same-repetition log ratios, ABBA discipline, per-scenario hosts never pooled. **No P604-style mechanism slot** — H1 is already confirmed on one host (`P606_SLOT2_MECHANISM_RESULTS.md`), and re-running slot 2 without a new question is on the do-not-repeat list.

Files to change (judge `examples/g1_wild_judge/`):

- `arm.rs` — new enum variants + `select_arm` strings + availability gate. Currently **763 lines**; ~6 one/two-line variants + matches ≈ +25 → **~788 ≤ 1000** (headroom 237).
- `thp.rs` — nothing beyond the existing `#[path]` include (`thp.rs:169-170`). Currently **900 lines**; headroom 100.
- `dispatch.rs` — route the new arms to the new stack. Currently **562 lines**; ≈ +12 → **~574** (headroom 426).
- `p429_diag.rs` — arm list for diag machinery if it hardcodes arms. Currently **563 lines**; headroom 437.
- **NEW `p607_stack.rs`** — wired via `#[path = "p607_stack.rs"] pub(super) mod p607_stack;` from a NON-enabled file exactly as `p606_stack.rs` is done (`thp.rs:169-170`; contract documented `p606_stack.rs:33-36`) so `enabled.rs` — **exactly 1000 lines** — MUST NOT be touched.
- `scenarios.rs` (**863 lines**) — NOT touched (headroom 137, but no change needed).
- Digest arm lists: `p606_digest_rules.py` `ARMS`/`CONTROL_WINDOW`, `p606_s1_tools.py` arm/`CACHE_ARMS`/expected maps, `p606_slot1.yml` `--arms` line (copied into a `p607_slot1.yml`; the P606 files stay frozen).

**Pitfalls from P606 (design Appendix D E1–E9), carried forward:**

- **E1** — the machinery hard-requires the `sefer`/`sefer_control` pair; the `--arms` list must include `sefer_control` from day one.
- **E5/E8** — records use the REAL shape: the new arms carry NO `p600_stack` field and NO `thp_config` field (`enabled.rs:640-655` hardcoded list predates the new arms; enabled.rs is deliberately not grown); validators/fixtures aligned to the real shape.
- **E7** — the `phase_advice_free` phase oracle: "exactly 0 advised bytes in phase" must NOT be enforced for arms whose THP minimum is lowered; the P606 fix (no phase constraint for coverage arms, recorded descriptively) applies.
- **E2/E6** — oracle/denominator scopes as implemented and frozen in the P606 digest files.
- **E9** — attempt-1 infrastructure failures contribute no data; verdicts come only from a clean re-dispatch.
- **Cross-platform gate:** Linux-only `#[cfg(target_os = "linux")]` blocks do not compile on Windows; the implementation MUST be cross-checked with `scripts/p2963-linux-clippy-wt.sh` + **all eight** CI-clippy steps + `rustfmt --check --edition 2021` (**2021, not 2024**).

---

## 10. Confounds and do-not-repeat

- **P316:** global minimum reduction was rejected as a DEFAULT; here everything is user-flag only, defaults untouched.
- **P344:** NO-GO for single uniform advice on the raw small segment; not retested.
- **P606 slot-2 lesson:** do not re-run a diagnostic slot on the same host without a new question; the four P606 arms are already measured — only `p606_u256k` is re-run here, inside the same slot as its comparators.
- **Hosts differ per scenario** (four host/CPU classes in P606 slot 1) — never merge, never compare across scenarios.
- **Host THP mode `madvise`:** under `always` behavior differs fundamentally and is NOT established here (P316's always-mode regression stands as prior art only).
- **Sample size:** n=20 clean reps; intervals are wide relative to small true effects; UNKNOWN verdicts must remain reportable.
- **What is NOT established by this experiment:** causality of any time change (pairing only); behavior under THP `always`; decay-tick counts at runtime (only the wall-arithmetic bound of §6.4); guard-scenario mechanisms beyond the HC test; any default-change claim.

### If existing knobs are insufficient

The residual knob candidate is **`huge_page_cover_whole_span`** (P605 §5, `P605_LARGE_ADVICE_COVERAGE_CODE_READING.md:85-89`): an opt-in flag extending advice from `[0, given)` to the whole flag-less extent (advise below-min mappings too; sites `advise_fresh_large.rs:229-233` and `:181-189`). P606 already achieved both coverages **without** new runtime code by composing existing handles, so this candidate is **described here minimally and NOT implemented**; it becomes relevant only if every P607 arm is inert AND the fault-path analysis points at advice geometry.

---

## 11. Implementation plan (not executed)

1. Create `examples/g1_wild_judge/p607_stack.rs` (P607 configs: u256k deltas per §7) and wire it from `thp.rs` via `#[path]` under the existing cfg gate; `enabled.rs` untouched.
2. Add arm variants/gate in `arm.rs`, dispatch routes in `dispatch.rs`, diag arm list in `p429_diag.rs` if needed.
3. Copy the slot package to `docs/perf/p607/`: `p607_slot1.yml` (new `--arms` list incl. `sefer_control`), updated arm lists in the copied digest/tools/rules files; selftest fixtures per §8(e).
4. Gates: `scripts/p2963-linux-clippy-wt.sh`, all eight CI-clippy steps, `rustfmt --check --edition 2021`; `wc -l` assertion: arm.rs ≤ 1000, thp.rs ≤ 1000, dispatch.rs ≤ 1000, p429_diag.rs ≤ 1000, p607_stack.rs ≤ 1000, `enabled.rs == 1000`.
5. Dispatch the single slot; digest; write results doc with the frozen rules verbatim.
6. Estimate: **2 rush rounds** (round 1: implementation + selftests + gates; round 2: slot dispatch + digest + results). **No runtime defaults change; no Cargo.toml, no `.github`, no product crates touched.**

---

## Appendix A — Archive-derived medians (all four scenarios, all P606 slot-1 arms)

All numbers **derived from archived records** (`docs/perf/p606/results/*.tar.gz`, sha256-verified against `manifest.json`; extracted to `.rush/p607_arch/`, nothing executed). n=20 clean reps per arm; `sefer` n=40 (pools `sefer_control`). RSS fields in MiB = bytes/2^20.

### large_dense — host Intel Xeon 6975P-C (AWS)

| arm | ns_per_op | faults | kernel_ms | user_ms | peak_rss | anon_huge_peak | end_rss |
|---|---:|---:|---:|---:|---:|---:|---:|
| sefer (n=40) | 49605.9 | 204599.0 | 390 | 140 | 1960.9 | 1198.0 | 601.5 |
| sefer_stack_b | 40691.3 | 147650.5 | 300 | 130 | 2000.8 | 1424.5 | 1954.8 |
| p606_u2 | 37551.1 | 67684.5 | 265 | 120 | 2040.0 | 1774.9 | 1996.1 |
| p606_u1m | 36120.9 | 44916.5 | 255 | 120 | 2053.4 | 1878.2 | 2009.0 |
| p606_u256k | 33823.4 | 2547.5 | 225 | 120 | 2074.4 | 2067.4 | 2030.1 |
| p606_p256k | 42567.4 | 147650.0 | 330 | 130 | 2000.8 | 1424.5 | 1954.5 |
| mi | 30723.6 | 1614.5 | 195 | 120 | 1858.0 | 1853.6 | 1858.0 |

### large — host AMD EPYC 9V74 (Azure)

| arm | ns_per_op | faults | kernel_ms | user_ms | peak_rss | anon_huge_peak | end_rss |
|---|---:|---:|---:|---:|---:|---:|---:|
| sefer (n=40) | 3401.8 | 4888.5 | 40 | 0 | 521.7 | 489.9 | 175.5 |
| sefer_stack_b | 11751.6 | 51315.5 | 150 | 0 | 1612.7 | 1424.5 | 1553.9 |
| p606_u256k | 5084.6 | 1476.0 | 50 | 0 | 1296.7 | 1292.7 | 1215.7 |
| mi | 5259.5 | 1322.5 | 50 | 0 | 1277.0 | 1273.2 | 1277.0 |

### wild — host AMD EPYC 7763 (Azure)

| arm | ns_per_op | faults | kernel_ms | user_ms | peak_rss | anon_huge_peak | end_rss |
|---|---:|---:|---:|---:|---:|---:|---:|
| sefer (n=40) | 24.1 | 7760.5 | 50 | 180 | 113.7 | 86.0 | 96.0 |
| sefer_stack_b | 32.6 | 53585.5 | 170 | 190 | 348.6 | 144.0 | 324.6 |
| p606_u256k | 29.2 | 2294.5 | 70 | 180 | 1111.2 | 1105.2 | 1035.4 |
| mi | 19.7 | 1249.5 | 30 | 140 | 423.9 | 419.0 | 423.1 |

### phase — host Xeon Platinum 8573C (Azure)

| arm | ns_per_op | faults | kernel_ms | user_ms | peak_rss | anon_huge_peak | end_rss |
|---|---:|---:|---:|---:|---:|---:|---:|
| sefer (n=40) | 16.4 | 7015.0 | 60 | 540 | 296.2 | 278.0 | 292.9 |
| sefer_stack_b | 19.4 | 99834.5 | 170 | 550 | 468.8 | 278.0 | 419.7 |
| p606_u256k | 21.6 | 3132.5 | 230 | 550 | 993.2 | 985.2 | 793.3 |
| mi | 15.8 | 1315.0 | 60 | 510 | 546.7 | 542.0 | 546.1 |

### Archive integrity statement

The four slot-1 archives (`p606-slot1-large_dense.tar.gz`, `p606-slot1-large.tar.gz`, `p606-slot1-wild.tar.gz`, `p606-slot1-phase.tar.gz`) were verified against `docs/perf/p606/results/manifest.json` `archive_sha256` before extraction (member names validated; no archive member was ever executed). Provenance rule: **every number in §4 and this Appendix is "derived from archived records"** — an observation of prior measurement, not a new measurement and not a claim of this experiment. Spot recomputation in this worktree confirmed: `p606_u256k` large_dense peak_rss median 2175279104 B (= 2074.4 MiB), faults median 2547.5, ns_per_op median 33823.44; `mi` large_dense peak_rss median 1948540928 B (= 1858.0 MiB); wild `p606_u256k` peak_rss median 1165133824 B (= 1111.2 MiB).

---

*Observations (§4, Appendix A) are separated from conclusions; every hypothesis in §5 is marked as a hypothesis; every prediction is "derived, not measured"; every file:line citation was read in this worktree before being written; archived numbers carry the "derived from archived records" provenance label. No runtime defaults change.*
