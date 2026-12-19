# P609 job summary: scenario `realloc_x1p25` (80 paired repetitions x 4 arms, one fresh process per arm/sample)

Entry point: installed `#[global_allocator]` via `std::alloc`. Metric: root `ns_per_op` = wall_ns / ops; paired per-rep log-ratio geometric mean with Student-t 95% interval (df = 79, tcrit = 1.990450). Ratios within this one job only; never compared across jobs or hosts.

| ratio | role | point [95% interval] |
|---|---|---:|
| sefer_hpbmin1/sefer | informational | 0.9824 [0.9536; 1.0120] |
| sefer_hpbmin1/sefer_rmmin1 | informational | 0.9853 [0.9551; 1.0164] |
| sefer_rmmin1/sefer | context | 0.9970 [0.9697; 1.0252] |
| sefer/mi | context | 0.3546 [0.3424; 0.3671] |
| sefer_hpbmin1/mi | context | 0.3483 [0.3347; 0.3625] |

| arm | median peak RSS (MiB) | ratio vs sefer | delta vs sefer (MiB) | dual-rule breach (> 1.10 AND > 64 MiB) |
|---|---:|---:|---:|---|
| sefer | 3.3 | 1.0000 | 0.0 | no |
| sefer_rmmin1 | 3.3 | 1.0000 | 0.0 | no |
| sefer_hpbmin1 | 3.3 | 1.0000 | 0.0 | no |
| mi | 10.6 | 3.2043 | 7.3 | no |

Post-timed-region THP coverage proxy (median `anon_huge_pages_kib`; explicitly NOT a fault count):

| arm | median anon_huge_pages_kib |
|---|---:|
| sefer | 0.0 |
| sefer_rmmin1 | 0.0 |
| sefer_hpbmin1 | 0.0 |
| mi | n/a (frozen p454 record carries no field) |

O3 path census (DERIVED: chain steps / Large steps with SMALL_MAX=258752) and ReallocMove fresh-advice census medians:

| arm | realloc_calls median | inplace median | move_dest_large_realloc_move median | fresh-advice attempts median |
|---|---:|---:|---:|---:|
| sefer | 32.0 | 0.0 | 0.0 | 0.0 |
| sefer_rmmin1 | 32.0 | 0.0 | 0.0 | 0.0 |
| sefer_hpbmin1 | 32.0 | 0.0 | 0.0 | 0.0 |
| mi | n/a | n/a | n/a | null (no Sefer observer) |

Derived O3 expectations for `realloc_x1p25`: realloc_calls == 32; inplace + move_dest_large_realloc_move == 0.

## Preregistered decision criteria (C1-C5; design thresholds)

scenario `realloc_x1p25` is a control job: the criteria are evaluated on `realloc_x2_warm` only. Control-job context:
- median sefer fresh-advice census: 0.0 (feeds C2 of the realloc_x2_warm job via the reduce argument)

Numbers and flags only; the owner decides. No default change is authorized by ANY outcome (design C5).
