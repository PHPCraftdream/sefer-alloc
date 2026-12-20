# P610 — memory-return knobs vs System results: measurement-only; runtime and defaults unchanged; `perf(runtime)` is not used

Task #521 (parent #502; card 167 in `docs/perf/OPEN_ITEMS.md`). Measurement-only report for the P610 lean-arm slot run: **runtime code, defaults, APIs and shipped behavior are unchanged; NO outcome authorizes or recommends a default change** (design §4.4) — `perf(runtime)` was not used. No allocator code was executed locally; the slot judge binary is NOT committed (its sha256 is `143fc1c91989ddbd1e090686f9f4a1db259cf90db9e8fa7c0fea577edf70cdb3`, recorded in the artifact's `binary.sha256`, the archive, and `manifest.sha256.json`) and was never run from the artifact.

Every table and every number below is reproduced verbatim from the fail-closed digest `docs/perf/p610/p610_results_digest.py` (default mode, `python -B -I -X utf8`), which reads ONLY the committed archive `docs/perf/p610/results/p610-50579209460.tar.gz` (verified against `manifest.sha256.json`; 208580 bytes, under the 2 MiB raw-log tier bound), extracts it into a temp dir, runs the FROZEN slot validate/reduce IMPORTED from `docs/perf/p610/p610_slot_tools.py` (never copied), and requires the slot's own render to match the archived `p610_reduced_summary.txt` (the slot's `reduce` output on the runner) BYTE FOR BYTE before any number is printed. No table is hand-written. Companion CSV: `docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS_summary.csv` (written by the same digest run). Archive layout and reproduction commands: `docs/perf/p610/results/README.md`.

## Scope

One CI job, one VM (run `50579209460`, `ubuntu-latest`, conclusion success), six G1 scenarios (`growmix`, `regrow`, `large`, `wild`, `phase` — the five `sys`-breaching scenarios of P608 — plus the control `grow1k`; the optional `grow64` control was excluded at slot freeze, design §3.6), 7 rounds x ABBA blocks x 2 comparators (mi/sys) x 3 arm blocks x 4 records = 1008 records, seed 1, scale 1. Arms: `sefer` (the current production default), `sefer_lean_pool` (adaptive small-pool ceiling pinned to 4 segments / 16 MiB), `sefer_lean_large` (large-cache budget 64 MiB = headroom 64 MiB, the P381 recipe), `mi` (mimalloc 0.1.52, the owner-chosen memory gate), `sys` (Rust System, the design §4.4 memory-rule comparator). All figures are within-run only; hosts are never pooled and no cross-run or cross-host figure is derived.

## Allocator layer under test

Direct `GlobalAlloc` calls through `examples/g1_wild_judge.rs` — NOT the installed `#[global_allocator]` chain (design §0: "Direct `GlobalAlloc` calls through `examples/g1_wild_judge.rs` — NOT the installed `#[global_allocator]` chain"). Every conclusion and every arm here applies to that judge layer only; behavior of a real application that installs Sefer as its `#[global_allocator]` is NOT measured here and NOT claimed.

## Identity

<!-- GENERATED:P610:identity BEGIN -->
### P610 slot run identity (GENERATED; one CI job, one VM; never merged)

