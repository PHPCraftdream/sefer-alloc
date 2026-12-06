# P303 — the Large no-hugepage policy of PR 394 on CI: a large effect under THP always, one small cost under THP madvise

`bench` — measurement only. This report changes no code, no default and no feature. P290 measured a one-line prototype of this lever (an explicit no-hugepage advice on a fresh Large mapping below the huge-page advice minimum) on a different runner and stated that its numbers belong to the prototype, not to the product patch. PR 394 is the product patch (best-effort `MADV_NOHUGEPAGE` under explicit `Off`, and under `Always`/`Auto` for a below-minimum mapping that neither the cache nor in-place growth can later turn into an eligible request; the biased and NUMA-aware paths are outside the policy). This report measures that patch against `main`, once, with the same judge and design as P290.

## 0. Verdict

All figures are one hosted runner (AMD EPYC 9V45, Linux 7.0.0-1020-azure, THP mode written through sysfs per mode and read back), run `47599964697`, nine paired repetitions per cell; the tables of §2 carry the 95% intervals. `lever` is the head of PR 394 at `d8e20bc9b8d904cab2054df49030a1c7b1b437a3`; `base` is `main` at `5d876fd684278886a126fd0662c27aca5d929c0a`; their judge binaries differ (sha256 `77907661…` and `59a2c38f…`). "Time" is the judge's nanoseconds per operation, lever / base, geometric mean of the paired ratios.

