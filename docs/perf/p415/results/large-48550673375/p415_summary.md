# P415 summary: large (20 paired repetitions; one host)
Time ratios are paired geometric means of root ns_per_op; memory uses medians of root peak_rss.
RSS breach iff ratio > 1.10 AND delta > 64 MiB; this is not the advised-byte budget.
| arm | time / sefer | time / mi | peak RSS / sefer | peak delta MiB | dual-guard breach |
|---|---:|---:|---:|---:|---|
| sefer | 1.000000 | 0.664782 | 1.000000 | 0.000 | no |
| sefer_thp4 | 1.116665 | 0.742338 | 1.187563 | 99.008 | YES |
| sefer_thp2 | 1.165337 | 0.774695 | 1.289762 | 152.955 | YES |
| mi | 1.504253 | 1.000000 | 2.326869 | 700.408 | YES |
