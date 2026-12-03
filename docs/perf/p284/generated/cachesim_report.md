## Cache simulation and syscall time of the owner phase

Collected region: `owner_alloc_timed` and its callees only (`--toggle-collect`). Per block = per block re-allocated by the owner (`blocks_total` of the judge record). Median of the repetitions, range in brackets.

The listed functions cover 100.00% to 100.00% of the collected Ir of a run; the rest is the tail below the annotate threshold and is not in the role rows (their shares are of the total).

| cell | blocks | Sefer Ir/block | mimalloc Ir/block | Sefer / mimalloc |
|---|---:|---:|---:|---:|
| 4x64 | 235928 | 200.63 [200.63; 200.63] | 161.24 [161.24; 161.25] | 1.24 |
| 16x64 | 943712 | 215.47 [215.47; 215.47] | 161.19 [161.19; 161.20] | 1.34 |
| 16x1024 | 58976 | 257.06 [257.06; 257.06] | 423.78 [423.78; 423.78] | 0.61 |
| 64x64 | 3774848 | 219.86 [219.86; 219.86] | 161.18 [161.18; 161.18] | 1.36 |

**4x64, Sefer: Ir per block by role (median of 2)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop + inlined alloc fast path | 74.00 | 36.9% |
| sidecar drain (drain_segment_sidecar) | 36.50 | 18.2% |
| free-list drain (try_drain_freelist_batch) | 26.41 | 13.2% |
| segment discovery (find_segment_with_free, cursor, directory, ingress) | 15.20 | 7.6% |
| carve (try_carve_batch, class leaves) | 23.82 | 11.9% |
| refill glue (refill_magazine_*, large rescue, large ingress) | 24.66 | 12.3% |
| other | 0.03 | 0.0% |

**4x64, mimalloc: Ir per block by role (median of 2)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop | 54.00 | 33.5% |
| malloc fast path (mi_malloc_aligned, mi_theap_malloc_aligned, _mi_page_malloc_zero) | 79.94 | 49.6% |
| page find / extend / collect (everything else in the allocator) | 27.30 | 16.9% |

**16x64, Sefer: Ir per block by role (median of 2)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop + inlined alloc fast path | 74.00 | 34.3% |
| sidecar drain (drain_segment_sidecar) | 36.50 | 16.9% |
| free-list drain (try_drain_freelist_batch) | 26.65 | 12.4% |
| segment discovery (find_segment_with_free, cursor, directory, ingress) | 29.60 | 13.7% |
| carve (try_carve_batch, class leaves) | 23.82 | 11.1% |
| refill glue (refill_magazine_*, large rescue, large ingress) | 24.85 | 11.5% |
| other | 0.04 | 0.0% |

**16x64, mimalloc: Ir per block by role (median of 2)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop | 54.00 | 33.5% |
| malloc fast path (mi_malloc_aligned, mi_theap_malloc_aligned, _mi_page_malloc_zero) | 79.94 | 49.6% |
| page find / extend / collect (everything else in the allocator) | 27.26 | 16.9% |

**16x1024, Sefer: Ir per block by role (median of 2)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop + inlined alloc fast path | 74.00 | 28.8% |
| sidecar drain (drain_segment_sidecar) | 61.03 | 23.7% |
| free-list drain (try_drain_freelist_batch) | 26.66 | 10.4% |
| segment discovery (find_segment_with_free, cursor, directory, ingress) | 29.66 | 11.5% |
| carve (try_carve_batch, class leaves) | 40.36 | 15.7% |
| refill glue (refill_magazine_*, large rescue, large ingress) | 24.86 | 9.7% |
| other | 0.48 | 0.2% |

**16x1024, mimalloc: Ir per block by role (median of 2)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop | 54.00 | 12.7% |
| malloc fast path (mi_malloc_aligned, mi_theap_malloc_aligned, _mi_page_malloc_zero) | 79.00 | 18.6% |
| page find / extend / collect (everything else in the allocator) | 290.77 | 68.6% |

