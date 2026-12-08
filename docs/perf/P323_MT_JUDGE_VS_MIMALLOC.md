# P323 — multithreaded xmalloc-test, cache-scratch and cache-thrash against mimalloc: Sefer is not a loss in any of the 156 ensembles (52 cells on 3 hosts); lowest 0.327, highest 1.008 (an allocation-free control)

`bench` — a new measurement example and measurement only; no allocator code, default or feature changes. The registration of the example adds a `[[example]]` block to `Cargo.toml`, which carries the EV-1 evidence re-verification (commits `ci(evidence)`). This is the first batch A2 to A4 of the standard-benchmark plan (`docs/research/321_standard_benchmark_coverage.md`): the multithreaded shapes of the xmalloc-test and cache-scratch / cache-thrash families, **16 odd seeds** on **three hosts**: AMD EPYC 7763, AMD EPYC 9V45 and Intel Xeon 6975P-C (each run is one host; AMD and Intel are never pooled). The loss rule was fixed before any data: a cell is a **LOSS** iff the point of the ensemble (geometric mean over the 16 per-seed ratios) is above 1.03 and the lower 95% bound (seed-cluster bootstrap) is above 1.

## 0. Verdict

1. **No loss.** 156 ensembles (52 cells x 3 hosts), 0 LOSS. The highest point is 1.008 (`xmalloc:queue:mixed:4` on AMD EPYC 9V45), an allocation-free control; the lowest is 0.327 (`xmalloc:local:fixed64:4` on Intel Xeon 6975P-C).
2. **Per host** (section 2): AMD EPYC 7763: 52 cells, no loss, 0 with the point above 1.03, 2 above 1, lowest 0.556, median 0.712, highest 1.002; Intel Xeon 6975P-C: 52 cells, no loss, 0 with the point above 1.03, 2 above 1, lowest 0.327, median 0.625, highest 1.001; AMD EPYC 9V45: 52 cells, no loss, 0 with the point above 1.03, 3 above 1, lowest 0.466, median 0.832, highest 1.008.
3. **Per case** (lowest / median / highest point over the cells of the case): xmalloc 0.575 / 0.862 / 1.002 | 0.327 / 0.772 / 1.001 | 0.556 / 0.855 / 1.008; cache-scratch 0.588 / 0.682 / 0.924 | 0.483 / 0.601 / 0.798 | 0.471 / 0.807 / 0.956; cache-thrash 0.556 / 0.705 / 0.955 | 0.526 / 0.639 / 0.748 | 0.466 / 0.816 / 0.965 (hosts in the order AMD 7763, Intel 6975P-C, AMD 9V45).
4. **The allocation-free controls hold.** The `queue` variants of xmalloc move only payload IDs between threads and make zero allocator calls, so their ratio must be 1 whatever the harness does: the six queue cells per host are between 0.986 and 1.008, i.e. the harness adds no bias between the arms.
5. **Where Sefer is far ahead:** the lowest point per host is 0.556 on AMD EPYC 7763 (`cache-thrash:line-isolated::1:1`), 0.327 on Intel Xeon 6975P-C (`xmalloc:local:fixed64:4`), 0.466 on AMD EPYC 9V45 (`cache-thrash:line-isolated::4:1`) (the full board is in section 2). Against the system allocator: Sefer / System is between 0.162 and 1.069 and mimalloc / System between 0.270 and 2.354 over all 156 ensembles (the control column of the reports, never a loss axis).
6. **What this does not say.** These are the multithreaded shapes of the standard families on 4-vCPU hosted machines (at most 4 worker threads), time per unit of work only (no latency tails, no resident-set axis), with the plain production `SeferAlloc::new()` and one binary for all arms. The larson and mstress families, thread counts above 4 and tail latency are not covered (section 4).

## 1. What was measured

