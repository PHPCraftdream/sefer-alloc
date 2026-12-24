# P670 — one more dependent load per call makes `wild` 3 % slower on Windows

Measurement only; nothing ships from this experiment (tasks #590, #618). Rules:
`P670_DEPENDENT_LOAD_PREREG.md`. Numbers, commits and machines: `P670_DIGEST.md`
(generated); raw records: `p670/windows/`.

`head` adds one load to each read of the thread's heap pointer. Windows, `production-fast`
on both sides, 6 machines, 12 link orders each, time pooled over the machines:

| scenario | `head/base` |
|---|---|
| `wild` | 1.0317 [1.0182; 1.0454] |
| `phase` | 1.0320 [1.0198; 1.0445] |
| `grow64` | 1.0613 [1.0143; 1.1104] |

**Decision by the registered rule** (point at or above 1.007, lower bound above 1.000):
loads cost time, so the three changes that remove loads are built as one experiment, P674.
The digest prints NO-GO because it judges `head` as if it were an improvement.

The largest loss is on the EPYC 7763 (1 machine: `wild` 1.0475), the smallest on two of the
other five machines (1.0135 on an EPYC 9V45, 1.0186 on a Xeon 8370C). The added step is a shift, a load and an
addition, about six cycles in the chain, so the result bounds the price of one load from above.
