# P259 — class-code tile records for blocks of 1 KiB and above (task #256, `perf(runtime)`)

Runtime change of the production allocator (`ClassLeaves` of every Small segment). The tables below are derived by
`scripts/p259_class_tile_records_report.mjs` from the raw data committed next to this file
(`node scripts/p259_class_tile_records_report.mjs --check` fails when a table or the summary CSV is stale);
the script also asserts the statements of the verdict (directions, intervals, sizes) and fails when a number that the prose quotes is not in
a generated table. Nothing is typed by hand into a table. All time ratios are within-run ratios of one CI job (arms `base`, `head`, `ctl` = the base binary again, `mi` =
mimalloc from the base binary); runs on different runner CPUs are never compared.

## 0. Verdict

Ship, with the documented grow64 cost. On the paired CI machine (Intel Xeon 6975P):

1. grow1k, regrow and growmix execute fewer instructions and fewer last-level misses; grow1k and regrow are faster
   (time head/base 0.930 and 0.970, intervals below 1, noise floor `ctl/base` contains 1), growmix is not distinguishable
   from the base in time.
2. wild is faster by 2% (interval below 1) and reaches mimalloc on this CPU (head/mi interval contains 1); phase is neutral.
3. grow64 costs +1.56 Ir/op (+1.09%) and 0.5% in time (interval 1.001-1.010): every carve batch executes 34 more
   instructions and one 16-instruction `prepare` call (section 5).
4. The cold `256 x 16 B` production micro-comparison against mimalloc crosses upward in both rows (sefer / mimalloc 0.983 ->
   1.011 thin-LTO, 0.996 -> 1.013 no-LTO) for the same reason: it is dominated by carve batches (section 6).
5. The perf-gate passes in both rows; the largest rise of any bench is below 4% (limit 10%), `r19_prf01_publication` falls by 12.4%
   in the no-LTO row after the inline hints of section 6.
6. The gap to mimalloc remains in five of six scenarios on this CPU (head/mi interval above 1; wild is the exception).

<!-- GENERATED:summary -->
| scenario | Ir/op base | Ir/op head | change | D1 misses/op change | LL misses/op change | time head/base (95% interval) | verdict on time | head/mi |
|---|---:|---:|---|---:|---:|---|---|---|
| grow1k | 162.03 | 153.60 | -8.43 (-5.20% of 162.03) | -0.478 | -0.507 | 0.930 (0.926-0.934) | interval below 1 | 1.038 (1.024-1.052) |
| regrow | 201.81 | 197.49 | -4.31 (-2.14% of 201.81) | -0.208 | -0.188 | 0.970 (0.962-0.978) | interval below 1 | 1.094 (1.073-1.114) |
| growmix | 282.96 | 276.98 | -5.98 (-2.11% of 282.96) | -0.307 | -0.284 | 0.993 (0.982-1.003) | interval contains 1 | 1.165 (1.152-1.177) |
| wild | 166.65 | 166.00 | -0.65 (-0.39% of 166.65) | +0.013 | -0.001 | 0.980 (0.968-0.992) | interval below 1 | 1.007 (0.999-1.015) |
| phase | 151.19 | 151.23 | +0.04 (0.03% of 151.19) | -0.005 | -0.003 | 0.994 (0.987-1.001) | interval contains 1 | 1.036 (1.023-1.048) |
| grow64 | 143.40 | 144.96 | +1.56 (1.09% of 143.40) | -0.004 | +0.002 | 1.005 (1.001-1.010) | interval above 1 | 1.270 (1.262-1.278) |
<!-- /GENERATED:summary -->

## 1. What changed

A block of 1 KiB or more used to promote a 256-byte class leaf (one fresh 64-byte line of class codes per carved block).
Now a start of such a block records its class in one `AtomicU16` per 1 KiB tile of the Small segment (4,096 records, 8 KiB, inside
`ClassLeaves`); classes below 1 KiB keep the leaves.

