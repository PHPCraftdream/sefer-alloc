# P371 — Small slow-path diagnostic counters (task #371)

Measurement-only change. No allocator behavior, no storage, no config, no
CI/workflow edit. Implements the P395 §5.1 callsite-event matrix
(`docs/perf/P395_SMALL_SLOWPATH_RESEARCH.md`) as process-wide
`bench-internals`-gated `AtomicU64` counters, a passive accessor, judge
reporting, and one deterministic regression test.

## Counters and source locations

All statics live in
`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/counters.rs`
(`pub static P371_*` at `counters.rs:L124-L163`, the pending window at
`counters.rs:L166-L174`, `note_p371_forced_rescue` at `L176-L180`;
`#[cfg(feature = "bench-internals")]`, Relaxed fetch_add/load only, no
reset API), re-exported through
`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_impl.rs`,
`crates/core/sefer-alloc-core/src/alloc_core/mod.rs`,
`src/alloc_core/mod.rs`, and read by
`SeferAlloc::dbg_slow_path_counters()` in
`src/global/sefer_alloc/maintenance/realloc_diag.rs:L109-L133` (passive: 13 Relaxed
loads, positional order; process-global atomics only, no TLS, no
`current_for_alloc`, no heap binding).

| # | counter | increment site (verified `path:Lx-Ly` against the current tree snapshot) |
|---|---|---|
| 0 | `B4_FIND_SEGMENT_CALLS` (existing) | `scan.rs:L104-L112` — the `find_segment_with_free` wrapper entry |
| 1 | `B4_CURSOR_HITS` (existing) | `class_cursor.rs:L92-L93` — `cursor_hit` |
| 2 | `B4_CURSOR_MISSES` (existing) | `class_cursor.rs:L98-L99` — `cursor_miss` |
| 3 | `P371_CURSOR_HIT_ALLOC_COMPLETED` | `class_cursor.rs:L159-L199` (`pop_from_class_cursor`; fetch_add at `L184-L185`) — scalar hit serves the alloc, no discovery |
| 4 | `P371_CURSOR_HIT_REFILL_COMPLETED` | `alloc_core_small_magazine.rs:L987-L992` — the pending-window `P371MagCursorWindow`'s cfg-gated `Drop` at the `refill_class_bump_impl` exit adds EVERY pending hit EVENT (`fetch_add(self.0)` at `L990-L991`) whose MAG refill (`issue_state == StateByte::MAG`) finished with no later discovery tally (pending misses are discarded); the batch-API LIVE refill arm never accumulates, so its Drop adds zero events; window created at `alloc_core_small_magazine.rs:L336-L337` |
| 5 | `P371_CURSOR_HIT_FOLLOWED_BY_DISCOVERY` | `alloc_core_small_magazine.rs:L421-L426` in `refill_class_bump_impl` (MAG gate at `L422`; `fetch_add(window.0)` at `L424-L425`), immediately before the `find_segment_with_free` call at `L434` — ACCUMULATED pending hit-EVENT count, discovery still invoked in the SAME refill; independent of `[7]` (both can fire in one refill) |
| 6 | `P371_CURSOR_MISS_THEN_DISCOVERY_SCALAR` | `class_cursor.rs:L159-L199` (`pop_from_class_cursor`) — probe miss (`L172-L173`) OR empty pop `Ok(None)` (`L189-L190`) falling into discovery (two sites, one event) |
| 7 | `P371_CURSOR_MISS_THEN_DISCOVERY_MAGAZINE` | `alloc_core_small_magazine.rs:L427-L430` in `refill_class_bump_impl` (MAG gate at `L422`; `fetch_add(window.1)` at `L428-L429`; MAG refills only, `issue_state == StateByte::MAG`) — `fetch_add(window.1)` of the ACCUMULATED pending miss-EVENT count (empty batch drains / probe misses) falling into discovery; independent of `[5]` (both can fire in one refill) |
| 8 | `P371_CURSOR_MISS_SHORT_REFILL` | `class_cursor.rs:L212-L285` (`batch_drain_from_class_cursor`; fetch_add at `L277-L278`; MAG gate at `L276`, refills only, `issue_state == StateByte::MAG`) — magazine `Err(())` short refill (`return filled`, no scan); clears the pending miss count (`L279`) but KEEPS pending hits, which the refill-exit `Drop` then reports as `[4]` |
| 9 | `P371_CURSOR_MISS_SCALAR_ERROR_PROPAGATED` | `class_cursor.rs:L159-L199` (`pop_from_class_cursor`; fetch_add at `L194-L195`) — scalar `Err(())` propagated with no discovery call |
| 10 | `P371_NO_CURSOR_THEN_DISCOVERY_SCALAR` | `class_cursor.rs:L159-L166` (`pop_from_class_cursor` no-cursor fast path; fetch_add at `L164-L165`) |
| 11 | `P371_NO_CURSOR_THEN_DISCOVERY_MAGAZINE` | `class_cursor.rs:L212-L227` (`batch_drain_from_class_cursor` no-cursor fast path; fetch_add at `L225-L226`; MAG gate at `L224`, refills only, `issue_state == StateByte::MAG`) |
| 12 | `P371_FIND_IMPL_FORCED_RESCUE_CALLS` | `counters.rs:L176-L180` (`note_p371_forced_rescue`, cfg `bench-internals`; fetch_add at `L179`), called at the three production direct rescue callsites (each call cfg-gated): `alloc_core_small_impl.rs:L171` (`alloc_small`) and `alloc_core_small_impl.rs:L272` (`alloc_small_with_virgin`), and `alloc_core_small_magazine.rs:L549` (refill rescue arm) — all OUTSIDE the counted wrapper; the `directory_diag` test hook is deliberately NOT counted |

