# Seeded paired series: control rule amendment before opening the data (task #694)

Applies to every dispatched series of T668, T670 and T671 (eight seeds each).
When this was written the runs were queued or running, one had finished, and no
artifact, digest or timing of any of them had been opened. The reason comes only
from the already published T659 data.

## Why

The control gate asks each seed on its own for base-again/base in
[0.985, 1.015]. With eight seeds that is one launch per arm, round and seed, and
all eight must pass. On T659 `wild` 4 of 10 jobs pass; the same window on the
whole job (geometric mean over seeds) passes 10 of 10. The gate rejects launch
noise, not bad machines, so most series would end UNDECIDED whatever they
measured.

## Rule for these series

1. A scenario's control holds when the job's base-again/base geometric mean over
   all seeds and rounds is in [0.985, 1.015]. The per-seed values are printed
   and decide nothing.
2. If a preregistered CPU class has fewer than 3 completed jobs, one more run
   with the same inputs is added. Only the number of jobs per class decides
   this, never a time. The two runs are then judged together, once.
3. Targets, bounds, classes, memory rule and verdict words do not change.
4. T659 and T692 keep their published verdicts.

The digest tool must apply this rule, with tests, before any of the data is
opened.
