# P410 — Realloc-move THP minimum results (measurement-only)

**Status: measurement-only `bench` evidence.** This report documents the completed P410 slot runs; this work changes no runtime code and no shipped default. The option remains opt-in: the `huge_page_realloc_min_bytes` default is `None`/off, inheriting the existing default policy. The companion digest CSV is [`P410_REALLOC_MOVE_THP_MIN_RESULTS_summary.csv`](P410_REALLOC_MOVE_THP_MIN_RESULTS_summary.csv) (`docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS_summary.csv`); source evidence and hashes are in [`p410/results/README.md`](p410/results/README.md).

## Scope and method

**Entry point under test:** direct allocator calls from the G1 judge; synthetic substrate/direct-call workload, not a `#[global_allocator]` production chain. The judge exercises direct allocator calls (no `#[global_allocator]`). Timing builds used `production internals bench-internals`; guard builds used `production internals bench-internals alloc-decommit`. All reported time measures include bench-internals instrumentation, including the P371 counters. These are instrumented measurements only, not uninstrumented speed claims. Timing primary is the timed-region counter divided by operations; the separately reported root `ns_per_op` is judge-recorded and is not wall-time divided by ops. Guard primary and timing diagnostic distinctions are encoded explicitly in the generated block.

Runs A and B use slot source commit `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69`; run C uses `b47bee5076d0a3f6d53230b0148f8862f0d71e8b`; all share base `8006a4d6af0750c8dc18bfc0bc71cb5adde7b143`. Run A completed cold x2 and x1p25 timing; its warm x2 attempt failed before any measured JSON. Run B completed the guard jobs. Run C is the successful warm-only follow-up. The C slot differs only in its matrix scenario (`scenario: [realloc_x2_warm]`) and in the judge activation-oracle scope fix, limited to `grow64/growmix/regrow/wild/phase`; it is not pooled with the A/B source commit.

Run A's warm failure was the task owner's P371 activation-oracle defect: it incorrectly required cursor events in every scenario. The warmed x2 measured portion does not refill; the first Sefer smoke exited 2 before producing JSON. The oracle defect was corrected by a separate oracle-fix PR (no PR number asserted here). The failure evidence contains only `bin.sha256`, `machine.txt`, and `status.txt`; there is no raw record or summary for that failed attempt.

The complete generated measurements follow. Its tables report paired comparisons within jobs only, source identity and host metadata, independent timing/guard measures, RSS results, attempt-oracle counts, and source-summary comparison status. The preregistered timing decision criterion is the `rmmin1/sefer` 95% upper bound <= 1.00 on warm x2; cold x2 and x1p25 comparisons are informational. The guard criterion applies to each of the five guard scenarios; its flags are shown in the generated table. The dual RSS breach requires both ratio above 1.10 and delta above 64 MiB.

<!-- BEGIN GENERATED P410 RESULTS (docs/perf/p410/p410_results_digest.py, verbatim) -->
### Generated P410 measurement digest (recomputed from committed raw records)

Source commits: A/B `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69`; C `b47bee5076d0a3f6d53230b0148f8862f0d71e8b`; shared base `8006a4d6af0750c8dc18bfc0bc71cb5adde7b143`.
All comparisons are paired within one job/host; different hosts; paired comparisons only within each job.
Primary timing metric is `realloc_counters.realloc_wall_ns / ops`; its independent diagnostic is judge-recorded root `ns_per_op`.
Primary guard metric is root `ns_per_op`; its independent diagnostic is `realloc_wall_ns / ops`. Intervals: paired per-rep log-ratio geometric mean, two-sided Student-t 95%, df=n-1; tcrit=2.022691 (40 pairs) and 2.262157 (10 pairs).

