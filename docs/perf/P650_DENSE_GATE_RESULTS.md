# P650 results: `dense-large-huge` joins `production-fast`

2026-12-23, task #592. Preregistration `docs/perf/P650_DENSE_GATE_PREREG.md`; every table is
generated: `docs/perf/P650_DENSE_GATE_DIGEST.md`; raw records `docs/perf/p650/`.
One dispatch (run 51308412468), six Linux hosts, all valid (four EPYC 9V74, one 7763, one 9V45),
source `74e25b93783e7db2960bd4045b6f3a7a16d76b3c`, entry point `sefer_default`.

## Verdict: GO

| scenario | `production-fast` with the gate over without it, pooled [95 % CI] | bound |
|---|---|---|
| `large_dense` | 0.4298 [0.4139; 0.4464] | 0.85 |
| the seven G1 scenarios | points 0.9884 to 1.0036, highest upper bound 1.0110 | 1.015 |

- Peak memory over the base: 2028.3 against 1960.8 MiB in `large_dense` (1.034), equal elsewhere;
  the memory guard holds.
- Activation: the gate opened once in `large_dense` (2.08 GB advised) and never in another
  scenario; page faults 183,474 to 9,111.
- The pause of the closed gate works: 7, 12 and 21 samples in `large`, `wild`, `phase`
  (120, 277 and 572 in the tooling run before it), and `large` is at 0.9985.

## Not reached

- Against mimalloc `large_dense` is at 1.1747 [1.1534; 1.1965] (2.7329 without the gate):
  better, not parity.
- Its peak is 1.12 times mimalloc, above the project's 1.10 rule for that comparison (1.08
  without the gate).
- Both builds of this run still contained the two hot-path changes that P648 rejected and that are
  not in the tree (no loss on Linux in P648). They were the same in both arms.
- No Intel host was drawn in this run. The gate acts only on Linux with THP `madvise`.
