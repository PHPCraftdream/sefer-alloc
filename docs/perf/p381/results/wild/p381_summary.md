# P381 job summary: scenario `wild` (10 paired repetitions, one hosted runner; comparisons only inside this job)

Paired per-run log-ratio geometric mean with a Student-t 95% interval (df = 9). The reducer prints numbers and flags only; the GO decision is the parent's (design section 5).
Recorded `ops` per run (distinct values): [8573461].

| treatment | time ratio vs mi (95% interval) | upper <= 1.10 | time ratio vs b (95% interval) | upper <= 1.00 | median peak RSS vs b: ratio | delta (MiB) | RSS breach (ratio > 1.10 AND delta > 64 MiB) |
|---|---|---|---|---|---:|---:|---|
| cache512m | 1.0285 [1.0167; 1.0406] | yes | 0.9928 [0.9833; 1.0023] | no | 1.0005 | 0.1 | no |
| cache1g | 1.0199 [1.0093; 1.0307] | yes | 0.9845 [0.9739; 0.9951] | yes | 1.0006 | 0.1 | no |
| cache2g | 1.0208 [1.0067; 1.0351] | yes | 0.9853 [0.9736; 0.9971] | yes | 1.0007 | 0.1 | no |
| b | 1.0360 [1.0220; 1.0503] | yes | n/a (baseline) | n/a | 1.0000 | 0.0 | n/a |

Median peak RSS (MiB): b 119.2; cache512m 119.3; cache1g 119.3; cache2g 119.3; mi 420.8.

Job flags (wild, criterion: upper treatment/b <= 1.00, no regression): cache512m: does not meet (RSS breach: no); cache1g: MEETS (RSS breach: no); cache2g: MEETS (RSS breach: no)

A timing flag and an RSS breach in the same row are escalated to the owner with these exact numbers; nothing here is a GO.
