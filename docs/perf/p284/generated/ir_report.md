## Instruction counts (Ir) of the owner phase

Collected region: `owner_alloc_timed` and its callees only (`--toggle-collect`). Per block = per block re-allocated by the owner (`blocks_total` of the judge record). Median of the repetitions, range in brackets.

The listed functions cover 99.01% to 99.05% of the collected Ir of a run; the rest is the tail below the annotate threshold and is not in the role rows (their shares are of the total).

| cell | blocks | Sefer Ir/block | mimalloc Ir/block | Sefer / mimalloc |
|---|---:|---:|---:|---:|
| 4x64 | 235928 | 200.63 [200.63; 200.63] | 161.09 [161.09; 161.09] | 1.25 |
| 16x64 | 943712 | 215.47 [215.47; 215.47] | 161.17 [161.17; 161.17] | 1.34 |
| 16x1024 | 58976 | 257.06 [257.06; 257.06] | 423.78 [423.78; 423.78] | 0.61 |
| 64x64 | 3774848 | 216.77 [216.77; 216.77] | 161.18 [161.18; 161.18] | 1.34 |

**4x64, Sefer: Ir per block by role (median of 3)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop + inlined alloc fast path | 74.00 | 36.9% |
| sidecar drain (drain_segment_sidecar) | 36.25 | 18.1% |
| free-list drain (try_drain_freelist_batch) | 26.23 | 13.1% |
| segment discovery (find_segment_with_free, cursor, directory, ingress) | 14.55 | 7.3% |
| carve (try_carve_batch, class leaves) | 23.19 | 11.6% |
| refill glue (refill_magazine_*, large rescue, large ingress) | 24.41 | 12.2% |

**4x64, mimalloc: Ir per block by role (median of 3)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop | 54.00 | 33.5% |
| malloc fast path (mi_malloc_aligned, mi_theap_malloc_aligned, _mi_page_malloc_zero) | 79.94 | 49.6% |
| page find / extend / collect (everything else in the allocator) | 25.56 | 15.9% |

**16x64, Sefer: Ir per block by role (median of 3)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop + inlined alloc fast path | 74.00 | 34.3% |
| sidecar drain (drain_segment_sidecar) | 36.25 | 16.8% |
| free-list drain (try_drain_freelist_batch) | 26.28 | 12.2% |
| segment discovery (find_segment_with_free, cursor, directory, ingress) | 29.05 | 13.5% |
| carve (try_carve_batch, class leaves) | 23.19 | 10.8% |
| refill glue (refill_magazine_*, large rescue, large ingress) | 24.60 | 11.4% |

**16x64, mimalloc: Ir per block by role (median of 3)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop | 54.00 | 33.5% |
| malloc fast path (mi_malloc_aligned, mi_theap_malloc_aligned, _mi_page_malloc_zero) | 79.94 | 49.6% |
| page find / extend / collect (everything else in the allocator) | 25.64 | 15.9% |

**16x1024, Sefer: Ir per block by role (median of 3)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop + inlined alloc fast path | 74.00 | 28.8% |
| sidecar drain (drain_segment_sidecar) | 61.01 | 23.7% |
| free-list drain (try_drain_freelist_batch) | 26.10 | 10.2% |
| segment discovery (find_segment_with_free, cursor, directory, ingress) | 28.85 | 11.2% |
| carve (try_carve_batch, class leaves) | 40.05 | 15.6% |
| refill glue (refill_magazine_*, large rescue, large ingress) | 24.61 | 9.6% |

**16x1024, mimalloc: Ir per block by role (median of 3)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop | 54.00 | 12.7% |
| malloc fast path (mi_malloc_aligned, mi_theap_malloc_aligned, _mi_page_malloc_zero) | 79.00 | 18.6% |
| page find / extend / collect (everything else in the allocator) | 286.69 | 67.7% |

**64x64, Sefer: Ir per block by role (median of 3)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop + inlined alloc fast path | 74.00 | 34.1% |
| sidecar drain (drain_segment_sidecar) | 36.25 | 16.7% |
| free-list drain (try_drain_freelist_batch) | 26.49 | 12.2% |
| segment discovery (find_segment_with_free, cursor, directory, ingress) | 29.73 | 13.7% |
| carve (try_carve_batch, class leaves) | 23.19 | 10.7% |
| refill glue (refill_magazine_*, large rescue, large ingress) | 24.62 | 11.4% |
| other | 0.40 | 0.2% |

**64x64, mimalloc: Ir per block by role (median of 3)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop | 54.00 | 33.5% |
| malloc fast path (mi_malloc_aligned, mi_theap_malloc_aligned, _mi_page_malloc_zero) | 79.94 | 49.6% |
| page find / extend / collect (everything else in the allocator) | 25.65 | 15.9% |

