# P603: Dense `large_dense` THP-backing attribution, Variant A — Results

## Scope

Measurement-only report for the single P603 diagnostic slot (Variant A, design `docs/perf/P603_DENSE_THP_BACKING_DESIGN.md` §7.2): a **RESULT** about what the judge's existing tail diagnostics observed on the P601 THP arms at `large_dense` `live_peak`. Runtime code, defaults, APIs, and shipped behavior are unchanged; **no default change is authorized or recommended by this report**. No allocator code was executed locally; the archived judge binary (`vj-diag`) was NOT run locally and is NOT committed (its sha256 is recorded in `docs/perf/p603/results/vj-diag.sha256` and in `docs/perf/p603/results/manifest.json`).

Every table below is reproduced verbatim from the fail-closed digest `docs/perf/p603/p603_results_digest.py` (default mode, `python -B -I -X utf8`), which verifies `docs/perf/p603/results/p603-large_dense.tar.gz` + `docs/perf/p603/results/manifest.json` (archive and per-member sha256) BEFORE any number is computed. No table is hand-written. Companion CSV: `docs/perf/P603_DENSE_THP_BACKING_RESULTS_summary.csv` (written by the same digest run; slot commit `56a2a445a6df610449c1e363d6d278d0005fef36`). The manifest is built by `--pack`; its `identity` block was extended manually after packing (the frozen tool carries only five identity keys), so a re-run of `--pack` would drop the manually added keys (known limitation of the frozen tool; the next use is to extend it before any future run), and the seven byte-sidecars live OUTSIDE the fail-closed pack contour, pinned by `docs/perf/p603/results/sidecars.sha256`. The digest's GENERATED sections on the archive byte-match the slot's own Digest step output (committed as `docs/perf/p603/results/slot_digest.txt`) except the expected `Data source:` line (collected slot directory there, archived tar here) — no other difference.

## Allocator layer under test

Observed — the judge calls the arm's `SeferAlloc` methods directly (design §4, `examples/g1_wild_judge/dispatch.rs`); it is **not** installed as a `#[global_allocator]`. `mi` runs via direct mimalloc binding (`static MI: mimalloc::MiMalloc`). Every conclusion here applies to the judge's direct-call path only; nothing constrains `System` or any global-allocator path.

## Identity

One manual CI slot run: GitHub Actions run `50117621614`, slot `docs/perf/p603/p603_slot.yml`, slot commit `56a2a445a6df610449c1e363d6d278d0005fef36` (parent `origin/main` `72fa3ac5d`; differs from the parent ONLY by the carrier workflow copy `.github/workflows/g1-leafpool-paired.yml`), so the slot's `tree=$(git rev-parse HEAD^{tree})` step recorded the SLOT-COMMIT tree `6c1f34034e46830415100eaae4b1891fe4ee05a8`, not the origin/main tree; `cargo_lock_sha256` `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`, runner label `ubuntu-latest`, base seed 0 (rep k uses seed k), one-shot carrier `p656-p603-run1-20261217` (preserved by the parent as archive tag `archive/p656-p603-run1-20261217`; the tag is not created here). One host, one scenario: AMD EPYC 7763 64-Core Processor, kernel Linux 7.0.0-1024-azure, VM `runnervmee2he`. Host THP mode is RECORDED IN-RECORD by D6 (design §8.3) — see the GENERATED `d6_host_mode` block below. 6 arms × 5 diagnostic reps = 30 judge runs; `sefer` and `mi` are IN-SLOT so every comparison is intra-run. No timing of any kind: no `ns_per_op`, no clean/diag comparison, no cross-host ratio (design §8.4).

## Preregistered outcome (decision table §9 of the design; exact rows in the GENERATED `decision_table` block below)

Applied automatically by the digest under the preregistered rules committed BEFORE the run (design §7–§9; slot commit `56a2a445a6df610449c1e363d6d278d0005fef36`):

- **Row e: TRIGGERED** — "no dominant non-THP bucket on any thp arm"; the top bucket `ge_16mib` carries only 44.0% / 48.7% / 48.8% / 48.0% of the non-THP Rss on the four thp arms, each below the preregistered 0.50 dominance threshold. Per §9 this verdict reads "Attribution undecidable → NO-GO from this diagnostic". **Honest reading:** the rule fired on its mechanical condition (top share < 0.50 in all four arms), not on the prose meaning "cause unknown"; the residual is real, large, and spread across bins ≥ 4 MiB rather than absent — row e is the correct verdict under the registered rules, but it must not be read as "nothing was learned".
- **Row a1: NOT SUPPORTED** — "NOT SUPPORTED at bin level (0/4 thp arms meet the preregistered criteria, < A1_MIN_ARMS = 2)". Each thp arm fails the nh-dominated criterion (the nh pin population vanished under the thp arms: `4_8mib` nh 91 → 0), so the boundary-shift concentration of H4 is not supported at bin level.
- **Rows a2, b, c, d: UNDECIDABLE-under-Variant-A** — a2 requires host mode `always` (D6 recorded `madvise`); b and c need Variant B flag-keyed Rss weights; d needs flag-conditioned AnonHugePages.

## Descriptive observations (observation separate from conclusion; all numbers from the GENERATED blocks below)

