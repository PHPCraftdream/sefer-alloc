# P425 — the small free path: code map and committed-evidence research (task #392)

Status: **research/design document, documentation only.** No `src/`, `crates/`,
`examples/`, `tests/`, `.github/`, `Cargo.toml` or lockfile file was changed; no
build, bench, `cargo`, perf, valgrind, miri/loom/kani, npm or binary/slot/workflow
run was performed while producing this document. The only executed commands were
three committed static checkers (`scripts/verify-structure-limits.mjs`,
`scripts/verify-doc-inventories.mjs`, `scripts/ghost_inventory.mjs --check`),
whose receipts are recorded in §12. Every file cited below was read in THIS
worktree (branch `p425-small-free-path-20261211`, clean checkout of `origin/main`
at `c37fa0af6`) with exact `file:line` references verified by read-only inspection.

Evidence labels (inherited from `P380_G1_SMALL_GAP_PARITY_STUDY.md` §0 and
`P395_SMALL_SLOWPATH_RESEARCH.md`):

- **OBSERVED** — quoted from a committed document or directly visible in this
  checkout's source.
- **INFERRED** — arithmetic or derivation from observed data. Ir is never
  translated to time (P372/P380 standing rule).
- **HYPOTHESIS** — a proposed mechanism not demonstrated by any committed
  measurement.

Standing rules carried forward: **Ir ≠ time**; **no pooling across campaigns or
hosts**; proxy counters (event populations, flush lookup counters) are not block
counts and not flush-entry counts unless a per-window identity is proven.

---

## 0. Question and scope

Task #392 asks: where does the committed evidence locate the remaining small-G1
user-time gap, specifically in the **free path** (P421 §4–5 located the
`growmix` gap almost entirely in the free interval), and what can be done about
it later without changing the default. This document

1. maps the committed free path from `GlobalAlloc::dealloc` to segment
   release/pool with exact `file:line` (§2–§4);
2. separates code-derived accounting from measured numbers (§5);
3. checks the P421 free-gap reading, the P380 host-specific ratios and the
   P320/P395 per-flush Ir figures against each other (§6), keeping denominators
   separate;
4. positions mimalloc comparisons honestly (§7);
5. states future runtime variants A–E with cost, unknowns, and the one
   owner-selected config flag + constructor requirement (§8);
6. plans a future one-window confirmation and GO/NO-GO slots (§9–§10);
7. relates #388 carve-first and the idle-release question (#391) independently
   (§11).

## 1. Which committed evidence files exist (checked in this tree)

Present and used: `P421_SMALL_G1_PHASE_DIAGNOSTIC_RESULTS.md` (+ its generated
tables and `docs/perf/p421/`), `P418_SMALL_G1_TIME_GAP_RESEARCH.md`,
`P417_SMALL_CURSOR_ABSENCE_RESEARCH.md`, `P395_SMALL_SLOWPATH_RESEARCH.md`,
`P380_G1_SMALL_GAP_PARITY_STUDY.md` (unmeasured study),
`P380_G1_SMALL_GAP_PROFILE_RESULTS.md` (+ `docs/perf/p380/results/`),
`P371_SLOW_PATH_DIAGNOSTIC{,_RESULTS}.md`, `P372_G1_SMALL_GAP_LEVER_RANKING.md`,
`P320_G1_GAP_PROFILES.md`, `P218_SCATTERED_FREE_NULL.md`,
`P253_G1_LEAFPOOL_LINUX.md` and `P253_REFILL_SCAN_SKIP_NOGO.md`,
`P419_CARVE_FIRST_FLAG_DESIGN.md`, `P336_CARVE_FIRST_PROTOTYPE.md` (cited),
`P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md`, `docs/INVARIANTS.md`,
`docs/perf/OPEN_ITEMS.md`, `docs/research/253C_flush_segment_lookup.md`,
`docs/research/253D_flush_run_bookkeeping.md`,
`docs/research/279_hot_segment_state_design.md`.

**P384\*:** there are **no** committed files named `P384*` in this tree. Task
#384 exists as an `OPEN_ITEMS.md` item-160 update (2026-12-10, "#387/#384"
carve-first price lines) whose evidence names `P417_SMALL_CURSOR_ABSENCE_RESEARCH.md`
and `P336_CARVE_FIRST_PROTOTYPE.md`; P417 is the #384 research document itself
(its header: "English-language research and design evaluation for task #384").
Everything attributed to #384 below is therefore read from P417 and the
OPEN_ITEMS card, not from separate P384 files. This is an OBSERVED absence.

## 2. Free path map, part 1 — entry, routing, tiers (source OBSERVED)

One operation = one `dealloc(ptr, layout)` of a small block on the owner thread.

1. `GlobalAlloc::dealloc` — `src/global/sefer_alloc/global_alloc.rs:122`.
   Narrow-exact fast try (`:130`), then `current_for_dealloc()` and
   `HeapCore::dealloc` (`:133`–`:138`).
2. Accept-only fast lane — `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:50`
   (`HeapCore::dealloc_fast`, `#[inline(always)]`):
   - class from size/align seed; reject to `lane_miss` (`:60`);
   - **tier-1 memo**: one address compare against `core.tier1_memo()`
     (`:71`–`:75`). On hit: kind byte read (`:81`), granule state-byte read in
     misuse builds, then tcache push (`:117`–`:130`).
   - memo miss → `lane_second_chance` (`:117`, `#[cold]`): `tier1_probe_arm`
     (the direct-mapped `own_cache` of the segment table, exact-base hit arms
     the memo) → `lane_second_accept` (`:150`); miss →
     `lane_bank_chance` (`:135`, `#[cold]`): `tier1_bank_probe_arm` (the
     open-addressing bank) → accept or `lane_miss`.
   - `lane_miss` tail-calls the unchanged chain (`dealloc_routing`), which
     re-derives the canonical root and classifies rejects.
