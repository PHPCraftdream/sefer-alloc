# P605 — Large allocator THP-advice coverage: code-reading study

Date: 2026-12-18. **No measurements, no runs, no builds** — this is a pure code-reading study that reuses ALREADY-COLLECTED P604 data as data (CI run 50183747233; local archive `.rush/p670run/p604-large_dense/` (`digest.txt`, `diag.jsonl`), referenced read-only). The P604 results package is being prepared in a parallel worktree; P605 does not duplicate it — P605 supplies the code-side map the P604 design registered as its next step. No allocator code, defaults, or APIs are changed by this document; no verdict below rests on a number obtained by running something (per the CLAUDE.md R22-14 boundary rule this report cites no measured numbers of its own).

## Allocator layer under test

The judge invokes `SeferAlloc` through direct `GlobalAlloc` trait calls in `examples/g1_wild_judge` (`dispatch.rs`); it is **not** installed as a `#[global_allocator]`, and `mi` runs via a direct mimalloc binding. Every statement here applies to that judge direct-call path only; nothing constrains `System` or any global-allocator path (same convention as P603/P604).

File abbreviations used throughout:

- **AFL** = `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs`
- **LARGE** = `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs`
- **AHP** = `crates/platform/aligned-vmem/src/api/advise_huge_pages.rs`
- **OS** = `crates/platform/sefer-platform/src/os.rs`

Marking convention: **OBSERVED** = read directly from collected data or code; **HYPOTHESIS** = code-based explanation, never a conclusion.

## 1. Advice-coverage map of the Large allocator paths (Q1)

Every path that creates / extends / splits / returns-to-cache / reuses mmap ranges. Verified by reading the code (spot re-verified in this worktree; corrections to the task brief are noted in §6).

| # | Path | What is mapped/changed | Advice applied? + exact sub-range | Conditions | file:line |
|---|------|------------------------|-----------------------------------|------------|-----------|
| 1 | Fresh Large reservation, aligned path (`align < SEGMENT`) in `alloc_large_slow` | mmap of the whole usable span via `Segment::reserve` (4 MiB multiples) | **YES** — `MADV_HUGEPAGE` on `[0, given)` segment-relative; `given` = floor-to-2-MiB of `min(payload_end, usable_span)` (PayloadPrefix) or `usable_span` (UsablePrefix); **never covers bytes outside `[0, given)`** | feature `alloc-decommit` + not `numa-aware` (LARGE:720); origin allowed (AFL:129-137); `request_size >= effective_min_bytes` (AFL:174-196); policy not Off (AFL:166-173); budget ledger (AFL:237-247) | OS:255-271; AFL:229-233; `thp_advice.rs:29-46`; LARGE:719-721 |
| 2 | Below-minimum fresh reservation, servable (`request_size < min_bytes`, some span can serve minimum) | mmap happens later via path 1 geometry, no policy applied | **NO advice, NO nh pin, plain early return `(0,0)`** — flag-less VMA. Under THP2 (min 2 MiB) every request < 2 MiB lands here | `can_serve_minimum` true | AFL:181-189 |
| 3 | Below-minimum, nothing can ever serve minimum | same fresh span | **`MADV_NOHUGEPAGE` whole usable span** (shipped PR 394 pin) | `can_serve_minimum` false | AFL:190-196; AHP:35-78, :64 |
| 4 | Auto-mode control selection | fresh span | **`MADV_NOHUGEPAGE` whole span** when the per-size-group controller says skip | mode `Auto`, controller not selected | AFL:199-216 |
| 5 | Biased reservation (`align >= SEGMENT`) | whole span via `Segment::reserve_biased` | **NO advice at all**; `thp_charge = 0` hardcoded; comment "biased and NUMA paths bypass it" | `align >= SEGMENT` | LARGE:667, :719; OS:186-247 |
| 6 | NUMA-aware reserve paths | node-local span | **NO advice**; tuple `(usable, 0, 0)` | feature `numa-aware` (inactive in P604 arms) | LARGE:762-763 |
| 7 | `large-reserved-capacity` over-reserve | reserved tail beyond usable | advice **never reaches the reserved tail** (doc note at AFL:226-228); feature not enabled in judge builds (Cargo.toml:2979 required-features) | feature `large-reserved-capacity` | AFL:226-228 |
| 8 | Large-cache hit (reuse) | no mapping change | **NO advice deliberately** — "never for a cache hit or an in-place growth" (AFL:48-52); original VMA flags, incl. the `[0,given)` hg prefix + flag-less tail, preserved verbatim across reuse (debug assert LARGE:436-442) | cache hit | LARGE:351-503 |
| 9 | Large-cache deposit | mapping enters cache unmapped-state unchanged | **no advice mutation**; flags persist; admission loop | deposit budget/admission | LARGE:906-951 |
| 10 | Cache eviction / terminal release | `munmap` of the whole reservation | no advice involved; charged mappings give budget back only after confirmed native release | release path | LARGE:991-998; `mem/release_large_mapping.rs:12-26` |
| 11 | OPT-G grow-in-place realloc | no mmap; grown region `[given, new_payload_end)` flag-less forever | **no advice on the grown region** | OPT-G preconditions; irrelevant to large_dense (diag shows `realloc_calls: 0` in every P604 record) | `realloc_fastpath.rs:250-291`, preconditions :167-204 |
| 12 | Moving realloc fresh destination | fresh span via path 1 | advice via path 1 with origin `ReallocMove`, separate `huge_page_realloc_min_bytes` knob | origin `ReallocMove` | LARGE:528, :721; AFL:174-180, :129-137 |
| 13 | Small/primordial segments, small pool | 4 MiB `SEGMENT` maps | **no advice anywhere** — the only call site of `advise_fresh_large` is LARGE:721 | n/a | OS:80; LARGE:721 |
| 14 | `set_huge_page_policy` | publishes a versioned policy tuple | affects **fresh reservations only**; existing VMA policies are never revisited | runtime API | `src/global/sefer_alloc/core.rs:648-653` |

