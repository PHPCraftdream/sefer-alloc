# P608 — production-default small-RSS remeasure results: measurement-only; runtime and defaults unchanged; `perf(runtime)` is not used

Task #511 (parent #502; card 164 in `docs/perf/OPEN_ITEMS.md`). Measurement-only report for the P608 slot run: **runtime code, defaults, APIs and shipped behavior are unchanged; no default change is authorized or recommended by this report** — `perf(runtime)` was not used. No allocator code was executed locally; the slot binary is NOT committed (its sha256 is `0f02f337aa92da468dcaa11afd6617c32ac5052150181ffd3edb615f968566da`, recorded in the artifact's `binary.sha256`, the archive, and `manifest.sha256.json`) and was never run from the artifact.

Every table and every number below is reproduced verbatim from the fail-closed digest `docs/perf/p608/p608_results_digest.py` (default mode, `python -B -I -X utf8`), which reads ONLY the committed archive `docs/perf/p608/results/p608-50292104770.tar.gz` (verified against `manifest.sha256.json`), extracts it into a temp dir, runs the FROZEN slot validate/reduce/imported from `docs/perf/p608/p608_slot_tools.py` (never copied), and requires the slot's own render to match the archived `p608_reduced_summary.txt` (the slot's reduce output on the runner) BYTE FOR BYTE before any number is printed. No table is hand-written. Companion CSV: `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS_summary.csv` (written by the same digest run). Archive layout and reproduction commands: `docs/perf/p608/results/README.md`.

## Scope

One CI job, one VM (run `50292104770`, `ubuntu-latest`), seven G1 scenarios (`grow64`, `grow1k`, `growmix`, `regrow`, `large`, `wild`, `phase`), 7 rounds x ABBA blocks (mi/sys) x 4 records = 392 records, seed 1, scale 1, arms `sefer` (the current production default), `mi` (mimalloc 0.1.52), `sys` (Rust System). All figures are within-run only; hosts are never pooled and no cross-run or cross-host figure is derived. This report records the preregistered §2.5 outcome, the oracle rows, and — SEPARATELY, clearly labelled — the owner's session-rule view, which is NOT the preregistered criterion of P608.

## Allocator layer under test

Direct `GlobalAlloc` calls through `examples/g1_wild_judge.rs` — NOT the installed `#[global_allocator]` chain (design §2.2; the same layer as every comparator run cited by the design). Every conclusion here applies to the direct-`GlobalAlloc` judge path only; behavior of a real application that installs Sefer as its `#[global_allocator]` is NOT measured here and NOT claimed.

## Identity

<!-- GENERATED:P608:identity BEGIN -->
### P608 slot run identity (GENERATED; one CI job, one VM; never merged)

- run id: 50292104770 (one job on ubuntu-latest; CI status success)
- slot commit: 10314d858c4ba5fe444bd532beba2bb6318b60dc; slot tree: 69a88ef83716d423515752a9f2930056bbc3ee92 (`git rev-parse 10314d858c4ba5fe444bd532beba2bb6318b60dc^{tree}`)
- source commit (origin/main): 1283d2a35412efa56b568f8d5a946b9cae755bb9; source tree: 2e57762f7203f155dc852b7e417c15bb8ee259b0 (`git rev-parse 1283d2a35412efa56b568f8d5a946b9cae755bb9^{tree}`)
- the TWO trees are DISTINCT and are recorded as distinct; the carrier differs from the source ONLY in docs/perf/p608 (slot yaml, slot tools, fixtures, plus accidental duplicated nested docs/perf/p608/p608/ copies) and the slot workflow .github/workflows/g1-leafpool-paired.yml -- no source code or Cargo.toml change
- carrier: p704-p608-slot-run1-20261218; archive tag: archive/p704-p608-slot-run1-20261218
- one VM, one host; all figures are within-run only
- cargo_lock_sha256: d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4
- features: `production`; production line: production = ["alloc-global", "alloc-xthread", "alloc-decommit", "fastbin", "alloc-segment-directory", "primordial-lazy-commit", "large-cache-adaptive", "small-pool-adaptive", "compact-segment-prefix"]
<!-- GENERATED:P608:identity END -->

