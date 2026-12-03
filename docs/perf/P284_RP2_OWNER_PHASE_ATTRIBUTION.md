# P284 — RP2 owner phase attribution: instructions, time per instruction and transparent huge pages

`bench` — measurement only. This report changes no code, no default and no feature. It attributes the remaining gap of the RP2 owner
phase (the owner re-allocates the blocks that three other threads freed) between clean Sefer on `main` at `2e5c44ef` (adaptive pool in
`production`, `huge_page_after_segments` 1) and mimalloc, after the first measurement of `docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md`
(§6 of that report asks for exactly this: the instructions of the owner phase by function).

## 0. Verdict

1. **In the 64-byte cells Sefer executes 1.25–1.34 times the instructions of mimalloc in the owner phase, and all of the excess is in the
   refill path.** Instructions per block: 200.63 / 215.47 / 216.77 for Sefer against 161.09 / 161.17 / 161.18 for mimalloc at 4×64 / 16×64 /
   64×64 (§3). At 16×64 the loop itself (harness plus the inlined allocation entry) costs Sefer 74.00 Ir per block and mimalloc 133.94
   (54.00 harness plus 79.94 malloc fast path); everything Sefer does outside the loop is 139.37 Ir per block in five roles against 25.64
   for mimalloc's page find / extend / collect.
2. **Instructions explain only part of the time.** In the three 64-byte cells the owner phase of Sefer takes 1.87–2.06 times mimalloc's
   (ratio of medians, §6); the instruction ratio is 1.25–1.34 and the time per instruction is 1.39–1.66 times mimalloc's.
3. **At 16×1024 the instruction count is not the explanation at all.** Sefer executes 0.61 times mimalloc's instructions (257.06 against
   423.78 Ir per block, because mimalloc spends 286.69 Ir per block in page management there) and still needs 2.33 times the time: 3.84 times
   mimalloc's time per instruction (§6).
4. **Transparent huge pages are not the cause.** With THP disabled for the process the owner phase of Sefer stays 1.40–1.87 times mimalloc's
   (1.70 / 1.87 / 1.40 / 1.74 against 1.90 / 2.05 / 2.26 / 1.94 with the machine default, §5), and the minor-fault counts of the phase
   with the machine default are mimalloc's within 1.1% in every cell (466 against 461 at 4×64, §5).
5. **A cache simulation with a 32 MiB last-level cache shows about one more miss per block for Sefer.** With the last-level cache set to
   32 MiB (run 4, §4b), Sefer takes 1.05 / 1.50 / 1.51 / 1.84 times mimalloc's last-level misses per block at 4×64 / 16×64 / 16×1024 /
   64×64 (the working set of 4×64 is 14 MiB and fits; the others are 58–230 MiB). At 16×64 and 16×1024 Sefer's two drain functions take
   `drain_segment_sidecar` 1.07 and 0.94 and `try_drain_freelist_batch` 0.96 and 0.91 misses per block, about as many as mimalloc's page
   free-list extension (`mi_page_free_list_extend`, 1.97 and 1.79); the difference is the harness loop, which misses 1.25 times per block on
   Sefer's blocks and 0.25 on mimalloc's, consistent with mimalloc's list building having brought each block's line into the cache and
   Sefer's drains not having. First-level misses are 1.42–1.86 times mimalloc's (§4b).
6. **What stays open:** how many nanoseconds the extra misses cost. A hosted runner has no hardware counters, the user / system split of
   `getrusage` is not phase-local, and a simulation counts misses, not stalls. §8 names what would close it.
7. **Lever reading (no code is claimed).** The three roles that scale with the blocks of a wholly freed segment — sidecar drain, free-list
   drain and segment discovery — are 91.58 of 215.47 Ir per block at 16×64 (42.5%) and 115.96 of 257.06 at 16×1024 (45.1%). RP2(b), a bulk
   path for a segment that is empty at drain time, is the only lever that addresses them; RP2(d) (portioned service) changes the longest
   call, not the throughput of the phase. §8 states the acceptance rule for a prototype of (b).

## 1. What was measured