| job | CPU | kernel | HEAD | paired reps | metric | ratio | geometric mean [95% interval] | upper <= 1.00 |
|---|---|---|---|---:|---|---|---:|---|
| timing / realloc_x2_cold / 48497064555 | AMD EPYC 9V74 80-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | realloc_wall_ns_per_op | sefer_rmmin1/sefer | 0.5748 [0.5624; 0.5876] | yes |
| timing / realloc_x2_cold / 48497064555 | AMD EPYC 9V74 80-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | root_ns_per_op | sefer_rmmin1/sefer | 0.5536 [0.5408; 0.5667] | n/a |
| timing / realloc_x2_cold / 48497064555 | AMD EPYC 9V74 80-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | realloc_wall_ns_per_op | sefer_rmmin1/mi | 0.8771 [0.8405; 0.9153] | n/a |
| timing / realloc_x2_cold / 48497064555 | AMD EPYC 9V74 80-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | root_ns_per_op | sefer_rmmin1/mi | 0.8617 [0.8223; 0.9029] | n/a |
| timing / realloc_x2_cold / 48497064555 | AMD EPYC 9V74 80-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | realloc_wall_ns_per_op | sefer_rm1/sefer | 0.5717 [0.5579; 0.5857] | n/a |
| timing / realloc_x2_cold / 48497064555 | AMD EPYC 9V74 80-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | root_ns_per_op | sefer_rm1/sefer | 0.5504 [0.5368; 0.5643] | n/a |
| timing / realloc_x2_cold / 48497064555 | AMD EPYC 9V74 80-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | realloc_wall_ns_per_op | sefer/mi | 1.5258 [1.4610; 1.5936] | n/a |
| timing / realloc_x2_cold / 48497064555 | AMD EPYC 9V74 80-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | root_ns_per_op | sefer/mi | 1.5565 [1.4847; 1.6318] | n/a |
| timing / realloc_x2_warm / 48498280226 | AMD EPYC 7763 64-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `b47bee5076d0a3f6d53230b0148f8862f0d71e8b` | 40 | realloc_wall_ns_per_op | sefer_rmmin1/sefer | 0.5550 [0.5385; 0.5721] | yes |
| timing / realloc_x2_warm / 48498280226 | AMD EPYC 7763 64-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `b47bee5076d0a3f6d53230b0148f8862f0d71e8b` | 40 | root_ns_per_op | sefer_rmmin1/sefer | 0.5207 [0.5034; 0.5386] | n/a |
| timing / realloc_x2_warm / 48498280226 | AMD EPYC 7763 64-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `b47bee5076d0a3f6d53230b0148f8862f0d71e8b` | 40 | realloc_wall_ns_per_op | sefer_rmmin1/mi | 1.0434 [0.9832; 1.1074] | n/a |
| timing / realloc_x2_warm / 48498280226 | AMD EPYC 7763 64-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `b47bee5076d0a3f6d53230b0148f8862f0d71e8b` | 40 | root_ns_per_op | sefer_rmmin1/mi | 1.0465 [0.9776; 1.1202] | n/a |
| timing / realloc_x2_warm / 48498280226 | AMD EPYC 7763 64-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `b47bee5076d0a3f6d53230b0148f8862f0d71e8b` | 40 | realloc_wall_ns_per_op | sefer_rm1/sefer | 0.5596 [0.5387; 0.5812] | n/a |
| timing / realloc_x2_warm / 48498280226 | AMD EPYC 7763 64-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `b47bee5076d0a3f6d53230b0148f8862f0d71e8b` | 40 | root_ns_per_op | sefer_rm1/sefer | 0.5254 [0.5048; 0.5469] | n/a |
| timing / realloc_x2_warm / 48498280226 | AMD EPYC 7763 64-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `b47bee5076d0a3f6d53230b0148f8862f0d71e8b` | 40 | realloc_wall_ns_per_op | sefer/mi | 1.8800 [1.7830; 1.9823] | n/a |
| timing / realloc_x2_warm / 48498280226 | AMD EPYC 7763 64-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `b47bee5076d0a3f6d53230b0148f8862f0d71e8b` | 40 | root_ns_per_op | sefer/mi | 2.0097 [1.8938; 2.1327] | n/a |
| timing / realloc_x1p25 / 48497064555 | AMD EPYC 9V45 96-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | realloc_wall_ns_per_op | sefer_rmmin1/sefer | 0.9608 [0.9347; 0.9876] | yes |
| timing / realloc_x1p25 / 48497064555 | AMD EPYC 9V45 96-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | root_ns_per_op | sefer_rmmin1/sefer | 0.9576 [0.9293; 0.9867] | n/a |
| timing / realloc_x1p25 / 48497064555 | AMD EPYC 9V45 96-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | realloc_wall_ns_per_op | sefer_rmmin1/mi | 0.7049 [0.6892; 0.7209] | n/a |
| timing / realloc_x1p25 / 48497064555 | AMD EPYC 9V45 96-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | root_ns_per_op | sefer_rmmin1/mi | 0.6227 [0.6086; 0.6372] | n/a |
| timing / realloc_x1p25 / 48497064555 | AMD EPYC 9V45 96-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | realloc_wall_ns_per_op | sefer_rm1/sefer | 0.9503 [0.9231; 0.9783] | n/a |
| timing / realloc_x1p25 / 48497064555 | AMD EPYC 9V45 96-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | root_ns_per_op | sefer_rm1/sefer | 0.9444 [0.9176; 0.9720] | n/a |
| timing / realloc_x1p25 / 48497064555 | AMD EPYC 9V45 96-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | realloc_wall_ns_per_op | sefer/mi | 0.7336 [0.7129; 0.7549] | n/a |
| timing / realloc_x1p25 / 48497064555 | AMD EPYC 9V45 96-Core Processor (4 logical cores) | Linux 7.0.0-1020-azure x86_64 GNU/Linux | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 40 | root_ns_per_op | sefer/mi | 0.6503 [0.6303; 0.6709] | n/a |
| guard / large / 48497073815 | AMD EPYC 9V45 96-Core Processor (4 logical cores) | not recorded | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 10 | root_ns_per_op | sefer_rmmin1/sefer | 0.9858 [0.9633; 1.0088] | no |
| guard / large / 48497073815 | AMD EPYC 9V45 96-Core Processor (4 logical cores) | not recorded | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 10 | realloc_wall_ns_per_op | sefer_rmmin1/sefer | 0.9824 [0.9568; 1.0085] | n/a |
| guard / large_dense / 48497073815 | Intel(R) Xeon(R) 6975P-C (4 logical cores) | not recorded | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 10 | root_ns_per_op | sefer_rmmin1/sefer | 1.0002 [0.9962; 1.0042] | no |
| guard / large_dense / 48497073815 | Intel(R) Xeon(R) 6975P-C (4 logical cores) | not recorded | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 10 | realloc_wall_ns_per_op | sefer_rmmin1/sefer | 0.9998 [0.9953; 1.0043] | n/a |
| guard / large_dense / 48497073815 | Intel(R) Xeon(R) 6975P-C (4 logical cores) | not recorded | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 10 | root_ns_per_op | sefer_rmmin1/mi | 1.7815 [1.7708; 1.7923] | n/a |
| guard / large_dense / 48497073815 | Intel(R) Xeon(R) 6975P-C (4 logical cores) | not recorded | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 10 | realloc_wall_ns_per_op | sefer_rmmin1/mi | 1.8719 [1.8600; 1.8839] | n/a |
| guard / wild / 48497073815 | AMD EPYC 9V74 80-Core Processor (4 logical cores) | not recorded | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 10 | root_ns_per_op | sefer_rmmin1/sefer | 1.0039 [0.9920; 1.0158] | no |
| guard / wild / 48497073815 | AMD EPYC 9V74 80-Core Processor (4 logical cores) | not recorded | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 10 | realloc_wall_ns_per_op | sefer_rmmin1/sefer | 1.0024 [0.9897; 1.0153] | n/a |
| guard / phase / 48497073815 | AMD EPYC 9V74 80-Core Processor (4 logical cores) | not recorded | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 10 | root_ns_per_op | sefer_rmmin1/sefer | 0.9923 [0.9822; 1.0025] | no |
| guard / phase / 48497073815 | AMD EPYC 9V74 80-Core Processor (4 logical cores) | not recorded | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 10 | realloc_wall_ns_per_op | sefer_rmmin1/sefer | 0.9923 [0.9824; 1.0024] | n/a |
| guard / vecgrow / 48497073815 | AMD EPYC 7763 64-Core Processor (4 logical cores) | not recorded | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 10 | root_ns_per_op | sefer_rmmin1/sefer | 0.9844 [0.9815; 0.9873] | yes |
| guard / vecgrow / 48497073815 | AMD EPYC 7763 64-Core Processor (4 logical cores) | not recorded | `d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69` | 10 | realloc_wall_ns_per_op | sefer_rmmin1/sefer | 0.9810 [0.9783; 0.9836] | n/a |