- The `MADV_NOHUGEPAGE` pin population vanished under the thp arms: in the `4_8mib` bin, `vmflags_nh` median is 91 (90–110) for `sefer` (GENERATED `d1_bins`) and 0 (0–0) for all four thp arms.
- Total non-THP Rss is smaller for every thp arm than for `sefer` (GENERATED `d1_bins` total non-THP Rss median-of-bins: `sefer` 760384 KiB vs 561260 / 591976 / 577056 / 601156 KiB), and `mi` sits at 316 KiB (near-fully huge; census/judge AnonHugePages ratio 1.000, GENERATED `cross_check`).
- The residual is spread across the bins ≥ 4 MiB: on the thp arms the `4_8mib` non-THP shares are 12.29–15.29%, `8_16mib` 37.50–40.69%, and `ge_16mib` 43.99–48.78% (GENERATED `d1_bins` share column).
- The `ge_16mib` bin is NOT fully huge under the thp arms: `rss_kib` median exceeds `anon_huge_kib` median (e.g. `sefer_thp2`: 1157280 vs 878592 KiB), while `sefer`'s `ge_16mib` bin IS fully huge in this census (878592 = 878592 KiB). Bin composition in `ge_16mib` (GENERATED `d1_bins`, medians (min–max)): `sefer` 37 (37–41) mappings, hg 37 (37–41), nh 0 (0–0); `sefer_thp2` 63 (58–65) mappings, hg 37 (37–41), nh 0 (0–0); `sefer_thp2_cache2g` 68 (62–69) mappings, hg 40 (40–41), nh 0 (0–0); `sefer_thp2_cache2g_prefix` 68 (62–68) mappings, hg 40 (39–41), nh 0 (0–0); `sefer_stack_b` 68 (62–69) mappings, hg 40 (40–41), nh 0 (0–0). Observation only; what lies in the non-huge part is not established.
- Mapping counts shifted between arms (GENERATED `d1_bins` / `vs_sefer`): `4_8mib` mappings 236 (231–288) for `sefer` vs ~80 (75–89) on the thp arms; `ge_16mib` mappings 37 (37–41) vs 63–68. **Observation, not cause:** the kernel may have merged or split VMAs; bins are keyed by VMA size, so comparing bins between arms is confounded by this reshaping (see Confounds).

## Confounds and limits

- **VMA merge/split by the kernel:** bins are keyed by VMA size (`tail_diag.rs`), so if the kernel merges or splits VMAs differently under different advice, the same underlying mappings land in different bins; the per-bin comparison between arms is therefore confounded. The observed mapping-count shifts (`4_8mib` 236 → ~80, `ge_16mib` 37 → 63–68) are recorded as observations; no cause is asserted.
- **Liveness:** the `live_peak` census is a whole-process smaps pass with no allocator-liveness filter (design §9 note); cached non-live mappings are counted (the 2 GiB-budget arms keep evicted mappings resident).
- **No flag-keyed Rss / AnonHugePages** (Variant A limitation): aggregate bins carry only summed `rss_kib`/`anon_huge_kib` plus hg/nh counts; rows b/c/d of §9 are therefore UNDECIDABLE here (need Variant B).
- **No `THPeligible` and no VMA alignment** recorded; no per-VMA records at all (Variant B would add them).
- One host, one scenario, n=5 diagnostic reps; the comparison with P404's `b` census (P404:24) is CONTEXT ONLY — the intra-run `sefer` is the comparator.

## Pre-registration integrity

The rules and thresholds used by the decision table were committed to the repository BEFORE the slot ran (PR 582, slot commit `56a2a445a6df610449c1e363d6d278d0005fef36`, which contains `docs/perf/p603/p603_digest_rules.py` with `A1_DOMINANT_SHARE` = 0.50, `A1_MIN_ARMS` = 2 and the single dominant-bucket definition; design §7–§9). They were not changed after the run; the digest reads them from the committed module and prints the full computed condition detail per arm (GENERATED `decision_table`).

## What is NOT established

- The CAUSE of the residual non-THP residency of the thp arms is NOT established (row e TRIGGERED under the registered rules).
- It is NOT established that the residual is caused by the 2 MiB granule floor (`thp_advice.rs`), by fault-time THP failure (row d), or by the `MADV_NOHUGEPAGE` pin (row a1 NOT SUPPORTED at bin level; the pin population vanished on the thp arms — but whether residual `4_8mib` VMAs were ever pinned cannot be seen from aggregate counts).
- What lies in the non-huge part of the thp arms' `ge_16mib` bin is UNKNOWN (census sums only).
- No claim about `System` or `#[global_allocator]` behavior; no timing claim of any kind; no default change.

## Next steps (proposal, NOT launched)

A resolving slot needs per-VMA evidence — the registered Variant B (design §7.3: hg/nh/neither-keyed Rss and AnonHugePages sub-sums inside the existing `parse_smaps` fold) requires its OWN preregistration; it is a separate task and is NOT launched here. What a decisive slot should additionally record per VMA: VMA size, start address mod 2 MiB, VmFlags (hg/nh), `THPeligible`, Rss, AnonHugePages. With per-VMA rows the remaining rows resolve directly: b (advice-eligible unadvised weight, incl. 2 MiB-granule truncation via start mod 2 MiB), c (small-segment population vs H4), d (hg-flagged VMAs with AnonHugePages ≈ 0 = fault-time failure), and the Rss-weighted form of a1.

## Do not repeat / revisit trigger

