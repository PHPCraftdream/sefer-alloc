# P428 — Symmetric Free-Order-Fold Window Diagnostic (design; measurement
# tooling/documents half of task #413)

Status: **DESIGN + MANUAL-ONLY SLOT DRAFT + REDUCER/SELFTEST/SHELL EMULATOR —
NOTHING MEASURED, NOTHING DISPATCHED.** No threshold is reported as reached
anywhere in this document; every number from prior campaigns is historical
context from committed docs. This file, the slot draft
`docs/perf/p428/p428_slot.yml`, the reducer/helpers
`docs/perf/p428/p428_slot_tools.py`, and the cargo-free shell emulator
`docs/perf/p428/p428_shell_emulate.sh` are the measurement tooling/documents
half of task #413 in this worktree. The allocator/judge code half is NOT a
future or separate landing: the first pass has ALREADY landed it in this
worktree as UNCOMMITTED working-tree changes (`flush_ablate.rs`,
`slow_path_diag.rs`, `scenarios.rs`, `flush_ablate_diag.rs`,
`tests/p461_flush_ablation.rs`, plus the new shared classifier
`examples/_shared/p428_fold_env.rs` — see `git status`); this document
READS that in-tree code and does NOT modify it further. Any review tables
are owned separately.

Related: P427 flush-route ablation
(`docs/perf/P427_FLUSH_ABLATION_DESIGN.md`, slot
`docs/perf/p427/p427_slot.yml`, reducer `docs/perf/p427/p427_slot_tools.py`),
P426 one-window Callgrind confirmation
(`docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_DESIGN.md`), P461 ablation
implementation (`crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs`,
`examples/g1_wild_judge/slow_path_diag.rs`), P421 phase diagnostic.

## 1. Question

P427's preregistered family was **ON/mi**: sefer with the whole flush route
diverted out of the marker window, against mi. That comparison carries an
asymmetry the ablation itself cannot remove: the judge-side diagnostic work
inside the marker window was not identical across arms — the free-order
digest TLS recording (`flush_diag_record_free_size`) previously armed only on
the Sefer arms. P428 asks: **with the free-order fold made symmetric across
ALL arms, does the P427 verdict change?** The landed P428 code (extracted
into `examples/g1_wild_judge/p428_targeted.rs` + `window_split.rs`, with
`slow_path_diag.rs` re-exporting the window helpers and `enabled.rs`
delegating the target growmix setup) makes the fold symmetric, and
this task's slot measures BOTH fold states:

- **Emission scope (exact):** the root `free_order_fold` object is emitted
  ONLY for the two targeted scenarios `grow64` and `growmix` — the emission
  gate is `callgrind_free_gate() && scenario ∈ {grow64, growmix}`
  (`examples/g1_wild_judge/enabled.rs:764-765`, same gate at `:747`), and
  those are the ONLY scenarios with marker windows at all
  (`callgrind_free_grow64_interval`, `scenarios.rs:108`;
  `callgrind_free_growmix_interval`, `scenarios.rs:298`; the fold recording
  call `flush_diag_record_free_size` exists at exactly two callsites,
  `scenarios.rs:142` and `scenarios.rs:393`, both inside the fold-ON
  branch of those marker bodies — the fold-OFF branches contain no such
  call). That coverage suffices because `free_order_fold` describes the
  MARKER window (`free_window_ns`), which only these two scenarios open:
  every other scenario has no marker window, hence no window to fold into
  and no `free_window_ns` to compare — an emission there would be an empty
  object, not extra coverage.
- **F0 — fold OFF** (`WJ_FREE_ORDER_FOLD=0` explicit): the targeted
grow64/growmix marker bodies use a DISTINCT no-fold free loop —
`run.free` only, with NO per-free fold-helper/counter call at all
(`flush_diag_record_free_size` is never invoked on F0 targeted arms; there
is no per-free fast TLS read either — the fold decision is resolved ONCE,
OUTSIDE the outer timer and marker, and the loop BODY choice follows it).
The root `free_order_fold` object still reports
`{"mode":"off","free_op_count":null,
"free_order_fingerprint":null}` on every arm (emitted at window close,
outside the interval). **F0 is the PRIMARY series** —
  its ON/mi family is the only one the preregistered decision rule evaluates.
- **F1 — fold ON** (`WJ_FREE_ORDER_FOLD=1` explicit): every arm (including
  `mi`) runs the fold loop — identical per-free `run.free` +
  `flush_diag_record_free_size(s)` on all arms, symmetric inside the marker
  window; the
  fold values are real. **F1 is the equivalent-work cost family** — reported
  descriptively with no threshold, alongside the F1/F0 paired cost families.

Plus the inherited P427 series: 20 clean sefer/mi full-scenario pairs and
P427-style Callgrind OFF/ON cells (2 reps per label, scale 0.125, fold OFF —
the fold must not perturb the instruction-count cells).

## 2. What the P428 code does (landed in the working tree; read here, not
modified further)

