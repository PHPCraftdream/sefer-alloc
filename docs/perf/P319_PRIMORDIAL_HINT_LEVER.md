# P319 — a huge-page hint on the primordial segment makes the cold x1.25 realloc chain about ten times faster on every host and the warm chain 1.6 to 2.5 times faster on AMD, but costs the Intel Xeon 6975P-C 4% on growmix and 133 µs per process start

`bench` — measurement only. The lever is **not in the product**: it is a one-line patch (`docs/perf/p319/lever_g.patch`, marker `LEVER319`) that the slot applies at run time to a copy of `main`; no default, feature or runtime code changes here. P318 (`docs/perf/P318_FIRST_TOUCH_COST.md`) found that the first touch of the 143 fresh 4 KiB pages of the primordial small segment is 79 to 90% of Sefer's cold x1.25 chain, and by source reading that this segment is created unhinted by `bootstrap::primordial()` and is the first `small_cur`, so `huge_page_after_segments` never covers it. This report measures the lever that hints that one segment (`MADV_HUGEPAGE` on the 4 MiB mapping, before the first header write), against the same tree with the marker line removed (`base`) and against mimalloc (`mi`, in the idle-process cell). The criteria were fixed before any data (`docs/research/319_primordial_hint_lever.md` section 13). The decision stays with the owner.

## 0. Verdict