**64x64, Sefer: Ir per block by role (median of 2)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop + inlined alloc fast path | 74.00 | 33.7% |
| sidecar drain (drain_segment_sidecar) | 36.50 | 16.6% |
| free-list drain (try_drain_freelist_batch) | 19.96 | 9.1% |
| segment discovery (find_segment_with_free, cursor, directory, ingress) | 33.32 | 15.2% |
| carve (try_carve_batch, class leaves) | 30.36 | 13.8% |
| refill glue (refill_magazine_*, large rescue, large ingress) | 25.02 | 11.4% |
| other | 0.69 | 0.3% |

**64x64, mimalloc: Ir per block by role (median of 2)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop | 54.00 | 33.5% |
| malloc fast path (mi_malloc_aligned, mi_theap_malloc_aligned, _mi_page_malloc_zero) | 79.94 | 49.6% |
| page find / extend / collect (everything else in the allocator) | 27.24 | 16.9% |

| cell | arm | D1 read+write misses/block | LL read+write misses/block | syscalls in the phase (count) | syscall time (ns) |
|---|---|---:|---:|---:|---:|
| 4x64 | Sefer | 3.42 | 1.32 | 198 | 687529838 |
| 4x64 | mimalloc | 2.39 | 1.25 | 1409 | 1192140288 |
| 16x64 | Sefer | 4.46 | 1.32 | 277 | 2398585508 |
| 16x64 | mimalloc | 2.38 | 1.32 | 4866 | 4319307489 |
| 16x1024 | Sefer | 4.52 | 1.29 | 270 | 277752102 |
| 16x1024 | mimalloc | 2.55 | 1.35 | 4822 | 426978952 |
| 64x64 | Sefer | 4.58 | 2.72 | 659 | 8985876452 |
| 64x64 | mimalloc | 2.38 | 1.51 | 18779 | 16990126461 |

| cell | Sefer / mimalloc D1 misses per block | Sefer / mimalloc LL misses per block |
|---|---:|---:|
| 4x64 | 1.43 | 1.05 |
| 16x64 | 1.87 | 1.00 |
| 16x1024 | 1.77 | 0.95 |
| 64x64 | 1.92 | 1.81 |

**4x64, Sefer: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 1.25 | 1.25 | 74.00 | 0 |
| `<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves>::promote` | 0.06 | 0.07 | 0.94 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` | 0.00 | 0.00 | 22.88 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_segment_sidecar` | 0.00 | 1.07 | 36.50 | 0 |
| `_int_malloc` | 0.00 | 0.00 | 0.01 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::reserve_small_segment_impl` | 0.00 | 0.00 | 0.00 | 0 |
| `__memset_avx2_unaligned_erms` | 0.00 | 0.00 | 0.00 | 0 |
| `<sefer_segment::segment::segment_table::route_slots::RouteSlots>::prepare` | 0.00 | 0.00 | 0.00 | 0 |

**4x64, mimalloc: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `mi_page_free_list_extend` | 1.00 | 1.99 | 10.47 | 0 |
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 0.25 | 0.25 | 54.00 | 0 |
| `mi_arenas_page_alloc_fresh` | 0.00 | 0.01 | 0.30 | 0 |
| `mi_page_map_set_range_prim` | 0.00 | 0.01 | 0.10 | 0 |
| `mi_bbitmap_try_find_and_clear` | 0.00 | 0.02 | 0.40 | 0 |
| `mi_bitmap_setN` | 0.00 | 0.01 | 0.33 | 0 |
| `__mi_stat_increase` | 0.00 | 0.01 | 0.08 | 0 |
| `sysmalloc_mmap` | 0.00 | 0.00 | 0.00 | 0 |

**16x64, Sefer: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 1.25 | 1.25 | 74.00 | 0 |
| `<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves>::promote` | 0.06 | 0.07 | 0.94 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` | 0.00 | 0.01 | 22.88 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_segment_sidecar` | 0.00 | 1.07 | 36.50 | 0 |
| `_int_malloc` | 0.00 | 0.00 | 0.01 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::reserve_small_segment_impl` | 0.00 | 0.00 | 0.00 | 0 |
| `__memset_avx2_unaligned_erms` | 0.00 | 0.00 | 0.00 | 0 |
| `<sefer_segment::segment::segment_table::route_slots::RouteSlots>::prepare` | 0.00 | 0.00 | 0.01 | 0 |

