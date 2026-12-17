# P604: Dense `large_dense` THP residual — per-VMA cross-table attribution, Variant B — Results

## Scope

Measurement-only report for the single P604 diagnostic slot (Variant B: judge diagnostic extension from PR 585, gated by `G1_TAIL_DIAG=1`; design `docs/perf/P604_DENSE_THP_VMA_DETAIL_DESIGN.md` §5–§8): a **RESULT** about what the judge's per-VMA cross-table observed on the THP arms at `large_dense` `live_peak`. Runtime code, defaults, APIs, and shipped behavior are unchanged; **no default change is authorized or recommended by this report**. No allocator code was executed locally; the archived judge binary (`vj-diag`) was NOT run locally and is NOT committed (its sha256 is recorded in `docs/perf/p604/results/vj-diag.sha256` and in `docs/perf/p604/results/manifest.json`).

Every table below is reproduced verbatim from the fail-closed digest `docs/perf/p604/p604_results_digest.py` (default mode, `python -B -I -X utf8`), which verifies `docs/perf/p604/results/p604-large_dense.tar.gz` + `docs/perf/p604/results/manifest.json` (archive and per-member sha256) BEFORE any number is computed. No table is hand-written. Companion CSV: `docs/perf/P604_DENSE_THP_VMA_DETAIL_RESULTS_summary.csv` (written by the same digest run; slot commit `a6c0f34a71bf14e40e317db956bdded1726660cd`). The manifest is built by `--pack`; its `identity` block was extended manually after packing (the frozen tool carries only five identity keys), so a re-run of `--pack` would drop the manually added keys (known limitation of the frozen tool; the next use is to extend it before any future run), and the seven byte-sidecars live OUTSIDE the fail-closed pack contour, pinned by `docs/perf/p604/results/sidecars.sha256`. The digest's GENERATED sections on the archive byte-match the slot's own Digest step output (committed as `docs/perf/p604/results/slot_digest.txt`) except the expected `Data source:` line (collected slot directory there, archived tar here) — no other difference.

## Allocator layer under test

Observed — the judge calls the arm's `SeferAlloc` methods directly (design §2, `examples/g1_wild_judge/dispatch.rs`); it is **not** installed as a `#[global_allocator]`. `mi` runs via direct mimalloc binding (`static MI: mimalloc::MiMalloc`). Every conclusion here applies to the judge's direct-call path only; nothing constrains `System` or any global-allocator path.

## Identity

One manual CI slot run: GitHub Actions run `50183747233`, slot `docs/perf/p604/p604_slot.yml`, slot commit `a6c0f34a71bf14e40e317db956bdded1726660cd` (source `origin/main` `a614529bc`). TWO trees, named separately (the P603 lesson): the SLOT-COMMIT tree recorded in-slot (`source_identity.txt` `tree=`) is `138c101f32cd4fbe2fab8f861e485a2f5298efe8`; the SOURCE tree of `origin/main` `a614529bc` is `9ca9c60ca4fb2cb201b06938589ae745ec815e2c` (`git rev-parse`-verified). `cargo_lock_sha256` `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`, runner label `ubuntu-latest`, base seed 0 (rep k uses seed k), one-shot carrier `p669-p604-run1-20261218` (preserved as archive tag `archive/p669-p604-run1-20261218`; the tag is not created here). One host, one scenario: Intel(R) Xeon(R) 6975P-C, kernel Linux 7.0.0-1021-aws, VM `ip-10-0-143-181`, AWS — a DIFFERENT host class than the P603 slot (AMD EPYC 7763, azure kernel); this host-class difference is a CONFOUND for any cross-slot P604-vs-P603 numeric comparison, so such comparisons are context only. Host THP mode is RECORDED IN-RECORD by D6 (design §5) — see the GENERATED `d6_host_mode` block below; the belt-and-braces `host_thp.txt` byte-sidecar recorded the same `madvise`/`madvise` bracket selection. 6 arms × 5 diagnostic reps = 30 judge runs; `sefer` and `mi` are IN-SLOT so every comparison is intra-run. No timing of any kind: no `ns_per_op`, no clean/diag comparison, no cross-host ratio (design §7.6).

## Preregistered outcome (decision table §8 of the design; exact rows in the GENERATED `decision_table` block below)

