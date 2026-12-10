# P410 job summary: kind `guard` scenario `large_dense` (10 paired repetitions, one host, one binary)

Paired per-rep log-ratio geometric mean with Student-t 95% interval (df = 9, tcrit = 2.262157). Times include bench-internals instrumentation overhead; not uninstrumented performance. The reducer prints numbers and flags only; the decision is the owner's.

| ratio | point (95% interval) | criterion flag |
|---|---|---|
| sefer_rmmin1/sefer | 1.0002 [0.9962; 1.0042] | no (upper > 1.0) |
| sefer_rmmin1/mi | 1.7815 [1.7708; 1.7923] | not an owner criterion |

| arm | median peak RSS (MiB) | RSS ratio vs sefer | RSS delta vs sefer (MiB) | breach (ratio>1.10 AND delta>64 MiB) |
|---|---:|---:|---:|---|
| sefer | 1944.4 | 1.0000 | 0.0 | no |
| sefer_rmmin1 | 1944.4 | 1.0000 | 0.0 | no |
| mi | 1810.3 | 0.9311 | -134.0 | no |

Memory breach uses the dual rule (ratio > 1.10 AND delta > 64 MiB); a timing win with a breach is escalated to the owner with these numbers, not a GO.
