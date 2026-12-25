# P682 — preregistration: the top block of every magazine in one array

Written before the code was finished and before the first dispatch (tasks #590, #634). P681 left
one Windows processor outside the goal: `wild` of `production-fast` on the EPYC 7763 at 1.1153
[1.1022; 1.1285] of mimalloc's time. To bring the upper bound to 1.10 the time there must fall
by about 2.5 %.

**Change** (`head`, two commits, each measurable alone).

- `m`: an array holds the top block of every magazine, so the way from the size class to the
  returned pointer is one load instead of two (depth, then slot). One more store per `alloc`
  and per `free`; about 400 bytes per heap.
- `ml`: `m`, and the write prefetch of the next block also covers the line of its last byte
  (P631 measured this alone on a Linux 7763: 0.9921 [0.9895; 0.9947]).

**Series.** `p651_pair.yml`, Windows, `production-fast` on both sides, base `main` at
`a643e939566765d04578c1405930dcb2388e1a67`, head `ml`; scenarios `wild phase grow64`; 10 hosts
per run; note as in `docs/perf/p682/windows/prereg.json`. Runs are added until six valid EPYC
7763 machines are in, at most four runs; the count of machines decides, never a time. `m` alone
is measured only after a pass, to see whether it is needed. Entry point: direct `GlobalAlloc`
calls on a static `SeferAlloc`.

**Decision by `head/base` of `wild` on the EPYC 7763, all runs together.**

- STOP: the point is above 0.985. The change is dropped, and the processor goes to the owner as
  a proposed exception.
- PASS: the point is at or below 0.985 with an upper bound below 1.000, and over all
  processors no scenario has a point above 1.010 or a lower bound above 1.000. Then the seven
  G1 scenarios follow on both systems by the rule of P674 before anything ships.
- Neither, or fewer than six such machines after four runs: dropped as unproven.

**Expectation, stated in advance:** 1 to 2 %; a pass alone may still leave the 7763 above 1.10.
The change has no switch at run time, so every measured call takes it; that the compiler really
loads the returned pointer from the new array is read from a disassembly of the head build, made
by a separate CI job before the first dispatch.
