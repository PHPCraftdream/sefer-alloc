# P420 — Carve-First Flag: Staged Implementation / Decision Notes (task #388)

Status: **documentation portion of task #388 only** (this revision: P420
status update after the staged implementation landed under the `carve-first`
Cargo feature; README/rustdoc/open-items/CI-string rows). No cargo/build/test/
benchmark/binary was run while writing it.

NOTE (file split, 2026-12-12, 1000-line per-file limit): §§11–17 of this
document now live in the companion file
`docs/perf/P420_CARVE_FIRST_IMPLEMENTATION_AMENDMENTS.md` ("P420-A"), content
unchanged; references to those sections resolve to P420-A. The former §6
runtime-vs-feature
blocker (original text below, §6.2) is SUPERSEDED by the two-level owner
decision recorded in §6.3 as revised — see the note at the head of §6.

Evidence labels used throughout:

- **OBSERVED** — read directly from current source, scripts, or the design doc
  in this worktree.
- **INFERRED** — a conclusion drawn from observed facts; reasoning shown.
- **NOT ESTABLISHED** — a design claim with no source or measurement proof
  available in this tree; must not be relied on for implementation.

Design source: `docs/perf/P419_CARVE_FIRST_FLAG_DESIGN.md` §§2–4 (and §6–§8 for
stage/authorization context). All line numbers below were read in this
worktree (`p420-carve-first-flag-20261210`) on 2026-12-10.

---

## 1. Refill result contract and the exact outer rescue-retry predicate (design §2)

### 1.1 OBSERVED — current `try_carve_batch` overloads `Ok(0)`

`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs`
`try_carve_batch` (signature at lines 839–846) returns `Result<usize, ()>`:

- `Ok(0)` on **capacity miss** — `aligned_start + block_size > SEGMENT`, at
  line 850 (`// not room for even one block`). This happens **before** any
  sidecar prepare, so nothing is mutated on this path (observed order:
  segment/bump read → alignment check → early return).
- `Ok(0)` on **honest OOM recommit/commit failure**:
  - eager branch (no `small-segment-lazy-commit`): failed `recommit_pages`
    returns `Ok(0)` with the decommitted flag left SET (cleared only after
    success), lines ~872–879;
  - lazy-commit branch: `meta.set_decommitted(false)` runs BEFORE
    `commit_pages` (lines ~866–869); a failed `commit_pages` (lines ~895–900)
    returns `Ok(0)` with the decommitted flag ALREADY CLEARED and
    `committed_payload_end` unchanged.
- `Err(())` on **sidecar prepare failure** — `!run.prepare_range(...)`,
  lines ~853–861.

OBSERVED: before the success path, the function does not advance the bump
(`meta.set_bump` at line ~908), does not increment live count
(`meta.add_live`, line ~911), and writes no output pointers until prepare and
any commit/recommit succeed. Failure is therefore NOT "everything unchanged":
lazy-commit may already have cleared the decommitted flag, eager recommit
failure leaves it set, and a partial sidecar prepare may have promoted leaves
(§2 below).

### 1.2 OBSERVED — the outer rescue helper retries on ANY zero result

`crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:869-880`
(`refill_with_large_rescue`, `#[cfg(all(feature = "alloc-global", feature =
"fastbin"))]`, `#[cold]`):

```rust
let n = refill(self);            // refill: impl FnMut(&mut Self) -> usize
if n != 0 { return n; }
self.drain_large_sidecar_ingress_rescue();
refill(self)                     // unconditional second attempt
```

OBSERVED: the closure signature `FnMut(&mut Self) -> usize` erases the failure
reason; the helper sees only `n == 0` and cannot distinguish a clean capacity
miss from a resource failure. `drain_large_sidecar_ingress_rescue` is at
`crates/core/sefer-registry/src/registry/heap_core_xthread/sidecar_drain.rs:27-28`
and its return value is discarded at `hot.rs:879`, so "did the rescue make
progress" is also unobservable today.

### 1.3 Implemented outcome contract (final; P419 §2 was corrected to this contract in task #406 — the earlier three-outcome wording there is historical)

