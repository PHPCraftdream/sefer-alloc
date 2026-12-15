# P426 — Explicit owner-thread Large-cache release API design

**Status: design and manual-only measurement preregistration; no runtime implementation and no measurement.** This document follows P422 and P416. The P426 narrow-API slot is intentionally not dispatchable from workflows and must wait for a narrow API implementation before measuring that API. Existing `SeferAlloc::trim_current_thread()` is not a substitute: it calls `HeapCore::trim_for_recycle()` and has broader trim effects. A separately labeled example may measure that existing broad API only as a secondary comparand; its output is explicitly not evidence for the proposed narrow API and does not unblock the slot.

## Evidence ledger: observed, inference, unknown

**OBSERVED in source/design:** P416 proposes owner-event-driven idle release: only a later eligible owner Large event can notice elapsed quiet time and evict (at most) a FIFO span. P422 ran that implementation in a direct-call, non-production, nonadaptive/non-NUMA feature set. The reported idle event occurred in the first-operation window after the pause; there is no owner activity during the pause to invoke the decision point. P422 observed a first post-pause Large operation median about 0.63–0.98 ms versus about 0.13–0.14 ms for same-profile controls. The reported latency point estimates were 4.2553x, 7.4240x and 6.9569x; their 95% intervals were [3.7099,4.8810], [6.6829,8.2474] and [6.1562,7.8618], with 95% upper bounds 4.8810x, 8.2474x and 7.8618x. No 95% upper bound <=2 passed. P422 reports one confirmed native idle release per treatment repetition, no idle release in controls, and a lower net RSS change of about 4–8 MiB for the *whole subsequent 8 MiB operation*, not bytes released. Its three jobs were distinct hosts; only within-job comparisons are valid. These are the report's scoped observations, not predictions for a synchronous explicit call.

**INFERENCE:** “IdleRelease” does not run during a quiet owner. It executes only when that same owner next reaches an eligible event. A caller-invoked API would make release timing explicit during otherwise quiet periods, subject to the caller actually invoking it.

**UNKNOWN / NOT ESTABLISHED:** this proposal has no implementation evidence, measured efficacy, estimated/actual RSS effect, quantified latency, or proof of feature-off zero-Ir. P422's first-operation penalty warns that eviction can make a following allocation expensive; it does not quantify the cost of this proposed API or a workload-specific tradeoff. RSS is observational/noisy and cannot prove reclamation, identify released bytes, or guarantee immediate OS accounting changes. No claim of zero cost or zero atomics is made without the implementation/gates.

References: `P422_IDLE_RELEASE_RESULTS.md` §§1–4 and the P422 update in `OPEN_ITEMS.md` item 162; `P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md` §§1–8; source locations below.

## Proposed API and contract

Propose `SeferAlloc::release_idle_current_thread()` (final name to settle at implementation). Semantics: synchronously request eviction of all currently cached Large spans belonging to the caller's already-bound owned heap; do not bind/create a heap merely to release. Never inspect or mutate another thread's heap or a foreign heap. Do not flush Small magazines, drain the Small pool, process terminal routes, or perform unrelated trim work. No cached Large entries means a repeat call is a no-op; repeated calls are safe. Does not promise that the OS reduces RSS. If no owned heap is bound, no-op. Calling from another thread affects only that caller's own heap, not the original thread's.

Feature/policy-off behavior must be explicit at API availability: preferred cfg-gated API only when Large-cache eviction support is built, with no hidden behavior under feature-off; alternatively a stable no-op surface requires explicit compatibility review. IdleRelease configuration being disabled must not disable an explicit release request if the API is compiled—the requested action is independent of the periodic policy. Existing combinations excluding IdleRelease (`large-cache-adaptive` and `numa-aware`) still require source review before claiming this new explicit API is available there; do not inherit or imply policy support.

Concurrency: use the existing owned-current-heap lookup and its single-writer owner invariant, synchronously on the calling owner. No cross-thread access, background worker, or new shared atomic is needed in the proposed shape. Reuse existing thread-affine cause instrumentation only if separately justified; never add a contended global counter to production merely for this operation. Review reentrancy/lifecycle and ensure the heap cannot be retired while its owned pointer is used, following `current_for_trim()`'s existing safety pattern. An API call must not create a second owner or bypass registry/lease rules.

