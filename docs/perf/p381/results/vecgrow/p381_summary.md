# P381 job summary: scenario `vecgrow` (10 paired repetitions, one hosted runner; comparisons only inside this job)

Paired per-run log-ratio geometric mean with a Student-t 95% interval (df = 9). The reducer prints numbers and flags only; the GO decision is the parent's (design section 5).
Recorded `ops` per run (distinct values): [1408].

| treatment | time ratio vs mi (95% interval) | upper <= 1.10 | time ratio vs b (95% interval) | upper <= 1.00 | median peak RSS vs b: ratio | delta (MiB) | RSS breach (ratio > 1.10 AND delta > 64 MiB) |
|---|---|---|---|---|---:|---:|---|
| cache512m | 0.9732 [0.9574; 0.9892] | yes | 1.0046 [0.9899; 1.0195] | no | 1.0000 | 0.0 | no |
| cache1g | 0.9728 [0.9561; 0.9898] | yes | 1.0042 [0.9938; 1.0147] | no | 1.0000 | 0.0 | no |
| cache2g | 0.9689 [0.9540; 0.9841] | yes | 1.0002 [0.9858; 1.0148] | no | 1.0001 | 0.0 | no |
| b | 0.9687 [0.9553; 0.9824] | yes | n/a (baseline) | n/a | 1.0000 | 0.0 | n/a |

Median peak RSS (MiB): b 289.2; cache512m 289.2; cache1g 289.2; cache2g 289.2; mi 302.0.

Job flags (vecgrow, criterion: upper treatment/b <= 1.00, no regression): cache512m: does not meet (RSS breach: no); cache1g: does not meet (RSS breach: no); cache2g: does not meet (RSS breach: no)

A timing flag and an RSS breach in the same row are escalated to the owner with these exact numbers; nothing here is a GO.
