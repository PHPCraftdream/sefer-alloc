# P454 job summary: kind `timing` scenario `realloc_x2_warm` (80 paired repetitions, one fresh process per arm/sample)

Entry point: installed `#[global_allocator]` via `std::alloc` (not a direct handle call). Metric: root `ns_per_op` = wall_ns / ops. Paired per-rep log-ratio geometric mean with Student-t 95% interval (df = 79, tcrit = 1.990450).

| ratio | role | point [95% interval] | owner criterion (upper <= 1.00) |
|---|---|---:|---|
| sefer_rmmin1/sefer | primary | 0.4720 [0.4671; 0.4768] | yes |
| sefer_rmmin1/mi | context | 1.3650 [1.3129; 1.4191] | not an owner criterion |
| sefer/mi | context | 2.8921 [2.7837; 3.0047] | not an owner criterion |

| arm | median peak RSS (MiB) | ratio vs sefer | delta vs sefer (MiB) | dual-rule breach (ratio > 1.10 AND delta > 64 MiB) |
|---|---:|---:|---:|---|
| sefer | 5.1 | 1.0000 | 0.0 | no |
| sefer_rmmin1 | 7.1 | 1.3914 | 2.0 | no |
| mi | 20.6 | 4.0344 | 15.5 | no |

Memory breach requires BOTH conditions (ratio > 1.10 and delta > 64 MiB vs sefer). Numbers and flags only; the owner decides.