1. **The judge** is the new `examples/p321_mt_judge` (`--features production`): direct `GlobalAlloc` calls on one static per arm (`sefer` = the plain `SeferAlloc::new()`, `mi` = `MiMalloc`, `sys` = `System`) through identical `#[inline(never)]` shims, no `#[global_allocator]`, so harness bookkeeping goes to `System`. Storage is preallocated before the timer; one JSON line per process; integers above 2^53 as decimal strings.
2. **Cells** (52): `xmalloc` = 262144 payloads in batches of 256 moved from producer threads to consumer threads through bounded forward lanes (variants `remote`: consumer frees, `local`: ownership returns for a producer-side free, `queue`: IDs only; shapes `fixed64` and `mixed` = the exact 17-size list 8 to 2048 bytes; 1, 2 or 4 threads; `remote` needs at least 2): 16 cells. `cache-scratch` and `cache-thrash` = 1024 rounds per worker of alloc, write sweeps, free of objects of 1, 8 or 16 bytes (`native-layout` and `line-isolated` placement; 1, 2, 4 threads): 18 cells each; cache-scratch adds one coordinator-allocated gift per worker freed by the worker (foreign free). Time is normalized per completed payload (xmalloc) or per written byte (cache cases).
3. **Statistic and oracles.** Per seed the six permutation-paired repetitions give the log ratio; the ensemble is the geometric mean over the 16 seeds with a bootstrap over seeds. Each process is launched once per arm and permutation in balanced order (18 timed launches per cell and seed, plus 3 untimed oracle launches per cell and seed that count allocator calls at the call site and check conservation (free = alloc, remote frees a subset of frees) and equality with the fixed-work plan). The reducer (`docs/perf/p323/p323_reducer.py`) rejects any record whose counts differ from the plan, whose workload checksum or trace hash differs across the three arms, whose THP mode disagrees between `machine.txt` and the process, or whose binary hash is not the single one of the run. 17472 launches per run, 14976 timed.
4. **Runs** (manual dispatches of the slot, `.github/workflows/p323-slot.yml.txt`, measurement branch `p323-measure-20261207`, head `e5e6933d61bc596d13c6814d27e33f5e0b753355`; the slot as it ran is `docs/perf/p323/measurement_branch.patch`): `47754843282` (AMD EPYC 7763), `47754849616` (Intel Xeon 6975P-C), `47754856369` (AMD EPYC 9V45); THP `madvise` (read, never changed). The per-run reports are the CI outputs; they regenerate byte-identically from the committed raw records under the CI file layout (`--check`).

## 2. Tables

The board is generated by `docs/perf/p323/p323_summary.mjs` from the committed per-run `summary.csv` (`docs/perf/p323/p323_summary_all.md`, CSV `p323_summary_all.csv`); per-run reports, raw records and loss lists are in `docs/perf/p323/run1/` to `run3/`.

### Per-run statistics and the cell board

All figures are derived by `p323_summary.mjs` from the committed per-run `summary.csv` (reducer output); ratios are Sefer / mimalloc normalized time (xmalloc: ns per completed payload; cache cases: ns per written byte), 16 odd seeds, six paired repetitions per seed, seed-cluster bootstrap 95% interval; a cell is a LOSS iff the point is above 1.03 and the lower bound above 1 (`candidate` = 16 seeds and not a loss).

Per host:

| host | run | cells | LOSS | point above 1.03 | point above 1 | lowest point | median point | highest point (cell) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| AMD EPYC 7763 64-Core Processor | run1 | 52 | 0 | 0 | 2 | 0.556 | 0.712 | 1.002 (xmalloc:queue:fixed64:1) |
| Intel(R) Xeon(R) 6975P-C | run2 | 52 | 0 | 0 | 2 | 0.327 | 0.625 | 1.001 (xmalloc:queue:mixed:2) |
| AMD EPYC 9V45 96-Core Processor | run3 | 52 | 0 | 0 | 3 | 0.466 | 0.832 | 1.008 (xmalloc:queue:mixed:4) |

Per case (point of the ensemble, lowest / median / highest over the cells of the case):

| case | cells | AMD EPYC 7763 64-Core Processor | Intel(R) Xeon(R) 6975P-C | AMD EPYC 9V45 96-Core Processor |
|---|---:|---|---|---|
| xmalloc | 16 | 0.575 / 0.862 / 1.002 | 0.327 / 0.772 / 1.001 | 0.556 / 0.855 / 1.008 |
| cache-scratch | 18 | 0.588 / 0.682 / 0.924 | 0.483 / 0.601 / 0.798 | 0.471 / 0.807 / 0.956 |
| cache-thrash | 18 | 0.556 / 0.705 / 0.955 | 0.526 / 0.639 / 0.748 | 0.466 / 0.816 / 0.965 |

Cells (point and bootstrap 95% interval of `sefer` / `mi`):

