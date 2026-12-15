# P504 — compact small-segment prefix: measured results (measurement-only)

## Result and scope

P504 is a completed measurement-only run (GitHub Actions run `49612174155`): eight scenarios, each measured in its own single job on its own hosted runner; one dispatch, one run, no pooling. The reducer verdict is `OVERALL: NO-GO`. NO-GO is a valid collected-data outcome: it is produced by the predeclared criteria of `docs/perf/p504/p504_reducer.mjs` (the time criterion C2 fails in the cells listed below, the memory criterion C3 holds in every cell) and is not, by itself, evidence of a regression of the default build. The `compact-segment-prefix` feature remains opt-in and is NOT part of `production`; the runtime default is unchanged, and any promotion/default decision belongs to a separate owner decision.

## Provenance and protocol

Slot commit `3bae6e172278e4c05ebeae7efa66b640a98d282c`; base main `abac984f26bc37933d7c429bf96b0ca19e2791e0`; CI run `49612174155`; workflow label `ubuntu-latest`. The aggregate job's runner image metadata reports Ubuntu 26.04.1 LTS (image `ubuntu-26.04`, release `20261129.15.1`); this is the image metadata of the aggregate job quoted from the run log, with the caveat that each scenario ran as a separate job and its individual image is not recorded in the archived data. Each scenario is a separate job/host, so numbers are compared only between hands (`b`, `b2`, `on`, `mi`) inside one scenario; no comparison across scenarios (or across reports) is made.

## Allocator layer under test

Allocator layer under test: entry point under test — the `g1_wild_judge` binary invokes the `SeferAlloc` allocation methods directly as explicit arms. This measures the direct-call allocator layer, NOT `#[global_allocator]` integration; the answer to the compact-geometry measurement question (does the smaller segment payload start change resident set and time under the fixed workload) is answered at this layer only.

Arms per repetition: `b` (`sefer`, compact-off, 264 KiB payload start), `b2` (the SAME baseline binary relabelled in the capture; A/A duplicate, diagnostic only), `on` (`sefer`, compact-on, 8 KiB payload start), `mi` (mimalloc arm). Config: `production internals bench-internals` plus the `compact-segment-prefix` feature ON only in the `on` hand (never in `production`). 10 repetitions per hand per scenario, fixed seed 10, fixed workload (`ops`/`checksum` identical across arms and repetitions); per-rep arm order is a deterministic cyclic rotation. Every `on` repetition reports `payload_start_bytes = 8192`, every `b`/`b2`/`mi` repetition `270336`, verified fail-closed by the reducer (C0).

## Predeclared criteria

- **C1 segment-count oracle (targets only):** for the #443 model expectations (`grow64` b/on = 274/257, `growmix` 311/292, `regrow` 156/146), every `b`, `b2` and `on` row's `compact_prefix.seg_reserved_at_fill` must equal the expected value. These are model expectations verified by the slot, not newly measured facts. Controls have no model expectation; their counts are diagnostic only.
- **C2 time:** paired 95% upper bound of on/b `ns_per_op` <= 1.00 in EVERY cell (targets and controls alike).
- **C3 memory:** in EVERY cell, NOT (on/mi median peak-RSS ratio > 1.10 AND on−mi median delta > 64 MiB), unrounded bytes.
- **A/A on `b2`** is diagnostic only and carries no pass threshold.

The b/mi shoulder is printed as a control comparison of the same data; the owner dual rule formally applies to the on/mi cell, and the b/mi column is labeled as context, not as an additional pass/fail gate. Ratios are dimensionless medians-of-hands quotients (numerator and denominator are the per-arm median peak RSS values printed in the generated block); deltas are signed MiB. No percentage is used; "faster"/"speedup" is not claimed anywhere: a time ratio below 1.00 is reported as a point estimate, and where the interval upper bound crosses 1.00 the cell simply fails the predeclared criterion. No causal explanation is offered: nothing here establishes why any difference exists. P583/P435/P470 ran on different hosts and runs and are not cited as improvements or baselines.

## Measured results (generated)