- run id: 50579209460 (one job on ubuntu-latest; CI conclusion success; workflow_dispatch)
- slot commit: 0f2302af607c50f09f67f7cc2f3665c9931b9b98; slot tree: 2092f1c9be46d9d43c849c86aba971a71960d2a4 (`git rev-parse 0f2302af607c50f09f67f7cc2f3665c9931b9b98^{tree}`)
- source commit (origin/main, PR #620 merge): f702d73c0af980e3c6621b612577679803c178b3; source tree: d53265a9b03919e721ad7fa49c667f306c143941 (`git rev-parse f702d73c0af980e3c6621b612577679803c178b3^{tree}`)
- the TWO trees are DISTINCT and are recorded as distinct; the carrier differs from the source ONLY in .github/workflows/g1-leafpool-paired.yml (`git diff --stat 0f2302af607c50f09f67f7cc2f3665c9931b9b98 f702d73c0af980e3c6621b612577679803c178b3`: 1 file changed) -- no source code or Cargo.toml change
- carrier: p731-p610-slot-run2-20261220 (one-shot branch, deleted after archiving); archive tag: archive/p731-p610-slot-run2-20261220
- first dispatch: run 50568494291 (tag archive/p729-p610-slot-run1-20261220) was VOID before any measurement -- a collection-step defect rejected the judge's RESULT preamble; its data is NOT used and NOT mixed into this run
- one VM, one host, one job; all figures are within-run only
- cargo_lock_sha256: d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4
- features: `production internals bench-internals`; production line: production = ["alloc-global", "alloc-xthread", "alloc-decommit", "fastbin", "alloc-segment-directory", "primordial-lazy-commit", "large-cache-adaptive", "small-pool-adaptive", "compact-segment-prefix"]
<!-- GENERATED:P610:identity END -->

The carrier `p731-p610-slot-run2-20261220` (archived tag `archive/p731-p610-slot-run2-20261220`, slot commit `0f2302af607c50f09f67f7cc2f3665c9931b9b98`, branch deleted after archiving) differs from its source, the PR #620 merge `f702d73c0af980e3c6621b612577679803c178b3` (= origin/main at this worktree's base), ONLY in `.github/workflows/g1-leafpool-paired.yml` — read-only `git diff --stat 0f2302af607c50f09f67f7cc2f3665c9931b9b98 f702d73c0af980e3c6621b612577679803c178b3` shows exactly 1 file changed and no source code and no `Cargo.toml` change. The slot tree `2092f1c9be46d9d43c849c86aba971a71960d2a4` equals `git rev-parse 0f2302af607c50f09f67f7cc2f3665c9931b9b98^{tree}` and matches the artifact's `tree.txt`; the source tree `d53265a9b03919e721ad7fa49c667f306c143941` is a DIFFERENT tree and is recorded as distinct. The FIRST dispatch of this slot (run `50568494291`, tag `archive/p729-p610-slot-run1-20261220`) was VOID before any measurement — a collection-step defect rejected the judge's RESULT preamble; its data is not used and not mixed into this run (fixed by PR #620). CAVEAT: this is ONE host (`runnervmee2he`), ONE job — every figure is "on the measured VM" and nothing stronger is claimed.

## Oracle rows (design §4.3)

<!-- GENERATED:P610:oracles BEGIN -->
### Oracle rows (GENERATED; design SS4.3)

- identity features (must be exactly `production internals bench-internals`; the preregistered build deviation of the slot: internals + bench-internals gate the SS4.3 oracle readbacks only, `production` runtime composition unchanged): production internals bench-internals
- Cargo.toml `production` bundle at the slot commit: production = ["alloc-global", "alloc-xthread", "alloc-decommit", "fastbin", "alloc-segment-directory", "primordial-lazy-commit", "large-cache-adaptive", "small-pool-adaptive", "compact-segment-prefix"]
- compact-on payload start (pre-#566 default carried 270336 B; any non-8192 value voids the run): 504/504 sefer-family records with payload start 8192 B (numerator = records carrying payload_start_bytes == 8192 AND effective_compact == true, denominator = all 504 sefer-family records of arms sefer/sefer_lean_pool/sefer_lean_large)
- lean R26-4 config oracle: 336/336 lean records carry p610_stack with requested/resolved and config_conflicts_delta == 0 (R26-4; numerator = lean records with the oracle object complete and conflicts zero, denominator = all 336 lean records)
- lean R30-8 mechanism oracle: 56/56 sefer_lean_large records in large+wild have p381_large_cache_hits_delta > 0 (R30-8; numerator = records with a positive large-cache hit delta, denominator = all 56 sefer_lean_large records in the two scenarios)
- passport.txt tree_clean: true
- record grid: 1008 = 6 scenarios x 7 rounds x 2 comparators x 3 arm blocks x 4 records
- unique grid keys: 1008 unique (scenario, round, block, position) keys in 1008 records
- smaps_errors == 0: 1008/1008 records with smaps_errors == 0
- checksum invariance (judge `examples/g1_wild_judge.rs`: the checksum includes the touch pattern and is identical across arms; verified against the records before printing): growmix 168/168 records share one checksum across arms; regrow 168/168 records share one checksum across arms; large 168/168 records share one checksum across arms; wild 168/168 records share one checksum across arms; phase 168/168 records share one checksum across arms; grow1k 168/168 records share one checksum across arms
<!-- GENERATED:P610:oracles END -->


<!-- GENERATED:P610:host BEGIN -->
### Host facts (GENERATED; one runner VM)

- host: runnervmee2he
- kernel: Linux runnervmee2he 7.0.0-1024-azure #25-Ubuntu SMP PREEMPT Wed Dec  2 14:21:04 UTC 2026 x86_64 GNU/Linux
- cpu: AMD EPYC 7763 64-Core Processor
- thp: always [madvise] never (active: madvise)
- libc: glibc 2.43
- rustc: rustc 1.100.1 (20ddd0171 2026-11-25)
- cargo: cargo 1.100.1 (3acc79c0c 2026-11-05)
- mimalloc: version = "0.1.52"
- cargo_lock_sha256: d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4
- binary_sha256: 143fc1c91989ddbd1e090686f9f4a1db259cf90db9e8fa7c0fea577edf70cdb3
<!-- GENERATED:P610:host END -->

## Preregistered criteria vs outcome

The preregistered criterion (design §4.4, frozen before data): a lean arm CLOSES `sys` in scenario S iff the dual rule (median peak-RSS ratio > 1.10 AND median delta > 64 MiB) does NOT breach vs `sys`; additionally no `mi` breach in any measured scenario, and the time guard (lean-vs-mi GM upper <= 1.10, compared ONLY within the same job) in each of the five breaching scenarios. Outcome letters: A (closes sys in all five, no mi breach, time guard holds), B (closes in some — per-scenario flag recommendation), C (closes in none — the design §3.7.1/3.7.2 flag proposals become the follow-up implementation task). Time note: the interval is the slot estimator's (GM of per-round block-mean log ratios, Student-t df=6), NOT the owner's pairwise wording — the design §5 states this discrepancy and does not reconcile it; time columns are INFORMATIONAL and feed the §4.4 time-guard component of the letter only.

<!-- GENERATED:P610:outcome BEGIN -->
### Dual memory rule (GENERATED; design SS4.4: breach iff median peak-RSS ratio > 1.10 AND median delta > 64 MiB, applied to BOTH sys and mi; medians are per-ABBA-block, 14 records of the arm vs 14 records of the comparator in the same blocks, the frozen tool's pairing; `mi` is the owner-chosen gate, `sys` is the design SS4.4 memory-rule comparator)

| scenario | arm vs comparator | arm median / comparator median (bytes) | ratio | delta (MiB) | verdict |
|---|---|---:|---:|---:|---|
| growmix | sefer vs mi | 1286643712 / 1219033088 | 1.0555 | +64.5 | no breach |
| growmix | sefer vs sys | 1286672384 / 1122719744 | 1.1460 | +156.4 | BREACH |
| growmix | sefer_lean_pool vs mi | 1286670336 / 1219014656 | 1.0555 | +64.5 | no breach |
| growmix | sefer_lean_pool vs sys | 1286653952 / 1122715648 | 1.1460 | +156.3 | BREACH |
| growmix | sefer_lean_large vs mi | 1286653952 / 1218988032 | 1.0555 | +64.5 | no breach |
| growmix | sefer_lean_large vs sys | 1286643712 / 1122664448 | 1.1461 | +156.4 | BREACH |
| regrow | sefer vs mi | 653471744 / 617408512 | 1.0584 | +34.4 | no breach |
| regrow | sefer vs sys | 653467648 / 568811520 | 1.1488 | +80.7 | BREACH |
| regrow | sefer_lean_pool vs mi | 653467648 / 617426944 | 1.0584 | +34.4 | no breach |
| regrow | sefer_lean_pool vs sys | 653426688 / 568780800 | 1.1488 | +80.7 | BREACH |
| regrow | sefer_lean_large vs mi | 653420544 / 617445376 | 1.0583 | +34.3 | no breach |
| regrow | sefer_lean_large vs sys | 653420544 / 568813568 | 1.1487 | +80.7 | BREACH |
| large | sefer vs mi | 551536640 / 1288042496 | 0.4282 | -702.4 | no breach |
| large | sefer vs sys | 551553024 / 21798912 | 25.3019 | +505.2 | BREACH |
| large | sefer_lean_pool vs mi | 551534592 / 1288040448 | 0.4282 | -702.4 | no breach |
| large | sefer_lean_pool vs sys | 551565312 / 21811200 | 25.2882 | +505.2 | BREACH |
| large | sefer_lean_large vs mi | 288743424 / 1288024064 | 0.2242 | -953.0 | no breach |
| large | sefer_lean_large vs sys | 288772096 / 21796864 | 13.2483 | +254.6 | BREACH |
| wild | sefer vs mi | 121059328 / 441362432 | 0.2743 | -305.5 | no breach |
| wild | sefer vs sys | 121018368 / 37584896 | 3.2199 | +79.6 | BREACH |
| wild | sefer_lean_pool vs mi | 121016320 / 441331712 | 0.2742 | -305.5 | no breach |
| wild | sefer_lean_pool vs sys | 121022464 / 37558272 | 3.2223 | +79.6 | BREACH |
| wild | sefer_lean_large vs mi | 112844800 / 441364480 | 0.2557 | -313.3 | no breach |
| wild | sefer_lean_large vs sys | 112857088 / 37552128 | 3.0053 | +71.8 | BREACH |
| phase | sefer vs mi | 310702080 / 573456384 | 0.5418 | -250.6 | no breach |
| phase | sefer vs sys | 310679552 / 196048896 | 1.5847 | +109.3 | BREACH |
| phase | sefer_lean_pool vs mi | 308393984 / 573466624 | 0.5378 | -252.8 | no breach |
| phase | sefer_lean_pool vs sys | 308432896 / 196009984 | 1.5736 | +107.2 | BREACH |
| phase | sefer_lean_large vs mi | 307787776 / 573491200 | 0.5367 | -253.4 | no breach |
| phase | sefer_lean_large vs sys | 307793920 / 195993600 | 1.5704 | +106.6 | BREACH |
| grow1k | sefer vs mi | 1102774272 / 1092716544 | 1.0092 | +9.6 | no breach |
| grow1k | sefer vs sys | 1102766080 / 1101830144 | 1.0008 | +0.9 | no breach |
| grow1k | sefer_lean_pool vs mi | 1102747648 / 1092751360 | 1.0091 | +9.5 | no breach |
| grow1k | sefer_lean_pool vs sys | 1102718976 / 1101877248 | 1.0008 | +0.8 | no breach |
| grow1k | sefer_lean_large vs mi | 1102743552 / 1092714496 | 1.0092 | +9.6 | no breach |
| grow1k | sefer_lean_large vs sys | 1102731264 / 1101875200 | 1.0008 | +0.8 | no breach |

outcome (SS4.4) per lean arm:
- sefer_lean_pool: C — closes sys in none; time-guard upper > 1.10 in growmix, wild, phase
- sefer_lean_large: C — closes sys in none; time-guard upper > 1.10 in growmix, large, wild, phase

per-scenario coverage (closes sys = no dual-rule breach vs sys):
- sefer_lean_pool: closes sys in none of the five breaching scenarios; sys breach in growmix, regrow, large, wild, phase; mi breach in none
- sefer_lean_large: closes sys in none of the five breaching scenarios; sys breach in growmix, regrow, large, wild, phase; mi breach in none
<!-- GENERATED:P610:outcome END -->

From the GENERATED `outcome` block (quoted verbatim): `- sefer_lean_pool: C — closes sys in none; time-guard upper > 1.10 in growmix, wild, phase` and `- sefer_lean_large: C — closes sys in none; time-guard upper > 1.10 in growmix, large, wild, phase`. Coverage by scenario: BOTH lean arms breach vs `sys` in all five breaching scenarios (`growmix` 1.1460/1.1461, `regrow` 1.1488/1.1487, `large` 25.2882/13.2483, `wild` 3.2223/3.0053, `phase` 1.5736/1.5704, lean_pool/lean_large ratios) and neither creates a `mi` breach in any measured scenario. The outcome is C for BOTH lean arms: per design §6, "if outcome C repeats across both lean arms for a scenario, the follow-up is the §3.7.1 flag's own design task — not another sweep of the same knobs". The time guard is reported as the frozen tool computed it; no time verdict is made.

<!-- GENERATED:P610:time_info BEGIN -->
### Time, INFORMATIONAL ONLY (GENERATED; slot estimator: GM of per-round block-mean ns_per_op ratios, 95%% Student-t interval, df = 6; the design itself states this estimator is the slot's, NOT the owner's pairwise wording, and does not reconcile it; no time verdict; `sys` rows are context)

| scenario | arm vs comparator | time GM [95% CI] (info) |
|---|---|---:|
| growmix | sefer vs mi | 1.1955 [1.1767, 1.2147] |
| growmix | sefer vs sys | 0.3139 [0.3085, 0.3193] |
| growmix | sefer_lean_pool vs mi | 1.1978 [1.1815, 1.2144] |
| growmix | sefer_lean_pool vs sys | 0.3147 [0.3123, 0.3172] |
| growmix | sefer_lean_large vs mi | 1.1850 [1.1774, 1.1927] |
| growmix | sefer_lean_large vs sys | 0.3135 [0.3112, 0.3158] |
| regrow | sefer vs mi | 1.0677 [1.0455, 1.0903] |
| regrow | sefer vs sys | 0.3308 [0.3269, 0.3347] |
| regrow | sefer_lean_pool vs mi | 1.0726 [1.0486, 1.0971] |
| regrow | sefer_lean_pool vs sys | 0.3323 [0.3271, 0.3376] |
| regrow | sefer_lean_large vs mi | 1.0524 [1.0403, 1.0646] |
| regrow | sefer_lean_large vs sys | 0.3285 [0.3253, 0.3317] |
| large | sefer vs mi | 0.6744 [0.6685, 0.6803] |
| large | sefer vs sys | 3.9285 [3.8682, 3.9897] |
| large | sefer_lean_pool vs mi | 0.6812 [0.6718, 0.6907] |
| large | sefer_lean_pool vs sys | 3.8885 [3.8565, 3.9209] |
| large | sefer_lean_large vs mi | 2.0222 [1.9943, 2.0504] |
| large | sefer_lean_large vs sys | 11.6357 [11.3669, 11.9108] |
| wild | sefer vs mi | 1.1991 [1.1605, 1.2390] |
| wild | sefer vs sys | 0.8047 [0.7980, 0.8115] |
| wild | sefer_lean_pool vs mi | 1.2352 [1.2205, 1.2500] |
| wild | sefer_lean_pool vs sys | 0.8076 [0.7957, 0.8197] |
| wild | sefer_lean_large vs mi | 1.2538 [1.2234, 1.2849] |
| wild | sefer_lean_large vs sys | 0.8293 [0.8212, 0.8376] |
| phase | sefer vs mi | 1.1255 [1.1007, 1.1507] |
| phase | sefer vs sys | 0.5309 [0.5276, 0.5342] |
| phase | sefer_lean_pool vs mi | 1.1265 [1.0937, 1.1603] |
| phase | sefer_lean_pool vs sys | 0.5366 [0.5318, 0.5414] |
| phase | sefer_lean_large vs mi | 1.1572 [1.1199, 1.1958] |
| phase | sefer_lean_large vs sys | 0.5442 [0.5311, 0.5576] |
| grow1k | sefer vs mi | 0.8966 [0.8607, 0.9340] |
| grow1k | sefer vs sys | 0.1911 [0.1892, 0.1931] |
| grow1k | sefer_lean_pool vs mi | 0.9293 [0.8982, 0.9614] |
| grow1k | sefer_lean_pool vs sys | 0.1951 [0.1877, 0.2029] |
| grow1k | sefer_lean_large vs mi | 0.9106 [0.8819, 0.9403] |
| grow1k | sefer_lean_large vs sys | 0.1897 [0.1882, 0.1913] |
<!-- GENERATED:P610:time_info END -->

## Descriptive observations (separate from conclusions)

The observations below are DESCRIPTIONS of the recorded values. Nothing here establishes a cause; the design §3 mechanism attributions remain hypotheses.

<!-- GENERATED:P610:lean_vs_sefer BEGIN -->
### Peak-RSS difference of each lean arm against `sefer` (GENERATED; medians over the SAME comparator's ABBA blocks: 14 lean records vs 14 sefer records per scenario/comparator; bytes exact, MiB display only; percent numerator = lean minus sefer median peak bytes, denominator = sefer median peak bytes; DESCRIPTIVE -- no rule, no threshold, no conclusion is attached to this table)

| scenario | lean arm vs comparator | sefer median (bytes) | lean median (bytes) | diff (bytes) | diff (MiB) | diff percent |
|---|---|---:|---:|---:|---:|---:|
| growmix | sefer_lean_pool vs mi | 1286643712 | 1286670336 | +26624 | +0.0 | +0.00% |
| growmix | sefer_lean_pool vs sys | 1286672384 | 1286653952 | -18432 | -0.0 | -0.00% |
| growmix | sefer_lean_large vs mi | 1286643712 | 1286653952 | +10240 | +0.0 | +0.00% |
| growmix | sefer_lean_large vs sys | 1286672384 | 1286643712 | -28672 | -0.0 | -0.00% |
| regrow | sefer_lean_pool vs mi | 653471744 | 653467648 | -4096 | -0.0 | -0.00% |
| regrow | sefer_lean_pool vs sys | 653467648 | 653426688 | -40960 | -0.0 | -0.01% |
| regrow | sefer_lean_large vs mi | 653471744 | 653420544 | -51200 | -0.0 | -0.01% |
| regrow | sefer_lean_large vs sys | 653467648 | 653420544 | -47104 | -0.0 | -0.01% |
| large | sefer_lean_pool vs mi | 551536640 | 551534592 | -2048 | -0.0 | -0.00% |
| large | sefer_lean_pool vs sys | 551553024 | 551565312 | +12288 | +0.0 | +0.00% |
| large | sefer_lean_large vs mi | 551536640 | 288743424 | -262793216 | -250.6 | -47.65% |
| large | sefer_lean_large vs sys | 551553024 | 288772096 | -262780928 | -250.6 | -47.64% |
| wild | sefer_lean_pool vs mi | 121059328 | 121016320 | -43008 | -0.0 | -0.04% |
| wild | sefer_lean_pool vs sys | 121018368 | 121022464 | +4096 | +0.0 | +0.00% |
| wild | sefer_lean_large vs mi | 121059328 | 112844800 | -8214528 | -7.8 | -6.79% |
| wild | sefer_lean_large vs sys | 121018368 | 112857088 | -8161280 | -7.8 | -6.74% |
| phase | sefer_lean_pool vs mi | 310702080 | 308393984 | -2308096 | -2.2 | -0.74% |
| phase | sefer_lean_pool vs sys | 310679552 | 308432896 | -2246656 | -2.1 | -0.72% |
| phase | sefer_lean_large vs mi | 310702080 | 307787776 | -2914304 | -2.8 | -0.94% |
| phase | sefer_lean_large vs sys | 310679552 | 307793920 | -2885632 | -2.8 | -0.93% |
| grow1k | sefer_lean_pool vs mi | 1102774272 | 1102747648 | -26624 | -0.0 | -0.00% |
| grow1k | sefer_lean_pool vs sys | 1102766080 | 1102718976 | -47104 | -0.0 | -0.00% |
| grow1k | sefer_lean_large vs mi | 1102774272 | 1102743552 | -30720 | -0.0 | -0.00% |
| grow1k | sefer_lean_large vs sys | 1102766080 | 1102731264 | -34816 | -0.0 | -0.00% |
<!-- GENERATED:P610:lean_vs_sefer END -->

<!-- GENERATED:P610:lean_vs_sefer_read BEGIN -->
### Read of the lean-vs-sefer table (GENERATED; computed from the SAME 12 cells per lean arm that the `lean_vs_sefer` block prints: 6 scenarios x 2 comparators; band +/-0.05% around sefer; each percent numerator = lean minus sefer median peak bytes, denominator = sefer median peak bytes; the prose, the OPEN_ITEMS card and the CHANGELOG entry may quote ONLY from this block)

- sefer_lean_pool: within +/-0.05% of sefer in growmix, regrow, large, wild, grow1k; OUTSIDE the band in phase (phase vs mi -0.74%, vs sys -0.72%); |deviation| range over all 12 cells: min 0.00%, max 0.74% (phase, vs mi)
- sefer_lean_large: within +/-0.05% of sefer in growmix, regrow, grow1k; OUTSIDE the band in large, wild, phase (large vs mi -47.65%, vs sys -47.64%; wild vs mi -6.79%, vs sys -6.74%; phase vs mi -0.94%, vs sys -0.93%); |deviation| range over all 12 cells: min 0.00%, max 47.65% (large, vs mi)
<!-- GENERATED:P610:lean_vs_sefer_read END -->

Read of the table (description, not conclusion; the band summary below is a GENERATED sub-block computed from the same cells, and the card/CHANGELOG quote only from it): against `sefer`, `sefer_lean_pool` stays within ±0.05% in growmix/regrow/large/wild/grow1k and leaves the band in `phase` (−0.74% vs mi / −0.72% vs sys); `sefer_lean_large` reduces the peak in `large` (−262793216 B, −47.65% in the mi comparator's blocks / −47.64% in the sys blocks), `wild` (−8214528 B, −6.79% / −6.74%) and `phase` (−0.94% / −0.93%), and stays within ±0.05% in growmix/regrow/grow1k (±0.01%).

<!-- GENERATED:P610:mechanisms BEGIN -->
### Mechanism table (GENERATED; R30-8 class: did the lean knob ACT -- resolved config + activation counters, medians over ALL 28 records of the arm in the scenario; lean counters read from the judge's `p610_stack` oracle object, sefer counters from the judge's same-named top-level window fields -- DIFFERENT judge fields, never pooled and never asserted equal; sefer columns repeat per row as the comparison anchor; DESCRIPTIVE -- no rule attaches)

| scenario | arm | resolved config (constant across the arm's records) | conflicts_delta == 0 | median seg_reserved_delta | median seg_released_delta | median p381 large-cache hits | median small-pool reuses | sefer median seg_reserved | sefer median seg_released | sefer median p381 hits |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| growmix | sefer_lean_pool | pool cap 4 seg / adaptive ceiling 4 seg; requested pool 4 seg / 16777216 B cap | 28/28 | 291 | 0 | 0 | 0 | 291 | 0 | 0 |
| growmix | sefer_lean_large | budget 67108864 B = headroom 67108864 B (resolved effective 67108864 B); requested budget 67108864 B / headroom 67108864 B | 28/28 | 291 | 0 | 0 | 0 | 291 | 0 | 0 |
| regrow | sefer_lean_pool | pool cap 4 seg / adaptive ceiling 4 seg; requested pool 4 seg / 16777216 B cap | 28/28 | 146 | 130 | 0 | 0 | 146 | 102 | 0 |
| regrow | sefer_lean_large | budget 67108864 B = headroom 67108864 B (resolved effective 67108864 B); requested budget 67108864 B / headroom 67108864 B | 28/28 | 146 | 102 | 0 | 0 | 146 | 102 | 0 |
| large | sefer_lean_pool | pool cap 4 seg / adaptive ceiling 4 seg; requested pool 4 seg / 16777216 B cap | 28/28 | 226 | 165 | 3819 | 0 | 226 | 165 | 3819 |
| large | sefer_lean_large | budget 67108864 B = headroom 67108864 B (resolved effective 67108864 B); requested budget 67108864 B / headroom 67108864 B | 28/28 | 1023 | 1012 | 3022 | 0 | 226 | 165 | 3819 |
| wild | sefer_lean_pool | pool cap 4 seg / adaptive ceiling 4 seg; requested pool 4 seg / 16777216 B cap | 28/28 | 313 | 227 | 4608 | 0 | 313 | 227 | 4608 |
| wild | sefer_lean_large | budget 67108864 B = headroom 67108864 B (resolved effective 67108864 B); requested budget 67108864 B / headroom 67108864 B | 28/28 | 471 | 433 | 4450 | 0 | 313 | 227 | 4608 |
| phase | sefer_lean_pool | pool cap 4 seg / adaptive ceiling 4 seg; requested pool 4 seg / 16777216 B cap | 28/28 | 837 | 524 | 1983 | 8 | 834 | 508 | 1983 |
| phase | sefer_lean_large | budget 67108864 B = headroom 67108864 B (resolved effective 67108864 B); requested budget 67108864 B / headroom 67108864 B | 28/28 | 1074 | 988 | 1743 | 17 | 834 | 508 | 1983 |
| grow1k | sefer_lean_pool | pool cap 4 seg / adaptive ceiling 4 seg; requested pool 4 seg / 16777216 B cap | 28/28 | 257 | 251 | 0 | 0 | 257 | 223 | 0 |
| grow1k | sefer_lean_large | budget 67108864 B = headroom 67108864 B (resolved effective 67108864 B); requested budget 67108864 B / headroom 67108864 B | 28/28 | 257 | 223 | 0 | 0 | 257 | 223 | 0 |

sefer anchor (per scenario; sefer carries the production defaults: adaptive ceiling 32 segments (judge p222 readback), resolved large-cache headroom 268435456 B):
- growmix: adaptive ceiling resolved [32] segments; resolved headroom [268435456] B; median seg_reserved 291, seg_released 0, p381 hits 0 over 28 records
- regrow: adaptive ceiling resolved [32] segments; resolved headroom [268435456] B; median seg_reserved 146, seg_released 102, p381 hits 0 over 28 records
- large: adaptive ceiling resolved [32] segments; resolved headroom [268435456] B; median seg_reserved 226, seg_released 165, p381 hits 3819 over 28 records
- wild: adaptive ceiling resolved [32] segments; resolved headroom [268435456] B; median seg_reserved 313, seg_released 227, p381 hits 4608 over 28 records
- phase: adaptive ceiling resolved [32] segments; resolved headroom [268435456] B; median seg_reserved 834, seg_released 508, p381 hits 1983 over 28 records
- grow1k: adaptive ceiling resolved [32] segments; resolved headroom [268435456] B; median seg_reserved 257, seg_released 223, p381 hits 0 over 28 records
<!-- GENERATED:P610:mechanisms END -->

Read of the table (description, not conclusion): BOTH lean knobs RESOLVED as requested (R26-4: resolved pool cap 4 segments / adaptive ceiling 4 segments for `sefer_lean_pool` vs sefer's resolved ceiling 32; resolved budget = headroom = 67108864 B for `sefer_lean_large` vs sefer's resolved headroom 268435456 B) with `config_conflicts_delta == 0` in 28/28 records of every arm/scenario, so both arms RAN with the reduced-retention configuration, and the R30-8 counters show the cache path active where it is exercised (`sefer_lean_large` p381 hits 3022 in `large`, 4450 in `wild`, 1743 in `phase`, vs sefer's 3819/4608/1983 — same order of magnitude, DIFFERENT judge fields, see the block header). Yet the peak-RSS outcomes above show the reduced-retention configuration closed NO `sys` breach: e.g. `sefer_lean_large` shows HIGHER segment turnover in `large` (median seg_reserved_delta 1023 / seg_released_delta 1012 vs sefer's top-level 226/165) alongside its −47.65% peak reduction, while `sefer_lean_pool`'s segment counters track sefer's closely: median seg_reserved_delta is identical in growmix/regrow/large/wild/grow1k (291/146/226/313/257) and 837 vs 834 in `phase`; median seg_released_delta is identical in growmix/large/wild (0/165/227) and 130 vs 102, 524 vs 508, 251 vs 223 in regrow/phase/grow1k — all per the GENERATED `mechanisms` block. Whether the remaining peaks are held by a mechanism OUTSIDE the two tested knobs (e.g. depot magazines or the Large-cache learned adaptive retention, design §3 hypotheses) is NOT established by this data.

- `large` / `sefer_lean_large` as a time/memory trade-off (description only): peak RSS 288743424 B (−47.65% vs sefer, mi comparator's blocks) at time GM vs mi 2.0222 [1.9943, 2.0504], where `sefer` sits at 0.6744 [0.6685, 0.6803] (GENERATED `time_info` block); the P608 VM figure `large` 0.5506 [0.5462, 0.5550] (`docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:186`) is quoted from a DIFFERENT run and host, not pooled, not derived.

## Confounds and limits

- ONE VM, ONE host (`runnervmee2he`, AMD EPYC 7763, THP `madvise`), one job, seed 1, scale 1, 7 rounds (df = 6 for the time intervals). Every figure is within-run only; a second host is required before any statement stronger than "on the measured VM".

- The R26-4/R30-8 per-arm oracles (requested/resolved readbacks, mechanism counters) exist only in the `production internals bench-internals` build — a preregistered deviation from P608's pure-`production` build; `production`'s runtime composition is unchanged (identity features string exactly `production internals bench-internals`; slot README, "Preregistered build deviation").

- The readback oracles resolve at the granularity the judge exposes; retention below that granularity (e.g. the learned adaptive Large retention's internal state, design §2 row 12) is not observable in these records — the mechanism table shows whether the CONFIG resolved and the exposed counters moved, not a full causal decomposition.

- Peak RSS is a PEAK, not the end-of-run value; the judge's sampling step granularity applies to every RSS figure.

- The time interval is the slot's estimator (GM of per-round block-mean log ratios, Student-t df=6), not the pairwise 95% interval of the owner's wording; time is informational and carries NO verdict here.

- "`sys` (Rust System) returns memory to the OS immediately" is a HYPOTHESIS marker quoted from `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:225`, not a conclusion; System-internal release policy cannot be inspected from this repository (design §4.5).

- mimalloc arrives via `libmimalloc-sys` from crates.io and its internals are unknowable here (design §4.5).

- Prior figures quoted in this report from P608 are quoted verbatim with "different run/host, not pooled, not derived" markers; nothing is recomputed across jobs.

## What is NOT established

- The CAUSE of any remaining sefer-vs-`sys` peak excess is NOT established: outcome C for both lean arms shows the two tested knobs did not close the gap, not WHY (design §3 attributions remain hypotheses; §4.5 lists what is not measured).

- Whether a sharper lean setting (e.g. `budget_bytes(0)`) would close `sys` — deliberately not armed (design §4.1 arm 3 note: cache-off conflates two mechanisms, gap §3.7.1).

- Behavior under the installed `#[global_allocator]` chain, in real applications, on THP=`always`, on Windows, or on any second host.

- Any time verdict (the time guard feeds the §4.4 letter only).

- Whether `System` should ever gate a decision — the owner's 2026-12-19 decision made mimalloc the memory gate; `sys` remains the design §4.4 comparator here, and the accept/reject of any lever is the OWNER's decision.

## Next steps (hypotheses only — no default recommendation)

- HYPOTHESIS (design §6, quoted): "If outcome C repeats across both lean arms for a scenario, the follow-up is the §3.7.1 flag's own design task — not another sweep of the same knobs." Outcome C DID repeat across both lean arms in every breaching scenario, so the candidate next step is the §3.7.1 flag design (immediate payload decommit of cached Large blocks while KEEPING the slots) — as its own design task, decision by the owner.

- HYPOTHESIS (not measured): the residual `growmix`/`regrow` peaks may be held by mechanisms OUTSIDE the two tested knobs (the adaptive small pool was already near-parity in peak terms; depot magazines and the Large-cache learned extra are §3.2/§3.3 candidates) — establishing or refuting this needs its own preregistered measurement, not this report.

- HYPOTHESIS (not measured): a second-host replicate of this slot before any statement stronger than "on the measured VM" (design §5).

- NO outcome of this run authorizes a default change (design §4.4); defaults and thresholds stay frozen.

## Do not repeat / revisit trigger

- Do NOT re-run the P610 slot on the same configuration: this run answers card 167's measurement question (design §6; no arms may be added after dispatch, no hosts pooled).

- Do NOT re-run P608 itself (its §5 rule stands); do NOT treat the VOID first dispatch (run `50568494291`) as a data point.

- **Revisit trigger:** a change to the `production` bundle (`Cargo.toml:561`), to the judge's arm registry, or to any knob's default invalidates this measurement as "current default + tested knobs" — re-read design §2 and re-freeze §4.4 before any new dispatch; a second-host replicate is required before any statement stronger than "on the measured VM"; the owner's acceptance of any §3.7 flag proposal re-opens the follow-up path, not this measurement.
