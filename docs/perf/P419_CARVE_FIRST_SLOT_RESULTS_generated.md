<!-- BEGIN GENERATED P419 CARVE-FIRST SLOT RESULTS -->
## P419 carve-first slot results (phase 2)

Seven independent CI jobs; 12 paired repetitions per required arm and four arms per job. Each timing ratio is the geometric mean of per-repetition `ns_per_op` numerator / denominator, with a two-sided 95% Student-t interval on log ratios (n = 12, df = 11, tcrit = 2.200985). Bench-internals instrumentation overhead is included; these are not uninstrumented performance claims.

| Scenario | CI run | Slot commit | CPU / OS | Feature-off binary (features; SHA-256) | Feature-on binary (features; SHA-256) |
|---|---:|---|---|---|---|
| grow64 | 48762551961 | `11a212aac2da092eb70724e5d06e8e1f4ce132b9` | AMD EPYC 9V74 80-Core Processor / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `d8845e815b2dfe85e0fb4f3b8bc294ce0c1c772541ce236012d39fafc508dd3e` | `production internals bench-internals carve-first alloc-decommit`; `f87426f5a84252abe3544afc8fd1f9e2505e13cc97b431b295d7c81b4b123b90` |
| growmix | 48762551961 | `11a212aac2da092eb70724e5d06e8e1f4ce132b9` | Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `43b723bdd2ea19d88afee11130e4fefba2c62ffd375351512ec51057c9483a9e` | `production internals bench-internals carve-first alloc-decommit`; `d85f9f1e968187f2b1126617e146db158b372a9a03333f44e82ca2c3a667baec` |
| regrow | 48762551961 | `11a212aac2da092eb70724e5d06e8e1f4ce132b9` | AMD EPYC 9V45 96-Core Processor / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `66e8c8b30fc8469aed0680a0503dc9736080fd2cce8a45e20d0d2fd9326b4a01` | `production internals bench-internals carve-first alloc-decommit`; `8ae5bf916c792c0638b828e26c1642d5b77a117a03c992027ac67e4ccc1c0421` |
| wild | 48762551961 | `11a212aac2da092eb70724e5d06e8e1f4ce132b9` | AMD EPYC 9V45 96-Core Processor / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `3853ee2b11e9a437979a911bd284614ce76647b3f76bc837768472d32e0a9644` | `production internals bench-internals carve-first alloc-decommit`; `8ea78c240566320ae9388aa59641e73a30b9248a339373725bde57c2acebc2d4` |
| phase | 48762551961 | `11a212aac2da092eb70724e5d06e8e1f4ce132b9` | AMD EPYC 9V74 80-Core Processor / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `8609e37ec21bdd4630dc21e15884b0bf4853fb6d49e792d1f5b1f65c7efb6c4c` | `production internals bench-internals carve-first alloc-decommit`; `47d57d1ec76c79757b721241a16a950be2cb3ea930c4349e138997cc06309a43` |
| large | 48762560877 | `11a212aac2da092eb70724e5d06e8e1f4ce132b9` | AMD EPYC 7763 64-Core Processor / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `a8b6015c2ad7ee29502e673dbe04e5d274c7c0daf38198852e3403bf436d2fdf` | `production internals bench-internals carve-first alloc-decommit`; `8605c557b425806a3f39330248258031bd4746abf8d94785a1dd688b40b29951` |
| vecgrow | 48762560877 | `11a212aac2da092eb70724e5d06e8e1f4ce132b9` | AMD EPYC 9V74 80-Core Processor / Linux 7.0.0-1020-azure x86_64 GNU/Linux | `production internals bench-internals alloc-decommit`; `ee5fd6f64b67fe5eff281d3b837df4fb85eb5cc559d415e7c952ac136b379fad` | `production internals bench-internals carve-first alloc-decommit`; `ae704aea537701c8e488abd78720925a2f04786fb15abf8e2a791d16a111c9e3` |

