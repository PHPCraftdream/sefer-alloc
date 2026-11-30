# Task #229 — what the 32-entry free-path cache costs in instructions

Taxonomy: this report is `bench` (measurement). The code change it measures is the `perf(runtime)` commit of PR #341
(`OWN_CACHE_SIZE` 16 -> 32, `HeapCore` size pin 9216 -> 9472 B). Instruction counts only (Callgrind Ir through
`iai-callgrind`); the time effect of the change is `P239_G1_OWNCACHE_SIZE_LINUX.md`, not this report.

## 1. Question

PR #339 tried the same constant and failed the perf-gate (+7.5k Ir in the no-LTO row, caused by the by-value `HeapCore`
copy that PR #340 removed; `P250_HEAPCORE_IN_PLACE.md`). With that copy gone, what does 32 entries instead of 16 cost in
instructions, in which benches, by which mechanism, and does it move any per-operation path?

## 2. Identity of the measured data

- Before: perf-gate run `46399603293` (`P250_perfgate_branch_46399603293.log.gz`), PR #340 at `3b38867e`. Its source is
  the source of `main` after the merge of PR #340; the later commits only add documents and evidence receipts.
- After: perf-gate run `46413154813` (`P251_perfgate_own32_46413154813.log.gz`), PR #341 at `e6ee5036`, the commit that
  changes the constant and the pin.
- Function-level data: the no-LTO Callgrind files of the same two runs for four benches
  (`P250_callgrind_nolto_branch_<bench>.out.gz` and `P251_callgrind_nolto_base_<bench>.out.gz` before,
  `P251_callgrind_nolto_own32_<bench>.out.gz` after). Neither run sets line tables, so attribution is per function.
- Every table below and the CSV are derived by `scripts/p251_owncache32_ir_report.mjs` from the committed `.gz` files.
  The script asserts the headline numbers, that each Callgrind total equals the logged Ir of its bench, that the
  per-function deltas add up to the total delta, that no bench gets cheaper, and the facts the prose of section 5 states.
  `node scripts/p251_owncache32_ir_report.mjs --check` fails when a committed output is stale.

## 3. Result

<!-- GENERATED:summary -->
| quantity | before `3b38867e` | own_cache 32 `e6ee5036` | change |
|---|---:|---:|---|
| production no-LTO, sefer cold_alloc_free_256x16b (Ir) | 29,779 | 29,981 | +202 (0.68% of 29,779) |
| production thin-LTO, sefer cold_alloc_free_256x16b (Ir) | 29,400 | 29,525 | +125 (0.43% of 29,400) |
| mimalloc cold_alloc_free_256x16b, no-LTO / thin-LTO (Ir) | 29,997 / 29,996 | same | 0 |
| no-LTO sefer / mimalloc (Ir ratio, numerator 29,779 resp. 29,981, denominator 29,997) | 0.9927 | 0.9995 | |
| thin-LTO sefer / mimalloc (Ir ratio, numerator 29,400 resp. 29,525, denominator 29,996) | 0.9801 | 0.9843 | |
<!-- /GENERATED:summary -->

Nothing gets cheaper and 74 of the 106 gate benches get more expensive in each row, by 106 to 2,749 Ir with thin LTO
and by 150 to 2,814 Ir without LTO. The other 32 benches do not change.

## 4. Where the instructions moved

<!-- GENERATED:hist -->
Gate row thin-LTO, 106 benches, change of the instruction count per bench (own_cache 32 minus before):

| change (Ir) | benches | examples |
|---|---:|---|
| 0 | 32 | `alloc_zeroed_calloc_recycled_64k`, `alloc_zeroed_calloc_recycled_64k_prefix`, `alloc_zeroed_calloc_virgin_64k`, ... |
| +106 | 2 | `carve_batch_only_16b`, `carve_batch_only_16b_2n` |
| +111 | 4 | `churn_256b`, `churn_write_256b`, `small_churn_16b`, ... |
| +113 | 2 | `multiseg_cold_256k`, `seg_cycle_decommit_256k` |
| +123 | 1 | `dealloc_flush_class_only_16b` |
| +125 | 10 | `alloc_clear_magazine_only_16b`, `alloc_clear_magazine_only_16b_prefix`, `alloc_magazine_hit_only_16b`, ... |
| +127 | 19 | `dealloc_contains_base_probe_only_16b`, `dealloc_free_only_1088_16b_n1024`, `dealloc_free_only_1088_16b_n17`, ... |
| +135 | 6 | `aligned_churn_640b_a128`, `cold_alloc_free_256x16b_2n`, `cold_alloc_free_256x16b_4n`, ... |
| +137 | 6 | `cold_alloc_free_256x16b`, `cold_alloc_free_256x64b`, `cold_alloc_only_256x16b`, ... |
| +139 | 3 | `growth16_2n`, `growth16_4n`, `growth16_n` |
| +143 | 1 | `large_alloc_free_cycle` |
| +157 | 6 | `realloc_large_equal_8mib`, `realloc_large_equal_8mib_prefix`, `realloc_large_grow_6_to_8mib_prefix`, ... |
| +179 | 1 | `realloc_grow` |
| +189 | 4 | `realloc_large_grow_6_to_8mib`, `realloc_large_shrink_8_to_3mib`, `realloc_large_shrink_8_to_4p5mib`, ... |
| +381 | 4 | `large_cache_free_slot_search_prefill_only`, `large_cache_payload_hit_only_4mib`, `large_cache_payload_prefill_only_4mib`, ... |
| +413 | 1 | `large_cache_hit_only_4mib` |
| +445 | 1 | `decomp_full_cycle_8x` |
| +637 | 1 | `large_cache_free_slot_search_cycle_only` |
| +1,437 | 1 | `large_cache_eviction_prefill_only_41x4mib` |
| +2,749 | 1 | `large_cache_eviction_hit_only_41x4mib` |

