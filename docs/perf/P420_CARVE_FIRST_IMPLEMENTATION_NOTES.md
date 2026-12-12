# P420 — Carve-First Flag: Staged Implementation / Decision Notes (task #388)

Status: **documentation portion of task #388 only** (this revision: P420
status update after the staged implementation landed under the `carve-first`
Cargo feature; README/rustdoc/open-items/CI-string rows). No cargo/build/test/
benchmark/binary was run while writing it. The former §6 runtime-vs-feature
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

### 1.3 Design contract (from P419 §2) — three distinct outcomes

1. **carved n > 0** — success, possibly a partial batch;
2. **capacity exhausted / no room** — clean, nothing mutated;
3. **resource failure** (commit / recommit / sidecar prepare) — a defined
   stop, not an implicit retry.

The tagged outcome must propagate from `try_carve_batch` through every
intermediate refill closure up to `refill_with_large_rescue` (e.g. a small
enum: carved / capacity-miss / resource-failure). Prefix rule: a resource
failure reached after a non-empty prefix inside one refill call is a **short
success** (prefix returned with its count, failure not surfaced in that call);
the helper never discards or re-fills an already filled prefix.

### 1.4 Exact outer rescue-retry predicate (design)

The outer helper may call refill a **second** time only when **all** of:

- (a) the first refill outcome is `CapacityMiss` — never `ResourceFailure`;
- (b) the rescue drain made progress (the drain must report whether it did;
  today's `usize`-discarding call at `hot.rs:879` does not);
- (c) no prefix of the request is already held — the first refill returned
  zero blocks, so the retry starts from a clean request;
- (d) it is the first and only retry in this call.

Anything else returns the failure outcome to the caller. Any retry after a
partial sidecar preparation must additionally be idempotent (§2) or have
rollback.

### 1.5 Stage-0 impact (INFERRED from OBSERVED signatures)

Stage 0's "three-outcome contract + activation diagnostic" cannot ship as a
behavior-preserving change without changing the refill closure signature
(`FnMut -> usize` → a tagged result) and threading it through
`refill_with_large_rescue` and every caller. That is a source change on the
default path and therefore also lands inside the §4/§6 zero-`.text` gate; it
cannot be validated in isolation.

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

- **Chosen direction (design-permitted): idempotent repeated prepare**, on
  the strength of the §2.2 leaf-layer proof — **conditional** on the owner
  accepting the §2.2 NOT-ESTABLISHED residual (upper layers unproven; rollback
  rejected as infeasible-to-prove within Stage 0).
- If the owner requires whole-path proof before any retry, then the retry
  predicate of §1.4 must be narrowed to **no retry at all after any partial
  prepare** until a feasibility probe proves the upper layers — in which case
  Stage 0 reduces to: outcome tagging + NO implicit second refill
  (`ResourceFailure` short-circuits) + short-success prefix rule, with no
  rescue retry under resource failure and rescue retry only under the §1.4
  predicate for clean capacity misses.

### 2.4 Stage-0 safety statement

Stage 0 **cannot** be implemented "safely and behavior-identically" in the
sense sometimes assumed: the outcome-tagging change itself alters the default
refill closure signature and thus the default-linked `.text` (§6 blocker),
and the retry semantics chosen here decide observable behavior under failure.
Both must be settled by the owner decision before Stage 0 code exists.

---

## 3. Config wrapper decision (design §3)

### 3.1 OBSERVED — current config surface

- There is **no `SeferConfig` type and no `with_sefer_config` in current
  code** (searched `src/` and `crates/`; the design's `SeferConfig` /
  `with_sefer_config` naming is unverified design, honestly labeled as such in
  P419 §3 "NOTE (honesty)").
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
  mode is actually active) must be **designed as part of Stage 1** —
  NOT ESTABLISHED today; no readback surface for a carve-first bit exists in
  current code.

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
    member: the `commit_charge_failure_is_resource_failure_not_capacity_miss`
    test cfg-gates on it (plus Windows/non-NUMA), so this row carries it to
    run that genuine lazy-commit fault case where cfg allows.
  - `test-p419-carve-virgin-zeroed`, kind `test`, features
    `'carve-first internals virgin-zero-skip bench-internals'`, target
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
    `failure_outcome_leaves_no_new_issued_blocks` test cfg-gates on it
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
    tests and its production reachability is NOT established either way —
    the row pins the file's compile/run, not that behavior. Features = the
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

## 11. Amendment — zero-trust review round 1 (2026-12-10): both findings fixed

### 11.1 Capacity-miss fallback restored to the previous order (P419 §1)

The first implementation cut returned null on a capacity miss whose rescue
drain made no progress, losing free-block discovery in small segments. Fixed:
a `CapacityMiss` outcome — a CLEAN miss, the room head-check mutated nothing —
now falls through to the ordinary legacy free-before-bump refill,
`HeapCore::refill_magazine_slow_legacy_tail` /
`..._legacy_tail_virgin` (`crates/core/sefer-registry/src/registry/heap_core/
alloc/carve_first.rs`), which duplicates the exact post-depot body of the two
miss siblings (bounded Large-only drain → discovery-first
`refill_class_bump[_virgin]_state_internal` under `refill_with_large_rescue`
→ `finish_magazine_refill`), cfg-gated so the feature-off bodies themselves
stay untouched and feature-off codegen is unchanged.

The distinction the review demanded is now explicit in the code and docs:

- the **carve attempt's clean capacity miss** is the entry condition for the
  legacy fall-through ("any other outcome → previous order");
- the **explicit outer post-rescue retry predicate** of §1.4 lives ENTIRELY
  inside the legacy tail's `refill_with_large_rescue` contract (first refill
  zero → one rescue drain → exactly one retry; capacity-miss-only entry,
  zero prefix, single attempt). The carve-first layer adds no retry of its
  own;