Do NOT re-run Variant A: the census was taken once, the oracle passed in every rep, and the decision table has been applied; repeating the same slot on the same configuration adds nothing. Revisit ONLY when (a) the lever configuration changes, (b) a host with THP `always` is available (then row a2's attribution reading becomes live), or (c) Variant B is preregistered as its own task. Nothing here changes card 162's next trigger; item 162 stays OPEN.

---

## Generated digest sections (verbatim from `docs/perf/p603/p603_results_digest.py`; byte-compared by `--check`)

<!-- GENERATED:P603-DIGEST:identity BEGIN -->
- Data source: archived slot docs/perf/p603/results/p603-large_dense.tar.gz (sha256 verified vs manifest)
- Arm set (SS7.2): sefer, sefer_thp2, sefer_thp2_cache2g, sefer_thp2_cache2g_prefix, sefer_stack_b, mi; diagnostic reps n=5; one host, one scenario (`large_dense`); `sefer` and `mi` are IN-SLOT so every comparison below is intra-run.
- No timing oracle: no `ns_per_op`, no clean/diag comparison, no cross-host ratio is computed or published (design SS8.4).
- FIXTURE reminder: when the source is the fixture jsonl, everything below is fixture, not data; fixtures NEVER enter reports.
<!-- GENERATED:P603-DIGEST:identity END -->

<!-- GENERATED:P603-DIGEST:oracle_d5 BEGIN -->
### D5 census-self-consistency oracle (SS8.1): rss_gap_pct <= 5% in EVERY rep, else that rep is INVALID and the slot's attribution is UNDECIDABLE

| arm | gap_pct per rep | median (min-max) | all reps <= 5% |
|---|---|---|---|
| sefer | rep1=0.008, rep2=0.009, rep3=0.009, rep4=0.007, rep5=0.007 | 0.008 (0.007–0.009) | YES |
| sefer_thp2 | rep1=0.004, rep2=0.004, rep3=0.004, rep4=0.002, rep5=0.003 | 0.004 (0.002–0.004) | YES |
| sefer_thp2_cache2g | rep1=0.003, rep2=0.003, rep3=0.003, rep4=0.003, rep5=0.003 | 0.003 (0.003–0.003) | YES |
| sefer_thp2_cache2g_prefix | rep1=0.003, rep2=0.003, rep3=0.004, rep4=0.003, rep5=0.003 | 0.003 (0.003–0.004) | YES |
| sefer_stack_b | rep1=0.003, rep2=0.003, rep3=0.003, rep4=0.001, rep5=0.003 | 0.003 (0.001–0.003) | YES |
| mi | rep1=0.001, rep2=0.001, rep3=0.001, rep4=0.001, rep5=0.001 | 0.001 (0.001–0.001) | YES |
<!-- GENERATED:P603-DIGEST:oracle_d5 END -->

<!-- GENERATED:P603-DIGEST:d6_host_mode BEGIN -->
### D6 host THP mode (SS8.3: enabled/defrag non-null in EVERY diagnostic record)

- bracket-selected mode `enabled=madvise`, `defrag=madvise` (identical in every record's begin and end, else the digest failed closed above).
- Resolution: host-mode gating is resolvable by Variant A (SS7.2); the mode recorded here gates decision rows a1/a2/b/c/d below (mode is madvise).
<!-- GENERATED:P603-DIGEST:d6_host_mode END -->

<!-- GENERATED:P603-DIGEST:d1_bins BEGIN -->
### D1 census at `live_peak` per arm (medians over 5 diagnostic reps with min–max; non-THP Rss = rss_kib - anon_huge_kib)

#### sefer (dominant non-THP bucket: 4_8mib; total non-THP Rss median-of-bins 760384 KiB)

| bin | mappings med (min-max) | rss_kib med (min-max) | anon_huge_kib med (min-max) | hg med (min-max) | nh med (min-max) | non-THP rss_kib med | share of non-THP Rss |
|---|---:|---:|---:|---:|---:|---:|---|
| lt_2mib | 9 (8–10) | 432 (140–448) | 0 (0–0) | 0 (0–0) | 2 (2–2) | 432 | 432/760384 = 0.06% |
| 2_4mib | 29 (3–52) | 24 (16–272) | 0 (0–0) | 1 (1–1) | 0 (0–0) | 24 | 24/760384 = 0.00% |
| 4_8mib | 236 (231–288) | 430376 (380380–465900) | 18432 (16384–18432) | 5 (4–5) | 91 (90–110) | 413992 | 413992/760384 = 54.45% |
| 8_16mib | 89 (83–94) | 620368 (578532–632888) | 274432 (266240–276480) | 26 (26–27) | 25 (24–29) | 345936 | 345936/760384 = 45.49% |
| ge_16mib | 37 (37–41) | 878592 (866304–976896) | 878592 (866304–976896) | 37 (37–41) | 0 (0–0) | 0 | 0/760384 = 0.00% |

#### sefer_thp2 (dominant non-THP bucket: none; total non-THP Rss median-of-bins 561260 KiB)

| bin | mappings med (min-max) | rss_kib med (min-max) | anon_huge_kib med (min-max) | hg med (min-max) | nh med (min-max) | non-THP rss_kib med | share of non-THP Rss |
|---|---:|---:|---:|---:|---:|---:|---|
| lt_2mib | 8 (6–8) | 140 (56–336) | 0 (0–0) | 0 (0–0) | 2 (2–2) | 140 | 140/561260 = 0.02% |
| 2_4mib | 38 (27–54) | 51224 (51224–57600) | 51200 (51200–57344) | 26 (26–29) | 0 (0–0) | 24 | 24/561260 = 0.00% |
| 4_8mib | 80 (75–87) | 229960 (210500–255768) | 143360 (143360–157696) | 29 (29–34) | 0 (0–0) | 85844 | 85844/561260 = 15.29% |
| 8_16mib | 83 (78–84) | 504840 (485976–511624) | 274432 (266240–276480) | 26 (26–27) | 0 (0–0) | 228360 | 228360/561260 = 40.69% |
| ge_16mib | 63 (58–65) | 1157280 (1113192–1172076) | 878592 (866304–976896) | 37 (37–41) | 0 (0–0) | 246892 | 246892/561260 = 43.99% |

#### sefer_thp2_cache2g (dominant non-THP bucket: none; total non-THP Rss median-of-bins 591976 KiB)

| bin | mappings med (min-max) | rss_kib med (min-max) | anon_huge_kib med (min-max) | hg med (min-max) | nh med (min-max) | non-THP rss_kib med | share of non-THP Rss |
|---|---:|---:|---:|---:|---:|---:|---|
| lt_2mib | 8 (6–9) | 332 (88–336) | 0 (0–0) | 0 (0–0) | 2 (2–2) | 332 | 332/591976 = 0.06% |
| 2_4mib | 32 (28–36) | 51224 (49176–59408) | 51200 (49152–59392) | 26 (25–30) | 0 (0–0) | 24 | 24/591976 = 0.00% |
| 4_8mib | 82 (76–89) | 230100 (220192–253988) | 147456 (143360–172032) | 30 (29–37) | 0 (0–0) | 72736 | 72736/591976 = 12.29% |
| 8_16mib | 82 (74–85) | 511372 (461048–522436) | 278528 (268288–282624) | 27 (26–28) | 0 (0–0) | 230468 | 230468/591976 = 38.93% |
| ge_16mib | 68 (62–69) | 1228448 (1200996–1270880) | 956416 (940032–972800) | 40 (40–41) | 0 (0–0) | 288416 | 288416/591976 = 48.72% |

#### sefer_thp2_cache2g_prefix (dominant non-THP bucket: none; total non-THP Rss median-of-bins 577056 KiB)

| bin | mappings med (min-max) | rss_kib med (min-max) | anon_huge_kib med (min-max) | hg med (min-max) | nh med (min-max) | non-THP rss_kib med | share of non-THP Rss |
|---|---:|---:|---:|---:|---:|---:|---|
| lt_2mib | 7 (6–10) | 88 (76–332) | 0 (0–0) | 0 (0–0) | 2 (2–2) | 88 | 88/577056 = 0.02% |
| 2_4mib | 30 (29–38) | 53512 (53272–59408) | 53248 (53248–59392) | 27 (27–30) | 0 (0–0) | 260 | 260/577056 = 0.05% |
| 4_8mib | 84 (77–89) | 231496 (219932–257904) | 145408 (145408–172032) | 29 (29–37) | 0 (0–0) | 78848 | 78848/577056 = 13.66% |
| 8_16mib | 79 (72–85) | 486720 (453732–516208) | 272384 (270336–278528) | 27 (26–27) | 0 (0–0) | 216384 | 216384/577056 = 37.50% |
| ge_16mib | 68 (62–68) | 1210804 (1198976–1255600) | 968704 (917504–972800) | 40 (39–41) | 0 (0–0) | 281476 | 281476/577056 = 48.78% |

#### sefer_stack_b (dominant non-THP bucket: none; total non-THP Rss median-of-bins 601156 KiB)

| bin | mappings med (min-max) | rss_kib med (min-max) | anon_huge_kib med (min-max) | hg med (min-max) | nh med (min-max) | non-THP rss_kib med | share of non-THP Rss |
|---|---:|---:|---:|---:|---:|---:|---|
| lt_2mib | 8 (7–9) | 292 (88–336) | 0 (0–0) | 0 (0–0) | 2 (2–2) | 292 | 292/601156 = 0.05% |
| 2_4mib | 35 (26–36) | 51224 (49176–59636) | 51200 (49152–59392) | 26 (25–30) | 0 (0–0) | 24 | 24/601156 = 0.00% |
| 4_8mib | 82 (75–89) | 230100 (216496–253988) | 147456 (143360–172032) | 30 (29–37) | 0 (0–0) | 81956 | 81956/601156 = 13.63% |
| 8_16mib | 82 (75–83) | 511376 (464744–513092) | 278528 (268288–282624) | 27 (26–28) | 0 (0–0) | 230468 | 230468/601156 = 38.34% |
| ge_16mib | 68 (62–69) | 1228448 (1200996–1270880) | 956416 (940032–972800) | 40 (40–41) | 0 (0–0) | 288416 | 288416/601156 = 47.98% |

#### mi (dominant non-THP bucket: lt_2mib; total non-THP Rss median-of-bins 316 KiB)

| bin | mappings med (min-max) | rss_kib med (min-max) | anon_huge_kib med (min-max) | hg med (min-max) | nh med (min-max) | non-THP rss_kib med | share of non-THP Rss |
|---|---:|---:|---:|---:|---:|---:|---|
| lt_2mib | 7 (7–7) | 284 (264–292) | 0 (0–0) | 0 (0–0) | 2 (2–2) | 284 | 284/316 = 89.87% |
| 2_4mib | 1 (1–1) | 8 (8–8) | 0 (0–0) | 0 (0–0) | 0 (0–0) | 8 | 8/316 = 2.53% |
| 4_8mib | 1 (1–1) | 24 (24–24) | 0 (0–0) | 0 (0–0) | 0 (0–0) | 24 | 24/316 = 7.59% |
| 8_16mib | 0 (0–0) | 0 (0–0) | 0 (0–0) | 0 (0–0) | 0 (0–0) | 0 | 0/316 = 0.00% |
| ge_16mib | 2 (2–2) | 1849344 (1744896–1947648) | 1849344 (1744896–1947648) | 2 (2–2) | 0 (0–0) | 0 | 0/316 = 0.00% |

<!-- GENERATED:P603-DIGEST:d1_bins END -->

<!-- GENERATED:P603-DIGEST:out_of_bin BEGIN -->
### Out-of-bin summary (census named_special + file_backed, medians (min-max); these are the categories the D5 FULL census total includes)

- sefer: named_special mappings 6 (6–6), Rss 132 KiB (128–136); file_backed mappings 24 (24–24), Rss 3100 KiB (3084–3124)
- sefer_thp2: named_special mappings 6 (6–6), Rss 128 KiB (128–136); file_backed mappings 24 (24–24), Rss 3120 KiB (3032–3120)
- sefer_thp2_cache2g: named_special mappings 6 (6–6), Rss 128 KiB (128–136); file_backed mappings 24 (24–24), Rss 3080 KiB (2976–3120)
- sefer_thp2_cache2g_prefix: named_special mappings 6 (6–6), Rss 132 KiB (124–132); file_backed mappings 24 (24–24), Rss 3120 KiB (3068–3120)
- sefer_stack_b: named_special mappings 6 (6–6), Rss 128 KiB (124–136); file_backed mappings 24 (24–24), Rss 3112 KiB (3056–3120)
- mi: named_special mappings 6 (6–6), Rss 60 KiB (60–64); file_backed mappings 24 (24–24), Rss 4116 KiB (4112–4116)

Liveness confound (design SS9 note): the `live_peak` census is a whole-process smaps pass with no allocator-liveness filter, so CACHED mappings (2 GiB-budget arms keep evicted mappings resident) are counted too.
<!-- GENERATED:P603-DIGEST:out_of_bin END -->

<!-- GENERATED:P603-DIGEST:vs_sefer BEGIN -->
### Intra-slot comparison of thp arms vs `sefer` (bin deltas; SS7.2: this is the comparison Variant A resolves, at bin level)

#### sefer_thp2 vs sefer (median per bin; delta = med(sefer_thp2) - med(sefer); ratio = med(sefer_thp2) / med(sefer) with both medians inline)

- lt_2mib: mappings: 8 - 9 = -1, ratio 8/9 = 0.889; rss_kib: 140 - 432 = -292, ratio 140/432 = 0.324; anon_huge_kib: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_hg: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_nh: 2 - 2 = 0, ratio 2/2 = 1.000
- 2_4mib: mappings: 38 - 29 = 9, ratio 38/29 = 1.310; rss_kib: 51224 - 24 = 51200, ratio 51224/24 = 2134.333; anon_huge_kib: 51200 - 0 = 51200, ratio 51200/0 (undefined; zero denominator); vmflags_hg: 26 - 1 = 25, ratio 26/1 = 26.000; vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- 4_8mib: mappings: 80 - 236 = -156, ratio 80/236 = 0.339; rss_kib: 229960 - 430376 = -200416, ratio 229960/430376 = 0.534; anon_huge_kib: 143360 - 18432 = 124928, ratio 143360/18432 = 7.778; vmflags_hg: 29 - 5 = 24, ratio 29/5 = 5.800; vmflags_nh: 0 - 91 = -91, ratio 0/91 = 0.000
- 8_16mib: mappings: 83 - 89 = -6, ratio 83/89 = 0.933; rss_kib: 504840 - 620368 = -115528, ratio 504840/620368 = 0.814; anon_huge_kib: 274432 - 274432 = 0, ratio 274432/274432 = 1.000; vmflags_hg: 26 - 26 = 0, ratio 26/26 = 1.000; vmflags_nh: 0 - 25 = -25, ratio 0/25 = 0.000
- ge_16mib: mappings: 63 - 37 = 26, ratio 63/37 = 1.703; rss_kib: 1157280 - 878592 = 278688, ratio 1157280/878592 = 1.317; anon_huge_kib: 878592 - 878592 = 0, ratio 878592/878592 = 1.000; vmflags_hg: 37 - 37 = 0, ratio 37/37 = 1.000; vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)

#### sefer_thp2_cache2g vs sefer (median per bin; delta = med(sefer_thp2_cache2g) - med(sefer); ratio = med(sefer_thp2_cache2g) / med(sefer) with both medians inline)

- lt_2mib: mappings: 8 - 9 = -1, ratio 8/9 = 0.889; rss_kib: 332 - 432 = -100, ratio 332/432 = 0.769; anon_huge_kib: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_hg: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_nh: 2 - 2 = 0, ratio 2/2 = 1.000
- 2_4mib: mappings: 32 - 29 = 3, ratio 32/29 = 1.103; rss_kib: 51224 - 24 = 51200, ratio 51224/24 = 2134.333; anon_huge_kib: 51200 - 0 = 51200, ratio 51200/0 (undefined; zero denominator); vmflags_hg: 26 - 1 = 25, ratio 26/1 = 26.000; vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- 4_8mib: mappings: 82 - 236 = -154, ratio 82/236 = 0.347; rss_kib: 230100 - 430376 = -200276, ratio 230100/430376 = 0.535; anon_huge_kib: 147456 - 18432 = 129024, ratio 147456/18432 = 8.000; vmflags_hg: 30 - 5 = 25, ratio 30/5 = 6.000; vmflags_nh: 0 - 91 = -91, ratio 0/91 = 0.000
- 8_16mib: mappings: 82 - 89 = -7, ratio 82/89 = 0.921; rss_kib: 511372 - 620368 = -108996, ratio 511372/620368 = 0.824; anon_huge_kib: 278528 - 274432 = 4096, ratio 278528/274432 = 1.015; vmflags_hg: 27 - 26 = 1, ratio 27/26 = 1.038; vmflags_nh: 0 - 25 = -25, ratio 0/25 = 0.000
- ge_16mib: mappings: 68 - 37 = 31, ratio 68/37 = 1.838; rss_kib: 1228448 - 878592 = 349856, ratio 1228448/878592 = 1.398; anon_huge_kib: 956416 - 878592 = 77824, ratio 956416/878592 = 1.089; vmflags_hg: 40 - 37 = 3, ratio 40/37 = 1.081; vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)