Verified in this tree (all citations are the CURRENT working tree, i.e. base
+ the landed #413 code-half diff):

- Env `WJ_FREE_ORDER_FOLD` is settled ONCE at judge startup by
  `free_order_fold_startup` (`examples/g1_wild_judge/slow_path_diag.rs:722`),
  called from `flush_ablate_startup` (`:517`, itself called from
  `examples/g1_wild_judge/enabled.rs:171-172` under `callgrind_free_gate()`,
  strictly BEFORE the first workload allocation). Invalid values fail closed
  (exit 2) BEFORE any measurement. The pure classifier is
  `classify_free_order_fold_env`
  (`examples/_shared/p428_fold_env.rs:21`) — a judge-side `include!`
  (`slow_path_diag.rs:708-709`) shared verbatim with the parsing-oracle test
  `tests/p461_flush_ablation.rs`. The allocator NEVER reads this env (it has
  no classifier and no env hook — the only allocator-side env is
  `WJ_FLUSH_ABLATE`).
  Scope: judge process only; every clean production build never reads the env
  (the whole P428 block is `bench-internals`-cfg'd and the startup call is
  diagnostic-gated), and the clean build's JSON/path surface is unchanged.
- The fold window rides the flush-ablation marker window — SINGLE SOURCE OF
  TRUTH for the window lifecycle: `flush_ablate_begin`
  (`slow_path_diag.rs:544`) opens/resets it for EVERY arm (including
  `mi`/`sys`) before its own early return; `flush_ablation_json`
  (`:811`) closes it exactly once per window (`:817` calls
  `free_order_fold_json`) and appends the root fragment
  `"free_window_ns":…,"flush_ablation":{…},"free_order_fold":{…}` for EVERY
  arm — `enabled.rs:764-765` wires the fragment into the root JSON under the
  diagnostic gate. There is no second, independent fold window.
- Recording: `flush_diag_record_free_size` (`slow_path_diag.rs:633`) is
  called from the FOLD-ON branch of the targeted marker free loops
  (`callgrind_free_grow64_interval`, `scenarios.rs:108`;
  `callgrind_free_growmix_interval`, `scenarios.rs:298` → `free_all_body`)
  on every arm. The fold decision (`free_order_fold_enabled`,
  `slow_path_diag.rs:751`) is resolved ONCE — `enabled.rs:229` grow64 /
  `p428_targeted.rs:82` growmix — OUTSIDE the outer timer and the marker,
  and each marker body is a pre-branch pair of loops: F0 keeps a DISTINCT
  no-fold free loop (`run.free` only — no fold helper/counter call at all,
  not even a per-free TLS flag read); F1 keeps `run.free` +
  `flush_diag_record_free_size` per free. Both branches read the timing
  clock fresh IMMEDIATELY before their loop, so the branch choice itself is
  never inside the timed window. Loop selection is `bench-internals`-gated;
  non-benchmark builds compile a plain `run.free` loop only. Fold ON folds
  the requested free size into the FNV-1a digest over sizes only
  (no pointers — ASLR differs across runs).
- `buffer_bytes` (P428): the arm-time ablation buffer's exact byte size,
  `capacity * size_of::<AblateEntry>()` (16 bytes/entry: `u16 class + bool
  batch_end + *mut u8 ptr`, `flush_ablate.rs:77-81`), read right AFTER
  arming outside the measured interval (`flush_ablate.rs:251` getter;
  captured into `BUFFER_BYTES`, `slow_path_diag.rs:503`, by
  `flush_ablate_begin`) and emitted in the Sefer `flush_ablation` object
  (`slow_path_diag.rs:902-907`). The fold values are NOT duplicated there —
  the root `free_order_fold` object is their single source.
- Capacity: judge passes `v.len() + FLUSH_ABLATE_CAP_SLACK`
  (`enabled.rs:346-350`; `slow_path_diag.rs:473`, slack = 1024, rationale in
  P427 design §4.1), so with `free_op_count = ops/2` marker frees the ON
  buffer is exactly `(ops/2 + 1024) * 16` bytes — the reducer checks this
  from ROOT ops.
- **`flush_ablation` key set (landed)**: the P461 route set MINUS
  `free_op_count`/`free_order_fingerprint` PLUS `buffer_bytes` — the root
  `free_order_fold` object is the SOLE source of the logical-free fields;
  the reducer enforces exactly this set (fail closed on a residual old fold
  field).
- **Root JSON wiring is LANDED** — `free_order_fold` (every arm) and
  `buffer_bytes` (Sefer only) are emitted today; this is NOT an open
  dependency. Clean builds keep the whole surface folded out (no new keys).

- **Gated ID allocation (final implementation):** the parallel ID vectors
  are allocated ONLY when BOTH the `bench-internals` feature AND the
  runtime `callgrind_free_gate()` are true (`p428_targeted::target_ids`,
  `p428_targeted.rs:20`); untargeted `bench-internals` builds and every
  clean build pass `None` and never allocate the 64 MiB ID array. The
  digest is still emitted on every targeted record via `order_id_digest`
  (§4.1) — gate-false targeted builds simply never reach the targeted
  marker path.

### 2.1 Env value semantics — REQUIRED absent-ON rule: IMPLEMENTED

The required semantics are `WJ_FREE_ORDER_FOLD` absent = fold ON (symmetric
fold active on all arms), `0` = OFF, `1` = ON, any other value INVALID /
fail-closed (exit 2 before any measurement). The CURRENT in-tree classifier
matches this exactly: `classify_free_order_fold_env`
(`examples/_shared/p428_fold_env.rs:21-30`) maps `None` → `1` (ON), exactly
`0` → `0` (OFF), exactly `1` → `1` (ON), anything else (including
non-Unicode bytes, which is why the judge reads `var_os`,
  `slow_path_diag.rs:727`) → `2` (INVALID → `thp_die`,
  `slow_path_diag.rs:728-730`). There is NO remaining code-side divergence
here; the earlier "None → OFF" draft state was superseded by the landed
first-pass diff. The P428 slot passes the env explicitly anyway (`0` for F0,
`1` for F1) and the reducer validates `free_order_fold.mode` per series from
the record, never from the env. This task still does not edit judge source
beyond the already-landed working-tree diff.

## 3. Full enumerated inventory of P427 in-window arm-specific work
(marker body between `callgrind_free_growmix_interval` /
`callgrind_free_grow64_interval` entry and the P421 end boundary), with real
source path:lines — what is arm-specific (NOT symmetric), what became
symmetric in P428, and what stays symmetric

"In-window" = inside the timed marker body (`free_window_ns`); the P421
boundary hooks, counter snapshots, replay and JSON work are OUTSIDE the
interval (`slow_path_diag.rs:581-601`; `enabled.rs:343-373`).

1. **Real flush route (OFF) / diverted route (ON) — SEFER-ONLY, asymmetric
   by construction; ablated in the ON arm.**
   - Callers inside the window: `flush_class` →
     `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:426`
     (entry `:429` calls `flush_class_internal`, `:445`), per-block flush
     work `flush_run` `:570`, empty-segment decision
     `release_or_pool_empty_segment`
     `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs`
     (applied by the owner; see the pool impl file).
   - Allocator ablation intercepts at EXACTLY TWO callsites, both in
     `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs`
     (each `bench-internals`-gated, compiled out of clean builds):
     a) single evicted-block flush — `ablate_active()` &&
        `divert(c, from_ref(&evicted), self)` `:784-790`; if not diverted,
        `record_real_flush(c, 1)` `:794` then the real flush;
     b) magazine half-flush (`FLUSH_N` batch) — `ablate_active()` &&
        `divert(c, slots[0..FLUSH_N], self)` `:877-883`; if not diverted,
        `record_real_flush(c, FLUSH_N)` `:887` then the real
        `flush_class_internal`.
   - Real-vs-divert route: `ablate_active` is a TLS flag read
     (`flush_ablate.rs:278-280`); `divert` copies the batch into the arm-time
     buffer (overflow fails closed → real in-place flush + counted overflow);
     `record_real_flush` (`flush_ablate.rs:438-455`) counts the real call and
     folds it into the window fingerprint. `mi` runs NO Sefer route at all —
     this whole item is the arm-specific residual that the ON arm removes
     from the timed window but which has NO mi-side counterpart:
     **allocator-specific mechanisms are NOT equivalently symmetric between
     sefer and mi** (different allocator internals entirely; that difference
     is exactly what the window isolates). The real flush/divert routes are
     Sefer-only and have NO mi counterpart; their NET in-window cost relative
     to mi is therefore UNKNOWN (the allocator mechanisms differ, so neither
     the presence of these routes nor the flush work they replace can be
     projected onto a mi equivalent).