1. Record: `(local << 6) | (class + 1)` with `local = granule % 64` (a tile is 64 granules, one pending word); `0` means no
   start of 1 KiB or more recorded in the tile. A class is tile-coded when its block size is at least 1,024 bytes (a predicate of the
   block size, never of a class index): at most one such start fits in a tile.
2. Writers: the scalar `issue` of a tile-coded class stores the record once (Release) and touches no leaf; `prepare` and
   `prepared` need no leaf for it. The grouped batch issue of a fresh bump carve (`issue_local`) is only the leaf Release store, with no
   tile check; the scalar `issue` and the per-block `issue_in` of a leaf-coded class first clear a record that names the same
   start (`clear_tile_if_this_start`), because a free-list reissue can meet one.
3. Reader `encoded`: Acquire load of the tile record first; an exact local-granule match answers with its class, anything else falls
   back to the leaf, which answers as before (interior and never-issued granules read 0).
4. Retained decommit: `reset_class_codes` clears the promoted leaf slots first and the tile records second, one Release store per
   slot (reached from the retain leg of `decommit_empty_segment_impl` through the owner route slot). The order is part of the protocol:
   with tile records first a reader could answer from a stale leaf byte.
5. Inline hints on `BitmapCut::pop` and `RouteCut::pop` (section 6).

Tests: `tests/class_code_tile_records.rs` (route controls, retained-reset invalidation, exact start rejection, failure before mutation),
`tests/loom_class_tile_issue_actual.rs` (real-geometry Loom harness), `tests/class_code_tile_map_publication_miri.rs` (Miri publication
target), `tests/sidecar_granule_index_exhaustive.rs` (every granule, with tile-coded starts only on tile-aligned granules), the slab
recycle extension, and ghost-lint rules with mutant fixtures for the new stores, the guarded and the forbidden clear paths.

## 2. Measured data and its identity

| data | files (all under `docs/perf/`) |
|---|---|
| paired rotation, Callgrind with the cache simulation (scale 1), run 46784739228 of the registered workflow path `g1-leafpool-paired.yml` on a measurement branch that is never merged | `P259_g1_tile_paired_46784739228_raw.jsonl.gz` (288 rows: 6 scenarios x 4 arms x 12 repetitions), `..._machine.txt`, `..._base_tree.txt`, `..._bin.sha256`, `P259_callgrind_<scenario>_<base or head>.out.gz` (12 files), `P259_callgrind_stdout.jsonl.gz` |
| history of the grouped hot loop (first compare run 46774662766) | `P259_callgrind_grow64_head_before_hotloop.out.gz` |
| disassembly of `try_carve_batch` (audit run 46799740505, same crates tree) | `P259_asm_try_carve_batch_base.txt.gz`, `..._head.txt.gz` (truncated excerpts of `objdump -d -C`, marker on the first line), `P259_aud_46799740505_machine.txt`, `P259_aud_46799740505_g1_sha256.txt` |
| perf-gate logs | `P259_perfgate_base_46805549784.log.gz` (main `b69145f4`), `P259_perfgate_first_46805544743.log.gz` (first PR run `a160dbdd`, no inline hints, failed), `P259_perfgate_head_46810638191.log.gz` (PR head `1e0ef7b5`) |
| Callgrind of `r19_prf01_publication` (no-LTO row, main thread) | `P259_r19_callgrind_nolto_main.out.gz`, `..._first.out.gz`, `..._fixed.out.gz` |

Measured tree of the rotation: crates tree `a1da87a35d425edc72627f6c3eddbcb054952f0b` (commit `0fc39e87` of the measurement branch; the
machine record carries both ids; the audit run was built from the same crates tree). Base: `crates/` of main; the seven files of
`..._base_tree.txt` are the files that differ from the head. Binary hashes: `..._bin.sha256`. Machine: Intel Xeon 6975P, 4 vCPUs,
THP `madvise`.