#### sefer_thp2_cache2g_prefix vs sefer (median per bin; delta = med(sefer_thp2_cache2g_prefix) - med(sefer); ratio = med(sefer_thp2_cache2g_prefix) / med(sefer) with both medians inline)

- lt_2mib: mappings: 7 - 9 = -2, ratio 7/9 = 0.778; rss_kib: 88 - 432 = -344, ratio 88/432 = 0.204; anon_huge_kib: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_hg: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_nh: 2 - 2 = 0, ratio 2/2 = 1.000
- 2_4mib: mappings: 30 - 29 = 1, ratio 30/29 = 1.034; rss_kib: 53512 - 24 = 53488, ratio 53512/24 = 2229.667; anon_huge_kib: 53248 - 0 = 53248, ratio 53248/0 (undefined; zero denominator); vmflags_hg: 27 - 1 = 26, ratio 27/1 = 27.000; vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- 4_8mib: mappings: 84 - 236 = -152, ratio 84/236 = 0.356; rss_kib: 231496 - 430376 = -198880, ratio 231496/430376 = 0.538; anon_huge_kib: 145408 - 18432 = 126976, ratio 145408/18432 = 7.889; vmflags_hg: 29 - 5 = 24, ratio 29/5 = 5.800; vmflags_nh: 0 - 91 = -91, ratio 0/91 = 0.000
- 8_16mib: mappings: 79 - 89 = -10, ratio 79/89 = 0.888; rss_kib: 486720 - 620368 = -133648, ratio 486720/620368 = 0.785; anon_huge_kib: 272384 - 274432 = -2048, ratio 272384/274432 = 0.993; vmflags_hg: 27 - 26 = 1, ratio 27/26 = 1.038; vmflags_nh: 0 - 25 = -25, ratio 0/25 = 0.000
- ge_16mib: mappings: 68 - 37 = 31, ratio 68/37 = 1.838; rss_kib: 1210804 - 878592 = 332212, ratio 1210804/878592 = 1.378; anon_huge_kib: 968704 - 878592 = 90112, ratio 968704/878592 = 1.103; vmflags_hg: 40 - 37 = 3, ratio 40/37 = 1.081; vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)