### Thin delegation assessment and unimplemented pseudodiff

The source supports a narrow delegation without adding state. Public `SeferAlloc::trim_current_thread()` in `src/global/sefer_alloc/diag.rs` calls `current_for_trim()` and, when already bound, unsafely invokes `HeapCore::trim_for_recycle()`. That method is defined in `crates/core/sefer-registry/src/registry/heap_core/state/ownership.rs`; it calls `trim_cold_retention()`. In that helper, `#[cfg(feature = "alloc-decommit")]` wraps `self.core.drain_small_pool()`, `self.core.release_empty_current_small_for_trim()`, **and** `self.core.evict_all()`. Other cfg-gated trim work includes fastbin tcache flush and segment-directory release. Thus public trim is deliberately broader and its `evict_all()` currently depends on alloc-decommit. `AllocCore::evict_all(&mut self)` is in `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache_eviction.rs` (line 164 in this checkout). It drains the Large cache; this is the narrow underlying primitive, but whether it can/should be exposed in every feature combination is an implementation decision. The proposed API must not merely call trim or pretend trim is Large-only.

### Proposed multi-crate structural diff (PROPOSED, NOT COMPILED)

Observed constraints: `AllocCore::evict_all(&mut self)` is public but gated by `all(feature = "alloc-decommit", feature = "alloc-global")` in `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache_eviction.rs`. `HeapCore` lives in the separate `sefer-registry` crate and holds `pub(crate) core: AllocCore`; `trim_for_recycle` and `trim_cold_retention` are in `crates/core/sefer-registry/src/registry/heap_core/state/ownership.rs`, and only `trim_for_recycle` is broad. Root `sefer-alloc` cannot access that crate-private field directly. Thus the root-callable bridge below must be `pub` (hidden from normal docs) and use matching feature gates. The root API is adjacent to `trim_current_thread()` in `src/global/sefer_alloc/diag.rs` and uses passive `current_for_trim()`.

This sketch reuses existing per-entry methods and fields; the only new identifier called is the proposed `AdviceReleaseCause::EXPLICIT_CALL` constant in the optional cause-tag branch. Empty-cache return precedes every mutation/tag. On nonempty cache it drains using the existing tagged or untagged eviction method and only then resets `last_decay_tick` and `large_cache_decay_op_count`. Return `true` at the AllocCore layer means an entry existed and the drain was attempted, not that native release succeeded; the public API returns `()` and makes no OS-release promise.

```diff
--- a/crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache_eviction.rs
+++ b/crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache_eviction.rs
@@
+    /// Drain cached Large entries for an explicit owner-thread request.
+    /// `true` means an entry was present and the drain was attempted; it does
+    /// not prove that the native OS release succeeded.
+    #[cfg(all(feature = "alloc-decommit", feature = "alloc-global"))]
+    #[doc(hidden)]
+    pub fn release_all_for_explicit_call(&mut self) -> bool {
+        if self.oldest_occupied_slot().is_none() {
+            return false;
+        }
+        #[cfg(all(feature = "bench-internals", feature = "large-cache-idle-release"))]
+        while self.evict_one_oldest_tagged(aligned_vmem::AdviceReleaseCause::EXPLICIT_CALL) {}
+        #[cfg(not(all(feature = "bench-internals", feature = "large-cache-idle-release")))]
+        while self.evict_one_oldest() {}
+        self.last_decay_tick = None;
+        self.large_cache_decay_op_count = 0;
+        true
+    }
+
--- a/crates/core/sefer-registry/src/registry/heap_core/state/ownership.rs
+++ b/crates/core/sefer-registry/src/registry/heap_core/state/ownership.rs
@@
+    /// Narrow bridge for the root explicit owner-thread release API.
+    #[cfg(all(feature = "alloc-decommit", feature = "alloc-global"))]
+    #[doc(hidden)]
+    pub fn release_large_cache_explicit_call(&mut self) {
+        self.core.release_all_for_explicit_call();
+    }
+
--- a/src/global/sefer_alloc/diag.rs
+++ b/src/global/sefer_alloc/diag.rs
@@
+    /// Request release of this already-bound thread's cached Large entries.
+    /// This does not promise successful native release or an RSS change.
+    #[cfg(all(feature = "alloc-global", feature = "alloc-decommit"))]
+    pub fn release_idle_current_thread(&self) {
+        if let Some(heap) = current_for_trim() {
+            // SAFETY: same owner/lifetime contract as trim_current_thread:
+            // current_for_trim returns this thread's live owned HeapCore.
+            #[allow(unsafe_code)]
+            unsafe { (*heap).release_large_cache_explicit_call() };
+        }
+    }
```