2. **Free-order fold recording — made SYMMETRIC by P428 (landed).**
   Before P428 the flag armed only on sefer; P428 opens/resets the fold
   window for EVERY arm (`flush_ablate_begin` → `free_order_fold_begin`,
   `slow_path_diag.rs:544,750`) so the recording decision is the
   process-once env mode, not the arm. The targeted marker bodies pre-branch
   the free loops on this resolved flag: fold OFF keeps a DISTINCT no-fold
   free loop with NO per-free fold helper/counter call (no fast TLS read
   either). Fold ON: FNV-1a over 8 size bytes + count bump
   per free (symmetric, real cost on all arms — the F1 equivalent-work
   family).
3. **Marker bodies — symmetric by construction (same workload code on all
   arms):** `callgrind_free_grow64_interval` (`scenarios.rs:108`, WJ_ORDER
   oracle read inside — identical on all arms, env off in timed runs) and
   `callgrind_free_growmix_interval` (`scenarios.rs:298`). The actual
   alloc/free work differs by allocator (item 1), the scenario code does not.
4. **P421 phase-diag boundary marks — symmetric (bool gate, all arms):**
   `mark_post_last_allocation` (`scenarios.rs:141-143`), growmix marks, and
   `mark_free_complete` runs as the FIRST action after the marker returns
   (`enabled.rs:361-363`, outside the interval).
5. **Counter snapshots — symmetric placement, sefer-only content:**
   `free_interval_begin/end` (`enabled.rs:344,367`) bracket the marker
   OUTSIDE the interval on every arm; the Sefer-only counters read null on
   `mi`. No in-window cost.
6. **Ablation arming/diag-window open — OUTSIDE the interval on sefer
   (`flush_ablate_begin` before the timer); mi pays only the fold-begin
   (symmetric since P428) and no Sefer TLS work.** The arm-time buffer
   allocation + page touch are strictly before the timer
   (`flush_ablate.rs:297-318` region).

### 3.1 Additional in-window items (shared per-free path, both arms)

7. **`Run::free` shared per-free harness work — SYMMETRIC by construction
   (same code on every arm), in-window per marker free:**
   `examples/g1_wild_judge/run.rs:58-73`. First-byte read
   `run.rs:60` (`unsafe { p.read() }`: every freed block's state byte is
   summed into the checksum — one dependent load per free, all arms);
   optional split/prof timers `run.rs:61-62,68-71` (active only when the
   split/prof diagnostics are on — inactive in the timed P428 cells, and
   symmetric anyway); segment/allocator dispatch `run.rs:63-66`
   (`seg.on_free` then `a_dealloc` — the dispatch itself is symmetric, what
   it reaches is item 1); accounting `run.rs:72-73` (`ops += 1`,
   `live -= size`) plus the checksum add at `:60`. All of this is identical
   code on sefer and `mi` — symmetrizable (already symmetric); its COST can
   differ only indirectly via allocator-side cache/TLB effects, which is
   exactly the quantity the window isolates (residual, sign UNKNOWN — no
   aggregate sign asserted).
8. **growmix marker body — symmetric by construction:**
   `callgrind_free_growmix_interval` (`scenarios.rs:298`) shuffles
   (`:233`) and runs `free_all_body` (`scenarios.rs:350`):
   `sample_smaps`, teardown flag, then the P467 pre-branched free loops —
   the fresh `Instant`/stage clock read is taken INSIDE each branch
   immediately before its loop, so `free_only_ns` excludes the branch test
   itself: fold-ON loop `run.free` + the P428 fold record per free, fold-OFF
   loop `run.free` only (no fold call). Same shape on every arm; the only arm-dependent
   content is item 1 inside `run.free` and the smaps cost (item 9).
9. **`smaps` sampling cost inside the marker — COMMON to both arms but
   placement/cost sensitive (residual, sign UNKNOWN):** both marker bodies
   call `sample_smaps` INSIDE the timed window (`scenarios.rs:129` grow64,
   `scenarios.rs:368` growmix), which calls `smaps::sample`
   (`examples/g1_wild_judge/smaps.rs:135`): with `G1_SMAPS_SNAPSHOT=1` it
   parses the full `/proc/self/smaps` (`smaps.rs:55`, heavy, scales with
   resident VMA count); without capture it reads `/proc/self/smaps_rollup`
   once (`smaps.rs:133-134`) — still an in-window syscall/parse on EVERY
   arm. The CALL is identical on all arms (symmetric placement), but the
   PRICE of an identical call is NOT guaranteed equal: it can depend on VMA
   count/map placement/size, and the ON arm's arm-time buffer is already
   touched (mapped before the timer), so an equal call does NOT guarantee an
   equal cost across arms. The pre-registration amendment (§6.0, B1) moves
   the primary metric to `free_only_ns`, which REMOVES this sampling (and
   the shuffle bookkeeping) from the primary measurement; the sampling
   remains as a separate descriptive family only.
10. **Sefer-only fast-lane/R1-01 counters — SEFER-ONLY, residual, overstates
    Sefer (small, additive):** under `bench-internals`, Sefer-side frees
    bump Relaxed atomics on the fast-lane routes:
    `note_tier1_hit` (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:88`),
    `note_lane_second_chance` (`dealloc_fast.rs:199`), and the R1-01
    cap-route free counter `R1_01_CAP_ROUTE_FREES.fetch_add`
    (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs:848-849`).
    `mi` has no such routes and pays nothing; in diagnostic builds these
    add a small strictly-nonnegative cost to sefer's in-window frees only —
    per-item sign: overstates Sefer. These are diag-build-only; clean
    builds compile them out entirely.
