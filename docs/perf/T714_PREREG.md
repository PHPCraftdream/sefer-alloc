# T714 — `bounded-ingress-sweep` in the `production-fast` bundle, speed: preregistration

Task #710, card 313, written before the runs. T706 found the option GO over
`production` on a load built around remote frees: the owner's longest call falls
from up to 49 ms to 0.36 ms, and the same calls take 1.3 to 2.7 % longer. This
study asks what the option costs elsewhere.

Commit `ad880f1692f8245a0917321b2bac3ca1c7f781a6` on both sides. Base
`production-fast`, head `production-fast bounded-ingress-sweep`; in the null series
the head is the base. P651 slot, order `role-rotated`, ten hosts per run.

| series | system | scenarios |
|---|---|---|
| `t714/exchange_null` | Linux | the four exchange cells below, equal builds |
| `t714/exchange_linux`, `t714/exchange_windows` | both | `exchange_fixed64_t4`, `exchange_fixed64_t8`, `exchange_mixed_t4`, `exchange_mixed_t8` |
| `t714/single_linux`, `t714/single_windows` | both | the seven G1 ones, `small_handoff`, `frag_mix` |

Rule (kind `opt-in`, every scenario a target): head/base at most 1.05, the total
cost T706 allowed; a memory breach is a NO-GO. Judged on EPYC 7763 and 9V74
(Linux), EPYC 7763 and 9V45 (Windows); one run and one top-up each. One rule on top,
because the G1 scenarios have no remote frees and nothing to pay for: a G1 scenario
whose pooled head/base is above 1.015 keeps the option out.

Known before the run: under the old launch order equal builds differed by 7 to
12 % in the Linux exchange cells (T671B). The null series is therefore read first:
a cell whose pooled null ratio is outside [0.98, 1.02] decides nothing on Linux.

Path evidence: the feature list of each job in its record; that the path is taken
under remote frees is shown by the T706 counters. The slot itself has no counter of
slices, so a null result in a single-threaded scenario says only that the option
costs nothing there.

Reading: GO on both systems makes the option a candidate for `production-fast`.
It joins only if the longest call also stays below 1 ms inside that bundle, where
`class-run-records` copies the run records of a whole segment on its eighth drain;
that is a separate study (T715). NO-GO keeps it out and names the scenario;
UNDECIDED keeps it out unless one top-up settles it.
