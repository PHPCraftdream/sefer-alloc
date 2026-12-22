Decommit the payload of cached Large blocks while keeping the cache slots.

When the resolved choice is `Release`, every admitted deposit into the per-heap Large
cache (both the own-thread free path and the owner-side reclaim of a
foreign-freed segment) issues one eager payload decommit through
`os::decommit_pages` over the reservation-relative range
`[reservation_back + payload_offset, reservation_back + span_usable)`, after
the segment is removed from the segment table and its lifecycle cache
transition completes and before the cache slot is published. Slot identity,
the VA reservation, `reserved_capacity`, the slot's `usable_size`, the byte
accounting `large_cache_used_bytes`, and the budget/headroom/decay machinery
are unchanged. A cache hit still returns the non-fresh signal (`is_fresh ==
false`), so `alloc_zeroed` keeps its explicit zeroing and the Large-side
freshness-skip logic never treats a reused slot as OS-zeroed. The non-zero
payload bytes written before a free are therefore not guaranteed readable
after reuse: on Linux a hit re-faults zero pages as touched; on Windows the
hit path recommits the payload range before any header or payload write.

Type: `CachedPayloadDecommit` (`Keep` / `Release`), a mandatory explicit
choice with no default and no fallback value. Every constructor that creates
a `LargeCacheConfig` takes it explicitly: `LargeCacheConfig::new(choice)`,
`LargeCacheConfig::large_dense(choice)`,
`LargeCacheConfig::for_profile(profile, choice)`, `Profile::to_config(choice)`,
`SeferAlloc::new(choice)`, `SeferAlloc::with_profile(profile, choice)`,
`AllocCore::new(choice)`, `AllocCore::new_with_owner(owner, choice)`,
`SeferConfig::new(choice)`, `SeferDenseConfig::new(choice)` (and the
`HeapRegistry::claim_lease`/`dbg_claim_lease` test/registry entry points).
There is no `Default` implementation for `CachedPayloadDecommit` and no
default-value constant. `Keep` is the former `false`
value (cached payload stays committed — the measured baseline branch);
`Release` is the former `true` value. The `.decommit_cached_payload(bool)`
setter remains as an explicit override (`true` -> `Release`, `false` ->
`Keep`) and always wins over the constructor choice; it survives
`Copy`/`Debug` round-trips. The earlier staged default-flip plan is
superseded by owner decision 2026-12-21 (task #544 / P623): there is no
default to flip.

Platform semantics (compile-time gate
`Reservation::decommit_reclaims_and_zeroes()`): on Linux/Android the deposit
call is `MADV_DONTNEED` (the mapping stays valid and the kernel re-faults a
zero page on first touch, so a hit needs no extra call); on Windows the call
is `VirtualFree(MEM_DECOMMIT)`, so the hit path calls
`os::recommit_pages` over the payload range before any header/payload write.
If that recommit returns `false` (commit-charge exhaustion, true OOM, or a
contract violation), NO payload byte is touched: the initializing reservation
is released through the normal release funnel and the allocation falls back
to a fresh mapping (or null on true OOM). On the Darwin family, the four
BSDs, interpreter-based checkers and the `aligned_vmem_mock` backend the query is `false`, so no
decommit call is made at all and the flag is a documented no-op (the deposit
keeps today's committed-pages behaviour).

When to choose `Release` / `Keep`: choose `Release` for RSS-sensitive workloads whose peak
is dominated by retained-but-free Large cache payload (the P613 boundary
measured a cache-off ceiling of -72.80% (-382.9 MiB) in `large`,
-19.26% (-22.2 MiB) in `wild`, and -1.99% (below the bar) in `phase`;
see docs/perf/P613_PEAK_RSS_RETENTION_SHARE_DESIGN.md and the P613 results
report; one-host evidence, and those cache-off numbers are an UPPER BOUND of
this flag's win because the flag keeps slot reuse). Choose `Keep` for
RSS-insensitive latency-critical Large churn, Windows-heavy workloads where
the per-hit recommit is expected to cost more than the cache saves, and
THP-dense reuse (see below). No P619 measurement of this flag exists yet at
implementation landing; quote the P613 boundary numbers only as an upper
bound, never as a measured win of the flag. The P613 informational time
columns for the cache-off arm were 1.9570 [1.9168, 1.9980] vs mimalloc in
`large` and 1.3836 [1.3547, 1.4131] in `wild` (upper bounds of the
cache-off cost, not an estimate of this flag's cost).

Interactions: the flag changes deposit-time residency only. `budget_bytes`,
`headroom_bytes`, decay interval/rate and `LargeCacheMode::IdleRelease`
are unchanged; `huge_page_*` advice is still applied once per fresh
reservation and never on a cache hit, so a decommitted reuse loses its
huge-page backing (THP-cold reuse; the advised-byte ledger keeps counting
until release and is not RSS); realloc move destinations and Small-to-Large
promotions allocate through the same `alloc_large` hit path and therefore
pay the same recommit/re-fault on a hit; `ReallocMove` destinations follow
the configured choice. Settings are per heap and fixed
at first claim: a conflicting later request keeps the old resolved value and
increments `config_conflicts_total()` (visible through `stats().config_conflicts`;
this is NOT the THP tuple's `ThpRuntime::conflicts()` counter). The
resolved value is readable through `resolved_decommit_cached_payload()` and,
with `internals`, through `dbg_resolved_decommit_cached_payload()`; a
bound heap's resolved value is exposed by
`LargeCacheRuntimeConfig::decommit_cached_payload`.