**16x64, mimalloc: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `mi_page_free_list_extend` | 1.07 | 2.00 | 10.52 | 0 |
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 0.25 | 0.25 | 54.00 | 0 |
| `mi_arenas_page_alloc_fresh` | 0.00 | 0.01 | 0.30 | 0 |
| `mi_page_map_set_range_prim` | 0.00 | 0.01 | 0.10 | 0 |
| `mi_stats_add.part.0` | 0.00 | 0.00 | 0.00 | 0 |
| `_mi_stats_merge_into` | 0.00 | 0.00 | 0.00 | 0 |
| `mi_theap_collect_ex` | 0.00 | 0.00 | 0.00 | 0 |
| `mi_bbitmap_try_find_and_clear` | 0.00 | 0.02 | 0.42 | 0 |

**16x1024, Sefer: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 1.25 | 1.25 | 74.00 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` | 0.03 | 0.03 | 40.36 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::reserve_small_segment_impl` | 0.00 | 0.00 | 0.02 | 0 |
| `__memset_avx2_unaligned_erms` | 0.00 | 0.00 | 0.01 | 0 |
| `_int_malloc` | 0.00 | 0.00 | 0.10 | 0 |
| `<sefer_segment::segment::segment_table::route_slots::RouteSlots>::prepare` | 0.00 | 0.00 | 0.09 | 0 |
| `<sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::register_payload` | 0.00 | 0.00 | 0.04 | 0 |
| `__libc_calloc2` | 0.00 | 0.00 | 0.03 | 0 |

**16x1024, mimalloc: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `mi_page_free_list_extend` | 1.07 | 2.00 | 18.47 | 0 |
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 0.25 | 0.25 | 54.00 | 0 |
| `mi_arenas_page_alloc_fresh` | 0.02 | 0.08 | 4.81 | 0 |
| `mi_page_map_set_range_prim` | 0.00 | 0.04 | 1.60 | 0 |
| `mi_stats_add.part.0` | 0.00 | 0.00 | 0.04 | 0 |
| `_mi_stats_merge_into` | 0.00 | 0.00 | 0.02 | 0 |
| `mi_theap_collect_ex` | 0.00 | 0.00 | 0.02 | 0 |
| `mi_bbitmap_try_find_and_clear` | 0.00 | 0.03 | 6.73 | 0 |

**64x64, Sefer: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 1.43 | 1.53 | 74.00 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_segment_sidecar` | 0.72 | 1.07 | 36.50 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_drain_freelist_batch` | 0.44 | 0.72 | 19.96 | 0 |
| `<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves>::promote` | 0.07 | 0.08 | 1.20 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` | 0.06 | 1.08 | 29.43 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` | 0.00 | 0.01 | 29.13 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::release_or_pool_empty_segment` | 0.00 | 0.00 | 0.02 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::reserve_small_segment_impl` | 0.00 | 0.00 | 0.00 | 0 |

**64x64, mimalloc: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `mi_page_free_list_extend` | 1.25 | 2.00 | 10.53 | 0 |
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 0.25 | 0.25 | 54.00 | 0 |
| `mi_arenas_page_alloc_fresh` | 0.00 | 0.01 | 0.30 | 0 |
| `mi_page_map_set_range_prim` | 0.00 | 0.01 | 0.10 | 0 |
| `mi_stats_add.part.0` | 0.00 | 0.00 | 0.00 | 0 |
| `mi_theap_collect_ex` | 0.00 | 0.00 | 0.00 | 0 |
| `_mi_stats_merge_into` | 0.00 | 0.00 | 0.00 | 0 |
| `mi_option_get` | 0.00 | 0.02 | 0.32 | 0 |

