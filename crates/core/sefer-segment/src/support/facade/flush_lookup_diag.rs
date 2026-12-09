//! Task #362: FLUSH-SPECIFIC per-thread lookup diagnostic window.
//!
//! The mechanism-wide observers in [`super::lookup_diag_impl`] aggregate
//! EVERY `canonical_base_of` / `bank_find` caller on the thread. The
//! `bank_find` break-even question, however, pertains to the magazine FLUSH
//! candidate lookup only (the single
//! `self.table.canonical_base_of(candidate)` call in
//! `flush_class_internal`). This module scopes the same tier accounting to
//! that one call site: the flush site enters a window with
//! [`with_flush_lookup`], and while a window is open (and the mechanism
//! diagnostic has been activated on the thread — see
//! `lookup_diag_impl::enable`) the mirror `record_*` bumps below, called
//! from the SAME instrumentation sites as the mechanism bumps, accumulate
//! the flush-specific counts.
//!
//! Pure `core::cell::Cell` state behind a `thread_local!` — no atomics, no
//! unsafe, no allocator metadata writes. With no window open (the default;
//! a plain `bench-internals` build never opens one, and a production build
//! compiles the whole module out) every record fn returns before touching
//! any state and the flush lookup result is returned unchanged.
//!
//! One-file/one-export style sibling of `facade/lookup_diag.rs`; exposed
//! cross-crate as `support::counters_impl::flush_lookup_diag` via the
//! re-export in `counters.rs`.

/// Per-run counts for the FLUSH candidate lookup only (snapshot of a
/// thread's flush-scoped diagnostic counters; read only AFTER the measured
/// region is stopped, e.g. by the g1 wild judge).
#[doc(hidden)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct FlushLookupDiagSnapshot {
    /// `canonical_base_of` calls entered from the flush candidate-lookup
    /// call site.
    pub canonical_calls: u64,
    /// Flush calls whose tier-1 single-entry memo (last_key) missed.
    pub memo_misses: u64,
    /// Flush calls whose tier-1 direct-mapped `own_cache` probe missed.
    pub own_cache_misses: u64,
    /// `bank_find` probe calls executed inside the flush window (the
    /// read-only diagnostic bank cost probe of the tier-2 classification).
    pub bank_probe_calls: u64,
    /// Flush-window `bank_find` probes that HIT.
    pub bank_probe_hits: u64,
    /// Tier-2 `hash_find` probes of flush calls attributable to a bank
    /// probe HIT (the diagnostic probe hit, so the hash probe's cost is the
    /// bank-hit case's fallback cost).
    pub hash_find_bank_probe: u64,
    /// Tier-2 `hash_find` probes of flush calls attributable to the
    /// ordinary fallback (bank probe missed or diagnostic inactive for the
    /// classification).
    pub hash_find_fallback: u64,
}

#[derive(Clone, Copy, Default)]
struct Counts(FlushLookupDiagSnapshot);

impl Counts {
    const fn zeroed() -> Self {
        Counts(FlushLookupDiagSnapshot {
            canonical_calls: 0,
            memo_misses: 0,
            own_cache_misses: 0,
            bank_probe_calls: 0,
            bank_probe_hits: 0,
            hash_find_bank_probe: 0,
            hash_find_fallback: 0,
        })
    }
}

thread_local! {
    /// Open-window depth. 0 == no flush window (every record fn is a
    /// no-op). Entries NEVER zero the counters — counting is cumulative
    /// across all candidate lookups of a run; only [`reset`] zeroes.
    static DEPTH: core::cell::Cell<u32> = const { core::cell::Cell::new(0) };
    static COUNTS: core::cell::Cell<Counts> =
        const { core::cell::Cell::new(Counts::zeroed()) };
}

