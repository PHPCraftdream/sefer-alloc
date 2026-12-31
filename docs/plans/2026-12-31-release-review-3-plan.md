# Plan: findings of the eight reports of 2026-12-31 (`326982c86`)

Eight read-only reviews (#62 to #69, `docs/research/20261231-*`) of the commit that landed the second review wave. The reports read Rust sources only. Every finding below was checked against the code, and the questions "did this test really run" against the logs of the full CI run 52836276432. The previous plan is `2026-12-30-release-review-2-plan.md`.

## What was found

- **One defect** (report 66, confirmed by reading, no test yet): with `production` plus the experimental `large-reserved-capacity`, a Large block that grows in place is not added to the count of live bytes, but its whole grown size is taken off when it is freed. The cache then believes the program uses less memory and keeps less. Speed and retention only, no memory corruption. No bundle contains the feature.
- **The same count is wrong in plain `production` too** (found while #748 was reviewed): a block aligned to 4 MiB or more is taken off when freed but was never added, a request the system refuses stays in the count for ever, and a cached block Windows cannot restore is replaced by one that is not counted. Also speed and retention only. All part of #748.
- **One real gap in CI** (report 68 suspected it, the logs confirm it): the tests of refused commits in small segments run nowhere. On Windows the four files report 0 tests in every row; on Linux `lazy_commit_b4_matrix` runs 21 tests that return at once. `primordial-lazy-commit` is part of `production`, so this path ships. No failure is known.
- **One test that can pass without testing** (report 69): concurrent removal in `ShardedRegion`.
- **Small gaps** in tests and comments (reports 62, 63, 64, 68, 69).
- **Ideas for speed** (reports 65, 66, 67): measurements after the release.

## Wave C: before the release

| Task | Priority | What | Main files | Waits for |
|---|---|---|---|---|
| #748 | 1 | count the growth of a Large block with `large-reserved-capacity`; test with two live blocks | `realloc_fastpath.rs`, `large_cache_adaptive.rs`, `tests/large_reserved_capacity.rs` | |
| #749 | 1 | a Windows row for the lazy commit tests, repair what it shows; look for other files that run 0 tests everywhere | `.github/actions/ci-test-windows`, `tests/lazy_commit_*.rs` | |
| #750 | 2 | `sefer-concurrent`: removal tests that must remove something, two threads with one handle; exact words about the queue lock | `crates/containers/sefer-concurrent/**` | |
| #751 | 3 | `sefer-region` import without `};`, `ghost-lint` reason of R1 and choice of the fixture directory, `sefer-alloc-api` growth from size 0 | `tests/` of the three crates | |
| #752 | 3 | zero bytes on BSD only where the crate promises them; NUMA refusal followed by an ordinary reservation, through the allocator | `aligned-vmem/tests/smoke.rs`, one new test | |
| #753 | | landing: evidence registry, manifest, full CI | | #748 to #752 |

#748 to #752 touch different files, except `CHANGELOG.md` and the test inventory, and can run at the same time. #749 has the only open size: tests that never ran may fail.

## Release

Unchanged, but #739 now also waits for #753: #672 (owner) and #753, then #739, then #725. #672 does not wait for wave C.

## Wave B: after the release, measurements

| Task | Added from these reports | Waits for |
|---|---|---|
| #736 | repair the `exited` mode of `heap_fanin_persistent`: a producer can take the heap the owner has just left, so part of the frees are own frees; slot ids and counters in the diagnostic variant (67) | #725 |
| #737 | `Keep` against `Release` with the same peak retention; how often two cached spans tie in size but differ in reserve (66) | #725 |
| #747 | nothing | #725 |
| #738 | the repeated check after an empty depot; direct flush from the depot at thread exit (65) | #747 |
| #754 | new: the prefetch of a stale slot when the magazine becomes empty; single evictions above 4096 bytes (65) | #747 |

## Checked and not turned into tasks

- Tests the reports ask to confirm did run in 52836276432: the README examples of `sefer-region` with and without `std`, the refusal and panic tests of `sefer-alloc-api`, `r8_terminal_global`, `realloc` with a refused request, `linux_decommit_zero_contract` (x86_64 and ARM64), `policy_oracle_linux`, `r10_active_kind_numa_fallback`. A passed test may still have returned early; that was checked only for the lazy commit files.
- Tests of a real NUMA kernel run only in the weekly job.
- Early exit at an exact fit in the Large cache: already there with `large-cache-adaptive`, which every bundle contains.
- Batch search for the oldest cached spans: no measurement shows that the search costs anything next to the system calls.
- Faster `LockFreeRegion`, `EpochRegion` and `ShardedRegion`: the types are deprecated and no user asks for it.
- Shared counter in `Region::new`, iteration over regions with holes: described in the README; no measurement asks for a change.
- Repeated computation without `free-lane-own-bank`: every bundle contains that feature.
