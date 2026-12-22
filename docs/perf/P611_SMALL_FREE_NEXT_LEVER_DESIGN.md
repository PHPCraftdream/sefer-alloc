# P611 — Small free: the next lever at the constant free-until-flush cost (design)

Status 2026-12-22: candidate C1 `flush-mix` was implemented, measured and removed (NO-GO), see `P611_FLUSH_MIX_PRECHECK_RESULTS.md`. The text below is the design as written.

**Class:** design only. No code, no `Cargo.toml`, no test, no CI change; nothing was
built, run or measured for this document. Every number below is cited from a committed
report (file named next to it) or marked **ESTIMATE** (code reading, no measurement).
Code references are to this worktree's branch `p717-p611-small-free-design-20261219`
(base `origin/main`). Runtime and defaults are NOT changed by this document; the
candidate lever it proposes ships under a flag and no default decision is made here.

## 0. Summary

1. **Where the gap stands (P608 slot, one VM, run `50292104770`, time INFORMATIONAL,
   slot estimator Student-t df=6 — the owner's rule wants a paired 95% upper bound,
   which the slot estimator is NOT; this mismatch is stated, not reconciled —
   `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md`, GENERATED
   `time_info` block):** sefer/mi growmix 1.0925 [1.0818, 1.1033] — the only
   scenario whose upper bound exceeds 1.10; wild 1.0449 [1.0069, 1.0843]; phase
   1.0377 [1.0330, 1.0424]; regrow 1.0272 [1.0125, 1.0422]; grow64 0.9845
   [0.9680, 1.0013]; grow1k 0.9594 [0.9546, 0.9643]; large 0.5506. **The only
   scenario this design targets is `growmix`.**
2. **Main finding of this design (evidence-based):** the *free-side constant cost
   up to (but excluding) the flush* is measured-CLOSED. In a bounded no-flush
   window sefer is FASTER than mi (P448: growmix free-window 0.651144
   [0.570240, 0.743524]; `docs/perf/P448_SMALL_FREE_NO_FLUSH_RESULTS.md`, paired
   table), micro-edits of the free path are bounded at ≤ ~1.3 Ir/free against a
   ~6 Ir/free target (`docs/perf/P592_FREE_SIDE_CANDIDATES_NEGATIVE.md`), and the
   structural free-side rewrite is a measured NO-GO (P597 Stage 0:
   `docs/perf/P597_STAGE0_RESULTS.md`; card 160,
   `docs/perf/OPEN_ITEMS.md` item 160, Status block). What remains open and
   sanctioned by card 160's own reopen conditions is (i) the ALLOC-side cost
   driver `carve_block_with_refill` (~7,600–7,750 inclusive Ir/call) via the two
   Stage-1 differences the P597 prototype never built, and (ii) the constant
   per-run cost of the flush itself — the point where "free until flush" hands
   work back to the substrate.
3. **Proposed next lever (rank 1): `flush-mix` — an opt-in Cargo feature that
   batches the magazine's scattered overflow flush through one pass that
   resolves each run's root from the warm exact-base structures the free path
   already proved, instead of paying `flush_class_internal`'s generic per-run
   root lookup.** Mechanism and file:line in §3 (C1). Cheap pre-implementation
   check and the P608-format slot are specified in §4. No default change.

## 1. Predecessors: what was measured, what was ruled out, what remains

### 1.1 NO-GO levers and their "do not repeat" (all mandatory)

