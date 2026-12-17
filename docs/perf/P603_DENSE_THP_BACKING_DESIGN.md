# P603: Dense `large_dense` THP-backing attribution — tail-diagnostic slot on the P601 THP arms (task #487, design only)

## 1. Scope

Design document only. No measurement was run for P603, no CI slot was dispatched, and no runtime code, `Cargo.toml`, `.github/**` or default was changed. The only artifacts of P603 are this document, one Update line in card 162 of `docs/perf/OPEN_ITEMS.md`, and a CHANGELOG `[docs]` line. The proposed diagnostic (§7) is NOT implemented here; implementing and dispatching it is a separate, future, preregistered task.

Every numeric or code claim below carries a source (`path:line` read in this worktree, or a committed report line just re-read). Claims that could not be re-verified were removed, not reworded.

## 2. Prior art

| Source | What it established (verified line) | Host THP / CPU |
|---|---|---|
| P400 (`docs/perf/P400_LARGE_DENSE_THP_TAIL_RESEARCH.md`) | Model-only: 1,147 of 5,187 wave+replacement allocations Small-route, touched bytes 163,213,312 of 27,802,947,584 = 5.9% (P400:66); "The Large route models 4,040 allocations" (P400:66-67) — the 4,040 is the WAVE+REPLACEMENT total, not a replacement-phase count; hypotheses H1/H2/H3, verdict NOT DECIDABLE | n/a (no measurement) |
| P404 (`docs/perf/P404_LARGE_DENSE_TAIL_DIAGNOSTIC_RESULTS.md`) | Per-size-bucket census at `large_dense` `live_peak` for `b`/`cache2g`/`mi` ONLY (P404:12 label line; host AMD EPYC 9V74, `enabled=madvise`, `defrag=madvise`, khugepaged 0 — P404:13); "None is confirmed." (P404:43); hg/nh intersection unrecoverable from aggregates (P404:38); census cost NOT measured as acceptable (P404:20, P404:37) | `madvise`; AMD EPYC 9V74 (P404:13) |
| P303 (`docs/perf/P303_LARGE_NOHUGEPAGE_FINAL_PATCH.md`) | The `MADV_NOHUGEPAGE` pin SHIPPED: "PR 394 is merged" (P303:15); under `always` large gains, under `madvise` "the patch is neutral except in `large`" … "except `large` 1.018 [1.004; 1.033]" (P303:11); scenario set includes `wild`/`phase`/`large`/`grow64`/`grow1k`/`growmix`/`regrow` (P303:9-10) — `large_dense` NOT in it | Modes written AND read back; AMD EPYC 9V45 (P303:7) |
| P315 (`docs/perf/P315_THP_ADVICE_LEVER.md`) | `huge_page_mode(Always)` + 1 MiB minimum speeds the x2-to-4-MiB chain; advised/sefer ratios 0.506 [0.492; 0.519] – 0.798 [0.775; 0.822] over the three hosts (P315:11); "No default is changed here." (P315:15) | `madvise` (P315:3) |
| P353 (`docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md`) | Threshold lever helps dense time but violates the per-cell RSS guards on sparse `large`; every adoption question is "an owner decision" (P353:188) — no "user flag only" phrase exists in P353 | CI hosts |
| P381 (`docs/perf/P381_DENSE_LARGE_PARITY_RESULTS.md`) | `p381_large_cache_hits` medians on `large_dense`: `b` 3819, cache512m 3815, cache1g 3847, cache2g 3847 (P381:129-132) | CI host |
| P415 results (`docs/perf/P415_HUGE_PAGE_SIZE_THRESHOLDS_RESULTS.md`) | thp-arm TIMING on `large_dense` already measured: thp2/`sefer` 0.8712 [0.8620; 0.8805], thp4 0.9190 [0.9017; 0.9366], thp2/`mi` 2.4556 [2.4177; 2.4942], peak-RSS ratio 1.0000, delta 0.0 MiB; `large` thp2 1.1653, RSS +153.0 MiB VIOLATION (P415:35, P415:44-45) | THP `madvise`; one host per scenario |
| P601 + replicate (`docs/perf/P601_DENSE_NO_PREFAULT_RESULTS.md` run 49927553310; `docs/perf/P601_REPLICATE_RESULTS.md` run 49977963216) | All five P601 arms win ≥5% vs `sefer` on `large_dense`, uppers ≤ 0.95 (P601:31: thp2 0.840339 … stack_b 0.738311); no `mi` parity in either run — direct paired arm/`mi` CI uppers 2.382975–2.859457 (first run) and 1.387735–1.558390 (replicate) (P601_REPLICATE:24, :35); exactly one memory breach: `large` × `sefer_stack_b` (P601:50) | One host per scenario per run, never pooled |
| P602 (`docs/perf/P602_DENSE_RESIDUAL_GAP_ATTRIBUTION.md`) | Archive-only attribution of the residual dense gap to the kernel/page-fault class on both hosts (P602:33 verbatim, incl. "the lever choice stays UNKNOWN"); GENERATED `q1`/`q2`/`q3`/`ranges` blocks (§3.1 below) | Derived from the P601 archives |
| P344 (`docs/perf/P344_VMA_UNIFORM_ADVICE_NO_GO.md`) | Measurement-only `p344_uniform_advice` prototype: advising the WHOLE raw small-segment reservation collapses the VMA count with stable RSS and time at the noise floor — NO-GO; per-VMA `hg`/`nh`/`neither` census of small segments in its summary (P344:3, P344:11) | CI hosts; no `large_dense` scenario |
| P502/P380 (`docs/perf/P502_P380_LARGE_DENSE_FLAME_SPLIT.md`) | Offline, read-only split of the committed `large_dense` flame graphs; creates no new measurement (P502:1, P502:9-11); `page_fault_any_exc` is a BROAD page-fault group covering read, write, instruction, and other fault classes, with no write-fault inference (P502:149) | n/a |

