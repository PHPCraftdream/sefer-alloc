# P454 job summary: kind `timing` scenario `realloc_x1p25` (80 paired repetitions, one fresh process per arm/sample)

Entry point: installed `#[global_allocator]` via `std::alloc` (not a direct handle call). Metric: root `ns_per_op` = wall_ns / ops. Paired per-rep log-ratio geometric mean with Student-t 95% interval (df = 79, tcrit = 1.990450).

| ratio | role | point [95% interval] | owner criterion (upper <= 1.00) |
|---|---|---:|---|
| sefer_rmmin1/sefer | informational | 0.9176 [0.8971; 0.9385] | not an owner criterion |
| sefer_rmmin1/mi | context | 1.0061 [0.9759; 1.0372] | not an owner criterion |
| sefer/mi | context | 1.0965 [1.0649; 1.1290] | not an owner criterion |

| arm | median peak RSS (MiB) | ratio vs sefer | delta vs sefer (MiB) | dual-rule breach (ratio > 1.10 AND delta > 64 MiB) |
|---|---:|---:|---:|---|
| sefer | 3.3 | 1.0000 | 0.0 | no |
| sefer_rmmin1 | 3.3 | 0.9959 | -0.0 | no |
| mi | 10.6 | 3.2064 | 7.3 | no |

Memory breach requires BOTH conditions (ratio > 1.10 and delta > 64 MiB vs sefer). Numbers and flags only; the owner decides.