PR head code (perf-gate run 46810638191, commit `1e0ef7b5`): crates tree `4619f2775e7e84c25781e46fb517b4e0af39f348`. It differs from the
measured tree in four files and in these code lines only: the two `#[inline]` hints, the count `TILES = LEAVES * LEAF_GRANULES /
TILE_GRANULES` (4,096, the production value; it was `SEGMENT / 1024`, which the Loom model shim made 3), the removal of the `SEGMENT` import
that this count made unused, and `#[allow(clippy::needless_range_loop)]` on the reset loop; everything else is comments (including 18
doc lines of `issue_transaction.rs`). The rotation builds a thin-LTO release binary, where the two hints change nothing: the thin-LTO
row of `r19_prf01_publication` moves by +251 Ir with the hints against +238 without (sections 6 and 7).

## 3. Mechanism: leaf promotions

The gain comes from the promotions that no longer happen. Each promotion zero-fills a fresh 256-byte leaf: four fresh cache lines, which
are last-level misses on a cold segment (grow1k: 4.0 misses per promotion).

<!-- GENERATED:promote -->
| scenario | `ClassLeaves::promote` calls base -> head | exclusive Ir base -> head | change | last-level misses in `promote` base -> head | last-level misses of the binary base -> head | misses shed in `promote` / misses shed in total |
|---|---:|---:|---:|---:|---:|---|
| grow1k | 262,144 -> 0 | 15,816,121 -> 0 | -15,816,121 | 1,050,778 -> 0 | 4,631,888 -> 3,567,888 | 1,050,778 / 1,064,000 (98.8%) |
| regrow | 148,617 -> 42,838 | 8,967,308 -> 2,574,903 | -6,392,405 | 594,725 -> 170,754 | 2,397,780 -> 1,985,284 | 423,971 / 412,496 (102.8%) |
| growmix | 296,786 -> 85,432 | 17,907,531 -> 5,135,221 | -12,772,310 | 1,188,641 -> 341,606 | 7,315,034 -> 6,484,465 | 847,035 / 830,569 (102.0%) |
| wild | 1,793 -> 302 | 106,488 -> 17,864 | -88,624 | 2,252 -> 421 | 279,450 -> 273,699 | 1,831 / 5,751 (31.8%) |
| phase | 25,779 -> 278 | 1,552,581 -> 16,761 | -1,535,820 | 88,087 -> 997 | 1,228,200 -> 1,127,141 | 87,090 / 101,059 (86.2%) |
| grow64 | 262,144 -> 262,144 | 15,816,121 -> 15,816,121 | 0 | 1,050,778 -> 1,050,777 | 42,377,846 -> 42,439,461 | 1 / -61,615 (-0.0%) |
<!-- /GENERATED:promote -->

## 4. Time and memory (paired rotation, 12 repetitions)

<!-- GENERATED:paired -->
| scenario | head/base | ctl/base (noise floor) | base/mi | head/mi | head faster than base in | interval of head/base |
|---|---|---|---|---|---:|---|
| grow1k | 0.930 (0.926-0.934) | 0.998 (0.993-1.002) | 1.116 (1.102-1.130) | 1.038 (1.024-1.052) | 12/12 | interval below 1 |
| regrow | 0.970 (0.962-0.978) | 1.001 (0.993-1.009) | 1.128 (1.109-1.146) | 1.094 (1.073-1.114) | 12/12 | interval below 1 |
| growmix | 0.993 (0.982-1.003) | 1.004 (0.991-1.018) | 1.173 (1.158-1.189) | 1.165 (1.152-1.177) | 9/12 | interval contains 1 |
| wild | 0.980 (0.968-0.992) | 0.994 (0.984-1.005) | 1.028 (1.013-1.043) | 1.007 (0.999-1.015) | 11/12 | interval below 1 |
| phase | 0.994 (0.987-1.001) | 1.008 (0.989-1.028) | 1.042 (1.028-1.057) | 1.036 (1.023-1.048) | 9/12 | interval contains 1 |
| grow64 | 1.005 (1.001-1.010) | 1.046 (0.971-1.128) | 1.263 (1.256-1.270) | 1.270 (1.262-1.278) | 1/12 | interval above 1 |
<!-- /GENERATED:paired -->