Four manual runs on measurement branch `p284-rp2-owner-ir-20261203` (never merged; its three commits are in `measurement_branch.patch`),
base `main` at `2e5c44ef50b9695ae92f5b3c80bed10caa65a947`. The judge is `examples/rp2_owner_phase_judge.rs` of PR 376, `total` mode, the
same four cells as P281 (S segments × block size: 4×64, 16×64, 64×64, 16×1024; occupancy 9/10), arms: clean Sefer (`--features production`) and
mimalloc (`--cfg rp2_mimalloc`). The judge was changed on the branch in two ways only: `owner_alloc_timed` is `#[inline(never)]` (so that
Valgrind can toggle collection on it), and in run 3 a stderr line around the owner phase plus the environment switch `RP2_THP_OFF` (the judge of run 4 is the one of run 3).

| run | id | measurement commit (tree) | machine | what |
|---|---|---|---|---|
| 1 | 47198219210 | `28f3aea8` (`822b97bd`) | AMD EPYC 7763, 4 vCPU, Azure, kernel 7.0.0-1020-azure | Callgrind, collection only in `owner_alloc_timed`; 4 cells × 2 arms × 3 repetitions |
| 2 | 47199889654 | `bff201e4` (`1b52012c`) | same model, same VM family | Callgrind with `--cache-sim=yes --collect-systime=nsec`; 4 cells × 2 arms × 2 repetitions |
| 3 | 47202836563 | `38fc2960` (`7e018be2`) | Intel Xeon 6975P-C, 4 vCPU, AWS, kernel 7.0.0-1018-aws | native, four labelled arms (Sefer and mimalloc, THP default and THP off), 4 cells × 9 repetitions, 144 processes, launch order rotated, one seed per repetition shared by the arms |
| 4 | 47206098750 | `7df44e70` (`6394060a`) | Intel Xeon 6973P-C, 4 vCPU, Azure, kernel 7.0.0-1020-azure | Callgrind with `--cache-sim=yes --LL=33554432,16,64` (a 32 MiB last-level cache); 4 cells × 2 arms × 2 repetitions |

Run 4 was added after the first version of this report (§4b). Binary identities are in `bin.sha256` of each directory; the clean Sefer binary of runs 1 and 2 is the same file (identical hash).
`identity.json` carries the machine records, tool versions and the commit and tree of every run.

## 2. Method and its limits

1. **Collected region.** `valgrind --tool=callgrind --collect-atstart=no --toggle-collect='*owner_alloc_timed*'`: only the owner
   re-allocation loop and its callees are counted. The fill, the producer wave, the timing and the checksum code of the harness are
   outside. The harness loop itself is inside (it is part of `owner_alloc_timed`), identical for both arms.
2. **Roles.** A function is assigned to a role by its name (`callgrind_report.mjs`, tables `GROUPS`); the roles of a run sum to the listed
   total, asserted by the script. The annotate threshold leaves a tail below 1% unlisted (coverage is printed above the tables).
3. **Determinism.** Instruction counts are identical across the repetitions of a cell (the script asserts a spread below 1%); the 64×64
   Sefer count differs by 1.4% (3.09 of 216.77 Ir per block) between runs 1 and 2 (216.77 against 219.86); every other count differs by at most
   0.15 Ir per block (mimalloc at 4×64, 161.09 against 161.24).
4. **Run 3 is native wall time.** Paired ratios are geometric means of the per-repetition ratios of `owner_phase_total_ns` with a 95% t
   interval on the logs (8 degrees of freedom); medians are upper-middle medians. The user / system CPU split of `getrusage` is listed but
   not used: on a kernel with tick-based accounting the split between the two is sampled per tick (`CLK_TCK` 100 on this machine) and is not
   phase-local.
5. **Two machines.** Instructions come from the AMD runners (run 1), times from the Intel runner (run 3). Instruction counts do not depend
   on the machine, times do; the time-per-instruction figures of §6 therefore combine two runs of the same cells and seeds and are derived
   figures, not counter readings. Ratios between the arms are read only inside one run.
6. **The simulated cache is a model, and its parameters differ between runs.** Callgrind models a first-level data cache and a last-level
   cache; it has no second level. Run 2 (AMD host) used the host-detected parameters: first level 32 KiB, 8-way, last level 268,435,456 B,
   direct-mapped (per the header of its listings), far larger than the VM's 32 MiB of L3, so its last-level misses are first-touch misses.
   Run 4 (Intel host) set the last level to 32 MiB, 16-way, 64 B lines, and used the host-detected first level (48 KiB, 12-way per its
   headers). The 32 MiB is a modelling choice smaller than the working set of 16×64 and larger cells, not the cache of the machine that ran
   it (that host reports an L3 of 480 MiB) nor of the machine that timed it (run 3).
