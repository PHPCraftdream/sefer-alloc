# P583 — standing Sefer vs mimalloc and System results

## Result and scope

P583 is a completed measurement-only run (GitHub Actions run `49570536264`): seven scenarios, each measured on one hosted runner, and one run per scenario. The owner target explicitly covers both comparisons: Sefer versus mimalloc (`mi`) and Sefer versus the system allocator (`System`). Corrected timing parity is assessed separately from memory; this report makes no cause attribution and authorizes no code/default decision.

## Provenance and protocol

Base source SHA: `134f7477995d531408c2913347519c220e7e9d3f`; slot commit: `dfebcf0140c005b3b0d4ae54e9a13f788a809298`. The slot used the release `g1_wild_judge` with `--features production`, seed 1, scale 1, on `ubuntu-latest`. Passport host: Intel Xeon Platinum 6975P-C, host name `ip-10-0-132-240`; rustc 1.100.1, cargo 1.100.1, glibc 2.43, mimalloc 0.1.52; kernel 7.0.0-1018-aws; THP `always [madvise] never` (effective mode is `madvise`). Arms are direct calls to the allocator arm implementations inside the judge; this does not establish either allocator as `#[global_allocator]` (here `System` is a participating arm). The archive contains the host and machine passport, raw records, journal, order and rerun outputs; it excludes stderr and the judge binary.

Each of seven scenarios has seven rounds. In each round the blocks are `sefer,mi,mi,sefer` and `sefer,sys,sys,sefer`; block order alternates by round. Each comparator block has its own two Sefer observations, so comparisons are independently paired within each comparator, not reused across comparator blocks. There are 392 executions total (4 per block × 2 comparator blocks × 7 rounds × 7 scenarios). Each execution is an independent process. `ns_per_op` excludes sampler time; `ns_per_op_raw` is retained only as a historical axis for comparison with P288 and is not used for decisions.

## Corrected time and peak RSS

Point and confidence interval are the paired geometric mean and two-sided 95% corrected paired t interval over seven round ratios (df=6; t=2.447). Time verdict is PARITY iff the full-precision upper bound is <=1.10; otherwise SLOWER. RSS values are median peak RSS in bytes per arm. Memory breach requires BOTH Sefer/comparator median RSS ratio >1.10 AND signed median delta >64 MiB. Decisions use unrounded reducer values. Summary CSV: `docs/perf/P583_STANDING_VS_SYSTEM_RESULTS_summary.csv`.

<!-- P583-GENERATED-START -->
### Sefer / mi

| Scenario | Point GM [corrected 95% CI] | Time verdict | Sefer / comparator median peak RSS (bytes) | RSS ratio | Signed delta (MiB) | Memory verdict |
|---|---:|---|---:|---:|---:|---|
| grow64 | 1.2758 [1.2677, 1.2839] | SLOWER | 1367197696 / 1218430976 | 1.122 | +141.9 | BREACH |
| grow1k | 1.0318 [1.0201, 1.0438] | PARITY | 1173633024 / 1092608000 | 1.074 | +77.3 | NO BREACH |
| growmix | 1.1227 [1.1069, 1.1388] | SLOWER | 1368522752 / 1219012608 | 1.123 | +142.6 | BREACH |
| regrow | 1.0763 [1.0594, 1.0933] | PARITY | 693157888 / 617404416 | 1.123 | +72.2 | BREACH |
| large | 0.5540 [0.5405, 0.5678] | PARITY | 553635840 / 1287907328 | 0.430 | -700.3 | NO BREACH |
| wild | 0.9878 [0.9811, 0.9945] | PARITY | 125114368 / 441167872 | 0.284 | -301.4 | NO BREACH |
| phase | 1.0246 [1.0069, 1.0425] | PARITY | 329334784 / 573298688 | 0.574 | -232.7 | NO BREACH |

### Sefer / System

