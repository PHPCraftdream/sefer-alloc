# P681 — preregistration: `wild` against mimalloc on Windows, per processor

Written before the first dispatch (task #590). P674 gave `wild` 1.0455 [1.0196; 1.0721] of
mimalloc's time over six Windows machines, but the EPYC 7763, the processor with the largest
gap, was one machine of the six (1.0943), so it has no interval over machines.

**Question.** Is the time of `wild` with `production-fast` within 1.10 of mimalloc's on every
Windows processor the runners give?

**Series.** `p651_pair.yml`, Windows, 10 hosts per run, scenario `wild` only, note as in
`docs/perf/p681/windows/prereg.json`, `production-fast` on both sides. Base: the build before
the P674 changes, tag `measured/p674-base`
(`72728e4efb0762c4c5702f231d943eaafb4fec90`). Head: the merge commit that brings P674 into
`main`; its id is added here before the dispatch. mimalloc comes from the same judge. Entry
point: direct `GlobalAlloc` calls on a static `SeferAlloc`.

**Size.** Two runs. A third run only if the two hold fewer than three valid EPYC 7763
machines; the count of machines decides, never a time. The machines of P674 are not pooled in.

**Decision by `head/mi`.**

- MET: the upper bound is at most 1.10 pooled, and in every processor class with at least
  three valid machines, the EPYC 7763 among them.
- NOT MET: a class with at least three valid machines has its upper bound above 1.10. The
  report says whether its point is above 1.10 too (a real gap) or only the bound (too few
  machines), and the class goes to the owner as it is.
- OPEN: fewer than three valid EPYC 7763 machines after the third run.

Classes with fewer than three machines are listed, not judged. No bound moves after the data.

**Reported without a rule:** `head/base` for `wild`, a second measurement of P674's 0.976;
peak commit.

Addition, 2026-12-24, before the first dispatch: the head is `a643e939566765d04578c1405930dcb2388e1a67`
(upstream PR 693). The rules stand.
