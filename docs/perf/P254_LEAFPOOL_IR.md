# Task #238 — what the leaf pool costs in instructions

Taxonomy: this report is `bench` (measurement). The code change it measures is the `perf(runtime)` commit of the same
pull request (`POOL_FROM_CHUNK` = 4 in `leaf_classes.rs`). Instruction counts only (Callgrind Ir through `iai-callgrind`); the time
effect is `P253_G1_LEAFPOOL_LINUX.md`.

## 1. Question

The pool takes the sidecar leaf chunks of a segment's table with index 4 and up from huge-page-advised slabs instead of
glibc `malloc` (a `Mutex` around the cold carve and recycle). Does it move any instruction count of the perf-gate, and
by which mechanism?

## 2. Identity of the measured data

- Before: perf-gate run `46413154813` (`P251_perfgate_own32_46413154813.log.gz`), PR #341 at `e6ee5036`; its source is
  the source of `main` before this change (later commits only add documents and evidence receipts).
- After: perf-gate run `46433646790` (`P254_perfgate_pool_46433646790.log.gz`), commit `d1424a32` of branch
  `p253-leafpool-20261130` (kept on the remote for this identity). Its production source is the source of the pull
  request that lands this report; that pull request adds only test-file changes (an allowlist entry and pinned counts).
- Function-level data: the Callgrind files of the same two runs for three benches without LTO and two with thin LTO
  (`P254_callgrind_<row>_<side>_<bench>.out.gz`, and `P251_callgrind_nolto_own32_small_churn_16b.out.gz` for the
  no-LTO `small_churn_16b` before). Neither run sets line tables, so attribution is per function.
- Every table below and the CSV are derived by `scripts/p254_leafpool_ir_report.mjs` from the committed `.gz` files.
  The script asserts the headline numbers, that each Callgrind total equals the logged Ir of its bench, that the
  per-function deltas add up to the total delta, and the facts the prose of section 5 states.
  `node scripts/p254_leafpool_ir_report.mjs --check` fails when a committed output is stale.

## 3. Result

<!-- GENERATED:summary -->
| quantity | before `e6ee5036` | leaf pool `d1424a32` | change |
|---|---:|---:|---|
| production no-LTO, sefer cold_alloc_free_256x16b (Ir) | 29,981 | 29,982 | +1 (0.003% of 29,981) |
| production thin-LTO, sefer cold_alloc_free_256x16b (Ir) | 29,525 | 29,531 | +6 (0.020% of 29,525) |
<!-- /GENERATED:summary -->

## 4. Where the instructions moved

<!-- GENERATED:hist -->
Gate row thin-LTO, 106 benches, change of the instruction count per bench (leaf pool minus before):

| change (Ir) | benches | examples |
|---|---:|---|
| -53 | 1 | `growth16_4n` |
| -1 | 1 | `realloc_large_equal_8mib` |
| 0 | 47 | `alloc_zeroed_calloc_recycled_64k`, `alloc_zeroed_calloc_recycled_64k_prefix`, `alloc_zeroed_calloc_virgin_64k`, ... |
| +1 | 4 | `realloc_large_grow_6_to_8mib`, `realloc_large_shrink_8_to_3mib`, `realloc_large_shrink_8_to_4p5mib`, ... |
| +4 | 1 | `r19_prf01_joined_producer_same_word` |
| +5 | 32 | `alloc_clear_magazine_only_16b`, `alloc_clear_magazine_only_16b_prefix`, `alloc_magazine_hit_only_16b`, ... |
| +10 | 1 | `decomp_full_cycle_8x` |
| +11 | 2 | `cold_alloc_free_256x16b_2n`, `cold_alloc_only_256x16b_2n` |
| +17 | 1 | `aligned_churn_640b_a128` |
| +23 | 4 | `cold_alloc_free_256x16b_4n`, `cold_alloc_free_256x64b`, `cold_alloc_only_256x16b_4n`, ... |
| +29 | 7 | `dealloc_free_only_1088_16b_n1024`, `dealloc_free_only_1088_16b_n17`, `dealloc_free_only_1088_16b_n256`, ... |
| +201 | 2 | `multiseg_cold_256k`, `seg_cycle_decommit_256k` |
| +300 | 1 | `realloc_grow` |
| +305 | 1 | `growth16_2n` |
| +417 | 1 | `growth16_n` |

Gate row no-LTO, 106 benches, change of the instruction count per bench (leaf pool minus before):

| change (Ir) | benches | examples |
|---|---:|---|
| -2,152 | 1 | `growth16_4n` |
| -738 | 1 | `growth16_2n` |
| -98 | 1 | `growth16_n` |
| 0 | 54 | `alloc_zeroed_calloc_recycled_64k`, `alloc_zeroed_calloc_recycled_64k_prefix`, `alloc_zeroed_calloc_virgin_64k`, ... |
| +1 | 32 | `alloc_clear_magazine_only_16b`, `alloc_clear_magazine_only_16b_prefix`, `alloc_magazine_hit_only_16b`, ... |
| +2 | 2 | `cold_alloc_free_256x16b_2n`, `cold_alloc_only_256x16b_2n` |
| +3 | 1 | `aligned_churn_640b_a128` |
| +4 | 4 | `cold_alloc_free_256x16b_4n`, `cold_alloc_free_256x64b`, `cold_alloc_only_256x16b_4n`, ... |
| +5 | 7 | `dealloc_free_only_1088_16b_n1024`, `dealloc_free_only_1088_16b_n17`, `dealloc_free_only_1088_16b_n256`, ... |
| +34 | 2 | `multiseg_cold_256k`, `seg_cycle_decommit_256k` |
| +47 | 1 | `realloc_grow` |
<!-- /GENERATED:hist -->