3. Owner chain — `HeapCore::dealloc_own_thread_with_base`
   (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs:487`):
   consumes the table-derived `(root, block)` witness **without repeating the
   canonical lookup** (doc at `:478`–`:480`; the entry
   `debug_assert_eq!(canonical_root_for(block), Some(root))` at `:489` proves it
   in checked builds). `small_free_guard` decides Accept / reject / Large
   routing (`:511`).

Atomics/locks (source OBSERVED): none on the owner free path itself. The only
atomic RMWs are bench-internals counters (`LOCAL_REJECT_FREES`,
`dealloc_own_base.rs:528`; `R1_01_CAP_ROUTE_FREES`, `:830`), compiled out of
production builds. State-byte and tcache mutations are single-writer
owner-private (documented at `dealloc.rs:22`–`30`); remote (foreign) frees take
a separate routed publication path (P23 ingress ordering, `docs/verification/ghost-rules.json`,
see P417's protocol discussion) and are out of scope here — P421/P380 measure
the own-thread judge free path.

Work per accepted fast-lane free (code-derived, INFERRED, misuse-off release
build): 1 memo compare, 1 kind-byte load, 1 state-byte write (LIVE→MAG),
1 slot store + 1 count increment. Two to three dependent memory references
(memo/own_cache line, segment header line, tcache line) plus the block's own
line if the state byte shares it. No magazine-size dependence below the cap.

## 3. Free path map, part 2 — tcache push, depot park, full/half-flush (source OBSERVED)

Magazine state per class: `tcache.classes[c]` with `slots[TCACHE_CAP]`,
`count`, `parked`, `limit`, `virgin_mask` (`dealloc_own_base.rs:492`).
Constants: `TCACHE_CAP` = 16 physical slots, per-class free-side byte budget
`FREE_PARK_CAP[c]` (≤ TCACHE_CAP), depot floor depth `DEPOT_K[c]`
(`dealloc_own_base.rs:492,639`; values in
`crates/core/sefer-registry/src/registry/heap_core/state/{tcache,depot}.rs`).

1. **Push (cnt < cap)** — `dealloc_own_base.rs:559`–`:597`: state byte
   LIVE→MAG (`:561`), `slots[cnt & (TCACHE_CAP-1)] = block` (`:574`),
   `count += 1` (`:575`). O(1); independent of magazine size below the cap.
2. **Full magazine** — `free_magazine_park` (`:638`, `#[cold]`):
   - depot floor/overflow arm (`:643`–`:679`): when `cnt == TCACHE_CAP` and the
     depot has room (or overflow within `depot_budget`), park the whole
     magazine, start the next one with `block`. Per-park cost is O(TCACHE_CAP)
     pointer handoff; no block-body write.
   - else `free_magazine_full` (`:709`, `#[cold]`):
     - depot park attempt (`:724`–`:744`);
     - **R1-01 swap-top** (`cap < TCACHE_CAP`, `:777`–`:843`): evict the top
       magazine slot and flush it as a ONE-element
       `flush_class_internal(c, slice::from_ref(&evicted))` call (`:830`),
       `block` takes the slot. The evicted (never the current) block is flushed
       because `flush_run` writes `next` into the block body and the current
       block's body belongs to the caller's live `Box::drop` frame (P1-box /
       item 164, `:750`–`:760`).
     - **overflow half-flush** (`cnt == TCACHE_CAP`, `:846`–`:880`):
       `flush_class_internal(c, &slots[0..FLUSH_N])` with `FLUSH_N = 8`
       (`:832`–`:834`), compact the remaining `TCACHE_CAP - FLUSH_N` slots down
       (`:837`–`:840`), then push. This is the dominant slow-path entry in the
       growth scenarios: P380 T7 counts `flush_class_internal` at 62.3 entries
       per 1000 ops in `grow64` and 61.7 in `growmix` (OBSERVED).

Work per flush entry (code-derived, INFERRED): fixed prologue
(`recycled_bases` zero-init of a 16-pointer array — `alloc_core_small_magazine.rs:714`–`716`)
plus per-run grouping and per-block linking. Dependence on magazine size: the
overflow batch is exactly `FLUSH_N` = 8 blocks per entry, so entries per
operation are fixed by the judge workload's free cadence (P380 measured 0.062
calls/op in both growth scenarios), not by magazine size; the per-entry cost
depends on **how many distinct segments the batch spans**, not on the magazine
size itself (§4).

## 4. Free path map, part 3 — `flush_class_internal` → canonical lookup → `flush_run` → release/pool (source OBSERVED)

`flush_class_internal` — `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:689`:

- **L-4 recycled-base record**: fixed 16-entry `recycled_bases` array +
  `recycled_n` (`:714`–`716`); after each run that recycled its segment, the
  base is recorded (`:737`–`740`) and later same-base runs are skipped
  (`:727`–`:732`) to avoid touching an unmapped/pooled segment. The
  `recycled_bases[..n].contains()` scan is O(recycled_n) per run — bounded by
  16 distinct bases per legitimate magazine batch (doc `:698`–`:712`).
- **run grouping (Э8)**: `candidate = os::segment_base_of_ptr(ptr)` (`:721`),
  run ends at first null or other-segment entry; skipped runs step over their
  blocks (`:745`–`:753`).
