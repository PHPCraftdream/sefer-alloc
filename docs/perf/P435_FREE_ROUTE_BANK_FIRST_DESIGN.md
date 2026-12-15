# P435 — free-route bank-first design and preregistration

Status: implementation is opt-in and the archived instrumented measurement is NO-GO. `free-route-bank-first` defaults OFF and is excluded from `production` and every production composition. The task #460 run is instrumented A/B, not clean production A/B; see `docs/perf/P435_FREE_ROUTE_BANK_FIRST_RESULTS.md`. No causal or production-suitability conclusion is claimed.

The current slot is instrumented A/B, not clean production A/B. The judge's `bench-internals` build activates P362 canonical/bank lookup diagnostics inside `pre_timer_diag::begin` (source lines 70–81), before `Instant::now()` in `enabled.rs` (around line 276); their counters then run during the timed region. Therefore any result from this slot includes instrumentation exposure and must not be described as clean production timing. If this instrumented stage is promising, obtain separate authorization for a second clean A/B with lookup diagnostics absent and verify equivalent route activation through evidence from this first stage.

The switch is in `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs`, `lane_second_chance` (current source lines 115–137). `HeapCore::dealloc_fast` calls it only after the size/alignment gate and a tier-1 memo miss (lines 40–42). With the feature enabled, it tries `tier1_bank_probe_arm(key)` first, then `tier1_probe_arm(key)` only after a bank miss; both successful roots enter the existing `lane_second_accept`. If both miss, it calls `lane_miss`, unchanged. With the feature off, the original own_cache-then-bank control flow is selected under `#[cfg(not(feature = ...))]` and the new branch is excluded.

The bank hit is the existing mutating/promotion probe: `tier1_bank_probe_arm` delegates to `SegmentTable::bank_probe_arm`, which checks exact encoded key and exact root, fills own_cache, arms memo and returns the canonical stored root. The own_cache probe checks exact key/root and arms memo. The `lane_second_accept` validates precisely as before; no lookup hit is itself acceptance. All failures still use `lane_miss`/the unchanged routing chain.

## Safety obligations (M2/M3/M7)

M2/M3/M7 are the raw-pointer allocator contract in `docs/INVARIANTS.md`, not ghost-rule IDs and not Region I1–I7.

M2: a successful allocation remains live until its one valid deallocation. The unsafe dealloc/realloc caller contract requires a currently live allocation with the exact required layout and at-most-once deallocation; foreign, stale, interior, and double-freed pointers violate the caller contract, and defensive checks do not guarantee universal detection, no-op behavior, or freedom from UB under misuse.

M3: two simultaneously-live allocations never share a byte; nonoverlap is the soundness-critical property for contract-respecting safe callers.

M7: segment masking is an address lookup key only, not necessarily the canonical reservation root; the allocator table supplies the canonical root. Owner routing transfers one terminal obligation once, and exactly-once accounting assumes the caller transfers the current allocation only once.

Route-scope statements (unchanged by the probe reorder): bank hits require the existing complement-key and root-address equality, and own_cache hits require exact key/root equality, so direct-map collisions miss rather than accept. The fast lane keeps the existing own-thread small-free size/alignment gate and memo-hit logic. Both probe orders converge on `lane_second_accept`, preserving kind, payload/bump, class, state-byte and exact-block validation/invalidation. Registration, unregister, recycle, own_cache clearing, bank clearing, memo invalidation and address reuse are unchanged; the owner-exclusive mutable `HeapCore` borrow and allocator-held root provenance remain the basis, with no new unsafe block, struct field, global table, lock, cross-heap transfer, or raw-pointer API.

Existing memo/cache/bank lifecycle ownership described in P434 §1–2 remains the relevant proof. The P496 observer is non-mutating diagnostic code; it is not reused for this route implementation.

`tests/free_route_bank_first.rs` covers the positive bank-first route plus the bank-miss→own_cache-hit, both-miss→unchanged-chain, and full-own_cache→bank-hit runtime cases using only the existing read-only P496 observer and counters. The alias-dependent cases search up to 150,000 live 2 KiB blocks and skip explicitly if the platform provides no suitable low-5/low-9 segment alias; no debug API, unsafe state injection, or assumed VA layout was added. No test run is claimed for this change.