11. **ON-buffer recording and divert/record bookkeeping — SEFER-ONLY,
    residual (this is item 1's bookkeeping half):**
    `dealloc_own_base.rs:784-794` (evicted-block flush: `ablate_active()`
    + `divert` `:784-790`; else `record_real_flush(c, 1)` `:794`) and
    `:877-887` (magazine half-flush: `ablate_active()` + `divert`
    `:877-883`; else `record_real_flush(c, FLUSH_N)` `:887`).
    `ablate_active` is a TLS flag read (`flush_ablate.rs:278-280`), paid on
    BOTH ablation modes on sefer; `divert` (`flush_ablate.rs:370`) copies
    the batch into the arm-time ON buffer; `record_real_flush`
    (`flush_ablate.rs:438-455`) counts the real call and folds it into the
    window fingerprint. The measured mechanism is one-sided diag-build
    overhead on Sefer: `ablate_active()`/`record_real_flush` and the
    diagnostic TLS/counter/fingerprint bookkeeping exist only on sefer's
    side, so that bookkeeping itself biases Sefer upward. ON `divert`'s
    bounded copy, however, REPLACES the real flush in-window; copy-vs-flush
    substitution is a trade, not an addition, so the NET sign of the ON arm
    relative to the OFF arm (and to mi) is UNKNOWN without measurement. OFF
    adds the bookkeeping to real flush work (sefer-upward, one-sided). All
    sefer-only (`mi` never enters these routes). Buffer recording at
    arming (`dbg_flush_ablation_buffer_bytes`, `flush_ablate.rs:251` getter,
    captured `slow_path_diag.rs:565-569`) is OUTSIDE the interval.

Residual asymmetry after P428: items 1 and 11 are intrinsically sefer-only;
items 7-9 are symmetric in code but their absolute cost can still differ
across arms (allocator-side cache/TLB effects, VMA-count-dependent smaps
parses), and item 10 strictly adds diag-build cost to sefer only. Per-item
signs are stated above; because items 7-9 have unknown cross-arm cost and
the families mix directions, **NO aggregate-bias sign is asserted for the
window families** — this is why a pass is headroom only and route divergence
drives UNKNOWN (§6).

### 3.2 Inventory amendment: real-flush TLS counters and the diagnostic bank
probe/classification INSIDE the real flush (A3/A4)

The §3 inventory is amended with two items that execute inside the REAL
flush route (i.e. inside the marker window on OFF/real-flush arms), not just
at snapshot boundaries:

12. **`with_flush_lookup` TLS counters — SEFER-ONLY, residual; per-item
    sign: overstates Sefer (small, additive):** the real flush path carries
    the `with_flush_lookup` TLS counter family (bumped along the flush
    lookup route, reported via `free_interval_counters.flush_lookup`);
    `mi` has no such route and pays nothing. These increments happen inside
    the real flush work (in-window on OFF arms), not only in the
    begin/end snapshots, so they are a strictly-nonnegative diag-build
    addition to sefer's in-window cost: **sign overstates Sefer**.
13. **Diagnostic bank probe/classification inside the real flush —
    SEFER-ONLY, residual; sign overstates Sefer:** the additional diagnostic
    bank probe/classification executes INSIDE the real flush at
    `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs`
    (around lines 510-526) and
    `crates/core/sefer-segment/src/segment/segment_table/impl_group/segment_table_impl.rs`
    (around
    lines 831-873): on the real-flush route each flush classifies/probes the
    diagnostic bank before/at the flush itself. This is inside the window on
    OFF/real-flush arms, `bench-internals`-gated (compiled out of clean
    builds), and has no `mi` counterpart — again a small strictly-nonnegative
    addition to sefer's in-window work: **sign overstates Sefer**.

These two items strengthen the §3 conclusion: the OFF arm's in-window
residual (which the ON/mi family subtracts only partially) is strictly
sefer-upward in diagnostic builds; the primary family's free-only split
(amendment §6.0) excludes everything that is NOT the free work itself, but
items 12-13 remain inside the OFF arm's free work and are NOT split out.

## 4. Series, records, and slot structure

Per scenario job (growmix, grow64), ONE host, never pooled:

- **F0 diagnostic window series (PRIMARY, fold OFF, diag build, scale 1):**
  20 reps × 4 labels `f0_sefer_off` (`WJ_FLUSH_ABLATE=0`),
  `f0_sefer_off_control` (env absent — same OFF condition, repeatability
  control), `f0_sefer_on` (`WJ_FLUSH_ABLATE=1`), `f0_mi` (base `mi`).
- **F1 diagnostic window series (equivalent-work cost family, fold ON):**
  identical structure, labels `f1_*`. All four labels carry the same
  free-order fold per rep (equality validated; `free_op_count == ops/2`),
  and the SAME seed/checksum/ops as the matching F0 rep (cross-series
  identity, required for the paired F1/F0 families).
- **TRUE ROTATION, independently per series:** rep r runs the cyclic
  sequence `LABELS[(r-1+k) % 4]` for k = 0..3. The journals
  `f0_win_order.txt`/`f1_win_order.txt` record EVERY ACTUAL INVOCATION
  ORDER, ONE COMPLETE SEQUENCE PER REP: `rep label1 label2 label3 label4`
  (20 lines). The reducer rejects duplicate rep lines, missing reps, wrong
  arity, and any deviation from the exact expected cyclic sequence (an old
  leader-only 2-token record fails); FILENAMES ARE NEVER TRUSTED AS PROOF
  OF ORDER. Callgrind keeps its own journal `callgrind_order.txt`
  (`rep label1 label2` per rep; EXACT expected 2-position alternating
  rotation; the reducer rejects duplicate/missing/incomplete journals and
  old leader-only or malformed records). The same seed schedule
  (1000 + rep) is used for every label of a rep and for both series.
- **Clean full-scenario series:** 20 rotated sefer/mi pairs, CLEAN
  production build, scale 1, `ns_per_op`, distinct injection (clean wrapper
  adds `slot_arm`/`rep` to a record with NO diagnostic surface); judged
  SEPARATELY by the owner.
- **Callgrind OFF/ON (diag build, scale 0.125, fold OFF):** 2 reps per
  label `sefer_off`/`sefer_on`, P427-style toggle discipline, P426 strict
  parser + window oracle + P395 §5.1.1 identity, INFORMATIONAL only.
- Provenance: `machine.txt`, `bin.sha256` (clean + diagnostic),
  `f0_win_order.txt`, `f1_win_order.txt`, `clean_order.txt`,
  `callgrind_order.txt`, `diag_order.txt`.
- Build/run: g1_wild_judge is a Cargo **example** — the slot builds with
  explicit commands that OWN their env and target dir (no step `env:`
  block): CLEAN
  `env -u WJ_PHASE_DIAG CARGO_TARGET_DIR=target-clean cargo build --release
  --features production,internals --example g1_wild_judge`; DIAG
  `env WJ_PHASE_DIAG=1 CARGO_TARGET_DIR=target-diag cargo build --release
  --features production,internals,bench-internals,alloc-decommit --example
  g1_wild_judge` — then runs
  `target{,-clean,-diag}/release/examples/g1_wild_judge`.
- **SMOKE STEP FIRST**: 2 diagnostic records (f0_sefer_off, f0_mi) are
  injected and guarded by the reducer's `smoke-guard` subcommand against
  the real schema BEFORE any series runs; a mismatch aborts the job.

Record injection: the slot attaches ONLY the new root keys `slot_arm` and
`rep` via the reducer's `inject` subcommand (strict duplicate-key-rejecting
JSON, record read on stdin). NO sed backslash traps, NO jq. The shell
emulator (§7) runs the SAME step blocks extracted from the slot yml.

### 4.1 Record schema (preregistered; the reducer fails closed on deviation)

