# P410 — Realloc-move THP minimum recheck results (measurement-only)

**Status: measurement-only `bench` evidence.** This report documents a second
measurement of the existing P410 slot configuration. It changes no runtime
code, no configuration, no shipped default, no slot file, and no earlier P410
report or script. The `huge_page_realloc_min_bytes` option remains opt-in with
the shipped `None`/off default; the owner decision on any default change
remains **OPEN** (OPEN_ITEMS.md card 161). The companion digest CSV is
[`P410_REALLOC_MOVE_THP_MIN_RECHECK_RESULTS_summary.csv`](P410_REALLOC_MOVE_THP_MIN_RECHECK_RESULTS_summary.csv)
(`docs/perf/P410_REALLOC_MOVE_THP_MIN_RECHECK_RESULTS_summary.csv`); the
archive and its SHA-256 manifest are below `docs/perf/p410/recheck/`.

## Entry point under test

The measured entry point is the G1 judge's **direct allocator calls**
(`AllocCore`/`SeferAlloc` direct paths), a synthetic substrate/direct-call
workload — not a `#[global_allocator]` chain and not a downstream
application. Timing builds used `production internals bench-internals`; guard
builds used `production internals bench-internals alloc-decommit`. Every time
reading therefore includes bench-internals instrumentation overhead; nothing
here is uninstrumented performance, and no claim generalizes beyond this
substrate and judge.

## Provenance and run history

- Slot commit `c4571b7f5f78a2084a670667947b7fc9fae98035`, based on `main`
  `dc52e4996754c077eb25d5c45d0d3ebaebf3f086`; measurement branch
  `p410-slot-recheck-20261214`.
- The archive inventory and manifest header associate timing dispatch run
  `49257910848` with the three timing jobs (`realloc_x2_cold`,
  `realloc_x2_warm`, `realloc_x1p25`) and guard dispatch run `49257918748`
  with the five guard jobs (`large`, `large_dense`, `wild`, `phase`,
  `vecgrow`).
- The archive demonstrates the following and nothing stronger: every timing
  and guard job carries raw records, the reducer-generated
  `p410_summary.md`, `machine.txt`, `bin.sha256`, a non-empty smoke artifact,
  and an empty `status.txt`; guard jobs additionally carry
  `libmimalloc-sys.txt`. The CI step writes `status.txt` before the smoke
  phase, and workflow artifact upload also runs when a job fails, so neither
  the emptiness of `status.txt` nor the presence of these artifacts is proof
  that the overall GitHub Actions job or run concluded successfully. No
  Actions conclusion is inferred from the archive.
- The archive holds two separate dispatch groups. The exact job-directory
  inventory contains only the three timing jobs under the timing run id and
  only the five guard jobs under the guard run id, which is the slot matrix,
  visible under `docs/perf/p410/recheck/`.
- The earlier P410 measurement (runs A/B/C, different run IDs, different
  source HEADs and a different base commit) is unchanged and remains the
  first-run reference. Its committed summary CSV is read — not modified — by
  the digest, which places those values beside the recheck values in the
  generated block. First run and recheck are **different jobs on different
  hosts**; the side-by-side comparison is descriptive only.
- The archive manifest records, per stored file, the SHA-256 and byte size of
  the committed repository copy, plus the decoded SHA-256/size for
  gzip-compressed raw payloads, with provenance (slot commit, base commit,
  both run IDs, branch) in its header. Hashes therefore cover the sanitized
  stored copies, not the source artifacts.
- The repository copies of the guard `machine.txt` and `libmimalloc-sys.txt`
  have the CI workspace path **redacted** to `<ci-workspace>/sefer-alloc`;
  the source artifacts are untouched, and those two artifact kinds are not
  byte-identical to the source. Every other stored artifact is an unmodified
  byte copy, and the gzip raw payloads decode to the unmodified source bytes.
  No workspace or absolute path of the local working tree, of the artifact
  source directory, or of the CI runner workspace occurs anywhere in the
  archive, in the generated block, in the CSV, or in this report.

## Verification the digest performs

`docs/perf/p410/p410_recheck_digest.py` is standard-library-only, imports the
existing `p410_slot_validator.py` and `p410_slot_reducer.py` (it does not copy
their code), and fails closed on:

- a manifest SHA-256 or byte-size mismatch, an unsafe manifest path, a gzip
  payload that does not decode to the recorded source bytes, or a gzip file
  that does not recompress byte-identically;