#### sefer_stack_b vs sefer (median per bin; delta = med(sefer_stack_b) - med(sefer); ratio = med(sefer_stack_b) / med(sefer) with both medians inline)

- lt_2mib: mappings: 8 - 9 = -1, ratio 8/9 = 0.889; rss_kib: 292 - 432 = -140, ratio 292/432 = 0.676; anon_huge_kib: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_hg: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_nh: 2 - 2 = 0, ratio 2/2 = 1.000
- 2_4mib: mappings: 35 - 29 = 6, ratio 35/29 = 1.207; rss_kib: 51224 - 24 = 51200, ratio 51224/24 = 2134.333; anon_huge_kib: 51200 - 0 = 51200, ratio 51200/0 (undefined; zero denominator); vmflags_hg: 26 - 1 = 25, ratio 26/1 = 26.000; vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- 4_8mib: mappings: 82 - 236 = -154, ratio 82/236 = 0.347; rss_kib: 230100 - 430376 = -200276, ratio 230100/430376 = 0.535; anon_huge_kib: 147456 - 18432 = 129024, ratio 147456/18432 = 8.000; vmflags_hg: 30 - 5 = 25, ratio 30/5 = 6.000; vmflags_nh: 0 - 91 = -91, ratio 0/91 = 0.000
- 8_16mib: mappings: 82 - 89 = -7, ratio 82/89 = 0.921; rss_kib: 511376 - 620368 = -108992, ratio 511376/620368 = 0.824; anon_huge_kib: 278528 - 274432 = 4096, ratio 278528/274432 = 1.015; vmflags_hg: 27 - 26 = 1, ratio 27/26 = 1.038; vmflags_nh: 0 - 25 = -25, ratio 0/25 = 0.000
- ge_16mib: mappings: 68 - 37 = 31, ratio 68/37 = 1.838; rss_kib: 1228448 - 878592 = 349856, ratio 1228448/878592 = 1.398; anon_huge_kib: 956416 - 878592 = 77824, ratio 956416/878592 = 1.089; vmflags_hg: 40 - 37 = 3, ratio 40/37 = 1.081; vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)