Built from the LANDED judge emission (`slow_path_diag.rs:811` appends
`free_window_ns` + `flush_ablation` + `free_order_fold`; `:924-929` emits
`buffer_bytes`; `enabled.rs:764-765` wires it into the root JSON):

- root `free_order_fold` on EVERY diagnostic record (all four labels, both
  series — P428 makes the fold symmetric): an object with EXACTLY
  `{mode, free_op_count, free_order_fingerprint}` — the **SOLE source** of
  the logical-free fields. Fold OFF (F0): `mode=="off"`, both value fields
  null. Fold ON (F1): `mode=="on"`, `free_op_count` a positive integer equal
  to root `ops/2`, `free_order_fingerprint` a 0x-prefixed 16-hex string;
  values EQUAL across all four labels of a rep (fold equality oracle).
- root `flush_ablation` (sefer-only route source): null for `*_mi`;
  otherwise EXACTLY the P461 route key set (`env_decision`, `ablate_mode`,
  `window_armed`, `diverted_calls`, `diverted_blocks`, `real_flush_calls`,
  `real_flush_blocks`, `flush_calls_by_class`, `flush_blocks_by_class`,
  `flush_event_fingerprint`, `flush_events`, `replayed`, `overflow`,
  `replay_failed`, `counter_scope`) PLUS the P428 key `buffer_bytes` —
  `(root ops/2 + 1024) * 16` bytes when `ablate_mode=="on"`, null when
  `"off"`. **Single source of truth for the arm-time buffer size** (judge
  captures it once, right after arming, outside the interval —
  `slow_path_diag.rs:924-929`); there is no second buffer-size field, and a
  residual old `free_op_count`/`free_order_fingerprint` inside
  `flush_ablation` FAILS the record.
- root `arm` is the BASE arm (`sefer`/`mi`, P427 convention); root
  `free_window_ns` positive integer (marker-body ns, all four labels); root
  `peak_rss` in BYTES (real judge field, verified
  `docs/perf/p426/results/growmix/judge_growmix_sefer_rep1.json`:
  `peak_rss = 206155776`); root `faults` aggregate; `phase_deltas` present on
  diagnostic records with the exact P421 label sequence; nested
  `free_interval_counters` (exact 13 slow_path + 7 flush_lookup keys and
  scope) validated by the IMPORTED P426 validator; clean records carry NO
  `phase_deltas`/`flush_ablation`/`free_order_fold`.
- **Amendment diagnostic fields (bench-internals targeted records ONLY;
  see §6.0 for semantics/gates):**
  - root `window_split`: EXACTLY `{shuffle_ns, sample_ns, free_only_ns,
    full_window_ns}`; nonnegative integer ns; `shuffle_ns` null EXACTLY for
    grow64 and an integer for growmix; `full_window_ns` EXACTLY equals the
    existing root `free_window_ns`; the split must sum to the full window
    within a generous 100_000 ns marker-boundary/timing-call tolerance
    (the OBSERVED difference is reported by the reducer; larger differences
    fail closed). Clean records must carry NONE of the amendment fields.
  - root `replay_ns`: nonnegative integer IFF the base label is `sefer_on`
    (armed; INCLUDING Callgrind `sefer_on` cells — the diagnostics must
    exercise it there), null otherwise; replay happens after the timer,
    outside the decision.
  - root `order_id_digest`: string `0x` + 16 lowercase hex on every targeted
    record (Callgrind cells require a VALID digest but NO comparison at
    their scale); equality oracle: EQUAL across all four labels of every rep
    in F0 and F1 AND across F0/F1 for the same rep/seed — i.e. ALL
    same-seed observations agree. This oracle uses same-seed
    label/cross-series equality ONLY (no cross-process addresses; NO
    independent recomputation from the seed for growmix, whose order is
    shuffle-derived). The deterministic grow64 0..n-1 recomputation is
    optional and is NOT performed (no expensive 16m-element Python loops).

## 5. Reducer oracles (fail closed; `docs/perf/p428/p428_slot_tools.py`)

Imports BY IMPORT (nothing copied): strict JSON loader (duplicate-key
rejection), judge-record/counter validation from `p426_slot_tools`; strict
Callgrind parser + window oracle from `p426_callgrind`; tcrit/paired-ratio
machinery, the P461 route key set, the P395 identity helper and family/percent
printers from `p427_slot_tools`. All statistics are computed from the RAW
records; no hand-built analysis table exists.

1. **Exact record sets** (no extras/missing): 80 F0 + 80 F1 diagnostic
   window records, 40 clean records, 4 Callgrind `.out` + 4 judge JSON cells
   (`sefer_off`/`sefer_on` × reps 1/2, scale 0.125), and the provenance files
   (§4).
2. **Workload identity**: judge `checksum`, root `seed`, root `ops` equal
   across ALL FOUR labels of every rep IN EACH series AND identical across
   F0/F1 for every matching rep (required for the paired F1/F0 families);
   clean pairs agree on checksum and seed.
3. **Fold oracles**: F0 — every record's `free_order_fold.mode == "off"`
   with BOTH value fields null; F1 — `mode == "on"`, `free_op_count ==
   root ops/2`, fingerprint format valid, values EQUAL across all four
   labels of a rep; `free_order_fold` missing on `mi` fails the record; a
   residual old fold field inside `flush_ablation` fails the record. The
   root fold is the SOLE source of `free_op_count`/`free_order_fingerprint`.
4. **WJ route-activation oracles** (inherited P427, re-validated from raw
   JSON): ON — `diverted_calls > 0`, `real_flush_calls == 0`, within-window
   `flush_lookup.flush_canonical_calls == 0`, `overflow == 0`,
   `replay_failed == 0`, `replayed == diverted_blocks`, `window_armed ==
   true`, class-array sums == diverted totals, `buffer_bytes == (ops/2 +
   1024) * 16`. OFF — `real_flush_calls > 0`, `diverted_calls == 0`,
   `replayed == 0`, `overflow == 0`, `replay_failed == 0`,
   `window_armed == false`, `buffer_bytes == null`, class-array sums ==
   real-flush totals.
5. **Route-change accounting** (reported, NOT rejected), inherited from
   P427: the route fields (`flush_event_fingerprint`, `flush_events`, both
   per-class vectors) are compared OFF vs ON per rep per series, divergence
   recorded as `route_changed` with raw differences printed and fed into
   UNKNOWN.
6. **P426 marker/window identities per Callgrind cell** (imported): marker
   exactly once with explicit `calls=1`, reachability, self-Ir sum ==
   summary/totals, marker inclusive == total, sanity Ir bound, imported
   `load_judge` on base arm `sefer`, P395 §5.1.1 identity
   `slow_find_segment_calls + slow_find_impl_forced_rescue_calls ==
   cg_impl_calls`.