| cell | AMD EPYC 7763 64-Core Processor (run1) | Intel(R) Xeon(R) 6975P-C (run2) | AMD EPYC 9V45 96-Core Processor (run3) |
|---|---|---|---|
| cache-scratch:line-isolated::1:1 | 0.623 [0.570; 0.678] | 0.684 [0.644; 0.724] | 0.639 [0.598; 0.682] |
| cache-scratch:line-isolated::1:16 | 0.759 [0.711; 0.809] | 0.798 [0.732; 0.865] | 0.874 [0.842; 0.906] |
| cache-scratch:line-isolated::1:8 | 0.695 [0.649; 0.742] | 0.673 [0.620; 0.731] | 0.833 [0.802; 0.864] |
| cache-scratch:line-isolated::2:1 | 0.863 [0.820; 0.908] | 0.508 [0.474; 0.548] | 0.804 [0.751; 0.858] |
| cache-scratch:line-isolated::2:16 | 0.922 [0.899; 0.942] | 0.527 [0.506; 0.549] | 0.952 [0.933; 0.968] |
| cache-scratch:line-isolated::2:8 | 0.877 [0.845; 0.908] | 0.483 [0.457; 0.513] | 0.934 [0.906; 0.958] |
| cache-scratch:line-isolated::4:1 | 0.598 [0.555; 0.651] | 0.534 [0.494; 0.583] | 0.471 [0.422; 0.531] |
| cache-scratch:line-isolated::4:16 | 0.669 [0.636; 0.706] | 0.596 [0.567; 0.632] | 0.668 [0.643; 0.694] |
| cache-scratch:line-isolated::4:8 | 0.622 [0.579; 0.671] | 0.636 [0.591; 0.683] | 0.577 [0.548; 0.607] |
| cache-scratch:native-layout::1:1 | 0.633 [0.600; 0.668] | 0.702 [0.655; 0.751] | 0.650 [0.606; 0.693] |
| cache-scratch:native-layout::1:16 | 0.744 [0.700; 0.790] | 0.676 [0.610; 0.749] | 0.870 [0.846; 0.894] |
| cache-scratch:native-layout::1:8 | 0.649 [0.602; 0.698] | 0.727 [0.675; 0.782] | 0.845 [0.812; 0.876] |
| cache-scratch:native-layout::2:1 | 0.855 [0.807; 0.904] | 0.545 [0.504; 0.592] | 0.809 [0.757; 0.860] |
| cache-scratch:native-layout::2:16 | 0.924 [0.898; 0.947] | 0.495 [0.475; 0.520] | 0.956 [0.933; 0.975] |
| cache-scratch:native-layout::2:8 | 0.877 [0.843; 0.909] | 0.497 [0.469; 0.528] | 0.930 [0.904; 0.954] |
| cache-scratch:native-layout::4:1 | 0.588 [0.545; 0.637] | 0.577 [0.537; 0.621] | 0.497 [0.450; 0.553] |
| cache-scratch:native-layout::4:16 | 0.649 [0.622; 0.680] | 0.607 [0.579; 0.638] | 0.670 [0.645; 0.694] |
| cache-scratch:native-layout::4:8 | 0.622 [0.576; 0.677] | 0.616 [0.573; 0.659] | 0.573 [0.539; 0.609] |
| cache-thrash:line-isolated::1:1 | 0.556 [0.522; 0.596] | 0.656 [0.631; 0.681] | 0.566 [0.533; 0.603] |
| cache-thrash:line-isolated::1:16 | 0.709 [0.667; 0.753] | 0.736 [0.685; 0.788] | 0.883 [0.864; 0.904] |
| cache-thrash:line-isolated::1:8 | 0.653 [0.619; 0.696] | 0.658 [0.622; 0.696] | 0.850 [0.837; 0.864] |
| cache-thrash:line-isolated::2:1 | 0.897 [0.863; 0.935] | 0.551 [0.519; 0.592] | 0.834 [0.774; 0.894] |
| cache-thrash:line-isolated::2:16 | 0.955 [0.939; 0.967] | 0.565 [0.540; 0.597] | 0.965 [0.955; 0.974] |
| cache-thrash:line-isolated::2:8 | 0.919 [0.899; 0.937] | 0.544 [0.515; 0.578] | 0.924 [0.897; 0.949] |
| cache-thrash:line-isolated::4:1 | 0.668 [0.613; 0.732] | 0.620 [0.557; 0.690] | 0.466 [0.412; 0.533] |
| cache-thrash:line-isolated::4:16 | 0.715 [0.679; 0.756] | 0.694 [0.656; 0.735] | 0.754 [0.710; 0.802] |
| cache-thrash:line-isolated::4:8 | 0.692 [0.653; 0.734] | 0.654 [0.606; 0.707] | 0.655 [0.610; 0.707] |
| cache-thrash:native-layout::1:1 | 0.602 [0.561; 0.646] | 0.652 [0.626; 0.680] | 0.573 [0.552; 0.599] |
| cache-thrash:native-layout::1:16 | 0.701 [0.666; 0.736] | 0.748 [0.716; 0.779] | 0.877 [0.853; 0.898] |
| cache-thrash:native-layout::1:8 | 0.656 [0.631; 0.680] | 0.664 [0.631; 0.698] | 0.840 [0.829; 0.850] |
| cache-thrash:native-layout::2:1 | 0.895 [0.866; 0.920] | 0.546 [0.516; 0.579] | 0.797 [0.748; 0.847] |
| cache-thrash:native-layout::2:16 | 0.955 [0.934; 0.971] | 0.577 [0.545; 0.616] | 0.957 [0.940; 0.971] |
| cache-thrash:native-layout::2:8 | 0.935 [0.912; 0.955] | 0.526 [0.498; 0.560] | 0.935 [0.917; 0.952] |
| cache-thrash:native-layout::4:1 | 0.688 [0.624; 0.763] | 0.623 [0.566; 0.688] | 0.475 [0.418; 0.544] |
| cache-thrash:native-layout::4:16 | 0.712 [0.681; 0.748] | 0.710 [0.670; 0.757] | 0.713 [0.675; 0.759] |
| cache-thrash:native-layout::4:8 | 0.676 [0.636; 0.723] | 0.627 [0.586; 0.671] | 0.608 [0.570; 0.653] |
| xmalloc:local:fixed64:1 | 0.711 [0.680; 0.742] | 0.850 [0.805; 0.896] | 0.866 [0.836; 0.897] |
| xmalloc:local:fixed64:2 | 0.871 [0.823; 0.913] | 0.810 [0.780; 0.840] | 0.844 [0.780; 0.905] |
| xmalloc:local:fixed64:4 | 0.595 [0.574; 0.615] | 0.327 [0.297; 0.362] | 0.649 [0.610; 0.688] |
| xmalloc:local:mixed:1 | 0.684 [0.655; 0.712] | 0.734 [0.698; 0.771] | 0.702 [0.677; 0.729] |
| xmalloc:local:mixed:2 | 0.766 [0.734; 0.795] | 0.608 [0.581; 0.636] | 0.735 [0.701; 0.767] |
| xmalloc:local:mixed:4 | 0.575 [0.553; 0.595] | 0.342 [0.325; 0.360] | 0.556 [0.540; 0.571] |
| xmalloc:queue:fixed64:1 | 1.002 [0.988; 1.027] | 1.000 [0.997; 1.003] | 0.995 [0.986; 1.000] |
| xmalloc:queue:fixed64:2 | 0.998 [0.992; 1.003] | 0.997 [0.990; 1.003] | 1.000 [0.995; 1.005] |
| xmalloc:queue:fixed64:4 | 0.999 [0.958; 1.038] | 0.989 [0.975; 1.001] | 1.006 [0.988; 1.033] |
| xmalloc:queue:mixed:1 | 0.994 [0.985; 1.002] | 0.998 [0.995; 1.001] | 0.997 [0.982; 1.007] |
| xmalloc:queue:mixed:2 | 1.001 [0.997; 1.005] | 1.001 [0.996; 1.007] | 0.999 [0.995; 1.004] |
| xmalloc:queue:mixed:4 | 0.986 [0.938; 1.016] | 1.001 [0.985; 1.022] | 1.008 [0.998; 1.031] |
| xmalloc:remote:fixed64:2 | 0.921 [0.845; 0.992] | 0.355 [0.343; 0.367] | 0.830 [0.756; 0.902] |
| xmalloc:remote:fixed64:4 | 0.602 [0.578; 0.627] | 0.495 [0.436; 0.564] | 0.596 [0.567; 0.625] |
| xmalloc:remote:mixed:2 | 0.853 [0.818; 0.885] | 0.518 [0.502; 0.534] | 0.898 [0.853; 0.939] |
| xmalloc:remote:mixed:4 | 0.615 [0.603; 0.627] | 0.385 [0.364; 0.409] | 0.577 [0.559; 0.595] |

