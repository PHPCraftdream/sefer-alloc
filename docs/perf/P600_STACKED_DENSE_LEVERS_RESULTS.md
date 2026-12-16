# P600 Stacked Dense Levers: Results

## Scope and provenance

Measurement-only report for the single P600 slot. Runtime code, defaults, APIs, and shipped behavior are unchanged; every result here is a **RESULT UNDER FLAG**, evaluated only for the opt-in arms of `docs/perf/P600_STACKED_DENSE_LEVERS_DESIGN.md` (preregistration), and no default change is authorized or recommended. No allocator data was altered or executed locally; the archived judge binaries were not run.

Slot identity: GitHub Actions run `49799437616`, slot commit `77708ca03995f21eb0ca77597a85ba249c04532b` (parent `9b060e98c`, the head of PR 570 at the time), dispatched manually on the one-shot branch `p604-p600-slot2-20261216` which is never merged. The recorded tree hash is `e258b2712a8a7eab6159d0f0ce0ddfddbfc81da8` and the recorded `Cargo.lock` SHA-256 is `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4` (both from the archived `source_identity.txt`, which is identical in all four scenarios). One historical note only: the first real dispatch, run `49778679415`, stopped on a record-format error and contributes no numbers to this report. Runner label `ubuntu-latest`; one job and one host per scenario; records are never pooled across hosts. Base seed `0`; per scenario, 20 clean repeats and 5 separate diagnostic repeats of the eight preregistered arms (`sefer`, `sefer_control`, `sefer_thp2`, `sefer_prefault`, `sefer_stack_a`, `sefer_stack_b`, `sefer_stack_c`, `mi`) in the ABBA order, which the reducer validates against the preregistered rotation. Only clean `ns_per_op` supplies timing; diagnostic wall time is never used.

Hosts, read from each archived `host.txt` (the manifest pins each `host.txt` byte hash; dense differs from every guard scenario, and the guard scenarios do not share a CPU either — one host per scenario, no generalization):

| Scenario | CPU | Host name | Kernel |
|---|---|---|---|
| large_dense | Intel(R) Xeon(R) Platinum 8573C | runnervm5g69j | Linux 7.0.0-1020-azure |
| large | AMD EPYC 9V74 80-Core Processor | runnervm5g69j | Linux 7.0.0-1020-azure |
| wild | Intel(R) Xeon(R) 6975P-C | ip-10-0-137-187 | Linux 7.0.0-1021-aws |
| phase | AMD EPYC 7763 64-Core Processor | runnervm5g69j | Linux 7.0.0-1020-azure |

Reducer: the **latest version from this worktree, commit `051f8283841ff034639c9b50ee2b71f7f4cea36d`** — i.e. *after* the slot run — whose only relevant change is that positive THP advice is required for the THP arms in `large_dense`/`large`/`wild`, exactly zero advice in `phase`, and `phase` prints "THP advice not exercised" for every arm. The reducer and digest SHA-256 values are pinned in `docs/perf/p600/results/manifest.json`; the reducer passes on the archived raw JSONL of all four scenarios (rc=0 each). The archived per-scenario `reducer.txt` transcripts are the **older** reducer's output collected at slot time (the `phase` transcript shows a historical FAIL, which the current reducer identifies as a workload property — `phase` never triggers THP advice — and not an arm fault); they are archived as provenance only and are **not** a numeric source for this report. The archived `commands.txt` transcripts contain absolute paths of the historical CI runner machine (e.g. `/home/runner/...`) as recorded at collection time; raw data was not modified, and no path from the machine that produced this report appears in any committed file.

Raw artifacts and reproduction: `docs/perf/p600/results/manifest.json` plus four gzip archives `docs/perf/p600/results/p600-{large_dense,large,wild,phase}.tar.gz` (each far under the 2 MiB tier; all directory files are included except the two judge binaries `vj-clean`/`vj-diag`, whose SHA-256 sidecar files are archived instead, per the policy of never storing or running measurement binaries). Digest: `docs/perf/p600/p600_results_digest.py` (`python -B -I`, stdlib only). `--selftest` verifies archives, thresholds, and determinism; `--check` regenerates and byte-compares the GENERATED block and `docs/perf/p600/P600_RESULTS_summary.csv` against the committed files; the default/`--write` mode regenerates both idempotently.

## Measurement and interpretation

Paired clean statistics: numerator arm observations divided by denominator arm observations of the same repetition, geometric mean, two-sided 95% Student-t interval on log ratios, n=20 pairs, df=19, `tcrit_975(19)`; every displayed percent-free ratio names its numerator and denominator arms inline, and the `>=5% win` criterion means the upper CI bound of the stack/sefer ratio is at most 0.95. The memory dual rule breaches iff the arm's clean median peak RSS exceeds `mi`'s clean median peak RSS by a ratio > 1.10 **and** a delta > 64 MiB (bytes compared exactly; MiB only for display). The `sefer_control`/`sefer` validity window is wholly inside [0.98, 1.02]; if not, the scenario's timing conclusion is **UNKNOWN** per preregistration. Retention is ACTIVE only when a stack's diagnostic `sefer_large_cache_used_post` exceeds the same repetition's baseline `sefer` `large_cache_config.resolved_headroom_bytes`; it is an accounting oracle, not physical residency. The additivity contrast is paired per repeat, `log(stack_a)-log(thp2)-log(prefault)+log(sefer)`, mean with a two-sided 95% t CI (n=20, df=19); it tests additivity only and asserts no cause.

### Preregistered outcomes (exact tables in the GENERATED block)

