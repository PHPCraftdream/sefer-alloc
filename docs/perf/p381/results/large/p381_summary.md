# P381 job summary: scenario `large` (10 paired repetitions, one hosted runner; comparisons only inside this job)

Paired per-run log-ratio geometric mean with a Student-t 95% interval (df = 9). The reducer prints numbers and flags only; the GO decision is the parent's (design section 5).
Recorded `ops` per run (distinct values): [10374].

| treatment | time ratio vs mi (95% interval) | upper <= 1.10 | time ratio vs b (95% interval) | upper <= 1.00 | median peak RSS vs b: ratio | delta (MiB) | RSS breach (ratio > 1.10 AND delta > 64 MiB) |
|---|---|---|---|---|---:|---:|---|
| cache512m | 0.6520 [0.6237; 0.6816] | yes | 1.0178 [0.9872; 1.0493] | no | 0.9270 | -38.5 | no |
| cache1g | 0.5656 [0.5461; 0.5858] | yes | 0.8830 [0.8524; 0.9147] | yes | 0.9895 | -5.5 | no |
| cache2g | 0.5237 [0.5136; 0.5340] | yes | 0.8175 [0.7977; 0.8379] | yes | 0.9898 | -5.4 | no |
| b | 0.6406 [0.6234; 0.6582] | yes | n/a (baseline) | n/a | 1.0000 | 0.0 | n/a |

Median peak RSS (MiB): b 527.8; cache512m 489.3; cache1g 522.3; cache2g 522.4; mi 1228.2.

Job flags (large, criterion: upper treatment/b <= 1.00, no regression): cache512m: does not meet (RSS breach: no); cache1g: MEETS (RSS breach: no); cache2g: MEETS (RSS breach: no)

A timing flag and an RSS breach in the same row are escalated to the owner with these exact numbers; nothing here is a GO.
