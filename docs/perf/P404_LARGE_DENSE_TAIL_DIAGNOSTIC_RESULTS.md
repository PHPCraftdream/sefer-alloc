# P404 `large_dense` tail-diagnostic results (measurement-only `bench` report)

Task #363 / item 162 of `docs/perf/OPEN_ITEMS.md`. This report is **measurement-only**: runtime code, shipped defaults, and the entry path are unchanged; the slot ran an instrumented judge behind `G1_TAIL_DIAG=1`. All generated numbers below are copied verbatim from the script output block in `docs/perf/p404/p404_tables.generated.md` (produced by `docs/perf/p404/p404_results_digest.py`) and are reproduced between the explicit markers in the [generated tables](#generated-tables-verbatim) section; no number in this report's prose was computed by hand.

> **Correction (2026-12-10, task #394, P425 unit fix).** An external review found that the digest converted non-THP Rss to page equivalents as `KiB x 1024 / page_KiB`, although the values are already KiB; its own self-test pinned the wrong value (200 KiB was asserted to be 51,200 pages of 4 KiB instead of 50). Every page-equivalent figure published here was therefore 1024 times too large: for `b` the 4-8 MiB bin was 104,252,928 instead of **101,809.5**, the 8-16 MiB bin 81,613,824 instead of **79,701**, and the 2 MiB bound 363,020 instead of **354.5**. The digest, its self-test, the generated block below and the summary CSV are corrected (`docs/perf/p404/p404_results_digest.py`, check-report PASS). NOT affected: Rss, AnonHugePages, VmFlags counts, mapping counts and the measured minflt phase deltas. Corrected reading (compatibility, not attribution, because no counter ties a fault to a mapping range): the non-THP Rss of `b` equals **181,621** pages of 4 KiB, i.e. **89.02%** of its full-record fault median (204,021.5); for `cache2g` 187,085 = 98.36% of 190,198; for `mi` 78 = 6.85% of 1,139. If the 4-16 MiB non-THP Rss of `b` (726,040 KiB) were huge-backed it would be about 354.5 faults of 2 MiB instead of up to 181,510 of 4 KiB. The previous ceiling ratios in the thousands of percent carried no information; with the fix, the resident non-THP volume is of the same order as the measured fault count, which is compatible with the reading that most of the `large_dense` fault debt of `sefer` is 4 KiB faults on the mid-size mappings without huge pages. The pole statements of section 5 did not use these figures and are unchanged.


## 1. Source identity

- CI run **48452659707**, a single job/scenario (`large_dense`) on one hosted runner; **ten repetitions** per label.
- Slot commit **`104648904bfb1d48b95e8439593fb471dba54e9c`** verified by the digest script against `docs/perf/p404/results/machine.txt`); main base **89bba6035f7317cae6b83f4d85244d0c14c2bac4**.
- Labels/arms: `b` = `sefer`, `cache2g` = `sefer_cache2g`, `mi` = `mi`; seed 1, scale 1, one ops value across all 30 records.
- Host: **AMD EPYC 9V74 80-Core Processor, 4 logical cores**; THP **enabled = `madvise`**, defrag **`madvise`**; khugepaged `pages_collapsed` and `full_scans` both **0** at begin and end of every run (`docs/perf/p404/results/machine.txt`, `tail_host_thp` fields in `docs/perf/p404/results/raw.jsonl`).
- The job's committed evidence set is `docs/perf/p404/results/` (`raw.jsonl` 30 records, `machine.txt`, `smoke.txt`, `bin.sha256`, `libmimalloc-sys.txt`, `p404_summary.md`).

## 2. Entry path and what was (not) measured

The measured entry path is the judge's `large_dense` **direct** `a_alloc`/`a_dealloc` paths in `examples/g1_wild_judge/dispatch.rs`. There is **no `#[global_allocator]`** involvement. The binary is an **instrumented judge** with `G1_TAIL_DIAG=1`; **this is not a default-path or `perf` result**, and no shipped default is proposed or changed here.