The carrier `p704-p608-slot-run1-20261218` (archived tag `archive/p704-p608-slot-run1-20261218`, commit `10314d858c4ba5fe444bd532beba2bb6318b60dc`) differs from its source, the PR #598 merge `1283d2a35412efa56b568f8d5a946b9cae755bb9`, ONLY in `docs/perf/p608` (slot yaml, slot tools, fixtures — including accidental duplicated nested `docs/perf/p608/p608/` copies, a defect of the slot commit, reported but not edited) and the slot workflow `.github/workflows/g1-leafpool-paired.yml`; `git diff --stat 1283d2a35 10314d858` shows no source code and no `Cargo.toml` change. `git diff --stat 10314d858 origin/main -- Cargo.toml src crates` is EMPTY: the production composition and code did not change between the slot commit and the base of this worktree (`87a38f4d3`, which moved main forward with document-only PRs #599/#600). The slot tree `69a88ef83716d423515752a9f2930056bbc3ee92` equals `git rev-parse 10314d858^{tree}` and matches the artifact's `tree.txt`; the source tree `2e57762f7203f155dc852b7e417c15bb8ee259b0` is a DIFFERENT tree and is recorded as distinct.

## Oracle rows (design §3.3 and Appendix B)

<!-- GENERATED:P608:oracles BEGIN -->
### Oracle rows (GENERATED; design SS3.3 and Appendix B)