- a `ResourceFailure` NEVER reaches the legacy tail: no implicit second
  refill, no silent re-run of a possibly-partial prepare (the §2
  NOT-ESTABLISHED residual is respected, not assumed away). Bench counters
  updated accordingly: `CARVE_FIRST_RESCUE_FALLBACKS` counts the
  capacity-miss fall-through; `CARVE_FIRST_ROLLBACKS` counts ONLY resource
  failures.

### 11.2 Default configs settle FALSE on the cold chains

The first cut published only from `with_sefer_config`'s siblings, so a
process whose first materialised config came from `SeferAlloc::new()` /
`with_config()` left the cell unset and a later conflicting
`carve_first(true)` could wrongly win. Fixed, all under
`cfg(feature = "carve-first")` (feature-off bodies byte-identical):

- `bind_slow_tagged_with_config` (`src/global/tls_heap.rs`): the default
  chain's cold TLS bind now publishes `false` before the unchanged claim;
  the `not(carve-first)` twin keeps the pre-#388 body verbatim.
- `crates/core/sefer-registry/src/fallback.rs`: `heap_ptr_impl`'s cold
  materialisation winner publishes `false` when it materialises WITH a
  config and the caller has not already published an explicit value
  (`FallbackInitContext::carve_already_published`, set only by
  `with_heap_config_carve` — so an explicit `SeferConfig` value is never
  answered by a spurious conflicting false, which would mis-count a
  first-config conflict); `with_heap_config` additionally publishes `false`
  on its entry so a fallback materialised WITHOUT a carve-aware chain (e.g.
  the internals-only `heap_ptr()` probe) cannot leave the cell unset. The
  TLS fast hit and every magazine hit still perform no flag access. A
  failed (OOM) materialisation publishes nothing — a later config may still
  settle the cell.

### 11.3 CAS orderings corrected

The settle is now `compare_exchange(UNSET, v, AcqRel, Relaxed)`: AcqRel
success publishes the choice AND joins any prior winner's publication;
Relaxed failure ordering is valid because the loser only re-enters the
settled fast path (its next observation is a fresh load, not a data
dependency on the failed CAS), and the failure ordering never exceeds the
success ordering as `compare_exchange` requires. The P388 scope ordering
set and the `p388/first-config-publish` rule site were updated, the
`ok.rs`/mutant fixtures amended, and `node scripts/ghost_inventory.mjs
--check --report docs/verification/GHOST_INVENTORY.md` re-run GREEN
(0 gaps, 0 double claims, 0 dead scopes, 0 protocol errors; report
regenerated).

### 11.4 Two-level owner resolution (readback truth table)

The process-level cell is the SINGLE owner-resolved value; each
`SeferConfig.carve_first` (including the implicit `false` of `new()` /
`with_config()`) is only a publication candidate on the cold chain:

- no config materialised yet → readback `None` (prototype off);
- first materialisation on ANY chain settles the cell to its value,
  permanently;
- later conflicting values are absorbed, never reconfigure, and
  (bench-internals only) count one `CARVE_FIRST_CONFIG_CONFLICTS` event;
- the miss path consults ONLY the settled cell (Acquire load, cold route).

This lifts `with_config`'s documented per-slot/per-thread/fallback
first-to-bind-wins semantics to the process level and closes §3.2's
"conflict detection/readback undesigned" gap. The still-gated items of
§10/§6.3 (Stage 3+, `production` promotion, the mandatory exact-`.text`
feature-off zero-cost run) are unchanged and NOT executed here.


---

## 12. Amendment — zero-trust review round 2 (2026-12-10): ghost-zero-cost and
## the tagged legacy refill contract

### 12.1 Fallback chain restored to cfg-split verbatim bodies (no shared inner)

The round-1 fix routed the DEFAULT `with_heap_config` body through a shared
`with_heap_config_inner` even with `carve-first` OFF — a default-linked
`.text` change violating the exact ghost-zero-cost gate. Fixed:

- `with_heap_config` exists as TWO cfg-split bodies: the pre-#388 body
  VERBATIM under `cfg(all(alloc-decommit, not(carve-first)))` (including the
  restored original `heap_ptr_with_config` helper, also verbatim), and a
  feature-on sibling under `cfg(all(alloc-decommit, carve-first))` that
  duplicates the body with exactly one added publication step. NO shared or
  extracted body exists between them; the feature-off build compiles the
  original text unchanged.
- The former `with_heap_config_inner` extraction is deleted;
  `with_heap_config_carve` (feature-on only) carries its own inline body
  with `carve_already_published: true`.

### 12.2 Publication semantics: default false publishes only if unset

The round-1 `with_heap_config` entry called `publish_carve_first(false)`
unconditionally on EVERY fallback allocation — after an explicit
`carve_first(true)` settled, each call counted a first-config conflict, and
the `heap_ptr_impl` fallthrough context could double-count. Fixed with a new
`publish_carve_first_if_unset(value)` in
`crates/core/sefer-registry/src/registry/carve_first_flag.rs`: it publishes
ONLY while the cell is UNSET (readback `None`), through the same
AcqRel-success/Relaxed-failure settle CAS, and NEVER counts a conflict —
after any settle it is a Relaxed-load no-op. All DEFAULT publication sites
(the default TLS cold bind `bind_slow_tagged_with_config`, the feature-on
`with_heap_config` entry, and the `heap_ptr_impl` cold materialisation
winner) route through it, so default chains can neither spam nor
double-count; the EXPLICIT path (`with_sefer_config` siblings,
`with_heap_config_carve`) keeps `publish_carve_first`'s conflict accounting
for genuinely conflicting explicit configs (per-publication semantics,
matching the pre-existing per-call `fallback_config_conflicts` precedent).
A failed (OOM) materialisation still publishes nothing.

### 12.3 Tagged legacy refill for the enabled path (P419 §1.4, exact)

The round-1 capacity-miss fallthrough reused the unchanged
`refill_with_large_rescue(FnMut -> usize)`, which retries on ANY zero — so a
resource failure inside the legacy fallback (e.g. a post-reserve carve
commit/prepare failure) could be silently retried, violating the
feature-enabled contract. Fixed with a feature-only tagged refill in the
substrate:

- `crates/core/sefer-alloc-core/src/alloc_core/small/
  alloc_core_small_refill_impl.rs` (NEW, mechanical-split home of
  `refill_class_bump_impl`, moved VERBATIM from
  `alloc_core_small_magazine.rs` — the only body additions are
  `#[cfg(feature = "carve-first")]` tag markers that compile out without the
  feature, so default codegen is unchanged):
  `refill_class_bump_state_tagged` /
  `refill_class_bump_virgin_state_tagged` return
  `CarveFirstOutcome::{Served(filled), CapacityMiss, ResourceFailure}` with
  classification ALL THE WAY THROUGH the refill: drain/cursor/carve
  `Err(())` prepare failures and a carve `Ok(0)` with room at the bump cursor
  (recommit/commit-charge failure — via the new pure
  `AllocCore::carve_first_room_probe`) are ResourceFailure; a clean
  exhaustion with nothing served is CapacityMiss — INCLUDING the failed
  small-segment RESERVATION route (reserve exhaustion / reservation-table /
  reservation-OOM with zero prefix: a clean, nothing-mutated reserve route,
  rescue-eligible per §1.4, NOT a ResourceFailure — this corrects the
  misclassification first written here); ANY non-empty prefix (including one
  that a later resource failure interrupted) is a SHORT success
  `Served(filled)`.
- `crates/core/sefer-registry/src/registry/heap_core/alloc/carve_first.rs`:
  the legacy tails (`refill_magazine_slow_legacy_tail[_virgin]`) now run the
  tagged refill in the ordinary free-before-bump order and apply the exact
  P419 §1.4 predicate: retry only if the first result is a CapacityMiss, the
  rescue drain made progress (`> 0`), the prefix is zero, and only ONCE; the
  retry is itself tagged, so a resource failure inside it can never loop.
  `refill_with_large_rescue` is NOT used anywhere on the enabled
  carve-first path.
- The bool=false feature-enabled path is untouched: it still runs the
  unchanged legacy `refill_with_large_rescue` helper with its pre-#388
  behavior and count. Feature-off builds are untouched (`hot.rs` bodies
  unchanged; the moved impl's cfg markers compile out; the file split is
  code-movement only).
- Ghost inventory: the P395 slow-path scope and rules were re-pointed at the
  new file for the moved `refill_class_bump_impl`; a new P388 rule
  (`p388/default-false-if-unset`) pins the if-unset publication;
  `node scripts/ghost_inventory.mjs --check --report` is GREEN (0 gaps,
  0 double claims, 0 dead scopes, 0 protocol errors) and the report was
  regenerated. No cargo/build/test/benchmark was run.


---

## 13. Amendment — independent review: settlement only AFTER successful
## materialization/bind (2026-12-10)

Round 2 still published each chain's candidate BEFORE the heap existed (the
default TLS bind published false before the claim; the fallback entry
published before the pointer/OOM). A failed or contending default candidate
could therefore settle a false ahead of a config whose heap actually
succeeds — the reviewer's first-config semantic finding. Fixed; every
publication now happens only after the chain's heap actually exists:

- **TLS (`src/global/tls_heap.rs`)**: `bind_slow_tagged_with_config` and
  `bind_slow_tagged_with_sefer_config` run the unchanged
  `claim_lease_with_config` / `finish_bind` FIRST and publish only when the
  result is `CurrentHeap::Own` (a slot actually materialized): the default
  chain and the `SeferConfig` chain through the same first-config-wins
  publication of the resolved value (`false` for `new()`/`with_config()`
  without an explicit knob); a later configuration that conflicts with the
  value already published settles nothing and is counted as a conflict in a
  `bench-internals` build A `Fallback` resolution (process
  exit, saturation, registry exhaustion, claim failure) publishes NOTHING
  here — that arm settles through the config-aware fallback route below.
  The `not(carve-first)` twin of `bind_slow_tagged_with_config` keeps the
  pre-#388 body verbatim.
- **Fallback (`crates/core/sefer-registry/src/fallback.rs`)**:
  `FallbackInitContext` now carries the chain's publication CANDIDATE
  (`carve_candidate: Option<bool>` — `Some(false)` for the default chains,
  `Some(explicit)` for the `SeferConfig` chains, `None` for the config-less
  probes) replacing the round-2 `carve_already_published` flag. The WINNING
  cold initializer publishes the candidate after `HeapCore::new_with_config`
  succeeded and BEFORE the READY publish — an explicit candidate during
  initial construction is published by that winner itself, so a default
  false can never race ahead of it, and a failed (OOM) or contending
  candidate publishes nothing. On an ALREADY-READY fallback the callers
  (`with_heap_config`, `with_heap_config_carve`) publish their candidate
  only after a non-null heap pointer; same-value republication is an
  idempotent no-op (never counted), a conflicting settled value is absorbed
  and counted, never reconfigured. The pre-#388 `not(carve-first)` bodies
  (`with_heap_config`, `heap_ptr_with_config`) remain byte-identical.
- **Scope test** (`tests/p388_carve_first_flag.rs`): the conflicting-config
  step now runs on a FRESH thread so its first allocation actually binds a
  slot (a same-thread second config would be a TLS fast hit and — correctly
  — publish nothing); the assertion is updated to "at least one absorbed
  conflict" and the doc header states the settlement-after-success rule.
- **Ghost catalog**: P388 I3/I5 rewritten to the settlement-after-success
  rule and `publish_carve_first_if_unset` added to the protocol's prod
  list; `node scripts/ghost_inventory.mjs --check --report` GREEN (0 gaps,
  0 double claims, 0 dead scopes, 0 protocol errors; 95 prod paths).
  No cargo/build/test/benchmark was run.

