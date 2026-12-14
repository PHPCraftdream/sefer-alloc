# P434 — Free-route lever design (research / design only; no runtime code and no default changed; Ir is an instruction count, not time)

This document is research / design only; no runtime code and no default changed; Ir is an instruction count, not time. It describes the current small-free route, states what the existing P433 and P428 artifacts can and cannot support, compares four structural options for changing the route order, and pre-registers an opt-in experiment that would be required before any option could be considered. Nothing here is a measurement, a benchmark result, a runtime change, or a product decision.

Labels used throughout: **OBSERVATION** means read from the current source or from an existing generated report; **INFERENCE** means a conclusion drawn from those observations; **PROPOSAL** means a design or experiment that does not exist yet.

## 1. OBSERVATION — the current small-free route

### 1.1 One owner-held table

`HeapCore` (`crates/core/sefer-registry/src/registry/heap_core/core.rs`) holds `core: AllocCore`; `AllocCore` (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_impl.rs`) holds exactly one `table: SegmentTable` (`crates/core/sefer-segment/src/segment/segment_table/impl_group/segment_table_impl.rs`). There is one `SegmentTable` per heap; it is not process-global and it is not shared between heaps. The free entry points take `&mut HeapCore`, and a `HeapLease` hands that exclusive owner authority to one thread at a time, so table mutation, cache fill, and cache invalidation are serialized by the heap borrow rather than by an internal lock.

The fast lane exists only in the feature shape `alloc-global + fastbin + not(hardened)` (`crates/core/sefer-registry/src/registry/heap_core/free/mod.rs`). Other feature shapes call `dealloc_routing` directly. They have no lane, so they start in the regular route's memo/`own_cache`/hash chain; the bank is a fast-lane structure and is not consulted there.

### 1.2 Lane entry and key derivation

`HeapCore::dealloc` reaches `dealloc_fast` in that feature shape. `dealloc_fast` (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs`) computes a small-class seed from `size - 1`, and rejects to `lane_miss` when `align > MIN_BLOCK` or the seed is past the small table. It then derives a class tag and

```
key = ptr.addr() & !(SEGMENT - 1)
```

That masked integer is only a lookup key. It is not provenance and it is not dereferenced. This distinction is developed in §1.7.

### 1.3 Tier-1 memo

`self.core.tier1_memo()` returns the single stored pair `(last_key, last_root)` from `SegmentTable::memo` (`.../segment_table/impl_group/hash.rs`). The lane compares `memo_key != key`; on inequality it goes to the second chance. On equality it uses the stored `last_root` directly.

The memo holds an **exact segment key and its canonical root** only. `last_root` is not the masked key: it is the allocator-owned root that the table stored in `own_cache` (ultimately from a won `hash_find`, or from a registered base promoted through the bank), or the exact root that `register_payload` placed into the bank and `bank_probe_arm` copied into `own_cache` and the memo. It is filled only from an exact-base `own_cache` hit or an exact-base bank hit, never directly from a won hash probe (`canonical_base_of_mut` and `bank_probe_arm` in the same files).

A memo hit does **not** re-check ownership. That is deliberate: the stored root is a membership witness produced by the current table, and the owner-exclusive `&mut HeapCore` keeps unregister/recycle from changing that membership while the free uses the root. The memo hit still performs the separate checks in §1.7; it only skips the lookup.

### 1.4 Second chance: `own_cache` direct index

On a memo miss, `tier1_probe_arm` calls `SegmentTable::probe_arm` (`hash.rs`). `own_cache` is indexed directly:

```
index = (key >> SEGMENT_SHIFT) & (OWN_CACHE_SIZE - 1)
```

with `OWN_CACHE_SIZE = 32` (`.../segment_table/impl_group/table_constants.rs`). The entry is a `(key, root)` pair. `probe_arm` accepts only when both `cached_key == key` **and** `cached_root.addr() == key`; a collision, an empty slot, or a cached pair whose root differs from the key returns `None`. On an exact hit it arms the memo and returns the stored root.

`own_cache` has **broader semantics** than the fast lane. Its documented invariant (`segment_table_impl.rs`) allows a biased Large payload key that need not equal its reservation root, and `canonical_base_of_mut` fills it from `hash_find` for such keys. The fast-lane `probe_arm` intentionally refuses anything that is not exact-base. A fast-lane exact-only hit must therefore not be conflated with a general hash lookup, and vice versa.

