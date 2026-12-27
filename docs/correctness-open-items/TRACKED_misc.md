# Correctness / CI-debt open items -- [T] Tracked tier -- residual -- does not fit any other category

**Part of the split index.** This file holds the full text of every **[T]**
(tracked, not yet actioned) card whose subject matches this file's own
criterion (below). Start at `docs/CORRECTNESS_OPEN_ITEMS.md` for the
purpose/scope/convention header and the round-start reading order, and for
the complete item-number to file lookup table; come here for these specific
card bodies. See `docs/correctness-open-items/ACTIVE.md` for the **[A]**
tier, `docs/correctness-open-items/RESOLVED.md` for the closure trail, and
the sibling `[T]`-tier files (`TRACKED_hook_safety.md`, `TRACKED_verification_coverage.md`, `TRACKED_platform_contracts.md`, `TRACKED_ci_gate_coverage.md`, `TRACKED_test_flakiness.md`, `TRACKED_correctness_residuals.md`, `TRACKED_publish_readiness.md`, `TRACKED_process_record.md`) for the rest of
the tier.

**Criterion for this file:** A card lands here only if it does not share the defining criterion of any category above. Each card here is a genuine one-off: item 45 is a numa-shim RefCell-vs-Cell defensive-coding/panic-safety nit (not an OS-contract question, not a hook, not flakiness); item 49 is an aligned-vmem edition-2021-vs-2024 explicit-unsafe{}-block hygiene item (about FFI call-site annotation style, not about a dbg_* hook, a platform contract, or CI wiring).

**Card count (re-derived 2026-11-15 after closing items 278 and 279; derived with `grep -cE '^[0-9]+[a-z]?\. \*\*' docs/correctness-open-items/TRACKED_misc.md` → 20; first derived 2026-10-09, R18 reconciliation):** 20 numbered records in this file — 16 open [T] cards (items 154, 158, 159, 160, 161, 191, 199, 238–245, 277) + 4 CLOSED/resolved pointers retained for lookup (items 45, 49, 278 and 279; full closure records are in `RESOLVED.md` and `ARCHIVE.md`). Items 157 and 176 moved to `RESOLVED.md`; 176 is not a current record here.