The no-op on an empty cache avoids resetting timer/stride state, arming a tag, or changing a counter/diagnostic. Existing `evict_all()` behaves differently: its full-cache loop is followed unconditionally by `last_decay_tick = None` and `large_cache_decay_op_count = 0`, even for an empty cache, and its captured evictions are all tagged TRIM. The proposed method does not call `evict_all()` or broad `trim_for_recycle()`.

**Cause attribution remains UNKNOWN unless the proposed format changes land.** Existing `AdviceReleaseCause` values in `crates/platform/aligned-vmem/src/bench_internals/advice/capture.rs` are UNSPECIFIED=0, IDLE=1, FIFO=2, LAZY=3, TRIM=4. If accepting a new cause-format value, the separate proposed change is:

```diff
--- a/crates/platform/aligned-vmem/src/bench_internals/advice/capture.rs
+++ b/crates/platform/aligned-vmem/src/bench_internals/advice/capture.rs
@@
     pub const TRIM: u8 = 4;
+    pub const EXPLICIT_CALL: u8 = 5;
@@
-        if Self::native_available() && EVENTS.is_started() && cause <= AdviceReleaseCause::TRIM {
+        if Self::native_available() && EVENTS.is_started() && cause <= AdviceReleaseCause::EXPLICIT_CALL {
--- a/crates/platform/aligned-vmem/src/bench_internals/advice/stream/event.rs
+++ b/crates/platform/aligned-vmem/src/bench_internals/advice/stream/event.rs
@@
-        if cause > crate::bench_internals::advice::AdviceReleaseCause::TRIM {
+        if cause > crate::bench_internals::advice::AdviceReleaseCause::EXPLICIT_CALL {
@@
-                    if cause > crate::bench_internals::advice::AdviceReleaseCause::TRIM {
+                    if cause > crate::bench_internals::advice::AdviceReleaseCause::EXPLICIT_CALL {
```

That extension is conditional on `large-cache-idle-release`, matching the existing tagged-capture path. Value 5 fits the existing 3-bit cause field, but that fact alone does not establish a valid format extension: consumer/codec/reducer tests and the new bound have **not** been added or tested. Until those changes are reviewed and land, explicit-release attribution is UNKNOWN; do not claim captured events can distinguish it. This sketch is still uncompiled and requires verification of per-entry eviction behavior, timer-reset semantics, crate feature propagation, and the format consumers. No promise of unchanged APIs or no new diagnostic counter is made.


## Activation oracle and measurement semantics

A treatment sample is **TREATMENT_ACTIVE** only when both proofs are present: the owner's observed Large-cache bytes are available before/after, `before > 0` and `after < before`, **and** `confirmed_native_release_bytes` is available and `> 0`. For treatment, confirmed native release bytes exactly zero means **TREATMENT_NOT_ACTIVATED**, even if cache observation is unavailable; native null means **UNKNOWN**. A complete cache observation disproving a decrease also means **TREATMENT_NOT_ACTIVATED**. A control with correct inactive evidence—observed cache bytes not decreased (`before` and `after` available and `after >= before`) and confirmed native bytes exactly zero—is the expected **CONTROL_INACTIVE**/valid control state. Any observed control cache decrease or native bytes `> 0` is **CONTROL_ACTIVATION_VIOLATION** and blocks the series. Control native null is **UNKNOWN**, even when cache is stable; control with missing cache pair and native zero is also **UNKNOWN**. Series status is **NOT_ACTIVATED** only for any **TREATMENT_NOT_ACTIVATED** sample or **CONTROL_ACTIVATION_VIOLATION**; unknown proof otherwise yields **UNKNOWN**. Capture separately:

* cached usable bytes/occupied slots before and after (path activation and cache-state delta);
* attempted eviction/bytes, if directly exposed (not an OS release claim);
* confirmed native release event and captured mapping/reservation length (native outcome evidence; still not RSS bytes);
* RSS sample immediately after intervention (observational only).

Never call `usable_size`, requested bytes, attempted bytes, mapping length, confirmed native bytes, and RSS change the same measure. The oracle is valid only with instrumentation verified in the chosen build; fail closed when an expected field/accessor is unavailable or ambiguous. Avoid claiming a confirmed OS release from a cache-byte decrease alone.

## Manual-only experiment proposal (blocked pending narrow API)

Compare same workload, same executable/features/host conditions, two arms: control runs the quiet-owner Large-cache workload without calling release; treatment performs the same workload, then calls `release_idle_current_thread()` after idle. Each arm/repetition is a fresh subprocess so caches, allocator lifetime and RSS are isolated. Exactly **10 paired repetitions**; each pair uses the same scenario, build, seed/input and placement protocol, with order balanced deterministically. One JSON record per sample, strict schema validated by the reducer. Names include scenario, arm, rep, and sample ordinal to make every artifact unique. Do not merge jobs/hosts into a pair.

At a fixed idle boundary record cache oracle and confirmed native release bytes before/after intervention; treatment requires both observed cache decrease (`before > 0`, `after < before`) and observed confirmed native release bytes `> 0` for every sample. A control with observed cache bytes not decreased (`before` and `after` available and `after >= before`) and confirmed native bytes exactly 0 is the expected `CONTROL_INACTIVE`/valid control state. Any observed control cache decrease or native bytes `> 0` is `CONTROL_ACTIVATION_VIOLATION` and blocks the series; missing native confirmation is `UNKNOWN`, including if cache is unchanged. Treatment known failure is `TREATMENT_NOT_ACTIVATED`; treatment missing native confirmation is `UNKNOWN`. Series status is `NOT_ACTIVATED` only for failed treatment proof or control violation; expected inactive control is not `NOT_ACTIVATED`. Treatment calls API and control performs an equal-duration no-op boundary; record RSS immediately after intervention/control, then measure the first subsequent Large operation latency (including allocation and required touch, fixed across arms). Also capture cache oracle after intervention and post-operation. Keep the interval/warmup/workload fixed, and ensure no owner event accidentally invokes IdleRelease before the explicit treatment call. Use a build with IdleRelease disabled to isolate explicit-call behavior, if the API is independently compiled; if impossible, report that confound and do not call the result narrow API evidence. Pin exact feature set and OS RSS source in future slot results.

Report paired RSS-after intervention (treatment/control ratio and signed delta) and first-Large-operation latency ratio and signed delta separately, with per-repetition values and aggregate medians. The reducer represents every ratio and delta/median as an exact JSON `{numerator, denominator}` rational, including integral values as denominator 1; no float conversion is used. Apply the peak-memory guard to treatment/control medians of `peak_rss_bytes` using exact integers/rationals: escalation occurs only when `treatment_peak_median * 10 > control_peak_median * 11` **and** peak delta is strictly >64 MiB (64*1024*1024 bytes). This historical dual guard is a conservative escalation convention, not a proven causal threshold. Report latency without a preregistered GO threshold. RSS may change late, not at all, or independently of allocator activity.

## Ghost zero-cost rules

1. Future proof/reverification should run `scripts/ghost_zero_cost.mjs --require-ir` against the immutable baseline and implementation, with non-null IR identities and exact zero delta; do **not** pass `--allow-declared-runtime`. An exit-zero SKIP is not evidence. This work did not run it; no result is available.
2. Feature-off implementation must compile away: no new dispatch, data field, atomic, call, or changed hot-path control flow when the feature is absent. Structural cfg is necessary, not proof.
3. Enabled policy-off and feature-off are distinct cases. Measure/review enabled-mode overhead separately; do not claim the branch is free.
4. No default/production feature change; IdleRelease's existing adaptive/NUMA exclusions remain respected unless separately reviewed.
5. With no new ordering sites, a `ghost-rules.json` addition is likely unnecessary. If implementation adds a diagnostic atomic or cause counter, however, its scope must be decided (likely counter/per-heap scope versus reason-protocol review); the reviewer must verify whether and how it belongs in the ghost rules. No such addition or review is claimed here.

