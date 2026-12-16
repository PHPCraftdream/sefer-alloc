# P592 Callgrind cache-simulation results

<!-- P592-GENERATED-START -->
## Recorded runs (both attempts of the same matrix slot)

- **first activation — cache simulation OFF, branch simulation OFF (superseded, archived as evidence)** — GitHub Actions run `49661249197`, slot commit `df8ea30eff6ef1d6015d5a2e9aedbbdb57baaed4`, tree `e345690ac76ff46021ecbc0811fd772100b4bed5` (throwaway carrier commit whose git parent is the source baseline head actually measured, `431515103ab1af8c6d8762543306e87f99afc97d`, merge of PR #565; immutable full source identity is the slot commit + slot tree above; main had advanced to `d45135258b63f7ff00d562d1a1b97bd4ad31876a` at report time but was NOT what the slot was measured on).
  Host: `x86_64-unknown-linux-gnu` (Intel(R) Xeon(R) 6973P-C), kernel `Linux runnervm5g69j 7.0.0-1020-azure #21-Ubuntu SMP PREEMPT Tue Oct 27 22:34:38 UTC 2026 x86_64 GNU/Linux`; valgrind-3.26.0; toolchain `rustc 1.100.1 (20ddd0171 2026-11-25)`, build `features=production profile=release debug=line-tables-only`. profile header verifies simulation off: `events: Ir` (Ir only, no cache or branch counters, no per-slot `events.tsv`).
- **second activation — cache simulation ON and branch simulation ON (primary, all tables below)** — GitHub Actions run `49662576270`, slot commit `a2b3a010a89bf1532f4ef8d9e517469bc276fe02`, tree `4729dc3e9414ce56079274c6614d3491dcd00d5f` (throwaway carrier commit whose git parent is the source baseline head actually measured, `431515103ab1af8c6d8762543306e87f99afc97d`, merge of PR #565; immutable full source identity is the slot commit + slot tree above; main had advanced to `d45135258b63f7ff00d562d1a1b97bd4ad31876a` at report time but was NOT what the slot was measured on).
  Host: `x86_64-unknown-linux-gnu` (Intel(R) Xeon(R) 6975P-C), kernel `Linux ip-10-0-137-34 7.0.0-1018-aws #19-Ubuntu SMP PREEMPT Tue Nov 10 20:30:58 UTC 2026 x86_64 GNU/Linux`; valgrind-3.26.0; toolchain `rustc 1.100.1 (20ddd0171 2026-11-25)`, build `features=production profile=release debug=line-tables-only`. profile headers verify both simulations on: `events: Ir Dr Dw I1mr D1mr D1mw ILmr DLmr DLmw Bc Bcm Bi Bim`, per-slot `summary:` lines mirrored in the archived `events.tsv`.

The two activations differ in TWO configuration facts at once: each ran on its own hosted runner AND the simulation mode changed between them (cache and branch simulation OFF in run 49661249197, ON in run 49662576270). The measured `ns_per_op` differs between them, but because both factors changed together the difference cannot be attributed to either one; their simulated **Ir** counts on grow64-1-sefer match to within 27,297/4,137,804,173 = 0.0007% (difference 27,297 / 4,137,804,173 = 0.0007%; see the cross-attempt check below). This numeric agreement is an observation about these two activations only — it does NOT establish that Ir counts are runner-independent in general, and it is the ONLY cross-runner event comparison possible here: run 49661249197 ran with cache and branch simulation off and has no cache or branch events (in particular no `DLmr`), so no cache-miss count may be compared across the two runners.

- Archive: `docs/perf/p592_callgrind/results/p592-callgrind-49661249197-49662576270.tar.gz`, 1,543,459 bytes, sha256 `620240d6c99412e06e6551989b70eb65f2248ec3a705b1f91aa6d32da3e7f1e0`; manifest `docs/perf/p592_callgrind/results/manifest.sha256.json` records run id, slot commit, slot tree, source baseline, host triple/CPU model, kernel, valgrind version, rustc and build for BOTH runs, plus the sha256 of every archive member and of the archive.
  Size tier: single gzip-compressed tar (`tar.gz`). The raw profiles are small — the largest uncompressed `cg-*.out` over both runs is 410,914 bytes before runner-path normalisation and the largest stored (normalised) member is 405,818 bytes — so one archive holds everything; derived callgrind_annotate texts are regenerable and dropped.

Measured host context for the scale-1 cells (judge wall-clock, from the archived `raw-*.json` records; **this is the only place wall-clock time appears in this report — Callgrind simulates event counts, not time, and no number below is a duration**):

| run | scenario-scale-arm | ops | `ns_per_op` (measured wall clock) |
|---|---|---|---|
| 49662576270 | grow64-1-sefer | 33,554,432 | 1125.570 |
| 49661249197 | grow64-1-sefer | 33,554,432 | 323.312 |
| 49662576270 | growmix-1-sefer | 2,920,386 | 2648.935 |
| 49661249197 | growmix-1-sefer | 2,920,386 | 847.247 |
| 49662576270 | grow64-1-mi | 33,554,432 | 1142.702 |
| 49661249197 | grow64-1-mi | 33,554,432 | 389.005 |
| 49662576270 | growmix-1-mi | 2,920,386 | 3018.784 |
| 49661249197 | growmix-1-mi | 2,920,386 | 1014.469 |

## Whole-run totals (run 49662576270, cache + branch simulation)

| run | Ir | Dr | Dw | D1mr | D1mw | DLmr | DLmw | D1mr/Ir | DLmr/Ir | DLmw/Dw | Ir / alloc op |
|---|---|---|---|---|---|---|---|---|---|---|---|
| grow64-1-sefer | 4,137,804,173 | 973,190,686 | 704,526,084 | 21,039,426 | 19,999,124 | 20,030,302 | 19,963,768 | 21,039,426/4,137,804,173 = 0.51% | 20,030,302/4,137,804,173 = 0.48% | 19,963,768/704,526,084 = 2.83% | 4,137,804,173 / 16,777,216 = 246.63 |
| growmix-1-sefer | 733,910,193 | 149,694,052 | 84,755,812 | 8,709,173 | 3,848,289 | 3,253,485 | 2,964,576 | 8,709,173/733,910,193 = 1.19% | 3,253,485/733,910,193 = 0.44% | 2,964,576/84,755,812 = 3.50% | 733,910,193 / 1,460,193 = 502.61 |
| grow64-0.125-sefer | 517,471,224 | 121,771,114 | 88,541,158 | 2,468,658 | 2,518,631 | 15,264 | 2,494,869 | 2,468,658/517,471,224 = 0.48% | 15,264/517,471,224 = 0.00% | 2,494,869/88,541,158 = 2.82% | 517,471,224 / 2,097,152 = 246.75 |
| growmix-0.125-sefer | 87,550,320 | 18,187,280 | 10,370,466 | 896,325 | 464,353 | 56,138 | 373,943 | 896,325/87,550,320 = 1.02% | 56,138/87,550,320 = 0.06% | 373,943/10,370,466 = 3.61% | 87,550,320 / 182,510 = 479.70 |
| regrow-0.125-sefer | 50,323,064 | 12,117,407 | 6,787,964 | 249,473 | 324,088 | 28,784 | 226,140 | 249,473/50,323,064 = 0.50% | 28,784/50,323,064 = 0.06% | 226,140/6,787,964 = 3.33% | 50,323,064 / 137,109 = 367.03 |
| phase-0.125-sefer | 869,021,152 | 210,510,496 | 118,486,118 | 1,194,509 | 1,453,278 | 24,659 | 44,798 | 1,194,509/869,021,152 = 0.14% | 24,659/869,021,152 = 0.00% | 44,798/118,486,118 = 0.04% | 869,021,152 / 2,866,911 = 303.12 |
| wild-0.125-sefer | 35,175,167 | 8,110,385 | 4,213,172 | 187,939 | 72,082 | 16,738 | 5,910 | 187,939/35,175,167 = 0.53% | 16,738/35,175,167 = 0.05% | 5,910/4,213,172 = 0.14% | 35,175,167 / 93,728 = 375.29 |
| large-0.125-sefer | 1,886,782 | 452,048 | 247,093 | 7,345 | 4,451 | 3,141 | 3,240 | 7,345/1,886,782 = 0.39% | 3,141/1,886,782 = 0.17% | 3,240/247,093 = 1.31% | 1,886,782 / 658 = 2867.45 |
| grow64-1-mi | 3,688,834,326 | 862,115,467 | 681,242,016 | 20,263,933 | 19,382,195 | 18,907,979 | 18,902,910 | 20,263,933/3,688,834,326 = 0.55% | 18,907,979/3,688,834,326 = 0.51% | 18,902,910/681,242,016 = 2.77% | 3,688,834,326 / 16,777,216 = 219.87 |
| growmix-1-mi | 705,166,415 | 160,293,942 | 100,410,791 | 7,638,689 | 2,888,275 | 160,171 | 2,677,710 | 7,638,689/705,166,415 = 1.08% | 160,171/705,166,415 = 0.02% | 2,677,710/100,410,791 = 2.67% | 705,166,415 / 1,460,193 = 482.93 |

Every percentage above is a count fraction with its numerator and denominator printed (`misses / Ir = 21,039,426/4,137,804,173 = 0.51%` and `20,030,302/4,137,804,173 = 0.48%` on grow64-1-sefer). These are fractions of simulated event COUNTS, not time.
`Ir / alloc op` divides whole-run Ir (printed in the Ir column) by the simulated call count into `a_alloc` from `Run::alloc` (printed in the cell itself, so the relation recomputes from the two printed numbers).

### Scale-1 comparison, run 49662576270, sefer vs mi, by simulated events

| scenario-scale-arm | Ir | DLmr | DLmw | Dw | Bc | Bcm | DLmr/Ir | DLmw/Dw | Ir / alloc op |
|---|---|---|---|---|---|---|---|---|---|
| grow64-1-sefer | 4,137,804,173 | 20,030,302 | 19,963,768 | 704,526,084 | 451,029,198 | 3,474,215 | 20,030,302/4,137,804,173 = 0.48% | 19,963,768/704,526,084 = 2.83% | 4,137,804,173 / 16,777,216 = 246.63 |
| growmix-1-sefer | 733,910,193 | 3,253,485 | 2,964,576 | 84,755,812 | 93,250,049 | 1,651,777 | 3,253,485/733,910,193 = 0.44% | 2,964,576/84,755,812 = 3.50% | 733,910,193 / 1,460,193 = 502.61 |
| grow64-1-mi | 3,688,834,326 | 18,907,979 | 18,902,910 | 681,242,016 | 439,565,856 | 1,172,146 | 18,907,979/3,688,834,326 = 0.51% | 18,902,910/681,242,016 = 2.77% | 3,688,834,326 / 16,777,216 = 219.87 |
| growmix-1-mi | 705,166,415 | 160,171 | 2,677,710 | 100,410,791 | 77,257,748 | 2,062,150 | 160,171/705,166,415 = 0.02% | 2,677,710/100,410,791 = 2.67% | 705,166,415 / 1,460,193 = 482.93 |

Reading: sefer pays 4,137,804,173 Ir vs mi 3,688,834,326 on grow64 (ratio 1.12), yet its `DLmr` excess is disproportionate: sefer 20,030,302 vs mi 18,907,979 LL read misses (fractions 20,030,302/4,137,804,173 = 0.48% vs 18,907,979/3,688,834,326 = 0.51% of Ir). `Run::free` alone self-costs 16,777,217 DLmr on grow64-1-sefer — one per free at the magazine root. P221 (`docs/perf/P221_SEGMENT_META_COLOR_NULL.md`) and P300 (`docs/perf/P300_COLORING_TEST.md`) are separate, earlier, unrelated interventions (metadata coloring on other hosts/workloads); they are cited here as context that simulated LL conflict misses have elsewhere been removable without a time change — they do NOT measure or validate anything about the P592 mechanism observed in run 49662576270, and no claim is made here that the excess seen in this run was removed or that it did or would not become time. The measured `ns_per_op` column above (1125.570 sefer vs 1142.702 mi on grow64, run 49662576270) is wall-clock context only and no event figure here may be read as time.

Cross-attempt check: with simulation off, run 49661249197 measured 4,137,776,876 Ir on grow64-1-sefer vs 4,137,804,173 in run 49662576270 (difference 27,297, 27,297/4,137,804,173 = 0.0007%). The two activations were configured for the same workload, but each ran on its own hosted runner (different host), so this single-scenario Ir agreement is an observation confined to these two activations and does not establish runner independence; run 49661249197 also recorded no cache or branch events, so only Ir is comparable at all.

## Per-function self and inclusive simulated misses (LL: DLmr / DLmw) and Ir — run 49662576270

Self costs are the function body's own cost lines; inclusive adds the inclusive cost recorded on each outgoing call edge (single cost line after each `calls=`, per the callgrind format). Call counts are simulated `calls=` entries summed over all incoming edges, with the sum itself printed. `incl DLmr/Ir` is the count fraction incl-DLmr over incl-Ir with both printed — a fraction of simulated event counts, never a time. `Ir / call` prints its numerator and denominator, so it recomputes from the printed incl-Ir and calls-in cells. `absent (not in profile)` = the function has no self cost and no call edge in that profile, checked in `--selftest`. `0 (no incoming edge)` = the function appears in the profile but no `calls=` line names it as callee; it is rendered with that explicit reason, never as a bare silent 0. `0 (unknown callee)` = an incoming edge exists but its callee name could not be resolved from the raw profile.

### grow64-1-sefer

| function | self Ir | incl Ir | self DLmr | incl DLmr | self DLmw | incl DLmw | incl DLmr/Ir | calls in | Ir / call |
|---|---|---|---|---|---|---|---|---|---|
| Run::alloc | 956,301,312 | 2,022,871,044 | 1 | 1,232,252 | 16,777,216 | 17,832,094 | 1,232,252/2,022,871,044 = 0.06% | 16,777,216 | 2,022,871,044 / 16,777,216 = 120.57 |
| Run::free | 822,083,584 | 1,810,119,772 | 16,777,217 | 16,812,712 | 0 | 14,918 | 16,812,712/1,810,119,772 = 0.93% | 16,777,216 | 1,810,119,772 / 16,777,216 = 107.89 |
| a_alloc | 565,182,472 | 1,066,569,732 | 2 | 1,232,251 | 0 | 1,054,878 | 1,232,251/1,066,569,732 = 0.12% | 16,777,216 | 1,066,569,732 / 16,777,216 = 63.57 |
| a_dealloc | 731,902,977 | 988,036,188 | 13 | 35,495 | 0 | 14,918 | 35,495/988,036,188 = 0.00% | 16,777,216 | 988,036,188 / 16,777,216 = 58.89 |
| HeapCore::refill_magazine_miss | 147,641,025 | 501,382,108 | 3 | 1,232,229 | 0 | 1,054,584 | 1,232,229/501,382,108 = 0.25% | 1,048,576 | 501,382,108 / 1,048,576 = 478.16 |
| HeapCore::free_magazine_full_fast | 41,914,020 | 256,106,358 | 0 | 35,179 | 0 | 14,918 | 35,179/256,106,358 = 0.01% | 2,096,088 | 256,106,358 / 2,096,088 = 122.18 |
| HeapCore::free_magazine_half_at_root | 211,553,198 | 211,553,198 | 550 | 550 | 1 | 1 | 550/211,553,198 = 0.00% | 2,094,540 | 211,553,198 / 2,094,540 = 101.00 |
| AllocCore::try_carve_batch | 300,689,815 | 316,667,070 | 32,839 | 33,675 | 0 | 1,051,044 | 33,675/316,667,070 = 0.01% | 1,048,849 | 316,667,070 / 1,048,849 = 301.92 |
| scenarios::grow_fixed | 301,989,982 | 4,134,988,647 | 1,962,183 | 20,007,172 | 2,097,153 | 19,944,186 | 20,007,172/4,134,988,647 = 0.48% | 1 | 4,134,988,647 / 1 = 4134988647.00 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::linear_scan` | 35,366,616 | 35,585,955 | 1,198,348 | 1,198,348 | 0 | 0 | 1,198,348/35,585,955 = 3.37% | 20,580 | 35,585,955 / 20,580 = 1729.15 |
| `<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves>::promote` | 15,816,121 | 15,977,255 | 822 | 836 | 1,049,944 | 1,051,044 | 836/15,977,255 = 0.01% | 262,144 | 15,977,255 / 262,144 = 60.95 |
| `<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves as core::ops::drop::Drop>::drop` | 1,952,997 | 2,121,962 | 33,120 | 34,295 | 14,164 | 14,271 | 34,295/2,121,962 = 1.62% | 273 | 2,121,962 / 273 = 7772.75 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_sidecar_ingress` | 1,580,687 | 1,581,103 | 15,225 | 15,225 | 0 | 0 | 15,225/1,581,103 = 0.96% | 1 | 1,581,103 / 1 = 1581103.00 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` | 1,220,181 | 36,806,136 | 1 | 1,198,349 | 0 | 0 | 1,198,349/36,806,136 = 3.26% | 20,580 | 36,806,136 / 20,580 = 1788.44 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` | 429,298 | 2,832,618 | 5 | 34,629 | 16,513 | 29,310 | 34,629/2,832,618 = 1.22% | 1,579 | 2,832,618 / 1,579 = 1793.93 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::maybe_materialize_directory` | 221,843 | 223,122 | 0 | 0 | 0 | 0 | 0/223,122 = 0.00% | 20,853 | 223,122 / 20,853 = 10.70 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::release_or_pool_empty_segment` | 266,704 | 2,402,872 | 2,612 | 34,624 | 46 | 12,797 | 34,624/2,402,872 = 1.44% | 272 | 2,402,872 / 272 = 8834.09 |
| `_int_malloc` | 191,082 | 194,768 | 102 | 105 | 1,510 | 1,511 | 105/194,768 = 0.05% | 1,555 | 194,768 / 1,555 = 125.25 |
| `_int_free_merge_chunk` | 106,386 | 171,353 | 1,162 | 1,167 | 113 | 113 | 1,167/171,353 = 0.68% | 1,406 | 171,353 / 1,406 = 121.87 |
| `<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park` | 97,364 | 114,178 | 2 | 4 | 1,995 | 2,118 | 4/114,178 = 0.00% | 1,062 | 114,178 / 1,062 = 107.51 |
| `<sefer_registry::registry::heap_core::core::HeapCore>::reload_overflow` | 92,315 | 92,315 | 2,054 | 2,054 | 1 | 1 | 2,054/92,315 = 2.22% | 1,042 | 92,315 / 1,042 = 88.59 |

### growmix-1-sefer

| function | self Ir | incl Ir | self DLmr | incl DLmr | self DLmw | incl DLmw | incl DLmr/Ir | calls in | Ir / call |
|---|---|---|---|---|---|---|---|---|---|
| Run::alloc | 83,231,001 | 189,766,137 | 295 | 137,213 | 2,214,134 | 2,595,839 | 137,213/189,766,137 = 0.07% | 1,460,193 | 189,766,137 / 1,460,193 = 129.96 |
| Run::free | 71,549,457 | 330,484,488 | 36,797 | 2,693,600 | 0 | 361 | 2,693,600/330,484,488 = 0.82% | 1,460,193 | 330,484,488 / 1,460,193 = 226.33 |
| a_alloc | 49,190,210 | 106,535,136 | 6 | 136,918 | 0 | 381,705 | 136,918/106,535,136 = 0.13% | 1,460,193 | 106,535,136 / 1,460,193 = 72.96 |
| a_dealloc | 30,769,140 | 258,935,031 | 2 | 2,656,803 | 0 | 361 | 2,656,803/258,935,031 = 1.03% | 1,460,193 | 258,935,031 / 1,460,193 = 177.33 |
| HeapCore::refill_magazine_miss | 12,615,680 | 57,339,774 | 7 | 136,892 | 0 | 381,417 | 136,892/57,339,774 = 0.24% | 91,272 | 57,339,774 / 91,272 = 628.23 |
| HeapCore::free_magazine_full_fast | 3,402,670 | 117,179,794 | 0 | 1,566,909 | 0 | 320 | 1,566,909/117,179,794 = 1.34% | 162,183 | 117,179,794 / 162,183 = 722.52 |
| HeapCore::free_magazine_half_at_root | 27,972 | 384,995 | 0 | 4,765 | 0 | 0 | 4,765/384,995 = 1.24% | 518 | 384,995 / 518 = 743.23 |
| AllocCore::try_carve_batch | 35,943,894 | 41,264,160 | 25,164 | 26,091 | 35,724 | 377,620 | 26,091/41,264,160 = 0.06% | 91,866 | 41,264,160 / 91,866 = 449.18 |
| scenarios::grow_fixed | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| `g1_wild_judge::enabled::run_main` | 132,915,887 | 716,113,370 | 262,157 | 3,093,548 | 365,051 | 2,962,705 | 3,093,548/716,113,370 = 0.43% | 1 | 716,113,370 / 1 = 716113370.00 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` | 113,560,531 | 121,440,494 | 1,766,336 | 1,769,120 | 245 | 656 | 1,769,120/121,440,494 = 1.46% | 182,208 | 121,440,494 / 182,208 = 666.49 |
| `sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance` | 60,723,801 | 192,785,051 | 780,028 | 2,465,279 | 0 | 325 | 2,465,279/192,785,051 = 1.28% | 1,309,202 | 192,785,051 / 1,309,202 = 147.25 |
| `exp@@GLIBC_2.29` | 52,566,948 | 52,566,948 | 35 | 35 | 0 | 0 | 35/52,566,948 = 0.00% | 1,460,193 | 52,566,948 / 1,460,193 = 36.00 |
| `sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance` | 21,802,275 | 227,752,484 | 9,674 | 2,651,227 | 0 | 359 | 2,651,227/227,752,484 = 1.16% | 1,455,549 | 227,752,484 / 1,455,549 = 156.47 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_sidecar_ingress` | 15,483,082 | 15,487,125 | 148,324 | 148,324 | 0 | 0 | 148,324/15,487,125 = 0.96% | 1 | 15,487,125 / 1 = 15487125.00 |
| `sefer_registry::registry::heap_core::free::dealloc_fast::lane_miss` | 13,998,726 | 28,460,021 | 107,185 | 300,190 | 0 | 41 | 300,190/28,460,021 = 1.05% | 160,440 | 28,460,021 / 160,440 = 177.39 |
| `g1_wild_judge::enabled::scenarios::free_all` | 10,221,394 | 340,712,659 | 469 | 2,694,079 | 0 | 366 | 2,694,079/340,712,659 = 0.79% | 1 | 340,712,659 / 1 = 340712659.00 |
| `<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full` | 8,003,214 | 127,739,003 | 0 | 1,759,913 | 0 | 55 | 1,759,913/127,739,003 = 1.38% | 181,890 | 127,739,003 / 181,890 = 702.29 |
| `<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves>::promote` | 5,135,221 | 5,320,266 | 927 | 927 | 340,668 | 341,896 | 927/5,320,266 = 0.02% | 85,432 | 5,320,266 / 85,432 = 62.27 |
| `<sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::canonical_base_of_cold` | 6,615,480 | 6,615,480 | 0 | 0 | 0 | 0 | 0/6,615,480 = 0.00% | 178,088 | 6,615,480 / 178,088 = 37.15 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::linear_scan` | 3,042,030 | 3,058,914 | 110,705 | 110,705 | 0 | 0 | 110,705/3,058,914 = 3.62% | 1,586 | 3,058,914 / 1,586 = 1928.70 |

### grow64-0.125-sefer

| function | self Ir | incl Ir | self DLmr | incl DLmr | self DLmw | incl DLmw | incl DLmr/Ir | calls in | Ir / call |
|---|---|---|---|---|---|---|---|---|---|
| Run::alloc | 119,537,664 | 251,691,059 | 1 | 4,257 | 2,097,152 | 2,229,501 | 4,257/251,691,059 = 0.00% | 2,097,152 | 251,691,059 / 2,097,152 = 120.02 |
| Run::free | 102,760,448 | 226,009,373 | 0 | 49 | 0 | 2,071 | 49/226,009,373 = 0.00% | 2,097,152 | 226,009,373 / 2,097,152 = 107.77 |
| a_alloc | 70,647,816 | 132,153,395 | 2 | 4,256 | 0 | 132,349 | 4,256/132,153,395 = 0.00% | 2,097,152 | 132,153,395 / 2,097,152 = 63.02 |
| a_dealloc | 91,490,655 | 123,248,925 | 2 | 49 | 0 | 2,071 | 49/123,248,925 = 0.00% | 2,097,152 | 123,248,925 / 2,097,152 = 58.77 |
| HeapCore::refill_magazine_miss | 18,239,072 | 61,500,427 | 3 | 4,235 | 0 | 132,055 | 4,235/61,500,427 = 0.01% | 131,072 | 61,500,427 / 131,072 = 469.21 |
| HeapCore::free_magazine_full_fast | 5,214,012 | 31,756,167 | 0 | 46 | 0 | 2,071 | 46/31,756,167 = 0.00% | 261,110 | 31,756,167 / 261,110 = 121.62 |
| HeapCore::free_magazine_half_at_root | 26,261,605 | 26,261,605 | 1 | 1 | 0 | 0 | 1/26,261,605 = 0.00% | 260,010 | 26,261,605 / 260,010 = 101.00 |
| AllocCore::try_carve_batch | 37,586,222 | 39,583,453 | 4,107 | 4,212 | 0 | 131,382 | 4,212/39,583,453 = 0.01% | 131,106 | 39,583,453 / 131,106 = 301.92 |
| scenarios::grow_fixed | 37,748,830 | 515,456,336 | 1 | 4,316 | 262,144 | 2,493,722 | 4,316/515,456,336 = 0.00% | 1 | 515,456,336 / 1 = 515456336.00 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::linear_scan` | 2,786,253 | 2,939,559 | 0 | 0 | 0 | 0 | 0/2,939,559 = 0.00% | 13,243 | 2,939,559 / 13,243 = 221.97 |
| `<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves>::promote` | 1,976,967 | 1,997,231 | 105 | 105 | 131,242 | 131,382 | 105/1,997,231 = 0.01% | 32,768 | 1,997,231 / 32,768 = 60.95 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_sidecar_ingress` | 908,516 | 908,763 | 8,739 | 8,739 | 0 | 0 | 8,739/908,763 = 0.96% | 1 | 908,763 / 1 = 908763.00 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` | 691,917 | 3,631,476 | 1 | 1 | 0 | 0 | 1/3,631,476 = 0.00% | 13,243 | 3,631,476 / 13,243 = 274.22 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` | 331,083 | 488,160 | 0 | 44 | 0 | 1 | 44/488,160 = 0.01% | 1,101 | 488,160 / 1,101 = 443.38 |
| `<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves as core::ops::drop::Drop>::drop` | 238,346 | 259,360 | 5 | 5 | 0 | 0 | 5/259,360 = 0.00% | 34 | 259,360 / 34 = 7628.24 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::maybe_materialize_directory` | 153,659 | 154,938 | 0 | 0 | 0 | 0 | 0/154,938 = 0.00% | 13,277 | 154,938 / 13,277 = 11.67 |
| `<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park` | 96,614 | 106,528 | 1 | 1 | 1,995 | 2,070 | 1/106,528 = 0.00% | 1,032 | 106,528 / 1,032 = 103.22 |
| `<sefer_registry::registry::heap_core::core::HeapCore>::reload_overflow` | 92,315 | 92,315 | 0 | 0 | 0 | 0 | 0/92,315 = 0.00% | 1,042 | 92,315 / 1,042 = 88.59 |
| `do_lookup_x` | 56,406 | 77,828 | 262 | 512 | 4 | 5 | 512/77,828 = 0.66% | 221 | 77,828 / 221 = 352.16 |
| `_dl_relocate_object_no_relro` | 57,298 | 173,467 | 839 | 1,471 | 569 | 581 | 1,471/173,467 = 0.85% | 6 | 173,467 / 6 = 28911.17 |
| `__vfscanf_internal` | 55,684 | 89,652 | 7 | 13 | 0 | 0 | 13/89,652 = 0.01% | 52 | 89,652 / 52 = 1724.08 |

### growmix-0.125-sefer

| function | self Ir | incl Ir | self DLmr | incl DLmr | self DLmw | incl DLmw | incl DLmr/Ir | calls in | Ir / call |
|---|---|---|---|---|---|---|---|---|---|
| Run::alloc | 10,403,070 | 23,639,219 | 1 | 3,194 | 278,092 | 325,210 | 3,194/23,639,219 = 0.01% | 182,510 | 23,639,219 / 182,510 = 129.52 |
| Run::free | 8,942,990 | 36,330,250 | 0 | 32 | 0 | 382 | 32/36,330,250 = 0.00% | 182,510 | 36,330,250 / 182,510 = 199.06 |
| a_alloc | 6,148,248 | 13,236,149 | 6 | 3,193 | 0 | 47,118 | 3,193/13,236,149 = 0.02% | 182,510 | 13,236,149 / 182,510 = 72.52 |
| a_dealloc | 3,940,152 | 27,387,260 | 2 | 32 | 0 | 382 | 32/27,387,260 = 0.00% | 182,510 | 27,387,260 / 182,510 = 150.06 |
| HeapCore::refill_magazine_miss | 1,561,890 | 7,082,749 | 7 | 3,167 | 0 | 46,830 | 3,167/7,082,749 = 0.04% | 11,420 | 7,082,749 / 11,420 = 620.21 |
| HeapCore::free_magazine_full_fast | 468,505 | 14,874,905 | 0 | 25 | 0 | 382 | 25/14,874,905 = 0.00% | 22,478 | 14,874,905 / 22,478 = 661.75 |
| HeapCore::free_magazine_half_at_root | 31,374 | 402,830 | 0 | 0 | 0 | 0 | 0/402,830 = 0.00% | 581 | 402,830 / 581 = 693.34 |
| AllocCore::try_carve_batch | 4,501,269 | 5,167,534 | 3,030 | 3,141 | 4,293 | 46,152 | 3,141/5,167,534 = 0.06% | 11,493 | 5,167,534 / 11,493 = 449.62 |
| scenarios::grow_fixed | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| `g1_wild_judge::enabled::run_main` | 16,618,292 | 84,596,494 | 32,778 | 36,110 | 45,625 | 372,667 | 36,110/84,596,494 = 0.04% | 1 | 84,596,494 / 1 = 84596494.00 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` | 13,758,773 | 13,786,507 | 24 | 65 | 191 | 192 | 65/13,786,507 = 0.00% | 22,504 | 13,786,507 / 22,504 = 612.62 |
| `exp@@GLIBC_2.29` | 6,570,360 | 6,570,360 | 35 | 35 | 0 | 0 | 35/6,570,360 = 0.00% | 182,510 | 6,570,360 / 182,510 = 36.00 |
| `sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance` | 5,746,365 | 23,037,670 | 1 | 30 | 0 | 373 | 30/23,037,670 = 0.00% | 177,758 | 23,037,670 / 177,758 = 129.60 |
| `sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance` | 2,825,838 | 7,304,908 | 4 | 13 | 0 | 132 | 13/7,304,908 = 0.00% | 55,807 | 7,304,908 / 55,807 = 130.90 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_sidecar_ingress` | 1,936,912 | 1,937,419 | 17,678 | 17,678 | 0 | 0 | 17,678/1,937,419 = 0.91% | 1 | 1,937,419 / 1 = 1937419.00 |
| `g1_wild_judge::enabled::scenarios::free_all` | 1,277,613 | 37,614,415 | 0 | 41 | 0 | 387 | 41/37,614,415 = 0.00% | 1 | 37,614,415 / 1 = 37614415.00 |
| `<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full` | 976,276 | 14,348,706 | 0 | 24 | 0 | 69 | 24/14,348,706 = 0.00% | 22,187 | 14,348,706 / 22,187 = 646.72 |
| `<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves>::promote` | 643,074 | 666,265 | 111 | 111 | 41,719 | 41,859 | 111/666,265 = 0.02% | 10,699 | 666,265 / 10,699 = 62.27 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::linear_scan` | 233,826 | 245,598 | 0 | 0 | 0 | 0 | 0/245,598 = 0.00% | 1,018 | 245,598 / 1,018 = 241.26 |
| `__memcpy_avx_unaligned_erms` | 79,806 | 79,806 | 22 | 22 | 1,552 | 1,552 | 22/79,806 = 0.03% | 207 | 79,806 / 207 = 385.54 |
| `<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves as core::ops::drop::Drop>::drop` | 88,877 | 112,338 | 180 | 180 | 0 | 0 | 180/112,338 = 0.16% | 38 | 112,338 / 38 = 2956.26 |

### regrow-0.125-sefer

| function | self Ir | incl Ir | self DLmr | incl DLmr | self DLmw | incl DLmw | incl DLmr/Ir | calls in | Ir / call |
|---|---|---|---|---|---|---|---|---|---|
| Run::alloc | 7,815,213 | 17,562,461 | 1 | 1,573 | 153,744 | 177,012 | 1,573/17,562,461 = 0.01% | 137,109 | 17,562,461 / 137,109 = 128.09 |
| Run::free | 6,718,341 | 15,799,755 | 0 | 32 | 0 | 755 | 32/15,799,755 = 0.00% | 137,109 | 15,799,755 / 137,109 = 115.23 |
| a_alloc | 4,618,839 | 9,747,248 | 6 | 1,572 | 0 | 23,268 | 1,572/9,747,248 = 0.02% | 137,109 | 9,747,248 / 137,109 = 71.09 |
| a_dealloc | 5,460,296 | 9,081,414 | 2 | 32 | 0 | 755 | 32/9,081,414 = 0.00% | 137,109 | 9,081,414 / 137,109 = 66.23 |
| HeapCore::refill_magazine_miss | 1,110,395 | 5,123,257 | 7 | 1,546 | 0 | 22,981 | 1,546/5,123,257 = 0.03% | 8,575 | 5,123,257 / 8,575 = 597.46 |
| HeapCore::free_magazine_full_fast | 326,982 | 2,657,194 | 0 | 25 | 0 | 755 | 25/2,657,194 = 0.00% | 16,469 | 2,657,194 / 16,469 = 161.35 |
| HeapCore::free_magazine_half_at_root | 1,273,308 | 1,465,036 | 0 | 0 | 0 | 0 | 0/1,465,036 = 0.00% | 12,882 | 1,465,036 / 12,882 = 113.73 |
| AllocCore::try_carve_batch | 2,265,750 | 2,602,859 | 1,469 | 1,523 | 2,043 | 22,649 | 1,523/2,602,859 = 0.06% | 5,794 | 2,602,859 / 5,794 = 449.23 |
| scenarios::grow_fixed | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| `g1_wild_judge::enabled::scenarios::grow_mix` | 8,228,188 | 30,804,576 | 4 | 1,612 | 34,270 | 212,458 | 1,612/30,804,576 = 0.01% | 2 | 30,804,576 / 2 = 15402288.00 |
| `exp@@GLIBC_2.29` | 4,935,924 | 4,935,924 | 35 | 35 | 0 | 0 | 35/4,935,924 = 0.00% | 137,109 | 4,935,924 / 137,109 = 36.00 |
| `g1_wild_judge::enabled::run_main` | 1,377,191 | 48,700,498 | 16,391 | 18,106 | 11,431 | 224,917 | 18,106/48,700,498 = 0.04% | 1 | 48,700,498 / 1 = 48700498.00 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_sidecar_ingress` | 975,191 | 975,451 | 8,423 | 8,423 | 0 | 0 | 8,423/975,451 = 0.86% | 1 | 975,451 / 1 = 975451.00 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_nonempty_freelist_batch` | 1,014,150 | 1,014,150 | 0 | 0 | 0 | 0 | 0/1,014,150 = 0.00% | 2,937 | 1,014,150 / 2,937 = 345.30 |
| `sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance` | 959,769 | 1,508,995 | 4 | 8 | 0 | 20 | 8/1,508,995 = 0.00% | 23,111 | 1,508,995 / 23,111 = 65.29 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` | 937,207 | 946,404 | 24 | 24 | 177 | 177 | 24/946,404 = 0.00% | 3,927 | 946,404 / 3,927 = 241.00 |
| `g1_wild_judge::enabled::scenarios::free_all` | 639,836 | 11,366,077 | 0 | 9 | 0 | 52 | 9/11,366,077 = 0.00% | 1 | 11,366,077 / 1 = 11366077.00 |
| `<sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves>::promote` | 324,858 | 337,109 | 54 | 54 | 20,542 | 20,606 | 54/337,109 = 0.02% | 5,405 | 337,109 / 5,405 = 62.37 |
| `__memcpy_avx_unaligned_erms` | 85,873 | 85,873 | 25 | 25 | 1,551 | 1,551 | 25/85,873 = 0.03% | 659 | 85,873 / 659 = 130.31 |
| `<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full` | 159,602 | 1,003,370 | 0 | 24 | 0 | 136 | 24/1,003,370 = 0.00% | 3,625 | 1,003,370 / 3,625 = 276.79 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::linear_scan` | 142,188 | 153,213 | 0 | 0 | 0 | 0 | 0/153,213 = 0.00% | 935 | 153,213 / 935 = 163.86 |

### phase-0.125-sefer

| function | self Ir | incl Ir | self DLmr | incl DLmr | self DLmw | incl DLmw | incl DLmr/Ir | calls in | Ir / call |
|---|---|---|---|---|---|---|---|---|---|
| Run::alloc | 163,413,927 | 272,331,988 | 1 | 105 | 29,606 | 32,023 | 105/272,331,988 = 0.00% | 2,866,911 | 272,331,988 / 2,866,911 = 94.99 |
| Run::free | 140,478,639 | 279,954,757 | 0 | 35 | 0 | 4,045 | 35/279,954,757 = 0.00% | 2,866,911 | 279,954,757 / 2,866,911 = 97.65 |
| a_alloc | 96,632,007 | 108,918,061 | 17 | 104 | 0 | 2,417 | 104/108,918,061 = 0.00% | 2,866,911 | 108,918,061 / 2,866,911 = 37.99 |
| a_dealloc | 125,338,162 | 139,476,118 | 2 | 35 | 0 | 4,045 | 35/139,476,118 = 0.00% | 2,866,911 | 139,476,118 / 2,866,911 = 48.65 |
| HeapCore::refill_magazine_miss | 10,684,775 | 12,337,779 | 8 | 72 | 0 | 2,284 | 72/12,337,779 = 0.00% | 168,783 | 12,337,779 / 168,783 = 73.10 |
| HeapCore::free_magazine_full_fast | 2,064,274 | 13,596,540 | 0 | 16 | 0 | 4,045 | 16/13,596,540 = 0.00% | 171,477 | 13,596,540 / 171,477 = 79.29 |
| HeapCore::free_magazine_half_at_root | 2,160 | 26,158 | 0 | 0 | 0 | 0 | 0/26,158 = 0.00% | 40 | 26,158 / 40 = 653.95 |
| AllocCore::try_carve_batch | 799,640 | 816,778 | 52 | 55 | 1,223 | 2,186 | 55/816,778 = 0.01% | 2,721 | 816,778 / 2,721 = 300.18 |
| scenarios::grow_fixed | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| `g1_wild_judge::enabled::scenarios::burst` | 196,813,662 | 838,047,290 | 1 | 68 | 909 | 19,350 | 68/838,047,290 = 0.00% | 5,563 | 838,047,290 / 5,563 = 150646.65 |
| `exp@@GLIBC_2.29` | 103,385,016 | 103,385,016 | 35 | 35 | 0 | 0 | 35/103,385,016 = 0.00% | 2,871,806 | 103,385,016 / 2,871,806 = 36.00 |
| `<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park` | 10,573,978 | 10,893,832 | 1 | 2 | 3,895 | 4,037 | 2/10,893,832 = 0.00% | 168,086 | 10,893,832 / 168,086 = 64.81 |
| `g1_wild_judge::enabled::scenarios::wild` | 11,704,228 | 867,110,759 | 12,503 | 17,302 | 0 | 43,512 | 17,302/867,110,759 = 0.00% | 1 | 867,110,759 / 1 = 867110759.00 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` | 1,151,742 | 1,154,888 | 23 | 23 | 141 | 141 | 23/1,154,888 = 0.00% | 5,554 | 1,154,888 / 5,554 = 207.94 |
| `<sefer_registry::registry::heap_core::core::HeapCore>::realloc` | 714,676 | 911,532 | 1 | 4,612 | 0 | 5,634 | 4,612/911,532 = 0.51% | 4,895 | 911,532 / 4,895 = 186.22 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_sidecar_ingress` | 522,254 | 522,397 | 5,026 | 5,026 | 0 | 0 | 5,026/522,397 = 0.96% | 1 | 522,397 / 1 = 522397.00 |
| `_int_malloc` | 610,204 | 617,005 | 0 | 1 | 117 | 118 | 1/617,005 = 0.00% | 5,362 | 617,005 / 5,362 = 115.07 |
| `<sefer_registry::registry::heap_core::core::HeapCore>::reload_overflow` | 471,399 | 471,399 | 1 | 1 | 0 | 0 | 1/471,399 = 0.00% | 4,910 | 471,399 / 4,910 = 96.01 |
| `sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance` | 540,957 | 1,227,169 | 15 | 29 | 0 | 788 | 29/1,227,169 = 0.00% | 13,144 | 1,227,169 / 13,144 = 93.36 |
| `_int_free_merge_chunk` | 286,993 | 467,372 | 0 | 0 | 0 | 0 | 0/467,372 = 0.00% | 5,244 | 467,372 / 5,244 = 89.13 |
| `__memcpy_avx_unaligned_erms` | 136,802 | 136,802 | 4,628 | 4,628 | 5,658 | 5,658 | 4,628/136,802 = 3.38% | 4,008 | 136,802 / 4,008 = 34.13 |

### wild-0.125-sefer

| function | self Ir | incl Ir | self DLmr | incl DLmr | self DLmw | incl DLmw | incl DLmr/Ir | calls in | Ir / call |
|---|---|---|---|---|---|---|---|---|---|
| Run::alloc | 5,342,496 | 9,209,798 | 1 | 241 | 2,254 | 2,960 | 241/9,209,798 = 0.00% | 93,728 | 9,209,798 / 93,728 = 98.26 |
| Run::free | 4,593,011 | 9,845,884 | 0 | 131 | 0 | 454 | 131/9,845,884 = 0.00% | 93,728 | 9,845,884 / 93,728 = 105.05 |
| a_alloc | 3,155,496 | 3,867,302 | 119 | 240 | 0 | 706 | 240/3,867,302 = 0.01% | 93,728 | 3,867,302 / 93,728 = 41.26 |
| a_dealloc | 3,399,261 | 5,252,873 | 2 | 131 | 0 | 454 | 131/5,252,873 = 0.00% | 93,728 | 5,252,873 / 93,728 = 56.04 |
| HeapCore::refill_magazine_miss | 381,108 | 549,465 | 12 | 80 | 0 | 265 | 80/549,465 = 0.01% | 5,888 | 549,465 / 5,888 = 93.32 |
| HeapCore::free_magazine_full_fast | 70,451 | 455,299 | 0 | 16 | 0 | 196 | 16/455,299 = 0.00% | 5,861 | 455,299 / 5,861 = 77.68 |
| HeapCore::free_magazine_half_at_root | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| AllocCore::try_carve_batch | 53,558 | 58,921 | 56 | 66 | 120 | 239 | 66/58,921 = 0.11% | 208 | 58,921 / 208 = 283.27 |
| scenarios::grow_fixed | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| `g1_wild_judge::enabled::scenarios::burst` | 6,426,408 | 28,025,500 | 1 | 48 | 1,106 | 2,480 | 48/28,025,500 = 0.00% | 180 | 28,025,500 / 180 = 155697.22 |
| `g1_wild_judge::enabled::scenarios::wild` | 5,336,776 | 34,414,434 | 12,502 | 12,926 | 0 | 4,549 | 12,926/34,414,434 = 0.04% | 1 | 34,414,434 / 1 = 34414434.00 |
| `exp@@GLIBC_2.29` | 3,374,388 | 3,374,388 | 35 | 35 | 0 | 0 | 35/3,374,388 = 0.00% | 93,733 | 3,374,388 / 93,733 = 36.00 |
| `sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance` | 1,291,035 | 1,472,664 | 91 | 106 | 0 | 30 | 106/1,472,664 = 0.01% | 30,914 | 1,472,664 / 30,914 = 47.64 |
| `<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park` | 359,398 | 368,114 | 1 | 1 | 180 | 196 | 1/368,114 = 0.00% | 5,743 | 368,114 / 5,743 = 64.10 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_sidecar_ingress` | 162,122 | 162,174 | 1,557 | 1,557 | 0 | 0 | 1,557/162,174 = 0.96% | 1 | 162,174 / 1 = 162174.00 |
| `g1_wild_judge::enabled::scenarios::wild_size` | 131,072 | 210,740 | 1 | 14 | 0 | 0 | 14/210,740 = 0.01% | 2,213 | 210,740 / 2,213 = 95.23 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_large_sidecar_hot_walk` | 85,939 | 96,263 | 0 | 0 | 0 | 0 | 0/96,263 = 0.00% | 383 | 96,263 / 383 = 251.34 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` | 66,017 | 67,052 | 44 | 44 | 212 | 212 | 44/67,052 = 0.07% | 261 | 67,052 / 261 = 256.90 |
| `do_lookup_x` | 56,406 | 77,828 | 262 | 512 | 4 | 5 | 512/77,828 = 0.66% | 221 | 77,828 / 221 = 352.16 |
| `_dl_relocate_object_no_relro` | 57,298 | 173,467 | 839 | 1,471 | 569 | 581 | 1,471/173,467 = 0.85% | 6 | 173,467 / 6 = 28911.17 |
| `__vfscanf_internal` | 55,684 | 89,652 | 7 | 13 | 0 | 0 | 13/89,652 = 0.01% | 52 | 89,652 / 52 = 1724.08 |

### large-0.125-sefer

| function | self Ir | incl Ir | self DLmr | incl DLmr | self DLmw | incl DLmw | incl DLmr/Ir | calls in | Ir / call |
|---|---|---|---|---|---|---|---|---|---|
| Run::alloc | 37,506 | 736,519 | 1 | 162 | 723 | 1,528 | 162/736,519 = 0.02% | 658 | 736,519 / 658 = 1119.33 |
| Run::free | 33,763 | 470,830 | 0 | 77 | 0 | 257 | 77/470,830 = 0.02% | 658 | 470,830 / 658 = 715.55 |
| a_alloc | 13,922 | 699,013 | 97 | 161 | 0 | 805 | 161/699,013 = 0.02% | 658 | 699,013 / 658 = 1062.33 |
| a_dealloc | 13,906 | 437,067 | 2 | 77 | 0 | 257 | 77/437,067 = 0.02% | 658 | 437,067 / 658 = 664.24 |
| HeapCore::refill_magazine_miss | 7,505 | 34,677 | 5 | 9 | 0 | 29 | 9/34,677 = 0.03% | 66 | 34,677 / 66 = 525.41 |
| HeapCore::free_magazine_full_fast | 767 | 8,714 | 0 | 5 | 0 | 0 | 5/8,714 = 0.06% | 59 | 8,714 / 59 = 147.69 |
| HeapCore::free_magazine_half_at_root | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| AllocCore::try_carve_batch | 3,399 | 3,399 | 3 | 3 | 24 | 24 | 3/3,399 = 0.09% | 25 | 3,399 / 25 = 135.96 |
| scenarios::grow_fixed | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| `<sefer_registry::registry::heap_core::core::HeapCore>::alloc_large_without_magazine` | 190,324 | 645,262 | 0 | 35 | 0 | 488 | 35/645,262 = 0.01% | 508 | 645,262 / 508 = 1270.20 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_large_sidecar_hot_walk` | 130,447 | 146,977 | 0 | 0 | 0 | 0 | 0/146,977 = 0.00% | 573 | 146,977 / 573 = 256.50 |
| `<sefer_segment::segment::segment_table::route_slots::RouteSlots>::prepare` | 91,445 | 165,529 | 3 | 12 | 56 | 384 | 12/165,529 = 0.01% | 510 | 165,529 / 510 = 324.57 |
| `<sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::register_payload` | 82,252 | 246,452 | 19 | 28 | 3 | 366 | 28/246,452 = 0.01% | 509 | 246,452 / 509 = 484.19 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::drain_sidecar_ingress` | 60,687 | 60,713 | 581 | 581 | 0 | 0 | 581/60,713 = 0.96% | 1 | 60,713 / 1 = 60713.00 |
| `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::dealloc_large_at_base` | 57,807 | 374,464 | 0 | 29 | 0 | 257 | 29/374,464 = 0.01% | 508 | 374,464 / 508 = 737.13 |
| `do_lookup_x` | 56,406 | 77,828 | 262 | 512 | 4 | 5 | 512/77,828 = 0.66% | 221 | 77,828 / 221 = 352.16 |
| `_dl_relocate_object_no_relro` | 57,298 | 173,467 | 839 | 1,471 | 569 | 581 | 1,471/173,467 = 0.85% | 6 | 173,467 / 6 = 28911.17 |
| `__vfscanf_internal` | 55,684 | 89,652 | 7 | 13 | 0 | 0 | 13/89,652 = 0.01% | 52 | 89,652 / 52 = 1724.08 |
| `<sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::unregister` | 54,360 | 223,674 | 1 | 29 | 2 | 2 | 29/223,674 = 0.01% | 508 | 223,674 / 508 = 440.30 |
| `<sefer_segment::segment::segment_route::directory::route_directory::Shard>::locate` | 54,282 | 54,282 | 9 | 9 | 0 | 0 | 9/54,282 = 0.02% | 1,049 | 54,282 / 1,049 = 51.75 |
| `<sefer_segment::segment::segment_route::registration::RouteRegistration as core::ops::drop::Drop>::drop` | 47,793 | 132,014 | 0 | 11 | 0 | 0 | 11/132,014 = 0.01% | 509 | 132,014 / 509 = 259.36 |

### grow64-1-mi

| function | self Ir | incl Ir | self DLmr | incl DLmr | self DLmw | incl DLmw | incl DLmr/Ir | calls in | Ir / call |
|---|---|---|---|---|---|---|---|---|---|
| Run::alloc | 956,301,312 | 2,040,072,505 | 1 | 269 | 0 | 16,804,255 | 269/2,040,072,505 = 0.00% | 16,777,216 | 2,040,072,505 / 16,777,216 = 121.60 |
| Run::free | 822,083,584 | 1,346,256,414 | 16,777,216 | 16,810,135 | 0 | 6 | 16,810,135/1,346,256,414 = 1.25% | 16,777,216 | 1,346,256,414 / 16,777,216 = 80.24 |
| a_alloc | 184,549,376 | 1,083,771,193 | 1 | 268 | 0 | 16,804,255 | 268/1,083,771,193 = 0.00% | 16,777,216 | 1,083,771,193 / 16,777,216 = 64.60 |
| a_dealloc | 150,994,944 | 524,172,830 | 1 | 32,919 | 0 | 6 | 32,919/524,172,830 = 0.01% | 16,777,216 | 524,172,830 / 16,777,216 = 31.24 |
| HeapCore::refill_magazine_miss | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| HeapCore::free_magazine_full_fast | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| HeapCore::free_magazine_half_at_root | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| AllocCore::try_carve_batch | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| scenarios::grow_fixed | 301,989,982 | 3,688,325,960 | 2,095,109 | 18,905,569 | 2,097,153 | 18,901,435 | 18,905,569/3,688,325,960 = 0.51% | 1 | 3,688,325,960 / 1 = 3688325960.00 |
| `mi_free` | 352,534,729 | 373,177,899 | 12,293 | 32,920 | 0 | 6 | 32,920/373,177,899 = 0.01% | 16,777,217 | 373,177,899 / 16,777,217 = 22.24 |
| `mi_theap_malloc_aligned` | 368,573,950 | 798,558,521 | 1 | 267 | 0 | 16,804,255 | 267/798,558,521 = 0.00% | 16,777,216 | 798,558,521 / 16,777,216 = 47.60 |
| `_mi_page_malloc_zero` | 201,326,592 | 201,326,592 | 0 | 0 | 0 | 0 | 0/201,326,592 = 0.00% | 16,777,216 | 201,326,592 / 16,777,216 = 12.00 |
| `mi_page_free_list_extend` | 88,347,137 | 88,347,137 | 0 | 0 | 16,777,264 | 16,777,264 | 0/88,347,137 = 0.00% | 262,401 | 88,347,137 / 262,401 = 336.69 |
| `mi_malloc_aligned` | 100,663,296 | 899,221,817 | 0 | 267 | 0 | 16,804,255 | 267/899,221,817 = 0.00% | 16,777,216 | 899,221,817 / 16,777,216 = 53.60 |
| `mi_page_queue_find_free_ex` | 36,029,618 | 178,442,401 | 0 | 160 | 0 | 16,804,224 | 160/178,442,401 = 0.00% | 262,401 | 178,442,401 / 262,401 = 680.04 |
| `mi_theap_malloc_zero_aligned_at_generic` | 13,120,050 | 231,806,791 | 0 | 266 | 0 | 16,804,255 | 266/231,806,791 = 0.00% | 262,401 | 231,806,791 / 262,401 = 883.41 |
| `_mi_malloc_generic` | 14,435,853 | 208,977,904 | 1 | 265 | 0 | 16,804,255 | 265/208,977,904 = 0.00% | 262,401 | 208,977,904 / 262,401 = 796.41 |
| `_mi_page_free_collect` | 12,792,330 | 12,792,330 | 0 | 0 | 0 | 0 | 0/12,792,330 = 0.00% | 820,026 | 12,792,330 / 820,026 = 15.60 |
| `mi_find_page` | 9,446,431 | 191,300,045 | 1 | 161 | 0 | 16,804,224 | 161/191,300,045 = 0.00% | 262,401 | 191,300,045 / 262,401 = 729.04 |
| `mi_page_extend_free.isra.0` | 9,348,000 | 92,168,000 | 0 | 0 | 0 | 15,727,600 | 0/92,168,000 = 0.00% | 246,000 | 92,168,000 / 246,000 = 374.67 |
| `mi_bin` | 7,216,110 | 7,216,110 | 0 | 0 | 0 | 0 | 0/7,216,110 = 0.00% | 656,010 | 7,216,110 / 656,010 = 11.00 |

### growmix-1-mi

| function | self Ir | incl Ir | self DLmr | incl DLmr | self DLmw | incl DLmw | incl DLmr/Ir | calls in | Ir / call |
|---|---|---|---|---|---|---|---|---|---|
| Run::alloc | 83,231,001 | 371,778,913 | 1 | 231 | 948,217 | 2,309,362 | 231/371,778,913 = 0.00% | 1,460,193 | 371,778,913 / 1,460,193 = 254.61 |
| Run::free | 71,549,457 | 136,818,870 | 149,008 | 149,336 | 0 | 126 | 149,336/136,818,870 = 0.11% | 1,460,193 | 136,818,870 / 1,460,193 = 93.70 |
| a_alloc | 16,062,123 | 288,547,912 | 1 | 230 | 0 | 1,361,145 | 230/288,547,912 = 0.00% | 1,460,193 | 288,547,912 / 1,460,193 = 197.61 |
| a_dealloc | 13,141,737 | 65,269,413 | 1 | 328 | 0 | 126 | 328/65,269,413 = 0.00% | 1,460,193 | 65,269,413 / 1,460,193 = 44.70 |
| HeapCore::refill_magazine_miss | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| HeapCore::free_magazine_full_fast | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| HeapCore::free_magazine_half_at_root | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| AllocCore::try_carve_batch | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| scenarios::grow_fixed | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | absent (not in profile) | n/a (not in profile) | absent (not in profile) | n/a (not in profile) |
| `g1_wild_judge::enabled::run_main` | 132,915,884 | 704,519,114 | 6,347 | 158,087 | 365,038 | 2,676,603 | 158,087/704,519,114 = 0.02% | 1 | 704,519,114 / 1 = 704519114.00 |
| `mi_page_queue_find_free_ex` | 46,572,350 | 123,211,102 | 0 | 119 | 0 | 1,361,114 | 119/123,211,102 = 0.00% | 339,576 | 123,211,102 / 339,576 = 362.84 |
| `exp@@GLIBC_2.29` | 52,566,948 | 52,566,948 | 35 | 35 | 0 | 0 | 35/52,566,948 = 0.00% | 1,460,193 | 52,566,948 / 1,460,193 = 36.00 |
| `mi_free` | 30,898,273 | 52,127,689 | 143 | 329 | 0 | 126 | 329/52,127,689 = 0.00% | 1,460,194 | 52,127,689 / 1,460,194 = 35.70 |
| `mi_theap_malloc_aligned` | 28,308,686 | 263,724,631 | 1 | 229 | 0 | 1,361,145 | 229/263,724,631 = 0.00% | 1,460,193 | 263,724,631 / 1,460,193 = 180.61 |
| `_mi_malloc_generic` | 24,229,260 | 176,331,453 | 1 | 212 | 0 | 1,361,145 | 212/176,331,453 = 0.00% | 440,416 | 176,331,453 / 440,416 = 400.37 |
| `_mi_page_malloc_zero` | 17,433,180 | 17,433,180 | 0 | 0 | 0 | 0 | 0/17,433,180 = 0.00% | 1,452,765 | 17,433,180 / 1,452,765 = 12.00 |
| `mi_theap_malloc_zero_aligned_at_generic` | 18,089,264 | 223,267,757 | 0 | 228 | 0 | 1,361,145 | 228/223,267,757 = 0.00% | 447,844 | 223,267,757 / 447,844 = 498.54 |
| `_mi_page_free_collect` | 16,596,945 | 16,596,945 | 0 | 0 | 0 | 0 | 0/16,596,945 = 0.00% | 1,070,457 | 16,596,945 / 1,070,457 = 15.50 |
| `mi_find_page` | 15,451,476 | 146,570,601 | 14 | 133 | 0 | 1,361,114 | 133/146,570,601 = 0.00% | 440,416 | 146,570,601 / 440,416 = 332.80 |
| `mi_page_free_list_extend` | 13,076,007 | 13,076,007 | 0 | 0 | 1,332,644 | 1,332,644 | 0/13,076,007 = 0.00% | 339,576 | 13,076,007 / 339,576 = 38.51 |
| `mi_bin` | 15,755,161 | 15,755,161 | 0 | 0 | 0 | 0 | 0/15,755,161 = 0.00% | 988,021 | 15,755,161 / 988,021 = 15.95 |

## Call-edge and function-name validation (against the archived raw)

The parser honours the callgrind name-compression rule that `fn=` and `cfn=` share ONE id counter (a spec with a name sets the mapping, a bare `fn=(id)`/`cfn=(id)` reuses the name already defined for that id), that `fl=`/`fi=`/`fe=` file names have their own counter, that `ob=` object ids have their own counter, that a `cob=` line only tags cost-line attribution (it shares the `ob=` id table but does NOT switch objects), and that cost-line positions may be `*` (1,349 such lines in grow64-1-sefer). A `cob=` line only tags cost-line attribution; it does not switch the fn/cfn id table — the previous parser treated it as an object switch, which silently turned the real `run_main` -> `Run::alloc` edge in growmix-1-sefer (1,460,193 simulated calls, asserted in `--selftest` for BOTH runs) into an unresolved placeholder and rendered `Run::alloc` as `0` calls / `n/a`. It is validated against the run's own callgrind_annotate texts: inclusive Ir of `Run::alloc` 2,022,871,044, `a_alloc` 1,066,569,732 and `HeapCore::free_magazine_full_fast` 256,106,358 on grow64-1-sefer are reproduced exactly from the raw `cg-*.out`; the previously-wrong `free_magazine_full_fast` row shows 2,096,088 simulated calls in (not 0). Whole-run totals are taken from each profile's own `summary:` line and re-checked against `events.tsv` (run 49662576270) in `--selftest`.

## Method

Everything above is generated by `docs/perf/p592_callgrind/p592_results_digest.py` (`python -B -I docs/perf/p592_callgrind/p592_results_digest.py --write`) from the raw `cg-*.out` callgrind-format profiles of BOTH archived runs; `--check-report` (alias `--check`) re-verifies this block and the CSV against the archive; `--selftest` covers corruption, unsafe-path, parser, call-edge and arithmetic checks: an independent audit re-parses this block and rejects any printed ratio/fraction that does not recompute from its printed numerator and denominator (negative selftests inject a wrong cell, a NaN cell and a missing cell and require rejection), and every published calls-in cell is cross-checked against a separately written scan of the raw profile, so a `0 (no incoming edge in raw)` cell is backed by the raw and never a silent drop. No cargo, no binaries, no valgrind are invoked.

Context: P221 (`docs/perf/P221_SEGMENT_META_COLOR_NULL.md`) and P300 (`docs/perf/P300_COLORING_TEST.md`) are two separate, earlier interventions (cache-line coloring on Windows/4 KiB, then repeated on Linux/2 MiB pages in run 47583704405) where simulated LL read misses fell sharply and measured time did not change. They are unrelated prior work cited for context only; they do not measure the P592 mechanism in run 49662576270 and are not evidence that the simulated misses seen here were removed or that they do not cost time. In this report too, simulated misses must be argued about as counts, never converted to time.

Annotation vs raw-profile divergence (fixed observation; annotation artifacts are NOT committed): callgrind_annotate with its default inclusion threshold omits real call edges that the raw profiles record. Observed during preparation: 273 incoming simulated calls to `ClassLeaves::drop` are recorded in the raw profile member `p592-49661249197/cg-grow64-1-sefer.out` of the committed archive `docs/perf/p592_callgrind/results/p592-callgrind-49661249197-49662576270.tar.gz` (raw edge records near lines 11198 and 13745-13746), but the corresponding callgrind_annotate text `incl-grow64-1-sefer.txt` omits them. That annotation file is not committed; it was observed during preparation only and is reproducible only by running `callgrind_annotate` with the default threshold on the same `.out`. The raw profile is authoritative; the digest reads no annotation files at all.

Out-of-scope historical note: an earlier free-side report `docs/perf/P592_CALLGRIND_PROFILE_RESULTS.md` (and its CSV) printed bare percentages (e.g. `~0.48%`) without their numerator/denominator and conflicted with the numbers above; it contained no evidence not re-derivable from the archived raw profiles, so it was moved out of the committable docs into `.rush/legacy/p592-callgrind-profile/` with its bytes preserved exactly. That package is maintained separately.

<!-- P592-GENERATED-END -->
