# P307 — pool-retention arms: the small-segment pool is not behind the faults and the time of `phase` and `wild`

`bench` — measurement only. This report changes no code, no default and no feature. P292 found that in `phase` and `wild` Sefer holds far less resident memory than mimalloc (peak resident set 0.574 and 0.283 of mimalloc's) but takes many times its minor faults (8.8 and 12.4), and that `phase` carries a kernel-time excess (1.497). The design report of lever F (`docs/research/304_fault_retention_lever_design.md`) hypothesised that Sefer returns memory to the kernel and touches it again, so that retaining empty small segments in the pool would trade the resident-set margin for time. This report tests that with the allocator's own configuration knobs: the same judge, four configurations of the small-segment pool, paired.

## 0. Verdict

All figures are one run (`47602936202`) on one hosted runner (AMD EPYC 7763, Linux 7.0.0-1020-azure, THP written through sysfs per mode and read back), nine paired repetitions per cell, scale 1; the tables of §2 carry the 95% intervals. Arms (labels of the judge): `def` the allocator's stock configuration (fixed pool 4 segments, adaptive ceiling 64), `np` no pool (both limits 0), `hi` a higher ceiling (256), `ctl` the stock configuration again (the noise floor) and `mi` mimalloc through the same judge. Ratios are arm / `def`.

1. **A pool of zero, or of 256, does not move `phase` and `wild`.** Under THP `always`, process CPU: `phase` `np` 0.9990 [0.9810; 1.0173], `hi` 0.9926 [0.9755; 1.0099]; `wild` `np` 0.9931 [0.9874; 0.9988] (0.7% below 1, the only interval below 1 of these eight), `hi` 0.9990 [0.9940; 1.0040]. Under `madvise`: `phase` `np` 0.9918 [0.9817; 1.0019], `hi` 0.9998 [0.9828; 1.0172]; `wild` `np` 0.9847 [0.9600; 1.0100], `hi` 0.9796 [0.9543; 1.0056].
2. **Minor faults and the resident set do not move either.** Minor faults arm / `def` in `wild`: 1.0002, 1.0006 (always), 1.0000, 1.0001 (madvise); in `phase`: `hi` 0.9995 and 1.0001, and `np` 1.0556 and 1.0121 (without a pool `phase` takes 5.6% (always) and 1.2% (madvise) more faults). Peak resident set: 1.0000 for every arm in `phase` and `wild` under `always`; under `madvise` 1.0001 to 1.0004 in `wild` and 0.9999 to 1.0000 in `phase`, except `np` in `phase` at 0.9798 [0.9796; 0.9800] (2% less without the pool).
3. **The pool is almost off the path of these scenarios.** The counters build (one run per arm and scenario) shows pool reuses of 15 in `phase` (default and `hi` alike) and 0 in `wild`, `grow1k`, `regrow` and `large`; segments released: 508 (`phase`) and 227 (`wild`) for the default and the same for `hi`; the resolved limits are as requested (4 and 64; 0 and 0; 256 and 256) and `config_conflicts` is 0 in all 15 rows. With a higher ceiling the released segments are the same (508 and 227), so the ceiling is not what limits retention in these scenarios.
4. **The decision rule printed by the reducer: lever F (a retention policy through the pool) is not supported** for `np` and for `hi`: no interval of process CPU or of minor faults lies below 1 in both scenarios and both THP modes, and the arm's resident set is not below mimalloc's.
5. **Context, not part of the test.** mimalloc against `def` (process CPU, minor faults, peak resident set) under `madvise`, the regime of P292: `phase` 0.8600, 0.1134, 1.7420; `wild` 0.7889, 0.0806, 3.5335. Sefer thus takes 8.8 and 12.4 times mimalloc's faults with 0.574 and 0.283 of its resident set: the P292 asymmetry reproduces on this runner, and the pool arms leave it unchanged. Under `always`: `phase` 0.7701, 0.4757, 0.5380; `wild` 0.6501, 0.5705, 0.3738 (the stock Sefer then holds 1.86 and 2.67 times mimalloc's resident set, the effect that P290 and P303 remove).
6. **What this closes and what it leaves.** The fault and kernel-time asymmetry of P292 is not produced by the retention of empty small segments in the pool. What differs between the two allocators there is how much of the memory is backed by huge pages (P292: 416 MiB of `AnonHugePages` for mimalloc and 88 MiB for Sefer in `wild`), which the pool does not control; backing more of the sparse mappings with huge pages is what raises the resident set under THP `always` (P290, P303). The cell where the judge's own time per operation and the process CPU disagree (`grow1k`, `hi`: 0.9495 and 1.0088 under `always`) is not explained.