## 3. Defects of the new judge found by the first real runs

The one-seed smoke runs on CI exposed three defects that no local check could (the judge is built and run only on CI), each fixed before the three runs above: (1) a producer asserted that **all** 1024 batch ordinals had returned, which holds for one producer only; with two producers each owns the batches `b % producers == worker`, and the panicking thread left the others waiting forever (a hang, not a crash); (2) the return lanes were bounded like the forward lanes, which allows a producer blocked on a full forward lane and a consumer blocked on a full return lane to wait for each other (the return lanes now hold the whole batch population); (3) the slot wrote the binary hash under a label the reducer did not parse. The driver now kills a child that does not finish within 120 s and prints its stderr (the first hang had run for two hours of a six-hour job before it was cancelled).

## 4. Limits

1. Hosted virtual machines with 4 vCPUs: at most 4 worker threads, no oversubscription, no NUMA; each host model was seen in one run.
2. First-phase modes only (`time`, `oracle`); time per unit of work, no latency percentiles, no resident-set or fragmentation axis, no larger thread counts.
3. The cells are the shapes of the xmalloc-test and cache-scratch / cache-thrash families re-implemented here with fixed work (`docs/research/321_standard_benchmark_coverage.md` sections 6 and 7), not the original binaries; larson and mstress are separate rows of the plan.
4. One binary for all arms; the system allocator is the host's glibc; `MiMalloc` is the crate's static.

