# Task #239 — `HeapCore` built in place in the registry slot

Taxonomy: this report is `bench` (measurement). The code change it measures is the `perf(runtime)` commit of PR #340
(`HeapCore::init_in` / `init_in_with_config`; `HeapRegistry::claim_impl` builds the heap in the slot instead of moving it
there). Instruction counts only (Callgrind Ir through `iai-callgrind`); no wall-clock run was made and the README
wall-clock tables are unchanged.

## 1. Question

PR #339 (segment-table `own_cache` 16 -> 32 entries) failed the perf-gate: +106 to +150 Ir per bench with thin LTO and
+7.5k Ir without LTO. Callgrind with line tables attributed 7,575 of 7,607 Ir to one `__memcpy_avx_unaligned_erms` call
inside `HeapRegistry::claim_impl`, the by-value move of the multi-KiB `HeapCore` into its registry slot. That copy cost 773
Ir on `main` and 8,192 Ir with 256 bytes more in the struct, because glibc changes from its vector loop to `rep movsb`,
which Callgrind counts per byte. Does building the heap in place remove the copy, and what else moves?

## 2. Identity of the measured data

- Baseline: `main` at `551fae4d`, perf-gate run `46386174217` (`P250_perfgate_main_46386174217.log.gz`). Later commits of
  `main` only touch documents.
- Change: PR #340 at `3b38867e` (the `perf(runtime)` commit `952d9b71` plus the EV-1 request configuration, which does not
  touch the source), perf-gate run `46399603293` (`P250_perfgate_branch_46399603293.log.gz`).
- Function-level data: the no-LTO Callgrind files of the same two runs (artifact `perf-gate-callgrind-nolto-<run>`) for
  three benches, `P250_callgrind_nolto_<side>_<bench>.out.gz`. Neither run sets line tables, so attribution is per
  function and per call edge, not per source line.
- Every table below and the CSV are derived by `scripts/p250_heapcore_inplace_report.mjs` from the committed `.gz` files.
  The script asserts the headline numbers, that each Callgrind total equals the logged Ir of its bench, that the
  per-function deltas add up to the total delta, and the facts the prose of section 5 states.
  `node scripts/p250_heapcore_inplace_report.mjs --check` fails when a committed output is stale.

## 3. Result

<!-- GENERATED:summary -->
| quantity | main `551fae4d` | branch `3b38867e` | change |
|---|---:|---:|---|
| production no-LTO, sefer cold_alloc_free_256x16b (Ir) | 30,580 | 29,779 | -801 (-2.62% of 30,580) |
| production thin-LTO, sefer cold_alloc_free_256x16b (Ir) | 29,562 | 29,400 | -162 (-0.55% of 29,562) |
| mimalloc cold_alloc_free_256x16b, no-LTO / thin-LTO (Ir) | 29,997 / 29,996 | same | 0 |
| no-LTO sefer / mimalloc (Ir ratio, numerator 30,580 resp. 29,779, denominator 29,997) | 1.019 | 0.993 | |
| thin-LTO sefer / mimalloc (Ir ratio, numerator 29,562 resp. 29,400, denominator 29,996) | 0.986 | 0.980 | |
<!-- /GENERATED:summary -->

The gate benches whose measured region starts SeferAlloc's own heap through `GlobalAlloc` get cheaper by the removed
copy: 22 benches by 777 Ir without LTO and by 155 Ir with thin LTO (the copy is cheaper in the LTO build), and one more
bench per row by two Ir more. Twenty-one benches without LTO (19 with thin LTO) get a few Ir more expensive; section 4
places them in the one-time heap start of a bench-support helper, not in an operation.

## 4. Where the instructions moved

<!-- GENERATED:hist -->
Gate row thin-LTO, 106 benches, change of the instruction count per bench (branch minus main):