Geometric facts (OBSERVED, code): `SEGMENT = 4 MiB` (OS:80); advice granule is 2 MiB with floor rounding (`thp_advice.rs:20,45`); the advised range always starts at mapping offset 0 (AFL:50-52 doc, AFL:253 call `try_advise_huge_pages_range(0, given)`). Therefore a flag-less region can only be (a) an intra-span tail `[given, usable)`, or (b) a whole mapping that never received positive advice (paths 2, 3, 5, 6, 13). No partial munmap/split of Large blocks exists anywhere (path 10 maps whole reservations); kernel VMA splitting of a Large reservation arises only from madvise itself at `given`.

## 2. What large_dense produces, per path (Q2)

Facts from code (OBSERVED): `large_dense` fills until `live >= GiB·scale` with block sizes drawn `log_size(64 KiB, 32 MiB)` (`scenarios.rs:599-603`), then `5000·scale` random replacements, each fresh allocation page-touched (`scenarios.rs:615-647`). The judge's alignment is small (`ALIGN = 8`, `scenarios.rs:783` — note: the task brief placed this in `arm.rs`; it is in `scenarios.rs`), so `align < SEGMENT` always ⇒ the aligned path (row 1) only; the biased path (row 5) is never taken. Arms: `sefer_thp2` = `THP2_CONFIG` = `huge_page_mode(Always)` + `huge_page_block_min_bytes(2 MiB)` (`examples/g1_wild_judge/thp.rs:196-198`); extent/origins stay at the shipped defaults `PayloadPrefix` / `Both` (`sefer-policy .../origin_config/thp_extent.rs:14`, `thp_origins.rs:19`); cache2g adds `budget_bytes`/`headroom_bytes` 2 GiB (`p601_stack.rs:88-91`); the prefix arm adds ONLY `prefer_used_large_prefix(true)` (`p601_stack.rs:110-111`), a cache-slot-selection flag that does not touch advice geometry (`large_dense_flags.rs:52-54, :279`); `stack_b` = P600 stack arm B (`p600_stack.rs`). Judge builds exclude `exact-span-large`, `large-reserved-capacity`, `numa-aware` (Cargo.toml:2979) ⇒ every Large span is a whole 4 MiB multiple, reserved == usable.

Predicted fresh-mapping shapes (PayloadPrefix, min 2 MiB) — code-derived, arm-independent:

- Request `S >= 2 MiB`, header offset `h`: span = `4 MiB · ceil((h+S)/4 MiB)`; advice `[0, floor((h+S)/2 MiB)·2 MiB)` ⇒ the VMA splits into an hg prefix + a flag-less tail of 2 or 4 MiB.
- Request `< 2 MiB`: span = 4 MiB, no advice, no pin (path 2 early return) ⇒ a fully flag-less 4 MiB VMA.
- Kernel merge of adjacent same-flag anonymous VMAs ⇒ flag-less VMAs of size ≡ 0 or 2 (mod 4 MiB), 2 MiB-aligned start, immediately following an hg VMA. This matches the P604 K-list shapes (OBSERVED: merged runs of 23,068,672–58,720,256 B with `prev_is_hg=True`, `start % 2 MiB == 0`, `size % 2 MiB == 0`, `THPeligible=0`, partially resident, on the thp arms). NOTE: the task premise of 16–64 MiB allocation sizes is corrected by the code — the actual drawn range is 64 KiB–32 MiB.