## Disabled feature shape
 New route code is in a `cfg(feature = "free-route-bank-first")` block; the original routing is in the complementary cfg block. There are no production-struct fields and no new shared runtime selector, counter, or flag. Therefore feature-off compilation excludes the new route branch, and has no data-layout cost. This is a source-level ghost-zero-cost argument only: no codegen/ghost-zero-cost check was run here, so machine-code identity is unverified. The feature declaration is not present in `production`.

## Ghost rules, protocol and draft Invariant-Check

M2/M3/M7 are the raw-pointer allocator safety obligations in `docs/INVARIANTS.md`; they are not ghost-rule IDs and not Region I1–I7. This branch changes no atomic event, lifecycle transition, teardown order, or sidecar protocol. No Ghost inventory site is added because the source only reads existing state and changes probe order; there is no new atomic event.

Exact existing `docs/verification/ghost-rules.json` rules checked as UNCHANGED / not touched by this narrow branch:

- P1 HeapLease: `heap-lease/claim-free-live`, `heap-lease/drop-release` — UNCHANGED / not touched; no claim/drop path or ordering change.
- P3 teardown/drain: `teardown/trim-before-release` — UNCHANGED / not touched; no teardown or drain path change.
- P11 active-kind: `active-kind/set-sole-path`, `active-kind/clear-sole-path` — UNCHANGED / not touched; no active-kind state change.
- P12 depot: `depot/owner-only-access` — UNCHANGED / not touched; no depot access change.
- P10 terminal owner drain: `owner-drain/release-after-empty` — UNCHANGED / not touched; no owner-drain path change.

The source catalog's P7 sidecar bitmap, P8 small sidecar, and P23 remote-free ingress sidecar route protocols are also not modified by this branch; no blanket relevance to them or to other untouched protocols is claimed. No applicable ghost rule is added or changed. `R-Ph3b` is evidence recipe/source-scope metadata, not a ghost rule ID. No ghost-zero-cost run was performed (prohibited), and this is source-level review only.
## P496 data caveats and activation limitation

The existing judge's `bank_chance` is an entry count for the mutating bank probe, not a count of accepted blocks. `bank_find_calls` / `bank_find_hits` also include read-only bank-cost probes from `canonical_base_of`, so equality with `bank_chance` is not an invariant. For ON records let `B=bank_chance`, `C=bank_find_calls`, `H=bank_find_hits`; require `0 <= B <= C` and `H <= C`. At most `C-B` hits can belong to unrelated lookups, so the conservative bank-first hit lower bound is `max(0, H-(C-B))`; report it divided by `B`, and reject zero attempts or zero lower bound. This is a lower bound, not exact route hits. It is meaningful as bank-first evidence only with explicit slot feature/build metadata: in the feature-on source only the bank-first call site is reachable in this lane under cfg. `bank_chance` alone does not distinguish route order. Even a bank hit is not proof that `lane_second_accept` accepted the free or that the path is safe. `tier1_hits/misses` and `lane_second_chance` remain source-ambiguous.

P496 `own_only`, `bank_only`, `both`, `neither`, and `memo_misses` are separate non-mutating population shadows available only in its diagnostic mode, currently only `growmix`/`grow64`. Validate the exact four-key sum against `memo_misses` and retain `both` and `neither` separately; these are diagnostic context, not activation counts, and must not be fabricated for the other scenarios. Population shadows do not establish timing, causality, route activation, acceptance, or safety.

P496's supplied 2026-12-15 single-host, scale-1 run recorded `growmix`: 1,455,058 memo misses, with `bank_only=1,152,818` (79.2%), `both=128,477` (8.8%), `neither=156,417` (10.7%), and `own_only=17,346` (1.2%). The bank-first candidate population is `bank_only + both`, about 88.0%; `bank_only` alone is not the candidate population. The `grow64` run recorded 16,776,916 memo hits out of 16,777,216 frees (~99.998%) and 300 memo misses; those counts do not explain its cost. These are route-population shadows, not route costs, activation, accepted frees, or safety evidence, and are not timing measurements from this task.

## Binary-origin feature identity

