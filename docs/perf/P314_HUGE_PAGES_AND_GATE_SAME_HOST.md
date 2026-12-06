# P314 — huge pages explain the fault gap, and the P308 realloc gap reproduces on three AMD EPYC hosts

`bench` — measurement only. This report changes no code, no default and no feature. It closes two open questions of P313 (`docs/perf/P313_FAULT_PROBE.md`): whether the few faults of mimalloc in the 1 MiB `alloc_zeroed` cells come from transparent huge pages (its section 0, item 3), and whether the copied-realloc gaps of P308 are a property of the host or of the measuring regime (its item 5). The slot runs the probe of P313 (`examples/p313_fault_probe.rs`, now also reading `AnonHugePages` and `Rss` from `/proc/self/smaps_rollup` at the phase boundaries) and the R34-23 realloc gate (`examples/r34_23_realloc_direct_gate.rs`) in one job on one host, in an ABBA/BAAB order per repetition. It was dispatched three times; the three jobs landed on AMD EPYC machines (run 1 and run 3 on a 9V45, run 2 on a 7763); no Intel host came up in this round, so the Intel Xeon Platinum 8370C of P313 is not repeated here.

## 0. Verdict

Time ratios Sefer / mimalloc, geometric mean of nine paired repetitions with a 95% interval (below 1 means Sefer is faster). THP mode `madvise` on all three hosts, `production,alloc-stats,internals` build, 252 launches per run. The cross-run tables of section 2 are derived by `docs/perf/p314/p314_summary.mjs` from the three committed per-run reports.