Per-question analysis:

- (a) Advice on `[offset, offset+len)` inside a reserve → split → hg part + flag-less remainder: CONFIRMED BY CODE as the only intra-reservation split mechanism; because advice is at offset 0, hg always precedes flag-less — consistent with `prev_is_hg=True` throughout the P604 K-list (OBSERVED).
- (b) Over-reserve slack: not present in judge builds (features off, Cargo.toml:2979); the residual within-span slack is exactly the `[given, usable)` tail.
- (c) Cache reuse / prefix: advice is preserved on reuse and deposit (rows 8, 9); the prefix flag changes slot selection only (LARGE:344-347, `large_dense_flags.rs:279`) ⇒ it cannot change residual shares — consistent with the prefix arm ≈ cache2g arm in P604 (OBSERVED in data).
- (d) Grow-in-place is irrelevant for large_dense: `realloc_calls: 0` in every diag record (OBSERVED).
- (e) Biased bypass is unreachable in these arms (`align = 8 < SEGMENT`).
- (f) All four thp arms share the identical THP2 tuple (Always @ 2 MiB, PayloadPrefix) and the same scenario RNG ⇒ same spans; the differing knobs (cache budget, prefix preference) alter which slots stay cached, not which byte ranges get `MADV_HUGEPAGE` ⇒ near-identical residuals are expected, and the code is arm-independent: the AFL extent computation + below-min early return (AFL:181-196, :229-233).

`sefer`-without-lever arm: default `min_bytes` 8 MiB ⇒ requests < 8 MiB go through the shipped NOHUGEPAGE pin (path 3 / PR 394), producing the observed nh 8 MiB VMAs (K-list class nh, 8,388,608 B each; 74% of non-THP Rss per P603/P604 data — OBSERVED, consistent with P303/P404).

## 3. THPeligible=0 on flag-less VMAs under host madvise (Q3)

Under `enabled=madvise`, PMD-THP eligibility requires `VM_HUGEPAGE` (`MADV_HUGEPAGE`); a VMA with no advice reports `THPeligible=0`. This is **consistent with** "advice was never applied to that range" but is **not proof**. Alternatives and discriminators:

1. **Advice attempted but kernel-refused** (UnknownPartial path AFL:279-295; AHP:171-175) — discriminator: `AdviceCapture` events (`aligned_vmem::AdviceEvent::unknown_advice`, AFL:281-289); count refuse events per arm. Existing diag shows nonzero `thp_advised_bytes_delta` on thp arms (OBSERVED, e.g. 2,053,111,808 B on `sefer_thp2`) but no per-event refuse log exists in the collected data.
2. **nh-neighbor merge stripping hg**: refuted — kernel merge requires identical flags, and P604 data show `dual_flagged_vmas` median 0 in every rep (OBSERVED).
3. **Size/alignment ineligibility**: would leave the class `hg`, not `none`; the classifier keys on flags — refuted (code + data).
4. **khugepaged/defrag timing**: affects residency, not flags or eligibility.
5. **Flags lost across munmap/remap churn**: re-mapped slots get fresh advice (path 1), so any loss reduces to path 2 — indistinguishable without telemetry.

Best discriminator (proposal): fresh-reservation advice telemetry with fields `origin, request_size, usable_span, payload_end, given, outcome ∈ {advised, below_min_skip, off_pin, control_pin, refused_os_code, presyscall, budget_zero}, mapping_base, mapping_len, advised_abs_range`. Every AFL branch already computes these values; the `bench-internals` AdviceCapture currently records only fresh/accepted/unknown events (AFL:140/:157, :257-265, :281-289).

## 4. Hypothesis ranking (Q4)