1. **Every AMD run passes every preregistered criterion.** The five complete runs (EPYC 9V45, 9V74 and three on 7763) have zero violations and zero enforcement problems; the two earlier AMD runs, which lack the idle-process cell, agree on every time criterion (section 2).
2. **The cold x1.25 chain (1 MiB, copying realloc, first one in a fresh process) is about ten times faster on all four host models**, Intel included: lever / base 0.074 to 0.112 in all nine runs (criterion C1, threshold 0.80 on AMD and 1.03 on Intel).
3. **The warm x1.25 chain splits by vendor.** On AMD 0.400 to 0.606 (1.6 to 2.5 times faster); on the Intel Xeon 6975P-C 1.053 [0.975; 1.138] and 1.114 [1.030; 1.206], above the 1.03 threshold in both runs.
4. **Intel costs elsewhere too.** `growmix` at scale 1 is 1.042 [1.040; 1.044] and 1.042 [1.038; 1.046] (threshold 1.03, two runs, intervals far from 1) and the process start is 133.302 µs slower in the complete Intel run (threshold 100 µs); on AMD the start costs 19.168 to 80.072 µs.
5. **Neutral on the G1 scenarios otherwise.** `wild`, `phase`, `grow64` and `large` are between 0.912 and 1.013 of base in every run (the 0.912 is one `grow64` run on the EPYC 9V45 and is not replicated: 0.999 in the second 9V45 run). The lever therefore does **not** touch the G1 gap of P322 (1.08 to 1.47 at scale 1); it addresses the cold-process realloc chain (open item 160, task #310).
6. **Memory.** The worst peak-RSS ratio is 1.029 (`z1m-warm`, 70513 kB against 68525 kB in run 7; criterion C4 threshold 1.10). C5 (idle-process RSS floor) is **not a usable measurement here**: `ru_maxrss` has a launcher floor of about 22 MB, the paired difference is exactly 0 in every run, so the criterion passes trivially. The residency cost is read from `AnonHugePages`: 0 KiB in `base` against 2048 KiB in `lever` in the strict cells (oracle O1 passes in every complete run).
7. **Recommendation, not a decision.** The gain is large where it appears and the lever restores what `huge_page_after_segments = 1` already documents, but the Intel regression is unexplained (growmix +4% cannot be a one-off start cost). Do not make it the default before the Intel `growmix` difference is explained by a profile (task #320) and a third Intel host sample exists; if the owner prefers to ship now, the opt-out would be `huge_page_after_segments(0)`.

## 1. What was measured

Measurement branch `p319-measure-20261207` (head `6f9469ce7ceeac1acea2a1b5244787cc4b8ff21c`, workflow slot `g1-leafpool-paired.yml`; the slot as it ran is `docs/perf/p319/measurement_branch.patch`), nine manual dispatches: `47729926854`, `47729932501`, `47729938046` (first campaign, no idle-process cell: 1784 of 1934 records), `47731243832`, `47731249130`, `47731254953` (all cells; the driver wrote the idle-process permutation as a list, see below) and `47732633497`, `47732638929`, `47732644173` (all cells, CI-generated reports equal the regenerated ones). The hosted pool gave the Intel Xeon 6975P-C twice, the EPYC 9V45 and 9V74 twice each and the EPYC 7763 three times; THP `madvise` everywhere (read, never changed).

1. **Arms and builds.** Nine release builds per run (`bin.sha256`, one hash each): `judge_base`/`judge_lever` (`g1_wild_judge`, `--features production`), `probe_base`/`probe_lever` (`p313_fault_probe`), `empty_base`/`empty_lever`/`empty_mi` (`p319_first_alloc`, `p319_first_alloc_mi`), `config_base`/`config_lever`. `base` is the patched tree with the single `LEVER319` line deleted (so the two trees differ in exactly that call; `marker_count_lever.txt` is 1 and `baseline_diff.txt` is the diff).
2. **Cells.** P313 `realloc-x1p25-1mib-copied` and `-warm`, `realloc-x2-4mib-copied` and `-warm`, `z1m-fresh`, `z1m-warm`; G1 `wild`, `phase`, `grow64`, `growmix`, `large` at scale 1, seed 1; the idle-process cell (50 launches per arm); a config probe. Nine repetitions in six permutations of the three arms per cell.
3. **Criteria (from the research note, section 13.1).** C1/C2: x1.25 cold and warm, lever / base ns per operation, paired log ratio with a 95% Student-t interval, point and upper bound at most 0.80 (AMD) or 1.03 (Intel). C3: `wild`, `phase`, `grow64`, `growmix`, `large`, point and upper bound at most 1.03. C4: peak RSS lever / base median per cell at most 1.10. C5: idle-process RSS floor paired difference median at most 2.1 MiB. C6: idle-process start-time paired difference median at most 100 µs. O1: `AnonHugePages` in the strict cells (x1.25 cold and warm, idle primordial) lever median above 0 and base equal to 0. O2: config `thp_req == thp_res == 1` for both trees.
4. **A defect found by these runs, fixed here.** The first full slot build wrote the idle-process permutation itself, not its index, so the reducer's enforcement pass reported 150 `perm-out-of-range` problems on runs 4 to 6 although the evidence was complete (the loader already accepted the list). The committed reducer now accepts a list-valued permutation in the enforcement pass too (selftest case added); the driver was already fixed for runs 7 to 9. Runs 1 to 3 keep 154 enforcement problems because 150 idle-process records were never launched in that campaign (they are kept as a time-criteria replication only).
5. **Entry point under test:** direct calls as in P313 and P318 (no `#[global_allocator]` for the probes), the G1 judge for the scenarios.

## 2. Tables

The board follows (`docs/perf/p319/p319_summary_all.md`, byte-identical to the output of `p319_summary.mjs`; CSV `p319_summary_all.csv`; per-run reports and raw records in `run1/` to `run9/`).

# P319 cross-run summary (generated by `p319_summary.mjs`, do not edit by hand)

Runs: 9. Columns are `run host (CI run id)`. Cells are `point [95% interval] status` of lever / base (time ratios; below 1 is faster with the lever).

## Time criteria (lever / base ns per operation)

| criterion | run1 AMD 9V45 (47729926854) | run2 AMD 9V74 (47729932501) | run3 Intel 6975P-C (47729938046) | run4 Intel 6975P-C (47731243832) | run5 AMD 9V45 (47731249130) | run6 AMD 9V74 (47731254953) | run7 AMD 7763 (47732633497) | run8 AMD 7763 (47732638929) | run9 AMD 7763 (47732644173) |
|---|---|---|---|---|---|---|---|---|---|
| C1/C2 realloc-x1p25-1mib-copied | 0.0953 [0.0812; 0.1119] PASS | 0.0824 [0.0790; 0.0858] PASS | 0.1123 [0.1076; 0.1173] PASS | 0.1067 [0.1035; 0.1101] PASS | 0.0737 [0.0667; 0.0814] PASS | 0.0982 [0.0923; 0.1045] PASS | 0.0893 [0.0754; 0.1059] PASS | 0.1061 [0.0932; 0.1208] PASS | 0.1040 [0.0968; 0.1118] PASS |
| C1/C2 realloc-x1p25-1mib-copied-warm | 0.5826 [0.5625; 0.6034] PASS | 0.4118 [0.4005; 0.4234] PASS | 1.0534 [0.9751; 1.1379] FAIL | 1.1140 [1.0295; 1.2055] FAIL | 0.5496 [0.5227; 0.5779] PASS | 0.4004 [0.3790; 0.4231] PASS | 0.5646 [0.5325; 0.5987] PASS | 0.6063 [0.5680; 0.6472] PASS | 0.5896 [0.5651; 0.6152] PASS |
| C3 wild | 0.9680 [0.9192; 1.0194] PASS | 0.9963 [0.9907; 1.0020] PASS | 1.0081 [1.0046; 1.0115] PASS | 1.0123 [1.0082; 1.0164] PASS | 0.9956 [0.9745; 1.0172] PASS | 1.0090 [0.9979; 1.0202] PASS | 0.9887 [0.9797; 0.9977] PASS | 0.9946 [0.9820; 1.0074] PASS | 0.9922 [0.9844; 1.0001] PASS |
| C3 phase | 0.9841 [0.9702; 0.9981] PASS | 1.0062 [0.9982; 1.0142] PASS | 0.9907 [0.9850; 0.9965] PASS | 1.0001 [0.9978; 1.0025] PASS | 0.9809 [0.9685; 0.9934] PASS | 1.0015 [0.9951; 1.0080] PASS | 1.0102 [1.0081; 1.0124] PASS | 1.0060 [0.9998; 1.0123] PASS | 1.0038 [0.9927; 1.0150] PASS |
| C3 grow64 | 0.9123 [0.9017; 0.9231] PASS | 1.0048 [0.9980; 1.0117] PASS | 0.9976 [0.9897; 1.0055] PASS | 0.9991 [0.9958; 1.0025] PASS | 0.9985 [0.9880; 1.0091] PASS | 0.9998 [0.9903; 1.0095] PASS | 0.9987 [0.9892; 1.0083] PASS | 0.9994 [0.9950; 1.0038] PASS | 0.9922 [0.9755; 1.0091] PASS |
| C3 growmix | 1.0051 [0.9814; 1.0295] PASS | 0.9964 [0.9910; 1.0018] PASS | 1.0423 [1.0402; 1.0444] FAIL | 1.0417 [1.0377; 1.0458] FAIL | 0.9958 [0.9909; 1.0008] PASS | 0.9994 [0.9924; 1.0064] PASS | 0.9881 [0.9839; 0.9923] PASS | 0.9975 [0.9928; 1.0022] PASS | 0.9942 [0.9873; 1.0012] PASS |
| C3 large | 0.9960 [0.9936; 0.9984] PASS | 0.9961 [0.9881; 1.0042] PASS | 0.9995 [0.9963; 1.0027] PASS | 1.0008 [0.9974; 1.0042] PASS | 0.9983 [0.9919; 1.0048] PASS | 0.9949 [0.9897; 1.0001] PASS | 0.9990 [0.9929; 1.0052] PASS | 0.9924 [0.9797; 1.0054] PASS | 1.0021 [0.9918; 1.0125] PASS |

## Memory, start-time and oracle criteria

| criterion | run1 AMD 9V45 (47729926854) | run2 AMD 9V74 (47729932501) | run3 Intel 6975P-C (47729938046) | run4 Intel 6975P-C (47731243832) | run5 AMD 9V45 (47731249130) | run6 AMD 9V74 (47731254953) | run7 AMD 7763 (47732633497) | run8 AMD 7763 (47732638929) | run9 AMD 7763 (47732644173) |
|---|---|---|---|---|---|---|---|---|---|
| C4 worst peak-RSS lever/base ratio (threshold 1.1) | 1.0290 (z1m-warm) PASS | 1.0290 (z1m-warm) PASS | 1.0289 (z1m-warm) PASS | 1.0291 (z1m-warm) PASS | 1.0289 (z1m-warm) PASS | 1.0289 (z1m-warm) PASS | 1.0291 (z1m-warm) PASS | 1.0291 (z1m-warm) PASS | 1.0289 (z1m-warm) PASS |
| C5 empty RSS | n/a NO_DATA | n/a NO_DATA | n/a NO_DATA | 0.0000 PASS | 0.0000 PASS | 0.0000 PASS | 0.0000 PASS | 0.0000 PASS | 0.0000 PASS |
| C6 empty start-time | n/a NO_DATA | n/a NO_DATA | n/a NO_DATA | 133.3020 FAIL | 45.2625 PASS | 19.1680 PASS | 58.6900 PASS | 80.0720 PASS | 43.1555 PASS |
| O1 activation oracle | n/a FAIL | n/a FAIL | n/a FAIL | n/a PASS | n/a PASS | n/a PASS | n/a PASS | n/a PASS | n/a PASS |
| O2 config oracle | n/a PASS | n/a PASS | n/a PASS | n/a PASS | n/a PASS | n/a PASS | n/a PASS | n/a PASS | n/a PASS |
| reducer decision | FAIL (3 violations) | FAIL (3 violations) | FAIL (5 violations) | FAIL (3 violations) | PASS (0 violations) | PASS (0 violations) | PASS (0 violations) | PASS (0 violations) | PASS (0 violations) |
| enforcement problems | 154 | 154 | 154 | 0 | 0 | 0 | 0 | 0 | 0 |


## 3. Reading

1. **Cold chain.** The cold x1.25 effect is the one P318 located: the 143 first-touch faults of the primordial segment are replaced by one huge-page fault. It holds on Intel as well (0.112 and 0.107).
2. **Warm chain and `growmix` on Intel.** The warm x1.25 loss on Intel (1.053, 1.114) and the `growmix` +4.2% are not explained by a single 2 MiB zeroing at start. A one-time start cost of about 133 µs cannot by itself produce a 4% difference in a scenario whose peak RSS is above 1 GB. Hypotheses, none measured here: a different huge-page population of the primordial segment changes the TLB or cache behaviour of the metadata-dense first segment on that host; or the hint changes when the kernel backs the second 2 MiB half. The profiling slot (task #320) is the instrument: compare lever and base on an Intel host.
3. **Why `C5` does not count.** The idle-process RSS is `ru_maxrss` of a launched child and its launcher floor is about 22 MB, so a 2 MiB difference should be visible in principle but the paired difference is 0.0000 in all complete runs; the criterion cannot distinguish. `AnonHugePages` (0 against 2048 KiB) shows the hint took effect and that the cost per process is one huge page.
4. **Relation to P322.** P322 puts the largest losses against mimalloc in the heap-size regime (scale 1); this lever moves those scenarios by at most 1.3% (apart from the one non-replicated `grow64` run), so it cannot close them. It addresses the cold realloc chain in a process that has just started.

## 4. Limits

1. Hosted virtual machines; seed 1 and scale 1 only (the sweep over seeds is P322's job); THP system mode `madvise` only (under `always` the primordial segment is already eligible and the lever is expected to change nothing, not measured here).
2. Two Intel samples on one Intel model; three AMD models. A claim about other Intel models or about bare metal needs more dispatches.
3. The lever is a runtime patch of one measurement tree; the product form (config plumbing, ghost-check inventory of the added atomic site, section 15 of the research note) is not built or tested here.
4. Lever against `mi` is not a criterion of this report: mimalloc enters only in the idle-process cell and in the G1 baseline runs.

## 5. Reproduction

1. `gh workflow run g1-leafpool-paired.yml --ref p319-measure-20261207` (the branch is deleted after this report; re-create it by applying `docs/perf/p319/measurement_branch.patch` to this repository and dispatch). A dispatch lands on whichever host type the pool gives; the host class is read from `machine.txt`.
2. Per run: gunzip `data/raw.jsonl.gz`, then `py -3 -I docs/perf/p319/p319_reducer.py --raw raw.jsonl --vendor auto --machine data/machine.txt --bin-manifest data/bin.sha256 --expect <family hashes from bin.sha256, as in the slot> --report <run>/report.md --report-only` (add `--check` to compare); the family-hash list is built by the `sha_of` function of the slot template `.github/workflows/p319-slot.yml.txt`. Cross-run: `node docs/perf/p319/p319_summary.mjs --dir docs/perf/p319 --check docs/perf/p319`.

## 6. Next

1. Profile `growmix` and the warm x1.25 chain on an Intel host, lever against base (task #320 slot, dispatch until an Intel host is assigned).
2. Third Intel sample of the P319 slot; then the product decision with the owner.
3. Lever against `mi` for the cold x1.25 chain once the lever is in a product form, to see whether the realloc Large gap (task #310) closes.