## Likely EV-1 `source_scope.csv` rows

Future proof/reverification should include `scripts/ghost_inventory.mjs --check` and `scripts/verify-evidence-registry.mjs`, with the latter consuming `docs/evidence/source_scope.csv`. Likely existing EV-1 coverage rows R0-16/R0-17 cover the strict trim owner entry and teardown path, respectively; confirm the row definitions and witnesses. That coverage is not established here as proving this proposed narrow Large-only eviction: the scope/witnesses need checking and likely extension to cover the exact API entry, owner delegation, and Large-only drain behavior. Do not treat current witnesses as proof of this proposal.

Proposed scope rows (paths are source locations observed in this worktree; resolve exact row labels/line ranges when the implementation/slot is authored):

| Scope | Likely source/path | Rationale |
|---|---|---|
| API owner lookup | `src/global/sefer_alloc/diag.rs` | Existing `trim_current_thread()` and `current_for_trim()` pattern; new public surface would live adjacent. |
| owned heap delegation | `crates/core/sefer-registry/src/registry/heap_core/` | Narrow owner-only HeapCore method; exact module/file must be confirmed at implementation. |
| Large drain / timer reset | `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large_cache_eviction.rs`; `.../alloc_core_large_idle.rs` | `evict_all()` and IdleRelease timer reset/cause path. |
| public API/export and feature topology | `src/global/sefer_alloc/`, root `Cargo.toml`, relevant crate manifests | Confirm API availability and cfg edges; no manifest changes proposed here. |
| measurement-only judge and diagnostics | `examples/` (only if later needed), `src/global/sefer_alloc/diag.rs` debug accessors | Existing cache-used-byte observer and slot geometry/counters; instrumentation must not alter product behavior. |

This list is provisional. No `source_scope.csv` is created or changed in this documentation-only task. None of the proof/reverification scripts above were run; no results are available.

## Secondary broad-trim comparand (not the narrow API experiment)

`examples/p426_idle_release_existing_api/main.rs` is a manual, measurement-only comparator for the already-public `SeferAlloc::trim_current_thread()`. It explicitly measures broad trim semantics (including unrelated trim work), and cannot produce evidence for `release_idle_current_thread()`: each one-sample JSON line labels `intervention` as `broad_trim_current_thread` and sets `narrow_api_evidence` to `false`. It is an independent executable launched once per sample/subprocess; control executes the same touched Large allocation/free workload and idle interval but makes no trim call, while treatment invokes the broad trim once. Each process samples RSS immediately before/after the intervention and times the first subsequent touched Large operation. When built with `production,internals,bench-internals` (recommended for cache/release diagnostics), it additionally records the existing caller-cache-used-byte gauge and `segments_released_total`; these are distinct quantities, and the latter is process-wide. `dbg_current_large_cache_used_bytes()` requires `alloc-decommit + internals + bench-internals` (`production` supplies `alloc-decommit`). The JSON oracle fields are populated only under the example's full cfg conjunction (`production + alloc-decommit + internals + bench-internals`), and otherwise are null. `segments_released_total` in `stats()` is available from `production`, but this example's current observation block combines both diagnostics under `internals + bench-internals` (and the full production/alloc-decommit conjunction), so it too is emitted null outside that conjunction. RSS is observational and is not equated to cache bytes or segments released. This comparand neither fills nor changes the blocked narrow-target slot.

## Decision boundary / empty results

P426's narrow API deliverable remains design plus blocked manual slot/reducer only. The broad-trim comparator is secondary and cannot satisfy that slot. No slot was dispatched. No narrow implementation, measurement, estimate, actual effect, zero-Ir result, or owner decision is claimed.

| Scenario | Paired reps | RSS-after intervention | First Large op latency | Activation/native confirmation | Status |
|---|---:|---|---|---|---|
| — no measurements — | — | — | — | — | not run |