`pre_timer_diag::begin` (called before the timer from `enabled.rs`) emits `RESULT p435_bank_first={true|false}` from `cfg!(feature = "free-route-bank-first")` outside the timed region. `docs/perf/p435/p435_slot_tools.py::judge_record` requires exactly one such RESULT line and exactly one judge JSON record, parses the literal `true`/`false`, rejects absent/duplicate/invalid values, and promotes the judge-emitted value into the reducer JSON record as `row["p435_bank_first"]`; the reducer validates it against the slot arm. This is collector promotion of a RESULT preamble, not a new JSON property emitted by `enabled.rs`: `enabled.rs` is unchanged and the judge's root JSON does not add a `p435_bank_first` property. The selftest includes a swapped-binary treatment control that mutates the promoted `p435_bank_first` field while leaving the shoulder `slot_arm` unchanged and must be rejected. This catches swapped binaries from real feature-derived output, not a source-inferred label.

## Preregistered manual-only experiment (historical criteria)

Compare paired OFF/ON binaries built from the same source identity, distinct `CARGO_TARGET_DIR`s, clean release builds, same baseline `production internals bench-internals` features, with ON differing only by `free-route-bank-first`; record source/tree identity, rustc, target, machine, feature list and binary hashes. The six arm orders (`off,on,mi`; `off,mi,on`; `on,off,mi`; `on,mi,off`; `mi,off,on`; `mi,on,off`) repeat cyclically twice over 12 repetitions, same scenario seed across all three arms per repetition. All other arm and source identity checks remain strict. Preregistered GO requires growmix ON/OFF paired upper Student-t 95% CI strictly < 1.0 AND ON/MI upper <= 1.10; each non-primary guard requires ON/OFF upper <= 1.05. Peak RSS stop rule: with twice-medians `on_twice` and `off_twice`, stop iff `on_twice*10 > off_twice*11 AND on_twice-off_twice > 2*64*1024*1024` (equivalent to median ratio >1.10 and signed median delta >64 MiB). Valid evidence returns exit 0 for either GO or NO-GO; invalid/incomplete evidence exits 2; usage exits 64. Only invalid/non-allowable inputs should be nonzero. Task #460 has since run the preregistered instrumented measurement; see the archived results below.

## Results (task #460 archived measurement)

Results are archived in [`P435_FREE_ROUTE_BANK_FIRST_RESULTS.md`](P435_FREE_ROUTE_BANK_FIRST_RESULTS.md) and its summary CSV; the instrumented run's production reducer verdict is **NO-GO**. This replaces the preregistered placeholder table below; criteria above remain the preregistered criteria. No clean-production result is claimed.

| Scenario | Pairs | ON/OFF geometric mean | Paired interval | Peak memory stop | Activation | Decision |
|---|---:|---:|---|---|---|---|
| growmix | 12 | 1.022423 | [1.016758; 1.028120] | false | archived results | NO-GO |
| grow64 | 12 | 0.959569 | [0.905155; 1.017253] | false | archived results | GO |
| regrow | 12 | 1.040374 | [1.028146; 1.052748] | false | archived results | NO-GO |
| wild | 12 | 1.002539 | [0.978140; 1.027546] | false | archived results | GO |
| phase | 12 | 1.006064 | [0.994907; 1.017346] | false | archived results | GO |
| grow1k | 12 | 1.004512 | [0.988243; 1.021048] | false | archived results | GO |
| large | 12 | 0.993486 | [0.984892; 1.002154] | false | archived results | GO |

## Explicit limitations

P496 population observations are not a route activation oracle and are not timing/safety evidence. The P435 paired experiment has now been run and archived in `docs/perf/P435_FREE_ROUTE_BANK_FIRST_RESULTS.md`; see its instrumented-only limits and NO-GO verdict. No clean-production comparison, causal explanation, or production suitability is established. `docs/perf/p435/p435_slot.yml` remains a manual-only `workflow_dispatch` template. The archived run `49561542035` is this slot: the template was copied onto the measurement workflow path `.github/workflows/g1-leafpool-paired.yml` of the throwaway branch `p435-slot-run-20261215` (slot commit `69a9545b7f465c70d738d74a044822177feb7553`, workflow name `p435-free-route-bank-first-manual`) and dispatched there once, as authorized for task #460; the template in the docs tree itself was never dispatched in place.
