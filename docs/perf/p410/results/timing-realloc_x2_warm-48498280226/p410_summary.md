# P410 job summary: kind `timing` scenario `realloc_x2_warm` (40 paired repetitions, one host, one binary)

Paired per-rep log-ratio geometric mean with Student-t 95% interval (df = 39, tcrit = 2.022691). Times include bench-internals instrumentation overhead; not uninstrumented performance. The reducer prints numbers and flags only; the decision is the owner's.

| ratio | point (95% interval) | criterion flag |
|---|---|---|
| sefer_rmmin1/sefer | 0.5550 [0.5385; 0.5721] | yes (upper <= 1.0) |
| sefer_rmmin1/mi | 1.0434 [0.9832; 1.1074] | not an owner criterion |
| sefer_rm1/sefer | 0.5596 [0.5387; 0.5812] | not an owner criterion |
| sefer/mi | 1.8800 [1.7830; 1.9823] | not an owner criterion |

| arm | median peak RSS (MiB) | RSS ratio vs sefer | RSS delta vs sefer (MiB) | breach (ratio>1.10 AND delta>64 MiB) |
|---|---:|---:|---:|---|
| sefer | 5.3 | 1.0000 | 0.0 | no |
| sefer_rmmin1 | 7.3 | 1.3754 | 2.0 | no |
| sefer_rm1 | 7.3 | 1.3768 | 2.0 | no |
| mi | 20.9 | 3.9168 | 15.5 | no |

Memory breach uses the dual rule (ratio > 1.10 AND delta > 64 MiB); a timing win with a breach is escalated to the owner with these numbers, not a GO.
