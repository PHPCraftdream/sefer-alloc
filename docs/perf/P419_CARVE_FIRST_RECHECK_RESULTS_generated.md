P419 recheck digest: validated 7 recheck jobs (5 small / 2 guard), 48 raw records/job, 4 smoke rows/job, 12 reps x 4 arms per job; existing P419 slot validator and slot reducer called on every recheck cell (reducer for paired time intervals only); before-PR-512 comparison values read from docs/perf/p419/results/ through the same reducer.
Fail-closed checks passed: strict JSON (duplicate keys and NaN/Infinity/-Infinity constants rejected; negative controls ran and rejected all three), binary hash sidecars, build_identity mapping, activation oracle on the five small scenarios, exact peak_rss byte-median dual rule ratio > 1.10 AND delta > 64 MiB with independent median/relation recalculation (after-PR-512 regrow off-sefer/mi asserted at 693043200 / 617355264 bytes, ratio ~1.1226, delta ~72.2 MiB, breach true).
CSV: P419_CARVE_FIRST_RECHECK_RESULTS_summary.csv
Generated Markdown (companion; exact digest stdout bytes: these 4 status lines followed by the generated block): P419_CARVE_FIRST_RECHECK_RESULTS_generated.md
<!-- BEGIN GENERATED P419 CARVE-FIRST RECHECK RESULTS -->
## P419 carve-first recheck results (results_recheck_20261213)

Recomputed by `p419_recheck_digest.py` from the archived recheck CI cells: seven independent jobs (5 small, 2 guard), 12 paired repetitions per required arm and four required arms `(feature_off, sefer)`, `(feature_on, sefer_carve0)`, `(feature_on, sefer_carve1)`, `(feature_on, mi)` rotated on one host. Each timing ratio is the paired geometric mean of per-repetition `ns_per_op` numerator / denominator with a two-sided 95% Student-t interval on log ratios (n = 12, df = 11). Bench-internals instrumentation overhead is included; not uninstrumented performance. The existing P419 slot validator and slot reducer were called on every cell's decompressed archived raw records; the reducer is used for the PAIRED TIME INTERVALS only. Every RSS decision uses EXACT arm medians of `peak_rss` BYTES from the raw records (MiB = bytes / 1_048_576), with ratios, deltas and the strict dual criterion `ratio > 1.10 AND delta > 64 MiB` computed on UNROUNDED numbers before formatting — never the reducer's one-decimal RSS presentation — for both the unchanged candidate-vs-feature-off-sefer rule and the separate sefer-vs-mi memory relation (ratio = sefer[feature_off] / mi[feature_on] median peak RSS, numerator over named denominator; delta = sefer[feature_off] minus mi[feature_on] median peak RSS, MiB) (small scenarios only; guard scenarios are n/a).

| Scenario | Kind | Slot commit | CPU / OS | Feature-off binary (features; SHA-256) | Feature-on binary (features; SHA-256) |
|---|---|---|---|---|---|
| grow64 | small | `572387673e696da987b2132c5f3db94ac239002a` | AMD EPYC 9V74 80-Core Processor / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `770ed4e69c86aa662b620eb4e68515aa51eec4fd81f0220c81f7d8c65102dd0e` | `production internals bench-internals carve-first alloc-decommit`; `0075200d0ff877e8c3eda77bd293eedcbeb91cdd61dc6d86d1e7566050b3e8f9` |
| growmix | small | `572387673e696da987b2132c5f3db94ac239002a` | AMD EPYC 9V45 96-Core Processor / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `aab8ddcea8fcd311081b46fffaf1e0c6dbc4e829a67b131c30ea47e6f261fd63` | `production internals bench-internals carve-first alloc-decommit`; `07f4d578c5867d39af1a4293435dcf218d45f6f8dd49a3256c11395c82225e5a` |
| regrow | small | `572387673e696da987b2132c5f3db94ac239002a` | AMD EPYC 9V45 96-Core Processor / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `26edc8749648730b0e4e7bfa55b621f5ace80de9b16abe278fb5c74b5bea5a48` | `production internals bench-internals carve-first alloc-decommit`; `850b8b4df2fd4e361c8f3025fdd96688a3d40b289a487646a48494b38bb6d06e` |
| wild | small | `572387673e696da987b2132c5f3db94ac239002a` | AMD EPYC 9V45 96-Core Processor / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `a4c54b67154fe19be0230c246ded12a1f410a9f49364d359a6560eefa116505c` | `production internals bench-internals carve-first alloc-decommit`; `23419021f0f318b5f9fd202e63af7286893a207c3587b31e9cd2b395a6ab7ff3` |
| phase | small | `572387673e696da987b2132c5f3db94ac239002a` | AMD EPYC 9V45 96-Core Processor / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `3b722bc14e9d0eca7efffe19ff75c75cc5ab0bad8ab1313b36363e03abc3bcd6` | `production internals bench-internals carve-first alloc-decommit`; `81ecb2bac266f75655f249429327ec31052adef9556754abd4965d03eea6b899` |
| large | guard | `572387673e696da987b2132c5f3db94ac239002a` | AMD EPYC 9V74 80-Core Processor / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `e03a1cb64e59df4501b879f3b9a49ec69ab5aeb4c763aaec2ac2202c4fd04218` | `production internals bench-internals carve-first alloc-decommit`; `2ea87a7af8a03dac6fcaced7369916ac5ebe14f2354230aee687e0a66c65719a` |
| vecgrow | guard | `572387673e696da987b2132c5f3db94ac239002a` | AMD EPYC 7763 64-Core Processor / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `ffa1310eb12b87fdd48bd64ae4eb63478f2e89907472f8fa265382e7db65a33c` | `production internals bench-internals carve-first alloc-decommit`; `263ecb56685263a77e5ef1ea48aab4f93e8c7795efb4680121e4af967a650ec0` |