Reading: most benches move by one instruction without LTO and by about five with thin LTO; a few move by tens or
hundreds; the three `growth16_*` benches, which promote enough leaves to reach chunk 4, go down without LTO and mostly
up with thin LTO (the largest change of any bench is `growth16_4n` without LTO, -2,152 Ir).

## 5. Mechanism

<!-- GENERATED:pairs -->
| row | difference of two benches that share a prefix | before | leaf pool |
|---|---|---:|---:|
| thin-LTO | `alloc_magazine_hit_only_16b` minus `alloc_magazine_prefill_only_16b` (Ir) | 148 | 148 |
| thin-LTO | `dealloc_free_only_16b` minus `dealloc_prealloc_only_16b` (Ir) | 1,891 | 1,891 |
| no-LTO | `alloc_magazine_hit_only_16b` minus `alloc_magazine_prefill_only_16b` (Ir) | 148 | 148 |
| no-LTO | `dealloc_free_only_16b` minus `dealloc_prealloc_only_16b` (Ir) | 1,898 | 1,898 |
<!-- /GENERATED:pairs -->

Every difference of two benches that share a prefix is identical before and after, in both rows: no per-operation path
(a free, an allocation, a magazine hit, a flush) executes one instruction more.

<!-- GENERATED:functions -->
#### `small_churn_16b` (no-LTO; total 8,408 -> 8,409, +1)

| function | exclusive Ir before | exclusive Ir leaf pool | change |
|---|---:|---:|---:|
| `ClassLeaves::promote` | 66 | 67 | +1 |

#### `growth16_n` (no-LTO; total 4,594,627 -> 4,594,529, -98)

| function | exclusive Ir before | exclusive Ir leaf pool | change |
|---|---:|---:|---:|
| `_int_malloc` | 1,340 | 916 | -424 |
| `sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::leaf_pool::take` | 0 | 195 | +195 |
| `ClassLeaves::promote` | 7,248 | 7,372 | +124 |
| `__libc_malloc2` | 228 | 136 | -92 |
| `aligned_vmem::os::unix::reserve_aligned_raw` | 204 | 255 | +51 |
| `aligned_vmem::api::reserve::reserve_aligned` | 50 | 100 | +50 |
| `malloc` | 151 | 107 | -44 |
| `mmap` | 130 | 156 | +26 |
| `Reservation::advise_huge_pages` | 0 | 10 | +10 |
| `madvise` | 0 | 6 | +6 |

#### `multiseg_cold_256k` (no-LTO; total 57,353 -> 57,387, +34)

| function | exclusive Ir before | exclusive Ir leaf pool | change |
|---|---:|---:|---:|
| `ClassLeaves::promote` | 1,934 | 1,968 | +34 |

#### `growth16_n` (thin-LTO; total 4,526,045 -> 4,526,462, +417)

| function | exclusive Ir before | exclusive Ir leaf pool | change |
|---|---:|---:|---:|
| `ClassLeaves::promote` | 7,248 | 8,143 | +895 |
| `_int_malloc` | 1,340 | 916 | -424 |
| `__libc_malloc2` | 228 | 136 | -92 |
| `aligned_vmem::os::unix::reserve_aligned_raw` | 200 | 250 | +50 |
| `malloc` | 151 | 107 | -44 |
| `mmap` | 130 | 156 | +26 |
| `madvise` | 0 | 6 | +6 |

#### `multiseg_cold_256k` (thin-LTO; total 55,413 -> 55,614, +201)

| function | exclusive Ir before | exclusive Ir leaf pool | change |
|---|---:|---:|---:|
| `ClassLeaves::promote` | 1,934 | 2,135 | +201 |
<!-- /GENERATED:functions -->

Reading (each statement is asserted by the script):

1. A bench that never reaches chunk 4 pays only the new test in `promote`, which runs once per promoted leaf and is cold:
   `small_churn_16b` (no-LTO) is +1 Ir in its single `promote` call, and `multiseg_cold_256k` is +1 Ir per call for its 34
   calls without LTO (+34) and +201 with thin LTO (about six per call, all in `promote`, whose code the thin-LTO build
   lays out differently).
2. A bench that reaches chunk 4 takes those chunks from the pool instead of glibc: `growth16_n` without LTO drops the glibc
   `malloc` family by 560 Ir and spends 195 Ir in `leaf_pool::take`, net -98 Ir. With thin LTO `take` is inlined into
   `promote` (+895 Ir) against the same 560 Ir saved in the `malloc` family, net +417 Ir.

## 6. Limits

1. Function-level data covers five bench and row pairs; the other changes are read from the logged Ir.
2. The thin-LTO increase of `promote` is not decomposed below the function (no line tables).

## 7. Decision

Accepted: the cold promotion path costs one to a few instructions per promoted leaf (and the pool's own carve for a
dense heap), no per-operation path moves, and the production cold row changes by 6 and 1 Ir.
