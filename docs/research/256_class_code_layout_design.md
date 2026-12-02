<!-- Task #256 — 2026-12-02 -->
# 256: Class-code layout design — per-segment sidecar class storage

Status: FINAL DRAFT, revision 17 (revision 16 + final follow-up pass:
§3.4/§1 reset wording no longer calls `live_count == 0` a proof of owner
exclusivity — the gate excludes pending reclaim obligations/publication
credits only, NOT counted RoutePins or owner registration-backed scan
borrows; §6b reset test requirements made mandatory (seed old tile record
+ leaf slot; assert both zero after reset before reissue); §6a verification
map replaced with exact rule ids, test paths and fixture paths verified
against `docs/verification/ghost-rules.json` and
`tests/ghost_lint_fixtures/*/rule.json`, with NEW tile-record and
reset-clear rules/fixtures named as additions, not existing; §6b loom plan
selected as a single NEW 4 MiB actual-geometry harness
`tests/loom_class_tile_issue_actual.rs` (reduced 3 KiB harness stays P7
primitive only); Miri plan scoped to the System/atomic path with the
native-slab limitation stated via `advise_huge_pages()` (reserve.rs:105-124)
and `take_slab_span` (small_sidecar_backing.rs:176-186), native slab
recycling extended in `tests/p223_small_sidecar_zero_free_backing.rs`; §0/E
E1 "saves zero line fills" replaced by the conditional start-density
explanation; D tile index stated exactly (`offset/1024 = granule/64`;
granule = `offset/16`); §6 item 5 per-block route fixed to ≥ 4 KiB tile
classes with no < 1 KiB control there). Revision 16 content:
finding-2 reset-protocol polish and finding-4 geometry/test-plan
corrections: §4.7 reset clears are explicit per-slot
`AtomicU8::store(0, Release)` / per-record `AtomicU16::store(0, Release)`
stores with no bulk-zero claim and visibility-only semantics; §6 item 6
reset fixture seeds an old tile record and asserts it is 0 immediately
after reset before reissue; all weaker same-tile fallback wording removed;
D's tile index corrected to offset/1024 (granule/64); E's ≥ 1 KiB
all-4-lines claim corrected to conditional start-density; loom/miri
verification plan made exact about reduced harness geometry and Miri's
slab-path limitation; §6 item 5 per-block route given a ≥ 4 KiB tile class
instead of a < 1 KiB control that cannot reach it). Revision 15 content:
clarification only: the "subtract 2,048 replacement misses" step is labeled a
**conditional first-order model** — not a measured saving and not a bound;
the report does **not** claim that all zero-fill-attributed D1mw/DLmw events
disappear, since the replacement-record misses were never measured; the 2,048
figure assumes all 65,536 allocations write records and 32 consecutive
records land per 64-byte line, while real address alignment, line
boundaries, cache reuse/eviction/hierarchy and other changed miss sources may
change the D1/LL net effects, and fewer records per line can increase
replacement misses and reduce savings, potentially net negative; no hard net
lower/upper bound and the zero-fill row is not an overall cache upper bound;
§2a/§3.1/§8 additive, no restructuring). Revision 14 content: finding-3 arithmetic
polish: exact divisions corrected — 65,501/131,072 = **0.49973297 D1** and
65,482/131,072 = **0.49958801 LL** per op zero-fill attribution;
2,048/131,072 = 0.015625 exactly; conditional model (65,501 − 2,048)/131,072
= **0.48410797 D1**, (65,482 − 2,048)/131,072 = **0.48396301 LL**, retained
rounded 0.4841/0.4840; the §3.1 contiguity caveat rewritten — fewer records
per cache line can increase replacement misses and reduce/erase savings,
potentially net negative, direction/magnitude unmeasured, no hard net
lower/upper; table/header "bounded estimates" phrasing replaced with
conditional model values; growmix/regrow remain call-path attributions only;
no net Ir prediction anywhere). Revision 13 content: corrective pass on reviewer
finding 3: the revision 9 "internal arithmetic inconsistency" claim is itself
withdrawn — stdout ops count BOTH alloc and free (`Run::alloc` and `Run::free`
each `self.ops += 1`, examples/g1_wild_judge/enabled.rs:293-328; `grow_fixed`
allocates then frees the same count, :354-375), so grow1k's 131,072 ops =
65,536 allocations + 65,536 frees and only each ALLOCATION writes a class
record; the 2,048 replacement-record-line figure is therefore derivable:
(131,072/2 allocations)/32 records per 64 B line = 2,048 — it matches the
supplied assumption and is not inconsistent; the alternative 4,096-line /
~0.4685/~0.4684 model is removed everywhere (§2a, §3, §3.1, §8); the
corrected model stays CONDITIONAL (2,048 cold tile-record line misses and
locality assumptions not measured; formula assumes 32 consecutive record
writes per line and all 65,536 allocations) with no hard net lower/upper
bounds — net depends on other cache effects). Revision 12 content: corrective pass on reviewer
that the owner's `BitmapCut::pop`/`encoded` runs under the producer's
`RoutePin` (§4.2, §4.3, §5, §7); §6 item 7 same-tile test made exact and
its unproven fallback removed (§6); §4.7 reset exclusivity corrected —
`live_count == 0` excludes pending reclaim obligations/publication credits
but NOT counted route pins or owner scans, so plain bulk writes are not
exclusive and the reset clears are Release stores (§4.7). Revision 11
content: corrective pass on remaining reviewer finding-1 items ONLY: all class-vs-byte thresholds restated as
`SizeClasses::block_size(class)` conditions (the literal `class >= 1024 /
class < 1024` comparisons compared a class index to a byte size and are
withdrawn, §3.4 and the debug witness); the grouped tile plan is specified as
**instead of** leaf preparation, not "additionally validates tile capacity"
— `RoutedIssueRun::prepare_range` dispatches by `SizeClasses::block_size`
between tile validation (≥ 1 KiB, no leaf promote) and the retained
`ClassLeaves::prepare_range` leaf path (< 1 KiB), with the same
dispatch stated for the ≥ 4 KiB `prepare_for` loop and the scalar
prepare/prepared guards (§3.4); debug witness and §6 route-test assertions
keyed on `SizeClasses::block_size(self.class) >= 1024` for the tile branch
(§3.4, §6); §7 commit 2 wording aligned. Revision 10 content: finding 4
block starts ≤ GRANULES = 262,144, so descriptor memory is finite (§3.4-B);
candidate D re-evaluated as a concrete poor-risk design with per-start
identity, not a blanket "likely NO-GO", with recomputed memory (§3.4-D);
candidate E re-evaluated as a guarded per-line lazy-init design (E1) —
viable-but-complex, NOT rejected as unsafe and NOT recommended (§3.4-E);
per-site rule/fixture/trailer map added including the `decommit.rs` reset
scope gap (§6a); hybrid Loom/Miri test plan completed with exact existing
harness names (§6b); §8 Ir gate retargeted — the targeted Ir row must be a
≥ 1 KiB scenario (`growth1k_n`), `growth16_*` demoted to small-class
regression controls only, explicit below-floor disposition (§8)).
Revision 9 content: corrective pass on reviewer
finding 3: cache/Ir numbers made transparent — zero-fill row attribution is
0.4997 D1mw / 0.4996 DLmw per op; the grow1k net miss estimate is the
reviewer-supplied **2,048 replacement-record-line assumption** (conditional,
unverified at the time; later derivable in revision 13 as
(131,072/2 allocations)/32 = 2,048); no hard net lower/upper
bounds and no zero-fill-row-as-upper-bound claim; −5..−7 Ir/op removed
everywhere — 7.6 Ir/op is attributed calls, not a codegen-model net saving;
growth16 (16-byte class) does not predict grow1k; growmix/regrow attributions
relabeled call-path attributions, not ceilings/bounds, with no supported
numerical savings estimate).
Revision 8 content: corrective pass on reviewer
finding 1: the batch preflight `IssueRun::prepare_range` has TWO branch
structures — `RoutedIssueRun::prepare_range` only for stride < 4 KiB; a
`prepare_for` per-block loop for stride ≥ 4 KiB (issue_transaction.rs:
224-239); scalar `prepare`/`prepared` semantics specified; tile-mode
threshold (1 KiB) vs per-block-writer threshold (4 KiB) disentangled;
failure-before-mutation honesty; §6 route test, §7 commit 2, §10 updated).
Revision 7 content: reviewer finding 2 (stale old
entries across the retained decommit reset — production monotonic carve,
retained-reset scope, tile-record/leaf reset invalidation design, same-tile
different-pending-record test, owner-vs-producer lifetimes). Read-only design
investigation; this report is the only
written file. Labels: **OBSERVED** = read directly in this worktree (source
file:line or local docs); **PROVIDED** = supplied by the orchestrator from the
artifact `p327/g1-callgrind-46598078235`, present and verified by the
orchestrator in the owner session under `.rush/stdin/` with source
annotations in `.srcline.txt`; the worker session quoted the rows as
provided by the orchestrator rather than re-reading the directory);
**INFERENCE** = derived; **ESTIMATE** = numerical
judgement. Artifact references use file names only; no absolute paths.

## 0. Decision

**Adopt Candidate A, redesigned slot encoding** — a 2-byte `AtomicU16` record
per 1 KiB tile (8,192 bytes per 4 MiB segment) in the sidecar, recording the
start granule within the tile together with the class code for issued blocks
of size class ≥ 1 KiB, with the existing `ClassLeaves` arrays retained for
classes < 1 KiB. The earlier 1-byte, tile-base-only encoding is **withdrawn**:
it assumed every ≥ 1 KiB class start satisfies `granule % 64 == 0`, which is
not established and is false for geometric classes (§1b, §4.1). Candidate E
(skip promote zero-fill) is **not adopted**: the naive skip is unsafe
without proof, and the guarded per-line variant E1 (revision 10, §3.4-E) is
sound only with a valid-line gate. **No universal E1 line-fill saving can
be claimed (revision 17 correction of the earlier "saves zero line fills
on ≥ 1 KiB workloads" claim):** for a 4 KiB block there is exactly one
start per promoted 4 KiB leaf, so only one of its four 64-slot code lines
is touched — the other three potentially-zeroed lines are unnecessary;
whereas the 1 KiB class has four starts per promoted leaf and can touch up
to four lines. Class stride determines line density; the actual per-class
start distribution and any savings are **unmeasured** in this worktree.
Moreover A bypasses promote entirely for ≥ 1 KiB classes, so E1 only acts
on the < 1 KiB promote path. E1 remains **evaluated, not selected** —
declined.
**Conditionality (revision 7):** adoption of A is **CONDITIONAL** until the
reset invalidation of §4.7 is implemented and proven — without it, stale old
leaf class bytes (already true today) and, under A, stale old tile records
survive a retained decommit reset while the bump rewinds and a new ≥ 1 KiB
block can cover old subgranule slots (§1 reset facts, §4.7). Until §4.7
ships, the design is incomplete, not finalized.

---

## 1. Current design — OBSERVED source facts

Paths relative to repo root, under `crates/core/sefer-segment/src/` unless
noted. `MIN_BLOCK = 16` (support/size_classes.rs:84), so a granule is 16 B;
`LEAVES * LEAF_GRANULES = 1024 * 256 = 262144` granules = `SEGMENT / MIN_BLOCK`
(sidecar_bitmap.rs:25). One leaf covers 256 granules = 4 KiB; a 1 KiB tile is
64 granules.

- `SMALL_CLASS_COUNT = SIZE_CLASS_TABLE.len()` :238; the table is the
geometric progression (mimalloc 1.25× spacing:
`round_up(ceil(prev * 5 / 4), MIN_BLOCK)`, minimum step `MIN_BLOCK = 16`,
size_classes.rs:91-98) plus exact extras `[256, 512, 1024, 2048, 4096, 6144,
8192, 12288, 16384]` :121, optionally the six medium classes and three wide
medium classes under features :122-153. `TABLE_LEN = GEO_COUNT +
EXTRAS.len()` :158 ⇒ SMALL_CLASS_COUNT is 49 / 55 / 58 depending on
features — in every build **≤ 63**, so a 6-bit class code (class + 1) fits.
Rounding to 16 B means class sizes are **not generally powers of two or
1 KiB multiples** (e.g. a geometric class of 1200 B — built-table value: `…960, 1200, 1504…`); block starts inside a
class run are spaced by the class's block size, not by 1 KiB.

### segment/segment_table/impl_group/issue_transaction.rs
- Run issue takes `start` and `stride` that "must describe aligned block
starts wholly within that segment" :277-308; `issue_per_block` /
`issue_leaf_group` advance by `stride = block size` :311-322, :324-336. So a
class like 1200 B starts blocks at run-relative offsets 1200, 2400, 3600 … —
**within a 1 KiB tile, not only at its base**.
- Consequence (INFERENCE, verified arithmetic): since every class ≥ 1 KiB has
stride ≥ 64 granules and blocks are non-overlapping, **at most one ≥ 1 KiB
start can occur inside a 64-granule tile**; coexisting < 1 KiB starts in the
same tile are possible and never write the tile record.

### segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs
- `LEAF_GRANULES = 256` :27; `LEAVES = 1024` :28; `CHUNK_LEAVES = 16`,
  `CHUNK_BYTES = 4096` :33-34; `CHUNKS = 64` :35.
- `ClassLeaves` fields: mixed `AtomicPtr` leaf array (one pointer per leaf),
  present bitset, owner chunk pointers, owner-only promoted cursor :104-113.
- `promote` zero-initializes the fresh leaf with
  `write_bytes(fresh, 0, LEAF_GRANULES)` :236-241; publishes the leaf pointer
  `Release` :250; sets the present bit `fetch_or(.., Release)` :255. The
  zero-fill at :236-241 is what guarantees **interior slots are zero** before
  any store.
- Chunk pool begins at chunk 4 on Linux; 4 measured against 16 :39, :106.
- Owner promotion cursor `Relaxed` :194, :215.
- Issue stores `class + 1` with `Release`: `issue_local` :371,
  `issue_in` :386, `issue` :403 (batch seam B4-R3 re-exported at
  sidecar_bitmap.rs:16). The stored byte is exactly `class + 1` in all three
  paths — the LiveTag/StateByte-visible byte is unchanged under Candidate A
  (LiveTag variants `1..=SMALL_CLASS_COUNT`, encoded = class + 1,
  live_tag.rs:4-7, :57-59; StateByte release no-op state_byte.rs:144-158,
  :174, :200-202, :226).
- `encoded(granule)` :407-416: mixed pointer `Acquire` :295 (load inside
  prepare/resolve) and class byte `Acquire`; pointer null ⇒ returns 0
  ("never-promoted leaf has no issued start granule").
- `prepare` validates overflow-safe geometry (granule bound, class bound)
  :147-148, :154, :165, :270, :305.

### segment/remote_bitmap/sidecar_bitmap.rs
- `ClassMap::Leaves` is the production variant; `Dense` only for tests/loom
  :41-49, :69, :74-77; ghost rule R5 forbids the Dense constructor in
  production.
- `issue` is owner-only :81-97; its doc (OBSERVED :81-84) states: "Owner-only
  issue, before handing the allocation to another thread. **The previous
  incarnation's bit must already be cut and reclaimed.** A separate allocation
  handoff must carry this Release store to a producer."
- `publish` doc (OBSERVED :105-116) adds: the class map is read (Acquire)
  **once BEFORE** the pending SeqCst RMW, only to drop a granule that was
  never issued; "a re-registered route gets a freshly zeroed sidecar, so no
  stale class code survives a segment reset"; "Exactly one producer publishes
  each valid allocation instance." `publish` runs the debug/misuse
  `StateByte::shadow_reject` guard (which calls `encoded`) **before**
  `pending.fetch_or(.., SeqCst)` :118-129. Exact aligned offset required
  (`< SEGMENT`, `is_multiple_of(MIN_BLOCK)`) :172-174. RoutePin must span the
  RMW :7, :103-112.
- Small-sidecar backing (OBSERVED, facts, replaces the §4.1 UNRESOLVED
  placement question):
  `segment_route/route_state/small_sidecar_backing.rs:1-70` — the backing is
  an OS-zeroed anonymous VM span (`SmallSidecarBacking::Vmem`; Linux mmap /
  Windows VirtualAlloc), with a `System.alloc` fallback (OOM), an explicitly
  zeroed System path under miri (the miri backend does not hand back zeroed
  bytes; `SmallSidecar::allocate` zeroes the span, small_sidecar.rs:137-150),
  and an explicit-construction path under loom (loom atomics are tracked
  cells built by `AtomicU64::new(0)`; ghost builds never take the OS-zeroed
  path, small_sidecar.rs:64-66, :262-266). A Linux 2 MiB slab pool
  (`SmallSidecarBacking::Slab`, `SLAB_FROM_SIDECAR = 4`) hands out spans
  re-zeroed by `MADV_DONTNEED`, kept on an intrusive free list
  (small_sidecar_backing.rs:52-70). Every field of the sidecar except the
  backing tag is valid at all-zero (small_sidecar_backing.rs:6-13), and the
  drop path is owner-only via `EntryHandle::free_sidecar`
  (small_sidecar_backing.rs:26-43).
- Owner free-list/drain path: the producer side of a free is the terminal
  pending RMW (`publish`, SeqCst fetch_or); the owner half is "re-arm before
  a full drain of this route's pending words" (`SegmentIngress::arm`,
  directory/ingress.rs:69-72; SC-6 handshake comment :8-9: owner
  `state.store(ARMED, Release)`, `fence(SeqCst)`, full drain of `pending`)
  followed by the cut loop (`next_cut`: `pending.load(Acquire) == 0` guard,
  `swap(0, AcqRel)`; bitmap_scan.rs:94, :99, :118) and `BitmapCut::pop`
  (bitmap_cut.rs:21-34), which reads `encoded` and fatally rejects 0 or
  `> SMALL_CLASS_COUNT` **before** clearing the bit; class = `encoded - 1`
  :34. Route-directory owner re-arm: route_directory.rs:228. Only after the
  drain/reclaim is the granule eligible for re-`issue` (issue doc, :81-84).

### segment/remote_bitmap/bitmap_scan.rs, bitmap_cut.rs
- `next_cut`: `pending.load(Acquire) == 0` check, then `swap(0, AcqRel)`
  :94-99, :109-118.
- `pop`: encoded 0 or `> SMALL_CLASS_COUNT` is fatal, checked before clearing
  the bit :27-34; class is `encoded - 1` :34. Every pending bit therefore
  requires a nonzero encoded class at cut time.

### alloc_core_small/alloc_core_small_impl.rs + alloc_core_small_pool/ — production monotonic bump, pool retention, retained reset (OBSERVED, revision 7)
Paths under `crates/core/sefer-alloc-core/src/alloc_core/small/`.

- **Monotonic bump (fresh-carve paths).** `carve_block` reads the bump
  (:654), aligns up to `block_size` (:655), rejects when
  `aligned_bump + block_size > SEGMENT` (:656-658), and after successful
  commit preparation advances **only forward** via
  `meta.set_bump(aligned_bump + block_size)` (:759). The batch path
  `try_carve_batch` reads the bump (:846), aligns once (:847), bounds
  `n = min(out.len(), (SEGMENT − aligned_start)/block_size)` (:848-852), and
  bumps once to `meta.set_bump(aligned_start + n * block_size)` (:903) with
  `meta.add_live(n)` (:905). Both bounds are taken **from the current bump**;
  there is no backward bump write on any fresh carve path. Consequently
  blocks carved in one bump lifetime are non-overlapping, and a freshly
  carved larger block never overlays an old small start granule **except**
  after a decommit reset rewound the bump (below).
- **Issue dispatch.** Issue consumes the per-class free lists (BinTable
  heads) and only falls through to the fresh-carve paths above when a list
  is empty; local free vs remote free differ in that a local free never
  sets a pending sidecar bit (§4.2 step 2) — do not conflate the local
  free-list return path with the remote publish/cut protocol.
- **Pool retention.** Pool admission deliberately keeps bump and free lists
  intact: `dec_live_and_maybe_decommit` is eligibility-only — "Pool admission
  keeps bump and free lists intact. Historically, resetting bump here made
  pooled free blocks unreachable" (alloc_core_small_pool_impl.rs:87-91),
  gated on `live != 0 || base == small_cur || meta.is_decommitted()`
  (:62-67; batch gate :119-121; pool-admission gates :336, :873). A pooled
  segment therefore resumes with its old leaf entries **still consistent**
  with its intact free lists — no staleness hazard arises from pooling.
- **Retained decommit reset (`decommit_empty_segment_impl`,
  `release_follows == false`, decommit.rs:149-296).** Sets the bump back to
  `payload_start` (:226-227), empties every class BinTable head
  (:232-236), and clears the used state-byte interval
  `[payload_start/16, bump_before_reset/16)` via `Node::zero` (:253-273).
  It performs **no mutation of the route directory, the small sidecar,
  `ClassLeaves` leaf arrays, or (under A) any tile record array** — the
  whole body (:149-296) touches none of them — and the segment stays
  table-registered with its route/sidecar in place; `carve_block` later
  recommits the same segment in place (:668-716) rather than
  re-registering it, so the "freshly zeroed sidecar on re-registration"
  guarantee (publish doc, sidecar_bitmap.rs:107) does **not** fire on this
  path. Reset eligibility is not a proof of owner-exclusive memory access:
  an outstanding publication retains its credit and "a segment cannot
  become empty while that credit remains" (alloc_core_small_pool_impl.rs:
  46-47), and eligibility requires `live_count == 0` (:62-67, :119-121);
  the retained-leg test hook likewise demands a caller-established
  `live_count == 0` (decommit.rs:66-81) — but that gate excludes pending
  reclaim obligations and publication credits only; it does NOT exclude
  counted RoutePins or owner registration-backed scan borrows, which may
  still observe sidecar state during reset (hence §4.7's per-slot Release
  clears, tolerating zeroed intermediates).
- **Honesty about production reachability:** the retained
  (`release_follows == false`) leg has **ZERO production callers today**;
  the only production call site `decommit_empty_segment_for_release`
  hard-codes `release_follows = true` (decommit.rs:133-142, :283-286), and
  the release leg is a **minimal** reset — `set_bump(payload_start)` +
  `set_decommitted(true)` only (:155-160) — before the whole reservation is
  recycled. The retained leg is exercisable only via the bench-internals
  hook `dbg_force_decommit_retain_for` (:111-131). The stale-entry hazard
  below is therefore real in source but reached only through that (test)
  path today; the pre-existing leaf-byte staleness is **not introduced by
  A** — A extends it to the tile records it adds.
- **Stale-entry consequence (INFERENCE, mechanism).** After a retained
  reset the bump rewinds but the old `ClassLeaves` promoted leaves keep
  their nonzero class bytes (and under A, old tile records keep naming old
  ≥ 1 KiB starts). A subsequent ≥ 1 KiB carve can place a new block whose
  extent covers old subgranule slots; only the exact new start is encoded
  (tile record / its leaf byte), so `encoded(old_interior_g)` falls back to
  the stale leaf byte and returns the OLD class — violating the
  "encoded(g) == 0 unless g is a currently encoded start" invariant that
  the publish misuse guard (`shadow_reject`, sidecar_bitmap.rs:118-129)
  and `BitmapCut::pop` (bitmap_cut.rs:27-34) rely on. A's present
  tile-record encoding alone is **not** a complete fix: a fresh tile record
  at the large start does not clear the stale leaf slots it overlays, and
  the leaf fallback (§4.3) would answer those granules with the stale class.
- **Pending-word geometry.** One sidecar pending word covers
  `SIDECAR_WORD_BYTES = MIN_BLOCK * 64 = 1024` bytes
  (segment_layout.rs:268-269), i.e. **exactly one 1 KiB tile per u64 word**
  (`WORDS = GRANULES/64`, sidecar_bitmap.rs:26). Two starts in the same
  tile therefore share one pending word, and a cut's
  `pending.swap(0, AcqRel)` (bitmap_scan.rs:94, :99, :118) consumes **all
  bits of that word atomically** — the per-word scan advances one word per
  cut (bitmap_scan.rs:42-43, :81-85).