| Scenario | Candidate sefer_carve1 / sefer[feature_off] (ratio; 95% CI) | Candidate / sefer_carve0 (ratio; 95% CI) | Candidate / mi (ratio; 95% CI) | Control sefer[feature_off] / mi (ratio; 95% CI) |
|---|---:|---:|---:|---:|
| grow64 | 0.9113 [0.9044; 0.9183] | 0.9093 [0.8986; 0.9202] | 1.1263 [1.0943; 1.1592] | 1.2359 [1.2000; 1.2729] |
| growmix | 0.9858 [0.9689; 1.0029] | 0.9861 [0.9762; 0.9960] | 1.2806 [1.2275; 1.3359] | 1.2991 [1.2511; 1.3489] |
| regrow | 0.9659 [0.9054; 1.0305] | 0.9931 [0.9824; 1.0039] | 1.2479 [1.2378; 1.2580] | 1.2919 [1.2108; 1.3784] |
| wild | 1.0279 [1.0108; 1.0452] | 0.9869 [0.9343; 1.0424] | 1.2740 [1.2044; 1.3476] | 1.2395 [1.1728; 1.3100] |
| phase | 0.9941 [0.9771; 1.0114] | 0.9954 [0.9796; 1.0114] | 1.1257 [1.1078; 1.1439] | 1.1324 [1.1119; 1.1533] |
| large | 1.0143 [0.9915; 1.0375] | 0.9822 [0.8986; 1.0736] | 0.7127 [0.6959; 0.7299] | 0.7027 [0.6942; 0.7113] |
| vecgrow | 0.9904 [0.9629; 1.0187] | 1.0057 [0.9810; 1.0311] | 0.9706 [0.9546; 0.9868] | 0.9800 [0.9570; 1.0035] |

Reducer growth criterion, generated per scenario from the ACTUAL intervals: (1) the candidate / sefer[feature_off] 95% upper CI must be < 1 AND (2) the sefer[feature_off] / mi control 95% interval must include 1. No single global cause is asserted; the outcomes below are computed, not hand-authored. In the after-PR-512 data, criterion (1) passes in: grow64; the control condition (2) passes in: vecgrow.

| Scenario | (1) candidate / sefer[feature_off] 95% upper CI < 1 | (2) sefer[feature_off] / mi control 95% interval includes 1 | Overall reducer growth criterion |
|---|---|---|---|
| grow64 | passes (upper CI 0.9183 < 1) | FAILED ([1.2000; 1.2729] excludes 1) | not claimable |
| growmix | FAILED (upper CI 1.0029 >= 1) | FAILED ([1.2511; 1.3489] excludes 1) | not claimable |
| regrow | FAILED (upper CI 1.0305 >= 1) | FAILED ([1.2108; 1.3784] excludes 1) | not claimable |
| wild | FAILED (upper CI 1.0452 >= 1) | FAILED ([1.1728; 1.3100] excludes 1) | not claimable |
| phase | FAILED (upper CI 1.0114 >= 1) | FAILED ([1.1119; 1.1533] excludes 1) | not claimable |
| large | FAILED (upper CI 1.0375 >= 1) | FAILED ([0.6942; 0.7113] excludes 1) | not claimable |
| vecgrow | FAILED (upper CI 1.0187 >= 1) | passes ([0.9570; 1.0035] includes 1) | not claimable |