Pending-window accumulator (pending hit/miss u64 EVENT COUNTS, per
occurrence): struct `counters.rs:L166-L174`; creation at the
`refill_class_bump_impl` boundary `alloc_core_small_magazine.rs:L336-L337`;
accumulation sites `class_cursor.rs:L237` (probe miss), `L257`/`L259`
(drain hit/miss), Err-clear `L279`; discovery tallies + clear
`alloc_core_small_magazine.rs:L421-L433`; refill-exit `Drop`
`alloc_core_small_magazine.rs:L987-L992`. The window and its Drop exist
ONLY under `#[cfg(feature = "bench-internals")]`. Snapshot note: the
`Lx-Ly` ranges above were verified against the current tree and may drift
with future edits; the counter-to-site mapping (not the numbers) is
authoritative, and P395's historical citations
(`alloc_core_small_magazine.rs:387-394`, `class_cursor.rs:213-215`,
`scan.rs:106-108/127`) refer to previous revisions.

## Cohort semantics (P395 §5.1, exact)

These counters report EVENT POPULATIONS of the small-path decision graph,
not fractions. P395 rejects `hits/(hits+find_calls)` and
`hits/(hits+misses)` outright: a magazine hit bypasses discovery only for
that refill iteration (so hit and find-call are not exclusive per op), a
miss does not always produce a find call (short refill, error propagation),
a no-cursor state increments neither hits nor misses, and the OOM rescue
calls `find_segment_with_free_impl` outside the counted wrapper (hence
counter `[12]`). Per probe the scalar events `[3] [6] [9] [10]` are mutually
exclusive; the magazine events `[4] [5] [7] [8] [11]` are SEPARATE event
populations counted per OCCURRENCE, not per refill: `[5]` and `[7]` can
BOTH fire in one MAG refill (`issue_state == StateByte::MAG` — the
batch-API LIVE refill arm never creates a P371 magazine event), and the
pending `P371MagCursorWindow` u64 counts ACCUMULATE so several cursor
hits/misses in one refill are each counted
(a u64 accumulator cannot overflow: each counter is bounded by the `out`
slice length, `<= isize::MAX` on supported <=64-bit targets)
(hit → later cursor-present miss → discovery tallies both pending counts),
and `[8]` (Err short refill, no discovery) can co-occur with `[4]` via the
refill-exit `Drop`.
`[4]` is decided between the refill EXIT and the discovery tallies of
`[5]`/`[7]`: the plain `P371MagCursorWindow` holds two pending u64
EVENT-COUNT accumulators (never an atomic) that exist ONLY under
`bench-internals` (no default-path state) and are written by direct field
writes (a whole-value assignment would drop-and-replace). Every cursor hit
bumps the pending-hit count and every cursor-present miss/empty drain bumps
the pending-miss count; the discovery point `fetch_add`s EACH pending count
into `[5]`/`[7]` (per-occurrence, several hits/misses in one refill each
count) and clears both; the refill-exit `Drop` then adds the still-pending
hit count to `[4]` on EVERY exit path (return filled / error; the Err
short-refill arm clears only the pending-miss count, so `[4]` co-occurs
with `[8]`) while pending misses — never followed by a discovery tally —
are discarded. Populations overlap across refill iterations and refills:
`[4]` of one refill co-occurs with `[5]`/`[7]` tallied in others. The
existing `B4_*` cohorts are unchanged: they keep counting probes, not
path-specific outcomes, and neither set is derivable from the other. No
quotient is computed anywhere in the tree.

