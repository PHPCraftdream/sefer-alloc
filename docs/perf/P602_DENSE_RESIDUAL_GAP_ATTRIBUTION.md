# P602: Attribution of the residual large_dense sefer-vs-mimalloc gap (archives-only, task #486)

## Scope and provenance

Measurement-only, archives-only analysis: every number below is recomputed from the EXISTING P601 archive packages (`docs/perf/p601/results/` and `docs/perf/p601/results_run2/`) by `docs/perf/p602/p602_attribution_digest.py` (except the quoted P463 figures, which are cited from `docs/perf/p463/P463_RESULTS.md`). No new measurement, no new CI run, no dispatch, no runtime/`Cargo.toml`/`.github` change, and no default change. No archive was unpacked to disk; all members are read in memory. The two P601 runs are NEVER pooled: each table row, ratio and share belongs to exactly one (run, scenario, arm), and the hosts of the two runs are different machine classes (AMD EPYC 7763 vs Intel Xeon Platinum 8573C on `large_dense`), so nothing is paired across runs and no cross-host interval exists.

**Allocator layer under test:** the P601 judge calls the arm's `SeferAlloc` methods directly (the same judge and slot definition as P601); it is NOT installed as a `#[global_allocator]`. Everything here applies to that direct whole-scenario `SeferAlloc` call path only.

## What was measured and from which archives

From each run's per-scenario archives (`p601-{large_dense,large,wild,phase}.tar.gz` + `manifest.json`, sha256-verified against each manifest by the digest, which fails closed):