<!-- GENERATED:P603-DIGEST:vs_sefer END -->

<!-- GENERATED:P603-DIGEST:vs_mi BEGIN -->
### Intra-slot comparison of thp arms vs `mi` (bin deltas; `mi` is the in-slot near-fully-huge reference)

#### sefer_thp2 vs mi (median per bin; delta = med(sefer_thp2) - med(mi); ratio = med(sefer_thp2) / med(mi) with both medians inline)

- lt_2mib: mappings: 8 - 7 = 1, ratio 8/7 = 1.143; rss_kib: 140 - 284 = -144, ratio 140/284 = 0.493; anon_huge_kib: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_hg: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_nh: 2 - 2 = 0, ratio 2/2 = 1.000
- 2_4mib: mappings: 38 - 1 = 37, ratio 38/1 = 38.000; rss_kib: 51224 - 8 = 51216, ratio 51224/8 = 6403.000; anon_huge_kib: 51200 - 0 = 51200, ratio 51200/0 (undefined; zero denominator); vmflags_hg: 26 - 0 = 26, ratio 26/0 (undefined; zero denominator); vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- 4_8mib: mappings: 80 - 1 = 79, ratio 80/1 = 80.000; rss_kib: 229960 - 24 = 229936, ratio 229960/24 = 9581.667; anon_huge_kib: 143360 - 0 = 143360, ratio 143360/0 (undefined; zero denominator); vmflags_hg: 29 - 0 = 29, ratio 29/0 (undefined; zero denominator); vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- 8_16mib: mappings: 83 - 0 = 83, ratio 83/0 (undefined; zero denominator); rss_kib: 504840 - 0 = 504840, ratio 504840/0 (undefined; zero denominator); anon_huge_kib: 274432 - 0 = 274432, ratio 274432/0 (undefined; zero denominator); vmflags_hg: 26 - 0 = 26, ratio 26/0 (undefined; zero denominator); vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- ge_16mib: mappings: 63 - 2 = 61, ratio 63/2 = 31.500; rss_kib: 1157280 - 1849344 = -692064, ratio 1157280/1849344 = 0.626; anon_huge_kib: 878592 - 1849344 = -970752, ratio 878592/1849344 = 0.475; vmflags_hg: 37 - 2 = 35, ratio 37/2 = 18.500; vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)

#### sefer_thp2_cache2g vs mi (median per bin; delta = med(sefer_thp2_cache2g) - med(mi); ratio = med(sefer_thp2_cache2g) / med(mi) with both medians inline)

- lt_2mib: mappings: 8 - 7 = 1, ratio 8/7 = 1.143; rss_kib: 332 - 284 = 48, ratio 332/284 = 1.169; anon_huge_kib: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_hg: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_nh: 2 - 2 = 0, ratio 2/2 = 1.000
- 2_4mib: mappings: 32 - 1 = 31, ratio 32/1 = 32.000; rss_kib: 51224 - 8 = 51216, ratio 51224/8 = 6403.000; anon_huge_kib: 51200 - 0 = 51200, ratio 51200/0 (undefined; zero denominator); vmflags_hg: 26 - 0 = 26, ratio 26/0 (undefined; zero denominator); vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- 4_8mib: mappings: 82 - 1 = 81, ratio 82/1 = 82.000; rss_kib: 230100 - 24 = 230076, ratio 230100/24 = 9587.500; anon_huge_kib: 147456 - 0 = 147456, ratio 147456/0 (undefined; zero denominator); vmflags_hg: 30 - 0 = 30, ratio 30/0 (undefined; zero denominator); vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- 8_16mib: mappings: 82 - 0 = 82, ratio 82/0 (undefined; zero denominator); rss_kib: 511372 - 0 = 511372, ratio 511372/0 (undefined; zero denominator); anon_huge_kib: 278528 - 0 = 278528, ratio 278528/0 (undefined; zero denominator); vmflags_hg: 27 - 0 = 27, ratio 27/0 (undefined; zero denominator); vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- ge_16mib: mappings: 68 - 2 = 66, ratio 68/2 = 34.000; rss_kib: 1228448 - 1849344 = -620896, ratio 1228448/1849344 = 0.664; anon_huge_kib: 956416 - 1849344 = -892928, ratio 956416/1849344 = 0.517; vmflags_hg: 40 - 2 = 38, ratio 40/2 = 20.000; vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)

#### sefer_thp2_cache2g_prefix vs mi (median per bin; delta = med(sefer_thp2_cache2g_prefix) - med(mi); ratio = med(sefer_thp2_cache2g_prefix) / med(mi) with both medians inline)