| Lever | What was measured | Number | Why NO-GO | Do not repeat |
|---|---|---|---|---|
| **P448** bounded no-flush free window (run `49462230842`) | free-only window with flush ablated, grow64 (16 frees) / growmix (416 frees), sefer vs mi | growmix free-window geomean 0.651144 [0.570240, 0.743525] — PARITY in the bounded window only; grow64 0.941942 [0.758984, 1.169004] — UNKNOWN (`docs/perf/P448_SMALL_FREE_NO_FLUSH_RESULTS.md`) | Not a NO-GO of a lever — a SCOPE result: it shows the free window itself is not where the full-scenario gap lives, and it does NOT explain P428's ~1.27/~1.40 symmetric-window residual | Do not present a bounded no-flush window as full-scenario evidence; do not re-run a flush-ablated window and call the result a lever verdict |
| **P592** free-side micro-edits (`docs/perf/P592_FREE_SIDE_CANDIDATES_NEGATIVE.md`, corrected 2026-12-16 in card 160) | counterfactual codegen estimation of two free-path micro-edits from committed raw Callgrind profiles | C1 (recycled-prefix `[MaybeUninit]`) ≈1.121 Ir/free growmix; C2 (drop redundant `cnt == TCACHE_CAP` conjunct) ≤0.125 grow64 / ≤0.111 growmix Ir/free — together < ~1.3 Ir/free vs the ~6 Ir/free target | An order of magnitude short; robust to plausible model error | Free-side micro-edits stay CLOSED; the only revisit trigger is a structural change of the free path (e.g. per `docs/perf/P597_FREE_DIRECT_DESIGN.md`) |
| **P597** `free-direct` Stage 0 prototype, FD-B and FD-A (run `49925483675`) | measurement-only prototype of free straight into the segment free list | FD-B +0.2 % to +164.0 % paired time over production (geomean `large` 1.0023 … `grow64` 2.6404); `no_go = True`; 0 of 7 scenarios with x/b upper < 1.00 (`docs/perf/P597_STAGE0_RESULTS.md`; card 160) | Callgrind attributes the loss to the ALLOC side: the scalar carve-with-refill path (`a_alloc` ~511 vs ~64 Ir/call through `carve_block_with_refill`) is always taken in the growth scenarios; Stage 1 that would change it was NOT built | (a) do not rebuild FD-A/FD-B as measured; (b) a workload that merely exercises the pending LIFO is NOT new evidence (`large` hits it 583/1,147 = 50.8 % and is NO-GO at 1.0023); (c) reopen ONLY via card 160's two conditions (§1.3) |
| Older levers inherited by `P597_FREE_DIRECT_DESIGN.md` §1 table row 6 | — | — | #275 trusting negatives, FLUSH_N sweep NO-GO (CLAUDE.md `0465c97`), `flush_magazine_class` merge NO-GO (`e530a9f`), P435 bank-first NO-GO + "do not begin physical block sorting", P419/P336 carve-first NO-GO, P327 prefetch, flush run sorting, dense per-heap summary array, fresh-carve lane; and **P335** direct-free lost 19–28 % in `wild`/`phase` (`docs/perf/P335_DIRECT_FREE_NO_GO.md`) | Each is confirmed in the cited artifacts; none may be used as a base for a new candidate without a structural difference |

### 1.2 What the merged P590/P591 commits claimed (COMMIT-MESSAGE CLAIMS, not independently re-verified facts)

All five are `perf(runtime)` commits merged 2026-12-15 (card 160 update; commit
messages read via `git show`; each commit reports LOCAL Callgrind Ir deltas only —
the paired wall-time slot at the time was undispatched; P608 later measured the
combined state):

- `ee7b7a72d` — same-segment magazine-half flush at the freed block's root
  (`flush_class_at_root`): claimed grow64 total Ir −6.56 %, growmix −0.15 %.
- `92f44f5e7` — div-free carve (`SizeClasses::div_block`, one `issue_fresh_run`):
  claimed grow64 −1.28 %, growmix −1.64 % Ir.
- `90a7f1708` — O(1) empty-directory summary + directory materialize at 4
  segments: claimed grow64 −4.72 % Ir, find_segment 313 → 98 Ir/call, D1 read
  misses −75.8 % on find_segment; activation probe: the summary answered
  1,037,203 of 1,048,576 discoveries.
