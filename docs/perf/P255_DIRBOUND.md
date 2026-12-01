# P255 — bounded directory walk: instruction counts and paired time (task #229, option 2)

Taxonomy: `perf(runtime)` change, measured here with instruction counts (Callgrind Ir through `iai-callgrind`) and one paired
wall-clock rotation on a hosted Linux runner. Every table below is derived by `node scripts/p255_dirbound_report.mjs` from the
raw files named in "Data" (all committed, gzip); `--check` fails when the committed tables differ from a regeneration.

## 1. What changed

`scan_directory_candidates` copied and walked all 64 words of a class bitmap per node bucket on every directory lookup. Directory
bits are published with `slot_idx` = segment id, and every id is below `SegmentTable::count()`, the slot high-water mark, so the
words at or beyond `ceil(count / 64)` can only name never-registered slots. The walk now copies exactly those leading words and
iterates them (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan_directory.rs`, the function
moved there because `scan.rs` stood at 994 of 1000 lines).

## 2. Data

- Before: perf-gate run `46536511846` (`P255_perfgate_base_46536511846.log.gz`) on `main` at `607e09a4`.
- After: perf-gate run `46536503771` (`P255_perfgate_head_46536503771.log.gz`), commit `acdcfe85` of the pull request branch
  (`ci(evidence)` request on top of the source commit `a379a353`; the production source is the same).
- Function level: the Callgrind files of both runs for the four bench and row pairs of section 5
  (`P255_callgrind_<row>_<side>_<bench>.out.gz`).
- Paired rotation: run `46538888500` of the measurement branch `p283-dirbound-paired-20261201` (not merged): `P255_g1_dirbound_paired_46538888500_raw.jsonl.gz`,
  the two binaries' `sha256` (`P255_g1_dirbound_paired_46538888500_bin.sha256`) and the working-tree state of the base build
  (`P255_g1_dirbound_paired_46538888500_base_tree.txt`: the three changed files as on `607e09a4`, the new file removed).

## 3. Instruction counts

The two production rows that decide the comparison with mimalloc:

<!-- GENERATED:summary -->
| quantity | before `607e09a4` | bounded walk `acdcfe85` | change | mimalloc, same run |
|---|---:|---:|---|---:|
| production no-LTO, sefer cold_alloc_free_256x16b (Ir) | 29,982 | 29,918 | -64 (-0.213% of 29,982) | 29,997 |
| production thin-LTO, sefer cold_alloc_free_256x16b (Ir) | 29,532 | 29,548 | +16 (0.054% of 29,532) | 29,996 |
<!-- /GENERATED:summary -->

All 106 gate benches of each row:

<!-- GENERATED:hist -->
Gate row thin-LTO, 106 benches, change of the instruction count per bench (bounded walk minus before):

| change (Ir) | benches | examples |
|---|---:|---|
| -6 | 1 | `seg_cycle_decommit_256k` |
| -3 | 1 | `r19_prf01_publication` |
| -2 | 1 | `multiseg_cold_256k` |
| 0 | 103 | `aligned_churn_640b_a128`, `alloc_clear_magazine_only_16b`, `alloc_clear_magazine_only_16b_prefix`, ... |

Gate row no-LTO, 106 benches, change of the instruction count per bench (bounded walk minus before):

| change (Ir) | benches | examples |
|---|---:|---|
| -32,768 | 1 | `growth16_4n` |
| -16,384 | 1 | `growth16_2n` |
| -8,192 | 1 | `growth16_n` |
| -272 | 7 | `dealloc_free_only_1088_16b_n1024`, `dealloc_free_only_1088_16b_n17`, `dealloc_free_only_1088_16b_n256`, ... |
| -256 | 2 | `cold_alloc_free_256x16b_4n`, `cold_alloc_only_256x16b_4n` |
| -232 | 1 | `seg_cycle_decommit_256k` |
| -214 | 1 | `multiseg_cold_256k` |
| -128 | 2 | `cold_alloc_free_256x16b_2n`, `cold_alloc_only_256x16b_2n` |
| -64 | 6 | `cold_alloc_free_256x16b`, `cold_alloc_free_256x64b`, `cold_alloc_only_256x16b`, ... |
| -48 | 1 | `realloc_grow` |
| -18 | 1 | `r19_prf01_publication` |
| -16 | 12 | `dealloc_contains_base_probe_only_16b`, `dealloc_free_only_16b`, `dealloc_free_only_16b_n1`, ... |
| -8 | 1 | `oscillating_live_set_16b` |
| -4 | 16 | `aligned_churn_640b_a128`, `alloc_clear_magazine_only_16b`, `alloc_clear_magazine_only_16b_prefix`, ... |
| 0 | 53 | `alloc_zeroed_calloc_recycled_64k`, `alloc_zeroed_calloc_recycled_64k_prefix`, `alloc_zeroed_calloc_virgin_64k`, ... |
<!-- /GENERATED:hist -->

The per-operation cost of the hot paths is unchanged: the difference of two benches that share a prefix, which removes the setup
both contain, is identical before and after in both rows (the script asserts the equality).

<!-- GENERATED:pairs -->
| row | difference of two benches that share a prefix | before | bounded walk |
|---|---|---:|---:|
| thin-LTO | `alloc_magazine_hit_only_16b` minus `alloc_magazine_prefill_only_16b` (Ir) | 148 | 148 |
| thin-LTO | `dealloc_free_only_16b` minus `dealloc_prealloc_only_16b` (Ir) | 1,891 | 1,891 |
| no-LTO | `alloc_magazine_hit_only_16b` minus `alloc_magazine_prefill_only_16b` (Ir) | 148 | 148 |
| no-LTO | `dealloc_free_only_16b` minus `dealloc_prealloc_only_16b` (Ir) | 1,898 | 1,898 |
<!-- /GENERATED:pairs -->

## 4. What the instruction counts show

Every change sits in one function, `find_segment_with_free_impl`, and is a constant per call: -4 Ir per call without LTO and
+1 Ir per call with thin LTO in the benches where the sidecar is not materialised (the directory walk itself does not run in any
of the gate benches). The two production rows move by -64 Ir without LTO (the sefer row falls from 15 Ir below mimalloc to 79 Ir
below) and by +16 Ir with thin LTO (0.054 % of the row, the sefer row stays 448 Ir below mimalloc). The effect of the
bound on the walk itself is therefore **not** visible in Ir: no gate bench materialises a directory with enough segments, and the
per-call constants are code motion of the function that now calls an out-of-line walk.

## 5. Function level

<!-- GENERATED:functions -->
| bench and row | calls | `find_segment_with_free_impl` exclusive Ir before | after | change | per call | total Ir before -> after |
|---|---:|---:|---:|---:|---:|---|
| no-LTO gate `cold_alloc_free_256x16b` | 16 | 2,144 | 2,080 | -64 | -4 | 31,145 -> 31,081 |
| no-LTO gate `growth16_n` | 2,048 | 274,432 | 266,240 | -8,192 | -4 | 4,594,544 -> 4,586,352 |
| no-LTO production `sefer_cold_alloc_free_256x16b` | 16 | 2,144 | 2,080 | -64 | -4 | 29,982 -> 29,918 |
| thin-LTO production `sefer_cold_alloc_free_256x16b` | 16 | 1,984 | 2,000 | +16 | +1 | 29,532 -> 29,548 |
<!-- /GENERATED:functions -->

The script asserts for each pair that the Callgrind total equals the logged Ir, that only `find_segment_with_free_impl` moved,
that its call count is the same on both sides and that the change equals the stated per-call constant times the calls.

## 6. Paired time

Arms `base` (the changed files as on `607e09a4`), `head` (the pull request), `ctl` (the `base` binary again: the noise floor) and
`mi` (mimalloc through the `base` binary), one process per run, rotated order, 12 repetitions of each of the six G1 scenarios, one
VM. Estimator: per repetition the ratio of `ns_per_op` of two arms, exp of the mean of the log ratios with a 95 % t interval over
the 12 repetitions. A ratio whose interval contains 1 is *not established*; no equivalence is claimed.

<!-- GENERATED:paired -->
| scenario | head/base | ctl/base (noise floor) | base/mi | head/mi | head faster than base in | interval of head/base |
|---|---|---|---|---|---:|---|
| grow64 | 0.970 (0.943-0.999) | 0.992 (0.960-1.025) | 1.248 (1.212-1.286) | 1.211 (1.162-1.263) | 7/12 | interval below 1 |
| grow1k | 0.977 (0.946-1.009) | 0.994 (0.948-1.043) | 1.101 (1.042-1.162) | 1.075 (1.030-1.122) | 9/12 | interval contains 1 |
| growmix | 1.004 (0.974-1.036) | 1.009 (0.981-1.037) | 1.158 (1.120-1.197) | 1.163 (1.130-1.197) | 6/12 | interval contains 1 |
| regrow | 1.009 (0.972-1.049) | 0.972 (0.942-1.003) | 1.118 (1.084-1.153) | 1.129 (1.083-1.176) | 6/12 | interval contains 1 |
| wild | 0.993 (0.977-1.009) | 1.018 (0.978-1.059) | 0.995 (0.963-1.029) | 0.988 (0.957-1.020) | 7/12 | interval contains 1 |
| phase | 0.986 (0.961-1.012) | 0.985 (0.963-1.007) | 1.049 (1.029-1.069) | 1.035 (1.010-1.060) | 9/12 | interval contains 1 |
<!-- /GENERATED:paired -->

Reading: the interval of `ctl/base` (the same binary against itself) shows the noise of this rotation, about 3 % either way. For
`head/base` only `grow64` has an interval below 1; its upper bound is 0.999, the head is faster in 7 of 12 repetitions only, and with
six scenarios one marginal interval is expected by chance. The other five intervals contain 1. The report therefore claims no
wall-clock gain. The `base/mi` and `head/mi` columns are of this VM and this run only; they do not replace
the ratios of earlier runs (cross-run spread of the hosted runner is 20-35 %).

## 7. Decision

The change removes provably dead work (words that cannot hold a set bit) and moves no hot per-operation path, its costs are -64 Ir
(no-LTO) and +16 Ir (thin LTO) in the production cold row and constants per call elsewhere, and the paired rotation establishes no
slowdown and no gain (one marginal interval in `grow64`, section 6). It is shipped as a correctness-neutral reduction of work, not as a measured
speed-up.