## Pre-registration amendment (before any P428 data)

Reason: P428's primary metric `free_window_ns` (the full marker window)
includes components that are NOT the free work under test — the growmix RNG
shuffle bookkeeping and the in-window `smaps` sampling — and §3.2 item 9
shows an identical sampling call does NOT guarantee an identical cross-arm
cost. Before ANY P428 data exists (nothing measured, nothing dispatched),
the measured PRIMARY family is changed ONLY as follows:

- **ONLY change: the primary decision family (F0 ON/mi) is measured from
  `window_split.free_only_ns` instead of `free_window_ns`.**
- The thresholds (1.10 parity reference), the CI construction (paired log-t,
  two-sided 95%, df = 19), the decision logic (INSUFFICIENT / UNKNOWN /
  HEADROOM ONLY, route-change and corrected-RSS gating) and the corrected
  RSS formula (`corrected_ON = peak_rss − buffer_bytes`, dual rule 1.10 /
  64 MiB, positivity fail-closed) remain EXACTLY unchanged. No other family,
  threshold, or oracle is amended.

### Metric table (new JSON fields; semantics and gates)

| field | type | semantics | gate / validation |
|---|---|---|---|
| `free_window_ns` | positive int ns (existing) | full marker window (unchanged) | as before; equals `window_split.full_window_ns` |
| `window_split.shuffle_ns` | int ns (growmix) / null (grow64) | RNG shuffle bookkeeping inside the marker | null EXACTLY for grow64; integer for growmix |
| `window_split.sample_ns` | int ns | `smaps` sampling inside the marker | nonnegative int; descriptive family only |
| `window_split.free_only_ns` | int ns | free work only (primary metric) | nonnegative int; F0 ON/mi decision consumes it |
| `window_split.full_window_ns` | int ns | = old `free_window_ns` | must EXACTLY equal root `free_window_ns` |
| (split sum vs full) | — | marker-boundary/timing-call overhead | \|sum − full\| ≤ 100_000 ns (generous tolerance; observed difference reported) |
| `replay_ns` | int ns / null | replay cost, measured AFTER the timer, outside the decision | nonnegative int IFF base label `sefer_on` (incl. Callgrind `sefer_on`); null otherwise |
| `order_id_digest` | `0x` + 16 lowercase hex | digest of the stable allocation-ID vector (4-byte LE FNV-1a, computed OUTSIDE the window) | format on every targeted record; valid digest, no compare for Callgrind cells; EQUALITY across all 4 labels per rep, both series, AND F0/F1 same rep/seed (same-seed equality ONLY — no cross-process addresses, no growmix recomputation from seed) |

Clean builds expose NONE of these fields (and no RESULT output; the clean
contract is build-time `WJ_PHASE_DIAG` + bench-internals only).

### Clock discipline (Instant measurements)

The split uses `Instant` clock reads: 4 reads per growmix window, 3 per
grow64 window (a handful, tens of ns total), identical code and markers on
ALL arms, so their common-mode cost cancels in every paired ratio.
`full_window_ns` is the OLD `free_window_ns` (same boundaries); grow64 has
no shuffle, hence `shuffle_ns: null` there. Replay is timed after the
timer and outside the decision.

### WJ_FREE_ORDER_FOLD (documented env)

Purpose: select the symmetric free-order fold (the F1 equivalent-work arm).
Accepted values: absent = ON (default, the symmetric-folding intent), `0` =
OFF (F0 PRIMARY), `1` = ON; any other value (including empty) is INVALID and
fails closed (exit 2) before any measurement. Gate: judge-side only, under
`bench-internals` + the `callgrind_free_gate()` and the targeted scenarios
(grow64/growmix); the allocator never reads it. Effects on JSON: ON emits
`free_order_fold {mode:"on", free_op_count: ops/2, free_order_fingerprint}`
on every arm; OFF emits mode "off" with both values null; the fold fields
are NOT duplicated inside `flush_ablation`. Risk: an environment where the
default flips would silently change the F-series semantics — the slot always
passes the env explicitly and the reducer validates `mode` per series from
the record, never from the env.

### Parallel ID oracle (order_id_digest)

The judge maintains a SEPARATE `Vec<u32>` of stable allocation IDs in
parallel with the block vectors: for growmix the RNG state is copied and
the SAME Fisher-Yates shuffle as the block shuffle is applied to the ID
vector (no block vectors are changed); for grow64 the IDs are allocation
order 0..n-1 (deterministic). The digest is a 4-byte LE FNV-1a over the ID
vector, computed OUTSIDE the marker window.

### ID-vector memory is common-mode, NOT a new RSS correction term

The ID vectors' allocation and memory live OUTSIDE the window and are
IDENTICAL across arms: for grow64 that is 16.8m × 4 B ≈ 64 MiB PER ARM.
Because both arms hold the identical 64 MiB, it stays common-mode and is
NOT an additional buffer to subtract from RSS; the corrected RSS continues
to subtract ONLY the reported `flush_ablation.buffer_bytes` under the
UNCHANGED dual threshold (1.10 / 64 MiB).

## 6. Measurements, statistics, and the EXACT preregistered rule

Per scenario job, one host, never pooled. Every percentage printed with its
numerator and denominator; explicit units everywhere (`free_window_ns` =
marker-window ns; peak_rss in bytes, deltas in MiB; ratios UNITLESS;
Callgrind Ir = instruction count, NEVER time). For EVERY family the reducer
reports: the per-rep paired ratios, the **outlier repeat list** (every rep
whose ratio deviates more than ±20% from that family's MEDIAN, with the
deviation percent computed as `(ratio − median) / median` — actual numerator
`ratio − median`, denominator `median`, both printed), and the **family
median WITH outliers and WITHOUT outliers** (the without-outliers median is
descriptive only — NO observation is ever excluded from the CI/geomean
statistics).

Families (ALL REPORTED; per-rep paired ratios, geometric mean, two-sided
Student t 95% CI on the log ratios, df = 19, tcrit computed from scratch via
the regularized incomplete beta — no external table trusted; ALL no-threshold
except the F0 ON/mi decision):

- F0 `ON/mi` (PRIMARY — only family the rule below evaluates; per §6.0
  pre-registration amendment it is measured from
  `window_split.free_only_ns`, thresholds/CI/decision logic unchanged);
- F0 `OFF/mi`, F0 `OFF_control/OFF` (repeatability control, CI SHOULD cover
  1.0);
- F0 `ON/OFF` — flush-share family: paired ratio per rep PLUS the percentage
  difference `(OFF − ON) / OFF` per rep, with the ACTUAL numerator
  `OFF − ON` and denominator `OFF` printed every time;
- F1 `ON/mi`, F1 `OFF/mi`, F1 `OFF_control/OFF`, F1 `ON/OFF` (descriptive
  equivalent-work cost families);