7. **Syscall columns of run 2 are not interpreted.** They were recorded under Valgrind, which changes how both allocators obtain memory; no
   native syscall trace exists for the owner phase.
8. **No hardware counters.** Hosted runners expose no PMU. Nothing in this report is a cycle, branch or TLB measurement.

## 3. Instructions of the owner phase (run 1)

Per block of the phase, by role and in total. Sefer roles follow the functions of `AllocCore` and `HeapCore`; mimalloc has three roles.

### Instruction counts (Ir) of the owner phase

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

## 4. Cache simulation (run 2)

The same collected region under `--cache-sim=yes`. Misses are per block. The last two tables list the functions with the most simulated last-level misses; the syscall columns are recorded and not interpreted (§2.7).

### Cache simulation and syscall time of the owner phase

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

## 4b. Cache simulation with a 32 MiB last-level cache (run 4)

The recipe of §4 with `--LL=33554432,16,64` and without syscall collection (§2.6 for the parameters and what they are not). The same four cells, arms and judge; the instruction tables repeat §3 and are listed for completeness.

### Cache simulation and syscall time of the owner phase

Collected region: `owner_alloc_timed` and its callees only (`--toggle-collect`). Per block = per block re-allocated by the owner (`blocks_total` of the judge record). Median of the repetitions, range in brackets.

The listed functions cover 100.00% to 100.00% of the collected Ir of a run; the rest is the tail below the annotate threshold and is not in the role rows (their shares are of the total).

| cell | blocks | Sefer Ir/block | mimalloc Ir/block | Sefer / mimalloc |
|---|---:|---:|---:|---:|
| 4x64 | 235928 | 200.63 [200.63; 200.63] | 161.09 [161.09; 161.09] | 1.25 |
| 16x64 | 943712 | 215.47 [215.47; 215.47] | 161.17 [161.17; 161.17] | 1.34 |
| 16x1024 | 58976 | 257.06 [257.06; 257.06] | 423.78 [423.78; 423.78] | 0.61 |
| 64x64 | 3774848 | 216.77 [216.77; 216.77] | 161.18 [161.18; 161.18] | 1.34 |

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
| page find / extend / collect (everything else in the allocator) | 27.15 | 16.9% |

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
| page find / extend / collect (everything else in the allocator) | 27.24 | 16.9% |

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
| harness loop + inlined alloc fast path | 74.00 | 34.1% |
| sidecar drain (drain_segment_sidecar) | 36.50 | 16.8% |
| free-list drain (try_drain_freelist_batch) | 26.68 | 12.3% |
| segment discovery (find_segment_with_free, cursor, directory, ingress) | 30.45 | 14.0% |
| carve (try_carve_batch, class leaves) | 23.82 | 11.0% |
| refill glue (refill_magazine_*, large rescue, large ingress) | 24.87 | 11.5% |
| other | 0.45 | 0.2% |

**64x64, mimalloc: Ir per block by role (median of 2)**

| role | Ir/block | share of the collected Ir (Ir / total Ir) |
|---|---:|---:|
| harness loop | 54.00 | 33.5% |
| malloc fast path (mi_malloc_aligned, mi_theap_malloc_aligned, _mi_page_malloc_zero) | 79.94 | 49.6% |
| page find / extend / collect (everything else in the allocator) | 27.24 | 16.9% |

| cell | arm | D1 read+write misses/block | LL read+write misses/block |
|---|---|---:|---:|
| 4x64 | Sefer | 3.39 | 1.32 |
| 4x64 | mimalloc | 2.39 | 1.25 |
| 16x64 | Sefer | 4.10 | 3.34 |
| 16x64 | mimalloc | 2.38 | 2.23 |
| 16x1024 | Sefer | 4.20 | 3.14 |
| 16x1024 | mimalloc | 2.47 | 2.08 |
| 64x64 | Sefer | 4.42 | 4.16 |
| 64x64 | mimalloc | 2.38 | 2.25 |

| cell | Sefer / mimalloc D1 misses per block | Sefer / mimalloc LL misses per block |
|---|---:|---:|
| 4x64 | 1.42 | 1.05 |
| 16x64 | 1.72 | 1.50 |
| 16x1024 | 1.70 | 1.51 |
| 64x64 | 1.86 | 1.84 |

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
| `mi_bitmap_setN` | 0.00 | 0.01 | 0.31 | 0 |
| `__mi_stat_increase` | 0.00 | 0.01 | 0.08 | 0 |
| `sysmalloc_mmap` | 0.00 | 0.00 | 0.00 | 0 |
| `_mi_theap_collect_retired` | 0.00 | 0.00 | 0.06 | 0 |

