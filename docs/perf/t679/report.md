# P679 Linux VMA map-count census

Checked derivation per the preregistered plan. Net count per process:
live rows intersecting the raw target union (targets disjoint and
fresh), minus distinct baseline rows fully absorbed into those counted
rows; every absorbed baseline row must survive in full outside the
target union with matching permissions and backing. Two-VMA
consistency band: per-target MEDIAN in [1.8, 2.2] with all five
repetitions valid at every N. Nothing here infers a measured ceiling
or approves a policy change.

## Per-population verdict

| population | verdict |
|---|---|
| small | incomplete |
| large1 | consistent |
| large16 | consistent |

## Cells (population x N)

| population | N | valid reps | median net/target | range | verdict |
|---|---|---|---|---|---|
| small | 16 | 5/5 | 2.0000 | 2.0000..2.0000 | consistent |
| small | 64 | 3/5 | 2.0000 | 2.0000..2.0000 | incomplete |
| small | 256 | 5/5 | 2.0000 | 2.0000..2.0000 | consistent |
| large1 | 16 | 5/5 | 2.0000 | 1.9375..2.0000 | consistent |
| large1 | 64 | 5/5 | 1.9844 | 1.9844..2.0000 | consistent |
| large1 | 256 | 5/5 | 1.9961 | 1.9961..2.0000 | consistent |
| large16 | 16 | 5/5 | 1.9375 | 1.9375..2.0000 | consistent |
| large16 | 64 | 5/5 | 2.0000 | 1.9844..2.0000 | consistent |
| large16 | 256 | 5/5 | 2.0000 | 1.9961..2.0000 | consistent |

## Advice outcomes

- small N=16: accepted 80, refused 0, skipped 0
- small N=64: accepted 320, refused 0, skipped 0
- small N=256: accepted 1280, refused 0, skipped 0
- large1 N=16: accepted 80, refused 0, skipped 0
- large1 N=64: accepted 320, refused 0, skipped 0
- large1 N=256: accepted 1280, refused 0, skipped 0
- large16 N=16: accepted 80, refused 0, skipped 0
- large16 N=64: accepted 320, refused 0, skipped 0
- large16 N=256: accepted 1280, refused 0, skipped 0

## Diagnostics

