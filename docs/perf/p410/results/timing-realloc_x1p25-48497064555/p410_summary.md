# P410 job summary: kind `timing` scenario `realloc_x1p25` (40 paired repetitions, one host, one binary)

Paired per-rep log-ratio geometric mean with Student-t 95% interval (df = 39, tcrit = 2.022691). Times include bench-internals instrumentation overhead; not uninstrumented performance. The reducer prints numbers and flags only; the decision is the owner's.

| ratio | point (95% interval) | criterion flag |
|---|---|---|
| sefer_rmmin1/sefer | 0.9608 [0.9347; 0.9876] | yes (upper <= 1.0) |
| sefer_rmmin1/mi | 0.7049 [0.6892; 0.7209] | not an owner criterion |
| sefer_rm1/sefer | 0.9503 [0.9231; 0.9783] | not an owner criterion |
| sefer/mi | 0.7336 [0.7129; 0.7549] | not an owner criterion |

| arm | median peak RSS (MiB) | RSS ratio vs sefer | RSS delta vs sefer (MiB) | breach (ratio>1.10 AND delta>64 MiB) |
|---|---:|---:|---:|---|
| sefer | 3.5 | 1.0000 | 0.0 | no |
| sefer_rmmin1 | 3.5 | 1.0011 | 0.0 | no |
| sefer_rm1 | 3.5 | 1.0000 | 0.0 | no |
| mi | 8.9 | 2.5088 | 5.3 | no |

Memory breach uses the dual rule (ratio > 1.10 AND delta > 64 MiB); a timing win with a breach is escalated to the owner with these numbers, not a GO.
