# P300 — segment-metadata coloring on Linux with transparent huge pages: the simulated conflict misses vanish, process time does not improve

`bench` — measurement only. This report changes no code, no default and no feature. The opt-in coloring is a measurement-branch build (feature `segment-meta-color`, outside `production`). P292 found that Sefer's allocator code takes 98 to 312 times mimalloc's simulated last-level read misses in four of the six slow G1 scenarios, concentrated in four functions, and stated that whether those misses carry the time gap was not established. This report tests that hypothesis by an intervention: the hot metadata of every 4 MiB-aligned segment is moved by a per-segment cache-line color (64 colors), which removes the same-offset aliasing the hypothesis rests on, and the process time is measured with and without it on a Linux runner with huge pages.

## 0. Verdict

All figures are from one hosted runner (AMD EPYC 9V74, 4 vCPU, L2 2 MiB, L3 32 MiB, Linux 7.0.0-1020-azure), one run (`47583704405`), 9 paired repetitions per cell; the tables of §2 carry the 95% intervals. "Simulated" means Callgrind's cache model (32 MiB last-level cache, 16-way), not a hardware counter.

1. **The coloring removes the simulated last-level read misses of the allocator almost entirely.** Simulated LL read misses, base and color: `find_segment_with_free_impl` in `grow64` 7,200,298 and 71; `flush_class_internal` in `growmix` 2,777,400 and 811; `lane_bank_chance` in `growmix` 1,117,038 and 203; `lane_second_chance` in `wild` 279,794 and 195; `flush_class_internal` in `phase` 122,976 and 230. The tables of §2 list all sixteen function and scenario cells; in every cell with more than 50,000 base misses the colored build has at least two orders of magnitude fewer. In `grow64` only `find_segment_with_free_impl` has misses worth the name; the other three functions have 555, 15 and 380 in the base.
2. **The process CPU time does not fall.** Process CPU ratio color / base (geometric mean over 9 repetitions, 95% interval), THP `always`: `grow64` 1.0298 [1.0205; 1.0392], `growmix` 1.0116 [0.9981; 1.0253], `regrow` 1.0306 [1.0163; 1.0451], `wild` 0.9962 [0.9776; 1.0151], `phase` 1.0312 [1.0207; 1.0419], `grow1k` 1.0036 [0.9924; 1.0149], `large` 0.9834 [0.9736; 0.9933]. THP `madvise`: `grow64` 1.0241 [1.0012; 1.0475], `growmix` 1.0130 [1.0050; 1.0211], `regrow` 1.0268 [1.0130; 1.0408], `wild` 1.0077 [0.9680; 1.0490], `phase` 1.0268 [1.0150; 1.0388], `grow1k` 1.0234 [0.9875; 1.0607], `large` 0.9881 [0.9578; 1.0193]. In none of the four scenarios the hypothesis names (`wild`, `growmix`, `grow64`, `phase`) is the interval below 1 in either mode; in `grow64` and `phase` it is above 1 in both modes, in `growmix` above 1 under `madvise`.
3. **The noise floor is measured and does not hide an effect.** The control arm (the base binary run again in the same rotation) against the base: the interval of process CPU contains 1 in all 14 cells (7 scenarios, 2 modes), for example `grow64` 1.0018 [0.9903; 1.0135] and `wild` 0.9926 [0.9682; 1.0177] under `always`.
4. **Decision rule and result.** The hypothesis "the same-offset aliasing of segment metadata costs process time" would be supported only if color / base fell below 1 in all four scenarios with the control containing 1 and the simulated misses falling. The misses fell, the control contains 1, the time did not fall. The hypothesis is **not supported on this runner**. It is the second independent intervention without a time effect (the earlier P221 probe removed simulated conflict misses and was null in time on a Windows host with 4 KiB pages; this run covers Linux with 2 MiB pages).
5. **Context, not part of the test.** The gap to mimalloc reproduces on this runner: mimalloc's process CPU against Sefer's base (mi / base), THP `always`: `grow64` 0.7823, `growmix` 0.8518, `regrow` 0.8800, `wild` 0.6590, `phase` 0.7890, `large` 0.8824; `grow1k` 1.0099 (interval contains 1). Under `madvise` `large` is 1.4092 (mimalloc slower), the other cells 0.7534 to 0.8789 except `grow1k` 1.0072 (interval contains 1).
6. **What follows.** Levers whose only justification is fewer simulated cache misses from separating metadata (moving the free-lane header read, bin heads and live counters out of the aliased area) lose that justification. The remaining candidates are instruction-count levers (`find_segment_with_free_impl` costs 8.55 Ir per operation in `grow64`, P292), the kernel-time and page-fault differences (P292: `phase` kernel 1.497 and `wild` faults 12.4 times mimalloc's) and the structural metadata footprint.

## 1. What was measured

Measurement branch `p300-coloring-test-20261205` (base `main` at `ea152f0a`; the measured commit `77c77175`, tree `674b747c5883faac8f64b724b99fa7e09879c554`; the final commit `fb5dd457` differs from it only in the reducer under `docs/perf/p300/`). The source change over `main` is `docs/perf/p300/measurement_branch.patch` (24 files, `git apply --check` clean on `ea152f0a`; it excludes `docs/perf/`). Workflow `g1-leafpool-paired.yml` slot, manual dispatch. Two builds of `examples/g1_wild_judge` per job: `base` with `--features production`, `color` with `--features "production segment-meta-color"`; the sha256 of both are in `p300/bin.sha256` (native builds) and `p300/callgrind/bin.sha256` (line-tables builds). Machine: `p300/machine.txt` and `p300/callgrind/machine.txt`.

1. **Native paired runs.** Per THP mode (`always`, then `madvise`; the runner wrote `/sys/kernel/mm/transparent_hugepage/enabled` and `defrag` and read both back; the observed values are in `machine.txt`), per repetition (9) and scenario (7: `grow64`, `grow1k`, `growmix`, `regrow`, `wild`, `phase`, `large`), four runs in a rotating order of the arms `base`, `color`, `ctl` (the base binary again, the noise floor) and `mi` (mimalloc through the same judge): 504 runs, one process per run, scale 1, seed 1. `.github/p300/run_one.py` records the judge record and `wait4` resource usage (user and kernel CPU, minor faults, peak resident set). The statistic is, per scenario, mode and comparison, the ratio of the comparison arm's process CPU to the base arm's in the same repetition, then the geometric mean over the 9 repetitions with a 95% t interval on the logs (8 degrees of freedom). The judge's own time per operation is derived the same way and is listed next to it.
2. **Callgrind.** `valgrind --tool=callgrind --cache-sim=yes --LL=33554432,16,64 --dump-line=yes` over the whole process of the line-tables build, per arm (`base`, `color`) and scenario (`growmix`, `grow64`, `wild`, `phase`) at scale 1: 8 runs. The raw profiles (gzip, about 0.8 MB together), the function listings (`callgrind_annotate --inclusive=no --threshold=100`, gzip) and the judge records are in `p300/callgrind/`; `p300/callgrind/raw.sha256` holds the sha256 of the uncompressed profiles, listings and records as the run produced them. A single deterministic run per arm: no interval.
3. **Oracles.** The reducer asserts, for every (mode, scenario, repetition, arm): exactly one record, the expected arm and scenario, scale and seed, positive `wait4` values; the same checksum and operation count in all arms of a scenario; for every Callgrind pair the same operation count and checksum, a scale equal to 1, the simulated cache configuration of 33,554,432 B, 64 B lines and 16 ways in the listing, and that the four named functions are present with a positive base value. The measurement branch also carries an access oracle that two segments of different colors address their metadata at different offsets; **it was not executed** (the slot builds and runs only the judge). The evidence that the coloring was active is therefore indirect: the simulated misses of the four functions fall by at least two orders of magnitude where they were numerous, which an unchanged layout could not produce.
4. **Not committed:** the artifact's `.stderr` files of the Callgrind runs.

## 2. Tables

Order: native paired ratios (color, control and mimalloc against base) per THP mode and scenario; then the simulated last-level read misses of the four functions per scenario. All values are produced by `docs/perf/p300/decomp_report.mjs` from the committed raw data; the process-CPU and judge-time rows are paired ratios as in §1, the Callgrind rows are single runs.

## Native paired ratios (comparison/base; geometric mean, 95% Student-t interval on log ratios)

| THP | scenario | ratio | metric | n | geometric mean | 95% interval |
|---|---|---|---|---:|---:|---|
| always | grow64 | color/base | process_cpu_s | 9 | 1.0298 | [1.0205; 1.0392] |
| always | grow64 | color/base | judge_ns_per_op | 9 | 1.0303 | [1.0211; 1.0397] |
| always | grow64 | ctl/base | process_cpu_s | 9 | 1.0018 | [0.9903; 1.0135] |
| always | grow64 | ctl/base | judge_ns_per_op | 9 | 1.0021 | [0.9905; 1.0139] |
| always | grow64 | mi/base | process_cpu_s | 9 | 0.7823 | [0.7703; 0.7945] |
| always | grow64 | mi/base | judge_ns_per_op | 9 | 0.7742 | [0.7624; 0.7862] |
| always | grow1k | color/base | process_cpu_s | 9 | 1.0036 | [0.9924; 1.0149] |
| always | grow1k | color/base | judge_ns_per_op | 9 | 1.0035 | [0.9923; 1.0149] |
| always | grow1k | ctl/base | process_cpu_s | 9 | 1.0023 | [0.9916; 1.0131] |
| always | grow1k | ctl/base | judge_ns_per_op | 9 | 1.0026 | [0.9917; 1.0136] |
| always | grow1k | mi/base | process_cpu_s | 9 | 1.0099 | [0.9895; 1.0307] |
| always | grow1k | mi/base | judge_ns_per_op | 9 | 0.9742 | [0.9529; 0.9960] |
| always | growmix | color/base | process_cpu_s | 9 | 1.0116 | [0.9981; 1.0253] |
| always | growmix | color/base | judge_ns_per_op | 9 | 1.0125 | [0.9986; 1.0265] |
| always | growmix | ctl/base | process_cpu_s | 9 | 0.9994 | [0.9850; 1.0140] |
| always | growmix | ctl/base | judge_ns_per_op | 9 | 0.9988 | [0.9832; 1.0146] |
| always | growmix | mi/base | process_cpu_s | 9 | 0.8518 | [0.8375; 0.8664] |
| always | growmix | mi/base | judge_ns_per_op | 9 | 0.8726 | [0.8569; 0.8886] |
| always | regrow | color/base | process_cpu_s | 9 | 1.0306 | [1.0163; 1.0451] |
| always | regrow | color/base | judge_ns_per_op | 9 | 1.0308 | [1.0159; 1.0460] |
| always | regrow | ctl/base | process_cpu_s | 9 | 0.9932 | [0.9783; 1.0084] |
| always | regrow | ctl/base | judge_ns_per_op | 9 | 0.9928 | [0.9777; 1.0081] |
| always | regrow | mi/base | process_cpu_s | 9 | 0.8800 | [0.8690; 0.8911] |
| always | regrow | mi/base | judge_ns_per_op | 9 | 0.8750 | [0.8638; 0.8863] |
| always | wild | color/base | process_cpu_s | 9 | 0.9962 | [0.9776; 1.0151] |
| always | wild | color/base | judge_ns_per_op | 9 | 0.9960 | [0.9768; 1.0155] |
| always | wild | ctl/base | process_cpu_s | 9 | 0.9926 | [0.9682; 1.0177] |
| always | wild | ctl/base | judge_ns_per_op | 9 | 0.9915 | [0.9674; 1.0162] |
| always | wild | mi/base | process_cpu_s | 9 | 0.6590 | [0.6312; 0.6880] |
| always | wild | mi/base | judge_ns_per_op | 9 | 0.6543 | [0.6268; 0.6829] |
| always | phase | color/base | process_cpu_s | 9 | 1.0312 | [1.0207; 1.0419] |
| always | phase | color/base | judge_ns_per_op | 9 | 1.0318 | [1.0212; 1.0425] |
| always | phase | ctl/base | process_cpu_s | 9 | 1.0065 | [0.9935; 1.0196] |
| always | phase | ctl/base | judge_ns_per_op | 9 | 1.0069 | [0.9940; 1.0198] |
| always | phase | mi/base | process_cpu_s | 9 | 0.7890 | [0.7759; 0.8024] |
| always | phase | mi/base | judge_ns_per_op | 9 | 0.7922 | [0.7788; 0.8059] |
| always | large | color/base | process_cpu_s | 9 | 0.9834 | [0.9736; 0.9933] |
| always | large | color/base | judge_ns_per_op | 9 | 0.9830 | [0.9726; 0.9936] |
| always | large | ctl/base | process_cpu_s | 9 | 1.0130 | [0.9976; 1.0287] |
| always | large | ctl/base | judge_ns_per_op | 9 | 1.0135 | [0.9984; 1.0289] |
| always | large | mi/base | process_cpu_s | 9 | 0.8824 | [0.8705; 0.8944] |
| always | large | mi/base | judge_ns_per_op | 9 | 0.8252 | [0.8134; 0.8372] |
| madvise | grow64 | color/base | process_cpu_s | 9 | 1.0241 | [1.0012; 1.0475] |
| madvise | grow64 | color/base | judge_ns_per_op | 9 | 1.0243 | [1.0012; 1.0478] |
| madvise | grow64 | ctl/base | process_cpu_s | 9 | 0.9927 | [0.9663; 1.0198] |
| madvise | grow64 | ctl/base | judge_ns_per_op | 9 | 0.9927 | [0.9661; 1.0200] |
| madvise | grow64 | mi/base | process_cpu_s | 9 | 0.8365 | [0.7688; 0.9101] |
| madvise | grow64 | mi/base | judge_ns_per_op | 9 | 0.8301 | [0.7620; 0.9043] |
| madvise | grow1k | color/base | process_cpu_s | 9 | 1.0234 | [0.9875; 1.0607] |
| madvise | grow1k | color/base | judge_ns_per_op | 9 | 1.0251 | [0.9880; 1.0636] |
| madvise | grow1k | ctl/base | process_cpu_s | 9 | 0.9942 | [0.9791; 1.0096] |
| madvise | grow1k | ctl/base | judge_ns_per_op | 9 | 0.9950 | [0.9781; 1.0121] |
| madvise | grow1k | mi/base | process_cpu_s | 9 | 1.0072 | [0.9437; 1.0749] |
| madvise | grow1k | mi/base | judge_ns_per_op | 9 | 0.9789 | [0.9140; 1.0485] |
| madvise | growmix | color/base | process_cpu_s | 9 | 1.0130 | [1.0050; 1.0211] |
| madvise | growmix | color/base | judge_ns_per_op | 9 | 1.0128 | [1.0045; 1.0213] |
| madvise | growmix | ctl/base | process_cpu_s | 9 | 1.0023 | [0.9898; 1.0150] |
| madvise | growmix | ctl/base | judge_ns_per_op | 9 | 1.0021 | [0.9899; 1.0145] |
| madvise | growmix | mi/base | process_cpu_s | 9 | 0.8360 | [0.8226; 0.8496] |
| madvise | growmix | mi/base | judge_ns_per_op | 9 | 0.8577 | [0.8438; 0.8719] |
| madvise | regrow | color/base | process_cpu_s | 9 | 1.0268 | [1.0130; 1.0408] |
| madvise | regrow | color/base | judge_ns_per_op | 9 | 1.0266 | [1.0119; 1.0416] |
| madvise | regrow | ctl/base | process_cpu_s | 9 | 0.9937 | [0.9813; 1.0062] |
| madvise | regrow | ctl/base | judge_ns_per_op | 9 | 0.9934 | [0.9813; 1.0056] |
| madvise | regrow | mi/base | process_cpu_s | 9 | 0.8552 | [0.8384; 0.8723] |
| madvise | regrow | mi/base | judge_ns_per_op | 9 | 0.8522 | [0.8350; 0.8698] |
| madvise | wild | color/base | process_cpu_s | 9 | 1.0077 | [0.9680; 1.0490] |
| madvise | wild | color/base | judge_ns_per_op | 9 | 1.0080 | [0.9675; 1.0502] |
| madvise | wild | ctl/base | process_cpu_s | 9 | 0.9834 | [0.9504; 1.0176] |
| madvise | wild | ctl/base | judge_ns_per_op | 9 | 0.9832 | [0.9497; 1.0178] |
| madvise | wild | mi/base | process_cpu_s | 9 | 0.7534 | [0.7249; 0.7829] |
| madvise | wild | mi/base | judge_ns_per_op | 9 | 0.7548 | [0.7254; 0.7854] |
| madvise | phase | color/base | process_cpu_s | 9 | 1.0268 | [1.0150; 1.0388] |
| madvise | phase | color/base | judge_ns_per_op | 9 | 1.0271 | [1.0156; 1.0386] |
| madvise | phase | ctl/base | process_cpu_s | 9 | 0.9981 | [0.9889; 1.0074] |
| madvise | phase | ctl/base | judge_ns_per_op | 9 | 0.9977 | [0.9886; 1.0070] |
| madvise | phase | mi/base | process_cpu_s | 9 | 0.8789 | [0.8581; 0.9003] |
| madvise | phase | mi/base | judge_ns_per_op | 9 | 0.8870 | [0.8659; 0.9085] |
| madvise | large | color/base | process_cpu_s | 9 | 0.9881 | [0.9578; 1.0193] |
| madvise | large | color/base | judge_ns_per_op | 9 | 0.9883 | [0.9547; 1.0230] |
| madvise | large | ctl/base | process_cpu_s | 9 | 0.9936 | [0.9703; 1.0173] |
| madvise | large | ctl/base | judge_ns_per_op | 9 | 0.9944 | [0.9699; 1.0195] |
| madvise | large | mi/base | process_cpu_s | 9 | 1.4092 | [1.3404; 1.4816] |
| madvise | large | mi/base | judge_ns_per_op | 9 | 1.3852 | [1.3086; 1.4664] |

## Callgrind simulated LL read misses (color/base; single deterministic run per arm)

| scenario | function | base DLmr | color DLmr | color/base |
|---|---|---:|---:|---:|
| growmix | `find_segment_with_free_impl` | 650186 | 0 | 0.0000 |
| growmix | `flush_class_internal` | 2777400 | 811 | 0.0003 |
| growmix | `lane_second_chance` | 111908 | 8 | 0.0001 |
| growmix | `lane_bank_chance` | 1117038 | 203 | 0.0002 |
| grow64 | `find_segment_with_free_impl` | 7200298 | 71 | 0.0000 |
| grow64 | `flush_class_internal` | 555 | 545 | 0.9820 |
| grow64 | `lane_second_chance` | 15 | 15 | 1.0000 |
| grow64 | `lane_bank_chance` | 380 | 222 | 0.5842 |
| wild | `find_segment_with_free_impl` | 5808 | 2 | 0.0003 |
| wild | `flush_class_internal` | 6618 | 1 | 0.0002 |
| wild | `lane_second_chance` | 279794 | 195 | 0.0007 |
| wild | `lane_bank_chance` | 235151 | 59 | 0.0003 |
| phase | `find_segment_with_free_impl` | 56237 | 255 | 0.0045 |
| phase | `flush_class_internal` | 122976 | 230 | 0.0019 |
| phase | `lane_second_chance` | 42560 | 23 | 0.0005 |
| phase | `lane_bank_chance` | 66933 | 203 | 0.0030 |


## 3. What is not claimed

- No claim about hardware caches beyond what the intervention shows: the coloring changes the real addresses of the metadata, so a real set conflict between segments would also have shrunk; process time did not improve. That excludes a large effect of same-offset aliasing on this runner, not a small one hidden in the 1% to 3% slower result of the colored build (its extra layout and addressing work is not separated from the effect).
- No claim for other CPUs: this is one hosted runner type (a 4-vCPU slice of an AMD EPYC 9V74 under virtualisation); P253 and P288 saw the phase and wild gaps move with the CPU model.
- No claim that the simulated misses are irrelevant for time in general; only that removing them from the allocator's four functions did not change the process time here.
- The access oracle was not executed (§1 point 3). The runner's THP mode was set by the workflow and read back; the interval of each cell is over 9 repetitions of one run.

## 4. Reproduction

```text
node docs/perf/p300/decomp_report.mjs --csv <out.csv>                                      # prints the tables, writes the CSV
node docs/perf/p300/decomp_report.mjs --check docs/perf/P300_COLORING_TEST.md             # every table row of this report, verbatim
node docs/perf/p300/decomp_report.mjs --selftest                                           # synthetic fixture
git apply --check docs/perf/p300/measurement_branch.patch                                  # on a clean copy of ea152f0a
```

Summary CSV: `docs/perf/P300_COLORING_TEST_summary.csv`. Raw data: `docs/perf/p300/` (`native.jsonl.gz`, `callgrind/`, `machine.txt`, `bin.sha256`, `measurement_branch.patch`).