- `a9b474fab` (P591) — flush run's segment root resolved from the exact-base bank
  before the hash (`SegmentTable::canonical_base_of_flush`): claimed growmix total
  Ir −3.5 %, `flush_class_internal` 827 → 680 Ir/call, `a_dealloc` 198.7 → 179.1
  Ir/free; "two per-block cold loads, BinTable head and live_count, remain".
- `1cad22649` — inline empty-refill fronts, refill closure frames dropped:
  claimed grow64 −3.46 %, growmix −1.64 % Ir.

**Statement, not fact-check:** these deltas are the commits' own local-Callgrind
claims; the only paired wall-clock evidence for the combined state is P608
(§0.1). This design does not re-verify them.

### 1.3 Where the constant free-until-flush cost sits NOW (code + committed profiles)

The own-thread small free path, production composition:

1. `GlobalAlloc::dealloc` — `src/global/sefer_alloc/global_alloc.rs:122`
   (`#[inline(always)]`) → `current_for_dealloc` → `HeapCore::dealloc`
   (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc.rs:160`,
   `#[inline(always)]`) → `dealloc_fast`
   (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:28`,
   `#[inline(always)]`).
2. Hot lane: class from the size seed (`dealloc_fast.rs:31-38`); ONE-entry memo
   compare (`:39-43`, `tier1_memo`); kind byte (`:53`); the magazine push
   (`:89-99`: `count`, `slots[i]`, state byte). Memo miss →
   `lane_second_chance` (`:115`, own_cache) → `lane_bank_chance` (`:147`, bank)
   → `lane_miss` (`:232`, routed chain). All three lanes share
   `free_magazine_full_fast` on a full magazine.
3. Full magazine: `free_magazine_full_fast`
   (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs:700`)
   → depot park, or the P590 same-segment half-flush
   (`free_magazine_half_at_root` `:731` → `flush_half_at_root` `:801` →
   `AllocCore::flush_class_at_root`,
   `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:572`,
   which runs `flush_run::<PROVEN=true>` with NO root lookup and NO per-block
   run-end test), or the generic `free_magazine_full`
   (`dealloc_own_base.rs:842`) whose overflow arm calls
   `flush_class_internal` (`alloc_core_small_magazine.rs:445`) with the
   memo→bank→hash root lookup per run (`canonical_base_of_flush`, `:526`).
4. `flush_run` (`:607`) per run: hoisted `BinTable` head load, per block
   `Node::write_next` + state-byte commit to FREE (`:713-728`), ONE `set_head`
   (`:745`), ONE batched `sub_live` (`:766`), optional decommit check (`:770`).

Committed profile evidence on what this costs now:

- **P592 cache-sim (scale 1, base `431515103` — BEFORE P591's bank-first lookup):
  growmix `flush_class_internal` self 1,766,336 DLmr; grow64 `Run::free` self
  16,777,217 DLmr — exactly one D1 read miss per free at the magazine root**
  (`docs/perf/P592_CALLGRIND_CACHESIM_RESULTS.md`, scale-1 tables; card 160
  P592 bullet). Simulated misses are not time and the base predates P591 —
  cited as the only committed cache-level attribution of the free/flush path.
- **P448's per-function window table**: within the no-flush free window the
  largest self-Ir row (`Run::free`) is IDENTICAL between sefer and mi
  (growmix 20384 vs 20384); the arm difference sits in the dispatch/accept
  layers (`docs/perf/P448_SMALL_FREE_NO_FLUSH_RESULTS.md`, Callgrind section).
- **Card 160 (P591 update)**: after P591 the growmix flush residual is "two
  cold loads per block: `BinTable` head (base+0x1400) and header `live_count`
  (base+0x14)" (`docs/perf/OPEN_ITEMS.md` item 160; header offsets pinned in
  `segment_header_layout.rs` / `layout_asserts.rs:22-41` per
  `P597_FREE_DIRECT_DESIGN.md` §1 fact 4).

**Synthesis:** the free window to the flush is at parity or better than mi
(P448); free-side micro-edits are ≤ ~1.3 Ir/free (P592); the structural rewrite
lost everywhere (P597). The residual "constant cost of free until flush" that
can still be attacked WITHOUT repeating a NO-GO is therefore (a) the flush's own
per-run/per-block substrate commit in the SCATTERED shape (growmix: eight blocks
in eight segments — `a9b474fab`'s own commit message), and (b) the ALLOC-side
`carve_block_with_refill` driver that card 160 explicitly keeps open. This
design ranks candidates accordingly.

## 2. Facts checked for this document

| # | Statement | Checked against | Result |
|---|---|---|---|
| 1 | The (e) inline audit: `GlobalAlloc::dealloc` → `HeapCore::dealloc` → `dealloc_fast` are all hot-inlined; no `#[cold]`/`#[inline(never)]` on the memo-hit path | `src/global/sefer_alloc/global_alloc.rs:122` (`#[inline(always)]`), `heap_core/free/dealloc.rs:160` (`#[inline(always)]`), `heap_core/free/dealloc_fast.rs:26` (`#[inline(always)]`); `#[cold]` only on `lane_second_chance`/`lane_bank_chance`/`lane_miss` (`dealloc_fast.rs:112,145,230`) and the magazine-full tails (`dealloc_own_base.rs:457,627,698,729,842`) | CONFIRMED in code: the inline-boundary candidate (e) has NO remaining lever; the cold markers are exactly on the cold exits, which is the desired shape |
| 2 | (d) PerClass cache-line layout was already fixed | `5df56d3` `fix(perf): PerClass gains #[repr(C)]` — count declared first, slots last; verified in code at `crates/core/sefer-registry/src/registry/heap_core/state/tcache.rs:238-315` (`#[repr(C)]`, declaration order comments) | CONFIRMED: done; the residual is that `TCACHE_CAP = 16` 8-byte slots (`state/tcache.rs:65`) span TWO cache lines regardless of field order — any further change is a capacity change (see §3 C4 why-not) |
| 3 | (c) extra atomics/ghost checks on the hot free | hot lane reads/writes: memo compare, kind byte, state byte, `slots[i]`, `count` (`dealloc_fast.rs:28-99`); the only atomics on the path are `#[cfg(feature = "bench-internals")]` counters (`note_tier1_hit`, `:79-80`) — compiled out in production; P592 bounded all remaining micro-trims at < ~1.3 Ir/free | CONFIRMED CLOSED: no measurable atomic/ghost cost exists in production; candidate class (c) is rejected |
| 4 | (b) batching/lazy flush at the magazine threshold | `TCACHE_CAP = 16` (`state/tcache.rs:65`), `FLUSH_N = 8` (`state/tcache.rs:153` per P597 §2.1), `FREE_PARK_CAP` byte-budget per class (R1-01/D3, `dealloc_own_base.rs:554` region); FLUSH_N sweep NO-GO (`0465c97`), depot park (B4/G1-K7) already parks the whole magazine when it can | The width axis is NO-GO'd; the budget axis is a memory trade (the D3 gap) — rejected as a default, kept only as C4's flag-shaped residual, ranked last |
| 5 | (a) what remains direct-path-wise after P590's `flush_class_at_root` | `flush_class_at_root` covers ONLY the all-same-segment half (`flush_half_at_root`'s one-OR spread test, `dealloc_own_base.rs:812-820`); any scattered half takes the generic `flush_class_internal` with per-run root lookup | CONFIRMED: the all-or-nothing spread test is the concrete remaining seam (C1/C2 below) |
| 6 | growmix's flush shape is scattered | `a9b474fab` commit message: "G1 growmix: eight blocks in eight segments" | CONFIRMED (commit message, not a new measurement): the same-segment fast path rarely fires in growmix — this bounds what C1-style same-segment levers can win there and motivates C2 |

## 3. Candidates (ranked; every effect figure is a HYPOTHESIS, not measured)

### C1 (rank 1) — `flush-mix`: warm-root batched overflow flush

- **Mechanism.** In the generic overflow arm of `free_magazine_full`
  (`dealloc_own_base.rs:842`, `flush_class_internal!` macro invocation on
  `slots[0..FLUSH_N]`), the batch is handed to `flush_class_internal`
  (`alloc_core_small_magazine.rs:445`), which re-resolves each run's canonical
  root via `canonical_base_of_flush` (`:526`, memo → bank → hash). The free
  path, however, ALREADY holds a proven root for the freed block, and the P591
  bank (`tier1_bank_probe_arm`, `dealloc_fast.rs:147` path) holds exact bases
  for recently seen segments. `flush-mix` adds an opt-in entry point next to
  `flush_class_at_root` that takes the caller's proven root plus the batch,
  resolves each slot's segment through the SAME memo/bank chain (hash only on
  double miss), and groups runs WITHOUT physically reordering the slot array
  (index partition, order-preserving; the array's slot order is not observable
  semantics — the magazine model tests pin only membership and count).
- **Why it is not a NO-GO repeat.** Not P335/P597 (magazine kept, alloc side
  untouched); not P435 physical block sorting (no reorder, single pass over 8
  pointers); not the P592 micro-edits (structural entry point, not an
  instruction shave); not the FLUSH_N sweep (batch width unchanged at 8).
- **Prediction (ESTIMATE).** growmix: the P591 commit claims
  `flush_class_internal` 680 Ir/call after the bank; eliminating the residual
  hash tail and run-splitting overhead plausibly saves ~20–60 Ir per overflow
  flush event; with `free_magazine_full_fast` entered on ~11 % of growmix frees
  (162,183 / 1,460,193, `P592_CALLGRIND_CACHESIM_RESULTS.md`), that is ~2–7
  Ir/free scenario-wide — a hypothesis an order of magnitude above the P592
  micro-edit ceiling, but far below the ~30 Ir/free the full 1.09 → 1.00
  growmix move would need. Honest expectation: narrows, does not close.
- **Risk.** Low: flush effects (link, state byte, set_head, sub_live, decommit)
  are `flush_run`'s, unchanged; the only new logic is root resolution order and
  an index partition. Memory-neutral (no new buffering). Other scenarios:
  `grow64`/`wild`/`phase` take the same-segment fast path already
  (`free_magazine_half_at_root`) and see this only on scattered halves.
- **Flag.** Opt-in Cargo feature `flush-mix`, NOT in `production`; default
  unchanged pending an owner decision.
- **Falsification.** A bench-internals Callgrind Ir diff on the existing
  growmix example (§4.1) showing < 5 Ir saved per overflow flush event, or any
  Ir regression in wild/phase, kills the candidate before any slot is spent.

### C2 (rank 2) — the sanctioned ALLOC-side lever (card 160 reopen condition 1)

- **Mechanism.** Byte-budgeted carve batch `refill_n_for_class(block_size) − 1`
  (64 KiB budget) and/or the bounded Large-probe — the two Stage-1 differences
  `P597_FREE_DIRECT_DESIGN.md` §3.5 steps 5 and 3 defines and Stage 0 never
  built; aimed at the measured driver `carve_block_with_refill`
  (~7,600–7,750 inclusive Ir/call, card 160).
- **Why it is not a repeat.** It is literally card 160's own reopen condition
  (1); the NO-GO'd prototype is Stage 0, and this is the pre-registered Stage 1
  with a design-plus-evidence gate (code reading/estimate or a bench-internals
  Ir probe) BEFORE any build.
- **Prediction (ESTIMATE).** Unknown by construction — the gate exists because
  the estimate is not trusted; card 160 demands evidence that it "plausibly
  cuts" the driver before Stage 1.
- **Risk.** Higher than C1 (touches refill/carve allocation sizing → memory
  shape of a growing heap; the R1-01 free-side byte budget must not be
  re-opened on the alloc side either). Default: NO; would ship under a flag and
  only after its own gate.
- **Falsification.** A bench-internals Ir probe of `carve_block_with_refill`
  with the budgeted batch that shows < ~500 Ir/call saved (i.e. the carve cost
  does not scale down with batch size) refutes the reopen.
- **Note.** This is NOT a "free until flush" lever; it is listed because the
  measured evidence (P448 window parity + P597 attribution) says the remaining
  growmix gap is not free-window cost, and a design that pretended otherwise
  would repeat the R26-4/R30-8/entry-point/regime meta-pattern of measuring the
  wrong layer.

### C3 (rank 3) — same-segment MAJORITY half-flush (partial spread)

- **Mechanism.** `flush_half_at_root` (`dealloc_own_base.rs:801-840`) is
  all-or-nothing: one OR over the half, and if ANY slot leaves `root`'s segment
  the whole half goes generic. C3 flushes the same-segment SUBSET at `root` via
  the existing `flush_class_at_root` and hands only the remainder to
  `flush_class_internal`.
- **Why it is weaker than C1 (and likely a why-not).** Its win is bounded by
  how often the half is MOSTLY same-segment; the committed evidence says
  growmix's shape is "eight blocks in eight segments" (`a9b474fab` message),
  i.e. runs of size 1 — the partition scan then ADDS Ir with zero flush
  savings. It plausibly helps only grow64-like shapes, which are already at
  0.9845 vs mi (P608). 
- **Prediction (ESTIMATE).** growmix ≈ 0 to negative; no scenario needs it.
- **Flag.** Would be opt-in; NOT recommended to build.
- **Falsification.** Already refuted for growmix by the committed shape
  evidence above; a counter would be a profile showing majority-same-segment
  halves in growmix, which no committed artifact shows.

### C4 (rank 4) — larger magazine byte budget for tiny classes (lazy flush)

- **Mechanism.** Raise `FREE_PARK_CAP` for the smallest classes under a flag,
  deferring flushes and amortizing per-run flush overhead over more blocks.
- **Why-not / why last.** This re-opens the D3 byte-budget gap that R1-01
  closed (`dealloc_own_base.rs:554` region comments), it is adjacent to the
  NO-GO'd FLUSH_N width sweep (`0465c97`), and it trades RSS for time — with
  P608's growmix dual peak-RSS ratio already at 1.0556 vs mi (+64.6 MiB delta,
  `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md`), any RSS-positive lever is
  hostile to the owner's memory rule. Kept in the list only so its rejection is
  on record.