Applied automatically by the digest under the preregistered rules committed BEFORE the run (design §8; `docs/perf/p604/p604_digest_rules.py` with `DOMINANT_SHARE` = 0.50, `MIN_ARMS` = 2):

- **none-dominant (P_none): TRIGGERED** — GENERATED `decision_table`: "TRIGGERED: none-dominant (none supports on 4/4 thp arms, >= MIN_ARMS = 2)". The verdict is the preregistered rule's mechanical outcome (none >= 0.50 of non-THP Rss on 4 of 4 thp arms), read by the preregistered next step, not by prose meaning.
- **hg-dominant (P_hg): NOT TRIGGERED** — "NOT TRIGGERED (hg supports on 0/4 thp arms, < MIN_ARMS = 2)" (GENERATED `decision_table`).
- **nh-dominant (P_nh): NOT TRIGGERED** — "NOT TRIGGERED (nh supports on 0/4 thp arms, < MIN_ARMS = 2)" (GENERATED `decision_table`).
- **tie-diffuse: NOT TRIGGERED** — "NOT TRIGGERED (class none reached MIN_ARMS; see the class rows above)" (GENERATED `decision_table`).

## Descriptive observations (observation separate from conclusion; all numbers from the GENERATED blocks below)

- The thp arms' non-THP residual is ENTIRELY the no-flag class: on all four thp arms the class `none` carries 100.00% of the non-THP Rss (GENERATED `xtable`: e.g. `sefer_thp2` "542548/542568 = 100.00%"), with `nh` 0.00% and `hg` at the "20/542568 = 0.00%" (20 KiB) level (GENERATED `xtable`); the TH11 descriptor reads 0.00% on every arm (GENERATED `xtable` TH11 line).
- The no-flag residual VMAs on the thp arms sit in the `ge_16mib` region and carry `THPeligible` = 0 (GENERATED `klist`: every thp-arm K row shows class `none`, THPeligible 0, `prev hg` True).
- The K examples on the thp arms are LARGE anonymous no-flag VMAs whose `start % 2 MiB` and `size % 2 MiB` are both 0 — sizes such as 48234496 / 39845888 / 33554432 / 31457280 bytes — and each is immediately preceded by an hg VMA (`prev hg` True, GENERATED `klist`); they are only partially resident: the top K row's rss KiB 18860–20296 against a size of 48234496 bytes = 46 MiB (GENERATED `klist`, median rep only).
- The `sefer` arm without the lever is nh-dominant: class `nh` carries "539108/726732 = 74.18%" of its non-THP Rss median 726732 KiB, with `none` at "187604/726732 = 25.81%" (GENERATED `xtable`) — the residual-pin population is real on the un-levered arm.
- `mi` shows near-zero residual with one 1 GiB hg VMA fully huge: total non-THP Rss median 320 KiB (GENERATED `xtable`), and its K list's largest row is a single hg VMA of size 1073741824 bytes with rss KiB 1021952 = AH KiB 1021952 (GENERATED `klist`).

## Confounds and limits

- **Liveness:** the `live_peak` census is a whole-process smaps pass with no allocator-liveness filter; cached/non-live mappings are counted, so "residual" means resident-at-peak, not necessarily live data.
- **K list is a sample, not a census:** the K list holds the top-8 non-THP-Rss example VMAs of ONE median rep per arm (GENERATED `klist`: "rows of the median rep (rep 3)"); statements quoting it describe that median rep only, not all reps and not the full VMA population.
- **`prev_is_hg` is descriptive:** the immediate-predecessor-is-hg bit is an adjacency observation only; it is not part of the cross-table key and establishes no mechanism.
- **The flag-class split does NOT separate H8 (2 MiB-suffix truncation) from H10 (no-flag Large spans) at this resolution** — the design says so outright (design §4); the K list shows only multiples-of-2-MiB sizes/starts on these data, so the suffix criterion (a size in the {2, 4} MiB suffix set) is UNREACHABLE on this data. H8/H10 separation remains a separate future step.
- One host class (Intel Xeon 6975P-C, AWS), n=5 diagnostic reps, no timing of any kind; comparisons with the P603 slot (different host class: AMD EPYC 7763, azure) and with P404 are CONTEXT ONLY.
- VMA merge/split by the kernel can move memory between classes (design §9 risk i): the `none` class may contain non-suffix memory of merged spans.