/// Run `f` inside a flush-lookup diagnostic window.
///
/// This is a PURE CLOSURE SCOPE, not an RAII guard: on a NORMAL return the
/// exact prior TLS state is restored — the outermost exit restores depth 0
/// (the only state a caller could observe from outside, since the scope is
/// never opened except here), leaving the counters available for
/// [`snapshot`]/[`take`] (the consumer resets the counters explicitly before
/// the measured region — entry never zeroes them).
/// Nested calls (e.g. a reentrant flush inside the closure) only increment
/// the depth: the inner exit restores the inner prior depth and the outer
/// window's counts are preserved — a nested entry must NOT zero them.
/// Entry NEVER zeroes the counters: `with_flush_lookup` is invoked around
/// EACH flush candidate lookup within a run, so sequential outermost
/// entries accumulate into the one per-run window the judge opened with an
/// explicit [`reset`] (`dbg_flush_lookup_reset`) BEFORE the measured region.
/// If `f`
/// panics, no restore code runs (no `unsafe`, no guard drop
/// machinery): the diagnostic is `bench-internals`-only and a panicking
/// flush is already a process-fatal contract violation, so no recovery
/// path depends on the window state.
#[doc(hidden)]
#[inline]
pub fn with_flush_lookup<R>(f: impl FnOnce() -> R) -> R {
    let prior = DEPTH.with(core::cell::Cell::get);
    // NO counter zeroing here, even at the outermost entry: this scope wraps
    // EVERY flush candidate lookup, so zeroing on `prior == 0` would overwrite
    // the previous lookup's counts and the run total would degenerate to the
    // final candidate lookup. Accumulation across sequential outermost
    // entries is the point; only [`reset`] clears the counters.
    DEPTH.with(|c| c.set(prior + 1));
    let r = f();
    // Restore the exact prior depth on normal return. Nested windows opened
    // (and closed) inside `f` net out to `prior + 1`, so this restores the
    // caller's observed depth exactly; a depth leaked by an inner panic (a
    // contract-fatal case) is discarded with the closure's own window.
    DEPTH.with(|c| c.set(prior));
    r
}

/// Whether a flush-lookup window is open on the current thread.
#[doc(hidden)]
#[must_use]
pub fn is_scoped() -> bool {
    DEPTH.with(core::cell::Cell::get) != 0
}

/// Zero the current thread's flush-window counters (start the next
/// scenario's measurement window from zero; the judge calls this BEFORE its
/// timer, together with the mechanism diagnostic's reset).
#[doc(hidden)]
pub fn reset() {
    COUNTS.with(|c| c.set(Counts::zeroed()));
}

/// Read the current thread's flush-window counters without clearing them.
#[doc(hidden)]
#[must_use]
pub fn snapshot() -> FlushLookupDiagSnapshot {
    COUNTS.with(|c| c.get().0)
}

/// Read-and-clear the current thread's flush-window counters.
#[doc(hidden)]
#[must_use]
pub fn take() -> FlushLookupDiagSnapshot {
    COUNTS.with(|c| {
        let s = c.get().0;
        c.set(Counts::zeroed());
        s
    })
}

/// Flush recording is active only while BOTH the flush window is open AND
/// the mechanism diagnostic has been activated on this thread — the judge
/// is the only activator (`lookup_diag_impl::enable`), so a plain
/// `bench-internals` build that never enables the diagnostic observes zero
/// behavior change from the flush-site window itself.
#[inline(always)]
fn recording() -> bool {
    DEPTH.with(core::cell::Cell::get) != 0 && super::lookup_diag_impl::active()
}

#[inline(always)]
fn record(f: impl FnOnce(&mut FlushLookupDiagSnapshot)) {
    if !recording() {
        return;
    }
    COUNTS.with(|c| {
        let mut s = c.get().0;
        f(&mut s);
        c.set(Counts(s));
    });
}

/// One flush candidate-lookup `canonical_base_of` call entered (mirror of
/// `lookup_diag_impl::bump_canonical_call`, called from the SAME
/// instrumentation site).
#[inline(always)]
pub fn record_canonical_call() {
    record(|s| s.canonical_calls = s.canonical_calls.wrapping_add(1));
}

/// The flush call's single-entry memo missed (mirror of
/// `bump_memo_miss`).
#[inline(always)]
pub fn record_memo_miss() {
    record(|s| s.memo_misses = s.memo_misses.wrapping_add(1));
}

/// The flush call's `own_cache` probe missed (mirror of
/// `bump_own_cache_miss`).
#[inline(always)]
pub fn record_own_cache_miss() {
    record(|s| s.own_cache_misses = s.own_cache_misses.wrapping_add(1));
}

/// A `bank_find` probe ran inside the flush window (mirror of
/// `bump_bank_call`; counts calls and hits).
#[inline(always)]
pub fn record_bank_call(hit: bool) {
    record(|s| {
        s.bank_probe_calls = s.bank_probe_calls.wrapping_add(1);
        if hit {
            s.bank_probe_hits = s.bank_probe_hits.wrapping_add(1);
        }
    });
}

/// Attribute the (already executed) tier-2 `hash_find` of a flush call
/// (mirror of `bump_hash_find`).
#[inline(always)]
pub fn record_hash_find(bank_probe_hit: bool) {
    record(|s| {
        if bank_probe_hit {
            s.hash_find_bank_probe = s.hash_find_bank_probe.wrapping_add(1);
        } else {
            s.hash_find_fallback = s.hash_find_fallback.wrapping_add(1);
        }
    });
}
