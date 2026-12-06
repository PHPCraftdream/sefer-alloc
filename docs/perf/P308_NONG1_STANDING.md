# P308 — the non-G1 families against mimalloc on current `main`: at par or faster almost everywhere, four named losses

`bench` — measurement only. This report changes no code, no default and no feature. The census of committed comparisons (`docs/perf/VS_MIMALLOC_CENSUS_20261206.md`) found no committed measurement of any family outside the seven G1 scenarios on current `main`; the older trees showed the remote-free owner phase up to 4.66 times mimalloc's time (P281), the MT macro workloads 1.2 to 1.4 times, and a realloc chain 1.14 times. This report measures the families that have a judge on one `main`, once, paired against mimalloc.

## 0. Verdict

Time ratios Sefer / mimalloc, geometric mean of nine paired repetitions with a 95% interval (a ratio below 1 means Sefer is faster). One workflow run (`47604837498`) on hosted Linux; two jobs ran on two machines, so the ratios of different families are not comparable with each other: the remote-free owner phase on an AMD EPYC 9V74, the other families on an AMD EPYC 7763; THP `madvise`, read back. The build is `production`; the realloc gate additionally needs `alloc-stats` and `internals`.

1. **Small direct and churn (`bench_table_paired`, three arms in one process, nine processes): Sefer is faster in 11 of 12 cells.** `direct` 64 B 0.885 [0.798; 0.980], 256 B 0.606, 1 KiB 0.366; `churn` 16 B 0.699, 64 B 0.629, 256 B 0.423, 1 KiB 0.269; `churn_write` 16 B 0.739, 64 B 0.723, 256 B 0.462, 1 KiB 0.327. **The one loss: `direct` 16 B 1.146 [1.130; 1.162].** It is the warm bulk 16 B cell that the BT1 report (`docs/perf/BT1_PAIRED_BENCH_TABLE.md`) already names as the one clear loss under `production`.
2. **Remote-free owner phase (RP2): equal or faster except 64 × 64.** 4 × 64 0.903 [0.823; 0.990], 16 × 64 0.937 [0.881; 0.997], 16 × 1024 0.865 [0.777; 0.962]; **64 × 64 1.084 [1.063; 1.106]** (8.4% slower; 1.093 [1.070; 1.117] in a first run on the same CPU type). The P281 gaps (1.54 to 4.66 times) are not reproduced.
3. **MT macro (`larson` and `mstress`, 1 and 4 threads): nowhere slower.** `larson` T1 0.937 [0.839; 1.047], T4 0.878 [0.745; 1.036]; `mstress` T1 0.767 [0.740; 0.796], T4 0.897 [0.795; 1.012]. A first run on an Intel Xeon 6975P-C gave 0.793 to 0.821 for the four cells.
4. **Realloc chains: five of twelve cells are slower, all of them where the payload is copied.** `copied`: `geometric_x2_4mib` **4.414 [4.193; 4.647]**, `geometric_x1p25_1mib` **3.825 [3.308; 4.423]**, `geometric_x1p5_1mib` **1.965 [1.812; 2.132]**, `shrink_grow_osc` **1.532 [1.386; 1.693]**; `shrink_grow_osc/untouched` 1.478 [1.306; 1.672]. The other seven cells are faster (0.185 to 0.716, and `neighbour_pressure` 0.036 and 0.001, which is implausibly small and is not validated). The first run on the Intel host gave 2.048, 2.834, 1.357 and 1.077 for the four `copied` cells: the direction repeats, the size depends on the machine. This is a new loss to fix (task #310: Sefer copies where mimalloc plausibly remaps).
5. **Not measured:** `calloc` and `alloc_zeroed`, and aligned allocation at 64 B and 4096 B (no committed judge exists for them); memory. The peak-resident-set columns of the MT and realloc families are not usable: the child's `maxrss` includes the resident set of the Python driver that spawned it (about 22 MiB in both arms), which dominates these small processes. The small-size family has no per-arm resident set by construction (three arms in one process).
6. **Discarded first run.** Run `47604164912` built `bench_table_paired` with `--features alloc-global` only, which omits the fast bins and is not the production configuration the committed BT1 protocol uses; it showed Sefer 1.4 to 3.1 times slower in small sizes. That family is taken from run `47604837498` (built with `production`); the other families of the first run are cited above only as a replicate on another machine and are not committed (the artifact is kept 30 days).

## 1. What was measured

Measurement branch `p308-nong1-standing-slot-20261206` (workflow slot `g1-leafpool-paired.yml`, manual dispatch; head `717628dbe3ac5df6c8cf21ddb974232928479254`, `main` as of the merge of PR 394; the workflow part is `docs/perf/p308/measurement_branch.patch`, the per-run helper `p308_driver.py` and the reducer `p308_nong1_report.mjs` are committed under `docs/perf/p308/`). Two jobs, each building its judges with its own target directories and recording the head, the toolchain, the CPU, the OS, the THP mode and the sha256 of every binary in a machine file (`data/*/machine-*.txt`).

1. **RP2 owner phase** (`examples/rp2_owner_phase_judge`, total mode, four shapes): clean production build against a mimalloc build, per repetition (9) an ABBA or BAAB order; an extra oracle launch per repetition is recorded and not timed.
2. **MT macro** (`examples/b425_mt_probe`, `larson` and `mstress`, 1 and 4 threads, 100000 steps), **realloc chains** (`examples/r34_23_realloc_direct_gate`, one sample per process, all 12 cells per process) and **small direct, churn and churn_write** (`examples/bench_table_paired`, 16, 64, 256 and 1024 B, three arms in one process in six permutations, nine processes).
3. **Statistic.** Per cell, the ratio of the two arms of each repetition (the ratio of the paired arm means for the four-run quadruples), then the geometric mean over the nine repetitions with a 95% t interval on the logs (8 degrees of freedom). One process per run; `wait4` resource usage per child.
4. **Oracles of the reducer.** Its self-test (a synthetic fixture with negative controls) rejects a checksum mismatch, a missing oracle activation, a wrong arm order, wrong benchmark parameters, a wrong THP mode and missing coverage; the committed tables regenerate byte-identically from the raw records (`--check`).

## 2. Tables

The reducer's tables follow (`docs/perf/p308/p308_report.md`, byte-identical; the CSV `p308_report.csv` is committed next to it).

Derived only from the raw JSONL + machine identity files of workflow
`.github/workflows/g1-leafpool-paired.yml` (both jobs, same HEAD). Time ratio > 1 means Sefer slower.
HEAD `717628dbe3ac5df6c8cf21ddb974232928479254`, rustc `rustc 1.100.1 (20ddd0171 2026-11-25)` / `rustc 1.100.1 (20ddd0171 2026-11-25)`,
CPU A: AMD EPYC 9V74 80-Core Processor x4; CPU B: AMD EPYC 7763 64-Core Processor x4; OS A: Linux 7.0.0-1020-azure x86_64; OS B: Linux 7.0.0-1020-azure x86_64; THP madvise (both, recorded).
9 repetitions, paired per-rep log ratios, geometric mean with 95% two-sided t interval (df 8).

## rp2 total mode (clean production vs mimalloc; oracle launch per rep not timed; metric owner_phase_total_ns)

| cell | time ratio Sefer/mi, gm [95% CI] | peak RSS median, Sefer / mimalloc (KiB) | RSS ratio |
|---|---:|---:|---:|
| total_S4_B64 | 0.903 [0.823; 0.990] | 24684 / 24550 | 1.005
| total_S16_B64 | 0.937 [0.881; 0.997] | 85528 / 83194 | 1.028
| total_S64_B64 | 1.084 [1.063; 1.106] | 334658 / 324084 | 1.033
| total_S16_B1024 | 0.865 [0.777; 0.962] | 67266 / 68964 | 0.975

## mt probe (larson/mstress, T=1/4; ABBA/BAAB quadruple per (cell, rep), ratio of paired arm means; time ratio = mean mi rate / mean sefer rate)

| cell | time ratio Sefer/mi, gm [95% CI] | peak RSS median, Sefer / mimalloc (KiB) | RSS ratio |
|---|---:|---:|---:|
| larson_T1 | 0.937 [0.839; 1.047] | 21976 / 21976 | 1.000
| larson_T4 | 0.878 [0.745; 1.036] | 21976 / 21976 | 1.000
| mstress_T1 | 0.767 [0.740; 0.796] | 21976 / 21976 | 1.000
| mstress_T4 | 0.897 [0.795; 1.012] | 21976 / 21976 | 1.000

## realloc direct gate (production alloc-stats internals, --samples 1; ABBA/BAAB quadruple per rep, all 12 cells per process; ratio of paired arm means)

| cell | time ratio Sefer/mi, gm [95% CI] | peak RSS median, Sefer / mimalloc (KiB) | RSS ratio |
|---|---:|---:|---:|
| geometric_x2_4mib/copied | 4.414 [4.193; 4.647] | 21948 / 21948 | 1.000
| geometric_x2_4mib/untouched | 0.716 [0.638; 0.803] | 21948 / 21948 | 1.000
| geometric_x2_1mib/copied | 0.191 [0.173; 0.211] | 21948 / 21948 | 1.000
| geometric_x2_1mib/untouched | 0.195 [0.146; 0.260] | 21948 / 21948 | 1.000
| geometric_x1p5_1mib/copied | 1.965 [1.812; 2.132] | 21948 / 21948 | 1.000
| geometric_x1p5_1mib/untouched | 0.185 [0.159; 0.215] | 21948 / 21948 | 1.000
| geometric_x1p25_1mib/copied | 3.825 [3.308; 4.423] | 21948 / 21948 | 1.000
| geometric_x1p25_1mib/untouched | 0.331 [0.287; 0.383] | 21948 / 21948 | 1.000
| shrink_grow_osc/copied | 1.532 [1.386; 1.693] | 21948 / 21948 | 1.000
| shrink_grow_osc/untouched | 1.478 [1.306; 1.672] | 21948 / 21948 | 1.000
| neighbour_pressure/copied | 0.036 [0.029; 0.045] | 21948 / 21948 | 1.000
| neighbour_pressure/untouched | 0.001 [0.001; 0.001] | 21948 / 21948 | 1.000

## bench_table_paired (production; all three arms in one process, 6 permutations in-process; 9 processes)

whole-process aggregate RSS only; no per-arm RSS is claimable for this family

| cell | time ratio Sefer/mi, gm [95% CI] | peak RSS median, Sefer / mimalloc (KiB) | RSS ratio |
|---|---:|---:|---:|
| direct/16B | 1.146 [1.130; 1.162] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| direct/64B | 0.885 [0.798; 0.980] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| direct/256B | 0.606 [0.574; 0.640] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| direct/1024B | 0.366 [0.360; 0.372] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn/16B | 0.699 [0.687; 0.710] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn/64B | 0.629 [0.616; 0.642] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn/256B | 0.423 [0.379; 0.471] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn/1024B | 0.269 [0.252; 0.287] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn_write/16B | 0.739 [0.727; 0.752] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn_write/64B | 0.723 [0.710; 0.737] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn_write/256B | 0.462 [0.445; 0.480] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)
| churn_write/1024B | 0.327 [0.312; 0.343] | 25228 (aggregate process; NO per-arm RSS) | n/a (in-process arms)


## 3. What is not claimed

- One run per family on one runner type per job; CPU models differ between the two jobs and between runs (the ratios of one family are internally paired, the families are not comparable across jobs).
- The realloc gate's `alloc-stats` and `internals` counters sit on the realloc path and may inflate Sefer's time; whether they matter is part of task #310.
- The MT cells use the `b425` probe's fixed step counts; throughput ratios of a longer or different mix are not claimed.
- `neighbour_pressure` is reported as measured and not interpreted.

## 4. Reproduction

```text
node docs/perf/p308/p308_nong1_report.mjs --job-a docs/perf/p308/data/rp2 --job-b docs/perf/p308/data/nong1 --md <out.md> --csv <out.csv>
node docs/perf/p308/p308_nong1_report.mjs --job-a docs/perf/p308/data/rp2 --job-b docs/perf/p308/data/nong1 --check docs/perf/p308   # byte-identical regeneration
node docs/perf/p308/p308_nong1_report.mjs --selftest
```

Raw data: `docs/perf/p308/data/` (gzip records of the four families, machine and identity files).