### Rejected idea classes (one line each)

- **(c) atomics/ghost-check trimming on hot free:** no production atomics exist
  on the memo-hit lane (`dealloc_fast.rs:28-99`; counters are
  `bench-internals`-only) and P592 bounded the whole class at < ~1.3 Ir/free — closed.
- **(e) inlining the `GlobalAlloc::dealloc` boundary:** already
  `#[inline(always)]` at all three hops (`global_alloc.rs:122`, `dealloc.rs:160`,
  `dealloc_fast.rs:26`) — no lever remains.
- **(d) further PerClass cache-line work:** `#[repr(C)]` landed (`5df56d3`);
  the two-line span is a `TCACHE_CAP = 16` capacity fact, and changing capacity
  is C4's rejected axis.
- **(b) as a width change:** FLUSH_N sweep NO-GO (`0465c97`); depot park
  already covers the parkable cases (`free_magazine_full_fast`,
  `dealloc_own_base.rs:700-727`).
- **Memo widening / multi-entry memo** (considered, unranked): the single-entry
  memo compare is `dealloc_fast.rs:39-43`; widening it changes the hottest
  cache line of the whole allocator for a shape benefit only P592-class
  estimation could bound, and P448 shows the free window is already at parity —
  rejected as cost-without-evidence, revisit only if C2's alloc-side probe
  shifts the gap attribution back to the free window.

