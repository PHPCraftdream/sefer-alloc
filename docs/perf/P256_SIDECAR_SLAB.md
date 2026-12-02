# P256 — sidecar slab pool: instruction counts, page faults and paired time (task #252, lever B)

Taxonomy: `perf(runtime)` change (Linux only), measured with instruction counts (Callgrind Ir through `iai-callgrind`), page-fault
counters and one paired wall-clock rotation on a hosted Linux runner. Every table below is derived by
`node scripts/p256_sidecar_slab_report.mjs` from the raw files named in "Data" (all committed, gzip); `--check` fails when the
committed tables differ from a regeneration. The figures in prose are limited to what the tables and the script assertions
carry.

## 1. What changed

Each small segment registers a `SmallSidecar` (about 36-44 KiB of pending words and class codes). It was a private anonymous
mapping per segment: one `mmap`, no huge-page hint, and about ten 4 KiB page faults per sidecar on first touch. The profile of the
`growmix` judge on a hosted runner (task #252) attributed about 3,100 of its 15,900 page faults to those spans.

While at least four VM-backed sidecars are alive process-wide, a new sidecar span is carved from a process-lifetime 2 MiB slab advised
`MADV_HUGEPAGE` (`SmallSidecarBacking::Slab`, `small_sidecar_backing.rs`). The threshold input is one dedicated process-wide live counter
(`VMEM_BACKED_SIDECARS_LIVE`, task #267): incremented once when a VM or slab registration succeeds, decremented once by the matching owner
release, and read with a single relaxed load at the slab decision (an earlier estimate subtracted two independent relaxed diagnostic
totals, which is not a single snapshot; the counter is heuristic and no hot per-operation path reads it). A released span goes back to the OS with
`MADV_DONTNEED` through `aligned_vmem::try_decommit` (zero-fill on the next touch, one syscall, no pass over the span; a refused
advice falls back to a `memset`) and is kept on an intrusive free list, so the next take hands out the documented all-zero initial
state exactly like a fresh mapping. The pool needs Linux and turns itself off for the process when the kernel refuses the first
slab's huge-page advice (other targets, backends without real pages, kernels without THP). A sparse heap, which never has four
live sidecars — in one directory or across several — keeps private spans and never maps a slab.

History that shaped the final form: the first version zeroed the span with `memset` on release and was red in the perf-gate for
exactly one bench, `decomp_full_cycle_8x`, which became more than ten times more expensive in both rows (perf-gate run
`46573713080` on commit `81c04494`, job logs; Callgrind counts every iteration of the `rep stosb` that glibc uses for 40 KiB as one
instruction). Releasing by `MADV_DONTNEED` removed that cost.

## 2. Data

- Before: perf-gate run `46573720273` (`P256_perfgate_base_46573720273.log.gz`) on `main` at `b270adc8`.
- After: perf-gate run `46578051106` (`P256_perfgate_head_46578051106.log.gz`), commit `2892f7ee` of the pull request branch (the
  commits after it are `ci(evidence)` and report commits; the production source is the same).
- Function level: the Callgrind files of both runs for the three benches of section 4, both rows
  (`P256_callgrind_<row>_<side>_<bench>.out.gz`).
- Paired rotation: run `46579088490` of the measurement branch `p313-sidecar-paired-20261201` (not merged; the workflow file on
  top of `2892f7ee`): `P256_g1_sidecar_paired_46579088490_raw.jsonl.gz`, the two binaries' `sha256`
  (`P256_g1_sidecar_paired_46579088490_bin.sha256`) and the working-tree state of the base build
  (`P256_g1_sidecar_paired_46579088490_base_tree.txt`: the two changed source files as on `b270adc8`). Arms: `base` (before),
  `head` (slab pool), `ctl` (the base binary again: the noise floor), `mi` (mimalloc from the base binary); 12 repetitions of 6
  scenarios in rotated order, one process per run, judge `examples/g1_wild_judge`.
- Two earlier rotations on earlier heads of this pull request (runs `46573987184` and `46575528485`) pointed the same way; their
  data is not committed and they are not cited as evidence.

## 3. Instruction counts

The two production rows that decide the comparison with mimalloc:

<!-- GENERATED:summary -->
| quantity | before `b270adc` | slab pool `2892f7e` | change | mimalloc, same run |
|---|---:|---:|---|---:|
| production no-LTO, sefer cold_alloc_free_256x16b (Ir) | 29,918 | 29,950 | +32 (0.107% of 29,918) | 29,997 |
| production thin-LTO, sefer cold_alloc_free_256x16b (Ir) | 29,548 | 29,559 | +11 (0.037% of 29,548) | 29,996 |
<!-- /GENERATED:summary -->

All 106 gate benches of each row:

<!-- GENERATED:hist -->
Gate row thin-LTO, 106 benches, change of the instruction count per bench (slab pool minus before):

| change (Ir) | benches | examples |
|---|---:|---|
| -4 | 1 | `r19_prf01_joined_producer_same_word` |
| 0 | 33 | `alloc_zeroed_calloc_recycled_64k`, `alloc_zeroed_calloc_recycled_64k_prefix`, `alloc_zeroed_calloc_virgin_64k`, ... |
| +9 | 49 | `aligned_churn_640b_a128`, `alloc_clear_magazine_only_16b`, `alloc_clear_magazine_only_16b_prefix`, ... |
| +18 | 1 | `realloc_grow` |
| +24 | 6 | `large_alloc_free_cycle`, `realloc_large_equal_8mib_prefix`, `realloc_large_grow_6_to_8mib_prefix`, ... |
| +25 | 1 | `realloc_large_equal_8mib` |
| +27 | 2 | `multiseg_cold_256k`, `seg_cycle_decommit_256k` |
| +38 | 4 | `realloc_large_grow_6_to_8mib`, `realloc_large_shrink_8_to_3mib`, `realloc_large_shrink_8_to_4p5mib`, ... |
| +129 | 1 | `large_cache_free_slot_search_prefill_only` |
| +136 | 3 | `large_cache_payload_hit_only_4mib`, `large_cache_payload_prefill_only_4mib`, `large_cache_prefill_only_4mib` |
| +143 | 1 | `decomp_full_cycle_8x` |
| +152 | 1 | `large_cache_hit_only_4mib` |
| +257 | 1 | `large_cache_free_slot_search_cycle_only` |
| +624 | 1 | `large_cache_eviction_prefill_only_41x4mib` |
| +1,280 | 1 | `large_cache_eviction_hit_only_41x4mib` |

Gate row no-LTO, 106 benches, change of the instruction count per bench (slab pool minus before):

| change (Ir) | benches | examples |
|---|---:|---|
| 0 | 34 | `alloc_zeroed_calloc_recycled_64k`, `alloc_zeroed_calloc_recycled_64k_prefix`, `alloc_zeroed_calloc_virgin_64k`, ... |
| +31 | 69 | `aligned_churn_640b_a128`, `alloc_clear_magazine_only_16b`, `alloc_clear_magazine_only_16b_prefix`, ... |
| +93 | 2 | `multiseg_cold_256k`, `seg_cycle_decommit_256k` |
| +289 | 1 | `decomp_full_cycle_8x` |
<!-- /GENERATED:hist -->

The hot path per operation does not move: the difference of two benches that share a prefix, with the registration done in both,
is identical before and after (asserted by the script):

<!-- GENERATED:pairs -->
| row | difference of two benches that share a prefix | before | slab pool |
|---|---|---:|---:|
| thin-LTO | `alloc_magazine_hit_only_16b` minus `alloc_magazine_prefill_only_16b` (Ir) | 148 | 148 |
| thin-LTO | `dealloc_free_only_16b` minus `dealloc_prealloc_only_16b` (Ir) | 1,891 | 1,891 |
| no-LTO | `alloc_magazine_hit_only_16b` minus `alloc_magazine_prefill_only_16b` (Ir) | 148 | 148 |
| no-LTO | `dealloc_free_only_16b` minus `dealloc_prealloc_only_16b` (Ir) | 1,898 | 1,898 |
<!-- /GENERATED:pairs -->

The change is a constant per sidecar registration, not per operation: the free-count scaling benches `dealloc_free_only_16b_n1`
... `_n32` carry the same constant (asserted), and a bench that registers more segments carries a multiple of it.

## 4. Why the counts moved

<!-- GENERATED:functions -->
no-LTO gate `dealloc_free_only_16b_n1`: total 9,306 -> 9,337 (+31 Ir, these functions are the only ones that moved).

| function | exclusive Ir change | calls before | calls after |
|---|---:|---:|---:|
| `take_slab_span` | +22 | 0 | 1 |
| `allocate` | +9 | 1 | 1 |

thin-LTO gate `dealloc_free_only_16b_n1`: total 9,549 -> 9,558 (+9 Ir, these functions are the only ones that moved).

| function | exclusive Ir change | calls before | calls after |
|---|---:|---:|---:|
| `register_route` | +9 | 1 | 1 |

no-LTO gate `large_cache_hit_only_4mib`: total 19,551 -> 19,582 (+31 Ir, these functions are the only ones that moved).

| function | exclusive Ir change | calls before | calls after |
|---|---:|---:|---:|
| `take_slab_span` | +22 | 0 | 1 |
| `allocate` | +9 | 1 | 1 |

thin-LTO gate `large_cache_hit_only_4mib`: total 18,938 -> 19,090 (+152 Ir, these functions are the only ones that moved).

| function | exclusive Ir change | calls before | calls after |
|---|---:|---:|---:|
| `free_sidecar` | +135 | 0 | 9 |
| `register_route` | +44 | 10 | 10 |
| `RouteRegistration (Drop)::drop` | -27 | 9 | 9 |

no-LTO gate `decomp_full_cycle_8x`: total 33,852 -> 34,141 (+289 Ir, mechanism functions; the listed ones are asserted, others not).

| function | exclusive Ir change | calls before | calls after |
|---|---:|---:|---:|
| `take_slab_span` | +768 | 0 | 15 |
| `try_decommit` | +640 | 0 | 10 |
| `give_slab_span` | +430 | 0 | 10 |
| `reserve_aligned_raw` | -510 | 31 | 21 |
| `reserve_aligned` | -500 | 15 | 5 |
| `mmap` | -260 | 31 | 21 |
| `madvise` | +66 | 11 | 22 |
| `munmap` | -60 | 20 | 10 |

thin-LTO gate `decomp_full_cycle_8x`: total 30,866 -> 31,009 (+143 Ir, mechanism functions; the listed ones are asserted, others not).

| function | exclusive Ir change | calls before | calls after |
|---|---:|---:|---:|
| `free_sidecar` | +850 | 0 | 10 |
| `reserve_aligned_raw` | -500 | 31 | 21 |
| `register_route` | +417 | 15 | 15 |
| `mmap` | -260 | 31 | 21 |
| `release_reservation` | -250 | 20 | 10 |
| `madvise` | +66 | 11 | 22 |
| `munmap` | -60 | 20 | 10 |
<!-- /GENERATED:functions -->

Reading: in the no-LTO row the whole change of a one-registration bench is the new pool entry (`take_slab_span` returns at its
first check below the live threshold) plus the call in `SmallSidecar::allocate`. In the thin-LTO row the same check is inlined
into `register_route`. In thin-LTO the release path of `EntryHandle::free_sidecar` is no longer inlined into
`RouteRegistration::drop`; that outlined call is the added cost per released segment on the Large-object benches, and the
`decomp_full_cycle_8x` rows show the trade of the whole change: ten `mmap`/`munmap` pairs become `madvise` calls on a recycled
span, and that bench pays a small net increase of instructions for the page-fault saving of section 5.

## 5. Page faults and time

Page faults are counted by the kernel and reproduce across repetitions to a few units; the control arm (`ctl`, the base binary
again) shows that. Wall time is judged only where the interval of `head/base` excludes 1, and against the noise floor of the
`ctl/base` column.

<!-- GENERATED:faults -->
| scenario | page faults head / base / ctl / mi (median of 12) | change head - base | kernel_ms head / base / mi (mean of 12) | peak RSS MiB head / base / mi (median of 12) |
|---|---|---:|---|---|
| grow64 | 38,777 / 40,394 / 40,394 / 33,468 | -1,617 (-4.003% of 40,394) | 116.7 / 123.3 / 96.7 | 1302.3 / 1294.5 / 1161.8 |
| grow1k | 8,026 / 9,644 / 9,643 / 2,749 | -1,618 (-16.777% of 9,644) | 60.8 / 61.7 / 40.8 | 1182.1 / 1174.4 / 1041.9 |
| growmix | 11,661 / 13,801 / 13,801 / 6,492 | -2,140 (-15.506% of 13,801) | 70.8 / 72.5 / 48.3 | 1353.2 / 1344.0 / 1162.4 |
| regrow | 10,853 / 11,772 / 11,773 / 6,196 | -919 (-7.807% of 11,772) | 43.3 / 47.5 / 28.3 | 685.1 / 679.5 / 588.7 |
| wild | 9,366 / 9,494 / 9,497 / 778 | -128 (-1.348% of 9,494) | 22.5 / 20.8 / 11.7 | 113.0 / 111.3 / 420.8 |
| phase | 9,105 / 9,573 / 9,573 / 844 | -468 (-4.889% of 9,573) | 35.0 / 36.7 / 20.0 | 310.3 / 307.5 / 546.7 |
<!-- /GENERATED:faults -->

<!-- GENERATED:paired -->
| scenario | head/base | ctl/base (noise floor) | base/mi | head/mi | head faster than base in | interval of head/base |
|---|---|---|---|---|---:|---|
| grow64 | 0.982 (0.974-0.991) | 1.009 (0.991-1.027) | 1.214 (1.201-1.227) | 1.193 (1.180-1.206) | 11/12 | interval below 1 |
| grow1k | 0.971 (0.961-0.981) | 1.003 (0.997-1.010) | 1.240 (1.225-1.255) | 1.204 (1.190-1.218) | 11/12 | interval below 1 |
| growmix | 1.006 (0.971-1.042) | 0.987 (0.960-1.015) | 1.256 (1.221-1.292) | 1.263 (1.204-1.326) | 10/12 | interval contains 1 |
| regrow | 0.979 (0.970-0.989) | 1.017 (0.970-1.065) | 1.214 (1.196-1.232) | 1.189 (1.171-1.208) | 11/12 | interval below 1 |
| wild | 0.983 (0.963-1.002) | 0.992 (0.971-1.014) | 1.346 (1.307-1.387) | 1.323 (1.294-1.352) | 9/12 | interval contains 1 |
| phase | 0.990 (0.972-1.008) | 1.002 (0.972-1.034) | 1.151 (1.131-1.171) | 1.139 (1.124-1.154) | 8/12 | interval contains 1 |
<!-- /GENERATED:paired -->

## 6. Verdicts and limits

1. Mechanism: the slab path takes fewer page faults than the base in every scenario (asserted, at least 100 fewer), the control arm
   does not differ (asserted), and the `decomp_full_cycle_8x` call counts show the path replacing `mmap`/`munmap` pairs by
   `madvise` calls. The exact slab count is asserted on CI by `dense_heap_sidecars_come_from_the_slab_and_recycle_zeroed`
   (`tests/p223_small_sidecar_zero_free_backing.rs`), which also pins the all-zero state of a recycled span.
2. Time: the intervals of `head/base` that exclude 1 are the only wall-clock claim; a scenario whose interval contains 1 shows no
   established difference, whatever its point estimate. The gain, where established, is small next to the gap to mimalloc: every
   `head/mi` ratio stays above 1, so this lever does not close the growth gap on its own.
3. Memory: sidecar spans now live in 2 MiB huge-page slabs, so the peak RSS of the dense scenarios rises by the amount in the
   table (the slab is faulted a huge page at a time); sparse heaps are unchanged.
4. Instructions: a constant per sidecar registration (the table of section 3), none per operation; the production comparison rows
   stay below mimalloc's.
5. Not covered: Windows and macOS keep private spans (the pool is off there); a kernel with THP disabled turns the pool off after
   the first refused advice; the wall-clock result comes from one hosted VM and 12 repetitions.

## 7. Reproduction

- `node scripts/p256_sidecar_slab_report.mjs --check` regenerates every table from the committed data and fails on any difference
  or on any broken assertion (identities of the runs, 106 benches per row, op-sequence equality across arms, Callgrind totals equal
  to the logged Ir).
- The perf-gate runs are `workflow_dispatch` runs of `perf-gate` on `main` and on the branch; the rotation is the workflow
  `g1-leafpool-paired.yml` of the measurement branch.
