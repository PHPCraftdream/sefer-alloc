# P419 — Carve-First Magazine Refill Behind an Explicit Flag: Design (task #387)

Status: design document, English. Evidence-honest: OBSERVATION vs INFERENCE is marked
explicitly. No code change and no measurement is performed by this document; every
measurement it cites is either the historical P336 prototype run or the recorded
P419 §7.1 slot figures (no new measurements were taken for this reconciliation).
Historical-status note (task #406, 2026-12-12): the §2 outcome contract and the
§1/§6 Stage-0/1/2 plan were subsequently IMPLEMENTED under the `carve-first`
feature (tasks #388/#406) — implementation and test status is recorded in P420
(`docs/perf/P420_CARVE_FIRST_IMPLEMENTATION_NOTES.md`) and in its amendments
companion ("P420-A", `docs/perf/P420_CARVE_FIRST_IMPLEMENTATION_AMENDMENTS.md`):
P420 §§11–17 (all amendment/review rounds, incl. §12.3, §13/§14, §16, §17) live
in P420-A after the 1000-line file split; references below to "P420 §11–§17"
resolve to P420-A. Passages below that
say "future", "to be implemented later", or "proposed" are kept as the
historical design-time record, not as pending work.

Source materials (all pre-established, cited in place):

- Prototype commit `93eec09ac`, exact patch `docs/perf/p336x/proto/p336_carve_first.patch`
  (lines 19–45), write-up `docs/perf/P336_CARVE_FIRST_PROTOTYPE.md`.
- Prior research `docs/perf/P417_SMALL_CURSOR_ABSENCE_RESEARCH.md` (lines 61–63, 47).
- P395 slowpath/compat research `docs/perf/P395_SMALL_SLOWPATH_RESEARCH.md`
  (§6 lines 1104–1183, §7 lines 1185–1229).
- Owner decision 2026-12-10: the mode is allowed ONLY behind a specific config flag,
  with a detailed price warning, and NO default change.

## 1. Mechanism and current code sites

OBSERVATION (patch `docs/perf/p336x/proto/p336_carve_first.patch`, lines 19–45,
commit `93eec09ac`): the prototype changes exactly one site — the magazine refill
path. When the refill runs with issue state `MAG` (magazine fill), it tries
`try_carve_batch` FIRST, before any free-list drain or discovery. It returns
immediately whenever the carve produced `n > 0`, even if the batch is partial.
Any other result (zero, or `Err`) falls through to the legacy refill logic
unchanged. All scalar (non-refill) paths are untouched.

OBSERVATION — the two scalar entry paths that a shipped carve-first mode must
address, in `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs`:

- Normal `alloc_small`, lines 109–139: (1) pop the current segment free list,
  (2) `alloc_small_via_discovery` (cursor + scan of other owned segments),
  (3) on a cold miss, `prepare_current_carve` then `carve_block_with_refill`
  — per the verified source
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs:52-86`,
  this step carves the caller's block AND additional blocks into that
  segment's `BinTable`; it does NOT refill the magazine — (4) reserve a fresh
  small segment and retry once.
- Virgin sibling `alloc_small_with_virgin`, lines 214–245: identical order,
  but it reads the current segment's `payload_virgin` bit before carving and
  returns `(ptr, cur_virgin)`; under `virgin-zero-skip` and `cfg!(not(miri))`
  it reports virginity for freshly carved blocks.

OBSERVATION — shipped magazine refill order, in
`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs`
(lines 355–452, 478–497): the refill drains free blocks FIRST, in this order:
current segment free list, then cursor/discovery over other owned segments
(which also drains terminal sidecar publications), and only then bumps a fresh
batch via `try_carve_batch`. The reserve/retry sites are in the same file,
around lines 498–532: when the current segment has no room, a fresh small
segment is reserved and the carve is retried on it once.

INFERENCE (design requirement): the prototype's carve-first order inverts
steps 1–2 and the carve step for `MAG` refills only. P336 measured ONLY the
magazine refill path; the two scalar entry paths were NOT reordered in the
prototype and were NOT measured. Stage 1 scope is therefore:

- Magazine refill with issue state `MAG` (opt-in, carve-first): exactly the
  P336 ordering — try `try_carve_batch` FIRST, before any free-list drain or
  discovery; if the carve returns `n > 0`, return immediately (even if the
  batch is partial). If the carve returns no room, a commit-charge miss
  (an `Ok(0)` with room at the bump cursor), or a resource failure, the
  follow-up behavior follows the new outcome contract in §2. This is an
  explicit, opt-in BEHAVIORAL CHANGE: enabled MAG mode intentionally does NOT
  preserve free-before-bump, and it is also the memory-cost mechanism (more
  fresh carve/reservations — see the P336 RSS numbers in §7).
- OFF path and every mode in which carve-first is NOT selected: the existing
  free-before-bump order is preserved unchanged (free-list drain, then
  discovery, then bump carve).
- Ordinary scalar `alloc_small`: UNCHANGED in Stage 1. P336 did not measure it;
  the existing order (free list → discovery → carve on cold miss) stays. Scalar
  carve-first is a SEPARATE candidate only after its own measurement and
  explicit authorization; nothing in Stage 1 changes either scalar path.
- `alloc_small_with_virgin`: same as scalar — UNCHANGED in Stage 1; the virgin
  mask/zeroing behavior is preserved as-is. Nothing in Stage 1 changes the
  virgin scalar path either.

Risk stated explicitly (no proof): in enabled MAG mode, sidecar/remote ingress
discovered only via the ordinary scan is NOT drained before the first enabled
carve; it may be deferred until a later refill. Because bump space is finite,
a segment eventually runs out and a later refill will miss and discover the
ingress — but no fairness or starvation proof is established for this
deferral. The design must NOT claim that remote ingress is drained before the
first enabled carve.

Invariants, scoped explicitly:

Preserved in OFF/default mode (and in every enabled-mode carve return path
after a successful carve, per §2):

- Bump / live / output updates happen only after a fully successful prepare
  (and any commit/recommit) — OBSERVATION in `try_carve_batch`: `set_bump`,
  `add_live`, page-map updates are all after the prepare/commit block.
- Prepared sidecar leaf/class-code ranges: `try_carve_batch` prepares the full
  run's leaf/class ranges (see §2) before bump/live/class-issue/output issuance
  updates; preparation itself may mutate/publish sidecar leaf backing before a
  later prepare failure.
- Fresh carve monotonic virgin slots: bump-carved blocks on a fresh segment are
  monotonically virgin within the segment lifetime; a refill run shares ONE
  virgin signal (OBSERVATION: `virgin_out` mask logic around lines 478–497).
- Magazine slot virgin mask handling: `alloc_zeroed` must zero every reused
  (non-virgin) free block; the virgin mask marks only freshly carved runs.
  Under Miri the mask is never claimed virgin (`cfg!(not(miri))`), so Miri
  always sees the zeroing path. We do not assert the exact zeroing
  implementation here; only that it must continue to cover reused frees.
- Free-before-bump: preserved in OFF/default mode (and whenever carve-first is
  not selected). OBSERVATION: the shipped refill's own comment marks this order
  as non-negotiable.

CHANGED in opted-in MAG mode: free-before-bump priority is intentionally
inverted (carve first, discovery/drain after on fall-through). This is the
declared, opt-in behavioral change of this design — not an invariant.

Feature compatibility (design requirements, to be covered by a matrix in §6):

- `numa-aware`: discovery respects the local-node preference. In enabled MAG
  mode discovery runs after the carve attempt, not before; NUMA locality of the
  carve itself (fresh bump on the current segment) must be evaluated in the
  feature matrix, not assumed.
- `alloc-xthread`: the sidecar / remote-free ingress drain that discovery
  performs is honored only at the point discovery runs. In enabled MAG mode it
  is NOT claimed to be drained before the first carve; ingress may be deferred
  to a later refill (finite bump space forces an eventual miss — see the
  fairness/starvation risk stated above). No wording anywhere may claim
  ingress is drained before carve.
- `exact-span-large`: a Large-path feature, expected to be orthogonal to the
  small carve-first mode, but it must still appear in the feature matrix.
- `production`: the flag stays OFF by default; the production build never
  enables carve-first unless the user explicitly opts in.

## 2. Correctness blocker and repair contract

OBSERVATION — the blocker. `try_carve_batch`
(`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs:839-906`)
overloads `Ok(0)`:

- capacity miss ("not room for even one block"), around lines 848–852;
- recommit / commit failures (honest OOM), around lines 848–897. Error state
  precisely: in the lazy-commit branch (under `small-segment-lazy-commit`),
  `meta.set_decommitted(false)` occurs BEFORE `commit_pages`; if `commit_pages`
  then fails, the decommitted flag has ALREADY changed. In the eager recommit
  branch, a failed `recommit_pages` leaves the decommitted flag set (it is
  cleared only after success). OBSERVATION facts: no bump advance, no live
  count increment, no class issue for the attempted range, and no output
  pointers are written until prepare and any commit/recommit succeed;
  `committed_payload_end` remains unchanged on a `commit_pages` failure. This
  is NOT "everything unchanged": the lazy-commit branch may already have
  CLEARED the decommitted flag before the `commit_pages` failure; a failed
  eager recommit LEAVES the decommitted flag SET; and a sidecar prepare
  failure may have promoted (published) earlier leaves. Freelist state is NOT
  asserted unchanged — the reviewed code does not show that. Capacity miss is
  distinct and clean: it happens BEFORE any prepare, so nothing at all is
  mutated on that path. Do not claim native OS mapping side effects beyond
  what the code shows.

`Err(())` means a sidecar prepare failure (`run.prepare_range(...)` returned
false, lines 853–861). A SUCCESSFUL `prepare_range` can also publish leaves (leaf pointer
Release-published, presence bit set) BEFORE a later commit/recommit failure in the same call
(`alloc_core_small_impl.rs:853-897`): leaf promotion can precede a failure on either the prepare
or the commit side, and the repair contract below treats both identically.

OBSERVATION — partial sidecar preparation. Sidecar preparation may promote and
publish earlier leaves before a later leaf in the same range fails:
- `crates/core/sefer-segment/src/segment/segment_table/impl_group/routing/route_slots.rs:414-436`
  (`prepare_range` tiles the range and calls into the class layer);
- `crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs:394-424,486-519`
  (`prepare_range` walks leaf groups in ascending order and returns false on
  the first failing `prepare_leaf_only`; earlier leaves are already promoted —
  leaf pointer Release-published, then presence bit Release-set).

OBSERVATION — the function does not advance bump or issue any block before the
full prepare succeeds, so a failure leaves issued-block state untouched, but
promoted sidecar leaf state from the partial prepare remains.

OBSERVATION — prototype consequence (historical, prototype only): because the
prototype merges the capacity
and failure cases and simply resumes the refill loop, it may re-attempt the
carve after partial preparations, repeating work and relying on implicit
idempotency that was never proven. The shipped contract below prevents this
(no retry after a prepare refusal); the prototype behavior is not the shipped
behavior.

Repair contract (design at the time of writing; IMPLEMENTED under the
`carve-first` feature — the shipped implementation is documented in P420 §1.3, P420-A §12.3 and P420-A §17):

1. FOUR distinct outcomes from the carve attempt — the implemented
   `CarveFirstOutcome` enum (task #406 finalized the shape):
   - `Served(n > 0)` — carved N > 0 (success, possibly a partial batch);
   - `CapacityMiss` — capacity exhausted / no room (clean, nothing mutated);
   - `PreparedCommitMiss` (task #406) — room existed and the run prepared,
     but the grow-commit / commit-charge step returned `Ok(0)`: nothing
     carved, issued or issued-state mutated, prepared sidecar leaves retained.
     Caveat (exact, per `alloc_core_small_impl.rs:863-901`): under
     `small-segment-lazy-commit`, the decommitted marker is cleared
     (`meta.set_decommitted(false)`) BEFORE the `commit_pages` charge step,
     so on a commit miss the segment is NOT restored to its prior
     decommitted state — the miss is a Stage-0 no-issued-state fallthrough,
     not a byte-identical rollback; the retained sidecar leaf's backing
     memory persists until the segment's normal reset/teardown path.
   - `ResourceFailure` — a sidecar `prepare_range` refusal (`Err(())`); a
     retry is NOT proven idempotent and must be prevented.

   The caller's follow-up behavior is defined per outcome, as THREE outward
   response buckets (the enum has the four variants above):
   - **Served** — the round ends with the (possibly partial) serve;
   - **clean fallthrough** — BOTH `CapacityMiss` and `PreparedCommitMiss`
     fall through to ONE ordinary legacy free-before-bump refill (the
     Stage-0 fallback). This is the FIRST legacy refill after the failed
     carve only: the contract does NOT guarantee a second refill after
     that (a sticky OOM inside the legacy tail surfaces as null, and the
     tail's own rescue-retry predicate still admits only a `CapacityMiss`
     first result — see §1.4 below);
   - **`Err(())` prepare failure** — `ResourceFailure` returns the failure
     to the caller immediately as a failed allocation (null): NO
     fallthrough, NO rescue, NO retry, NO rollback loop.

OBSERVATION (historical, pre-#388 helper) — outer retry behavior at design
time. The then-current outer function that calls the refill saw `n == 0`, ran
`drain_large_sidecar_ingress_rescue()`, and called refill a second time
unconditionally
(`crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:869-880`).
The enabled carve-first path no longer uses that helper: the shipped tagged
refill/tail is documented in P420-A §12.3 (`refill_magazine_slow_legacy_tail`
in `carve_first.rs`, which never calls `refill_with_large_rescue`).

Repair requirement (implemented as described: the explicit outcome/status
propagates from `try_carve_batch` through every intermediate closure — the
tagged `CarveFirstOutcome`, per P420-A §12.3). Historical design-time
observation: the pre-#388 refill closure
signature was `FnMut -> usize`, which ERASED the failure reason; the outer
helper (`hot.rs:869-880`) saw only `n == 0` and could not distinguish a clean
capacity miss from a resource failure. The proposed tagged result was
implemented as the small enum `CarveFirstOutcome`: `ResourceFailure` SKIPS
any second refill entirely, while a `CapacityMiss` follows the
explicit reserve/rescue policy. Any retry after a rescue must be explicitly
designated, individually justified, and must be idempotent (safe against the
partial sidecar preparation above) or have rollback.

Exact rescue-retry predicate (design at the time of writing; the pre-#388 helper
retried on ANY zero result — the shipped tagged tail in `carve_first.rs`
implements exactly this predicate, per P420-A §12.3). The outer helper may
call refill a second time only when ALL of these hold: (a) the first refill outcome is `CapacityMiss`,
never `ResourceFailure` and never `PreparedCommitMiss` — the tagged rescue retry stays CapacityMiss-only;
`PreparedCommitMiss` gets the ONE Stage-0 fallback legacy refill (the clean fallthrough above) but never
triggers the post-rescue second refill; (b) the rescue drain made progress (design requirement: the drain must report
whether it did; the current closure return type does not say); (c) no prefix of the request is already
held, i.e. the first refill returned zero blocks, so the retry starts from a clean request; (d) it is the
first and only retry in this call. Anything else returns the outcome to the caller as a failed allocation.
(The positive-progress rescue-retry arm — predicate part (b) with an actual
progress-making drain — remains UNTESTED in the shipped test set; see P420-A
§14.3 and §16, and `docs/CORRECTNESS_OPEN_ITEMS.md` item 302.)

Prepared-leaf retention cost (task #406, OBSERVED contract): a retained (accepted) published sidecar
leaf persists after the failed carve — its freshly promoted backing memory stays allocated until the
ordinary sidecar leaf protocol resets or tears it down (leaf unpromote / segment retirement), and the
reset/teardown of that retained state is part of the ordinary sidecar lifecycle, not a carve-path
rollback. This is an accepted price of `PreparedCommitMiss` (and of any partial prepare): zero issued
blocks, but real backing memory held for the retained leaves. No performance win is claimed for any
of this; the P336/P419 prices of §7/§8 are carried unchanged.

Prefix handling (design): if a fallback step inside one refill call already filled part of the request
before the failure (the prototype returns on any `n > 0`), that prefix is RETURNED as a short success
with its count and the failure is not surfaced in that call; the next call re-attempts and meets the
failure again if it persists. The helper never discards or re-fills an already filled prefix, and a
`ResourceFailure` reached after a non-empty prefix is a short success, not a failure.
2. Partial sidecar prepare is handled in one of two ways, with explicit proof:
   - rollback of the newly promoted leaf state (only if feasible and provably
     safe under the owner-only promotion protocol), or
   - idempotent prepare/retry: a repeated prepare over an already-promoted
     prefix must succeed and be a no-op on that prefix.
   Retained leaf promotion must NOT be called an "issue publication": no block
   is issued, bump is not advanced, and the promotion is invisible to
   allocators beyond the ordinary sidecar leaf protocol.
3. Nothing in the contract changes the existing Release publication ordering of
   leaf pointers or class stores (OBSERVATION: those stores are unchanged by
   the prototype).

Evidence gap: OBSERVATION — `tests/r11_ph3a_magazine_refill_partial.rs:208-275`
covers partial refill/retry state, and P336 never ran against it; the prototype
was validated only by the G1 judge measurements.

Tests (named at design time; the carve-first list below was subsequently
implemented under tasks #388/#406 — implementation, CI-row and coverage
status, including the untested positive-progress arm, is recorded in P420-A
§9a/§14/§16, not here. No test result is claimed by this document):

- Update/extend `tests/r11_ph3a_magazine_refill_partial.rs` with exact state
  invariants under the p336 (carve-first) mode.
- New `tests/p419_carve_result_contract.rs`: distinguish capacity vs
  commit/recommit/resource failure and prove no repeated carve after a
  resource failure.
- New `tests/p419_carve_sidecar_prepare_retry.rs`: force a failure at a later
  leaf after an earlier promotion, then retry once; prove bump, live count,
  class issue for the attempted range, and output pointers unchanged; accept
  that sidecar leaves may have been promoted (assert only the documented
  promotion protocol, not freelist state); one-shot retry semantics.
- New `tests/p419_carve_free_before_bump.rs`: ONE shared starting state, two
  opposite expected outcomes. The state: a size class whose segment has BOTH
  uncarved room (a carve can succeed) AND a freed block that discovery would
  return (a free-list block in the current or another segment, or a block in
  the sidecar ingress). From that identical state the test runs one magazine
  refill. Flag OFF: it must observe the legacy order, so the reused (freed)
  block is in the returned set and no bump carve happened while the freed
  block was available (frees in the current segment, other segments and the
  sidecar ingress are consumed before any bump carve; includes a NUMA-locality
  case). Flag ON: it must observe fresh blocks from the bump region and the
  freed block still unconsumed (identified by address), plus the
  carve-before-discovery counter above zero. The ON assertion fails when the
  flag is a no-op (a no-op returns the reused block) and the OFF assertion
  fails when the legacy order changed. The test must NOT demand
  free-before-bump in enabled MAG mode.
- New `tests/p419_carve_virgin_zeroed.rs`: exact `virgin_out` mask for fresh
  runs and `alloc_zeroed` zeroing of dirty reused blocks.
- Relevant existing suites to keep green: `tests/regression_r2_15_virgin_mask_zeroed_and_bounded.rs`,
  `tests/alloc_zeroed_virgin_small_skip.rs`, `tests/regression_bump_direct_refill.rs`.
- New `tests/p419_carve_outer_rescue_retry.rs`: force the first MAG carve to
  fail AFTER an earlier leaf prepare (exercising the lazy-commit
  `set_decommitted(false)`-before-`commit_pages` flag edge), run through the
  actual outer rescue callback. The test must explicitly observe the second
  refill attempt (attempt/refill counter): it proves that a resource-failure
  status causes NO implicit second carve (second-attempt counter stays at
  zero), and separately verifies the explicitly permitted rescue retry
  condition — a retry happens exactly once, only when the outcome is a
  capacity/no-room miss that follows the defined reserve/rescue policy. Any
  retry after partial preparation must have rollback or proved idempotency. The test must also
  cover predicate parts (b) and (c) separately and the short-success case (a non-empty prefix
  followed by a resource failure returns the prefix, with no second refill).

Concurrency verification: Loom is likely NOT required for the owner-local
control-flow change itself, unless cross-thread publication ordering changes;
the sidecar leaf pointer Release publication and class Release stores are
unchanged. However, if the protocol/order is modified, the actual-source
`tests/loom_sidecar_bitmap_actual.rs` and `tests/loom_g1_ingress_exact.rs`
coverage is required. Miri remains necessary for pointer/aliasing/zeroed and
lifecycle semantics; it is cited here as LATER verification — never claim it
has passed.

## 3. Flag API and user documentation

Owner directive (OBSERVATION): one handle, everything else default.

API shape (recommendation):

- Add an additive wrapper, e.g. `CarveFirstConfig` inside a `SeferConfig`
  extension, holding the existing defaults plus a one-bit mode: builder method
  `.carve_first(CarveFirstMode::Enabled)` — or the simplest form,
  `.carve_first(bool)`, default `false`. Plumb through an additive sibling of
  the existing constructor, e.g. `SeferAlloc::with_sefer_config`.
- Do NOT add a field to `LargeCacheConfig`. OBSERVATION: P395 §6
  (`docs/perf/P395_SMALL_SLOWPATH_RESEARCH.md:1104-1183`) shows adding a field
  there breaks exhaustive public struct literals; `LargeCacheConfig` is public
  and literal-sensitive. OBSERVATION: PR479 already added fields and the README
  Source-compatibility note documents that break, so the P395 "no new field"
  constraint is not an owner prohibition today — but the alternative (another
  field in `LargeCacheConfig`) should be discussed only if the owner explicitly
  accepts a repeated compatibility break. The additive wrapper is recommended:
  consistent with P395 and with the user's single-handle requirement.
- No second user control: a shutoff bool/mode only. No cadence parameter; if a
  fallback cadence is ever needed it must be fixed/internal, not user-facing.
- NOTE (honesty, task #406 status): at design time this plumbing was unverified
  design; it has SINCE BEEN IMPLEMENTED — the runtime process-level
  first-config-wins plumbing exists in tree (see P420 §1.3 and P420-A §12.3,
  and the README
  carve-first section). The passage above is kept as the historical design-time
  description.

Config binding semantics:

- OBSERVATION: a static config is per `SeferAlloc`, but the HeapRegistry slot
  reuse and multiple-instance behavior make existing slot config
  first-materialization wins (`src/global/sefer_alloc/core.rs:222-260`, claim
  path): a slot's config is fixed at first materialization and survives
  recycling.
- Recommendation: choose process-level first-config-wins, matching the existing
  small-path global knobs, to avoid per-heap behavior ambiguity. Conflict
  detection and config readback (so tests/judge can verify which mode is
  actually active) must be designed as part of Stage 1.

Draft README paragraph (HISTORICAL design-time draft, citing the P336
PROTOTYPE figures only; superseded for users — the shipped README warning
carries the P419 §7.1 slot figures instead, per P420-A §16; do not use this
draft):

> **Carve-first magazine refill (opt-in, experimental).** Sefer can optionally
> refill its small-allocation magazine by carving fresh blocks FIRST, before
> draining free lists. This is OFF by default and must be enabled explicitly
> via the allocator configuration. In the P336 prototype it made the `grow64`
> workload about 7–11% faster (ratio 0.892–0.934), but this is a prototype
> result, not a guarantee. The `wild` workload was 3–8% SLOWER, and peak RSS
> grew from 119.1–119.3 MiB to 205.5–205.7 MiB (+86.4 MiB, ×1.72). Enable it
> only for growth-with-few-frees workloads where that memory headroom is
> acceptable. Do not enable it for mixed workloads, high-churn workloads,
> containers with memory limits, or any process where peak RSS is tight. If
> you enable it, verify your own workload: compare peak RSS and time against
> both the default configuration and mimalloc (`mi`), measuring warm, cold,
> and production-shaped runs, and guard on both memory limits. Opting in does
> not waive automatic reporting: memory-limit violations are still reported.
> Feature interactions are listed in the feature matrix and are not claims.

The warning above is mandatory: the user must see the +86.4 MiB / ×1.72 price
and the mixed/churn/container caveat before enabling.

P336 measurement context (OBSERVATION): the G1 judge layer measured is direct
`GlobalAlloc` calls — not `#[global_allocator]` integration and not `Box`
drops (`docs/perf/P336_CARVE_FIRST_PROTOTYPE.md:18-21`).

## 4. Zero disabled-mode cost

Requirement (user): no runtime field/branch added to the hot `AllocCore` /
`HeapCore` allocation paths when the flag is disabled.

Reasoning (must be stated accurately):

- OBSERVATION: P336 behavior lives only on the refill miss path — a miss/cold
  path, not the ordinary allocation-hit hot path.

Implementation selection point (HISTORICAL design statement, retained; the
"cold-dispatch" placement was subsequently implemented — see P420-A §12.3): the
user-visible flag affects
Stage 1 ONLY the MAG magazine refill. Select the default vs opt-in refill
implementation on the magazine refill miss — before the first possible
discovery/free-drain and before entering `refill_class_bump_state_internal`
(or equivalent). Ordinary magazine hits and scalar calls are NOT dispatched by
this flag. INFERENCE, honestly labeled NOT ESTABLISHED: the exact plumbing
site through `HeapCore`/config is not established; it is an implementation
decision and a Stage-1 gate. Placement constraints: a check placed AFTER
discovery cannot make the refill carve-first (so no post-discovery check); no
check is added to the current free-list-hit path. (Task #406 status: the
runtime process-first-config plumbing IS implemented; the passage above was
the design-time placement reasoning.)
- A constructor-selected function pointer is NOT recommended: it adds an
  indirect call and may grow `HeapCore`.
- Compile-time specialization (monomorphized per-allocator path) would be the
  strongest guarantee, but a runtime config object is not a generic const, so
  full const specialization may not be achievable given shared code.
  (HISTORICAL design-time INFERENCE, superseded: the concern that wiring a
  runtime-config choice might be impossible without restructuring was resolved
  by implementation — the shipped carve-first path works behind the runtime
  flag without restructuring, per P420-A §12.3.)

OFF-path proof (mandatory gate per the design; task #406 status: the gate
remains UNEXECUTED — no `.text`-identity or zero-Ir claim is made, and no
identity proof exists; a user-recorded task #406 direction authorized
Stage-0 PreparedCommitMiss → first ordinary legacy refill with no rollback —
this is a recorded direction, NOT a test or static-review receipt, and it is
independent of this gate): with the flag off, all
free-list/magazine hits are byte-identical; show exact normalized production
`.text` equality and exactly zero Ir in every default IAI cell, using the
non-SKIP `ghost_zero_cost --require-ir` command described below. If this
cannot be shown, the design is rejected/rethought. Do not claim it as
achieved.

Gate (recommendation): keep the existing default refill function fully
identical; route explicitly-enabled construction to a separate specialized
refill path. Prove exact no-change
`.text` for the default production build via
`node scripts/ghost_zero_cost.mjs --base origin/main --head <head> --require-ir`
WITHOUT `--allow-declared-runtime`; every IAI default cell must have exactly
zero Ir growth, plus a separate normalized default-production `.text` equality
check, as specified in P395 §7 (`docs/perf/P395_SMALL_SLOWPATH_RESEARCH.md:1185-1229`).
(Task #406 status: still NOT RUN — do not claim these have been executed.)

State storage: OBSERVATION — `HeapCore` is pinned at
`crates/core/sefer-registry/src/registry/heap_core/core.rs:252-271` to size
9464/9472 bytes with ~8 bytes remaining per `--all-features` (P417
`docs/perf/P417_SMALL_CURSOR_ABSENCE_RESEARCH.md:47`); store NO state there.
INFERENCE: the mode choice can live in `SeferAlloc` / off-path first-config
state instead, but demonstrating that no `HeapCore` byte growth is needed is
part of the gate. The runtime plumbing for this is unverified.

CI coverage: OBSERVATION — the standard `ghost-zero-cost` CI action may SKIP
for a `perf(opt-in)` class change (`.github/actions/ci-ghost-zero-cost/action.yml:20-26`,
probe build `scripts/ghost_zero_cost.mjs:56-62`); therefore a mandatory
non-SKIP manual zero-cost verification is required for this task.

## 5. Ghost rules and verification protocol

OBSERVATION: a plain immutable config and an owner-local branch need no new
atomics, so no ghost inventory update is required unless an activation oracle
adds a counter (see §6 — it likely does).

Existing applicable ghost protocols (OBSERVATION, catalog
`docs/verification/ghost-rules.json`):

- P7 sidecar bitmap: `:282-306`
- P8 leaf classes: `:308-330`
- P10 owner drain/credit/release: `:359-382`
- P23 remote-free ingress: `:646-670`
- P395 slow-path diagnostic counter protocol: `:1702-1719`
- Counter/statics scope: `:1461-1475`

Rules for this task:

- Any NEW ordered/atomic site requires new scopes/rules and a fixture, with
  invariant trailers verified via `scripts/verify-invariant-trailers.mjs`.
  A fixture is added only when a new rule is added — not automatically.
- Any new atomic/counter must be registered at the inventory site.
- Config bits passed by value are not atomics and are not inventory items.
- Invariant-Check trailers must cover every rule touched by a change. The
  present task is documentation-only; no source invariant changes now.

## 6. Implementation stages, tests, judge arm, and slot protocol

The stages and tests below were written as a FUTURE-work design plan when
this document was authored; this section is now retained as a HISTORICAL
design plan. Current status (task #406, docs-only correction):

- Stage 0 / Stage 1 / Stage 2 are IMPLEMENTED in tree (see P420 §1.3 and
  P420-A §12.3,
  P420-A §17 and the README carve-first section).
- The listed test files exist in tree with the new named tests, but NONE of
  them ran as part of the present task; no claim of test execution is made.
- The positive-progress rescue retry remains an untested OPEN item (OPEN
  ITEMS entry 302).
- A Windows CI row has been ADDED but has NOT yet been executed.
- The flag remains default off / non-production, and NO new measurements
  were taken in this task.

Stages (each with expected tests, none run):

- Stage 0 — correctness contract + instrumented activation diagnostic.
  Deliverable: the four-outcome carve contract of §2 (`Served` /
  `CapacityMiss` / `PreparedCommitMiss` / `ResourceFailure`, three outward
  response buckets) and a diagnostic that
  reports activation (carve attempts/hits/fallbacks) without behavior change.
- Stage 1 — API plumbing + default identity. Tests:
  `tests/sefer_alloc_with_config.rs` (extend), new `tests/p419_carve_config.rs`,
  `tests/regression_r4_3_config.rs` or the relevant config-conflict test,
  `tests/r34_18_heap_core_stack_pressure_pin.rs` (HeapCore size unchanged).
- Stage 2 — magazine carve-first (patch-equivalent, with §2 contract). Tests:
  the §2 list plus `tests/b4_class_cursor_invalidation.rs` and sidecar/reuse
  cases.
- Stage 3 — scalar design/measurement/authorization gate FIRST, no scalar code
  change. Stage 3 is a separate design + measurement + authorization gate for
  the normal and virgin scalar entry paths, each considered independently
  (P336 measured NEITHER). Only a LATER, separately authorized stage may
  implement scalar carve-first, using named tests:
  `tests/regression_bump_direct_refill.rs`, `tests/alloc_zeroed_virgin_small_skip.rs`,
  `tests/regression_r2_15_virgin_mask_zeroed_and_bounded.rs`, plus
  exact-span-large / numa-aware / alloc-xthread feature cases. Stage 1 stays
  MAG-only.
- Stage 4 — flags and feature matrix: `production`, `numa-aware`,
  `alloc-xthread`, `exact-span-large`.
- Stage 5 — default zero-cost proof + full correctness/Loom/Miri; only then
  slot allocation. Loom: only the actual-source suites listed in §2, if
  publication ordering is touched.

Judge arm:

- New arm `sefer_carve1`, following the `examples/g1_wild_judge` pattern of
  `sefer_rmmin1` in `arm.rs` and the static config/dispatch pattern of `thp.rs`.
- Activation oracle (exact qualifying criterion): for each applicable timed
  small-scenario cell, qualification requires `carve_first_blocks_before_first_discovery
  > 0` — the sum, over every magazine-refill invocation inside the timed window, of the
  blocks issued by the carve step in that invocation BEFORE the invocation's first discovery call. The
  "first discovery" marker is local to ONE refill invocation: it is reset at the entry of each invocation
  and never carried over, so an invocation that called discovery first contributes 0 and a later
  invocation that carves first and issues fresh blocks contributes its count. Refills outside the timed
  window (warm-up, setup) are not counted — AND
  config readback confirming the flag is enabled. A nonzero attempt followed
  by fallback alone is NOT qualification. Missing telemetry/readback or a zero
  qualifying count fails the run closed: exit code 2 BEFORE any JSON is
  written, following the rmmin1 pattern
  `examples/g1_wild_judge/realloc_diag.rs:117-170`.
- Timing honesty: all timing numbers reported from the carve-first arms are
  INSTRUMENTED builds (the activation counter is bench-internals instrumented;
  it is not a production-speed claim and must not be compared as such),
  following P410 (`docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md:5-11`). If
  production timing is desired, add it as a separate diagnostic-free arm/slot.
- INFERENCE (design rationale): the existing P371 discovery counters alone are
  insufficient — "find calls skipped" shows activation but not the exact path.
- Ghost/inventory: the new activation counter is bench-internals
  INSTRUMENTED, not production-state; it still must be registered in the ghost
  inventory with its own rule/scope if it uses an atomic (see §5). Config
  bits passed by value remain non-atomics.
- Fail closed: zero qualifying events in each small G1 scenario fails the run;
  guard scenarios (large/vecgrow) impose no activation requirement if the
  mechanism is not applicable there.
- If a new counter is added, update the ghost inventory (§5).

Slot plan:

- All five small scenarios: `grow64, growmix, regrow, wild, phase`; guards:
  `large, vecgrow`.
- One CI job per scenario; four arms (b/x/ctl/mi) rotated on the SAME host
  within a job, per the user's explicit requirement. Do not rotate a scenario
  job across hosts.
- Report per host, separately; do not pool hosts.
- 12 pairs, matching the P336 baseline; ensure checksums, config readback, and
  candidate activation are verified per run.
- Outcomes: candidate-vs-sefer and candidate-vs-mi time with intervals; RSS
  medians as absolute MiB, delta MiB, ratio, and both guard flags
  (`ratio > 1.10`, `delta > 64 MiB`). Policy violation iff BOTH are true
  (owner's memory rule).
- Growth target claimed only if the CI interval is entirely < 1; the control
  interval must include 1. No owner decision auto-GO. No launch now.

## 7. Risks, unknowns, and recommendation

Evidence summary (OBSERVATION, `docs/perf/P336_CARVE_FIRST_PROTOTYPE.md`):

- grow64 x/b 0.892–0.934 → about 7–11% faster.
- wild slower by 3–8%; peak RSS 119.1–119.3 → 205.5–205.7 MiB, delta +86.4 MiB,
  ratio ×1.724–1.726.
- The measured RSS is process RSS, not per-heap storage.
- P417 (`docs/perf/P417_SMALL_CURSOR_ABSENCE_RESEARCH.md:61-63`) offers the
  likely explanation: carve-first reduces reuse of freed blocks discovered
  later, so more fresh carve/reservations. This is INFERENCE — no counter
  proved it.
- Owner's memory decision: a violation exists iff BOTH peak RSS ratio > 1.10
  AND delta > 64 MiB. P336 wild breaches both, hence: explicit user opt-in
  only, with a detailed warning, and no default change.

### 7.1 P419 slot measurements (recorded exactly; task #406 documentation)

The P419 slot ran with the §6 plan (12 pairs, four arms, one host per
scenario job). Exact figures, recorded as OBSERVATIONS — no performance win
and no GO/slot acceptance is claimed here:

- `grow64` candidate/sefer time ratio **0.9267**, CI **[0.9018; 0.9523]**.
- `wild` peak RSS candidate/sefer **×1.5996**, delta **+72.6 MiB** vs the
  sefer no-flag arm — the owner memory rule (ratio > 1.10 AND delta
  > 64 MiB) is still breached by the enabled flag.
- Absolute candidate `wild` peak RSS **193.7 MiB** vs mimalloc **422.9 MiB**
  on the same host/protocol (context, not a win claim).
- Parity with mimalloc was NOT observed in ANY small scenario.
- `grow64` candidate/mimalloc time ratio **1.1312**, CI **[1.1011; 1.1620]**
  (slower than mimalloc).

Interpretation boundary: these are instrumented-judge figures per §6's
timing-honesty note; the enabled-flag memory regression persists, so the
P336-derived disposition (explicit opt-in, warning, no default change)
stands. The contract these measurements qualify is §2's four-variant
`CarveFirstOutcome` enum collapsed into three outward response buckets, as
implemented and documented in P420 and the README
carve-first section.

Risks / unknowns:

- The RSS regression mechanism is inferred, not measured; the activation
  oracle and per-scenario counters may falsify or refine it.
- The §2 repair contract (rollback vs idempotent retry of partial sidecar
  prepare) is PARTIALLY DECIDED after this risk was written: the bounded
  commit-miss fallthrough (Stage-0 `PreparedCommitMiss` → exactly one ordinary
  legacy refill, no rollback) was authorized by a user-recorded task #406
  direction, and prepared leaves are retained through the ordinary sidecar
  lifecycle (accepted cost, noted above); but a partial prepare refusal
  (`Err(())`) remains terminal with NO retry, and upper-layer repeat-prepare
  idempotency remains unproven (P420 §2.3 and P420-A §12.3, §17).
  The bullet is kept as the historical design-time statement.
- Exact zero-cost for the default build may be unachievable without
  restructuring; the gate rejects the design in that case. (Historical
  design-time statement. Current: the exact zero-cost gate remains UNEXECUTED
  and no `.text`/Ir identity claim exists; P420 §6.3 is the feature/
  runtime-bool cost disposition (two-level owner decision superseding the
  exact-zero gate), NOT a static-review receipt for Stage-0/1/2. The Stage-0
  `PreparedCommitMiss` → exactly-one-first-legacy-refill / no-rollback
  semantics were authorized only by the user-recorded task #406 direction
  (P420-A §17), not by an independent owner code review; partial `Err(())`
  prepare remains terminal with NO retry, and whole-path upper-layer
  repeat-prepare idempotency is NOT ESTABLISHED (P420 §2.3, P420-A §12.3, §17).)
- Runtime plumbing of the config into the refill dispatch is unverified design.
  (Historical design-time statement; SUPERSEDED — the runtime process-level
  first-config-wins plumbing IS implemented in tree, per P420 §1.3 and P420-A §12.3.)
- Loom/Miri coverage is planned, never claimed as passed. (Still current as to
  non-claim: Loom and Miri remain UNRUN and no acceptance is claimed on their
  basis.)

Recommendation (historical design-time recommendation; superseded in its
gate/contract details by the implemented decisions — see the §8 current-status
block): proceed with the additive `SeferConfig`/`CarveFirstConfig`
wrapper, process-level first-config-wins, cold-dispatch specialized enabled
path, the four-variant `CarveFirstOutcome` enum with THREE outward response
buckets (§2),
and the staged plan of §6. Stage 1 (MAG-only) was implemented under the
two-level owner decision of P420 §6.3, which superseded the exact-zero
`.text` gate; scalar
paths (normal and virgin) are NOT authorized. Only explicit user
opt-in, with the README warning carrying the P419 §7.1 figures; no default
change.

## 8. Owner questions (HISTORICAL — P336/P419 design-time questions; all
answered, see the current-status block below)

(Each in simple English — numbered, with findings, options, and a
recommendation. KEPT VERBATIM as the historical record; the questions were
design-time open items and MUST NOT be read as pending — dispositions are in
the current-status block below.)

1. (Memory price) Do you accept the price: +86.4 MiB and ×1.72 peak RSS on
   `wild`, together with `wild` being 3–8% slower, in exchange for `grow64`
   being 7–11% faster — knowing that the memory rule (violation iff
   ratio > 1.10 AND delta > 64 MiB) is breached on `wild`? Findings: the P336
   data above. Options: (a) opt-in only, with a warning (recommended),
   (b) reject, (c) opt-in plus a per-scenario auto-warning threshold.
   Recommendation: (a).
2. (API shape) An additive `SeferConfig`/`CarveFirstConfig` wrapper with
   `.carve_first(bool)` (recommended) — or a new field in `LargeCacheConfig`,
   repeating the source-compatibility break as in PR479?
3. (Config scope) Process-level "first config wins" configuration
   (recommended; matches the existing small-path switches and slot reuse in
   `src/global/sefer_alloc/core.rs:222-260`) — or per-allocator-instance
   configuration with documented ambiguity? Conflict detection/readback must
   be designed either way.
4. (Zero cost) Do you accept the mandatory gate "exact zero `.text` growth /
   zero Ir growth for the default production build" as a hard requirement,
   knowing it may lead to rejection if exact zero cannot be achieved without
   restructuring?
5. (Authorization) Do you authorize the following implementation/correctness
   stages (Stage 0–2 of §6) and the slot plan (five small scenarios + two
   guards, one job per scenario, four arms, rotation on one host)? Launch
   now: no.

Current status (task #406, 2026-12-12 — dispositions, no new acceptance
claimed):

- Q1 (memory price): answered — explicit opt-in only, with the mandatory
  warning and no default change. The user-facing warning now carries the
  P419 §7.1 figures (wild peak RSS ×1.5996, +72.6 MiB — the memory rule is
  still breached) instead of the P336 prototype figures (P420-A §16).
- Q2 (API shape): answered — additive `SeferConfig` wrapper with
  `.carve_first(bool)`; no new `LargeCacheConfig` field (P420 §3.2/§6.3).
- Q3 (config scope): answered — process-level first-config-wins with
  conflict absorption/counting (P420-A §13/§14).
- Q4 (zero cost): answered — the mandatory exact-zero `.text`/Ir gate was
  superseded by the two-level owner decision (compile-time `carve-first`
  Cargo feature, default OFF and excluded from `production`; runtime bool
  inside enabled builds, default false), with the disclosed one-cold-branch
  residue (P420 §6.3 and P420-A §15).
- Q5 (authorization): answered — Stage 0–2 were implemented and the P419
  slot was executed per the §6 plan (figures recorded in §7.1); no
  GO/slot acceptance or performance win is claimed.

The questions above are therefore historical P336/P419 design-time items;
nothing in §8 is pending.