- **F1/F0 paired cost for EACH of the four labels** (`F1/F0 sefer_off`,
  `F1/F0 sefer_off_control`, `F1/F0 sefer_on`, `F1/F0 mi`) — same-seed
  paired per rep, enabled by the cross-series workload identity;
- clean `sefer/mi` (full-scenario ns_per_op; judged SEPARATELY by the owner);
- Callgrind OFF/ON window-Ir ratios, median over 2 reps (informational);
- **Descriptive amendment families (NO thresholds):** for BOTH series and
  each existing label pair (`ON/mi`, `OFF/mi`, `OFF_control/OFF`, `ON/OFF`):
  `full_window_ns`, `sample_ns`, `free_only_ns`; `shuffle_ns` for growmix
  ONLY (null for grow64); replay reported as raw per-rep `replay_ns` values
  for the armed `sefer_on` label plus a paired `F1/F0 replay sefer_on`
  family (no threshold).

**Corrected RSS (new in P428 — the decision-relevant memory check).** For
every rep: `corrected_ON_rss = peak_rss(sefer_on) −
flush_ablation.buffer_bytes` (bytes). **`corrected_ON_rss` must be
POSITIVE** — a non-positive value is an underflow/corruption (buffer bytes
exceeding the process peak) and FAILS CLOSED before any ratio or division
is formed. The trip test compares corrected ON vs OFF:

    ratio   = max(OFF, corrected_ON) / min(OFF, corrected_ON)   (UNITLESS)
    delta   = |OFF − corrected_ON| / 1048576                     (MiB)
    RISK    iff ratio > 1.10 AND delta > 64 MiB

(direction-agnostic, both directions covered). A corrected-RSS trip feeds
UNKNOWN. The UNCORRECTED ON-vs-OFF comparison (raw peak_rss, including the
`(ops/2 + 1024) × 16` B buffer) is REPORTED DESCRIPTIVELY only — it is
expected to show ON higher at scale-1 grow64 and is not a decision input.

**EXACT preregistered decision rule (F0 ON/mi ONLY, measured from
`window_split.free_only_ns` per §6.0, per scenario, per host):**

- **lower 95% CI bound > 1.10** — insufficient for window parity — applies
  ONLY when (a) every oracle in §5 is valid for all records of the series
  (they are fail-closed, so reaching a verdict at all means valid),
  (b) the route is UNCHANGED (zero `route_changed` reps in F0), and (c) the
  corrected RSS did not trip (zero RISK reps). Otherwise the branch below
  applies.
- **UNKNOWN** — if the CI crosses 1.10, OR any F0 rep's OFF/ON route fields
  diverge (including an exact batch flush-event-fingerprint difference), OR
  any F0 rep trips the corrected-RSS dual rule above. Measurements are
  kept, not discarded.
- **upper 95% CI bound ≤ 1.10** — HEADROOM ONLY — NOT a product win: the
  diverted blocks are returned post-window; the route's work still exists,
  only its placement relative to the timer changed.

All other families carry NO threshold and NO preregistered verdict. Nothing
generalizes across jobs, hosts, or to product behavior; this is a
MEASUREMENT-ONLY diagnostic — no default, no knob, no shipping decision is
on the table.

## 7. Cargo-free shell emulator + selftest (no build, no run of any binary)

`docs/perf/p428/p428_shell_emulate.sh` (bash, cargo-free) EXTRACTS THE
ACTUAL SLOT STEP BLOCKS BY STEP NAME from `p428_slot.yml` and runs them
under bash with fake executables: `vj-diag`/`vj-clean` placed at the slot's
own binary paths (`target-{diag,clean}/release/examples/g1_wild_judge` —
the example binary path), a fake `valgrind` (writes a synthetic toggle
profile then execs the judge), and `python3` re-pointed at the host python
via plain-token substitution on the extracted SHELL scripts only. Each fake
judge prints ONE REAL-SHAPE record per invocation, transformed from the
external read-only real judge records
`docs/perf/p426/results/growmix/judge_growmix_sefer_rep1.json` /
`judge_growmix_mi_rep1.json` (task #408 run `49034564215`; never modified;
transform via python strict JSON only — no sed, no jq). The slot's own
injection wrapper inside the extracted blocks then adds `slot_arm`/`rep`
via the reducer's `inject` subcommand. Emulated steps, fail-fast, each
reported: **smoke** (schema-guarded), **build command contract** (asserts the EXACT
`env -u WJ_PHASE_DIAG CARGO_TARGET_DIR=target-clean ...` / `env
WJ_PHASE_DIAG=1 CARGO_TARGET_DIR=target-diag ...` command text in the yml
and runs a NO-CARGO env simulation with a fake `cargo` that validates the
env it actually receives — adversarially under an inherited
`WJ_PHASE_DIAG=1`; a negative control proves the `env -u` prefix is
load-bearing), **clean fake contract** (the clean fake judge's stdout is
ONLY the raw JSON object — NO RESULT lines — and it tolerates
active/invalid `WJ_FLUSH_ABLATE`/`WJ_FREE_ORDER_FOLD`/`WJ_PHASE_DIAG`
values and emits NONE of the diagnostic fields; separate diag-fake
negative/positive checks prove the DIAG fake still validates those envs
fail-closed and prints the 23 RESULT lines), **F0 window series** (true
rotation journal), **F1 window series** (true rotation journal), **clean
series** (distinct clean injection — the clean fake emits NO diagnostic
surface), **Callgrind OFF/ON** (fake valgrind + `callgrind_order.txt`
journal). The emulator then runs the REAL reducer `reduce`
over the emulated tree, a NEGATIVE smoke (tampered `buffer_bytes`) that
must fail closed, and the REAL reducer `selftest` via `python -B -I`. The
emulator's exit status is the ACTUAL rc of that run; a previously supplied
external `new_growmix.rc = exit=3` predates this emulator/repo state, no
persistent full log exists for it, and no cause is claimed without evidence
(every rc reported comes solely from the reruns).