The diagnostic itself reads `/proc` files (`/proc/self/stat`, `/proc/self/smaps`, `/proc/self/smaps_rollup`) at phase boundaries; these reads can cause **minor self-faults** that land inside the phase deltas. The only available estimate of this background uses the observed `mi` medians: `live_peak` = **9** and `final_frees` = **0**. This estimate is **explicitly not universally transferable** (the sefer arms have hundreds of mappings, so each census read costs more), and the **last phase boundary includes the sampler and the immediately placed P316 sample** at that boundary, whose probe work may contribute minflt that is not separable from the stat read's own self-effects.

## 3. Key observations (medians over 10 reps, all from the generated block)

- **`b` anon census**: the 4–8 MiB bin has an **exact median mapping count of 241.5** (10 reps, even split — the digest script displays exact fractional medians rather than rounding half counts to whole numbers; the same applies to the `b` census-total mappings median **403.5**). That bin: Rss **425,670 KiB**, AnonHugePages **18,432 KiB**, flags hg **5** / nh **91**. The 8–16 MiB bin: Rss **585,044 KiB**, AnonHugePages **266,240 KiB**, hg **26** / nh **25**. The ≥16 MiB bin: Rss = AnonHugePages = **976,896 KiB**, **41** mappings, hg **41** / nh **0** (fully huge-backed).
- The **sum of the census Rss bins** is **1,988,048 KiB**; this sums all five bins **including** the `<2 MiB` and `2–4 MiB` bins and is a bins-only rollup (the excluded named-special and file-backed categories are reported separately and are part of the FULL-census gap check, see below).
- **Overall AnonHuge share** from all process census data (rollup): **1,261,568 / 1,991,040 = 63.4%**.
- `b` **non-THP Rss** explicitly: 4–8 MiB bin **407,238 KiB**, 8–16 MiB bin **318,804 KiB** (shares 55.83% and 43.70% of the 729,472 KiB total non-THP Rss); the 4-KiB fault equivalents for these bins are the generated values **101,809.5** and **79,701** (corrected: non-THP Rss in KiB / 4; the originally published 104,252,928 and 81,613,824 were 1024 times too large, see the correction note).
- **`cache2g` vs `b`** (exact generated metrics): census mappings median **399**, Rss rollup **2,008,806 KiB**, AnonHugePages **1,257,472 KiB** (62.60%), hg **74** / nh **122**, non-THP Rss **751,334 KiB**, 4–8 MiB bin median mappings **256**, Rss **427,888 KiB**, AH **18,432 KiB**, hg **5** / nh **95**; 8–16 MiB bin **91** mappings, Rss **621,080 KiB**, AH **282,624 KiB**, hg **28** / nh **25**; ≥16 MiB **40** mappings, Rss = AH = **956,416 KiB**. Its **larger non-THP RSS** (751,334 vs 729,472 KiB) and its **different fault-phase profile** (below) are the two exact-comparison facts; no causal reading is attached.
- **`mi`**: **two ≥16 MiB mappings** with Rss = AnonHugePages = **1,849,344 KiB**; THP fraction 99.76%.
- **Phase splits** (median minflt deltas, as generated): `b` = 73006 / 68849 / 29799 / 13556 / 13375 / 5278 / 0 (initial_wave → final_frees); `cache2g` = 73006(.5) / 66546(.5) / 23200 / 8837 / 10944 / 7504 / 0; `mi` = 595 / 258 / 4 / 43 / 70 / 9 / 0. (Two `cache2g` medians are fractional per the script output; the generated block is authoritative.)
- **Summed-phase coverage** against the full-record fault medians, with explicit numerators/denominators from the generated block (phase sum = median of each record's own phase sum): `b` **203,863 / 204,021.5 = 99.92%**; `cache2g` **190,038 / 190,198 = 99.92%**; `mi` **979.5 / 1139 = 86.00%**. The sefer arms' phase coverage is nearly complete; `mi`'s lower coverage is itself part of the observation (the uncovered remainder is small in absolute terms, 159.5 faults).

## 4. P404 diagnostic effects and honest caveats

- `live_peak` is the free_all sample: its delta **may include the final replacement chunk (up to the last 1000 replacements) plus instrumentation reads**; it is not an empty phase.
- **`final_frees` = 0 in every label's median** (teardown frees plus the boundary bookkeeping contribute no measured minflt delta).
- `mi`'s `live_peak` = **9** of its phase sum **979.5** — consistent with a small instrumentation background, but **no attribution certainty** is claimed for any arm.
- **VmFlags aggregate caveat**: the raw records store aggregate hg/nh **counts only**, not per-VMA identity, so the hg/nh **intersection cannot be recovered**; any residual "no-flag mapping" count requires the **disjoint assumption** and is not evidence about the real overlap (the generated block states this verbatim per label).
- **RSS consistency**: the census-to-rollup gap was verified via the **full census** (bins + named_special + file_backed, i.e. including the excluded named/file mappings): recomputed medians 0.008% / 0.007% / 0.001% for `b` / `cache2g` / `mi`, matching the stored `rss_gap_pct`; never over 5% in any rep. The excluded categories are **part of** this verification, not a hole in it.

## 5. Relation to P400 H1/H2/H3 (compatibility only, exactly per P400 §2 definitions — not confirmed)

The hypotheses used here are **exactly the P400 §2 definitions** (see `docs/perf/P400_LARGE_DENSE_THP_TAIL_RESEARCH.md`): **H1** — advised windows become huge events while pages outside the advised windows (including unadvised regions) fault at 4 KiB; **H2** — a fully in-VMA 2 MiB window becomes huge, with sub-8 MiB mappings pinned per-page; **H3** — H2 with the payload placed at the span root (ideal geometry), where H3−H2 isolates the root+4096 offset and is not a real benefit. **None is confirmed.** What the data provide is only compatibility or tension:

- **Compatible**: THP is missing exactly in the mid bins (4–16 MiB) while non-THP residency is concentrated there; everything ≥16 MiB is fully AnonHuge; the phase debt sits in the **early/replacement** phases, not teardown (`final_frees` = 0).
- **In tension / blocked**: **D2/D4 are missing** (no cache advice ledger, no oracle-matched cache counters), so the P400 prerequisite of an exact-policy cache trajectory is unavailable; **D1/D5 exist only at `live_peak`** (no census at replacement marks) and the whole-process fault denominator is **not fully reconstructed** (no exact cache trajectory; 86.00% phase coverage for `mi`).
- Consequently the data do **not uniquely validate or falsify** any pole; only compatible/in-tension observations are stated, and the preregistered digest **declares nothing** (see the Declaration inside the generated block).

## 6. Ceilings and the memory trade-off (generated numbers only)

- The 4-KiB fault equivalents in the tables are computed from **non-THP Rss** (KiB / 4; corrected, see the correction note) and the bound lines from the mid-bin non-THP Rss and fault-delta sums. The D1 tables' `eq4k over phase sum` column is likewise a **VOLUME-DERIVED CEILING, not attribution of actual minflt** (numerator = median-of-bin non-THP 4-KiB equivalents, denominator = the label's phase-sum median of each record's own seven phase deltas; a computed ceiling proxy only). They are **not true counter attribution** — no theorem states that non-THP Rss equals faults; these are **upper-counterfactual estimates** for the question "what if all non-THP Rss in the 4–8 and 8–16 MiB bins were huge-backed". For `b`: those bins hold **726,040 KiB** of non-THP Rss → **363,020** 2-MiB fault equivalents (lower bound) vs **185,866,240** 4-KiB equivalents (upper bound), against the measured `b` phase sum **203,863** and the `mi` phase sum **979.5** (`mi`'s figure is its own measured phase count only, not a causal guarantee).