**16x64, Sefer: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 1.25 | 1.25 | 74.00 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_segment_sidecar` | 1.07 | 1.07 | 36.50 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_drain_freelist_batch` | 0.96 | 1.00 | 26.65 | 0 |
| `<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves>::promote` | 0.06 | 0.07 | 0.94 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` | 0.00 | 0.01 | 22.88 | 0 |
| `_int_malloc` | 0.00 | 0.00 | 0.01 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::reserve_small_segment_impl` | 0.00 | 0.00 | 0.00 | 0 |
| `__memset_avx2_unaligned_erms` | 0.00 | 0.00 | 0.00 | 0 |

**16x64, mimalloc: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `mi_page_free_list_extend` | 1.97 | 2.00 | 10.52 | 0 |
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 0.25 | 0.25 | 54.00 | 0 |
| `mi_arenas_page_alloc_fresh` | 0.00 | 0.01 | 0.30 | 0 |
| `mi_page_map_set_range_prim` | 0.00 | 0.01 | 0.10 | 0 |
| `mi_stats_add.part.0` | 0.00 | 0.00 | 0.00 | 0 |
| `mi_theap_collect_ex` | 0.00 | 0.00 | 0.00 | 0 |
| `_mi_stats_merge_into` | 0.00 | 0.00 | 0.00 | 0 |
| `mi_bitmap_setN` | 0.00 | 0.01 | 0.31 | 0 |