| Scenario | Arm (binary mode) | Median peak RSS (exact bytes) | Median peak RSS (MiB) | Median RSS ratio (arm bytes / feature-off sefer bytes) | Median RSS delta (arm - feature-off sefer, MiB) | breach (ratio > 1.10 AND delta > 64 MiB) |
|---|---|---:|---:|---:|---:|---|
| grow64 | sefer (feature_off) | 1367293952 | 1303.9531 | 1.000000 | 0.0000 | no |
| grow64 | sefer_carve0 (feature_on) | 1367304192 | 1303.9629 | 1.000007 | 0.0098 | no |
| grow64 | sefer_carve1 (feature_on) | 1367310336 | 1303.9688 | 1.000012 | 0.0156 | no |
| grow64 | mi (feature_on) | 1218533376 | 1162.0840 | 0.891201 | -141.8691 | no |
| growmix | sefer (feature_off) | 1370425344 | 1306.9395 | 1.000000 | 0.0000 | no |
| growmix | sefer_carve0 (feature_on) | 1370431488 | 1306.9453 | 1.000004 | 0.0059 | no |
| growmix | sefer_carve1 (feature_on) | 1368449024 | 1305.0547 | 0.998558 | -1.8848 | no |
| growmix | mi (feature_on) | 1219012608 | 1162.5410 | 0.889514 | -144.3984 | no |
| regrow | sefer (feature_off) | 693043200 | 660.9375 | 1.000000 | 0.0000 | no |
| regrow | sefer_carve0 (feature_on) | 693096448 | 660.9883 | 1.000077 | 0.0508 | no |
| regrow | sefer_carve1 (feature_on) | 697884672 | 665.5547 | 1.006986 | 4.6172 | no |
| regrow | mi (feature_on) | 617355264 | 588.7559 | 0.890789 | -72.1816 | no |
| wild | sefer (feature_off) | 126941184 | 121.0605 | 1.000000 | 0.0000 | no |
| wild | sefer_carve0 (feature_on) | 126996480 | 121.1133 | 1.000436 | 0.0527 | no |
| wild | sefer_carve1 (feature_on) | 203147264 | 193.7363 | 1.600326 | 72.6758 | YES |
| wild | mi (feature_on) | 443439104 | 422.8965 | 3.493264 | 301.8359 | YES |
| phase | sefer (feature_off) | 327720960 | 312.5391 | 1.000000 | 0.0000 | no |
| phase | sefer_carve0 (feature_on) | 327774208 | 312.5898 | 1.000162 | 0.0508 | no |
| phase | sefer_carve1 (feature_on) | 360585216 | 343.8809 | 1.100281 | 31.3418 | no |
| phase | mi (feature_on) | 571381760 | 544.9121 | 1.743501 | 232.3730 | YES |
| large | sefer (feature_off) | 553558016 | 527.9141 | 1.000000 | 0.0000 | n/a guard |
| large | sefer_carve0 (feature_on) | 553551872 | 527.9082 | 0.999989 | -0.0059 | n/a guard |
| large | sefer_carve1 (feature_on) | 564000768 | 537.8730 | 1.018865 | 9.9590 | n/a guard |
| large | mi (feature_on) | 1287958528 | 1228.2930 | 2.326691 | 700.3789 | n/a guard |
| vecgrow | sefer (feature_off) | 303269888 | 289.2207 | 1.000000 | 0.0000 | n/a guard |
| vecgrow | sefer_carve0 (feature_on) | 303314944 | 289.2637 | 1.000149 | 0.0430 | n/a guard |
| vecgrow | sefer_carve1 (feature_on) | 303296512 | 289.2461 | 1.000088 | 0.0254 | n/a guard |
| vecgrow | mi (feature_on) | 316710912 | 302.0391 | 1.044320 | 12.8184 | n/a guard |

