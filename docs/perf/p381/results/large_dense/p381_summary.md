# P381 job summary: scenario `large_dense` (10 paired repetitions, one hosted runner; comparisons only inside this job)

Paired per-run log-ratio geometric mean with a Student-t 95% interval (df = 9). The reducer prints numbers and flags only; the GO decision is the parent's (design section 5).
Recorded `ops` per run (distinct values): [10374].

| treatment | time ratio vs mi (95% interval) | upper <= 1.10 | time ratio vs b (95% interval) | upper <= 1.00 | median peak RSS vs b: ratio | delta (MiB) | RSS breach (ratio > 1.10 AND delta > 64 MiB) |
|---|---|---|---|---|---:|---:|---|
| cache512m | 2.9099 [2.6713; 3.1698] | no | 1.0075 [0.9828; 1.0328] | no | 0.9815 | -35.9 | no |
| cache1g | 2.4577 [2.2535; 2.6804] | no | 0.8509 [0.8113; 0.8924] | yes | 1.0089 | 17.3 | no |
| cache2g | 2.3134 [2.1261; 2.5172] | no | 0.8010 [0.7554; 0.8493] | yes | 1.0090 | 17.4 | no |
| b | 2.8883 [2.6387; 3.1614] | no | n/a (baseline) | n/a | 1.0000 | 0.0 | n/a |

Median peak RSS (MiB): b 1944.2; cache512m 1908.3; cache1g 1961.5; cache2g 1961.6; mi 1810.2.

Job flags (large_dense, criterion: upper treatment/mi <= 1.10): cache512m: does not meet (RSS breach: no); cache1g: does not meet (RSS breach: no); cache2g: does not meet (RSS breach: no)

A timing flag and an RSS breach in the same row are escalated to the owner with these exact numbers; nothing here is a GO.