- lt_2mib: mappings: 7 - 7 = 0, ratio 7/7 = 1.000; rss_kib: 88 - 284 = -196, ratio 88/284 = 0.310; anon_huge_kib: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_hg: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_nh: 2 - 2 = 0, ratio 2/2 = 1.000
- 2_4mib: mappings: 30 - 1 = 29, ratio 30/1 = 30.000; rss_kib: 53512 - 8 = 53504, ratio 53512/8 = 6689.000; anon_huge_kib: 53248 - 0 = 53248, ratio 53248/0 (undefined; zero denominator); vmflags_hg: 27 - 0 = 27, ratio 27/0 (undefined; zero denominator); vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- 4_8mib: mappings: 84 - 1 = 83, ratio 84/1 = 84.000; rss_kib: 231496 - 24 = 231472, ratio 231496/24 = 9645.667; anon_huge_kib: 145408 - 0 = 145408, ratio 145408/0 (undefined; zero denominator); vmflags_hg: 29 - 0 = 29, ratio 29/0 (undefined; zero denominator); vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- 8_16mib: mappings: 79 - 0 = 79, ratio 79/0 (undefined; zero denominator); rss_kib: 486720 - 0 = 486720, ratio 486720/0 (undefined; zero denominator); anon_huge_kib: 272384 - 0 = 272384, ratio 272384/0 (undefined; zero denominator); vmflags_hg: 27 - 0 = 27, ratio 27/0 (undefined; zero denominator); vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- ge_16mib: mappings: 68 - 2 = 66, ratio 68/2 = 34.000; rss_kib: 1210804 - 1849344 = -638540, ratio 1210804/1849344 = 0.655; anon_huge_kib: 968704 - 1849344 = -880640, ratio 968704/1849344 = 0.524; vmflags_hg: 40 - 2 = 38, ratio 40/2 = 20.000; vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)

#### sefer_stack_b vs mi (median per bin; delta = med(sefer_stack_b) - med(mi); ratio = med(sefer_stack_b) / med(mi) with both medians inline)

- lt_2mib: mappings: 8 - 7 = 1, ratio 8/7 = 1.143; rss_kib: 292 - 284 = 8, ratio 292/284 = 1.028; anon_huge_kib: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_hg: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator); vmflags_nh: 2 - 2 = 0, ratio 2/2 = 1.000
- 2_4mib: mappings: 35 - 1 = 34, ratio 35/1 = 35.000; rss_kib: 51224 - 8 = 51216, ratio 51224/8 = 6403.000; anon_huge_kib: 51200 - 0 = 51200, ratio 51200/0 (undefined; zero denominator); vmflags_hg: 26 - 0 = 26, ratio 26/0 (undefined; zero denominator); vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- 4_8mib: mappings: 82 - 1 = 81, ratio 82/1 = 82.000; rss_kib: 230100 - 24 = 230076, ratio 230100/24 = 9587.500; anon_huge_kib: 147456 - 0 = 147456, ratio 147456/0 (undefined; zero denominator); vmflags_hg: 30 - 0 = 30, ratio 30/0 (undefined; zero denominator); vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- 8_16mib: mappings: 82 - 0 = 82, ratio 82/0 (undefined; zero denominator); rss_kib: 511376 - 0 = 511376, ratio 511376/0 (undefined; zero denominator); anon_huge_kib: 278528 - 0 = 278528, ratio 278528/0 (undefined; zero denominator); vmflags_hg: 27 - 0 = 27, ratio 27/0 (undefined; zero denominator); vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)
- ge_16mib: mappings: 68 - 2 = 66, ratio 68/2 = 34.000; rss_kib: 1228448 - 1849344 = -620896, ratio 1228448/1849344 = 0.664; anon_huge_kib: 956416 - 1849344 = -892928, ratio 956416/1849344 = 0.517; vmflags_hg: 40 - 2 = 38, ratio 40/2 = 20.000; vmflags_nh: 0 - 0 = 0, ratio 0/0 (undefined; zero denominator)

<!-- GENERATED:P603-DIGEST:vs_mi END -->

<!-- GENERATED:P603-DIGEST:cross_check BEGIN -->
### Cross-check (SS8.2, REPORTED ONLY, never asserted): judge `anon_huge_peak` (BYTES, per examples/g1_wild_judge/metrics.rs) vs census sum of per-bin AnonHugePages (KiB); plus peak_rss and faults

| arm | judge peak_rss per rep (B -> KiB) | judge anon_huge_peak med (B = <bytes>; -> KiB) | census sum anon_huge med (KiB) | ratio census/judge (KiB/KiB) | faults per rep |
|---|---|---|---|---|---|
| sefer | 2037329920 B = 1989580 KiB, 2075017216 B = 2026384 KiB, 2075025408 B = 2026392 KiB, 1928568832 B = 1883368 KiB, 1928544256 B = 1883344 KiB | 1256194048 B = 1226752 KiB (1161216–1259520 KiB) | 1171456 | 0.955 | 204533, 214574, 214583, 195118, 195114 |
| sefer_thp2 | 2037080064 B = 1989336 KiB, 2075029504 B = 2026396 KiB, 2075078656 B = 2026444 KiB, 1928273920 B = 1883080 KiB, 1928433664 B = 1883236 KiB | 1449132032 B = 1415168 KiB (1337344–1443840 KiB) | 1347584 | 0.952 | 152904, 162425, 162421, 146548, 146548 |
| sefer_thp2_cache2g | 2055376896 B = 2007204 KiB, 2141175808 B = 2090992 KiB, 2141347840 B = 2091160 KiB, 2009624576 B = 1962524 KiB, 2009681920 B = 1962580 KiB | 1476395008 B = 1441792 KiB (1404928–1474560 KiB) | 1433600 | 0.994 | 142654, 157305, 157310, 142442, 142442 |
| sefer_thp2_cache2g_prefix | 2039934976 B = 1992124 KiB, 2129383424 B = 2079476 KiB, 2129453056 B = 2079544 KiB, 1975812096 B = 1929504 KiB, 1975767040 B = 1929460 KiB | 1478492160 B = 1443840 KiB (1388544–1476608 KiB) | 1439744 | 0.997 | 138093, 153736, 153730, 137753, 137756 |
| sefer_stack_b | 2055389184 B = 2007216 KiB, 2141261824 B = 2091076 KiB, 2141356032 B = 2091168 KiB, 2009669632 B = 1962568 KiB, 2009677824 B = 1962576 KiB | 1476395008 B = 1441792 KiB (1404928–1474560 KiB) | 1433600 | 0.994 | 142651, 157308, 157310, 142435, 142438 |
| mi | 1898356736 B = 1853864 KiB, 1999028224 B = 1952176 KiB, 1999024128 B = 1952172 KiB, 1791377408 B = 1749392 KiB, 1791377408 B = 1749392 KiB | 1893728256 B = 1849344 KiB (1744896–1947648 KiB) | 1849344 | 1.000 | 1598, 1643, 1645, 1543, 1539 |