- identity features (must be exactly `production`): production
- Cargo.toml `production` bundle at the slot commit: production = ["alloc-global", "alloc-xthread", "alloc-decommit", "fastbin", "alloc-segment-directory", "primordial-lazy-commit", "large-cache-adaptive", "small-pool-adaptive", "compact-segment-prefix"]
- compact-on payload start (pre-#566 default carried 270336 B; any non-8192 value voids the run): 196/196 sefer records with payload start 8192 B (numerator = records carrying payload_start_bytes == 8192 AND effective_compact == true, denominator = all 196 sefer records)
- passport.txt tree_clean: true
- record grid: 392 = 7 scenarios x 7 rounds x 2 blocks x 4 records
- unique grid keys: 392 unique (scenario, round, block, position) keys in 392 records
- smaps_errors == 0: 392/392 records with smaps_errors == 0
- checksum invariance (judge `examples/g1_wild_judge.rs`: the checksum includes the touch pattern and is identical across arms; verified against the records before printing): grow64 56/56 records share one checksum across arms; grow1k 56/56 records share one checksum across arms; growmix 56/56 records share one checksum across arms; regrow 56/56 records share one checksum across arms; large 56/56 records share one checksum across arms; wild 56/56 records share one checksum across arms; phase 56/56 records share one checksum across arms
<!-- GENERATED:P608:oracles END -->

<!-- GENERATED:P608:host BEGIN -->
### Host facts (GENERATED; one runner VM)

- host: ip-10-0-137-152
- kernel: Linux ip-10-0-137-152 7.0.0-1021-aws #22-Ubuntu SMP PREEMPT Wed Dec  2 13:39:49 UTC 2026 x86_64 GNU/Linux
- cpu: Intel(R) Xeon(R) 6975P-C
- thp: always [madvise] never (active: madvise)
- libc: glibc 2.43
- rustc: rustc 1.100.1 (20ddd0171 2026-11-25)
- cargo: cargo 1.100.1 (3acc79c0c 2026-11-05)
- mimalloc: version = "0.1.52"
- cargo_lock_sha256: d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4
- binary_sha256: 0f02f337aa92da468dcaa11afd6617c32ac5052150181ffd3edb615f968566da
<!-- GENERATED:P608:host END -->

## Preregistered criteria vs outcome

The preregistered criterion (design §2.3, frozen before data): per scenario, "ratio = median(peak_rss[sefer]) / median(peak_rss[comparator]); delta = median(peak_rss[sefer]) − median(peak_rss[comparator]); breach iff ratio > 1.10 AND delta > 64 MiB", gated by the `mi` comparator ONLY (`sys` is context that never gates, §2.3.1). The preregistered §2.5 outcome letter is computed by the frozen tool's `outcome()`; no time verdict exists — the design §2.4 states "Time is secondary: wall-clock `ns_per_op` is recorded by the judge machinery but no time verdict, no CI bound, and no parity claim is made in this task; card 164 is a memory-rule card".

<!-- GENERATED:P608:outcome BEGIN -->
### Preregistered outcome SS2.5 (GENERATED; gated by `mi` ONLY; `sys` is context and never gates, design SS2.3.1)

| scenario | comparator | sefer median / comparator median (bytes) | ratio | delta (MiB) | dual-rule verdict (ratio > 1.10 AND delta > 64 MiB) |
|---|---|---|---:|---:|---|
| grow64 | mi | 1297971200 / 1218430976 | 1.0653 | +75.9 | no breach |
| grow64 | sys | 1297967104 / 1479211008 | 0.8775 | -172.8 | no breach |
| grow1k | mi | 1102635008 / 1092610048 | 1.0092 | +9.6 | no breach |
| grow1k | sys | 1102626816 / 1101723648 | 1.0008 | +0.9 | no breach |
| growmix | mi | 1286705152 / 1218922496 | 1.0556 | +64.6 | no breach |
| growmix | sys | 1286705152 / 1122695168 | 1.1461 | +156.4 | BREACH |
| regrow | mi | 653471744 / 617353216 | 1.0585 | +34.4 | no breach |
| regrow | sys | 653473792 / 568811520 | 1.1488 | +80.7 | BREACH |
| large | mi | 551563264 / 1287909376 | 0.4283 | -702.2 | no breach |
| large | sys | 551596032 / 21866496 | 25.2256 | +505.2 | BREACH |
| wild | mi | 121079808 / 441255936 | 0.2744 | -305.3 | no breach |
| wild | sys | 121083904 / 37548032 | 3.2248 | +79.7 | BREACH |
| phase | mi | 310728704 / 573386752 | 0.5419 | -250.5 | no breach |
| phase | sys | 310743040 / 196081664 | 1.5848 | +109.3 | BREACH |

outcome (SS2.5): A
no scenario breaches the dual rule vs mi; the "current default violates" premise is FALSE post-#566 (design SS2.5 A).
<!-- GENERATED:P608:outcome END -->

From the GENERATED `outcome` block (quoted verbatim): the outcome is `outcome (SS2.5): A` — "no scenario breaches the dual rule vs mi; the \"current default violates\" premise is FALSE post-#566 (design SS2.5 A)." Under the owner's session rule (mi AND System) breaches exist in: growmix, regrow, large, wild, phase — all against `sys` only, none against `mi` (GENERATED `session_rule` block).

## Session rule of the owner — NOT the preregistered criterion of P608

The table below applies the owner's rule as relayed by the parent task: memory breach iff median peak-RSS ratio > 1.10 AND median delta > 64 MiB against BOTH `mi` AND Rust System, plus the time half (upper bound of the 95% interval sefer/mi ≤ 1.10) for the `mi` comparator. **This rule is NOT preregistered by the P608 design** — the design (§2.3.1) keeps `sys` as context that never gates. The owner's 2026-12-12 session rule is quoted at `docs/perf/OPEN_ITEMS.md:124` (card 164 title: "the owner's 2026-12-12 decision extends the dual memory rule to sefer-vs-mimalloc comparisons"; the AND-System extension is the parent task's relay of the session rule — the card text names mimalloc; the mi-AND-System combination is reported here because the parent task relays it, and the decision "System — gate or context?" belongs to the owner). Time note: the interval is the slot's Student-t df=6 on per-round block-mean log ratios, NOT a pairwise 95% interval of the owner's wording; the estimators differ and this is stated plainly rather than reconciled.

<!-- GENERATED:P608:session_rule BEGIN -->
### Session rule of the owner -- NOT the preregistered criterion of P608 (GENERATED; the owner's rule as relayed by the parent task: memory breach iff median peak-RSS ratio > 1.10 AND median delta > 64 MiB against BOTH mi AND Rust System; time: upper bound of the slot's 95% interval sefer/mi <= 1.10. NOT preregistered by the P608 design -- the design (SS2.3.1) keeps `sys` as context that never gates. Time note: the interval is the slot's Student-t df=6 on per-round block-mean log ratios, NOT a pairwise 95% interval of the owner's wording; time is informational in the design (SS2.4).)

| scenario | comparator | sefer median (bytes) | comparator median (bytes) | ratio | delta (MiB) | ratio > 1.10 | delta > 64 MiB | memory verdict | time upper | time upper <= 1.10 |
|---|---|---:|---:|---:|---:|---|---|---|---:|---|
| grow64 | mi | 1297971200 | 1218430976 | 1.0653 | +75.9 | no | yes | no breach | 1.0013 | yes |
| grow64 | sys | 1297967104 | 1479211008 | 0.8775 | -172.8 | no | no | no breach |  |  |
| grow1k | mi | 1102635008 | 1092610048 | 1.0092 | +9.6 | no | no | no breach | 0.9643 | yes |
| grow1k | sys | 1102626816 | 1101723648 | 1.0008 | +0.9 | no | no | no breach |  |  |
| growmix | mi | 1286705152 | 1218922496 | 1.0556 | +64.6 | no | yes | no breach | 1.1033 | no |
| growmix | sys | 1286705152 | 1122695168 | 1.1461 | +156.4 | yes | yes | BREACH |  |  |
| regrow | mi | 653471744 | 617353216 | 1.0585 | +34.4 | no | no | no breach | 1.0422 | yes |
| regrow | sys | 653473792 | 568811520 | 1.1488 | +80.7 | yes | yes | BREACH |  |  |
| large | mi | 551563264 | 1287909376 | 0.4283 | -702.2 | no | no | no breach | 0.5550 | yes |
| large | sys | 551596032 | 21866496 | 25.2256 | +505.2 | yes | yes | BREACH |  |  |
| wild | mi | 121079808 | 441255936 | 0.2744 | -305.3 | no | no | no breach | 1.0843 | yes |
| wild | sys | 121083904 | 37548032 | 3.2248 | +79.7 | yes | yes | BREACH |  |  |
| phase | mi | 310728704 | 573386752 | 0.5419 | -250.5 | no | no | no breach | 1.0424 | yes |
| phase | sys | 310743040 | 196081664 | 1.5848 | +109.3 | yes | yes | BREACH |  |  |
<!-- GENERATED:P608:session_rule END -->

This report makes NO recommendation about defaults and NO decision about whether `System` gates the outcome — that decision is the owner's (see "Decision for the owner" under Next steps). The table lists, per scenario and comparator, whether each of the two conditions holds; the memory verdict column is the mechanical AND of the two flags.

## Descriptive observations (separate from conclusions)

- Against `mi`, the delta > 64 MiB condition holds in `grow64` (+75.9 MiB) and `growmix` (+64.6 MiB), but the ratio condition (> 1.10) holds in NO scenario (GENERATED `session_rule` and `outcome` blocks).
- `large`, `wild` and `phase` sit BELOW `mi` by peak RSS (ratios 0.4283 / 0.2744 / 0.5419, GENERATED `outcome` block).
- Against `sys`, sefer's peak RSS is HIGHER in `grow1k` (1.0008, +0.9 MiB), `growmix` (1.1461, +156.4 MiB), `regrow` (1.1488, +80.7 MiB), `large` (25.2256, +505.2 MiB), `wild` (3.2248, +79.7 MiB) and `phase` (1.5848, +109.3 MiB); it is LOWER in `grow64` (0.8775, −172.8 MiB) (GENERATED `outcome` block).
- <!-- GENERATED:P608:rss_medians BEGIN -->
### Median peak RSS per arm (GENERATED; medians over ALL records of the arm in the scenario: sefer 28, mi 14, sys 14; bytes exact, MiB display only)

| scenario | arm | median peak RSS (bytes) | median peak RSS (MiB) |
|---|---|---:|---:|
| grow64 | sefer | 1297967104 | 1237.8 |
| grow64 | mi | 1218430976 | 1162.0 |
| grow64 | sys | 1479211008 | 1410.7 |
| grow1k | sefer | 1102632960 | 1051.6 |
| grow1k | mi | 1092610048 | 1042.0 |
| grow1k | sys | 1101723648 | 1050.7 |
| growmix | sefer | 1286705152 | 1227.1 |
| growmix | mi | 1218922496 | 1162.5 |
| growmix | sys | 1122695168 | 1070.7 |
| regrow | sefer | 653473792 | 623.2 |
| regrow | mi | 617353216 | 588.8 |
| regrow | sys | 568811520 | 542.5 |
| large | sefer | 551575552 | 526.0 |
| large | mi | 1287909376 | 1228.2 |
| large | sys | 21866496 | 20.9 |
| wild | sefer | 121081856 | 115.5 |
| wild | mi | 441255936 | 420.8 |
| wild | sys | 37548032 | 35.8 |
| phase | sefer | 310734848 | 296.3 |
| phase | mi | 573386752 | 546.8 |
| phase | sys | 196081664 | 187.0 |
<!-- GENERATED:P608:rss_medians END -->
- <!-- GENERATED:P608:estimator_sensitivity BEGIN -->
### Estimator sensitivity -- sefer median: slot tool (comparator's own 14 records) vs design SS2.3.1 wording (ALL records of the arm, 28) (GENERATED; BOTH estimators use the frozen `p608_slot_tools.memory` exact-rational comparison with RATIO_MAX 1.10 and DELTA_MAX 64 MiB; the frozen tool and the design were NOT edited; the slot tool's per-block sefer median is why the `outcome`/`session_rule` sefer medians differ slightly between the mi and sys rows and from the `rss_medians` 28-record medians)

| scenario | comparator | sefer median (slot, 14) | sefer median (all, 28) | ratio (slot / all) | delta MiB (slot / all) | ratio > 1.10 (slot / all) | delta > 64 MiB (slot / all) | verdict (slot / all) | verdict identical |
|---|---|---:|---:|---:|---:|---|---|---|---|
| grow64 | mi | 1297971200 | 1297967104 | 1.0653 / 1.0653 | +75.9 / +75.9 | no / no | yes / yes | no breach / no breach | yes |
| grow64 | sys | 1297967104 | 1297967104 | 0.8775 / 0.8775 | -172.8 / -172.8 | no / no | no / no | no breach / no breach | yes |
| grow1k | mi | 1102635008 | 1102632960 | 1.0092 / 1.0092 | +9.6 / +9.6 | no / no | no / no | no breach / no breach | yes |
| grow1k | sys | 1102626816 | 1102632960 | 1.0008 / 1.0008 | +0.9 / +0.9 | no / no | no / no | no breach / no breach | yes |
| growmix | mi | 1286705152 | 1286705152 | 1.0556 / 1.0556 | +64.6 / +64.6 | no / no | yes / yes | no breach / no breach | yes |
| growmix | sys | 1286705152 | 1286705152 | 1.1461 / 1.1461 | +156.4 / +156.4 | yes / yes | yes / yes | BREACH / BREACH | yes |
| regrow | mi | 653471744 | 653473792 | 1.0585 / 1.0585 | +34.4 / +34.4 | no / no | no / no | no breach / no breach | yes |
| regrow | sys | 653473792 | 653473792 | 1.1488 / 1.1488 | +80.7 / +80.7 | yes / yes | yes / yes | BREACH / BREACH | yes |
| large | mi | 551563264 | 551575552 | 0.4283 / 0.4283 | -702.2 / -702.2 | no / no | no / no | no breach / no breach | yes |
| large | sys | 551596032 | 551575552 | 25.2256 / 25.2247 | +505.2 / +505.2 | yes / yes | yes / yes | BREACH / BREACH | yes |
| wild | mi | 121079808 | 121081856 | 0.2744 / 0.2744 | -305.3 / -305.3 | no / no | no / no | no breach / no breach | yes |
| wild | sys | 121083904 | 121081856 | 3.2248 / 3.2247 | +79.7 / +79.7 | yes / yes | yes / yes | BREACH / BREACH | yes |
| phase | mi | 310728704 | 310734848 | 0.5419 / 0.5419 | -250.5 / -250.5 | no / no | no / no | no breach / no breach | yes |
| phase | sys | 310743040 | 310734848 | 1.5848 / 1.5847 | +109.3 / +109.3 | yes / yes | yes / yes | BREACH / BREACH | yes |

verdicts identical under both estimators in 14/14 cells (numerator = cells of the 7 scenarios x 2 comparators where the dual-rule verdict agrees between the two estimators, denominator = all 14 cells)
<!-- GENERATED:P608:estimator_sensitivity END -->
- <!-- GENERATED:P608:time_info BEGIN -->
### Time, INFORMATIONAL ONLY (GENERATED; slot estimator: GM of per-round block-mean ns_per_op ratios, 95% Student-t interval, df = 6; design SS2.4: no time verdict is made; `sys` rows are context)

| scenario | comparator | time GM [95% CI] (info) |
|---|---|---:|
| grow64 | mi | 0.9845 [0.9680, 1.0013] |
| grow64 | sys | 0.4607 [0.4581, 0.4633] |
| grow1k | mi | 0.9594 [0.9546, 0.9643] |
| grow1k | sys | 0.4260 [0.4246, 0.4274] |
| growmix | mi | 1.0925 [1.0818, 1.1033] |
| growmix | sys | 0.4462 [0.4428, 0.4496] |
| regrow | mi | 1.0272 [1.0125, 1.0422] |
| regrow | sys | 0.4275 [0.4186, 0.4366] |
| large | mi | 0.5506 [0.5462, 0.5550] |
| large | sys | 10.0171 [9.8671, 10.1693] |
| wild | mi | 1.0449 [1.0069, 1.0843] |
| wild | sys | 0.7508 [0.7477, 0.7539] |
| phase | mi | 1.0377 [1.0330, 1.0424] |
| phase | sys | 0.4976 [0.4579, 0.5409] |
<!-- GENERATED:P608:time_info END -->
- <!-- GENERATED:P608:end_rss_descriptive BEGIN -->
### Median `end_rss` per arm -- DESCRIPTIVE ONLY (GENERATED; medians over the same records as the peak table; end-of-run resident set, NOT the peak; no rule, no threshold, no conclusion is attached to this table)

| scenario | arm | median end_rss (bytes) | median end_rss (MiB) |
|---|---|---:|---:|
| grow64 | sefer | 217876480 | 207.8 |
| grow64 | mi | 1084297216 | 1034.1 |
| grow64 | sys | 1345091584 | 1282.8 |
| grow1k | sefer | 148375552 | 141.5 |
| grow1k | mi | 1084301312 | 1034.1 |
| grow1k | sys | 1093439488 | 1042.8 |
| growmix | sefer | 1263364096 | 1204.8 |
| growmix | mi | 1195667456 | 1140.3 |
| growmix | sys | 1099415552 | 1048.5 |
| regrow | sefer | 203368448 | 193.9 |
| regrow | mi | 602112000 | 574.2 |
| regrow | sys | 551839744 | 526.3 |
| large | sefer | 155604992 | 148.4 |
| large | mi | 1287909376 | 1228.2 |
| large | sys | 18802688 | 17.9 |
| wild | sefer | 99184640 | 94.6 |
| wild | mi | 440537088 | 420.1 |
| wild | sys | 36012032 | 34.3 |
| phase | sefer | 307275776 | 293.0 |
| phase | mi | 572686336 | 546.2 |
| phase | sys | 191465472 | 182.6 |
<!-- GENERATED:P608:end_rss_descriptive END -->

## Confounds and limits

- ONE VM, ONE host (`ip-10-0-137-152`, Intel Xeon 6975P-C, THP `madvise`), one job, seed 1, scale 1, 7 rounds (df = 6 for the time intervals). Every figure is within-run only.
- Peak RSS is a PEAK, not the end-of-run value; the `end_rss` table is descriptive only.
- `sys` (Rust System) returns memory to the OS immediately; a higher sefer-vs-`sys` peak reflects MEMORY-RETENTION POLICY, not a proven defect — this is a HYPOTHESIS marker, not a conclusion, and no cause is established here.
- The host is different from the P595/P593/P504 hosts; comparison with those runs is NOT derived. Any previously published figure quoted elsewhere is quoted verbatim with its file:line and the marker "quoted, different run/host, not pooled, not derived".
- The time interval is the slot's estimator (GM of per-round block-mean log ratios, Student-t df=6), not the pairwise 95% interval of the owner's wording; time is informational in the design (§2.4) and carries NO verdict here.
- ESTIMATOR DIVERGENCE, shown not resolved: the FROZEN slot tool's `memory` takes the sefer median over the comparator's own 14 records (per ABBA block), while the design §2.3.1 words it over ALL records of the arm in the scenario (28 sefer records); BOTH estimators were applied in the GENERATED `estimator_sensitivity` block (both through the frozen tool's exact-rational comparison — the frozen tool and the design were NOT edited). Verdicts agree in every cell: "verdicts identical under both estimators in 14/14 cells (numerator = cells of the 7 scenarios x 2 comparators where the dual-rule verdict agrees between the two estimators, denominator = all 14 cells)" (quoted verbatim from the GENERATED `estimator_sensitivity` block). The ratios differ at most in the fourth decimal (e.g. `large` vs `sys` 25.2256 slot vs 25.2247 all-records); this estimator wording gap is also why the sefer median printed in `outcome`/`session_rule` differs slightly between the `mi` and `sys` rows (per-block 14-record medians) and from the `rss_medians` table (28-record medians).
- Prior figures this run moves (quoted, different run/host, not pooled, not derived): P419 `grow64` ×1.1221 +141.8692 MiB vs mi (`docs/perf/OPEN_ITEMS.md:129`); P595 C/mi `grow64` 1.0653 / +75.9, `growmix` 1.0555 / +64.5, `regrow` 1.0583 / +34.3 (`docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_DESIGN.md:128-131`, quoting `docs/perf/P595_PRODUCTION_COMPACT_AB_RESULTS.md:155-163`).

## What is NOT established

- The CAUSE of any RSS excess is not investigated and is out of P608's scope (design §2.4 and §5); the cause task is #502, separately preregistered, and only becomes live if a breach is observed against the owner's chosen comparator.
- Behavior on other hosts, on THP=`always`, or under the installed `#[global_allocator]` chain.
- Real-application behavior.
- Any time verdict (design §2.4).
- Whether `System` is a gate or context for the owner's rule.

## Next steps (hypotheses only — no default recommendation)

- **Decision for the owner:** is `System` a GATE or CONTEXT for the memory rule? The preregistered design says context (§2.3.1); the session rule as relayed applies mi AND System. Until the owner decides, card 164 stays OPEN.
- HYPOTHESIS (not measured): if the owner gates on `sys`, the grow-like scenarios' sefer-vs-`sys` peaks would need a cause investigation (segment/sidecar residency per the card) scoped by design §3.4 — separately preregistered, no code change.
- HYPOTHESIS (not measured): a second-host replicate before any statement stronger than "on the measured VM" (design §5 revisit trigger).

## Do not repeat / revisit trigger (design §5)

- Do NOT re-run the same slot on the same configuration: this run answers the card's remeasure question on one VM.
- Do NOT pool hosts or derive cross-host figures; do NOT present pre-#566 D numbers as current-default numbers; do NOT treat any time ratio as a verdict; do NOT diagnose causes inside this task.
- **Revisit trigger:** a change to the `production` bundle (`Cargo.toml:561`) after the slot commit invalidates the measurement as "current default" — remeasure before any closure claim; a second-host replicate is required before any statement stronger than "on the measured VM"; a change of the owner's criterion (System gate vs context) re-opens the interpretation, not the measurement.
