# #328 — keeping the corruption check of `linear_scan` without a cold header line per visited segment (research, no code change)

Question (owner): `linear_scan` (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs:461-481`) reads `SegmentHeader::kind_at(base)` of every visited active small slot and ends in `fatal` when the kind is not `Small` or `Primordial`. That is one cold header line (offset 0x1c) per visited segment, about 7.7 segments per call (P320, P326). The owner does not want the check moved under `debug_assertions` or `misuse-checks`: can the integrity be guaranteed another way? A read-only research pass (task `p327-research-20261207`, reviewed by a second reader) produced the options below; nothing was built or run.

## 1. What the code does

1. The loop resolves a candidate with `base_at(i)`, checks `kind_at(base)` (`fatal` on a mismatch), then reads the bin head of the class (`bin_table().head(class_idx)`, a different line of the same header; the bin table follows the page map and is not on the line of `kind`), and, when the bin is empty and drains are not deferred, drains the candidate's sidecar (`drain_segment_sidecar`), which itself reads `kind` to find the payload boundary and may release the segment (`scan.rs:143-154, 190-219, 472-534`).
2. The early check therefore guards the drain and every later read of small-segment metadata of that candidate. A check only on the segment that is finally returned cannot stand in for it.
3. The NUMA fallback checks `kind_at` again and returns `None` on a mismatch instead of `fatal` (`scan.rs:595-602`).
4. Pinned: `repr(C)`, `SegmentHeader <= PAGE`, `page_map_off == PAGE`; not pinned: `offset_of!(SegmentHeader, kind) == 0x1c` and any relation between the `kind` line and the bin heads. `tests/kind_at_strict_decode.rs` covers the strict decode of `kind`.

## 2. Options

| option | detects | does not detect or delays | hot-loop cost | main risks and files |
|---|---|---|---|---|
| keep as is | everything the check detects now | nothing | one cold header line per visited segment | none |
| (a) check `kind` only on the returned candidate | a wrong kind of a segment that is used | a wrong kind of a visited empty segment; **the drain reads small metadata before the choice**, so the guard comes too late for it | removes the cold line on empty candidates | safe order `kind` then small metadata is lost; `scan.rs` |
| (b) tag in the table slot (the 22 low bits of a 4 MiB aligned base) | a wrong or corrupted tag, a wrong active kind, before any header access | a corrupted `SegmentHeader.kind` while the tag is intact | masking and comparison on a slot that is read anyway | every reader of a slot (`base_at`, `bases()` raw reads in `Drop`, `hash_find`, primordial slot 0 written in `bootstrap.rs`) must see the untagged base; provenance of the address mapping; a new Large is registered before its header is written (`alloc_core_large.rs:762-806`), so no check of `kind` at registration; `segment_table_impl.rs`, `table_constants.rs`, `active_kind_index.rs`, `scan.rs` |
| (c) periodic or cold audit (registration, release, maintenance) | a mismatch of live slots, the active-kind index and headers at a life-cycle point | corruption between two audits, before the next use | none per visited segment | delayed diagnosis; not a guard before a metadata read |
| (d) a copy of `kind` next to the bin heads | a corrupted copy | a corrupted `kind` byte once it is not compared | decode in `BinTable::head` | `FREE_LIST_NULL` is `u32::MAX`, a Large segment has no small bin table; `descriptors.rs`, layout pins |
| (e) narrow: keep the early guard and hand the checked `kind` to the drain's boundary computation | as now | nothing | avoids a second read of the field, not the first touch of the line | small; gain not measured |

## 3. Reading and recommendation

1. Every option that removes the first touch moves the moment of detection or the guarantee that the drain never reads small metadata of a wrong-kind segment. The one that keeps it (e) saves little.
2. The measured price of the whole scan loop is small next to the gap: the `linear_scan` loads are 0.026 to 0.064 completed page walks per operation in `growmix` (P327 table 3b; 7.32 active-walk cycles per operation, a counter observation, not a share of the time gap), and P325 showed that hiding the first touches of these lines changes no timed cell. Removing half of those touches would change less.
3. **Recommendation: change nothing now.** If a later counter measurement puts the header touches on the critical path, the order of preference is (b) with the existing `fatal` kept on the candidate actually used and on every drain, then (c); (a) is excluded without a proof that the drain cannot read small metadata before the check. A counterfactual test for any of them must cover: a corrupted `kind` of an empty routed candidate with a pending drain (the `fatal` must come before any metadata is changed), a Large candidate in the active small set, a recycled and re-registered slot, the primordial slot 0, and the NUMA fallback (which returns `None` today).