- any unexpected or unmanifested file: the archive root may hold only the
  manifest and the exact expected job directories, each job directory must
  match its expected file set exactly, and a selected `raw.jsonl.gz` forbids a
  sibling `raw.jsonl` (and the reverse);
- any workspace or absolute path in a stored artifact, in a decoded gzip
  payload, or in the generated block/CSV (the selftest exercises the
  detector on both an unredacted fixture and the redaction marker);
- a validator rejection on any archived raw payload (record counts, arm
  coverage, schema, deterministic realloc counters, the timing advice oracle);
- a reducer re-run that does not reproduce the archived `p410_summary.md`
  byte-for-byte, or an independent recomputation that disagrees with the
  reducer's printed rows at displayed precision; both the archived and the
  freshly reduced summary are read with `read_bytes()` and must be LF-only
  (any CR byte fails closed, so newline normalization cannot hide a
  difference);
- an identity or host inconsistency in `machine.txt` (slot HEAD, scenario,
  kind, per-job CPU, `Cargo.lock` hash), a malformed `bin.sha256`, a
  non-empty `status.txt`, or a smoke file inconsistent with the measured
  records (arms, scenario, checksums, ops);
- a report file that is not LF-only or whose generated block is not
  byte-identical to a fresh digest, or a companion CSV whose exact bytes
  differ; `--check-report` reads both with `read_bytes()` and rejects CRLF,
  and default generation preserves exact byte behavior instead of
  normalizing line endings.

## Generated measurements

<!-- BEGIN GENERATED P410 RECHECK (docs/perf/p410/p410_recheck_digest.py, verbatim) -->
### Generated P410 recheck digest (recomputed from the committed recheck archive)

Slot commit `c4571b7f5f78a2084a670667947b7fc9fae98035`; base `dc52e4996754c077eb25d5c45d0d3ebaebf3f086`; timing run `49257910848`; guard run `49257918748`; branch `p410-slot-recheck-20261214`.
Archive manifest `docs/perf/p410/recheck/manifest.sha256`: 53 stored files, exact file set matched, every SHA-256 and byte size of the stored copies matched, gzip payloads decoded to the recorded source bytes, every gzip file recompressed byte-identically, and no workspace/absolute path occurs in any stored or decoded artifact or in this generated output. The repository copies of guard `machine.txt` and `libmimalloc-sys.txt` redact the CI workspace path to `<ci-workspace>/sefer-alloc` (source artifacts unchanged), so those two artifact kinds are not byte-identical to the source; every other stored artifact is an unmodified byte copy.
All comparisons are paired within one job and one host; jobs use different hosts and are never pooled. First-run and recheck are different jobs on different hosts; the side-by-side tables below are descriptive only and no host attribution is made.
The paired statistics use the existing reducer's estimator (`p410_slot_reducer.py`, imported): paired per-rep log-ratio geometric mean, two-sided Student-t 95%, df = n-1, tcrit 2.022691 (40 pairs) and 2.262157 (10 pairs). The timing primary metric is `realloc_counters.realloc_wall_ns / ops`; the guard primary metric is root `ns_per_op`. Primary rows are independently recomputed by this digest and checked equal to the reducer output at displayed precision; diagnostic cross-metric rows are computed only by this digest with the same estimator and are not checked against the reducer. Times include bench-internals instrumentation. RSS medians are the reducer's displayed one-decimal MiB values; the first-run column carries the first-run CSV's own precision.
Validator `docs/perf/p410/p410_slot_validator.py` passed fail-closed on all 8 archived raw payloads (record counts, arms, schema, deterministic counters and the timing advice oracle); the reducer regenerated every archived `p410_summary.md` byte-for-byte.

#### Verdict per design criterion (recheck)