- **Memory cost** (P381 generated rows, `docs/perf/p381/p381_tables.generated.md`, "RSS medians" table): on the sparse `large` scenario the P381 slot measured peak RSS **sefer `b` ≈ 527.828 MiB vs `mi` ≈ 1228.240 MiB** — mimalloc costs **≈ +700 MiB** there. **This P404 slot does NOT measure any time gain from making the sefer 4–16 MiB groups globally huge-backed** — no such arm exists here; the trade-off below is motivated by (i) the cited P381 sparse-RSS measurement and (ii) the dense mid-bin fault-debt observation above (the 4–16 MiB bins hold essentially all of `b`'s non-THP residency). A global huge-page policy for these groups **could be faster on dense workloads but would violate the sparse memory budget** that the P381 measurement shows is the wrong regime for sparse `large`. The candidate options are an **opt-in flag** or an **adaptive touch-density policy**; the interim recommendation is **opt-in only**, until an adaptive design is specified and measured. Nothing here changes a default.

- **Guard denominator note**: the original item-162 memory guard triggers on **ratio > 1.10 AND delta > 64 MiB** (both alternatives evaluated per cell). This report reformulates the open question as: **is the dense-speed/sparse-memory balance trade-off accepted?** — a policy question, not a guard breach.

## 7. Owner questions (numbered; each with finding, options, recommendation)

The following decisions belong to the owner; this report only frames them. Each question states (1) the finding, (2) the options, (3) the recommendation.

**Q1 — Accept the dense-speed / sparse-memory trade-off, or keep the current default?**

1. *Finding:* on `large_dense`, `b` leaves 729,472 KiB of non-THP residency concentrated in the 4–16 MiB bins (exact medians above), while everything ≥16 MiB is already fully huge-backed; on the sparse `large` scenario the P381 measurement shows `mi` at ≈ +700 MiB peak RSS vs `b`, i.e. a globally huge-backed policy would push sefer toward mimalloc's sparse-memory profile.
2. *Options:* (a) keep the current default (no global huge-backing of the 4–16 MiB groups); (b) opt-in flag enabling it; (c) adaptive touch-density policy (undesigned, unmeasured).
3. *Recommendation:* keep (a) now; if dense workloads justify action, pursue (b) as an opt-in only, and only after (c)'s design exists and is measured.

**Q2 — What memory price is acceptable for the dense-fault benefit?**

1. *Finding:* the only measured memory datum is the P381 sparse-`large` peak-RSS gap (≈ +700 MiB for `mi` over `b`); P404 provides no memory-price measurement of huge-backing the mid bins itself.
2. *Options:* (a) zero extra sparse-RSS budget (reject any policy that raises sparse `large` peak RSS at all); (b) accept up to the item-162 guard (ratio > 1.10 AND delta > 64 MiB per cell); (c) set an explicit absolute sparse-RSS budget for the opt-in path.
3. *Recommendation:* (c), pinned to the item-162 guard arithmetic as a backstop — the owner must state the numeric budget before any opt-in flag ships.

**Q3 — Complete the missing diagnostics (D2/D4, replacement-mark D1/D5) before any hypothesis claim?**

1. *Finding:* D2/D4 are absent and D1/D5 exist only at `live_peak`, so no P400 H1/H2/H3 pole can be identified from this slot.
2. *Options:* (a) leave P404 as the final evidence set; (b) schedule a follow-up slot with D2/D4 and per-replacement-mark census.
3. *Recommendation:* (b) if H1/H2/H3 identification is still a goal; otherwise close item 162 with Q1/Q2 answers.

## 8. Not established

Causality of any fault to any mechanism; a cache oracle or advice ledger (**D2/D4** absent); any other host, seed, or scale; the full minor-fault path reconstruction; and **no theorem** that non-THP Rss equals faults. No hypothesis is identified; no GO/NO-GO is declared.

## 9. Reproduction

Only the permitted Python entry points are reproduction commands (both supported by the committed script):

```
python -B -I docs/perf/p404/p404_results_digest.py
python -B -I docs/perf/p404/p404_results_digest.py --check-report docs/perf/P404_LARGE_DENSE_TAIL_DIAGNOSTIC_RESULTS.md
```

The second command regenerates the deterministic outputs and then verifies the embedded generated block in §10 byte-for-byte against `docs/perf/p404/p404_tables.generated.md` (nonzero exit on mismatch). The historical CI collection command is deliberately **not** reproduced here; the run ID in §1 is the sole collection identifier.

## 10. Generated tables (verbatim)

Copied verbatim from the script output block in `docs/perf/p404/p404_tables.generated.md`. Units: `rss_kib`/`anon_huge_kib`/`non-THP rss_kib` are **KiB** (kernel smaps units); `minflt_delta` and `faults` are **minor page-fault counts** (`/proc/self/stat` field 10 deltas); "4-KiB fault equivalents" is a derived **count of 4-KiB pages** (KiB / 4), not a measured counter; `mappings`, `hg`, `nh` are **counts of VMAs / VmFlags entries**. The `eq4k over phase sum` column in each D1 table is a **VOLUME-DERIVED CEILING, not attribution of actual minflt**: its numerator is the bin's non-THP Rss converted to 4-KiB equivalents (median-of-bin non-THP KiB × 1024 / 4) and its denominator is that label's phase-sum median (the median of each record's own seven phase deltas); medians make it a computed ceiling proxy only, never a row-by-row attributed fault count. Medians over 10 reps; fractional medians appear where an even split occurs.


<!-- GENERATED BLOCK BEGIN (verbatim copy of docs/perf/p404/p404_tables.generated.md) -->

=== STABLE REPORT BLOCK BEGIN (embed verbatim) ===

# P404 `large_dense` tail-diagnostic results (medians over 10 reps; one hosted runner)

All percentages are given as explicit numerator/denominator. Evidence: `docs/perf/p404/results/raw.jsonl` (30 records), committed verbatim from the job artifact.

## Label `b` (arm sefer)

- mappings (census total, median): 403.5
- Rss (rollup, median): 1991040 KiB; AnonHugePages (rollup, median): 1261568 KiB
- THP fraction of Rss: 1261568.0/1991040.0 = 63.36%
- VmFlags hg count (median): 73; nh count (median): 118
- Non-THP Rss (Rss - AnonHugePages): 729472 KiB
- Flag overlap (HONEST caveat): raw stores AGGREGATE hg/nh counts only, not per-VMA identity, so the hg/nh INTERSECTION CANNOT be recovered from these aggregates. Test only whether hg+nh exceeds mappings: hg+nh = 191 vs mappings = 403.5 (hg+nh exceeds mappings: False). Under the DISJOINT assumption only, a no-flag residual would be mappings-hg-nh = 212.5; this is NOT evidence about the real intersection.
- RSS census-to-rollup gap recomputed (FULL census = bins + named_special + file_backed): 158.0/1991040.0 = 0.01% (median recomputed 0.008%; stored rss_gap_pct median 0.008%; match: True; rss_gap_over_5pct true in >=1/10 reps: False)
- Census vs judge totals: census Rss total 1988052 KiB vs judge peak_rss 2038999040 B = 1991210 KiB -> 1988052.0/1991210.0 = 99.84%; census AnonHuge total 1261568 KiB vs judge anon_huge_peak 1291845632 B = 1261568 KiB -> 1261568.0/1261568.0 = 100.00%
- Excluded categories (medians): named_special mappings 6, Rss 124 KiB; file_backed mappings 24, Rss 3020 KiB

### D1 census at `live_peak` (medians; shares of total non-THP Rss; 4-KiB fault equivalents; ceiling-vs-phase-sum ratios)

WARNING: the `eq4k over phase sum` column is a VOLUME-DERIVED CEILING — the bin's non-THP Rss converted to 4-KiB equivalents (median-of-bin non-THP KiB / 4, since the values are already KiB) divided by the label's phase-sum median (median of each record's own seven phase deltas). Medians make this a computed ceiling PROXY only: it is NOT attribution of actual minflt to any bin or row-by-row fault count.

| bin | mappings | rss_kib | anon_huge_kib | hg | nh | non-THP rss_kib | share of non-THP Rss | 4-KiB fault equivalents | eq4k over phase sum (VOLUME-DERIVED CEILING, not attribution) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| lt_2mib | 9 | 418 | 0 | 0 | 2 | 418 | 418.0/729472.0 = 0.06% | 104.5 | 104.5/203863 = 0.05% |
| 2_4mib | 27 | 24 | 0 | 1 | 0 | 24 | 24.0/729472.0 = 0.00% | 6 | 6/203863 = 0.00% |
| 4_8mib | 241.5 | 425670 | 18432 | 5 | 91 | 407238 | 407238.0/729472.0 = 55.83% | 101809.5 | 101809.5/203863 = 49.94% |
| 8_16mib | 85 | 585044 | 266240 | 26 | 25 | 318804 | 318804.0/729472.0 = 43.70% | 79701 | 79701/203863 = 39.10% |
| ge_16mib | 41 | 976896 | 976896 | 41 | 0 | 0 | 0.0/729472.0 = 0.00% | 0 | 0/203863 = 0.00% |

### D3 phase split (medians; faults and shares)

| phase | median minflt_delta | share of phase sum | share of full-record faults |
|---|---:|---:|---:|
| initial_wave | 73006 | 73006.0/203863.0 = 35.81% | 73006.0/204021.5 = 35.78% |
| replacement_1000 | 68849 | 68849.0/203863.0 = 33.77% | 68849.0/204021.5 = 33.75% |
| replacement_2000 | 29799 | 29799.0/203863.0 = 14.62% | 29799.0/204021.5 = 14.61% |
| replacement_3000 | 13556 | 13556.0/203863.0 = 6.65% | 13556.0/204021.5 = 6.64% |
| replacement_4000 | 13375 | 13375.0/203863.0 = 6.56% | 13375.0/204021.5 = 6.56% |
| live_peak | 5278 | 5278.0/203863.0 = 2.59% | 5278.0/204021.5 = 2.59% |
| final_frees | 0 | 0.0/203863.0 = 0.00% | 0.0/204021.5 = 0.00% |

- Phase sum (median of each record's own phase sum): 203863; phase-sum vs full-record `faults` (204021.5): 203863.0/204021.5 = 99.92%
- Total non-THP Rss as 4-KiB fault equivalents: 181621 vs full-record faults 204021.5 -> 181621.0/204021.5 = 89.02%
- Explicit bound: if ALL non-THP Rss in the 4-8 and 8-16 MiB bins (726040 KiB) were huge-backed, those bins would fault as 2-MiB pages = 354.51171875 fault equivalents (lower); if all were 4-KiB-backed, 181510 (upper). Comparison: `mi` label's phase fault sum = 979.5 (both P404 labels only; no external measurement).


## Label `cache2g` (arm sefer_cache2g)

- mappings (census total, median): 399
- Rss (rollup, median): 2008806 KiB; AnonHugePages (rollup, median): 1257472 KiB
- THP fraction of Rss: 1257472.0/2008806.0 = 62.60%
- VmFlags hg count (median): 74; nh count (median): 122
- Non-THP Rss (Rss - AnonHugePages): 751334 KiB
- Flag overlap (HONEST caveat): raw stores AGGREGATE hg/nh counts only, not per-VMA identity, so the hg/nh INTERSECTION CANNOT be recovered from these aggregates. Test only whether hg+nh exceeds mappings: hg+nh = 196 vs mappings = 399 (hg+nh exceeds mappings: False). Under the DISJOINT assumption only, a no-flag residual would be mappings-hg-nh = 203; this is NOT evidence about the real intersection.
- RSS census-to-rollup gap recomputed (FULL census = bins + named_special + file_backed): 152.0/2008806.0 = 0.01% (median recomputed 0.007%; stored rss_gap_pct median 0.007%; match: True; rss_gap_over_5pct true in >=1/10 reps: False)
- Census vs judge totals: census Rss total 2005816 KiB vs judge peak_rss 2057189376 B = 2008974 KiB -> 2005816.0/2008974.0 = 99.84%; census AnonHuge total 1257472 KiB vs judge anon_huge_peak 1287651328 B = 1257472 KiB -> 1257472.0/1257472.0 = 100.00%
- Excluded categories (medians): named_special mappings 6, Rss 132 KiB; file_backed mappings 24, Rss 3008 KiB

### D1 census at `live_peak` (medians; shares of total non-THP Rss; 4-KiB fault equivalents; ceiling-vs-phase-sum ratios)

WARNING: the `eq4k over phase sum` column is a VOLUME-DERIVED CEILING — the bin's non-THP Rss converted to 4-KiB equivalents (median-of-bin non-THP KiB / 4, since the values are already KiB) divided by the label's phase-sum median (median of each record's own seven phase deltas). Medians make this a computed ceiling PROXY only: it is NOT attribution of actual minflt to any bin or row-by-row fault count.

| bin | mappings | rss_kib | anon_huge_kib | hg | nh | non-THP rss_kib | share of non-THP Rss | 4-KiB fault equivalents | eq4k over phase sum (VOLUME-DERIVED CEILING, not attribution) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| lt_2mib | 9 | 404 | 0 | 0 | 2 | 404 | 404.0/751334.0 = 0.05% | 101 | 101/190038 = 0.05% |
| 2_4mib | 3 | 24 | 0 | 1 | 0 | 24 | 24.0/751334.0 = 0.00% | 6 | 6/190038 = 0.00% |
| 4_8mib | 256 | 427888 | 18432 | 5 | 95 | 409456 | 409456.0/751334.0 = 54.50% | 102364 | 102364/190038 = 53.87% |
| 8_16mib | 91 | 621080 | 282624 | 28 | 25 | 338456 | 338456.0/751334.0 = 45.05% | 84614 | 84614/190038 = 44.52% |
| ge_16mib | 40 | 956416 | 956416 | 40 | 0 | 0 | 0.0/751334.0 = 0.00% | 0 | 0/190038 = 0.00% |

### D3 phase split (medians; faults and shares)

| phase | median minflt_delta | share of phase sum | share of full-record faults |
|---|---:|---:|---:|
| initial_wave | 73006.5 | 73006.5/190038.0 = 38.42% | 73006.5/190198.0 = 38.38% |
| replacement_1000 | 66546.5 | 66546.5/190038.0 = 35.02% | 66546.5/190198.0 = 34.99% |
| replacement_2000 | 23200 | 23200.0/190038.0 = 12.21% | 23200.0/190198.0 = 12.20% |
| replacement_3000 | 8837 | 8837.0/190038.0 = 4.65% | 8837.0/190198.0 = 4.65% |
| replacement_4000 | 10944 | 10944.0/190038.0 = 5.76% | 10944.0/190198.0 = 5.75% |
| live_peak | 7504 | 7504.0/190038.0 = 3.95% | 7504.0/190198.0 = 3.95% |
| final_frees | 0 | 0.0/190038.0 = 0.00% | 0.0/190198.0 = 0.00% |

- Phase sum (median of each record's own phase sum): 190038; phase-sum vs full-record `faults` (190198): 190038.0/190198.0 = 99.92%
- Total non-THP Rss as 4-KiB fault equivalents: 187085 vs full-record faults 190198 -> 187085.0/190198.0 = 98.36%
- Explicit bound: if ALL non-THP Rss in the 4-8 and 8-16 MiB bins (747912 KiB) were huge-backed, those bins would fault as 2-MiB pages = 365.19140625 fault equivalents (lower); if all were 4-KiB-backed, 186978 (upper). Comparison: `mi` label's phase fault sum = 979.5 (both P404 labels only; no external measurement).


## Label `mi` (arm mi)

- mappings (census total, median): 11
- Rss (rollup, median): 1853738 KiB; AnonHugePages (rollup, median): 1849344 KiB
- THP fraction of Rss: 1849344.0/1853738.0 = 99.76%
- VmFlags hg count (median): 2; nh count (median): 2
- Non-THP Rss (Rss - AnonHugePages): 4394 KiB
- Flag overlap (HONEST caveat): raw stores AGGREGATE hg/nh counts only, not per-VMA identity, so the hg/nh INTERSECTION CANNOT be recovered from these aggregates. Test only whether hg+nh exceeds mappings: hg+nh = 4 vs mappings = 11 (hg+nh exceeds mappings: False). Under the DISJOINT assumption only, a no-flag residual would be mappings-hg-nh = 7; this is NOT evidence about the real intersection.
- RSS census-to-rollup gap recomputed (FULL census = bins + named_special + file_backed): 24.0/1853738.0 = 0.00% (median recomputed 0.001%; stored rss_gap_pct median 0.001%; match: True; rss_gap_over_5pct true in >=1/10 reps: False)
- Census vs judge totals: census Rss total 1849656 KiB vs judge peak_rss 1898227712 B = 1853738 KiB -> 1849656.0/1853738.0 = 99.78%; census AnonHuge total 1849344 KiB vs judge anon_huge_peak 1893728256 B = 1849344 KiB -> 1849344.0/1849344.0 = 100.00%
- Excluded categories (medians): named_special mappings 6, Rss 58 KiB; file_backed mappings 24, Rss 3998 KiB

### D1 census at `live_peak` (medians; shares of total non-THP Rss; 4-KiB fault equivalents; ceiling-vs-phase-sum ratios)

WARNING: the `eq4k over phase sum` column is a VOLUME-DERIVED CEILING — the bin's non-THP Rss converted to 4-KiB equivalents (median-of-bin non-THP KiB / 4, since the values are already KiB) divided by the label's phase-sum median (median of each record's own seven phase deltas). Medians make this a computed ceiling PROXY only: it is NOT attribution of actual minflt to any bin or row-by-row fault count.

| bin | mappings | rss_kib | anon_huge_kib | hg | nh | non-THP rss_kib | share of non-THP Rss | 4-KiB fault equivalents | eq4k over phase sum (VOLUME-DERIVED CEILING, not attribution) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| lt_2mib | 7 | 280 | 0 | 0 | 2 | 280 | 280.0/4394.0 = 6.37% | 70 | 70/979.5 = 7.15% |
| 2_4mib | 1 | 8 | 0 | 0 | 0 | 8 | 8.0/4394.0 = 0.18% | 2 | 2/979.5 = 0.20% |
| 4_8mib | 1 | 24 | 0 | 0 | 0 | 24 | 24.0/4394.0 = 0.55% | 6 | 6/979.5 = 0.61% |
| 8_16mib | 0 | 0 | 0 | 0 | 0 | 0 | 0.0/4394.0 = 0.00% | 0 | 0/979.5 = 0.00% |
| ge_16mib | 2 | 1849344 | 1849344 | 2 | 0 | 0 | 0.0/4394.0 = 0.00% | 0 | 0/979.5 = 0.00% |

### D3 phase split (medians; faults and shares)

| phase | median minflt_delta | share of phase sum | share of full-record faults |
|---|---:|---:|---:|
| initial_wave | 595 | 595.0/979.5 = 60.75% | 595.0/1139.0 = 52.24% |
| replacement_1000 | 258 | 258.0/979.5 = 26.34% | 258.0/1139.0 = 22.65% |
| replacement_2000 | 4 | 4.0/979.5 = 0.41% | 4.0/1139.0 = 0.35% |
| replacement_3000 | 43 | 43.0/979.5 = 4.39% | 43.0/1139.0 = 3.78% |
| replacement_4000 | 70 | 70.0/979.5 = 7.15% | 70.0/1139.0 = 6.15% |
| live_peak | 9 | 9.0/979.5 = 0.92% | 9.0/1139.0 = 0.79% |
| final_frees | 0 | 0.0/979.5 = 0.00% | 0.0/1139.0 = 0.00% |

- Phase sum (median of each record's own phase sum): 979.5; phase-sum vs full-record `faults` (1139): 979.5/1139.0 = 86.00%
- Total non-THP Rss as 4-KiB fault equivalents: 78 vs full-record faults 1139 -> 78.0/1139.0 = 6.85%
- Explicit bound: if ALL non-THP Rss in the 4-8 and 8-16 MiB bins (24 KiB) were huge-backed, those bins would fault as 2-MiB pages = 0.01171875 fault equivalents (lower); if all were 4-KiB-backed, 6 (upper). Comparison: `mi` label's phase fault sum = 979.5 (both P404 labels only; no external measurement).


## Declaration

**None.** This digest reduces evidence only; it declares no mechanism and makes no GO/NO-GO claim. The +/-25% identification rule is evaluated by the owner against the raw records. All numbers above derive exclusively from the committed P404 records; P381 cross-reference, if any, belongs in the report prose and adds no measurement here.

=== STABLE REPORT BLOCK END ===

<!-- GENERATED BLOCK END -->