### state_byte.rs / live_tag.rs / support/facade/leaf_slab.rs
- `StateByte` write/read gated on `misuse-checks`/`debug_assertions`;
  release build is a no-op (state_byte.rs:144-158, :174, :200-202, :226).
- `LiveTag` variants exactly `1..=SMALL_CLASS_COUNT`; encoded = class + 1,
  0 = "no class" (live_tag.rs:4-7, :57-59; SMALL_CLASS_COUNT =
  size_classes.rs:238).
- `leaf_slab.rs`: 2 MiB THP-eligible slabs :1; intrusive free list in the
  first word of a free chunk; **free chunks can be stale**, take blindly skips
  zero/invalid entries :1-4, :35-39, :66-68. A pool leaf can therefore hold
  bytes of a previous life; the owner's zero-fill at promote (:236-241) is the
  only thing restoring interior-zero.

## 2. Artifact evidence

### 2a. From `p327/g1-callgrind-46598078235` (PROVIDED, with `.srcline.txt` source annotations)
- Operation counts: **grow1k 131,072 ops; growmix 182,842 ops; regrow
  136,724 ops** (PROVIDED).
- Promote zero-fill raw row (`.srcline.txt`, `write_bytes` at
  leaf_classes.rs:236-241): **D1mw 65,501 and DLmw 65,482** on grow1k. The
  **zero-fill row attribution itself** is 65,501/131,072 = 0.49973297 ⇒
  **0.4997 D1mw** and 65,482/131,072 = 0.49958801 ⇒ **0.4996 DLmw** per op —
  ≈ **0.50 write misses per op each**. This is an **attribution of
  cache-write-miss events to the bulk zero-fill**, not a prediction of
  removable cost.
- **Supplied-model net figure (ASSUMPTION, conditional, not observed):** the
  reviewer-supplied model assumes **2,048 *replacement class-record* line
  misses** for grow1k under modeled 64-byte lines / contiguous addresses (one
  2-byte record per 1 KiB block). The 2,048 count is **derivable from the
  PROVIDED artifact itself**: grow1k's 131,072 total ops comprise both alloc
  and free calls — `Run::alloc` and `Run::free` each increment `self.ops`
  once (examples/g1_wild_judge/enabled.rs:293-328), and `grow_fixed`
  allocates 65,536 blocks then frees them (:354-375) — so there are
  **65,536 allocations** and **only each allocation writes a class record**:
  **(131,072/2 allocations)/32 records per 64 B line = 2,048** replacement
  lines, matching the supplied assumption. The per-op decrement is
  **2,048/131,072 = 0.015625 exactly**. Under that supplied assumption,
  conditional on the 2,048 replacement misses at each level:
  (65,501 − 2,048) / 131,072 = 0.48410797 ⇒ **0.4841 D1**;
  (65,482 − 2,048) / 131,072 = 0.48396301 ⇒ **0.4840 LL** per op. This is a
  **conditional estimate under the 2,048 assumption, not an observed
  quantity**. Revision 15 additive caution: the subtraction is a
  **conditional first-order model** — the 2,048 replacement-record misses
  were **not measured**, so this is **not a measured saving and not a
  bound**, and the report does **not** claim that all zero-fill-attributed
  D1mw/DLmw events disappear under A. It remains conditional because the 2,048 cold tile-record line
  misses and the locality assumptions are **not measured**, and the formula
  assumes 32 consecutive record writes per line and that all 65,536
  allocations occur (no < 1 KiB interleave); real address alignment, line
  boundaries, cache reuse/eviction/hierarchy, and other changed miss sources
  may change the D1/LL net effects.
  Hierarchy levels (D1/LL) are **not independent** — the same store can be
  counted at both. **No hard net lower or upper bound is supplied or
  claimed** — the net depends on other cache effects — and the zero-fill row
  is **not** claimed to upper-bound the whole cache effect of the change.
- Timing/context rows (PROVIDED): grow1k sefer LL 1.630 / D1 2.978 vs mi
  1.103 / 1.765; growmix sefer 1.468 / 4.996 vs mi 0.971 / 3.284 (promote
  attribution 0.413 D1 / 0.402 LL); regrow sefer 1.136 / 2.831 vs mi 0.823 /
  2.169 (promote 0.280 / 0.269); promote ≈ **7.6 Ir/op attributed in
  grow1k** — this is an **attributed call cost** (events occurring inside
  `promote` calls), **not** a codegen-model net saving; **no data supports any
  Ir delta prediction**.
- Interpretation discipline (explicit): per-call *attribution* supports "these
  events occurred in `promote`"; it does **not** predict that a design change
  removes them. Each numerical miss figure below is a conditional model
  value or is unquantified; none is a hard bound.

### 2b. Local corroboration (OBSERVED, docs/perf/, file names only)
- `P256_SIDECAR_SLAB.md` + `P256_SIDECAR_SLAB_summary.csv` +
  `P256_g1_sidecar_paired_46579088490_*`: paired ratios head/base grow1k
  0.971 (0.961-0.981, 11/12), growmix 1.006 (CI contains 1), regrow 0.979
  (0.970-0.989); page faults head/base/mi grow1k 8,026/9,644/2,749; peak RSS
  MiB grow1k 1182.1/1174.4/1041.9.
- `P253_G1_LEAFPOOL_LINUX.md`: chunk pool from index 4 on huge-page slabs;
  growth scenarios faster in every repetition (0.926-0.965), grow1k page
  faults 24,997 → 9,643, RSS unmoved.
- `P254_LEAFPOOL_IR.md`: `ClassLeaves::promote` +1 Ir no-LTO growth16;
  thin-LTO promote 7,248 → 8,141 Ir total for growth16_n (net +415 with
  malloc-family savings); benches never reaching chunk 4 pay a one-time test.
- `P220_TEARDOWN_MISS_ATTRIBUTION.md`: growmix callgrind sim Sefer 5.54x LL
  read misses of mimalloc; leaf promotion 254 K LL read misses;
  `flush_class_internal` 617 K.
- `P221_SEGMENT_META_COLOR_NULL.md`: P220 LL-miss excess does not reproduce on
  the real host (conflict effect of simulator geometry).
- `OPEN_ITEMS.md` items ~159-160: before P253, sidecar class-code leaf chunks
  from System were 92-98% of growth-scenario extra page faults; THP threshold
  4 removed the slab-level share; first four leaf chunks + first small
  segments remain.

## 3. Candidate table

"Miss saved/op" columns refer to the grow1k promote zero-fill attribution
(≈ 0.50 D1mw + 0.50 DLmw ≈ 1.0 events/op total, §2a). The A estimate is the
conditional supplied-model figure (0.4841 D1 / 0.4840 LL under the
derivable 2,048 replacement-record lines — (131,072/2 allocations)/32 =
2,048, §2a/§3.1); **no hard net lower or upper bound is asserted** — attribution is not prediction, and the zero-fill row does not
bound the whole cache effect of the change.

| cand | idea | miss model/op (**conditional model value, not a bound**) | Ir effect | memory | protocol risk | impl scope | tests |
|---|---|---|---|---|---|---|---|
| **A (chosen)** | **redesigned slot encoding**: `AtomicU16[SEGMENT/1024]` record per 1 KiB tile (8 KiB / 4 MiB segment); record = `(start_granule_within_tile << 6) \| (class+1)`, 0 = empty; `encoded(g)` Acquire-loads tile `g/64`, returns the code when the record names the queried local granule, else falls back to the leaf lookup; leaves kept for < 1 KiB classes | grow1k **D1: conditional supplied-model estimate ~0.484, no hard lower/upper; LL: ~0.4840, no hard lower/upper** miss/op — conditional estimate from the source attribution (65,501/131,072 = 0.4997 D1mw, 65,482/131,072 = 0.4996 DLmw) minus the derivable first-order new record-store cold lines: grow1k's 131,072 ops = 65,536 allocations + 65,536 frees (alloc and free each count one op, enabled.rs:293-328; grow_fixed allocates then frees, :354-375) and only each allocation writes a record ⇒ **(131,072/2 allocations)/32 records per 64 B line = 2,048** replacement-record lines ((65,501−2,048)/131,072 = 0.4841 D1, (65,482−2,048)/131,072 = 0.4840 LL, §3.1); the count is derivable but **conditional** — the 2,048 cold line misses and locality assumptions are not measured, and the formula assumes 32 consecutive record writes per line and all 65,536 allocations; growmix/regrow attributions (0.413 D1 / 0.402 LL; 0.280 / 0.269) are **call-path attributions only — not ceilings, bounds, or estimates**; estimate NOT extended to mixed runs. **Conditional modeled estimate, not observed savings; does not claim D1 and LL are independent hierarchy levels** | promote calls structurally removed on ≥ 1 KiB workloads (grow1k ⇒ ~7.6 Ir/op attributed call cost no longer incurred), + record store issue cost + one-time array init; **no Ir delta is predicted** — 7.6 Ir/op is attributed calls, not a codegen-model net saving, and **no data supports any net Ir estimate** (no −5..−7 Ir/op claim is made) | **+8,192 B/segment of sidecar layout/virtual backing** (4,096 tiles × 2 B); NOT "resident regardless" — the backing is an OS-zeroed VM span / MADV_DONTNEED-re-zeroed pool span / System fallback (§1), so RSS/page faults depend on actually touched pages (not necessarily all 8 KiB); sparse sidecars that never touch record pages do not become physically resident merely from a zero-backed mapping; the first record write faults the page(s) containing its slot. Given struct inline placement, no exact RSS claim is made — measurement required (§8). Leaves retained only for < 1 KiB; if all 1,024 leaves were promoted the leaf path allocates up to 1,024 × 256 B = 256 KiB maximum allocated slab bytes (pool chunks are 4 KiB × 16 leaves each; 256 B is logical per leaf, not guaranteed RSS); dense ≥ 1 KiB segment: 8 KiB backing vs that 256 KiB ceiling. Sparse ≥ 1 KiB-only segment risk and page-fault comparison: see §4.5 | medium: record replacement lifecycle on class change; single-writer ordering protocol (§4.2) | sidecar_bitmap.rs `ClassMap`/`SmallSidecar` (~80 lines rough), leaf_classes.rs (issue/encoded split, promote gating, ~60 lines rough), small_sidecar.rs `initialize_at` record init + layout (~20 lines rough), bitmap_cut/scan readers unchanged API; files: sidecar_bitmap.rs, leaf_classes.rs, small_sidecar.rs, small_sidecar_backing.rs | new ghost scope (tile-record ordered ops) + discriminating fixtures; p8 promote/encoded inventories extended; loom `loom_class_tile_issue_actual.rs` (proposed actual-geometry harness; the existing `loom_sidecar_bitmap_actual.rs` is reduced-3KiB primitive P7 coverage only, §6b); miri `class_code_tile_map_publication_miri.rs` (proposed, System/atomic path only — the existing `class_leaves_publication_miri.rs` is NOT tile-map coverage) |
| B | run descriptors per batch | **D1: 0 lower is not asserted as a bound; estimate unquantified; grow1k zero-fill attribution 0.4997 D1mw is not a candidate upper bound; LL likewise (0.4996 DLmw)** — growmix 0.413/0.402 and regrow 0.280/0.269 are call-path attributions, **not ceilings**; no measurement supports any estimate | new decode cost on scan/cut (unquantified) | **FINITE (revision 10)**: R live descriptors × ~16 B, with R bounded by the number of block starts, which is bounded by GRANULES = LEAVES·LEAF_GRANULES = **262,144** (sidecar_bitmap.rs:25) — absolute worst case 262,144 × 16 B ≈ **4 MiB/segment of descriptors** (pessimistic — assumes every granule is a distinct run start, i.e. 16 B blocks); for ≥ 1 KiB classes only, R ≤ SEGMENT/1024 = **4,096** descriptors = 64 KiB/segment; per 4 KiB payload leaf the intersecting-descriptor span is bounded per uniform batch by max(1, 256/stride) descriptors (a batch's runs are uniform: stride ≥ 64 granules for ≥ 1 KiB classes ⇒ ≤ 4 per leaf per batch) and across all batches by SEGMENT/MIN_BLOCK = 262,144 — **finite everywhere, never unbounded** (§3.4-B) | medium-high: new publication ordering; descriptor retire/split lifecycle (free list is nonmonotone) and a **capped, preflighted allocation before any payload mutation** (§3.4-B) | new descriptor store with finite-capacity preflight; **rough**, no design exists: ~150-300 lines est. across sidecar_bitmap.rs + callers, unquantified beyond that | new ghost scopes |
| C | co-locate with free link / header — **split into two sub-variants (rev 5)**. **C1 (pure free-link word)**: a payload's intrusive link is unavailable while allocated/pending and is overwritten by user data, so a class code cannot survive until cut (`pop` reads `encoded` after free, bitmap_cut.rs:27-34) — **not sound by itself, unchanged**. **C2 (split producer-write/owner-consume variant, HYPOTHESIS/DESIGN, viable-but-not-preferred)**: the *foreign producer*, after unique ownership transfer, writes `class+1` into its now-dead block's payload first byte before the pending SeqCst RMW; the owner consumes that byte after the AcqRel cut and **before** `Node::write_next` overwrites it (drain holds the detached `BitmapRecord`, sidecar_drain.rs:367-389, reclaim calls `Node::write_next` :100-113); a per-1 KiB-tile `AtomicU8` start index (4 KiB/segment) replaces the class tile map. **Never claimed impossible or UB-by-construction**: the write is a legal allocator action on memory whose ownership has been transferred to the allocator | **D1: no bound asserted; estimate unquantified; the grow1k zero-fill attribution (0.4997 D1mw / 0.4996 DLmw) is not an upper bound** (growmix 0.413/0.402, regrow 0.280/0.269 are call-path attributions, not ceilings); C2: producer payload-byte write/coherence cost unmeasured and may offset any effect | +4,096 B/segment tile-start array (1 B per 1 KiB tile, zero-initialized at segment registration); no class tile map; leaf pool kept for < 1 KiB; RSS only from touched tile/payload pages | **high**: expands the address-only/no-reservation contract (routing.rs:1, heap_core_xthread/routing.rs:118-124, pin.rs:4-8); plumbing class through `publish_cached(ptr)` (ptr-only, route_pin_cache.rs:313) and `publish_foreign`; new soundness proof for producer dereference via original pointer (provenance/aliasing, Miri/lifecycle); changes `BitmapCut::pop` + drain to a new class-source API | C2: `publish_cached` signature + cache path (class from Layout, NOT dereferenced from ptr), producer write-before-RMW in publish_foreign, owner cut reads `base+offset` byte after swap, validate `1..=SMALL_CLASS_COUNT`, then `Node::write_next`; **rough**, ~100-250 lines est. across routing.rs / route_pin_cache.rs / pin.rs / bitmap_cut.rs / sidecar_drain.rs, unquantified | new loom scenario (producer write-before-RMW / owner cut+read / reclaim overwrite; reissue-and-publish); Miri with genuine provenance; ghost P7/P8 + new payload-class publication rule/fixture; C2 details §3.4-C2 |
| D | lazy class materialization at publication (revision 10: re-evaluated as a **concrete poor-risk design**, not a blanket impossibility) | **D1/LL: no bound asserted; estimate unquantified** — the class IS written at publication in this design, so it is **not** a true avoid-class path: `BitmapCut::pop` fatally requires `encoded` ≠ 0 (bitmap_cut.rs:27-34), and the record persists until cut, so the free-path read remains; the grow1k zero-fill attribution is not addressable by this candidate at all | class-store cost at publish replaces the promote fill; free-path metadata load remains (unquantified net) | **per-start map (revision 10, recomputed)**: either (i) `AtomicU8[SEGMENT/1024]` slot = offset/1024 (granule/64) — **maps the 1 KiB tile, not the individual start**: no local-start id, wrong for unaligned ≥ 1 KiB starts (the exact defect that sank the first A draft; revision 16: the index is offset/1024, not offset/64), so **not usable as stated**; (ii) per-start `AtomicU16[SEGMENT/1024]` with `(local<<6)\|(class+1)` — that IS candidate A's array (8 KiB/segment), minus A's owner-issue write point; or (iii) full granule byte map `AtomicU8[SEGMENT/MIN_BLOCK]` = 256 KiB/segment | **high (risk, not proven impossible)**: `publish(offset)` has no class/layout argument (sidecar_bitmap.rs:118) and `publish_cached(ptr)` is ptr-only (route_pin_cache.rs:313), so the layout/class must be plumbed through the whole cacheable foreign path AND publication must receive an owner-issued exact-start identity/generation before `publish_cached`, or an interior-pointer publication writes a record for a non-start granule — **the design stands only if that provenance/identity can be proven**; no-layout call sites have no implementation; class persists for cut, so no data is avoided | publish plumbing through routing.rs / route_pin_cache.rs / pin.rs + a publication-side map writer; **rough**: ~80-200 lines est., unquantified | p7 publish/cut rework (`p7_publish_acqrel`, `p7_cut_acqrel`, `p7_publish_requires_issue`) + a new exact-start-identity rule/fixture; **poor risk — evaluated, not recommended; A retained** |
| E | skip/trim promote zero-fill — **revision 10: evaluated as guarded per-line lazy init (E1), viable-but-complex; NOT rejected as unsafe, NOT recommended** | **D1/LL: estimate unquantified (unproven); the grow1k zero-fill attribution (0.4997 / 0.4996 per op) is not asserted as an upper bound** — E1 avoids zero-filling only class-code lines never touched by an issued start (revision 16 geometry correction: ≥ 1 KiB sizes do NOT all yield 4 starts per promoted leaf — a 4 KiB block has exactly ONE start in a promoted leaf, occupying one of its 64-slot code lines, while each 1 KiB tile per leaf holds 64 codes and each 1 KiB block start occupies one tile; per-leaf start-line count is conditional on the stride and the actual distinct start-lines, e.g. a 4 KiB class touches one line per leaf versus a 64 B-class layout's four 64 B lines zero-filled — no measured start distribution exists in this worktree, so no line-savings count is claimed); moreover A's tile bypass does not promote at all for ≥ 1 KiB classes, so E1's relevant share is confined to sub-1 KiB promotion whose start density depends on stride and is unquantified — **no numerical benefit is claimed** | removes at most the `write_bytes` share of promote's attributed 7.6 Ir/op **for untouched lines only**; adds valid-bit check/store Ir on issue and `encoded` (no data) | + valid-line state: 1 bit per 64-slot code line = 4 bits/leaf ⇒ packed `AtomicU64` present bitmap per 16 leaves ≈ **512 B/segment**, or 1 `AtomicU8` per leaf = **1 KiB/segment**; the valid-map backing itself must be zero-initialized at sidecar creation (same backing facts as A, §4.1) | **medium-high but tractable (not unsafe by construction)**: soundness requires the encoded read to gate on the line-valid bit (Acquire) and the owner to zero all 64 slots of a line **before** Release-setting its valid bit; a stale nonzero byte in a not-yet-valid line is readable by a remote unless the gate is on every read path; per-line lazy re-init and slot-clear on interior reissue add lifecycle state | leaf_classes.rs `promote` (defer fill), `issue_local`/`issue_in` (line zero + valid-bit set), `encoded` (valid-bit gate); **rough**: ~60-120 lines est. | new valid-line ordering rule + fixtures (line zeroed before valid-bit Release; `encoded` gates; late writer/reader races); **evaluated explicitly, not recommended — A retains promote full-fill for ≥ 1 KiB bypass simplicity** |

### 3.4 Candidate feasibility details (B–E; exact shapes, per-segment / per-leaf memory, RSS and page-fault consequences)

The table keeps one line per candidate; this subsection carries the exact
structures each would need, with OBSERVED / INFERENCE / ESTIMATE labels.
Per-segment figures assume `SEGMENT = 4 MiB`, `MIN_BLOCK = 16` (one granule),
one leaf = 256 granules = 4 KiB payload, 1 KiB tile = 64 granules (§1).

**Candidate A (chosen) — per-tile records (memory stated explicitly).**
Shape (OBSERVED in §3 table, restated): `AtomicU16[SEGMENT/1024]` record per
1 KiB tile. Memory (ESTIMATE, arithmetic): 4 tile records per 4 KiB payload
leaf × 2 B = **8 B per leaf**; leaves themselves are unchanged — for < 1 KiB
classes each leaf keeps its 256 B logical footprint and the pool keeps the
4 KiB-allocated 16-leaf chunks (§4.5), so A adds 8 B/leaf of sidecar state on
top, not a per-granule cost.

**Candidate A invalidation follow-on (revision 7):** A's encoding is sound
only per bump lifetime. The retained decommit reset (§1 reset facts:
bump → `payload_start`, BinTable heads and state bytes cleared, **sidecar
untouched**, route stays registered — decommit.rs:149-296) leaves old leaf
class bytes — and under A old tile records — intact while the monotonic
bump invariant restarts (§1). Because a new ≥ 1 KiB carve can cover old
subgranule slots, the §4.3 leaf fallback can return a stale old class for a
granule the new block merely covers. Fix required: **reset-time
invalidation** (§4.7) — zero every already-promoted leaf slot and the full
tile record array at retained reset, using explicit per-slot
`AtomicU16::store(0, Release)` record clears and per-slot
`AtomicU8::store(0, Release)` leaf-slot clears (this report proposes
per-slot atomic Release clears, not a plain or bulk memset; a concurrent
reader may therefore observe a zeroed intermediate while the reset is in
flight, and each write must be individually ordered rather than assuming
a fence-atomic bulk wipe). Reset eligibility is gated by
`live_count == 0`
(alloc_core_small_pool_impl.rs:62-67, :119-121;
decommit.rs:66-81) and the credit argument (:46-47) before any bump reuse.
**Scope of the gate (explicit):** `live_count == 0` excludes pending
reclaim obligations and publication credits only; it does **NOT** exclude
counted RoutePins and does not exclude owner registration-backed scan
borrows (the route stays registered across reset, §1), so it is not a
proof of owner-exclusive memory access to the sidecar arrays.
**Not implemented in this session; a design plan only.**
**Not implemented in this session; a design plan only.** Pool retention is
unaffected (§1: pooled segments keep bump + free lists, so their old entries
stay consistent).

**Candidate B — per-batch run descriptors.**
Shape (INFERENCE; no design exists in-tree): per `try_carve_batch` call the
owner appends a descriptor `{first_granule, stride_granules, count,
class + 1}` (~16 B packed; ESTIMATE of state only, not a measured cost).
Lookup for `encoded(g)` (INFERENCE): scan descriptors, accept `g` iff
`first ≤ g < first + count*stride` and `(g − first) % stride == 0`; return
`descriptor.class + 1`, else 0 (fallback to leaf as today). Exact-start comes
free from the `(g − first) % stride == 0` test, so the misuse exact-start
check (publish `shadow_reject`, sidecar_bitmap.rs:118-129) and `pop`
(bitmap_cut.rs:27-34) keep working. Failure mode (INFERENCE): descriptors
need lifetime management — the current free-list is reused/nonmonotonic, so
descriptor entries must be invalidated on cut/reclaim and on splits of a run,
which is exactly the new publication-ordering risk the table flags.
Memory (ESTIMATE, revision 10 — **finite, bounded**; the revision 8 word
"unbounded" is withdrawn): the descriptor count R is bounded by the number
of block starts, which is bounded by the granule count
GRANULES = LEAVES × LEAF_GRANULES = **262,144** per segment
(sidecar_bitmap.rs:25). Absolute worst case: 262,144 descriptors × ~16 B ≈
**4 MiB of descriptor storage per 4 MiB segment** — pessimistic (it assumes
every 16 B granule is a distinct run start) but **finite**; for ≥ 1 KiB
classes only, R ≤ SEGMENT/1024 = **4,096 descriptors ≈ 64 KiB/segment**.
Per 4 KiB payload leaf, the descriptors whose runs intersect the leaf are
bounded **per uniform batch** by max(1, 256/stride) (a batch is one class:
stride ≥ 64 granules for ≥ 1 KiB classes ⇒ ≤ 4 descriptors/leaf/batch,
with one extra boundary term at batch seams), and **globally across
batches** by SEGMENT/MIN_BLOCK = 262,144. Two protocol consequences follow
(INFERENCE): (i) the descriptor store must be **capped at a known finite
capacity and prefetched/preflighted before any payload mutation** — a
descriptor-store allocation failure must abort the batch before the bump,
matching the fail-before-mutation rule of §3.4; (ii) because the sidecar
free list is reused/nonmonotone, descriptors need an explicit
**retire/split lifecycle** (invalidate on cut/reclaim and on run splits)
with its own ordering rule and fixtures — this is the dominant new risk,
not capacity. RSS/page faults (INFERENCE): touched descriptor pages fault
proportional to the (finite) descriptor count actually touched, but batch
allocation growth itself can dominate RSS; no artifact in this worktree
quantifies either. The §2a grow1k attribution is a
call-path attribution, **not a ceiling** (unquantified estimate): the reduction materializes only for the
contiguous same-class carve path (a batch of up to 31 uniform blocks —
OBSERVED batch seam re-export at sidecar_bitmap.rs:16); consumers that
 benefit are the cut loop and the exact-start misuse check.

**Candidate C — co-locate with free link / header (rev 5: re-evaluated as three sub-variants).**

**(C1) Pure free-link word — not sound by itself, unchanged.**
A payload's intrusive link is unavailable while the block is allocated or
pending and is overwritten by user data — so it cannot hold a class code that
must survive until the remote publication / cut (`pop` reads `encoded` after
free, bitmap_cut.rs:27-34). Not viable without a new live-payload word, which
is not "0 spare-bit" any more. Revision 4's categorical "impossible" is
**softened**: impossible *for a pure free-link-only design*, not for the split
variant below.

**(C2) Split producer-write / owner-consume variant — HYPOTHESIS / DESIGN
ONLY, viable-but-not-preferred, NOT promoted.** This is a *different design*
than the original C row: the class code travels through the payload's first
byte, written by the foreign producer *after* unique ownership transfer, and
consumed by the owner *before* the free-list link is written.

*C2 shape (INFERENCE/DESIGN):*
- **Tile-start index:** `AtomicU8[SEGMENT / 1024]`, one byte per 1 KiB pending
  word tile — `SIDECAR_WORD_BYTES = 1024` (segment_layout.rs:268) means the
  pending bitmap word maps exactly one 1 KiB tile (`WORDS = 4096`,
  sidecar_bitmap.rs:25-26; 4 MiB segment, table_constants.rs:109). The byte
  stores `local_granule + 1` in `1..=64`, or 0 for none — i.e. *only the exact
  start*, not the class. Memory: 4,096 B per 4 MiB segment = 1 B per 1 KiB
  tile = 1 B per 4 KiB payload leaf (4 tile entries); since a ≥ 1 KiB class
  has stride ≥ 64 granules, at most one exact start per tile (same
  uniqueness arithmetic as A, §4.1), so at most one byte is nonzero per tile.
  < 1 KiB classes keep the existing `ClassLeaves` leaf pool unchanged
  (leaf_classes.rs:1-5 stores starts only). Zero-initialized at segment
  registration (same backing facts as A, §4.1); a route pin is required for
  owner reads.
- **Producer write (foreign free only):** `HeapCore::publish_foreign` has
  `ptr` and `Layout` (heap_core_xthread/routing.rs:32-57); it computes the
  class **from the Layout** (never by dereferencing `ptr` for class) and
  stores `class + 1` to `ptr.cast::<u8>()` (payload first byte of the
  now-dead block) sequenced **before** the SeqCst pending `fetch_or`
  (sidecar_bitmap.rs:129). This must be plumbed through the cache path:
  `publish_cached(ptr)` receives only the pointer (route_pin_cache.rs:313)
  and the pin's `publish_small_borrowed` only the offset (pin.rs:102-112),
  so a class/layout argument must be added through the cacheable foreign
  path — an API-surface expansion, one of the reasons C2 is not preferred.
  Local free is unaffected: the class byte is written only on foreign free.
- **Owner consume:** the owner drain holds a base pointer and consumes the
  detached `BitmapRecord` (sidecar_drain.rs:367-389); `reclaim_sidecar_record
  (base, offset, class)` has base/pointer and calls `Node::write_next(block,
  next)` (alloc_core_small_reclaim.rs:100-113; the drain caller is
  sidecar_drain.rs:367-392). The cut must therefore read the payload
  byte at `base + offset` **after** the AcqRel `swap(0, ..)` cut
  (bitmap_scan.rs:109-118) and **before** `Node::write_next` overwrites the
  first word, validating `1..=SMALL_CLASS_COUNT`. This replaces today's
  `BitmapCut::pop` class source: `pop` currently requires
  `ClassMap::encoded(granule)` and fatally rejects 0 before clearing bits
  (bitmap_cut.rs:21-34) — a new class-source API is needed, no class-map read
  at cut. `Node::write_next`'s safety contract (expects a private owned free
  block, node.rs:37-45) is satisfied because the owner reclaims the block
  into its free list after consuming the byte; the owner's `Bin` pop later
  reads `next` (alloc_core_small_impl.rs:377-400), so the free-list link
  written after the byte read must be preserved.
- **Ordering argument (hypothesis, needs formal review):** the producer's
  plain payload-byte store is sequenced-before the SeqCst pending RMW
  (Release side); the owner's AcqRel swap reads-from (synchronizes-with,
  via the RMW chain) that publication; the payload byte read therefore
  happens-after the producer's store — *provided no intervening write* to
  that byte. Intervening writes are excluded because (i) the user has
  transferred unique ownership to the allocator (`route_pin_cache.rs:304-309`,
  pin.rs:92-100), so no concurrent user access exists after the transfer, and
  (ii) the owner is barred from reissue until the old incarnation's bit is
  cut and reclaimed (sidecar_bitmap.rs:81-84). **Open soundness question for
  the reviewer:** whether the plain (non-atomic) byte read/write is
  data-race-free *under Rust allocation provenance/aliasing contracts* — the
  happens-before chain above is necessary but the reviewer must also accept
  the producer's dereference of the original pointer post-transfer as a legal
  allocator action (the test hook already uses `without_provenance_mut`,
  pin.rs:183-190, showing provenance care is expected here). This report
  does NOT assert the proof; it flags the exact scope of what must be proven
  (Miri with genuine provenance, lifecycle argument).