`p428_slot_tools.py selftest` builds real-shape fixtures in a temp dir and
asserts exact statistics (tcrit anchors df 19/39/1/2, constant-ratio
families incl. F0/F1 ON/OFF == 1.2 and all four F1/F0 == 1.0, corrected-RSS
arithmetic, and the amendment families `full_window_ns`/`sample_ns`/
`free_only_ns`/`shuffle_ns` plus the paired `F1/F0 replay sefer_on`) plus a
COUNTERFACTUAL proving the decision consumes `free_only_ns` (mutating
`free_only_ns` x1.5 on one rep moves the F0 ON/mi geomean to
1.2·1.5^(1/20); mutating `free_window_ns`+`full_window_ns` identically
leaves it exactly 1.2), plus NEGATIVE CONTROLS for every NEW oracle:
mismatched F1 fingerprint within a rep, non-null F0 fold, missing
`free_order_fold` on `mi`, wrong `buffer_bytes`, asymmetric fold mode
within a rep, corrected-RSS underflow, residual old fold field in
`flush_ablation`, malformed `window_split` (wrong key set, negative ns,
split-sum beyond the 100_000 ns tolerance), `full_window_ns` !=
`free_window_ns`, wrong-scenario `shuffle_ns` (null on growmix),
`replay_ns` nullness in BOTH directions (null on armed `sefer_on`, non-null
elsewhere), `order_id_digest` format and same-seed equality mismatch, clean
records carrying `window_split`/`order_id_digest`, and ROTATION JOURNALS
(F0 old leader-only record, F0 duplicate rep line, F1 incomplete sequence,
F1 missing rep, Callgrind leader-only / duplicate / incomplete journal) —
plus the inherited P427-class controls (missing record, checksum/seed
mismatch, ON/OFF route-activation violations, `replayed !=
diverted_blocks`, class-array sum/length violations, fingerprint format,
wrong `counter_scope`, mi with non-null ablation, clean record with
diagnostic keys, strict duplicate-key JSON rejection, missing scale,
mismatched `slot_arm`, P395 identity mismatch, marker `calls=2`). No
binaries, no measurements, nothing from `docs/perf/*/results` is written.

## 8. Validity risks and uncertainties/unknowns

- The absent-`WJ_FREE_ORDER_FOLD` semantics are IMPLEMENTED (absent = ON,
  §2.1, `examples/_shared/p428_fold_env.rs`); no code-side divergence
  remains. The slot always passes the env explicitly, so no P428 cell
depends on the default.
- Corrected RSS subtracts the REPORTED buffer bytes only; any other ON-arm
  RSS excursion (allocator-side effects of diversion) remains inside the
  corrected residual and stays covered by the dual rule. `corrected_ON` is
  required positive (underflow fails closed).
- Instrumented-build times: only paired ratios within one family are used;
  rotation journals validated per series (EVERY actual invocation order,
  one complete cyclic sequence per rep, exact expected order, duplicates/
  missing/incomplete/leader-only records fail closed) plus the
  `callgrind_order.txt` alternating journal; one host per job; Callgrind
  reps are deterministic exact repeats (not inferential).
- Amendment residuals: the primary metric now excludes shuffle/smaps
  (§6.0), but §3.2 items 12-13 (`with_flush_lookup` TLS counters and the
  diagnostic bank probe/classification inside the real flush) remain inside
  the OFF arm's free work and are NOT split out — their sign overstates
  Sefer. An identical smaps call does not guarantee an identical cost (VMA
  map placement/size; ON's already-touched extra buffer).
- ID vectors: ≈64 MiB per arm at grow64 scale, allocated outside the window
  and identical across arms — common-mode, NOT subtracted from RSS; the
  corrected RSS subtracts ONLY the reported `buffer_bytes` under the
  unchanged dual threshold. `order_id_digest` equality is a same-seed
  consistency oracle only (no cross-process addresses; no growmix
  recomputation from seed).
- mi carries no Sefer counters; its `flush_ablation` is null by design (the
  root `free_order_fold`, symmetric since P428, is NOT null — that is the
  point of the diagnostic).
- Measurement-only statement: no product behavior is proposed, changed, or
  implied by a pass; a pass is headroom only.
- Clean contract: clean builds produce NO RESULT output, and their whole
  diagnostic surface (incl. `free_window_ns`, `window_split`, `replay_ns`,
  `order_id_digest`) folds out; the diag gate is build-time `WJ_PHASE_DIAG`
  plus `bench-internals` only. The slot's clean build command removes the
  variable itself (`env -u WJ_PHASE_DIAG ...`); the reducer rejects ANY of
  these fields on a clean record.

## 9. Reproducible activation/dispatch (owner only)

Same one-shot-branch pattern as P427 (`docs/perf/P427_FLUSH_ABLATION_DESIGN.md`
§10): copy `docs/perf/p428/p428_slot.yml` over
`.github/workflows/g1-leafpool-paired.yml` on a one-shot branch, dispatch via
`workflow_dispatch` with the `runner` input, never merge, archive artifacts
to `docs/perf/p428/results/`. Never referenced by `.github/` on main.

## 10. Links

- P427 design/slot/reducer: `docs/perf/P427_FLUSH_ABLATION_DESIGN.md`,
  `docs/perf/p427/p427_slot.yml`, `docs/perf/p427/p427_slot_tools.py`
  (IMPORTED, not copied).
- P426 design/parser/validator: `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_DESIGN.md`,
  `docs/perf/p426/p426_callgrind.py`, `docs/perf/p426/p426_slot_tools.py`
  (IMPORTED, not copied); real-shape fixture records
  `docs/perf/p426/results/growmix/` (read-only inputs for the shell emulator
  and the reducer selftest).
- P428/P461 code in the working tree (landed first pass, uncommitted; read
  by this task, not modified further):
  `examples/_shared/p428_fold_env.rs` (pure classifier, judge + test
  shared),
  `crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs`,
  `src/global/exact_object/flush_ablate_diag.rs`,
  `examples/g1_wild_judge/slow_path_diag.rs` (re-exports the extracted
  `window_split.rs` helpers),
  `examples/g1_wild_judge/window_split.rs` (extracted P428 window/split
  + ID-digest helpers; `enabled.rs` delegates the target growmix setup to
  the extracted `examples/g1_wild_judge/p428_targeted.rs`),
  `examples/g1_wild_judge/enabled.rs`,
  `examples/g1_wild_judge/scenarios.rs`,
  `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs`.
- Slot: `docs/perf/p428/p428_slot.yml`; reducer/helpers+selftest:
  `docs/perf/p428/p428_slot_tools.py` (`python -B -I docs/perf/p428/p428_slot_tools.py selftest`);
  shell emulator: `docs/perf/p428/p428_shell_emulate.sh`.

## Amendment 2026-12-14: validity tolerance of the split-sum check for Callgrind records

The first complete slot run (all four series and the Callgrind step green; only its Reduce step failed) showed that the window-split consistency check (sum of the stages against the full window, tolerance 100 us) holds for every native F0/F1 record (observed differences of a few microseconds) but not for the Callgrind judge records, where every timing call runs under valgrind (observed differences of about half a millisecond on windows of hundreds of milliseconds). Callgrind is never a time source. The reducer therefore applies a relative tolerance of 1% of the window to the Callgrind judge records only (`SPLIT_TOL_CG_REL`); a gross mismatch still fails closed, the native records keep the 100 us tolerance, and no decision threshold, confidence rule or RSS rule is touched. Recorded before any P428 result was reduced.