## Pre-registration integrity

The rules and thresholds used by the decision table were committed to the repository BEFORE the slot ran (PR 584 — design `docs/perf/P604_DENSE_THP_VMA_DETAIL_DESIGN.md` §5–§8; PR 585 — the judge diagnostic extension `tail_diag.rs` and the digest/rules tools `docs/perf/p604/p604_digest_rules.py` with `DOMINANT_SHARE` = 0.50, `MIN_ARMS` = 2). They were not changed after the run; the digest reads them from the committed module and prints the full computed condition detail per arm (GENERATED `decision_table`). This run — CI run `50183747233` — was the FIRST run of the real P604 judge; all §7 executable oracles passed in every rep (GENERATED `oracle_d5`, `d6_host_mode`).

## What is NOT established

- WHICH code path creates the no-flag VMAs that carry the residual is NOT established (the none-dominant verdict ranks the carrier class; it does not identify the producer).
- "The no-flag VMAs never received advice" is a HYPOTHESIS suggested by THPeligible = 0 under a `madvise`-mode host (GENERATED `d6_host_mode`); it is NOT proven — THPeligible semantics are not established here, and H8-suffix truncation vs H10-never-advised spans are not separated at this resolution.
- How much of the residual is "touched increment" vs "non-resident portion that THP would have added" is NOT established (the K rows are partially resident; no fault-time evidence exists).
- The DECISION price of the candidate lever (covering no-flag extents with advice) is NOT established here; this report measures nothing about cost.
- No claim about `System` or `#[global_allocator]` behavior; no timing claim of any kind; no default change.

## Next steps (proposals, NOT launched; each item is a hypothesis until its own task runs)

- (a) **Code reading, not a measurement:** enumerate the Large-span code paths that map/extend a span WITHOUT policy advice (the candidate producers of the `none` class). This is a separate reading task; the paths it lists are CANDIDATES, not established facts.
- (b) **Candidate lever** "cover no-flag extents with advice": price it against P415/P316 and card 162's memory rule. In that decision table the recorded price line is "P415:35: `large` RSS price sefer_thp2 +153.0 MiB VIOLATION" (GENERATED `decision_table` next-step text, as printed) — under card 162's rule that a lever which wins on one parameter and loses on another is the USER'S flag decision, not a default change. Not launched by this report.

## Do not repeat / revisit trigger

