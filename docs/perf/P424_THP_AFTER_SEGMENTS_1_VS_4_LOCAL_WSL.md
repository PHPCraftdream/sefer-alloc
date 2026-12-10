# P424 — `huge_page_after_segments` 1 versus 4, local WSL2 measurement (measurement-only)

**Status: measurement-only `bench` evidence from a LOCAL run on one developer workstation (WSL2).** No runtime code and no shipped default changed. The owner asked for a local measurement on 2026-12-10 (task #390); the repository default measurements otherwise run on CI. Companion digest CSV: [`P424_THP_AFTER_SEGMENTS_1_VS_4_LOCAL_WSL_summary.csv`](P424_THP_AFTER_SEGMENTS_1_VS_4_LOCAL_WSL_summary.csv); raw records, host and build identity, the runner and the digest script are under `docs/perf/p424/`.

## 1. Question and scope

P418 recorded that the threshold `huge_page_after_segments` (the number of small-segment reservations that are made before the huge-page hint starts; default 1 since task #283) had never been compared directly, 1 against 4, on the current code: the historical P238 comparison was against a threshold of 16. This run compares 1 and 4 inside the one judge arm that takes the knob, on the five small scenarios and three guard scenarios, with mimalloc as the common reference.

**Entry point under test:** direct allocator calls from the G1 judge (`examples/g1_wild_judge`), arm `sefer_pool` (the judge's fixed-ceiling pool arm, 1024-segment small pool); not the default `sefer` arm and not a `#[global_allocator]` chain. The judge consumes `WJ_THP` at BUILD time only for `sefer_pool`; the default `sefer` arm ignores it although its record prints `thp_req`.

## 2. Identity, host and method

- Source: `main` at `59e921d75793043835c3bb86903f97b8a4d5c42b` (clean checkout, no local edits). Two clean timing binaries from that tree, built with `WJ_THP=1` and `WJ_THP=4` (features `production internals`, separate target directories, low priority, 4 jobs), and two diagnostic binaries (`production internals bench-internals alloc-decommit`) used only for the configuration and mechanism evidence. Binary hashes and the exact build commands are in `docs/perf/p424/results/machine.txt`.
- Host: WSL2 on a Windows 10 workstation, Intel Core i7-11800H (16 logical cores), kernel 6.18.33.2-microsoft-standard-WSL2, THP `madvise`. **Noise caveat:** other developer tooling (compilers, agents) was running on the Windows host during the runs and was not measured; hosted CI runners are quieter. Absolute numbers must not be compared with CI results.
- Method: for every scenario and repetition the three labels (`t1` = `sefer_pool` from the `WJ_THP=1` binary, `t4` = `sefer_pool` from the `WJ_THP=4` binary, `mi` = the mimalloc arm) ran once, in a rotated order (the rotation offset advances with repetition and scenario), at scale 1 and seed 1. 40 repetitions for the five small scenarios, 20 for `vecgrow`, `large` and `large_dense`; no failed or invalid launch (`failures.txt` is empty). One checksum per scenario across all arms is asserted by the digest.
- Statistics: per-repetition ratio of root `ns_per_op`, geometric mean, two-sided Student-t 95% interval over the log ratios. Memory: medians of root `peak_rss`; violation iff the peak RSS ratio is above 1.10 AND the delta is above 64 MiB. Every table is generated from the committed raw records by `docs/perf/p424/p424_digest.py`.

## 3. A negative control that was run first (important for reading the timing)

The first full run used the judge's default `sefer` arm for both binaries. That arm does not consume `WJ_THP`, so the two binaries behave identically; their faults, peak RSS and huge-page-backed peak came out identical in every scenario. Their timing ratio is therefore a measure of the **build-to-build noise floor** of this setup, not of the knob. It is kept as a control:

<!-- BEGIN GENERATED P424 CONTROL (docs/perf/p424/p424_digest.py, verbatim) -->
### Generated P424 control digest: default sefer arm, two builds, identical behaviour

Paired geometric means of root `ns_per_op` with 95% Student-t intervals over per-repetition log ratios; memory uses medians of root `peak_rss`; faults and huge-page-backed peak are medians over all runs of the label.
Memory rule: violation iff peak RSS ratio > 1.10 AND delta > 64 MiB.

| scenario | pairs | t4/t1 time [95% CI] | t1/mi time [95% CI] | t4/mi time [95% CI] | t4/t1 peak RSS | t4-t1 delta MiB | memory rule | t4/t1 faults | t1 faults | t4 faults | t4-t1 anon huge peak MiB | thp_req readback t1 / t4 |
|---|---:|---|---|---|---:|---:|---|---:|---:|---:|---:|---|
| grow64 | 40 | 1.1248 [1.0283; 1.2304] | 1.0648 [0.9894; 1.1459] | 1.1976 [1.0819; 1.3258] | 1.0000 | 0.0 | ok | 1.0000 | 36191 | 36191 | 0.0 | 1 / 4 |
| growmix | 40 | 0.9865 [0.8552; 1.1379] | 1.2886 [1.1659; 1.4242] | 1.2712 [1.1248; 1.4366] | 1.0000 | -0.0 | ok | 1.0000 | 9080 | 9080 | 0.0 | 1 / 4 |
| regrow | 40 | 1.0053 [0.9203; 1.0980] | 1.1495 [1.0397; 1.2709] | 1.1556 [1.0642; 1.2547] | 1.0000 | -0.0 | ok | 1.0000 | 8254 | 8254 | 0.0 | 1 / 4 |
| wild | 40 | 1.0084 [0.9784; 1.0392] | 0.9094 [0.8633; 0.9580] | 0.9170 [0.8743; 0.9618] | 1.0001 | 0.0 | ok | 1.0000 | 8897 | 8897 | 0.0 | 1 / 4 |
| phase | 40 | 0.9978 [0.9551; 1.0426] | 0.9810 [0.9195; 1.0466] | 0.9789 [0.9091; 1.0541] | 0.9999 | -0.0 | ok | 1.0001 | 6609 | 6610 | 0.0 | 1 / 4 |
| vecgrow | 20 | 1.0219 [0.8867; 1.1776] | 1.0617 [0.8607; 1.3096] | 1.0849 [0.9054; 1.3000] | 1.0000 | 0.0 | ok | 1.0000 | 1872 | 1872 | 0.0 | 1 / 4 |
| large | 20 | 0.9158 [0.6384; 1.3138] | 0.5530 [0.3936; 0.7770] | 0.5064 [0.3726; 0.6884] | 1.0000 | -0.0 | ok | 1.0000 | 4358 | 4358 | 0.0 | 1 / 4 |
| large_dense | 20 | 0.8506 [0.6825; 1.0600] | 1.4100 [1.0751; 1.8493] | 1.1993 [1.0096; 1.4248] | 1.0000 | 0.0 | ok | 1.0000 | 203859 | 203859 | 0.0 | 1 / 4 |
<!-- END GENERATED P424 CONTROL -->

In the control, `grow64` shows `t4/t1` = 1.12 with an interval that excludes 1 although both binaries run the same configuration: identical behaviour can differ by about 10% between two builds on this host (code layout and host noise). Timing differences below roughly 10 to 15% in this setup are therefore not attributable to the knob, and the intervals below must be read against that floor.

## 4. Configuration and mechanism evidence, then the result

The measurement is only meaningful if the arms actually ran with the labelled threshold and the threshold changed what the allocator did. The diagnostic binaries (one run per label and scenario, table second part below) show the resolved read-back `thp_res` equal to the requested value (1 and 4), zero configuration conflicts, and exactly three fewer hinted small segments with the threshold 4 in every scenario that has small segments; the fault counts and the huge-page-backed peak differ accordingly. This is the path-activation evidence the control lacked.

<!-- BEGIN GENERATED P424 RESULTS (docs/perf/p424/p424_digest.py, verbatim) -->
### Generated P424 measurement digest: arm sefer_pool, thresholds 1 and 4, local WSL2 run

Paired geometric means of root `ns_per_op` with 95% Student-t intervals over per-repetition log ratios; memory uses medians of root `peak_rss`; faults and huge-page-backed peak are medians over all runs of the label.
Memory rule: violation iff peak RSS ratio > 1.10 AND delta > 64 MiB.

| scenario | pairs | t4/t1 time [95% CI] | t1/mi time [95% CI] | t4/mi time [95% CI] | t4/t1 peak RSS | t4-t1 delta MiB | memory rule | t4/t1 faults | t1 faults | t4 faults | t4-t1 anon huge peak MiB | thp_req readback t1 / t4 |
|---|---:|---|---|---|---:|---:|---|---:|---:|---:|---:|---|
| grow64 | 40 | 0.9869 [0.8949; 1.0885] | 1.1128 [0.9945; 1.2452] | 1.0983 [0.9629; 1.2527] | 0.9994 | -0.8 | ok | 1.0799 | 35949 | 38823 | -12.0 | 1 / 4 |
| growmix | 40 | 0.9345 [0.7916; 1.1032] | 1.3049 [1.1191; 1.5215] | 1.2194 [1.0347; 1.4370] | 0.9994 | -0.7 | ok | 1.3162 | 9084 | 11957 | -12.0 | 1 / 4 |
| regrow | 40 | 1.0935 [0.9913; 1.2063] | 0.9717 [0.8782; 1.0751] | 1.0626 [0.9429; 1.1974] | 0.9989 | -0.8 | ok | 1.3527 | 8144 | 11016 | -12.0 | 1 / 4 |
| wild | 40 | 1.0371 [0.9243; 1.1636] | 0.8430 [0.7537; 0.9430] | 0.8743 [0.7732; 0.9887] | 0.9169 | -9.9 | ok | 1.0615 | 8900 | 9447 | -12.0 | 1 / 4 |
| phase | 40 | 0.9708 [0.9297; 1.0137] | 0.9629 [0.9114; 1.0172] | 0.9348 [0.8938; 0.9776] | 0.9879 | -3.8 | ok | 1.3475 | 6613 | 8911 | -12.0 | 1 / 4 |
| vecgrow | 20 | 0.9820 [0.8958; 1.0765] | 0.9001 [0.7950; 1.0191] | 0.8839 [0.7654; 1.0207] | 0.9999 | -0.0 | ok | 1.0005 | 1874 | 1875 | 0.0 | 1 / 4 |
| large | 20 | 0.9202 [0.6603; 1.2823] | 0.4545 [0.3366; 0.6137] | 0.4183 [0.3306; 0.5292] | 0.9798 | -10.6 | ok | 1.0776 | 4358 | 4696 | -12.0 | 1 / 4 |
| large_dense | 20 | 1.1604 [0.8660; 1.5548] | 1.2884 [1.0614; 1.5638] | 1.4950 [1.2020; 1.8593] | 0.9976 | -4.6 | ok | 1.0092 | 203858 | 205742 | -12.0 | 1 / 4 |

#### Configuration and mechanism evidence (diagnostic build, one run per label and scenario)

| scenario | label | thp_req | thp_res (resolved read-back) | hinted small segments | config conflicts | faults | huge-page-backed peak MiB |
|---|---|---:|---:|---:|---:|---:|---:|
| grow64 | t1 | 1 | 1 | 273 | 0 | 35953 | 1164.0 |
| grow64 | t4 | 4 | 4 | 270 | 0 | 38824 | 1152.0 |
| growmix | t1 | 1 | 1 | 310 | 0 | 9087 | 1270.0 |
| growmix | t4 | 4 | 4 | 307 | 0 | 11960 | 1258.0 |
| regrow | t1 | 1 | 1 | 155 | 0 | 8145 | 636.0 |
| regrow | t4 | 4 | 4 | 152 | 0 | 11016 | 624.0 |
| wild | t1 | 1 | 1 | 22 | 0 | 8901 | 88.0 |
| wild | t4 | 4 | 4 | 19 | 0 | 9444 | 76.0 |
| phase | t1 | 1 | 1 | 73 | 0 | 6615 | 296.0 |
| phase | t4 | 4 | 4 | 70 | 0 | 8908 | 284.0 |
| large_dense | t1 | 1 | 1 | 5 | 0 | 203862 | 1232.0 |
| large_dense | t4 | 4 | 4 | 2 | 0 | 205744 | 1220.0 |
<!-- END GENERATED P424 RESULTS -->

## 5. Reading of the results

OBSERVED (tables above, one host, local):

1. **The mechanism difference is small and constant.** With the threshold 4 exactly three fewer small segments are hinted than with 1 (the diagnostic table: 273 against 270, 310 against 307, 22 against 19, 5 against 2), so the huge-page-backed peak is 12 MiB lower (three 4 MiB segments) and about 2,900 more minor faults are taken in the growth scenarios. This is a fixed absolute amount of first-touch work, not a rate: it grows with nothing in the workload, so in relative terms it shows up only in short runs (for example +8% faults in `grow64`, but +32% to +35% in `growmix`, `regrow` and `phase`, whose total fault counts are small).
2. **Time: no difference attributable to the threshold.** Every `t4/t1` interval includes 1 in all eight scenarios; the five small scenarios have intervals of roughly 10% to 20% around the mean, `large` and `large_dense` are wider (about 0.66 to 1.28 and 0.87 to 1.56 with 20 pairs). This is a null at the resolution of this setup (see the noise floor in section 3), not evidence of equality.
3. **Peak RSS: the threshold 4 is not higher.** The medians are equal or slightly lower with the threshold 4 (for example `wild` -9.9 MiB, `phase` -3.8 MiB, `large` -10.6 MiB); no scenario violates the memory rule.
4. **Against mimalloc** (same host, within one repetition): `t1/mi` is above 1 in `growmix` (1.30 [1.12; 1.52]) and `grow64` (1.11 [0.99; 1.25]) and below 1 in `wild` (0.84 [0.75; 0.94]); this is a local, noisy reference, not a replacement for the CI numbers.

INFERRED: a fixed cost of about 12 MiB of first touches (about 2,900 faults) is far below what this noise floor can resolve for the scenario durations here, which is consistent with the time null. A short-lived process that allocates only a few segments is where the threshold could matter; this run did not measure such a workload.

## 6. Consequences and limits

- No default change. Nothing here argues for moving `huge_page_after_segments` from 1 to 4: the only measured effects are about 2,900 more minor faults and 12 MiB less huge-page-backed memory, with no demonstrated time gain or loss.
- **Judge hazard found:** the default `sefer` arm prints `thp_req = WJ_THP` but does not use it; only `sefer_pool` does. A comparison through the default arm measures only build noise (section 3). A future CI slot should either use `sefer_pool` for both thresholds or add a default-config arm that takes only this knob (the pattern of the `sefer_rmmin1` arm), so the comparison is on the shipped configuration rather than on the pool arm, and ideally one binary serves both thresholds so that layout noise cancels.
- Limits: one local host with unmeasured background load; two builds per comparison (layout noise); the pool arm, not the default arm; direct-call judge; instrumented diagnostic binaries were used only for the evidence table, never for timing.
