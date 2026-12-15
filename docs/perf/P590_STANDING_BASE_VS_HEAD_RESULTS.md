# P590 — standing base vs head results (PR562 HEAD against pre-PR562 base)

## Result and scope

P590 is a documentation-only measurement package for two completed manual GitHub Actions runs of the standard P583 G1 production slot (`docs/perf/p583/p583_slot.yml`, no bench-internals), each 392 executions, seven scenarios, seven rounds per scenario, ABBA comparator blocks per round. BASE is CI run `49625246807` (slot commit `b03f01fc34c2de345b7c727e064e6a97deff96fa`, source commit `abac984f26bc37933d7c429bf96b0ca19e2791e0`, carrier branch `origin/p590-slot-base-run-20261215`). HEAD is CI run `49625283684` (slot commit `7055cc5f2c4f29a13e8b69d8432ecbe13a5af29e`, source PR562 head commit `1cad22649`, five `perf(runtime)` commits P590/P591 on top of main, NOT merged into main as of this report; no merge is promised or decided here). This report compares these two runs only; it does not decide whether the goal is met as a product, makes no cause attribution, and authorizes no code or default change. All numbers in the generated block below and in the summary CSV are produced by the digest from the archived reducer outputs, never entered by hand.

## Provenance and protocol

Both runs executed on GitHub-hosted runners of the same hardware class: CPU `AMD EPYC 9V74 80-Core Processor`, kernel `7.0.0-1020-azure`, THP `always [madvise] never` (effective mode `madvise`), rustc 1.100.1, cargo 1.100.1, glibc 2.43, mimalloc 0.1.52 (from `Cargo.lock` of each slot tree). `host.txt` reports the hostname `runnervm5g69j` for BOTH runs. Caveat: an identical VM hostname does NOT prove the same physical machine — each hosted-runner job is a fresh VM instance, so the two runs are different VM instances even though both archived `host.txt` files carry the same name; inter-run noise of this host class is NOT quantified by this package. rustc, kernel image, libc and mimalloc version being equal does not establish host equivalence either.

**Allocator layer under test:** example `g1_wild_judge`; arms are direct calls to the allocator arm implementations inside that example binary; `System` here is a participating arm; this does not establish either allocator as `#[global_allocator]`.

Arms are direct calls to the allocator arm implementations inside the `g1_wild_judge` example binary; this does not establish either allocator as `#[global_allocator]` (`System` here is a participating arm). Each execution is an independent process; `ns_per_op` excludes sampler time; corrected paired statistics follow the P583 protocol: paired geometric mean and two-sided 95% corrected paired t interval over seven round ratios (df=6, t=2.447); time verdict PARITY iff the full-precision upper bound is <= 1.10; RSS values are median peak RSS; memory breach requires BOTH Sefer/comparator median RSS ratio > 1.10 AND signed median delta > 64 MiB.

## What this comparison can and cannot say

The reducer confidence intervals are within-run only. The difference between two separate runs on two different VM instances carries an inter-run noise component that this package does not measure. Therefore a few-percent HEAD/BASE change in any cell below is NOT established as an effect; only changes far outside both the within-run interval and any plausible cross-run noise would be candidates, and even then the cause is not established. Cross-run time-verdict differences between reports on different hosts are documented context for host dependence and are NOT to be read as improvement or deterioration: the P583 run (Intel Xeon Platinum 6975P-C on AWS) shows PARITY for `regrow`, `wild` and `phase` (Sefer against mimalloc, the code of main at that time), whereas BOTH runs of this P590 package (AMD EPYC 9V74, GitHub-hosted) and the P470 run (AMD EPYC 7763) show SLOWER for those same scenarios. This is context of different runs on different hosts, not an effect claim in either direction, and no mechanism or cause is claimed for the verdict differences. No mechanism is claimed for any speed or memory difference.

## Corrected paired time and peak RSS, HEAD vs BASE

Summary CSV: `docs/perf/P590_STANDING_BASE_VS_HEAD_RESULTS_summary.csv`. The derived `mi/System` control column is computed from the two reducer GMs of each run ((Sefer/System)/(Sefer/mi)); it is labeled DERIVED, is not reducer output, and carries no confidence interval.

<!-- P590-GENERATED-START -->
Numbers in this block are produced by `docs/perf/p590/p590_results_digest.py` from the archived reducer outputs of both runs; decisions use full-precision unrounded values.

## Corrected paired time and peak RSS: BASE run