| role | job | ratio | metric | point [95% interval] | upper <= 1.00 | criterion verdict |
|---|---|---|---|---:|---|---|
| informational (cold) | timing / realloc_x2_cold / 49257910848 | sefer_rmmin1/sefer | realloc_wall_ns_per_op | 0.6286 [0.6133; 0.6443] | n/a | informational |
| secondary, informational | timing / realloc_x2_cold / 49257910848 | sefer_rmmin1/mi | realloc_wall_ns_per_op | 0.6583 [0.6363; 0.6810] | n/a | informational |
| rm1 separate evidence | timing / realloc_x2_cold / 49257910848 | sefer_rm1/sefer | realloc_wall_ns_per_op | 0.6331 [0.6138; 0.6531] | n/a | informational |
| context | timing / realloc_x2_cold / 49257910848 | sefer/mi | realloc_wall_ns_per_op | 1.0472 [1.0148; 1.0807] | n/a | informational |
| informational (cold) (diagnostic) | timing / realloc_x2_cold / 49257910848 | sefer_rmmin1/sefer | root_ns_per_op | 0.6092 [0.5935; 0.6253] | n/a | informational |
| secondary, informational (diagnostic) | timing / realloc_x2_cold / 49257910848 | sefer_rmmin1/mi | root_ns_per_op | 0.6204 [0.5979; 0.6437] | n/a | informational |
| rm1 separate evidence (diagnostic) | timing / realloc_x2_cold / 49257910848 | sefer_rm1/sefer | root_ns_per_op | 0.6149 [0.5956; 0.6347] | n/a | informational |
| context (diagnostic) | timing / realloc_x2_cold / 49257910848 | sefer/mi | root_ns_per_op | 1.0184 [0.9856; 1.0522] | n/a | informational |
| timing GO criterion | timing / realloc_x2_warm / 49257910848 | sefer_rmmin1/sefer | realloc_wall_ns_per_op | 0.5535 [0.5400; 0.5673] | yes | met |
| secondary, informational | timing / realloc_x2_warm / 49257910848 | sefer_rmmin1/mi | realloc_wall_ns_per_op | 1.1110 [1.0788; 1.1442] | n/a | informational |
| rm1 separate evidence | timing / realloc_x2_warm / 49257910848 | sefer_rm1/sefer | realloc_wall_ns_per_op | 0.5257 [0.5114; 0.5405] | n/a | informational |
| context | timing / realloc_x2_warm / 49257910848 | sefer/mi | realloc_wall_ns_per_op | 2.0073 [1.9622; 2.0535] | n/a | informational |
| timing GO criterion (diagnostic) | timing / realloc_x2_warm / 49257910848 | sefer_rmmin1/sefer | root_ns_per_op | 0.5194 [0.5076; 0.5315] | n/a | informational |
| secondary, informational (diagnostic) | timing / realloc_x2_warm / 49257910848 | sefer_rmmin1/mi | root_ns_per_op | 1.1243 [1.0872; 1.1626] | n/a | informational |
| rm1 separate evidence (diagnostic) | timing / realloc_x2_warm / 49257910848 | sefer_rm1/sefer | root_ns_per_op | 0.4877 [0.4729; 0.5030] | n/a | informational |
| context (diagnostic) | timing / realloc_x2_warm / 49257910848 | sefer/mi | root_ns_per_op | 2.1645 [2.1072; 2.2233] | n/a | informational |
| informational (x1p25) | timing / realloc_x1p25 / 49257910848 | sefer_rmmin1/sefer | realloc_wall_ns_per_op | 0.9449 [0.9095; 0.9817] | n/a | informational |
| secondary, informational | timing / realloc_x1p25 / 49257910848 | sefer_rmmin1/mi | realloc_wall_ns_per_op | 0.7178 [0.6935; 0.7430] | n/a | informational |
| rm1 separate evidence | timing / realloc_x1p25 / 49257910848 | sefer_rm1/sefer | realloc_wall_ns_per_op | 0.9448 [0.9072; 0.9839] | n/a | informational |
| context | timing / realloc_x1p25 / 49257910848 | sefer/mi | realloc_wall_ns_per_op | 0.7597 [0.7331; 0.7872] | n/a | informational |
| informational (x1p25) (diagnostic) | timing / realloc_x1p25 / 49257910848 | sefer_rmmin1/sefer | root_ns_per_op | 0.9565 [0.9171; 0.9975] | n/a | informational |
| secondary, informational (diagnostic) | timing / realloc_x1p25 / 49257910848 | sefer_rmmin1/mi | root_ns_per_op | 0.6557 [0.6287; 0.6840] | n/a | informational |
| rm1 separate evidence (diagnostic) | timing / realloc_x1p25 / 49257910848 | sefer_rm1/sefer | root_ns_per_op | 0.9450 [0.9009; 0.9912] | n/a | informational |
| context (diagnostic) | timing / realloc_x1p25 / 49257910848 | sefer/mi | root_ns_per_op | 0.6856 [0.6599; 0.7123] | n/a | informational |
| guard no-regression criterion | guard / large / 49257918748 | sefer_rmmin1/sefer | root_ns_per_op | 1.0018 [0.9955; 1.0082] | no | not met |
| guard no-regression criterion (diagnostic) | guard / large / 49257918748 | sefer_rmmin1/sefer | realloc_wall_ns_per_op | 1.0013 [0.9948; 1.0079] | n/a | informational |
| guard no-regression criterion | guard / large_dense / 49257918748 | sefer_rmmin1/sefer | root_ns_per_op | 0.9986 [0.9878; 1.0095] | no | not met |
| context (item-162 gap) | guard / large_dense / 49257918748 | sefer_rmmin1/mi | root_ns_per_op | 3.2325 [3.2075; 3.2577] | n/a | informational |
| guard no-regression criterion (diagnostic) | guard / large_dense / 49257918748 | sefer_rmmin1/sefer | realloc_wall_ns_per_op | 0.9975 [0.9843; 1.0109] | n/a | informational |
| context (item-162 gap) (diagnostic) | guard / large_dense / 49257918748 | sefer_rmmin1/mi | realloc_wall_ns_per_op | 3.5897 [3.5604; 3.6194] | n/a | informational |
| guard no-regression criterion | guard / wild / 49257918748 | sefer_rmmin1/sefer | root_ns_per_op | 0.9989 [0.9852; 1.0128] | no | not met |
| guard no-regression criterion (diagnostic) | guard / wild / 49257918748 | sefer_rmmin1/sefer | realloc_wall_ns_per_op | 0.9960 [0.9792; 1.0131] | n/a | informational |
| guard no-regression criterion | guard / phase / 49257918748 | sefer_rmmin1/sefer | root_ns_per_op | 1.0487 [0.9869; 1.1143] | no | not met |
| guard no-regression criterion (diagnostic) | guard / phase / 49257918748 | sefer_rmmin1/sefer | realloc_wall_ns_per_op | 1.0472 [0.9869; 1.1112] | n/a | informational |
| guard no-regression criterion | guard / vecgrow / 49257918748 | sefer_rmmin1/sefer | root_ns_per_op | 0.9763 [0.9521; 1.0011] | no | not met |
| guard no-regression criterion (diagnostic) | guard / vecgrow / 49257918748 | sefer_rmmin1/sefer | realloc_wall_ns_per_op | 0.9728 [0.9490; 0.9972] | n/a | informational |