| Scenario | Point GM [corrected 95% CI] | Time verdict | Sefer / comparator median peak RSS (bytes) | RSS ratio | Signed delta (MiB) | Memory verdict |
|---|---:|---|---:|---:|---:|---|
| grow64 | 0.6284 [0.6256, 0.6313] | PARITY | 1367216128 / 1479294976 | 0.924 | -106.9 | NO BREACH |
| grow1k | 0.4914 [0.4833, 0.4996] | PARITY | 1173622784 / 1101766656 | 1.065 | +68.5 | NO BREACH |
| growmix | 0.4504 [0.4431, 0.4578] | PARITY | 1368526848 / 1122723840 | 1.219 | +234.4 | BREACH |
| regrow | 0.4585 [0.4516, 0.4657] | PARITY | 693170176 / 568760320 | 1.219 | +118.6 | BREACH |
| large | 9.9518 [9.7270, 10.1818] | SLOWER | 553639936 / 21909504 | 25.269 | +507.1 | BREACH |
| wild | 0.7491 [0.7376, 0.7607] | PARITY | 125112320 / 37568512 | 3.330 | +83.5 | BREACH |
| phase | 0.4721 [0.4688, 0.4755] | PARITY | 329342976 / 196057088 | 1.680 | +127.1 | BREACH |

<!-- P583-GENERATED-END -->

## Goal-rule outcomes

Against mimalloc, corrected-time parity fails only in `grow64` (upper bound 1.2839) and `growmix` (upper bound 1.1388); it passes in `grow1k`, `regrow` (upper bound 1.0933), `large`, `wild` and `phase` (upper bound 1.0425). The strict memory rule is breached in `grow64`, `growmix`, and `regrow`. Against System, corrected-time parity fails only in `large` (upper bound 10.1818) and passes in the other six scenarios; the strict memory rule is breached in `growmix`, `regrow`, `large`, `wild`, and `phase`. These are outcomes under the stated owner criteria, not a finding that System is an allocator alternative suitable for every deployment.

The `large` comparison with System is about 9.9518x slower for Sefer, with about 25.269x median peak RSS and +507.1 MiB; cause was not studied. The only investigation directions that may be considered are explicitly hypotheses: differences in allocation strategy, page residency/THP interaction, and workload-specific resource behavior. They are not findings or recommendations.

## Relationship to P470

P470 is the same Sefer/mimalloc protocol on a different host: AMD EPYC 7763 runner `runnervm5g69j` (kernel 7.0.0-1020-azure); P583 ran on an Intel Xeon Platinum 6975P-C (host `ip-10-0-132-240`, kernel 7.0.0-1018-aws). Both are single-run, one-host-per-scenario evidence. The Sefer/mi time verdicts differ between the two runs: P470 reports SLOWER in `grow64`, `growmix`, `regrow`, `wild` and `phase` (P470 upper bounds 1.242, 1.184, 1.135, 1.246, 1.171) and PARITY in `grow1k` and `large`; P583 reports SLOWER only in `grow64` and `growmix`, and `regrow`, `wild` and `phase` move to PARITY. CPU, kernel image and run differ together, so the cause of these transitions is not established. P470 is context for host/run dependency, not a controlled baseline; no improvement or regression is claimed by cross-report comparison.

## Not established

This run does not establish causal explanations, generalization across hosts/runs, or whether any particular mechanism explains time or RSS differences. In particular, the large/System disparity's cause is unstudied. Hypotheses above are investigation directions only; there are no recommendations or code/default decisions in this report.

## Reproduction and verification

The stdlib-only digest verifies the archive SHA-256 and member checksums, rejects unsafe archive paths, safely extracts to a temporary directory, reruns the official reducer against the extracted records, and compares archived reduced outputs. `--print` emits the generated block; `--check-report <file>` verifies the generated block between the markers and the companion summary CSV; `--write` is the explicit report/CSV generation action. `--selftest` exercises archive corruption, member/checksum failures, missing members, and unsafe paths.

```text
python -B -I docs/perf/p583/p583_results_digest.py --selftest
python -B -I docs/perf/p583/p583_slot_tools.py --selftest
python -B -I docs/perf/p583/p583_results_digest.py --write
python -B -I docs/perf/p583/p583_results_digest.py --check-report docs/perf/P583_STANDING_VS_SYSTEM_RESULTS.md
python -B -I docs/perf/p583/p583_results_digest.py --print
```

The archive is `docs/perf/p583/results/p583-49570536264.tar.gz`; its SHA-256 and per-member SHA-256 values are in `docs/perf/p583/results/manifest.sha256.json`.
