# P676 — preregistration: `free-lane-own-bank` in `production`

Written before the first dispatch (task #623, `OPEN_ITEMS.md` item 171).

**Question.** `free-lane-own-bank` finds the segment of a freed block with one lookup. It
uses the same 8 KiB as the table it replaces, so it costs no memory, yet it is switched on
only through `production-fast`. A prototype alone gave `wild` 0.910 and `growmix` 0.910
against `production` on Linux, `grow64` 1.009; its raw data was not kept.

**Series.** `p651_pair.yml`, the same commit on both sides, base `production`, head
`production free-lane-own-bank`, the seven G1 scenarios, 4 hosts per system, notes as in
`docs/perf/p676/<system>/prereg.json`, at most two runs per system. Entry point: direct
`GlobalAlloc` calls on a static `SeferAlloc`.

**Decision by the pooled `head/base` time.**

- GO: on both systems the upper bound of `wild` is below 1.000, no scenario has a point
  above 1.015, and memory is within the rule of P651. Then the feature joins `production`
  with the refreshed Ir baseline and README table.
- NO-GO: `wild` has a point above 1.000 on either system, or a scenario has a lower bound
  above 1.000 with a point above 1.015, or memory is breached.
- Else the second run, then the same rule; still undecided: the feature stays where it is.

Addition, 2026-12-24, before the dispatch: both sides are the commit tagged `measured/p676`,
which holds the P674 changes; the bank there answers with one compare. The rules stand.