- **Control:** `large_dense` (CI [0.992947, 1.006532]) and `wild` (CI [0.989654, 1.002402]) pass; `large` (CI [0.912548, 1.012448]) and `phase` (CI [0.960762, 0.997508] — lower bound below 0.98) fall outside the window, so those two scenarios' timing conclusions are **UNKNOWN** per preregistration.
- **Dense primary (`large_dense`, timing valid):** all three stacks meet the `>=5% win` criterion against `sefer` (numerator stack, denominator `sefer`, 20/20 clean pairs): stack A upper 0.894388, stack B upper 0.844761, stack C upper 0.836428. None of the stacks reaches parity to `mi` (numerator stack, denominator `mi`): upper CIs 1.497550, 1.407350, 1.394350 — all above the 1.10 bound, so the dense gap to `mi` remains open on this host.
- **Guards (`large`, `wild`, `phase`):** every stack/sefer guard CI has upper > 1.00 — the preregistered wording for all of them is exactly **"price, remains flag"**; no failure language is implied, and the `large`/`phase` UNKNOWN control further limits interpretation.
- **Memory:** the dual rule breaches only on `large` (sparse) for `sefer_prefault` and all three stacks (e.g. stack C: ratio 1.264139, delta +353,753,088 bytes; both parts of the rule hold: 1.264139 > 1.10 and 353,753,088 > 67,108,864 bytes). No breach anywhere else; on `large_dense` the stacks sit at ratios 1.055078–1.076672 versus `mi` with deltas +107,319,296 to +149,395,456 bytes — deltas above 64 MiB but ratios at or below 1.10, so the dual rule does not breach (both parts are required).
- **Additivity:** `large_dense` mean log contrast +0.0340822543, CI [+0.0224927868, +0.0456717218]; `large` mean −0.474474985, CI [−0.531655954, −0.417294017]; `wild` mean −0.108132238, CI [−0.143306685, −0.0729577917]; `phase` mean +0.0267874441, CI [−0.00855541323, +0.0621303015] (spans 0). Positive means the ratio `sefer_stack_a*sefer/(sefer_thp2*sefer_prefault)` is above 1, i.e. stack A was observed **slower** than the multiplicative prediction from its parts in that host's data (negative means faster); no cause is asserted.
- **Mechanism oracles (diagnostic records; not timing):** prefault counters show accepted == eligible and refusals == 0 wherever the P429 diagnostic is active (`large_dense`, `large`; e.g. `large` stacks: eligible 1000–1073 per five repetitions, all accepted); `supported_kernel` is true there and `mi` is `applicable:false`. Stack C's independent P381 delta equals its P481 prefix hits (19090 on `large`), and deviations (13199) <= hits. Retention (accounting): ACTIVE for all stack reps on `large_dense`, `large`, `phase`; on `wild`, `sefer_stack_a` is UNKNOWN (`used_post <= default headroom`) while stacks B/C are ACTIVE. `phase`: THP advice not exercised for every arm (workload property). P481 deltas are nonnegative for every stack record in every scenario (minimum 0).

## Coverage and limits

Covered: clean full-round `ns_per_op`, clean integer-byte peak RSS, the preregistered criteria, the additivity contrast, and the per-arm mechanism oracles above, all from the archived raw JSONL validated by the strict reducer. Not covered and not claimed: causality or fault/root-cause attribution; default-path behavior (results exist only under flags); physical page residency (retention is accounting); single-host generalization (one host per scenario, and the four CPUs are not comparable); scenarios with UNKNOWN control (`large`, `phase`) have no timing conclusion beyond "UNKNOWN"; the first dispatch `49778679415` contributes nothing; kernel THP support and runner variance remain risks. `sefer` remains faster than `mi` on the dense cell (numerator `mi`, denominator `sefer`, CI [0.593311, 0.611459] on `large_dense`), so item 162 of `docs/perf/OPEN_ITEMS.md` stays OPEN; a round 2 without prefault (`sefer_cache2g`, `sefer_thp2_cache2g`, plus prefix; design separate) is the next trigger. No default change follows.

<!-- BEGIN P600 GENERATED: do not edit -->
## Generated measurement results

All ratios below are paired `ns_per_op` log-ratio statistics: numerator arm observations divided by denominator arm observations of the same repetition, geometric mean with a two-sided 95% Student-t interval on log ratios, n=20 clean pairs, df=19, unless stated otherwise. Diagnostic wall time is never used. `peak_rss` is the clean integer-byte median per arm; `delta` is numerator median bytes minus `mi` median bytes for the same scenario and host.

### Clean full-round paired log-ratio Student-t 95% CIs (n=20, df=19)

