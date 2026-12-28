# T707 — two opt-ins on the processor class they lack: preregistration

Task #707, written before the runs and after seeing T698D and T701. Both studies
ended UNDECIDED only because one processor class had too few valid jobs; what
those jobs showed is known. This is a separate study: its verdict uses new
records only and adds nothing to the old ones.

| series | os | base | head | target | class judged |
|---|---|---|---|---|---|
| `t707/aligned_64k_windows` | Windows | `production-fast` | `production-fast aligned-medium-classes` | `aligned_64k` head/mi at most 1.10 | EPYC 9V45 |
| `t707/realloc_x2_linux` | Linux | `production` | `production large-realloc-growth-room` | `realloc_x2_warm` head/mi at most 1.10 | EPYC 9V74 |

Scenarios, seeds, hosts, control and the one optional top-up are those of T698D
and T701. Only the missing class is judged: EPYC 7763 already has its word (GO)
in both studies. Base and head are the commit that adds this file (tag
`measured/t707`), not the commits measured before.

Reading. GO: the option meets its target on both classes, each class from its own
study. Anything else is reported as it is, and no third study of this question
follows for lack of hosts. A GO does not add an option to `production-fast`: that
changes the bundle, needs its own measurement of the whole bundle, and has to
weigh the known cost of `large-realloc-growth-room` on `realloc_x1p25` (1.07).
