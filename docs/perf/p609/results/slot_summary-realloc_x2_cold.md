# P609 job summary: scenario `realloc_x2_cold` (80 paired repetitions x 4 arms, one fresh process per arm/sample)

Entry point: installed `#[global_allocator]` via `std::alloc`. Metric: root `ns_per_op` = wall_ns / ops; paired per-rep log-ratio geometric mean with Student-t 95% interval (df = 79, tcrit = 1.990450). Ratios within this one job only; never compared across jobs or hosts.

| ratio | role | point [95% interval] |
|---|---|---:|
| sefer_hpbmin1/sefer | informational | 0.5572 [0.5471; 0.5675] |
| sefer_hpbmin1/sefer_rmmin1 | informational | 0.9740 [0.9571; 0.9913] |
| sefer_rmmin1/sefer | context | 0.5721 [0.5647; 0.5795] |
| sefer/mi | context | 1.1843 [1.1548; 1.2145] |
| sefer_hpbmin1/mi | context | 0.6599 [0.6409; 0.6795] |

| arm | median peak RSS (MiB) | ratio vs sefer | delta vs sefer (MiB) | dual-rule breach (> 1.10 AND > 64 MiB) |
|---|---:|---:|---:|---|
| sefer | 5.1 | 1.0000 | 0.0 | no |
| sefer_rmmin1 | 7.1 | 1.3908 | 2.0 | no |
| sefer_hpbmin1 | 7.1 | 1.3911 | 2.0 | no |
| mi | 20.6 | 4.0290 | 15.5 | no |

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

Derived O3 expectations for `realloc_x2_cold`: realloc_calls == 16; inplace + move_dest_large_realloc_move == 5.

## Preregistered decision criteria (C1-C5; design thresholds)

scenario `realloc_x2_cold` is a control job: the criteria are evaluated on `realloc_x2_warm` only. Control-job context:
- median sefer fresh-advice census: 0.0 (feeds C2 of the realloc_x2_warm job via the reduce argument)

Numbers and flags only; the owner decides. No default change is authorized by ANY outcome (design C5).