1. **mimalloc's working set is backed by transparent huge pages under the system mode `madvise`; Sefer's is not.** `AnonHugePages` at the end of the phase, Sefer / mimalloc, KiB: `z1m-warm` setup 0 / 71680 and timed 0 / 98304, `z1m-fresh` timed 0 / 143360, the x2 4 MiB warm chain timed 0 / 18432 — the same figures in all three runs. The timed minor faults of Sefer are therefore 4 KiB faults (16129 or 16130 warm, 33782 or 33783 fresh, 999 for the warm x2 chain) against 25, 74 and 3 for mimalloc. This **settles** the question P313 left open for the 1 MiB faults: the difference is huge pages (observed), and the cost per page population is the cost of 4 KiB faults against 2 MiB faults.
2. **The realloc gap of P308 reproduces on all three hosts, in the gate and in the probe.** Gate, copied payload, Sefer / mimalloc: x2 to 4 MiB 4.862 [4.493; 5.262], 4.331 [3.725; 5.037], 5.150 [4.613; 5.750]; x1.25 4.412 [3.734; 5.214], 4.467 [3.794; 5.261], 4.933 [4.256; 5.718]; x1.5 2.012 [1.645; 2.461], 1.988 [1.803; 2.192], 2.350 [2.073; 2.665]; oscillation 1.617 [1.214; 2.154], 1.464 [1.357; 1.580], 1.569 [1.423; 1.731] (runs 1 to 3). The untouched cells and the x2 1 MiB cells stay faster than mimalloc, as in P308. The probe's x2 chain shows the same direction at a smaller size (cold 1.293 [1.261; 1.325], 1.325 [1.243; 1.412], 1.390 [1.329; 1.454]; warm 2.481 [2.380; 2.588], 2.255 [2.205; 2.306], 2.606 [2.273; 2.988]). **With P313 this means the gap is a property of the host type: it is absent on the Intel Xeon Platinum 8370C and present on the three AMD EPYC machines tried.** Which host property (huge-page handling in the virtual machine, memory bandwidth, the cost of a 4 KiB fault) is not established here.
3. **The gate is harsher than the probe on the same host.** Paired gate / probe ratio of the x2 chain (probe warm cell): 1.959 [1.825; 2.103], 1.921 [1.651; 2.235], 1.976 [1.676; 2.330]. In the per-chain times of the tables, Sefer's chain costs about the same in the gate as in the probe's warm cell (the probe's ns/op times its 16 steps), while mimalloc's chain is about half as costly in the gate; the gate warms every pattern once before it measures, the probe warms only the x2-to-1-MiB chain. **Computed:** from the table values. **Inferred:** that the fuller warm-up helps mimalloc and not Sefer.
4. **The `alloc_zeroed` 1 MiB ratios depend on the host.** warm 1.041 [1.027; 1.055], 1.253 [1.233; 1.274], 0.898 [0.881; 0.916]; fresh 1.175 [1.120; 1.232], 1.348 [1.333; 1.362], 1.025 [0.942; 1.114] (runs 1 to 3); the fault and huge-page figures of item 1 are identical across the three hosts, so the host effect is in the cost of the faults, not their number.
5. **The candidate lever follows from items 1 to 3 and is not tested here.** Sefer has a documented knob for exactly this (`huge_page_mode` default `Always` on supported Linux with a block minimum of `huge_page_block_min_bytes`, README settings table), so the question for the next round is whether a lower minimum, or advice for fresh Large blocks of 1 MiB to 8 MiB under the system mode `madvise`, closes these gaps without the resident-set cost that P290 measured under `always` (wild 1126 against 123 MiB). The probe can test it without a product change by constructing the allocator with that configuration as a third arm.
6. **Not measured:** an Intel host in this round, the installed `#[global_allocator]` path, other kernels, and any lever.

## 1. What was measured

Measurement branch `p314-measure-20261206` (workflow slot `g1-leafpool-paired.yml`, manual dispatch, one job per run; head `abed046386cbf059c627c3ab1f386beefd83d7df`, a child of the commit that PR 411 merges; the slot's workflow is `docs/perf/p314/measurement_branch.patch`). Runs: `47640315322` (run 1), `47640477327` (run 2), `47640482432` (run 3). Each run builds both examples with `--features production,alloc-stats,internals` in one job, records both binary hashes (the probe's and the gate's, which must differ), and runs for nine repetitions the six probe cells in manifest order (each as an ABBA or BAAB quartet of launches) followed by one quartet of the gate (`--samples 1`, all twelve cells per process). The probe and the statistic are those of P313 (`docs/perf/P313_FAULT_PROBE.md` §1 and §4); the gate table uses one `ns_per_chain` sample per arm per repetition, paired per repetition, geometric mean over nine repetitions with a 95% t interval on the logs (8 degrees of freedom).

1. **Entry point under test.** As in P313 and P308: `GlobalAlloc` methods called directly on a static `SeferAlloc` and a static `MiMalloc` (probe) and the gate's own direct-call shape; nothing is claimed about the installed `#[global_allocator]` path.
2. **Oracles of the reducer.** `docs/perf/p313/p313_reducer.py` (shared with P313) rejects, among others, a wrong record count or slot sequence, a probe or gate record whose binary hash is not the matching hash of `machine.txt`, wrong ops, a malformed phase or smaps field, gate samples that do not cover the twelve cells exactly once, and a report that does not regenerate byte-identically (`--check`); its self-test runs in CI. The committed reports regenerate from the committed raw records.
3. **No lever is judged here.** The `AnonHugePages` figures are observations of what each allocator's working set looked like, not a test of a fix.

## 2. Tables

The cross-run tables follow (`docs/perf/p314/p314_summary.md`, byte-identical to the output of `p314_summary.mjs`; the CSV `p314_summary.csv` is next to it). The full per-run reports are `docs/perf/p314/run1/p314_report.md`, `run2/` and `run3/` (the probe tables with the phase columns, and the gate tables with the ns per chain).

Probe cells, time ratio Sefer / mimalloc, geometric mean [95% CI] (below 1: Sefer faster):

| probe cell | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (AMD EPYC 7763 64-Core Processor) | run3 (AMD EPYC 9V45 96-Core Processor) |
|---|---:|---:|---:|
| z1m-warm | 1.041 [1.027; 1.055] | 1.253 [1.233; 1.274] | 0.898 [0.881; 0.916] |
| z1m-fresh | 1.175 [1.120; 1.232] | 1.348 [1.333; 1.362] | 1.025 [0.942; 1.114] |
| realloc-x2-4mib-copied | 1.293 [1.261; 1.325] | 1.325 [1.243; 1.412] | 1.390 [1.329; 1.454] |
| realloc-x1p25-1mib-copied | 1.562 [1.407; 1.734] | 1.652 [1.450; 1.881] | 1.772 [1.487; 2.113] |
| realloc-x2-4mib-copied-warm | 2.481 [2.380; 2.588] | 2.255 [2.205; 2.306] | 2.606 [2.273; 2.988] |
| realloc-x1p25-1mib-copied-warm | 1.459 [1.408; 1.511] | 1.553 [1.463; 1.650] | 1.462 [1.369; 1.561] |

Realloc gate on the same host, time ratio Sefer / mimalloc per chain:

| gate cell | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (AMD EPYC 7763 64-Core Processor) | run3 (AMD EPYC 9V45 96-Core Processor) |
|---|---:|---:|---:|
| geometric_x2_4mib / copied | 4.862 [4.493; 5.262] | 4.331 [3.725; 5.037] | 5.150 [4.613; 5.750] |
| geometric_x2_4mib / untouched | 0.612 [0.518; 0.724] | 0.507 [0.403; 0.639] | 0.565 [0.492; 0.649] |
| geometric_x2_1mib / copied | 0.168 [0.150; 0.190] | 0.178 [0.154; 0.206] | 0.215 [0.149; 0.310] |
| geometric_x2_1mib / untouched | 0.138 [0.119; 0.159] | 0.158 [0.141; 0.177] | 0.130 [0.117; 0.145] |
| geometric_x1p5_1mib / copied | 2.012 [1.645; 2.461] | 1.988 [1.803; 2.192] | 2.350 [2.073; 2.665] |
| geometric_x1p5_1mib / untouched | 0.129 [0.106; 0.157] | 0.164 [0.144; 0.186] | 0.170 [0.147; 0.198] |
| geometric_x1p25_1mib / copied | 4.412 [3.734; 5.214] | 4.467 [3.794; 5.261] | 4.933 [4.256; 5.718] |
| geometric_x1p25_1mib / untouched | 0.266 [0.205; 0.344] | 0.377 [0.336; 0.424] | 0.254 [0.188; 0.342] |
| shrink_grow_osc / copied | 1.617 [1.214; 2.154] | 1.464 [1.357; 1.580] | 1.569 [1.423; 1.731] |
| shrink_grow_osc / untouched | 1.354 [1.264; 1.450] | 1.372 [1.176; 1.599] | 1.380 [1.212; 1.570] |
| neighbour_pressure / copied | 0.045 [0.039; 0.053] | 0.026 [0.022; 0.032] | 0.046 [0.042; 0.051] |
| neighbour_pressure / untouched | 0.001 [0.001; 0.001] | 0.000 [0.000; 0.001] | 0.001 [0.001; 0.001] |

Cross-check, paired gate/probe ratio of the x2 4 MiB copied chain (probe warm cell), geometric mean [95% CI]:

| quantity | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (AMD EPYC 7763 64-Core Processor) | run3 (AMD EPYC 9V45 96-Core Processor) |
|---|---:|---:|---:|
| gate / probe-warm, x2 4 MiB copied | 1.959 [1.825; 2.103] | 1.921 [1.651; 2.235] | 1.976 [1.676; 2.330] |

Timed-phase minor faults and `AnonHugePages` at the end of the phase (KiB), Sefer / mimalloc:

| cell, phase, quantity | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (AMD EPYC 7763 64-Core Processor) | run3 (AMD EPYC 9V45 96-Core Processor) |
|---|---:|---:|---:|
| z1m-warm, setup, minor faults | 327 / 38 | 327 / 38 | 327 / 38 |
| z1m-warm, setup, AnonHugePages end | 0 / 71680 | 0 / 71680 | 0 / 71680 |
| z1m-warm, timed, minor faults | 16129 / 25 | 16130 / 25 | 16130 / 25 |
| z1m-warm, timed, AnonHugePages end | 0 / 98304 | 0 / 98304 | 0 / 98304 |
| z1m-fresh, timed, minor faults | 33783 / 74 | 33782 / 74 | 33782 / 74 |
| z1m-fresh, timed, AnonHugePages end | 0 / 143360 | 0 / 143360 | 0 / 143360 |
| realloc-x2-4mib-copied-warm, timed, minor faults | 999 / 3 | 999 / 3 | 999 / 3 |
| realloc-x2-4mib-copied-warm, timed, AnonHugePages end | 0 / 18432 | 0 / 18432 | 0 / 18432 |


## 3. Reproduction

1. Dispatch the workflow on the measurement branch: `gh workflow run g1-leafpool-paired.yml --ref p314-measure-20261206` (the branch is deleted after this report; re-create it by applying `docs/perf/p314/measurement_branch.patch` to the parent commit of its head, then dispatch).
2. Download the artifact into an empty directory and run `python3 docs/perf/p313/p313_reducer.py <dir>/raw.jsonl.gz --report p314_report.md`.
3. Check a committed run: `python3 docs/perf/p313/p313_reducer.py docs/perf/p314/run1/data/raw.jsonl.gz --check --report docs/perf/p314/run1/p314_report.md`; the cross-run tables: `node docs/perf/p314/p314_summary.mjs --dir docs/perf/p314 --check docs/perf/p314`.
