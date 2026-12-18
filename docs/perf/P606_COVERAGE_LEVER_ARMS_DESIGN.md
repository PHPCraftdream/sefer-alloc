# P606 — Cover the flag-less extents with advice (lever arms design)

- **Date:** 2026-12-18
- **Task:** #492 (parent #363; card 162 in `docs/perf/OPEN_ITEMS.md`)
- **Status:** DESIGN — preregistered before any data. No measurements, no dispatch, no code change, no runtime/default change.
- **Allocator layer under test:** **SeferAlloc** — the fresh-Large advice path inside the SeferAlloc allocator (`sefer-alloc-core` alloc_core `advise_fresh_large`) — `large_thp_runtime` / `advise_fresh_large` (policy tuple levers in `sefer-policy` `large_cache_config/thp.rs`; pure geometry `ThpAdvice` in `large_thp_runtime/thp_advice.rs`; execution in `advise_fresh_large.rs`). Judge/diagnostic harness layers only; no allocator runtime code under test is changed.

---

## 0. Summary

### 0.1 Why this experiment exists

P604 localized the residual non-THP resident-set of the thp arms on `large_dense` to the **no-flag VMA class**:

- class `none` carries **100.00%** of the non-THP Rss on all four thp arms (`sefer_thp2`, `sefer_thp2_cache2g`, `sefer_thp2_cache2g_prefix`, `sefer_stack_b`);
- the class-`none` medians are **542568 / 562160 / 544940 / 562144 KiB** respectively;
- `nh` is 0.00% and `hg` sits at the 20 KiB (≈ 0%) level on every thp arm; THPeligible = 0;
- `sefer` without the lever is nh-dominant (74.18%); `mi` carries only 320 KiB;
- the preregistered §8 rule fired **none-dominant TRIGGERED** (4/4 thp arms ≥ MIN_ARMS = 2).

All of the above is read from the GENERATED cross-table of `P604_DENSE_THP_VMA_DETAIL_RESULTS.md:96-159`. P604's preregistered next step for the triggered outcome is the candidate lever **"cover no-flag extents with advice"** (`P604_DENSE_THP_VMA_DETAIL_RESULTS.md:251`, inside the none-dominant row's next-step field). This document designs exactly that experiment.

### 0.2 The core finding (code reading, not measurement)

The two existing user-facing levers — the advice minimum `huge_page_block_min_bytes` and the extent selector `huge_page_extent` (`PayloadPrefix` vs `UsablePrefix`) — are together **sufficient to cover both modeled producers of flag-less extent**:

- **(i) below-minimum fresh Large mappings** — covered by lowering the minimum to ≤ the request size **and** selecting `UsablePrefix`;
- **(ii) the tails `[given, usable)` of eligible mappings** — covered by `UsablePrefix` alone.

Under `PayloadPrefix` a request in (SMALL_MAX, 2 MiB) is geometrically blind even when eligible: `payload_end < 2 MiB` ⇒ the pure geometry floors to 0 ⇒ advice is skipped. Under `UsablePrefix` the fed span is the whole usable span — a multiple of 2 MiB for fresh Large reservations (SEGMENT = 4 MiB; P604 suffix set {0, 2, 4} MiB) — so sub-2 MiB spans and tails are both advised.

### 0.3 What is preregistered

Four arms (all minimal deltas on the P600 `sefer_stack_b` base), run in two sequential slots: a P601-machinery judge slot (paired 95% CI vs `mi`, n=20, memory digest per P601 rules) for time/parity and memory, and a P604-machinery smaps cross-table (n=5) for the mechanism question (H1). Decision rules, thresholds and the H1 confirm/refute conditions are fixed **here, before any data**. All quantitative predictions are **derived, not measured**; no verdict is claimed in this document.

### 0.4 Document map

§1 goals and owner rules · §2 allocator layer under test · §3 prior art · §4 what the code actually does (levers, blind spot, below-min path, coverage table) · §5 request-size arithmetic · §6 arms with predictions and refuters · §7 slots · §8 preregistered decision rules · §9 outcomes table · §10 confounds · §11 do-not-repeat · §12 residual gap (budget bypass — not implemented) · §13 implementation checklist · §14 gates and selftest plan.

---

## 1. Goal and owner rules

**Goal:** parity with mimalloc on every G1 scenario. The preregistered definitions (per P601, wording preserved):

- **Time parity:** the upper bound of the paired 95% CI of the arm/`mi` ratio ≤ **1.10** (P601: *"dense parity vs mi upper <= 1.10"*).
- **Memory breach:** median peak-RSS ratio > 1.10 **AND** delta > 64 MiB — P601 wording: *"both parts must hold; bytes compared exactly, MiB display only"*.

**Status quo (measured, prior runs):** `large_dense` does NOT reach parity. All P601 lever stacks beat `sefer` by ≥ 5% but their paired arm/`mi` CI uppers vs `mi` are **2.38–2.86** (AMD EPYC 7763, P601 first run) and **1.39–1.56** (Intel Xeon Platinum 8573C, P601 replicate; `P601_REPLICATE_RESULTS.md:230-244`). No arm is anywhere near the 1.10 bound in either run.

**Owner rule (2026-12-16):** *"try everything; a lever that wins on one axis and loses on another goes under a user flag."* Every arm in this experiment is a stack of existing user handles; nothing here proposes a default change, and any memory-priced lever this experiment surfaces would land as a user flag under the same rule.

**Experiment question (P606):** *"cover the flag-less extents with advice"* — using **only existing user-facing handles** (no new runtime code), preregistered before data.

**Explicitly out of scope:** changing the shipped default minimum (8 MiB stays — P316 verdict), any new runtime knob (see §12), any `.github`/Cargo.toml wiring, any claim about scenarios other than the slots' preregistered lists.

---

## 2. Allocator layer under test

- **Layer:** **SeferAlloc** — the fresh-Large advice path inside the SeferAlloc allocator (`sefer-alloc-core` alloc_core `advise_fresh_large`), part of the large-cache THP machinery — module family `large_thp_runtime`; entry point `advise_fresh_large.rs`; pure geometry `ThpAdvice` (`thp_advice.rs`); policy tuple resolution in `crates/core/sefer-policy/src/large_cache_config/thp.rs`.
- **Layer boundaries:** begins at the fresh-Large reservation decision (eligibility gate, minimum comparison) and ends at the `MADV_HUGEPAGE` submission on the segment-relative `[0, given)` range plus its ledger accounting.
- **Not under test:** small-path sizing, segment layout, free-path, idle-release, the realloc-move chain, depot, per-thread caches beyond their span-selection side effects.
- **Harness layer (measure-only):** `examples/g1_wild_judge/` arms/configs and the P604 smaps cross-table machinery. The harness may grow (§13) but `enabled.rs` stays exactly 1000 lines.

---

## 3. Prior art