Readback truth table (supersedes §11.4's timing column): the cell settles
to the value of the FIRST chain whose heap/binding actually SUCCEEDS;
candidates on failed or contending chains vanish without effect; after any
settle, later chains are absorbed (explicit conflicts counted, defaults
silent).

---

## 14. Amendment — independent review round 3 findings (2026-12-10): documentation only

> This section records findings from an independent review, re-checked here
> against the CURRENT source of this worktree. No cargo/build/test/benchmark
> was run; a compile-success claim is therefore NOT ESTABLISHED anywhere
> below, and current-source presence of a fix is reported as OBSERVED text,
> not as a verified build.

### 14.1 (a) Four build blockers — current source state of each (REVISIT 2026-12-10: all four OBSERVED fixed in current text; build still NOT ESTABLISHED)

All four former blockers are OBSERVED fixed in the CURRENT source of this
worktree. What remains NOT ESTABLISHED for all four is only that the tree
compiles clean under `carve-first` (+ `internals`/`bench-internals`): no
cargo/build/test/benchmark was run by this or the prior pass, and no
capc/build result exists in this tree to cite. Current-source state of
each:

- **Missing `mod carve_first`** — OBSERVED fixed: the registry declaration
  exists at
  `crates/core/sefer-registry/src/registry/heap_core/alloc/mod.rs:6`
  (`mod carve_first;`) and the file
  `crates/core/sefer-registry/src/registry/heap_core/alloc/carve_first.rs`
  exists (first cfg site at its line 69).
- **`SeferConfig` derives unsupported equality** — OBSERVED fixed:
  `src/global/sefer_alloc/sefer_config.rs:33` derives `#[derive(Debug, Clone,
  Copy)]` on `SeferConfig` — NO `PartialEq`/`Eq` is derived today (the
  review's "unsupported equality" derive is not present in current text;
  whether the derives present are well-formed is NOT ESTABLISHED without
  a build). No grep hit compares `SeferConfig` values with `==` in
  `tests/` or `examples/`, so no current consumer needs the derive.
- **Judge imports missing root re-export (dispatch path)** — OBSERVED:
  `examples/g1_wild_judge/carve_first_diag.rs` dispatch resolves through
  `sefer_alloc::SeferAlloc::dbg_carve_first_counters/_readback`, which are
  defined `#[cfg(all(feature = "carve-first", feature =
  "bench-internals"))]` at `src/global/sefer_alloc/core.rs:487, 498` on
  the public `SeferAlloc` impl (`src/lib.rs:410` carries the
  `alloc-global` + `carve-first` gate on the module; `SeferAlloc` is the
  established root re-export). INFERRED: under the judge's feature string
  the imports resolve in the current text; resolution is INFERRED, not
  proven by any compile.
- **`unsafe fn` needs local allow (item allow)** — OBSERVED fixed:
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/
  alloc_core_small_carve_first.rs:118` carries
  `#[allow(unsafe_code)] // #388: unsafe fn boundary ...` directly above
  `pub unsafe fn carve_first_magazine_attempt`, satisfying the crate-root
  `#![cfg_attr(feature = "alloc-core", deny(unsafe_code))]`
  (`crates/core/sefer-alloc-core/src/lib.rs:23`). OBSERVED: further local
  `#[allow(unsafe_code)]` seams exist at lines 154, 191, 223 of the same
  file.

NOT ESTABLISHED for all four: that the tree as of today compiles clean
under `carve-first` (+ `internals`/`bench-internals`). Only a build proves
that, and this documentation pass runs none.

### 14.2 (b) Runtime-false semantic regression in the shared refill loop — FIXED in CURRENT source (structure OBSERVED; no build/test proof yet)

OBSERVED, CURRENT source (`crates/core/sefer-alloc-core/src/alloc_core/
alloc_core_small_refill_impl.rs`, the shared `refill_class_bump_impl`
loop): the review's required correction **is now present in the text**, in
a stricter form than the earlier per-exit gating: the entire zero-carve
classification/probe block is gated on the selection flag itself.

- `refill_class_bump_impl` takes a cfg-gated `carve_first_selected: bool`
  parameter (`alloc_core_small_refill_impl.rs:84`) plus a cfg-gated
  `tag: &mut CarveFirstOutcome` out-param (line 93).
- BOTH `try_carve_batch` `Ok(0)`-with-room sites are guarded by
  `#[cfg(feature = "carve-first")] if n == 0 && carve_first_selected`
  — pre-reserve site at lines 313–335, post-`reserve_small_segment` site
  at lines 381–400. Inside the guard: `carve_first_room_probe`
  classifies the exit — room ⇒ `*tag = ResourceFailure; return filled;`
  (defined stop, no implicit retry); no room ⇒ `*tag = CapacityMiss`
  and the loop continues.
- When `carve_first_selected` is **false**, the whole `if n == 0 && ...`
  condition fails: NO room probe runs, NO tag is written, NO early
  return happens, and control falls through to the pre-#388
  reserve/retry route (the fresh-segment `break` below) exactly as
  before. The inline Task #420 comments at lines 323–331 and 388–396
  state this ("`false` runs no probe and writes no tag"); the
  *exact-text/byte identity* of that fall-through vs pre-#388 is NOT
  ESTABLISHED — only the source structure is observed.
- The TWO TAGGED wrappers pass `true`:
  `refill_class_bump_state_tagged` (`#[cfg(feature = "carve-first")]` at
  line 499) and `refill_class_bump_virgin_state_tagged` (combined
  carve-first + … cfg at lines 545–549).
- The TWO LEGACY untagged wrappers in
  `alloc_core_small_magazine.rs` pass `false` into the same
  `refill_class_bump_impl` (cfg sites at lines 198 and 315), threading a
  local `ignored_tag` that — with the flag false — is never even
  classified at the two room sites.

The review's required correction (quoted in the prior revision of this
section, retained in git history) is therefore APPLIED in current text.
NOT ESTABLISHED: (1) any build or test run proving the corrected loop
behaves as written — no compile/test result exists in this tree; (2)
whether the feature-on/flag-false configuration yields byte-exact
`.text`/Ir vs pre-#388 — only the ghost-zero-cost run could prove that,
and none was run.

### 14.3 (c) Readback tests: cold-bind ordering, short-success honesty, progress-rescue reachability

