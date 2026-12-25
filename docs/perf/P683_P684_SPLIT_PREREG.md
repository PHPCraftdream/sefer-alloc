# P683 and P684 — preregistration: the two halves of P682, each alone

Written after P682 was read and before the first dispatch of either series (tasks #590, #634).
P682 measured two changes together: `wild` 0.9421 on the EPYC 7763, but `grow64` 1.0211 over
all processors, which its rule does not allow. Which half gains and which costs is unknown.
These series ask that; they do not reopen P682, and its machines are not pooled in.

**Changes**, each against `main` at `a643e939566765d04578c1405930dcb2388e1a67`:

- P683, tag `measured/p682-m` (`c1469d4693d59b6a16872367dd417b17012bcf5b`): only the array of
  the top blocks.
- P684, tag `measured/p684-l` (`77855a3b67f88693d3c303ce2ce8dec062e20cbc`): only the write
  prefetch of the last line of the next block.

**Series.** For each: `p651_pair.yml`, Windows, `production-fast` on both sides, scenarios
`wild phase grow64`, 10 hosts per run, two runs; notes as in `docs/perf/p683/windows/prereg.json`
and `docs/perf/p684/windows/prereg.json`. A third and a fourth run only while fewer than four
valid EPYC 7763 machines are in; the count of machines decides, never a time. Entry point:
direct `GlobalAlloc` calls on a static `SeferAlloc`.

**Decision, for each series alone** (the rule of P682):

- PASS: `wild` on the EPYC 7763 has a point at or below 0.985 with an upper bound below 1.000,
  and over all processors no scenario has a point above 1.010 or a lower bound above 1.000.
- Otherwise the half is dropped.

If both pass, the one with the lower pooled `wild` goes on. A half that passes is then measured
on the seven G1 scenarios on both systems by the rule of P674 before it ships in
`production-fast`. If neither passes, the EPYC 7763 goes to the owner as a proposed exception,
with P682 as the known price of closing it. No further split of this change is measured.
