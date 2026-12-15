# P496 route outcomes — results (task #436)

## Provenance

Per the supplied run context, GitHub Actions run `49465303354` completed successfully and reported two successful jobs: `p496-grow64` and `p496-growmix`, one host per job. The archived job artifacts include each job's `machine.txt`, `bin.sha256`, `diag_order.txt`, six `rec_*.json` records, and job-generated `P496_ROUTE_OUTCOMES.md`; the source bytes are archived under `docs/perf/p496/results/` (gzip only for files above 200 KiB) and `SHA256SUMS.txt` records SHA-256 of the original uncompressed bytes. Record inspection confirms seed 1001 and scales 1 and 0.125 for both scenarios and all three arms. This report's table is produced by the standard reducer `docs/perf/p496/p496_slot_tools.py` after validation of all 12 records.

The job records do not themselves establish slot source provenance. The supplied slot commit `1eeac50878427c2a7d2e091be470533d33c8d5ba` has parent `1d0c4fd2c4bafcb81346642d1a65a33c6d1cb37a`; its merge-base with the stated base `1d0c4fd2c` is that same full commit. The commit subject identifies a throwaway measurement slot. These commit identities are the supplied provenance context and repository commit-graph observations, distinct from the run artifacts.

## 0. Allocator layer under test

The judge scenario path exercises SeferAlloc's `GlobalAlloc::alloc` and `GlobalAlloc::dealloc`; all four Sefer records have `realloc_calls: 0`. Findings apply to the targeted alloc/dealloc windows only, not to unexercised `alloc_zeroed` or `realloc` methods.

## OBSERVED

Scope: `own_heap_pure_readonly_before_every_free_in_targeted_free_window`.

The Sefer records report `free_count` for frees inside the targeted window and `probes == free_count`; the observer was called immediately before every free. It is a read-only own-heap observer. The reducer validates `memo_hits + memo_misses == free_count`, and the four route outcomes sum to `memo_misses`. Only Sefer rows appear below. The `mi` and `sys` records carry `p496_route: null` and are N/A, not zeros.

The full generated table, including Scale and exact fractions with both denominators, is in [`p496/P496_ROUTE_OUTCOMES.md`](p496/P496_ROUTE_OUTCOMES.md). At scale 1, grow64 has 16,776,916 memo hits of 16,777,216 frees and 300 misses; growmix has 4,607 hits of 1,459,665 frees and 1,455,058 misses. At scale 0.125, grow64 has 2,097,117 hits of 2,097,152 frees and 35 misses; growmix has 4,515 hits of 182,251 frees and 177,736 misses.

For grow64, memo misses were rare: 300/16,777,216 frees at scale 1 and 35/2,097,152 at scale 0.125. These counters establish rarity only, not whether misses contribute to cost; timing/cost was not measured. Growmix is almost entirely memo-miss. For D / task #435, among memo misses the fraction where a D bank-first probe would find the segment immediately (bank_only + both) is:

- grow64, scale 1: 248/300 = 82.67%; scale 0.125: 35/35 = 100%.
- growmix, scale 1: 1,281,295/1,455,058 = 88.06%; scale 0.125: 177,736/177,736 = 100%.

These are descriptive fractions of observed memo-miss outcomes only. `both` means both independent observations found the segment and requires separate interpretation from a bank-exclusive hit; `neither` is also a distinct outcome, not proof of an allocator route or cost. This diagnostic does not demonstrate a speedup, mechanism, or causal explanation.

## NOT OBSERVED

`ns_per_op` and `ns_per_op_raw` are null in the records: timing was not measured. No cost or performance effect can be inferred from these route counts. No timing/causality extrapolation is made.

Entry points inspected in the working tree are the `GlobalAlloc` methods of `SeferAlloc` (`alloc`, `dealloc`, `alloc_zeroed`, `realloc`) in `src/global/sefer_alloc/global_alloc.rs`; this identifies API entry points, not timing observations.

## Reproduction

The report table is generated, not hand-authored, by `docs/perf/p496/p496_slot_tools.py`. Its `reduce` command validates the complete preregistered matrix and can check the generated report read-only with `--check-report`. Archive manifest: [`p496/results/SHA256SUMS.txt`](p496/results/SHA256SUMS.txt).