- **Cold-bind before readback** — OBSERVED, CURRENT source: the readback
  assertion sits AFTER the first successful allocation in the
  alloc-binding tests, because `SeferAlloc::with_sefer_config` is a
  `const fn` constructor that publishes NOTHING — the readback settles
  only inside the winning fallback initializer during the first real
  allocation/bind (the in-file comments cite
  `src/global/sefer_alloc/core.rs:357` and
  `crates/core/sefer-registry/src/fallback.rs:329`/`:990`).
  `tests/p419_carve_config.rs` INTENTIONALLY asserts the `None` sentinel
  FIRST (line 70, "no config has run in this fresh process"), then
  constructs the config at line 77 and cold-binds before asserting
  `Some(true)`. `tests/p419_carve_virgin_zeroed.rs`: the virgin
  `alloc_zeroed` (the cold bind) runs at line 243 and the `Some(true)`
  readback assertion at lines 245–249 — i.e. AFTER the first successful
  allocation, with the in-file comment (lines 236–242) explaining that a
  pre-allocation read would observe `None`.
  `tests/p419_carve_sidecar_prepare_retry.rs`: the cold-bind Large
  allocation runs at line 279 and the `Some(true)` readback assertion at
  lines 281–285, with the note at lines 267–274 stating the assertion
  "sits AFTER the cold-bind Large allocation … never directly after
  construction". The §13 settlement-after-success rule is satisfied in
  current text. Any future reordering that reads the readback before the
  first successful bind would measure `None` and silently vacate the
  assertion.
- **Result-contract short-success case** — OBSERVED, CURRENT source:
  `tests/p419_carve_result_contract.rs` `served_prefix_is_short_success`
  (line 124) now GENUINELY CONSTRUCTS a partial room: after the full
  16-block serve and an all-slots-distinct check, the test carves
  1-block runs in a loop (lines 164–174) until the remaining room lands
  in the true-partial window `1..=15` blocks (asserted at lines 175–177),
  then issues a 16-block request against that room and asserts
  `Served(room_blocks)` with `1 <= room_blocks <= 15` (lines 178–184),
  plus distinctness/no-cursor-reuse postconditions on the partial serve
  (lines 185–197). This is a real short-success scenario (request larger
  than what fits, prefix served), not merely full responses; the file
  header (lines 18–23) documents the genuine partial construction. The
  earlier "full response only" gap is RESOLVED in current text. Not
  covered by this scenario (and not claimed): a partial prefix served
  before a RESOURCE failure — that forcing still has no public fault seam
  for mid-range prepare refusal (the file's own DOCUMENTED GAP note).
- **Progress-positive rescue** — OBSERVED, CURRENT source
  (`tests/p419_carve_outer_rescue_retry.rs`, HONEST-GAP note at lines
  56–70): the delta == 2 PROGRESS arm is stated as **NOT exercised by
  this test**, and "production reachability is NOT established here
  either way" — the file no longer claims the arm unreachable; it
  describes the arm's firing condition (a tagged-refill `CapacityMiss`
  while pending ingress survives the bounded hot probe,
  `LARGE_HOT_BUDGET == 4`, `sidecar_drain.rs:611`) and leaves the exact
  forcing sequence unconstructed. This matches this document's evidence
  rules: "unreachable" is not licensed by a budget-vs-scan argument
  alone. Whether the owner wants the arm CONSTRUCTED (an intentionally
  late pending Large slot) remains an open question (§14.7).

### 14.4 (d) P419 judge slot: four arms, two judge binaries — IMPLEMENTED in current source (no measurements yet)

OBSERVED, CURRENT source: the review's four-arm / two-binary slot is no
longer a bare requirement — the mechanism now exists end to end.

- **Arms** (`examples/g1_wild_judge/arm.rs`): `Arm::SeferCarve1`
  exists only under `cfg(feature = "carve-first")` and the slot-repair
  `sefer_carve0` arm was added — the EXACT `sefer_carve1` baseline
  config with `carve_first(false)` (arm.rs:45–51 comment, allocator at
  ~189–192), so the feature-on explicit-FALSE arm is measurable against
  the feature-on TRUE arm with one knob differing.
  `carve_first_requested(arm)` (arm.rs:208–214, `not(carve-first)`
  twin at 215–218) returns `Some(false)`/`Some(true)` for
  `sefer_carve0`/`sefer_carve1` and `None` elsewhere — the REQUESTED
  value is now a real, compiled field.
- **Requested/resolved reporting**
  (`examples/g1_wild_judge/carve_first_diag.rs`, lines 118–168):
  `readback_gate` (lines 118–140) fail-closes on any requested/resolved
  mismatch ONLY in the full `carve-first` + `bench-internals` conjunction
  (the readback API exists only there — `src/global/sefer_alloc/core.rs:
  487,498`); in a carve-first-only build WITHOUT `bench-internals` the gate
  silently SKIPS the fail-closed check (no telemetry available to check).
  `readback_json` (lines 148–168) emits `carve_first_requested` /
  `carve_first_resolved` for EVERY arm: full-conjunction builds resolve via
  the readback (and execute two post-timer reads); carve-first-only builds
  emit `carve_first_resolved: null` with
  `carve_first_readback_scope: "unavailable_without_bench_internals"`;
  `mi`, `sys` and every arm of the feature-off binary emit
  `carve_first_readback_scope: "not_applicable_binary_or_arm"` — the
  previously-absent separate requested/resolved JSON fields are OBSERVED
  present.
- **Build identity**: `binary_mode` (`feature_on`/`feature_off`) is
  emitted by the judge (`examples/g1_wild_judge/enabled.rs:780`) and
  keyed in the slot.
- **Slot workflow** (`docs/perf/p419/p419_slot.yml`): the job names
  "12 paired reps, **4 arms / 2 binaries**" (lines 86, 232); the smoke
  and paired-rotation steps enumerate the required (binary, arm, mode)
  triples `sefer`/`sefer_carve0`/`sefer_carve1`/`mi` across the
  feature_off and feature_on binaries (lines 132–147, 147–190).