| change (Ir) | benches | examples |
|---|---:|---|
| -157 | 1 | `realloc_grow` |
| -155 | 22 | `aligned_churn_640b_a128`, `churn_256b`, `churn_write_256b`, ... |
| -16 | 30 | `alloc_clear_magazine_only_16b`, `alloc_zeroed_magazine_prefill_only_16b`, `dealloc_flush_all_tcache_16b`, ... |
| 0 | 34 | `alloc_zeroed_calloc_recycled_64k`, `alloc_zeroed_calloc_recycled_64k_prefix`, `alloc_zeroed_calloc_virgin_64k`, ... |
| +8 | 19 | `alloc_clear_magazine_only_16b_prefix`, `alloc_magazine_hit_only_16b`, `alloc_magazine_prefill_only_16b`, ... |

Gate row no-LTO, 106 benches, change of the instruction count per bench (branch minus main):

| change (Ir) | benches | examples |
|---|---:|---|
| -779 | 1 | `large_alloc_free_cycle` |
| -777 | 22 | `aligned_churn_640b_a128`, `churn_256b`, `churn_write_256b`, ... |
| -2 | 16 | `dealloc_free_only_1088_16b_n1024`, `dealloc_free_only_1088_16b_n17`, `dealloc_free_only_1088_16b_n256`, ... |
| 0 | 46 | `alloc_clear_magazine_only_16b`, `alloc_zeroed_calloc_recycled_64k`, `alloc_zeroed_calloc_recycled_64k_prefix`, ... |
| +46 | 3 | `dealloc_contains_base_probe_only_16b`, `dealloc_hash_contains_only_probe_16b`, `dealloc_segment_base_of_ptr_probe_only_16b` |
| +48 | 18 | `alloc_clear_magazine_only_16b_prefix`, `alloc_magazine_hit_only_16b`, `alloc_magazine_prefill_only_16b`, ... |
<!-- /GENERATED:hist -->

Reading, by the groups in the tables:

1. The 22 benches at -155 (thin LTO) and -777 (no-LTO), and the one bench per row two Ir lower (`realloc_grow` with
   thin LTO, `large_alloc_free_cycle` without LTO), are the benches whose measured region contains the first claim of
   the heap through `SeferAlloc` (`claim_lease_with_config`): the removed copy.
2. The benches named `*_only` and their prefixes obtain their heap through the bench-support claim helper
   (`claim_leaked_heap`, which calls `HeapRegistry::dbg_claim_lease`). Their change is a constant inside each subgroup
   (+8 / -16 with thin LTO, +46 / +48 / -2 without LTO), and it is a one-time cost of that helper, not of an operation:
   section 5 shows that every difference of two benches that share a prefix is identical in both runs.
3. The remaining benches (34 with thin LTO, 46 without) are instruction-for-instruction equal.

## 5. Mechanism

<!-- GENERATED:pairs -->
| row | difference of two benches that share a prefix | main | branch |
|---|---|---:|---:|
| thin-LTO | `alloc_magazine_hit_only_16b` minus `alloc_magazine_prefill_only_16b` (Ir) | 148 | 148 |
| thin-LTO | `dealloc_free_only_16b` minus `dealloc_prealloc_only_16b` (Ir) | 1,891 | 1,891 |
| no-LTO | `alloc_magazine_hit_only_16b` minus `alloc_magazine_prefill_only_16b` (Ir) | 148 | 148 |
| no-LTO | `dealloc_free_only_16b` minus `dealloc_prealloc_only_16b` (Ir) | 1,898 | 1,898 |
<!-- /GENERATED:pairs -->

<!-- GENERATED:functions -->
#### `small_churn_16b` (no-LTO; total 8,997 -> 8,220, -777)

| function | exclusive Ir main | exclusive Ir branch | change |
|---|---:|---:|---:|
| `__memcpy_avx_unaligned_erms` | 1,571 | 798 | -773 |
| `HeapCore::init_in_with_config` | 0 | 521 | +521 |
| `HeapCore::new_with_config` | 517 | 0 | -517 |
| `HeapRegistry::claim_impl::<..>` | 124 | 116 | -8 |

Callers of `__memcpy_avx_unaligned_erms` (main / branch):