Summary CSV: `docs/perf/P504_COMPACT_PREFIX_RESULTS_summary.csv`. The CSV carries, on every scenario row, static protocol/provenance columns (CLAUDE.md summary-CSV convention): CI run `49612174155`, slot commit `3bae6e172278e4c05ebeae7efa66b640a98d282c`, base `abac984f26bc37933d7c429bf96b0ca19e2791e0`, workflow label `ubuntu-latest`, host CPU identity explicitly marked as not captured in the archived artifacts (only the aggregate job's image metadata Ubuntu 26.04.1 LTS is on record), one-job-per-scenario/no cross-scenario pairing, 10 paired repetitions per hand, seed 10, scale 1. The generated block below and the CSV are produced by `docs/perf/p504/p504_results_digest.py` from the archived data; nothing is hand-computed.

<!-- P504-GENERATED-START -->

### (a) Segment-count oracle, #443 model expectations (targets only)

All `seg_reserved_at_fill` values of all 10 repetitions per hand are checked; `regrow` uses the first-fill count. `b2` is the same baseline build as `b`.

| Scenario | Expected b = b2 | Expected on | Observed distinct b | b2 | on | All match |
|---|---:|---:|---|---|---|---|
| grow64 | 274 | 257 | 274 | 274 | 257 | YES |
| growmix | 311 | 292 | 311 | 311 | 292 | YES |
| regrow | 156 | 146 | 156 | 156 | 146 | YES |

### (b) Peak RSS: on vs mi (owner rule), b vs mi (control shoulder) and derived on vs b

Medians of 10 repetitions per hand, unrounded bytes. Owner rule breach requires BOTH ratio > 1.10 AND signed delta > 64 MiB. Every ratio is numerator/denominator arm medians: on/mi = median(on) / median(mi); b/mi = median(b) / median(mi); on/b = median(on) / median(b). Every delta is signed numerator minus denominator: on-mi = median(on) - median(mi); b-mi = median(b) - median(mi); on-b = median(on) - median(b). The on/b pair is derived here from the per-arm medians above; it is NOT a production reducer output and carries no pass/fail rule.

| Scenario | on median peak RSS (B) | mi median peak RSS (B) | on/mi ratio | on-mi delta (MiB) | Owner-rule breach | b/mi ratio | b-mi delta (MiB) | b/mi breach | on/b ratio | on-b delta (MiB) |
|---|---:|---:|---:|---:|---|---:|---:|---|---:|---:|
| grow64 | 1298079744 | 1218512896 | 1.0653 | +75.9 | no breach | 1.1221 | +141.9 | BREACH | 0.9494 | -66.0 |
| growmix | 1288572928 | 1218973696 | 1.0571 | +66.4 | no breach | 1.1243 | +144.5 | BREACH | 0.9402 | -78.1 |
| regrow | 653391872 | 617336832 | 1.0584 | +34.4 | no breach | 1.1227 | +72.2 | BREACH | 0.9427 | -37.9 |
| wild | 124870656 | 451782656 | 0.2764 | -311.8 | no breach | 0.2948 | -303.9 | no breach | 0.9377 | -7.9 |
| phase | 314636288 | 558704640 | 0.5632 | -232.8 | no breach | 0.5967 | -214.9 | no breach | 0.9438 | -17.9 |
| large | 547145728 | 1522888704 | 0.3593 | -930.5 | no breach | 0.3593 | -930.5 | no breach | 1.0000 | -0.0 |
| large_dense | 2352412672 | 2235899904 | 1.0521 | +111.1 | no breach | 1.0530 | +113.1 | no breach | 0.9991 | -2.0 |
| grow1k | 1102671872 | 1092659200 | 1.0092 | +9.5 | no breach | 1.0742 | +77.3 | no breach | 0.9395 | -67.8 |

Median peak RSS per arm (bytes, median of 10 repetitions):

| Scenario | b | b2 | on | mi |
|---|---:|---:|---:|---:|
| grow64 | 1367289856 | 1367308288 | 1298079744 | 1218512896 |
| growmix | 1370466304 | 1370417152 | 1288572928 | 1218973696 |
| regrow | 693084160 | 693073920 | 653391872 | 617336832 |
| wild | 133163008 | 133138432 | 124870656 | 451782656 |
| phase | 333381632 | 333363200 | 314636288 | 558704640 |
| large | 547168256 | 547217408 | 547145728 | 1522888704 |
| large_dense | 2354485248 | 2354505728 | 2352412672 | 2235899904 |
| grow1k | 1173723136 | 1173725184 | 1102671872 | 1092659200 |

### (c) Time on/b: paired corrected geometric mean, 95% CI, median of pair ratios

Paired by repetition; interval is the corrected paired t interval on log ratios (df=9, as computed by the production reducer). Criterion: upper bound <= 1.00 in every cell (predeclared).

| Scenario | Point GM | 95% CI | Median pair ratio | Upper <= 1.00 | Time criterion |
|---|---:|---|---:|---|---|
| grow64 | 0.9898 | [0.9732, 1.0067] | 0.9908 | no | FAIL |
| growmix | 0.9796 | [0.9656, 0.9938] | 0.9833 | yes | PASS |
| regrow | 0.9912 | [0.9846, 0.9978] | 0.9909 | yes | PASS |
| wild | 0.9868 | [0.9637, 1.0103] | 0.9881 | no | FAIL |
| phase | 0.9931 | [0.9725, 1.0141] | 0.9886 | no | FAIL |
| large | 0.9931 | [0.9821, 1.0042] | 0.9960 | no | FAIL |
| large_dense | 0.9956 | [0.9898, 1.0014] | 0.9955 | no | FAIL |
| grow1k | 0.9581 | [0.9513, 0.9648] | 0.9558 | yes | PASS |

### (d) b2 A/A diagnostics (same binary as b, relabelled; DIAGNOSTIC ONLY, no pass/fail thresholds)

| Scenario | Time median ratio | 95% CI | CI width (hi - lo) | Peak RSS median ratio b2/b | End RSS median ratio b2/b |
|---|---:|---|---:|---:|---:|
| grow64 | 0.9936 | [0.9704, 1.0455] | 0.0751 | 1.0000 | 1.0000 |
| growmix | 0.9965 | [0.9855, 1.0064] | 0.0209 | 1.0000 | 1.0000 |
| regrow | 1.0050 | [0.9964, 1.0119] | 0.0155 | 1.0000 | 1.0000 |
| wild | 0.9906 | [0.9571, 1.1596] | 0.2025 | 0.9998 | 0.9998 |
| phase | 1.0083 | [0.9951, 1.0176] | 0.0225 | 0.9999 | 1.0000 |
| large | 1.0032 | [0.9861, 1.0157] | 0.0296 | 1.0001 | 1.0001 |
| large_dense | 1.0004 | [0.9931, 1.0075] | 0.0144 | 1.0000 | 1.0000 |
| grow1k | 1.0038 | [0.9923, 1.0074] | 0.0151 | 1.0000 | 1.0000 |

In all eight scenarios the point GM and the median pair ratio of on/b are below 1.00; in 5 of 8 scenarios (grow64, wild, phase, large, large_dense) the 95% upper bound crosses 1.00, so these cells fail the predeclared criterion. A point estimate below 1.00 with an interval that crosses 1.00 is NOT reported as a speedup.

Time-criterion failure cells (upper bound > 1.00): grow64 (upper 1.0067 > 1.00), wild (upper 1.0103 > 1.00), phase (upper 1.0141 > 1.00), large (upper 1.0042 > 1.00), large_dense (upper 1.0014 > 1.00).

OVERALL: NO-GO. NO-GO is the outcome of the predeclared criteria: C1 segment-count oracle matched in every target, C2 time criterion failed in 5 of 8 cells, C3 memory criterion (on vs mi) held in 8 of 8 cells; it is not, by itself, evidence of a regression of the default build.
<!-- P504-GENERATED-END -->

## Archive and reproduction

The archive `docs/perf/p504/results/p504-49612174155.tar` contains, for each of the eight scenarios, the raw NDJSON capture as an individually gzipped member (`p504-<scenario>-raw/p504-<scenario>.ndjson.gz`, byte-identical decompressed content, deterministic gzip with mtime=0), plus `aggregate-job.log.gz`. The aggregate member is NOT the raw CI log: it contains only the canonical `docs/perf/p504/p504_reducer.mjs` stdout (the `## ...` scenario sections and the final `OVERALL: NO-GO`) extracted from the aggregate job log; CI timestamps, step prefixes, ANSI escapes, runner paths and stderr/warnings of the log wrapper are removed and the raw log itself is not archived. `docs/perf/p504/results/manifest.sha256.json` records, per member, the source filename, the SHA-256 of the decompressed source content (for the aggregate member, of the full raw CI log, kept for provenance only) and the SHA-256 of the archived gzip member, plus the archive SHA-256.

```text
python -B -I docs/perf/p504/p504_results_digest.py --archive-source <ndjson-dir> <aggregate-job.log> --write
python -B -I docs/perf/p504/p504_results_digest.py --selftest
python -B -I docs/perf/p504/p504_results_digest.py --check-report docs/perf/P504_COMPACT_PREFIX_RESULTS.md
python -B -I docs/perf/p504/p504_results_digest.py --print
```

The digest verifies archive and member checksums, gzip integrity, decompressed source hashes, member path safety, absence of machine paths and stderr/CI noise, re-runs the production reducer (`node docs/perf/p504/p504_reducer.mjs`, unchanged) on a temporary copy of the archived NDJSON and compares its stdout with the archived reducer stdout after CRLF→LF normalization. `--selftest` applies real mutations to real archive fixtures and asserts the exact `Invalid: ...` rejection reason for every case.
