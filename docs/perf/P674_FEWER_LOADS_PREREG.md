# P674 — preregistration: fewer dependent loads on the way to a small block

Written before the first dispatch (task #590). It follows from P670: one more dependent
load per call made `wild` 3.2 % slower on Windows (`head/base` 1.0317 [1.0182; 1.0454],
6 hosts), so the three changes that remove loads are built as one experiment.

**Change** (`head`, branch `exp-p674-loads`).

1. A slot of the own-segment bank holds the biased address of the segment's first payload
   byte. One compare replaces the segment check, the load of the segment's kind byte and
   the table of payload starts.
2. The magazine depths of all classes lie in one array; the magazines have a stride of
   1024 bytes instead of 1032.
3. Windows x86-64: the heap pointer is read from a `TlsAlloc` slot in the thread block
   (two loads, the first of them the same in all threads) instead of a `thread_local!`
   cell (three).

**Series.** `p651_pair.yml`, `production-fast` on both sides, the seven G1 scenarios,
6 hosts on Windows and 4 on Linux, notes as in `docs/perf/p674/<system>/prereg.json`, at
most two runs per system. Entry point: direct `GlobalAlloc` calls on a static `SeferAlloc`.

**Decision by the pooled `head/base` time.**

- GO: `wild` on Windows at or below 0.985 with an upper bound below 1.000, and no scenario
  on either system with a point above 1.010 or a lower bound above 1.000.
- NO-GO: `wild` on Windows above 0.995.
- Else the second run, then the same rule; still between: the parts are measured apart
  only if the pooled upper bound of `wild` is below 1.000, otherwise closed.

After a GO the full test suite runs on both systems and the change is written for
`production-fast` only, unless a separate series shows a gain for `production`.

Correction, 2026-12-24, after the dispatch and before any result was read: the first text
quoted one machine's P670 interval as the pooled one. The rules are unchanged.