The shipped `CarveFirstOutcome` enum has **FOUR** variants
(`crates/core/sefer-alloc-core/src/alloc_core/mod.rs`):
`Served(filled)`, `CapacityMiss`, `PreparedCommitMiss` (task #406) and
`ResourceFailure`. The caller maps them to **THREE outward response
buckets**:

1. **Served** — the carve (or any tagged refill) returned a non-empty
   prefix; the round ends with that (possibly partial) serve.
2. **Clean fallthrough** — BOTH `CapacityMiss` (no room for even one block)
   and `PreparedCommitMiss` (room existed, the run prepared, but the
   grow-commit `commit_pages` charge returned `Ok(0)`) fall through to ONE
   ordinary legacy free-before-bump refill. This is the Stage-0 fallback:
   it covers the FIRST legacy refill after the failed carve only — the
   contract does NOT guarantee a second refill after that. If the OOM is
   sticky, the legacy tail's refill can fail again and the request
   surfaces as null; the tail's own rescue-retry predicate stays
   CapacityMiss-only (§1.4).
3. **`Err(())` prepare failure → null** — a `ResourceFailure`
   (`prepare_range` refusal) returns the failure to the caller
   immediately as a failed allocation (null): no fallthrough, no rescue,
   no retry of the carve (a partial prepare is not proven retry-idempotent).
   Scope note (task #406): the `prepare_range`-only definition is exact at
   STAGE 0; the tagged legacy refill wrapper additionally labels a
   room-present commit/recommit `Ok(0)` after the room check as
   `ResourceFailure` (it classifies `PreparedCommitMiss` only at Stage 0),
   which is why a sticky commit OOM in the tagged tail surfaces as null
   through this same bucket.

A `PreparedCommitMiss` does NOT leave the world literally unchanged: the
lazy `try_carve_batch` sets `decommitted = false` BEFORE the failed
`commit_pages` (`alloc_core_small_impl.rs:863-900`), so the decommitted
flag may have been cleared conservatively on the lazy path; the prepared
sidecar leaves stay published (retained, with their backing memory held
until the ordinary sidecar reset/teardown). What IS asserted unchanged on
a `PreparedCommitMiss`: no output, no issued block, no class issue code,
no bump advance, no live-count change, no head change, no page-map or
committed-frontier change.

The tagged outcome propagates from `try_carve_batch` through every
intermediate refill closure up to the carve-first legacy tail
(`refill_magazine_slow_legacy_tail[_virgin]`,
`crates/core/sefer-registry/src/registry/heap_core/alloc/carve_first.rs`).
Prefix rule: a failure reached after a non-empty prefix inside one refill
call is a **short success** (prefix returned with its count, failure not
surfaced in that call); the helper never discards or re-fills an already
filled prefix.

### 1.4 Exact outer rescue-retry predicate (design)

The outer helper may call refill a **second** time only when **all** of:

- (a) the first refill outcome is `CapacityMiss` — never `ResourceFailure`
  and never `PreparedCommitMiss`. `PreparedCommitMiss` is INCLUDED in the
  Stage-0 fallback (the one clean legacy refill after the failed carve)
  but is EXCLUDED from the tagged post-rescue retry: a retained-leaf
  commit miss is not proven retry-idempotent the way a clean capacity
  miss is;
- (b) the rescue drain made progress (the drain must report whether it did;
  today's `usize`-discarding call at `hot.rs:879` does not);
- (c) no prefix of the request is already held — the first refill returned
  zero blocks, so the retry starts from a clean request;
- (d) it is the first and only retry in this call.

Anything else returns the failure outcome to the caller. Any retry after a
partial sidecar preparation must additionally be idempotent (§2) or have
rollback.

### 1.5 Stage-0 impact (SUPERSEDED by the shipped implementation)

The §1.5 of the original draft inferred that Stage 0 "cannot ship as a
behavior-preserving change". SUPERSEDED: the implementation shipped under
the §6.3 two-level decision — the tagged outcome lives in the
carve-first-gated refill path (`refill_class_bump_*_tagged` /
`carve_first.rs` legacy tails), the flag-false path keeps the pre-#388
bodies, and the §4/§6 zero-`.text` gate remains unexecuted (no
byte-identity claim; see P420-A (companion) §15).

---

## 2. Partial sidecar preparation: rollback vs idempotent repeated prepare

### 2.1 OBSERVED — partial promotion precedes failure

- `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs`,
  `prepare_range` (lines 486–519): walks leaf groups in ascending order and
  returns `false` on the first failing `prepare_leaf_only`; **earlier leaves
  are already promoted**.
- Promotion itself, `promote` (lines ~348–381): allocates a fresh leaf slot,
  zero-fills it, **Release-publishes the leaf pointer**
  (`self.mixed[leaf].store(fresh, Ordering::Release)`), then sets the presence
  bit (`self.present[leaf / 64].fetch_or(..., Ordering::Release)`). Both
  publications precede any later failure in the same range.
- `route_slots.rs` prepare path:
  `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/../../segment_table/impl_group/routing/route_slots.rs:414-436`
  tiles the range and calls into this class layer (per P419 §2; the tiling
  order is ascending, so the same partial-promotion shape applies one layer up).

### 2.2 OBSERVED — a repeated prepare over an already-promoted prefix is a no-op success

`leaf_classes.rs:335-343`, `prepare_leaf_only`:

```rust
fn prepare_leaf_only(&self, granule: usize) -> bool {
    ... FAIL_PREPARE_AFTER hook (bench-internals only) ...
    if self.leaf_prepared(granule) {
        return true;              // <- idempotent fast return
    }
    ... spill fault hooks (bench-internals only) ...
    self.promote(leaf)
}
```

and `leaf_prepared` (lines 312–317) is a pure Acquire load of the leaf
pointer — non-null means prepared:

```rust
fn leaf_prepared(&self, granule: usize) -> bool {
    !self.mixed[granule / LEAF_GRANULES].load(Ordering::Acquire).is_null()
}
```

So for the **leaf-class layer**, idempotent repeated prepare is
**source-proven**: an already-promoted leaf short-circuits to `true` with no
mutation (no new allocation, no store, no ordering change). The design's
option 2 in §2 ("idempotent prepare/retry: a repeated prepare over an
already-promoted prefix must succeed and be a no-op on that prefix") is
therefore **choosable on this layer's evidence**.

Two honesty caveats on this proof:

- OBSERVED: the `FAIL_PREPARE_AFTER` countdown hook (lines 337–343 region,
  `#[cfg(all(feature = "internals", feature = "bench-internals"))]`) fires
  **before** the `leaf_prepared` check, so under fault injection a
  re-prepare of an already-prepared leaf can still be forced to fail. This is
  bench-internals instrumentation, absent in production; it affects only how
  tests may force failures, not the production idempotency claim.
- NOT ESTABLISHED: idempotency is proven here only for the leaf-class layer
  (`prepare_leaf_only` / `prepare_range`). The full retry path a rescue retry
  would take includes the caller layers (`prepare_small_issue_run`,
  `route_slots.rs` tiling) and, if the retry re-enters after a *commit*
  failure rather than a prepare failure, the decommitted-flag / commit-frontier
  state described in §1.1. Whether every layer above `prepare_leaf_only` is
  also a mutation-free no-op on a repeated attempt was **not** proven from
  source in this pass. The same applies to a full **rollback** option:
  un-promoting a Release-published leaf pointer + presence bit safely
  (concurrent readers, Drop walking presence bits at
  `leaf_classes.rs:373-375`) is NOT ESTABLISHED and touches the owner-only
  promotion protocol.

### 2.3 Decision recorded here

HISTORICAL DESIGN-TIME STATEMENTS (recorded as the design-time leaning of
this section; **superseded and NOT accepted as the current behavior contract**
— see the DISPOSITION block below):

- **Chosen direction (design-time leaning): idempotent repeated prepare**, on
  the strength of the §2.2 leaf-layer proof — **conditional** on the owner
  accepting the §2.2 NOT-ESTABLISHED residual (upper layers unproven; rollback
  rejected as infeasible-to-prove within Stage 0).
- (design-time alternative, also historical) If the owner requires whole-path proof before any retry, then the retry
  predicate of §1.4 must be narrowed to **no retry at all after any partial
  prepare** until a feasibility probe proves the upper layers — in which case
  Stage 0 reduces to: outcome tagging + NO implicit second refill
  (`ResourceFailure` short-circuits) + short-success prefix rule, with no
  rescue retry under resource failure and rescue retry only under the §1.4
  predicate for clean capacity misses.

**DISPOSITION / STATUS (task #406, dated 2026-12-12): the §2.2 conditional is
SUPERSEDED by a recorded user/owner direction — but it is NOT closed as an
accepted idempotency proof.** The recorded direction authorizes the
transition of a Stage-0 `PreparedCommitMiss` to exactly ONE ordinary legacy
refill (no rollback), despite the §2.2 residual (upper layers above
`prepare_leaf_only` unproven) remaining **NOT ESTABLISHED**. It does not
prove, and must not be read as accepting, general repeated-prepare
idempotency across the whole path. This disposition is a user-directed
authorization of one bounded fallthrough, not an independently reviewed
proof of the §2.2 caveat; the §2.2 NOT-ESTABLISHED residual stands.
Scope and limits of the authorization, exactly:

- The guarantee covers the FIRST tagged legacy refill after the failed
  carve only — nothing beyond it; a persistent OOM in the legacy tail still
  surfaces as null.
- A partial `Err(())` prepare (`ResourceFailure`) still returns null
  immediately; there is no rescue retry for it, and sidecar publication made
  by the partial prepare may remain (retained through the ordinary sidecar
  lifecycle).
- The one retry predicate remains `CapacityMiss`-first-only, as in §1.4.

The §2.3 conditional above is therefore SUPERSEDED by the recorded
user/owner direction (the bounded Stage-0 commit-miss fallthrough), not
resolved by proof; the historical analysis of §2.1–§2.2 is retained as
written, with its upper-layer idempotency residual still NOT ESTABLISHED.

### 2.4 Stage-0 safety statement (HISTORICAL — superseded by the shipped implementation)

DESIGN-TIME (superseded): at the time this section was written, Stage 0
**could not** be implemented "safely and behavior-identically" in the sense
sometimes assumed: the outcome-tagging change itself alters the default
refill closure signature and thus the default-linked `.text` (§6 blocker),
and the retry semantics chosen here decide observable behavior under failure.
Both had to be settled by the owner decision before Stage 0 code existed.

CURRENT: Stage 0 IS implemented, and the one bounded authorization is the
recorded user task #406 direction (Stage-0 `PreparedCommitMiss` → exactly one
ordinary legacy refill, no rollback; see the §2.3 disposition). The old
retry/idempotency blockers were NOT generally proven away: the upper-layer
repeat-prepare property of §2.2 remains NOT ESTABLISHED, and a partial
`Err(())` prepare remains terminal with no fallback or retry.

CURRENT (superseding, task #406 status): Stage 0's tagged outcome/fallback
contract is implemented — the tagged `CarveFirstOutcome` closure signature and
the chosen retry/fallback semantics
are shipped and documented (P419 §2 repair contract; this doc §1.3, P420-A
(companion) §12.3), and the only authorization for the commit-miss leg is the
bounded user-recorded direction in §2.3 (Stage-0 `PreparedCommitMiss` → exactly
one ordinary legacy refill).
The commit-miss leg is exercised by the process-isolated Windows fault
oracles (`commit_charge_failure_is_prepared_commit_miss_not_capacity_miss`
via `P419_CRC_MODE` and `mag_commit_miss_fallback_serves_zeroed_virgin_blocks`
via `P419_CVZ_MODE`, each re-executed alone in a fresh child process because
the `dbg_arm_commit_fail` hook is process-wide), which are WIRED but
unexecuted. No general upper-layer idempotency proof and no independent owner
code review are claimed: the §2.2 upper-layer repeat-prepare property remains
NOT ESTABLISHED.

---

## 3. Config wrapper decision (design §3)

### 3.1 OBSERVED — current config surface

- HISTORICAL (OBSERVED design state as of 2026-12-10, superseded): at that
  time there was **no `SeferConfig` type and no `with_sefer_config` in code**
  (searched `src/` and `crates/`; the design's `SeferConfig` /
  `with_sefer_config` naming was unverified design, honestly labeled as such in
  P419 §3 "NOTE (honesty)"). This has since been **implemented in the current
  tree, with no change to the design's API shape**: `SeferConfig` is defined at
  `src/global/sefer_alloc/mod.rs:234-298` with a `.carve_first(bool)` setter
  defaulting to `false`, and the additive sibling constructor
  `with_sefer_config` is defined at `src/global/sefer_alloc/core.rs:306-357`.
- OBSERVED: the existing constructor is
  `SeferAlloc::with_config(config: crate::alloc_core::LargeCacheConfig)`
  (`src/global/sefer_alloc/core.rs:278`), storing the config in the
  `SeferAlloc` struct (field at `core.rs:140`) and plumbing it on first
  materialization of each heap slot.
- OBSERVED: `LargeCacheConfig` is public and exhaustively literal-sensitive —
  P395 §6 (`docs/perf/P395_SMALL_SLOWPATH_RESEARCH.md:1104-1183`) shows adding
  a field there breaks exhaustive public struct literals. PR479 already broke
  it once (documented in the README Source-compatibility note), so a second
  break is *possible* but not recommended.

### 3.2 Decision (design recommendation, carried)

- **Additive wrapper**: a `CarveFirstConfig`-style extension inside a
  `SeferConfig` (additive sibling constructor, e.g. `with_sefer_config`),
  holding existing defaults plus one bit: `.carve_first(bool)`, default
  `false`. No cadence parameter; no second user control.
- **No new field in `LargeCacheConfig`** — avoids repeating the P395-documented
  literal-compatibility break. (OBSERVED caveat from P419 §3: PR479's prior
  break means this is consistency-driven, not a hard owner prohibition; only
  the owner may accept a repeated break.)
- **First-config-wins, process-level**, matching existing binding semantics:
  OBSERVED (`src/global/sefer_alloc/core.rs:222-260` and the binding-semantics
  doc on `with_config`) — a registry slot's config is fixed at its first
  materialization and survives slot recycling; TLS caches the heap pointer so
  the config is consulted only on the cold first bind; the fallback heap is
  fixed by the first fallback allocation, with later mismatches counted in
  `fallback_config_conflicts` and `config_conflicts` (task #95 / N2).
- **Conflict detection and config readback** (so tests/judge can verify which
  mode is actually active): HISTORICAL design-time requirement — "must be
  designed as part of Stage 1"; NOT ESTABLISHED as of 2026-12-10. Since
  **implemented**: conflict detection and config readback exist in current
  code (see the `SeferConfig`/`with_sefer_config` surface cited in §3.1 and
  the readback/validation in `tests/p419_carve_config.rs`), defaulting to
  carve-first **off**, with first-config-wins semantics as above.

---

## 4. HeapCore size pin: no new state

OBSERVED: `crates/core/sefer-registry/src/registry/heap_core/core.rs`, final
line of the pin block:

```rust
const _: () = assert!(size_of::<HeapCore>() <= 9472);
```

with the comment recording: budget raised 9216 → 9472 B for #229 (tier-1
`own_cache` 16 → 32 entries); `--all-features` measures 9464 B — **8 bytes of
headroom**; plain `production` is 7832 B. This matches P419 §4 citing P417
(`docs/perf/P417_SMALL_CURSOR_ABSENCE_RESEARCH.md:47`).

Decision carried: **store NO carve-first state in `HeapCore` and add no
`HeapCore`/`PerClass` field.** INFERRED (per P419 §4, honestly unverified):
the mode choice can live in `SeferAlloc` / off-path first-config state; but
demonstrating zero `HeapCore` byte growth is part of the Stage-5 gate, and the
runtime plumbing is unverified. Stage 1's named guard test
`tests/r34_18_heap_core_stack_pressure_pin.rs` (P419 §6) is the enforcement
point.

---

## 5. Exact mode-selection point (MAG refill miss, before discovery)

OBSERVED structure of the MAG refill miss path:

- Magazine miss → `refill_magazine_slow_virgin` /
  `refill_magazine_slow` (`hot.rs` ~431–525); the substrate call is
  `heap.core.refill_class_bump_state_internal(c, &mut cur.slots[0..want],
  StateByte::MAG)` (`hot.rs:853`, and the
  `refill_with_large_rescue` closure at `hot.rs:869-880` under
  `alloc-global`+`fastbin`).
- Inside `refill_class_bump_state_internal`
  (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:194`),
  the legacy order is **discovery first, carve second**: the loop drains free
  lists via `try_drain_freelist_batch` (lines 379, 436, 555) and only then
  bump-carves via `try_carve_batch` (lines 478, 512). The comment at lines
  352–353, 366 records the legacy "free-before-bump" invariant.

Design placement (P419 §4, carried): the flag selects the default vs opt-in
refill implementation **on the magazine refill miss — before the first
possible discovery/free-drain and before entering
`refill_class_bump_state_internal` (or equivalent)**. Concretely:

- the dispatch happens at the refill-entry boundary (the slow-refill /
  rescue-closure layer in `hot.rs`), never after discovery has run, and never
  on the current free-list-hit path;
- **ordinary magazine hits and scalar calls are NOT dispatched by this flag**;
  scalar normal and virgin paths (`refill_magazine_slow_virgin` tail,
  `alloc_zeroed` virgin skip logic) are untouched — Stage 3 is a separate
  design + measurement + authorization gate (P419 §6) and P336 measured
  neither scalar path.

NOT ESTABLISHED (per P419 §4): the exact plumbing site through `HeapCore` /
config into that boundary is an implementation decision and a Stage-1 gate.

---

## 6. Runtime bool dispatch vs ghost-zero-cost — RESOLVED: superseded blocker, two-level owner decision

> **Status note (2026-12-10, documentation update).** The blocker below was
> written against the P419 §4 mandatory exact-zero gate (byte-exact default
> `.text`, zero Ir in every default cell) with no owner answer. The staged
> implementation (task #388) was instead authorized and shipped under a
> **two-level owner decision**, and §6.2's inference — that a runtime bool
> cannot satisfy that exact gate — is superseded as a *blocker*: the gate it
> conflicts with no longer applies to the authorized form. §6.1's script/gate
> observations remain accurate; §6.2 is kept verbatim as the honest record of
> the conflict that shaped the decision; §6.3 records the decision actually
> taken and the constraints that now hold.

### 6.1 OBSERVED — what the verification demands

- Gate (P419 §4, mandatory): with the flag off, all free-list/magazine hits
  are byte-identical; **exact normalized production `.text` equality** and
  **exactly zero Ir in every default IAI cell**, via
  `node scripts/ghost_zero_cost.mjs --base origin/main --head <head>
  --require-ir` **without** `--allow-declared-runtime` (P395 §7,
  `docs/perf/P395_SMALL_SLOWPATH_RESEARCH.md:1185-1229`).
- Script behavior OBSERVED (`scripts/ghost_zero_cost.mjs`): it builds the
  production example (`cargo build --release --locked --example ... --features
  production`, lines 50–62), compares **normalized `.text`** (stripping crate
  disambiguators, legacy hashes, ThinLTO `.llvm.` suffixes and module paths —
  comment at lines 64+) between base and head, and `--require-ir` (line 52)
  makes a missing IAI Ir comparison **red** (header line 9). The
  `--allow-declared-runtime` escape (lines 18, 377) permits
  *declared-runtime* classification without building — explicitly **not
  allowed** for this task's gate.
- CI skip behavior OBSERVED (per P419 §4, citing
  `.github/actions/ci-ghost-zero-cost/action.yml:20-26` and
  `scripts/ghost_zero_cost.mjs:56-62`): the standard `ghost-zero-cost` CI
  action may SKIP for a `perf(opt-in)` class change; therefore a mandatory
  **non-SKIP manual** zero-cost verification is required for this task.

### 6.2 The conflict, stated precisely (SUPERSEDED — historical record)

> Superseded by the §6.3 two-level decision: the implementation does not
> claim the §6.1 exact-zero gate; it claims instead (a) cfg-identity of
> feature-OFF builds and (b) behavior/count identity of the flag-false path
> in enabled builds, with one cold branch as the disclosed, accepted residue.

INFERRED from OBSERVED gate semantics (this is the crucial blocker):

A **runtime bool** selecting between default and carve-first refill behavior
must, somewhere in the default-linked machine code, contain both the branch
and both behaviors (or a call boundary to them) **if the implementation
behavior can differ at runtime**. Consequences, at minimum:

- the refill entry (§5's selection point) gains a load/compare/branch;
- either the carve-first body is inlined into the same translation unit —
  adding `.text` to the default production build — or it is outlined behind a
  call, changing the default function's code layout/Ir;
- the refill closure signature change required by §1.3–1.5 (tagged outcome)
  changes the default path's code even before any dispatch exists.

Each of these shows up as nonzero Ir in the affected IAI cell(s) and/or
normalized-`.text` inequality. The requested **ghost-zero-cost** property —
byte-exact default `.text` and exactly zero Ir in every default cell — is
therefore **not satisfiable by a runtime bool dispatch**, unless the default
`.text` can be proven completely untouched (e.g. full compile-time
specialization so the default binary literally does not contain the opt-in
path — P419 §4 notes a runtime config object is not a generic const, so full
const specialization may not be achievable given shared code, and labels this
honestly).

This is exactly P419 §4's own rejection clause: "if the mandatory exact-zero
(default-off) proof cannot be achieved, the design must be rejected." The
conflict is therefore not an implementation detail — **it decides whether the
design, as gated, can exist at all.**

### 6.3 Owner alternatives and the decision actually taken

The original alternatives (A reject runtime dispatch / B relax the gate to
`--allow-declared-runtime` / C function pointer) were evaluated against the
owner's P419 §7 recommendation. The owner decision, as implemented in task
#388, is a **two-level decision** (recorded here as the standing constraint
set):

1. **Feature level (compile-time).** The carve-first code is gated behind the
   new `carve-first` Cargo feature (`carve-first = ["alloc-global",
   "alloc-decommit", "fastbin", "sefer-alloc-core?/carve-first",
   "sefer-registry?/carve-first"]`), default OFF and NOT in `production`.
   With the feature OFF the opt-in code is cfg-excluded — a source
   observation only, NOT a measured zero-effect proof: the strict CI
   `node scripts/ghost_zero_cost.mjs --base origin/main --head <head>
   --require-ir` gate (WITHOUT `--allow-declared-runtime`) has not yet been
   run, so no byte-identity / zero-effect claim is established for the
   FEATURE-OFF build, just as for enabled builds.
2. **Runtime-bool level.** Inside a carve-first-enabled build the mode is a
   real runtime bool (`SeferConfig::carve_first`, default `false`, published
   process-level first-config-wins through `SeferAlloc::with_sefer_config`).
   **Disclosed residue (accepted by this decision):** with the flag false the
   behavior and count of the miss siblings are the pre-#388 refill/retry, but
   each magazine-miss sibling carries **one cold `carve_first_enabled()`
   branch** — exactly the load/compare/branch §6.2 predicted, paid knowingly
   and only on the miss path in enabled builds. Ordinary magazine hits and
   scalar calls carry no dispatch at all. The flag lives in the registry
   crate (`sefer_registry::registry::carve_first_flag`), outside every heap
   struct, so `HeapCore`'s static size pin stays satisfiable — the §4 pin
   (`assert!(size_of::<HeapCore>() <= 9472)`) is preserved; no NEW measured
   size has been performed (pin <=9472 only).

Constraints this decision fixes (all OBSERVED in the shipped tree):

- No `--allow-declared-runtime` gate relaxation was claimed; no exact-zero
  `.text`/Ir claim is made for enabled builds. Any future verification must
  state which level it measures.
- No second user control: the only knobs are the feature flag and the one
  bool; no cadence parameter.
- Explicit opt-in only, with the mandatory P336 warning (+86.4 MiB / ×1.72
  `wild` peak RSS; `grow64` 7–11% faster, x/b 0.892–0.934; `wild` 3–8%
  slower) — the memory-rule violation stands regardless of opt-in and is
  still auto-reported.
- Verification of the realized price on the shipped implementation is
  PENDING (no fresh G1 measurement in this documentation pass); the P336
  figures are prototype evidence only.

## 8. P336 price carried exactly (OBSERVED; P419 §7 citing
`docs/perf/P336_CARVE_FIRST_PROTOTYPE.md`)

- `grow64` x/b **0.892–0.934** → about **7–11% faster**.
- `wild` **3–8% slower**.
- Peak RSS **119.1–119.3 → 205.5–205.7 MiB** — **+86.4 MiB, ×1.72**
  (×1.724–1.726). Process RSS, not per-heap storage.
- Owner memory rule: a violation exists iff **both** peak-RSS **ratio > 1.10**
  **and** delta **> 64 MiB**. P336 `wild` breaches **both** →
  **explicit opt-in only**, with the mandatory warning (P419 §3 README draft,
  to be inserted only when implemented), **no default change**. If any
  runtime path is authorized at all, opting in is a precondition; the memory
  rule violation stands regardless of opt-in and is still auto-reported.

## 9a. Exact CI strings for the carve-first rows (documentation record — `.github` NOT edited)

The feature needs per-PR CI coverage, or the exact escape class of R29-16
(the missing `virgin-zero-skip` stub in the IAI feature string shipped
undetected) recurs: the gated test files compile only under
`carve-first + internals` (+ `bench-internals` for the p388/p419 oracle
files; `virgin-zero-skip` for `p419_carve_virgin_zeroed`). Grep evidence:
`virgin-zero-skip` appears today ONLY in `scripts/check-matrix.mjs` (lines
14 and 187, as the historical rationale); neither
`.github/workflows/ci.yml` nor `tests/ci_clippy_matrix_consistency.rs`
mentions it. `.github` is forbidden to edit in this task, so the exact
proposed rows are recorded here:

- `scripts/check-matrix.mjs` — EDITED in this task (warranted: the new
  `carve-first`-gated tests would otherwise have zero per-PR coverage).
  Eight new `PER_PR_ROWS` entries, all `check`/`test` kind (sharded via the
  runner; no `clippy`-kind row was added, because `clippy` rows are
  hand-transcribed into ci.yml and checked by
  `tests/ci_clippy_matrix_consistency.rs` — adding one without editing
  `.github` would break that test):
  - `check-carve-first-tests`, kind `check`, features
    `'carve-first internals bench-internals virgin-zero-skip lazy-commit-fault-injection'`,
    extraArgs `['--tests']` — a broad feature-conjunction `cargo check
    --tests`: the appended `--tests` makes it compile the lib/bins targets
    AND the integration test targets (`tests/p388_carve_first_flag.rs` +
    `tests/p419_carve_*.rs`). The explicit per-test `--test <name>` rows
    below REMAIN: each actually RUNS its file and carries that file's exact
    cfg conjunction; the broad row only adds compile coverage. Feature
    strings of every carve-first row match the `Cargo.toml` declared
    `[[test]]` targets' `required-features`. The `virgin-zero-skip` member:
    `p419_carve_virgin_zeroed` cfg-gates on it, so without a row carrying
    the exact string a missing stub/feature edge ships undetected (the
    R29-16 escape class). The `lazy-commit-fault-injection` member: the
    lazy-commit fault tests in the p419 carve files are cfg-gated on it, so
    this row carries it to compile those genuine fault cases where cfg
    allows.
  - `test-p388-carve-first-flag`, kind `test`, features
    `'carve-first internals bench-internals'`, target
    `--test p388_carve_first_flag`.
  - `test-p419-carve-result-contract`, kind `test`, features
    `'carve-first internals lazy-commit-fault-injection'`, target
    `--test p419_carve_result_contract`. The `lazy-commit-fault-injection`
    member: the `commit_charge_failure_is_prepared_commit_miss_not_capacity_miss`
    test (task #406 rename; it pins the commit-charge `PreparedCommitMiss`
    outcome, NOT a `CapacityMiss`) cfg-gates on it (plus Windows/non-NUMA),
    so this row carries it to
    run that genuine lazy-commit fault case where cfg allows.
  - `test-p419-carve-virgin-zeroed`, kind `test`, features
    `'carve-first internals virgin-zero-skip bench-internals'` (the
    Windows fault row adds `alloc-global lazy-commit-fault-injection` for
    the `mag_commit_miss_fallback_serves_zeroed_virgin_blocks` oracle,
    whose cfg requires both and which `lazy-commit-fault-injection` does
    NOT imply), target
    `--test p419_carve_virgin_zeroed`. The `bench-internals` member: the
    file's crate-level cfg requires it, and the MAG-path test reads
    `dbg_carve_first_readback`/counters (both bench-internals-gated) —
    without it the MAG test is compiled out and the row runs an empty
    binary.
  - `test-p419-carve-free-before-bump`, kind `test`, features
    `'carve-first bench-internals'`, target
    `--test p419_carve_free_before_bump`. Features = the file's
    crate-level cfg (carve-first + bench-internals).
  - `test-p419-carve-sidecar-prepare-retry`, kind `test`, features
    `'carve-first internals bench-internals lazy-commit-fault-injection'`,
    target `--test p419_carve_sidecar_prepare_retry`. The
    `bench-internals` member: the Stage-2 MAG-refill instrumented test
    (`dbg_carve_first_counters` + the fault hook) is bench-internals-gated
    and must not be compiled out by its row. The
    `lazy-commit-fault-injection` member: the
    `commit_miss_outcome_leaves_no_new_issued_blocks` test (task #406
    renamed the old resource-failure expectation; the file also carries the
    `stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place`
    Stage-0 mechanism oracle, same cfg) cfg-gates on it
    (plus Windows), so this row carries it to run that genuine fault case
    where cfg allows.
  - `test-p419-carve-outer-rescue-retry`, kind `test`, features
    `'carve-first internals bench-internals lazy-commit-fault-injection'`,
    target `--test p419_carve_outer_rescue_retry`. COVERAGE IS PARTIAL, NOT
    A FULL PIN (matching the matrix row's own note and the test file's
    honest-gap note): what the row tests is the no-progress rescue rollback
    (reserve-failure rollback arm: rollback with no retry), the no-ingress
    success arm and the resource-failure arm (rollback counted, no retry). The
    POSITIVE-PROGRESS rescue-retry arm (retry only on a capacity miss after
    a progress-making rescue drain, exactly once) is NOT exercised by the
    tests. Static reachability IS established: the delayed pending Large
    ingress survives the bounded 4-slot probe, then the full rescue scan
    makes progress. No test exercises it — this test does not
    deterministically construct that geometry. Features = the
    matrix row's full set: the file's crate-level cfg (carve-first +
    bench-internals) plus `internals` — the `resource_no_retry` test
    cfg-gates on `internals` (alongside `lazy-commit-fault-injection` +
    `windows` + `not(miri)`), so without that member it would be compiled
    out of the row. Windows-only caveat (recorded honestly): the
    `child_resource_no_retry` fault child is `windows`-gated, so it is NOT
    exercised when this row runs on Ubuntu; running that fault case must
    be assigned to a Windows runner by the owner.
  - `test-p419-carve-config`, kind `test`, features
    `'carve-first bench-internals'`, target `--test p419_carve_config`.
    Features = the file's crate-level cfg (carve-first +
    bench-internals).
- Proposed `.github/workflows/ci.yml` `clippy` job row (NOT edited, owner to
  apply) — inserted after `clippy (--features "alloc-global alloc-xthread")`:

  ```yaml
  - name: clippy (--features "carve-first internals")
    run: cargo clippy --lib --features "carve-first internals" -- -D warnings
  ```

  `--lib` like the other minimal-combination rows (`alloc-global
  alloc-xthread`): the plain `carve-first internals` string does not satisfy
  the `bench-internals`-gated tests, so `--all-targets` would fail for an
  unrelated reason; the gated tests are covered by the sharded rows above.

## 9. Evidence inventory (what was actually read)

- `docs/perf/P419_CARVE_FIRST_FLAG_DESIGN.md` (full, §§1–8).
- `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs`
  830–915 (`try_carve_batch`).
- `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs`
  850–890, 431–525 region, 842–880 (refill + rescue).
- `crates/core/sefer-registry/src/registry/heap_core/core.rs` 240–280 (9472
  pin).
- `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs`
  294–520 (`prepared`/`leaf_prepared`/`prepare_leaf_only`/`promote`/`prepare_range`).
- `src/global/sefer_alloc/core.rs` 140–321 (`with_config`, binding semantics).
- `scripts/ghost_zero_cost.mjs` header, 50–70, 297–395 (build, normalization,
  `--require-ir`, `--allow-declared-runtime`, SKIP cases).
- `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs`
  194, 352–478 region, 478/512/555 (discovery-before-carve order).

Nothing in this document reports a run of any test, build, benchmark, or
binary; no such run was performed (the single executed command is the
project's own `node scripts/ghost_inventory.mjs --check --report`, the
mandated ghost-inventory verification, GREEN after this amendment).

---

## Split note — §§11–17 moved to the amendments companion

To honor the 1000-line per-file documentation limit, P420 sections 11–17 (the zero-trust and independent-review amendment rounds) now live in the companion file [`P420_CARVE_FIRST_IMPLEMENTATION_AMENDMENTS.md`](P420_CARVE_FIRST_IMPLEMENTATION_AMENDMENTS.md), starting at the exact heading `## 11. Amendment — zero-trust review round 1`. Section numbers are preserved there unchanged; references below to §11–§17 resolve to that companion ("P420-A §N").