- **Validator** (`docs/perf/p419/p419_slot_validator.py`): `ARMS` is
  exactly the four REQUIRED `(binary_mode, arm)` pairs —
  `(feature_off, sefer)`, `(feature_on, sefer_carve0)`,
  `(feature_on, sefer_carve1)`, `(feature_on, mi)` (lines 65–70) — with
  fail-closed required-arm coverage, binary_mode consistency,
  requested/resolved checks (lines 172–182), and the activation oracle;
  a reducer (`docs/perf/p419/p419_slot_reducer.py`) and a schema
  self-test (`p419_slot_extraction_selftest.py`) sit beside it.

NOT ESTABLISHED: that any run of this slot has produced records — no
measurement, log, or saved judge output exists in this tree; the slot is
an implemented mechanism with zero recorded results, and nothing here
was built or executed to change that.

### 14.5 (e) Matrix row and owner-action items

- **`check-carve-first-tests` now compiles the test targets via
  `extraArgs: ['--tests']`; per-test targets remain** — OBSERVED, CURRENT
  source (`scripts/check-matrix.mjs`): the broad row carries
  `extraArgs: ['--tests']`, appended by `rowToCargoArgs` after the
  subcommand/target/features flags and before any clippy `--` passthrough
  (validated as an array of nonempty strings; no shell strings), so the row's
  cargo argv is `check --features "carve-first internals bench-internals
  virgin-zero-skip lazy-commit-fault-injection" --tests` and the integration
  test targets (`tests/p388_carve_first_flag.rs` + `tests/p419_carve_*.rs`)
  are COMPILED by the broad row. The seven explicit per-test rows with
  concrete `--test` targets are present and unchanged — `test-p388-carve-
  first-flag`, `test-p419-carve-result-contract`, `test-p419-carve-virgin-
  zeroed`, `test-p419-carve-free-before-bump`,
  `test-p419-carve-sidecar-prepare-retry`,
  `test-p419-carve-outer-rescue-retry`, `test-p419-carve-config` — each
  actually RUNS its file and carries that file's exact cfg conjunction; the
  `runSelftest` now asserts the broad row's argv includes a standalone
  `--tests`, that no row's argv contains an `undefined`-derived value, and
  that `extraArgs` is an array of nonempty strings (no subprocess or cargo
  call in the self-test). Cargo.toml re-checked: all seven carve-first
  integration test targets are declared as `[[test]]` targets with
  `required-features` matching each row's feature string, so both the broad
  `--tests` compile and the per-test rows compile them as stated.
- **`.github` stays owner action** — OBSERVED unchanged: the §9a ci.yml
  proposal (lines 495-506) remains a proposal; nothing under `.github/`
  was edited (task constraint, re-affirmed).
- **Clippy manifest mismatch is owner action; NO clippy row added here** —
  OBSERVED
  (`tests/ci_clippy_matrix_consistency.rs:1-30`): the consistency test
  pins `.github/workflows/ci.yml`'s clippy steps to a hand-transcribed
  manifest list, and `--kind check --kind test` invocations EXCLUDE
  clippy-kind rows. Because this task may not edit `.github`, no
  carve-first clippy row is added manifest-side in this tree — adding
  one is owner action only, and the owner must edit ci.yml in the same
  change or the consistency test breaks.

### 14.6 (f) Exact cfg sites to audit, and `HeapCore` layout

OBSERVED (RE-SCANNED 2026-12-10, second re-scan after the §14.2
`n == 0 && carve_first_selected` gating and the slot-repair judge edits —
the prior snapshot was stale): the grep list of plain
`cfg(feature = "carve-first")` sites in this worktree — the audit list
(line numbers are the CURRENT text):

- `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/alloc_core_small_refill_impl.rs`
  (lines 37, 84 — the `carve_first_selected: bool` param —, 93 — the
  `tag` out-param —, 110, 176, 203, 251, 302, **313** and **381** — the
  two `if n == 0 && carve_first_selected` guards of §14.2 —, 370, 427,
  459, 499; plus a COMBINED cfg at lines 545–549 before
  `refill_class_bump_virgin_state_tagged`);
- `crates/core/sefer-alloc-core/src/alloc_core/mod.rs:159`;
- `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/
  alloc_core_small_carve_first.rs` (lines 64, 81, 205);
- `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/
  mod.rs:46,48`;
- `crates/core/sefer-alloc-core/src/alloc_core/small/
  alloc_core_small_magazine.rs` (lines 20, 198, 213, 215, 315, 326, 328);
- `crates/core/sefer-registry/src/alloc_core.rs:35`;
- `crates/core/sefer-registry/src/fallback.rs:176`;
- `crates/core/sefer-registry/src/registry/heap_core/alloc/mod.rs:6`
  (`mod carve_first;`);
- `crates/core/sefer-registry/src/registry/mod.rs:41` (the `carve-first` gate of
  the `carve_first_flag` module declaration);
- `src/global/sefer_alloc/core.rs` (lines 152, 211, 301, 355);
- `src/global/sefer_alloc/sefer_config.rs` (lines 33, 44, 75; path held by
  `#[path = "sefer_config.rs"] mod config;` in
  `src/global/sefer_alloc/mod.rs`);
- `examples/g1_wild_judge/arm.rs` (lines 158, 177, 182, 193, 207);
- `examples/g1_wild_judge/carve_first_diag.rs` (lines 74, 91, 113);
- `examples/g1_wild_judge/dispatch.rs` (lines 16, 28, 30, 90, 92, 152,
  154);
- `examples/g1_wild_judge/enabled.rs:78`;
- `tests/p419_carve_config.rs:1`, `tests/p419_carve_free_before_bump.rs:1`,
  `tests/p419_carve_outer_rescue_retry.rs:1`,
  `tests/p419_carve_result_contract.rs:1`,
  `tests/p419_carve_sidecar_prepare_retry.rs:1`,
  `tests/p419_carve_virgin_zeroed.rs:1`.