| ID | What it established | Date / branch |
|---|---|---|
| P316 | Global lowering of the THP minimum as a **default** is REJECTed: 0/36 cells pass, 21 memory violations (`P316_LOWER_THP_MINIMUM_PRICE.md:7,10,140`). Under `always`, a 2 MiB minimum brings back the 123→1126 MiB wild RSS regression (`:10`). Shipped 8 MiB default stays. | 2026-12, branch `p316-measure-20261207` |
| P344 | Uniform advice over the whole **raw reservation** of small segments: VMA counts collapse (≈ 6–9×), RSS stable, time at the noise floor (0.985–1.011) — NO-GO as an acceleration (`P344_VMA_UNIFORM_ADVICE_NO_GO.md:1,9`). | 2026-12 |
| P415 | Lowered minima (4/2 MiB): dense faster at ~unchanged dense RSS, but sparse `large` +99/+153 MiB peak-RSS VIOLATION (`P415_HUGE_PAGE_SIZE_THRESHOLDS_RESULTS.md:30-36`) → lever stays a flag. | 2026-12 |
| P601 (first run) | Round-2 dense stacks (no prefault): all five arms dense-win vs `sefer`, none reaches `mi` parity (derived arm/`mi` uppers ≈ 2.43–2.91 in that run's own context framing; direct paired uppers 2.38–2.86 per the replicate cross-table). | 2026-12-17 |
| P601 replicate | Direct paired arm/`mi` uppers 1.387735–1.558390 on Intel Xeon Platinum 8573C (`P601_REPLICATE_RESULTS.md:230-244`); dense wins and the `large` `sefer_cache2g` protection confirmed; `wild`/`phase` replicate timings UNKNOWN. | 2026-12-17 |
| P602 | Host/context controls; informs per-slot pairing discipline (never pool hosts). | 2026-12 |
| P603 | Host variability (AMD/Azure vs Intel/AWS); within-slot comparisons protected; "honest but useless" near-edge lesson adopted into rule (c) below. | 2026-12 |
| P604 (design) | Geometry: suffix ∈ {0, 2, 4} MiB (`P604_DENSE_THP_VMA_DETAIL_DESIGN.md:37-40`, §4.1); smaps class scheme `nh`/`hg`/`none`; synthetic-control discipline (§8). | 2026-12-18 |
| P604 (results) | Residual of thp arms = no-flag class (100.00% of non-THP Rss, 4/4 arms); none-dominant TRIGGERED; next step = this lever (`:96-159`, `:251`). | 2026-12-18 |
| Card 162 | The dense-gap card (filed 2026-12-08, task #354, `docs/perf/OPEN_ITEMS.md:322-335`): per-cell RSS owner rule (≤ +10% ratio OR ≤ +64 MiB delta); P604's updated trigger points to a code-reading task then this pricing. | 2026-12-08 |
| P605 | Code reading of the no-flag extent producers (geometry + H1) — merged (`docs/perf/P605_LARGE_ADVICE_COVERAGE_CODE_READING.md`, PR 587, 2026-12-18); cited here by section, not by line. | 2026-12-18, PR 587 (merged) |

---

## 4. What the code actually does

### 4.1 The minimum lever and the eligibility gate

**Setter** (`crates/core/sefer-policy/src/large_cache_config/thp.rs:65-68`):

```rust
pub const fn huge_page_block_min_bytes(mut self, bytes: usize) -> Self {
    self.huge_page_block_min_bytes = Some(bytes);
    self
}
```

Stored **as-is** — no validation, no rounding, no clamping.

**Doc** (`thp.rs:47-49`): *"Smallest requested fresh Large payload size (default 8 MiB), eligible for positive advice. Stored without validation/rounding; `0` admits all supported fresh requests. The advised extent is separately floored to 2 MiB."*

**Resolution** (`thp.rs:176-179`): the configured value (or the default when unset) lands in the effective `ThpTuple.min_bytes`.

**Eligibility gate** (`crates/core/sefer-policy/src/policy/large_thp_runtime/thp_advice.rs:52-55`): `eligible` is mode-dependent — never under `Off`; under `Always`/`Auto` the **requested size** (not the span) must reach `min_bytes`:

```rust
pub const fn eligible(tuple_mode: LargeThpMode, min_bytes: usize, request_size: usize) -> bool {
    match tuple_mode {
        LargeThpMode::Off => false,
        LargeThpMode::Always | LargeThpMode::Auto => request_size >= min_bytes,
    }
}
```

Consequences: the gate keys on the *request*, so lowering the minimum admits smaller requests regardless of what span they end up in; and `min_bytes` values like 1 MiB or 256 KiB are legal because the setter stores them verbatim.

### 4.2 The extent lever and the pure geometry

**Extent selection** (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs:229-233`):

```rust
let advised_span = match tuple.extent {
    ThpExtent::PayloadPrefix => payload_end.min(usable_span),
    ThpExtent::UsablePrefix => usable_span,
};
```

- `PayloadPrefix` feeds `payload_end` (header + requested size, clamped to the usable span);
- `UsablePrefix` feeds the **whole usable span**, including the rounding slack of the final granule.

**Pure geometry** `ThpAdvice::extent` (`thp_advice.rs:19-45`): `GRANULE = 2 MiB` (`thp_advice.rs:20`); applies the share, clamps to the span and the budget remainder, and **rounds DOWN to the granule** (`thp_advice.rs:45`). It never exceeds the span, never rounds up, and returns 0 for degenerate page sizes.

**Budget and skip rules** (`advise_fresh_large.rs:234-247`): when `want == 0` the advice is skipped entirely — `(0, 0)` returned (`:234-236`); when the budget is unlimited, `given = want` (`:238-247`); when budgeted, the ledger reservation is attempted and a 0 reservation also yields `(0, 0)`.

**Advice submission** (`advise_fresh_large.rs:253`): `MADV_HUGEPAGE` is applied on the segment-relative `[0, given)` range.

### 4.3 The PayloadPrefix sub-2 MiB blind spot (the geometry crux)

For a request in (SMALL_MAX, 2 MiB):

1. `payload_end = header + size < 2 MiB`;
2. `ThpAdvice::extent` floors `payload_end` to the 2 MiB granule ⇒ **0**;
3. `want == 0` ⇒ `(0, 0)` — advice skipped (`advise_fresh_large.rs:234-236`).

So under `PayloadPrefix`, **lowering `min_bytes` alone does NOT cover sub-2 MiB requests** — the request passes the eligibility gate, then dies at the geometry. This is the single most important line of reasoning in the design, and it is why the PayloadPrefix negative control exists.

Under `UsablePrefix`, `given = floor2(usable_span)`. Fresh Large reservations come in 4 MiB segments (`SEGMENT = 4 MiB`, `crates/platform/sefer-platform/src/os.rs:80`), so `usable_span` is a multiple of 2 MiB; the P604 suffix analysis shows the suffix takes values **only in {0, 2, 4} MiB** (`P604_DENSE_THP_VMA_DETAIL_DESIGN.md:37-40`, §4.1). Therefore `UsablePrefix` covers **the full span — tails `[given, usable)` included, whole sub-2 MiB spans included**.

Worked examples (derived, not measured):

| request | extent | fed span | given | advice? |
|---|---|---|---|---|
| 400 KiB | PayloadPrefix (min 256 KiB) | payload_end ≈ 404 KiB | 0 | **NO** (blind spot) |
| 400 KiB | UsablePrefix (min 256 KiB) | usable = 4 MiB | 4 MiB | **YES** — whole span |
| 1.5 MiB | PayloadPrefix (min 1 MiB) | payload_end ≈ 1.5 MiB | 0 | **NO** |
| 1.5 MiB | UsablePrefix (min 1 MiB) | usable = 4 MiB | 4 MiB | **YES** |
| 3 MiB (usable 4 MiB) | UsablePrefix (min 2 MiB) | usable = 4 MiB | 4 MiB | **YES** — covers the 1 MiB tail the PayloadPrefix arm leaves |
| 10 MiB | UsablePrefix (min 2 MiB) | usable = 12 MiB | 12 MiB | **YES** — tail covered |

### 4.4 The below-minimum early return

`advise_fresh_large.rs:181-195`: when `request_size < effective_min_bytes` and some cache-compatible span can serve the minimum ⇒ **plain early return `(0, 0)`**: NO positive advice AND NO `MADV_NOHUGEPAGE` pin — the VMA is born flag-less (class `none`). Only when nothing can ever serve the minimum is `disable_thp_best_effort` applied (the `nh` pin, `:190-195`), with the comment explaining that cache reuse and in-place growth must not inherit a permanent no-THP VMA policy.

These flag-less below-minimum mappings are candidate producer **(i)**; the tails are candidate producer **(ii)**. Both are exactly what "cover no-flag extents with advice" targets.

### 4.5 Coverage table (existing handles only)

| extent \ coverage | (i) below-min mappings covered? | (ii) tails `[given, usable)` covered? |
|---|---|---|
| **PayloadPrefix** (any min) | No. If the min is lowered: requests in the sub-2 MiB band become eligible but `payload_end < 2 MiB` ⇒ `given = 0` (blind spot §4.3); ≥ 2 MiB payloads were already advised by the THP2 base. | No — tails lie beyond `payload_end` by construction. |
| **UsablePrefix** (any min) | Yes, **iff min ≤ request size** (eligibility gate §4.1): the whole span, including whole sub-2 MiB spans, is advised. | Yes — `usable_span` is fed whole, slack included (P604 §4.1 suffix model). |

**Conclusion:** existing handles (`huge_page_block_min_bytes` + `huge_page_extent`) are **strictly sufficient** to cover both (i) and (ii). **No new runtime knob is required for the coverage experiment.**

### 4.6 Honest caveats on the coverage claim

- **(a) Budget exhaustion:** stack_b carries a 2 GiB advised-byte budget; when exhausted, the ledger reservation returns 0 ⇒ `(0, 0)` ⇒ the mapping goes flag-less again (`advise_fresh_large.rs:238-247`). Budget exhaustion is a **confound**, not measured here.
- **(b) PayloadPrefix control necessity:** without the `p606_p256k` arm, a time/RSS movement under lowered minima could not be attributed to the coverage model vs something else; the control makes the geometry falsifiable.
- **(c) `sefer_usable8` precedent does not already do this:** `USABLE8_CONFIG` = `BASE_CONFIG.huge_page_mode(Always).huge_page_extent(UsablePrefix)` (`examples/g1_wild_judge/thp.rs:269-281`, consts at `:279-281`), with the minimum **left at the 8 MiB default**. It only covers tails of ≥ 8 MiB-eligible requests. The P606 arms differ precisely by lowering the minimum; usable8's doc (`thp.rs:269`) states the UsablePrefix whole-span property that §4.3 relies on.
- **(d) Used-prefix lever is orthogonal:** `prefer_used_large_prefix(true)` (`p600_stack.rs:29`, CONFIG_C only; `p601_stack.rs:110-111` in the prefix stack) acts on reuse of already-advised prefixes, not on fresh-span coverage. stack_b does NOT include it, so the P606 coverage deltas are clean of it; it is listed here only to record that it was considered and deliberately excluded.

---

## 5. Request-size arithmetic (derived, not measured)

- **Scenario draw:** `large_dense` draws sizes `log_size(64 KiB, 32 MiB)` (`examples/g1_wild_judge/scenarios.rs:599-603`), log-uniform with clamp (`scenarios.rs:88-92`), alignment `ALIGN = 8` (`scenarios.rs:782`). It is a replacement loop: alloc, touch, then per step free a random live block and alloc+touch a fresh one (`scenarios.rs:643-644`).
- **Routing:** Large path ⇔ `SizeClasses::class_for` returns `None` (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/counters.rs:938-942`); production `SMALL_MAX ≈ 253 KiB` (`crates/core/sefer-segment/src/support/size_classes.rs:22,248`); `SEGMENT = 4 MiB` (`os.rs:80`).
- **Routing-threshold correction (important):** 2 MiB is **NOT** the Large routing threshold — it is the thp-arm advice minimum. Requests 64 KiB..~253 KiB go **small-path** and never reach the fresh-Large advice layer at all. This correction matters because it is tempting (wrong) to read the 2 MiB minimum as a routing boundary.
- **Derived share of large_dense Large-path requests below 2 MiB:** the log2 range is 16→25 (64 KiB = 2^16, 32 MiB = 2^25); below 2 MiB means ≤ 2^21 ⇒ (21−16)/(25−16) = **5/9 ≈ 55.6% of Large-path requests** — derived from the log-uniform draw, not measured.
- **Derived bytes-weighted share** of the sub-2 MiB band ≈ **1.8%** of Large-path bytes (integral of the log-uniform density over [2^16, 2^21] relative to [2^16, 2^25]) — derived, not measured. The asymmetry vs the 55.6% count share is expected: big requests dominate bytes.
- **Consequence for the minimum choice:** all Large-path requests are ≥ ~253 KiB, so **`min_bytes = 256 KiB` admits every Large-path request** through the eligibility gate. A minimum below 256 KiB adds nothing for `large_dense` (small-path requests never consult this layer) and would only widen exposure for other scenarios.

---

## 6. Arms

### 6.1 Base choice (derived from prior data, not measured here)

All four arms are built on **`sefer_stack_b`** (P600 stack B): justification —

- P601 replicate arm/`mi` CI uppers: stack_b is the **best** of the five arms on both host classes (1.387735 Intel, 2.382975 AMD);
- dense-win vs `sefer`: stack_b best (upper 0.738311 in P601 first run);
- stack_b is already a THP2 stack (Always, min 2 MiB, PayloadPrefix, 2 GiB budget/headroom), so the coverage arms are **minimal deltas** on it (one or two setter calls each);
- stack_b is in the P604 diagnostic arm list, so slot 2 numbers are directly comparable to the P604 cross-table medians.

### 6.2 Arm table

| Arm | Base | Levers (delta on base) | Coverage | Predicted effect (derived) | What would refute it |
|---|---|---|---|---|---|
| `p606_u2` | sefer_stack_b | `huge_page_extent(UsablePrefix)`, min stays 2 MiB | Tails of eligible (≥ 2 MiB) requests only | Class-`none` residual shrinks by the tail share of ≥ 2 MiB spans (P604 suffix model); the sub-2 MiB band unchanged; fault count drops on newly-tailed spans | Tail VMAs persist in class `none` ⇒ tails are not (or not only) the flag-less producer |
| `p606_u1m` | sefer_stack_b | `UsablePrefix`, min 1 MiB | + whole spans for requests 1–2 MiB | Residual additionally loses the 1–2 MiB band; the 0.253–1 MiB band still blind (below min) | Same band persists ⇒ not advice-produced, or min not the operative gate |
| `p606_u256k` | sefer_stack_b | `UsablePrefix`, min 256 KiB | **Max coverage with existing handles**: every Large request eligible (all ≥ ~253 KiB) and every span fully advised ⇒ both (i) and (ii) covered | **H1:** class-`none` non-THP residual → near 0 (both modeled producers erased); page-fault count drops where 4 KiB fault streams become 2 MiB faults; RSS price = 2 MiB rounding on touched pages of newly advised spans (up to ~2 MiB per touched cluster, bounded by live-set composition — PREDICTION) | Residual class-`none` remains wide ⇒ flag-less VMAs come from neither modeled path (H1 refuted) |
| `p606_p256k` (ablation / negative control) | sefer_stack_b | `PayloadPrefix`, min 256 KiB | Eligible-but-blind: requests in (253 KiB, 2 MiB) pass the gate but `payload_end < 2 MiB` ⇒ `given = 0` ⇒ NO advice ⇒ residual **unchanged vs base for that size band**; ≥ 2 MiB payloads same as base | If time/RSS moves anyway, the geometry model (or H1) is wrong — this arm falsifies | Any contrary movement ⇒ geometry model wrong ⇒ stop, re-read code (outcome 5) |

### 6.3 Per-arm prediction detail

**`p606_u2`.** Covered set: eligible requests (≥ 2 MiB) with nonzero suffix — by P604 §4.1 the suffix is 2 or 4 MiB for all sizes except the rare `size ≡ −4 KiB (mod 4 MiB)` case where the suffix is 0. Predicted residual shrink: the tail-driven fraction of the 542568 KiB class-`none` median (exact fraction unknown pre-data; the sub-2 MiB band ≈ 55.6% of Large-path requests is NOT covered by this arm). Refuter: `p606_u2`'s class-`none` residual does not shrink at all despite the suffix model ⇒ tails are not the flag-less producer in this live-set.

**`p606_u1m`.** Adds the (1 MiB, 2 MiB) request band to full coverage; the (253 KiB, 1 MiB) band remains blind (below the min). Between `p606_u2` and `p606_u1m` the incremental effect isolates the 1–2 MiB band's contribution.

**`p606_u256k`.** The maximal-coverage arm: every Large-path request is eligible and every span fully advised. Predictions, each derived and falsifiable:

- mechanism: class-`none` residual → near 0 (rule (c) satisfied) — the H1 prediction;
- fault stream: minor-fault counts on `large_dense` drop where 4 KiB fault streams become 2 MiB faults on newly advised spans (direction predicted; magnitude not);
- RSS price: 2 MiB rounding on touched pages of newly advised spans — order-of-magnitude estimate up to ~2 MiB per touched cluster, bounded by the live-set composition; P415's dense evidence (minima at ~unchanged dense RSS) suggests the dense price is small, while its sparse `large` +99/+153 MiB violations warn that the price is workload-dependent;
- time: **UNKNOWN — parity is a hypothesis to be tested, not a prediction.** No direction is claimed.

**`p606_p256k`.** Negative control. The gate admits every Large request, but PayloadPrefix geometry zeroes out the (253 KiB, 2 MiB) band; ≥ 2 MiB payloads behave exactly as base. Prediction: mechanism metrics ≈ base (class-`none` ~542568 KiB-magnitude), time ≈ base, within the noise bands seen in P601/P604. **Any movement beyond noise falsifies the geometry model (or H1) — outcome 5.**

### 6.4 What the arms collectively decide

- `p606_u256k` vs `p606_p256k` isolates **coverage** (same min, different extent);
- `p606_u2` vs `p606_u256k` isolates the **below-min band** (same extent, different min);
- each arm against `sefer_stack_b` isolates its own delta;
- every arm against `mi` tests parity under rule (a);
- the pair of arms against the P604 base medians tests the mechanism under rule (c).

---

## 7. Slots

**Two sequential slots.**

### 7.1 Slot 1 — P601-machinery judge slot

- **Machinery:** the P601 paired-judge slot: paired 95% CI vs `mi`, **n=20**, memory digest per P601 rules, ABBA repetition discipline, same-repetition pairing, separate clean/diag target dirs.
- **Arms (exact list):** `sefer`, `sefer_stack_b`, `mi`, `p606_u2`, `p606_u1m`, `p606_u256k`, `p606_p256k`.
- **Decides:** time parity (rule a), dense-win vs base (rule a), memory breach (rule b).
- **Guards:** the P601 guard scenarios (`large`, `wild`, `phase`) run with the "price, remains flag" guard upper ≤ 1.00 vs `sefer` for non-dense scenarios, exactly as P601 preregistered; any guard outcome outside its window is reported as UNKNOWN, never pooled.

### 7.2 Slot 2 — P604-machinery diagnostic cross-table

- **Machinery:** the P604 smaps cross-table at `live_peak`, **n=5** diagnostic reps, per-VMA classes {hg, nh, none}, medians over reps.
- **Arms (exact list):** `sefer_stack_b`, `p606_u256k`, `p606_p256k`, `mi`.
- **Decides:** the mechanism question (rule c) and H1 (rule d).
- **Sequencing:** runs **after** slot 1 — it consumes the arms that matter; slot 1's arm list determines which arms exist as buildable configs. If slot 1 shows `p606_u256k` violating the memory both-conditions rule, **slot 2 still runs**: the mechanism question (H1) is orthogonal to GO/NO-GO — knowing whether coverage *erased the residual* is required even for a NO-GO outcome, because it decides whether the next diagnostic is advice telemetry or something else.

### 7.3 Why two slots

Time/parity and mechanism live in different harnesses: the paired judge (P601 machinery) measures time and whole-process memory with statistical pairing; the smaps cross-table (P604 machinery) measures per-VMA address-space composition at a point in time. One slot cannot measure both; **two sequential slots is minimal**. Slot 2 is n=5 because the mechanism thresholds (§8 rule c) separate the predicted outcomes by an order of magnitude, so small samples suffice — the same reasoning P604 used for its 5-rep diagnostic slot.

---

## 8. Preregistered decision rules (fixed before data)

### (a) Time

Parity iff the **upper 95% CI of the paired arm/`mi` ratio ≤ 1.10** on `large_dense` (P601: *"dense parity vs mi upper <= 1.10"*). Stats basis per P601: same-repetition paired log ratios, geometric mean, two-sided 95% Student-t on log ratios, n=20, df=19. Improvement vs base: **dense-win iff upper ≤ 0.95** (P601 wording: *"≥5% win vs sefer upper <= 0.95"*). Guards: upper vs `sefer` ≤ 1.00 on non-dense scenarios else exactly *"price, remains flag"*; control windows [0.98, 1.02] else the affected scenario's timing verdicts are UNKNOWN.

### (b) Memory

Breach iff median peak-RSS **ratio > 1.10 AND delta > 64 MiB** (P601 wording: *"both parts must hold; bytes compared exactly, MiB display only"*). Equivalently the card-162 per-cell rule: **pass if either ≤ +10% ratio OR ≤ +64 MiB delta**. Both parts must hold to breach; one failing part means no breach.

### (c) Mechanism (slot 2)

"Residual disappeared" for an arm iff **BOTH**:

1. median class-`none` non-THP Rss ≤ 64 MiB (= 65536 KiB), **AND**
2. class-`none` share of non-THP Rss ≤ 0.10.

**Threshold justification (against the base arm's 542568 KiB):** the 64 MiB threshold is ~12% of the base median — deliberately **not near-edge**. Full coverage predicts near-0; H1-refuted predicts ~543 MiB. The two outcomes are separated by ~an order of magnitude, so n=5 can distinguish them and the threshold cannot be accused of being tuned to a knife's edge (the P603 "honest but useless" near-edge lesson). Same discipline as P604 §8: synthetic-bound selftests and negative controls are marked **"synthetic control, not data"** and are never reported as data (§14).

### (d) H1 confirmation / refutation

- **H1 CONFIRMED** iff `p606_u256k` satisfies rule (c) (full coverage erased the flag-less class) **plus** `p606_p256k` stays ~unchanged (the geometry check is consistent with the model).
- **H1 REFUTED** iff `p606_u256k` still violates rule (c) by a wide margin (residual persists despite full coverage ⇒ the flag-less VMAs do not come from the two modeled paths — the minimum gate and the extent geometry are not the whole story).
- The intermediate zone (partial shrink) is reported descriptively; no post-hoc threshold is introduced. If `p606_p256k` moves contrary to its prediction, the geometry model itself is in question and outcome 5 applies before any H1 verdict is written.

---

## 9. Outcomes and next steps

| # | Outcome | Next step |
|---|---|---|
| 1 | **PARITY reached on some coverage arm without memory breach** | Promote that arm's lever combination to a **user-facing documented flag** (README section). Re-run replicate on a second host before any default change. |
| 2 | **Parity reached WITH memory breach** | Owner rule (2026-12-16): **user flag only**. Name it (suggestion: `huge_page_cover_whole_span`, naming consistent with P605 §5); document in README as **opt-in, NOT default** (P316 lesson cited: default minimum-lowering was REJECTed). |
| 3 | **Time improves vs base (upper ≤ 0.95) but no parity** | Combine the winning coverage arm with the remaining P601 stack deltas (cache budget/headroom sizing, prefix preference on the base); rerun in a new preregistered slot. |
| 4 | **No effect (`p606_u256k ≈ base` on time AND mechanism (c) fails)** | H1 refuted; residual mechanism unknown. Next diagnostic = **advice telemetry** (P605 §3) — the separating diagnostic that can see per-attempt outcomes instead of VMA classes. |
| 5 | **`p606_p256k` moves contrary to prediction** | Geometry model wrong: **stop all measurement**, re-read the code (extent selection, geometry, below-min path) before any further slot. |

Notes on the table:

- Outcome 1's "replicate on second host" requirement exists because P601's first run and replicate differ by ~1.0 in CI uppers purely from host class — a single-host parity claim is not exportable.
- Outcome 2's flag naming must not collide with existing setters; `huge_page_cover_whole_span` describes the UsablePrefix+lowered-min combination as one user-visible concept.
- Outcome 4 does not conclude "coverage doesn't matter" — it concludes "the two modeled paths do not produce the residual"; the telemetry diagnostic (P605 §3) is the designed separator.
- Outcome 5 halts the whole preregistration: no further slots may be interpreted while the negative control contradicts its own design premise.

---

## 10. Confounds and limitations

- **Different hosted-runner hosts:** P603 AMD/Azure vs P604 Intel/AWS. Only within-slot comparisons are protected; cross-experiment pooling is forbidden (P601 replicate discipline).
- **Kernel VMA coalescing:** P605's H1 depends on it. Coalescing varies by kernel version, allocation history and fragmentation; a change in coalescing behavior changes class counts without any allocator change.
- **Liveness pattern of `large_dense`:** a replacement loop (`scenarios.rs:643-644`) — cache-reuse paths can preempt fresh-span advice; the covered fresh span may be freed and reused before khugepaged or fault patterns realize the advice.
- **Small samples:** n=20 (slot 1) and n=5 (slot 2). Intervals are wide relative to small true effects; UNKNOWN verdicts must be possible and reported.
- **Host THP mode `madvise` assumption:** P415 ran under `madvise`; under `always` host behavior differs fundamentally. P316 shows the mode-dependence explicitly: under `always`, a 2 MiB minimum brings back the 123→1126 MiB wild RSS regression (`P316_LOWER_THP_MINIMUM_PRICE.md:10`). Slot hosts are assumed `madvise`; if a host differs, its timing verdicts are UNKNOWN per the control windows.
- **Budget exhaustion frequency unmeasured (confound (a) of §4.6):** stack_b's 2 GiB advised-byte budget can return `want` reservations of 0, reintroducing flag-less mappings unpredictably; this experiment does not measure how often that happens.
- **This experiment does NOT establish:**
  - causality of any time change (correlation under pairing only);
  - behavior under THP=`always` hosts;
  - budget-exhaustion frequency;
  - H8/H10 separation at smaps resolution — P604 DESIGN §4 defines classes `nh`/`hg`/`none` only, so the H8/H10 hypotheses are **not separable** at this resolution; advice telemetry would be needed.
- **Derived arithmetic is not measurement:** the 55.6% count share and 1.8% bytes share of §5 are consequences of the log-uniform draw, not observations; the actual live-set mix in a run can differ (clamping, RNG order, replacement dynamics).

---

## 11. Do not repeat (prior art / anti-goals)

- **P316 — global minimum-lowering as DEFAULT.** Verdict quoted: *"Cells: 36; time criterion met in 0; memory criterion violated in 21; passing cells 0. Candidate GO needs every cell to pass: REJECT"* (`P316_LOWER_THP_MINIMUM_PRICE.md:7,10,140`; the 0/36 and 21-violation counts are at `:7`, the mode-dependence warning at `:10`). **P606 differs:** per-arm user handles under the owner's 2026-12-16 flag rule, never defaults. **Not repeated:** changing the shipped default minimum — 8 MiB stays whatever the outcome.
- **P344 — uniform advice over the RAW reservation.** NO-GO: time at the noise floor 0.985–1.011 across all scenarios and runs (`P344_VMA_UNIFORM_ADVICE_NO_GO.md:1,9`). **Not repeated:** P606 advises **per-fresh-Large-span prefixes**, not raw small-segment spans; P344's negative closure of the raw-VMA hypothesis is respected, not retested.
- **P604's own next-step line** (`P604_DENSE_THP_VMA_DETAIL_RESULTS.md:251`): *"next step: candidate lever: cover no-flag extents with advice"* — this design **is** that experiment, registered before data rather than after.
- **Card 162** (`docs/perf/OPEN_ITEMS.md:322-335`, filed 2026-12-08, task #354): the per-cell memory rule and the "lever configuration change" trigger are honored; this is a lever-configuration experiment, not a re-measurement of unchanged configurations (the card's explicit do-not).
- **P605** (merged code reading, `docs/perf/P605_LARGE_ADVICE_COVERAGE_CODE_READING.md`, PR 587, 2026-12-18): the data source for the geometry model and H1; it contributes no numbers here and is cited by section, not by line.
- **P415's mode of failure is respected, not repeated:** its dense win + sparse RSS violation is exactly the "wins on one axis, loses on another" pattern the owner rule converts to a flag; P606 arms are preregistered with the same both-axes evaluation (rules a+b) so a P415-shaped outcome produces a flag decision, not a default push.

---

## 12. If existing handles were NOT enough

They **are** enough for coverage of (i) below-minimum mappings and (ii) tails:

- `huge_page_block_min_bytes` lowers the gate — the setter stores values **as-is** (`thp.rs:65-68`), so 1 MiB and 256 KiB are legal, and the doc explicitly notes `0` admits all supported fresh requests (`thp.rs:47-49`);
- `huge_page_extent(UsablePrefix)` feeds the whole usable span (`advise_fresh_large.rs:229-233`), which the P604 suffix model guarantees is granule-aligned.

The **one residual gap** is budget exhaustion: stack_b's 2 GiB advised-byte budget, when exhausted, makes the ledger reservation return 0 ⇒ `(0, 0)` ⇒ the mapping goes flag-less again (confound (a), §4.6). A future knob — an **"advice budget bypass"** that either waits, spills to a warning counter, or silently advises unlimited for the coverage arms — is **NOT proposed and NOT implemented** in this preregistration. It would be new runtime code, which this experiment excludes by design ("only existing user-facing handles"). If slot 2 shows the residual correlated with budget exhaustion (e.g. `p606_u256k` residual concentrated in a size band whose advice attempts were refused), that knob becomes the candidate follow-up design, to be preregistered separately under the same owner-rule discipline.

---

## 13. Implementation checklist (plan only — NOT executed as part of this design)

1. **`examples/g1_wild_judge/arm.rs`** (currently **718 lines**, cap 1000, ~82 headroom): +4 enum variants inside the `Arm` enum (enum starts `arm.rs:5`) + 4 `select_arm` match strings with the usual availability gate pattern (`select_arm` at `arm.rs:644`; gate style as at `:682-687`, where `"sefer_usable8" => Arm::SeferUsable8` sits at `:687`). Estimated **~+20 lines ⇒ ~740** — fits under the cap.
2. **`examples/g1_wild_judge/thp.rs`** (currently **824 lines**, ~176 headroom): add the 4 CONFIG consts (stack_b-derived: `USABLEPREFIX` extent, mins 2 MiB / 1 MiB / 256 KiB, and the PayloadPrefix 256 KiB control) plus slot-arm docs — ~**+60 lines**; **or** a new `p606_stack.rs` included via `#[path = "p606_stack.rs"] mod p606_stack;` **from thp.rs**. Precedent for wiring a NEW file without touching `enabled.rs`: `#[path = "tail_smaps.rs"] mod tail_smaps;` inside `tail_diag.rs:169-170` (`tail_diag.rs` itself wired from `enabled.rs:37-39`).
3. **`enabled.rs` untouched** — it is **exactly 1000 lines** and MUST NOT GROW. thp.rs is already wired via `#[path = "thp.rs"] mod thp;` (`enabled.rs:19-25`) under cfg(all(internals, alloc-decommit, not(numa-aware))).
4. **Slot yml** (docs tree, manual dispatch only, never wired into `.github/`) with the new `--arms` list: slot 1 = the 7-arm list of §7.1; slot 2 = the 4-arm list of §7.2. Same-repetition pairing and ABBA per P601; separate clean/diag CARGO_TARGET_DIRs.
5. **Digest arm lists** updated in the P601 and P604 digest generators so the reducers accept the new arm names and emit the preregistered rules verbatim (parity/dense-win/breach lines for slot 1; none-dominant-style rows for slot 2).
6. **Gates:** `scripts/p2963-linux-clippy-wt.sh` cross-check — Linux-only `#[cfg(target_os = "linux")]` blocks do not compile on Windows, so the Windows-side gate must not silently skip them — plus `rustfmt --edition 2021`.
7. **Line-budget verification step:** after implementation, `wc -l` the three judge files; assert arm.rs ≤ 1000, thp.rs + additions ≤ 1000, enabled.rs == 1000.
8. **Budget:** 1–2 rush rounds (round 1: design+impl; round 2: slots). **Runtime defaults unchanged; no Cargo.toml or `.github` edits; no product crates touched.**

---

## 14. Gates and selftest plan for the mechanism threshold

- **Synthetic controls, per P604 §8 style:** the mechanism thresholds of rule (c) (class-`none` ≤ 65536 KiB AND share ≤ 0.10) are exercised against synthetic bound fixtures **before** the slot:
  - one fixture built to **pass** (class-`none` well under both bounds, e.g. 32 MiB at 5%);
  - one fixture built to **fail** (class-`none` at the P604 base magnitude, ~542568 KiB at 100%).
  Each is labeled **"synthetic control, not data"** in the reducer output and never enters any results table or summary CSV.
- **Selftest gates:** the digest generator asserts the threshold constants (65536 KiB, share 0.10) appear verbatim in the synthetic pass/fail verdicts; a mismatch fails the gate and blocks dispatch (fail-closed).
- **Negative-control oracle:** the `p606_p256k` arm is additionally checked at the telemetry-oracle level (where the P601 machinery exposes advice attempts) for the predicted **blindness band** — no positive advice for requests in (253 KiB, 2 MiB), advice present for ≥ 2 MiB payloads. If the oracle contradicts the blindness prediction, outcome 5 fires before slots run.
- **Activation oracles for coverage arms:** THP advice > 0 for `p606_u2`/`p606_u1m`/`p606_u256k` in `large_dense` (as P601 required of thp arms) and exactly 0 in `phase` (the phase scenario never exercises THP advice).
- **Fail-closed rule:** if any synthetic selftest does not pass, the slot does not dispatch; the mechanism verdict for that run is reported as UNKNOWN — never "passed by default".

---

## 15. Explicitly undecided (parked, not part of this preregistration)

- An "advice budget bypass" knob (§12) — parked pending slot-2 evidence.
- H8/H10 separation — requires advice telemetry, out of smaps scope (§10).
- Any change to shipped defaults — permanently out of this experiment's scope (P316).
- Second-host replication of a parity result — happens only **after** outcome 1/2 fires, never as part of slot 1.

---

*All arithmetic, coverage shares, residual predictions and RSS prices in this document are derived from code reading and prior reports — not measured by this experiment. No file:line citation in this document was used without verification against this worktree; P605 (merged 2026-12-18, PR 587) is cited by section rather than by line, so this document stays robust to its future edits.*

---

## Appendix A — Verified code walk (quoted for the implementer)

All snippets below were re-read from this worktree while writing this document; they are the exact statements the coverage model rests on.

### A.1 Eligibility gate keys on the request, not the span

`crates/core/sefer-policy/src/policy/large_thp_runtime/thp_advice.rs:52-55` — doc lines immediately above the function state: *"Whether a request is eligible: never under `Off`; otherwise the REQUESTED size (not the span) must reach `min_bytes`."* This is why lowering the minimum admits below-minimum mappings without any knowledge of the span they will use.

### A.2 Extent selection is a two-branch match

`advise_fresh_large.rs:229-233` — `PayloadPrefix => payload_end.min(usable_span)`, `UsablePrefix => usable_span`. The comment above it records the intent of the usable branch: the advised prefix can cover *"the rounding slack of the final huge page"*, `ThpAdvice::extent` still clamps to the span and the budget remainder, rounds DOWN to the 2 MiB granule, and never extends to `reserved_capacity`.

### A.3 Zero-want short-circuit sits before the budget

`advise_fresh_large.rs:234-236` returns `(0, 0)` when `want == 0` — this is the PayloadPrefix blind spot's exit point, reached **after** the eligibility gate, so the gate's admission cannot rescue a sub-granule payload.

### A.4 The below-minimum branch returns flag-less by default

`advise_fresh_large.rs:181-195` — `if cfg!(target_os = "linux") && request_size < effective_min_bytes`: when a cache-compatible span can serve the minimum, plain `(0, 0)` (no advice, no pin); only otherwise `disable_thp_best_effort`. The branch is Linux-gated, matching the advice layer's Linux-only nature — the same reason §13's clippy cross-check exists.

### A.5 Budget reservation is the only other `(0, 0)` source

`advise_fresh_large.rs:238-247` — budgeted arms attempt a ledger reservation; `reserved == 0` ⇒ `(0, 0)`. Unlimited-budget arms get `given = want`. This is the budget-exhaustion confound (§4.6a, §12) in one line.

### A.6 The `sefer_usable8` precedent proves the UsablePrefix path is wired end-to-end

`examples/g1_wild_judge/thp.rs:269-281` — `USABLE8_CONFIG` is exactly `BASE_CONFIG.huge_page_mode(Always).huge_page_extent(ThpExtent::UsablePrefix)` with the 8 MiB default minimum; its doc (`:269`) states that UsablePrefix feeds the WHOLE usable span into the pure advice geometry. P606's arms reuse this proven path and change only the minimum.

### A.7 The stack_b base is a two-setter delta

`examples/g1_wild_judge/p600_stack.rs:18-22` — `CONFIG_B` = `THP2_CONFIG.budget_bytes(2 << 30).headroom_bytes(2 << 30)`. The P606 arms are one further `.large_cache(...)` delta each (extent and/or min), plus — where the min changes — nothing else, because the minimum setter needs no companions. `THP2_CONFIG` itself (`examples/g1_wild_judge/thp.rs:196-198`) is `BASE_CONFIG.huge_page_mode(Always).huge_page_block_min_bytes(2 << 20)`.

### A.8 Scenario facts used by §5

`examples/g1_wild_judge/scenarios.rs:599-603` — `large_dense` body: `let s = r.log_size(64 << 10, 32 << 20); let p = run.alloc(s); touch_pages(run, p, 0, s);` inside the live-set replacement loop (`:643-644`). `log_size` is log-uniform with clamp (`:88-92`). Every page of every fresh block is touched — which is why the 2 MiB-rounding RSS price prediction of §6.3 applies to touched clusters.

## Appendix B — Pre-registration integrity checklist

- [x] Decision rules (a)–(d) fixed in this document before any data collection.
- [x] Mechanism thresholds justified against the base arm's measured median (order-of-magnitude separation; not near-edge).
- [x] Negative control (`p606_p256k`) preregistered with its own refutation condition (outcome 5).
- [x] Synthetic-control discipline: pass/fail fixtures labeled "synthetic control, not data" (§14).
- [x] Arms are minimal deltas on an already-measured base; no runtime/default change proposed.
- [x] Two slots, sequenced, each in its native harness; slot 2 unconditional on slot 1's memory verdict.
- [x] All predictions marked "derived, not measured"; time direction explicitly UNKNOWN.
- [x] No file:line citation used without verification in this worktree; P605 (merged, PR 587) cited by section, not by line.
- [x] Implementation checklist respects the 1000-line file caps and the Linux cross-check gate.
- [x] Do-not-repeat list tied to verdicts actually published in prior reports (P316, P344, P415, card 162).

## Appendix C — Verification record (for the reviewer)

Every file:line citation in this document was read in this worktree before being written. In particular:

| Citation | Verified content |
|---|---|
| `large_cache_config/thp.rs:65-68` | setter stores `bytes` as-is, no validation/clamp |
| `thp.rs:47-49` | doc: default 8 MiB, stored without validation/rounding, `0` admits all, extent separately floored to 2 MiB |
| `thp.rs:176-179` | resolver falls back to `ThpTuple::DEFAULT.min_bytes` when unset |
| `thp_advice.rs:52-55` | `eligible` compares REQUEST size ≥ min_bytes, mode != Off |
| `thp_advice.rs:19-45` (20, 45) | `ThpAdvice::extent`, GRANULE = 2 MiB, floor-to-granule |
| `advise_fresh_large.rs:181-195` | below-min: plain `(0,0)` when a span can serve the minimum; `disable_thp_best_effort` only otherwise (`:190-195`) |
| `advise_fresh_large.rs:229-233` | extent match: `PayloadPrefix => payload_end.min(usable_span)`, `UsablePrefix => usable_span` |
| `advise_fresh_large.rs:234-236` | `want == 0` ⇒ `(0, 0)` |
| `advise_fresh_large.rs:238-247` | budgeted reservation; unlimited ⇒ `given = want` |
| `advise_fresh_large.rs:253` | MADV_HUGEPAGE on `[0, given)` |
| `counters.rs:938-942` | Large ⇔ `class_for` returns None |
| `size_classes.rs:22,248` | SMALL_MAX ≈ 253 KiB, small free-list path bound |
| `os.rs:80` | `SEGMENT = 1 << 22` (4 MiB) |
| `scenarios.rs:599-603`, `:88-92`, `:782`, `:643-644` | large_dense draw, log-uniform clamp, ALIGN = 8, replacement loop |
| `arm.rs:5,644,682-687` | enum, `select_arm`, `sefer_usable8` gate + mapping (`:687`) |
| `thp.rs (judge):196-198, 269-281` | THP2_CONFIG, usable8 doc + USABLE8_CONFIG |
| `p600_stack.rs:9-29`, `p601_stack.rs:88-111` | stack configs |
| `enabled.rs:19-25, 37-39` | thp.rs wiring; tail_diag wiring; file is exactly 1000 lines |
| `tail_diag.rs:169-170` | `#[path = "tail_smaps.rs"] mod tail_smaps;` precedent |
| P601 replicate `:230-244` | paired arm/mi CI uppers table |
| P604 results `:96-159`, `:251` | cross-table medians / none-dominant trigger / next-step line |
| P604 design `:37-40` (§4.1) | suffix ∈ {0, 2, 4} MiB derivation |
| P316 `:7,10,140` | 0/36, 21 violations, REJECT; always-mode regression |
| P344 `:1,9` | title/NO-GO, noise floor 0.985–1.011 |
| P415 results `:30-36` | dense ~unchanged RSS, `large` +99/+153 MiB VIOLATION |
| `OPEN_ITEMS.md:322-335` | card 162, filed 2026-12-08, task #354 |

**Dropped citations:** none — every location on the verification list was checked. P605 (merged 2026-12-18, PR 587) is cited by section, not by file:line, for the same edit-robustness reason; that is stated in §3 and in the closing note of this document.

## Appendix D — Errata found during implementation (2026-12-18)

*Append-only errata: the preregistered text of §7.1, §8, §4.6(a), §10, §12 and §13 above remains as registered; each item below names the section it corrects and states how the implementation deviates. Verified by code reading in this worktree on 2026-12-18, tasks #493/#494.*

**E1 — §7.1 omitted `sefer_control` from the slot-1 arm list.** §7.1 lists 7 arms ("exact list": `sefer`, `sefer_stack_b`, `mi`, `p606_u2`, `p606_u1m`, `p606_u256k`, `p606_p256k`), but the P601 machinery hard-requires the `sefer`/`sefer_control` pair for the [0.98, 1.02] control window of rule (a) — `docs/perf/p601/p601_results_digest.py:277` (control anchor `stats(times['sefer_control'], times['sefer'], ...)`, PASS iff CI ⊆ [0.98, 1.02]) and `:446` (control CI rendered per scenario; every non-control timing verdict is UNKNOWN when the window fails). The implemented slot-1 arm list is therefore 8 arms: `sefer`, `sefer_control`, `sefer_stack_b`, `mi`, `p606_u2`, `p606_u1m`, `p606_u256k`, `p606_p256k` (`docs/perf/p606/p606_slot1.yml:65`, `--arms` line; the same hardcoding exists in the P601 slot, `docs/perf/p601/p601_slot.yml:57`). Impact on the rules: none — rules (a)/(b) are unchanged; only the arm count in §7.1 was understated.

**E2 — §8(c)(2) "class-`none` share of non-THP Rss" is unsatisfiable as written.** Under full coverage, non-THP Rss is almost entirely the `none` class itself, so a "share of non-THP Rss ≤ 0.10" condition could never be met, and the design's synthetic pass control (§14: "32 MiB at 5%") is not constructible on that denominator. As implemented (slot-2 package, `docs/perf/p606/p606_s2_digest.py:28-33` and `docs/perf/p606/p606_mech_rules.py`), the share is defined as **(class-`none` non-THP Rss) / (sum of ALL cells of the cross-table — the whole Rss pool)**, computed per rep and medianed over reps. Rule (c) condition 1 ("median class-`none` non-THP Rss ≤ 65536 KiB") is unaffected; the 0.10 threshold is unchanged; only the denominator of condition 2 differs from the §8(c)(2) wording. Known inconsistency: the constant comment at `docs/perf/p606/p606_mech_rules.py:27-29` still says "the class-none share of non-THP Rss" — a stale comment-only mismatch with the implemented whole-pool denominator; the constant file was left unedited (it is part of the frozen implementation package).

**E3 — §4.6(a), §10, §12 mis-attribute the 2 GiB figure to a THP-advice budget of `sefer_stack_b`.** The design says stack_b "carries a 2 GiB advised-byte budget" whose exhaustion returns `want = 0`. By code this is wrong: the 2 GiB is the Large **cache** budget/headroom of CONFIG_B (`LargeCacheConfig::budget_bytes/headroom_bytes`, `examples/g1_wild_judge/p600_stack.rs:20-21`, mirrored in the P606 stack `examples/g1_wild_judge/p606_stack.rs:118-119`); the THP-advice budget of the THP2 policy tuple is `REQUESTED_BUDGET_BYTES = 0` (`examples/g1_wild_judge/thp.rs:321`), and it is exactly this 0 that enters the P606 arms' `ThpTuple` via `config_json` (`examples/g1_wild_judge/thp.rs:643-651`). Therefore `budgeted == false` (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs:237`: `let budgeted = tuple.budget_bytes != 0;`) ⇒ `given = want` (`:238-247`) for all four P606 arms. Consequences: the confound "budget exhaustion" (§4.6(a), §10) and the "residual gap" rationale (§12) DO NOT EXIST for these arms while the THP budget stays 0; the §15 parked "advice budget bypass" knob loses its motivating basis under the same condition. No rule or threshold changes.

**E4 — §13 line-count figures are stale after implementation.** §13 quoted `arm.rs` at 718 lines and `thp.rs` at 824; the implemented tree has `arm.rs` 763, `thp.rs` 883, `dispatch.rs` 562, `p429_diag.rs` 563, and the new `p606_stack.rs` 243 — all under the 1000-line cap; `enabled.rs` remains exactly 1000 lines (untouched).

**E5 — P606 arm records carry no `thp_config` field.** `enabled.rs` appends `thp_config` to a run record via a HARDCODED arm list (`examples/g1_wild_judge/enabled.rs:640-655`) that predates the four P606 arms, so P606 arm records contain the `os` prefix without `thp_config`; `enabled.rs` (exactly 1000 lines) was deliberately not grown to include them, and the slot-1 digest does not require the field for the new arms. Recorded as a known, intentional deviation.

**E6 — activation-oracle scope.** The THP-activation oracle machinery is extended to the four new arms through their explicit dispatch handling (`examples/g1_wild_judge/dispatch.rs:127-130,139,292-295,304,457-460,469`) and the slot-1 digest's `oracles` section (`docs/perf/p606/p606_s1_digest.py:80,312`); the design's §14 oracle wording ("as P601 required of thp arms") applies to all four P606 coverage/control arms accordingly.

**E7 — §14's phase premise ("exactly 0 in phase") is wrong for the lowered-minimum arms.** The design's §14 assumption that the phase scenario never exercises THP advice does not hold for arms whose THP block minimum is lowered below 2 MiB: in slot-1 attempt 1 (CI run `50216147589`), arm `p606_u256k` (UsablePrefix, min 256 KiB) recorded `advised_bytes_delta` > 0 in phase (observed 3179282432), and the judge's THP-activation oracle (`examples/g1_wild_judge/thp.rs`, "exactly 0 in phase") failed all 25 of that arm's phase launches with exit code 2. Arm `p606_p256k` (PayloadPrefix) is blind below 2 MiB and records 0, and the remaining arms record 0 in phase. Fix as implemented: the "exactly 0 in phase" restriction is NOT applied to the four P606 arms in phase (the `> 0` requirement in `large`/`large_dense`/`wild` is unchanged); consequence: phase stays a guard scenario ("price"), and `advised_bytes` there is recorded descriptively, with no thresholds.

**E8 — P606 arm records carry no `p600_stack` field either.** Beyond the missing `thp_config` (E5), P606 arm records do not carry a `p600_stack` field; the slot-1 validators, the synthetic record generator, the fixtures and the slot-1 emulator were aligned to the real record shape (no `p600_stack` required for P606 arms).

**E9 — honest record of attempt 1: infrastructure failure, not a measurement.** Slot-1 attempt 1 (CI run `50216147589`) failed on infrastructure — a fail-closed reducer rejection of the real record shape (missing `p600_stack`) plus the phase activation-oracle failure (E7) — NOT on any allocator behavior. The attempt-1 data, before and after the fixes, contribute NO measurement; the slot-1 result will be obtained ONLY by a re-dispatch after the fixes. The parent's informal pre-fix skim of the attempt-1 raw records was informal (no reducer, no decisions taken); the verdict comes only from the re-run.