| Scenario | Numerator arm | Denominator arm | Geomean ratio | CI95 | Median ratio | n | df | tcrit |
|---|---|---|---:|---:|---:|---:|---:|---:|
| large_dense | sefer | sefer | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |
| large_dense | sefer_control | sefer | 0.999716414 | [0.992947139, 1.006531837] | 0.999288487 | 20 | 19 | 2.093024054 |
| large_dense | sefer_thp2 | sefer | 0.920599230 | [0.910827395, 0.930475902] | 0.919773598 | 20 | 19 | 2.093024054 |
| large_dense | sefer_prefault | sefer | 0.931346821 | [0.924772791, 0.937967586] | 0.932677823 | 20 | 19 | 2.093024054 |
| large_dense | sefer_stack_a | sefer | 0.887122877 | [0.879916582, 0.894388190] | 0.885468657 | 20 | 19 | 2.093024054 |
| large_dense | sefer_stack_b | sefer | 0.831242910 | [0.817941129, 0.844761011] | 0.827754546 | 20 | 19 | 2.093024054 |
| large_dense | sefer_stack_c | sefer | 0.826835750 | [0.817353078, 0.836428436] | 0.827164084 | 20 | 19 | 2.093024054 |
| large_dense | mi | sefer | 0.602316756 | [0.593311285, 0.611458915] | 0.603066591 | 20 | 19 | 2.093024054 |
| large_dense | sefer | mi | 1.660255987 | [1.635432856, 1.685455891] | 1.658192080 | 20 | 19 | 2.093024054 |
| large_dense | sefer_control | mi | 1.659785161 | [1.632064834, 1.687976313] | 1.654494714 | 20 | 19 | 2.093024054 |
| large_dense | sefer_thp2 | mi | 1.528430382 | [1.499115424, 1.558318590] | 1.520933415 | 20 | 19 | 2.093024054 |
| large_dense | sefer_prefault | mi | 1.546274136 | [1.520698421, 1.572279993] | 1.542069580 | 20 | 19 | 2.093024054 |
| large_dense | sefer_stack_a | mi | 1.472851067 | [1.448559583, 1.497549905] | 1.475106553 | 20 | 19 | 2.093024054 |
| large_dense | sefer_stack_b | mi | 1.380076018 | [1.353330834, 1.407349753] | 1.363634346 | 20 | 19 | 2.093024054 |
| large_dense | sefer_stack_c | mi | 1.372759003 | [1.351501939, 1.394350409] | 1.361676070 | 20 | 19 | 2.093024054 |
| large_dense | mi | mi | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |
| large | sefer | sefer | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |
| large | sefer_control | sefer | 0.961201053 | [0.912547650, 1.012448463] | 1.000666560 | 20 | 19 | 2.093024054 |
| large | sefer_thp2 | sefer | 1.083477974 | [1.026846417, 1.143232816] | 1.122088738 | 20 | 19 | 2.093024054 |
| large | sefer_prefault | sefer | 5.930010894 | [5.532092376, 6.356551340] | 6.109307427 | 20 | 19 | 2.093024054 |
| large | sefer_stack_a | sefer | 3.997732313 | [3.727391644, 4.287680279] | 4.141069662 | 20 | 19 | 2.093024054 |
| large | sefer_stack_b | sefer | 3.343068372 | [3.127117832, 3.573931888] | 3.459842256 | 20 | 19 | 2.093024054 |
| large | sefer_stack_c | sefer | 3.355778379 | [3.137566588, 3.589166386] | 3.506636458 | 20 | 19 | 2.093024054 |
| large | mi | sefer | 1.392097278 | [1.332942460, 1.453877335] | 1.403781109 | 20 | 19 | 2.093024054 |
| large | sefer | mi | 0.718340604 | [0.687815936, 0.750219931] | 0.712362051 | 20 | 19 | 2.093024054 |
| large | sefer_control | mi | 0.690469746 | [0.651590304, 0.731669067] | 0.694434270 | 20 | 19 | 2.093024054 |
| large | sefer_thp2 | mi | 0.778306223 | [0.733233817, 0.826149262] | 0.795386630 | 20 | 19 | 2.093024054 |
| large | sefer_prefault | mi | 4.259767610 | [4.006543178, 4.528996516] | 4.269444526 | 20 | 19 | 2.093024054 |
| large | sefer_stack_a | mi | 2.871733446 | [2.693936942, 3.061264299] | 2.813904272 | 20 | 19 | 2.093024054 |
| large | sefer_stack_b | mi | 2.401461755 | [2.271224116, 2.539167544] | 2.445938106 | 20 | 19 | 2.093024054 |
| large | sefer_stack_c | mi | 2.410591869 | [2.281865356, 2.546580212] | 2.454144044 | 20 | 19 | 2.093024054 |
| large | mi | mi | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |
| wild | sefer | sefer | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |
| wild | sefer_control | sefer | 0.996007520 | [0.989653624, 1.002402211] | 0.996712358 | 20 | 19 | 2.093024054 |
| wild | sefer_thp2 | sefer | 1.037566769 | [1.029306030, 1.045893805] | 1.041598742 | 20 | 19 | 2.093024054 |
| wild | sefer_prefault | sefer | 1.391117218 | [1.338497407, 1.445805650] | 1.366823261 | 20 | 19 | 2.093024054 |
| wild | sefer_stack_a | sefer | 1.295443705 | [1.278529475, 1.312581702] | 1.296066015 | 20 | 19 | 2.093024054 |
| wild | sefer_stack_b | sefer | 1.263828452 | [1.248914854, 1.278920138] | 1.257489625 | 20 | 19 | 2.093024054 |
| wild | sefer_stack_c | sefer | 1.281268581 | [1.263117417, 1.299680580] | 1.276178496 | 20 | 19 | 2.093024054 |
| wild | mi | sefer | 0.985567511 | [0.949798667, 1.022683388] | 0.969872533 | 20 | 19 | 2.093024054 |
| wild | sefer | mi | 1.014643836 | [0.977819735, 1.052854710] | 1.031067151 | 20 | 19 | 2.093024054 |
| wild | sefer_control | mi | 1.010592891 | [0.975658360, 1.046778292] | 1.027999682 | 20 | 19 | 2.093024054 |
| wild | sefer_thp2 | mi | 1.052760726 | [1.016720467, 1.090078524] | 1.069939605 | 20 | 19 | 2.093024054 |
| wild | sefer_prefault | mi | 1.411488510 | [1.341085250, 1.485587746] | 1.405918410 | 20 | 19 | 2.093024054 |
| wild | sefer_stack_a | mi | 1.314413970 | [1.272935415, 1.357244103] | 1.331331613 | 20 | 19 | 2.093024054 |
| wild | sefer_stack_b | mi | 1.282335749 | [1.243139671, 1.322767675] | 1.301453781 | 20 | 19 | 2.093024054 |
| wild | sefer_stack_c | mi | 1.300031268 | [1.260350464, 1.340961379] | 1.310400308 | 20 | 19 | 2.093024054 |
| wild | mi | mi | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |
| phase | sefer | sefer | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |
| phase | sefer_control | sefer | 0.978962725 | [0.960761779, 0.997508475] | 0.994040551 | 20 | 19 | 2.093024054 |
| phase | sefer_thp2 | sefer | 0.981136185 | [0.958867527, 1.003922009] | 0.993176519 | 20 | 19 | 2.093024054 |
| phase | sefer_prefault | sefer | 1.223850928 | [1.198226006, 1.250023857] | 1.239796342 | 20 | 19 | 2.093024054 |
| phase | sefer_stack_a | sefer | 1.233364528 | [1.197980218, 1.269793973] | 1.227314377 | 20 | 19 | 2.093024054 |
| phase | sefer_stack_b | sefer | 1.204164023 | [1.185134908, 1.223498680] | 1.221646933 | 20 | 19 | 2.093024054 |
| phase | sefer_stack_c | sefer | 1.202141332 | [1.177697527, 1.227092482] | 1.217315044 | 20 | 19 | 2.093024054 |
| phase | mi | sefer | 0.890143805 | [0.870343977, 0.910394067] | 0.898082179 | 20 | 19 | 2.093024054 |
| phase | sefer | mi | 1.123413986 | [1.098425436, 1.148971012] | 1.113512517 | 20 | 19 | 2.093024054 |
| phase | sefer_control | mi | 1.099780417 | [1.089271149, 1.110391078] | 1.101032750 | 20 | 19 | 2.093024054 |
| phase | sefer_thp2 | mi | 1.102222113 | [1.086029936, 1.118655707] | 1.102490024 | 20 | 19 | 2.093024054 |
| phase | sefer_prefault | mi | 1.374891250 | [1.352571771, 1.397579034] | 1.362284297 | 20 | 19 | 2.093024054 |
| phase | sefer_stack_a | mi | 1.385578961 | [1.350038876, 1.422054648] | 1.370724882 | 20 | 19 | 2.093024054 |
| phase | sefer_stack_b | mi | 1.352774705 | [1.336188402, 1.369566897] | 1.351480452 | 20 | 19 | 2.093024054 |
| phase | sefer_stack_c | mi | 1.350502386 | [1.338386496, 1.362727956] | 1.351491790 | 20 | 19 | 2.093024054 |
| phase | mi | mi | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |

### Preregistered verdicts (evaluated per criterion; criteria are independent)

| Scenario | Criterion | Verdict |
|---|---|---|
| large_dense | sefer_control/sefer in [0.98,1.02] | PASS |
| large_dense | sefer_stack_a/mi parity upper<=1.10 | NO |
| large_dense | sefer_stack_a/sefer >=5% win upper<=0.95 | PASS |
| large_dense | sefer_stack_b/mi parity upper<=1.10 | NO |
| large_dense | sefer_stack_b/sefer >=5% win upper<=0.95 | PASS |
| large_dense | sefer_stack_c/mi parity upper<=1.10 | NO |
| large_dense | sefer_stack_c/sefer >=5% win upper<=0.95 | PASS |
| large_dense | sefer_thp2/sefer guard upper<=1.00 | within guard |
| large_dense | sefer_prefault/sefer guard upper<=1.00 | within guard |
| large_dense | sefer_stack_a/sefer guard upper<=1.00 | within guard |
| large_dense | sefer_stack_b/sefer guard upper<=1.00 | within guard |
| large_dense | sefer_stack_c/sefer guard upper<=1.00 | within guard |
| large_dense | mi/sefer guard upper<=1.00 | within guard |
| large | sefer_control/sefer in [0.98,1.02] | UNKNOWN |
| large | sefer_stack_a/mi parity upper<=1.10 | NO |
| large | sefer_stack_a/sefer >=5% win upper<=0.95 | NO |
| large | sefer_stack_b/mi parity upper<=1.10 | NO |
| large | sefer_stack_b/sefer >=5% win upper<=0.95 | NO |
| large | sefer_stack_c/mi parity upper<=1.10 | NO |
| large | sefer_stack_c/sefer >=5% win upper<=0.95 | NO |
| large | sefer_thp2/sefer guard upper<=1.00 | price, remains flag |
| large | sefer_prefault/sefer guard upper<=1.00 | price, remains flag |
| large | sefer_stack_a/sefer guard upper<=1.00 | price, remains flag |
| large | sefer_stack_b/sefer guard upper<=1.00 | price, remains flag |
| large | sefer_stack_c/sefer guard upper<=1.00 | price, remains flag |
| large | mi/sefer guard upper<=1.00 | price, remains flag |
| wild | sefer_control/sefer in [0.98,1.02] | PASS |
| wild | sefer_stack_a/mi parity upper<=1.10 | NO |
| wild | sefer_stack_a/sefer >=5% win upper<=0.95 | NO |
| wild | sefer_stack_b/mi parity upper<=1.10 | NO |
| wild | sefer_stack_b/sefer >=5% win upper<=0.95 | NO |
| wild | sefer_stack_c/mi parity upper<=1.10 | NO |
| wild | sefer_stack_c/sefer >=5% win upper<=0.95 | NO |
| wild | sefer_thp2/sefer guard upper<=1.00 | price, remains flag |
| wild | sefer_prefault/sefer guard upper<=1.00 | price, remains flag |
| wild | sefer_stack_a/sefer guard upper<=1.00 | price, remains flag |
| wild | sefer_stack_b/sefer guard upper<=1.00 | price, remains flag |
| wild | sefer_stack_c/sefer guard upper<=1.00 | price, remains flag |
| wild | mi/sefer guard upper<=1.00 | price, remains flag |
| phase | sefer_control/sefer in [0.98,1.02] | UNKNOWN |
| phase | sefer_stack_a/mi parity upper<=1.10 | NO |
| phase | sefer_stack_a/sefer >=5% win upper<=0.95 | NO |
| phase | sefer_stack_b/mi parity upper<=1.10 | NO |
| phase | sefer_stack_b/sefer >=5% win upper<=0.95 | NO |
| phase | sefer_stack_c/mi parity upper<=1.10 | NO |
| phase | sefer_stack_c/sefer >=5% win upper<=0.95 | NO |
| phase | sefer_thp2/sefer guard upper<=1.00 | price, remains flag |
| phase | sefer_prefault/sefer guard upper<=1.00 | price, remains flag |
| phase | sefer_stack_a/sefer guard upper<=1.00 | price, remains flag |
| phase | sefer_stack_b/sefer guard upper<=1.00 | price, remains flag |
| phase | sefer_stack_c/sefer guard upper<=1.00 | price, remains flag |
| phase | mi/sefer guard upper<=1.00 | within guard |

### Clean median peak RSS and the preregistered memory dual rule (breach iff ratio > 1.10 AND delta > 64 MiB; ratio = arm median bytes / mi median bytes; delta = arm median bytes - mi median bytes)