Timing GO criterion (`sefer_rmmin1/sefer` warm x2 primary upper <= 1.00): **MET**.
Guard no-regression criterion (`sefer_rmmin1/sefer` primary upper <= 1.00 on each of the five scenarios): **MET on 0 of 5**; not met on large, large_dense, wild, phase, vecgrow.
The dual RSS rule is ratio > 1.10 AND delta > 64 MiB against `sefer` in the same job and arm; it is applied per job and arm below, and no recheck `sefer_rmmin1` row meets both conditions of the rule. These are criterion flags only; this digest makes no enablement recommendation.

#### Dual RSS rule (recheck, with the first-run value beside it)

| job | arm | median peak RSS (MiB) | ratio vs sefer | delta (MiB) | dual-rule breach | first-run median (MiB) | first-run ratio | first-run delta (MiB) | first-run breach |
|---|---|---:|---:|---:|---|---:|---:|---:|---|
| timing / realloc_x2_cold | sefer | 5.3 | 1.0000 | 0.0 | no | 5.3 | 1.0000 | 0.0 | no |
| timing / realloc_x2_cold | sefer_rmmin1 | 7.3 | 1.3735 | 2.0 | no | 7.3 | 1.3740 | 2.0 | no |
| timing / realloc_x2_cold | sefer_rm1 | 7.3 | 1.3735 | 2.0 | no | 7.3 | 1.3726 | 2.0 | no |
| timing / realloc_x2_cold | mi | 20.9 | 3.9061 | 15.5 | no | 20.9 | 3.9049 | 15.5 | no |
| timing / realloc_x2_warm | sefer | 5.3 | 1.0000 | 0.0 | no | 5.3 | 1.0000 | 0.0 | no |
| timing / realloc_x2_warm | sefer_rmmin1 | 7.3 | 1.3750 | 2.0 | no | 7.3 | 1.3754 | 2.0 | no |
| timing / realloc_x2_warm | sefer_rm1 | 7.3 | 1.3758 | 2.0 | no | 7.3 | 1.3768 | 2.0 | no |
| timing / realloc_x2_warm | mi | 20.9 | 3.9111 | 15.5 | no | 20.9 | 3.9168 | 15.5 | no |
| timing / realloc_x1p25 | sefer | 3.5 | 1.0000 | 0.0 | no | 3.5 | 1.0000 | 0.0 | no |
| timing / realloc_x1p25 | sefer_rmmin1 | 3.5 | 1.0022 | 0.0 | no | 3.5 | 1.0011 | 0.0 | no |
| timing / realloc_x1p25 | sefer_rm1 | 3.5 | 0.9983 | -0.0 | no | 3.5 | 1.0000 | 0.0 | no |
| timing / realloc_x1p25 | mi | 8.9 | 2.5116 | 5.3 | no | 8.9 | 2.5088 | 5.3 | no |
| guard / large | sefer | 527.9 | 1.0000 | 0.0 | no | 527.9 | 1.0000 | 0.0 | no |
| guard / large | sefer_rmmin1 | 527.9 | 1.0000 | -0.0 | no | 527.9 | 1.0000 | -0.0 | no |
| guard / large | mi | 1228.3 | 2.3267 | 700.4 | YES | 1228.3 | 2.3267 | 700.4 | YES |
| guard / large_dense | sefer | 1944.2 | 1.0000 | 0.0 | no | 1944.4 | 1.0000 | 0.0 | no |
| guard / large_dense | sefer_rmmin1 | 1944.2 | 1.0000 | 0.0 | no | 1944.4 | 1.0000 | 0.0 | no |
| guard / large_dense | mi | 1810.3 | 0.9311 | -133.9 | no | 1810.3 | 0.9311 | -134.0 | no |
| guard / wild | sefer | 119.2 | 1.0000 | 0.0 | no | 119.2 | 1.0000 | 0.0 | no |
| guard / wild | sefer_rmmin1 | 119.2 | 1.0000 | 0.0 | no | 119.2 | 1.0000 | 0.0 | no |
| guard / wild | mi | 420.8 | 3.5309 | 301.6 | YES | 420.8 | 3.5304 | 301.6 | YES |
| guard / phase | sefer | 314.0 | 1.0000 | 0.0 | no | 313.9 | 1.0000 | 0.0 | no |
| guard / phase | sefer_rmmin1 | 314.0 | 0.9999 | -0.0 | no | 313.9 | 1.0000 | -0.0 | no |
| guard / phase | mi | 546.8 | 1.7415 | 232.8 | YES | 546.8 | 1.7417 | 232.8 | YES |
| guard / vecgrow | sefer | 289.2 | 1.0000 | 0.0 | no | 289.2 | 1.0000 | 0.0 | no |
| guard / vecgrow | sefer_rmmin1 | 289.2 | 1.0001 | 0.0 | no | 289.2 | 0.9999 | -0.0 | no |
| guard / vecgrow | mi | 302.0 | 1.0444 | 12.8 | no | 302.0 | 1.0443 | 12.8 | no |

