# P454 job summary: kind `guard` scenario `phase` (80 paired repetitions, one fresh process per arm/sample)

Entry point: installed `#[global_allocator]` via `std::alloc` (not a direct handle call). Metric: root `ns_per_op` = wall_ns / ops. Paired per-rep log-ratio geometric mean with Student-t 95% interval (df = 79, tcrit = 1.990450).

| ratio | role | point [95% interval] | owner criterion (upper <= 1.00) |
|---|---|---:|---|
| sefer_rmmin1/sefer | primary | 0.9985 [0.9932; 1.0039] | no |
| sefer_rmmin1/mi | context | 1.1925 [1.1860; 1.1992] | not an owner criterion |
| sefer/mi | context | 1.1943 [1.1863; 1.2024] | not an owner criterion |

| arm | median peak RSS (MiB) | ratio vs sefer | delta vs sefer (MiB) | dual-rule breach (ratio > 1.10 AND delta > 64 MiB) |
|---|---:|---:|---:|---|
| sefer | 297.5 | 1.0000 | 0.0 | no |
| sefer_rmmin1 | 297.5 | 1.0000 | -0.0 | no |
| mi | 546.5 | 1.8370 | 249.0 | YES |

Memory breach requires BOTH conditions (ratio > 1.10 and delta > 64 MiB vs sefer). Numbers and flags only; the owner decides.