| Scenario | Comparator | Point GM [corrected 95% CI] | Time verdict | Sefer / comparator median peak RSS (bytes) | RSS ratio | Signed delta (MiB) | Memory verdict |
|---|---|---:|---|---:|---:|---:|---|
| grow64 | Sefer / mi | 1.2501 [1.2341, 1.2663] | SLOWER | 1367207936 / 1218398208 | 1.122 | +141.9 | BREACH |
| grow1k | Sefer / mi | 1.0344 [1.0057, 1.0640] | PARITY | 1173620736 / 1092587520 | 1.074 | +77.3 | NO BREACH |
| growmix | Sefer / mi | 1.1676 [1.1585, 1.1768] | SLOWER | 1368317952 / 1218906112 | 1.123 | +142.5 | BREACH |
| regrow | Sefer / mi | 1.2092 [1.1757, 1.2437] | SLOWER | 692973568 / 617326592 | 1.123 | +72.1 | BREACH |
| large | Sefer / mi | 0.7205 [0.7115, 0.7296] | PARITY | 553465856 / 1287880704 | 0.430 | -700.4 | NO BREACH |
| wild | Sefer / mi | 1.2793 [1.2545, 1.3047] | SLOWER | 124921856 / 441260032 | 0.283 | -301.7 | NO BREACH |
| phase | Sefer / mi | 1.1398 [1.1274, 1.1523] | SLOWER | 329134080 / 573411328 | 0.574 | -233.0 | NO BREACH |
| grow64 | Sefer / System | 0.3967 [0.3938, 0.3995] | PARITY | 1367205888 / 1479268352 | 0.924 | -106.9 | NO BREACH |
| grow1k | Sefer / System | 0.1774 [0.1754, 0.1794] | PARITY | 1173604352 / 1101787136 | 1.065 | +68.5 | NO BREACH |
| growmix | Sefer / System | 0.2609 [0.2588, 0.2630] | PARITY | 1368348672 / 1122611200 | 1.219 | +234.4 | BREACH |
| regrow | Sefer / System | 0.3250 [0.3212, 0.3290] | PARITY | 692969472 / 568672256 | 1.219 | +118.5 | BREACH |
| large | Sefer / System | 3.2928 [3.2584, 3.3275] | SLOWER | 553449472 / 21743616 | 25.453 | +507.1 | BREACH |
| wild | Sefer / System | 0.7604 [0.7468, 0.7742] | PARITY | 124909568 / 37515264 | 3.330 | +83.3 | BREACH |
| phase | Sefer / System | 0.5056 [0.5030, 0.5082] | PARITY | 329132032 / 195932160 | 1.680 | +127.0 | BREACH |

## Corrected paired time and peak RSS: HEAD run


| Scenario | Comparator | Point GM [corrected 95% CI] | Time verdict | Sefer / comparator median peak RSS (bytes) | RSS ratio | Signed delta (MiB) | Memory verdict |
|---|---|---:|---|---:|---:|---:|---|
| grow64 | Sefer / mi | 1.0976 [1.0821, 1.1134] | SLOWER | 1367226368 / 1218416640 | 1.122 | +141.9 | BREACH |
| grow1k | Sefer / mi | 0.9529 [0.9290, 0.9775] | PARITY | 1173610496 / 1092581376 | 1.074 | +77.3 | NO BREACH |
| growmix | Sefer / mi | 1.1158 [1.1011, 1.1308] | SLOWER | 1368336384 / 1218865152 | 1.123 | +142.5 | BREACH |
| regrow | Sefer / mi | 1.1459 [1.1229, 1.1692] | SLOWER | 692992000 / 617256960 | 1.123 | +72.2 | BREACH |
| large | Sefer / mi | 0.7528 [0.7324, 0.7737] | PARITY | 553441280 / 1287878656 | 0.430 | -700.4 | NO BREACH |
| wild | Sefer / mi | 1.3022 [1.2798, 1.3251] | SLOWER | 124907520 / 441284608 | 0.283 | -301.7 | NO BREACH |
| phase | Sefer / mi | 1.1658 [1.1565, 1.1752] | SLOWER | 329132032 / 573433856 | 0.574 | -233.0 | NO BREACH |
| grow64 | Sefer / System | 0.3462 [0.3410, 0.3513] | PARITY | 1367205888 / 1479282688 | 0.924 | -106.9 | NO BREACH |
| grow1k | Sefer / System | 0.1500 [0.1469, 0.1531] | PARITY | 1173610496 / 1101807616 | 1.065 | +68.5 | NO BREACH |
| growmix | Sefer / System | 0.2377 [0.2353, 0.2401] | PARITY | 1368326144 / 1122660352 | 1.219 | +234.3 | BREACH |
| regrow | Sefer / System | 0.2982 [0.2948, 0.3016] | PARITY | 692969472 / 568625152 | 1.219 | +118.6 | BREACH |
| large | Sefer / System | 2.9185 [2.8991, 2.9381] | SLOWER | 553437184 / 21741568 | 25.455 | +507.1 | BREACH |
| wild | Sefer / System | 0.7436 [0.7417, 0.7455] | PARITY | 124911616 / 37494784 | 3.331 | +83.4 | BREACH |
| phase | Sefer / System | 0.5013 [0.4958, 0.5069] | PARITY | 329127936 / 195956736 | 1.680 | +127.0 | BREACH |