- small-16-1: counted 32, absorbed baseline 0, net 32, per-target 2.0000, whole-process delta 38, sidecar rows 8, other rows 40
- small-16-2: counted 32, absorbed baseline 0, net 32, per-target 2.0000, whole-process delta 38, sidecar rows 8, other rows 40
- small-16-3: counted 32, absorbed baseline 0, net 32, per-target 2.0000, whole-process delta 38, sidecar rows 8, other rows 40
- small-16-4: counted 32, absorbed baseline 0, net 32, per-target 2.0000, whole-process delta 38, sidecar rows 8, other rows 40
- small-16-5: counted 32, absorbed baseline 0, net 32, per-target 2.0000, whole-process delta 38, sidecar rows 8, other rows 40
- small-64-1: invalid (ok) — counted row [140096808419328, 140096812613632) holds bytes outside T at [140096808419328, 140096810516480) not attributable to any absorbed baseline row (new non-target mapping sharing)
- small-64-2: counted 128, absorbed baseline 0, net 128, per-target 2.0000, whole-process delta 148, sidecar rows 22, other rows 54
- small-64-3: counted 128, absorbed baseline 0, net 128, per-target 2.0000, whole-process delta 148, sidecar rows 22, other rows 54
- small-64-4: invalid (ok) — counted row [139810211627008, 139810215821312) holds bytes outside T at [139810211627008, 139810213724160) not attributable to any absorbed baseline row (new non-target mapping sharing)
- small-64-5: counted 128, absorbed baseline 0, net 128, per-target 2.0000, whole-process delta 148, sidecar rows 22, other rows 54
- small-256-1: counted 512, absorbed baseline 0, net 512, per-target 2.0000, whole-process delta 588, sidecar rows 78, other rows 110
- small-256-2: counted 512, absorbed baseline 0, net 512, per-target 2.0000, whole-process delta 588, sidecar rows 78, other rows 110
- small-256-3: counted 512, absorbed baseline 0, net 512, per-target 2.0000, whole-process delta 588, sidecar rows 79, other rows 110
- small-256-4: counted 512, absorbed baseline 0, net 512, per-target 2.0000, whole-process delta 588, sidecar rows 78, other rows 110
- small-256-5: counted 512, absorbed baseline 0, net 512, per-target 2.0000, whole-process delta 588, sidecar rows 78, other rows 110
- large1-16-1: counted 33, absorbed baseline 1, net 32, per-target 2.0000, whole-process delta 32, sidecar rows 0, other rows 33
- large1-16-2: counted 32, absorbed baseline 1, net 31, per-target 1.9375, whole-process delta 31, sidecar rows 0, other rows 33
- large1-16-3: counted 32, absorbed baseline 1, net 31, per-target 1.9375, whole-process delta 31, sidecar rows 0, other rows 33
- large1-16-4: counted 33, absorbed baseline 1, net 32, per-target 2.0000, whole-process delta 32, sidecar rows 0, other rows 33
- large1-16-5: counted 33, absorbed baseline 1, net 32, per-target 2.0000, whole-process delta 32, sidecar rows 0, other rows 33
- large1-64-1: counted 128, absorbed baseline 1, net 127, per-target 1.9844, whole-process delta 127, sidecar rows 0, other rows 33
- large1-64-2: counted 128, absorbed baseline 1, net 127, per-target 1.9844, whole-process delta 127, sidecar rows 0, other rows 33
- large1-64-3: counted 128, absorbed baseline 1, net 127, per-target 1.9844, whole-process delta 127, sidecar rows 0, other rows 33
- large1-64-4: counted 128, absorbed baseline 1, net 127, per-target 1.9844, whole-process delta 127, sidecar rows 0, other rows 33
- large1-64-5: counted 129, absorbed baseline 1, net 128, per-target 2.0000, whole-process delta 128, sidecar rows 0, other rows 33
- large1-256-1: counted 512, absorbed baseline 1, net 511, per-target 1.9961, whole-process delta 511, sidecar rows 0, other rows 33
- large1-256-2: counted 513, absorbed baseline 1, net 512, per-target 2.0000, whole-process delta 512, sidecar rows 0, other rows 33
- large1-256-3: counted 512, absorbed baseline 1, net 511, per-target 1.9961, whole-process delta 511, sidecar rows 0, other rows 33
- large1-256-4: counted 512, absorbed baseline 1, net 511, per-target 1.9961, whole-process delta 511, sidecar rows 0, other rows 33
- large1-256-5: counted 513, absorbed baseline 1, net 512, per-target 2.0000, whole-process delta 512, sidecar rows 0, other rows 33
- large16-16-1: counted 32, absorbed baseline 1, net 31, per-target 1.9375, whole-process delta 31, sidecar rows 0, other rows 33
- large16-16-2: counted 32, absorbed baseline 1, net 31, per-target 1.9375, whole-process delta 31, sidecar rows 0, other rows 33
- large16-16-3: counted 33, absorbed baseline 1, net 32, per-target 2.0000, whole-process delta 32, sidecar rows 0, other rows 33
- large16-16-4: counted 33, absorbed baseline 1, net 32, per-target 2.0000, whole-process delta 32, sidecar rows 0, other rows 33
- large16-16-5: counted 32, absorbed baseline 1, net 31, per-target 1.9375, whole-process delta 31, sidecar rows 0, other rows 33
- large16-64-1: counted 128, absorbed baseline 1, net 127, per-target 1.9844, whole-process delta 127, sidecar rows 0, other rows 33
- large16-64-2: counted 129, absorbed baseline 1, net 128, per-target 2.0000, whole-process delta 128, sidecar rows 0, other rows 33
- large16-64-3: counted 129, absorbed baseline 1, net 128, per-target 2.0000, whole-process delta 128, sidecar rows 0, other rows 33
- large16-64-4: counted 129, absorbed baseline 1, net 128, per-target 2.0000, whole-process delta 128, sidecar rows 0, other rows 33
- large16-64-5: counted 129, absorbed baseline 1, net 128, per-target 2.0000, whole-process delta 128, sidecar rows 0, other rows 33
- large16-256-1: counted 513, absorbed baseline 1, net 512, per-target 2.0000, whole-process delta 512, sidecar rows 0, other rows 33
- large16-256-2: counted 513, absorbed baseline 1, net 512, per-target 2.0000, whole-process delta 512, sidecar rows 0, other rows 33
- large16-256-3: counted 512, absorbed baseline 1, net 511, per-target 1.9961, whole-process delta 511, sidecar rows 0, other rows 33
- large16-256-4: counted 512, absorbed baseline 1, net 511, per-target 1.9961, whole-process delta 511, sidecar rows 0, other rows 33
- large16-256-5: counted 513, absorbed baseline 1, net 512, per-target 2.0000, whole-process delta 512, sidecar rows 0, other rows 33

## Invalid repetitions (fail-closed)

- small-64-1: invalid (counted row [140096808419328, 140096812613632) holds bytes outside T at [140096808419328, 140096810516480) not attributable to any absorbed baseline row (new non-target mapping sharing))
- small-64-4: invalid (counted row [139810211627008, 139810215821312) holds bytes outside T at [139810211627008, 139810213724160) not attributable to any absorbed baseline row (new non-target mapping sharing))

Whole-process deltas and sidecar/other row counts are diagnostic only.
Missing or invalid repetitions are incomplete evidence, never substituted.