### 1.5 Third chance: the own-segment bank

On an `own_cache` miss, `tier1_bank_probe_arm` calls `SegmentTable::bank_probe_arm` (`hash.rs`). The bank is a direct-mapped array of `(usize, *mut u8)` pairs indexed by

```
(addr >> SEGMENT_SHIFT) & (OWN_BANK_SIZE - 1)
```

with `OWN_BANK_SIZE = 512` and storage in the primordial segment after the hash slots. A filled slot stores the **complement** key and the root: `(!key, root)`. `bank_find` accepts only when `stored == !key` **and** `root.addr() == key`. The zero state of an unfilled slot is `(0, null)`, which cannot equal `!key` for any aligned key; the exact-root comparison is a second, independent condition. On a hit, `bank_probe_arm` writes the pair into `own_cache`, arms the memo, and returns the root.

The bank is populated at registration for a **Small** segment whose payload key equals its base (`register_payload`, both the recycled-slot and append branches in `segment_table_impl.rs`), and at bootstrap for the primordial segment (`.../alloc_core/lifecycle_parts/bootstrap.rs`). In the current tree those are the only `bank_fill` call sites: the bank is not populated from arbitrary won hash probes, it is not populated for Large payload keys, and it is cleared by `bank_clear` from `own_cache_clear`. In short: **the bank is a Small, exact-root fast-lane structure**, while the regular canonical hash accepts biased payload keys such as Large.

The bank costs no per-heap struct bytes: its pairs live in the primordial segment, and its zero pages are touched only as segments are looked up.

### 1.6 `lane_miss` into the regular owner route