Timing ratios are calculated from per-repetition numerator / denominator. `time_primary_ok` is the preregistered growth rule only: candidate `sefer_carve1[feature_on]` / baseline `sefer[feature_off]` interval entirely below 1 AND the feature-off sefer / mi control interval includes 1. For guards, `guard_ok` is true only if BOTH candidate / feature-off-sefer and candidate / feature-on-carve0 intervals include 1; the feature-on `sefer_carve0` arm is the same-feature build control. The mi arm is context, not a measurement-noise control. There is no separate same-arm feature-off noise floor in these cells. Small-cell `guard_ok` is false by scope.

| Scenario | Candidate / feature-off sefer (ratio; 95% CI) | Carve0 / feature-off sefer (ratio; 95% CI) | Candidate / carve0 (ratio; 95% CI) | Candidate / mi (ratio; 95% CI) | Feature-off sefer / mi context (ratio; 95% CI) | time_primary_ok | guard_ok | rss_breach | activation_ok |
|---|---:|---:|---:|---:|---:|---|---|---|---|
| grow64 | 0.9267 [0.9018, 0.9523] | 1.0059 [0.9932, 1.0189] | 0.9212 [0.8960, 0.9471] | 1.1312 [1.1011, 1.1620] | 1.2207 [1.2086, 1.2329] | false | false | false | true |
| growmix | 0.9897 [0.9736, 1.0062] | 0.9956 [0.9790, 1.0125] | 0.9941 [0.9751, 1.0134] | 1.1655 [1.1490, 1.1821] | 1.1776 [1.1604, 1.1949] | false | false | false | true |
| regrow | 1.0172 [0.9776, 1.0584] | 1.0164 [0.9761, 1.0583] | 1.0008 [0.9529, 1.0511] | 1.2302 [1.1816, 1.2807] | 1.2094 [1.1872, 1.2319] | false | false | false | true |
| wild | 1.0218 [0.9952, 1.0491] | 0.9958 [0.9809, 1.0110] | 1.0261 [0.9988, 1.0541] | 1.2885 [1.2580, 1.3198] | 1.2610 [1.2376, 1.2849] | false | false | true | true |
| phase | 0.9934 [0.9768, 1.0103] | 0.9887 [0.9668, 1.0112] | 1.0047 [0.9896, 1.0201] | 1.1469 [1.1236, 1.1707] | 1.1545 [1.1303, 1.1792] | false | false | false | true |
| large | 1.0090 [0.9994, 1.0186] | 1.0018 [0.9919, 1.0119] | 1.0071 [0.9939, 1.0206] | 0.6834 [0.6764, 0.6906] | 0.6774 [0.6740, 0.6807] | false | true | false | true |
| vecgrow | 1.0138 [0.9755, 1.0536] | 1.0048 [0.9942, 1.0156] | 1.0089 [0.9731, 1.0461] | 0.9237 [0.8981, 0.9501] | 0.9112 [0.8942, 0.9284] | false | true | false | true |

Peak RSS values are medians in MiB (peak_rss bytes / 1,048,576). RSS ratio is arm median / feature-off sefer median; RSS delta is arm median minus feature-off sefer median, in MiB. `rss_breach` applies only to the five small scenarios and is true only if candidate / baseline median RSS ratio > 1.10 AND candidate-minus-baseline median RSS delta > 64 MiB. Guard cells have no separate memory criterion and are false by scope.

