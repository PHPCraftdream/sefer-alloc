# P662 preregistration: does `deep-magazine` join `production-fast`?

Written 2026-12-23 before any run, task #590. Design: `docs/perf/P662_DEEP_MAGAZINE.md`.

- **Builds:** both at `273f8a858e8d8e1951fb86692843702a609f3c32`; base `production-fast`, head
  `production-fast deep-magazine`; per-arm judge, entry point `sefer_default`; the seven G1 scenarios; six hosts per system.
- **Activation:** magazine exchanges (`mag_parks` plus `mag_reloads`) of the diagnostic record in `wild`: about 129,000 in
  the base, at most 55,000 in the head. Otherwise the run says nothing about the idea.
- **Rule, Windows** (`docs/perf/p662/windows/prereg.json`): upper bound of head/base in `wild` at most 1.00, every other
  scenario at most 1.015, no memory breach.
- **Rule, Linux** (`docs/perf/p662/linux/prereg.json`): every scenario at most 1.015, no memory breach.
- **GO** needs both systems. An undecided system gets one more run with the same note; still undecided means not
  adopted. NO-GO: a point above 1.015 or a memory breach.
- **Prediction** (a model, not data): `wild` 0.973 to 0.986 on EPYC 7763.
- **After a GO, before it enters the bundle:** heap creation must stop writing the empty slots (25 KiB per heap),
  which needs its own review.