`ctl/base` is the base binary against itself: every interval contains 1, so an interval of `head/base` that excludes 1 is an effect.
Page faults of the head match the base (within 4%) everywhere except grow1k (about -14%). Peak RSS falls in grow1k, regrow and growmix because
fewer leaves are created (grow1k: the 262,144 promotions of the base are 64 MiB of class codes, and the head saves about that much) and moves
by less than 2% in the other three scenarios:

<!-- GENERATED:faults -->
| scenario | page faults head / base / mi (median of 12) | change head - base | kernel_ms head / base / mi (mean of 12) | peak RSS MiB head / base / mi (median of 12) | RSS change head - base |
|---|---|---:|---|---|---:|
| grow1k | 6,886 / 8,028 / 2,750 | -1,142 (-14.23% of 8,028) | 121.7 / 129.2 / 110.8 | 1119.9 / 1182.2 / 1041.8 | -62.3 MiB (-5.27%) |
| regrow | 10,849 / 10,853 / 6,198 | -4 (-0.04% of 10,853) | 75.0 / 79.2 / 65.0 | 661.3 / 685.3 / 588.7 | -23.9 MiB (-3.49%) |
| growmix | 11,644 / 11,663 / 6,494 | -19 (-0.16% of 11,663) | 143.3 / 148.3 / 130.8 | 1305.4 / 1353.4 / 1162.4 | -48.0 MiB (-3.54%) |
| wild | 9,321 / 9,369 / 780 | -48 (-0.51% of 9,369) | 16.7 / 20.0 / 40.0 | 111.0 / 113.1 / 420.8 | -2.2 MiB (-1.93%) |
| phase | 8,838 / 9,107 / 845 | -269 (-2.95% of 9,107) | 44.2 / 45.0 / 51.7 | 305.5 / 310.5 / 546.8 | -5.0 MiB (-1.61%) |
| grow64 | 38,787 / 38,778 / 33,470 | +9 (0.02% of 38,778) | 177.5 / 185.0 / 150.0 | 1304.3 / 1302.3 / 1161.9 | +2.0 MiB (0.16%) |
<!-- /GENERATED:faults -->

## 5. The grow64 cost

grow64 carves 64-byte blocks, which stay leaf-coded; it only pays for the new code on the carve path.

<!-- GENERATED:grow64 -->
| item | value |
|---|---|
| grow64 change per operation | +1.5631 Ir (52,450,493 Ir over 33,554,432 operations) |
| `try_carve_batch` | 1,048,849 calls in both binaries; exclusive Ir 326,117,783 -> 361,769,640 (+35,651,857), 310.93 -> 344.92 Ir per call (+33.99) |
| `ClassLeaves::prepare` | 0 -> 1,048,576 calls; exclusive Ir +16,777,216, 16.0 Ir per call |
| the two functions together | +52,429,073 Ir, 99.96% of the grow64 change (+52,450,493) |
| disassembly of `try_carve_batch` (audit run 46799740505, same crates tree) | 690 -> 817 instructions, frame `sub $0x48,%rsp` -> `sub $0x58,%rsp`, 6 pushes in both |
| the head before the grouped hot-loop fix (first compare run 46774662766) | grow64 150.30 Ir/op (+6.91 against the base); `try_carve_batch` 515.9 Ir per call |
<!-- /GENERATED:grow64 -->