| Scenario | Arm | Median peak RSS bytes | Median peak RSS MiB | Ratio vs mi | Delta bytes | Delta MiB | Breach |
|---|---|---:|---:|---:|---:|---:|---|
| large_dense | sefer | 2055802880.0 | 1960.566406250 | 1.055068387 | 107300864.0 | 102.330078125 | False |
| large_dense | sefer_control | 2055825408.0 | 1960.587890625 | 1.055079949 | 107323392.0 | 102.351562500 | False |
| large_dense | sefer_thp2 | 2055829504.0 | 1960.591796875 | 1.055082051 | 107327488.0 | 102.355468750 | False |
| large_dense | sefer_prefault | 2055763968.0 | 1960.529296875 | 1.055048417 | 107261952.0 | 102.292968750 | False |
| large_dense | sefer_stack_a | 2055821312.0 | 1960.583984375 | 1.055077847 | 107319296.0 | 102.347656250 | False |
| large_dense | sefer_stack_b | 2097897472.0 | 2000.710937500 | 1.076671954 | 149395456.0 | 142.474609375 | False |
| large_dense | sefer_stack_c | 2084218880.0 | 1987.666015625 | 1.069651898 | 135716864.0 | 129.429687500 | False |
| large_dense | mi | 1948502016.0 | 1858.236328125 | 1.000000000 | 0.0 | 0.000000000 | False |
| large | sefer | 547172352.0 | 521.824218750 | 0.408559794 | -792098816.0 | -755.404296875 | False |
| large | sefer_control | 547137536.0 | 521.791015625 | 0.408533797 | -792133632.0 | -755.437500000 | False |
| large | sefer_thp2 | 695887872.0 | 663.650390625 | 0.519601921 | -643383296.0 | -613.578125000 | False |
| large | sefer_prefault | 1654142976.0 | 1577.513671875 | 1.235106837 | 314871808.0 | 300.285156250 | True |
| large | sefer_stack_a | 1654185984.0 | 1577.554687500 | 1.235138950 | 314914816.0 | 300.326171875 | True |
| large | sefer_stack_b | 1691019264.0 | 1612.681640625 | 1.262641431 | 351748096.0 | 335.453125000 | True |
| large | sefer_stack_c | 1693024256.0 | 1614.593750000 | 1.264138508 | 353753088.0 | 337.365234375 | True |
| large | mi | 1339271168.0 | 1277.228515625 | 1.000000000 | 0.0 | 0.000000000 | False |
| wild | sefer | 119414784.0 | 113.882812500 | 0.268689317 | -325019648.0 | -309.962890625 | False |
| wild | sefer_control | 119367680.0 | 113.837890625 | 0.268583331 | -325066752.0 | -310.007812500 | False |
| wild | sefer_thp2 | 178049024.0 | 169.800781250 | 0.400619329 | -266385408.0 | -254.044921875 | False |
| wild | sefer_prefault | 365740032.0 | 348.796875000 | 0.822933611 | -78694400.0 | -75.048828125 | False |
| wild | sefer_stack_a | 365754368.0 | 348.810546875 | 0.822965868 | -78680064.0 | -75.035156250 | False |
| wild | sefer_stack_b | 365668352.0 | 348.728515625 | 0.822772327 | -78766080.0 | -75.117187500 | False |
| wild | sefer_stack_c | 368674816.0 | 351.595703125 | 0.829537024 | -75759616.0 | -72.250000000 | False |
| wild | mi | 444434432.0 | 423.845703125 | 1.000000000 | 0.0 | 0.000000000 | False |
| phase | sefer | 310571008.0 | 296.183593750 | 0.541708938 | -262746112.0 | -250.574218750 | False |
| phase | sefer_control | 310632448.0 | 296.242187500 | 0.541816103 | -262684672.0 | -250.515625000 | False |
| phase | sefer_thp2 | 310624256.0 | 296.234375000 | 0.541801815 | -262692864.0 | -250.523437500 | False |
| phase | sefer_prefault | 491536384.0 | 468.765625000 | 0.857355148 | -81780736.0 | -77.992187500 | False |
| phase | sefer_stack_a | 491554816.0 | 468.783203125 | 0.857387297 | -81762304.0 | -77.974609375 | False |
| phase | sefer_stack_b | 491532288.0 | 468.761718750 | 0.857348003 | -81784832.0 | -77.996093750 | False |
| phase | sefer_stack_c | 490283008.0 | 467.570312500 | 0.855168965 | -83034112.0 | -79.187500000 | False |
| phase | mi | 573317120.0 | 546.757812500 | 1.000000000 | 0.0 | 0.000000000 | False |

### Additivity contrast: paired per-repeat log(stack_a)-log(thp2)-log(prefault)+log(sefer), mean and two-sided 95% t CI (n=20, df=19); per-repeat values are in the CSV

| Scenario | Mean log contrast | CI95 | n | df | tcrit |
|---|---:|---:|---:|---:|---:|
| large_dense | 0.034082254 | [0.022492787, 0.045671722] | 20 | 19 | 2.093024054 |
| large | -0.474474985 | [-0.531655954, -0.417294017] | 20 | 19 | 2.093024054 |
| wild | -0.108132238 | [-0.143306685, -0.072957792] | 20 | 19 | 2.093024054 |
| phase | 0.026787444 | [-0.008555413, 0.062130301] | 20 | 19 | 2.093024054 |

### Per-arm mechanism oracles (diagnostic records; counters are 5-repetition sums; retention is accounting, not physical residency; phase never triggers THP advice, so its THP arms print "not exercised")