Not surveyed here: any other report. P289/P290/P314/P316/P238/P358/P410/P424/P429/P455/P463/P600 are cited via card 162 of `docs/perf/OPEN_ITEMS.md` where needed (e.g. the owner rule of 2026-12-16, P463's `causal_decision=NONE`).

## 3. Facts (observations; quotes verbatim)

### 3.1 P602 GENERATED `q1` block, `large_dense` (source lines 74-83 and 108-110 of `docs/perf/P602_DENSE_RESIDUAL_GAP_ATTRIBUTION.md`; n=5 diagnostic medians, whole-process counters, hosts never pooled)

| Arm (first run) | faults med (min–max) | p381_cache_hits med | seg_reserved med | peak_rss med | anon_huge_peak med | non_huge_resident_pages_est |
|---|---:|---:|---:|---:|---:|---:|
| mi | 1591 (1538–1647) | 0 | 0 | 1 898 258 432 | 1 893 728 256 | 1106 |
| sefer | 204 431 (195 015–214 465) | 3809 (3790–3819) | 226 (204–234) | 2 036 920 320 | 1 256 194 048 | 190 607 |
| sefer_control | 204 430 (195 013–214 465) | 3809 (3790–3819) | 226 (204–234) | 2 036 895 744 | 1 256 194 048 | 190 601 |
| sefer_thp2 | 152 819 (146 470–162 347) | 0 (0–0) | 226 (204–234) | 2 036 924 416 | 1 449 132 032 | 143 504 |
| sefer_cache2g | 190 608 (190 396–209 349) | 3818 (3800–3847) | 198 (194–225) | 2 055 135 232 | 1 285 554 176 | 187 886 |
| sefer_thp2_cache2g | 142 574 (142 363–157 227) | 3818 (3800–3847) | 198 (194–225) | 2 055 139 328 | 1 476 395 008 | 141 295 |
| sefer_thp2_cache2g_prefix | 138 018 (137 683–153 655) | 3818 (3803–3848) | 197 (191–225) | 2 039 574 528 | 1 478 492 160 | 136 983 |
| sefer_stack_b | 142 577 (142 366–157 228) | 3818 (3800–3847) | 198 (194–225) | 2 055 118 848 | 1 476 395 008 | 141 290 |

Replicate (P602:108-110): `sefer_thp2` faults identical (152 819), `sefer` 204 429, `sefer_control` 204 433 — runs never pooled, never called identical.

**Mechanism note.** `sefer_thp2`'s `p381_cache_hits` median 0 is NOT a measurement of zero cache hits: the counter is not instrumented for `sefer_thp2` — in the `p381_large_cache_hits_post` match (`examples/g1_wild_judge/diag.rs:473-497`) `sefer_thp2` is one of the arms falling into the catch-all `_ => 0` (explicit arms exist for `sefer`, the cache arms, the stack arms and the thp2_cache2g arms). Cache hits of `sefer_thp2` are therefore NOT OBSERVED, not absent. `sefer_control` runs as arm `sefer` (`docs/perf/p601/p601_slot.yml:85` and `:99`: `case "$lab" in sefer_control) arm=sefer`), which is why it shows 3809. The identical `seg_reserved` trajectory of `sefer`/`sefer_control`/`sefer_thp2` (226, 204–234, table above) is CONSISTENT with the same fresh-reservation/cache trajectory in the thp arms as in `b` — a descriptive association (P602 `q1`), not proof.

P602's own gloss (P602:162): "The `est non-huge resident pages / med faults` column is a DESCRIPTIVE association of whole-process counters (est non-huge resident pages = (peak_rss_med − anon_huge_peak_med) / 4096, denominator median faults inline), n=5, NOT a causal claim, hosts not paired."

### 3.2 P404 census at `large_dense` `live_peak` (source: P404 lines 12-13, 20, 24, 27, 29, 31, 37, 38, 43, 46; medians over 10 reps)

- `b` (arm sefer): 4–8 MiB bin — 241.5 mappings, Rss 425,670 KiB, AnonHugePages 18,432 KiB, hg 5 / nh 91 (P404:24). 8–16 MiB bin — Rss 585,044 KiB, AH 266,240 KiB, hg 26 / nh 25 (P404:24). ≥16 MiB bin — 41 mappings, Rss = AH = 976,896 KiB, hg 41 / nh 0 (P404:24). Non-THP Rss 729,472 KiB; bin shares 55.83% / 43.70% (P404:27); 181,621 4-KiB pages = 89.02% of fault median 204,021.5 (P404:144; correction note P404:5).
- `cache2g`: 187,085 pages = 98.36% of 190,198 (P404:185). `mi`: two ≥16 MiB mappings, Rss = AH = 1,849,344 KiB, THP fraction 99.76% (P404:29).
- Phase coverage: `b` 203,863 / 204,021.5 = 99.92%, `cache2g` 99.92%, `mi` 86.00% (P404:31). D1/D5 exist only at `live_peak` (P404:75).
- RSS self-consistency: "recomputed medians 0.008% / 0.007% / 0.001% for `b` / `cache2g` / `mi`, matching the stored `rss_gap_pct`; never over 5% in any rep" (P404:39).
- Aggregate-only caveat (P404:38): "the raw records store aggregate hg/nh **counts only**, not per-VMA identity, so the hg/nh **intersection cannot be recovered**; any residual "no-flag mapping" count requires the **disjoint assumption** and is not evidence about the real overlap" (truncated; the sentence continues "(the generated block states this verbatim per label)").
- Verdict (P404:43): "**None is confirmed.**" Census cost (P404:20, P404:37): the only background estimate is `mi`-based, "explicitly not universally transferable", and "**no attribution certainty** is claimed for any arm".

### 3.3 P601 arms (verified in §2 row); host THP mode of the P601 hosts is UNKNOWN — no archive member records `/sys/kernel/mm/transparent_hugepage/*`, and D6, which would have recorded it, was inactive (`docs/perf/p601/p601_slot.yml` sets only `WJ_P601_LABEL`; grep: zero matches for `G1_TAIL_DIAG`/`G1_SMAPS_SNAPSHOT`).

INF (bounded inference only): P601 hosts were not THP `never`, because `mi`'s anon_huge_peak ≈ peak_rss in the P602 `q1` table above is impossible under `never`; the exact bracket-selected mode is NOT recorded.

## 4. Code reading (verified in this worktree)

- The judge calls `SeferAlloc` methods DIRECTLY (`examples/g1_wild_judge/dispatch.rs:75` `SEFER.alloc`, `:219` `SEFER.dealloc`, `:363` `SEFER.realloc`; `mi` via `static MI: mimalloc::MiMalloc` at `examples/g1_wild_judge/enabled.rs:197`), NOT through a `#[global_allocator]`.
- `large_dense` (`examples/g1_wild_judge/scenarios.rs:599-658`): fill loop `r.log_size(64 << 10, 32 << 20)` + immediate `touch_pages` (scenarios.rs:602-604), then replacement iterations with `log_size` at `:643` and touch at `:645`, ended by `free_all(run, v)` at `:658`. `log_size` is log-uniform (`scenarios.rs:88-92`); `PAGE = 4 << 10` at `scenarios.rs:26`.
- D1 `tail_census` exists: `examples/g1_wild_judge/tail_diag.rs:77-93` — one `/proc/self/smaps` snapshot at `live_peak`, VMAs binned by size, each bin reporting count, summed `Rss`, summed `AnonHugePages`, and hg/nh VmFlags counts; pure `parse_smaps(&str)`. D5 `tail_rollup` at `tail_diag.rs:94-99`: `rss_gap_pct = abs(census_total_rss - rollup_rss) * 100 / rollup_rss` (0.0 when both zero; 100.0 when rollup is zero and census is not); a gap above 5% "is REPORTED, not a failure".
- D6 host-THP reader exists: doc block `tail_diag.rs:524-528` ("report the BRACKET-SELECTED mode"), fn `host_thp_now` at `:530-553`; read at baseline and end. Gate: `tail_diag.rs:450-452` — `enabled(scenario)` is true only for `scenario == "large_dense"` AND `G1_TAIL_DIAG` exactly `1`.
- Segment size: `pub const SEGMENT: usize = 1 << 22;` (4 MiB), every `Segment` aligned to it (`crates/platform/sefer-platform/src/os.rs:74-82`).
- Large THP advice: default `DEFAULT_MIN_BYTES = 8 MiB` (`crates/core/sefer-policy/src/policy/large_thp_runtime/thp_tuple.rs:95`); default mode `Always` on Linux with `alloc-decommit` and not `numa-aware`, else `Off` (`thp_tuple.rs:115-124`, inside `pub const DEFAULT`). Advice runs "once per fresh reservation, never for a cache hit or an in-place growth" (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs:48-49`); "The advised range always starts at the usable root (offset 0)" (`:50`).
- Pin: a below-minimum fresh Large request that neither the minimum eligible span nor `reserved_capacity` can serve is pinned with `MADV_NOHUGEPAGE` via `disable_thp_best_effort` (`advise_fresh_large.rs:181-196`; `MADV_NOHUGEPAGE = 15` at `crates/platform/aligned-vmem/src/api/advise_huge_pages.rs:58`); the comment at `advise_fresh_large.rs:190-193` states cache reuse and in-place growth cannot inherit a permanent no-THP policy. Eligibility: `request_size >= min_bytes` for `Always`/`Auto` (`crates/core/sefer-policy/src/policy/large_thp_runtime/thp_advice.rs:52-57`); advised extent floored to the 2 MiB granule (`thp_advice.rs:19-29`, floor `cap / Self::GRANULE * Self::GRANULE` at `:45`); issued via `try_advise_huge_pages_range(0, given)` (`advise_fresh_large.rs:253`).
- **Small segments ARE advised (not "flagless"):** `DEFAULT_HUGE_PAGE_AFTER_SEGMENTS = 1` (`crates/core/sefer-policy/src/large_cache_config.rs:358` — "the very first small segment of the process is the first to get the transparent-huge-page hint"), and every ORDINARY small-segment reservation from that threshold on calls `segment.advise_huge_pages()` (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs:303-305`, gate over `huge_page_after()`). The counter counts advice ATTEMPTS, not kernel acceptance. Any hypothesis of a "never-advised, flagless" small-segment population is therefore unsupported by the code and is NOT made here.
- Production does NOT include `large-reserved-capacity` (`Cargo.toml:561` `production = [...]` without it; feature defined at `Cargo.toml:446`).
- Large release is whole-mapping: `release_large_mapping` (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/release_large_mapping.rs:12-27`); "Never a partial unmap/decommit, never a loop or drain: one victim…" (`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_idle.rs:30-31`; the sentence continues "maximum per qualifying event.").

## 5. Hypotheses (P400 defines H1–H3; H1/H2/H3 definitions restated at P404:43, verdicts NOT DECIDABLE per P400 and "None is confirmed." per P404:43; further hypotheses are numbered from H4 in this document)

| # | Hypothesis | Evidence status |
|---|---|---|
| H4 | The residual non-huge residency/faults of the thp arms are dominated by FRESH sub-8 MiB Large mappings pinned `MADV_NOHUGEPAGE` at reservation time (the pin is a code fact, §4; cache hits never re-advice, §4). | Compatible: thp2 lifts anon_huge_peak 1 256 194 048 → 1 449 132 032 and cuts faults 204 431 → 152 819 (P602 `q1`, §3.1). In tension with P404 `b`'s 4–8 MiB bin only under the DISJOINT assumption (145.5 of 241.5 mappings without hg/nh), which P404:38 says "is not evidence about the real overlap". UNDECIDABLE from existing data. |
| H5 | Host THP mode governs fault-time backing of unadvised VMAs. | INDETERMINATE: P601 host modes unrecorded (§3.3). |
| H6 | The 8–16 MiB non-THP residency of the thp arms is dominated by advice misses (eligible-but-unadvised or granule-truncated spans). | OPEN: P404 `b` 8–16 MiB bin shows Rss 585,044 KiB with AH 266,240 KiB, hg 26 / nh 25 (P404:24) — compatible with H4 and H6 under aggregate-only data. |
| H7 | Small-route memory contributes to non-huge residency. | Minor contributor by P400's split: 1,147 requests, 5.9% of touched bytes (P400:66). Small segments ARE advised by default (§4), so they are not expected to be flagless. |

## 6. What stays unknown

Host THP `enabled`/`defrag` of the P601 hosts; the realized size histogram of the 4,040 Large-route allocations; per-VMA flag×Rss weights behind P404's aggregate counts (P404:38, unrecoverable); whether the thp arms' cache-hit trajectory equals `b`'s (counter not instrumented, §3.1). No causal lever is chosen by existing data (P602:33 "the lever choice stays UNKNOWN").

## 7. Proposed experiment (NOT implemented)

### 7.1 What is new over P404/P601/P415

Only attribution: the census/flag/Rss composition of the THP arms themselves (`sefer_thp2`, `sefer_thp2_cache2g`, `sefer_thp2_cache2g_prefix`, `sefer_stack_b` were never census-measured; P404:12 covers only `b`/`cache2g`/`mi`), plus D6 host mode recorded in-record (absent from every P601 archive, §3.3). No timing claim of any kind — P415 already measured thp-arm timing on dense (§2).

### 7.2 Variant A — no new code (preferred)

Copy `docs/perf/p601/p601_slot.yml` to a NEW `docs/perf/p603/p603_slot.yml` and keep ONLY diagnostic launches (no clean series). What CHANGES in the copied slot: (i) the diagnostic launches gain `G1_TAIL_DIAG=1` (activating D1/D3/D5/D6 — D3 `tail_phase_minflt` is mandatory while the diagnostic is active, `tail_diag.rs:73`, failure policy `tail_diag.rs:108`; gate `tail_diag.rs:450-452`) and optionally `G1_SMAPS_SNAPSHOT=1` (default omitted — one optional change); (ii) the arm list is REWIRED — the copied `Emit ABBA journals` step hardcodes the P601 arm set `--arms "sefer,sefer_control,sefer_thp2,sefer_cache2g,sefer_thp2_cache2g,sefer_thp2_cache2g_prefix,sefer_stack_b,mi" --clean-reps 20 --diag-reps 5` (`docs/perf/p601/p601_slot.yml:57`; `ARMS` at `docs/perf/p601/p601_slot_tools.py:36`), and this list must become the 6 P603 arms below; (iii) the downstream steps `Normalize collect`, `Reducer selftest` and `Reduce clean-only timing` (`docs/perf/p601/p601_slot.yml:106-117`) assume the 8-arm clean+diag layout and cannot run unmodified. Fixed arm set on `large_dense`, n=5 diagnostic reps, one host, one manual job: `sefer`, `sefer_thp2`, `sefer_thp2_cache2g`, `sefer_thp2_cache2g_prefix`, `sefer_stack_b`, `mi` — 6 arms × 5 reps = 30 judge runs. `sefer` and `mi` are IN-SLOT so every census comparison is intra-run (no cross-host comparison with P404/P601); no `ns_per_op` is computed or published.

Reduction: a NEW fail-closed digest `docs/perf/p603/p603_results_digest.py` modeled on `docs/perf/p404/p404_results_digest.py` (stdlib-only, in-memory tar reads, sha256 manifest verification, generated block + byte-compare check). Existing digests (`docs/perf/p601/p601_results_digest.py`, `docs/perf/p602/p602_attribution_digest.py`) and `docs/perf/p601/p601_slot_tools.py` stay untouched.

**Resolution power, stated directly.** Variant A yields: host-mode gating, row e, and a BIN-LEVEL (count-based) version of a1 — because `sefer` runs in the same slot, a1's bin comparison is intra-run. Row a2's attribution recording is bin-level (Variant A); its lever question is not resolvable from this slot either way. Rows c and d, and the Rss-weighted form of a1, are UNDECIDABLE under Variant A: aggregate bins carry only summed `rss_kib`/`anon_huge_kib` plus hg/nh counts (`tail_diag.rs:152-157`, `struct Bin`), not flag-conditional Rss or AnonHugePages, which bin an ordinary small-segment VMA lands in is not established (row c below). Row d is resolvable ONLY by Variant B; rows b and c likewise need Variant B (row b's criterion weighs unadvised Rss). Variant A is SUFFICIENT if the owner's question is answered by which bins remain non-huge under the thp arms relative to the same-slot `sefer`; it is insufficient for any claim that weighs pinned vs advised vs unadvised residency by Rss.

### 7.3 Variant B — minimal D1 extension (registered fallback, only if 7.2 leaves the preregistered table undecidable for lack of Rss weights)

Confined to `examples/g1_wild_judge/tail_diag.rs` (864 lines; limit 1000): inside the existing `parse_smaps` fold, each bin's accumulator gains hg/nh/neither-keyed Rss and AnonHugePages sub-sums (six integer fields per bin, same parsed fields, gate unchanged). Never both variants in one slot; Variant B needs its own preregistration.

## 8. Executable oracle (fail-closed)

1. Census self-consistency: per rep, full census (bins + named_special + file_backed) vs D5 rollup via `rss_gap_pct` (`tail_diag.rs:94-99`) — must be ≤ 5% in EVERY rep (P404:39 committed medians "0.008% / 0.007% / 0.001%", never over 5% in any rep). Any rep above 5% marks that rep INVALID and the slot's attribution UNDECIDABLE.
2. AnonHuge cross-check, honest: P404's committed census-AnonHuge vs judge `anon_huge_peak` checks read "100.00%" for all three labels (P404:116, P404:157, P404:198). No per-bin AnonHugePages equality against any rollup is asserted; they are REPORTED only. Bin assignment must be exhaustive.
3. D6 presence: `enabled`/`defrag` non-null in every diagnostic record's `tail_host_thp` fields.
4. No timing oracle: no `ns_per_op`, no clean/diag comparison, no cross-arm ratio from this slot.

## 9. Pre-registered decision table (registered BEFORE measurement; host mode from D6)

| # | Mode + census outcome on the thp arms | Conclusion | Resolution |
|---|---|---|---|
| a1 | `madvise`; non-huge Rss concentrated in `nh`-flagged VMAs of 4 MiB-multiple sizes in the sub-8 MiB bins, boundary SHIFTED vs the same-slot `sefer` (intra-run comparison; P404 `b` is context only, not the comparator) | H4 dominant on a `madvise` host — where P303:11 measured the pin neutral except `large` and never measured dense | Bin-level by Variant A; Rss-weighted form needs Variant B |
| a2 | `always`; same `nh`-dominated census | Record the attribution; NO-GO on pin removal as a default: under `always` the existing record shows the pin's value, not its cost — P303:15 merged PR 394 on always-mode gains, and thp2 (which shifts the pin boundary by lowering the minimum) restores the wild regression "peak resident set of `wild` 123 to 1126 MiB" under `always` (P316:10). Any lever evaluation would be a separate preregistered opt-in slot | Attribution by Variant A; lever question NOT resolvable from this slot |
| b | any non-`never` mode; non-huge Rss dominated by advice-eligible bins' unadvised weight (8–16 MiB bin, AnonHugePages ≈ the 2 MiB floor) | H6 supported | Design an extent (payload-prefix-rounded) variant behind a user flag; P415 results already bound its dense win and sparse price (§2). Needs Variant B (Rss weights) |
| c | any non-`never` mode; non-huge Rss dominated by small-segment mappings | H7 dominant; Large THP levers are the wrong layer | NO-GO on further Large THP attribution. Note: small segments ARE advised by default (§4), so a flagless-small-segment outcome is not expected; this row covers the observed population, not a flagless hypothesis. the bin in which an ordinary small-segment VMA lands is NOT established here (on 64-bit Unix the raw reservation is `size + align`, kept whole — `crates/platform/aligned-vmem/src/os/unix.rs` (exact-size fast path is 32-bit-only; `over = size + align` mapped via `libc_mmap` and held without `munmap` trim); a 4 MiB `hg` sub-VMA would be a kernel-split consequence, not verified) (the ordinary small-segment path `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs:265-267` (`#[cfg(not(feature = "small-segment-lazy-commit"))]`, with the pool-drain retry at `:280-283`; `small-segment-lazy-commit` is NOT in `production`, `Cargo.toml:561`), `pub fn reserve` at `crates/platform/sefer-platform/src/os.rs:255-272`; the P344x invariants require that the x arm "has strictly fewer total VMAs and strictly fewer 4-8 MiB bucket VMAs than b", `docs/perf/p344x/p344x_summary.py:41`) so this row is NOT decidable at bin level by Variant A (bin-level counts do not separate H4 from H7); it needs Variant B |
| d | any non-`never` mode; `hg`-flagged VMAs show AnonHugePages ≈ 0 | THP not materializing at fault time despite advice | Host `enabled`/`defrag` become a BLOCKING recorded field on every future slot. By Variant B ONLY: aggregate bins carry sums and hg/nh counts, not per-flag AnonHugePages (`tail_diag.rs:152-157`), so Variant A offers at most a bin-level proxy without flag-conditioned AnonHugePages; the criterion as stated needs flag-keyed sub-sums |
| e | mode `never`/null, oracle §8 fails, or no dominant bucket | Attribution undecidable | NO-GO from this diagnostic; escalate only per card 162's existing trigger. By Variant A (null/host-mode outcome) |

Liveness confound carried by every row: the `live_peak` census is a whole-process smaps pass with no allocator-liveness filter (anonymity by pathname, `tail_diag.rs:77-84`), so CACHED/non-live Large mappings are counted too — in the 2 GiB-budget arms the cache keeps evicted mappings resident; "non-huge Rss of the thp arms" partially reflects cache-retained mappings.

## 10. Cost and risks

- CI: one manual-only diagnostic slot job (one host, `large_dense` only); 6 arms × 5 diagnostic reps = 30 judge runs (§7.2); no clean series, no paired-ratio obligations.
- Perturbation: D1 runs ONCE at `live_peak`; P404 did NOT measure its cost as acceptable — its only estimate is `mi`-based and "explicitly not universally transferable" (P404:20), with "no attribution certainty" claimed (P404:37).
- Archive size: D1/D3/D5/D6 records are the P404 record shape; expected well under the 2 MiB archive tier.
- Digest safety: all P603 artifacts are NEW files under `docs/perf/p603/`; the p601/p602 digests' `--check` gates must keep passing unmodified (§11).

## 11. What is NOT established

Everything in §6, plus: no claim that any lever configuration closes the dense gap to `mi` (card 162 stays OPEN regardless); no causal fault→mapping attribution even after the slot (the census attributes residency, not fault events); no claim about `System` allocator or `#[global_allocator]` behavior (direct-call judge only, §4); no default change proposed anywhere in this document.

## 12. Gates run for this document (cargo-free)

`node scripts/verify-structure-limits.mjs`, `node scripts/verify-doc-inventories.mjs`, `node scripts/verify-ci-decomposition.mjs`, `node scripts/ghost_inventory.mjs --check`, `node scripts/module-graph.mjs --check-backedges`, `CLASSIFY_TESTS_ALLOW_DIRTY=1 node scripts/classify-tests.mjs --check`, `node scripts/verify-gate-report.mjs docs/perf/P603_DENSE_THP_BACKING_DESIGN.md`, `python -B -I -X utf8 docs/perf/p602/p602_attribution_digest.py --check`, `python -B -I -X utf8 docs/perf/p601/p601_results_digest.py --check`, `python -B -I -X utf8 docs/perf/p404/p404_results_digest.py --check-report docs/perf/P404_LARGE_DENSE_TAIL_DIAGNOSTIC_RESULTS.md`. Results recorded in the session report.

## 13. Do not repeat / revisit trigger

Do NOT re-measure the P601/P602 arm set for `mi` parity and do NOT re-run dense lever timing: the wins, the sparse guard prices, and the kernel/fault-class dominance are established (card 162; P601_REPLICATE:53; P602:33). Revisit ONLY when (a) the §7 slot runs and produces the bucket × flag × Rss attribution (then act on the §9 table), (b) a lever configuration changes, or (c) a future dense host runs THP `always` (then row a2's attribution reading becomes live) — mirroring card 162's trigger language.