Gate row no-LTO, 106 benches, change of the instruction count per bench (own_cache 32 minus before):

| change (Ir) | benches | examples |
|---|---:|---|
| 0 | 32 | `alloc_zeroed_calloc_recycled_64k`, `alloc_zeroed_calloc_recycled_64k_prefix`, `alloc_zeroed_calloc_virgin_64k`, ... |
| +150 | 1 | `dealloc_flush_class_only_16b` |
| +152 | 15 | `aligned_churn_640b_a128`, `cold_alloc_free_256x16b`, `cold_alloc_free_256x16b_2n`, ... |
| +154 | 7 | `alloc_clear_magazine_only_16b_prefix`, `alloc_magazine_hit_only_16b`, `alloc_magazine_prefill_only_16b`, ... |
| +156 | 3 | `dealloc_contains_base_probe_only_16b`, `dealloc_hash_contains_only_probe_16b`, `dealloc_segment_base_of_ptr_probe_only_16b` |
| +164 | 2 | `carve_batch_only_16b`, `carve_batch_only_16b_2n` |
| +186 | 3 | `large_cache_payload_hit_only_4mib`, `realloc_large_equal_8mib`, `realloc_large_equal_8mib_prefix` |
| +188 | 6 | `churn_256b`, `churn_write_256b`, `multiseg_cold_256k`, ... |
| +190 | 4 | `alloc_clear_magazine_only_16b`, `alloc_zeroed_magazine_prefill_only_16b`, `dealloc_flush_class_only_16b_prefix`, ... |
| +192 | 16 | `dealloc_free_only_1088_16b_n1024`, `dealloc_free_only_1088_16b_n17`, `dealloc_free_only_1088_16b_n256`, ... |
| +218 | 4 | `realloc_large_grow_6_to_8mib`, `realloc_large_shrink_8_to_3mib`, `realloc_large_shrink_8_to_4p5mib`, ... |
| +220 | 4 | `realloc_large_grow_6_to_8mib_prefix`, `realloc_large_shrink_8_to_3mib_prefix`, `realloc_large_shrink_8_to_4p5mib_prefix`, ... |
| +222 | 1 | `large_alloc_free_cycle` |
| +252 | 1 | `realloc_grow` |
| +410 | 1 | `large_cache_prefill_only_4mib` |
| +442 | 1 | `large_cache_hit_only_4mib` |
| +446 | 1 | `large_cache_free_slot_search_prefill_only` |
| +510 | 1 | `decomp_full_cycle_8x` |
| +702 | 1 | `large_cache_free_slot_search_cycle_only` |
| +1,466 | 1 | `large_cache_eviction_prefill_only_41x4mib` |
| +2,814 | 1 | `large_cache_eviction_hit_only_41x4mib` |
<!-- /GENERATED:hist -->

Reading: the changes come in two sizes. Most benches add a nearly constant amount (106 to 252 Ir), which the
function-level data of section 5 attribute to starting the heap. The largest changes (381 Ir and more with thin LTO,
410 Ir and more without) are in the Large-cache benches and `decomp_full_cycle_8x`; section 5 attributes the largest of
them, `large_cache_eviction_hit_only_41x4mib`, to a cost per released segment.

## 5. Mechanism

<!-- GENERATED:pairs -->
| row | difference of two benches that share a prefix | before | own_cache 32 |
|---|---|---:|---:|
| thin-LTO | `alloc_magazine_hit_only_16b` minus `alloc_magazine_prefill_only_16b` (Ir) | 148 | 148 |
| thin-LTO | `dealloc_free_only_16b` minus `dealloc_prealloc_only_16b` (Ir) | 1,891 | 1,891 |
| no-LTO | `alloc_magazine_hit_only_16b` minus `alloc_magazine_prefill_only_16b` (Ir) | 148 | 148 |
| no-LTO | `dealloc_free_only_16b` minus `dealloc_prealloc_only_16b` (Ir) | 1,898 | 1,898 |
<!-- /GENERATED:pairs -->