- **canonical segment lookup, once per run** (`:733`–`:743`):
  `table.canonical_base_of(candidate)`
  (`crates/core/sefer-segment/src/segment/segment_table/impl_group/segment_table_impl.rs:826`):
  1. **N9 memo** `last_key` compare (`:836`–`:840`) — one load+compare on hit;
  2. **direct-mapped `own_cache`** (`:845`–`:850`): `cache_index` masks the
     SEGMENT-shifted address (`:893`–`:897`); exact-key hit returns the stored
     canonical root;
  3. **bank probe** (`:861`–`:868`) then **`hash_find`** open-addressing probe
     — the fallback that costs the scans P320/P380 attribute to
     `find_segment_with_free_impl`-adjacent lookup work; on a won probe the
     `own_cache` slot is filled (`:852`).
  The mutable variant `canonical_base_of_mut` (`:749`) additionally arms the N9
  memo from an exact-base `own_cache` hit; the flush path uses the read-only
  variant (`&self`), so it does not arm the memo (source OBSERVED, `:835`).
  Under `bench-internals` only, the flush-side lookup is wrapped in a
  `with_flush_lookup` TLS window (`alloc_core_small_magazine.rs:735`–`739`;
  `segment_table_impl.rs:827`–`:868` diagnostic bumps) — a proxy counter, not a
  block count.

`flush_run` — same file `:814` (one same-segment run):

- hoists `SegmentMeta::new(base)`, `bin_table()` (`:830`–`832`); misuse-only
  hoists of `bump`/`payload_start`/span (`:835`–`:856`) — absent in production;
- captures `old_head = bt.head(class_idx)` once (`:864`–`865`) and threads
  `prev_ptr` (N3-b, `:868`–`:874`);
- per-block loop (`:893`–`928`): run-end detection recomputes
  `os::segment_base_of_ptr(ptr)` per block (`:897`–`:899` — one AND per block),
  computes `off`, `Node::deref` + `Node::write_next` link (`:918`–`:925`),
  commits the state byte LIVE/MAG→FREE (`:926`–`:934`);
- **once per run**: `bt.set_head(class_idx, last_off)` (`:942`–`943`);
  directory bitmap `publish_nonempty` on empty→non-empty under
  `alloc-segment-directory` (R7-A2, `:945`–`:956`);
