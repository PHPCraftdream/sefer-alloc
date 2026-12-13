# P420-A — Carve-First Implementation Notes: Amendments Companion (§§11–17)

Continuation of [`docs/perf/P420_CARVE_FIRST_IMPLEMENTATION_NOTES.md`](P420_CARVE_FIRST_IMPLEMENTATION_NOTES.md) (task #388 documentation). This companion file was created to honor the 1000-line per-file limit: **P420 sections 11 through 17 live here, unchanged**, starting at the exact heading `## 11. Amendment — zero-trust review round 1`. Section numbers and headings are preserved exactly as originally written; nothing was deleted.

See the main P420 file for §§1–10 and the split pointer at the end of that file.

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
  this test**; static reachability of the arm IS established by the stated
  delayed-ingress / bounded-4-slot then full-scan path (the file describes
  the arm's firing condition — a tagged-refill `CapacityMiss` while pending
  ingress survives the bounded hot probe, `LARGE_HOT_BUDGET == 4`,
  `sidecar_drain.rs:611` — and a full scan reaches a late pending Large
  slot), but the arm is still NOT exercised by any test and NOT
  deterministically forced through the production face: the exact forcing
  sequence remains unconstructed. This matches this document's evidence
  rules. Whether the owner wants the arm CONSTRUCTED (an intentionally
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
3. The progress-rescue arm is statically reachable (§14.3: the stated
   delayed-ingress / bounded-4-slot then full-scan path), but remains NOT
   exercised by any test and not deterministically forced through the
   production face. Remaining owner decision: whether to require the arm
   to be CONSTRUCTED via an intentionally late pending Large slot.
   (Historical, superseded: the earlier question of deciding whether the
   arm is dead vs reachable is CLOSED — static reachability is
   established; only the construction/testing decision is open, and no
   test run yet proves the scenario behaves as written.)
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

## 16. Amendment — P419 slot measurements recorded exactly; P336 price
## superseded in user-facing rustdoc/README (2026-12-12, task #406, docs only)

The P419 slot's exact figures (also recorded in P419 §7.1; no performance
win and no GO/slot acceptance is claimed):

- `grow64` candidate/sefer **0.9267** [0.9018; 0.9523].
- `wild` peak RSS candidate/sefer **×1.5996**, **+72.6 MiB** vs the sefer
  no-flag arm — the owner memory rule is still breached by the enabled flag.
- Absolute candidate `wild` peak RSS **193.7 MiB** vs mimalloc **422.9 MiB**
  (context, not a win claim).
- Parity with mimalloc was NOT observed in ANY small scenario.
- `grow64` candidate/mimalloc **1.1312** [1.1011; 1.1620] (slower).

Consequences applied in the same docs-only pass:

- `src/global/sefer_alloc/core.rs`'s `with_sefer_config` WARNING rustdoc now
  carries these P419 values in place of the §8 P336 figures; §8 above is
  retained as the historical P336 record.
- `README.md`'s carve-first warning paragraph and feature-matrix row carry
  the same figures, and the section now documents the implemented result
  contract: the `CarveFirstOutcome` enum has FOUR variants mapped to three
  outward response buckets (**Served**; **clean fallthrough** — the
  no-space capacity miss and the commit-charge miss after a successful
  prepare (`CarveFirstOutcome::PreparedCommitMiss`, a clean fallthrough
  riding the legacy tail, never a Stage-0 rollback) both fall through
  cleanly; **prepare failure** (`ResourceFailure`) ⇒ the request returns
  null), null-when-enabled cases (a partial prepare counts
  one rollback and returns null with no retry; a persistent OOM on the
  tagged-tail retry surfaces as null), the retained sidecar leaf (it may
  stay prepared with zero issued blocks — paying its backing memory and
  reset/teardown price), first-config-wins/conflict absorption, platform
  scope (the genuine lazy-commit legs are Windows-only fault rows), and
  that `production` excludes the default-off flag.
- §9a's Windows-only caveat is resolved in implementation by task #406: the
  `.github/actions/ci-test-windows` composite action now runs the named
  fault scenarios (`commit_charge_failure_is_prepared_commit_miss_not_capacity_miss`,
  `commit_miss_outcome_leaves_no_new_issued_blocks`,
  `stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place`,
  `stage2_mag_refill_partial_prepare_failure_no_issue_no_retry`,
  the `p419_outer_rescue_retry_child` markers including
  `mode=resource_no_retry`, `mode=commit_miss_free_before_bump` and
  `mode=commit_miss_no_free_two_failures`, and the virgin-zeroed file's
  `mag_commit_miss_fallback_serves_zeroed_virgin_blocks`) on a
  windows-latest runner. The
  POSITIVE-PROGRESS rescue-retry arm remains untested (uncovered); its
  static reachability is recorded in `docs/CORRECTNESS_OPEN_ITEMS.md`
  item 302.

---

## 17. Amendment — task #406 commit-miss integration corrections (2026-12-12, docs + CI action only)

Docs/`.github`-only pass. No cargo/build/test/benchmark was run; no test
result is claimed. Corrections applied (P419 §1/§2/§6 and this document's
§1.3/§1.4/§1.5/§9a/§16):

1. **Final outcome contract.** `CarveFirstOutcome` has FOUR variants —
   `Served(filled)`, `CapacityMiss`, `PreparedCommitMiss` (task #406),
   `ResourceFailure` — mapped to THREE outward response buckets: Served;
   clean fallthrough (BOTH `CapacityMiss` and `PreparedCommitMiss` ride ONE
   ordinary legacy free-before-bump refill — the FIRST legacy refill only,
   NOT a guaranteed second refill: a sticky OOM in the legacy tail surfaces
   as null); and `Err(())` prepare failure → the request returns null
   immediately (no fallthrough, no rescue, no retry). The earlier
   three-outcome wording (resource failure = "commit / recommit / sidecar
   prepare") is corrected: the commit-charge miss is its own
   `PreparedCommitMiss` outcome, and only the sidecar `prepare_range`
   refusal is `ResourceFailure`.
2. **`PreparedCommitMiss` does not change literally nothing.** Key
   technical correction: lazy `try_carve_batch` sets `decommitted = false`
   BEFORE the failed `commit_pages`
   (`alloc_core_small_impl.rs:863-900`), so the decommitted flag CAN change
   conservatively on the lazy path (the eager recommit leg is never faulted
   in these tests). Asserted unchanged: no output, no issued block, no
   class issue code, no bump, no live/head, no page map, no committed
   frontier. The prepared sidecar leaf publication is retained, with its
   backing memory held until the ordinary sidecar reset/teardown — an
   accepted cost, never a rollback; no performance win is claimed and the
   §8/§16 prices are carried exactly.
3. **Retry predicate.** The §1.4 tagged rescue-retry predicate still
   admits ONLY a `CapacityMiss` first result (never `PreparedCommitMiss`,
   never `ResourceFailure`); the Stage-0 fallback itself includes
   `PreparedCommitMiss`. No positive-progress retry behavior is claimed
   beyond the §14.3 honesty wording.
4. **CI action renames.** `.github/actions/ci-test-windows` now invokes the
   CURRENT test names (`commit_charge_failure_is_prepared_commit_miss_not_capacity_miss`,
   `commit_miss_outcome_leaves_no_new_issued_blocks`,
   `stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place`)
   and greps the new child sentinels
   (`mode=commit_miss_free_before_bump`, `mode=commit_miss_no_free_two_failures`);
   each sentinel is observed from a DIRECT child-mode run
   (`P419_ORR_MODE=<mode> ... --nocapture`), because the parent run
   captures its spawned children's stdout in-process and the sentinels are
   not observable in the parent's own tee'd log. The virgin-zeroed row
   gained `alloc-global lazy-commit-fault-injection` for the
   `mag_commit_miss_fallback_serves_zeroed_virgin_blocks` oracle. All
   fault legs are lazy `commit_pages` only, never eager `try_recommit`;
   gates are `windows`, `not(numa-aware)`, `not(miri)`.