- **H1 (dominant) — HYPOTHESIS, consistent-with-observation.** Flag-less residual = kernel-merged runs of (i) below-min fresh mappings (path 2: requests < 2 MiB → whole 4 MiB flag-less spans, no pin) plus (ii) intra-span un-advised tails `[given, usable)` of >= 2 MiB mappings, coalesced. Predicts none-class VMA sizes ≡ 0 or 2 (mod 4 MiB), 2 MiB-aligned starts, `prev_is_hg=True`, `THPeligible=0`, partial residency. OBSERVED: every P604 K-list row on the thp arms fits (sizes 23,068,672–58,720,256 B, RSS 9,840–26,436 KiB per row, `prev_is_hg` 34–39 of 40; all `size % 2 MiB == 0`). Refutation possible in already-collected data: a none-VMA with size not ≡ {0, 2 MiB} (mod 4 MiB), or a none-VMA PRECEDING its hg neighbor (advice is always a prefix) — the order oracle (`vma_order_valid` true in all P604 reps, OBSERVED) validates ordering and no K-list row violates the mod-4 prediction, so H1 stands **unrefuted, not confirmed**. Separating diagnostic: the §3 telemetry + per-mapping `given` vs span.
- **H2 advice-refusal residuals — HYPOTHESIS.** Refutable by zero `unknown_advice`/`refused_os_code` events in telemetry; existing data cannot show it.
- **H3 small-pool/primordial segment runs merging into the same none class — HYPOTHESIS.** Sizes would still be 4 MiB multiples; separation needs mapping-kind tagging in telemetry or a route-directory dump cross-reference.
- **H4 biased/NUMA bypass — refuted by code** for these arms (`align = 8 < SEGMENT`; `numa-aware` off in judge builds). OBSERVED (code).
- **H5 reserved-capacity/exact-span slack — refuted.** Features absent from judge builds (Cargo.toml:2979); slack would give non-4-MiB-multiple sizes, never observed. OBSERVED (code + data).
- **H6 "hg present but not backed" (TH11-style) — refuted by P604 data.** hg-cell non-THP Rss ≈ 20 KiB total on thp arms; hg ranges are fully huge-backed. OBSERVED (data).

Summary mark-up: §1 table and §2 shapes = OBSERVED (code); §3/§4 mechanism attributions = HYPOTHESIS; K-list/cross-table figures = OBSERVED (P604 data).

## 5. Lever candidate (proposal only, no implementation)

**`huge_page_cover_whole_span`** — opt-in flag, default off, per the owner rule of 2026-12-16 ("a change that wins on one parameter and loses on another ships as a user flag"). Proposal: extend advice from `[0, given)` to the whole flag-less extent of a fresh mapping — i.e. advise `[0, usable_span)` (the `ThpExtent::UsablePrefix` variant already exists: `thp.rs:269-281` arm `sefer_usable8`; AFL:229-233 already selects it) AND apply advice to below-min mappings (path 2, AFL:181-189) instead of leaving them flag-less, both behind the flag. Sites to change: AFL:229-233 (extent selection), AFL:181-189 (below-min branch), `crates/core/sefer-policy/src/policy/large_thp_runtime/state/origin_config/thp_extent.rs` if a new enum value is preferred over a bool. Affected invariants/tests: fresh-premise ordering contract (AFL:96-102, NOHUGEPAGE-before-first-touch), budget-ledger give-back symmetry (AFL:237-247, :275; `mem/release_large_mapping.rs:18-25`), `ThpAdvice` extent pure-geometry tests in `crates/core/sefer-policy/tests/` (e.g. `large_thp_request_group_index.rs`), cache-reuse charge-stability debug asserts (LARGE:419-442); ghost/ordering inventory unaffected (a first-config cell like `large_dense_flags.rs:52-54`); AdviceCapture needs a new variant for the covered-tail record.

Cost side already measured (prior art, cited not re-measured): P415 `large` RSS +153.0 MiB for thp2 on sparse `large` (VIOLATION of the dual rule), P316 0/36 cells — hence opt-in only. Memory-rule context (card 162, quoted verbatim below): dual RSS rule is "ratio > 1.10 AND delta > 64 MiB", a breach requires BOTH; P601 CI uppers vs `mi` on dense are 2.382975–2.859457 (AMD) / 1.387735–1.558390 (Intel, replicate); P415 `large` thp2 1.1653 slower +153.0 MiB; P415 large_dense thp2 −13% at identical RSS (ratio 1.0000).

## 6. Corrections made to the task brief during verification

OBSERVED (checked in this worktree before quoting): (1) the "biased and NUMA paths bypass it" comment is at LARGE:719 (not :708), with the `advise_fresh_large` call at LARGE:721; (2) `ALIGN = 8` is at `scenarios.rs:783`, not `arm.rs:783`; (3) `sefer_usable8` lives at `thp.rs:269-281`, not :206-214; (4) K-list RSS range is 9,840–26,436 KiB per row (not 12.9–18.9 MiB); (5) the origin filter is AFL:129-137 and the origin-allowed check returns at AFL:135-137; all other quoted line numbers re-verified unchanged.