**16x1024, Sefer: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 1.25 | 1.25 | 74.00 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_segment_sidecar` | 0.94 | 1.16 | 61.03 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_drain_freelist_batch` | 0.91 | 1.00 | 26.66 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` | 0.03 | 0.03 | 40.36 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::reserve_small_segment_impl` | 0.00 | 0.00 | 0.02 | 0 |
| `__memset_avx2_unaligned_erms` | 0.00 | 0.00 | 0.01 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` | 0.00 | 0.70 | 25.50 | 0 |
| `_int_malloc` | 0.00 | 0.00 | 0.10 | 0 |

**16x1024, mimalloc: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `mi_page_free_list_extend` | 1.79 | 2.00 | 18.47 | 0 |
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 0.25 | 0.25 | 54.00 | 0 |
| `mi_arenas_page_alloc_fresh` | 0.03 | 0.05 | 4.81 | 0 |
| `mi_page_map_set_range_prim` | 0.00 | 0.04 | 1.60 | 0 |
| `mi_stats_add.part.0` | 0.00 | 0.00 | 0.04 | 0 |
| `_mi_page_free_collect` | 0.00 | 0.00 | 22.95 | 0 |
| `_mi_stats_merge_into` | 0.00 | 0.00 | 0.02 | 0 |
| `mi_theap_collect_ex` | 0.00 | 0.00 | 0.02 | 0 |

**64x64, Sefer: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 1.25 | 1.25 | 74.00 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_segment_sidecar` | 1.07 | 1.07 | 36.50 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_drain_freelist_batch` | 0.99 | 1.00 | 26.68 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` | 0.78 | 0.97 | 26.85 | 0 |
| `<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves>::promote` | 0.06 | 0.07 | 0.94 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` | 0.00 | 0.01 | 22.88 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::release_or_pool_empty_segment` | 0.00 | 0.00 | 0.02 | 0 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::reserve_small_segment_impl` | 0.00 | 0.00 | 0.00 | 0 |

**64x64, mimalloc: functions by LL misses per block (top 8)**

| function | LL misses/block | D1 misses/block | Ir/block | syscall time (ns) |
|---|---:|---:|---:|---:|
| `mi_page_free_list_extend` | 2.00 | 2.00 | 10.53 | 0 |
| `rp2_owner_phase_judge::owner_alloc_timed::<false>` | 0.25 | 0.25 | 54.00 | 0 |
| `mi_arenas_page_alloc_fresh` | 0.00 | 0.01 | 0.30 | 0 |
| `_mi_page_free_collect` | 0.00 | 0.00 | 1.44 | 0 |
| `mi_page_map_set_range_prim` | 0.00 | 0.01 | 0.10 | 0 |
| `mi_stats_add.part.0` | 0.00 | 0.00 | 0.00 | 0 |
| `mi_theap_collect_ex` | 0.00 | 0.00 | 0.00 | 0 |
| `_mi_stats_merge_into` | 0.00 | 0.00 | 0.00 | 0 |

## 5. Transparent huge pages and the fault count (run 3)

Native owner phase, four labelled arms. The arms `sefer_off` and `mi_off` call `prctl(PR_SET_THP_DISABLE)` before anything is allocated.

## Owner phase with and without THP (9 repetitions per cell and label, 144 processes)

### Paired ratios of the owner phase wall time (geometric mean of per-repetition ratios, 95% t interval on the logs)

| cell | Sefer / mimalloc (THP default) | Sefer / mimalloc (THP off) | Sefer THP default / THP off | mimalloc THP default / THP off |
|---|---:|---:|---:|---:|
| total_S4_B64 | 1.90 [1.64; 2.20] | 1.70 [1.44; 2.01] | 0.97 [0.91; 1.03] | 0.87 [0.68; 1.11] |
| total_S16_B64 | 2.05 [1.95; 2.16] | 1.87 [1.80; 1.96] | 0.89 [0.84; 0.93] | 0.81 [0.78; 0.84] |
| total_S16_B1024 | 2.26 [1.99; 2.57] | 1.40 [1.29; 1.52] | 0.83 [0.71; 0.96] | 0.51 [0.48; 0.55] |
| total_S64_B64 | 1.94 [1.82; 2.06] | 1.74 [1.64; 1.84] | 1.02 [0.97; 1.08] | 0.92 [0.86; 0.98] |

### Medians per label (upper-middle median over repetitions)

| cell | label | owner phase (ms) | user CPU (ms) | system CPU (ms) | minor faults | AnonHugePages before (MiB) | AnonHugePages after (MiB) |
|---|---|---:|---:|---:|---:|---:|---:|
| total_S4_B64 | sefer | 3.63 | 2.9 | 0.8 | 466 | 14.0 | 14.0 |
| total_S4_B64 | mi | 1.76 | 1.0 | 1.0 | 461 | 18.0 | 18.0 |
| total_S4_B64 | sefer_off | 3.67 | 3.0 | 0.9 | 466 | 0.0 | 0.0 |
| total_S4_B64 | mi_off | 1.99 | 1.9 | 0.6 | 466 | 4.0 | 4.0 |
| total_S16_B64 | sefer | 17.05 | 13.4 | 3.8 | 1860 | 62.0 | 62.0 |
| total_S16_B64 | mi | 8.29 | 6.4 | 2.0 | 1845 | 62.0 | 64.0 |
| total_S16_B64 | sefer_off | 19.27 | 17.4 | 2.1 | 1860 | 0.0 | 0.0 |
| total_S16_B64 | mi_off | 10.16 | 6.4 | 4.9 | 2871 | 4.0 | 4.0 |
| total_S16_B1024 | sefer | 3.19 | 3.0 | 0.0 | 116 | 58.0 | 58.0 |
| total_S16_B1024 | mi | 1.37 | 0.9 | 0.6 | 117 | 62.0 | 64.0 |
| total_S16_B1024 | sefer_off | 3.65 | 4.2 | 0.6 | 116 | 0.0 | 0.0 |
| total_S16_B1024 | mi_off | 2.68 | 2.0 | 1.2 | 1160 | 4.0 | 4.0 |
| total_S64_B64 | sefer | 72.62 | 65.3 | 9.0 | 7417 | 260.0 | 260.0 |
| total_S64_B64 | mi | 38.75 | 27.6 | 12.2 | 7385 | 234.0 | 256.0 |
| total_S64_B64 | sefer_off | 72.40 | 61.4 | 13.0 | 7437 | 0.0 | 0.0 |
| total_S64_B64 | mi_off | 41.36 | 28.0 | 15.8 | 13274 | 4.0 | 4.0 |

User and system CPU are `getrusage(RUSAGE_SELF)` differences around the owner phase. Their sum follows the phase time; on a kernel with tick-based accounting (the machine record of the run lists `CLK_TCK`) the split between the two is sampled per tick and is not a phase-local measurement. The split is listed for completeness and is not used for any conclusion of the report.

## 6. Time per instruction

### Time per instruction of the owner phase

Ir per block: Callgrind run (`--toggle-collect` on the owner loop). Time: native run, labels `sefer` / `mi` (machine-default THP), upper-middle median of the repetitions. Same cells and seeds, different processes: the ratio below is a derived figure, not a counter reading.

| cell | blocks | Sefer Ir | mimalloc Ir | Ir ratio | Sefer time (ms) | mimalloc time (ms) | time ratio | Sefer ns/Ir | mimalloc ns/Ir | ns/Ir ratio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4x64 | 235928 | 47.3 M | 38.0 M | 1.25 | 3.63 | 1.76 | 2.06 | 0.0767 | 0.0463 | 1.66 |
| 16x64 | 943712 | 203.3 M | 152.1 M | 1.34 | 17.05 | 8.29 | 2.06 | 0.0839 | 0.0545 | 1.54 |
| 64x64 | 3774848 | 818.3 M | 608.4 M | 1.34 | 72.62 | 38.75 | 1.87 | 0.0887 | 0.0637 | 1.39 |
| 16x1024 | 58976 | 15.2 M | 25.0 M | 0.61 | 3.19 | 1.37 | 2.33 | 0.2104 | 0.0549 | 3.84 |

## 7. Reading

1. **The refill path is where the instructions go.** Sefer's allocation hit path is cheaper than mimalloc's (74.00 against 133.94 Ir per
   block at 16×64 including the harness loop of both). The whole excess sits in the work done when the magazine is empty: draining the
   segment sidecar (36.25 Ir per block), draining the free list (26.28), discovering the next segment (29.05), carving (23.19) and the
   refill glue (24.60), together 139.37 against mimalloc's 25.64 for the same job. At 16×1024 the sidecar drain grows to 61.01 and carving to
   40.05 Ir per block, while mimalloc's page management grows to 286.69; the two meet at a total in which Sefer is lower.
2. **The time per instruction is the second factor and the larger one at 1 KiB.** The identity `time ratio = Ir ratio × (ns per Ir ratio)`
   holds in §6 by construction. At 16×64 it reads 2.06 = 1.34 × 1.54; at 16×1024 it reads 2.33 = 0.61 × 3.84.
3. **The extra time is not huge-page behaviour and not a different number of page faults.** §5: the ratio to mimalloc persists with THP
   disabled, and the fault count of the phase equals mimalloc's with the machine default. Sefer itself is faster with THP at 16×64
   (0.89 [0.84; 0.93] of its THP-off time) and at 16×1024 (0.83 [0.71; 0.96]) and unchanged at 4×64 and 64×64 (intervals contain 1);
   mimalloc gains more from THP at 16×1024 (0.51 [0.48; 0.55]) than Sefer does.
4. **A candidate for the extra time, not a finding.** The simulated first-level misses per block are 3.42–4.58 for Sefer and 2.38–2.55
   for mimalloc (§4), i.e. about two more lines per block fetched from the second level or beyond. With a 32 MiB last-level cache (§4b)
   the extra last-level misses are about one per block at 16×64 and 16×1024 (3.34 against 2.23 and 3.14 against 2.08). Sefer's two drain
   functions take about one miss per block each, and mimalloc takes about two per block in `mi_page_free_list_extend`, where it links the
   blocks of a fresh page; the difference is in the harness loop, which misses 1.25 per block on Sefer's blocks and 0.25 on mimalloc's. The
   reading consistent with this is that mimalloc's list building has already fetched each block's line when the loop touches it, while
   Sefer's drains walk other memory (sidecar words, class codes) and leave the block line cold. A bulk path that did not walk that memory
   would remove the drains' misses (1.07 + 0.96 per block at 16×64) but not the loop's. Sefer's extra time per block at 16×64 is
   (17.05 − 8.29) ms over 943,712 blocks, 9.3 ns; two exposed second-level latencies are of that order. At 16×1024 the extra time per block
   is (3.19 − 1.37) ms over 58,976 blocks, 30.9 ns for the same two lines, so there the lines must come from further away (the 58 MiB of
   blocks exceed the 32 MiB last-level cache of the model of §4b). Neither time statement is attributed to a function: a simulation counts misses, not stalls, and no counter exists in this report.
5. **Why the 1 KiB cell differs from the 64-byte cells.** Not instructions (0.61), not faults (116 against 117), not THP. The roles that
   grow at 1 KiB in Sefer are the sidecar drain (61.01 against 36.25 Ir per block) and carving (40.05 against 23.19); they read and write
   metadata of blocks that other threads freed and last touched. This is a reading to be tested by §8's measurement, not a finding.

## 8. Levers

1. **RP2(b), a bulk path for a segment that is wholly free when the owner drains it: the only lever of the two that can move the owner
   phase's throughput.** It targets the three roles that scale with the blocks of a wholly freed segment: 91.58 of 215.47 Ir per block at
   16×64 (42.5%) and 115.96 of 257.06 at 16×1024 (45.1%). Without them Sefer would execute 123.89 Ir per block at 16×64 against mimalloc's
   161.17, so an instruction-parity prototype is within reach on this shape; whether the time per instruction follows (the walks are the
   cache-cold part) is exactly what §7.4 cannot say.
2. **Proposed acceptance rule for a prototype of (b)** (card 147 asks for the magnitude rule on this shape and on growth, larson, mstress and the cross-thread cells with an activation oracle; the specifics below are this report's proposal, with its numbers as the baseline): the instructions of the
   owner phase per block at or below mimalloc's on 4×64, 16×64 and 64×64 with an activation oracle that the bulk path was taken; the owner
   phase ratio on this judge beyond the pass spread of P281; no regression on growth (G1), larson, mstress and the cross-thread cells; a
   perf-gate on both rows. A bulk path that is taken only when every block of the segment is free must be shown to be reached by the
   shapes it is meant for and to stay out of the hot path (the allocation hit path is already cheaper than mimalloc's).
3. **RP2(d), portioned service of the notifications, is not a throughput lever.** It bounds the longest call (P281 §4.4, 28–108 times
   mimalloc's); this report finds the total of the phase user-bound per block, so (d) stays deferred until a target for the longest call
   is decided.
4. **What would close §7.4 and §7.5** is a counter run of the owner phase (cycles, stalled cycles, last-level and TLB misses) on a machine
   with hardware counters, or a prototype of (b) measured natively: the simulation of §4b shows the two drain functions walking about one
   cache line of other memory per block each, and a bulk path that does not walk the blocks of a wholly free segment removes both walks at
   once. The prototype is the cheaper step and is recorded as the next trigger of card 147.

## 9. What this report does not claim

- No speedup, no default and no code change. The numbers describe `main` at `2e5c44ef` only.
- No function-level attribution of time: Valgrind counts instructions and simulated misses, not cycles or stalls.
- The ratio to mimalloc in run 3 (1.90–2.26 with the machine default) differs from P281 §4 (1.37–3.56 after both PRs): other machine and
  other build of the mimalloc arm; ratios are compared only inside one run.
- Windows and resident set size are not measured. The syscall columns of run 2 are recorded and not interpreted.
- `AnonHugePages` of the THP-off mimalloc arm stays at 4.0 MiB in every cell, that of the THP-off Sefer arm at 0.0: some mimalloc
  memory stays THP-backed after the switch (cause not investigated); the paired THP-off comparison is read with that in mind.

## 10. Reproduction

Everything below runs without a compiler; the raw data are in this directory.

```text
node docs/perf/p284/callgrind_report.mjs docs/perf/p284/ir <out>        # §3
node docs/perf/p284/callgrind_report.mjs docs/perf/p284/cachesim <out>   # §4
node docs/perf/p284/thp_report.mjs docs/perf/p284/thp/raw.jsonl <out>    # §5
node docs/perf/p284/time_per_ir.mjs <ir out>/summary.csv docs/perf/p284/thp/raw.jsonl <out>   # §6
node docs/perf/p284/verify_report.mjs   # regenerates all of the above and checks every table row of this document and of generated/
```

The runs themselves: `git apply` is not needed; `measurement_branch.patch` lists the three commits (judge change and the workflow of
each run, which replaces the contents of the `g1-leafpool-paired.yml` slot on a measurement branch only). Dispatch the workflow on a
branch carrying that commit with `gh workflow run g1-leafpool-paired --ref <branch>`.

Raw data: `ir/` and `cachesim/` hold, per run, the Callgrind output (`*.out.gz`, home and toolchain paths replaced), the annotated listing
(`*.fn.txt.gz`), the judge record (`*.json`) and Valgrind's stderr (`*.err`); `thp/raw.jsonl` holds one record per process.
Summary: `docs/perf/P284_RP2_OWNER_PHASE_ATTRIBUTION_summary.csv` (instructions, time and time per instruction per cell).
