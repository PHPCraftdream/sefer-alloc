# P679 — the P674 changes in `production`: kept, and a little faster

**Verdict by the registered rule** (`P679_FEWER_LOADS_PRODUCTION_PREREG.md`, task #633): the
new magazine layout and, on Windows x86-64, the heap pointer in the thread block stay in
`production`. No scenario has a point above 1.010 (largest: `large`, Windows, 1.0088) or a
lower bound above 1.000, and peak memory is unchanged. Numbers, commits and machines:
`P679_WINDOWS_DIGEST.md`, `P679_LINUX_DIGEST.md` (generated); raw records: `p679/`.

`head/base` time, `production` on both sides, 4 machines per system; the scenarios whose
upper bound is below 1.000:

| scenario | Windows | Linux |
|---|---|---|
| `grow64` | 0.9660 [0.9367; 0.9963] | 0.9875 [0.9827; 0.9923] |
| `wild` | 0.9908 [0.9855; 0.9961] | 0.9952 [0.9909; 0.9996] |
| `phase` | 0.9916 [0.9866; 0.9966] | 0.9827 [0.9673; 0.9983] |

- The digests print UNDECIDED: their general rule wants every upper bound at or below 1.015
  (`large` 1.0195 and 1.0213, `regrow` on Windows 1.0194). The rule of this series was written
  before the data and is the one that decides.
- With 14 cells and no correction for their number, one of them may be below 1.000 by chance.
- Entry point: direct `GlobalAlloc` calls on a static `SeferAlloc`.
