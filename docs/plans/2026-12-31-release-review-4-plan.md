# Plan: findings of the five reports of 2026-12-31 08:51 (`8a883b8b3`)

Five read-only reviews (#70 to #74, `docs/research/20261231-08*`) of the commit that landed the third review wave. They read Rust sources only. Every finding below was checked against the code, and for CI claims against the workflow files; nothing was run. The previous plan is `2026-12-31-release-review-3-plan.md`.

## What was found

- **No defect in the allocator and no regression.** All work before the release is in tests.
- **One test of the last wave proves nothing** (report 70, confirmed): `switching_the_policy_back_on_counts_the_live_blocks_anew` replaces one block by one of the same size while the policy is off, so the old count equals the right one and the test passes without the recount.
- **Tests of refused commits share process-wide state** (report 72, confirmed, less urgent than reported): armed failures and the counters of commits and releases belong to the process. The four CI rows that run these files with injected failures already use `--test-threads=1`, so CI is not affected. A plain parallel `cargo test` on Windows can fail or pass by chance.
- **Loose checks** (reports 70 to 73): see the tasks.

## Wave D: before the release, tests only

| Task | Priority | What | Files | Waits for |
|---|---|---|---|---|
| #755 | 1 | the recount test with two live blocks after the pause; a test that a block in a region is never counted as live | `tests/large_cache_live.rs`, `tests/large_region_gate.rs` | |
| #756 | 2 | one lock per test binary for the lazy commit tests, then "exactly one commit" instead of "at least one"; header of the B4 file names the features it needs | `tests/lazy_commit_*.rs` | |
| #757 | 3 | `ShardedRegion`: every handle is removed; NUMA: no attempt on any other node; `sefer-alloc-api`: a prefix pattern that shows moved bytes; `ghost-lint`: the reason of `cli/order` | tests of the four crates | |
| #758 | | landing: manifest, inventory, evidence registry if it asks for it, full CI | | #755 to #757 |

The three tasks touch different files and can run at the same time. #756 has the only open question: "exactly one commit" has never been checked on Windows.

## Release

#739 now also waits for #758, so that the release commit is the last one. #672 (owner) waits for nothing.

## Wave B: after the release, measurements

- #736, added: `examples/t721_exit.rs` assumes that the next thread gets the heap of the first and never checks it. Compare slot ids outside the timed parts; split `got_next` and `got_exit`, which now include the late frees and the idle pause. For `heap_fanin_persistent`, mode `exited`: a ready signal after all producers hold their heaps instead of `sleep(1 ms)`.
- #738, added: the zeroed path with `virgin-zero-skip` still goes through the general depot reload, while the ordinary path has a direct one. Lowest priority: no bundle contains the feature.

## Checked and not turned into tasks

- Scan of live Large blocks when the policy is off (report 74): the policy can be switched off only by a test hook, so no user pays for it.
- Refused registration of a cached block (report 70): needs a new hook in shipping code. Reading confirms that the hit is counted only after a successful registration.
- `bench-internals` on four B4 tests (report 72): the tests need its helpers, and the CI row has the feature and pins the count of 21 tests. No coverage was lost, because these tests ran nowhere before.
- README mutation of `sefer-region` tied to the order of names (report 73): another order fails loudly at `readme.contains`, it does not pass silently.
- `grow_zeroed` test tied to the reuse of an address (report 73): intended, otherwise the test could pass on fresh memory.
- Zero bytes on BSD (report 72): agrees with the contract of the crate.