Every lane reject tail-calls `lane_miss`, which calls `heap.dealloc_routing(ptr, layout)` (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs`; routing in `crates/core/sefer-registry/src/registry/heap_core_xthread/routing.rs`). `dealloc_routing` calls `owned_block_of`, which calls `AllocCore::canonical_block_of`, which calls `SegmentTable::canonical_base_of_mut`. The regular owner route is therefore:

```
memo -> own_cache -> canonical hash (open addressing)
```

The hash is the linear-probing table in `hash.rs`; deletion is backward-shift deletion, so an empty slot terminates a probe and a miss is unambiguous. If `canonical_block_of` finds no own block, `dealloc_routing` calls `publish_foreign`; the foreign route uses the process route directory and sidecars and does not register the pointer in this heap's table.

Two clarifications follow from this shape:

- **The full hash fallback is not every free.** The lane commits accepted small frees before any hash lookup; memo, `own_cache`, and bank hits also terminate before the hash. Sizes, aligns, feature shapes, and non-fast-lane builds go straight to `dealloc_routing` without a lane. The hash is reached only after the earlier levels miss, or in builds with no lane.
- **Standard routing may re-probe levels.** A second-chance or bank hit has already armed the memo; if its acceptance steps later reject, `lane_miss` enters `dealloc_routing`, whose `canonical_base_of_mut` probes the memo first (now likely a hit) and then `own_cache` again before the hash. The chain does not carry a "already probed" bit.

### 1.7 Key is not provenance; three checks stay separate

An address key proves only that a caller-supplied address equals some stored address. Under strict provenance an equal address does not grant the right to dereference memory. The route therefore reads metadata through allocator-owned stored roots, never through a masked-integer cast. The three checks are independent obligations:

1. **Canonical pointer and provenance.** The root comes from the table: `register_payload` wrote a pointer the allocator derived, `hash_find` returns the owner-slot entry (or the stored root for a biased identity), and the bank stores the registered base. The lane computes `block` by offsetting that root, not by converting the key back into a pointer.
2. **Kind and payload checks.** The lane reads the kind byte at the root, uses the `LANE_PS` payload-start table (Primordial and Small have payload starts; every other kind maps to `usize::MAX`, so large and unknown kinds fail the payload bound), checks the granule bound against the segment bump where that check is compiled (`misuse-checks` or debug assertions), and checks the state-byte tag in the builds that carry it.
3. **Exact block validity.** The offset must name an exact aligned block start of the expected class; where the build carries the state-byte tag, it must also be a LIVE granule for that class. The lane's debug assertions additionally compare its class and acceptance decision with `small_free_guard`. A memo or cache hit never substitutes for these checks; it only removes the lookup.

A hit in the memo, `own_cache`, or bank is therefore a lookup result, not a validity result.

## 2. OBSERVATION — safety lifecycle and address reuse

**Direct-mapped keys and tags.** Memo, `own_cache`, and bank all index by address bits. Collisions overwrite or miss; none of them accepts on an index or tag alone. The memo needs a full key equal to the stored key. `own_cache` needs the stored key equal to the lookup key. The bank needs the complement key match plus the exact-root match. There is no path where a colliding slot with a different full key is accepted.

**Unregister and recycle invalidate in the same owner-exclusive function.** `SegmentTable::unregister` (`segment_table_impl.rs`) removes the route, clears the active-kind bit, NULLs the slot, calls `hash_remove`, then calls `own_cache_clear`, then pushes the slot onto the free list. `SegmentTable::recycle` calls `hash_remove`, then `own_cache_clear`, then releases the reservation, then NULLs the slot and pushes the free-list index. `own_cache_clear` calls `bank_clear`, evicts every `own_cache` entry whose stored root equals the base, and clears the memo when `last_root` equals the base. Because all three invalidations are co-located with the hash removal inside the owner-exclusive function, a removed registration cannot leave a live memo, `own_cache`, or bank entry behind.

**Registration does not fill `own_cache` or the memo.** `register_payload` fills the hash and, for an exact-base Small segment, the bank. `own_cache` is filled only by a won `canonical_base_of_mut` probe or a bank hit; the memo only from an exact-base `own_cache` hit or a bank hit. This is why address reuse does not inherit a stale cache entry from a previous registration: the old entry was removed before the slot could be reused, and registration does not recreate one from the new segment until a lookup wins.

**Primordial banking.** The primordial segment is entered into the bank during bootstrap (`bootstrap.rs`) rather than through `register_payload`; its bank entry therefore exists before any `SegmentTable` method is called and follows the same complement-key/exact-root encoding.

**Pool-retained registered state.** When a Small segment empties, `release_or_pool_empty_segment` (`.../alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs`) may retain it in the small pool. A pooled segment stays registered and mapped; it is not unregistered, so its hash, bank, `own_cache`, and memo entries remain valid membership witnesses for that address. Pool reuse removes it from the pool but does not re-register it, so the existing membership entries remain correct. Membership is still not allocation validity: a free of an address in a pooled segment must still fail the exact-block/tag checks, because no live allocation with that layout exists.

**Large reuse.** A Large free that is admitted to the large cache calls `table.unregister(base)` before the reservation is retained by the cache (`.../alloc_core/alloc_core/mem/mem_impl.rs`). A later Large allocation reuses the reservation through `alloc_large`, which registers it again (`.../alloc_core/large/alloc_core_large.rs`). The old registration is therefore gone before the address can be handed out again, and the new registration is the one that can fill the table and bank.

**Heap lease transfer.** A `HeapLease` transfers the exclusive `&mut HeapCore` authority to another thread; the `SegmentTable` and its memo, `own_cache`, and bank state travel with the heap. This is not a cross-heap migration: it is the same heap continuing under a new owning thread, so its existing registrations remain the membership witnesses. A pointer allocated by heap A and freed through heap B is not own to B; B's table has no entry for it and the foreign route applies. The design does not permit an implicit cross-heap migration of registrations.

**Address reuse ordering.** Virtual-address reuse is safe only because the old registration is invalidated before a new registration can occupy the address. `unregister` and `recycle` remove the hash entry and all three caches in the same call; `register_payload` reuses a slot only after it was NULLed and pushed to the free list. A cached root can therefore never name a different incarnation at the same address.

**Borrow and teardown.** The owner-exclusive `&mut HeapCore` is also what prevents a concurrent teardown from releasing a segment while the free still uses its root: teardown paths need the same owner authority. Foreign frees do not mutate the owner table; they publish through sidecars, and the owner later reclaims them under its own borrow.

## 3. How to read the P433 tier cost (OBSERVATION plus reading rule)

The tier cost must be read from the generated P433 report, not from prose here and not from any remembered number:

- `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md`, growmix `sefer_on` rep1 block, lines 209–225;
- the same report, growmix `sefer_on` rep2 block, lines 272–287;
- the same report, grow64 `sefer_on` rep1 block, lines 493–513;
- the same report, grow64 `sefer_on` rep2 block, lines 554–574.

In the grow64 blocks those leading line ranges contain the block header and the first rows; the `lane_second_chance` row appears later in the same block, so read the block as a unit rather than assuming both lane rows fall inside the quoted range. The companion CSV `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE_summary.csv` carries the same per-function rows in machine-readable form, and `_summary.csv` artifacts are the general cross-check surface for every generated table in this document set.

Reading rules, all of which are structural properties of the generator rather than measured values:

- The `self Ir` column is inclusive of the function's own body — the instructions executed inside it (for a lane, its checks, accept path, and inline tcache push) — and is **self cost, not a sum of its children**.
- The `incoming calls` column counts calls entering that function, not frees and not root operations.
- The `self Ir per free` column normalizes self Ir by the explicit `Run::free` `calls=` records under the marker, not by scenario operations.
- The lane's self cost includes its checks, its accept steps, and its push; it is not the cost of a pure probe.
- Ir is an instruction count, not time. No row in the table prices a lookup in nanoseconds, cycles, cache misses, or TLB behavior.

The P428 result document's generated decision block (`docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md`, lines 170–177) and the companion `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS_summary.csv` are the correct way to read that experiment's preregistered decision. That decision concerns whole flush removal against a parity reference; it is not a decision about a bank-first free route and gives no license to infer one. P426 (`docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md`) is a different real-flush diagnostic with a different window protocol, not a substitute for P428. P428's Callgrind cells contain Sefer OFF and ON only; there is no mi Callgrind comparator in that archive, so no mi-vs-Sefer per-function statement can be extracted from it.

## 4. PROPOSAL / INFERENCE — route options A to D

The current-route statements above are OBSERVATIONS. The options below are PROPOSALS; the risk ordering is INFERENCE from the code shape, not a measurement.

### Option A — process-global direct or sparse map / global hash

A process-global address-to-root table would let every free resolve roots without the per-heap table. The costs are structural and large:

- The heap's `&mut` exclusivity no longer covers the map. Membership would need its own synchronization (sharding, atomics, or a lock), which changes the timing regime under test and adds a contention surface on the free path.
- Address-space and residency cost: the map must span addresses from every heap, and a sparse map either reserves large sparse structures or grows dynamically; either choice has RSS and locality consequences that the per-heap direct-mapped tables do not have.
- Lifetime and hazard: a global entry outlives an individual heap, so teardown must invalidate it exactly, and an address reused by another heap must not inherit the old root. A concurrent free through the map cannot rely on the owner borrow that currently makes root use safe.
- Ownership: a global map would hold roots from heaps with different owners, so access control must be re-established rather than inherited.

No numeric claim is made. The option is qualitatively the highest-risk one because it removes the owner-borrow serialization that the current invalidation argument depends on.

### Option B — merge `own_cache` and the bank

OBSERVATION: `own_cache` is 32 `(key, root)` pairs inline in `SegmentTable`; the bank is 512 pairs in the primordial segment. A merge would nominally remove one of those two structures, but the surviving structure must serve both the broad `own_cache` key space (including biased Large keys) and the bank's 512-slot exact-base Small space. It therefore needs a larger table, a different index, and a unified fill/eviction policy.

Consequences:

- Broad changes to registration, deletion, and Large cleanup. Today the bank is filled only for exact-base Small registrations and cleared by `own_cache_clear`; a merged table must handle Large payload keys, `hash_remove`, `unregister`, `recycle`, and the Large-cache unregister/register cycle under one policy.
- Same-tier hits move farther: a slot that used to be a short bank probe or a 32-slot cache probe now shares one larger direct-mapped table, so the fast-lane and general lookups compete for slots and probe distances change.
- The structural reduction is nominal, not a demonstrated memory win. No measured RSS or timing result exists for a merge.

Risk: higher than C or D because it changes the table's key domain and every invalidation site, not just the order of probes.

### Option C — a second memo or a per-class memo

A second one-entry memo costs one `(usize, *mut u8)` pair per heap. A per-class memo costs one such pair per small class; `SMALL_CLASS_COUNT` is 49 without the medium-class features, 55 with `medium-classes`, and 58 with `medium-classes-wide` (`crates/core/sefer-segment/src/support/size_classes.rs`), so the array is that many pairs per heap before padding. These are structural counts, not measured costs.

A second memo can add an extra hit only when the working set alternates between two exact roots and the single memo is evicted by the alternation. The risks are:

- Extra probing on misses: every miss pays the second probe, so the fast path is unchanged only on the memo hit.
- Possible extra hit: only for the alternating two-key pattern; the gain is workload-dependent and unmeasured.
- Key eviction and invalidation: each memo needs the same invalidation in `own_cache_clear`; a second memo that is not invalidated in lockstep would be a stale-membership bug. Invalidation must compare stored roots, not just keys.
- No extra check on a memo hit: a memo hit still relies on the same canonical-root witness and must still run the kind/payload and exact-block checks. Adding a memo must not add a new acceptance shortcut.

Risk: moderate. The structural change is small, but the benefit case is narrow and the invalidation surface doubles.

### Option D — bank-first only on a memo miss

The order on a memo miss becomes one bank probe, then `own_cache` on a bank miss, then the existing standard chain:

```
memo hit (unchanged)
  -> memo miss
     -> bank probe
        -> hit: arm memo, fill own_cache, run the same acceptance steps
        -> miss: own_cache probe
           -> hit: arm memo, run the same acceptance steps
           -> miss: lane_miss -> dealloc_routing (memo -> own_cache -> hash)
```

Properties:

- The memo-hit path is untouched, and both existing tables are preserved; there is no new route-storage increment.
- A bank miss makes an `own_cache` hit slower than today, because the bank probe is paid first.
- A bank hit performs the promotion writes that `bank_probe_arm` already performs (fill `own_cache`, arm memo).
- There is no second bank attempt after a bank hit or a bank miss. If a bank hit's acceptance steps reject, the chain starts at the memo and does not return to the bank.
- The standard chain may still re-probe `own_cache` after a bank miss; D does not add a "levels already probed" bit.

Risk: lowest of the four. It changes probe order on the memo-miss branch only, reuses the existing acceptance function, and leaves invalidation, the hash, and the memo-hit path unchanged. Its expected downside is the added bank probe on frees that would have hit `own_cache`; its expected upside is ending bank-resident frees one level earlier. Neither direction is measured here.

### Comparative view

INFERENCE: D is the least invasive and the best candidate for an opt-in experiment; C is a small structural addition with a narrow benefit case; B changes the key domain and every invalidation path; A removes the owner-borrow basis of the current safety argument. No option is adopted by this document.

## 5. PROPOSAL — qualitative ceiling

The **upper bound is all self Ir of both lane_* functions; Ir ≠ time**.

That is a deliberately impossible ceiling: it assumes every instruction attributed to `lane_second_chance` and `lane_bank_chance` in the generated P433 rows could be removed, even though those rows already include the checks, the accept path, and the push, and even though a route change must still perform those steps. It is stated before any deduction for probe cost, cache behavior, or the standard chain. It is an instruction-count ceiling on a diagnostic build, not a latency prediction, and it does not predict a wall-clock effect. Read the P433 blocks cited in §3 to see where the lane rows sit; do not turn their values into a time claim.

## 6. PROPOSAL — opt-in experiment plan (pre-registration)

### 6.1 Status and activation

The feature (working name `p434_bank_first`) is **default OFF**, is not part of any production feature set, and is not a production change. It exists only to run the arms below.

The runtime toggle is queryable only **after a memo miss**. A memo hit never reads the toggle and never branches on it. If the toggle is implemented as a first-wins cell, its publication follows P388's first-successful-bind/materialization semantics: a candidate publishes only after the heap has successfully bound or materialized; a failed or contending candidate settles nothing. The query site itself is new (P388's query is on the refill-miss route, not on this free branch), so this design does **not** inherit P388's protocol for the new site; §7 requires a new protocol/scope and fixture if the flag or its counters are added.

### 6.2 Arms

- `b` — baseline binary with no feature compiled in.
- `ctl` — the same feature binary with the runtime toggle OFF.
- `route0` — the feature binary with the toggle ON but the route selector at the existing order (`memo -> own_cache -> bank -> chain`).
- `route1` — the feature binary with the toggle ON and bank-first order (`memo -> bank -> own_cache -> chain`).
- `mi` — mimalloc external control.
- `sys` — system allocator external control.

`b` and `ctl` bound any compile-time or binary-shape effect. `mi` and `sys` are environment and workload controls; they cannot activate the feature and are never used as proof that the feature works.

### 6.3 R30-8 path-activation oracle

Define, per arm and per scenario, counting only frees under the marker:

- `E` — eligible memo misses: memo key unequal to the segment key and the lane's small size/align gate passed.
- `O` — `own_cache` exact hits before the bank probe (route0); `M_o` — route0 `own_cache` probes that found no exact root.
- `B1` — entries into the bank-first probe (route1).
- `B0` — entries into the bank probe after an `own_cache` miss (route0).
- `H_b` — bank probes that found an exact root; `M_b` — bank probes that did not.
- `H_o` — `own_cache` exact hits after a bank miss (route1's second-own hit).
- `F` — full fallback: no root found in either fast table, so `lane_miss` entered the standard chain.
- `A_b` — accepted after a bank hit; `R_b` — rejected after a bank hit that found a root.
- `A_o` — accepted after the second-own hit; `R_o` — rejected after a second-own hit that found a root.
- `A_o0` — accepted after a route0 first-level `own_cache` hit; `R_o0` — rejected after a route0 first-level `own_cache` hit that found a root.
- `H_b0` — route0 bank probes that found an exact root; `M_b0` — route0 bank probes that did not; `A_b0`/`R_b0` — accepted/rejected after such a route0 bank hit.

Required identities:

```
route1:
  E  = B1
  B1 = H_b + M_b
  M_b = H_o + F
  H_b = A_b + R_b
  H_o = A_o + R_o
  E  = A_b + R_b + A_o + R_o + F

route0:
  E  = O + M_o
  O  = A_o0 + R_o0
  M_o = B0 + F
  B0 = H_b0 + M_b0
  H_b0 = A_b0 + R_b0
  E  = A_o0 + R_o0 + A_b0 + R_b0 + F
```

In a route0 arm, the bank-first entry counter must be zero: a nonzero value means the selector did not take effect. In a route1 arm, the after-`own_cache` bank counter must be zero for the same reason. All identities are checked per rep; any mismatch invalidates the rep.

The old broad tier-1 and second-chance counters (`CONTAINS_BASE_TIER1_HITS`/`_MISSES`, `LANE_SECOND_CHANCE_HITS`) are **not sufficient**: they cannot separate a bank hit from an `own_cache` hit, a second-own hit from a full fallback, or an acceptance from a rejection. The oracle needs the new per-outcome cells above.

**Fail closed.** If `E` is zero, or `B1` is zero in route1, or any identity fails, or no accepted-after-first-hit cell is nonzero, the arm has not established activation. The run is reported as invalid, not as a win. A route selector that silently selects route0 in a route1 arm fails closed the same way.

### 6.4 What is timed

- **Decision metric:** `window_split.free_only_ns` from the same marker window (F0), with the same flush semantics as the referenced protocol. Diverted and replayed frees are kept separate from the real flush and are never mixed into one route. The window machinery's branch test, sampling, and shuffle bookkeeping are excluded from the decision metric exactly as in the referenced design.
- **Clean full-round time:** `ns_per_op` for the full scenario, judged separately from the window metric.
- **Guards:** the clean full-round guard must cover `grow64`, `grow1k`, `regrow`, `wild`, `phase`, and the existing large controls. A guard regression in any of them blocks a product claim.
- **Timing separation:** diagnostics are read after the timed region and never gate the decision inside it. The timed candidate path carries no atomics; the only instrumentation in the timed arm is the candidate's own per-thread record, folded at the arm boundary.

### 6.5 Preregistered acceptance

1. **Route effect:** the `route1`/`route0` paired upper confidence bound is below 1 on the decision metric, while both `ctl`/`b` paired intervals contain 1, and the oracle, safety, and workload-equality checks pass. A confidence interval that does not exclude 1 is not a route win.
2. **Window parity:** a separate comparison of `route1` against `mi` must have an upper bound at or below the parity reference of 1.10 on the same window metric. This is a parity check, not a product win; it does not license a claim that the route reaches parity in general.
3. **Clean full-round guard:** no regression per guard scenario, using the preregistered paired direction and confidence bound for each scenario. A guard regression blocks the product claim even if the window metric improves.
4. **Memory:** the corrected-RSS dual rule of the referenced protocol must be satisfied (corrected value positive, fail-closed; ratio and delta bounds as preregistered). A trip yields UNKNOWN.
5. **No hard default claims:** even if all of the above pass, this is an opt-in result. Changing a default is a separate decision with its own preregistration; nothing in this plan implies a default flip, a production deployment, or a universal benefit.

## 7. PROPOSAL — ghost rules and EV-1

No ghost rule by itself proves cache freshness. The freshness argument for memo, `own_cache`, and bank is the structural invalidation in `unregister`/`recycle`/`own_cache_clear` described in §2; a ghost rule can pin an ordering or a sole-path property, but it cannot substitute for that structural argument. The existing rules below must be preserved:

- `heap-lease/*` (`drop-release`, `drop-lost-cas-fatal`, `claim-*`, `oom-rollback-release`, `model-bind`);
- `teardown/*` (`torn-before-trim`, `torn-before-release`, `trim-before-release`, `teardown-without-trim`, `early-release-on-exit`, `rollback-unpublish-first`, `local-dropless`, `guard-lease-cell`);
- `depot/owner-only-access`;
- `active-kind/set-sole-path` and `active-kind/clear-sole-path`;
- `owner-drain/release-after-empty`.

If this work adds a first-wins feature flag or new counters, it needs a **new ghost protocol/scope, a fixture, and an Invariant-Check**; it does not inherit P388's protocol merely because it uses the same first-wins shape. P388's invariants are scoped to its publication and readback sites and its refill-miss query; a free-path query after a memo miss is a different site.

Expected source-scope impact, based on `docs/evidence/source_scope.csv`:

- `R-Ph3b` for the `crates/core/sefer-registry/src/registry/heap_core/free` and heap-core alloc/free paths;
- `R6a-EX4` for `crates/core/sefer-segment/src/segment/segment_table`;
- the broader full-run rows `R4a-03`, `R4b-01`, `R6a-E1`, `R6a-E2`, `R6a-E3`, and `R6a-A10`;
- if the change reaches cross-thread `mem_impl` paths, `R4c-06` and `R4c-07`; if it reaches the TLS/config route, `R4b-04`, `R4b-05`, `R5b-18`, and `R5b-19`.

The exact future diff fixes the final set; the list above is a PROPOSAL based on the current source scope, not a completed impact analysis. EV-1 evidence for every touched unsafe-inventory row must be re-verified on the final head.

## 8. RECOMMENDATION

Begin with the #436/p496 diagnosis of the four outcomes on memo misses: `own_cache`-only, bank-only, both, and neither. The diagnosis must use **non-mutating shadow reads**: it must not arm the memo, must not fill `own_cache`, and must not write the bank. Those reads are excluded from the timing region and from the decision metric; otherwise the act of measuring would change the route it is measuring. The diagnosis is descriptive only, and it does not select an option by itself.

If that diagnosis shows a material bank-only population, the next step is an opt-in experiment for **Option D**, with the arms and acceptance rules of §6. Option D is preferred because it preserves the memo-hit path and both existing tables, and changes only the memo-miss order.

Do not physically sort or reorder blocks to create locality. No block physical sorting is proposed, measured, or implied here.

## What is not established

- No timing price per lookup. Ir is an instruction count, not time; no row in P433 prices a memo, `own_cache`, bank, or hash lookup in nanoseconds, cycles, cache misses, or TLB behavior.
- No result for the bank-first distribution. The outcome split that Option D would produce has not been measured: the keys have not been tried under bank-first order, and the route is not instrumented as proposed.
- No table exact CPU, cache, or TLB behavior. P433 carries the `Ir` event only; no cache or TLB counters were recorded.
- No demonstrated effect and no demonstrated memory result. No RSS, latency, or throughput effect of any option is established, and no production suitability is demonstrated.
- No P428 causal gap established. The P428 decision concerns whole flush removal against a parity reference, not this route; it does not establish why any residual difference exists.
- No mi profile in P433. P428's Callgrind archive has Sefer OFF/ON only, so no mi Callgrind comparison exists for these rows.