**What this does NOT measure**: no L3 flush telemetry of any kind. P395 does
not approve new flush counters; the L3 cheaper-flush-entry candidate is a
separate controlled group-count experiment (P395 §5 L3). The absence of
flush event counters here is BY DESIGN, not an omission. This also does not
measure optimistic-quotient quantities, per-op rates, or wall-clock cost.

## Why this addresses L2

P395 §4 closes L1 (NO-GO, storage-gated) and defers L5; L2's only concrete
candidate is this measurement. The event mix decides between: (a) cursor
coverage is material on the G1 growth shapes (a behavioral refinement would
be specified SEPARATELY through the §7 gates), (b) coverage is negligible
(L2 closed NO-GO), (c) the mix cannot be attributed (L2 UNDECIDED, L3's
group-count experiment next). There is NO fraction threshold.

## Activation and reading

`examples/g1_wild_judge` snapshots `dbg_slow_path_counters()` immediately
BEFORE the timer and computes fail-closed monotone deltas (a decreased
counter exits with code 2 BEFORE any JSON — no `saturating_sub` silently
swallowing a counter drop) strictly AFTER the timer stops. The judge runs
one scenario per process, but process startup and warm-up still increment
the atomics, so only the delta window is reported. Output is appended to
the existing JSON as `slow_path_counters` with the `slow_` prefix (sefer
arms: numeric deltas; `mi`/`sys` and any build without `bench-internals`:
`null` for each). All previous JSON keys and shapes are preserved; one
shared formatter (`slow_path_diag.rs::counters_json`) serves every mode.

The pre-registered activation oracle (fail-closed, in
`slow_path_diag.rs::activation_oracle`): every magazine refill whose
current-segment freelist is empty probes the cursor exactly once and lands
in at least one of the five magazine outcome populations ([4] [5] [7] [8]
[11] are separate populations, not a partition — e.g. hit → miss →
discovery bumps both [5] and [7]; a refill with NO cursor probe at all
bumps none of them), so any Sefer
cell whose timed region performs magazine refills must show
`sum([4],[5],[7],[8],[11]) > 0`; for the growth scenarios (`grow64`,
`growmix`, `regrow`) the monotone live set forces cursor bins to drain, so
`slow_find_segment_calls` must also be > 0. `wild`/`phase` are deliberately
not gated on discovery (their refill-entry rate is ~1/1000 ops; a window
whose refills are all cursor hits is possible in principle). Counters not
covered by a mechanism guarantee are reported as measured, possibly zero —
never forced nonzero.

## Default gates

Zero default-path cost is structural: every increment and every accessor is
inside `#[cfg(feature = "bench-internals")]`, so the plain production build
contains no P371 code (verified by the production-only cargo check row, and
the machine-code gate `npm run iai` cells each 0 Ir growth on every judge
cell remains the standing acceptance). Ghost-zero-cost: the new scope
`P395/slow-path-diag-counters` is class `counter` (Relaxed diagnostics, no
protocol reads them beyond the accessor inventory).

## Verification inventory

- `tests/p371_slow_path_counters.rs`: ONE deterministic test pinning the
  scalar event matrix with hand-computed numbers from a fixed
  single-threaded `AllocCore` sequence (see the file's doc comment).
- `docs/verification/ghost-rules.json`: new protocol `P395`, scope
  `P395/slow-path-diag-counters`, `counter/statics` exclusion for
  `P371_*`, and six R2 inventory rules with fixtures under
  `tests/ghost_lint_fixtures/p371_*`.
- `scripts/dbg-hook-reviewed-surface.mjs`: `dbg_slow_path_counters`
  registered as a pure observer (static Relaxed loads only).
- Measurement vehicle: `docs/perf/p371/p371_slot.yml` (workflow_dispatch
  draft, 5 scenarios × sefer/mi = 10 cells × 10 repetitions, judge built
  `production,internals,bench-internals`, fail-closed record validation and
  reducer table; never a live `.github` workflow).