The plain list is NOT exhaustive: COMBINED and negated cfg sites also
exist — e.g. `crates/core/sefer-registry/src/registry/carve_first_flag.rs` (many
`carve-first` + `bench-internals` cfgs, lines 44–295),
`crates/core/sefer-registry/src/registry/heap_core/alloc/carve_first.rs:69`
and `.../alloc/hot.rs:853` (carve-first + alloc-global + fastbin),
`crates/core/sefer-registry/src/fallback.rs` (alloc-decommit ±
carve-first pairs, lines 189–969), `src/global/tls_heap.rs` (lines 490,
518, 761, 787), `src/global/sefer_alloc/core.rs` (lines 6, 8, 487, 498,
538–565), `src/lib.rs:410`, the `not(feature = "carve-first")` twins in
the judge files (`arm.rs:215`, `carve_first_diag.rs:76,100` and the
`not(all(...))` sites at 141/168/221/263, `dispatch.rs:32,94,156`,
`enabled.rs:80`), and the combined
`carve-first`+`bench-internals` cfgs of
`examples/g1_wild_judge/carve_first_diag.rs` (lines 134–263). Treat this
snapshot as a point-in-time scan; any further source edit re-stales it.

OBSERVED: the `HeapCore` size pin is unchanged —
`crates/core/sefer-registry/src/registry/heap_core/core.rs:271`
(`const _: () = assert!(size_of::<HeapCore>() <= 9472);`), and grep of
that file shows NO carve-first reference at all (the flag lives in
`sefer_registry::registry::carve_first_flag`, per §6.3/§12.2).
INFERRED from those two facts: feature OFF cfg-excludes all listed sites;
feature ON adds no heap fields. OBSERVED from source (facts.rs:120-126, 175-182, rules.rs:125-142):
cfg_of captures each `cfg` attribute's token stream via
`meta.require_list().tokens.to_string()`, and `TokenStream::to_string()`
events a space before each comma, so the bench-internals twins render as
`all(feature = "carve-first" , feature = "bench-internals")`. The catalog
cfg selectors for note_attempt/note_issue/note_rescue_fallback/note_rollback
were accordingly widened to
`feature\s*=\s*"carve-first"\s*,\s*feature\s*=\s*"bench-internals"`
(docs/verification/ghost-rules.json, rules p388/counter-attempt,
p388/counter-issue, p388/counter-rescue-fallback, p388/counter-rollback):
source-audit only, no ghost-lint run. The selectors still cannot match the
`not(feature = "bench-internals")` stub twins, whose cfg context is
`not(feature = "bench-internals")` and contains no `carve-first`, so
target() (rules.rs:135-141) resolves exactly one fn per rule. NOT
ESTABLISHED: no measured post-change `size_of::<HeapCore>()` exists in
this tree (the 9464 B `--all-features` figure is the pre-#388 record).
Compile/check rows were run (cargo check only, results not recorded here
as measurements); no new `size_of` measurement was taken, and no byte
identity is proven — layout identity is asserted from structure, not
measured, with the pin `size_of::<HeapCore>() <= 9472` retained.

### 14.6b Ghost-lint P388 rule audit (source-based only, NOT a pass claim)

Read-only audit of `crates/verify/ghost-lint/src/rules.rs`,
`crates/verify/ghost-lint/src/facts.rs`,
`crates/verify/ghost-lint/src/selftest.rs` and
`docs/verification/ghost-rules.json`. ghost-lint was NOT run here (no
selftest, no check), and the statements below are predictions from source
reasoning, not observed results.

- Engine (rules.rs:173-246): R1 pins a single site — exact expected count
  (default 1) of one site pattern in one target fn, plus per-hit ordering
  equality. R2 pins the whole fn: every ordered event must be consumed by
  some unused pattern from the `sites` multiset (over-consumption is a
  "not in the catalog table" violation) and every pattern must be consumed
  (unused pattern is a violation); ghost-nested events are excluded.
- target() (rules.rs:125-142) resolves exactly ONE fn per rule: `fn` path
  filter plus optional `cfg` regex over the fn's cfg context
  (facts.rs:175-182 — the cfg attributes' token strings joined with `" & "`);
  0 hits or >1 hits is an error surfaced as a rule violation, so the cfg
  selector is mandatory where cfg twins exist.
- selftest.rs: one fixture directory per catalog rule
  (`{"catalog": "<id>"}` in `rule.json`, retargeted at `$SRC`), each with
  `ok.rs` (must produce zero violations) and ≥1 `mutant_*.rs` (each must be
  rejected by exactly that rule id, honoring optional `// expect:` text);
  a case with no mutant fails, and every catalog rule without a case fails
  the selftest (selftest.rs:164-172).
- P388 shape (ghost-rules.json, nine rules): the flag rules
  (`p388/first-config-publish`, `p388/default-false-if-unset`,
  `p388/miss-path-query`, `p388/passive-readback`) are split into
  single-function inventories, and the diagnostics into five further
  single-function R2 rules: `p388/counter-attempt` (one Relaxed
  CARVE_FIRST_ATTEMPTS fetch_add), `p388/counter-issue` (Relaxed
  CARVE_FIRST_ISSUES fetch_add plus the guarded Relaxed
  CARVE_FIRST_BLOCKS_BEFORE_FIRST_DISCOVERY fetch_add),
  `p388/counter-rescue-fallback`, `p388/counter-rollback` (one Relaxed
  fetch_add each), `p388/counter-snapshot` (six Relaxed loads of the six
  counters in dbg_counter_snapshot). The four bench-internals twins carry
  the cfg selector `feature\s*=\s*"carve-first"\s*,\s*feature\s*=\s*"bench-internals"`
  (widened this task — see §14.6, TokenStream::to_string() renders a space
  before the comma), which isolates them from the
  `not(feature = "bench-internals")` stub twins whose cfg context lacks
  `carve-first`, keeping target() single-hit.
- Mutants: predicted to be rejected because any weakened ordering (e.g.
  AcqRel where Relaxed is required), reordered/extra/removed RMW, or extra
  load breaks either pattern consumption or the "not in the catalog table"
  direction of R2. This is source-reasoning ONLY: ghost-lint cannot be run
  in this tree/task, and no selftest or check output was observed. This
  subsection is NOT a pass claim.

### 14.7 Memory/speed owner questions (open, unanswered here)

1. The §14.2 correction (the entire `if n == 0` classification/probe
   block gated on `n == 0 && carve_first_selected`; legacy wrappers pass
   `false`, so no probe, no tag write, no early return) is OBSERVED
   PRESENT in current source (§14.2); it has NO build/test proof, and
   exact fall-through identity vs pre-#388 is not asserted. May it be
   validated against the feature-on/flag-false `.text`/Ir vs pre-#388,
   or only behaviorally?
2. The §14.3 short-success gap is RESOLVED in current text:
   `served_prefix_is_short_success` now constructs a genuine partial
   room `k = 1..=15` and asserts `Served(k)` (§14.3). No owner question
   remains on the rename-vs-construct fork. Remaining (NOT
   ESTABLISHED): no test run proves the scenario behaves as written.
3. Does the owner require the progress-rescue arm to be constructed via
   an intentionally late pending Large slot? The test file's wording is
   already corrected to "NOT exercised … production reachability NOT
   established either way" (§14.3), so only the construction decision
   is open.
4. The four-arm / two-binary P419 slot (§14.4) is IMPLEMENTED in
   current source (`p419_slot.yml`, `p419_slot_validator.py`,
   `p419_slot_reducer.py`, requested/resolved fields, `binary_mode`).
   Remaining owner question: authorize/execute an actual slot run (no
   records exist) — the validator and reducer themselves need no
   further owner gate.
5. The `extraArgs: ['--tests']` follow-up is IMPLEMENTED in
   `scripts/check-matrix.mjs` (§14.5): the broad `check-carve-first-tests`
   row now compiles the integration test targets, and the runner self-test
   asserts the standalone `--tests` argv. Remaining owner question (still
   open): whether the owner accepts the ci.yml clippy row +
   `ci_clippy_matrix_consistency` update as a single owner-side change
   (no clippy row was added manifest-side in this task, and `.github` was
   not edited).
6. For §14.6: does the owner want a fresh measured `size_of::<HeapCore>()`
   under `carve-first` ON (and OFF) recorded in the next code-touching
   pass, given no measurement exists today?

---

## 15. Amendment — honest cost wording for the carve-first claims (2026-12-10, documentation only)

> Docs-only pass (README carve-first section/feature-table wording and this
> document). No source, `.github`, build, test, or benchmark change. Line
> numbers cited below were read in this worktree on 2026-12-10.

This amendment replaces any earlier wording that (a) asserted
"byte-for-byte identical" `.text`/Ir for any configuration, or (b) summarized
the enabled-build residue as "one branch". The accurate statements:

1. **Feature OFF = cfg-exclusion, not a measured identity.** With the
   `carve-first` feature OFF the carve-first code is cfg-excluded, so there
   is no flag read, branch, or body in the build. **No byte-identical
   `.text`/Ir claim is made for ANY configuration** until the strict CI gate
   has actually run: `node scripts/ghost_zero_cost.mjs --base origin/main
   --head <head> --require-ir` **without** `--allow-declared-runtime`
   (§6.1). Until that run exists and passes, byte identity is NOT
   ESTABLISHED, for the feature-off build just as for enabled builds.
2. **Feature-on, flag-false residue is once per refill miss.** Each
   magazine-miss sibling carries one cold `carve_first_enabled()`
   load/compare/branch, evaluated once at the refill miss — not per block,
   not on magazine hits, and not on scalar calls.
3. **G1 judge reader diagnostics — availability is feature-conjunction-
   dependent.** The readback/counters APIs both require the full
   `carve-first` + `bench-internals` conjunction
   (`src/global/sefer_alloc/core.rs:487,498`). In a FULL-CONJUNCTION judge
   build, each applicable record (feature-on build, sefer-config arms)
   performs **two Acquire atomic loads** of the process-level flag cell
   after the timer stops: one from `carve_first_diag::readback_gate(arm)`
   (enabled.rs:506, which calls `SeferAlloc::dbg_carve_first_readback()`)
   and one from `carve_first_diag::readback_json(arm)` (enabled.rs:782,
   calling the same readback a second time). In a carve-first-only build
   WITHOUT `bench-internals` the readback API is unavailable: the
   fail-closed gate check is silently skipped and `readback_json` emits
   `carve_first_resolved: null` with
   `carve_first_readback_scope: "unavailable_without_bench_internals"` —
   NO flag load is performed. For `mi` arms and feature-off binaries the
   helpers return the n/a sentinel without any load. These are
   post-timer measurement/diagnostic plumbing, NOT the performance path
   and NOT part of any allocator cost claim.
4. **Fallback-chain publication lookup — exact atomic accounting, NOT "one
   branch".** The one-time cell publication happens only on a successful
   cold TLS/fallback bind, but the fallback helper
   `with_heap_config_carve` runs on **every fallback allocation** and calls
   `publish_carve_first` (`crates/core/sefer-registry/src/fallback.rs:990`)
   before taking the fallback lock. Per
   `crates/core/sefer-registry/src/registry/carve_first_flag.rs:106-166`:
   - always: one **Relaxed load** of the flag cell (line 116);
   - cell UNSET: the settle `compare_exchange(UNSET, v, AcqRel, Relaxed)`
     runs once (publication, not repeated per call);
   - cell settled, `bench-internals` ON: a **second Relaxed load** plus a
     compare, and — only when the settled value differs from the publishing
     value — one Relaxed `fetch_add` on `CARVE_FIRST_CONFIG_CONFLICTS`
     (lines 120–123);
   - cell settled, `bench-internals` OFF: only the single first Relaxed
     load.
   This lookup exists only on the fallback heap chain (TLS-cached heaps
   never execute it) and must be described with this exact accounting, never
   as "one branch".
5. README's carve-first feature-table row and "Cost when disabled" section
   were reworded to the same four statements in this pass.
