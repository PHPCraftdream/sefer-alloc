# Plan: findings of the pre-release review of 2026-12-29

Eight read-only reports (local numbers 37 to 44) reviewed commit `0f327542d`: memory-safety
promises, CI evidence, crates.io readiness, `production-max`, remote frees, small and
over-aligned blocks, the comparison with mimalloc, and the container crates. Every finding
below was checked against the sources or the cited report before it entered the plan. No
report names a defect of the allocator itself.

## Work now, in this order

| order | task | what | why at this place |
|---|---|---|---|
| 1 | #719 | `sefer-concurrent` README: the example does not compile; fix it and keep it as a test | small, independent |
| 2 | #721 | T721: what `bounded-ingress-sweep` costs after the measured window: thread exit, late frees, an idle owner | the exchange slot ends its window before `join` and drops `full_ns`; needed before `production-max` may enter `production-fast` |
| 3 | #720 | README and CHANGELOG: promises that say more than the evidence | after the T717 report, same lines |
| 4 | #724 | side effects of `large-realloc-growth-room`: the density gate stays closed after an in-place growth, more reserved addresses | also before a merge of the bundles |
| 5 | #722 | missing tests: refusal in `sefer-alloc-api`, bundles without test features and in release, `p668_goal.py` `check()`, containers, facade imports | no known defect behind them |
| 6 | #723 | frees of blocks aligned above 16 always take the long path; measure, then decide | a hypothesis; closes without code if the share is small |

T717 decides whether the bundle is slower somewhere. It does not see the cost named in #721
and #724. Outcome: T724 breaks its rule (Large blocks written after grown buffers take 1.069 of
the time), T721 finds no added work but leaves five of 28 cells unproven; the merge of
`production-max` into `production-fast` is off: speedups with a trade-off stay behind their
own flag (owner, 2026-12-29).

## Only on the owner's word

#725, release readiness. The one blocker found: `aligned-vmem` 0.2.0 is published since
2026-08-23, and the tree uses the same number for a newer API that `sefer-platform` and
`sefer-alloc-core` need. Versions, dated changelog sections, the publish order, a consumer
project outside the workspace, and a full CI run on the release commit belong there, together
with #672.

## Not taken, with the reason

- Contention of many producers on one bitmap word, and another slice size for the bounded
  sweep: no load shows either as the bottleneck.
- A third comparison of `production`, `production-fast` and `production-max` as an installed
  global allocator: T717 answers the open decision; a wider study needs a question first.
- Speed work on `EpochRegion`, `ShardedRegion` and `LockFreeRegion`: deprecated types.
- A split of the `production-fast` loss on doubling `realloc` by feature: `large-realloc-growth-room`
  removes the loss on Linux.
- Medium classes for all requests, and the Linux form of `aligned-medium-classes`: measured
  NO-GO (T698, T712).
