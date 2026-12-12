# P419 carve-first slot results (measurement-only: no runtime code and no default changed)

## Allocator layer under test

The allocator layer under test is the direct-call `examples/g1_wild_judge` dispatch (`dispatch.rs` functions `a_alloc` / `a_dealloc` into the selected arm's `GlobalAlloc` methods), not a real `#[global_allocator]`-installed chain or a downstream application. The report's verdicts apply to the instrumented judge's MAG refill behavior only.

This is a measurement-only report for task #398. No runtime code, shipped default, or configuration default changed in this phase. The two CI dispatches were small run `48762551961` and guard run `48762560877`. Their source slot commit is `11a212aac2da092eb70724e5d06e8e1f4ce132b9`; the recorded base `main` SHA is `5c58fca1f5f140554dabda7a60a96c4465a9a709`. All seven job `machine.txt` files independently report the same slot commit.

The measured entrypoint is `examples/g1_wild_judge`: its `dispatch.rs` `a_alloc`/`a_dealloc` entrypoints dispatch by arm and call `GlobalAlloc::alloc`/`dealloc` directly; `arm.rs` defines the allocator arms. Source inspection found no `#[global_allocator]` installation in the judge. The tested change is specifically the `MAG` magazine-refill path: when a magazine needs refill, carve-first tries the fresh-block carve before the existing free-block drain/discovery sequence. The mechanism is intended to measure that MAG-only ordering decision, not the application's global allocation route. It is not an application workload result and establishes no owning-drop (`Box::drop` or similar) pathway claim.

There is one scenario/job/host per cell. Each job rotates the four required `(binary_mode, arm)` pairs on that same host for 12 repetitions: `(feature_off, sefer)`, `(feature_on, sefer_carve0)`, `(feature_on, sefer_carve1)`, and `(feature_on, mi)`. Each within-job ratio pairs records with the same repetition number; no measurements are pooled across jobs or hosts. The feature-off binary used `production internals bench-internals alloc-decommit`; the feature-on binary used `production internals bench-internals carve-first alloc-decommit`. Binary hashes and mode-to-binary identities are recorded per cell in `bins.sha256` and `build_identity.txt`, and appear with CPU/OS in the generated tables and CSV.

All requested/resolved readbacks were checked by the existing fail-closed validator. The feature-off arm (and all feature-off binary records) and `mi` report `null`/n/a readback. On the feature-on build, `sefer` and `sefer_carve0` request and resolve `Some(false)`; `sefer_carve1` requests and resolves `Some(true)`. The small-scenario activation values below are the true-arm timed-window `carve_first_blocks_before_first_discovery` deltas, in repetition order; every value must be positive. Guards have no activation criterion.

The archive README records the source cell identifiers and recorded capture preconditions (two run IDs, one host/job, four arms, 12 reps/arm), along with retention format. Its scenario directories retain gzip raw/smoke, decompressed-source SHA-256 sidecars, binary hashes, build identities, machine metadata, and status. All seven `status.txt` files are empty (0 bytes). Executable binaries are not included in the archive. The draft source `p419_summary.md` was excluded and is not used as a source of numbers; the tables below are generated from decompressed raw records by `p419_results_digest.py`.

## Generated paired results and validation

The script-derived row-level CSV is `docs/perf/P419_CARVE_FIRST_SLOT_RESULTS_summary.csv`; it records both executable identities, features, host, repetitions, all paired estimates and intervals, RSS values, readbacks, oracle values, and criterion booleans. Candidate / control comparisons below and in that CSV are within-job, same-host paired comparisons; they are not cross-host comparisons.

<!-- GENERATED P419 RESULTS BLOCK -->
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
<!-- END GENERATED P419 RESULTS BLOCK -->

## Reading the tradeoff and the earlier evidence

The ratio convention is candidate / named denominator; percentage change is `(ratio - 1) × 100%`. Thus P419 `grow64` candidate time is 0.9267 of feature-off sefer, a point estimate of −7.33% (numerator: `sefer_carve1[feature_on]` time; denominator: `sefer[feature_off]` time). Its paired 95% interval is [0.9018, 0.9523], but the feature-off-sefer / mi control interval [1.2086, 1.2329] does not include 1, so the preregistered `time_primary_ok` is false. `time_primary_ok` is false in all seven cells.

For `wild`, the P419 candidate / feature-off-sefer time estimate is 1.0218, or +2.18% (same explicitly named numerator and denominator); its interval [0.9952, 1.0491] includes 1, so no direction is established by that interval. The candidate peak-RSS median is 193.7 MiB versus 121.1 MiB for feature-off sefer: ratio 1.5996 (candidate median / baseline median) and delta +72.6 MiB (candidate median minus baseline median). Both strict small-scenario memory conditions hold, so `rss_breach=true` for `wild`; no other small scenario breaches. The guard cells have no separate RSS threshold, so `rss_breach` is false there by scope.

P336 was prototype evidence, not measurement of the subsequently implemented flag. P336's `grow64` x/b time ratios of 0.892–0.934 correspond to −10.8% to −6.6% (prototype numerator x / prototype base denominator b); its `wild` x/b ratios of 1.030–1.082 correspond to +3.0% to +8.2%. P336 reported `wild` peak RSS +86.4 MiB and about ×1.72 (prototype x / b). P419's current `grow64` point estimate (0.9267, −7.33%) is consistent with that prototype range. P419's `wild` point estimate is +2.18%, but its interval includes 1; it does not prove a regression direction. P419's `wild` peak RSS is +72.6 MiB / ×1.60 for candidate median / feature-off-sefer median, still meeting both small-scenario memory-breach conditions. The P336 hosts/builds differ from P419, so these observations must not be pooled or treated as equal measurements.

For the #362 small-G1 gap to mimalloc, P419's same-job candidate / mi point estimates remain above 1 in every small scenario; every candidate / mi interval is wholly above 1. The estimates are grow64 1.1312 [1.1011, 1.1620], growmix 1.1655 [1.1490, 1.1821], regrow 1.2302 [1.1816, 1.2807], wild 1.2885 [1.2580, 1.3198], and phase 1.1469 [1.1236, 1.1707]. Relative to the within-job feature-off-sefer / mi point estimates, the candidate point estimate is lower in grow64, growmix, and phase, and higher in regrow and wild; this is descriptive same-job evidence, not a pooled or broad claim. The candidate remains slower than mi in each small cell, and `time_primary_ok` remains false in every cell.

The P419 candidate / feature-on-carve0 pairing isolates the flag on the feature-on binary. For example, grow64 candidate / carve0 is 0.9212 [0.8960, 0.9471] (−7.88%; numerator candidate time, denominator feature-on carve0 time); wild candidate / carve0 is 1.0261 [0.9988, 1.0541] (+2.61%, interval includes 1). The feature-on carve0 / feature-off sefer comparison is 1.0059 [0.9932, 1.0189] in grow64 and 0.9958 [0.9809, 1.0110] in wild. All other per-cell arm ratios and intervals appear in the generated table. This table is same-host, within-job paired evidence only, not an across-host contrast.

- One host per job and 12 paired repetitions per arm do not establish cross-host or population-wide behavior; the two guard hosts are not a repeated cross-host guard sample.
- The timings include bench-internals instrumentation overhead.
- This is a direct-call, instrumented G1 judge result, not an application workload, not a `#[global_allocator]` result, and not evidence about owning-drop pathways.
- It measures Stage 1 only: the MAG magazine-refill path, not ordinary scalar allocation paths.
- There is no separate same-arm feature-off noise floor. The feature-on `sefer_carve0` arm is the same-feature internal control; mi is context, not a measurement-noise control.
- No new measurements, correctness tests, builds, or production gates were run for this report.

## Owner questions

1. **Memory price**
   - **Finding:** In `wild`, candidate median peak RSS is 193.7 MiB versus 121.1 MiB for feature-off sefer: +72.6 MiB and ×1.60. Both strict small-scenario memory limits are exceeded, so `rss_breach=true`. No other small scenario breaches.
   - **Options:** Accept this memory cost for the explicitly opt-in flag; request more evidence or a mitigation; or decide the cost is unacceptable.
   - **Recommendation:** Defer the choice to the owner after weighing the measured memory cost and scope limits of this evidence.

2. **Time tradeoff**
   - **Finding:** In `grow64`, candidate time is 0.9267 of feature-off sefer (−7.33%), with a paired interval below 1, though the preregistered `time_primary_ok` is false. `growmix` (0.9897, −1.03%) and `phase` (0.9934, −0.66%) have lower point estimates, while `regrow` (1.0172, +1.72%) and `wild` (1.0218, +2.18%) have higher ones; each of those four intervals includes 1. Both guard cells, `large` (1.0090) and `vecgrow` (1.0138), have slightly higher point estimates and intervals that include 1. These are candidate / feature-off-sefer ratios; `time_primary_ok` is false in all cells.
   - **Options:** Treat the `grow64` result as a useful benefit despite the failed primary criterion; weigh it alongside the uncertain small-cell estimates and guard results; or request further evidence before deciding.
   - **Recommendation:** Defer the tradeoff judgment to the owner after weighing where the measurements help and harm, without extending these results beyond their measured scope.

3. **Opt-in flag**
   - **Finding:** The carve-first flag was measured as an explicit opt-in; this report changed neither runtime code nor any default.
   - **Options:** Keep the existing explicit opt-in flag; request a follow-up or mitigation; or choose another course. A default change is not recommended here.
   - **Recommendation:** Defer to the owner whether the explicit opt-in remains and any default decision; this report makes no default recommendation.

4. **#362 gap**
   - **Finding:** Candidate / mimalloc point estimates and intervals are above 1 in all five small scenarios, so the candidate remains slower in each. Compared descriptively with the within-job feature-off-sefer / mimalloc estimates, the candidate estimate is lower in three cells—`grow64`, `growmix`, and `phase`—and higher in two—`regrow` and `wild`. These are within-job observations, not pooled results.
   - **Options:** Treat the three lower estimates as evidence of partial progress; treat the gap as still open because every candidate / mimalloc estimate remains above 1; or request further evidence.
   - **Recommendation:** Defer whether any part of #362 is considered closed to the owner after weighing these descriptive results; do not pool measurements or infer broader behavior.

The owner decision remains open. The default remains unchanged.

## Addendum 2026-12-12

Verification recomputation from `docs/perf/p419/results/*/raw.jsonl.gz` (read-only, no re-measurement) confirmed: wild candidate (`sefer_carve1[feature_on]`) median peak RSS 193.7 MiB vs feature-off sefer 121.1 MiB (×1.5996, +72.6 MiB; `rss_breach=true`), and grow64 candidate / feature-off sefer ratio 0.9267 [0.9018, 0.9523] with the feature-off sefer / mi control interval [1.2086, 1.2329] excluding 1, so `time_primary_ok=false` — matching the generated tables above.

Literal reading of the preregistered criterion (checked 2026-12-12 in `docs/perf/p419/p419_results_digest.py`, `cell_stats`): `time_primary_ok` requires the candidate / feature-off-sefer 95% interval to lie wholly below 1 (`ratios["primary"][2] < 1.0`) AND the feature-off-sefer / mimalloc control interval to include 1 (`ratios["control_off_sefer_vs_mi"][1] <= 1.0 <= ...[2]`). The control interval excludes 1 in each of the five small scenarios (grow64 [1.2086, 1.2329], growmix [1.1604, 1.1949], regrow [1.1872, 1.2319], wild [1.2376, 1.2849], phase [1.1303, 1.1792]), so `time_primary_ok` is false in all five; it is also false in the two guard cells `large` (1.0090, interval containing 1) and `vecgrow` (1.0138, interval containing 1) — but for the guards this boolean is not an acceptance criterion: `guard_ok` is a separate descriptive check of the two guard cells, and the small-scenario gate never applied it as one.

Additional recomputation from raw (2026-12-12; `docs/perf/p419/results/*/raw.jsonl.gz` streamed gzip into `python -B -I`, stdout only, per-job arms and medians/CI, no pooling of hosts or jobs), matching the summary CSV: `wild` absolute memory price — candidate (`sefer_carve1[feature_on]`) median peak RSS 193.7 MiB vs mimalloc 422.9 MiB; `grow64` candidate / mimalloc time 1.1312 [1.1011; 1.1620] (CSV `candidate_over_mi_ratio` 1.13116105 [1.10112652, 1.16201480]), whose lower bound 1.1011 already lies above the owner's 1.10 candidate / mimalloc performance threshold. Timing intervals are the geometric mean of the 12 per-repetition log ratios of `ns_per_op` with a two-sided 95% Student-t interval (n = 12, df = 11); RSS figures are arm medians of `peak_rss`; all within one job and one host, instrumented direct-call judge, not a `#[global_allocator]` result. Owner decision for future slots (recorded 2026-12-12, no code or default change here): two acceptance criteria — (1) candidate faster than base: the candidate / feature-off-sefer 95% upper bound below 1; and (2) candidate / mimalloc ≤ 1.10.