| caller | calls | inclusive Ir |
|---|---:|---:|
| `AllocCore::new_with_config_and_owner` | 4 / 4 | 380 / 380 |
| `HeapCore::init_in_with_config` | 0 / 3 | 0 / 328 |
| `HeapCore::new_with_config` | 3 / 0 | 328 / 0 |
| `HeapRegistry::claim_impl::<..>` | 1 / 0 | 773 / 0 |
| `perf_gate_iai::small_churn_16b::__iai_callgrind_wrapper_mod::small_churn_16b` | 1 / 1 | 30 / 30 |
| `sefer_alloc::global::tls_heap::bind_slow_tagged_with_config` | 1 / 1 | 30 / 30 |
| `sefer_alloc_core::alloc_core::alloc_core::bootstrap::primordial` | 1 / 1 | 30 / 30 |

#### `alloc_magazine_hit_only_16b` (no-LTO; total 8,354 -> 8,402, +48)

| function | exclusive Ir main | exclusive Ir branch | change |
|---|---:|---:|---:|
| `__memcpy_avx_unaligned_erms` | 1,332 | 1,385 | +53 |
| `HeapRegistry::dbg_claim_lease` | 165 | 160 | -5 |

Callers of `__memcpy_avx_unaligned_erms` (main / branch):

| caller | calls | inclusive Ir |
|---|---:|---:|
| `AllocCore::new_with_config_and_owner` | 4 / 4 | 380 / 404 |
| `HeapRegistry::dbg_claim_lease` | 2 / 3 | 922 / 951 |
| `sefer_alloc_core::alloc_core::alloc_core::bootstrap::primordial` | 1 / 1 | 30 / 30 |

#### `dealloc_free_only_16b` (no-LTO; total 10,906 -> 10,904, -2)

| function | exclusive Ir main | exclusive Ir branch | change |
|---|---:|---:|---:|
| `HeapRegistry::dbg_claim_lease` | 165 | 160 | -5 |
| `__memcpy_avx_unaligned_erms` | 1,356 | 1,359 | +3 |

Callers of `__memcpy_avx_unaligned_erms` (main / branch):

| caller | calls | inclusive Ir |
|---|---:|---:|
| `AllocCore::new_with_config_and_owner` | 4 / 4 | 404 / 380 |
| `HeapRegistry::dbg_claim_lease` | 2 / 3 | 922 / 949 |
| `sefer_alloc_core::alloc_core::alloc_core::bootstrap::primordial` | 1 / 1 | 30 / 30 |
<!-- /GENERATED:functions -->

Reading (each statement is asserted by the script):

1. `small_churn_16b` reaches the claim through `SeferAlloc`: `__memcpy_avx_unaligned_erms` drops by exactly 773 Ir, the
   by-value move; `HeapCore::new_with_config` (main only) is replaced by `HeapCore::init_in_with_config` (branch only) at
   about the same exclusive cost; the total changes by -777.
2. `alloc_magazine_hit_only_16b` reaches the claim through `HeapRegistry::dbg_claim_lease`, which uses the constructor
   without the large-cache configuration. In both builds the constructor is inlined into the helper (the helper calls
   `AllocCore::new_with_owner` directly), and the helper's `memcpy` calls go from 2 to 3 (922 -> 951 Ir) while the
   `AllocCore` constructor's own copies go from 380 to 404 Ir; no copy disappears there. The total is +48. These data
   do not say whether the whole-struct copy is still present inside that inlined instance, only that no instruction
   was saved in it.
3. `dealloc_free_only_16b` changes by -2 Ir.

## 6. Limits

1. Instruction counts; no wall-clock. The saving is once per heap start (section 3 gives it against the cold row).
2. `HeapCore::init_in_with_config` still calls `memcpy` three times for 328 Ir, exactly as `HeapCore::new_with_config`
   did: copies of values built in temporaries before the literal is stored. Removing them is a separate change that was
   not made.
3. The constructor without the large-cache configuration (`claim_lease`, used when `alloc-decommit` is off) is reached
   by no gate bench except through the bench-support helper of section 5, where no saving shows.
4. Function-level data covers three benches of the no-LTO row only. The thin-LTO row is judged by the logged Ir.

## 7. Decision

The change is kept: it removes a copy whose cost depended on the struct's size and alignment, which is what made
PR #339 look like a regression. The retry of `OWN_CACHE_SIZE` 32 (task #229) follows on top of it.