- **Misuse/exact-start validation:** the debug `shadow_reject` guard today
  reads preexisting `encoded` (sidecar_bitmap.rs:101-129, docs :109-112);
  under C2 publication no longer needs a class read from `encoded` before
  pending; exact-start validation is instead producer-side (incoming Layout
  class) + owner-side tile marker: `tile[start_tile]` must match the locally
  queried granule, and owner reclaim geometry already checks exact starts
  (alloc_core_small_reclaim.rs:60-76). `StateByte::shadow_reject` currently
  depends on encoded preexisting class only under misuse/debug.
- **Doubles / double-free honesty:** the unsafe contract already implies
  unique publication, so a duplicate concurrent foreign free is UB by
  contract; nevertheless today's misuse check catches only *some* double-free
  cases, and C2 must **not promise** to preserve that exact behavior — the
  payload byte would be written twice by two illegal frees with
  unpredictable content.
- **Cache/memory (ESTIMATE, unmeasured):** exactly the producer-written
  payload cache line is touched and is then rewritten by the owner's
  free-list link — potentially co-located line work (the original C idea's
  only genuine merit). Miss savings are **unmeasured**; the promote
  attribution (§2a) is a **call-path attribution, not an upper bound** — no
  net bound is claimed. Memory cost:
  4 KiB/segment tile array, no class tile map (per-block class lives at the
  payload), leaf pool remains for < 1 KiB. RSS arises only from touched
  tile/payload pages. The owner avoids the indirect atomic class-byte load,
  but the producer's data-byte touch may create coherence traffic and a
  payload cache miss — net effect unknown.

*Why C2 is evaluated viable-but-not-preferred (recommendation stays A):*
API plumbing expands the cacheable foreign path (`publish_cached` gains a
class/layout argument); it strains the repo's explicit
"address-only / no reservation access / no allocator-origin root through a
producer pin" contract (routing.rs:1, heap_core_xthread/routing.rs:118-124,
pin.rs:4-8); it changes `BitmapCut::pop` and the drain to read a payload
pointer and requires a fresh soundness proof (producer dereference through
the original pointer, provenance/aliasing, Miri/lifecycle) that does not
exist; it needs the tile-start array anyway (so it saves little vs A's
8 KiB); and it converts a cold sidecar read into a payload read/write with
possible coherence/cache regressions while improving exact-start validation
only via a new index. **Classification: plausible but higher risk and
unmeasured — never claimed impossible or UB-by-construction**, since the
producer write is a legal allocator action on memory whose unique ownership
has been transferred.

**(C3) Per-segment `StateByte`-style array — prior revision 4 sub-variant,
retained unchanged.**
Index `g = offset / MIN_BLOCK`, one byte per granule ⇒ 262,144 B = 256 KiB
per 4 MiB segment, i.e. 256 B per 4 KiB payload leaf. OBSERVED caveat: the
existing StateByte array is owner-only, plain (non-atomic), and
`#[cfg]`-dead outside misuse-checks/debug builds (state_byte.rs:144-158); a
remote read of it would be a data race without atomics, and converting to
atomics yields no dense savings over A (same or worse footprint, 1
B/granule vs 2 B/tile). Segment-header spare bits (INFERENCE): cannot encode
an arbitrary class for all start offsets — spare bits are per-header, not
per-block-start. State: cost per segment 256 KiB / per leaf 256 B (C3);
pages: none measured; cache savings: no data in this worktree. Fails on
(C3) cfg/race facts and cost.

**Candidate D — lazy class materialization at publication (revision 10:
re-evaluated as a concrete design with exact shapes; poor risk, NOT
blanket-impossible, NOT recommended).**
The revision 8 shape was wrong on its own terms: `AtomicU8[SEGMENT/1024]`
indexed at slot `offset / 1024` (equivalently granule/64) maps the **1 KiB
tile, not the individual start** — it stores no local-start id and cannot
represent an unaligned ≥
1 KiB start (the exact defect that sank the first A draft, §4.1; revision
16/17 correction, exact arithmetic: a granule is `offset / MIN_BLOCK =
offset / 16` (support/size_classes.rs:84, MIN_BLOCK = 16), so the 1 KiB
tile index is `tile_index = offset / 1024 = granule / 64`. **`offset / 64`
is NOT the granule index** — it counts 64-byte chunks, not 16-byte
granules — and it is neither the tile index nor a valid slot for a
SEGMENT/1024 array). Exact
shapes (INFERENCE/DESIGN):
- **(D-i) tile byte** (above): unusable as stated — no local id, unaligned
  starts collide/misattribute.
- **(D-ii) per-start record**: `AtomicU16[SEGMENT/1024]` with
  `(local<<6)|(class+1)` — this is **exactly candidate A's array** (8 KiB
  per 4 MiB segment), moved to the publication side. No memory advantage
  over A; it trades A's owner-issue write point (class known from the
  issue call) for a publication-side write (class must be derived at
  publish).
- **(D-iii) full granule byte map**: `AtomicU8[SEGMENT/MIN_BLOCK]` =
  **256 KiB per 4 MiB segment** (256 B per leaf) — 32× A's footprint, no
  offsetting benefit.
Why the design is poor risk rather than impossible (OBSERVED interface
facts + DESIGN conditions): `publish(&self, offset: u32)` carries no
layout/class (sidecar_bitmap.rs:118), `publish_cached(ptr)` is ptr-only
(route_pin_cache.rs:313), and `BitmapCut::pop` fatally requires a nonzero
`encoded` (bitmap_cut.rs:27-34). For D to be sound the publication path
must (a) receive the layout or class **before** `publish_cached` so the
class is computed from the Layout (never dereferenced), and (b) receive an
**owner-issued exact-start identity/generation** so an interior-pointer
publication is rejected — without (b), publishing an interior pointer
writes a record for a non-start granule and corrupts exact-start
validation. **D's hypothetical contract therefore terminates only if this
provenance/identity can be proven; that proof does not exist in this
worktree.** Honest classification: D does **not** avoid class data — it
writes the class at publication and the record persists for the cut's
`pop` read, so the free-path metadata read remains. The no-layout call
sites have no implementation under D at all. Verdict: **poor risk;
evaluated explicitly per reviewer request; A retained** — A writes the
same record at owner-issue where the class and exact start are already
known, with no publication-path plumbing.

**Candidate E — skip/trim promote zero-fill (revision 10: guarded
per-line design E1 evaluated explicitly; viable-but-complex, NOT rejected
as unsafe, NOT recommended).**
OBSERVED current cost: exactly 256 B zero-filled per promoted leaf
(`write_bytes(fresh, 0, LEAF_GRANULES)`, leaf_classes.rs:236-241) = 4 cache
lines cleared per promotion; the index byte is `g % 256` per leaf.
The naive skip remains unsafe for the reason already stated: pool chunks
are recycled without clearing (leaf_slab.rs:35-39), so interior slots can
hold stale nonzero encodings that `encoded` returns as valid classes.

**E1 — guarded per-line lazy init (DESIGN, evaluated, not chosen):** the
owner zero-fills exactly the 64-slot class-code lines that contain an
issued start, lazily, guarded by a per-line valid bit:
- `prepare_range`/`prepare_leaf` know `start, stride, count`, so the
  touched lines are known before promotion; `promote` defers the full
  256 B fill and the valid-line map is allocated zero-initialized with the
  sidecar backing (§4.1 backing facts — the valid map itself has no
  allocation at store time).
- **Shape of the valid state:** 1 bit per 64-slot code line = 4 bits/leaf ⇒
  a packed `AtomicU64` present bitmap per 16 leaves ≈ **512 B/segment**, or
  1 `AtomicU8` bitmap per leaf = **1 KiB/segment** (ESTIMATE, arithmetic).
- **Ordering (DESIGN):** on first issue into a line the owner zero-writes
  all 64 `AtomicU8` slots of that line (atomic stores — the memory is
  concurrently readable once the valid bit is set), **then** stores the
  class byte, **then** Release-sets the valid bit; `encoded` Acquire-loads
  the valid bit **first** and consults the class slot only if set. This
  closes the stale-byte hazard: a stale nonzero byte in a not-yet-valid
  line is masked by the gate, and a reader that has Acquire-observed the
  bit happens-after the line zero-fill. Reissue into an already-valid line
  clears/overwrites exactly the start's slot as today; reinit of an
  invalidated (reset/decommit) leaf reuses the same bit lifecycle; the
  §4.7 reset must additionally clear the valid-line bits.
- **Why it is not recommended (revision 16 geometry correction):** the
  prior "every promoted ≥ 1 KiB leaf touches all 4 code lines, saving
  nothing" claim was wrong: a 4 KiB block has exactly ONE start per
  promoted leaf (one 64-slot code line), each 1 KiB tile per leaf holds 64
  codes, and per-leaf start-line density depends on the class stride —
  ≥ 1 KiB sizes do not all yield 4 starts per leaf, and no measured
  start-line distribution exists in this worktree, so E1's line-savings
  share is UNQUANTIFIED, not proven zero (and A's tile bypass skips
  promotion entirely for ≥ 1 KiB classes, so E1's relevant share is
  confined to sub-1 KiB promotion whose density depends on stride).
  E1 is therefore evaluated as a guarded per-line lazy-init design whose
  benefit is unquantified — NOT rejected as inherently unsafe and NOT
  adopted. Against the unquantified benefit stand: an extra valid-bit gate
  load on every `encoded` read
  (the hot cut path), new line-init ordering rules, fixtures, and the
  512 B–1 KiB valid-map state. Verdict: **sound in principle (with the
  gate protocol above), complex, no measurable expected gain on the
  target workload — evaluated and declined; A retains the promote
  full-fill for the < 1 KiB path and bypasses promote entirely for ≥ 1
  KiB classes.**

  **E1 coherence check (revision 10, finding-4 pass — DESIGN semantics
  tightened; E1 remains evaluated and declined):** the gate protocol above
  is semantically coherent only with these four qualifications made
  explicit, without which the prose admits incoherent readings:
  1. **The valid-line gate must be consulted by EVERY leaf-byte reader**,
     not only the cut-path `encoded`: the unified A reader's leaf
     fallback (its record-miss path) and any debug witness read
     (`RoutedIssueRun::code_present`, route_slots.rs:452-456, which
     revision 6 already reroutes through the unified reader) must all
     load the valid bit (Acquire) before touching any class-code slot. A
     reader that skips the gate reintroduces exactly the stale-byte
     hazard the gate exists to close.
  2. **Monotone-within-incarnation valid bits:** a line's valid bit, once
     Release-set, is never cleared except by the §4.7 retained-reset
     invalidation (which must clear both the leaf slots and the
     valid-line bits, as already stated). Interior reissue inside an
     already-valid line clears/overwrites only the start's own slot and
     never drops the bit, so a line is never observed half-valid/
     half-stale after its first publication.
  3. **Slot-level updates inside a valid line need no ordering beyond
     atomicity:** readers gate on the line bit, and the bit was set only
     after the whole-line zero-fill; a later slot clear on interior
     reissue can be read stale only inside the same stale window the
     existing leaf bytes already admit (§4.2 staleness contract — the
     owner lifecycle exclusion bars a foreign free of the freed
     incarnation). No ordering rule beyond "zero line → store class →
     Release bit" is required; Relaxed slot stores inside a valid line
     would be coherent but are NOT proposed (Release-store uniformity is
     kept with the rest of the class-store protocol so one mutant covers
     it).
  4. **Composition with A:** E1 modifies only the < 1 KiB promote path
     (deferred per-line fill + gate) and adds no work to the ≥ 1 KiB tile
     bypass — a ≥ 1 KiB start never promotes and never sets a valid bit;
     its leaf line stays not-valid and masked, so the unified `encoded`
     resolves it via the tile record alone. This is coherent precisely
     because the gate masks the never-filled line instead of requiring a
     fill. With these qualifications E1 is internally consistent; the
     recommendation stands unchanged — declined on zero demonstrated
     ≥ 1 KiB benefit, not on incoherence.

**Candidate-readiness seams (OBSERVED; revision 6 — supersedes the
revision 5 claim that `SmallSidecar::issue` alone is the seam):** the
scalar seam `SmallSidecar::issue` (`(self.prepared(offset, class) ||
self.prepare(offset, class)) && self.bitmap().issue(offset, class)`,
small_sidecar.rs:363-366) covers only scalar/carve_block issues. The batch
path `AllocCore::try_carve_batch`
(alloc_core_small_impl.rs:853-861) never calls it: it calls
`RoutedIssueRun::prepare_range` on the run **before** any recommit / bump /
live-count / output mutation (alloc_core_small_impl.rs:861-869), then, after
mutation is committed, dispatches per issue group by
`per_block = granule_stride >= 256` (alloc_core_small_impl.rs:919-923):

- **Grouped path (< 4 KiB class):** `run.select_leaf(off)` resolves the
  prepared leaf (fatal `route_slots: batch issue commit on unprepared leaf`
  if not, route_slots.rs:381-389), then `run.issue_leaf_group(...)`
  (route_slots.rs:395-449) writes each slot and calls
  `ClassLeaves::issue_local` (leaf_classes.rs:361-372), one Release
  `class+1` store per block.
- **Per-block path (≥ 4 KiB class, `granule_stride >= 256`):**
  `run.issue_per_block` (issue_transaction.rs:271-301) calls
  `RoutedIssueRun::commit(offset)` per block (route_slots.rs:464-485),
  which re-resolves via `classes.resolve_leaf` only on leaf change and
  stores via `ClassLeaves::issue_in` (leaf_classes.rs:377-387); a
  never-prepared leaf fatals (`resolve_leaf` → None), never silently
  stores.

