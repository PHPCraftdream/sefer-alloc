# P679 — preregistration: the P674 changes in `production`

Written before the first dispatch (task #633). P674 was a GO for `production-fast`. Two of
its changes cost no memory and touch plain `production`: the new magazine layout (all
depths in one array) and, on Windows x86-64, the heap pointer in a slot of the thread block.
The third, the biased own-segment bank, needs `free-lane-own-bank` (P676).

**Series.** `p651_pair.yml`, `production` on both sides, base `measured/p674-base`, head the
P674 branch with the thread-block slot switched on for every build, the seven G1 scenarios,
4 hosts per system, notes as in `docs/perf/p679/<system>/prereg.json`, at most two runs per
system. Entry point: direct `GlobalAlloc` calls on a static `SeferAlloc`.

**Decision by the pooled `head/base` time, per system.**

- Keep in `production`: no scenario has a point above 1.010 or a lower bound above 1.000,
  and memory is within the rule of P651. A gain is claimed only for a scenario whose upper
  bound is below 1.000.
- Otherwise the second run, then the same rule; still not met: `production` keeps the old
  layout and the `thread_local!` cell behind the feature gate.
