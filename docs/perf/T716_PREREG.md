# T716 — the `realloc` doubling chain in `production-fast`, Linux: preregistration

Task #714, cards 310 and 314, written before the runs and after seeing T697, T701,
T707 and T713. Linux, the same commit on both sides, P651 slot, order
`role-rotated`, ten hosts per run.

| series | base | head | scenarios |
|---|---|---|---|
| `t716/chain` | `production` | `production-fast` | `realloc_x2_cold`, `realloc_x2_warm` |
| `t716/room` | `production-fast` | `production-fast large-realloc-growth-room` | the same two and the seven G1 ones |

## Why

- Card 310: T697 read the chain at 1.19 of `production`. It ran on the launch order
  that started `head` after mimalloc about twice as often as `base`. On the same
  slot `realloc_x1p25` read 1.09, on the corrected one 1.014 (T713).
- Card 314: `large-realloc-growth-room` brings the warm chain to 0.024 of
  `production` (T701). It was never measured with the features of `production-fast`,
  two of which (`large-region`, `dense-large-huge`) also decide where a growing Large
  block goes.

## Rule

Kind `opt-in`, every scenario a target, head/base at most 1.05, a memory breach is a
NO-GO. Judged on EPYC 7763 and 9V74, each class from its own jobs; one run and one
top-up per series. For `room` two rules on top: the upper bound of the pooled
`realloc_x2_warm` must be below 1.00, and no G1 scenario may read above 1.015 pooled.

The control of each job (`base_again` against `base`) is the only guard against a
slot bias here; T713 passed its null series on two other short scenarios.

## Reading

- `chain` GO closes the `realloc` half of card 310. NO-GO keeps it open with a gap
  that is real; the shares of the four features in T697 are then to be read again.
- `room` GO makes the option a candidate for `production-fast` on Linux; joining is
  a separate decision. NO-GO keeps it a separate option and names the scenario.
- UNDECIDED after the top-up is recorded as such; the series is not repeated.