The residual is a per-carve-batch constant: one size-class table lookup (the tile-coded predicate) and a larger frame in
`try_carve_batch`, and the leaf `prepare` that is no longer folded into the batch (16 Ir per call). The first head of the PR also paid a tile check
per issued block; the grouped fresh-bump issue without it removed 5.3 Ir/op of the 6.9 Ir/op that the first head cost
in grow64. The remaining +34 Ir per carve batch was accepted instead of another optimisation round (a specialisation of the carve loop for
the leaf-coded classes is the follow-up that would remove it). The decision is the owner's call: the cost is documented here, not hidden.

## 6. The perf-gate (both rows, 106 benches each)

<!-- GENERATED:gatehist -->
Gate row thin-LTO, 106 benches (31 unchanged), change of the instruction count per bench (head minus base); largest rise 3.95% (`dealloc_prealloc_only_1088_16b`), largest fall -6.65% (`multiseg_cold_256k`):

| change (Ir) | benches | examples |
|---|---:|---|
| -4,820 | 1 | `realloc_grow` |
| -3,689 | 2 | `multiseg_cold_256k`, `seg_cycle_decommit_256k` |
| 0 | 31 | `alloc_zeroed_calloc_recycled_64k`, `alloc_zeroed_calloc_recycled_64k_prefix`, `alloc_zeroed_calloc_virgin_64k`, ... |
| +11 | 7 | `large_alloc_free_cycle`, `realloc_large_equal_8mib`, `realloc_large_equal_8mib_prefix`, ... |
| +22 | 5 | `carve_batch_only_16b`, `realloc_large_grow_6_to_8mib`, `realloc_large_shrink_8_to_3mib`, ... |
| +29 | 1 | `carve_batch_only_16b_2n` |
| +39 | 15 | `alloc_clear_magazine_only_16b`, `alloc_clear_magazine_only_16b_prefix`, `alloc_magazine_hit_only_16b`, ... |
| +58 | 1 | `aligned_churn_640b_a128` |
| +84 | 1 | `oscillating_live_set_16b` |
| +116 | 4 | `large_cache_free_slot_search_prefill_only`, `large_cache_payload_hit_only_4mib`, `large_cache_payload_prefill_only_4mib`, ... |
| +131 | 1 | `large_cache_hit_only_4mib` |
| +174 | 12 | `dealloc_contains_base_probe_only_16b`, `dealloc_free_only_16b`, `dealloc_free_only_16b_n1`, ... |
| +190 | 1 | `decomp_full_cycle_8x` |
| +236 | 1 | `large_cache_free_slot_search_cycle_only` |
| +251 | 1 | `r19_prf01_publication` |
| +460 | 1 | `large_cache_eviction_prefill_only_41x4mib` |
| +696 | 2 | `cold_alloc_free_256x64b`, `recycle_alloc_free_256x64b` |
| +714 | 4 | `cold_alloc_free_256x16b`, `cold_alloc_only_256x16b`, `recycle_alloc_free_256x16b`, ... |
| +1,075 | 1 | `large_cache_eviction_hit_only_41x4mib` |
| +1,428 | 2 | `cold_alloc_free_256x16b_2n`, `cold_alloc_only_256x16b_2n` |
| +2,856 | 2 | `cold_alloc_free_256x16b_4n`, `cold_alloc_only_256x16b_4n` |
| +3,030 | 7 | `dealloc_free_only_1088_16b_n1024`, `dealloc_free_only_1088_16b_n17`, `dealloc_free_only_1088_16b_n256`, ... |
| +91,392 | 1 | `growth16_n` |
| +182,784 | 1 | `growth16_2n` |
| +365,568 | 1 | `growth16_4n` |

Gate row no-LTO, 106 benches (33 unchanged), change of the instruction count per bench (head minus base); largest rise 2.95% (`dealloc_prealloc_only_1088_16b`), largest fall -12.41% (`r19_prf01_publication`):