| Scenario | sefer[feature_off] / mi[feature_on] median RSS ratio (exact bytes, unrounded) | Median RSS delta (sefer[feature_off] - mi[feature_on], MiB) | sefer-vs-mi dual rule outcome (ratio > 1.10 AND delta > 64 MiB) |
|---|---:|---:|---|
| grow64 | 1.122082 | 141.8691 | ratio > 1.10 AND delta > 64 MiB: true |
| growmix | 1.124209 | 144.3984 | ratio > 1.10 AND delta > 64 MiB: true |
| regrow | 1.122600 | 72.1816 | ratio > 1.10 AND delta > 64 MiB: true |
| wild | 0.286265 | -301.8359 | ratio > 1.10 AND delta > 64 MiB: false |
| phase | 0.573559 | -232.3730 | ratio > 1.10 AND delta > 64 MiB: false |
| large | 0.429795 | -700.3789 | n/a guard (ratio > 1.10 AND delta > 64 MiB: false) |
| vecgrow | 0.957561 | -12.8184 | n/a guard (ratio > 1.10 AND delta > 64 MiB: false) |

True-arm timed-window activation values below are `carve_first_blocks_before_first_discovery`, one value per rep 1 through 12; every small-scenario value must be positive (activation oracle, enforced fail-closed by the existing slot validator). Guard scenarios impose no activation requirement.

