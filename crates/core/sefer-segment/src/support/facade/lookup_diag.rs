//! Task #362: per-thread canonical/bank lookup diagnostic observers. Pure
//! `core::cell::Cell` state behind a `thread_local!` — no atomics, no unsafe,
//! no allocator metadata writes. Every bump is a no-op unless the diagnostic
// has been explicitly activated with [`enable`] for the current thread, so a
// plain `bench-internals` build (and a production build, where the whole
// module is compiled out) observes zero behavior change: the canonical lookup
// path still returns exactly the same lookup result.
//
// Mechanical split of the former nested `pub mod lookup_diag` inside
// `facade/counters.rs` (one-file/one-export style; pure code movement — the
// module keeps its historical public path
// `sefer_segment::support::counters_impl::lookup_diag` via a re-export in
// `counters.rs`, and is mounted here as `lookup_diag_impl` in
// `support/mod.rs`).

/// Per-run counts for the `canonical_base_of` / bank lookup mechanism
/// (snapshot of a thread's diagnostic counters; read only AFTER the
/// measured region is stopped by the consumer, e.g. the g1 wild judge).
#[doc(hidden)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct LookupDiagSnapshot {
    /// `canonical_base_of` (read-only) calls entered.
    pub canonical_calls: u64,
    /// Calls whose tier-1 single-entry memo (last_key) missed.
    pub memo_misses: u64,
    /// Calls whose tier-1 direct-mapped `own_cache` probe missed.
    pub own_cache_misses: u64,
    /// Tier-2 `hash_find` fallback probes (ordinary, no bank hit).
    pub hash_find_fallback: u64,
    /// Tier-2 `hash_find` probes attributable to a bank-hit cost probe
    /// (the diagnostic read-only bank probe HIT, so the hash probe's
    /// cost is the bank-hit case's fallback cost).
    pub hash_find_bank_probe: u64,
    /// `bank_find` calls (production bank-chance lane AND diagnostic
    /// cost probes).
    pub bank_find_calls: u64,
    /// `bank_find` exact hits.
    pub bank_find_hits: u64,
    /// Bank-chance lane activations (`bank_probe_arm` entered).
    pub bank_chance: u64,
}

#[derive(Clone, Copy, Default)]
struct Counts(LookupDiagSnapshot);

impl Counts {
    const fn zeroed() -> Self {
        Counts(LookupDiagSnapshot {
            canonical_calls: 0,
            memo_misses: 0,
            own_cache_misses: 0,
            hash_find_fallback: 0,
            hash_find_bank_probe: 0,
            bank_find_calls: 0,
            bank_find_hits: 0,
            bank_chance: 0,
        })
    }
}

thread_local! {
    static ACTIVE: core::cell::Cell<bool> = const { core::cell::Cell::new(false) };
    static COUNTS: core::cell::Cell<Counts> =
        const { core::cell::Cell::new(Counts::zeroed()) };
}

/// Activate the diagnostic for the CURRENT thread only. While inactive,
/// every bump below returns before touching any state.
#[doc(hidden)]
pub fn enable() {
    ACTIVE.with(|a| a.set(true));
}

/// Deactivate the diagnostic for the current thread. Counters are kept
/// (use [`reset`] to clear them); this only stops further bumps.
#[doc(hidden)]
pub fn disable() {
    ACTIVE.with(|a| a.set(false));
}

/// Whether the diagnostic is active on the current thread.
#[doc(hidden)]
#[must_use]
pub fn active() -> bool {
    ACTIVE.with(core::cell::Cell::get)
}

/// Zero the current thread's counters (activation state is unchanged).
#[doc(hidden)]
pub fn reset() {
    COUNTS.with(|c| c.set(Counts::default()));
}

/// Read the current thread's counters without clearing them.
#[doc(hidden)]
#[must_use]
pub fn snapshot() -> LookupDiagSnapshot {
    COUNTS.with(|c| c.get().0)
}

/// Read-and-clear: a per-run window snapshot that also starts the next
/// window from zero.
#[doc(hidden)]
#[must_use]
pub fn take() -> LookupDiagSnapshot {
    COUNTS.with(|c| {
        let s = c.get().0;
        c.set(Counts::default());
        s
    })
}

#[inline(always)]
fn bump(f: impl FnOnce(&mut LookupDiagSnapshot)) {
    if !ACTIVE.with(core::cell::Cell::get) {
        return;
    }
    COUNTS.with(|c| {
        let mut s = c.get().0;
        f(&mut s);
        c.set(Counts(s));
    });
}

/// One read-only `canonical_base_of` call entered.
#[inline(always)]
pub fn bump_canonical_call() {
    bump(|s| s.canonical_calls = s.canonical_calls.wrapping_add(1));
}

/// The call's single-entry memo missed (must follow a `canonical_call`).
#[inline(always)]
pub fn bump_memo_miss() {
    bump(|s| s.memo_misses = s.memo_misses.wrapping_add(1));
}

/// The call's `own_cache` probe missed (must follow a `memo_miss`).
#[inline(always)]
pub fn bump_own_cache_miss() {
    bump(|s| s.own_cache_misses = s.own_cache_misses.wrapping_add(1));
}

/// Classify the upcoming tier-2 fallback: runs the (read-only) bank
/// cost probe ONLY while the diagnostic is active — the closure is not
/// invoked at all otherwise — and reports whether it hit, so the
/// subsequent `hash_find` can be attributed to the bank-hit cost probe
/// case vs the ordinary fallback case. The probe itself bumps
/// `bank_find_calls`/`bank_find_hits` through `bank_find`.
#[cfg(feature = "bench-internals")]
#[inline(always)]
pub fn classify_bank_probe(probe: impl FnOnce() -> Option<*mut u8>) -> bool {
    if !ACTIVE.with(core::cell::Cell::get) {
        return false;
    }
    probe().is_some()
}

/// Attribute the (already executed) tier-2 `hash_find` fallback.
#[inline(always)]
pub fn bump_hash_find(bank_probe_hit: bool) {
    bump(|s| {
        if bank_probe_hit {
            s.hash_find_bank_probe = s.hash_find_bank_probe.wrapping_add(1);
        } else {
            s.hash_find_fallback = s.hash_find_fallback.wrapping_add(1);
        }
    });
}

/// `bank_find` entered (any caller: lane, diagnostic cost probe).
#[inline(always)]
pub fn bump_bank_call(hit: bool) {
    bump(|s| {
        s.bank_find_calls = s.bank_find_calls.wrapping_add(1);
        if hit {
            s.bank_find_hits = s.bank_find_hits.wrapping_add(1);
        }
    });
}

/// Bank-chance lane activation (`bank_probe_arm` entered).
#[inline(always)]
pub fn bump_bank_chance() {
    bump(|s| s.bank_chance = s.bank_chance.wrapping_add(1));
}