| change (Ir) | benches | examples |
|---|---:|---|
| -73,668 | 1 | `r19_prf01_publication` |
| -4,263 | 1 | `realloc_grow` |
| -2,568 | 2 | `multiseg_cold_256k`, `seg_cycle_decommit_256k` |
| 0 | 33 | `alloc_zeroed_calloc_recycled_64k`, `alloc_zeroed_calloc_recycled_64k_prefix`, `alloc_zeroed_calloc_virgin_64k`, ... |
| +3 | 1 | `carve_batch_only_16b_2n` |
| +14 | 7 | `large_alloc_free_cycle`, `realloc_large_equal_8mib`, `realloc_large_equal_8mib_prefix`, ... |
| +15 | 1 | `large_cache_payload_hit_only_4mib` |
| +28 | 4 | `realloc_large_grow_6_to_8mib`, `realloc_large_shrink_8_to_3mib`, `realloc_large_shrink_8_to_4p5mib`, ... |
| +34 | 15 | `alloc_clear_magazine_only_16b`, `alloc_clear_magazine_only_16b_prefix`, `alloc_magazine_hit_only_16b`, ... |
| +40 | 1 | `aligned_churn_640b_a128` |
| +68 | 1 | `oscillating_live_set_16b` |
| +119 | 2 | `large_cache_free_slot_search_prefill_only`, `large_cache_prefill_only_4mib` |
| +134 | 1 | `large_cache_hit_only_4mib` |
| +136 | 12 | `dealloc_contains_base_probe_only_16b`, `dealloc_free_only_16b`, `dealloc_free_only_16b_n1`, ... |
| +205 | 1 | `decomp_full_cycle_8x` |
| +239 | 1 | `large_cache_free_slot_search_cycle_only` |
| +544 | 6 | `cold_alloc_free_256x16b`, `cold_alloc_free_256x64b`, `cold_alloc_only_256x16b`, ... |
| +574 | 1 | `large_cache_eviction_prefill_only_41x4mib` |
| +1,088 | 2 | `cold_alloc_free_256x16b_2n`, `cold_alloc_only_256x16b_2n` |
| +1,189 | 1 | `large_cache_eviction_hit_only_41x4mib` |
| +2,176 | 2 | `cold_alloc_free_256x16b_4n`, `cold_alloc_only_256x16b_4n` |
| +2,312 | 7 | `dealloc_free_only_1088_16b_n1024`, `dealloc_free_only_1088_16b_n17`, `dealloc_free_only_1088_16b_n256`, ... |
| +69,632 | 1 | `growth16_n` |
| +139,264 | 1 | `growth16_2n` |
| +278,528 | 1 | `growth16_4n` |
<!-- /GENERATED:gatehist -->

Instruction counts per bench are constants of the heap setup, not of the operation count: the two scaling sets below change by the same
amount for every number of operations (the carve batches of the setup), and the growth benches scale with the block count.

<!-- GENERATED:gatefocus -->
| row | bench | base (Ir) | head (Ir) | change |
|---|---|---:|---:|---:|
| no-LTO | `r19_prf01_publication` | 593,763 | 520,095 | -73,668 (-12.41%) |
| no-LTO | `growth16_n` | 4,586,323 | 4,655,955 | +69,632 (1.52%) |
| no-LTO | `small_churn_16b` | 8,363 | 8,397 | +34 (0.41%) |
| no-LTO | `dealloc_free_only_16b` | 11,037 | 11,173 | +136 (1.23%) |
| thin-LTO | `r19_prf01_publication` | 122,745 | 122,996 | +251 (0.20%) |
| thin-LTO | `growth16_n` | 4,526,416 | 4,617,808 | +91,392 (2.02%) |
| thin-LTO | `small_churn_16b` | 8,346 | 8,385 | +39 (0.47%) |
| thin-LTO | `dealloc_free_only_16b` | 11,265 | 11,439 | +174 (1.54%) |

| row | set of benches | benches | change of each (identical across the set) |
|---|---|---:|---:|
| thin-LTO | 16 B, 8 to 32 frees | 5 | +174 |
| thin-LTO | 1088 B, 17 to 1024 frees | 5 | +3,030 |
| no-LTO | 16 B, 8 to 32 frees | 5 | +136 |
| no-LTO | 1088 B, 17 to 1024 frees | 5 | +2,312 |