## 5. Reproduction

1. `gh workflow run g1-leafpool-paired.yml --ref p323-measure-20261207 -f seeds=16` (the branch is deleted after this report; re-create it by applying `docs/perf/p323/measurement_branch.patch` to this repository and dispatch). The dispatch lands on whichever host type the pool gives.
2. Per run: `py -3 -I docs/perf/p323/p323_reducer.py <raw.jsonl.gz> --machine <machine.txt> --report <report.md> --csv <summary.csv> --losses <losses.jsonl>` run from a directory in which the arguments read `target/p323-slot/...` (add `--check`); board: `node docs/perf/p323/p323_summary.mjs --dir docs/perf/p323 --check docs/perf/p323`.

## 6. Next

1. Larson and mstress at 1, 2 and 4 threads (the next rows of the plan) and a resident-set axis for the multithreaded cells.
2. Thread counts above 4 need a larger host; the plan's scaling rows are open.
3. A loss in any of these cells in a later run goes to the profiling packet (task #320); today there is nothing to fix here.

## 7. Correction (2026-12-08, #339)

This section corrects the report above without declaring its results false; the numbers in sections 0–2 remain the record of what the harness measured.

1. **Timer start included setup.** In the judge as run, workers performed their remaining setup (per-worker affinity pin, scratch allocation and, in `cache-scratch`, the deallocation of the coordinator-assigned gift **through the measured allocator itself**) after the spawn point and before the first barrier the coordinator waited on, so part of that setup cost was inside the interval the coordinator took as the measured phase. The setup ran under the arm being measured, so the bias direction is arm-dependent and the effect size on the ratios is unknown. Corrected in `examples/p321_mt_judge` (#339): every worker now signals readiness on a dedicated ready barrier only after ALL setup is complete, the coordinator takes `t1` after that barrier and releases the measured phase through a separate start barrier, so no worker enters measured work before `t1` and no setup falls in the timed window.
2. **`full_ns` stopped before the joins.** The old full duration was read at the end barrier, before the worker threads were joined; it did not include the join drain. Corrected: `full_ns` now ends only after all worker joins.
3. **Workload checksum masked read bytes in xmalloc T=1 `local`.** In the serial local baseline the judge stored the actual `read_payload` digest per payload and then overwrote it with the synthetic `fold_value` for every variant, so the recorded checksum never proved that the read bytes were examined in that path. Corrected: the synthetic fold is stored only in the queue variant (which moves IDs only and never reads); the `local` path keeps the digest of the bytes actually read. The multithreaded remote/local paths keep their checksum logic (their timing windows change with points 1 and 2). This changes the recorded checksum of T=1 `local` cells only (the reducer compares the digests of `time` records as well as of `oracle` records). Because the correction removes the needless synthetic `fold_value` store from the measured xmalloc T=1 `local` path (work inside the timed window), the effect on the prior T=1 `local` timing itself is unknown; that cell is re-measured in the repeat below.
4. **Scope of the verdict.** "0 LOSS in 156 ensembles" holds for the window the harness actually measured, as corrected in points 1–3; it does not establish the true effect size, and none of the reported wins is declared false — they remain valid measurements of that window, pending the repeat below.
5. **Repeat plan (GitHub CI only).** Re-run on the same slot with the corrected judge, re-creating the measurement branch by applying `docs/perf/p323/measurement_branch.patch` (the slot template of record is in that patch; head of record `e5e6933d61bc596d13c6814d27e33f5e0b753355`, same driver/reducer/summary tools, same loss rule):
   - **Stage 1 — short cells and near-1 controls first** (enumerated from the committed board `docs/perf/p323/p323_summary_all.csv`/`.md`, saved runs `run1`–`run3`): the 16 single-thread (T=1) cells — `xmalloc:local:fixed64:1`, `xmalloc:local:mixed:1`, `xmalloc:queue:fixed64:1`, `xmalloc:queue:mixed:1`, and the cache-scratch and cache-thrash `line-isolated` and `native-layout` cells at `::1:1`, `::1:8`, `::1:16` (saved points: `xmalloc:local:*:1` 0.684–0.866, the two `xmalloc:queue:*:1` controls 0.994–1.002, cache T=1 0.556–0.883) — and the six `xmalloc:queue` control cells per host whose saved points lie nearest 1 (0.986–1.008; `xmalloc:queue:fixed64:1` 1.002 on run1, `xmalloc:queue:mixed:2` 1.001 on run2, `xmalloc:queue:mixed:4` 1.008 on run3). In addition, Stage 1 reruns **every** saved host/cell point >= 0.95 from the 24-point list below, in addition to all T=1 cells; where a point overlaps an already-rerun cell (e.g. `xmalloc:queue:*:1`), the cell is run only once. Stage 1 uses the same protocol as Stage 2: 16 odd seeds × 6 paired repetitions per rerun cell per host. The measurement-branch slot selects whole families with `--cases`/`--seeds`; for Stage 1 the parent instead passes the exact cell list to the driver with `--cells KEY[,KEY...]` (the driver accepts whole-cell keys), checks the CPU model printed by each host against the saved runs before comparing, and compares the six near-1 cells with the saved intervals. For completeness, the following enumerates every saved P323 cell point >= 0.95 from `docs/perf/p323/p323_summary_all.csv`, with host and cell key (24 points across 3 hosts, including all saved points >= 0.95). These are **historical point estimates** from the saved runs of the original (uncorrected) judge — they are not fresh evidence for the corrected harness, and the repeat below re-measures them:
   - AMD EPYC 7763: `cache-thrash:line-isolated::2:16` 0.954806; `cache-thrash:native-layout::2:16` 0.955464; `xmalloc:queue:fixed64:1` 1.002426; `xmalloc:queue:fixed64:2` 0.997644; `xmalloc:queue:fixed64:4` 0.998733; `xmalloc:queue:mixed:1` 0.994350; `xmalloc:queue:mixed:2` 1.000964; `xmalloc:queue:mixed:4` 0.985852.
   - Intel Xeon 6975P-C: `xmalloc:queue:fixed64:1` 0.999986; `xmalloc:queue:fixed64:2` 0.996704; `xmalloc:queue:fixed64:4` 0.989358; `xmalloc:queue:mixed:1` 0.998298; `xmalloc:queue:mixed:2` 1.001233; `xmalloc:queue:mixed:4` 1.000755.
   - AMD EPYC 9V45: `cache-scratch:line-isolated::2:16` 0.952355; `cache-scratch:native-layout::2:16` 0.956166; `cache-thrash:line-isolated::2:16` 0.965426; `cache-thrash:native-layout::2:16` 0.956622; `xmalloc:queue:fixed64:1` 0.995204; `xmalloc:queue:fixed64:2` 1.000227; `xmalloc:queue:fixed64:4` 1.005700; `xmalloc:queue:mixed:1` 0.997449; `xmalloc:queue:mixed:2` 0.999430; `xmalloc:queue:mixed:4` 1.007753.
   Criteria: queue controls stay within their saved intervals (harness bias check); T=1 cells compared against the saved points with the same seed-cluster bootstrap, flagging any interval that no longer contains the saved point.

   Repeat done (2026-12-08): 0 LOSS in 312 ensembles over four CPU models — see `docs/perf/P323B_MT_JUDGE_CORRECTED_REPEAT.md` (the repeat is the record of record; this report's numbers remain the archive of the old window).
   - **Stage 2 — broader confirmation:** all 52 cells × 3 hosts × 16 seeds × 6 paired repetitions (the original design), same reducer/summary pipeline with `--check`; the corrected board replaces the table above as the current record only when all three runs complete, with the old board retained as the archive of the measured window.
   - Comparison criterion of record is unchanged: a cell is a LOSS iff the point is above 1.03 and the lower 95% bound is above 1.