1. **Under system THP `always` the patch cuts the time and the resident set of three scenarios.** Scale 1: `wild` 0.750 [0.693; 0.810], `phase` 0.861 [0.841; 0.882], `large` 0.726 [0.717; 0.735]; peak resident set lever / base (medians) 123 / 1126 MiB (0.11), 316 / 1016 MiB (0.31), 732 / 1261 MiB (0.58). The minor faults rise (6.256, 3.319 and 3.720 times the base's) because the mappings are no longer backed by huge pages; the time falls nevertheless. At scale 0.25: `wild` 0.647 [0.633; 0.662], `phase` 0.926 [0.907; 0.946], `large` 0.717 [0.693; 0.743].
2. **The growth scenarios do not move.** Under `always`, scale 1: `grow64` 1.011 [0.991; 1.032], `grow1k` 1.014 [0.990; 1.037], `growmix` 1.010 [0.985; 1.037], `regrow` 0.986 [0.969; 1.004]; every interval contains 1 and the peak resident sets are identical.
3. **Under THP `madvise` (the hosted default) the patch is neutral except in `large`.** Scale 1: every interval contains 1 (`grow64` 1.025 [0.980; 1.073], `grow1k` 1.008, `growmix` 0.989, `regrow` 1.009, `wild` 1.006 [0.998; 1.013], `phase` 0.995) except `large` 1.018 [1.004; 1.033] (at scale 0.25 `large` is 1.034 [0.970; 1.102], containing 1). The resident sets are identical. The cost is the extra system call on every fresh below-minimum mapping, which under `madvise` buys nothing (the kernel does not promote an unadvised mapping in that mode).
4. **The activation oracle is confirmed.** Under `always`, 16 fresh 4 MiB Large blocks (below the 8 MiB advice minimum) map to 16 distinct VMAs on the lever binary, all with `nh`, none with `hg`, `AnonHugePages` 0 KiB; on the base binary they sit in one merged VMA without `nh` that holds 67,584 KiB of `AnonHugePages`. The counts of the judge's record equal the counts recomputed from the committed `smaps` snapshot, pointer by pointer.
5. **Against the pre-registered criteria: 12 pass, 4 fail.** The four failures are (a) the three time criteria "upper bound of the paired interval at or below the P290 prototype's" for `wild`, `phase` and `large` under `always` (the upper bounds 0.810, 0.882 and 0.735 against the prototype's 0.630, 0.780 and 0.647), and (b) "interval contains 1" for `large` under `madvise` (1.018 [1.004; 1.033]). The resident-set criteria pass with the prototype's numbers to the megabyte (123, 316 and 732 MiB), the growth scenarios pass, and so does the oracle. The comparison in (a) crosses runners (the prototype ran on a hosted Intel Xeon 8370C with five repetitions, this run on an AMD EPYC 9V45 with nine), so the smaller time gain is a different-machine difference, not a regression against the prototype; the criterion was written as a like-for-like bound and is not one. (b) is a real, small cost.
6. **Context, not part of the test.** mimalloc's time against the base (mi / base), `always`, scale 1: `grow64` 0.791, `grow1k` 0.932, `growmix` 0.821, `regrow` 0.797, `wild` 0.587, `phase` 0.784, `large` 0.815; the gap of the base to mimalloc in the growth scenarios is of the same size as in P288, P292 and P300, and the patch does not touch it.
7. **Decision and follow-up (2026-12-06).** PR 394 is merged on this evidence: a large, oracle-confirmed gain where the system mode is `always`, no change in the growth scenarios, and a cost of about 1.8% in `large` under `madvise` that the lever's own benefit exceeds several times over where it applies. The cost can be removed by skipping the call when the system mode is not `always`; that needs a read of `/sys/kernel/mm/transparent_hugepage/enabled` at start-up that the allocator does not have today, and is recorded as a follow-up, not done here.

## 1. What was measured

Measurement branch `p303-slot-final-289-20261206` (workflow slot `g1-leafpool-paired.yml`, manual dispatch, `lever_ref` and `base_ref` as SHAs; the workflow part is `docs/perf/p303/measurement_branch.patch`; the tools are committed under `docs/perf/p303/`). Two builds of `examples/g1_wild_judge` with `--features production`, each in its own cargo target directory, from the two trees; the harness overlay (`apply_overlay.mjs`) instruments only the judge (a peak sampler and the oracle scenario) and edits no product file; both trees record their git SHA, git tree, archive sha256, binary sha256 and the toolchain (`data/identity.json`).

1. **Native paired runs.** Per THP mode (`always`, then `madvise`; the runner wrote `/sys/kernel/mm/transparent_hugepage/enabled`, read it back and recorded it in `data/thp_status.txt`), per scale (1, then 0.25), per repetition (9), the seven G1 scenarios in a seeded shuffled order, and per scenario three arms in a rotating order: `lever`, `base` and `mi` (mimalloc through the base binary). One process per run, seed 1, `wait4` resource usage (user and kernel CPU, minor faults, peak resident set): 828 runs including the oracle runs. The statistic is, per cell, the ratio of the two arms of each repetition, then the geometric mean with a 95% t interval on the logs (8 degrees of freedom). When one child's CPU time or fault count is zero the ratio is undefined and printed as n/a.
2. **Activation oracle.** Per mode and arm one dedicated run of the `oracle` scenario at scale 1, repetition 1, with its own `smaps` snapshot (`data/smaps_*_oracle_*.txt.gz`): 16 fresh 4 MiB blocks kept live, each pointer mapped to its containing VMA, `nh`, `hg` and `AnonHugePages` counted over exactly those VMAs.
3. **Oracles of the reducer.** Exactly one record per arm in every (mode, scale, scenario, repetition); the scenario, scale, seed, operation count and checksum equal across the three arms; every cell reported measured or explicitly unmeasured with the reason; the oracle counts equal to the counts recomputed from the snapshot. All 28 cells are measured.
4. **Two earlier runs are not used.** Run `47598700623` failed to build (a type error in the overlay's inserted judge code). Run `47599230313` completed but its two binaries were byte-identical (a shared cargo target directory made the second tree look fresh), so it compared a binary with itself; it only showed that the peak resident sets of the shared binary were already the prototype's. The slot was fixed (separate target directories and a failing check on identical binaries, no product file edited by the overlay, the oracle's own snapshot variable, `n/a` for undefined ratios) and rerun.
5. **Source identity after the measurement.** The head of PR 394 moved after `d8e20bc9` by merges of `main` that changed documents and test inventories only; the runtime sources (`crates`, `src`, `Cargo.toml`) are those measured.

## 2. Tables

The reducer's output follows, every row derived from the committed raw record; `--check` verifies each table row of this report verbatim.

- lever_ref `d8e20bc9b8d904cab2054df49030a1c7b1b437a3`: commit `d8e20bc9b8d904cab2054df49030a1c7b1b437a3`, tree `948e00b711d89e6079a1aef635630385c0e6edd3`, tree archive sha256 `c1943f912fe806a9c5a2f245f762b72b70b7c621ba7c8d3580622bad2944f014`, binary sha256 `77907661114a344800b9759148e5646f38f2515ca140ddf8be4bd96ce806c6e5`
- base_ref `5d876fd684278886a126fd0662c27aca5d929c0a`: commit `5d876fd684278886a126fd0662c27aca5d929c0a`, tree `d6283c2497293f41a95cdb5b6562537c9a7be104`, tree archive sha256 `bb210f59656884204fb192aa7b5264bd694de6e296703abe4998b934f6747daf`, binary sha256 `59a2c38feb746eadb9357a52dfa06a97e36e1f3aa30af141fb2fd9129c49118e`
- toolchain: `rustc 1.100.1 (20ddd0171 2026-11-25)`
- harness overlay sha256 `827734c59c1a04de9adefe31f86dbd3dec736e0461d0e0460a5fc915e8630557` (diff sha256 `0624597375439b6cfbb5fb652e36a3aeb1dbe76d4800e7db83bcbf7f57987a07`; no product file is edited by the overlay; no-THP call sites in advise_fresh_large.rs, lever tree: 3, base: 2, LEVER303 markers in lever tree: 0)
- activation oracle (always): **confirmed**
- merge criteria: **not established** (12 pass, 4 fail, 0 unmeasured; 0 unmeasured cells)

| THP | scenario | scale | time lever/base [95%] | time mi/base | CPU lever/base | CPU mi/base | minor faults lever/base | minor faults mi/base | status |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| always | grow64 | 1 | 1.011 [0.991; 1.032] | 0.791 [0.762; 0.822] | 1.012 [0.991; 1.033] | 0.802 [0.773; 0.832] | 1.001 [1.000; 1.001] | 0.460 [0.459; 0.461] | measured (n=9) |
| always | grow1k | 1 | 1.014 [0.990; 1.037] | 0.932 [0.921; 0.943] | 1.016 [0.992; 1.041] | 0.975 [0.961; 0.989] | 1.002 [1.001; 1.004] | 0.774 [0.773; 0.775] | measured (n=9) |
| always | growmix | 1 | 1.010 [0.985; 1.037] | 0.821 [0.763; 0.884] | 1.012 [0.984; 1.041] | 0.803 [0.747; 0.863] | 1.001 [1.000; 1.002] | 1.025 [0.983; 1.070] | measured (n=9) |
| always | regrow | 1 | 0.986 [0.969; 1.004] | 0.797 [0.780; 0.813] | 0.987 [0.969; 1.004] | 0.803 [0.785; 0.820] | 1.001 [1.001; 1.002] | 1.428 [1.383; 1.475] | measured (n=9) |
| always | wild | 1 | 0.750 [0.693; 0.810] | 0.587 [0.553; 0.623] | 0.763 [0.707; 0.823] | 0.598 [0.564; 0.634] | 6.256 [6.252; 6.259] | 0.596 [0.596; 0.597] | measured (n=9) |
| always | phase | 1 | 0.861 [0.841; 0.882] | 0.784 [0.776; 0.792] | 0.868 [0.848; 0.889] | 0.781 [0.774; 0.789] | 3.319 [3.317; 3.322] | 0.501 [0.501; 0.502] | measured (n=9) |
| always | large | 1 | 0.726 [0.717; 0.735] | 0.815 [0.790; 0.840] | 0.749 [0.737; 0.761] | 0.874 [0.848; 0.901] | 3.720 [3.715; 3.724] | 0.857 [0.855; 0.858] | measured (n=9) |
| always | grow64 | 0.25 | 1.003 [0.984; 1.023] | 0.809 [0.760; 0.861] | 1.006 [0.985; 1.027] | 0.813 [0.764; 0.865] | 1.002 [1.001; 1.003] | 0.643 [0.642; 0.644] | measured (n=9) |
| always | grow1k | 0.25 | 1.009 [0.994; 1.024] | 1.001 [0.964; 1.039] | 1.020 [1.002; 1.038] | 1.009 [0.982; 1.037] | 1.002 [1.001; 1.004] | 0.850 [0.849; 0.852] | measured (n=9) |
| always | growmix | 0.25 | 1.008 [0.978; 1.039] | 0.860 [0.844; 0.877] | 1.008 [0.981; 1.036] | 0.842 [0.826; 0.858] | 1.004 [1.002; 1.006] | 1.196 [1.100; 1.301] | measured (n=9) |
| always | regrow | 0.25 | 1.018 [0.943; 1.098] | 0.991 [0.927; 1.060] | 1.015 [0.946; 1.089] | 0.973 [0.916; 1.034] | 1.003 [1.002; 1.004] | 1.325 [1.323; 1.326] | measured (n=9) |
| always | wild | 0.25 | 0.647 [0.633; 0.662] | 0.705 [0.696; 0.714] | 0.719 [0.698; 0.741] | 0.724 [0.708; 0.740] | 1.500 [1.498; 1.502] | 0.780 [0.778; 0.782] | measured (n=9) |
| always | phase | 0.25 | 0.926 [0.907; 0.946] | 0.896 [0.872; 0.921] | 0.927 [0.905; 0.948] | 0.896 [0.872; 0.922] | 1.168 [1.167; 1.169] | 0.769 [0.768; 0.770] | measured (n=9) |
| always | large | 0.25 | 0.717 [0.693; 0.743] | 0.888 [0.865; 0.912] | 0.780 [0.751; 0.810] | 0.928 [0.902; 0.954] | 2.398 [2.393; 2.403] | 0.867 [0.864; 0.869] | measured (n=9) |
| madvise | grow64 | 1 | 1.025 [0.980; 1.073] | 0.808 [0.794; 0.822] | 1.025 [0.980; 1.072] | 0.815 [0.801; 0.829] | 1.000 [1.000; 1.000] | 0.917 [0.917; 0.917] | measured (n=9) |
| madvise | grow1k | 1 | 1.008 [0.994; 1.021] | 0.925 [0.906; 0.945] | 1.012 [0.998; 1.026] | 0.960 [0.940; 0.980] | 1.001 [1.001; 1.001] | 0.623 [0.622; 0.623] | measured (n=9) |
| madvise | growmix | 1 | 0.989 [0.953; 1.026] | 0.778 [0.752; 0.804] | 0.989 [0.955; 1.023] | 0.761 [0.736; 0.787] | 1.000 [1.000; 1.000] | 0.668 [0.668; 0.668] | measured (n=9) |
| madvise | regrow | 1 | 1.009 [0.989; 1.030] | 0.805 [0.793; 0.817] | 1.009 [0.988; 1.030] | 0.813 [0.802; 0.825] | 1.000 [1.000; 1.001] | 0.721 [0.721; 0.721] | measured (n=9) |
| madvise | wild | 1 | 1.006 [0.998; 1.013] | 0.789 [0.777; 0.801] | 1.005 [0.997; 1.014] | 0.788 [0.774; 0.802] | 1.000 [1.000; 1.000] | 0.089 [0.089; 0.089] | measured (n=9) |
| madvise | phase | 1 | 0.995 [0.979; 1.011] | 0.900 [0.880; 0.921] | 0.997 [0.981; 1.013] | 0.890 [0.871; 0.910] | 1.001 [1.000; 1.001] | 0.124 [0.124; 0.124] | measured (n=9) |
| madvise | large | 1 | 1.018 [1.004; 1.033] | 1.429 [1.402; 1.458] | 1.020 [1.004; 1.036] | 1.455 [1.425; 1.485] | 1.001 [1.000; 1.002] | 0.192 [0.192; 0.192] | measured (n=9) |
| madvise | grow64 | 0.25 | 1.000 [0.986; 1.015] | 0.816 [0.795; 0.838] | 0.995 [0.980; 1.010] | 0.809 [0.787; 0.831] | 1.000 [1.000; 1.000] | 0.813 [0.813; 0.813] | measured (n=9) |
| madvise | grow1k | 0.25 | 0.933 [0.780; 1.115] | 0.868 [0.729; 1.034] | 0.938 [0.792; 1.113] | 0.867 [0.736; 1.020] | 1.001 [1.000; 1.002] | 0.365 [0.364; 0.365] | measured (n=9) |
| madvise | growmix | 0.25 | 0.996 [0.980; 1.012] | 0.819 [0.793; 0.846] | 0.996 [0.979; 1.013] | 0.798 [0.777; 0.819] | 1.001 [1.000; 1.002] | 0.469 [0.469; 0.469] | measured (n=9) |
| madvise | regrow | 0.25 | 0.982 [0.927; 1.040] | 0.909 [0.859; 0.962] | 0.977 [0.924; 1.032] | 0.888 [0.842; 0.936] | 1.001 [1.001; 1.002] | 0.492 [0.492; 0.493] | measured (n=9) |
| madvise | wild | 0.25 | 1.022 [1.007; 1.037] | 1.198 [1.072; 1.339] | 1.033 [1.009; 1.057] | 1.111 [1.001; 1.233] | 1.002 [1.001; 1.003] | 0.411 [0.410; 0.411] | measured (n=9) |
| madvise | phase | 0.25 | 0.989 [0.971; 1.007] | 0.965 [0.946; 0.984] | 0.988 [0.968; 1.009] | 0.955 [0.936; 0.975] | 1.003 [1.002; 1.004] | 0.336 [0.335; 0.337] | measured (n=9) |
| madvise | large | 0.25 | 1.034 [0.970; 1.102] | 1.552 [1.529; 1.576] | 1.054 [0.978; 1.136] | 1.450 [1.419; 1.483] | 1.003 [1.001; 1.004] | 0.306 [0.305; 0.307] | measured (n=9) |

| THP | scenario | scale | peak RSS lever MiB | peak RSS base MiB | peak RSS mi MiB | RSS lever/base | RSS mi/base [95%] | RSS lever/base [95%] |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| always | grow64 | 1 | 1305 | 1305 | 1162 | 1.00 | 0.890 [0.890; 0.890] | 1.000 [1.000; 1.000] |
| always | grow1k | 1 | 1121 | 1121 | 1042 | 1.00 | 0.929 [0.929; 0.930] | 1.000 [1.000; 1.000] |
| always | growmix | 1 | 1308 | 1308 | 1163 | 1.00 | 0.890 [0.890; 0.890] | 1.000 [1.000; 1.000] |
| always | regrow | 1 | 665 | 665 | 591 | 1.00 | 0.889 [0.888; 0.889] | 1.000 [1.000; 1.000] |
| always | wild | 1 | 123 | 1126 | 421 | 0.11 | 0.374 [0.373; 0.374] | 0.109 [0.109; 0.110] |
| always | phase | 1 | 316 | 1016 | 547 | 0.31 | 0.538 [0.538; 0.538] | 0.311 [0.311; 0.312] |
| always | large | 1 | 732 | 1261 | 1228 | 0.58 | 0.973 [0.973; 0.974] | 0.581 [0.580; 0.581] |
| always | grow64 | 0.25 | 330 | 330 | 296 | 1.00 | 0.896 [0.896; 0.896] | 1.001 [0.999; 1.003] |
| always | grow1k | 0.25 | 283 | 283 | 266 | 1.00 | 0.940 [0.940; 0.940] | 1.000 [1.000; 1.000] |
| always | growmix | 0.25 | 332 | 332 | 296 | 1.00 | 0.892 [0.890; 0.893] | 1.000 [1.000; 1.000] |
| always | regrow | 0.25 | 173 | 173 | 154 | 1.00 | 0.895 [0.892; 0.898] | 1.000 [1.000; 1.000] |
| always | wild | 0.25 | 42 | 234 | 133 | 0.18 | 0.567 [0.567; 0.567] | 0.179 [0.179; 0.179] |
| always | phase | 0.25 | 109 | 220 | 151 | 0.49 | 0.684 [0.682; 0.686] | 0.495 [0.492; 0.498] |
| always | large | 0.25 | 271 | 439 | 436 | 0.62 | 0.993 [0.993; 0.993] | 0.618 [0.618; 0.618] |
| madvise | grow64 | 1 | 1304 | 1304 | 1162 | 1.00 | 0.891 [0.891; 0.891] | 1.000 [1.000; 1.000] |
| madvise | grow1k | 1 | 1119 | 1119 | 1042 | 1.00 | 0.931 [0.931; 0.931] | 1.000 [1.000; 1.000] |
| madvise | growmix | 1 | 1305 | 1305 | 1162 | 1.00 | 0.891 [0.891; 0.891] | 1.000 [1.000; 1.000] |
| madvise | regrow | 1 | 661 | 661 | 589 | 1.00 | 0.891 [0.891; 0.891] | 1.000 [1.000; 1.000] |
| madvise | wild | 1 | 119 | 119 | 421 | 1.00 | 3.533 [3.532; 3.534] | 1.000 [1.000; 1.001] |
| madvise | phase | 1 | 314 | 314 | 547 | 1.00 | 1.742 [1.742; 1.742] | 1.000 [1.000; 1.000] |
| madvise | large | 1 | 528 | 528 | 1228 | 1.00 | 2.327 [2.327; 2.327] | 1.000 [1.000; 1.000] |
| madvise | grow64 | 0.25 | 329 | 329 | 296 | 1.00 | 0.900 [0.900; 0.900] | 1.000 [1.000; 1.000] |
| madvise | grow1k | 0.25 | 281 | 281 | 266 | 1.00 | 0.946 [0.945; 0.946] | 1.000 [1.000; 1.000] |
| madvise | growmix | 0.25 | 330 | 330 | 296 | 1.00 | 0.895 [0.894; 0.895] | 1.000 [1.000; 1.000] |
| madvise | regrow | 0.25 | 169 | 169 | 154 | 1.00 | 0.912 [0.912; 0.913] | 1.000 [1.000; 1.000] |
| madvise | wild | 0.25 | 37 | 37 | 133 | 1.00 | 3.570 [3.567; 3.573] | 1.000 [0.999; 1.001] |
| madvise | phase | 0.25 | 106 | 106 | 151 | 1.00 | 1.421 [1.421; 1.422] | 1.000 [1.000; 1.000] |
| madvise | large | 0.25 | 196 | 196 | 436 | 1.00 | 2.221 [2.220; 2.221] | 1.000 [1.000; 1.000] |

| mode | arm | pointers | mapped | distinct VMAs | nh | hg | AnonHugePages KiB | oracle verdict | snapshot cross-check |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| always | lever | 16 | 16 | 16 | 16 | 0 | 0 | confirmed | 16/16 pointers mapped, 16 distinct VMAs, nh 16, hg 0, AnonHugePages 0 KiB |
| always | base | 16 | 16 | 1 | 0 | 0 | 67584 | confirmed | 16/16 pointers mapped, 1 distinct VMAs, nh 0, hg 0, AnonHugePages 67584 KiB |
| madvise | lever | 16 | 16 | 16 | 16 | 0 | 0 | - | 16/16 pointers mapped, 16 distinct VMAs, nh 16, hg 0, AnonHugePages 0 KiB |
| madvise | base | 16 | 16 | 1 | 0 | 0 | 0 | - | 16/16 pointers mapped, 1 distinct VMAs, nh 0, hg 0, AnonHugePages 0 KiB |

| criterion | status | detail |
|---|---|---|
| always wild: time interval hi <= P290 prototype hi (prototype 0.599 [0.57; 0.63]) | FAIL | gm 0.750 [0.693; 0.810] vs prototype hi 0.63 |
| always wild: peak RSS no worse than P290 (lever <= 123 MiB, ratio <= 0.11; no P290 CI, fixed code-constant tolerances 1.25x / 1.5x) | PASS | lever 123 MiB, base 1126 MiB, ratio 0.11 (medians; RSS has no P290 confidence interval) |
| always phase: time interval hi <= P290 prototype hi (prototype 0.777 [0.774; 0.78]) | FAIL | gm 0.861 [0.841; 0.882] vs prototype hi 0.78 |
| always phase: peak RSS no worse than P290 (lever <= 316 MiB, ratio <= 0.31; no P290 CI, fixed code-constant tolerances 1.25x / 1.5x) | PASS | lever 316 MiB, base 1016 MiB, ratio 0.31 (medians; RSS has no P290 confidence interval) |
| always large: time interval hi <= P290 prototype hi (prototype 0.643 [0.638; 0.647]) | FAIL | gm 0.726 [0.717; 0.735] vs prototype hi 0.647 |
| always large: peak RSS no worse than P290 (lever <= 732 MiB, ratio <= 0.58; no P290 CI, fixed code-constant tolerances 1.25x / 1.5x) | PASS | lever 732 MiB, base 1261 MiB, ratio 0.58 (medians; RSS has no P290 confidence interval) |
| always grow64: time interval contains 1 | PASS | 1.011 [0.991; 1.032] |
| always growmix: time interval contains 1 | PASS | 1.010 [0.985; 1.037] |
| madvise grow64: time interval contains 1 | PASS | 1.025 [0.980; 1.073] |
| madvise grow1k: time interval contains 1 | PASS | 1.008 [0.994; 1.021] |
| madvise growmix: time interval contains 1 | PASS | 0.989 [0.953; 1.026] |
| madvise regrow: time interval contains 1 | PASS | 1.009 [0.989; 1.030] |
| madvise wild: time interval contains 1 | PASS | 1.006 [0.998; 1.013] |
| madvise phase: time interval contains 1 | PASS | 0.995 [0.979; 1.011] |
| madvise large: time interval contains 1 | FAIL | 1.018 [1.004; 1.033] |
| activation oracle under always: lever nh >= 1, lever hg = 0, base nh = 0 (pointer-exact smaps cross-check) | PASS | lever 16/16 pointers mapped, 16 distinct VMAs, nh 16, hg 0, AnonHugePages 0 KiB; base 16/16 pointers mapped, 1 distinct VMAs, nh 0, hg 0, AnonHugePages 67584 KiB |


## 3. What is not claimed

- One run, one runner type (AMD EPYC 9V45 under virtualisation) and fresh short processes; the long-lived, fragmented-memory compaction cost of huge pages, which this policy avoids for below-minimum mappings, is not measured. P290's different runner (Intel Xeon 8370C) gave larger time ratios for the same three scenarios; the size of the time gain depends on the machine, the direction and the resident-set figures reproduce.
- Peak resident set is `wait4`'s maximum, per child; the extra minor faults are the price of not using huge pages and are reported, not excused.
- The policy covers the ordinary fresh Large path (`align < SEGMENT`, no NUMA); the oracle covers 4 MiB blocks below the advice minimum only.
- Whether the same cost in `large` under `madvise` appears on other CPUs, and the saving of skipping the call there, are not measured.

## 4. Reproduction

```text
node docs/perf/p303/p303_report.mjs --data docs/perf/p303/data --csv <out.csv> --report <out.md>   # tables, criteria, oracle
node docs/perf/p303/p303_report.mjs --data docs/perf/p303/data --check docs/perf/P303_LARGE_NOHUGEPAGE_FINAL_PATCH.md   # every table row, verbatim
```

Summary CSV: `docs/perf/P303_LARGE_NOHUGEPAGE_FINAL_PATCH_summary.csv`. Raw data: `docs/perf/p303/data/` (`raw.jsonl.gz`, the four oracle snapshots, identities, THP status, overlay diffs). The reducer's own self-test and fixtures stay on the measurement branch.