## Prior art (compact digest, with dates/IDs where present)

- **P289** — THP-always attribution: Sefer-specific regression; resident fraction 0.44/0.45 on sparse mappings; NOHUGEPAGE lever named.
- **P290** — NOHUGEPAGE on sub-minimum fresh Large: CONFIRMED under always (RSS 1126→123 MiB on wild); shipped as PR 394; neutral under madvise.
- **P303** — kernel splits/merges VMAs at advice geometry ("16 fresh 4 MiB Large blocks … one merged VMA" on base); pin neutral under madvise except `large` 1.018 [1.004; 1.033].
- **P316** — lower THP minimum REJECTED: 0/36 cells, `large` slower 1.197–1.199 thp2; under always restores the wild regression; 4 MiB costs 24% RSS on `large`.
- **P400** — tail model, NOT DECIDABLE, no prototype; correction recorded there: sub-8 MiB fresh Large mappings are nh-pinned, not left alone.
- **P404** — design+results: None class confirmed; 4–8 and 8–16 MiB bins carry 55.83% + 43.70% of non-THP Rss on arm b; recommendation: global huge-backing of 4–16 MiB opt-in only.
- **P415** — review+results: max/range API deferred; global minimum rejected; large_dense thp2 −13% at identical RSS; `large` +153/+99 MiB VIOLATION; user-set size is the control.
- **P429/P600** — prefault/prefix/idle levers measured under flags; prefault stacks breach the dual rule on sparse `large`.
- **P601 + replicate** (runs 49927553310 / 49977963216) — all five lever stacks win >= 5% vs `sefer` on large_dense in both runs; NO `mi` parity; exactly one memory breach: `large` × `sefer_stack_b` +335.554688 MiB.
- **P602** — kernel/page-fault class dominates the residual (OBSERVATION, not causal); lever choice UNKNOWN.
- **P603** (run 50117621614) — Variant A: row e TRIGGERED (top bin < 0.50 share on all thp arms), attribution undecidable; a1 NOT SUPPORTED 0/4 — the nh pin population vanished on thp arms (nh 91 → 0); confound recorded: kernel VMA merge.
- **P604** (run 50183747233) — Variant B per-VMA design; suffix arithmetic ∈ {0, 2, 4} MiB; decision rule: class >= 0.5 non-THP Rss on >= 2/4 arms. Its §5–§8 machinery is NOT restated here — reference only.
- **Card 162, `docs/perf/OPEN_ITEMS.md`** (entries around lines 322-344): "per-cell RSS owner rule (≤ +10% median ratio OR ≤ +64 MiB median delta, both alternatives evaluated per cell)" with the breach rule (ratio > 1.10 AND delta > 64 MiB); current CI uppers 1.387735–1.558390 (Intel Xeon Platinum 8573C, P601 replicate) and 2.382975–2.859457 (AMD EPYC 7763, P601 first run); status OPEN, "no arm near the 1.10 parity bound in either run".

**Do-not-re-propose list** (from card 162 and prior reports): system THP always; global lowered minimum; nh pin (done — population nh=0 on thp arms); noadv/off (1.635–2.301× slower on dense); max/range API (deferred); cache-budget arms alone (improvement, not parity); prefault stacks (breach the dual rule on `large`); idle release (strictly opt-in); re-running P601/P602/P603 Variant A; P344 uniform advice over the whole raw small-segment reservation (NO-GO); a global `huge_page_realloc_min_bytes` conclusion (P410: 1 MiB only).

**P605's contribution vs prior art:** P604 data show the residual on thp arms is 100% class none (P604's own H8 suffixes ∪ H10 below-minimum naming); P605 supplies the code-side map of exactly which paths leave none extents (path 2 below-min skip + path 1 `[0,given)` prefix tails), and proposes the coverage lever under the owner flag rule — consistent with P604's registered next step, not duplicating its design machinery.

## Explicit non-claims

- The mapping of residual VMAs to specific code branches (H1) is a **HYPOTHESIS** fitting OBSERVED shapes and verified code geometry.
- Proven (code-read, OBSERVED): which code paths apply advice, where, and under which conditions (§1, §2).
- NOT proven: that H1 (rather than H2/H3) produced the observed residual.
- The §3 advice-telemetry diagnostic is the separator; until it runs, H1 stands unrefuted, not confirmed.