## 1. What was measured

Measurement branch `p307-pool-arms-slot-20261206` (commit `800f6ae28848e5816f4d4111094c4859ac5e1139`, tree `136ad6e148d5df9d7cbb950827a077b71d8c5d4b`, workflow slot `g1-leafpool-paired.yml`, manual dispatch; the source part is `docs/perf/p307/measurement_branch.patch`: the judge's measurement switch for the stock arm and the read-back of the chosen arm, the workflow and the per-run helper). Builds of `examples/g1_wild_judge` with `--features production` per arm (`def`, `np`, `hi`; sha256 in `data/bin.sha256`, all different) and, for the counters evidence, separate builds with the counters features (`edef`, `enp`, `ehi`).

1. **Native paired runs.** Per THP mode (`always`, then `madvise`), per repetition (9) and scenario (`phase`, `wild`, `grow1k`, `regrow`, `large`; scale 1, seed 1), five arms in a rotating order (`def`, `np`, `hi`, `ctl`, `mi`): 450 runs, one process per run, `wait4` resource usage (user and kernel CPU, minor faults, peak resident set) and the judge's record. The statistic is, per cell, the ratio of each arm to `def` of the same repetition, then the geometric mean with a 95% t interval on the logs (8 degrees of freedom).
2. **Counters evidence.** One run per arm and scenario of the counters builds: the resolved pool limits (`dbg_pool_cap` and the adaptive ceiling), `config_conflicts`, the delta of pool reuses and of released segments. The activation oracle of the `hi` arm is that the reuse delta is positive in at least one evidence scenario (`phase`: 15; `data/high_activated.txt`: yes); an arm whose oracle did not fire is reported as identical to the default and not measured.
3. **Oracles of the reducer.** Exactly one record per arm in every (mode, scenario, repetition); the same checksum and operation count across arms; positive `wait4` values; every table row of this report verbatim from the raw record (`--check`).
4. **Source identity.** The runtime sources of the arms are those of `main` at the branch base; only the judge example and the workflow differ.

## 2. Tables

The reducer's output follows; every row is derived from the committed raw records.

## Native paired ratios (comparison/def; geometric mean, 95% Student-t interval on log ratios)

| THP | scenario | ratio | metric | n | geometric mean | 95% interval |
|---|---|---|---|---:|---:|---|
| always | phase | np/def | process_cpu_s | 9 | 0.9990 | [0.9810; 1.0173] |
| always | phase | np/def | judge_ns_per_op | 9 | 0.9989 | [0.9808; 1.0174] |
| always | phase | np/def | minflt | 9 | 1.0556 | [1.0550; 1.0563] |
| always | phase | np/def | maxrss_kib | 9 | 1.0000 | [1.0000; 1.0000] |
| always | phase | hi/def | process_cpu_s | 9 | 0.9926 | [0.9755; 1.0099] |
| always | phase | hi/def | judge_ns_per_op | 9 | 0.9920 | [0.9750; 1.0092] |
| always | phase | hi/def | minflt | 9 | 0.9995 | [0.9989; 1.0002] |
| always | phase | hi/def | maxrss_kib | 9 | 1.0000 | [1.0000; 1.0000] |
| always | phase | ctl/def | process_cpu_s | 9 | 0.9991 | [0.9777; 1.0210] |
| always | phase | ctl/def | judge_ns_per_op | 9 | 0.9988 | [0.9774; 1.0205] |
| always | phase | ctl/def | minflt | 9 | 1.0004 | [0.9993; 1.0015] |
| always | phase | ctl/def | maxrss_kib | 9 | 1.0000 | [0.9999; 1.0000] |
| always | phase | mi/def | process_cpu_s | 9 | 0.7701 | [0.7626; 0.7776] |
| always | phase | mi/def | judge_ns_per_op | 9 | 0.7722 | [0.7646; 0.7798] |
| always | phase | mi/def | minflt | 9 | 0.4757 | [0.4750; 0.4763] |
| always | phase | mi/def | maxrss_kib | 9 | 0.5380 | [0.5380; 0.5381] |
| always | wild | np/def | process_cpu_s | 9 | 0.9931 | [0.9874; 0.9988] |
| always | wild | np/def | judge_ns_per_op | 9 | 0.9930 | [0.9870; 0.9990] |
| always | wild | np/def | minflt | 9 | 1.0002 | [0.9996; 1.0008] |
| always | wild | np/def | maxrss_kib | 9 | 1.0000 | [1.0000; 1.0000] |
| always | wild | hi/def | process_cpu_s | 9 | 0.9990 | [0.9940; 1.0040] |
| always | wild | hi/def | judge_ns_per_op | 9 | 0.9992 | [0.9940; 1.0044] |
| always | wild | hi/def | minflt | 9 | 1.0006 | [0.9997; 1.0015] |
| always | wild | hi/def | maxrss_kib | 9 | 1.0000 | [0.9999; 1.0000] |
| always | wild | ctl/def | process_cpu_s | 9 | 0.9974 | [0.9914; 1.0035] |
| always | wild | ctl/def | judge_ns_per_op | 9 | 0.9976 | [0.9917; 1.0036] |
| always | wild | ctl/def | minflt | 9 | 0.9999 | [0.9984; 1.0014] |
| always | wild | ctl/def | maxrss_kib | 9 | 1.0000 | [1.0000; 1.0000] |
| always | wild | mi/def | process_cpu_s | 9 | 0.6501 | [0.6412; 0.6591] |
| always | wild | mi/def | judge_ns_per_op | 9 | 0.6454 | [0.6364; 0.6546] |
| always | wild | mi/def | minflt | 9 | 0.5705 | [0.5699; 0.5711] |
| always | wild | mi/def | maxrss_kib | 9 | 0.3738 | [0.3733; 0.3742] |
| always | grow1k | np/def | process_cpu_s | 9 | 1.0006 | [0.9917; 1.0096] |
| always | grow1k | np/def | judge_ns_per_op | 9 | 1.0217 | [1.0125; 1.0310] |
| always | grow1k | np/def | minflt | 9 | 0.9843 | [0.9832; 0.9853] |
| always | grow1k | np/def | maxrss_kib | 9 | 1.0000 | [1.0000; 1.0000] |
| always | grow1k | hi/def | process_cpu_s | 9 | 1.0088 | [0.9898; 1.0281] |
| always | grow1k | hi/def | judge_ns_per_op | 9 | 0.9495 | [0.9306; 0.9689] |
| always | grow1k | hi/def | minflt | 9 | 1.0005 | [0.9994; 1.0016] |
| always | grow1k | hi/def | maxrss_kib | 9 | 1.0000 | [1.0000; 1.0000] |
| always | grow1k | ctl/def | process_cpu_s | 9 | 1.0092 | [0.9911; 1.0275] |
| always | grow1k | ctl/def | judge_ns_per_op | 9 | 1.0096 | [0.9911; 1.0284] |
| always | grow1k | ctl/def | minflt | 9 | 1.0002 | [0.9991; 1.0013] |
| always | grow1k | ctl/def | maxrss_kib | 9 | 1.0000 | [0.9999; 1.0000] |
| always | grow1k | mi/def | process_cpu_s | 9 | 1.0358 | [1.0151; 1.0569] |
| always | grow1k | mi/def | judge_ns_per_op | 9 | 1.0147 | [0.9939; 1.0360] |
| always | grow1k | mi/def | minflt | 9 | 0.7601 | [0.7592; 0.7610] |
| always | grow1k | mi/def | maxrss_kib | 9 | 0.9295 | [0.9294; 0.9295] |
| always | regrow | np/def | process_cpu_s | 9 | 0.9838 | [0.9539; 1.0146] |
| always | regrow | np/def | judge_ns_per_op | 9 | 0.9977 | [0.9672; 1.0293] |
| always | regrow | np/def | minflt | 9 | 1.0002 | [0.9996; 1.0008] |
| always | regrow | np/def | maxrss_kib | 9 | 1.0003 | [0.9996; 1.0010] |
| always | regrow | hi/def | process_cpu_s | 9 | 0.9731 | [0.9356; 1.0120] |
| always | regrow | hi/def | judge_ns_per_op | 9 | 0.9569 | [0.9198; 0.9955] |
| always | regrow | hi/def | minflt | 9 | 1.0002 | [0.9994; 1.0010] |
| always | regrow | hi/def | maxrss_kib | 9 | 1.0000 | [0.9999; 1.0001] |
| always | regrow | ctl/def | process_cpu_s | 9 | 0.9869 | [0.9384; 1.0379] |
| always | regrow | ctl/def | judge_ns_per_op | 9 | 0.9869 | [0.9380; 1.0384] |
| always | regrow | ctl/def | minflt | 9 | 1.0001 | [0.9994; 1.0007] |
| always | regrow | ctl/def | maxrss_kib | 9 | 1.0000 | [0.9999; 1.0000] |
| always | regrow | mi/def | process_cpu_s | 9 | 0.9412 | [0.9011; 0.9830] |
| always | regrow | mi/def | judge_ns_per_op | 9 | 0.9437 | [0.9029; 0.9863] |
| always | regrow | mi/def | minflt | 9 | 1.4467 | [1.4066; 1.4878] |
| always | regrow | mi/def | maxrss_kib | 9 | 0.8889 | [0.8886; 0.8893] |
| always | large | np/def | process_cpu_s | 9 | 1.0166 | [0.9991; 1.0344] |
| always | large | np/def | judge_ns_per_op | 9 | 1.0181 | [1.0002; 1.0363] |
| always | large | np/def | minflt | 9 | 0.9916 | [0.9898; 0.9934] |
| always | large | np/def | maxrss_kib | 9 | 1.0000 | [1.0000; 1.0001] |
| always | large | hi/def | process_cpu_s | 9 | 1.0069 | [0.9966; 1.0173] |
| always | large | hi/def | judge_ns_per_op | 9 | 1.0072 | [0.9971; 1.0175] |
| always | large | hi/def | minflt | 9 | 0.9988 | [0.9963; 1.0013] |
| always | large | hi/def | maxrss_kib | 9 | 1.0000 | [1.0000; 1.0001] |
| always | large | ctl/def | process_cpu_s | 9 | 0.9997 | [0.9883; 1.0111] |
| always | large | ctl/def | judge_ns_per_op | 9 | 0.9994 | [0.9880; 1.0110] |
| always | large | ctl/def | minflt | 9 | 0.9977 | [0.9956; 0.9999] |
| always | large | ctl/def | maxrss_kib | 9 | 1.0000 | [1.0000; 1.0001] |
| always | large | mi/def | process_cpu_s | 9 | 0.8703 | [0.8627; 0.8779] |
| always | large | mi/def | judge_ns_per_op | 9 | 0.8208 | [0.8145; 0.8272] |
| always | large | mi/def | minflt | 9 | 0.8399 | [0.8383; 0.8415] |
| always | large | mi/def | maxrss_kib | 9 | 0.9739 | [0.9738; 0.9739] |
| madvise | phase | np/def | process_cpu_s | 9 | 0.9918 | [0.9817; 1.0019] |
| madvise | phase | np/def | judge_ns_per_op | 9 | 0.9924 | [0.9825; 1.0023] |
| madvise | phase | np/def | minflt | 9 | 1.0121 | [1.0118; 1.0124] |
| madvise | phase | np/def | maxrss_kib | 9 | 0.9798 | [0.9796; 0.9800] |
| madvise | phase | hi/def | process_cpu_s | 9 | 0.9998 | [0.9828; 1.0172] |
| madvise | phase | hi/def | judge_ns_per_op | 9 | 1.0000 | [0.9828; 1.0174] |
| madvise | phase | hi/def | minflt | 9 | 1.0001 | [0.9999; 1.0002] |
| madvise | phase | hi/def | maxrss_kib | 9 | 0.9999 | [0.9998; 1.0001] |
| madvise | phase | ctl/def | process_cpu_s | 9 | 1.0105 | [0.9976; 1.0235] |
| madvise | phase | ctl/def | judge_ns_per_op | 9 | 1.0108 | [0.9978; 1.0239] |
| madvise | phase | ctl/def | minflt | 9 | 1.0001 | [0.9999; 1.0003] |
| madvise | phase | ctl/def | maxrss_kib | 9 | 1.0000 | [0.9998; 1.0001] |
| madvise | phase | mi/def | process_cpu_s | 9 | 0.8600 | [0.8499; 0.8702] |
| madvise | phase | mi/def | judge_ns_per_op | 9 | 0.8676 | [0.8575; 0.8779] |
| madvise | phase | mi/def | minflt | 9 | 0.1134 | [0.1133; 0.1135] |
| madvise | phase | mi/def | maxrss_kib | 9 | 1.7420 | [1.7418; 1.7422] |
| madvise | wild | np/def | process_cpu_s | 9 | 0.9847 | [0.9600; 1.0100] |
| madvise | wild | np/def | judge_ns_per_op | 9 | 0.9844 | [0.9590; 1.0104] |
| madvise | wild | np/def | minflt | 9 | 1.0000 | [0.9997; 1.0003] |
| madvise | wild | np/def | maxrss_kib | 9 | 1.0001 | [0.9997; 1.0006] |
| madvise | wild | hi/def | process_cpu_s | 9 | 0.9796 | [0.9543; 1.0056] |
| madvise | wild | hi/def | judge_ns_per_op | 9 | 0.9791 | [0.9533; 1.0057] |
| madvise | wild | hi/def | minflt | 9 | 1.0001 | [0.9999; 1.0002] |
| madvise | wild | hi/def | maxrss_kib | 9 | 1.0001 | [0.9996; 1.0006] |
| madvise | wild | ctl/def | process_cpu_s | 9 | 0.9929 | [0.9649; 1.0218] |
| madvise | wild | ctl/def | judge_ns_per_op | 9 | 0.9924 | [0.9637; 1.0221] |
| madvise | wild | ctl/def | minflt | 9 | 1.0000 | [0.9998; 1.0001] |
| madvise | wild | ctl/def | maxrss_kib | 9 | 1.0004 | [1.0000; 1.0008] |
| madvise | wild | mi/def | process_cpu_s | 9 | 0.7889 | [0.7639; 0.8148] |
| madvise | wild | mi/def | judge_ns_per_op | 9 | 0.7918 | [0.7659; 0.8186] |
| madvise | wild | mi/def | minflt | 9 | 0.0806 | [0.0805; 0.0807] |
| madvise | wild | mi/def | maxrss_kib | 9 | 3.5335 | [3.5325; 3.5346] |
| madvise | grow1k | np/def | process_cpu_s | 9 | 0.9854 | [0.9696; 1.0015] |
| madvise | grow1k | np/def | judge_ns_per_op | 9 | 1.0048 | [0.9868; 1.0230] |
| madvise | grow1k | np/def | minflt | 9 | 0.9251 | [0.9249; 0.9252] |
| madvise | grow1k | np/def | maxrss_kib | 9 | 1.0000 | [1.0000; 1.0000] |
| madvise | grow1k | hi/def | process_cpu_s | 9 | 1.0057 | [0.9906; 1.0212] |
| madvise | grow1k | hi/def | judge_ns_per_op | 9 | 0.9524 | [0.9364; 0.9687] |
| madvise | grow1k | hi/def | minflt | 9 | 1.0003 | [1.0000; 1.0006] |
| madvise | grow1k | hi/def | maxrss_kib | 9 | 1.0000 | [0.9999; 1.0000] |
| madvise | grow1k | ctl/def | process_cpu_s | 9 | 1.0039 | [0.9904; 1.0175] |
| madvise | grow1k | ctl/def | judge_ns_per_op | 9 | 1.0024 | [0.9877; 1.0173] |
| madvise | grow1k | ctl/def | minflt | 9 | 1.0001 | [0.9998; 1.0005] |
| madvise | grow1k | ctl/def | maxrss_kib | 9 | 1.0000 | [1.0000; 1.0000] |
| madvise | grow1k | mi/def | process_cpu_s | 9 | 1.0297 | [1.0051; 1.0550] |
| madvise | grow1k | mi/def | judge_ns_per_op | 9 | 1.0117 | [0.9857; 1.0385] |
| madvise | grow1k | mi/def | minflt | 9 | 0.6045 | [0.6042; 0.6049] |
| madvise | grow1k | mi/def | maxrss_kib | 9 | 0.9309 | [0.9308; 0.9310] |
| madvise | regrow | np/def | process_cpu_s | 9 | 0.9970 | [0.9683; 1.0266] |
| madvise | regrow | np/def | judge_ns_per_op | 9 | 1.0114 | [0.9815; 1.0421] |
| madvise | regrow | np/def | minflt | 9 | 0.9698 | [0.9696; 0.9699] |
| madvise | regrow | np/def | maxrss_kib | 9 | 1.0000 | [0.9999; 1.0001] |
| madvise | regrow | hi/def | process_cpu_s | 9 | 1.0182 | [1.0071; 1.0294] |
| madvise | regrow | hi/def | judge_ns_per_op | 9 | 1.0031 | [0.9908; 1.0154] |
| madvise | regrow | hi/def | minflt | 9 | 1.0001 | [0.9999; 1.0002] |
| madvise | regrow | hi/def | maxrss_kib | 9 | 1.0000 | [1.0000; 1.0000] |
| madvise | regrow | ctl/def | process_cpu_s | 9 | 0.9964 | [0.9604; 1.0337] |
| madvise | regrow | ctl/def | judge_ns_per_op | 9 | 0.9960 | [0.9595; 1.0339] |
| madvise | regrow | ctl/def | minflt | 9 | 1.0000 | [0.9999; 1.0001] |
| madvise | regrow | ctl/def | maxrss_kib | 9 | 1.0000 | [0.9999; 1.0000] |
| madvise | regrow | mi/def | process_cpu_s | 9 | 0.9242 | [0.8933; 0.9562] |
| madvise | regrow | mi/def | judge_ns_per_op | 9 | 0.9298 | [0.8979; 0.9628] |
| madvise | regrow | mi/def | minflt | 9 | 0.7151 | [0.7149; 0.7153] |
| madvise | regrow | mi/def | maxrss_kib | 9 | 0.8907 | [0.8906; 0.8908] |
| madvise | large | np/def | process_cpu_s | 9 | 1.0066 | [0.9959; 1.0173] |
| madvise | large | np/def | judge_ns_per_op | 9 | 1.0074 | [0.9965; 1.0184] |
| madvise | large | np/def | minflt | 9 | 0.9970 | [0.9966; 0.9974] |
| madvise | large | np/def | maxrss_kib | 9 | 0.9999 | [0.9999; 1.0000] |
| madvise | large | hi/def | process_cpu_s | 9 | 1.0173 | [0.9949; 1.0401] |
| madvise | large | hi/def | judge_ns_per_op | 9 | 1.0177 | [0.9938; 1.0422] |
| madvise | large | hi/def | minflt | 9 | 1.0001 | [0.9997; 1.0005] |
| madvise | large | hi/def | maxrss_kib | 9 | 1.0000 | [0.9999; 1.0001] |
| madvise | large | ctl/def | process_cpu_s | 9 | 1.0088 | [0.9958; 1.0220] |
| madvise | large | ctl/def | judge_ns_per_op | 9 | 1.0076 | [0.9945; 1.0210] |
| madvise | large | ctl/def | minflt | 9 | 1.0001 | [0.9998; 1.0004] |
| madvise | large | ctl/def | maxrss_kib | 9 | 1.0000 | [0.9999; 1.0000] |
| madvise | large | mi/def | process_cpu_s | 9 | 1.4653 | [1.4347; 1.4966] |
| madvise | large | mi/def | judge_ns_per_op | 9 | 1.4477 | [1.4127; 1.4835] |
| madvise | large | mi/def | minflt | 9 | 0.1770 | [0.1768; 0.1773] |
| madvise | large | mi/def | maxrss_kib | 9 | 2.3268 | [2.3267; 2.3270] |

## Counters evidence (counters build, single shot per arm and scenario)

| scenario | arm | pool_res | adaptive_ceiling_resolved | reuse_delta | seg_released_delta | config_conflicts |
|---|---|---:|---:|---:|---:|---:|
| phase | def | 4 | 64 | 15 | 508 | 0 |
| phase | np | 0 | 0 | 0 | 537 | 0 |
| phase | hi | 256 | 256 | 15 | 508 | 0 |
| wild | def | 4 | 64 | 0 | 227 | 0 |
| wild | np | 0 | 0 | 0 | 227 | 0 |
| wild | hi | 256 | 256 | 0 | 227 | 0 |
| grow1k | def | 4 | 64 | 0 | 208 | 0 |
| grow1k | np | 0 | 0 | 0 | 272 | 0 |
| grow1k | hi | 256 | 256 | 0 | 16 | 0 |
| regrow | def | 4 | 64 | 0 | 80 | 0 |
| regrow | np | 0 | 0 | 0 | 144 | 0 |
| regrow | hi | 256 | 256 | 0 | 0 | 0 |
| large | def | 4 | 64 | 0 | 165 | 0 |
| large | np | 0 | 0 | 0 | 167 | 0 |
| large | hi | 256 | 256 | 0 | 165 | 0 |

## Decision rule

F is supported iff, for EVERY THP mode (always, madvise) in BOTH `phase` and `wild`, process CPU and/or minor faults (arm/def) have a 95% interval entirely below 1, with the arm peak RSS no higher than mimalloc's. The verdict below is reported explicitly per THP mode.

- F criterion for np/def: NOT SUPPORTED — [thp=always] phase: cpu [0.9810; 1.0173], minflt [1.0550; 1.0563], maxrss arm 1.0000 vs mi 0.5380 (arm <= mi: false) => not supported; wild: cpu [0.9874; 0.9988], minflt [0.9996; 1.0008], maxrss arm 1.0000 vs mi 0.3738 (arm <= mi: false) => not supported | [thp=madvise] phase: cpu [0.9817; 1.0019], minflt [1.0118; 1.0124], maxrss arm 0.9798 vs mi 1.7420 (arm <= mi: true) => not supported; wild: cpu [0.9600; 1.0100], minflt [0.9997; 1.0003], maxrss arm 1.0001 vs mi 3.5335 (arm <= mi: true) => not supported

- F criterion for hi/def: NOT SUPPORTED — [thp=always] phase: cpu [0.9755; 1.0099], minflt [0.9989; 1.0002], maxrss arm 1.0000 vs mi 0.5380 (arm <= mi: false) => not supported; wild: cpu [0.9940; 1.0040], minflt [0.9997; 1.0015], maxrss arm 1.0000 vs mi 0.3738 (arm <= mi: false) => not supported | [thp=madvise] phase: cpu [0.9828; 1.0172], minflt [0.9999; 1.0002], maxrss arm 0.9999 vs mi 1.7420 (arm <= mi: true) => not supported; wild: cpu [0.9543; 1.0056], minflt [0.9999; 1.0002], maxrss arm 1.0001 vs mi 3.5335 (arm <= mi: true) => not supported


## 3. What is not claimed

- One run, one runner type (AMD EPYC 7763 here; P292, P300 and P303 ran on 9V45 and 9V74 hosts, so the absolute ratios against mimalloc differ between those reports) and fresh short processes.
- Only the small-segment pool was varied. The Large cache, the depot, the sidecar slab and `huge_page_after_segments` were not; the design report names them as other sources of faults and they remain untested.
- The counters evidence is a single run per arm and scenario, not a paired statistic.
- That a retention policy cannot help is shown for this pool and this configuration axis, not for every conceivable retention scheme.

## 4. Reproduction

```text
node docs/perf/p307/decomp_report.mjs --native docs/perf/p307/data/raw.jsonl.gz --evidence docs/perf/p307/data/evidence.jsonl --csv <out.csv>   # prints the tables, writes the CSV
node docs/perf/p307/decomp_report.mjs --native docs/perf/p307/data/raw.jsonl.gz --evidence docs/perf/p307/data/evidence.jsonl --check docs/perf/P307_POOL_ARMS.md   # every table row, verbatim
```

Summary CSV: `docs/perf/P307_POOL_ARMS_summary.csv`. Raw data: `docs/perf/p307/data/` (`raw.jsonl.gz`, `evidence.jsonl`, `bin.sha256`, `machine.txt`, `high_activated.txt`). The reducer's self-test stays with the measurement branch.
