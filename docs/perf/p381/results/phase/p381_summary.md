# P381 job summary: scenario `phase` (10 paired repetitions, one hosted runner; comparisons only inside this job)

Paired per-run log-ratio geometric mean with a Student-t 95% interval (df = 9). The reducer prints numbers and flags only; the GO decision is the parent's (design section 5).
Recorded `ops` per run (distinct values): [36626747].

| treatment | time ratio vs mi (95% interval) | upper <= 1.10 | time ratio vs b (95% interval) | upper <= 1.00 | median peak RSS vs b: ratio | delta (MiB) | RSS breach (ratio > 1.10 AND delta > 64 MiB) |
|---|---|---|---|---|---:|---:|---|
| cache512m | 1.2347 [1.1767; 1.2956] | no | 1.0497 [0.9850; 1.1186] | no | 0.9950 | -1.6 | no |
| cache1g | 1.1552 [1.1394; 1.1712] | no | 0.9822 [0.9563; 1.0088] | no | 1.0001 | 0.0 | no |
| cache2g | 1.1849 [1.1369; 1.2348] | no | 1.0073 [0.9569; 1.0604] | no | 1.0001 | 0.0 | no |
| b | 1.1762 [1.1415; 1.2120] | no | n/a (baseline) | n/a | 1.0000 | 0.0 | n/a |

Median peak RSS (MiB): b 313.9; cache512m 312.3; cache1g 313.9; cache2g 313.9; mi 546.8.

Job flags (phase, criterion: upper treatment/b <= 1.00, no regression): cache512m: does not meet (RSS breach: no); cache1g: does not meet (RSS breach: no); cache2g: does not meet (RSS breach: no)

A timing flag and an RSS breach in the same row are escalated to the owner with these exact numbers; nothing here is a GO.
