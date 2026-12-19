# P609 job summary: scenario `realloc_x2_warm` (80 paired repetitions x 4 arms, one fresh process per arm/sample)

Entry point: installed `#[global_allocator]` via `std::alloc`. Metric: root `ns_per_op` = wall_ns / ops; paired per-rep log-ratio geometric mean with Student-t 95% interval (df = 79, tcrit = 1.990450). Ratios within this one job only; never compared across jobs or hosts.

| ratio | role | point [95% interval] |
|---|---|---:|
| sefer_hpbmin1/sefer | primary | 0.5121 [0.5069; 0.5173] |
| sefer_hpbmin1/sefer_rmmin1 | primary | 0.9762 [0.9658; 0.9868] |
| sefer_rmmin1/sefer | context | 0.5246 [0.5200; 0.5291] |
| sefer/mi | context | 2.8516 [2.7625; 2.9435] |
| sefer_hpbmin1/mi | context | 1.4602 [1.4139; 1.5081] |

| arm | median peak RSS (MiB) | ratio vs sefer | delta vs sefer (MiB) | dual-rule breach (> 1.10 AND > 64 MiB) |
|---|---:|---:|---:|---|
| sefer | 5.1 | 1.0000 | 0.0 | no |
| sefer_rmmin1 | 7.1 | 1.3914 | 2.0 | no |
| sefer_hpbmin1 | 7.1 | 1.3907 | 2.0 | no |
| mi | 20.6 | 4.0313 | 15.5 | no |

Post-timed-region THP coverage proxy (median `anon_huge_pages_kib`; explicitly NOT a fault count):

| arm | median anon_huge_pages_kib |
|---|---:|
| sefer | 0.0 |
| sefer_rmmin1 | 4096.0 |
| sefer_hpbmin1 | 4096.0 |
| mi | n/a (frozen p454 record carries no field) |

O3 path census (DERIVED: chain steps / Large steps with SMALL_MAX=258752) and ReallocMove fresh-advice census medians:

| arm | realloc_calls median | inplace median | move_dest_large_realloc_move median | fresh-advice attempts median |
|---|---:|---:|---:|---:|
| sefer | 16.0 | 3.0 | 2.0 | 0.0 |
| sefer_rmmin1 | 16.0 | 3.0 | 2.0 | 1.0 |
| sefer_hpbmin1 | 16.0 | 3.0 | 2.0 | 1.0 |
| mi | n/a | n/a | n/a | null (no Sefer observer) |

Derived O3 expectations for `realloc_x2_warm`: realloc_calls == 16; inplace + move_dest_large_realloc_move == 5.
- C1 (H1, destination-span THP): hpbmin1/sefer point 0.5121 upper 0.5173 <= 0.6; hpbmin1/rmmin1 [0.9658; 0.9868] covers 1.0; median AnonHugePages sefer 0.0 KiB, hpbmin1 4096.0 KiB -> does not fire
- C2 (H1b, cache-inherited policy): median warm sefer census 0.0 vs cold census median not provided -> does not fire
- C3 (H2, missed in-place): share of sefer warm reps with realloc_inplace == 0 is 0.000 >= 0.95, derived Large steps 5 >= 1 -> does not fire
- C4 (H3, fresh-reservation cost): median sefer census 0.0 > 1, sefer/rmmin1 lower CI 1.8899 > 1.0 -> does not fire
- C5 residual: NO criterion fired -> the cause is NOT in the sefer-side mechanisms enumerated in the design; write the residual into OPEN_ITEMS with the per-rep counter table. NO default change is authorized by ANY outcome; both knobs stay opt-in.

Numbers and flags only; the owner decides. No default change is authorized by ANY outcome (design C5).