Production comparison, `sefer_cold_alloc_free_256x16b` against mimalloc (Ir), thin-LTO: sefer 29,494 -> 30,330 (+836), mimalloc 29,996 in both runs; sefer / mimalloc 0.983 -> 1.011.
Production comparison, `sefer_cold_alloc_free_256x16b` against mimalloc (Ir), no-LTO: sefer 29,878 -> 30,390 (+512), mimalloc 29,997 in both runs; sefer / mimalloc 0.996 -> 1.013.
<!-- /GENERATED:gatefocus -->

The first run of the gate on the PR code failed in the no-LTO row on `r19_prf01_publication` (the log carries the gate's own
`regressed by +20.1366%`). The Callgrind of that run puts the whole increase on the drain pop path: on main `BitmapCut::pop` is inlined into
`RouteCut::pop`; with the tile probe in the unified reader the default inline decision of the codegen-units = 16 build kept it out of line, so each
drained record paid an extra call (22.1 Ir per record against 9.1). `#[inline]` on `BitmapCut::pop` and `RouteCut::pop` restored the inlined form, and the bench ends below main
(`RouteCut::pop` itself is then inlined into its caller, a gain that exists in the no-LTO build only):

<!-- GENERATED:r19 -->
| run | commit | `r19_prf01_publication` no-LTO (Ir) | pop path (Ir over 9,226 drained records) | Ir per record |
|---|---|---:|---:|---:|
| main (dispatch 46805549784) | b69145f4 | 593,763 | 83,952 (`BitmapCut::pop` inlined into `RouteCut::pop`) | 9.1 |
| first PR run (46805544743, no inline hints) | a160dbdd | 714,075 (+120,312, 20.26%) | 204,264 (both functions out of line) | 22.1 |
| PR head with the inline hints (46810638191) | 1e0ef7b5 | 520,095 (-73,668, -12.41%) | no pop function left out of line | n/a |

Thin-LTO row of the same bench (everything is inlined there): first PR run +238 Ir, PR head +251 Ir against main's 122,745.
<!-- /GENERATED:r19 -->

The tile probe itself is a cost of the remote-drain path (an Acquire load of the tile record and the exact-local compare per
drained record); the inlining gain exceeds it in this bench.

## 7. Limits of this evidence

1. One CPU model for the rotation (Intel Xeon 6975P). Earlier sweeps showed that the runner CPU changes the time ratios (the wild and phase
   gaps to mimalloc exist on AMD EPYC runners and not on the Xeon); this change was not measured on an AMD runner. The Callgrind
   figures do not depend on the CPU.
2. THP `madvise` only. Under THP `always` the head was not measured (task #260 is open and independent of this change).
3. The rotation measures a thin-LTO release build; the perf-gate rows measure the user-default (no-LTO) and the thin-LTO codegen of the PR head.
   The measured tree and the PR head differ by the lines listed in section 2; the perf-gate run on the PR head is the evidence for them.
4. The head is slower than mimalloc in five of six scenarios on this CPU; this change narrows grow1k from 1.116 to 1.038 and does not close
   growmix, grow64 or regrow.

## 8. Reproduction

1. `node scripts/p259_class_tile_records_report.mjs --check` regenerates every table and `P259_CLASS_TILE_RECORDS_summary.csv` from the files above.
2. The rotation: dispatch `g1-leafpool-paired.yml` on a measurement branch that carries the comparison workflow
   (arms base / head / ctl / mi, Callgrind with the cache simulation at scale 1, 12 paired repetitions); artifact `g1-cmp-46784739228`.
3. The perf-gate runs: `gh workflow run perf-gate.yml --ref <branch>`; artifacts `perf-gate-callgrind-nolto-<run id>`.