## 4. Measurement proposal for C1 (`flush-mix`)

### 4.1 Cheap pre-implementation check (plan only — NO runs authorized by this document)

1. Build a `bench-internals` diagnostic variant (feature-gated, no runtime
   change) that routes `free_magazine_full`'s overflow arm through the C1 entry
   point, plus a read-only counter pair (C1-partition events, C1 hash
   double-miss events) following the existing `flush_ablate` pattern
   (`crate::registry::heap_core::diag::flush_ablate`, referenced at
   `dealloc_own_base.rs:826-830`).
2. Run the EXISTING growmix Callgrind example under iai/callgrind (the
   `examples/g1_wild_judge` growmix scenario infrastructure used by P426/P448 —
   judge `a_dealloc` shims, `SeferAlloc` via direct G1 judge call paths, no
   `#[global_allocator]`), base vs C1, same seed/scale.
3. Accept only if: (i) per-event saving ≥ ~20 Ir on `flush_class_internal`
   successor frames; (ii) no Ir regression in wild/phase profiles; (iii) the
   R30-8 path-activation oracle: the counter pair must show the C1 path actually
   executed (partition events > 0, matching the expected overflow-flush event
   count) — a repeat of the R29-16 "measured the recycled path under the virgin
   label" defect is exactly what this oracle prevents; (iv) R26-4 config
   evidence: the arm asserts the feature is resolved ON in the C1 build and OFF
   in the base build (feature presence is compile-time here, so a resolved-value
   read-back is replaced by a build-identity assert + the counter pair, stated
   explicitly because the R26-4 rule demands per-arm config evidence and a
   compile-time feature has no runtime resolved value to read).
