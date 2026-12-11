# P415 summary: large_dense (20 paired repetitions; one host)
Time ratios are paired geometric means of root ns_per_op; memory uses medians of root peak_rss.
RSS breach iff ratio > 1.10 AND delta > 64 MiB; this is not the advised-byte budget.
| arm | time / sefer | time / mi | peak RSS / sefer | peak delta MiB | dual-guard breach |
|---|---:|---:|---:|---:|---|
| sefer | 1.000000 | 2.818699 | 1.000000 | 0.000 | no |
| sefer_thp4 | 0.918974 | 2.590311 | 1.000008 | 0.016 | no |
| sefer_thp2 | 0.871190 | 2.455622 | 1.000001 | 0.002 | no |
| mi | 0.354774 | 1.000000 | 0.931138 | -133.879 | no |