| Scenario | Arm (binary mode) | Median peak RSS (MiB) | Median RSS ratio (arm / feature-off sefer) | Median RSS delta (arm - feature-off sefer, MiB) |
|---|---|---:|---:|---:|
| grow64 | sefer (feature_off) | 1303.9 | 1.0000 | 0.0 |
| grow64 | sefer_carve0 (feature_on) | 1304.0 | 1.0000 | 0.1 |
| grow64 | sefer_carve1 (feature_on) | 1304.0 | 1.0000 | 0.1 |
| grow64 | mi (feature_on) | 1162.0 | 0.8912 | -141.9 |
| growmix | sefer (feature_off) | 1306.9 | 1.0000 | 0.0 |
| growmix | sefer_carve0 (feature_on) | 1306.9 | 1.0000 | 0.0 |
| growmix | sefer_carve1 (feature_on) | 1305.1 | 0.9986 | -1.8 |
| growmix | mi (feature_on) | 1162.4 | 0.8894 | -144.5 |
| regrow | sefer (feature_off) | 661.0 | 1.0000 | 0.0 |
| regrow | sefer_carve0 (feature_on) | 661.0 | 1.0000 | 0.0 |
| regrow | sefer_carve1 (feature_on) | 665.5 | 1.0069 | 4.6 |
| regrow | mi (feature_on) | 588.8 | 0.8908 | -72.2 |
| wild | sefer (feature_off) | 121.1 | 1.0000 | 0.0 |
| wild | sefer_carve0 (feature_on) | 121.1 | 1.0005 | 0.1 |
| wild | sefer_carve1 (feature_on) | 193.7 | 1.5996 | 72.6 |
| wild | mi (feature_on) | 422.9 | 3.4931 | 301.9 |
| phase | sefer (feature_off) | 312.6 | 1.0000 | 0.0 |
| phase | sefer_carve0 (feature_on) | 312.6 | 1.0000 | 0.0 |
| phase | sefer_carve1 (feature_on) | 343.8 | 1.1001 | 31.3 |
| phase | mi (feature_on) | 544.9 | 1.7433 | 232.3 |
| large | sefer (feature_off) | 527.9 | 1.0000 | 0.0 |
| large | sefer_carve0 (feature_on) | 527.9 | 1.0002 | 0.1 |
| large | sefer_carve1 (feature_on) | 537.9 | 1.0190 | 10.0 |
| large | mi (feature_on) | 1228.3 | 2.3269 | 700.4 |
| vecgrow | sefer (feature_off) | 289.2 | 1.0000 | 0.0 |
| vecgrow | sefer_carve0 (feature_on) | 289.2 | 1.0001 | 0.0 |
| vecgrow | sefer_carve1 (feature_on) | 289.2 | 1.0000 | 0.0 |
| vecgrow | mi (feature_on) | 302.0 | 1.0443 | 12.8 |

True-arm timed-window activation values below are `carve_first_blocks_before_first_discovery`, one value per rep 1 through 12. Each small-cell value must be positive. Guard cells have no activation criterion. Validator verdicts are the complete output from the existing slot validator run on each cell's decompressed archived raw records.

| Scenario | True-arm timed-window delta by rep 1..12 | activation_ok | Existing validator complete verdict |
|---|---|---|---|
| grow64 | `16772848, 16772848, 16772848, 16772848, 16772848, 16772848, 16772848, 16772848, 16772848, 16772848, 16772848, 16772848` | true | `validation ok: 48 records, kind=small scenario=grow64, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |
| growmix | `1455983, 1453230, 1455514, 1454683, 1458365, 1456115, 1457171, 1456178, 1454109, 1454701, 1455019, 1457440` | true | `validation ok: 48 records, kind=small scenario=growmix, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |
| regrow | `740870, 741395, 745491, 735743, 739418, 739553, 737449, 738176, 738639, 738056, 735716, 740815` | true | `validation ok: 48 records, kind=small scenario=regrow, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |
| wild | `8535, 8648, 8798, 8492, 8638, 8339, 8868, 8844, 8709, 8648, 8890, 8380` | true | `validation ok: 48 records, kind=small scenario=wild, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |
| phase | `66440, 66286, 66273, 64981, 66988, 65556, 65906, 65667, 66512, 66073, 66149, 65528` | true | `validation ok: 48 records, kind=small scenario=phase, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |
| large | `128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128` | true | `validation ok: 48 records, kind=guard scenario=large, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |
| vecgrow | `2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2` | true | `validation ok: 48 records, kind=guard scenario=vecgrow, required arms=[('feature_off', 'sefer'), ('feature_on', 'sefer_carve0'), ('feature_on', 'sefer_carve1'), ('feature_on', 'mi')] (two-binary four-arm), all reps present, requested/resolved readback consistent, activation oracle passed` |

<!-- END GENERATED P419 CARVE-FIRST SLOT RESULTS -->