4. Layer statement (entry-point rule): the probe measures at the
   `SeferAlloc`/judge layer with the full `HeapCore::dealloc` chain intact —
   the layer the promotion decision applies to; a sub-`HeapCore` microbench is
   NOT acceptable evidence (R30-3 precedent).

### 4.2 Slot (only if §4.1 passes)

- Format of P608 (`docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_DESIGN.md` /
  `..._RESULTS.md`): ONE CI job, ONE VM, seven G1 scenarios, 7 rounds × ABBA
  blocks (mi/sys) × 4 records, seed 1, scale 1; fail-closed digest verifying the
  archive manifest before printing; generated tables only, no hand-transcribed
  numbers; raw per-sample data + summary CSV + checked derive script per the
  CLAUDE.md derive rule; raw logs committed alongside per the raw-log policy.
- Arms: `sefer` production default (unchanged), `sefer+C1` (flag build), `mi`.
- Scenarios: growmix (target), wild/phase/regrow (no-regression guards),
  grow1k/large (controls); grow64 informational (P608 already 0.9845).
- Criteria BEFORE data: time — owner's rule form: upper bound of the 95%
  interval sefer/mi ≤ 1.10 for growmix, and no-regression (upper bound not
  worse than P608's own bound beyond noise) for wild/phase/regrow; explicitly
  restating the caveat that the slot estimator (Student-t df=6 on per-round
  block-mean log ratios) is NOT the owner's pairwise 95% interval — same
  caveat as P608, unresolved by this design. Memory — owner's dual rule vs
  `mi` AND `sys` (median peak-RSS ratio > 1.10 AND delta > 64 MiB = breach);
  C1 is predicted memory-neutral, so any breach is a NO-GO regardless of time.
- Oracles: R30-8 — C1 partition/hash-miss counters hard-asserted per arm
  (activation ≥ the expected overflow event count; zero in the default arm);
  R26-4 — per-arm feature-config evidence as §4.1.4.
- Size: one slot; a second only if the first is inconclusive on growmix alone.
- NOT measured: any default flip; alloc-side costs (C2 has its own gate);
  foreign-free routing; multi-threaded scenarios (G1 is single-threaded
  workloads); wall-clock on any machine other than the slot's.

## 5. What this document does NOT do

No code, no build, no run, no dispatch, no default change, no edits to
`docs/perf/OPEN_ITEMS.md`, `CHANGELOG.md`, or any Cargo/CI file. C1 ships (if
ever) under a flag; the default decision belongs to the owner after slot data.