Do NOT re-run this slot on the same THP mode (`madvise`/`madvise`) and the same lever configuration: the census was taken once, the §7 oracles passed in every rep, and the §8 decision table has been applied. Revisit ONLY when (a) the lever configuration changes, (b) a host with THP `always` is available (the hg-dominant row's re-run condition), or (c) the judge diagnostic itself changes. Nothing here re-opens Variant A (P603 design §11).

---

## Generated digest sections (verbatim from `docs/perf/p604/p604_results_digest.py`; byte-compared by `--check`)

<!-- GENERATED:P604-DIGEST:identity BEGIN -->
- Data source: archived slot docs/perf/p604/results/p604-large_dense.tar.gz (sha256 verified vs manifest)
- Arm set (design SS6): sefer, sefer_thp2, sefer_thp2_cache2g, sefer_thp2_cache2g_prefix, sefer_stack_b, mi; diagnostic reps n=5; one host, one scenario (`large_dense`); `sefer` and `mi` are IN-SLOT so every comparison below is intra-run.
- No timing oracle (SS7.6): no `ns_per_op`, no clean/diag comparison, no cross-host ratio is computed or published.
- Oracles (SS7): Σ cells == Σ D1 bins (nh>hg priority), rss_gap_pct <= 5% in every rep, D6 enabled/defrag non-null, VMA address order start >= prev_end, dual_flagged_vmas published in every rep.
- FIXTURE reminder: when the source is the fixture jsonl, everything below is fixture, not data; fixtures NEVER enter reports.
<!-- GENERATED:P604-DIGEST:identity END -->

<!-- GENERATED:P604-DIGEST:oracle_d5 BEGIN -->
### D5 census-self-consistency oracle (SS7.2): rss_gap_pct <= 5% in EVERY rep, else that rep is INVALID and the slot's attribution is UNDECIDABLE

| arm | gap_pct per rep | median (min-max) | all reps <= 5% |
|---|---|---|---|
| sefer | rep1=0.008, rep2=0.01, rep3=0.01, rep4=0.008, rep5=0.008 | 0.008 (0.008–0.01) | YES |
| sefer_thp2 | rep1=0.005, rep2=0.005, rep3=0.004, rep4=0.003, rep5=0.003 | 0.004 (0.003–0.005) | YES |
| sefer_thp2_cache2g | rep1=0.004, rep2=0.005, rep3=0.004, rep4=0.004, rep5=0.002 | 0.004 (0.002–0.005) | YES |
| sefer_thp2_cache2g_prefix | rep1=0.004, rep2=0.004, rep3=0.004, rep4=0.004, rep5=0.004 | 0.004 (0.004–0.004) | YES |
| sefer_stack_b | rep1=0.003, rep2=0.004, rep3=0.005, rep4=0.002, rep5=0.002 | 0.003 (0.002–0.005) | YES |
| mi | rep1=0.001, rep2=0.001, rep3=0.001, rep4=0.001, rep5=0.001 | 0.001 (0.001–0.001) | YES |
<!-- GENERATED:P604-DIGEST:oracle_d5 END -->

<!-- GENERATED:P604-DIGEST:d6_host_mode BEGIN -->
### D6 host THP mode (SS7.3: enabled/defrag non-null in EVERY diagnostic record)

- bracket-selected mode `enabled=madvise`, `defrag=madvise` (identical in every record's begin and end, else the digest failed closed above).
- Address-order oracle (SS7.4): vma_order_valid is true in every record, else the record failed closed at validation.
<!-- GENERATED:P604-DIGEST:d6_host_mode END -->

<!-- GENERATED:P604-DIGEST:xtable BEGIN -->
### Per-VMA cross-table at `live_peak` per arm (medians over 5 diagnostic reps with min–max; non-THP Rss = Rss − AnonHugePages, KiB; key = D1 bin × class {hg, nh, none} × THPeligible {0, 1, unknown}, priority nh > hg; sparse cells)

#### sefer (dominant class: nh; total non-THP Rss median 726732 KiB; dual-flagged hg+nh VMAs med 0 (0–0); cells med 11; K examples med 8)

| class | non-THP Rss med (min-max) KiB | share of non-THP Rss |
|---|---:|---|
| hg | 20 (12–20) | 20/726732 = 0.00% |
| nh | 539108 (516964–614716) | 539108/726732 = 74.18% |
| none | 187604 (179140–201816) | 187604/726732 = 25.81% |

- TH11 descriptor (hg cells with THPeligible=0; NO threshold, design SS4): 0 KiB = 0/726732 = 0.00% of non-THP Rss

#### sefer_thp2 (dominant class: none; total non-THP Rss median 542568 KiB; dual-flagged hg+nh VMAs med 0 (0–0); cells med 10; K examples med 8)

| class | non-THP Rss med (min-max) KiB | share of non-THP Rss |
|---|---:|---|
| hg | 20 (12–20) | 20/542568 = 0.00% |
| nh | 0 (0–0) | 0/542568 = 0.00% |
| none | 542548 (542324–603300) | 542548/542568 = 100.00% |

- TH11 descriptor (hg cells with THPeligible=0; NO threshold, design SS4): 0 KiB = 0/542568 = 0.00% of non-THP Rss

#### sefer_thp2_cache2g (dominant class: none; total non-THP Rss median 562160 KiB; dual-flagged hg+nh VMAs med 0 (0–0); cells med 10; K examples med 8)

| class | non-THP Rss med (min-max) KiB | share of non-THP Rss |
|---|---:|---|
| hg | 20 (12–20) | 20/562160 = 0.00% |
| nh | 0 (0–0) | 0/562160 = 0.00% |
| none | 562140 (554216–613244) | 562140/562160 = 100.00% |

- TH11 descriptor (hg cells with THPeligible=0; NO threshold, design SS4): 0 KiB = 0/562160 = 0.00% of non-THP Rss

#### sefer_thp2_cache2g_prefix (dominant class: none; total non-THP Rss median 544940 KiB; dual-flagged hg+nh VMAs med 0 (0–0); cells med 10; K examples med 8)

| class | non-THP Rss med (min-max) KiB | share of non-THP Rss |
|---|---:|---|
| hg | 20 (12–20) | 20/544940 = 0.00% |
| nh | 0 (0–0) | 0/544940 = 0.00% |
| none | 544920 (537680–599688) | 544920/544940 = 100.00% |

- TH11 descriptor (hg cells with THPeligible=0; NO threshold, design SS4): 0 KiB = 0/544940 = 0.00% of non-THP Rss

#### sefer_stack_b (dominant class: none; total non-THP Rss median 562144 KiB; dual-flagged hg+nh VMAs med 0 (0–0); cells med 10; K examples med 8)

| class | non-THP Rss med (min-max) KiB | share of non-THP Rss |
|---|---:|---|
| hg | 20 (12–20) | 20/562144 = 0.00% |
| nh | 0 (0–0) | 0/562144 = 0.00% |
| none | 562124 (554216–613248) | 562124/562144 = 100.00% |

- TH11 descriptor (hg cells with THPeligible=0; NO threshold, design SS4): 0 KiB = 0/562144 = 0.00% of non-THP Rss

#### mi (dominant class: none; total non-THP Rss median 320 KiB; dual-flagged hg+nh VMAs med 0 (0–0); cells med 5; K examples med 8)

| class | non-THP Rss med (min-max) KiB | share of non-THP Rss |
|---|---:|---|
| hg | 0 (0–0) | 0/320 = 0.00% |
| nh | 0 (0–0) | 0/320 = 0.00% |
| none | 320 (300–328) | 320/320 = 100.00% |

- TH11 descriptor (hg cells with THPeligible=0; NO threshold, design SS4): 0 KiB = 0/320 = 0.00% of non-THP Rss

<!-- GENERATED:P604-DIGEST:xtable END -->

<!-- GENERATED:P604-DIGEST:klist BEGIN -->
### K example list (SS5 item 2: up to 16 largest non-THP VMAs per rep; sorted by non-THP Rss DESCENDING, ties by ascending start; start/size in BYTES, rss fields KiB; start/size % 2 MiB shown)

- sefer: examples med 8 (8–8) per rep; rows of the median rep (rep 3):

  | start (B) | size (B) | start % 2 MiB | size % 2 MiB | class | THPeligible | rss KiB | AH KiB | prev hg |
  |---|---:|---:|---:|---|---|---:|---:|---|
  | 140530369429504 | 8388608 | 0 | 0 | nh | 0 | 8176 | 0 | False |
  | 140530834997248 | 8388608 | 0 | 0 | nh | 0 | 8120 | 0 | False |
  | 140528796565504 | 8388608 | 0 | 0 | nh | 0 | 8108 | 0 | False |
  | 140528511352832 | 8388608 | 0 | 0 | nh | 0 | 8104 | 0 | False |
  | 140529681563648 | 8388608 | 0 | 0 | nh | 0 | 8084 | 0 | False |
  | 140530944049152 | 8388608 | 0 | 0 | nh | 0 | 8064 | 0 | False |
  | 140529945804800 | 8388608 | 0 | 0 | nh | 0 | 8020 | 0 | False |
  | 140528674930688 | 8388608 | 0 | 0 | nh | 0 | 8004 | 0 | False |

- sefer_thp2: examples med 8 (8–8) per rep; rows of the median rep (rep 3):

  | start (B) | size (B) | start % 2 MiB | size % 2 MiB | class | THPeligible | rss KiB | AH KiB | prev hg |
  |---|---:|---:|---:|---|---|---:|---:|---|
  | 140250804387840 | 48234496 | 0 | 0 | none | 0 | 18860 | 0 | True |
  | 140250020052992 | 39845888 | 0 | 0 | none | 0 | 16796 | 0 | True |
  | 140249579651072 | 39845888 | 0 | 0 | none | 0 | 16512 | 0 | True |
  | 140251217526784 | 33554432 | 0 | 0 | none | 0 | 15632 | 0 | True |
  | 140249959235584 | 33554432 | 0 | 0 | none | 0 | 14920 | 0 | True |
  | 140250412220416 | 33554432 | 0 | 0 | none | 0 | 14080 | 0 | True |
  | 140250489815040 | 31457280 | 0 | 0 | none | 0 | 13252 | 0 | True |
  | 140250355597312 | 31457280 | 0 | 0 | none | 0 | 12964 | 0 | True |

- sefer_thp2_cache2g: examples med 8 (8–8) per rep; rows of the median rep (rep 3):

  | start (B) | size (B) | start % 2 MiB | size % 2 MiB | class | THPeligible | rss KiB | AH KiB | prev hg |
  |---|---:|---:|---:|---|---|---:|---:|---|
  | 140455679361024 | 48234496 | 0 | 0 | none | 0 | 19916 | 0 | True |
  | 140453169070080 | 50331648 | 0 | 0 | none | 0 | 18480 | 0 | True |
  | 140454895026176 | 39845888 | 0 | 0 | none | 0 | 16872 | 0 | True |
  | 140454454624256 | 39845888 | 0 | 0 | none | 0 | 16568 | 0 | True |
  | 140456092499968 | 33554432 | 0 | 0 | none | 0 | 15140 | 0 | True |
  | 140455287193600 | 33554432 | 0 | 0 | none | 0 | 14428 | 0 | True |
  | 140454834208768 | 33554432 | 0 | 0 | none | 0 | 14420 | 0 | True |
  | 140455159267328 | 31457280 | 0 | 0 | none | 0 | 13768 | 0 | True |

- sefer_thp2_cache2g_prefix: examples med 8 (8–8) per rep; rows of the median rep (rep 3):

  | start (B) | size (B) | start % 2 MiB | size % 2 MiB | class | THPeligible | rss KiB | AH KiB | prev hg |
  |---|---:|---:|---:|---|---|---:|---:|---|
  | 140612953178112 | 48234496 | 0 | 0 | none | 0 | 20296 | 0 | True |
  | 140611728441344 | 39845888 | 0 | 0 | none | 0 | 16640 | 0 | True |
  | 140610438692864 | 50331648 | 0 | 0 | none | 0 | 16292 | 0 | True |
  | 140613366317056 | 33554432 | 0 | 0 | none | 0 | 15136 | 0 | True |
  | 140612108025856 | 33554432 | 0 | 0 | none | 0 | 15132 | 0 | True |
  | 140612561010688 | 33554432 | 0 | 0 | none | 0 | 14104 | 0 | True |
  | 140612504387584 | 31457280 | 0 | 0 | none | 0 | 12720 | 0 | True |
  | 140612638605312 | 31457280 | 0 | 0 | none | 0 | 12672 | 0 | True |

- sefer_stack_b: examples med 8 (8–8) per rep; rows of the median rep (rep 3):

  | start (B) | size (B) | start % 2 MiB | size % 2 MiB | class | THPeligible | rss KiB | AH KiB | prev hg |
  |---|---:|---:|---:|---|---|---:|---:|---|
  | 139893244166144 | 48234496 | 0 | 0 | none | 0 | 19916 | 0 | True |
  | 139890733875200 | 50331648 | 0 | 0 | none | 0 | 18480 | 0 | True |
  | 139892459831296 | 39845888 | 0 | 0 | none | 0 | 16872 | 0 | True |
  | 139892019429376 | 39845888 | 0 | 0 | none | 0 | 16568 | 0 | True |
  | 139893657305088 | 33554432 | 0 | 0 | none | 0 | 15140 | 0 | True |
  | 139892851998720 | 31457280 | 0 | 0 | none | 0 | 14428 | 0 | True |
  | 139892399013888 | 33554432 | 0 | 0 | none | 0 | 14420 | 0 | True |
  | 139892724072448 | 31457280 | 0 | 0 | none | 0 | 13768 | 0 | True |

- mi: examples med 8 (8–8) per rep; rows of the median rep (rep 3):

  | start (B) | size (B) | start % 2 MiB | size % 2 MiB | class | THPeligible | rss KiB | AH KiB | prev hg |
  |---|---:|---:|---:|---|---|---:|---:|---|
  | 140451559170048 | 2555904 | 712704 | 458752 | none | 0 | 168 | 0 | False |
  | 140451564937216 | 131072 | 188416 | 131072 | none | 0 | 84 | 0 | False |
  | 94639740403712 | 6598656 | 1818624 | 307200 | none | 0 | 28 | 0 | False |
  | 140451564851200 | 53248 | 102400 | 53248 | none | 0 | 20 | 0 | False |
  | 140451565068288 | 20480 | 319488 | 20480 | none | 0 | 16 | 0 | False |
  | 140451565318144 | 8192 | 569344 | 8192 | none | 0 | 8 | 0 | False |
  | 140451565608960 | 4096 | 860160 | 4096 | none | 0 | 4 | 0 | False |
  | 5985418608640 | 1073741824 | 0 | 0 | hg | 1 | 1021952 | 1021952 | False |


The K list is descriptive evidence for the tie/diffuse outcome (design SS8: attribution UNDECIDABLE -> read the per-arm top class and the K list descriptively; the threshold is NOT lowered post-hoc).
<!-- GENERATED:P604-DIGEST:klist END -->

<!-- GENERATED:P604-DIGEST:decision_table BEGIN -->
### Pre-registered decision table (design SS8, applied AUTOMATICALLY; rules preregistered at implementation, before any P604 data)

| outcome | registered condition | verdict | computed condition detail |
|---|---|---|---|
| none-dominant | none >= 0.50 of non-THP Rss (median KiB/KiB) on >= 2 of 4 thp arms | TRIGGERED: none-dominant (none supports on 4/4 thp arms, >= MIN_ARMS = 2) | sefer_thp2: dominant class none (100.0% >= 50%); sefer_thp2_cache2g: dominant class none (100.0% >= 50%); sefer_thp2_cache2g_prefix: dominant class none (100.0% >= 50%); sefer_stack_b: dominant class none (100.0% >= 50%) | next step: candidate lever: cover no-flag extents with advice; price estimate per P316/P415 (P415:35: `large` RSS price sefer_thp2 +153.0 MiB VIOLATION) and card-162 memory rule; H8/H10 separation is a separate future step (K list, none-VMA size vs the {2, 4} MiB suffix set of §4.1, advice-telemetry slot) |
| hg-dominant | hg >= 0.50 of non-THP Rss (median KiB/KiB) on >= 2 of 4 thp arms | NOT TRIGGERED (hg supports on 0/4 thp arms, < MIN_ARMS = 2) | sefer_thp2: dominant class none (100.0% >= 50%); sefer_thp2_cache2g: dominant class none (100.0% >= 50%); sefer_thp2_cache2g_prefix: dominant class none (100.0% >= 50%); sefer_stack_b: dominant class none (100.0% >= 50%) | next step: host/defrag/khugepaged step; re-run the slot with host THP always (P603 design §9 row a2); THPeligible=0 share printed descriptively |
| nh-dominant | nh >= 0.50 of non-THP Rss (median KiB/KiB) on >= 2 of 4 thp arms | NOT TRIGGERED (nh supports on 0/4 thp arms, < MIN_ARMS = 2) | sefer_thp2: dominant class none (100.0% >= 50%); sefer_thp2_cache2g: dominant class none (100.0% >= 50%); sefer_thp2_cache2g_prefix: dominant class none (100.0% >= 50%); sefer_stack_b: dominant class none (100.0% >= 50%) | next step: residual-pin step (audit the sources of the MADV_NOHUGEPAGE pin) |
| tie-diffuse | no class >= DOMINANT_SHARE on >= MIN_ARMS thp arms (includes the 0.50/0.50 tie branch) | NOT TRIGGERED (class none reached MIN_ARMS; see the class rows above) | sefer_thp2: dominant class none (100.0% >= 50%); sefer_thp2_cache2g: dominant class none (100.0% >= 50%); sefer_thp2_cache2g_prefix: dominant class none (100.0% >= 50%); sefer_stack_b: dominant class none (100.0% >= 50%) | next step: attribution UNDECIDABLE at this resolution; read the per-arm top class and the K list descriptively; the threshold is NOT lowered post-hoc |

Host mode for this evaluation: `madvise` (D6). D5 oracle (SS7.2): PASS in every rep. Registered thresholds: DOMINANT_SHARE = 0.5, MIN_ARMS = 2 (majority rule; the exhaustive split gives an argmax floor of 1/3, so 0.5 is not trivially true).

Liveness confound applies to every row (cached/non-live mappings counted; whole-process smaps pass).
<!-- GENERATED:P604-DIGEST:decision_table END -->