| Scenario | Arm | Retention (5 reps) | prefault eligible/accepted/refusals | prefix hits/deviations | P381 hits sum | supported_kernel | THP advised delta sum (5 reps) | p481 min |
|---|---|---|---|---|---:|---|---|---:|
| large_dense | sefer | N/A | 0/0/0 | 0/0 | 19017 | True | N/A | N/A |
| large_dense | sefer_control | N/A | 0/0/0 | 0/0 | 19017 | True | N/A | N/A |
| large_dense | sefer_thp2 | N/A | 0/0/0 | 0/0 | 19017 | True | 8684306432 | N/A |
| large_dense | sefer_prefault | N/A | 1073/1073/0 | 0/0 | 19017 | True | N/A | N/A |
| large_dense | sefer_stack_a | ACTIVE,ACTIVE,ACTIVE,ACTIVE,ACTIVE | 1073/1073/0 | 0/0 | 19017 | True | 8684306432 | 0 |
| large_dense | sefer_stack_b | ACTIVE,ACTIVE,ACTIVE,ACTIVE,ACTIVE | 1007/1007/0 | 0/0 | 19083 | True | 7631536128 | 0 |
| large_dense | sefer_stack_c | ACTIVE,ACTIVE,ACTIVE,ACTIVE,ACTIVE | 1000/1000/0 | 19090/13199 | 19090 | True | 7539261440 | 0 |
| large_dense | mi | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| large | sefer | N/A | 0/0/0 | 0/0 | 19017 | True | N/A | N/A |
| large | sefer_control | N/A | 0/0/0 | 0/0 | 19017 | True | N/A | N/A |
| large | sefer_thp2 | N/A | 0/0/0 | 0/0 | 19017 | True | 8684306432 | N/A |
| large | sefer_prefault | N/A | 1073/1073/0 | 0/0 | 19017 | True | N/A | N/A |
| large | sefer_stack_a | ACTIVE,ACTIVE,ACTIVE,ACTIVE,ACTIVE | 1073/1073/0 | 0/0 | 19017 | True | 8684306432 | 0 |
| large | sefer_stack_b | ACTIVE,ACTIVE,ACTIVE,ACTIVE,ACTIVE | 1007/1007/0 | 0/0 | 19083 | True | 7631536128 | 0 |
| large | sefer_stack_c | ACTIVE,ACTIVE,ACTIVE,ACTIVE,ACTIVE | 1000/1000/0 | 19090/13199 | 19090 | True | 7539261440 | 0 |
| large | mi | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| wild | sefer | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| wild | sefer_control | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| wild | sefer_thp2 | N/A | N/A | N/A | N/A | N/A | 371195904 | N/A |
| wild | sefer_prefault | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| wild | sefer_stack_a | UNKNOWN,UNKNOWN,UNKNOWN,UNKNOWN,UNKNOWN | N/A | N/A | N/A | N/A | 371195904 | 0 |
| wild | sefer_stack_b | ACTIVE,ACTIVE,ACTIVE,ACTIVE,ACTIVE | N/A | N/A | N/A | N/A | 371195904 | 0 |
| wild | sefer_stack_c | ACTIVE,ACTIVE,ACTIVE,ACTIVE,ACTIVE | N/A | N/A | N/A | N/A | 371195904 | 0 |
| wild | mi | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| phase | sefer | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| phase | sefer_control | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| phase | sefer_thp2 | N/A | N/A | N/A | N/A | N/A | 0 | N/A |
| phase | sefer_prefault | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| phase | sefer_stack_a | ACTIVE,ACTIVE,ACTIVE,ACTIVE,ACTIVE | N/A | N/A | N/A | N/A | 0 | 0 |
| phase | sefer_stack_b | ACTIVE,ACTIVE,ACTIVE,ACTIVE,ACTIVE | N/A | N/A | N/A | N/A | 0 | 0 |
| phase | sefer_stack_c | ACTIVE,ACTIVE,ACTIVE,ACTIVE,ACTIVE | N/A | N/A | N/A | N/A | 0 | 0 |
| phase | mi | N/A | N/A | N/A | N/A | N/A | N/A | N/A |

THP advice not exercised (reducer output, verbatim):
- phase: THP advice not exercised in this scenario for every arm.

### Strict reducer verdict lines (verbatim, mechanism record dumps omitted; the full diagnostic records are in the archives)


#### large_dense (host=runnervm5g69j; cpu=INTEL(R) XEON(R) PLATINUM 8573C; kernel=Linux 7.0.0-1020-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05))
```text
scenario=large_dense host=host=runnervm5g69j; cpu=INTEL(R) XEON(R) PLATINUM 8573C; kernel=Linux 7.0.0-1020-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); clean=20, diag=5; diagnostic wall time NOT USED
control CI=[0.992947,1.006532] in [0.98,1.02]: PASS
sefer_stack_a vs mi parity upper<=1.10: NO CI=[1.448560,1.497550]
sefer_stack_a vs sefer >=5% win upper<=0.95: PASS CI=[0.879917,0.894388]
sefer_stack_b vs mi parity upper<=1.10: NO CI=[1.353331,1.407350]
sefer_stack_b vs sefer >=5% win upper<=0.95: PASS CI=[0.817941,0.844761]
sefer_stack_c vs mi parity upper<=1.10: NO CI=[1.351502,1.394350]
sefer_stack_c vs sefer >=5% win upper<=0.95: PASS CI=[0.817353,0.836428]
large_dense sefer_thp2/sefer upper<=1.00: within guard CI=[0.910827,0.930476]
large_dense sefer_prefault/sefer upper<=1.00: within guard CI=[0.924773,0.937968]
large_dense sefer_stack_a/sefer upper<=1.00: within guard CI=[0.879917,0.894388]
large_dense sefer_stack_b/sefer upper<=1.00: within guard CI=[0.817941,0.844761]
large_dense sefer_stack_c/sefer upper<=1.00: within guard CI=[0.817353,0.836428]
large_dense mi/sefer upper<=1.00: within guard CI=[0.593311,0.611459]
memory sefer/mi median peak_rss: ratio=1.055068, delta_bytes=107300864.0, breach=False
memory sefer_control/mi median peak_rss: ratio=1.055080, delta_bytes=107323392.0, breach=False
memory sefer_thp2/mi median peak_rss: ratio=1.055082, delta_bytes=107327488.0, breach=False
memory sefer_prefault/mi median peak_rss: ratio=1.055048, delta_bytes=107261952.0, breach=False
memory sefer_stack_a/mi median peak_rss: ratio=1.055078, delta_bytes=107319296.0, breach=False
memory sefer_stack_b/mi median peak_rss: ratio=1.076672, delta_bytes=149395456.0, breach=False
memory sefer_stack_c/mi median peak_rss: ratio=1.069652, delta_bytes=135716864.0, breach=False
memory mi/mi median peak_rss: ratio=1.000000, delta_bytes=0.0, breach=False
additivity log(stack_a)-log(thp2)-log(prefault)+log(sefer): contrasts=[-0.036111466907449596, -0.009375406170574863, 0.0574524172284665, 0.07911317296556675, 0.028650673473167743, 0.036480789027791616, 0.03158756559654208, 0.053938168737007075, 0.052855497591792755, 0.05526440857055803, 0.04661659200778523, 0.03780803006663014, 0.03188610657693758, 0.006191958987391999, 0.032168625806738405, 0.04091036763319167, 0.03440054386950209, 0.03610891747175238, 0.03027769012492776, 0.035420433109562666] mean=0.0340822543 95% CI=[0.0224927868,0.0456717218]
RESULT UNDER FLAG; no default change

```