| Scenario | True-arm timed-window delta by rep 1..12 | activation_ok | Existing validator complete verdict |
|---|---|---|---|
| grow64 | `16772848, 16772848, 16772848, 16772848, 16772848, 16772848, 16772848, 16772848, 16772848, 16772848, 16772848, 16772848` | true | `validation ok: 48 records, kind=small scenario=grow64, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |
| growmix | `1455983, 1453230, 1455514, 1454683, 1458365, 1456115, 1457171, 1456178, 1454109, 1454701, 1455019, 1457440` | true | `validation ok: 48 records, kind=small scenario=growmix, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |
| regrow | `740870, 741395, 745491, 735743, 739418, 739553, 737449, 738176, 738639, 738056, 735716, 740815` | true | `validation ok: 48 records, kind=small scenario=regrow, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |
| wild | `8535, 8648, 8798, 8492, 8638, 8339, 8868, 8844, 8709, 8648, 8890, 8380` | true | `validation ok: 48 records, kind=small scenario=wild, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |
| phase | `66440, 66286, 66273, 64981, 66988, 65556, 65906, 65667, 66512, 66073, 66149, 65528` | true | `validation ok: 48 records, kind=small scenario=phase, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |
| large | `128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128` | n/a guard | `validation ok: 48 records, kind=guard scenario=large, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |
| vecgrow | `2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2` | n/a guard | `validation ok: 48 records, kind=guard scenario=vecgrow, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |

The two archives come from SEPARATE histories: the before-PR-512 slot commit `11a212aac` (throwaway measurement branch, never merged) is based on main `5c58fca1f`, which predates PR 512; the after-PR-512 slot commit `572387673` is based on main `442d0ffa8`, which contains the PR 512 merge `3c9a450d2`. The before-PR-512 slot is therefore NOT called "PR512"; hosts, builds and commits differ and the two measurements are never pooled.

Before-PR-512 vs after-PR-512 comparison for the key timing ratios and the sefer-vs-mi median peak-RSS memory relation (ratio = sefer[feature_off] / mi[feature_on] median RSS; delta = sefer[feature_off] minus mi[feature_on] median RSS, MiB; both computed from exact peak_rss byte medians on each archive). Before-PR-512 values are read from the archived original cells in `docs/perf/p419/results/` through the SAME P419 slot reducer (never hard-coded); after-PR-512 values come from `results_recheck_20261213/`.

| Scenario | Ratio | Before PR 512 (slot `11a212aac`, base `5c58fca1f...`) (ratio; 95% CI) | After PR 512 (slot `572387673`, base `442d0ffa8...`) (ratio; 95% CI) |
|---|---|---:|---:|
| grow64 | sefer_carve1[feature_on] / sefer[feature_off] (candidate / baseline) | 0.9267 [0.9018; 0.9523] | 0.9113 [0.9044; 0.9183] |
| grow64 | sefer_carve1[feature_on] / sefer_carve0[feature_on] (flag alone) | 0.9212 [0.8960; 0.9471] | 0.9093 [0.8986; 0.9202] |
| grow64 | sefer_carve1[feature_on] / mi[feature_on] (context) | 1.1312 [1.1011; 1.1620] | 1.1263 [1.0943; 1.1592] |
| grow64 | sefer[feature_off] / mi[feature_on] median peak-RSS ratio (memory) | 1.122085 (+141.8691 MiB) | 1.122082 (+141.8691 MiB) |
| growmix | sefer_carve1[feature_on] / sefer[feature_off] (candidate / baseline) | 0.9897 [0.9736; 1.0062] | 0.9858 [0.9689; 1.0029] |
| growmix | sefer_carve1[feature_on] / sefer_carve0[feature_on] (flag alone) | 0.9941 [0.9751; 1.0134] | 0.9861 [0.9762; 0.9960] |
| growmix | sefer_carve1[feature_on] / mi[feature_on] (context) | 1.1655 [1.1490; 1.1821] | 1.2806 [1.2275; 1.3359] |
| growmix | sefer[feature_off] / mi[feature_on] median peak-RSS ratio (memory) | 1.124307 (+144.4961 MiB) | 1.124209 (+144.3984 MiB) |
| regrow | sefer_carve1[feature_on] / sefer[feature_off] (candidate / baseline) | 1.0172 [0.9776; 1.0584] | 0.9659 [0.9054; 1.0305] |
| regrow | sefer_carve1[feature_on] / sefer_carve0[feature_on] (flag alone) | 1.0008 [0.9529; 1.0511] | 0.9931 [0.9824; 1.0039] |
| regrow | sefer_carve1[feature_on] / mi[feature_on] (context) | 1.2302 [1.1816; 1.2807] | 1.2479 [1.2378; 1.2580] |
| regrow | sefer[feature_off] / mi[feature_on] median peak-RSS ratio (memory) | 1.122612 (+72.1895 MiB) | 1.122600 (+72.1816 MiB) |
| wild | sefer_carve1[feature_on] / sefer[feature_off] (candidate / baseline) | 1.0218 [0.9952; 1.0491] | 1.0279 [1.0108; 1.0452] |
| wild | sefer_carve1[feature_on] / sefer_carve0[feature_on] (flag alone) | 1.0261 [0.9988; 1.0541] | 0.9869 [0.9343; 1.0424] |
| wild | sefer_carve1[feature_on] / mi[feature_on] (context) | 1.2885 [1.2580; 1.3198] | 1.2740 [1.2044; 1.3476] |
| wild | sefer[feature_off] / mi[feature_on] median peak-RSS ratio (memory) | 0.286275 (-301.8652 MiB) | 0.286265 (-301.8359 MiB) |
| phase | sefer_carve1[feature_on] / sefer[feature_off] (candidate / baseline) | 0.9934 [0.9768; 1.0103] | 0.9941 [0.9771; 1.0114] |
| phase | sefer_carve1[feature_on] / sefer_carve0[feature_on] (flag alone) | 1.0047 [0.9896; 1.0201] | 0.9954 [0.9796; 1.0114] |
| phase | sefer_carve1[feature_on] / mi[feature_on] (context) | 1.1469 [1.1236; 1.1707] | 1.1257 [1.1078; 1.1439] |
| phase | sefer[feature_off] / mi[feature_on] median peak-RSS ratio (memory) | 0.573629 (-232.3320 MiB) | 0.573559 (-232.3730 MiB) |
| large | sefer_carve1[feature_on] / sefer[feature_off] (candidate / baseline) | 1.0090 [0.9994; 1.0186] | 1.0143 [0.9915; 1.0375] |
| large | sefer_carve1[feature_on] / sefer_carve0[feature_on] (flag alone) | 1.0071 [0.9939; 1.0206] | 0.9822 [0.8986; 1.0736] |
| large | sefer_carve1[feature_on] / mi[feature_on] (context) | 0.6834 [0.6764; 0.6906] | 0.7127 [0.6959; 0.7299] |
| large | sefer[feature_off] / mi[feature_on] median peak-RSS ratio (memory) | 0.429753 (-700.4277 MiB) | 0.429795 (-700.3789 MiB) |
| vecgrow | sefer_carve1[feature_on] / sefer[feature_off] (candidate / baseline) | 1.0138 [0.9755; 1.0536] | 0.9904 [0.9629; 1.0187] |
| vecgrow | sefer_carve1[feature_on] / sefer_carve0[feature_on] (flag alone) | 1.0089 [0.9731; 1.0461] | 1.0057 [0.9810; 1.0311] |
| vecgrow | sefer_carve1[feature_on] / mi[feature_on] (context) | 0.9237 [0.8981; 0.9501] | 0.9706 [0.9546; 0.9868] |
| vecgrow | sefer[feature_off] / mi[feature_on] median peak-RSS ratio (memory) | 0.957591 (-12.8086 MiB) | 0.957561 (-12.8184 MiB) |
<!-- END GENERATED P419 CARVE-FIRST RECHECK RESULTS -->