- **Diagnostic records** (`diag.jsonl`: exactly 5 reps x 8 arms per scenario per run): whole-process `user_ms`, `kernel_ms`, `faults`, `peak_rss`, `anon_huge_peak`, `seg_reserved`, `seg_released`, `p381_large_cache_hits_delta` — medians/min/max in the GENERATED `q1` block (including the descriptive `non_huge_resident_pages_est` column); large_dense median ratios vs `mi` and vs `sefer` in the GENERATED `q2` block; kernel/user share decomposition vs `mi` in the GENERATED `q3` block; min–max of shares and fault ratios over arm groups (five lever arms vs the base arms `sefer`+`sefer_control`), each with named numerator/denominator, in the GENERATED `ranges` block.
- **Clean records** (`clean.jsonl`, n=20): `ns_per_op` only, used for the diagnostic-only direction column in the GENERATED `q3` block and the `clean_ns_per_op_ratio_vs_mi` column of the companion CSV (a different scale, never mixed with the ms counters).
- Companion CSV: `docs/perf/P602_DENSE_RESIDUAL_GAP_ATTRIBUTION_summary.csv` (one row per (run, scenario, arm); it carries `slot_commit` (each run's own manifest `slot_commit`), the Q1 medians/min/max, and for `large_dense` the Q2/Q3 ratio/share columns; the estimated non-huge resident page count appears only as the `non_huge_resident_pages_est` column in the GENERATED `q1` block and the `est non-huge resident pages / med faults` column in the GENERATED `q2` block, not in the CSV).

## Answers

### Q1 (what do the diagnostic counters look like?)

On both runs the whole-process fault counter of every sefer-family arm is above `mi`'s in every scenario; kernel/user CPU-time dominance over `mi` holds on `large_dense` on both runs (kernel share above user share for every sefer-family arm in the GENERATED `q3` block). The exact per-(run, scenario, arm) medians/min/max are in the GENERATED `q1` block. What is observed is thus a whole-process counter gap; what is NOT established is any per-operation or per-cause split of it (these are whole-process counters including judge init/teardown).

### Q2 (retention arms vs mi and vs sefer on large_dense)

The five lever arms carry far higher diagnostic fault medians than `mi` and remain below `sefer`'s own fault median on both runs (ratios in the GENERATED `q2` block) (n=5 medians; no intervals by design); the exact per-arm ratios with numerator/denominator inline are in the GENERATED `q2` block. What is NOT established is why: the ratios are associations of whole-process counters, not a mechanism measurement.

### Q3 (kernel vs user share of the residual gap)

On both runs, on `large_dense`, for every sefer-family arm, the kernel share of the arm-vs-`mi` whole-process delta dominates the user share (exact per-arm shares in the GENERATED `q3` block, exact min–max per arm group in the GENERATED `ranges` block). What is observed is that the residual delta sits in the kernel/CPU-time class; what is NOT established is that kernel *page-fault handling* specifically is the cost — these are CPU-time counters, not fault-cost counters.

### Q4 (verdict)

**OBSERVATION (not causal): on BOTH hosts the residual large_dense sefer-vs-mimalloc cost is dominated by the kernel/page-fault class, not by the user-path allocator code.** From the GENERATED `q2`/`q3`/`ranges` blocks: on both runs the kernel share of the arm-vs-`mi` whole-process delta exceeds the user share for every sefer-family arm (GENERATED `ranges` block: kernel share 0.916667–0.933333 for the five lever arms on the first run; 0.857143–0.958333 for the five lever arms on the replicate), the user share stays small everywhere (per-group min–max in the GENERATED `ranges` block), and the diagnostic fault medians of the lever arms are far above `mi`'s while the base arms `sefer`/`sefer_control` carry the largest fault medians on `large_dense` (fault/mi min–max per arm group, with named numerator/denominator, in the GENERATED `ranges` block). This is consistent with — and does not supersede — P463's prior phase breakdown (replacement-phase fault share 64.16% (1,307,541 / 2,038,066 faults, replacement-phase sums over 10 reps)); P463 itself declines attribution (`causal_decision=NONE`; its report states no fault/address/cache attribution is established). The residual fault medians are of the same order as the estimated non-THP resident page count — see the `non_huge_resident_pages_est` column in the GENERATED `q1` block and the `est non-huge resident pages / med faults` column in the GENERATED `q2` block (descriptive association, whole-process counters, n=5, not a causal claim, hosts not paired); the lever choice stays UNKNOWN.

Caveats: these are whole-process diagnostics with CPU-time clock-tick granularity on `user_ms`/`kernel_ms` (they are process CPU time from `/proc/self/stat` clock ticks, including judge init/teardown), n=5 per cell, on two UNPAIRED single hosts; the runs are never pooled and no causal lever is identified by these counters alone.

**Which residual-cost class dominates per host: kernel/page-faults (both hosts) — as an observation only. Next experiment: UNKNOWN — the data do NOT support choosing one.** The diagnostic counters show WHERE the residual delta sits (kernel/CPU-time class) but cannot distinguish which lever-configuration change (THP threshold, cache budget/headroom, prefix preference, or a prefault/populate variant) would reduce the fault count without breaking the sparse-scenario memory rules; the P600/P601 measurements already showed prefault-bearing stacks pay guard prices. The card 162 "Next trigger" line is therefore left unchanged by this update.

## Coverage and limits

- n=5 diagnostic reps per (arm, scenario, run); medians only, NO confidence intervals anywhere in this report.
- CPU-time clock-tick granularity on `user_ms`/`kernel_ms`: they are process CPU time from `/proc/self/stat` clock ticks; 10 ms granularity is a property of that clock, not wall-clock resolution (fail-closed format check: every value is a non-negative multiple of 10).
- `user_ms`/`kernel_ms`/`faults` are WHOLE-PROCESS counters including judge init/teardown — they are not shares of clean-run time.
- The two runs ran on different, unpaired hosts per scenario; runs are never pooled; nothing here is a new timing measurement (clean `ns_per_op` from the P601 clean records remains the only timing source).
- No causal claim: these are observations of association between arm configuration and whole-process counter classes.

## Do not repeat / revisit trigger

Do NOT re-run P601 for `mi` parity: the gap and its two-run host-class spread are already established (card 162 of `docs/perf/OPEN_ITEMS.md`). This attribution uses the existing archives only. Revisit only if the lever configuration changes, a paired-host slot becomes necessary, or new whole-process diagnostics at finer resolution are collected by a future slot.

Prior evidence that already decomposed part of this gap (cited, not repeated): P463 (task #476, `docs/perf/p463/P463_RESULTS.md`) measured a replacement-phase fault share of 64.16% (1,307,541 / 2,038,066 faults, replacement-phase sums over 10 reps) and itself declines attribution (`causal_decision=NONE`; its report states no fault/address/cache attribution is established); see that report for its other figures.

## Evidence pointers

- This report: `docs/perf/P602_DENSE_RESIDUAL_GAP_ATTRIBUTION.md`; companion CSV `docs/perf/P602_DENSE_RESIDUAL_GAP_ATTRIBUTION_summary.csv`; digest `docs/perf/p602/p602_attribution_digest.py` (`python -B -I -X utf8`, stdlib only).
- P601 first run: `docs/perf/P601_DENSE_NO_PREFAULT_RESULTS.md` + `docs/perf/p601/results/`; replicate: `docs/perf/P601_REPLICATE_RESULTS.md` + `docs/perf/p601/results_run2/`.
- P463 report: `docs/perf/p463/P463_RESULTS.md` (phase attribution prior evidence).
- Open item: card 162 of `docs/perf/OPEN_ITEMS.md` (status unchanged: OPEN).

<!-- GENERATED:P602-DIGEST:identity BEGIN -->
### Run and slot identity (each run verified separately from its own archives; NEVER pooled)

- First run: GitHub Actions run `49927553310`, slot commit `282e3548a51ab8a5bad74477743bdf15a14c1248` (archives `docs/perf/p601/results/`).
- Replicate: GitHub Actions run `49977963216`, slot commit `1e743d182cf9fc8e9cad8ebec6ed4ea7771d4a9c` (archives `docs/perf/p601/results_run2/`).
- first run manifest: slot_parent_commit `4c181174f`, cargo_lock sha256 `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`, large_dense host.txt cpu `AMD EPYC 7763 64-Core Processor` (printed verbatim from each run's large_dense host.txt; the digest asserts host.txt equals the manifest host field fail-closed).
- replicate manifest: slot_parent_commit `a6a57bb02`, cargo_lock sha256 `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`, large_dense host.txt cpu `INTEL(R) XEON(R) PLATINUM 8573C` (printed verbatim from each run's large_dense host.txt; the digest asserts host.txt equals the manifest host field fail-closed).
- Digest self-hash policy: this report's own sha256 is intentionally OMITTED (the file is not committed at any slot commit, so no hash of it can be verified); each P601 manifest's `digest_sha256` field is recorded but not re-verified here.
- All numbers below come only from the two P601 archive packages; diagnostic records are whole-process counters (including judge init/teardown), n=5 per (arm, scenario, run); runs are never pooled.
<!-- GENERATED:P602-DIGEST:identity END -->

<!-- GENERATED:P602-DIGEST:q1 BEGIN -->
### Q1: diagnostic-record medians/min/max over the 5 diag reps, per (run, scenario, arm)

| Run | Scenario | Arm | faults med | min | max | kernel_ms med | min | max | user_ms med | min | max | p381_cache_hits med | min | max | seg_reserved med | min | max | seg_released med | min | max | peak_rss med | min | max | anon_huge_peak med | min | max | non_huge_resident_pages_est |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| first run | large_dense | sefer | 204431 | 195015 | 214465 | 530 | 490 | 540 | 100 | 90 | 100 | 3809 | 3790 | 3819 | 226 | 204 | 234 | 164 | 134 | 165 | 2036920320 | 1928024064 | 2075045888 | 1256194048 | 1189085184 | 1289748480 | 190607 |
| first run | large_dense | sefer_control | 204430 | 195013 | 214465 | 520 | 490 | 540 | 90 | 80 | 100 | 3809 | 3790 | 3819 | 226 | 204 | 234 | 164 | 134 | 165 | 2036895744 | 1928069120 | 2075054080 | 1256194048 | 1189085184 | 1289748480 | 190601 |
| first run | large_dense | sefer_thp2 | 152819 | 146470 | 162347 | 430 | 400 | 440 | 90 | 80 | 90 | 0 | 0 | 0 | 226 | 204 | 234 | 164 | 134 | 165 | 2036924416 | 1928163328 | 2075009024 | 1449132032 | 1369440256 | 1478492160 | 143504 |
| first run | large_dense | sefer_cache2g | 190608 | 190396 | 209349 | 460 | 450 | 500 | 90 | 80 | 110 | 3818 | 3800 | 3847 | 198 | 194 | 225 | 8 | 5 | 13 | 2055135232 | 2009329664 | 2140995584 | 1285554176 | 1256194048 | 1300234240 | 187886 |
| first run | large_dense | sefer_thp2_cache2g | 142574 | 142363 | 157227 | 370 | 360 | 400 | 80 | 80 | 100 | 3818 | 3800 | 3847 | 198 | 194 | 225 | 8 | 5 | 13 | 2055139328 | 2009333760 | 2140966912 | 1476395008 | 1438646272 | 1509949440 | 141295 |
| first run | large_dense | sefer_thp2_cache2g_prefix | 138018 | 137683 | 153655 | 360 | 350 | 380 | 80 | 80 | 90 | 3818 | 3803 | 3848 | 197 | 191 | 225 | 7 | 5 | 13 | 2039574528 | 1975513088 | 2129117184 | 1478492160 | 1421869056 | 1512046592 | 136983 |
| first run | large_dense | sefer_stack_b | 142577 | 142366 | 157228 | 380 | 360 | 390 | 80 | 70 | 90 | 3818 | 3800 | 3847 | 198 | 194 | 225 | 8 | 5 | 13 | 2055118848 | 2009280512 | 2140917760 | 1476395008 | 1438646272 | 1509949440 | 141290 |
| first run | large_dense | mi | 1591 | 1538 | 1647 | 100 | 100 | 110 | 60 | 50 | 60 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1898258432 | 1791299584 | 1998979072 | 1893728256 | 1786773504 | 1994391552 | 1106 |
| first run | large | sefer | 4872 | 4806 | 4922 | 70 | 60 | 80 | 0 | 0 | 0 | 3809 | 3790 | 3819 | 226 | 204 | 234 | 164 | 134 | 165 | 551727104 | 514019328 | 612323328 | 532676608 | 494927872 | 574619648 | 4651 |
| first run | large | sefer_control | 4872 | 4806 | 4924 | 70 | 60 | 80 | 0 | 0 | 0 | 3809 | 3790 | 3819 | 226 | 204 | 234 | 164 | 134 | 165 | 551673856 | 514109440 | 612261888 | 532676608 | 494927872 | 574619648 | 4638 |
| first run | large | sefer_thp2 | 4148 | 4136 | 4360 | 90 | 70 | 90 | 0 | 0 | 0 | 0 | 0 | 0 | 226 | 204 | 234 | 164 | 134 | 165 | 712085504 | 655757312 | 781656064 | 696254464 | 639631360 | 746586112 | 3865 |
| first run | large | sefer_cache2g | 4841 | 4804 | 4867 | 60 | 60 | 70 | 0 | 0 | 0 | 3818 | 3800 | 3847 | 198 | 194 | 225 | 8 | 5 | 13 | 546025472 | 503922688 | 615079936 | 526385152 | 484442112 | 595591168 | 4795 |
| first run | large | sefer_thp2_cache2g | 4179 | 4152 | 4268 | 70 | 70 | 80 | 0 | 0 | 0 | 3818 | 3800 | 3847 | 198 | 194 | 225 | 8 | 5 | 13 | 691757056 | 647901184 | 801079296 | 675282944 | 631242752 | 784334848 | 4022 |
| first run | large | sefer_thp2_cache2g_prefix | 4120 | 4099 | 4259 | 80 | 70 | 90 | 0 | 0 | 0 | 3818 | 3803 | 3848 | 197 | 191 | 225 | 7 | 5 | 13 | 720875520 | 683229184 | 815669248 | 704643072 | 666894336 | 799014912 | 3963 |
| first run | large | sefer_stack_b | 49175 | 46247 | 54865 | 200 | 200 | 210 | 0 | 0 | 0 | 3818 | 3800 | 3847 | 198 | 194 | 225 | 8 | 5 | 13 | 1660731392 | 1629405184 | 1721851904 | 1476395008 | 1438646272 | 1509949440 | 45004 |
| first run | large | mi | 1301 | 1291 | 1354 | 120 | 120 | 140 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1288024064 | 1281662976 | 1390809088 | 1283457024 | 1277165568 | 1386217472 | 1115 |
| first run | wild | sefer | 7768 | 7564 | 9415 | 20 | 20 | 30 | 120 | 120 | 130 | 4775 | 4608 | 4783 | 305 | 304 | 313 | 218 | 217 | 227 | 121212928 | 117886976 | 123965440 | 88080384 | 88080384 | 94371840 | 8089 |
| first run | wild | sefer_control | 7769 | 7565 | 9416 | 20 | 20 | 20 | 120 | 120 | 130 | 4775 | 4608 | 4783 | 305 | 304 | 313 | 218 | 217 | 227 | 121282560 | 117972992 | 123969536 | 88080384 | 88080384 | 94371840 | 8106 |
| first run | wild | sefer_thp2 | 7119 | 6956 | 8311 | 30 | 30 | 40 | 120 | 110 | 130 | 0 | 0 | 0 | 305 | 304 | 313 | 218 | 217 | 227 | 188710912 | 188583936 | 192815104 | 161480704 | 159383552 | 165675008 | 6648 |
| first run | wild | sefer_cache2g | 7770 | 7563 | 9416 | 30 | 20 | 30 | 120 | 110 | 130 | 4775 | 4608 | 4783 | 305 | 304 | 313 | 26 | 25 | 35 | 121298944 | 117948416 | 123895808 | 88080384 | 88080384 | 94371840 | 8110 |
| first run | wild | sefer_thp2_cache2g | 7116 | 6952 | 8319 | 30 | 30 | 30 | 120 | 120 | 130 | 4775 | 4608 | 4783 | 305 | 304 | 313 | 26 | 25 | 35 | 189644800 | 188567552 | 192741376 | 161480704 | 159383552 | 165675008 | 6876 |
| first run | wild | sefer_thp2_cache2g_prefix | 7163 | 6940 | 8691 | 30 | 30 | 40 | 120 | 110 | 130 | 4775 | 4608 | 4783 | 305 | 304 | 313 | 26 | 25 | 35 | 191946752 | 190824448 | 192757760 | 163577856 | 161480704 | 165675008 | 6926 |
| first run | wild | sefer_stack_b | 54713 | 49625 | 56595 | 80 | 80 | 90 | 120 | 120 | 130 | 4775 | 4608 | 4783 | 305 | 304 | 313 | 26 | 25 | 35 | 384954368 | 361046016 | 385744896 | 161480704 | 161480704 | 165675008 | 54559 |
| first run | wild | mi | 1254 | 1246 | 1258 | 40 | 40 | 50 | 90 | 90 | 100 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 441233408 | 437039104 | 443633664 | 436207616 | 432013312 | 438304768 | 1227 |
| first run | phase | sefer | 7121 | 6880 | 7174 | 40 | 40 | 50 | 370 | 370 | 380 | 1890 | 1850 | 1983 | 851 | 834 | 853 | 526 | 508 | 527 | 310669312 | 305950720 | 310734848 | 291504128 | 287309824 | 291504128 | 4679 |
| first run | phase | sefer_control | 7121 | 6880 | 7171 | 40 | 40 | 50 | 380 | 360 | 400 | 1890 | 1850 | 1983 | 851 | 834 | 853 | 526 | 508 | 527 | 310591488 | 305872896 | 310730752 | 291504128 | 287309824 | 291504128 | 4660 |
| first run | phase | sefer_thp2 | 7126 | 6879 | 7173 | 40 | 40 | 50 | 370 | 370 | 380 | 0 | 0 | 0 | 851 | 834 | 853 | 526 | 508 | 527 | 310652928 | 305995776 | 310734848 | 291504128 | 287309824 | 291504128 | 4675 |
| first run | phase | sefer_cache2g | 7121 | 6878 | 7172 | 40 | 40 | 50 | 380 | 370 | 380 | 1890 | 1850 | 1983 | 851 | 834 | 853 | 526 | 508 | 527 | 310677504 | 305889280 | 310730752 | 291504128 | 287309824 | 291504128 | 4681 |
| first run | phase | sefer_thp2_cache2g | 7126 | 6876 | 7171 | 40 | 30 | 50 | 380 | 380 | 390 | 1890 | 1850 | 1983 | 851 | 834 | 853 | 526 | 508 | 527 | 310607872 | 305864704 | 310812672 | 291504128 | 287309824 | 291504128 | 4664 |
| first run | phase | sefer_thp2_cache2g_prefix | 7132 | 6881 | 7209 | 40 | 40 | 40 | 380 | 370 | 400 | 1890 | 1850 | 1983 | 851 | 834 | 853 | 526 | 508 | 527 | 310640640 | 305917952 | 310870016 | 291504128 | 287309824 | 291504128 | 4672 |
| first run | phase | sefer_stack_b | 103447 | 100542 | 104777 | 180 | 170 | 190 | 390 | 370 | 400 | 1890 | 1850 | 1983 | 851 | 834 | 853 | 526 | 508 | 527 | 490262528 | 486256640 | 499060736 | 291504128 | 287309824 | 291504128 | 48525 |
| first run | phase | mi | 1321 | 1317 | 1322 | 20 | 20 | 30 | 360 | 340 | 390 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 573493248 | 573431808 | 573562880 | 568328192 | 568328192 | 568328192 | 1261 |
| replicate | large_dense | sefer | 204429 | 195018 | 214465 | 500 | 450 | 530 | 200 | 180 | 210 | 3809 | 3790 | 3819 | 226 | 204 | 234 | 164 | 134 | 165 | 2036871168 | 1928069120 | 2074984448 | 1256194048 | 1189085184 | 1289748480 | 190595 |
| replicate | large_dense | sefer_control | 204433 | 195019 | 214468 | 510 | 440 | 550 | 200 | 190 | 200 | 3809 | 3790 | 3819 | 226 | 204 | 234 | 164 | 134 | 165 | 2036883456 | 1928040448 | 2075049984 | 1256194048 | 1189085184 | 1289748480 | 190598 |
| replicate | large_dense | sefer_thp2 | 152819 | 146475 | 162348 | 440 | 400 | 500 | 180 | 180 | 200 | 0 | 0 | 0 | 226 | 204 | 234 | 164 | 134 | 165 | 2036867072 | 1928114176 | 2075054080 | 1449132032 | 1369440256 | 1478492160 | 143490 |
| replicate | large_dense | sefer_cache2g | 190608 | 190394 | 209348 | 460 | 410 | 470 | 200 | 200 | 210 | 3818 | 3800 | 3847 | 198 | 194 | 225 | 8 | 5 | 13 | 2055090176 | 2009325568 | 2140987392 | 1285554176 | 1256194048 | 1300234240 | 187875 |
| replicate | large_dense | sefer_thp2_cache2g | 142573 | 142365 | 157228 | 390 | 370 | 420 | 200 | 170 | 210 | 3818 | 3800 | 3847 | 198 | 194 | 225 | 8 | 5 | 13 | 2055024640 | 2009276416 | 2140938240 | 1476395008 | 1438646272 | 1509949440 | 141267 |
| replicate | large_dense | sefer_thp2_cache2g_prefix | 138019 | 137680 | 153653 | 400 | 330 | 410 | 190 | 180 | 200 | 3818 | 3803 | 3848 | 197 | 191 | 225 | 7 | 5 | 13 | 2039545856 | 1975476224 | 2129068032 | 1478492160 | 1421869056 | 1512046592 | 136976 |
| replicate | large_dense | sefer_stack_b | 142576 | 142361 | 157228 | 360 | 320 | 410 | 190 | 190 | 210 | 3818 | 3800 | 3847 | 198 | 194 | 225 | 8 | 5 | 13 | 2055061504 | 2009219072 | 2140884992 | 1476395008 | 1438646272 | 1509949440 | 141276 |
| replicate | large_dense | mi | 1593 | 1538 | 1646 | 210 | 190 | 230 | 170 | 170 | 180 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1898270720 | 1791336448 | 1998966784 | 1893728256 | 1786773504 | 1994391552 | 1109 |
| replicate | large | sefer | 4874 | 4807 | 4924 | 60 | 60 | 70 | 0 | 0 | 0 | 3809 | 3790 | 3819 | 226 | 204 | 234 | 164 | 134 | 165 | 551559168 | 513941504 | 612077568 | 532676608 | 494927872 | 574619648 | 4610 |
| replicate | large | sefer_control | 4871 | 4808 | 4925 | 60 | 50 | 70 | 0 | 0 | 0 | 3809 | 3790 | 3819 | 226 | 204 | 234 | 164 | 134 | 165 | 551583744 | 513929216 | 612106240 | 532676608 | 494927872 | 574619648 | 4616 |
| replicate | large | sefer_thp2 | 4151 | 4139 | 4363 | 80 | 60 | 80 | 0 | 0 | 0 | 0 | 0 | 0 | 226 | 204 | 234 | 164 | 134 | 165 | 711946240 | 655659008 | 781430784 | 696254464 | 639631360 | 746586112 | 3831 |
| replicate | large | sefer_cache2g | 4845 | 4806 | 4874 | 60 | 50 | 70 | 0 | 0 | 0 | 3818 | 3800 | 3847 | 198 | 194 | 225 | 8 | 5 | 13 | 545890304 | 503808000 | 614940672 | 526385152 | 484442112 | 595591168 | 4762 |
| replicate | large | sefer_thp2_cache2g | 4182 | 4154 | 4273 | 60 | 60 | 70 | 0 | 0 | 0 | 3818 | 3800 | 3847 | 198 | 194 | 225 | 8 | 5 | 13 | 691621888 | 647725056 | 800862208 | 675282944 | 631242752 | 784334848 | 3989 |
| replicate | large | sefer_thp2_cache2g_prefix | 4121 | 4103 | 4254 | 60 | 60 | 70 | 0 | 0 | 0 | 3818 | 3803 | 3848 | 197 | 191 | 225 | 7 | 5 | 13 | 720711680 | 683032576 | 815456256 | 704643072 | 666894336 | 799014912 | 3923 |
| replicate | large | sefer_stack_b | 49178 | 46251 | 54865 | 210 | 200 | 230 | 0 | 0 | 0 | 3818 | 3800 | 3847 | 198 | 194 | 225 | 8 | 5 | 13 | 1660502016 | 1629245440 | 1721716736 | 1476395008 | 1438646272 | 1509949440 | 44948 |
| replicate | large | mi | 1302 | 1297 | 1357 | 80 | 80 | 90 | 0 | 0 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1288040448 | 1281728512 | 1390809088 | 1283457024 | 1277165568 | 1386217472 | 1119 |
| replicate | wild | sefer | 7761 | 7559 | 9412 | 40 | 30 | 50 | 100 | 100 | 110 | 4775 | 4608 | 4783 | 305 | 304 | 313 | 218 | 217 | 227 | 121020416 | 117780480 | 123830272 | 88080384 | 88080384 | 94371840 | 8042 |
| replicate | wild | sefer_control | 7761 | 7554 | 9411 | 40 | 40 | 50 | 100 | 100 | 100 | 4775 | 4608 | 4783 | 305 | 304 | 313 | 218 | 217 | 227 | 120983552 | 117805056 | 123826176 | 88080384 | 88080384 | 94371840 | 8033 |
| replicate | wild | sefer_thp2 | 7115 | 6947 | 8301 | 40 | 30 | 60 | 110 | 100 | 130 | 0 | 0 | 0 | 305 | 304 | 313 | 218 | 217 | 227 | 188518400 | 188477440 | 192675840 | 161480704 | 159383552 | 165675008 | 6601 |
| replicate | wild | sefer_cache2g | 7760 | 7554 | 9412 | 40 | 40 | 50 | 100 | 100 | 110 | 4775 | 4608 | 4783 | 305 | 304 | 313 | 26 | 25 | 35 | 121204736 | 117809152 | 123777024 | 88080384 | 88080384 | 94371840 | 8087 |
| replicate | wild | sefer_thp2_cache2g | 7105 | 6943 | 8308 | 40 | 40 | 50 | 110 | 100 | 110 | 4775 | 4608 | 4783 | 305 | 304 | 313 | 26 | 25 | 35 | 189558784 | 188370944 | 192647168 | 161480704 | 159383552 | 165675008 | 6855 |
| replicate | wild | sefer_thp2_cache2g_prefix | 7155 | 6930 | 8683 | 40 | 40 | 60 | 110 | 100 | 140 | 4775 | 4608 | 4783 | 305 | 304 | 313 | 26 | 25 | 35 | 191787008 | 190558208 | 192688128 | 163577856 | 161480704 | 165675008 | 6887 |
| replicate | wild | sefer_stack_b | 54711 | 49615 | 56588 | 120 | 110 | 120 | 100 | 100 | 100 | 4775 | 4608 | 4783 | 305 | 304 | 313 | 26 | 25 | 35 | 384688128 | 360833024 | 385527808 | 161480704 | 161480704 | 165675008 | 54494 |
| replicate | wild | mi | 1249 | 1244 | 1251 | 20 | 10 | 20 | 80 | 80 | 80 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 441348096 | 437063680 | 443400192 | 436207616 | 432013312 | 438304768 | 1255 |
| replicate | phase | sefer | 7124 | 6880 | 7169 | 40 | 40 | 50 | 530 | 520 | 780 | 1890 | 1850 | 1983 | 851 | 834 | 853 | 526 | 508 | 527 | 310677504 | 305942528 | 310734848 | 291504128 | 287309824 | 291504128 | 4681 |
| replicate | phase | sefer_control | 7124 | 6880 | 7174 | 50 | 40 | 60 | 530 | 520 | 550 | 1890 | 1850 | 1983 | 851 | 834 | 853 | 526 | 508 | 527 | 310599680 | 305938432 | 310697984 | 291504128 | 287309824 | 291504128 | 4662 |
| replicate | phase | sefer_thp2 | 7126 | 6878 | 7173 | 40 | 40 | 50 | 530 | 520 | 540 | 0 | 0 | 0 | 851 | 834 | 853 | 526 | 508 | 527 | 310710272 | 305819648 | 310738944 | 291504128 | 287309824 | 291504128 | 4689 |
| replicate | phase | sefer_cache2g | 7125 | 6876 | 7170 | 40 | 40 | 50 | 530 | 520 | 540 | 1890 | 1850 | 1983 | 851 | 834 | 853 | 526 | 508 | 527 | 310603776 | 305860608 | 310734848 | 291504128 | 287309824 | 291504128 | 4663 |
| replicate | phase | sefer_thp2_cache2g | 7125 | 6877 | 7174 | 40 | 40 | 40 | 530 | 530 | 550 | 1890 | 1850 | 1983 | 851 | 834 | 853 | 526 | 508 | 527 | 310673408 | 305938432 | 310730752 | 291504128 | 287309824 | 291504128 | 4680 |
| replicate | phase | sefer_thp2_cache2g_prefix | 7131 | 6881 | 7208 | 40 | 40 | 50 | 530 | 530 | 540 | 1890 | 1850 | 1983 | 851 | 834 | 853 | 526 | 508 | 527 | 310697984 | 305905664 | 310898688 | 291504128 | 287309824 | 291504128 | 4686 |
| replicate | phase | sefer_stack_b | 103443 | 100535 | 104773 | 200 | 190 | 210 | 530 | 530 | 530 | 1890 | 1850 | 1983 | 851 | 834 | 853 | 526 | 508 | 527 | 490266624 | 486289408 | 499068928 | 291504128 | 287309824 | 291504128 | 48526 |
| replicate | phase | mi | 1323 | 1314 | 1325 | 20 | 10 | 30 | 480 | 470 | 490 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 573444096 | 573378560 | 573550592 | 568328192 | 568328192 | 568328192 | 1249 |

`non_huge_resident_pages_est` = (peak_rss_med − anon_huge_peak_med) / 4096 bytes/page: a DESCRIPTIVE association of whole-process counters, n=5, NOT a causal claim, hosts not paired.
- Format/consistency check (fail-closed): every `user_ms`/`kernel_ms` value in every diag and clean record of both runs is a non-negative integer multiple of 10 — the expected CPU-time tick granularity of the `/proc/self/stat` process CPU-time counter. This is a format check, not a measurement finding.
<!-- GENERATED:P602-DIGEST:q1 END -->

<!-- GENERATED:P602-DIGEST:q2 BEGIN -->
### Q2: large_dense median ratios (diagnostic records, n=5 medians; NO confidence intervals are formed anywhere in this table — five diagnostic reps are not an interval sample)

| Run | Arm | faults / mi | numerator / denominator | faults / sefer | numerator / denominator | kernel_ms / mi | num / den | kernel_ms / sefer | num / den | user_ms / mi | num / den | user_ms / sefer | num / den | peak_rss / mi | num / den | peak_rss / sefer | num / den | est non-huge resident pages / med faults |
|---|---|---:|---|---:|---|---:|---|---:|---|---:|---|---:|---:|---|---:|---|---:|---|
| first run | sefer_thp2 | 96.052168 | 152819 / 1591 | 0.747533 | 152819 / 204431 | 4.300000 | 430 / 100 | 0.811321 | 430 / 530 | 1.500000 | 90 / 60 | 0.900000 | 90 / 100 | 1.073049 | 2036924416 / 1898258432 | 1.000002 | 2036924416 / 2036920320 | 143504 / 152819 = 0.939046 |
| first run | sefer_cache2g | 119.803897 | 190608 / 1591 | 0.932383 | 190608 / 204431 | 4.600000 | 460 / 100 | 0.867925 | 460 / 530 | 1.500000 | 90 / 60 | 0.900000 | 90 / 100 | 1.082642 | 2055135232 / 1898258432 | 1.008942 | 2055135232 / 2036920320 | 187886 / 190608 = 0.985719 |
| first run | sefer_thp2_cache2g | 89.612822 | 142574 / 1591 | 0.697419 | 142574 / 204431 | 3.700000 | 370 / 100 | 0.698113 | 370 / 530 | 1.333333 | 80 / 60 | 0.800000 | 80 / 100 | 1.082645 | 2055139328 / 1898258432 | 1.008944 | 2055139328 / 2036920320 | 141295 / 142574 = 0.991029 |
| first run | sefer_thp2_cache2g_prefix | 86.749214 | 138018 / 1591 | 0.675132 | 138018 / 204431 | 3.600000 | 360 / 100 | 0.679245 | 360 / 530 | 1.333333 | 80 / 60 | 0.800000 | 80 / 100 | 1.074445 | 2039574528 / 1898258432 | 1.001303 | 2039574528 / 2036920320 | 136983 / 138018 = 0.992501 |
| first run | sefer_stack_b | 89.614708 | 142577 / 1591 | 0.697433 | 142577 / 204431 | 3.800000 | 380 / 100 | 0.716981 | 380 / 530 | 1.333333 | 80 / 60 | 0.800000 | 80 / 100 | 1.082634 | 2055118848 / 1898258432 | 1.008934 | 2055118848 / 2036920320 | 141290 / 142577 = 0.990973 |
| replicate | sefer_thp2 | 95.931576 | 152819 / 1593 | 0.747541 | 152819 / 204429 | 2.095238 | 440 / 210 | 0.880000 | 440 / 500 | 1.058824 | 180 / 170 | 0.900000 | 180 / 200 | 1.073012 | 2036867072 / 1898270720 | 0.999998 | 2036867072 / 2036871168 | 143490 / 152819 = 0.938954 |
| replicate | sefer_cache2g | 119.653484 | 190608 / 1593 | 0.932392 | 190608 / 204429 | 2.190476 | 460 / 210 | 0.920000 | 460 / 500 | 1.176471 | 200 / 170 | 1.000000 | 200 / 200 | 1.082612 | 2055090176 / 1898270720 | 1.008945 | 2055090176 / 2036871168 | 187875 / 190608 = 0.985662 |
| replicate | sefer_thp2_cache2g | 89.499686 | 142573 / 1593 | 0.697421 | 142573 / 204429 | 1.857143 | 390 / 210 | 0.780000 | 390 / 500 | 1.176471 | 200 / 170 | 1.000000 | 200 / 200 | 1.082577 | 2055024640 / 1898270720 | 1.008912 | 2055024640 / 2036871168 | 141267 / 142573 = 0.990840 |
| replicate | sefer_thp2_cache2g_prefix | 86.640929 | 138019 / 1593 | 0.675144 | 138019 / 204429 | 1.904762 | 400 / 210 | 0.800000 | 400 / 500 | 1.117647 | 190 / 170 | 0.950000 | 190 / 200 | 1.074423 | 2039545856 / 1898270720 | 1.001313 | 2039545856 / 2036871168 | 136976 / 138019 = 0.992443 |
| replicate | sefer_stack_b | 89.501569 | 142576 / 1593 | 0.697435 | 142576 / 204429 | 1.714286 | 360 / 210 | 0.720000 | 360 / 500 | 1.117647 | 190 / 170 | 0.950000 | 190 / 200 | 1.082597 | 2055061504 / 1898270720 | 1.008931 | 2055061504 / 2036871168 | 141276 / 142576 = 0.990882 |

All ratios are median(arm) / median(reference) with numerator and denominator printed inline; n=5 diagnostic medians per cell; no intervals, no pooling across runs.
The `est non-huge resident pages / med faults` column is a DESCRIPTIVE association of whole-process counters (est non-huge resident pages = (peak_rss_med − anon_huge_peak_med) / 4096, denominator median faults inline), n=5, NOT a causal claim, hosts not paired.
<!-- GENERATED:P602-DIGEST:q2 END -->

<!-- GENERATED:P602-DIGEST:q3 BEGIN -->
### Q3: large_dense whole-process kernel/user decomposition vs mi, per run (diagnostic medians, n=5)

For each sefer-family arm: kernel share = (med_kernel(arm) − med_kernel(mi)) / ((med_user(arm) + med_kernel(arm)) − (med_user(mi) + med_kernel(mi))); user share analogous; the two shares are asserted to sum to 1. mi is the reference (shares undefined by construction). The `clean ns_per_op ratio` column is a DIFFERENT SCALE (clean-run medians, n=20) shown for direction only and must not be combined with the ms shares.

| Run | Arm | kernel share | user share | sum | clean ns_per_op ratio arm/mi (n=20, direction only) |
|---|---|---:|---:|---:|---:|
| first run | sefer | ratio = 0.914894 (kernel delta ms / total delta ms = 430 / 470) | ratio = 0.085106 (user delta ms / total delta ms = 40 / 470) | 1.000000 (asserted = 1) | ratio = 3.301721 = 52007.223500 / 15751.549000 (clean median ns_per_op(sefer) / clean median ns_per_op(mi), n=20) |
| first run | sefer_control | ratio = 0.933333 (kernel delta ms / total delta ms = 420 / 450) | ratio = 0.066667 (user delta ms / total delta ms = 30 / 450) | 1.000000 (asserted = 1) | ratio = 3.276903 = 51616.305000 / 15751.549000 (clean median ns_per_op(sefer_control) / clean median ns_per_op(mi), n=20) |
| first run | sefer_thp2 | ratio = 0.916667 (kernel delta ms / total delta ms = 330 / 360) | ratio = 0.083333 (user delta ms / total delta ms = 30 / 360) | 1.000000 (asserted = 1) | ratio = 2.791878 = 43976.408500 / 15751.549000 (clean median ns_per_op(sefer_thp2) / clean median ns_per_op(mi), n=20) |
| first run | sefer_cache2g | ratio = 0.923077 (kernel delta ms / total delta ms = 360 / 390) | ratio = 0.076923 (user delta ms / total delta ms = 30 / 390) | 1.000000 (asserted = 1) | ratio = 2.847421 = 44851.297000 / 15751.549000 (clean median ns_per_op(sefer_cache2g) / clean median ns_per_op(mi), n=20) |
| first run | sefer_thp2_cache2g | ratio = 0.931034 (kernel delta ms / total delta ms = 270 / 290) | ratio = 0.068966 (user delta ms / total delta ms = 20 / 290) | 1.000000 (asserted = 1) | ratio = 2.422322 = 38155.320500 / 15751.549000 (clean median ns_per_op(sefer_thp2_cache2g) / clean median ns_per_op(mi), n=20) |
| first run | sefer_thp2_cache2g_prefix | ratio = 0.928571 (kernel delta ms / total delta ms = 260 / 280) | ratio = 0.071429 (user delta ms / total delta ms = 20 / 280) | 1.000000 (asserted = 1) | ratio = 2.366709 = 37279.331500 / 15751.549000 (clean median ns_per_op(sefer_thp2_cache2g_prefix) / clean median ns_per_op(mi), n=20) |
| first run | sefer_stack_b | ratio = 0.933333 (kernel delta ms / total delta ms = 280 / 300) | ratio = 0.066667 (user delta ms / total delta ms = 20 / 300) | 1.000000 (asserted = 1) | ratio = 2.375928 = 37424.552000 / 15751.549000 (clean median ns_per_op(sefer_stack_b) / clean median ns_per_op(mi), n=20) |
| first run | mi | reference | reference | — | 1.000000 (denominator) |
| replicate | sefer | ratio = 0.906250 (kernel delta ms / total delta ms = 290 / 320) | ratio = 0.093750 (user delta ms / total delta ms = 30 / 320) | 1.000000 (asserted = 1) | ratio = 1.687657 = 61222.122500 / 36276.408000 (clean median ns_per_op(sefer) / clean median ns_per_op(mi), n=20) |
| replicate | sefer_control | ratio = 0.909091 (kernel delta ms / total delta ms = 300 / 330) | ratio = 0.090909 (user delta ms / total delta ms = 30 / 330) | 1.000000 (asserted = 1) | ratio = 1.683955 = 61087.831500 / 36276.408000 (clean median ns_per_op(sefer_control) / clean median ns_per_op(mi), n=20) |
| replicate | sefer_thp2 | ratio = 0.958333 (kernel delta ms / total delta ms = 230 / 240) | ratio = 0.041667 (user delta ms / total delta ms = 10 / 240) | 1.000000 (asserted = 1) | ratio = 1.560876 = 56622.958500 / 36276.408000 (clean median ns_per_op(sefer_thp2) / clean median ns_per_op(mi), n=20) |
| replicate | sefer_cache2g | ratio = 0.892857 (kernel delta ms / total delta ms = 250 / 280) | ratio = 0.107143 (user delta ms / total delta ms = 30 / 280) | 1.000000 (asserted = 1) | ratio = 1.544214 = 56018.538500 / 36276.408000 (clean median ns_per_op(sefer_cache2g) / clean median ns_per_op(mi), n=20) |
| replicate | sefer_thp2_cache2g | ratio = 0.857143 (kernel delta ms / total delta ms = 180 / 210) | ratio = 0.142857 (user delta ms / total delta ms = 30 / 210) | 1.000000 (asserted = 1) | ratio = 1.442332 = 52322.631000 / 36276.408000 (clean median ns_per_op(sefer_thp2_cache2g) / clean median ns_per_op(mi), n=20) |
| replicate | sefer_thp2_cache2g_prefix | ratio = 0.904762 (kernel delta ms / total delta ms = 190 / 210) | ratio = 0.095238 (user delta ms / total delta ms = 20 / 210) | 1.000000 (asserted = 1) | ratio = 1.434028 = 52021.368000 / 36276.408000 (clean median ns_per_op(sefer_thp2_cache2g_prefix) / clean median ns_per_op(mi), n=20) |
| replicate | sefer_stack_b | ratio = 0.882353 (kernel delta ms / total delta ms = 150 / 170) | ratio = 0.117647 (user delta ms / total delta ms = 20 / 170) | 1.000000 (asserted = 1) | ratio = 1.389697 = 50413.226500 / 36276.408000 (clean median ns_per_op(sefer_stack_b) / clean median ns_per_op(mi), n=20) |
| replicate | mi | reference | reference | — | 1.000000 (denominator) |

WARNING: `user_ms`/`kernel_ms` are WHOLE-PROCESS counters (process CPU time from `/proc/self/stat` clock ticks), including judge init/teardown and all non-allocator process work; the shares above are NOT shares of clean-run time and no per-operation attribution is implied. The `clean ns_per_op ratio` column is the only timing scale in this report and is shown separately; the two scales are never mixed.
Format/consistency check (both runs, all diag and clean records, fail-closed in the digest): every user_ms/kernel_ms value is a non-negative multiple of 10, the expected CPU-time tick granularity of the `/proc/self/stat` process CPU-time counter — a format check, not a measurement finding.
<!-- GENERATED:P602-DIGEST:q3 END -->

<!-- GENERATED:P602-DIGEST:ranges BEGIN -->
### Ranges: min–max of the q3 kernel/user shares and the q2 faults/mi ratio over arm groups (large_dense, per run, n=5 medians; runs NEVER pooled)

Definitions (q1/q3 medians): kernel share = (med_kernel(arm)−med_kernel(mi)) / ((med_user(arm)+med_kernel(arm))−(med_user(mi)+med_kernel(mi))); user share analogous; faults/mi ratio = med faults(arm) / med faults(mi). Each range is the min–max over the named arm group WITHIN one run.

- first run:
  - five lever arms (`sefer_thp2`, `sefer_cache2g`, `sefer_thp2_cache2g`, `sefer_thp2_cache2g_prefix`, `sefer_stack_b`): kernel share 0.916667 (kernel delta ms / total delta ms = 330 / 360, arm `sefer_thp2`)–0.933333 (kernel delta ms / total delta ms = 280 / 300, arm `sefer_stack_b`); user share 0.066667 (user delta ms / total delta ms = 20 / 300, arm `sefer_stack_b`)–0.083333 (user delta ms / total delta ms = 30 / 360, arm `sefer_thp2`); faults/mi ratio 86.749214 (median faults(sefer_thp2_cache2g_prefix) / median faults(mi) = 138018 / 1591)–119.803897 (median faults(sefer_cache2g) / median faults(mi) = 190608 / 1591) (q1 medians).
  - base arms `sefer`+`sefer_control`: kernel share 0.914894 (kernel delta ms / total delta ms = 430 / 470, arm `sefer`)–0.933333 (kernel delta ms / total delta ms = 420 / 450, arm `sefer_control`); user share 0.066667 (user delta ms / total delta ms = 30 / 450, arm `sefer_control`)–0.085106 (user delta ms / total delta ms = 40 / 470, arm `sefer`); faults/mi ratio 128.491515 (median faults(sefer_control) / median faults(mi) = 204430 / 1591)–128.492143 (median faults(sefer) / median faults(mi) = 204431 / 1591) (q1 medians).
  - all seven sefer-family arms: user share 0.066667 (user delta ms / total delta ms = 30 / 450, arm `sefer_control`)–0.085106 (user delta ms / total delta ms = 40 / 470, arm `sefer`).
- replicate:
  - five lever arms (`sefer_thp2`, `sefer_cache2g`, `sefer_thp2_cache2g`, `sefer_thp2_cache2g_prefix`, `sefer_stack_b`): kernel share 0.857143 (kernel delta ms / total delta ms = 180 / 210, arm `sefer_thp2_cache2g`)–0.958333 (kernel delta ms / total delta ms = 230 / 240, arm `sefer_thp2`); user share 0.041667 (user delta ms / total delta ms = 10 / 240, arm `sefer_thp2`)–0.142857 (user delta ms / total delta ms = 30 / 210, arm `sefer_thp2_cache2g`); faults/mi ratio 86.640929 (median faults(sefer_thp2_cache2g_prefix) / median faults(mi) = 138019 / 1593)–119.653484 (median faults(sefer_cache2g) / median faults(mi) = 190608 / 1593) (q1 medians).
  - base arms `sefer`+`sefer_control`: kernel share 0.906250 (kernel delta ms / total delta ms = 290 / 320, arm `sefer`)–0.909091 (kernel delta ms / total delta ms = 300 / 330, arm `sefer_control`); user share 0.090909 (user delta ms / total delta ms = 30 / 330, arm `sefer_control`)–0.093750 (user delta ms / total delta ms = 30 / 320, arm `sefer`); faults/mi ratio 128.329567 (median faults(sefer) / median faults(mi) = 204429 / 1593)–128.332078 (median faults(sefer_control) / median faults(mi) = 204433 / 1593) (q1 medians).
  - all seven sefer-family arms: user share 0.041667 (user delta ms / total delta ms = 10 / 240, arm `sefer_thp2`)–0.142857 (user delta ms / total delta ms = 30 / 210, arm `sefer_thp2_cache2g`).

Ranges are descriptive min–max over arm groups within a single run; no interval statistics, no cross-run pooling, no causal claim.
<!-- GENERATED:P602-DIGEST:ranges END -->