#### First run (committed CSV) beside the recheck (different hosts; descriptive only)

| role | job | ratio | hosts | recheck CPU | recheck run | recheck point [95% interval] | recheck upper <= 1.00 | first-run CPU | first-run run | first-run point [95% interval] | first-run upper <= 1.00 |
|---|---|---|---|---|---:|---|---|---|---:|---|
| primary `sefer_rmmin1/sefer` | timing / realloc_x2_cold | sefer_rmmin1/sefer | different hosts; descriptive only | AMD EPYC 7763 64-Core Processor (4 logical cores) | 49257910848 | 0.6286 [0.6133; 0.6443] | yes | AMD EPYC 9V74 80-Core Processor (4 logical cores) | 48497064555 | 0.5748 [0.5624; 0.5876] | yes |
| primary `sefer_rmmin1/sefer` | timing / realloc_x2_warm | sefer_rmmin1/sefer | different hosts; descriptive only | AMD EPYC 7763 64-Core Processor (4 logical cores) | 49257910848 | 0.5535 [0.5400; 0.5673] | yes | AMD EPYC 7763 64-Core Processor (4 logical cores) | 48498280226 | 0.5550 [0.5385; 0.5721] | yes |
| secondary `sefer_rmmin1/mi` (informational; not a GO criterion) | timing / realloc_x2_warm | sefer_rmmin1/mi | different hosts; descriptive only | AMD EPYC 7763 64-Core Processor (4 logical cores) | 49257910848 | 1.1110 [1.0788; 1.1442] | n/a (not a criterion) | AMD EPYC 7763 64-Core Processor (4 logical cores) | 48498280226 | 1.0434 [0.9832; 1.1074] | n/a (not a criterion) |
| primary `sefer_rmmin1/sefer` | timing / realloc_x1p25 | sefer_rmmin1/sefer | different hosts; descriptive only | AMD EPYC 9V45 96-Core Processor (4 logical cores) | 49257910848 | 0.9449 [0.9095; 0.9817] | yes | AMD EPYC 9V45 96-Core Processor (4 logical cores) | 48497064555 | 0.9608 [0.9347; 0.9876] | yes |
| primary `sefer_rmmin1/sefer` | guard / large | sefer_rmmin1/sefer | different hosts; descriptive only | AMD EPYC 9V74 80-Core Processor (4 logical cores) | 49257918748 | 1.0018 [0.9955; 1.0082] | no | AMD EPYC 9V45 96-Core Processor (4 logical cores) | 48497073815 | 0.9858 [0.9633; 1.0088] | no |
| primary `sefer_rmmin1/sefer` | guard / large_dense | sefer_rmmin1/sefer | different hosts; descriptive only | AMD EPYC 9V74 80-Core Processor (4 logical cores) | 49257918748 | 0.9986 [0.9878; 1.0095] | no | Intel(R) Xeon(R) 6975P-C (4 logical cores) | 48497073815 | 1.0002 [0.9962; 1.0042] | no |
| primary `sefer_rmmin1/sefer` | guard / wild | sefer_rmmin1/sefer | different hosts; descriptive only | AMD EPYC 9V74 80-Core Processor (4 logical cores) | 49257918748 | 0.9989 [0.9852; 1.0128] | no | AMD EPYC 9V74 80-Core Processor (4 logical cores) | 48497073815 | 1.0039 [0.9920; 1.0158] | no |
| primary `sefer_rmmin1/sefer` | guard / phase | sefer_rmmin1/sefer | different hosts; descriptive only | AMD EPYC 7763 64-Core Processor (4 logical cores) | 49257918748 | 1.0487 [0.9869; 1.1143] | no | AMD EPYC 9V74 80-Core Processor (4 logical cores) | 48497073815 | 0.9923 [0.9822; 1.0025] | no |
| primary `sefer_rmmin1/sefer` | guard / vecgrow | sefer_rmmin1/sefer | different hosts; descriptive only | AMD EPYC 9V45 96-Core Processor (4 logical cores) | 49257918748 | 0.9763 [0.9521; 1.0011] | no | AMD EPYC 7763 64-Core Processor (4 logical cores) | 48497073815 | 0.9844 [0.9815; 0.9873] | yes |

