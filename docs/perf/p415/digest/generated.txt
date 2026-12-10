### Generated P415 measurement digest (recomputed from committed raw records)

Paired geometric means of root ns_per_op with 95% Student-t intervals over per-rep log ratios (20 pairs per scenario, one host per scenario job; hosts are NOT pooled).
Memory: medians of root peak_rss against `sefer`; violation iff ratio > 1.10 AND delta > 64 MiB.

#### large
cpu: AMD EPYC 7763 64-Core Processor (4 logical cores); kernel: Linux 7.0.0-1020-azure x86_64 GNU/Linux; pairs: 20

| arm | time / sefer [95% CI] | time / mi [95% CI] | peak RSS median MiB | RSS / sefer | delta MiB | memory rule | faults median | anon huge peak median MiB |
|---|---|---|---:|---:|---:|---|---:|---:|
| sefer | 1.0000 [1.0000; 1.0000] | 0.6648 [0.6555; 0.6742] | 527.9 | 1.0000 | 0.0 | ok | 4412 | 510.0 |
| sefer_thp4 | 1.1167 [1.0984; 1.1353] | 0.7423 [0.7326; 0.7522] | 626.9 | 1.1876 | 99.0 | VIOLATION | 4229 | 610.0 |
| sefer_thp2 | 1.1653 [1.1483; 1.1826] | 0.7747 [0.7629; 0.7866] | 680.8 | 1.2898 | 153.0 | VIOLATION | 3689 | 666.0 |
| mi | 1.5043 [1.4832; 1.5257] | 1.0000 [1.0000; 1.0000] | 1228.3 | 2.3269 | 700.4 | VIOLATION | 841 | 1224.0 |

#### large_dense
cpu: AMD EPYC 7763 64-Core Processor (4 logical cores); kernel: Linux 7.0.0-1024-azure x86_64 GNU/Linux; pairs: 20

| arm | time / sefer [95% CI] | time / mi [95% CI] | peak RSS median MiB | RSS / sefer | delta MiB | memory rule | faults median | anon huge peak median MiB |
|---|---|---|---:|---:|---:|---|---:|---:|
| sefer | 1.0000 [1.0000; 1.0000] | 2.8187 [2.7722; 2.8660] | 1944.2 | 1.0000 | 0.0 | ok | 203912 | 1232.0 |
| sefer_thp4 | 0.9190 [0.9017; 0.9366] | 2.5903 [2.5256; 2.6566] | 1944.2 | 1.0000 | 0.0 | ok | 168655 | 1356.0 |
| sefer_thp2 | 0.8712 [0.8620; 0.8805] | 2.4556 [2.4177; 2.4942] | 1944.2 | 1.0000 | 0.0 | ok | 152302 | 1412.0 |
| mi | 0.3548 [0.3489; 0.3607] | 1.0000 [1.0000; 1.0000] | 1810.3 | 0.9311 | -133.9 | ok | 1132 | 1806.0 |

