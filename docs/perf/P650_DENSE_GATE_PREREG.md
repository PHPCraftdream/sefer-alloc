# P650 preregistration: does `dense-large-huge` join `production-fast`?

Measurement plan only, written before any counted run (2026-12-23, task #592).
Tool and default rules: `docs/perf/P651_PAIR_SLOT_USAGE.md`.

- **Question:** does the density gate make `large_dense` much faster under
  `production-fast` without slowing the seven G1 scenarios?
- **Builds:** both at commit `74e25b93783e7db2960bd4045b6f3a7a16d76b3c`. Base features
  `production-fast`; head features `production-fast dense-large-huge`.
- **Entry point:** the judge arm `sefer_default`, the allocator a program gets as
  `#[global_allocator]`.
- **Scenarios:** the seven of G1 (`grow64 grow1k growmix regrow large wild phase`),
  plus `large_dense`. One dispatch of 6 Linux hosts, at most two.
- **Numbers of the rule:** `docs/perf/p650/prereg.json`.
  - GO: upper bound of head/base at most 0.85 in `large_dense` and at most 1.015
    in every other scenario, and no memory breach.
  - NO-GO: a point above 1.015 in any scenario, or a memory breach (peak of head over base above 1.10 and by more than
    64 MiB). Else undecided: the second dispatch, then no adoption.
- **Activation evidence:** in the diagnostic builds the `dense_gate` record shows
  `opened` 1 and advised bytes above 0 in `large_dense`, and `opened` 0 in the
  others; in the timed arms fewer faults and a higher `anon_huge_peak`.
- **Reported, not decided here:** time and peak against mimalloc. GO is not a claim
  of parity: the tooling run stood near 1.15 of mimalloc in time and 1.12 in peak
  memory (2028 against 1810 MiB; the base 1961). Parity is the goal of the shared
  regions (P646).
- **Known before this file:** one tooling run (51302897285, note "trial", four
  hosts, never evidence) of commit `c87db3b0f`, before the join with the other
  open branches, gave head/base 0.43 to 0.71 in
  `large_dense`, and 1.003 to 1.027 in `large`. The gate was changed after it (a
  closed gate samples ever fewer blocks); the bounds were chosen knowing it.