| job | arm | median peak RSS (MiB) | ratio vs sefer | delta (MiB) | dual-rule breach |
|---|---|---:|---:|---:|---|
| timing / realloc_x2_cold / 48497064555 | sefer | 5.3 | 1.0000 | 0.0 | no |
| timing / realloc_x2_cold / 48497064555 | sefer_rmmin1 | 7.3 | 1.3740 | 2.0 | no |
| timing / realloc_x2_cold / 48497064555 | sefer_rm1 | 7.3 | 1.3726 | 2.0 | no |
| timing / realloc_x2_cold / 48497064555 | mi | 20.9 | 3.9049 | 15.5 | no |
| timing / realloc_x2_warm / 48498280226 | sefer | 5.3 | 1.0000 | 0.0 | no |
| timing / realloc_x2_warm / 48498280226 | sefer_rmmin1 | 7.3 | 1.3754 | 2.0 | no |
| timing / realloc_x2_warm / 48498280226 | sefer_rm1 | 7.3 | 1.3768 | 2.0 | no |
| timing / realloc_x2_warm / 48498280226 | mi | 20.9 | 3.9168 | 15.5 | no |
| timing / realloc_x1p25 / 48497064555 | sefer | 3.5 | 1.0000 | 0.0 | no |
| timing / realloc_x1p25 / 48497064555 | sefer_rmmin1 | 3.5 | 1.0011 | 0.0 | no |
| timing / realloc_x1p25 / 48497064555 | sefer_rm1 | 3.5 | 1.0000 | 0.0 | no |
| timing / realloc_x1p25 / 48497064555 | mi | 8.9 | 2.5088 | 5.3 | no |
| guard / large / 48497073815 | sefer | 527.9 | 1.0000 | 0.0 | no |
| guard / large / 48497073815 | sefer_rmmin1 | 527.9 | 1.0000 | -0.0 | no |
| guard / large / 48497073815 | mi | 1228.3 | 2.3267 | 700.4 | YES |
| guard / large_dense / 48497073815 | sefer | 1944.4 | 1.0000 | 0.0 | no |
| guard / large_dense / 48497073815 | sefer_rmmin1 | 1944.4 | 1.0000 | 0.0 | no |
| guard / large_dense / 48497073815 | mi | 1810.3 | 0.9311 | -134.0 | no |
| guard / wild / 48497073815 | sefer | 119.2 | 1.0000 | 0.0 | no |
| guard / wild / 48497073815 | sefer_rmmin1 | 119.2 | 1.0000 | 0.0 | no |
| guard / wild / 48497073815 | mi | 420.8 | 3.5304 | 301.6 | YES |
| guard / phase / 48497073815 | sefer | 313.9 | 1.0000 | 0.0 | no |
| guard / phase / 48497073815 | sefer_rmmin1 | 313.9 | 1.0000 | -0.0 | no |
| guard / phase / 48497073815 | mi | 546.8 | 1.7417 | 232.8 | YES |
| guard / vecgrow / 48497073815 | sefer | 289.2 | 1.0000 | 0.0 | no |
| guard / vecgrow / 48497073815 | sefer_rmmin1 | 289.2 | 0.9999 | -0.0 | no |
| guard / vecgrow / 48497073815 | mi | 302.0 | 1.0443 | 12.8 | no |

