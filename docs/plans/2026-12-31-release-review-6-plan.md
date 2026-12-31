# Plan: findings of the four reports of 2026-12-31 23:17 (`2183147c0`)

Four read-only reviews (#79 to #82, `docs/research/20261231-2317*` and `-231805-81*`) of the tests that the previous two waves changed. Every finding was checked against the code and the CI files. The previous plan is `2026-12-31-release-review-5-plan.md`.

## What was found

- **No defect in the allocator.** All findings are about tests.
- **Tests that pass without checking what they say** (report 79): B4 "fault while a pooled segment is reused" passed also when no commit was refused, and could ask for up to 2.29 GiB; two B2 batch tests skipped their checks when nothing grew; B3 "full cycle" measured only a part of the cycle.
- **A test that would fail for the wrong reason** (report 81): `large_region_gate` with `medium-classes`, where its 512 KiB block is Small. No CI row had this combination.
- **Tests that used a pointer the contract had already taken away** (report 82): two of `sefer-alloc-api` read and freed through the old pointer after a successful `grow_zeroed`.
- **Claims stronger than the check** (report 80): the last heap slot given back without a thread key; one drop per value in the sharded region.
- **Found on the way:** one test of `r6_sidecar_bitmap` slept its whole limit, twice 60 s, in every run of the full suite on every platform.

## Wave F: before the release, tests and CI only

| Task | Priority | What | Files |
|---|---|---|---|
| #766 | 1 | B4 waits for one proven refusal, then checks success and an unmoved frontier; B2 growth and full batches are mandatory with exactly one commit; B3 counts from the full segment to the refilled one | `tests/lazy_commit_b2_grow.rs`, `tests/lazy_commit_b3_recycle.rs`, `tests/lazy_commit_b4_matrix/recycle.rs` |
| #767 | 1 | a block that is Large in both tables; a CI row with `medium-classes` | `tests/large_region_gate.rs`, `scripts/check-matrix-optin.mjs` |
| #764 | 2 | read and free through the returned pointer; zero tail after a refused and repeated `grow_zeroed` | `sefer-alloc-api/tests/contract.rs`, `refusal.rs` |
| #765 | 2 | count the claims, claim the slot once more after the threads; drops counted per value | `tests/pthread_key_exhausted.rs`, `sefer-concurrent/tests/sharded_remote.rs` |
| #769 | 2 | the supervisor of the child process returns when the child exits; the limit stays | `tests/r6_sidecar_bitmap/child_process.rs` |
| #768 | | landing | |

## Checked and not turned into tasks

- A faster linear model in `size_classes_lookup` and `class_for_small_align_equivalence` (report 81): on Windows CI both take under two seconds in debug. The slow scan is the independent reference; it stays simple.
- A full set of drops in the sharded test (report 80): destruction is deferred, and the test has no guaranteed end of the deferred cleaning. At most one drop per value is what it can prove.
- `cross_thread_free_partial_segment` frees on the owner's thread (report 79): its comment says so, and other tests free from another thread.
- One lock per binary also for tests that do not need it (report 79): the tests take milliseconds.
