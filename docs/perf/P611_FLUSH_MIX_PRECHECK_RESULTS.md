# P611 C1 `flush-mix` — instruction-count pre-check: NO-GO (measurement-only; the variant is removed)

Task #559. One run of the manual workflow `p611-flush-mix-precheck.yml` (GitHub run 51044021866, a fork of the repository), source commit `be62481dcd84e574ed64509c5c5d534fad1121e7`, tree `bc56a9bfe3c2e79a2ab79c0f2fa10c6878cc5ea0`, Ubuntu x86_64, rustc 1.100.1, valgrind 3.26.0. No timing was taken.

## 1. What was tested

`flush-mix` was an opt-in Cargo feature: on a magazine overflow flush it split the batch by segment and resolved each segment once. Base build `production`, candidate `production flush-mix`, a third build `production internals bench-internals flush-mix` only to prove the path ran. Entry point: `examples/g1_wild_judge`, arm `sefer` (the `GlobalAlloc` methods of `SeferAlloc`), scenarios `growmix`, `wild`, `phase`, seed 1, scale 0.125. The numbers are Callgrind instruction counts of the whole judge process. Binary hashes are in `p611/results/build_identity.json`.

## 2. Criteria, frozen before the data

`growmix` saves at least 20 instructions per overflow flush event; `wild` and `phase` grow by at most 5 basis points (0.05 %).

## 3. Result

| scenario | base Ir | `flush-mix` Ir | delta Ir | overflow events in the candidate path | measured | limit |
|---|---|---|---|---|---|---|
| `growmix` | 87,291,795 | 98,192,032 | +10,900,237 | 22,168 | saving -491.7 Ir per event | at least +20 |
| `wild` | 35,168,291 | 35,187,464 | +19,173 | 0 | growth 5.452 bp of base Ir | at most 5 |
| `phase` | 869,006,438 | 869,812,815 | +806,377 | 385 | growth 9.279 bp of base Ir | at most 5 |

All three criteria fail: **NO-GO**. In `growmix` the candidate runs 12.5 % more instructions than base (10,900,237 of 87,291,795). `wild` never reached the candidate path, so its growth is not the cost of that path.

The feature, its code, test, tools and workflow were removed in the change that added this report.

## 4. Reproduction

`python -B -I docs/perf/p611/p611_digest.py --check` rebuilds `..._summary.csv` from `p611/results/` (the judge records, the Callgrind outputs gzip'd, the workflow's own `verdict.txt`). To rerun the measurement, check out the source commit above and dispatch its workflow.