Different hosts between first run and recheck (and across jobs): the figures are shown side by side and marked `different hosts; descriptive only`. No cause is established for any difference, and no explanation is inferred; nothing here attributes a difference to the host or to the code. The role column marks every row; the warm x2 `sefer_rmmin1/mi` row is secondary/informational, is not a GO criterion in either run, and is not interpreted as one.

#### Activation and mechanism delta (recheck raw records)

| job | arm | records with applicable=true | advice attempts total | realloc-move advice attempts total | distinct `thp_advised_bytes_delta` values |
|---|---|---:|---:|---:|---|
| timing / realloc_x2_cold | sefer | 0 | null | n/a | 0 |
| timing / realloc_x2_cold | sefer_rmmin1 | 40 | 40 | 40 | 4194304 |
| timing / realloc_x2_cold | sefer_rm1 | 40 | 40 | 40 | 4194304 |
| timing / realloc_x2_cold | mi | 0 | null | n/a | 0 |
| timing / realloc_x2_warm | sefer | 0 | null | n/a | 0 |
| timing / realloc_x2_warm | sefer_rmmin1 | 40 | 40 | 40 | 4194304 |
| timing / realloc_x2_warm | sefer_rm1 | 40 | 40 | 40 | 4194304 |
| timing / realloc_x2_warm | mi | 0 | null | n/a | 0 |
| timing / realloc_x1p25 | sefer | 0 | null | n/a | 0 |
| timing / realloc_x1p25 | sefer_rmmin1 | 0 | 0 | 0 | 0 |
| timing / realloc_x1p25 | sefer_rm1 | 0 | 0 | 0 | 0 |
| timing / realloc_x1p25 | mi | 0 | null | n/a | 0 |
| guard / large | sefer | 0 | null | n/a | 1841299456 |
| guard / large | sefer_rmmin1 | 10 | 0 | 0 | 1841299456 |
| guard / large | mi | 0 | null | n/a | 0 |
| guard / large_dense | sefer | 0 | null | n/a | 1841299456 |
| guard / large_dense | sefer_rmmin1 | 10 | 0 | 0 | 1841299456 |
| guard / large_dense | mi | 0 | null | n/a | 0 |
| guard / wild | sefer | 0 | null | n/a | 0 |
| guard / wild | sefer_rmmin1 | 10 | 0 | 0 | 0 |
| guard / wild | mi | 0 | null | n/a | 0 |
| guard / phase | sefer | 0 | null | n/a | 0 |
| guard / phase | sefer_rmmin1 | 10 | 0 | 0 | 0 |
| guard / phase | mi | 0 | null | n/a | 0 |
| guard / vecgrow | sefer | 0 | null | n/a | 293601280 |
| guard / vecgrow | sefer_rmmin1 | 10 | 110 | 110 | 297795584 |
| guard / vecgrow | mi | 0 | null | n/a | 0 |