| timing job | rmmin1 advice attempts per measured record | total attempts |
|---|---:|---:|
| realloc_x2_cold / 48497064555 | 1 | 40 |
| realloc_x2_warm / 48498280226 | 1 | 40 |
| realloc_x1p25 / 48497064555 | 0 | 0 |

| guard scenario | primary interval width (upper - lower) |
|---|---:|
| large / 48497073815 | 0.0455 |
| large_dense / 48497073815 | 0.0080 |
| wild / 48497073815 | 0.0238 |
| phase / 48497073815 | 0.0203 |
| vecgrow / 48497073815 | 0.0058 |

Source-summary comparison (primary ratio/interval pairs and RSS values; source display precision is preserved, parsed values compared at four decimals):

- `timing / realloc_x2_cold / 48497064555`: primary ratios=MATCH, RSS=MATCH, overall=MATCH.
- `timing / realloc_x2_warm / 48498280226`: primary ratios=MATCH, RSS=MATCH, overall=MATCH.
- `timing / realloc_x1p25 / 48497064555`: primary ratios=MATCH, RSS=MATCH, overall=MATCH.
- `guard / large / 48497073815`: primary ratios=MATCH, RSS=MATCH, overall=MATCH.
- `guard / large_dense / 48497073815`: primary ratios=MATCH, RSS=MATCH, overall=MATCH.
- `guard / wild / 48497073815`: primary ratios=MATCH, RSS=MATCH, overall=MATCH.
- `guard / phase / 48497073815`: primary ratios=MATCH, RSS=MATCH, overall=MATCH.
- `guard / vecgrow / 48497073815`: primary ratios=MATCH, RSS=MATCH, overall=MATCH.