#### large (host=runnervm5g69j; cpu=AMD EPYC 9V74 80-Core Processor; kernel=Linux 7.0.0-1020-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05))
```text
scenario=large host=host=runnervm5g69j; cpu=AMD EPYC 9V74 80-Core Processor; kernel=Linux 7.0.0-1020-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); clean=20, diag=5; diagnostic wall time NOT USED
control CI=[0.912548,1.012448] in [0.98,1.02]: UNKNOWN
sefer_stack_a vs mi parity upper<=1.10: NO CI=[2.693937,3.061264]
sefer_stack_a vs sefer >=5% win upper<=0.95: NO CI=[3.727392,4.287680]
sefer_stack_b vs mi parity upper<=1.10: NO CI=[2.271224,2.539168]
sefer_stack_b vs sefer >=5% win upper<=0.95: NO CI=[3.127118,3.573932]
sefer_stack_c vs mi parity upper<=1.10: NO CI=[2.281865,2.546580]
sefer_stack_c vs sefer >=5% win upper<=0.95: NO CI=[3.137567,3.589166]
large sefer_thp2/sefer upper<=1.00: price, remains flag CI=[1.026846,1.143233]
large sefer_prefault/sefer upper<=1.00: price, remains flag CI=[5.532092,6.356551]
large sefer_stack_a/sefer upper<=1.00: price, remains flag CI=[3.727392,4.287680]
large sefer_stack_b/sefer upper<=1.00: price, remains flag CI=[3.127118,3.573932]
large sefer_stack_c/sefer upper<=1.00: price, remains flag CI=[3.137567,3.589166]
large mi/sefer upper<=1.00: price, remains flag CI=[1.332942,1.453877]
memory sefer/mi median peak_rss: ratio=0.408560, delta_bytes=-792098816.0, breach=False
memory sefer_control/mi median peak_rss: ratio=0.408534, delta_bytes=-792133632.0, breach=False
memory sefer_thp2/mi median peak_rss: ratio=0.519602, delta_bytes=-643383296.0, breach=False
memory sefer_prefault/mi median peak_rss: ratio=1.235107, delta_bytes=314871808.0, breach=True
memory sefer_stack_a/mi median peak_rss: ratio=1.235139, delta_bytes=314914816.0, breach=True
memory sefer_stack_b/mi median peak_rss: ratio=1.262641, delta_bytes=351748096.0, breach=True
memory sefer_stack_c/mi median peak_rss: ratio=1.264139, delta_bytes=353753088.0, breach=True
memory mi/mi median peak_rss: ratio=1.000000, delta_bytes=0.0, breach=False
additivity log(stack_a)-log(thp2)-log(prefault)+log(sefer): contrasts=[-0.4290569347950228, -0.5110104380725655, -0.07202426042336185, -0.30132938810194076, -0.6016684132961814, -0.43087304566058116, -0.41745835383731134, -0.5401765191971766, -0.5855779205704348, -0.3913914237253202, -0.44156595290685985, -0.46878195946468537, -0.5661185009701519, -0.5743680964678308, -0.5987381319017064, -0.5351165755583054, -0.4949514727275517, -0.514573005251405, -0.5244236463071026, -0.4902956643600742] mean=-0.474474985 95% CI=[-0.531655954,-0.417294017]
RESULT UNDER FLAG; no default change

```

#### wild (host=ip-10-0-137-187; cpu=Intel(R) Xeon(R) 6975P-C; kernel=Linux 7.0.0-1021-aws; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05))
```text
scenario=wild host=host=ip-10-0-137-187; cpu=Intel(R) Xeon(R) 6975P-C; kernel=Linux 7.0.0-1021-aws; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); clean=20, diag=5; diagnostic wall time NOT USED
control CI=[0.989654,1.002402] in [0.98,1.02]: PASS
sefer_stack_a vs mi parity upper<=1.10: NO CI=[1.272935,1.357244]
sefer_stack_a vs sefer >=5% win upper<=0.95: NO CI=[1.278529,1.312582]
sefer_stack_b vs mi parity upper<=1.10: NO CI=[1.243140,1.322768]
sefer_stack_b vs sefer >=5% win upper<=0.95: NO CI=[1.248915,1.278920]
sefer_stack_c vs mi parity upper<=1.10: NO CI=[1.260350,1.340961]
sefer_stack_c vs sefer >=5% win upper<=0.95: NO CI=[1.263117,1.299681]
wild sefer_thp2/sefer upper<=1.00: price, remains flag CI=[1.029306,1.045894]
wild sefer_prefault/sefer upper<=1.00: price, remains flag CI=[1.338497,1.445806]
wild sefer_stack_a/sefer upper<=1.00: price, remains flag CI=[1.278529,1.312582]
wild sefer_stack_b/sefer upper<=1.00: price, remains flag CI=[1.248915,1.278920]
wild sefer_stack_c/sefer upper<=1.00: price, remains flag CI=[1.263117,1.299681]
wild mi/sefer upper<=1.00: price, remains flag CI=[0.949799,1.022683]
memory sefer/mi median peak_rss: ratio=0.268689, delta_bytes=-325019648.0, breach=False
memory sefer_control/mi median peak_rss: ratio=0.268583, delta_bytes=-325066752.0, breach=False
memory sefer_thp2/mi median peak_rss: ratio=0.400619, delta_bytes=-266385408.0, breach=False
memory sefer_prefault/mi median peak_rss: ratio=0.822934, delta_bytes=-78694400.0, breach=False
memory sefer_stack_a/mi median peak_rss: ratio=0.822966, delta_bytes=-78680064.0, breach=False
memory sefer_stack_b/mi median peak_rss: ratio=0.822772, delta_bytes=-78766080.0, breach=False
memory sefer_stack_c/mi median peak_rss: ratio=0.829537, delta_bytes=-75759616.0, breach=False
memory mi/mi median peak_rss: ratio=1.000000, delta_bytes=0.0, breach=False
additivity log(stack_a)-log(thp2)-log(prefault)+log(sefer): contrasts=[-0.14292649530455526, -0.07867207005073462, -0.11451344788143203, -0.09883974598767464, -0.09819722274959553, -0.07361431615705927, -0.08641047150783754, -0.0625434163797487, -0.12014115932947167, -0.04022118765975824, -0.05385980054571782, -0.09989653043282543, -0.07690968301237433, -0.08187042230891128, -0.08361535363835859, -0.11410371490807947, -0.1423693444423293, -0.40719728289633794, -0.1022513437707695, -0.08449175613961435] mean=-0.108132238 95% CI=[-0.143306685,-0.0729577917]
RESULT UNDER FLAG; no default change

```