- **once per run**: `sub_live(accepted_count)` (`:964`–`966`), then under
  `alloc-decommit` `dec_live_batch_and_maybe_decommit(base, accepted, small_cur)`
  (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs:108`,
  returns true iff `live == 0` and `base != small_cur` and kind is Small and not
  already decommitted), which routes
  `release_or_pool_empty_segment(base)` (`:204`).

`release_or_pool_empty_segment` (`alloc_core_small_pool_impl.rs:204`):
double-pool guard (`:224`–`:233`); **pool admission** (hysteresis
`small-pool-adaptive` budget or fixed `pool_cap`): push-front, segment stays
registered and committed with free lists intact (`:243`–`:269`), reuse later
costs no OS round trip; **release leg**: directory bit clear, cursor
invalidation for the slot, `release_empty_segment_now` + `table.recycle`
(`:271`–`:310`). Under `small-pool-adaptive` three extra owner-side calls run
per emptying event (`maybe_decay_small_pool`, `update_adaptive_small_pool_target`,
admission-cap computation, `:236`–`:240`) — off the per-block loop, once per
segment-emptying event only.

Atomics/locks in this whole section (source OBSERVED): none. All state is
owner-private single-writer; the directory publish and pool list are owner
mutations inside the same `&mut self`. The batched flush is what makes this
safe to do without locks on the owner thread.

Magazine-size / segment-spread dependence (INFERRED from source): per-entry
flush cost = fixed prologue + Σ over runs (lookup + per-run fixed bookkeeping +
8-ish per-run loop body iterations × blocks-in-run) + release/pool when a run
empties its segment. One batch of 8 blocks can therefore cost one
group (all 8 in one segment — the `grow64` shape) or up to eight groups
(scattered — the `growmix`/`regrow` shape); P218 showed the growth free phase
sits in exactly the scattered regime ("each block of a 16-block magazine flush
mostly sits in a different segment", `P218_SCATTERED_FREE_NULL.md` §1).

## 5. Code-derived vs measured numbers (labels kept separate)

**Measured Ir per `flush_class_internal` call (OBSERVED; do not combine —
different committed runs, builds and scales):**

| source | run/build | scale | grow64 Ir/call | growmix Ir/call |
|---|---|---|---:|---:|
| P320 §2 | runs 47738209320/47738215476, plain | 0.25 | 191.2 | 760.7 |
| P380 T1/T7 | run 48274767299, plain | 0.125 | 193.5 | 707.7 |
| P395 T1/T7 (re-derived by `p395_digest.py` from the same run 48274767299 raw) | same run | 0.125 | 656.3 (`find_segment_with_free_impl`), 340.2 (`try_carve_batch`), 193.5 (flush) | 593.8 / 531.9 / 707.7 |

The commonly quoted "191-ish vs 761-ish Ir per flush call" matches the **P320**
cells (191.2 / 760.7, profile scale 0.25, a different committed run from the
P395/P380 profile run). The P395/P380 numbers (193.5 / 707.7) come from a
different run at scale 0.125; both are Callgrind self-Ir means, single runs per
cell. They agree in shape: `growmix` pays ~3.5–4× per flush entry, and 253D
explains why on its own (older) binary.

**253D bookkeeping (OBSERVED in `docs/research/253D_flush_run_bookkeeping.md`,
older fp-study build; quoted via P395 §3.3):** growmix ≈7.967 segment-groups per
call at ≈1.011 blocks per group; grow64 ≈1 group of ≈8.032 blocks. Fixed
per-call cost 29 Ir/call (21-instruction prologue including 9 Ir of
`recycled_bases` zero-init + 8-instruction epilogue); per-run bookkeeping ≈30
Ir/outer (run setup 9 + accepted-count/`set_head` 9 + live-counter/eligibility 9
+ backedge 3). The OPEN_ITEMS item-160 #286 update derives ceilings from this:
removing the `recycled_bases` zeroing (`MaybeUninit`) is worth at most 0.559
Ir/op in `growmix` and 0.560 in `grow64` (0.19% of base 288.09 Ir/op), and the
reload-hoist 1.3–2.2 Ir/op — both far from the ~38 Ir/op `growmix` gap
(P320 §0: 263.90 vs 226.01 Ir/op).

**Code-derived (INFERRED) memory accesses per flush entry**, misuse-off release
build, per run: 1 arithmetic base derivation per block, 1 table lookup per run
(memo/own_cache hit: 2 loads; `hash_find` miss: O(probes) loads over the hash
bucket chain), per block: 1 deref-store link + 1 state-byte store, per run:
`set_head`, optional directory publish, `sub_live`, optional
`dec_live_batch_and_maybe_decommit` (3–4 header loads), optional pool push or
release/recycle. These are counts of sites, not measured accesses; whether they
miss in cache is exactly what P292/P300 could not settle (see §7).

**Entries per 1000 ops (OBSERVED, P380 T7):** flush 62.3 (`grow64`), 61.7
(`growmix`), 59.0 (`regrow`), 1.4 (`wild`), 1.0 (`phase`). So flush cost is a
per-operation lever only in the three growth scenarios; `wild`/`phase` flush
≈1× per 1000 ops and their gaps are elsewhere (P380 finding 4, P421 §4 item 5).

**What changes by workload mix (INFERRED, code+T7):** `grow64` frees one
segment's blocks together → 1 group/call → per-entry cost dominated by the
fixed 29 Ir + one lookup; `growmix` scatters the batch → ~8 groups/call → 8
lookups + 8 × ~30 Ir bookkeeping; `regrow`/`wild`/`phase` flush rarely, so
their time gaps are the fault/layout regime (P320 §0 item 5, P292, P372) — no
free-path code lever applies there without new evidence.

## 6. Checking the P421 free-gap reading and the P380/P421 ratios

OBSERVED (P421 §3/§4 tables):

- Clean paired sefer/mi, **one host per scenario, hosts not pooled**:
  `grow64` 1.2454 [1.2096; 1.2823] and `growmix` 1.2753 [1.2447; 1.3066] on
  AMD EPYC 9V45; `regrow` 1.1007 and `wild` 1.0168 on Xeon 6975P-C; `phase`
  1.1602 on EPYC 7763. These are **P421's** ratios (run `48570213359`, slot
  commit `54c32a5d…`). P380's own clean ratios (1.2151 `grow64`, 1.1317
  `growmix`, 1.1745 `regrow`, 1.3080 `wild`, 1.1233 `phase`, 2.9696
  `large_dense`) are from run `48270464109` on a single AMD EPYC 9V74 host,
  n=8. **The two campaigns are not combinable**: different hosts, different
  pair counts. Both OBSERVED; reading 1.2454/1.2753 as P380 host-specific ratios
  would be a mislabel — those two numbers are P421's EPYC 9V45 cells,
  and P380 measured no pooling host at all (its §7: "All rows reported per
  host, never pooled"; P421 §2: "paired comparisons are valid only inside a
  job and the jobs are never pooled").
- `growmix` free interval: user ms sefer ≈118 (117.5–119.9) vs mi ≈60–65 →
  **+55/+57 ms**, system equal within ±1 ms; fill interval user is *lower* for
  sefer (−7.9/−12.8 ms). The whole `growmix` gap is user time in the free
  interval (P421 §4 item 2).
- `grow64`: free-interval user +23.4/+22.0 ms (sefer 89.9–91.0 vs mi 67.6–67.9),
  fill user +25.1/+38.7 ms; free-interval minor faults **281 vs 1**; system gaps
  small (P421 §4 item 3).
- `regrow`: initial fill cheaper for sefer in user time; second fill and final
  free slower; partial free inconsistent (P421 §4 item 4).
- `wild`/`phase`: no contiguous fill/release phase exists (nulls recorded with
  reason); per-100k-interval user excess is roughly uniform (+1 to +5 ms
  `wild`, +5 to +17 ms `phase` heavy intervals).

**Sampler caveat (OBSERVED):** P421 §3 and the item-160 #389 correction both
state that `grow64`'s `post_last_free` diagnostic interval **includes the
judge's `/proc/self/smaps` sampler work that the clean `ns_per_op` metric
excludes** (both arms run the same sampler). The clean-vs-diagnostic distinction
matters only for absolute numbers, not for the sefer-minus-mi gap direction,
but P324's cleaner `ns_per_op` and P421's phase deltas are different windows
and must not be equated.

**Claim check (labels):**

- "the dominant, repeatable excess is user-side work in the free path for
  growmix and grow64" — INFERRED by P421 §4 itself (its own wording: counters
  did not measure instructions or a function profile, so *no mechanism is
  declared*). This document adopts P421's restraint: user-time localisation is
  OBSERVED; the free-path mechanism attribution is INFERRED and consistent
  with P371/P395 counter evidence, not proven.
- "281 vs 1 minflt" — OBSERVED (P421 grow64 `post_last_free` row). The reading
  that sefer's free path faults more per segment-recycle in grow64 is
  HYPOTHESIS; the growmix analog is 25 vs 1.
- P371's event populations (e.g. `growmix` 91,272 counted finds, 0 cursor hits,
  all through `slow_no_cursor_then_discovery_magazine`) are **event
  populations, not avoided fractions** (P371 results §"Reading the event
  populations"; P417 table); they bound where discovery work is, not what a
  change saves.
- P380 T3 flush-lookup counters (`grow64` 2,095,086 flush canonical calls with
  **0 bank probes**; `growmix` 1,450,899 calls, 0.888 probes/call, hit rate
  0.9196–0.9423) are **proxy counters of a bench-internals diagnostic window
  at reps 1..4, not block counts and not flush-entry counts** (P380 §1 item 3
  and T3 header). Consequence stated by P380: improving the bank cannot help
  `grow64`'s flush lookup (it never reaches the bank); in `growmix` the bank
  hit rate is already 0.92+, so the bank is not the lever either way.
- P320/P395 Ir figures: P395 §3.4 states plainly that the 707.7−193.5 = 514.2
  Ir/entry scenario differential is a **THEORETICAL DIFFERENTIAL**, "NOT a
  realistic available ceiling", and that the fixed-vs-per-run split needs a
  controlled group-count experiment in one binary (its "L3" experiment).
  This document inherits that.

## 7. Mimalloc comparison — what is actually evidenced

- **No vendored mimalloc source exists in this tree.** OBSERVED: no
  `vendor/`/`external/`/`third_party/` directory; the only mimalloc references
  are the `mi` arm of the judge (linked via `libmimalloc-sys` v0.1.49 /
  mimalloc v0.1.52 per `docs/perf/p404/results/libmimalloc-sys.txt` and the
  P400 rev-F note in `OPEN_ITEMS.md` line 288), and three judge-side example
  files (`examples/paired_ab_mimalloc.rs` etc.).
- Therefore all "mimalloc behavior" statements in this repository's committed
  docs are either **measurements of the linked library** (P320/P380 T5/T7
  symbol tables: `mi_free` 20 Ir/call, `mi_page_queue_find_free_ex` 131
  Ir/call, 7.8–116.3 slow-path entries per 1000 ops — OBSERVED outputs of
  Callgrind on the `mi` arm) or **publicly documented design used as a
  hypothesis**, e.g. P380 parity study §5.2 "mimalloc-like per-page
  (segment-local) free lists with off-body pending links", explicitly labeled
  HYPOTHESIS. No URL and no vendored-source claim is made here; the library's
  internal tcache/page structure is cited only as the design shape the parity
  study compares against, per its committed text.
- Standing comparison numbers are per-campaign and per-host only (P288
  standing run, P380, P421, P292); VS_MIMALLOC_CENSUS_20261206 (#306) records
  that **outside the seven G1 scenarios no committed measurement exists on
  current `main`** — the non-G1 standing is UNKNOWN, not a win or loss.

## 8. Future runtime variants (all default-unchanged; one owner-selected flag)

Hard constraints, all OBSERVED from committed sources:

- Any future runtime variant goes behind **ONE owner-selected configuration
  flag delivered through ONE new constructor path**, default unchanged absent
  an owner decision. The verified source-compatibility route is P395 §6: no
  field may be added to `LargeCacheConfig` (breaks exhaustive public struct
  literals — `crates/core/sefer-policy/src/large_cache_config.rs:218`–`231`);
  the candidate architecture is an additive public wrapper type (e.g.
  `SeferConfig` holding `LargeCacheConfig` by value) plus an additive public
  constructor `SeferAlloc::with_sefer_config(...)`, plumbing through the
  existing cold chain (`with_config` → `claim_lease_with_config` →
  `HeapCore::new_with_config` → `AllocCore::new_with_config`), resolved once at
  first bind. P417 imposes the same constraint ("one opt-in configuration
  handle and one policy selector, with every other setting default").
- Heap-core space is pinned: `HeapCore` ≤ 9,472 B with ~8 B headroom
  (P417 §Storage; `crates/core/sefer-registry/src/registry/heap_core/core.rs:113,271`).
  No variant may add fields there without raising the pin (a measured, gated
  change in itself — the P239/P250/P251 history shows the per-heap-start Ir and
  memcpy cost of doing so).
- Allocator invariants M1–M7 and protocols P10/P12/P23 and R1-01 apply
  (see §11.3 for the naming caution about I1–I7). Any variant touching the
  flush path requires the L-4 recycled-base and partial-prepare oracles green
  (P380 §7).

### Variant A — segment grouping / sort inside the flush batch

- Idea: reorder `blocks` by `segment_base_of_ptr` before the run loop so the
  scattered `growmix` batch forms fewer, longer runs, cutting per-run lookups
  and ~30 Ir/outer bookkeeping (253D §2).
- Files/structures touched: `alloc_core_small_magazine.rs` `flush_class_internal`
  only (a local fixed-capacity reorder of ≤16 pointers); no header/table change.
- Expected effect: qualitative Ir reduction proportional to groups collapsed
  (up to the 514.2 Ir/entry THEORETICAL DIFFERENTIAL of P395 §3.4 — an upper
  arithmetic bound, not a prediction); time effect unknown pending the paired
  timer.
- Cost: heap 0, per-segment 0, stack O(1) (fixed 16-pointer scratch), RSS 0.
- Risks/invariants: reorder must not break the L-4 recycled-base skip or the
  single-run-per-segment assumption (currently derived from magazine order);
  M2 double-free oracle order unchanged; R1-01 respected (never write `block`
  itself). Evidence against a big win: P218's V3 already removed 1.45 M flush
  lookups in `growmix` **with no measurable time change** (§5 oracle table) —
  the lookup alone is not where the teardown time goes (P218 §5); the residual
  is the memory-side cost of touching ~311 segments' metadata in shuffled
  order (P218 §5, HYPOTHESIS there). Verdict: cheap to try, low ceiling per
  P218, needs an activation counter (groups per call) before any timer.

### Variant B — flush batch size as one config handle

- Idea: expose `FLUSH_N` (currently a fixed 8, `dealloc_own_base.rs:717,833`)
  per class behind the single config handle; `grow64` is a **frequency gap**
  (P380 finding 4: "a larger batch per entry is the lever"), so a larger batch
  reduces entries/op.
- Files/structures touched: tcache flush site in `dealloc_own_base.rs`
  (`free_magazine_full` overflow branch) + compact loop; config plumbing per
  P395 §6; per-class `slots` stays TCACHE_CAP-sized (a larger batch would draw
  from the depot or do a full flush — the array itself is 16 slots, so batch >
  8 means flushing more of the magazine, not growing it).
- Expected effect: entries/op fall roughly ∝ batch size for the growth
  scenarios (62.3 → fewer per 1000 ops); per-entry cost rises (more blocks per
  run) — net direction unknown; P380 §4 itself says "read the earlier NO-GO
  results first … the flush-size sweep recorded in the repository history as a
  NO-GO". That prior NO-GO must be located and re-read before any new arm.
- Cost: heap 0 (same arrays), stack 0, RSS 0 (pooling behavior unchanged);
  retention semantics change slightly (more blocks leave the magazine per
  event → marginally more immediate FREE-state bytes) — bounded by R1-01's
  existing free-side budget rule.
- Risks: changes D1/M2 flush contract surfaces; the depot-park interplay
  (`free_magazine_park`) must keep priority order; needs L-4 oracle.

### Variant C — deferred empty-segment accounting (sub-live/eligibility hoist)

- Idea: `flush_run` pays `sub_live` + `dec_live_batch_and_maybe_decommit`
  (3–4 header loads) per run even when the segment will not empty; a deferred
  ledger would check emptiness once per flush call instead of per run.
- Files/structures touched: `alloc_core_small_magazine.rs` `flush_run` tail,
  pool impl eligibility; new per-call scratch only.
- Expected effect: saves a few loads per non-terminal run; 253D classifies the
  live-counter/eligibility block at ≈9 Ir/outer — same order as the
  `recycled_bases` 0.56 Ir/op ceiling (#286). Small by construction.
- Cost: heap/segment 0; stack O(1); RSS 0. Risk: emptiness must still be
  detected exactly once per truly-empty segment in the same call (L-4
  correctness depends on it); pool admission timing must not change (P23
  ordering).

### Variant D — last-owner-segment cache for the free lookup

- Idea: remember the segment of the previous flush run (or previous free) and
  probe it first — a "flush-local" variant of the N9 memo. The N9 memo already
  exists in the table (`segment_table_impl.rs:836`), but the flush path uses
  the read-only `canonical_base_of` that cannot arm it, and successive runs in
  a scattered batch alternate between many segments, so the existing memo
  rarely hits inside one flush call (INFERRED from source; P380 T3's
  probe-per-call ≈0.888 in `growmix` shows the memo/own_cache tier misses at
  least sometimes — proxy counters, not a hit-rate decomposition).
- Files/structures touched: either arm the memo on the flush path (change
  `canonical_base_of` to a filling variant at that one call site — but the
  table is behind `&self` there; a `&mut` re-plumb of `flush_class_internal`),
  or a per-flush-call local last-base register (stack, zero persistent cost).
- Expected effect: collapses lookup cost when consecutive runs share segments;
  upper bound bounded by P218 again: V3 removed flush lookups entirely with no
  measured time change, so lookup cost alone is a weak lever.
- Cost: stack 1 pointer per call (local variant) or 0 persistent state;
  registry-wide 0. Risks: stale-pointer discipline (store slot IDs or
  table-returned roots only, never raw caller-derived pointers — the R2-05
  provenance rule documented at `segment_table_impl.rs:769`–`:800`); NUMA-local
  preference must be preserved (P417's constraint list).

### Variant E — evidence-backed non-flush option: the P292-graded instruction levers are exhausted; the remaining evidence-backed option is the **latency regime**, not another code lever

- P292 (#292 update) showed `growmix`/`wild` carry large simulated LL miss
  counts in `flush_class_internal`/lanes, but P300 (#300) then **removed those
  simulated misses with coloring and the CPU time did not fall** — so
  "fix the misses" is refuted as a justification (P300 is the strongest single
  refuter in the tree). P284's "time per instruction separates Sefer from
  mimalloc" reading is explicitly withdrawn for G1 by P288 §0 point 5. The
  honest evidence-backed E is therefore: **a PMU hardware-counter run on a
  capable host** for `growmix`/`wild`/`regrow` (P380 §4 item 2: "the only way
  to test the latency-bound hypothesis"; hosted runners had none; P421 had no
  PMU either) — a measurement option, not a runtime variant, listed here
  because every code candidate above is bounded below ~1–2 Ir/op by committed
  ceilings while the residual gap is ~20–35% of time on the EPYC hosts.
- Cost if later behavioralized: none specified — deliberately, because no
  mechanism is named until PMU data exists.

**Recommendation ordering (owner-facing, no decision made):** the only
mechanism-nameable next measurement is §9's one-window confirmation; variants
A/B/D are cheap-with-small-ceilings; C is below the noise floor by committed
arithmetic; E is a measurement, not a variant.

## 9. Future one-window confirmation (planned, NOT run)

Goal: one Callgrind window that covers exactly the free interval, so self-Ir
per function is attributable to the interval P421 identified, plus the P371
counter identity P395 §5.1.1 requires.

- **What exists:** `docs/perf/p418/p418_slot.yml` (revised runnable
  manual-only `workflow_dispatch` slot, two builds per job — clean
  `production internals` and diag `WJ_PHASE_DIAG=1` — one job per scenario on
  one host, 20 clean pairs + 2 diag reps; P421 results §2 and the #389
  corrections record all of this as committed evidence). The P371/P395
  bench-internals counters (`slow_find_segment_calls`, cursor events, and the
  task-#362 flush-lookup window `with_flush_lookup`) already exist behind
  `bench-internals`.
- **What does NOT exist (explicit):** no committed tool restricts **Callgrind
  collection to a time window**. The P380/P320 Callgrind cells run whole
  processes at reduced scale with no phase delimiter; the P421 diagnostic
  emits `getrusage` deltas at phase boundaries but carries no Callgrind step
  (P421 §2: "no Callgrind step in this dispatch"). `--toggle`-style
  collection on/off around the judge's phase boundaries would need a new
  oracle: the judge would have to expose the phase boundaries to the
  profiler (e.g. the existing `WJ_PHASE_DIAG` build-time hook extended to
  raise/lower a collection toggle, or a marker file the slot driver watches).
  Neither exists today; both are slot-side additions, not runtime changes.
  Until then, Callgrind self-Ir remains whole-process (P380 §3 "Perf samples
  are whole-process… sample ratios are not time ratios"; the same caveat
  applies to its Callgrind cells vs the P421 phase windows).
- **Slot/oracle needed (specification, not implementation):** (i) a
  Callgrind arm of the p418 slot whose diag build toggles collection at the
  `free_complete` (growmix) / `post_last_free` (grow64) boundaries, with a
  fail-closed check that the toggle fired exactly once per boundary (counter
  oracle, per the P253-scan-skip lesson that totals without an activation
  oracle prove nothing); (ii) the P395 §5.1.1 same-window identity
  `find_calls_delta + rescue_delta == cg_impl_calls` evaluated **inside the
  same window**; (iii) one host, paired clean arm kept separate, per P380 §7
  reporting rules. GO/NO-GO is declared by the pre-registered bounds in §10,
  not by this document.

## 10. GO/NO-GO bounds and slots (inherited verbatim; OBSERVED from P380 §7)

- **GO (parity), per scenario/host cell:** paired sefer/mi time ratio with the
  candidate enabled has 95% upper bound ≤ 1.1 (point ≤ 1.1 required), with the
  `ctl/b` control interval containing 1. Cells: the five small scenarios
  (`grow64`, `growmix`, `regrow`, `wild`, `phase`), plus `large`/`vecgrow`
  no-regression controls within control noise.
- **Peak RSS guard, per cell vs base `b`:** breach only when
  **ratio > 1.10 AND delta > 64 MiB** (P380 §7 phrased as pass = ratio ≤ +10%
  OR delta ≤ +64 MiB; the OPEN_ITEMS #387/P419 text uses the breach form).
- Rows per host, never pooled. Any flush-path candidate additionally needs the
  L-4 and partial-prepare oracles green (P380 §7).
- The P421 clean ratios already breach the parity upper bound in `grow64`,
  `growmix`, `regrow`, `phase` on their hosts (1.10–1.28); `wild` at 1.0168 is
  within 1.1 on the Xeon host but was 1.3080 on P380's EPYC host — parity is
  host-dependent and must be evaluated per host.

## 11. Adjacent work, kept independent

### 11.1 #388 carve-first

- P336 measured carve-first refill (cfg `p336_carve_first`): growth scenarios
  faster (`grow64` x/b 0.892–0.934 on three hosts) but `wild` slower on every
  host (1.030–1.082) and `wild` peak RSS 1.724–1.726× base (+86.4 MiB) —
  breaching the §10 RSS rule; NO-GO as knob/default (item-160 card, P419).
- P419 (`P419_CARVE_FIRST_FLAG_DESIGN.md`, owner decision 2026-12-10): carve-first
  is permissible **only** behind a specific configuration flag with documented
  price; default unchanged; the P336 static-review correctness blocker
  (`Ok(0)`/`Err(())` merge, possible repeated carve after a partial sidecar
  prepare) must be fixed first.
- **P420 worktree not yet merged:** the item-160 card and P419 mention the
  carve-first flag as a *design decision only*; no committed P420 report
  exists in this tree and no branch-file-collision claim is made here (no
  evidence inspected about any other worktree's contents).
- **Interface points this document discloses:** carve-first changes the
  *allocation/discovery* side (`try_carve_batch`, `refill_class_bump`,
  P320 §4), not the free path mapped in §2–§4; but its `wild` RSS breach shows
  the two sides share segment-retention state (the empty-segment pool and the
  directory), so any free-path variant D (last-owner-segment cache) or pool
  touching must state its interaction with a future carve-first flag. P419 and
  P336 are the disclosed interfaces; nothing further is inferred.

### 11.2 Idle release / #391

- OBSERVED: **no committed card named #391 exists** in `docs/perf/OPEN_ITEMS.md`
  (searched for `#391` and `idle`); the committed idle-release material is the
  **Large-cache gradual release proposal P416** (task #383, OPEN_ITEMS lines
  285–287): opt-in owner-path release after a quiet wall-clock interval,
  FIFO whole-span eviction on a later owner Large operation, no worker thread,
  no benefit claimed, status OPEN pending owner decision.
- The **reserved small segment pool** (Mechanism 2, `release_or_pool_empty_segment`,
  §4) is a different structure: a synchronous hysteresis pool of Small
  segments, admitted at empty-time, capped by `pool_cap`/adaptive target — it
  has no idle timer and no Large spans. The two must not be conflated: P416
  releases *Large cache* spans on idle; the small pool *retains* small
  segments against immediate release. Any future small-side idle policy would
  be a separate owner decision with its own RSS guard; this document proposes
  none.

### 11.3 Invariant naming (explicit correction)

- `docs/INVARIANTS.md` I1–I7 are the **`sefer-region` `Region`/`Handle`
  invariants** (resolution, tombstone, stale-handle detection, accounting,
  drop-once, slot reuse, instance isolation — `docs/INVARIANTS.md:13`–`:44`).
  They are **not allocator invariants** and none of them is touched by any
  variant in §8; they are named here only to prevent mislabeling.
- The allocator-side disciplines that DO bind the free path are M1–M7 (as used
  throughout `OPEN_ITEMS.md` and the source comments, e.g. the M2 double-free
  guard of `dealloc.rs:17`–`30`, the M5 no-heap-allocation rule honored by the
  fixed `RECYCLED_CAP` array in §4), the remote-free publication ordering P23
  and owner-drain/terminal-publication P10/P12 (`docs/verification/ghost-rules.json`,
  per P417 §Storage), and R1-01 (never write a block body still owned by a
  caller frame — `dealloc_own_base.rs:750`–`:760`). Actual named tests from
  committed sources that guard adjacent flush/lookup behavior:
  `tests/b1_flush_run_accounting.rs` (flush-class retirement accounting),
  `tests/flush_lookup_diag_separation.rs` (flush-specific lookup diagnostic
  separation), `tests/regression_batch_flush.rs` (batch flush per-block
  guards), `tests/r24_8_dealloc_batch_multi_flush.rs` and
  `tests/r25_4_dealloc_batch_multi_flush_oracle.rs` (multi-flush staging
  path), plus `tests/b4_class_cursor_discovery_burst.rs` (cursor probe
  protocol, P395 §5.2), `tests/p410_realloc_move_thp_min.rs` and
  `tests/p410_realloc_move_thp_min_above_size.rs` (P410). New sites would
  require their own ghost-rule classification and tests before any correctness
  claim (P417's closing constraint) — none is claimed here.

## 12. Static checks executed for this document

Commands run (exact, from the worktree root; no other state-changing command):

1. `node scripts/verify-structure-limits.mjs` — exit 0 (self-test 21 cases; 4
   directories and 28 files grandfathered by `docs/structure_limits_baseline.csv`,
   none new, none grown).
2. `node scripts/verify-doc-inventories.mjs` — exit 0 (five inventory checks OK).
3. `node scripts/ghost_inventory.mjs --check` — exit 0 (920 ordering sites in 111
   files; unclaimed 0, claimed twice 0, dead scopes 0, protocol errors 0).

This document makes no claim beyond what those receipts show.

## 13. Unknowns (complete list)

1. Whether the growmix/grow64 free-interval user excess is instructions, cache
   misses, or something else — no instruction-level profile of the interval
   exists (P421 §5; §9 above names the missing tool/oracle).
2. The fixed-vs-per-run split of `flush_class_internal` in the CURRENT binary —
   253D's split is from an older build; P395 §3.4 requires a controlled
   group-count experiment (its L3) before a quantitative split.
3. The identity of the +86.4 MiB wild RSS structures (carve-first) — reviewed
   but not runtime-attributed (P336).
4. Non-G1 standing vs mimalloc on current `main` — no committed measurement
   (#306 census).
5. The earlier "flush-size sweep NO-GO" cited by P380 §4 — recorded in
   repository history, its committed document was not located in this pass;
   any variant B must find and re-read it first.
6. Whether arming the N9 memo from the flush path is sound under the `&self`
   table borrow — unverified (variant D).
7. PMU latency data for growmix/wild/regrow — no host with a PMU was ever used
   in a committed run (P380 §4, P421 §5).
8. Machine metadata of the P371 run was not captured in artifacts (P371 §
   Source identity) — its counters are host-attributed only by job, not by CPU
   model.

## 14. Recommendation — exactly one next step

Run the **one-window confirmation of §9** (Callgrind restricted to the free
interval, using the existing p418 slot structure, WJ_PHASE_DIAG boundaries, and
the P371/P395 counters with the §5.1.1 same-window identity), on one host, with
the §10 GO/NO-GO bounds pre-registered — documentation/slot work only, no
runtime change, no dispatch without owner authorization. Every code variant of
§8 is bounded today by committed ceilings (≈0.5–2 Ir/op) or refuted precedents
(P218, P300, P345); this measurement is the only step that can name a mechanism
worth engineering.

## 15. Owner questions (numbered, simple language)

1. Do you authorize planning the §9 one-window Callgrind slot (docs/slot only,
   no dispatch), and on which host class — a PMU-capable machine (which also
   answers unknown 7) or a plain hosted runner?
2. Should variant B (configurable flush batch) start by locating and re-reading
   the repository-history flush-size sweep NO-GO that P380 cites, before any
   new arm is designed?
3. For variant D, do you accept spending review effort on the `&mut` re-plumb
   needed to arm the table memo from the flush path, given P218's NULL result
   bounds the upside?
4. Do you want the P416 Large idle-release decision (#383) kept strictly
   separate from any future small-pool idle policy, as §11.2 proposes?
5. Which of the §8 variants, if any, should be specified in enough detail for a
   future implementation task — knowing none of them is expected to close the
   gap alone?