The `sefer_rmmin1` row above is that arm's own activation record and matches the imported validator's oracle: applicable=true with exactly one advice attempt on every x2 timing record (40 of 40) and applicable=false with zero attempts on every x1p25 record. The plain `sefer` arm reports `realloc_advice_attempts` as null and carries no `fresh_advice_telemetry` (shown as `n/a`), and `mi` carries no Sefer counters, so no between-arm attempt-count difference is computed for either; null does not mean zero attempts. The guard jobs have no advice-activation oracle: the table prints each arm's observed applicable-record count and attempt total there. The `thp_advised_bytes_delta` column is a separate observed byte delta carried by each record; it is not an attempt count and the CSV column `rmmin1_minus_sefer_thp_advised_bytes_delta` is the difference of those observed `thp_advised_bytes_delta` values only, not an attempt delta. That byte difference is an activation observation, not a time effect.

#### Archive audit (recheck)

| job | stored raw | stored files | status.txt bytes | smoke arms | reducer == p410_summary.md |
|---|---|---:|---:|---|---|
| timing / realloc_x2_cold | raw.jsonl.gz | 6 | 0 | 4 | yes |
| timing / realloc_x2_warm | raw.jsonl.gz | 6 | 0 | 4 | yes |
| timing / realloc_x1p25 | raw.jsonl.gz | 6 | 0 | 4 | yes |
| guard / large | raw.jsonl | 7 | 0 | 3 | yes |
| guard / large_dense | raw.jsonl | 7 | 0 | 3 | yes |
| guard / wild | raw.jsonl | 7 | 0 | 3 | yes |
| guard / phase | raw.jsonl | 7 | 0 | 3 | yes |
| guard / vecgrow | raw.jsonl | 7 | 0 | 3 | yes |

All eight jobs carry a `machine.txt` with the same slot HEAD and a per-job CPU string, a `bin.sha256` with a relative binary path, and a non-empty smoke file; every job also carries an empty `status.txt` (`0` bytes in the audit table). The CI step writes `status.txt` before the smoke phase and artifact upload also runs when a job fails, so the emptiness of `status.txt` and the presence of these artifacts demonstrate only that the archive was produced from the dispatched jobs: they are not evidence of the overall GitHub Actions job or run conclusion, and this digest infers none from them. Machine/dependency copies are redacted as described in the archive paragraph. The two dispatch kinds were separate jobs: the timing run holds only the three timing jobs and the guard run only the five guard jobs, which is the slot matrix.

Verdicts are criterion flags only. The owner decision on enabling the lever or changing any default remains open.

<!-- END GENERATED P410 RECHECK -->

## Reading the recheck against the design criteria

The generated block and the companion CSV are the only places where numbers
appear. Read them as criterion flags, not as a decision:

- The numeric boundaries of every criterion (timing GO, guard
  no-regression, dual RSS) are defined in the design and appear only in the
  generated verdict block and the companion CSV. This section points there
  rather than restating them.
- The single timing GO condition is the warm x2 `sefer_rmmin1/sefer` primary
  row marked "timing GO criterion"; cold x2, x1p25, `sefer_rm1/sefer` and
  `sefer_rmmin1/mi` are informational or separate evidence and are never GO
  criteria.
- The guard no-regression condition applies to each of the five guard
  scenarios independently; the block marks each one "guard no-regression
  criterion" and its summary line counts the met scenarios. No alternative
  guard bound is preregistered for any scenario.
- The dual RSS rule is applied per job and arm in the block; its breach
  column is the rule's result. Any `mi` breach is a comparison against
  `sefer`, not an `rmmin1` criterion violation.
- The activation evidence is the arm's own record: the imported validator
  asserts the x2 and x1p25 advice oracle per record, and the block prints
  applicable-record counts and attempt totals. Plain `sefer` attempt fields
  are null (not zero), so no between-arm attempt-count difference is
  computed; the separate `thp_advised_bytes_delta` byte values are an
  observed activation observation, not a time effect.

No criterion is converted here into an enablement recommendation or a default
change. The guard and timing flags are reported side by side precisely so the
owner can weigh them.

## OBSERVED versus INFERRED

**OBSERVED (from the committed archive and the imported tools):** the raw
records and result artifacts listed above are present for every job; the
imported validator accepted every archived raw payload; the existing reducer
reproduces every archived job summary byte-for-byte; the CPU strings recorded
in `machine.txt` match the expected per-job hosts; the deterministic counters
and the timing advice oracle hold; the paired intervals reproduce; and the
recheck numbers differ from the first-run numbers in some cells and agree
closely in others. The `status.txt` files are empty, but status emptiness and
artifact presence do not establish the overall GitHub Actions job or run
conclusion; no such conclusion is inferred here.

**INFERRED (and deliberately not asserted):** none of the between-run
differences is attributed to a cause. First run and recheck differ in run
identity, in base commit, and in host for several jobs; no cause is
established for any observed difference, and no explanation is inferred.
Differences are never pooled across jobs, and no
cross-job or first-run-versus-recheck causal comparison is made. Nothing in
this report supports a claim about production code behavior, about
uninstrumented speed, or about a mechanism behind any observed difference.

## What is NOT established

- Alternative minimum thresholds were not measured: 512 KiB, 2 MiB and 4 MiB
  are untested here (the measured value is the one the judge arm sets).
- One host per job: there is no same-host repetition of any cell, so
  host-to-host variability is not separated from code/arm effects.
- The entry point is the judge's direct-call synthetic G1 substrate without
  `#[global_allocator]`; nothing here establishes behavior of a real
  allocation chain or of a downstream application.
- Portability: only the recorded Linux CI hosts were measured; Windows and
  macOS were not measured, and no other kernel or THP mode was tested.
- No uninstrumented performance: all times include bench-internals overhead.
- No alternative guard bound is preregistered for any scenario, so no
  alternative bound was evaluated.
- No cause was established for any first-run/recheck difference, including
  any difference in a guard cell.
- No owner decision: enabling the lever, choosing a minimum value, accepting
  a timing win with a memory cost, or retiring the earlier parity question
  are all still open.

## Possible further evidence (neutral; none selected)

Listed without preference or selection, for an owner who wants more data:
repeat the same matrix with the same hosts for both first run and recheck;
repeat a single scenario across several hosts within one job set; sweep the
candidate minimum values with the same guard matrix and RSS rule; add a
preregistered justification if a wider guard bound is ever intended; or
measure a real `#[global_allocator]`/application chain if substrate results
are not the question.

## Reproduction and verification

From the repository root, regenerate the generated block and the companion
CSV with `python -B -I docs/perf/p410/p410_recheck_digest.py`; verify both
byte-exactly with `python -B -I docs/perf/p410/p410_recheck_digest.py
--check-report docs/perf/P410_REALLOC_MOVE_THP_MIN_RECHECK_RESULTS.md`;
exercise the synthetic fixture checks with `python -B -I
docs/perf/p410/p410_recheck_digest.py --selftest`; print without writing with
`python -B -I docs/perf/p410/p410_recheck_digest.py --print`. No
measurements, no cargo, and no network are involved in any of these.