Generated observation: warm `sefer_rmmin1/mi` primary upper is 1.1074; distance above the 1.10 parity reference is 0.0074.
Historical P405 ordinary `sefer/mi` primary references (different hosts; descriptive only):
- `realloc_x2_cold` current 1.5258; P405 historical 1.5506 (different hosts; no code-effect inference).
- `realloc_x2_warm` current 1.8800; P405 historical 1.1040 (different hosts; no code-effect inference).
- `realloc_x1p25` current 0.7336; P405 historical 0.2848 (different hosts; no code-effect inference).
Generated memory interpretation: timing rmmin1 RSS medians are compared with `sefer` in the RSS table; guard rmmin1 RSS deltas are zero at displayed precision. The guard `mi` breach flags compare each arm with base `sefer`; they are not rmmin1 owner-criterion violations.
Generated timing-memory observation for cold x2: rmmin1 median 7.3 MiB vs sefer 5.3 MiB; delta 2.0 MiB and ratio 1.37 from the small base.
Failed Run A warm attempt evidence: three files only (`bin.sha256`, `machine.txt`, `status.txt`); first Sefer smoke exited 2 before any measured JSON because the oracle demanded cursor events in a warmed scenario with no refill.

Cross-study context only: P405 warm `rm1/mi` was 0.8318 (about 0.832) on a different host; this is not a same-host effect estimate.

<!-- END GENERATED P410 RESULTS -->

## Owner evaluation (not a new rule)

The slot criterion outcome is per the generated upper-bound column; only `rmmin1/sefer` determines that criterion. The ten-pair guard intervals that span 1.00 have their primary absolute widths (upper minus lower) shown in the generated block. As an owner evaluation—not a new rule—I assess the `<= 1.00` criterion in those cells as mainly noise-like if there is no effect: the intervals include 1.00, and the generated widths show the uncertainty scale. The x1p25 scenario stays below the 1 MiB advice-activation threshold (the generated attempt row records zero attempts). Its generated primary timing `sefer_rmmin1/sefer` ratio row for `realloc_x1p25` is within about 4% of equality; as owner evaluation, I read that arm-to-arm difference as background noise rather than a material effect. In particular, a `YES` breach on guard `mi` compares `mi` against `sefer`; it is not an `rmmin1` violation. The guard `rmmin1` RSS rows show no meaningful/detected memory increase at the displayed precision. Timing `rmmin1` RSS is higher by the generated delta from a small Sefer baseline, while the dual rule is not breached because the delta condition is not met.

The warm `rmmin1/mi` interval's upper bound exceeds the 1.10 parity reference by the generated amount on this host. P405's warm `rm1/mi` is shown only as different-host context in the generated block. The ordinary `sefer/mi` observations are notably less favorable than P405 in warm x2 and x1p25, while cold x2 is not; this is not a demonstrated code regression or cross-host effect. Each job's arms share a host, but jobs use different hosts: the generated block lists the observed CPU per job. The guard machine artifacts do not record a kernel string, so the block says `not recorded` for those jobs. Cross-job or absolute timing comparisons are not interpreted.

## What is NOT established

- A host effect: there is one host pair per scenario, and no same-host all-three-scenario paired comparison.
- Uninstrumented speed, or real-program impact: this is a synthetic direct-call G1 workload.
- The effect of alternative minimum thresholds; 512 KiB, 2 MiB, and 4 MiB were not measured here.
- A default-change decision. The shipped default remains off/`None`.

## Recommendation and next evidence

Keep the option opt-in and do not change the default based on this one slot. Further evidence should repeat warm x2 across hosts within a single comparable job set, sweep the candidate thresholds, and evaluate guard-rule/noise behavior before any owner decision.

## Reproduction and verification

From the repository root, regenerate the digest and CSV with `python -B -I docs/perf/p410/p410_results_digest.py`; verify the embedded block with `python -B -I docs/perf/p410/p410_results_digest.py --check-report docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md`. The digest calls the existing standalone validator on every successful raw file, checks deterministic counts/arms/oracles and source HEADs, computes both primary and diagnostic ratios plus RSS and attempt counts, and compares each copied `p410_summary.md` with recomputation. Raw files are retained as-is below the documented raw-size threshold and gzip-compressed above it; compressed raw is compared by decoded bytes. The failed warm attempt has no raw file. No measurements were run for this deliverable.