Any candidate that adds a class store (A's tile record, B's descriptor,
D's map) must therefore hook **both** batch modes and the scalar seam, and
both batch paths must route by `SizeClasses::block_size(class) >= 1024`
(size_classes.rs:431), not fall back to scalar `issue` as an afterthought:

- **Scalar seam (existing behavior preserved on < 1 KiB):**
  `SmallSidecar::issue` keeps `prepared() || prepare()` then
  `bitmap().issue`; under A the unified `bitmap().issue` writes the tile
  record (one Release store) when `SizeClasses::block_size(class) >= 1024`
  (size_classes.rs:431; the class index itself is not a byte size — the
  revision 10 wording `class >= 1024` is withdrawn) and the leaf byte
  otherwise.
- **Batch `prepare_range` — TWO branch structures (revision 8 correction;
  the revision 6/7 sentence "`RoutedIssueRun::prepare_range` handles both
  modes" is WRONG and is withdrawn):** the outer `IssueRun::prepare_range`
  (issue_transaction.rs:224-239) branches on `stride >= 256 * MIN_BLOCK`
  (i.e. `block_size >= 4096`, exactly — MIN_BLOCK = 16, size_classes.rs:84):
  - **stride < 4096 (grouped mode):** it forwards to
    `RoutedIssueRun::prepare_range` (route_slots.rs:358-373), which validates
    geometry and delegates to `ClassLeaves::prepare_range`
    (leaf_classes.rs:316).
  - **stride ≥ 4096 (per-block mode):** it does **NOT** call
    `RoutedIssueRun::prepare_range` at all; it runs a `prepare_for(off)`
    loop over all `count` starts (issue_transaction.rs:226-234), each
    forwarding to `RoutedIssueRun::prepare_for` (route_slots.rs:
    `prepare_for`) → `ClassLeaves::prepare_leaf` (leaf_classes.rs:269).
  Under A a large-class tile plan must therefore be validated at BOTH
  branches — but **instead of**, not in addition to, the leaf preparation:
  the grouped branch dispatches on `SizeClasses::block_size` (tile class →
  tile-plan geometry/index validation with no
  `ClassLeaves::prepare_range` call; leaf class → existing
  `ClassLeaves::prepare_range`), and the ≥ 4 KiB `prepare_for` loop routes
  each backing-aware `prepare_for` to tile-plan validation (geometry +
  record index, no `ClassLeaves::prepare_leaf`, no promote) for tile
  classes while retained leaf classes keep the current leaf preparation —
  tile-plan geometry/index
  validation must be routed into the per-block `prepare_for` path too,
  **before any mutation**; it must NOT be assumed that the scalar seam or
  the grouped `prepare_range` alone covers run-level preflight. Later
  writes: `issue_per_block` → `commit` → `issue_in` writes the tile record
  per start with no leaf cursor; grouped `issue_local` writes the tile
  record per start.
- **Scalar paths (existing behavior, OBSERVED):** `RouteSlots::
  prepare_small_issue` (route_slots.rs:185-218) calls
  `route.prepare_small(offset, class)` and builds
  `IssueTransaction::prepared` only on success; the commit half
  (`issue_small`, route_slots.rs:171-183 re-quoted here for the guard:
  `sidecar.prepared(offset, class) && route.issue_small(offset, class)`,
  fatal on failure) and `SidecarBitmap::issue`
  (sidecar_bitmap.rs:81-99) + `SmallSidecar::issue`
  (small_sidecar.rs:363-366: `(self.prepared(offset, class) ||
  self.prepare(offset, class)) && self.bitmap().issue(offset, class)`,
  `prepared` at :368-373) both rely on `prepared`/`prepare` guards. Under A
  **both** the `prepared` guard and the `prepare` attempt must be
  backing-aware for tile classes (`SizeClasses::block_size(class) >= 1024`):
  a tile-class prepare must NOT
  perform leaf prepare/promote, and the commit-side `prepared()` check must
  accept a tile record planned/prepared for the (start, class), then let
  the issue write the record; retained leaf classes keep the existing
  prepare/prepared behavior unchanged. `SmallSidecar::prepare` / `prepared`
  semantics (validate first, fail before any mutation) must be maintained.
  One possible shape (DESIGN, not implemented, not asserted to exist):
  add a common `ClassStore::prepare(start, class)` / `ClassStore::
  prepared(start, class)` layer that dispatches on class — tile mode does
  geometry/class validation only (the tile array is zero-backed at sidecar
  creation, §1 small-sidecar backing facts, so there is **no resource
  failure** to report) and leaf mode keeps the existing promote path; OR,
  alternatively, for tile classes skip `prepare` entirely and define
  `prepared` from a cached transaction token (the already-built
  `IssueTransaction::prepared(index, base, offset, class)`) so the
  commit-side check is pure arithmetic on the prepared tuple. Either shape
  is acceptable; this report specifies the requirement (backing-aware,
  fail-before-mutation, no leaf promote for tile classes), not the choice.
- **`try_carve_batch` dispatch and thresholds (OBSERVED,
  alloc_core_small_impl.rs:846-975):** the outer `try_carve_batch` calls
  `run.prepare_range(aligned_start, block_size, n)` **before** recommit,
  lazy commit, bump, live-count, output-slot or any class-store mutation
  (:858-861; the prepare call sits at :859 with the comment "Prepare every
  distinct start leaf before recommit/lazy commit or any class store,
  credit, output, or bump mutation"). After mutation it computes
  `per_block = granule_stride >= 256` (:922) — with MIN_BLOCK = 16 this is
  **exactly** `block_size >= 4096` (not an approximation). Note the
  thresholds are different criteria and must not be conflated: the
  **tile-mode** criterion under A is `block_size >= 1024` (record required
  for ≥ 1 KiB classes), while the **writer-shape** criterion is
  `per_block = granule_stride >= 256` ⇔ block_size ≥ 4096. A grouped class
  between 1 KiB and 4 KiB therefore enters the **grouped local writer**
  (`select_leaf` → `issue_leaf_group` / `issue_local`, :966-970,
  route_slots.rs:381-449, leaf_classes.rs:361-372) and must write tile
  records there; a class ≥ 4 KiB enters the **per-block writer**
  (`issue_per_block` → `commit` / `issue_in`, :956-961,
  issue_transaction.rs:311-336, route_slots.rs:464-485,
  leaf_classes.rs:377-387) and must write tile records there. The §6 route
  test must exercise both writer shapes for tile classes.

Any candidate that adds a class store (A's tile record, B's descriptor,
D's map) must therefore hook **both** batch modes and the scalar seam, and
both batch paths must route by `SizeClasses::block_size(class) >= 1024`
(size_classes.rs:431), not fall back to scalar `issue` as an afterthought:

- **Scalar seam (existing behavior preserved on < 1 KiB):**
  `SmallSidecar::issue` keeps `prepared() || prepare()` then
  `bitmap().issue`; under A the unified `bitmap().issue` writes the tile
  record (one Release store) when `SizeClasses::block_size(class) >= 1024`
  and the leaf byte
  otherwise. No leaf promotion / `resolve_leaf` is performed for A classes
  (≥ 1 KiB); the existing leaf preparation and issue remain for < 1 KiB
  (see the scalar-path bullet above for the exact guard structure).
- **Batch grouped preflight + issue (class < 4 KiB, including the
  1 KiB ≤ class < 4 KiB tile band):** preflight goes through
  `RoutedIssueRun::prepare_range` → `ClassLeaves::prepare_range` (grouped
  branch above); under A it **instead of** the leaf preparation dispatches by
  `SizeClasses::block_size`: for a tile class
  (`SizeClasses::block_size(class) >= 1024`, i.e. the 1 KiB ≤ class < 4 KiB
  band) it validates the tile plan — geometry plus record index in bounds
  for `count` at the given stride — with **no** `ClassLeaves::prepare_range`
  call and no leaf promote (tile mode can prevalidate the full range before
  any mutation; the array is zero-backed, §1 backing facts, so there is no
  resource failure to report); for a retained leaf class
  (`SizeClasses::block_size(class) < 1024`) it calls the existing
  `ClassLeaves::prepare_range` unchanged. Either way it returns `false` on
  any failure. Issue: `select_leaf` must accept a tile-planned class
  without a leaf cursor (today it fatally aborts on an unprepared leaf,
  route_slots.rs:381-389) and `issue_leaf_group` / `issue_local` writes
  the tile record (not the leaf byte) for every block start it covers,
  Release-ordered per §4.2.
- **Batch per-block preflight + issue (class ≥ 4 KiB):** preflight goes
  through the `IssueRun::prepare_range` `prepare_for(off)` loop
  (issue_transaction.rs:224-234), each `prepare_for` currently routing to
  `RoutedIssueRun::prepare_for` → `ClassLeaves::prepare_leaf`; under A
  that route dispatches by `SizeClasses::block_size`: for tile classes it
  performs tile-plan validation (geometry + record
  index) — no `ClassLeaves::prepare_leaf`, no promote, no leaf cursor; for
  retained leaf classes it keeps the current leaf preparation unchanged. Issue:
  `issue_per_block` → `commit` / `issue_in` writes tile records per start;
  `commit`'s fatal-on-unprepared rule remains fatal **only** on the
  impossible/unprepared leaf-class path (a mixed < 1 KiB class reaching
  the batch per-block mode), never as a record-store failure mode.
- **All-or-nothing and failure-before-mutation (revision 8, candid):**
  `try_carve_batch` preflight must complete **all** tile and leaf checks
  before any payload/live/output/bump mutation. HONESTY about existing
  behavior: the current preflight itself can mutate sidecar metadata —
  grouped `prepare_range` promotes leaves (sidecar state, not payload), and
  the ≥ 4 KiB `prepare_for` loop promotes leaf-by-leaf, so it may promote
  some leaves and then fail (return `false`) before the bump; no payload
  bump, live count, output slot, or class store happens after such a
  failure (alloc_core_small_impl.rs:859-861 returns `Err(())` immediately).
  This sidecar-metadata-only partial preparation is **preserved as-is**
  (candidly stated, not fixed by A). Under A: tile-plan failures (geometry,
  record-index bounds) return `Err` before any segment metadata or payload
  mutation; the tile case has no mid-batch failure mode because the plan is
  fully prevalidated (zero-backed array, no allocation at store time — §1
  backing facts, sidecar registration fails before segment allocation if
  layout init fails); scalar `prepare` stays strictly before mutation as
  today.
- **Explicitly NOT claimed:** the tile record store does **not** live only
  at the `SmallSidecar` scalar seam; the scalar seam does not cover
  `try_carve_batch`. The revision 5 sentence "any candidate … hooks in at
  this seam" was inaccurate for A on grow1k-style batch workloads, which
  are exactly the target workload.

**Proposed touched files and rough line estimate (no source edit is made
in this session; proposal only, nothing implemented or verified):**
`route_slots.rs` (`prepare_range`/`prepare_for` tile-plan validation for
both preflight branches + record-mode dispatch in
`issue_leaf_group`/`commit`/`select_leaf`,
~60-90 lines), `issue_transaction.rs` (`IssueRun::prepare_range`'s
`prepare_for` loop routed to tile-plan validation for ≥ 4 KiB stride;
`issue_per_block` unchanged shape;
`IssueRun::code_present` witness re-route, ~10-20 lines),
`alloc_core_small_impl.rs` (`try_carve_batch` pre-mutation record-plan
validation pass, ~20-40 lines), `sidecar_bitmap.rs` /
`sidecar_bitmap/leaf_classes.rs` (unified `ClassMap::encoded` /
issue-code split, promote gating, ~80-120 lines), `small_sidecar.rs`
(`initialize_at` record init + layout, scalar `issue` mode dispatch,
~30-50 lines).

**Debug witness (debug cfg, route_slots.rs:452-456):**
`RoutedIssueRun::code_present` currently calls
`self.classes.encoded(offset / MIN_BLOCK) == self.class + 1` against
`ClassLeaves` directly. Under A it must instead call the **selected unified
class map's** `encoded(witness_granule)`, which checks the tile record
(record names the queried local granule ⇒ class+1) and falls back to the
leaf encoding when `SizeClasses::block_size(self.class) < 1024` (the
leaf-byte branch is selected by block size, not the class index; the
revision 10 wording `class < 1024` is withdrawn). The witness must keep
its debug-cfg
consistency role in both storage modes: for a tile-recorded start the
expectation is `record(g/64).local_granule == g % 64 && class_code ==
self.class + 1`, asserted only under
`SizeClasses::block_size(self.class) >= 1024`; otherwise the expectation
is the existing leaf byte == `self.class + 1`. Any batch route that leaves
the start encoded in neither mode must fail the witness (and the §6 route
test below).

### 3.1 Why A's estimate is ~0.484 D1 / ~0.484 LL, not 1.0 (conditional supplied model)
**Source (PROVIDED attribution, §2a):** on grow1k the promote zero-fill row
(`write_bytes`, leaf_classes.rs:236-241) carries 65,501 D1mw and 65,482 DLmw
events over 131,072 ops ⇒ the zero-fill row attribution is
65,501/131,072 = **0.49973297 ⇒ 0.4997 D1** and 65,482/131,072 =
**0.49958801 ⇒ 0.4996 LL** miss events
per op. These are *attributions* of events to the zero-fill, not removable
costs.

**Model (SUPPLIED ASSUMPTION, derivable, conditional — not observed):** the
reviewer supplies the assumption of **2,048 replacement class-record line misses** for
grow1k under modeled 64-byte lines / contiguous addresses. That count is
**derivable from the PROVIDED artifact**: grow1k's 131,072 total ops comprise
BOTH alloc and free — `Run::alloc` and `Run::free` each increment `self.ops`
once (examples/g1_wild_judge/enabled.rs:293-328), and `grow_fixed` allocates
65,536 blocks then frees them (:354-375) — so there are **65,536
allocations**, and only each allocation writes a class record:
**(131,072/2 allocations)/32 records per 64 B line = 2,048** replacement
lines, matching the supplied assumption. The per-op decrement is
**2,048/131,072 = 0.015625 exactly**. Used verbatim as
the supplied parameter, conditional on the 2,048 replacement misses at each
level: (65,501 − 2,048)/131,072 = **0.48410797 ⇒ 0.4841 D1**
and (65,482 − 2,048)/131,072 = **0.48396301 ⇒ 0.4840 LL** per grow1k op.
This is a **conditional estimate under that assumption, not an observed
quantity**. Revision 15 additive caution: the subtraction of the 2,048
replacement misses is a **conditional first-order model** — the
replacement-record misses were **not measured**, so the model is **not a
measured saving and not a bound**, and the report does **not** claim that
all zero-fill-attributed D1mw/DLmw events disappear. It stays conditional because the 2,048 cold tile-record line
misses and the locality assumptions are **not measured**, and the formula
assumes 32 consecutive record writes per line and that all 65,536
allocations occur.

**Bounds discipline (explicit):** **no hard net lower bound and no hard net
upper bound are supplied or claimed** — the net depends on other cache
effects. The zero-fill row attribution is
**not** claimed to upper-bound the whole cache effect of the change, and 0 is
not asserted as a hard net floor (other miss sources may move in either
direction). Explicit qualifications: (i) this is a **modeled conditional
estimate, not observed savings**; (ii) it does **not** claim LL and D1 are
independent hierarchy levels — the same store may be counted at both (D1mw/
DLmw double-count question, §9.3); (iii) the validity conditions are: grow1k
allocations are in fact ~contiguous 1 KiB blocks with no < 1 KiB interleave,
the tile array is cold on store, the 32-consecutive-record-writes-per-line
and all-65,536-allocations assumptions hold,
and no other miss source moves (revision 15: in reality address alignment,
line boundaries, cache reuse/eviction/hierarchy and other changed miss
sources may shift the D1/LL net effects in either direction). If contiguous
allocation does not hold — or
record locality is otherwise worse than modeled — there are **fewer records
per cache line**, so the same record writes produce **more replacement-line
misses**, which can **reduce or erase the modeled savings and potentially
make the net effect negative**; the direction and magnitude of this effect
are **unmeasured**, and **no hard net lower or upper bound exists** for the
change. grow1k work-class composition is
orchestrator-supplied and not re-verified here (§9.7).

**Growmix / regrow are not extended, and no numerical savings estimate is
supported for them:** their promote figures (growmix 0.413 D1 / 0.402 LL;
regrow 0.280 / 0.269 per op) are **call-path attributions only** — events
occurring inside promote calls on those runs. They are **not ceilings, not
bounds, and not estimates**, and **no reasonable numerical savings estimate
is supported** for either workload; A leaves promote intact for < 1 KiB
classes, so **no per-mixed-run saving is claimed or quantified**. Nothing in
§3 totals-derived figures treat these attributions as removable savings (no
double counting of the 0.50+0.50 as a removable total).

### 3.2 What the 7.6 Ir/op consists of (attributed calls — NOT a saving estimate)
Per promoted leaf: cursor read (Relaxed :194), chunk/carve test, alloc record
(:235), `write_bytes` :236-241, 256-slot pointer-free (the fill is
pointer-free; slots are written lazily), Release mixed store :250, present
fetch_or :255, cursor bump :215. The **7.6 Ir/op** is an **attribution of
instructions executed inside `promote` calls** on grow1k — it measures where
Ir was spent, **not** how much a code change would save. Under A on a ≥ 1 KiB
workload the call disappears for those classes, but the tile store path adds
its own Ir, and **no codegen model and no data exist to predict the net Ir
delta**; accordingly **no net Ir estimate (in particular no −5..−7 Ir/op
figure) is claimed anywhere in this report**. The P254 growth16 rows concern
a **16-byte class** and **do not predict the grow1k candidate**; mixed-class
workloads keep promote for < 1 KiB classes.

## 4. Chosen design — Candidate A with tile records (redesigned encoding)

The first draft's 1-byte tile slot assumed `granule % 64 == 0` for ≥ 1 KiB
starts. That assumption is **withdrawn**: geometric classes are rounded to
16 B (size_classes.rs:91-98) and runs advance by `stride = block size`
(issue_transaction.rs:311-336), so a 1200 B class starts blocks at 1200 B
multiples inside a tile. The design below records the start granule within
the tile explicitly.

### 4.1 Layout (Candidate A, redesigned slot encoding)
- Add to the small-sidecar state: `tile: [AtomicU16; SEGMENT / 1024]`
  (4,096 records for a 4 MiB segment ⇒ **8 KiB per segment**, not 4 KiB;
  index `granule / 64`).
- Record encoding: `record = (local << 6) | (class + 1)` where `local` =
  `granule % 64` (the start's offset within the tile, 0..63) and `class + 1`
  is the 6-bit code, `1..=SMALL_CLASS_COUNT` (49/55/58 by feature set, always
  ≤ 63 — size_classes.rs:158). `record == 0` means "no ≥ 1 KiB start
  recorded in this tile". Record value range: `local ≤ 63`, `code ≤ 63` ⇒
  fits `u16` with room to spare (max `(63<<6)|63 = 4095`).
- Interior granules and all < 1 KiB starts never write the tile array; leaf
  bytes and interior-zero behavior are exactly as today (promote fill
  :236-241 unchanged for the leaf path).
- Uniqueness (OBSERVED arithmetic, §1b): a ≥ 1 KiB class has stride ≥ 64
  granules and blocks are non-overlapping, so **at most one ≥ 1 KiB start can
  occur in a 64-granule tile** — one record per tile is sufficient.
  Coexisting < 1 KiB starts in the same tile are leaf-encoded only.
- `ClassLeaves` leaf arrays are retained unchanged for classes < 1 KiB; their
  promote path is unchanged and still zero-fills.
- Backing/init (facts, §1): the sidecar backing is an OS-zeroed VM span
  (`SmallSidecarBacking::Vmem`, small_sidecar_backing.rs:1-13), a Linux 2 MiB
  slab span re-zeroed by `MADV_DONTNEED` (:52-70), the explicitly-zeroed
  System path under miri (small_sidecar.rs:137-150), or the explicit-
  construction loom path (small_sidecar.rs:64-66, :262-266). Consequences for
  the record array: **Vmem/slab path** — the array lands all-zero with no
  userspace fill (open proof gate: byte-zeroed memory reinterpreted as valid
  `AtomicU16` cells must be stated in the safety argument, as it already is
  for `AtomicU64` pending words); **miri System path** — `allocate`'s explicit
  zero-fill covers the array; **loom path** — `initialize_at`/construction
  MUST be extended to build each record as `AtomicU16::new(0)`; **System OOM
  fallback** — `initialize_at`'s per-word init MUST be extended to the record
  array before any Release publication that exposes it (same
  initialise-before-publish rule as promote). Target support of `AtomicU16`
  is an **open proof gate**: hosted 64-bit targets in CI support it; exotic
  `no_std` targets without `AtomicU16` need a cfg fallback or a documented
  platform floor (UNRESOLVED, §9).

### 4.2 Writer protocol (owner-only, single writer)
1. `issue(granule, class)` where `SizeClasses::block_size(class) ≥ 1,024`
   (size_classes.rs:431) — the ≥ 1 KiB threshold is derived from
   `block_size(class)`, not a precomputed "boundary class"; if the class's
   block size is not 1 KiB-aligned the store is still exactly one record per
   tile (≤ 1 ≥ 1 KiB start per tile, §4.1), never more: owner stores
   `tile[granule/64].store(((granule % 64) << 6) | (class + 1), Release)`
   **before** the caller's publish. If the tile already held a different
   record, the store replaces it in one Release store (no RMW, single owner,
   issue is owner-only — sidecar_bitmap.rs:81-97).
2. Free-side transition of a recorded start: the tile record is **kept unchanged** throughout live allocation, terminal publication, the owner cut, `BitmapCut::pop`'s read of `encoded`, and reclaim — a remote free/cut needs the OLD incarnation's class code until the owner cut's `pop` reads it (bitmap_cut.rs:27-34), and the current issue/publish interface has **no per-free tile clearing**: `issue` is the only record writer. Only after the old incarnation is fully cut and reclaimed may the owner re-`issue` at that granule; at that point it either writes/replaces the record (class ≥ 1 KiB, one Release store) or clears it (`store(0, Release)`) before the leaf-byte store when the new class is < 1 KiB, so the record and the leaf never disagree about who owns the start. **Reset
(§4.7) is the third writer**: the retained decommit reset zeroes all
promoted leaf slots and the whole tile array — the only writer allowed to
clear records whose incarnations it did not itself re-issue — because at
reset every incarnation on the segment is already cut and reclaimed
(live_count == 0). **On a local free** the record may remain stale (still naming the freed granule), exactly like the pre-existing local-free staleness of the `ClassLeaves` class byte; a local free does not publish a pending sidecar bit and does not trigger an owner cut, so no pending publication was created by that local free and none is consumed by it. The valid ownership-transfer contract (`SidecarBitmap::issue` requires the prior incarnation's bit to be already cut and reclaimed, sidecar_bitmap.rs:81-84) prevents any later foreign free of that already-freed instance. A future **valid** allocation reusing that start is owner-issued after the prior lifecycle completes; if its class is < 1 KiB, the owner clears the stale tile record (`store(0, Release)`) before the leaf-byte store, so the record and the leaf never disagree about who owns the start. (For **remote** publication the record is retained unchanged through terminal publication, the owner cut, `pop`'s read of the old class, and reclaim — see above and §4.2 step 3.) `encoded` falls back correctly for any other granule. LiveTag/StateByte-visible bytes are unchanged: leaf bytes store
   exactly `class + 1` in all issue paths (:371, :386, :403) and the
   `shadow_reject` misuse guard reads `encoded`, which returns identical
   values whether the record or the leaf answers (§4.3).
3. Lost-class review (exact lifecycle, corrected): the record and the pending
   bit for the same incarnation form a **two-object relation**, and a single
   Release store on the record does NOT by itself give pre/post ordering
   against cutters. The actual chain is: producer `pending.fetch_or(SeqCst)`
   (:129) is the publication linearization; the owner's cut is the
   `pending.swap(0, AcqRel)` (:109-118) whose `pop` reads `encoded`
   (bitmap_cut.rs:27-34) and fatally rejects 0 — so **the owner cannot
   meaningfully change a tile record until the prior pending bit naming that
   incarnation is consumed**, because `pop` must read the OLD incarnation's
   class from `encoded` at that moment: replacing the record earlier would
   make `pop` attribute the old granule to the new class. The owner is
   barred from re-`issue` until "the previous incarnation's bit is already
   cut and reclaimed" (issue doc, sidecar_bitmap.rs:81-84), and the drain
   path (arm `fence(SeqCst)` + full `pending` drain, ingress.rs:8-9, :69-72)
   ensures any pending publication is either included in a full scan or
   triggers notification before the drain completes; it is an ingress-side
   completeness mechanism only, not a memory-order proof for the new record
   store. Safety rests on the owner lifecycle, not on any SeqCst total-order
   pair: an AcqRel swap is *not* in the global SeqCst total order, so the
   cut and the SeqCst publish are not ordered by SC ordering against each
   other. `SidecarBitmap::issue` contractually requires the prior
   incarnation's bit to be already cut and reclaimed
   (sidecar_bitmap.rs:81-84); the owner drains cuts and pops the old encoded
   class before reclaim/reissue; the new record is written by the owner only
   after that lifecycle completes; and the allocation handoff carries the
   class publication (Release store) to the producer before any new pending
   publish (SeqCst RMW, :129). The cut uses the AcqRel swap (:109-118) whose
   `pop` Acquire-loads `encoded` (bitmap_cut.rs:27-34) — this load runs
   under the OWNER's registration-backed `RouteScan`/cut borrow, NOT under
   the producer's `RoutePin` (§11): `RouteScan` is returned by the owner
   registration in `RouteSlots::scan_small_from` (route_slots.rs:253-284)
   and `consume_small_cuts` drives `next_cut`/`pop`/reclaim through that
   owner-side borrow (sidecar_drain.rs:338-399). Given that lifecycle
   exclusion, a cutter's `pop` either (a) sees the pre-transition record — valid for the
   granule it consumed, since that granule was still live under the old
   class — or (b) sees the post-transition record — valid for the new
   class. A record is never overwritten or cleared while the granule it names
   is still live-and-pending, because the owner only writes the record again
   after the cut that consumed that pending bit and the reclaim (I1: every
   published offset is cut exactly once, ghost-rules.json P7); the OWNER's
   registration-backed scan/cut borrow keeps the sidecar backing alive
   across the reader's whole operation (§11; the producer `RoutePin` is a
   separate capability that keeps the sidecar alive across the producer's
   own terminal RMW and `after_publish`, pin.rs:102-111). It is this
   lifecycle exclusion — old
   bit consumed and old class popped before any reclaim/reissue or new
   record store — that prevents overwritten old records, not a fabricated
   ordering between the SeqCst RMW and the AcqRel swap. **
   Different-start same-tile exclusion** is temporal, not spatial: tile
   arithmetic (≤ 1 ≥ 1 KiB start per tile, §4.1) holds only within one
   incarnation's non-overlapping runs; across incarnations, a new ≥ 1 KiB
   start at a *different* local granule of the same tile can be recorded only
   after the old record's incarnation is cut and reclaimed (issue
   precondition + drain), so a replace can never overwrite a record whose
   pending bit is still live. A stale record surviving into a new incarnation
   is additionally excluded on route re-registration, where the sidecar is
   freshly zeroed (publish doc, sidecar_bitmap.rs:107).
4. No promote is needed for ≥ 1 KiB starts: no leaf pointer, no zero-fill, no
   present bit for those granules. Promote remains only on the < 1 KiB leaf
   path (unchanged, :226-256).

### 4.3 Reader protocol (`encoded`)
```
fn encoded(g):
    r = tile[g/64].load(Acquire)
    code = r & 0x3F
    if r != 0 && code != 0 && (r >> 6) == (g % 64) {
        return code                       // record hit: this granule is the recorded start
    }
    // fallback: current leaf path (mixed ptr Acquire :295, byte Acquire :407-416)
    return leaves_encoded(g)
```
**Stale-fallback caveat (revision 7):** the leaf fallback is only as
trustworthy as the leaf contents. After a retained decommit reset the leaf
bytes of previously promoted leaves can hold OLD-incarnation classes until
the §4.7 reset invalidation zeroes them; until §4.7 ships, `encoded` may
return a stale nonzero code for a granule that is merely interior to a new
≥ 1 KiB block carved over the rewound bump (§1 reset facts). The record
hit path alone is not a complete defense: it answers only the one recorded
start; the stale leaf slots it overlays are answered by this fallback.
Same-tile note: because one pending word maps exactly one tile
(segment_layout.rs:268-269), a tile can transiently hold a record naming
one start (g1) while a different start (g2) of the same tile is reissued
from the leaf path — the record and leaf encode **different local granules**
by design, and each query matches only its own granule field (§6 item 7).
- The record names exactly one (local granule, class) pair; a queried
  granule that is interior, or a < 1 KiB start sharing the tile, mismatches
  the `r >> 6` field or the code check and falls back to the leaf lookup —
  the leaf path answers those granules exactly as today.
- The record load and the fallback run under the OWNER's
  registration-backed scan/cut borrow (`RouteSlots::scan_small_from`
  returns `RouteScan` from the owner registration, route_slots.rs:253-284;
  `consume_small_cuts` holds that borrow through `next_cut`/`pop`/reclaim,
  sidecar_drain.rs:338-399), and route/sidecar backing cannot be released
  until the owner's registered scan/cut borrows are dropped (§11) — NOT
  under the producer's `RoutePin`, which instead keeps the sidecar alive
  across the producer's terminal RMW and `after_publish` (pin.rs:102-111)
  and grants no owner access. Each role's lifetime rule is stated
  separately in §11 and the two are never conflated.
- Cost: one Acquire u16 load on every `encoded` call (not only tile bases —
  the index is `g/64` regardless of `g % 64`); the fallback adds the
  existing leaf load only on mismatch. Interior granules of ≥ 1 KiB blocks
  always miss the record (local mismatch or, for interior starts, code 0) —
  but interior granules of live large blocks are never issued starts and cut
  only consults start granules, so the fallback traffic matches today's
  leaf-only traffic on the free path.
- Cut path unchanged: `pop` still reads `encoded` and rejects 0
  (bitmap_cut.rs:27-34); record hit and leaf hit both return a code in
  `1..=SMALL_CLASS_COUNT`.

### 4.4 Ordering summary for the record array
- Owner record store/replace/clear: **Release**, sequenced before any
  leaf-byte stores of the same transition and before the pending publish
  (SeqCst). There is no free-side clear in the current design: the record is
  written or cleared only at owner re-`issue`, after the prior incarnation is
  cut and reclaimed. The P7 full-scan handoff protocol handles in-flight
  publisher publication/notification; it does not order record stores.
- Reader: **Acquire** load of `tile[g/64]`; on hit, the code is used; on
  miss, leaf fallback with today's Acquire chain (:295, :407-416).
- `initialise-before-publish` (P8/R3) extends to the record array on
  System-backed sidecars. Publish-before-presence (P8/R3) is unchanged for
  the leaf path; records have no presence bit. Visibility nuance: the
  pending publish (SeqCst) is the *publication point* — owner stores are
  Release, sequenced before the publish — but readers Acquire-load the
  record on every `encoded` query and may observe a record without having
  observed the publish. That early visibility is harmless, not a proof gap:
  the record is written only by the owner after the prior incarnation's
  lifecycle completes (§4.2.3), so a record observed early still names a
  class valid for the current incarnation — the same (a)/(b) exclusion as
  cut paths.

### 4.5 Memory / RSS / page faults
- Per segment: **+8,192 B of sidecar layout/virtual backing** (record array,
  4,096 tiles × 2 B). This is virtual backing only: the sidecar backing is an
  OS-zeroed VM span, MADV_DONTNEED-re-zeroed pool span, or System allocation
  (§1), so RSS/page faults depend on the pages actually touched, not
  necessarily all 8 KiB. A sparse sidecar that never touches a record page
  does not become physically resident merely because the mapping is
  zero-backed; the first write to a record faults the page(s) containing that
  slot. Given the struct-inline placement, no exact RSS figure is claimed;
  measurement (§8) decides.
- Comparison against leaves (allocation, not RSS): if all 1,024 leaves were
  promoted the leaf path allocates up to 256 KiB maximum slab bytes for a
  segment (pool chunks are 4 KiB, 16 leaves each; 256 B is the logical per-leaf
  size) — not guaranteed RSS.
- Sparse ≥ 1 KiB-only segments (few live blocks): today the first promote
  pulls a 4 KiB chunk; under A the cost becomes the record pages actually
  touched — at most the 8 KiB backing, but only pages containing issued starts
  fault in. With many small-class segments the touched-page share is the main
  RSS regression risk (growmix/wild/phase); quantify in the paired rotation
  with fault/RSS telemetry (§8). Mitigation to evaluate: inline placement with
  already-resident sidecar metadata pages (UNRESOLVED placement, §9).
- Page faults: record pages fault on first ≥ 1 KiB issue per tile, replacing
  the 4 KiB chunk first-touch that P253/P256 already reduced to the residual
  "first four chunks" share. Expected fault change on grow1k: negative (no
  leaf chunks at all); on growmix/regrow: mixed; on wild/phase: positive
  small. Decision by measurement (§8).

### 4.6 Scope / proof gate for the ≥ 1 KiB promote bypass
Because the alignment premise changed, the promote bypass is stated as a
**narrow proof gate**, not an unproven finalized claim: the bypass applies
exactly when (i) the issued class has `SizeClasses::block_size(class) ≥
1,024` (size_classes.rs:431; so stride ≥ 64 granules, guaranteeing ≤ 1
record per tile — the threshold is per-class block size, not a "boundary
class", and an unaligned block size still yields one record per tile), (ii) the class code fits the 6-bit field
in every enabled feature set (SMALL_CLASS_COUNT ≤ 63, OBSERVED), and (iii)
the start granule's record + Release ordering precedes publish. Workloads
mixing < 1 KiB classes keep the leaf path and its promote cost. On grow1k
(all work classes ≥ 1 KiB, orchestrator-supplied) this removes the promote
calls; the miss effect remains the conditional §3.1 model value decided by
the §8 rotation — **not a bound and not a prediction** — and **no net Ir
prediction is made** here.

### 4.7 Reset invalidation for the tile records and promoted leaf slots (DESIGN PLAN, revision 7 — NOT IMPLEMENTED)

The retained decommit reset (§1) rewinds the bump and clears BinTable heads
and state bytes but not the sidecar. Two stale surfaces survive it: (i)
already-promoted `ClassLeaves` leaves with nonzero class bytes — a
**pre-existing** hazard, present without A; (ii) under A, tile records
naming old ≥ 1 KiB starts.

**Plan (owner-only, at `decommit_empty_segment_impl` retained leg,
decommit.rs:149-296, before flagging reuse):**
1. **Exclusion, stated accurately (revision 12 correction).** The reset is
   reached only with `live_count == 0` (eligibility gates
   alloc_core_small_pool_impl.rs:62-67, :119-121; hook precondition
   decommit.rs:66-81), and every outstanding publication holds a credit
   that keeps `live_count > 0` until owner reclaim
   (alloc_core_small_pool_impl.rs:46-47). Therefore at reset every carved
   incarnation on the segment is already cut, popped, and reclaimed; no
   pending bit, live credit, or in-flight producer publication *reclaim
   obligation* for this segment can exist. **This does NOT by itself make
   plain bulk writes exclusive**: `live_count == 0` excludes pending
   reclaim obligations and publication credits, but counted route pins
   (`Entry.refs`, route_slots.rs observers) and owner registration-backed
   scans may still be in flight and Acquire-reading the sidecar. Plain
   stores therefore lack exclusivity against concurrent readers; the
   clears must be ordered stores (see steps 2 and 5), and a concurrent
   reader may observe a zeroed leaf slot or record mid-reset — a defined
   intermediate state ("no encoding"), not an inconsistent one.
2. **Zero all already-promoted leaf slots.** For each leaf whose present bit
   is set, zero all 256 slots with an explicit `AtomicU8::store(0, Release)`
   **per slot** (**NOT plain stores**: as
   stated in step 1, counted route pins and owner scans can still be in
   flight; each clear is an ordered Release store so any concurrently
   Acquire-reading pin
   or scan observes a defined zeroed state, and each clear is sequenced
   before the first post-reset issue store; readers' Acquire loads consume
   this visibility). This is a visibility statement only: no atomic-batch or
   whole-array happens-before is claimed — concurrent readers may observe
   zeroed slots mid-reset, a defined "no encoding"
   intermediate, not UB. Do NOT simply free/drop leaves: keep
   it a contents-clear so pool chunk accounting is unchanged.
3. **Zero the full tile record array** — an explicit
   `AtomicU16::store(0, Release)` **per tile record** (4,096 stores for a
   4 MiB segment); no "bulk Release zero" of the 8 KiB array is claimed or
   assumed: a full-tile-array clear, not a selective one —
   the reset has no cheap way to distinguish old/new records, and old/new
   large records can differ arbitrarily across lifetimes, so per-record
   triage would be unsound-by-omission.
4. **Route stays registered**; no sidecar drop, no re-registration, so the
   "freshly zeroed sidecar" re-registration rule (sidecar_bitmap.rs:107)
   does not apply — hence steps 2-3.
5. **Ordering statement (no SeqCst claim):** the reset clears are
   owner-only **Release** stores (step 1: plain writes would not be
   exclusive against counted route pins or owner scans still in flight)
   sequenced before the first post-reset
   carve/issue; the issue store is Release and the handoff to any producer
   precedes that producer's SeqCst pending publish (existing chain). Readers
   Acquire-load (§4.4). This report asserts only Release/Acquire
   happens-before along the issue/handoff/publish chain; it does **not**
   assert any position of the AcqRel cut swap or these stores in the SeqCst
   total order (that ordering was never needed — §4.2.3).
6. **Lifecycle alternative (recorded, not chosen):** a sidecar generation
   counter compared at `encoded` time could make stale records/bytes
   self-invalidating without the bulk clear, at the cost of an extra load on
   every read. The bulk clear is preferred because reset is rare and the
   read path stays one load.
7. **Pool path excluded:** pooled segments skip the reset entirely
   (alloc_core_small_pool_impl.rs:87-91) and keep consistent state; the
   release leg (:155-160) precedes whole-reservation recycling and needs no
   sidecar work. Invalidation is required **only** on the retained-reset
   leg.

## 5. Orderings preserved / added (precise)

Preserved (OBSERVED): issue Release :371/:386/:403; mixed pointer Release
:250; present Release :255; pointer + byte Acquire :295/:407-416; pending
publish SeqCst :129; scan Acquire/AcqRel :109/:118; RoutePin spans the RMW;
class issue precedes publish; StateByte release no-op.

Added (design): owner record store/replace/clear **Release**, sequenced
before any leaf-byte stores of the same transition and before the pending
publish; no free-side record clear exists — records are written/cleared only
at owner re-`issue` after the prior incarnation is cut and reclaimed; record load **Acquire** in `encoded` (index `g/64`, checked on every
query), after the pending-bit observation for cut paths, under the owner's
registration-backed scan/cut borrow (§11), never under the producer's
`RoutePin`.
The `initialise-before-publish` ghost rule (P8/R3) extends to the record
array for System-allocated sidecars. `publish-before-presence` (P8/R3) is
unchanged for the leaf path; records have no presence bit. The pending
publish (SeqCst) is the publication point (Release stores sequenced before
it); readers may Acquire-load a record before observing the publish, which
is safe only because of the owner lifecycle exclusion of §4.2.3.

## 6. Ghost scopes / rules / fixture inventory

OBSERVED in `docs/verification/ghost-rules.json`: protocols P7 (:260) and P8
(:286); P8 reason (:308) requires the ClassLeaves ordered-op inventory per
function (R2 ×6), initialise-before-publish and publish-before-presence in
promote (R3), Drop walking presence bits (R3), and forbids the Dense
constructor in production (R5, keeps `from_leaves` in `SmallSidecar::bitmap`).

**Exact protected fixture IDs (OBSERVED, `fixtures` keys in
ghost-rules.json).** P7 (rule `sidecar/*`, :4073-:4211):
`p7_publish_acqrel` (:4097), `p7_issue_release` (:4122), `p7_cut_acqrel`
(:4149), `p7_ghost_published` (:4168), `p7_ghost_cut` (:4211),
`p7_publish_requires_issue` (:5606). P8 (rules `class-leaves/*` and
`small-sidecar/*`, :4238-:4588): `p8_prepared_inventory` (:4238),
`p8_prepare_inventory` (:4258), `p8_promote_inventory` (:4291),
`p8_issue_inventory` (:4348), `p8_issue_local_release` (:4374),
`p8_encoded_inventory` (:4407), `p8_drop_inventory` (:4452),
`p8_init_before_publish` (:4478), `p8_publish_before_presence` (:4506),
`p8_drop_walks_presence` (:4532), `p8_no_dense_in_prod` (:4559),
`p8_uses_class_leaves` (:4588).

**Protected scopes / trailer rule (OBSERVED, CLAUDE.md:1130-1150):** ghost
checks (`crate::ghost::ghost_assert!`/`ghost_event!`), the per-site rules of
`docs/verification/ghost-rules.json` checked by `crates/verify/ghost-lint`
(CI job **`ghost-guard`**, CLAUDE.md:1135), and the ordering-site inventory
`node scripts/ghost_inventory.mjs --check` (every atomic/ordering site claimed
by exactly one catalog scope, CLAUDE.md:1136). Rule at CLAUDE.md:1147: **any
future commit touching a place a rule protects carries an `Invariant-Check:`
trailer per touched rule, with `Change`, `Why` in the rule's invariant terms,
and `Covered-by` naming the loom/miri/kani test, ghost id and fixture**
(enforced by `scripts/verify-invariant-trailers.mjs`). CLAUDE.md:1152: a ghost
PR must keep production machine-identical (CI job **`ghost-zero-cost`**).
No checks were run in this session (no builds/tests/CI).

Required changes for A (INFERENCE from the catalog structure):
1. New ghost scope `class-tile-record-ordered-ops`: per-function inventory
   for the record writer (store/replace/clear) and the `encoded`
   record-first reader; rule: record store/clear Release sequenced before
   pending publish; initialise-before-publish extended to the record array;
   single-≥ 1 KiB-start-per-tile uniqueness (stride ≥ 64 granules).
2. New discriminating fixtures: (a) stale/foreign record — issue ≥ 1 KiB at
   a non-tile-base start (e.g. a 1200 B class block at offset 1200), free,
   re-issue < 1 KiB at the same granule, cut must resolve via leaf (a stale
   record is a violation); (b) mid-tile record hit — the recorded local
   granule (e.g. 75 granule offset = 1200 B) must resolve by record, not
   fallback; (c) two < 1 KiB starts sharing a tile with a ≥ 1 KiB record —
   all must resolve by leaf.
3. Mutants: record store Relaxed (must fail); **re-issue the same granule
   as < 1 KiB without clearing the matching stale tile record** (must fail —
   note the record is cleared/replaced only at owner re-`issue`, never at
   free); record-first read without Acquire (must fail), local-granule
   check dropped (must fail — wrong class for coexisting < 1 KiB start).
4. `p8` no-dense and uses-class-leaves rules unchanged; `promote` inventory
   retained for the < 1 KiB path.
5. **Route-coverage fixture (revision 6; revision 8 sharpening):** a single
   test that drives all three issue routes — (i) scalar `SmallSidecar::
   issue` (small_sidecar.rs:363-366), (ii) batch grouped
   1 KiB ≤ class < 4 KiB (`select_leaf` + `issue_leaf_group` /
   `issue_local`, alloc_core_small_impl.rs:966-970, route_slots.rs:
   381-449), and (iii) batch ≥ 4 KiB (`issue_per_block` → `commit` /
   `issue_in`, alloc_core_small_impl.rs:956-961,
   issue_transaction.rs:311-336, route_slots.rs:464-485) — then, for every
   issued block start, reads back the exact class through the unified
   `encoded(witness_granule)` and the tile record, and **fails if any route
   leaves the start absent** (neither tile record naming the local granule
   nor leaf byte == class+1). Route (iii) must specifically exercise
   `issue_in`, route (ii) `issue_local`; a class ≥ 1 KiB reaching either
   must resolve via record, a < 1 KiB control class via leaf.
   Revision 11 sharpening: every tile-vs-leaf assertion in the fixture (and
   the debug witness it drives) is keyed on
   `SizeClasses::block_size(self.class) >= 1024` for the tile branch and
   `SizeClasses::block_size(self.class) < 1024` for the leaf branch — never
   on the raw class index; the scalar route (i) is asserted at the same
   `SizeClasses::block_size(class) >= 1024` threshold; the fixture includes
   a small-class (< 1 KiB) leaf control on the SCALAR and GROUPED routes
   only, asserting the leaf-byte path is unchanged. **Revision 16
   correction — the per-block route gets NO < 1 KiB control:** the
   `IssueRun::prepare_range` per-block writer runs only when the class
   block size is ≥ 4 KiB (alloc_core_small_impl.rs:919-929), so a < 1 KiB
   control class never reaches that branch (and under A's tile selection a
   ≥ 4 KiB class is always a tile class — no ≥ 4 KiB leaf case exists).
   Route (iii) therefore uses a ≥ 4 KiB TILE class and asserts its tile
   record; to probe the per-block size range, optionally issue additional
   alternate tile classes of 4 KiB or larger (e.g. 8 KiB) through route
   (iii), each asserted via its tile record — never describe a separate
   < 1 KiB control for route (iii): a below-1 KiB class cannot reach the
   production per-block branch, since `try_carve_batch` sets
   `per_block = granule_stride >= 256` granules (block size ≥ 4096 B,
   alloc_core_small_impl.rs:919-929). Route (ii) keeps
   its grouped 1 KiB–< 4 KiB tile class and route (i) its scalar < 1 KiB
   leaf control.
   Revision 8 additions: (a) the fixture must cover **both tile-class
   writer shapes** — a grouped tile class strictly between 1 KiB and 4 KiB
   (so it exercises the grouped local writer and the
   `RoutedIssueRun::prepare_range` preflight branch) AND a tile class
   ≥ 4 KiB (so it exercises the per-block writer and the
   `IssueRun::prepare_range` `prepare_for` preflight loop,
   issue_transaction.rs:224-234) — because the two preflight branches and
   the two writers are different code paths; (b) for each batch route,
   assert the preflight left no partial mutation on a forced plan failure
   (inject failure, then assert bump/live/output unchanged and no record
   written). No tests are run in this session; this specifies the required
   fixture only.
6. **Retained-reset invalidation test (NEW, revision 7 — CI test
   recommendation; must FAIL against A without §4.7):** allocate small
   blocks that populate `ClassLeaves` (promoted leaves, nonzero class
   bytes), free/drain everything so `live_count == 0` while the route stays
   registered, force the retained decommit reset via the only retained-leg
   exerciser, `dbg_force_decommit_retain_for` (decommit.rs:111-131), so the
   bump rewinds (decommit.rs:226-227) but the sidecar is untouched.
   **Revision 16 fixture sharpening:** before the drain, the fixture also
   seeds an OLD tile record — issue and free a ≥ 1 KiB block at an old
   start (block-start offset ≥ 1 KiB into the segment, so it writes a tile
   record, not just leaf bytes) plus a matching old promoted leaf slot — so
   the sidecar carries the stale record/byte into the reset. Immediately
   AFTER the reset and BEFORE any reissue, assert the seeded old tile
   record is 0 (the tile slot for the old ≥ 1 KiB start is cleared) and the
   old leaf slot is cleared. Only then allocate a ≥ 1 KiB block whose
   extent covers at least one stale old
   small start granule g; remotely publish **only the exact large start**;
   assert `encoded(g) == 0` (interior/covered granule has no encoding) and
   that an interior publication naming g is rejected (`shadow_reject`,
   sidecar_bitmap.rs:118-129), and that a later cut of the large start
   resolves the **large** class via its tile record (bitmap_cut.rs:27-34).
   Without §4.7 the stale leaf byte at g makes `encoded(g)` return the old
   class and the test fails. Also assert the bump-rewind/reset basics
   (bump == payload_start after reset, BinTable heads NULL, state-byte
   interval zero — decommit.rs:227, :232-236, :253-273) — high-value
   because that leg is otherwise untested in CI. NOT RUN in this session.
7. **Same-tile different-pending-record test (NEW, revision 7 — loom
   schedule required; do not promise a deterministic non-loom
   interleaving).** Admissibility analysis against source: one pending word
   maps exactly one 1 KiB tile (segment_layout.rs:268-269;
   sidecar_bitmap.rs:26), so two starts g1 ≠ g2 in one tile share a word,
   and a scan cut consumes the **whole word atomically** via
   `pending.swap(0, AcqRel)` (bitmap_scan.rs:94, :99, :118; per-word
   iteration :81-85). Therefore g1's bit cannot remain pending in that word
   *after* a swap that consumed g2's bit within the same scan. The valid
   permitted interleaving is the **post-cut publisher** case: (a) issue
   small at g2, handoff, foreign free → pending; (b) owner scan cuts the
   word, `pop` reads `encoded(g2)` (old leaf byte, small class), reclaim;
   (c) owner issues ≥ 1 KiB at g1 — tile record written at issue, handoff
   carries the Release class store to the producer; (d) producer publishes
   g1 **after** the (b) swap — the SeqCst `fetch_or` sets g1's bit into the
   now-zeroed word, where it stays pending until a later scan (later scans
   re-read from the payload-start word, scan.rs:154, sidecar_drain.rs:435,
   :527; the SC-6 arm/drain handshake, ingress.rs:8-9, :69-72, guarantees
   the late bit is caught); no SeqCst total-order between the SeqCst
   publish and the AcqRel swap is claimed (§4.2.3). **Can a pending g1 and
   a concurrent owner re-issue of g2 coexist? YES — this is the exact
   admissible point of the test.** `drain_sidecar_ingress_bounded` and the
   maintenance steps run under the owner's exclusive `&mut` AllocCore, but
   owner issue/pop_free uses the same exclusive owner and MAY interleave
   between maintenance calls: nothing in the issue precondition
   (sidecar_bitmap.rs:81-84) concerns a *different* start's pending bit,
   only the reissued start's own prior incarnation. The ingress/publish
   protocol tolerates this: the producer's SeqCst `fetch_or` (:129) is the
   publication point and the drain fence + full-pending-drain
   (ingress.rs:8-9, :69-72) guarantees a pending bit set at any time is
   either included in a later full scan or triggers notification — a bit
   pending while the owner issues elsewhere in the tile is discovered at
   the next scan, not lost. Continuing the sequence: (e) owner reissues
   small at g2 — its prior incarnation bit was cut (b) and reclaimed, so
   the issue precondition (sidecar_bitmap.rs:81-84) holds; the existing
   tile record names g1 (`local != g2`), so the reissue writes **only the
   leaf byte at g2 and must NOT touch the tile record naming g1** (the
   reissue clears/replaces a tile record only when the stored local
   granule equals the reissued start — record g1's incarnation is
   live-and-pending, §4.2.3 exclusion); the small g2 issue requires a live
   `ClassLeaves` leaf for that tile: the leaf's present bit must already
   be set and its slot for g2 zero/cleared (it is, from the (b) lifecycle
   or reset §4.7) before the leaf-byte store. **Assertion point — after
   the small g2 issue and BEFORE any foreign publication of g2**:
   `encoded(g1) == large+1` (record hit) and `encoded(g2) == small+1`
   (leaf hit), and no g2 bit is pending in the word (only g1's bit is
   set). (f) then the foreign producer frees and publishes g2 (pending
   bit set; a NEW g2 incarnation with new ownership transfer), and (g)
   the next scan cuts the word with BOTH bits set: `pop` must read
   `encoded(g1) == large+1` via the record and `encoded(g2) == small+1`
   via the leaf, returning both classes correctly. This exercises the
   required **different-local-start rule**: one record per tile across
   lifetimes means a smaller reissue at g2 clears/writes **no** record —
   never clear the whole tile on any smaller issue. The owner
   writes/clears only the record whose stored local granule matches the
   reissued start; record g1 is kept. Assert `encoded(g1) == large+1` and
   `encoded(g2) == small+1` throughout and correct `pop` classes after the
   final cut. The state of the tile entry naming g1 does not preclude the
   reissue of g2 after g2's own incarnation is reclaimed. If the exact
   (d)-after-(b) publication ordering proves unreachable under loom's
   actual schedule and the owner locks/drains, the scenario must be
   re-derived from the actual source (`drain_sidecar_ingress_bounded`,
   `SidecarBitmap::publish` :118-129, `issue` :81-97) and loom may reject
   the sequence — in that case report the rejection rather than leaving a
   weaker, unproven fallback standing. No weaker fallback is specified.
   NOT RUN.
8. **Lifetime test (NEW, revision 7):** under loom/miri, hold a producer
   `RoutePin` mid-`publish_small_borrowed` while the owner runs its
   registration-backed `RouteScan` with consume cuts, and vice versa; assert
   the sidecar backing stays alive under BOTH roles for the whole overlap —
   the producer pin spans its terminal RMW and `after_publish`
   (pin.rs:102-111) while the owner `RouteScan` borrow is created by the
   owner registration (`RouteSlots::scan_small_from`, route_slots.rs:
   253-284) and lives through `consume_small_cuts`' `next_cut`/`pop`/
   reclaim (sidecar_drain.rs:338-399) — and that no producer pin grants
   owner mutation (pin.rs:4-5 doc) nor vice versa.
   Miri: no use-after-free of the sidecar backing while either handle
   lives. NOT RUN.

Required changes **if C2 were ever pursued** (HYPOTHESIS; listed so the
scope is reviewable, not because C2 is recommended):
5. New loom scenario: producer payload-byte write sequenced before the
   SeqCst pending RMW; owner cut (AcqRel swap) then payload-byte read, then
   `Node::write_next` reclaim overwrite; interleaved with a
   reissue-and-publish competitor. The invariant: the byte read observes the
   producer's class write, never a post-reclaim link word.
6. Miri with genuine provenance (not `without_provenance_mut`) covering the
   foreign producer's dereference of the original pointer after ownership
   transfer — this is the exact open soundness gate of §3.4-C2.
7. Ghost: P7/P8 retained; a new payload-class publication rule + fixture
   (producer store-before-RMW / owner read-after-cut) alongside the existing
   P7 ordering fixtures (`p7_publish_acqrel`, `p7_cut_acqrel`,
   `p7_publish_requires_issue`, §6 list above). The existing fixture IDs are
   exactly those enumerated above; no rename or removal is proposed.
   Behavior note: C2 does not preserve today's partial double-free misuse
   detection byte-for-byte; any fixture claiming otherwise would be false.

## 6a. Per-site map: site → scope/rule → fixture → Invariant-Check trailer (NEW, revision 10, finding-4 pass)

Every row: catalog line refs are **PROVIDED** (read from
`docs/verification/ghost-rules.json` in the owner session); no check was
run in this session. The trailer rule itself is CLAUDE.md:1147-1150: any
commit touching a protected site carries `Invariant-Check:` with `Change`,
`Why` (in the rule's invariant terms), and `Covered-by` (test + ghost id +
fixture), enforced by `scripts/verify-invariant-trailers.mjs`; CI jobs
`ghost_inventory.mjs --check` (CLAUDE.md:1136), `ghost-guard` (:1135),
`ghost-zero-cost` (:1152).

**P8 — `ClassLeaves` ordered-op inventories (R2, rules `class-leaves/*`):**

Evidence verified this session (OBSERVED): `docs/verification/ghost-rules.json`
rule ids, fixture pointers and test lists read directly; each named fixture
directory exists with a `rule.json` under `tests/ghost_lint_fixtures/`.

| Site | Rule id (ghost-rules.json line) | Test (.rs) evidence | Fixture (`tests/ghost_lint_fixtures/<f>/rule.json`) | Trailer `Covered-by` |
|---|---|---|---|---|
| `ClassLeaves::prepared` | `class-leaves/prepared-inventory` (:4214) | `tests/class_leaves_publication_miri.rs` (leaf-only, NOT tile map), `tests/loom_sidecar_bitmap_actual.rs` | `tests/ghost_lint_fixtures/p8_prepared_inventory/rule.json` | `Invariant-Check: Change=ClassLeaves::prepared inventory span touched; Why=prepared probe must stay an ordered read over the promoted inventory; Covered-by=tests/class_leaves_publication_miri.rs, class-leaves/prepared-inventory, tests/ghost_lint_fixtures/p8_prepared_inventory/rule.json` |
| `ClassLeaves::prepare` | `class-leaves/prepare-inventory` (:4241) | `tests/class_leaves_publication_miri.rs`, `tests/loom_sidecar_bitmap_actual.rs` | `tests/ghost_lint_fixtures/p8_prepare_inventory/rule.json` | `Invariant-Check: Change=prepare span touched; Why=prepare must record the leaf inventory before any later ordered op consumes it; Covered-by=tests/class_leaves_publication_miri.rs, class-leaves/prepare-inventory, tests/ghost_lint_fixtures/p8_prepare_inventory/rule.json` |
| `ClassLeaves::promote` | `class-leaves/promote-inventory` (:4261) | `tests/class_leaves_publication_miri.rs`, `tests/loom_sidecar_bitmap_actual.rs` | `tests/ghost_lint_fixtures/p8_promote_inventory/rule.json` | `Invariant-Check: Change=promote span touched; Why=promote zero-fill must complete under the inventory before publish/presence; Covered-by=tests/class_leaves_publication_miri.rs, class-leaves/promote-inventory, tests/ghost_lint_fixtures/p8_promote_inventory/rule.json` |
| `ClassLeaves::issue` | `class-leaves/issue-inventory` (:4318) | `tests/class_leaves_publication_miri.rs`, `tests/loom_sidecar_bitmap_actual.rs`, `tests/r11_ph3a_issue_transaction_batch.rs` (existing 16/32 B only), `tests/b4_r3_batch_issue_leaf_boundary.rs` (16 B only) | `tests/ghost_lint_fixtures/p8_issue_inventory/rule.json` | `Invariant-Check: Change=issue span touched; Why=issue writes must stay inventory-ordered against concurrent encoded reads; Covered-by=tests/class_leaves_publication_miri.rs, class-leaves/issue-inventory, tests/ghost_lint_fixtures/p8_issue_inventory/rule.json` |
| `ClassLeaves::issue` local-release leg | `class-leaves/issue-local-release` (:4351) | `tests/r11_ph3a_issue_transaction_batch.rs` (16/32 B only) | `tests/ghost_lint_fixtures/p8_issue_local_release/rule.json` | `Invariant-Check: Change=local-release leg touched; Why=local release must keep the issue-local Release ordering toward later observers; Covered-by=tests/r11_ph3a_issue_transaction_batch.rs, class-leaves/issue-local-release, tests/ghost_lint_fixtures/p8_issue_local_release/rule.json` |
| `ClassLeaves::encoded` | `class-leaves/encoded-inventory` (:4377) | `tests/class_leaves_publication_miri.rs`, `tests/loom_sidecar_bitmap_actual.rs` | `tests/ghost_lint_fixtures/p8_encoded_inventory/rule.json` | `Invariant-Check: Change=encoded span touched; Why=encoded reads must observe only inventory-published class bytes; Covered-by=tests/class_leaves_publication_miri.rs, class-leaves/encoded-inventory, tests/ghost_lint_fixtures/p8_encoded_inventory/rule.json` |
| `ClassLeaves::drop` | `class-leaves/drop-inventory` (:4410) | `tests/class_leaves_publication_miri.rs`, `tests/loom_sidecar_bitmap_actual.rs` | `tests/ghost_lint_fixtures/p8_drop_inventory/rule.json` | `Invariant-Check: Change=drop span touched; Why=drop must retire the inventory without exposing unpromoted state; Covered-by=tests/class_leaves_publication_miri.rs, class-leaves/drop-inventory, tests/ghost_lint_fixtures/p8_drop_inventory/rule.json` |

**P8/R3 — promotion & presence ordering (rules `class-leaves/*`):**

| Site | Rule id (line) | Test evidence | Fixture | Trailer `Covered-by` |
|---|---|---|---|---|
| promote init before publish | `class-leaves/init-before-publish` (:4455) | `tests/class_leaves_publication_miri.rs` | `tests/ghost_lint_fixtures/p8_init_before_publish/rule.json` | `Invariant-Check: Change=promote init/publish span touched; Why=leaf slots must be initialized before the publish store that exposes them; Covered-by=tests/class_leaves_publication_miri.rs, class-leaves/init-before-publish, tests/ghost_lint_fixtures/p8_init_before_publish/rule.json` |
| publish before presence | `class-leaves/publish-before-presence` (:4482) | `tests/class_leaves_publication_miri.rs` | `tests/ghost_lint_fixtures/p8_publish_before_presence/rule.json` | `Invariant-Check: Change=publish/presence span touched; Why=publish must precede the presence mark so no reader sees presence without published bytes; Covered-by=tests/class_leaves_publication_miri.rs, class-leaves/publish-before-presence, tests/ghost_lint_fixtures/p8_publish_before_presence/rule.json` |
| Drop walks presence | `class-leaves/drop-walks-presence` (:4509) | `tests/class_leaves_publication_miri.rs` | `tests/ghost_lint_fixtures/p8_drop_walks_presence/rule.json` | `Invariant-Check: Change=drop walk span touched; Why=drop must walk exactly the presence-marked leaves; Covered-by=tests/class_leaves_publication_miri.rs, class-leaves/drop-walks-presence, tests/ghost_lint_fixtures/p8_drop_walks_presence/rule.json` |

**P8/R5 misc (rule ids verified in `docs/verification/ghost-rules.json`):
** `small-sidecar/no-dense-in-prod` → fixture
`tests/ghost_lint_fixtures/p8_no_dense_in_prod/rule.json`;
`small-sidecar/uses-class-leaves` → fixture
`tests/ghost_lint_fixtures/p8_uses_class_leaves/rule.json`. The catalog
lists no dedicated loom/miri test for these two R5 hygiene rules; their
coverage is the fixture mutants themselves plus CI `ghost_inventory.mjs
--check`; if a commit needs test-backed coverage for them, that test is
**NEW** (none exists today) — do not cite an existing test for them.
Each commit touching those sites repeats the existing ids in its trailer
(`Covered-by=<touched test>, small-sidecar/no-dense-in-prod,
tests/ghost_lint_fixtures/p8_no_dense_in_prod/rule.json` and likewise for
`uses-class-leaves`).

**P7 — sidecar ordered ops (rules `sidecar/*`, :4073-:4211; evidence
verified in `docs/verification/ghost-rules.json`):**
`sidecar/publish-acqrel` (:4073) → fixture
`tests/ghost_lint_fixtures/p7_publish_acqrel/rule.json`, tests
`tests/loom_sidecar_bitmap_actual.rs` + `tests/loom_b4_scan_skip_empty_publish.rs`;
`sidecar/issue-release` (:4100) → `tests/ghost_lint_fixtures/p7_issue_release/rule.json`,
test `tests/loom_sidecar_bitmap_actual.rs`;
`sidecar/cut-acqrel` (:4125) → `tests/ghost_lint_fixtures/p7_cut_acqrel/rule.json`,
tests `tests/loom_sidecar_bitmap_actual.rs` + `tests/loom_b4_scan_skip_empty_publish.rs`;
`sidecar/ghost-published` (:4152) → `tests/ghost_lint_fixtures/p7_ghost_published/rule.json`,
test `tests/loom_sidecar_bitmap_actual.rs`;
`sidecar/ghost-cut` (:4195) → `tests/ghost_lint_fixtures/p7_ghost_cut/rule.json`,
test `tests/loom_sidecar_bitmap_actual.rs`;
`sidecar/publish-requires-issue` (:5606 fixture pointer) →
`tests/ghost_lint_fixtures/p7_publish_requires_issue/rule.json`, test
`tests/loom_sidecar_bitmap_actual.rs`. A does not rework P7 sites; any commit
that does must trailer, e.g. for the publish site:
`Invariant-Check: Change=SidecarBitmap::publish AcqRel ordering touched; Why=the publish store must stay Release/Acquire-paired with the owner cut so no remote reader observes a published bit without its sidecar state; Covered-by=tests/loom_sidecar_bitmap_actual.rs, sidecar/publish-acqrel, tests/ghost_lint_fixtures/p7_publish_acqrel/rule.json`;
for a cut-site commit substitute `sidecar/cut-acqrel` with fixture
`tests/ghost_lint_fixtures/p7_cut_acqrel/rule.json` and add test
`tests/loom_b4_scan_skip_empty_publish.rs`; no generic placeholder
trailer is used.

**New sites A introduces (INFERENCE from catalog structure; scope ids to be
added when the code lands):**
1. **Tile AtomicU16 record store/replace/clear + record-first `encoded`
   read** — P8 does NOT cover these today; a **new P8-family scope**
   (`class-tile-record-ordered-ops`, §6 items 1-4) with per-function
   ordered-op rules mirroring the `class-leaves/*` inventory shape, plus
   one new discriminating fixture per rule (fixtures (a)-(c) of §6 item 2
   and the mutants of §6 item 3). Every commit touching the record store
   or the record-first read carries a trailer of the exact form:
   `Invariant-Check: Change=<touched record store/replace/clear or
   record-first encoded read site>; Why=record writes must be ordered
   Release stores and the encoded read must Acquire-load the record before
   any leaf fallback, so no reader observes an unwritten or torn record
   (zeroed intermediates tolerated as defined "no encoding" states);
   Covered-by=tests/loom_class_tile_issue_actual.rs, class-tile-record-
   ordered-ops, tests/ghost_lint_fixtures/class_tile_record_ordered_ops/rule.json`.
   **NEW rule: `class-tile-record-ordered-ops`** and **NEW fixture
   required: `tests/ghost_lint_fixtures/class_tile_record_ordered_ops/rule.json`**
   — neither exists in `docs/verification/ghost-rules.json` today; both
   must be added when the code lands. Test evidence: the record store and
   the record-first read have NO existing loom/miri coverage —
   `tests/loom_class_tile_issue_actual.rs` (item 3 of §6b) and
   `tests/class_code_tile_map_publication_miri.rs` (item 3) are the
   **NEW** tests named for this rule; `tests/class_leaves_publication_miri.rs`
   is leaf-only and NOT evidence here.
2. **`decommit.rs` retained-reset clears (§4.7)** — the P8
   `class-leaves/*` scopes are enumerated over specific files and do NOT
   currently cover `decommit.rs`; if commit 0 adds leaf-slot and tile-
   record clears in `alloc_core_small_pool/decommit.rs` (or a new
   `alloc_core_small_pool/decomp_hooks.rs` leg), those sites **MUST get
   their own inventory scope + rule + fixture** (reset-clear ordering:
   `live_count == 0` excludes pending reclaim obligations/publication
   credits only — NOT counted RoutePins or owner registration-backed
   scan borrows — so the rule asserts per-slot Release clears tolerating
   zeroed intermediates, not owner exclusivity; pool/release legs
   byte-identical). Assuming the existing P8 scope extends automatically
   is forbidden — `ghost_inventory.mjs --check` will fail an unclaimed
   site, which is the intended tripwire. **NEW reset rule:
   `class-reset-clear-ordered-ops`** and **NEW fixture required:
   `tests/ghost_lint_fixtures/class_tile_reset_ordered_ops/rule.json`** —
   neither exists in the catalog; do not claim otherwise. Trailer text:
   `Invariant-Check: Change=retained-reset clear site(s) in
   alloc_core_small_pool/decommit.rs; Why=each leaf-slot and tile-record
   clear must be an explicit per-slot store(0, Release) (no plain/bulk
   memset; zeroed intermediates are defined states) and reset eligibility
   live_count == 0 excludes pending reclaim obligations/publication
   credits only, NOT counted RoutePins or owner registration-backed scan
   borrows; Covered-by=tests/loom_class_tile_issue_actual.rs (reset
   schedule) + the §6 item 6 retained-reset CI test (NEW),
   class-reset-clear-ordered-ops,
   tests/ghost_lint_fixtures/class_tile_reset_ordered_ops/rule.json`.
   The reset clears ARE explicit per-slot atomic `store(0, Release)`
   clears for each promoted leaf slot and each tile record (§4.7, §6b
   item 2) — mandatory, not conditional — and each clear site is
   inventoried under that scope.
3. Each commit in §7 carries the trailer contents already specified there;
   commit 1 references `class-tile-record-ordered-ops` + fixtures (a)-(c)
   + the P8 promote/encoded inventories; commit 0 references the new reset
   scope + the §6 item 6 fixture.

## 6b. Real-source Loom/Miri hybrid test plan (NEW, revision 10, finding-4 pass)

Existing harness inventory (OBSERVED file names in `tests/`; nothing run):
`loom_sidecar_bitmap_actual.rs`, `loom_b4_scan_skip_empty_publish.rs` (P7
sidecar loom), `loom_b4_r1_pin_cache.rs` (P8-adjacent actual-source loom),
`class_leaves_publication_miri.rs` (Miri of `ClassLeaves` direct
publication), `route_pin_last_ref_miri.rs` (RoutePin last-ref Miri),
`b4_r1_pin_cache_miri.rs`, `decommit_miri_cycle.rs`. **None of these
covers the proposed A hybrid as-is; `class_leaves_publication_miri.rs`
tests `ClassLeaves` directly and is NOT coverage of the tile-record
publication protocol.** Claiming the existing suite suffices would be
false.

Concrete plan (all NOT RUN; to be added in §7 commits 0-2).
**Revision 16 geometry note (OBSERVED):** the existing
`tests/loom_sidecar_bitmap_actual.rs` is a REDUCED 3 KiB-segment primitive
harness and does NOT include `SmallSidecar` or the routed issue paths
(harness source lines tests/loom_sidecar_bitmap_actual.rs:40-78;
`SmallSidecar` pins 4 MiB constants, small_sidecar.rs:80-89), so it is
only primitive P7 coverage, not coverage of A's actual geometry. The
existing batch extensions `tests/b4_r3_batch_issue_leaf_boundary.rs` and
`tests/r11_ph3a_issue_transaction_batch.rs` exercise 16/32-byte classes
and do NOT themselves cover tile mode. **Plan selected (single, no
alternative): a NEW dedicated harness `tests/loom_class_tile_issue_actual.rs`
compiling the real 4 MiB `SmallSidecar` (small_sidecar.rs:80-89 constants)
plus the real route-slot/IssueRun paths under Loom.** The existing
`tests/loom_sidecar_bitmap_actual.rs` is NOT extended, reworked, or reused
for A coverage — it remains a P7 primitive model of the reduced 3 KiB
geometry only, P7 coverage as the catalog cites it. If the actual routing
chain proves impossible to compile under Loom, the fallback is NOT a
reduced harness: split into (i) the full-geometry source-including loom
harness `tests/loom_class_tile_issue_actual.rs` and (ii) real CI
integration tests driving the same production routes; no third option is
considered. It covers the scalar, grouped-batch 1-4 KiB and
≥ 4 KiB per-block paths, reset, and same-tile post-cut interleaving:
1. **`tests/loom_class_tile_issue_actual.rs` (NEW)** (real
   4 MiB `SmallSidecar` + loom-scheduled atomics) with: the actual unified
   record array + loom `AtomicU16`; all three issue routes — scalar
   (`SmallSidecar::issue`, small_sidecar.rs:363-366), grouped
   1 KiB-4 KiB (`issue_leaf_group`/`issue_local`,
   route_slots.rs:381-449, leaf_classes.rs:361-372), ≥ 4 KiB
   (`issue_per_block` → `commit`/`issue_in`, route_slots.rs:464-485,
   leaf_classes.rs:377-387); exact `encoded` readback for a 1200 B
   mid-tile start and for a ≥ 4 KiB start; interior-start rejection
   (§6 item 5 fixtures (a)-(c)); same-tile interleaving of §6 item 7
   (post-cut publisher form, exact schedule only — the weaker admissible
   fall-back wording is withdrawn (revision 16): no fallback is specified,
   if loom rejects the sequence the rejection is reported); forced prepare-failure → no record
   written, no payload/live/bump mutation (§6 item 5 rev-8 addition).
2. **New reset test** (commit 0; REQUIRED, no optional phrasing):
   internals test under the CI
   `alloc-decommit`/`bench-internals` feature set using the retained-leg
   hook `dbg_force_decommit_retain_for` (decommit.rs:111-131). The fixture
   MUST (a) seed a NONZERO old tile record by issuing and freeing a ≥ 1 KiB
   block at a start offset ≥ 1 KiB into the segment, plus a matching old
   promoted leaf slot, before the drain; and (b) immediately AFTER the
   reset and BEFORE any reissue assert the seeded tile record is 0 and the
   old leaf code is 0. Then allocate a large covering
   start, assert `encoded(interior) == 0`, interior publication rejected
   (`shadow_reject`, sidecar_bitmap.rs:118-129), cut resolves the large
   class; plus bump/BinTable/state-byte reset basics (decommit.rs:
   226-273). The reset clears records/leaf slots via explicit per-slot
   atomic `store(0, Release)` clears, so the new §6a reset scope MUST
   inventory each clear site, and the loom
   harness gains a reset-vs-cut schedule.
3. **New Miri `tests/class_code_tile_map_publication_miri.rs`**
   (source-including hybrid; Miri coverage is EXPLICITLY LIMITED, no
   "every backing mode" claim): Miri covers the source-included hybrid
   sidecar backed via the System/atomic constructors (OS-zeroed VM span /
   System fallback path, §4.1) and pointer provenance through the real
   `publish_small_borrowed` path (genuine provenance, no
   `without_provenance_mut`); owner-cut/reclaim lifecycle against live
   records; real owner `RouteScan` vs real producer `RoutePin` overlap
   (§6 item 8, §11 lifetimes). **Miri cannot exercise the native slab
   path**: `advise_huge_pages()` is cfg-excluded under Miri and returns
   `false` there (crates/platform/aligned-vmem/src/api/reserve.rs:105-124),
   and `take_slab_span` declines the slab path when that advice returns
   `false`, permanently refusing the pool for the process
   (small_sidecar_backing.rs:176-186). Native Linux slab recycling is
   covered instead by extending the existing native CI test
   `tests/p223_small_sidecar_zero_free_backing.rs:387-452` (its actual
   existing test is named
   `dense_heap_sidecars_come_from_the_slab_and_recycle_zeroed`) — that is
   a NATIVE CI test, explicitly NOT Miri.
   `class_leaves_publication_miri.rs` alone
   is insufficient for this; `route_pin_last_ref_miri.rs` covers the pin
   lifetime baseline and is retained as-is.

## 7. Commit sequence with Invariant-Check trailers (contents specified; no commits performed)

0. **feat(segment): retained-decommit reset invalidation of sidecar class state (§4.7, lands FIRST — A is conditional on it)**
   — zero all already-promoted leaf slots + full tile record array in the
   retained leg of `decommit_empty_segment_impl` (decommit.rs:149-296,
   after the state-byte clear, before `set_decommitted(true)`/reuse),
   gated by the §4.7 step-1 exclusion argument (live_count == 0 excludes
   pending reclaim obligations/credits, not counted pins/scans; Release
   clears);
   pool/release legs untouched. Tests: §6 item 6 (reset invalidation) and
   item 8 (lifetimes). Invariant-Check trailer: owner-only bulk clear at
   reset, no pending/live credit possible at reset
   (alloc_core_small_pool_impl.rs:46-47, :62-67), Release/Acquire-only
   ordering claim, pool-retention and release-leg behavior byte-identical.
1. **feat(segment): 1 KiB tile class records in small sidecar**
   — `AtomicU16[SEGMENT/1024]` record array, record store/replace/clear,
   `encoded` record-first read with local-granule check, feature-set class-
   code bound assert (SMALL_CLASS_COUNT ≤ 63), geometry guards.
   Invariant-Check trailer: lists initialise-before-publish (records, System
   path), owner-only record writes, Release-before-publish sequencing,
   ≤ 1 ≥ 1 KiB start per tile (stride ≥ 64), interior-slots-stay-zero
   (unchanged leaf rule), the owner registration-backed scan/cut borrow covers
the record read (§11, not the producer RoutePin); references ghost
   scope `class-tile-record-ordered-ops` + discriminating fixtures (a)-(c),
   P8 promote/encoded inventories, loom
   `loom_class_tile_issue_actual.rs` (proposed actual-geometry harness,
   §6b), miri `class_code_tile_map_publication_miri.rs` (proposed,
   System/atomic path only — §6b item 3; the existing
   `class_leaves_publication_miri.rs` does NOT cover the tile map).
2. **feat(segment): record-scoped promote bypass for ≥ 1 KiB classes**
   — issue path skips resolve/promote for record-resolved starts; commit
   guard abort rule for never-prepared leaves narrowed accordingly (commit
   never blindly stores, leaf_classes.rs:301-309 comment rule preserved).
   BOTH batch preflight branches gain tile-plan validation (revision 8;
   revision 11: **instead of** leaf preparation, dispatched by
   `SizeClasses::block_size`): the grouped branch (`RoutedIssueRun::
   prepare_range`) validates the tile plan for tile classes
   (`SizeClasses::block_size(class) >= 1024`) with no `ClassLeaves::
   prepare_range` call, and keeps the existing `ClassLeaves::prepare_range`
   for leaf classes; the ≥ 4 KiB branch (`IssueRun::prepare_range`'s
   `prepare_for(off)` loop, issue_transaction.rs:224-234, currently routed
   to `ClassLeaves::prepare_leaf`) performs tile-plan validation for tile
   classes and the existing leaf preparation for retained leaf classes;
   the scalar `SmallSidecar::prepare` /
   `prepared` guards (small_sidecar.rs:351-373) become class-dispatched on
   `SizeClasses::block_size(class) >= 1024`
   (unified `ClassStore::prepare`/`prepared` or tile transaction-token
   `prepared` — §3.4 states the requirement, not the choice).
   Invariant-Check trailer: commit still requires every issued start to be
   encoded (cut fatal-on-zero unchanged); bypass proof gate (§4.6) stated:
   class ≥ 1 KiB, code fits 6 bits, record Release precedes publish;
   both preflight branches validate before mutation; no-dense rule intact;
   `from_leaves` seam unchanged.
3. **perf(segment)/bench: grow-scenario paired rotation for tile layout**
   — measurement report + artifact files (naming per §8).
   Invariant-Check trailer: counters-based acceptance table, paired CI
   windows, no prediction-only claims; attribution-vs-prediction statement.

## 8. CI acceptance / rejection numbers and paired rotation

**Proposed thresholds — a plan, not observed facts.**

- Tool: **deterministic Callgrind with cache simulator** (no wall-clock
  noise in the counters), for grow1k/growmix/regrow. Same workload
  definition, feature set, scale, operation count and workload checksum
  matched across arms; the exact SHA-256 is recorded per distinct binary
  (base, candidate, control) and every run's binary hash must match its
  assigned arm. Base and candidate necessarily differ (they are the two
  alternatives under comparison); only a control that is byte-identical to
  the base build is expected to share the base hash.
- Metrics reported: **D1 and LL misses/op**, `ClassLeaves::promote`
  line/function events, and issue/encoded tile-record events.
- Raw user-supplied baselines (per op, attribution only, NOT prediction —
  decimal arithmetic): grow1k promote LL excess share = 0.50 / (1.630 −
  1.103 = 0.527) = **94.9%**; growmix = 0.402 / (1.468 − 0.971 = 0.497) =
  **80.9%**; regrow = 0.269 / (1.136 − 0.823 = 0.313) = **85.9%**. These
  attribute the observed LL excess to promote; they do not predict savings.
- Acceptance (grow1k): conditional supplied-model estimate 0.4841 D1 /
  0.4840 LL misses/op improvement (exact model values 0.48410797 D1 /
  0.48396301 LL), conditional on the derivable 2,048
  replacement-record-line count — (131,072/2 allocations)/32 = 2,048 (§3.1 —
  still conditional: the 2,048 cold line misses and locality assumptions are
  not measured — revision 15: this model value is a **conditional first-order
  model, not a measured saving or bound**; it does not claim all
  zero-fill-attributed D1mw/DLmw events disappear, and the measured
  replacement-record miss count may differ from 2,048), but the **floor** for
  acceptance is ≥ 0.30 D1 and
  ≥ 0.30 LL misses/op improvement, each with a paired CI excluding 0.
  The reviewer floor of 0.30 is a **predeclared point/CI threshold**: a
  paired CI excluding 0 is necessary but NOT sufficient — it is the
  floor value, not the CI's exclusion of zero alone, that decides.
- **Below-floor disposition (revision 10 finding-4 pass):** if the
  measured improvement is positive with a paired CI excluding zero but
  the point estimate or CI remains **below 0.30** D1 or LL misses/op,
  that is an explicit **NO-GO for the task's performance promotion /
  savings claim**: Candidate A is then preserved **as a correctness/
  design change only** (stale-entry and reset-invalidation soundness),
  is **not recommended as a performance win**, and no savings figure may
  be cited. If the CI **crosses 0** on the improvement side, the result
  is **inconclusive → NO-GO** for any perf claim. If D1 or LL worsens
  (CI excludes 0 on the degradation side), **reject** outright.
- growmix/regrow: **no D1/LL regression outside CI** required; no
  mixed-run benefit asserted (§3.1 explicitly does not extend the model to
  mixed runs).
- Perf-gate rows: growth16_n, growth16_2n, growth16_4n, and the grow
  scenario perf rows if available, **retained only as small-class
  regression/control rows — NOT as performance-proof gates for this
  change**: growth16 drives 16-byte blocks (bench
  `growth16` in `benches/support/r19_prf01.rs:24`, rows
  `growth16_n/2n/4n`, perf_gate_iai.rs:3662-3675) and a 16-byte class
  never reaches the ≥ 1 KiB tile path, so it cannot prove activation or
  saving.
- **Ir gate (retargeted, revision 10 finding-4 pass — PROPOSED, no run):
  add a targeted ≥ 1 KiB Callgrind/iai/perfgate row — `growth1k_n` or
  `carve_batch_1k_n` — plus a `growth4k_n` row, each driving the actual
  `HeapCore`/`AllocCore` carve path with explicit path-activation counters** (analogous to the existing
  `carve_batch_only_16b` rows, perf_gate_iai.rs:1831-1856, but with a
  ≥ 1 KiB class so the tile record/issue/encoded code executes). Paired
  acceptance for Ir: the targeted ≥ 1 KiB rows must **not regress Ir/op**
  outside the run's noise band (a strict Ir reduction is sought and
  reported, not required — the primary accepted benefit is miss savings,
  §8 acceptance model). If the targeted Ir data is unavailable, the Ir
  verdict is **NULL** and **no Ir-based promotion claim may be made**.
  **No net Ir delta is predicted now** (§3.2: 7.6 Ir/op is attributed
  calls, not a codegen-model saving); growth16 rows stay as controls to
  confirm the 16-byte path is machine-identical (ghost-zero-cost
  discipline), not as proof of the ≥ 1 KiB change. No unapproved run.
- Rotation: paired, 12 reps base/candidate/control; assert control/base
  within noise. Binary identity: the SHA-256 of each distinct binary is
  recorded once per arm (base, candidate, control) and each run's hash must
  equal its arm's recorded hash; base and candidate hashes necessarily
  differ, so a single shared hash across all legs is NOT asserted. Workload,
  feature set, scale, op count and checksum must still match across arms;
  where the control is a byte-identical rebuild of base, its hash is expected
  to equal the base hash (those two only).
- Mechanism activation checks: record count > 0, promotes reduced for
  ≥ 1 KiB classes, no fallback to the leaf path on record-resolved starts.
- Exposed counters: D1/LL, Ir, RSS (peak), page faults (fault telemetry).
- RSS gate: peak-RSS regression bounded at +2% maximum, judged with the
  fault telemetry (§4.5: backing ≠ resident; no exact RSS claim).
- Time CI: grow1k time CI excluding 1 is required **only if** native time is
  a release criterion for this change; native-time measurement is kept
  **separate** from the counter run.
- No claim that any test in this plan has been run.

## 9. Unresolved facts

1. ~~Sidecar struct placement~~ RESOLVED as fact (§1, §4.1): the sidecar
   backing is an OS-zeroed VM span, MADV_DONTNEED-re-zeroed Linux slab span,
   explicitly-zeroed System path under miri, or explicit-construction loom
   path (small_sidecar_backing.rs:1-70; small_sidecar.rs:64-66, :137-150,
   :233, :262-266). Remaining sub-gate: state byte-zero-as-`AtomicU16` in the
   Vmem/slab safety argument; extend `initialize_at` and the loom
   construction to the record array; confirm `AtomicU16` support on every
   target this ships for (open).
2. RESOLVED against the first draft: ≥ 1 KiB starts are **not** generally
   1 KiB-aligned — geometric classes round to 16 B and runs stride by block
   size (size_classes.rs:91-98, issue_transaction.rs:311-336), which is why
   the record encodes the start granule within the tile. Remaining sub-point:
   enumerate all ≥ 1 KiB classes per feature set and confirm each has
   stride ≥ 64 granules (direct from class size ≥ 1,024 B; a const check is
   cheap and recommended in commit 1).
3. Whether D1mw/DLmw double-count the same zero-fill stores (affects whether
   the ~1.0 events/op attribution collapses to ~0.5).
4. Exact per-op split of the 7.6 Ir/op promote attribution (P254 gives totals,
   not per-op composition).
5. p375 artifacts were not located in this session; only
   `p327/g1-callgrind-46598078235` rows are incorporated (PROVIDED).
6. ~~Exact ghost fixture ID list~~ RESOLVED (§6): the 17 fixture IDs are
   enumerated with their ghost-rules.json line references.
7. grow1k work-class composition (all work classes ≥ 1 KiB, contiguity of
   1 KiB allocations) is orchestrator-supplied and not re-verified here; the
   §3.1 model assumes it.
8. Whether D1mw/DLmw double-count the same stores is also the reason the
   §3.1 estimate does not claim LL and D1 are independent levels.
9. C2 soundness (rev 5, open): whether the plain payload-byte
   read/write pair is data-race-free under Rust allocation
   provenance/aliasing contracts given the producer's dereference of the
   original pointer after unique ownership transfer (§3.4-C2). No proof
   exists in this worktree; would require Miri with genuine provenance and
   a lifecycle argument. C2's cache/coherence effect is unmeasured.
10. (NEW, revision 7) §4.7 reset invalidation is a design plan only: not
    implemented, not compiled, not tested. Whether the loom schedule of
    §6 item 7 step (d) (post-cut publisher into the same word) is
    constructible under the real owner locks/drains must be verified when
    the test is written (revision 16: the weaker fall-back substitute
    wording is withdrawn — item 7 specifies the exact schedule only, and
    an unreachable schedule must be reported as a rejection, not
    replaced). The leaf-slot staleness itself is a
    pre-existing hazard (present without A); its blast radius in
    production is bounded today by the retained leg having zero
    production callers (decommit.rs:283-286).

## 11. Owner-vs-producer sidecar lifetimes (NEW, revision 7 — OBSERVED)

Two distinct handles/capabilities keep the sidecar backing alive, and they
must not be conflated:

- **Producer:** `RoutePin` is "counted descriptor and sidecar capability,
  not a reservation credit. No allocator-origin root is accessible through
  a producer pin" (pin.rs:4-8); it wraps an `EntryHandle` (pin.rs:6-8).
  `publish_small_borrowed` resolves the sidecar from the counted entry
  (`self.entry.small_sidecar()`, pin.rs:102-112), runs the terminal RMW
  `sidecar.publish(offset)`, then `entry.after_publish()` (SC-6, pin.rs:
  109-110) — the counted descriptor keeps the sidecar alive across the
  whole RMW and `after_publish`, and the borrowed form keeps the pin alive
  for the per-thread cache (pin.rs:89-100). The pin grants **no** owner
  access to tile records or leaf arrays.
- **Owner:** the owner scan is **registration-backed**: it goes through
  `RouteSlots::scan_small_from` (route_slots.rs:253-285), which resolves
  the route slot by segment index/root match, returns
  `Option<RouteScan<'_>>` borrowing the slots/table — the borrow lives
  through the consume cuts (`next_cut`/`BitmapCut::pop`), excluding sidecar
  release until the scan finishes. Owner issue analogously resolves the
  sidecar via `RouteSlots::prepare_small_issue_run` (route_slots.rs:
  231-251). Sidecar drop is owner-only via `EntryHandle::free_sidecar`
  (small_sidecar_backing.rs:26-43, §1).
- **Consequence:** the tile record array (and `ClassLeaves`) backing is
  held alive under BOTH roles for the duration of their respective
  operations; a reset, unregister, or re-registration cannot free it while
  a producer RMW or an owner scan is in flight. But the producer pin is
  **not** the owner's root access: only the registration-backed owner
  path may write records/leaves. §6 item 8 tests this overlap.

## 10. Change map / work scope (for independent review)

Revision 17 (this pass), all in this one file; **recommendation unchanged
(§0 stays Candidate A, CONDITIONAL per revision 7)**; final follow-up pass
(6 items). Report-only: no code, builds, tests, benches,
cargo, loom, miri, sanitizers or ghost scripts run; no tracked-file edits;
no git writes.
- Item 1 (reset wording): §3.4-A invalidation and §1 reset-bullet prose no
  longer claim `live_count == 0` proves owner exclusivity; the gate's scope
  stated explicitly (excludes pending reclaim obligations/publication
  credits only; not counted RoutePins or owner registration-backed scan
  borrows); per-slot atomic Release clears named instead of plain/bulk
  memset, zeroed intermediates defined; §6a reset-rule bullet and §6b item 2
  restated (MUST seed nonzero old tile record at a ≥ 1 KiB start plus old
  promoted leaf slot; MUST assert record == 0 and old leaf code == 0
  immediately after reset and before reissue; no optional phrasing).
  Historical revision-7/14 §10 entries below retain their original "owner-
  exclusive proof" wording as history — superseded by this item.
- Item 2 (verification map): §6a table rows now name exact test .rs paths,
  ghost rule ids and fixture paths read from `docs/verification/ghost-
  rules.json` (rule→fixture→tests mapping OBSERVED this session; fixture
  directories with `rule.json` confirmed present); every row carries a full
  `Invariant-Check: Change=...; Why=...; Covered-by=...` trailer;
  `small-sidecar/no-dense-in-prod` and `small-sidecar/uses-class-leaves`
  marked as having no loom/miri test in the catalog (any such test is NEW);
  new tile-record and reset-clear rules/fixtures named as NEW additions
  (`class-tile-record-ordered-ops`,
  `tests/ghost_lint_fixtures/class_tile_record_ordered_ops/rule.json`,
  `class-reset-clear-ordered-ops`,
  `tests/ghost_lint_fixtures/class_tile_reset_ordered_ops/rule.json`) — not
  claimed to exist. CI gates listed: `ghost_inventory.mjs --check`,
  `ghost-guard`, `ghost-zero-cost` — none run in this session.
- Item 3 (loom plan): single plan selected — NEW harness
  `tests/loom_class_tile_issue_actual.rs` on the actual 4 MiB
  `SmallSidecar`; the reduced 3 KiB `loom_sidecar_bitmap_actual.rs` is
  P7 primitive model only and is NOT extended; stated fallback is a
  split full-geometry harness + real CI integration tests, no alternation;
  scalar/grouped 1-4 KiB/per-block ≥ 4 KiB routes, reset, same-tile
  post-cut interleaving all in the plan.
- Item 4 (Miri/slab): no "every backing mode" Miri promise remains; §6b
  item 3 states System/atomic-path coverage, the `advise_huge_pages()`
  cfg/Miri exclusion (reserve.rs:105-124), `take_slab_span` decline
  (small_sidecar_backing.rs:176-186), and native-slab recycling via
  extending `tests/p223_small_sidecar_zero_free_backing.rs:387-452`
  (test `dense_heap_sidecars_come_from_the_slab_and_recycle_zeroed`) —
  native CI, not Miri.
- Item 5 (geometry/E): §3.4-D exact shape text states granule =
  `offset / 16` (MIN_BLOCK 16) and `tile_index = offset / 1024 = granule /
  64`; `offset / 64` identified as 64-byte-chunk count, not a granule or
  tile index; remaining "offset/64" strings are explicit withdrawal/
  correction references only. §0 E1 claim "saves zero line fills on ≥ 1 KiB
  workloads" replaced with the conditional start-density explanation (4 KiB
  block: one start per promoted leaf ⇒ one of four 64-slot lines touched;
  1 KiB class: up to four lines; stride determines density; distribution
  unmeasured; A bypasses promote for ≥ 1 KiB so E1 acts only on < 1 KiB);
  E1 kept evaluated, not selected; no "all ≥ 4 KiB classes" misstatement in
  the E section (row already revised in rev 16 and re-checked).
- Item 6 (route control): §6 item 5 keeps < 1 KiB leaf controls on the
  scalar/grouped routes only; per-block route uses a ≥ 4 KiB tile class
  asserting its tile record, with optional alternate ≥ 4 KiB tile classes
  (e.g. 8 KiB) to probe the size range; no < 1 KiB control is described for
  route (iii); the infeasibility is stated via `per_block = granule_stride
  >= 256` granules / block size ≥ 4096 B (alloc_core_small_impl.rs:919-929).
- Finding 3 untouched this pass (verified intact).

Revision 16 (previous pass):
- Finding 3 (verified, no edit needed): exact arithmetic
  0.49973297 D1 / 0.49958801 LL attribution and exact conditional model
  0.48410797 / 0.48396301 with rounded 0.4841/0.4840, derivable 2,048 =
  (65,536 allocations)/32 records per line, contiguity failure direction
  (fewer records per line ⇒ more replacement misses ⇒ savings lowered/
  erased/possibly net negative), "conditional model values" phrasing, no
  net Ir estimate and no alternative 4,096 model — all already present
  (revisions 13-15).
- Finding 2 reset (§4.7, §6 item 6, §6b item 1, §9 item 10): explicit
  per-slot `AtomicU8::store(0, Release)` / per-record
  `AtomicU16::store(0, Release)` clears; "bulk Release zero" ambiguity
  removed; visibility-only semantics, no atomic-batch/whole-array
  happens-before claim; `live_count == 0` stated as excluding
  credits/reclaim obligations but NOT counted route pins/owner scans (not
  exclusivity proof); reset fixture seeds an old ≥ 1 KiB tile record and
  asserts record == 0 and old leaf slot cleared immediately after reset
  BEFORE reissue; remaining weaker same-tile fallback wording removed
  everywhere (§6b item 1, §9 item 10, §7 change map history annotated);
  the §6 item 7 test already publishes the new small allocation before the
  final cut.
- Finding 4 (§3.4-D/E, table rows A/D/E, §6b, §7 commit 1, §8): D tile
  index corrected to offset/1024 (granule/64), not offset/64; E claim
  corrected — ≥ 1 KiB sizes do not all yield 4 starts per promoted leaf
  (a 4 KiB block has ONE start per promoted leaf; each 1 KiB tile holds 64
  codes; start-line density conditional on stride; no measured
  distribution; "all ≥ 1 KiB touch all four" removed); E1 evaluated as
  guarded per-line lazy init with valid bitmap (4 bits/leaf ≈ 512 B/segment
  packed), benefit unquantified, not rejected as inherently unsafe; loom
  plan made exact — existing `loom_sidecar_bitmap_actual.rs` is reduced
  3 KiB primitive P7 coverage only (no `SmallSidecar`/routed paths;
  tests/loom_sidecar_bitmap_actual.rs:40-78; SmallSidecar pins 4 MiB
  constants small_sidecar.rs:80-89), existing extensions
  `tests/b4_r3_batch_issue_leaf_boundary.rs` and
  `tests/r11_ph3a_issue_transaction_batch.rs` are 16/32-byte classes and
  do not cover tile mode; proposed dedicated actual-geometry harness
  `tests/loom_class_tile_issue_actual.rs` for scalar/grouped/≥ 4 KiB
  per-block paths; `class_leaves_publication_miri.rs` tile-map coverage
  claim removed everywhere; planned Miri is
  `tests/class_code_tile_map_publication_miri.rs` (System/atomic path
  only — slab recycle cannot run under Miri: `advise_huge_pages()`
  cfg(not(miri)) returns false, reserve.rs:105-124, and
  `SmallSidecarBacking` refuses slab under miri,
  small_sidecar_backing.rs:176-186; slab recycle is CI native only); Ir
  gate: growth16 = 16 B control only, targeted `growth1k_n`/`growth4k_n`
  actual-path rows with path-activation counters proposed, Ir verdict NULL
  if no row/data; below-floor disposition confirmed (positive savings with
  CI excluding zero but below 0.30/op ⇒ NO-GO for performance promotion,
  correctness design only; CI crossing zero ⇒ inconclusive/no-go;
  negative ⇒ reject).
- Finding 1 final (§6 item 5): per-block branch gets a 4-KiB-or-larger
  TILE class asserting its tile record (no ≥ 4 KiB leaf case exists under
  A's tile selection); < 1 KiB leaf controls confined to scalar and
  grouped routes; never claim a < 1 KiB control reaches the
  `IssueRun::prepare_range` per-block writer (alloc_core_small_impl.rs:
  919-929 runs it only for block size ≥ 4 KiB); a 4 KiB control class only
  if checking the size boundary. §3.4 dispatch text already consistent
  (no §3.4 edit required).
- Residual wording fix (§2a): "Each claimed saving below is bounded and
  qualified" replaced with "Each numerical miss figure below is a
  conditional model value or is unquantified; none is a hard bound."
  Arithmetic untouched — all eight-decimal quotients verbatim. No other
  current-report claim of "bounded estimates" / "miss savings bounded"
  exists (remaining occurrences are history-only changelog text in the
  revision 14/15 logs and are left verbatim); §4.6 already reads
  "not a bound and not a prediction ... no net Ir prediction is made"
  and needed no edit.
- Header status bumped to revision 16.

Revision 14 (this pass), all in this one file; **recommendation unchanged
(§0 stays Candidate A, CONDITIONAL per revision 7)**; finding-3 arithmetic
and phrasing polish:
- Exact divisions corrected: 65,501/131,072 = **0.49973297** ⇒ 0.4997 D1
  and 65,482/131,072 = **0.49958801** ⇒ 0.4996 LL per op zero-fill
  attribution (§2a, §3.1).
- 2,048/131,072 = **0.015625 exactly**; conditional model
  (65,501 − 2,048)/131,072 = **0.48410797 D1**, (65,482 − 2,048)/131,072 =
  **0.48396301 LL**, conditional on the 2,048 replacement misses at each
  level; rounded 0.4841/0.4840 retained (§2a, §3.1, table row A, §8).
- §3.1 contiguity caveat corrected: fewer records per cache line (or worse
  locality) can increase replacement misses and reduce/erase the savings,
  potentially making the net effect negative; direction/magnitude unmeasured;
  no hard net lower/upper (the old "collapses toward the un-adjusted
  attribution" wording removed).
- Table column header and §4.6 phrasing changed from bounded-estimate
  language to **conditional model values, not bounds**; growmix/regrow remain
  call-path attributions only (not ceilings/bounds), with no supported
  numerical miss-saving estimate.
- No net Ir prediction anywhere: 7.6 Ir/op stays attribution-only; no
  −5..−7 Ir/op remnant outside withdrawal notes.
- Header status bumped to revision 14. No tests/builds; no git writes.

Revision 13 (this pass), all in this one file; **recommendation unchanged
(§0 stays Candidate A, CONDITIONAL per revision 7)**; corrective pass on
reviewer finding 3 — the revision 9 "internal arithmetic inconsistency" claim
is itself withdrawn (corrective note only; older revision-log entries below
are retained verbatim as history):
- Root cause found: stdout op counts include BOTH alloc and free —
  `Run::alloc` and `Run::free` each increment `self.ops` once
  (examples/g1_wild_judge/enabled.rs:293-328), and `grow_fixed` allocates
  65,536 blocks then frees them (:354-375). grow1k's 131,072 ops = 65,536
  allocations + 65,536 frees; only each ALLOCATION writes a class record.
- 2,048 is therefore derivable, not inconsistent/unresolved:
  **(131,072/2 allocations)/32 records per 64 B line = 2,048**, matching the
  supplied assumption. All claims that a 4,096 replacement-line model is
  internally consistent/alternative, and the ~0.4685/~0.4684 figures, are
  removed from §2a, the §3 table (row A), §3.1, §8, and the header summary.
- Kept unchanged: 0.4841 D1 / 0.4840 LL conditional model based on 2,048 and
  the 0.4997/0.4996 attributions. Still conditional because the 2,048 cold
  tile-record line misses and locality assumptions are not measured, and the
  formula assumes 32 consecutive record writes per line and all 65,536
  allocations. No hard net bounds — the net depends on other cache effects.
  Not called observed savings anywhere.
- Header status bumped to revision 13. No tests/builds; no git writes.

Revision 12 (this pass), all in this one file; **recommendation unchanged
(§0 stays Candidate A, CONDITIONAL per revision 7)**; corrective pass on
reviewer finding 2 (report-only; no source edits, builds, tests, benches,
cargo, miri, loom; no git writes):
- Borrow lifetimes (A): every assertion that the owner's
  `BitmapCut::pop`/`encoded` runs under the producer's `RoutePin` is
  removed from §4.2 and §4.3 (and mirrored in §5 and the §7 commit-1
  trailer). The owner's read runs under the owner's registration-backed
  `RouteScan` borrow (`RouteSlots::scan_small_from`, route_slots.rs:
  253-284; `consume_small_cuts`, sidecar_drain.rs:338-399); the producer
  `RoutePin` spans its own terminal RMW and `after_publish`
  (pin.rs:102-111). §6 item 8 wording aligned; §11 was already correct
  and is unchanged.
- Same-tile test (B): §6 item 7 made exact — g1's large publication
  occurs after the (b) cut swap and stays pending; the owner may
  interleave the small g2 re-issue between maintenance calls while g1 is
  pending (owner-exclusive `&mut`, ingress/publish protocol catches late
  bits); the reissue clears no record because the existing record's
  stored local granule is g1 ≠ g2; explicit pre-publish assertion point
  (`encoded(g1) == large+1`, `encoded(g2) == small+1`, no g2 pending);
  the weak fallback interleaving removed — if loom rejects the sequence,
  report the rejection; no fallback stands.
- Reset exclusivity (C): §4.7 corrected — `live_count == 0` excludes
  pending reclaim obligations/publication credits but NOT counted route
  pins or owner scans, so plain bulk writes are not exclusive; the reset
  leaf-slot and tile-array clears are Release stores, concurrent readers
  may observe defined zeroed intermediates (§4.7 steps 1-3, 5; §7 commit
  0 trailer aligned).
- Header status bumped to revision 12. Historical revision-log entries
  below retained verbatim as history.

Revision 11 (this pass), all in this one file; **recommendation unchanged
(§0 stays Candidate A, CONDITIONAL per revision 7)**; corrective pass on the
remaining reviewer finding-1 items ONLY (finding 2 not started):
- §3.4 (a): the literal `class >= 1024` / `class < 1024` comparisons
  (class index compared to a byte size) replaced everywhere with
  `SizeClasses::block_size(class)` conditions — scalar seam store condition,
  scalar prepare/prepared guard dispatch, debug witness tile/leaf branch,
  grouped preflight dispatch. Remaining occurrences of the literal text are
  only the withdrawal notes themselves.
- §3.4 (b): the grouped tile plan changed from "additionally validates tile
  capacity" to **instead of** leaf preparation — `RoutedIssueRun::
  prepare_range` dispatches by `SizeClasses::block_size`: tile class
  (≥ 1 KiB) → tile-plan geometry/index validation, no `ClassLeaves::
  prepare_range` call, no leaf promote, full-range prevalidation possible
  before mutation; leaf class (< 1 KiB) → existing `ClassLeaves::
  prepare_range` unchanged. The ≥ 4 KiB `IssueRun::prepare_range`
  `prepare_for` loop likewise: backing-aware `prepare_for` performs
  tile-plan validation without `ClassLeaves::prepare_leaf` for tile
  classes; retained leaf classes keep the current leaf preparation. Scalar
  prepare/prepared guards dispatch tile vs leaf the same way. Existing
  preflight mutation nuance preserved verbatim: leaf prep may promote some
  metadata before a later failure; no payload/bump/live/output/class-record
  mutation; tile mode prevalidates the full range before mutation.
- §3.4 (c): debug witness must assert
  `SizeClasses::block_size(self.class) >= 1024` for the tile branch,
  otherwise the leaf branch; §6 item 5 route fixture assertions keyed the
  same way (scalar threshold `block_size(class) >= 1024`, grouped tile
  class in the 1024–4095-byte band, per-block ≥ 4096, plus a small-class
  leaf control on every route).
- §6 item 5: revision 11 sharpening paragraph added (thresholds and
  dispatch assertions as above).
- §7 commit 2: preflight wording aligned to the instead-of dispatch by
  `SizeClasses::block_size`.
- Header status bumped to revision 11. No code, builds, tests, benches,
  cargo, loom, miri, sanitizers or ghost scripts run; nothing executed or
  verified; no tracked source touched; no git writes. Historical
  revision-log entries below retained verbatim as history.

Revision 9 (this pass), all in this one file; **recommendation unchanged
(§0 stays Candidate A, CONDITIONAL per revision 7)**; corrective pass on
reviewer finding 3 (cache-miss and Ir numbers made transparent):
- §2a: zero-fill row attribution corrected — 65,501/131,072 = 0.499763… ⇒
  **0.4997 D1mw**, 65,482/131,072 = 0.499565… ⇒ 0.4996 DLmw (was 0.4998).
  New supplied-model bullet: reviewer-assumed **2,048 replacement
  class-record line misses** for grow1k used verbatim ⇒ (65,501 − 2,048)/
  131,072 = **0.4841 D1**, (65,482 − 2,048)/131,072 = **0.4840 LL**;
  explicitly a **conditional estimate, not observed**; provenance of 2,048
  **unresolved and not source-confirmed**; internal inconsistency stated
  (64B line, 32 records/line, one record per 1 KiB block ⇒ 4,096 lines, not
  2,048); D1/LL not independent; **no hard net bound**; zero-fill row not
  claimed as an upper bound on the whole cache effect.
- §3 intro, table rows A–E: hard lower/upper cells and
  "attribution ceiling" language removed; growmix 0.413/0.402 and
  regrow 0.280/0.269 relabeled **call-path attributions — not ceilings,
  bounds, or estimates**; no numerical savings estimate supported for
  growmix/regrow.
- §3.1 rewritten: conditional supplied-model variant (2,048 assumption ⇒
  0.4841/0.4840) + alternative direct 4,096-line model ⇒ ~0.4685 D1 /
  ~0.4684 LL; the prior 1/64 = 0.015625 arithmetic (which produced the old
  0.4842/0.4840 figures) is withdrawn; bounds-discipline paragraph replaces
  "hard lower 0 / upper = source attribution"; growmix/regrow paragraph
  rewritten per above.
- §3.2 retitled: 7.6 Ir/op is **attributed calls, not a saving estimate**;
  no codegen model, no data supports any net Ir delta; P254 growth16 rows
  (16-byte class) do **not** predict the grow1k candidate. The −5..−7 Ir/op
  ESTIMATE is removed everywhere (§2a, §3 table row A). The §8 growth16 Ir
  acceptance gate is left for the finding-4 pass.
- §3.4 (B/C2 miss paragraphs): "Miss ceiling stays the §2a attribution" and
  "upper bound is the original promote attribution" replaced with
  attribution-not-bound wording.
- §8: acceptance model line updated to the conditional 0.4841/0.4840 figure
  (with the ~0.4685/~0.4684 alternative noted).
- Header revision bumped to 9. No code, builds, tests, or benches run;
  nothing executed or verified. Historical revision-log entries below are
  retained verbatim as history (their older figures are intentionally not
  rewritten).

Revision 8 (prior pass), all in this one file; **recommendation unchanged
(§0 stays Candidate A, CONDITIONAL per revision 7)**; corrective pass on
reviewer finding 1 only — the revision 6 claim that
`RoutedIssueRun::prepare_range` handles both batch modes was still
partially wrong and is corrected with exact branch structures:
- §3.4: the "batch `prepare_range` (both modes)" bullet replaced —
  `IssueRun::prepare_range` (issue_transaction.rs:224-239) branches on
  `stride >= 256 * MIN_BLOCK` (= block_size ≥ 4096 exactly): grouped mode
  forwards to `RoutedIssueRun::prepare_range` (route_slots.rs:358-373 →
  `ClassLeaves::prepare_range`, leaf_classes.rs:316); ≥ 4 KiB mode runs a
  `prepare_for(off)` loop (:226-234) → `RoutedIssueRun::prepare_for` →
  `ClassLeaves::prepare_leaf` (leaf_classes.rs:269). Tile-plan validation
  must be routed into BOTH branches before mutation.
- §3.4: scalar paths specified exactly — `prepare_small_issue`
  (route_slots.rs:185-218), commit guard `issue_small` (route_slots.rs:
  171-183), `SidecarBitmap::issue` (sidecar_bitmap.rs:81-99),
  `SmallSidecar::issue`/`prepared`/`prepare` (small_sidecar.rs:363-366,
  :368-373, :351); both `prepared` and `prepare` guards must be
  backing-aware for tile classes; two candidate shapes named (unified
  `ClassStore::prepare`/`prepared`, or tile `prepared` via cached
  transaction token) — requirement stated, choice NOT asserted implemented.
- §3.4: thresholds disentangled — `per_block = granule_stride >= 256`
  (alloc_core_small_impl.rs:922) is exactly block_size ≥ 4096; the tile
  criterion is block_size ≥ 1024; grouped 1 KiB–4 KiB classes use the
  grouped local writer, ≥ 4 KiB use the per-block writer; `try_carve_batch`
  preflight call site quoted (:859-861).
- §3.4: failure-before-mutation stated candidly — existing preflight
  promotes already mutate sidecar metadata (leaf-by-leaf on the ≥ 4 KiB
  loop) and may partially prepare then fail before the bump; that is
  preserved as-is; A adds: tile-plan failures return `Err` before segment
  metadata/payload mutation, no mid-batch tile failure (prevalidated,
  zero-backed), scalar prepare before mutation.
- §3.4 touched-files: `issue_transaction.rs` scope updated
  (`prepare_range`'s `prepare_for` loop routed to tile validation).
- §6 item 5 (route-coverage fixture) sharpened: both tile-class writer
  shapes required (grouped 1 KiB–4 KiB and ≥ 4 KiB), plus a forced
  preflight-failure no-partial-mutation assertion.
- §7 commit 2: both preflight branches + scalar guard dispatch added to
  the commit plan and its Invariant-Check trailer.

Revision 7 (prior pass), all in this one file; **recommendation stays
Candidate A but is now marked CONDITIONAL (§0) until §4.7 reset
invalidation is implemented**; addresses reviewer finding 2 only:
- §1: new OBSERVED subsection — production monotonic bump facts
  (`carve_block` set_bump at alloc_core_small_impl.rs:759, bounds :654-658;
  `try_carve_batch` bounds-from-bump :846-852, batch set_bump :903),
  free-list dispatch vs remote publish distinction, pool retention
  (alloc_core_small_pool_impl.rs:87-91) vs retained reset
  (decommit.rs:149-296: bump :226-227, BinTable heads :232-236, state
  bytes :253-273, no sidecar/ClassLeaves/tile mutation, route stays
  registered), live_count==0 / credit exclusivity (:46-47, :62-67,
  decommit.rs:66-81), retained leg has zero production callers
  (decommit.rs:283-286), stale-entry mechanism, pending-word = one tile
  (segment_layout.rs:268-269, sidecar_bitmap.rs:26).
- §0: adoption marked CONDITIONAL until §4.7.
- §3.4: Candidate A invalidation follow-on paragraph added (stale old
  entries survive reset; present encoding alone not complete; concrete
  reset invalidation recommended; NOT implemented).
- §4.2 step 2: reset named as the third record writer.
- §4.3: stale-fallback caveat + same-tile record/leaf coexistence note.
- §4.7 (NEW): reset invalidation design plan — zero promoted leaf slots
  + full tile array at retained reset, owner-exclusive proof, Release/
  Acquire-only ordering (no SeqCst total-order claim), generation-counter
  alternative recorded, pool/release legs excluded.
- §6: item 6 retained-reset invalidation test (bump rewind, stale granule
  covered by new ≥ 1 KiB block, exact-start-only publication,
  `encoded(interior) == 0`, cut returns large class) + item 7 same-tile
  different-pending-record loom test (post-cut publisher interleaving,
  no-clear-on-unrelated-local; revision 16: fall-back form withdrawn —
  exact schedule only)) + item 8
  lifetime overlap test. NOT RUN.
- §7: new commit 0 (reset invalidation lands first) with trailer contents.
- §9: item 10 added (§4.7 unimplemented; loom schedule to verify).
- §11 (NEW): owner-vs-producer lifetimes with pin.rs:4-8, :89-112,
  route_slots.rs:231-285, small_sidecar_backing.rs:26-43.

Revision 6 (prior pass), all in this one file; **recommendation unchanged
(§0 stays Candidate A)**; addresses reviewer finding 1 only (batch issue
seams); findings 2-4 were NOT handled in that pass:
- §3.4 candidate-readiness paragraph rewritten: the scalar seam
  `SmallSidecar::issue` (small_sidecar.rs:363-66) does **not** cover the
  batch path; both `try_carve_batch` modes (grouped < 4 KiB via
  `select_leaf` + `issue_leaf_group` / `issue_local`; ≥ 4 KiB via
  `issue_per_block` → `commit` / `issue_in`) and the scalar path are now
  fully specified, all routed by `block_size(class) >= 1024`, with the
  fallible-preparation-before-mutation (all-or-nothing) rule preserved and
  the tile store's no-allocation-failure / fail-registration-before-segment
  property stated. Explicitly not claimed: tile store coverage via the
  scalar seam alone.
- §3.4: proposed touched files + rough line estimate updated
  (route_slots.rs, issue_transaction.rs, alloc_core_small_impl.rs,
  sidecar_bitmap.rs / leaf_classes.rs, small_sidecar.rs); **no source edit
  is made or planned in this session — proposal only, nothing implemented
  or verified**.
- §3.4: debug witness fix specified — `RoutedIssueRun::code_present`
  (route_slots.rs:452-456) must call the unified class map's
  `encoded(witness_granule)` (record-first with leaf fallback for
  < 1 KiB) instead of `ClassLeaves::encoded` directly; expectations stated
  for both storage modes; debug-cfg consistency kept.
- §6 item 5 added: route-coverage fixture for all three routes (scalar,
  batch grouped ≥ 1 KiB < 4 KiB, batch ≥ 4 KiB) reading back exact class +
  tile record and failing if any route leaves the start absent; no tests
  run.

Revision 5 (prior pass), all in this one file; **recommendation unchanged
(§0 stays Candidate A)**; C2 is evaluated as viable-but-not-preferred and is
**not promoted**:
- §3 table C row split into C1 (pure free-link, not sound by itself,
  unchanged conclusion) and C2 (split producer-write/owner-consume variant,
  HYPOTHESIS/DESIGN, with memory, estimate/upper, protocol risk, impl scope,
  tests columns). The prior "impossible" framing is softened: it applies
  only to the pure free-link-only design; the split variant may be sound
  with significant protocol changes.
- §3.4 Candidate C rewritten as three sub-variants: C1 (pure link),
  C2 (split variant, new §3.4-C2 with index formula, ordering argument,
  provenance soundness question, misuse/double-free honesty, cache/memory
  estimate), C3 (the former "C2" StateByte sub-variant, retained unchanged).
- §6: hypothetical C2 ghost scope additions (new loom
  producer-write-before-RMW/owner-cut/read/reclaim-overwrite and
  reissue-and-publish scenario; Miri with genuine provenance; new
  payload-class publication rule/fixture); existing 17 fixture IDs stated
  unchanged; no promise of identical double-free misuse behavior.
- §9: item 9 added (C2 provenance soundness and unmeasured cache effect).
- Header revision bumped to 5. No code, builds, tests, or benches were run;
  nothing in §3.4-C2, §6 items 5-7, or §9 item 9 is experimentally verified.

Revision 4 items, retained for review:
- New §3.4 added after the table: exact candidate structures/index formulas
  and per-segment / per-leaf memory + RSS/page-fault consequences for
  B–E, with OBSERVED/INFERENCE/ESTIMATE labels; OBSERVED candidate-readiness
  seam note (`SmallSidecar::issue` runs `prepared() || prepare()`,
  small_sidecar.rs:363-366).
- §4.2 step 1 and §4.6: ≥ 1 KiB threshold now derived via
  `SizeClasses::block_size(class)` (size_classes.rs:431), not "boundary
  class"; explicit note that a non-1 KiB-aligned class still stores exactly
  one record per tile.
- §6 item 3 mutant corrected: the fixture mutant is "reissue same granule
  < 1 KiB without clearing the matching stale tile record" (must fail),
  not implying any clear at free.
- §4.2 step 2 local-free wording corrected: a local free publishes no pending
  sidecar bit and triggers no owner cut (the previous claim that a pending bit
  was "consumed by the owner cut" was false for local free); the record may
  remain stale like the existing `ClassLeaves` class byte; the valid
  ownership-transfer contract bars a later foreign free of the already-freed
  instance; a future valid allocation reusing that start is owner-issued after
  the prior lifecycle and clears the stale record before the leaf store if its
  class is < 1 KiB; remote-publication retention through cut/pop/reclaim
  restated unchanged.
- §8 binary identity corrected: the earlier text asserted the same binary
  identity/hash on both sides of every pair and on all rotation legs, which
  is impossible when base and candidate are distinct builds. Replaced with:
  exact SHA-256 recorded per distinct base/candidate/control binary; every
  run's binary hash must match its assigned arm; workload/features/scale/ops/
  checksum matched across arms; a control identical to base is expected to
  share the base hash only (§8).
- §3.4 candidate A per-leaf memory added explicitly: 4 tile records per
  4 KiB leaf × 2 B = 8 B/leaf; leaves retain 256 B logical / 4 KiB allocated
  chunks for smaller sizes (§3.4, cross-referenced with §4.5).
- Header version bumped to revision 4.

Revision 3 items, retained for review:
- §3 table A row: memory cell corrected — +8,192 B/segment is sidecar
  layout/virtual backing, not guaranteed resident; RSS/page faults decided by
  touched pages; leaf comparison restated as 256 KiB maximum allocated slab
  bytes (4 KiB × 16-leaf chunks), 256 B logical per leaf, not RSS.
- §4.2 step 2 rewritten: record kept unchanged through live allocation,
  publication, cut/pop and reclaim; no per-free tile clearing in the current
  issue/publish interface; record written/cleared only at owner re-`issue`;
  local-free staleness explained (no pending reader, exact starts preserved).
- §4.2.3 wording aligned (never overwritten/cleared while live-and-pending).
- §4.4 and §5 aligned with §4.2; P7 restated as handling in-flight publisher
  publication/notification, not record ordering.
- §4.5 rewritten: virtual backing vs resident, sparse-sidecar zero-mapping
  behavior, no exact RSS claim (measurement needed), leaf slab-byte comparison.
- §8 rewritten as full proposed CI plan (deterministic Callgrind, floors,
  CI requirements, perf-gate rows, rotation, activation checks, RSS gate);
  promote attribution arithmetic added (94.9% / 80.9% / 85.9%) as attribution
  only; all thresholds explicitly proposed, not facts.

Prior revision 2 items, retained for review:
- §1 sidecar_bitmap.rs block: added OBSERVED issue-doc text (:81-84), publish
  doc ordering (:105-116), small-sidecar backing facts
  (small_sidecar_backing.rs:1-70, small_sidecar.rs:64-66, :137-150, :233,
  :262-266), and the owner drain path (ingress.rs:8-9, :69-72;
  route_directory.rs:228; bitmap_scan.rs:94/:99/:118; bitmap_cut.rs:21-34).
- §1 leaf_classes.rs block: added byte-identity note (class+1 in :371/:386/
  :403; LiveTag/StateByte unchanged).
- §3 table: all five candidates now carry full lower/estimate/upper for D1 and
  LL, Ir effect, memory/RSS/page faults, protocol risk, rough impl scope with
  files, tests; B/C/D use 0 / unquantified / attribution-ceiling cells.
- §3.1 rewritten: transparent first-order model 0.4998/0.4996 minus 1/64
  ⇒ 0.4842 D1 / 0.4840 LL, bounds 0 and source attribution, validity
  conditions and non-extension to growmix/regrow stated.
- §4.1 backing/init paragraph replaced with the resolved backing facts and
  remaining proof gates (byte-zero-as-AtomicU16, loom init, AtomicU16 target
  availability).
- §4.2 rewritten steps 2-3: record clear on downgrade/<1 KiB issue, the
  pending-RMW/cut relation replacing the Release-store-only claim, temporal
  different-start same-tile exclusion.
- §6 rewritten: exact 17 fixture IDs with ghost-rules.json line refs; P7 :260,
  P8 :286; CLAUDE.md:1130-1150 with trailer rule at :1147, `ghost-guard`
  :1135, inventory :1136, `ghost-zero-cost` :1152.
- §9 items 1 and 6 resolved; items 7-8 added.

No tracked files touched, no git operations, and NO tests/builds/benchmarks
were run in this session (explicit prohibition); nothing was executed or
verified.

## Open review items at handoff

The independent reviewer rated this report FAIL after seven revisions. Substance accepted (recommendation, geometry, the four conditional-model quotients, the >= 4 KiB per-block control, the single new 4 MiB Loom harness). Still open, to be fixed before any implementation commit:

1. Reset: the commit plan in section 7 still says "owner-only bulk clear"; section 4.7 and section 6b require per-slot atomic Release clears of BOTH stores (tile records and promoted leaf slots). Section 4.7 governs.
2. Verification map (section 6a): placeholders `<touched test>` and a tile-record site remain; the new retained-reset CI test has no file name yet. The ghost catalog already names evidence for both R5 rules (docs/verification/ghost-rules.json, rules around lines 4535-4588).
3. Trailer format: the inline `Invariant-Check: Change=...` examples do not match the rule-ID header plus separate fields that scripts/verify-invariant-trailers.mjs requires (lines 43-55 of that script); take the format from that script, not from the examples here.
4. Miri: the VM-span reservation under Miri is System-backed and explicitly zero-filled (small_sidecar.rs about lines 136-151 and 212-216), not "OS-zeroed".
5. All savings figures are conditional model values (grow1k 0.48410797 D1 / 0.48396301 LL misses per op assuming 2,048 replacement misses at each level); no net Ir/op or miss estimate is supported for growmix or regrow; below 0.30 misses per op saved is NO-GO for a performance claim.