#### phase (host=runnervm5g69j; cpu=AMD EPYC 7763 64-Core Processor; kernel=Linux 7.0.0-1020-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05))
```text
scenario=phase host=host=runnervm5g69j; cpu=AMD EPYC 7763 64-Core Processor; kernel=Linux 7.0.0-1020-azure; rustc=rustc 1.100.1 (20ddd0171 2026-11-25); cargo=cargo 1.100.1 (3acc79c0c 2026-11-05); clean=20, diag=5; diagnostic wall time NOT USED
control CI=[0.960762,0.997508] in [0.98,1.02]: UNKNOWN
sefer_stack_a vs mi parity upper<=1.10: NO CI=[1.350039,1.422055]
sefer_stack_a vs sefer >=5% win upper<=0.95: NO CI=[1.197980,1.269794]
sefer_stack_b vs mi parity upper<=1.10: NO CI=[1.336188,1.369567]
sefer_stack_b vs sefer >=5% win upper<=0.95: NO CI=[1.185135,1.223499]
sefer_stack_c vs mi parity upper<=1.10: NO CI=[1.338386,1.362728]
sefer_stack_c vs sefer >=5% win upper<=0.95: NO CI=[1.177698,1.227092]
phase sefer_thp2/sefer upper<=1.00: price, remains flag CI=[0.958868,1.003922]
phase sefer_prefault/sefer upper<=1.00: price, remains flag CI=[1.198226,1.250024]
phase sefer_stack_a/sefer upper<=1.00: price, remains flag CI=[1.197980,1.269794]
phase sefer_stack_b/sefer upper<=1.00: price, remains flag CI=[1.185135,1.223499]
phase sefer_stack_c/sefer upper<=1.00: price, remains flag CI=[1.177698,1.227092]
phase mi/sefer upper<=1.00: within guard CI=[0.870344,0.910394]
memory sefer/mi median peak_rss: ratio=0.541709, delta_bytes=-262746112.0, breach=False
memory sefer_control/mi median peak_rss: ratio=0.541816, delta_bytes=-262684672.0, breach=False
memory sefer_thp2/mi median peak_rss: ratio=0.541802, delta_bytes=-262692864.0, breach=False
memory sefer_prefault/mi median peak_rss: ratio=0.857355, delta_bytes=-81780736.0, breach=False
memory sefer_stack_a/mi median peak_rss: ratio=0.857387, delta_bytes=-81762304.0, breach=False
memory sefer_stack_b/mi median peak_rss: ratio=0.857348, delta_bytes=-81784832.0, breach=False
memory sefer_stack_c/mi median peak_rss: ratio=0.855169, delta_bytes=-83034112.0, breach=False
memory mi/mi median peak_rss: ratio=1.000000, delta_bytes=0.0, breach=False
additivity log(stack_a)-log(thp2)-log(prefault)+log(sefer): contrasts=[0.002418789008486577, 0.12227787555458525, 0.02290223149503401, 0.24500306343716405, 0.030794507130737614, 0.008130436575684463, 0.03463695554636059, 0.07090676509092786, 0.11814319940793894, -0.1084883043675271, 0.05327098605613667, -0.012878791396323308, 0.038214437330874595, 0.0294816819278787, -0.056094048143189745, -0.01551015070168571, 0.02599337635655008, -0.06845881022502587, -0.010576692605034133, 0.005581374764567215] mean=0.0267874441 95% CI=[-0.00855541323,0.0621303015]
THP advice not exercised in this scenario: arm=sefer
THP advice not exercised in this scenario: arm=sefer_control
THP advice not exercised in this scenario: arm=sefer_thp2
THP advice not exercised in this scenario: arm=sefer_prefault
THP advice not exercised in this scenario: arm=sefer_stack_a
THP advice not exercised in this scenario: arm=sefer_stack_b
THP advice not exercised in this scenario: arm=sefer_stack_c
THP advice not exercised in this scenario: arm=mi
RESULT UNDER FLAG; no default change

```

Reducer: `docs/perf/p600/p600_slot_tools.py` at slot-reduction commit `051f8283841ff034639c9b50ee2b71f7f4cea36d` (THP advice required only where the scenario can advise), sha256 9140be5944deff1ca7644cb6a434151ab80656a6185006fc7d7766a8801720d5; digest sha256 316c02ff5e009d28b79ec915683455efc2221d6945b2ac9f6e566e5420aa1091.

<!-- END P600 GENERATED -->