## HEAD vs BASE (HEAD/BASE change per comparator)

Change = HEAD GM divided by BASE GM for the same scenario and comparator (numerator/denominator = HEAD/BASE GM, same metric and run pair).
Effect difference = (HEAD/BASE change for Sefer / System) minus (HEAD/BASE change for Sefer / mi), in percentage points of the two ratios.
Derived control mi/System = (Sefer/System GM) / (Sefer/mi GM) within each run; DERIVED from reducer outputs, not reducer output itself; no CI is printed for it.

| Scenario | Sefer/mi HEAD/BASE (HEAD GM / BASE GM) | Sefer/System HEAD/BASE (HEAD GM / BASE GM) | Effect difference (pp) | Derived mi/System BASE | Derived mi/System HEAD | Derived change (HEAD/BASE) |
|---|---:|---:|---:|---:|---:|---:|
| grow64 | 1.0976 / 1.2501 = 0.8780 (-12.20%) | 0.3462 / 0.3967 = 0.8727 (-12.73%) | -0.54 | 0.3173 | 0.3154 | 0.9939 (-0.61%) |
| grow1k | 0.9529 / 1.0344 = 0.9212 (-7.88%) | 0.1500 / 0.1774 = 0.8454 (-15.46%) | -7.58 | 0.1715 | 0.1574 | 0.9178 (-8.22%) |
| growmix | 1.1158 / 1.1676 = 0.9556 (-4.44%) | 0.2377 / 0.2609 = 0.9111 (-8.89%) | -4.45 | 0.2234 | 0.2130 | 0.9534 (-4.66%) |
| regrow | 1.1459 / 1.2092 = 0.9476 (-5.24%) | 0.2982 / 0.3250 = 0.9173 (-8.27%) | -3.03 | 0.2688 | 0.2602 | 0.9680 (-3.20%) |
| large | 0.7528 / 0.7205 = 1.0448 (+4.48%) | 2.9185 / 3.2928 = 0.8864 (-11.36%) | -15.84 | 4.5701 | 3.8772 | 0.8484 (-15.16%) |
| wild | 1.3022 / 1.2793 = 1.0179 (+1.79%) | 0.7436 / 0.7604 = 0.9780 (-2.20%) | -4.00 | 0.5943 | 0.5710 | 0.9607 (-3.93%) |
| phase | 1.1658 / 1.1398 = 1.0228 (+2.28%) | 0.5013 / 0.5056 = 0.9916 (-0.84%) | -3.12 | 0.4436 | 0.4300 | 0.9694 (-3.06%) |

Goal rule (computed from flags, HEAD vs mimalloc only).
Scenarios with corrected 95% CI upper bound > 1.10 (HEAD vs mi): grow64, growmix, phase, regrow, wild.
Scenarios with the dual memory rule breached (HEAD vs mi): grow64, growmix, regrow.
Scenarios meeting BOTH conditions (intersection of the two lists above): grow64, growmix, regrow.
<!-- P590-GENERATED-END -->

## Reproduction and verification

The stdlib-only digest verifies the archive SHA-256 and per-member SHA-256 (each member is individually gzip-compressed; hashes are of the decompressed bytes), rejects unsafe archive paths, duplicates, forbidden stderr/binary members and machine paths in any member's raw bytes, safely extracts to a temporary tree, reruns the official `docs/perf/p583/p583_slot_tools.py reduce` against both archived runs, compares `reduced/result.json` semantically and the reduced CSV/MD outputs after CRLF normalization, then regenerates the block above and the CSV. Source directories of the runs are accepted only as CLI arguments and never stored in repository files.

```text
python -B -I docs/perf/p590/p590_results_digest.py --selftest
python -B -I docs/perf/p590/p590_results_digest.py --write
python -B -I docs/perf/p590/p590_results_digest.py --check-report docs/perf/P590_STANDING_BASE_VS_HEAD_RESULTS.md
python -B -I docs/perf/p590/p590_results_digest.py --print
```

The archive is `docs/perf/p590/results/p590-base-49625246807-head-49625283684.tar.gz`; its SHA-256 and per-member SHA-256 values are in `docs/perf/p590/results/manifest.sha256.json`. The archive excludes `.stderr` files and the judge binary by construction and re-checks that policy on every verification.
