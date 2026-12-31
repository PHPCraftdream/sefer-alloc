# Plan: findings of the four reports of 2026-12-31 10:33 (`8a883b8b3`)

Four read-only reviews (#75 to #78, `docs/research/20261231-1033*`): binding a thread to its heap, borders of the size classes, zeroed memory, regions after a peak. Every finding was checked against the code and the CI files. The previous plan is `2026-12-31-release-review-4-plan.md`.

## What was found

- **No defect in the allocator.**
- **Two tests expect the wrong class** (report 76, confirmed by reading; the new Windows row found a third such check in `size_classes_lookup`). With `aligned-medium-classes` and without `medium-classes`, as in `production-max`, Windows has six more classes that only requests with an alignment above 16 may use. The models in `size_classes_lookup` and `class_for_small_align_equivalence` search them for every alignment. The allocator is right. No CI row ran these files in that configuration, so nobody saw it.
- **Missing tests** (reports 75 and 77): a failed registration of the thread's release, growth that stays in place, growth to a larger alignment into a dirty block.

## Wave E: before the release, tests and CI only

| Task | Priority | What | Files | Waits for |
|---|---|---|---|---|
| #759 | 1 | correct both models; Windows runs them with `aligned-medium-classes` | `tests/size_classes_lookup.rs`, `tests/class_for_small_align_equivalence.rs`, `ci-test-windows` | |
| #760 | 2 | growth in place and growth to a larger alignment, both over dirty bytes, addresses compared | `sefer-alloc-api/tests/contract.rs` | |
| #761 | 2 | no free thread key: the fallback serves the thread and the heap slot goes back | `tests/pthread_key_exhausted.rs` | |
| #762 | | landing | | #758 to #761 |

## After the release

- #763, low priority: steps of the class search for alignments above 16; whether requests of 513 to 640 KiB are frequent enough for a class of 640 KiB.

## Checked and not turned into tasks

- A nested bind while a slot is being claimed (report 75): claiming allocates nothing through the global allocator, and on every supported Rust neither does the registration. The branches are a second line of defence; `ghost-lint` pins their order.
- A failed creation of the thread key is remembered for the life of the process. All threads then use the fallback: correct, but slow. It needs a program that has used all 1024 keys before its first allocation, so the code stays.
- Cost of the counter in the fallback lock (report 75): no measurement shows that the fallback is used in a normal program.
- `PASS` of the R31-0 benchmark does not check magazine hits, and its repeated case includes one more counter with `alloc-stats` (report 77): true. `virgin-zero-skip` is in no bundle; whoever proposes it for one has to measure again.
- `grow_zeroed` to another alignment zeroes a prefix that the copy overwrites (report 77): only for reused blocks, and the alternative writes more on fresh pages. No measurement asks for it.
- Regions after a peak (report 78): the README already says that the slots stay, that iteration costs follow the peak, and that only a fresh region gives the cost back; `SyncRegion::clear` warns about destructors under the lock.
