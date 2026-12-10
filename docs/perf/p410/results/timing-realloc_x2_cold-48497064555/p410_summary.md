# P410 job summary: kind `timing` scenario `realloc_x2_cold` (40 paired repetitions, one host, one binary)

Paired per-rep log-ratio geometric mean with Student-t 95% interval (df = 39, tcrit = 2.022691). Times include bench-internals instrumentation overhead; not uninstrumented performance. The reducer prints numbers and flags only; the decision is the owner's.

| ratio | point (95% interval) | criterion flag |
|---|---|---|
| sefer_rmmin1/sefer | 0.5748 [0.5624; 0.5876] | yes (upper <= 1.0) |
| sefer_rmmin1/mi | 0.8771 [0.8405; 0.9153] | not an owner criterion |
| sefer_rm1/sefer | 0.5717 [0.5579; 0.5857] | not an owner criterion |
| sefer/mi | 1.5258 [1.4610; 1.5936] | not an owner criterion |

| arm | median peak RSS (MiB) | RSS ratio vs sefer | RSS delta vs sefer (MiB) | breach (ratio>1.10 AND delta>64 MiB) |
|---|---:|---:|---:|---|
| sefer | 5.3 | 1.0000 | 0.0 | no |
| sefer_rmmin1 | 7.3 | 1.3740 | 2.0 | no |
| sefer_rm1 | 7.3 | 1.3726 | 2.0 | no |
| mi | 20.9 | 3.9049 | 15.5 | no |

Memory breach uses the dual rule (ratio > 1.10 AND delta > 64 MiB); a timing win with a breach is escalated to the owner with these numbers, not a GO.