The census is one smaps pass at `live_peak` while `anon_huge_peak` is the judge's running maximum; they need not agree and are NOT asserted equal (SS8.2: reported only).
<!-- GENERATED:P603-DIGEST:cross_check END -->

<!-- GENERATED:P603-DIGEST:decision_table BEGIN -->
### Pre-registered decision table (design SS9, applied AUTOMATICALLY; resolution power per SS7.2: Variant A resolves host-mode gating, row e and BIN-LEVEL row a1 ONLY; a2/b/c/d print UNDECIDABLE-under-Variant-A explicitly)

| row | registered condition | verdict | computed condition detail |
|---|---|---|---|
| e | mode never/null, oracle SS8 fails, or no dominant bucket | TRIGGERED (row-e condition met per §9: attribution UNDECIDABLE -> NO-GO from this diagnostic; resolved by Variant A) | no dominant non-THP bucket on any thp arm: sefer_thp2: no dominant bucket (top bucket ge_16mib carries only 44.0% < 50% of non-THP Rss, top share 44.0%); sefer_thp2_cache2g: no dominant bucket (top bucket ge_16mib carries only 48.7% < 50% of non-THP Rss, top share 48.7%); sefer_thp2_cache2g_prefix: no dominant bucket (top bucket ge_16mib carries only 48.8% < 50% of non-THP Rss, top share 48.8%); sefer_stack_b: no dominant bucket (top bucket ge_16mib carries only 48.0% < 50% of non-THP Rss, top share 48.0%) |
| a1 | madvise; nh-flagged sub-8 MiB concentration, boundary shifted vs same-slot sefer (bin-level) | NOT SUPPORTED at bin level (0/4 thp arms meet the preregistered criteria, < A1_MIN_ARMS = 2) | sefer_thp2: dominant=none (top bucket ge_16mib carries only 44.0% < 50% of non-THP Rss); shifted=YES (arm 67140-105240 vs sefer 361948-447468: SHIFTED); nh-dominated=NO (not nh-dominated: no dominant bucket); dominant sub-8 MiB=NO (no dominant bucket); sefer_thp2_cache2g: dominant=none (top bucket ge_16mib carries only 48.7% < 50% of non-THP Rss); shifted=YES (arm 70892-86740 vs sefer 361948-447468: SHIFTED); nh-dominated=NO (not nh-dominated: no dominant bucket); dominant sub-8 MiB=NO (no dominant bucket); sefer_thp2_cache2g_prefix: dominant=none (top bucket ge_16mib carries only 48.8% < 50% of non-THP Rss); shifted=YES (arm 74524-86088 vs sefer 361948-447468: SHIFTED); nh-dominated=NO (not nh-dominated: no dominant bucket); dominant sub-8 MiB=NO (no dominant bucket); sefer_stack_b: dominant=none (top bucket ge_16mib carries only 48.0% < 50% of non-THP Rss); shifted=YES (arm 69040-86740 vs sefer 361948-447468: SHIFTED); nh-dominated=NO (not nh-dominated: no dominant bucket); dominant sub-8 MiB=NO (no dominant bucket) |
| a2 | always; same nh-dominated census | UNDECIDABLE-under-Variant-A | requires always; D6 recorded madvise |
| b | any non-never mode; non-huge Rss dominated by advice-eligible bins' unadvised weight (8-16 MiB, AnonHugePages ~= 2 MiB floor) | UNDECIDABLE-under-Variant-A (criterion weighs unadvised Rss; needs Variant B flag-keyed Rss sub-sums) | sefer_thp2: non-THP Rss in 4-8+8-16 MiB bins 85844+228360=314204 KiB; 8-16 MiB AnonHugePages median 274432 KiB (= 134 x 2 MiB granule); sefer_thp2_cache2g: non-THP Rss in 4-8+8-16 MiB bins 72736+230468=303204 KiB; 8-16 MiB AnonHugePages median 278528 KiB (= 136 x 2 MiB granule); sefer_thp2_cache2g_prefix: non-THP Rss in 4-8+8-16 MiB bins 78848+216384=295232 KiB; 8-16 MiB AnonHugePages median 272384 KiB (= 133 x 2 MiB granule); sefer_stack_b: non-THP Rss in 4-8+8-16 MiB bins 81956+230468=312424 KiB; 8-16 MiB AnonHugePages median 278528 KiB (= 136 x 2 MiB granule) |
| c | any non-never mode; non-huge Rss dominated by small-segment mappings | UNDECIDABLE-under-Variant-A (bin-level counts do not separate H4 from H7; needs Variant B) | the bin an ordinary small-segment VMA lands in is NOT established (design SS9 row c); small segments ARE advised by default (SS4) |
| d | any non-never mode; hg-flagged VMAs show AnonHugePages ~= 0 | UNDECIDABLE-under-Variant-A (aggregate bins carry hg/nh COUNTS only, not flag-conditioned AnonHugePages; needs Variant B) | hg counts per thp arm (all bins): sefer_stack_b=123, sefer_thp2=118, sefer_thp2_cache2g=123, sefer_thp2_cache2g_prefix=123 |

Host mode for this evaluation: `madvise` (D6). D5 oracle (SS8.1): PASS in every rep. Row a1's verdict is a BIN-LEVEL (count-based) result; its Rss-weighted form stays UNDECIDABLE-under-Variant-A.

Liveness confound applies to every row (cached/non-live Large mappings counted; see out_of_bin section).
<!-- GENERATED:P603-DIGEST:decision_table END -->