**Why split by theme, not by item-number range (task #1222, 2026-08-20):**
task #1221 (same day) split the former single `TRACKED.md` into four
number-range files, balanced by line count. The owner rejected that split
and asked for a thematic split instead -- grouping cards by what they are
actually ABOUT, derived from reading all 70 cards rather than assumed.
Every citation of this index that points at ONE SPECIFIC ITEM carries
that item's number, in the form `` `docs/CORRECTNESS_OPEN_ITEMS.md`
item N `` -- task #1227 repaired the seven in `aligned-vmem` that did
not, and two outside it were still open as of that task (both are
recorded in the thin index's Structure section). Citations that point
at the FILE as a whole, at a named SECTION, or at a CLASS of items
rather than one item carry no item number and never needed one (task
#1227's finding; until #1236 these headers overclaimed it as a
universal, asserting that no citation ever pointed at anything but
an item number). Only the numbered citations depend on where item
numbers live, and `docs/CORRECTNESS_OPEN_ITEMS.md` (the thin index)
carries the complete, mechanically generated item-N -> file lookup
table covering EVERY `[T]`-tier number (including the `59a`/`59b`
sub-items) that keeps them resolving -- that table, not this file's
name, is what makes the thematic split safe: the lookup is two-hop
(index table, then this file), but mechanical and always correct. No citing-file
count is typed in this header on purpose: the "42+" typed here at
the split was already 43 (census against the split commit) -- #1230
removed it from one of these nine headers, #1236 from the other
eight; compare against this command's output, never a hardcoded
count:

```text
git grep -l "docs/CORRECTNESS_OPEN_ITEMS\.md" -- ':!docs/' | wc -l
```

(Split 2026-08-20, task #1222, superseding task #1221's number-range
split the same day.)

---
45. **CLOSED** by task #1342 (twentieth review F3, `docs/reviews/2026-08-25-021741-numa-shim-publication-audit-run-17-Sol-codex.md`; fired the item's own "fold into any future edit that touches the `mock` module's thread-locals" trigger). See 'Recently resolved' in RESOLVED.md for the full closure narrative.

49. **CLOSED** by task #997 (P3-8 pass 2). See 'Recently resolved' in RESOLVED.md for the full closure narrative.

154. **[T] Task-history prose in `src/` doc comments outweighs the code.** (Filed 2026-09-28, src review round 1 finding R1-11, residual part.)

    - **Status:** OPEN — broad task-history prose debt remains deferred. R18 corrected targeted source contracts/counter documentation and removed two dead surfaces, but did not perform the dedicated docs migration.
    - **Current-number-or-verdict:** no current source-wide prose/code census was run. The earlier ~20,000 comment lines / ~15,600 code lines are filing-time measurements, not current totals. R18 corrected specific allocator lifecycle, `INVARIANTS.md`, counter, module and inventory claims; the complete remaining prose debt was not inventoried.
    - **Next trigger:** a dedicated docs round that moves history into `docs/` (ADR-style) and leaves invariants and SAFETY reasoning in the code, one module per commit. Pure doc diffs, but several tests `include_str!` source files and pin phrases, so rerun the doc tripwires after each module.
    - **Evidence:** review §R1-11; R18's scoped changes and residuals are recorded in `docs/reviews/2026-10-08-src-review-xxs-round-17-P4.md` and `docs/reviews/2026-10-08-src-review-xxs-round-17-P5.md`.

    - **R15 evidence update (2026-10-07):** R15-03 confirms current examples of the existing prose debt: `sharded_region.rs:644–651` overstates binding/locking guarantees, and `registry/mod.rs:50–54` still labels live production routing unconnected. These do not satisfy the dedicated documentation-round trigger; status remains OPEN.

    - **R16 evidence update (2026-10-08):** further current examples, not a closure: hidden `dbg_stamp_*` docs still cite the removed `dbg_push_to_ring` as an `unsafe fn` "in this file" (`src/alloc_core/alloc_core/alloc_core_core_diag/header_diag.rs:138`, `table_diag.rs:260`; strict rustdoc skips `#[doc(hidden)]` items); `registry/mod.rs:53` keeps `#[allow(dead_code)]` on the live production `segment_route` module; `SeferAlloc::trim_current_thread`'s doc still contrasts itself with a "legacy foreign `dealloc` ring/overflow/stack" (`src/global/sefer_alloc/diag.rs:252–254`); `dec_live_and_maybe_decommit` no longer decrements. Status and trigger unchanged. Evidence: `docs/reviews/2026-10-08-src-review-oxx-round-16.md` §4.

    - **R16 follow-up update (2026-10-08):** commit `c8b9344a` fixes the specific examples listed above and in the R15 update: the sharded binding docs, the `registry/mod.rs` module note, `SeferAlloc::trim_current_thread`, the batch/refill comments, the sidecar/directory notes and the two hidden `dbg_stamp_*` docs that cited the removed `dbg_push_to_ring` now describe the live terminal-sidecar protocol, and the blanket `#[allow(dead_code)]` on `registry::segment_route` is removed (it hid no warning in 6 clippy rows, 7 narrow `--lib` sets, `--all-features` and strict rustdoc with `--document-private-items`). The structural prose debt (task history outweighing code across `src/`) is untouched, so the status stays OPEN with the same trigger. Separate residual noted: the parent `allow(dead_code, unused_imports)` around `src/lib.rs:482` still masks dead code in builds without `internals`.
    - **Round 6 (2026-10-15):** R6-CR-12 adds new examples of the same stale-documentation class: "Cross-thread frees go to the per-segment ring" (`tcache.rs:23`), the inline-TFS description (`alloc_core_small_impl.rs:157`), "route cross-thread via the TFS" (`dealloc.rs:186`), the nonexistent `large_layout_consistent` (`dealloc_own_base.rs:126`), the stale #138 rationale (`realloc_fastpath.rs:156`), "Read by `recycle`" (`core.rs:362`), and contradictory headroom semantics in `large_cache_config.rs`. Tracked as task R6-T17; Evidence: `docs/agent_reviews_round6/correctness_review.md` R6-CR-12.

158. **[T] xa XA-18: under `numa-aware`, a node promoted from the unknown bucket to a dedicated bucket leaves its old directory bits in the unknown bucket.** (Filed 2026-09-28. Found by `docs/reviews/2026-09-21-200601-src-review-xa.md` XA-18 (P3), which no index recorded; re-flagged by `docs/reviews/2026-09-28-201530-src-review-fxx-round-2.md` §3.)

    - **Status:** OPEN — directory accuracy/perf residual, not memory corruption. Established by code reading in both reviews; no test has run it.
    - **Current-number-or-verdict:** not measured. With all eight dedicated NUMA buckets taken, a node's bits can land in the unknown bucket. After the node later gets a dedicated bucket, `sync_directory_for_segment_classes` clears an empty class only from the current bucket (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/directory.rs:255–280`), so that path can leave the old unknown-bucket bit while the `(class, segment slot)` remains live. By contrast, `publish_empty` clears the addressed `(class_idx, slot_idx)` across all node buckets (`directory.rs:215–224`); allocation and stale-candidate validation call it (`alloc_core_small_impl.rs:413,621`; `find_segment/scan.rs:928,942,977`). The remaining sync-only stale-bit path and scan cost are unmeasured. The `directory_diag.rs` APPEND-ONLY mapping comment is stale.
    - **Next trigger:** run a deterministic `numa-aware` witness that fills eight buckets, leaves a ninth node's bit in the unknown bucket, promotes that node, then exercises the current-bucket-only clear branch in `sync_directory_for_segment_classes` while the slot remains live. Check each bucket and `DIRECTORY_STALE_HITS` against a fresh rebuild; keep a separate all-bucket `publish_empty` control. Fix options: stable per-segment bucket ownership or clearing the old unknown bucket when identity is known.
    - **Evidence:** xa review §XA-18; fxx review §3.

    - **R15 evidence update (2026-10-07):** `publish_empty` clears all buckets for its addressed class/slot (`directory.rs:184–205`); the allocation and stale-candidate paths call it. The post-drain `sync_directory_for_segment_classes` empty branch still calls current-node-only `clear_bit` (`:238–259`). The original broad stale-bit/scan claim is therefore narrowed to the sync-only path; no `numa-aware` runtime witness was run, so the item remains OPEN under its revised trigger.

159. **[T] `pinning` constructors return `Some` with zero workers if `core_affinity::get_core_ids()` returns `Some(empty)`.** (Filed 2026-09-29, xxs round 5, unconfirmed risk.)

    - **Status:** OPEN — unconfirmed; no supported platform is known to return an empty list.
    - **Current-number-or-verdict:** `src/concurrent/pinning.rs` (~lines 122-141) builds a pool from the core-id list without checking it is non-empty, so an empty list would give a "working" pool with no workers. Nobody has reproduced it.
    - **Next trigger:** a platform or container (restricted cpuset) that reports an empty list. The fix is to return `None`, with a test through the seam that supplies the ids.
    - **Evidence:** `docs/reviews/2026-09-29-091221-src-review-xxs-sol-round-5.md` "Неподтверждённые риски".

160. **[T] `EpochRegion::remote_free_pending` is a Relaxed hint; a shadow Loom model exists, but actual-type coverage/refinement remains open.** (Filed 2026-09-29, xxs round 5, unconfirmed risk.)

    - **Status:** OPEN — two shadow models execute, but implementation-to-model refinement remains unproved; no production lost-index or liveness proof follows.
    - **Current-number-or-verdict:** `src/concurrent/epoch/epoch_region.rs` reads the Relaxed hint before the queue mutex, clears it under that mutex, and publishes a positive hint after enqueue releases the lock. Insertion forces queue inspection before reporting full when the local free list is empty and the hint-only drain skipped inspection. `tests/loom_r11_epoch_false_full.rs` is a handwritten `QueueProtocol` with Relaxed `pending`/`done` atomics and Loom Mutex/Vec state, not actual `EpochRegion`/`AtomicSlot` instrumentation. The four scenarios cover completed enqueue with a negative hint, the expected-panic hint-only control, overlapping enqueue/reuse, and benign false/spurious-true hints. `tests/loom_epoch.rs` is a separate generation/value shadow; R18 corrected its eviction order to generation CAS before value swap. R18 executed both targets: 2 epoch-shadow tests and 4 queue-shadow tests passed, including their expected-panic controls. Neither run refines the shadows to production types.
    - **Next trigger:** actual-type Loom instrumentation, or an explicit reviewed implementation-to-model refinement mapping including retirement/reuse and forced queue inspection. Keep any liveness claim separate; bounded shadow scenarios do not constitute a liveness proof.
    - **Evidence:** xxs round 5 review "Неподтверждённые риски"; `docs/reviews/2026-10-08-src-review-xxs-round-17-P4.md` R17-CON-03 and its R18 update; `tests/loom_r11_epoch_false_full.rs`; `tests/loom_epoch.rs`; `.github/workflows/ci.yml` selects the queue shadow and sentinels (wiring, not an execution receipt).

161. **[T] Warnings in feature combinations that no `-D warnings` row builds.** (Filed 2026-09-29, found by the R5-01 design consultation; reproduced on the pre-R5-01 tree too.)

    - **Status:** OPEN — cosmetic, not behavior.
    - **Current-number-or-verdict:** with `alloc-xthread` and no `fastbin` (for example `--features "alloc-global alloc-decommit internals" --lib`): `src/registry/heap_core/diag/queries.rs` lines 14 and 17 (unused imports `Layout`, `SegmentMeta`), `find_segment.rs` ~891 (`is_in_magazine` unused), and two needless `mut` at `alloc_core_large.rs` ~584 and `reserve.rs` ~181. `-D warnings` turns the first two into errors, but no per-PR row builds that combination.
    - **Next trigger:** the next edit of those files, or adding a per-PR clippy row for `alloc-global` without `fastbin` (which R5-01 made a normal, supported set).
    - **Evidence:** consultation notes in the xxs round 5 session; `cargo clippy --features "alloc-global alloc-decommit internals" --lib -- -D warnings`.

191. **[T] Cold metadata free-stack/pool/hash corruption containment is inconsistent in release.**

    - **Status:** OPEN — confirmed static release-containment gap; NOT verified by execution in this phase. No valid-use allocator failure or new safe-caller exploit is established.
    - **Current-number-or-verdict:** free-stack capacity is guarded only by `debug_assert!` before a raw write, with `free_top` immediately after the array; duplicate-pool guards are debug-only; full-table hash probing is unbounded, with a separate debug-only insert guard. Harm requires a prior invariant violation; valid registration preserves spare hash capacity. This cold stack/pool/hash residual is distinct from the repaired hardened freelist guards (item 178), foreign-interior-free residual (166), and identity-insert proptest mismatch (192).
    - **Next trigger:** a cold metadata/hardening edit or concrete corruption witness: choose a release fail-closed containment policy, then isolate capacity/duplicate/full-table violations and verify rejection before raw writes or indefinite probes, with valid-operation controls. Do not infer valid-use unsoundness from deliberately corrupted state.
    - **Evidence:** `docs/reviews/2026-10-08-src-review-xxs-round-17-P4.md` R17-VER-09; `segment_table_impl.rs` free-stack capacity/raw-write path, `segment_header_layout.rs` free-stack/free_top layout, `alloc_core_small_pool_impl.rs` duplicate-pool guards, and `hash.rs` probe/insert guards as cited there.

199. **[T] Public `SegmentLayout::SMALL_MAX` / `SIZE_CLASS_TABLE` / `SIZE2CLASS` docs omit their feature-sensitive geometry contract.** (Filed 2026-10-09, R18 reconciliation of R17-API-05.)

    - **Status:** OPEN — source/docs-confirmed documentation gap; no runtime defect or compile failure established. NOT verified by execution in this phase.
    - **Current-number-or-verdict:** the public constants forward to the private size-class scheme, whose cfg-selected `EXTRAS` changes table geometry: 49 entries without `medium-classes`, 55 with it (ceiling 1 MiB). `SMALL_MAX` is the final table entry; `SIZE2CLASS` content/length derives from that scheme and `SMALL_MAX`/`MIN_BLOCK`. Public associated-item docs explain classification and slice/semver shape but omit that consumers must use the enabled build's geometry rather than assume feature-independent values/lengths. Item 154 owns broad structural task-history prose migration, not this exact contract; CLOSED item 156 owns strict-rustdoc links/wiring, which does not close this semantic omission. The curated README feature table and production-only docs.rs policy are not defects; no total census, all-features render, or `doc(cfg)` annotation is mandated.
    - **Next trigger:** the next SegmentLayout/size-class public-contract documentation edit or a dedicated feature-geometry docs pass: explicitly document the feature effect on these three constants and the requirement to derive geometry from the enabled build; review against the cfg branches and derivation. Keep any later render checks separate from runtime correctness claims and do not broaden the curated-table/docs.rs policy scope.
    - **Evidence:** `crates/core/sefer-segment/src/segment/support/segment_directory/segment_layout.rs:74–106` (public docs and forwarders); `crates/core/sefer-segment/src/support/size_classes.rs:32–43,107–160,207–248,250–276` (scheme docs, cfg extras, table/ceiling/LUT derivation); `Cargo.toml:37–38,419,627,659` (docs.rs policy, production and feature implication); `README.md:1424–1442` (selected feature table); `docs/reviews/2026-10-08-src-review-xxs-round-17-P4.md` R18 API-05 crosswalk/residual.

238. **[T] Module conventions: three stable types in one file, `pub` instead of `pub(crate)` in doc-hidden modules, extra `#[path]`/glob re-exports/aliases (R6-CQ-1/2/3).** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** OPEN — tracked; queued as round-6 task R6-T41 (docs/agent_reviews_round6/SUMMARY.md).
    > - **Current:** several modules keep more than one stable exported type in a single file, use `pub` where `pub(crate)` would do inside doc-hidden modules, and add `#[path]` indirections, glob re-exports and type aliases with no stabilizing rationale — an API-hygiene debt that hardens into semver surface at first publish.
    > - **Next trigger:** R6-T41 in the round-6 queue; close via that task's convention pass.
    > - **Evidence:** `docs/agent_reviews_round6/code_quality_review.md` R6-CQ-1/2/3; task R6-T41.

239. **[T] Files within 3–16 lines of the 1000-line cap (997/984); 57% comment density, 2159 task tags in public rustdoc (R6-CQ-4/18).** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** OPEN — tracked; queued as round-6 task R6-T57 (docs/agent_reviews_round6/SUMMARY.md).
    > - **Current:** at the 2026-12-25 check the largest source files under the limit have 999, 995, 990 and 981 lines (round-6 snapshot: 997 and 984), overall comment density measures 57%, and public rustdoc carries 2159 task-history tags — the same prose-outweighs-code class as item 154, here quantified at round-6 snapshot `132ab85b`.
    > - **Next trigger:** R6-T57 in the round-6 queue; close via that task's census-driven trim/split decisions.
    > - **Evidence:** `docs/agent_reviews_round6/code_quality_review.md` R6-CQ-4/18; task R6-T57.

240. **[T] Duplication (three copies of the Small-sidecar drain loop, exit-escape fragments, `exact_fatal`) and 180–424-line functions with dense cfg grids (R6-CQ-5/6/7).** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** PARTIAL — R6-T18 drain-loop unification merged (PR #56 `d3941723`, gate `docs/perf/R6_T18_SIDECAR_DRAIN_UNIFY_GATE.md`); the R6-T42 `exact_fatal` limb landed via PR #55 (`85eb1edd`). R6-T19 long-function work is excluded and not started.
    > - **Current:** the three Small-sidecar drain copies are unified; no claim of closure for exit-escape/TLS duplication or long-function cfg grids.
    > - **Next trigger:** the remaining R6-T19 item follows its own task/trigger; do not close this card on the landed limbs alone.
    > - **Evidence:** `docs/agent_reviews_round6/code_quality_review.md` R6-CQ-5/6/7; tasks R6-T18/T42/T19.

241. **CLOSED** (2026-12-24, task #613): `src/lib.rs` has no blanket `allow(dead_code, unused_imports)`; items used only by white-box tests are gated one by one. Full card in RESOLVED.md.

242. **CLOSED** (2026-12-24, task #613): `loom_shim.rs` has no tagged-stack mirror, and no `cfg(not(std))` branch is left in the core crates. Full card in RESOLVED.md.

243. **[T] Mass-stale comments (ring/TFS/HeapOverflow in present tense, nonexistent bootstrap protocol, stale SAFETY on `unsafe impl GlobalAlloc`, ~135 references to nonexistent files) (R6-CQ-12/13/14/16/17).** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** PARTIAL — comment/contract corrections landed in PR #57 and PR #60 (`b1ce8409`, plus deferred files `ea815a80`); the full reference-census/guard portion (~135 stale references, lexical guard) is not confirmed complete.
    > - **Current:** selected stale comments fixed and `tests/r6_t17_doc_contracts.rs` guards chosen phrases; the whole-`src/` census is not established as done.
    > - **Next trigger:** verify the full comment reference census and the specified lexical guard; close only when remaining matches are historical or removed.
    > - **Evidence:** `docs/agent_reviews_round6/code_quality_review.md` R6-CQ-12/13/14/16/17; task R6-T17.

244. **[T] Magic numbers, `STATE_*` collisions between modules, module-name duplication (R6-CQ-19/20/21).** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** OPEN — tracked; queued as round-6 task R6-T45 (docs/agent_reviews_round6/SUMMARY.md).
    > - **Current:** hot-path constants appear as bare literals, `STATE_*` constant names collide across modules (same name, different meanings), and two modules share a name in different parents — small correctness-adjacent hygiene debt that invites wrong-constant edits.
    > - **Next trigger:** R6-T45 in the round-6 queue; close via that task's naming/constant pass.
    > - **Evidence:** `docs/agent_reviews_round6/code_quality_review.md` R6-CQ-19/20/21; task R6-T45.

245. **[T] `medium_promotion_reachable` predicate hand-copied 18 times across 9 files; cfg-parameterized signatures and cfg ladders; experimental R18/R19 cfg in the hot path (R6-CQ-22/23/24).** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** OPEN — tracked; queued as round-6 tasks R6-T20 and R6-T46 (docs/agent_reviews_round6/SUMMARY.md).
    > - **Current:** the hand copies of `medium_promotion_reachable` are gone (2026-12-24: one macro, `medium_promotion_reachable!`). Several function signatures are parameterized by feature cfg behind dense ladders, and the experimental R18/R19 cfgs are removed (`1105d5a12`).
    > - **Next trigger:** task #617 (cfg ladders).
    > - **Evidence:** `docs/agent_reviews_round6/code_quality_review.md` R6-CQ-22/23/24; tasks R6-T20/T46.

277. **[T] `scripts/classify-tests.mjs` does not recognise process-global state that blocks merging test targets into one process.** (Filed 2026-11-15; origin: pilot P0.2, `docs/perf/P0_2_TEST_MERGE_PILOT.md` — the file lands in main with the pilot PR and is not in this tree; this card asserts NO verdict.)

    > **Current state**
    > - **Status:** OPEN — needed before P0.3/P0.4 (which run only on GO).
    > - **Current:** per the pilot's reported figures (not re-derived here): of 78 `regression_*` targets, 35 were merged, 20 excluded by P0.1 blockers and 23 excluded by a new, manually found feature the classifier lacks: process-global state observable across merged tests — exact deltas of global counters, registry lifecycle, identity of a leased heap, timeouts. `scripts/classify-tests.mjs` (flags derived via `scripts/classify-tests/features.mjs`) has no such flag. Evidence-registry rows `R4c-05`, `R4c-06`, `R4c-07` (`docs/evidence/registry.csv` lines 111, 118, 125) are the referenced Miri rows for `regression_r2_06_header_race_miri`, `regression_xthread_small_ring_miri`, `regression_xthread_thread_free_alias_miri`; that they illustrate the global-state blocker is as stated in the task note, not verified by me.
    > - **Next trigger:** the pilot verdict in `docs/perf/P0_2_TEST_MERGE_PILOT.md`; if GO, add the global-state flag (and its scan) to the classifier before P0.3/P0.4.
    > - **Evidence:** `scripts/classify-tests.mjs`; `docs/perf/P0_2_TEST_MERGE_PILOT.md` (path only); `docs/evidence/registry.csv` R4c-05..07; `docs/plans/2026-11-15-workspace-restructure-plan.md`.

278. **CLOSED** (2026-11-15): all live flat `crates/<name>` paths in `src/**`, `crates/**`, `tests/**` and `scripts/**` comments were rewritten to the themed layout (`crates/platform|primitives|containers|verify|bench/…`) in this change set; the only remaining flat-path occurrences are historical texts (CHANGELOG entries, quoted past-task narratives in `scripts/verify-commit-prefixes.mjs`, crates.io URLs, and self-test fixtures `tests/ghost_zero_cost.mjs` / `tests/b4_judges_table.mjs`-adjacent fixtures). Final grep over `src`+`crates`+`tests`+`scripts` excluding those historical texts and the `src/concurrent/**`/`crates/containers/sefer-concurrent/**` trees found zero live occurrences. Full closure record in `RESOLVED.md`.

279. **CLOSED** (2026-11-15): the `NonNull` import at `src/alloc_core/small/alloc_core_small_diag.rs:21` was re-gated to `#[cfg(all(feature = "hardened", feature = "internals"))]` in this change set — the only use (`NonNull::new` in the `hardened`-gated method inside the internals impl) requires BOTH. Verified by the executor (cargo not run here): `cargo check` clean on default, `--no-default-features`, `hardened`, `"hardened production"`, `"production internals"` (clean, 0 warnings), `"hardened internals"` (clean, 0 warnings) and `--all-features`; `cargo clippy -D warnings` clean on `hardened medium-classes internals`. Full closure record in `RESOLVED.md`.

300. **[T] `mod.rs` code debt: 4 of 53 production `mod.rs` files still carry non-declaration items beyond use/attrs/comments; 49 are compliant.** (Filed 2026-12-12, corrected same day — task #404 continuation — p448 code-move readiness audit.)

    > **Current state**
    > - **Status:** OPEN — inventory complete (below); no automatic check exists or is added.
    > - **Current:** a full inventory of every `mod.rs` under `src/**` and `crates/**/src/**` (53 production files, scan date 2026-12-12, this worktree) found exactly FOUR files whose `mod.rs` contains items beyond declarations (`use`/`mod`/`pub use`/`pub mod`), attributes, and comments. Per the user's rule, inline modules/re-export wrappers and macro invocations count as violations (as do the historical impl/inline-mod examples already named); the earlier correction to exactly one file was wrong — inline wrappers and macro invocations were not being counted. The four violating files:
    >   1. `src/registry/mod.rs` — inline module re-export wrappers: `bootstrap` (lines 7–14), `heap_core` (lines 17–19), `heap_registry` (lines 22–43).
    >   2. `crates/core/sefer-alloc-core/src/alloc_core/mod.rs` — `medium_promotion_reachable! { ... }` macro invocation (lines 279–307) generating a cfg-gated re-export, and an inline `pub(crate) mod segment` re-export wrapper (lines 52–55; same file, one more non-declaration item).
    >   3. `crates/core/sefer-alloc-core/src/alloc_core/config/mod.rs` — inline `policy` re-export module (lines 47–50).
    >   4. `crates/core/sefer-segment/src/support/mod.rs` —
    >     - **impl (lines 68–73):** `impl Clone` (with `fn clone`, lines 68–72) and `impl Copy` (line 73) for `crate::support::continuation_bounds_impl::ContinuationBounds`;
    >     - **inline module (lines 75–116):** `pub mod directory_counters` containing twelve `pub const fn` accessor fns returning `&'static AtomicU64` (lines 80, 83, 86, 89, 92, 95, 98, 101, 104, 107, 110, 113).
    >     The six root-compat `pub(crate) use` aliases at lines 50–61 are `use` statements allowed by the scan criterion; they are noted here for completeness but are NOT separate violation items.
    >   - The other 49 production files contain only module declarations, `use`/re-export lines, `#[path]`-forwarded declarations, attributes and comments (kinds checked: impl / fn / static / const / macro / struct / enum / trait / union / inline mod / inline mod re-export). The two remaining scanned `mod.rs` files are test-support modules outside production scope (`crates/containers/sefer-region/tests/common/mod.rs`, `crates/primitives/size-classes/tests/common/mod.rs`) and are conventional shared-test modules, not production `mod.rs` debt; they remain noted separately here, as before.
    > - **Decision (2026-12-12, owner/delegate):** NO automatic check (script, lint, or CI gate) is added for this until the remaining debt above is reduced; the check would flag four files today and its maintenance cost is not justified at this debt level. NEW violations are forbidden in the meantime: any future change must not add impl/fn/static/const/macro/type items, or new inline modules/re-export aliases, to any production `mod.rs` outside the four files listed above; edits to the four listed files must not grow their non-declaration surface.
    > - **Next trigger:** reduction of the listed debt (moving the `registry` inline wrappers, the `medium_promotion_reachable!` invocation, the `config::policy` inline module, the `Clone`/`Copy` impls, and the `directory_counters` module out of their `mod.rs` files); once only declarations remain, an owner-level decision on adding an automatic declaration-only check may be revisited.
    > - **Evidence:** the inventory above was produced by a one-shot scan (script text recorded in the task report only, not in the repo); no cargo/ghost-lint run was made for this card. Reproduction: list every `mod.rs` under `src` and `crates` (excluding `target`/`.git`), and flag lines that are not comments, blank, attributes, `use`, `mod`/`pub mod`/`pub use`/`pub(crate) use`/`pub(crate) mod`/`pub(self) ...`.

307. **[T] Code-structure findings from the 2026-12-25 audit follow-up that are deferred, not fixed (O-25, O-27, O-28, O-29, task #662).** (Filed 2026-12-27; no correctness defect is claimed by any of them.)

    > **Current state**
    > - **Status:** OPEN — deferred. O-11 and O-26 of the same group are fixed (upstream PR 701).
    > - **Current:**
    >   - **O-25 (names):** `LargeCacheConfig` also configures the pool, the depot and huge pages; `PeakRetentionBudget` lives in `large_thp_runtime`; huge-page items use three prefixes. Renaming changes the public API and buys no behaviour.
    >   - **O-27 (rejected):** `RegisteredRoot` / `OwnedSidecar` types instead of a bare `*mut u8`. A prototype added a type that no consumer required, so it protected nothing. It is worth doing only together with signatures that accept the type.
    >   - **O-28:** references through the `support/alloc_core.rs` compatibility module, and `HeapCore` assembled in several constructors. The struct literals are exhaustive, so a field missed in one constructor does not compile.
    >   - **O-29:** features that always ship together in `production` remain separate `cfg` axes. Merging them removes the separate axes that the one-feature measurement series use.
    > - **Next trigger:** O-25 — before the 0.3.0 release is cut (the last window for a rename without a breaking change to a published API); O-27 — a change that adds a consumer of the typed root; O-28 — the next change that moves `AllocCore` visibility; O-29 — when no measurement needs a single-feature axis.
    > - **Evidence:** task #662 audit follow-up; the findings' source report is not part of the tree.
