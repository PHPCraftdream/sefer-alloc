# P410 job summary: kind `guard` scenario `vecgrow` (10 paired repetitions, one host, one binary)

Paired per-rep log-ratio geometric mean with Student-t 95% interval (df = 9, tcrit = 2.262157). Times include bench-internals instrumentation overhead; not uninstrumented performance. The reducer prints numbers and flags only; the decision is the owner's.

| ratio | point (95% interval) | criterion flag |
|---|---|---|
| sefer_rmmin1/sefer | 0.9844 [0.9815; 0.9873] | yes (upper <= 1.0) |

| arm | median peak RSS (MiB) | RSS ratio vs sefer | RSS delta vs sefer (MiB) | breach (ratio>1.10 AND delta>64 MiB) |
|---|---:|---:|---:|---|
| sefer | 289.2 | 1.0000 | 0.0 | no |
| sefer_rmmin1 | 289.2 | 0.9999 | -0.0 | no |
| mi | 302.0 | 1.0443 | 12.8 | no |

Memory breach uses the dual rule (ratio > 1.10 AND delta > 64 MiB); a timing win with a breach is escalated to the owner with these numbers, not a GO.