Every difference of two benches that share a prefix is identical before and after, in both rows: no per-operation path
(a free, an allocation, a magazine hit, a flush) executes one instruction more.

<!-- GENERATED:functions -->
#### `small_churn_16b` (no-LTO; total 8,220 -> 8,408, +188)

| function | exclusive Ir before | exclusive Ir own_cache 32 | change |
|---|---:|---:|---:|
| `__memcpy_avx_unaligned_erms` | 798 | 954 | +156 |
| `sefer_alloc_core::alloc_core::alloc_core::bootstrap::primordial` | 176 | 208 | +32 |

#### `alloc_magazine_hit_only_16b` (no-LTO; total 8,402 -> 8,556, +154)

| function | exclusive Ir before | exclusive Ir own_cache 32 | change |
|---|---:|---:|---:|
| `__memcpy_avx_unaligned_erms` | 1,385 | 1,505 | +120 |
| `sefer_alloc_core::alloc_core::alloc_core::bootstrap::primordial` | 176 | 208 | +32 |
| `HeapRegistry::dbg_claim_lease` | 160 | 162 | +2 |

#### `dealloc_free_only_16b` (no-LTO; total 10,904 -> 11,096, +192)

| function | exclusive Ir before | exclusive Ir own_cache 32 | change |
|---|---:|---:|---:|
| `__memcpy_avx_unaligned_erms` | 1,359 | 1,517 | +158 |
| `sefer_alloc_core::alloc_core::alloc_core::bootstrap::primordial` | 176 | 208 | +32 |
| `HeapRegistry::dbg_claim_lease` | 160 | 162 | +2 |

#### `large_cache_eviction_hit_only_41x4mib` (no-LTO; total 283,276 -> 286,090, +2,814)

| function | exclusive Ir before | exclusive Ir own_cache 32 | change |
|---|---:|---:|---:|
| `SegmentTable::own_cache_clear` | 3,034 | 5,658 | +2,624 |
| `__memcpy_avx_unaligned_erms` | 1,361 | 1,517 | +156 |
| `sefer_alloc_core::alloc_core::alloc_core::bootstrap::primordial` | 176 | 208 | +32 |
| `HeapRegistry::dbg_claim_lease` | 160 | 162 | +2 |
<!-- /GENERATED:functions -->

Reading (each statement is asserted by the script):

1. Heap start. The 16 added entries are 256 bytes of `SegmentTable` that the heap constructors copy by value:
   `memcpy` grows by 156 Ir in `small_churn_16b`, and `bootstrap::primordial` grows by 32 Ir, two per added entry,
   which is consistent with initialising the added empty entries. In the `*_only` benches that obtain their heap
   through the bench-support claim helper only these two functions and `dbg_claim_lease` (+2 Ir) move.
2. Segment release. `SegmentTable::own_cache_clear` scans every entry for the released root, because a biased payload
   key may map to a different index than its root (its doc comment). It is called 82 times in
   `large_cache_eviction_hit_only_41x4mib` and costs 32 Ir more per call (two per added entry): +2,624 Ir of the bench's
   +2,814 Ir (93%, numerator 2,624, denominator 2,814). Releasing a 4 MiB segment also costs a system call, so the
   added 32 Ir are small next to it.

## 6. Limits

1. Instruction counts only. The benefit is the time result of `P239_G1_OWNCACHE_SIZE_LINUX.md` (one run of nine
   repetitions on a hosted runner).
2. The heap-start cost is paid once per heap. It is visible in the cold bench: no-LTO production
   `cold_alloc_free_256x16b` goes from 0.9927 to 0.9995 of mimalloc's count (section 3), so the margin in that row is
   almost gone; it stays below 1.
3. Most of the added start cost (156 of the 188 Ir in `small_churn_16b`, numerator 156, denominator 188) is the copy of
   the larger table inside the constructors. The constructors still copy sub-values built in temporaries
   (`P250_HEAPCORE_IN_PLACE.md`, section 6); constructing the `AllocCore` and its `SegmentTable` in place would remove
   copies that grow with the cache. That is a separate change, not made here.
4. Function-level data covers four benches of the no-LTO row. The thin-LTO row is judged by the logged Ir.

## 7. Decision

Accepted: no operation path changes, the added instructions are a one-time heap start (about 0.4% to 0.7% of the
production cold row) and a 32-instruction scan per released segment, against the measured time gain in `wild`. The
follow-up of section 6, item 3, is filed as a task.
