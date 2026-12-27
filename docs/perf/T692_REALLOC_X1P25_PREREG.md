# Which `production-fast` extra slows `realloc_x1p25` (task #692)

Written before any dispatch. Source: the T659 series
([results](T659_PAIRED_SERIES_RESULTS.md)): head/base 1.12 to 1.20 in all ten
jobs, but no job passed its per-seed control.

## Method

- Paired slot (`.github/workflows/p651_pair.yml`, tools from
  `wave-f-20261226`), Linux, `hosts=10`, base `production`, base and head at
  commit `3da98addb3da`, scenario `realloc_x1p25` only.
- One seed (`1`). The scenario does identical work for every seed, so eight
  seeds only split the launches into eight single-launch control cells that
  all had to pass. One seed keeps the same rules and gives the control eight
  times the launches. The bounds are unchanged by this choice.
- Four series: `production-fast`, and `production` plus every extra except one
  of `small-lane-batch`, `class-run-records`, `peak-retention` (which also
  removes `large-region`, its dependant). The Large-only and Windows-only
  extras cannot act on a 64 B to 96 KiB chain on Linux and are not tested
  separately.
- One directory per series under `docs/perf/t692/`, each with its
  `prereg.json`; one run per series.

## Reading

A feature is nominated when, in the same preregistered CPU class, the `full`
series is NO-GO (point above 1.05) and the series without it is GO. Anything
else nominates nothing. Nomination is not proof of the mechanism.
