//! Cold FIFO eviction and diagnostic methods for the Large cache.
//! Sibling of `alloc_core_large_cache`; both are `alloc-decommit`-gated.

use crate::alloc_core::alloc_core::release_large_mapping;
use crate::alloc_core::alloc_core::{AllocCore, LargeCacheHitCounter};
#[cfg(feature = "internals")]
use crate::alloc_core::alloc_core::{LargeCacheDecayConfig, LARGE_CACHE_SLOTS};
#[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
use crate::alloc_core::alloc_core::{FORCE_DECAY_CLOCK_READ, MAYBE_DECAY_GUARD_PASSED};
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::large::reservation_state::LargeReservationState;
#[cfg(feature = "internals")]
use crate::alloc_core::large_cache_mode::LargeCacheMode;
use crate::alloc_core::segment_header::large_generation;

use super::alloc_core_large_cache::CombinedSlot;
#[cfg(feature = "alloc-decommit")]
use super::alloc_core_large_cache::DECAY_SLICE_BYTES;
#[cfg(feature = "peak-retention")]
use super::alloc_core_large_cache::DECAY_STEP_PARTS;
// R6-T16: consumed only by the internals(+alloc-decommit)-gated decay-tick
// test hooks below.
#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
use super::alloc_core_large_cache::DECAY_CLOCK_CHECK_STRIDE;

impl AllocCore {
    /// P422/task #391: bench-internals-only cause-tagged twin of
    /// [`evict_one_oldest`](Self::evict_one_oldest). Identical eviction
    /// semantics; additionally arms the aligned-vmem `AdviceCapture`
    /// pending release tag (`cause`, victim `usable_size`) so the next
    /// RELEASED capture event records WHY this whole reservation was
    /// released. The tag is consumed exactly once by the native
    /// `release_begin` inside `release_large_mapping`'s existing capture
    /// path; mapping length remains the capture's own recorded geometry —
    /// cause and usable size are tracked distinctly. Diagnostic only: no
    /// release outcome or policy depends on it. Compiled out entirely
    /// without `bench-internals` AND without the crate's own
    /// `large-cache-idle-release` mirror feature (requirement #391: ALL
    /// cause-related code — including this helper's callers' tag sites — is
    /// hidden when the idle feature is off, so untagged bench builds keep the
    /// original `evict_one_oldest` path code-identical).
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "large-cache-idle-release"
    ))]
    #[allow(unsafe_code)] // P2.1 pass 11: same contract as `evict_one_oldest`.
    pub(in crate::alloc_core) fn evict_one_oldest_tagged(&mut self, cause: u8) -> bool {
        let Some(victim_idx) = self.oldest_occupied_slot() else {
            return false;
        };
        if let Some(victim) = self.large_cache_slot_get(victim_idx) {
            aligned_vmem::AdviceCapture::set_release_tag(cause, victim.usable_size);
        }
        self.evict_one_at(victim_idx)
    }

    /// Test-only snapshot of the oldest cached Large reservation.
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    #[doc(hidden)]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub fn terminal_cached_large_state_for_test(&self) -> Option<u64> {
        let idx = self.oldest_occupied_slot()?;
        let slot = self.large_cache_slot_get(idx)?;
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        Some(
            unsafe { crate::alloc_core::segment_header::SegmentMeta::new(slot.base.as_ptr()) }
                .terminal_snapshot()
                .large_state,
        )
    }
    /// FIFO-evict cached spans until at least `min_bytes` of cache have been
    /// released to the OS, or the cache is empty. Each iteration evicts the
    /// occupied slot with the smallest `seq` (task D1: true insertion-order
    /// FIFO, not array-index order — see the `CachedLarge::seq` doc comment
    /// for why index order stopped being a valid proxy once
    /// `LARGE_CACHE_SLOTS > 2`). The OS reservation of each evicted span is
    /// released immediately.
    /// J14: evict the FIFO-oldest span under deposit pressure, remembering
    /// its size as gone for the learned retention policy.
    #[cfg(feature = "alloc-decommit")]
    pub(in crate::alloc_core) fn evict_oldest_noting_gone(&mut self) -> bool {
        #[cfg(feature = "large-cache-adaptive")]
        if let Some(victim_idx) = self.oldest_occupied_slot() {
            if let Some(victim) = self.large_cache_slot_get(victim_idx) {
                let victim_size = victim.usable_size;
                self.large_cache_note_gone(victim_size);
                // P422/task #391: deposit-pressure eviction is an
                // admission-pressure FIFO release, NOT a Lazy-decay or idle
                // release — tag it so the judge can attribute the captured
                // RELEASED event correctly (bench-internals + idle-release
                // features only; idle OFF → no tag, no new code).
                #[cfg(all(feature = "bench-internals", feature = "large-cache-idle-release"))]
                aligned_vmem::AdviceCapture::set_release_tag(
                    crate::AdviceReleaseCause::FIFO_ADMISSION,
                    victim_size,
                );
                return self.evict_one_at(victim_idx);
            }
        }
        #[cfg(all(feature = "bench-internals", feature = "large-cache-idle-release"))]
        {
            self.evict_one_oldest_tagged(crate::AdviceReleaseCause::FIFO_ADMISSION)
        }
        // Untagged fallback covers bench-internals WITHOUT the idle feature
        // too: the legacy path is code-identical there.
        #[cfg(not(all(feature = "bench-internals", feature = "large-cache-idle-release")))]
        self.evict_one_oldest()
    }

    #[cfg(feature = "alloc-decommit")]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub(super) fn evict_at_least(&mut self, min_bytes: usize) -> usize {
        let mut released = 0usize;
        while released < min_bytes {
            // Find the occupied slot with the smallest seq (true FIFO-oldest).
            let Some(victim_idx) = self.oldest_occupied_slot() else {
                break; // Cache is empty.
            };
            let victim = self.large_cache_slot_take(victim_idx);
            self.large_cache_used_bytes = self
                .large_cache_used_bytes
                .saturating_sub(victim.usable_size);
            // Release the OS reservation. The slot was unregistered from the
            // table on deposit (same as `try_evict_to_fit`), so we release
            // directly without touching the table.
            // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
            let meta = unsafe {
                crate::alloc_core::segment_header::SegmentMeta::new(victim.base.as_ptr())
            };
            let generation = large_generation(meta.terminal_snapshot().large_state);
            if !LargeReservationState::new(meta.large_state_atomic()).release_cached(generation) {
                fatal(b"large_cache_eviction: cached release failed\n");
            }
            // SAFETY: `base` is the aligned base of a live segment with an initialized header; the read follows the owner-only `thp_charge` field discipline.
            let charge = unsafe {
                crate::alloc_core::segment_header::SegmentHeader::thp_charge_at(
                    victim.base.as_ptr(),
                )
            };
            // P422/task #391: Lazy-decay step release cause tag (bench-internals
            // + idle-release features only). Distinct from idle/FIFO/trim so the
            // AdviceCapture RELEASED event is attributable; mapping
            // length/usable size unchanged. Idle OFF → no tag, no new code.
            #[cfg(all(feature = "bench-internals", feature = "large-cache-idle-release"))]
            aligned_vmem::AdviceCapture::set_release_tag(
                crate::AdviceReleaseCause::LAZY_DECAY,
                victim.usable_size,
            );
            release_large_mapping(charge, victim.reservation(), victim.reservation_len);
            released += victim.usable_size;
        }
        released
    }

    /// Evict the **entire** large cache — release every cached span's OS
    /// reservation until the cache is empty. Called from the teardown-trim
    /// path (`HeapCore::trim_for_recycle`, task #95/N1) to return retained
    /// large segments to the OS on thread exit rather than leaving them
    /// mapped on a recycled slot. Each eviction releases the FIFO-oldest
    /// entry via [`evict_one_oldest`](Self::evict_one_oldest); the loop
    /// terminates when the cache is empty (`evict_one_oldest` returns
    /// `false`). Cost: O(LARGE_CACHE_SLOTS) — thread exit is cold.
    ///
    /// R1-08: also gated on `alloc-global` — the only caller,
    /// `HeapCore::trim_for_recycle`, lives in `registry`.
    #[cfg(all(feature = "alloc-decommit", feature = "alloc-global"))]
    #[doc(hidden)]
    pub fn evict_all(&mut self) {
        // P660 (task #660): bench-only full-trim release accounting — the
        // whole cache (and any charged spans the callers release through
        // this entry) counts into the per-heap cumulative Large release
        // total. Plain owner-private field; compiled out without
        // `bench-internals`.
        #[cfg(all(feature = "bench-internals", feature = "internals"))]
        let p660_before = self.large_cache_used_bytes;
        // P422/task #391: trim evictions are tagged `TRIM` (bench-internals
        // + idle-release features only) so judges can attribute every captured
        // RELEASED event of a full trim; behavior is otherwise identical to
        // the untagged loop. In IdleRelease mode the reset below doubles as
        // the idle-state reset (P422 §2 rule 6): `last_decay_tick = None`
        // re-arms the idle policy, so the first post-trim eligible owner
        // event only primes.
        #[cfg(all(feature = "bench-internals", feature = "large-cache-idle-release"))]
        while self.evict_one_oldest_tagged(crate::AdviceReleaseCause::TRIM) {}
        #[cfg(not(all(feature = "bench-internals", feature = "large-cache-idle-release")))]
        while self.evict_one_oldest() {}
        #[cfg(feature = "peak-retention")]
        self.trim_peak_large_share();
        #[cfg(feature = "large-region")]
        self.region_trim();
        // An emptied cache restarts accounting like a fresh heap.
        self.last_decay_tick = None;
        self.large_cache_decay_op_count = 0;
        (self.decay_parts, self.decay_owed_mib) = (0, 0);
        // P660: count the full trim's Large release into the cumulative
        // per-heap total (bench-only).
        #[cfg(all(feature = "bench-internals", feature = "internals"))]
        {
            let p660_released = p660_before.saturating_sub(self.large_cache_used_bytes);
            if p660_released != 0 {
                self.p660_note_large_release(p660_released);
            }
        }
    }

    /// P660 (task #660, bench-only): FIFO-evict whole cached spans while the
    /// FIFO-oldest span's usable size fits in `budget`; a unit larger than
    /// the remaining budget is SKIPPED — eviction stops there (the
    /// preregistered bounded-trim rule: never release an oversized unit).
    /// Returns the released byte total (never above `budget`). No decay,
    /// grant, or policy state is touched beyond what
    /// [`Self::evict_at_least`] itself does.
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "bench-internals",
        feature = "internals"
    ))]
    pub(in crate::alloc_core) fn p660_evict_bounded(&mut self, mut budget: usize) -> usize {
        let mut released = 0usize;
        while budget != 0 {
            // Peek before taking: stop at a span too large to fit.
            let Some(idx) = self.oldest_occupied_slot() else {
                break; // Cache is empty.
            };
            let Some(victim) = self.large_cache_slot_get(idx) else {
                break;
            };
            let size = victim.usable_size;
            if size > budget {
                break;
            }
            let before = self.large_cache_used_bytes;
            let _ = self.evict_at_least(size);
            let got = before.saturating_sub(self.large_cache_used_bytes);
            released += got;
            budget = budget.saturating_sub(got);
        }
        released
    }

    /// What the next decay step releases: `decay_rate_bp / 10 000` of the
    /// excess over the retained target. Outstanding Large blocks do not count
    /// (`live_bytes = 0`).
    #[cfg(feature = "alloc-decommit")]
    fn decay_step_bytes(&self) -> usize {
        // Saturating: an excess above `usize::MAX / 10_000` is safe on 32 bits.
        #[cfg(not(feature = "large-cache-adaptive"))]
        let rate = self.decay_config.decay_rate_bp as usize;
        #[cfg(feature = "large-cache-adaptive")]
        let rate = self.large_cache_decay_rate_bp();
        self.decay_excess().saturating_mul(rate) / 10_000
    }

    /// Policed bytes above the retained target.
    #[cfg(feature = "alloc-decommit")]
    fn decay_excess(&self) -> usize {
        #[cfg(not(feature = "large-cache-adaptive"))]
        let target = self.decay_config.headroom_bytes;
        #[cfg(feature = "large-cache-adaptive")]
        let target = self.large_cache_retain_target(); // headroom + J14 learned extra
        self.large_cache_policed_bytes().saturating_sub(target)
    }

    /// Whether an earlier call left a part of the due steps undone.
    #[cfg(feature = "alloc-decommit")]
    #[inline]
    pub(super) fn decay_pending(&self) -> bool {
        self.decay_parts != 0 || self.decay_owed_mib != 0
    }

    /// Run the due decay steps until [`DECAY_SLICE_BYTES`] are released; the
    /// rest stays pending for the next eligible call. A hit may take the excess
    /// away meanwhile, so a pending release is capped by the current excess.
    #[cfg(feature = "alloc-decommit")]
    pub(super) fn run_decay_slice(&mut self) {
        // P660 (task #660): bench-only decay-hit accounting — a step that
        // released Large cache bytes counts once, and its bytes join the
        // per-heap cumulative release total. Plain owner-private field
        // (single-writer, no atomics); compiled out without `bench-internals`.
        #[cfg(all(feature = "bench-internals", feature = "internals"))]
        let p660_before = self.large_cache_used_bytes;
        let mut left = DECAY_SLICE_BYTES;
        let mut owed = (usize::from(self.decay_owed_mib) << 20).min(self.decay_excess());
        loop {
            if owed != 0 {
                let released = self.evict_at_least(owed.min(left));
                left = left.saturating_sub(released);
                // Nothing cached: nothing owed.
                owed = if released == 0 {
                    0
                } else {
                    owed.saturating_sub(released)
                };
            }
            if left == 0 || self.decay_parts == 0 {
                break;
            }
            self.decay_parts -= 1;
            #[cfg(feature = "peak-retention")]
            if self.decay_parts % DECAY_STEP_PARTS != DECAY_STEP_PARTS - 1 {
                let released = self.return_peak_large_slice();
                left = left.saturating_sub(released);
                // A span larger than a slice uses up the parts it covers.
                let extra = (released / DECAY_SLICE_BYTES).saturating_sub(1);
                self.decay_parts -=
                    extra.min(usize::from(self.decay_parts % DECAY_STEP_PARTS)) as u8;
                continue;
            }
            #[cfg(feature = "large-cache-adaptive")]
            self.large_cache_adaptive_interval();
            owed = self.decay_step_bytes();
        }
        // P660: one decay hit per `run_decay_slice` that released anything
        // (counted here, before the pending early-return below, so a
        // partially-drained step still reports its bytes).
        #[cfg(all(feature = "bench-internals", feature = "internals"))]
        {
            let p660_released = p660_before.saturating_sub(self.large_cache_used_bytes);
            if p660_released != 0 {
                self.p660_note_large_decay(p660_released);
            }
        }
        self.decay_owed_mib = u16::try_from(owed.div_ceil(1 << 20)).unwrap_or(u16::MAX);
        if self.decay_pending() {
            return;
        }
        // Debt is owed only while excess remains; later excess gets a fresh
        // interval once this batch has cleared the old excess.
        #[cfg(feature = "peak-retention")]
        let at_target = self.decay_excess() == 0 && !self.holds_peak_large();
        #[cfg(not(feature = "peak-retention"))]
        let at_target = self.decay_excess() == 0;
        if at_target {
            self.last_decay_tick = Some(std::time::Instant::now());
        }
    }

    // ── Phase 2 test seams ────────────────────────────────────────────────────

    /// TEST-ONLY (Phase 2): force a decay tick by rewinding `last_decay_tick`
    /// to be exactly `decay_interval` in the past, then calling
    /// `maybe_decay_large_cache`. This primes the next call for a clock read
    /// without sleeping. A zero interval processes one step; a nonzero
    /// interval processes up to eight due steps if additional time elapses
    /// between rewinding the timer and reading the clock. Calls at or below
    /// headroom remain no-ops unless the diagnostic clock override is enabled.
    ///
    /// Concretely: for a test with `decay_interval = 10s` this makes it
    /// appear as if 10 s have elapsed since the last tick, so the subsequent
    /// `maybe_decay_large_cache` fires immediately.
    ///
    /// R32-8 (task #499, F9): `maybe_decay_large_cache` now throttles how
    /// often it consults the clock at all once past the headroom fast-exit
    /// (see `DECAY_CLOCK_CHECK_STRIDE` and that function's own doc). This
    /// forcing seam BYPASSES that throttle — it primes
    /// `large_cache_decay_op_count` to exactly one call short of the stride
    /// boundary, so the immediately-following `maybe_decay_large_cache` call
    /// passes the stride throttle regardless of how many (or how few)
    /// organic calls happened before it. This guarantees a clock
    /// read when past the headroom guard, not exactly one decay step or an
    /// eviction: bounded catch-up still applies, and a step can be a no-op.
    /// See `docs/perf/R34_11_CATCHUP_DECAY_GATE.md` §1 for the accepted policy;
    /// `tests/large_cache_decay.rs` and R29-13's forced-convergence loop
    /// (`docs/perf/R29_13_LARGE_CACHE_RETENTION_GATE.md` §1.6) use this seam.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    pub fn dbg_force_decay_tick(&mut self) {
        // Rewind last_decay_tick by the full interval so the elapsed check
        // passes.  `checked_sub` returns None if the duration is longer than
        // the time since the epoch (impossible in practice); in that edge case
        // we fall back to `now` which will prime the timer without decaying.
        let interval = self.decay_config.decay_interval;
        self.last_decay_tick = Some(
            std::time::Instant::now()
                .checked_sub(interval)
                .unwrap_or_else(std::time::Instant::now),
        );
        // Bypass the stride throttle deterministically: prime the op-count to
        // one short of the boundary so the `wrapping_add(1)` inside
        // `maybe_decay_large_cache` lands exactly on a multiple of
        // `DECAY_CLOCK_CHECK_STRIDE`, guaranteeing this call reads the clock.
        self.large_cache_decay_op_count = DECAY_CLOCK_CHECK_STRIDE - 1;
        self.maybe_decay_large_cache();
        // A forced tick is the whole batch, not its first slice.
        while self.decay_pending() {
            self.run_decay_slice();
        }
    }

    /// TEST-ONLY: backdate an existing decay timer without running decay.
    /// Missing timers and unrepresentable subtraction leave all bookkeeping
    /// unchanged. Success primes the next eligible call to read the clock.
    /// Only inert timer/stride bookkeeping changes; no pointers are accessed.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    pub fn dbg_backdate_decay_timer(&mut self, by: core::time::Duration) {
        let Some(tick) = self.last_decay_tick.and_then(|tick| tick.checked_sub(by)) else {
            return;
        };
        self.last_decay_tick = Some(tick);
        self.large_cache_decay_op_count = DECAY_CLOCK_CHECK_STRIDE - 1;
    }

    /// TEST-ONLY (Phase 2): override the decay configuration at runtime.
    /// Lets tests specify exact parameters without relying on env vars
    /// (which are process-global and therefore flaky in parallel runs).
    ///
    /// - `rate_bp`: decay rate in basis points (100 = 1%, 1000 = 10%).
    /// - `interval_ms`: elapsed-time period for counting due steps, not minimum spacing between invocations. Nonzero intervals use bounded catch-up (up to eight steps, timer advanced by `due * interval` while excess remains, debt discarded once the batch reaches headroom); 0 runs one step on every eligible call and bypasses the R32-8 stride throttle (R2-18).
    /// - `headroom`: target cache size in bytes.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    pub fn dbg_set_decay_config(&mut self, rate_bp: u32, interval_ms: u64, headroom: usize) {
        self.decay_config = LargeCacheDecayConfig {
            decay_rate_bp: rate_bp,
            decay_interval: core::time::Duration::from_millis(interval_ms),
            headroom_bytes: headroom,
            // J14: the learned policy and its budget switch are kept.
            #[cfg(feature = "large-cache-adaptive")]
            adaptive: self.decay_config.adaptive,
            #[cfg(feature = "large-cache-adaptive")]
            adaptive_budget: self.decay_config.adaptive_budget,
            decommit_cached_payload: self.decay_config.decommit_cached_payload,
            #[cfg(feature = "peak-retention")]
            peak_retention_steps: self.decay_config.peak_retention_steps,
        };
        // Clear the tick timer: the first eligible nonzero-interval check
        // primes it without decay; a zero interval primes and decays.
        self.last_decay_tick = None;
        (self.decay_parts, self.decay_owed_mib) = (0, 0);
    }

    /// TEST-ONLY (R32-8, task #499, F9): process-wide count of
    /// `maybe_decay_large_cache` calls that passed the fast-path guard and
    /// therefore reached the `Instant::now()` read (path-activation oracle,
    /// R30-8 rule). `bench-internals`-gated: always 0 without it. See
    /// `MAYBE_DECAY_GUARD_PASSED`'s own doc in `alloc_core.rs`.
    #[doc(hidden)]
    #[cfg(feature = "internals")]
    #[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
    #[must_use]
    pub fn dbg_maybe_decay_guard_passed_count() -> u64 {
        MAYBE_DECAY_GUARD_PASSED.load(core::sync::atomic::Ordering::Relaxed)
    }

    /// TEST-ONLY (R32-8, task #499, F9): set the process-wide
    /// `FORCE_DECAY_CLOCK_READ` override used by the F9 clock-read-cost A/B
    /// probe. See `FORCE_DECAY_CLOCK_READ`'s own doc in `alloc_core.rs` for
    /// exactly what this does and why it isolates the clock-read cost from
    /// any headroom-driven hit-rate confound. `bench-internals`-gated.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(all(feature = "alloc-decommit", feature = "bench-internals"))]
    pub fn dbg_set_force_decay_clock_read(forced: bool) {
        FORCE_DECAY_CLOCK_READ.store(forced, core::sync::atomic::Ordering::Relaxed);
    }

    /// TEST-ONLY (Phase 2): return the current decay configuration as
    /// `(decay_rate_bp, decay_interval_ms, headroom_bytes)`.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    pub fn dbg_decay_config(&self) -> (u32, u64, usize) {
        (
            self.decay_config.decay_rate_bp,
            self.decay_config.decay_interval.as_millis() as u64,
            self.decay_config.headroom_bytes,
        )
    }

    /// TEST-ONLY (P619): this heap's resolved `decommit_cached_payload` flag.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    #[must_use]
    pub fn dbg_decommit_cached_payload(&self) -> bool {
        self.decay_config.decommit_cached_payload
    }

    /// TEST-ONLY (P619): process-wide count of Large payload decommit wrapper
    /// calls at the Large-cache deposit sites, immediately before
    /// `os::decommit_pages`; not a confirmed syscall count. Returns 0 unless
    /// `bench-internals` is on.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_large_payload_decommit_count() -> u64 {
        crate::alloc_core::alloc_core::counters::LARGE_PAYLOAD_DECOMMITS
            .load(core::sync::atomic::Ordering::Relaxed)
    }

    // ── end Phase 2 ──────────────────────────────────────────────────────────

    /// Find the occupied COMBINED slot (see [`CombinedSlot`]) with the
    /// smallest `seq` — the true FIFO-oldest entry (task D1). Returns `None`
    /// if the cache is empty. P1-3 (#1985): iterates only the set bits of
    /// [`large_cache_occupied_slots`](Self::large_cache_occupied_slots)
    /// — O(popcount) slot reads, not one `Option` discriminant load per slot
    /// over `large_cache_scan_bound()` (8 with `large-cache-extended` off or
    /// not-yet-materialised, up to 40 once materialised). Still only called
    /// on the large-alloc/dealloc slow paths (never the small hot path).
    /// Short-circuits on `seq == 0`: that is the initial `large_cache_seq`
    /// value, so no occupied slot can beat it (the counter is monotonic) —
    /// and on u64 wraparound the old `min_by_key` picked the LOWEST-INDEX
    /// slot holding the minimum seq, which is exactly what this loop still
    /// returns, so the short-circuit is behavior-preserving even there.
    #[cfg(feature = "alloc-decommit")]
    fn oldest_occupied_slot(&self) -> Option<CombinedSlot> {
        let mut best_idx: Option<CombinedSlot> = None;
        let mut best_seq = u64::MAX;
        #[cfg(not(feature = "large-cache-extended"))]
        {
            // The pre-J14 loop, unchanged: the production build keeps its code.
            let mut occupied = self.large_cache_occupied_within_bound();
            while occupied != 0 {
                let i = occupied.trailing_zeros() as usize;
                occupied &= occupied - 1; // clear the lowest set bit
                if let Some(c) = self.large_cache_slot_get(i) {
                    if c.seq < best_seq {
                        best_idx = Some(i);
                        best_seq = c.seq;
                        if c.seq == 0 {
                            // Initial counter value — cannot be beaten.
                            break;
                        }
                    }
                }
            }
        }
        #[cfg(feature = "large-cache-extended")]
        for i in self.large_cache_occupied_slots() {
            if let Some(c) = self.large_cache_slot_get(i) {
                if c.seq < best_seq {
                    best_idx = Some(i);
                    best_seq = c.seq;
                    if c.seq == 0 {
                        // Initial counter value — cannot be beaten.
                        break;
                    }
                }
            }
        }
        best_idx
    }

    /// Evict the FIFO-oldest cached entry (smallest `seq`, task D1 — see
    /// [`oldest_occupied_slot`](Self::oldest_occupied_slot)) and release its
    /// OS reservation. Returns `true` if an entry was evicted, `false` if the
    /// cache was already empty.
    ///
    /// Used by the admission policy when either the byte-budget would
    /// overflow or all slots are occupied (the loop in the large-`dealloc`
    /// branch evicts-and-retries until both constraints hold or the cache is
    /// empty). The victim was unregistered from the segment table on
    /// deposit, so this function only releases the OS reservation and
    /// updates the byte-budget counter.
    #[cfg(feature = "alloc-decommit")]
    // P422/task #391: with `bench-internals` AND `large-cache-idle-release`
    // both on, every former direct caller (trim loop, deposit-pressure
    // fallback, idle release) goes through the cause-tagged twin
    // `evict_one_oldest_tagged` instead, so this fn is intentionally without
    // a caller in exactly that configuration — in every other configuration
    // (idle feature off, including bench-internals-only builds) it keeps its
    // original live callers and its original code.
    #[cfg_attr(
        all(feature = "bench-internals", feature = "large-cache-idle-release"),
        allow(dead_code)
    )]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub(in crate::alloc_core) fn evict_one_oldest(&mut self) -> bool {
        let Some(victim_idx) = self.oldest_occupied_slot() else {
            return false;
        };
        self.evict_one_at(victim_idx)
    }

    #[cfg(feature = "alloc-decommit")]
    #[allow(unsafe_code)] // P2.1 pass 11: facade removal — direct crate unsafe accessors under documented owner-root contracts.
    pub(super) fn evict_one_at(&mut self, victim_idx: CombinedSlot) -> bool {
        let victim = self.large_cache_slot_take(victim_idx);
        self.large_cache_used_bytes = self
            .large_cache_used_bytes
            .saturating_sub(victim.usable_size);
        // SAFETY: `base` is the canonical registered segment root resolved under the allocator's table/route ownership protocol; the header stays mapped and live for this read (`SegmentHeader::kind_at` # Safety).
        let meta =
            unsafe { crate::alloc_core::segment_header::SegmentMeta::new(victim.base.as_ptr()) };
        let generation = large_generation(meta.terminal_snapshot().large_state);
        if !LargeReservationState::new(meta.large_state_atomic()).release_cached(generation) {
            fatal(b"large_cache_eviction: cached release failed\n");
        }
        // SAFETY: `base` is the aligned base of a live segment with an initialized header; the read follows the owner-only `thp_charge` field discipline.
        let charge = unsafe {
            crate::alloc_core::segment_header::SegmentHeader::thp_charge_at(victim.base.as_ptr())
        };
        release_large_mapping(charge, victim.reservation(), victim.reservation_len);
        true
    }

    /// TEST-ONLY (Phase 1 large-cache budget): return the current running sum
    /// of `usable_size` across all occupied large-cache slots. The test
    /// `large_cache_used_bytes_invariant` compares this against the manual sum
    /// to verify the invariant is maintained.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    pub fn dbg_large_cache_used(&self) -> usize {
        self.large_cache_used_bytes
    }

    /// TEST-ONLY (R32-12, task #503, F8 sub-change (2)): return the raw
    /// `large_cache_occupied` bitmask. Lets a test verify the falsification-
    /// first invariant "bit `i` set ⟺ combined slot `i` is `Some`" directly,
    /// independent of `large_cache_slot_set`/`large_cache_slot_take`'s own
    /// internals — see `tests/large_cache_occupancy_bitmask_invariant.rs`.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    #[must_use]
    pub fn dbg_large_cache_occupied_bits(&self) -> u64 {
        self.large_cache_occupied
    }

    /// TEST/DIAGNOSTIC-ONLY (task D1 → #133): count of `alloc_large` calls
    /// served from `large_cache` (cache hits) for THIS `AllocCore` since it
    /// was constructed. Relaxed load of `large_cache_hits` — diagnostic
    /// only. Task #133 moved this from a process-wide `static` to a
    /// per-heap instance field (see its doc comment); callers that need the
    /// process-wide total should use
    /// `registry::heap_registry::large_cache_hits_total`, which sums this
    /// method's result across every live registry slot.
    ///
    /// R31-14b (task #484, closing P2-11 filed in
    /// `docs/CORRECTNESS_OPEN_ITEMS.md` item 9): retains `alloc-decommit`
    /// plus `internals` gating — NOT tightened to `bench-internals` like
    /// its `HeapCore`-level sibling (`crate::registry::HeapCore::dbg_large_cache_hits`,
    /// tightened by R31-4/task #467). The two are not the same case:
    /// `HeapCore::dbg_large_cache_hits` had zero callers outside
    /// `bench-internals`-gated examples, so CLAUDE.md's benchmark-hook rule
    /// 2 ("no production caller ⇒ MUST default to `bench-internals`-gating")
    /// applied cleanly. THIS method has real regression-test callers —
    /// `tests/alloc_zeroed_fresh_large_skip.rs` and
    /// `tests/regression_large_cache_span_usable_stable.rs` both require
    /// `alloc-core`, `alloc-decommit` and `internals`, but not
    /// `bench-internals`, and assert on this method's return value.
    /// Tightening it would break those tests without a compensating rewrite.
    /// It is also a zero-argument `&self` read of an already-relaxed atomic
    /// counter (no pointer, no mutation) — the hook's read-only safety argument
    /// stands on that shape itself, not merely on inventory membership.
    /// Its historical `PURE_OBSERVERS` entry in the removed
    /// `tests/dbg_hook_safety_tripwire.rs` now lives in
    /// `scripts/verify-dbg-hook-safety.mjs`, alongside its `large_cache_used`/
    /// `large_cache_budget`/`large_cache_mode` siblings. The live scanner checks
    /// the inventory and gates; it does not prove the observer's invariant.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    #[must_use]
    pub fn dbg_large_cache_hits(&self) -> u64 {
        // W3: read the SLOT's counter when bound (the SAME `AtomicU64` the
        // aggregator reads, so per-heap and process-wide agree), else the owned
        // fallback (standalone `AllocCore`). Safe references throughout.
        self.large_cache_hits_sink
            .unwrap_or(&self.large_cache_hits)
            .load(core::sync::atomic::Ordering::Relaxed)
    }

    /// W3: plant the stable `&'static` handle to THIS heap's SLOT-resident
    /// large-cache hit counter. Called (via `HeapCore::bind_large_cache_hits`)
    /// during lease binding, before any alloc on
    /// this heap. Redirects all subsequent increments and diagnostic reads to
    /// the slot's `AtomicU64`, closing the aliasing gap (see
    /// [`LargeCacheHitCounter`]). Idempotent — the slot counter is `'static`,
    /// so re-planting on a re-claim is a harmless no-op.
    ///
    /// Only reachable through an active registry lease (`alloc-global`);
    /// unused in an `alloc-decommit`-without-`alloc-global` build.
    #[inline]
    #[cfg(feature = "alloc-decommit")]
    #[cfg_attr(not(feature = "alloc-global"), allow(dead_code))]
    #[doc(hidden)]
    pub fn bind_large_cache_hits(&mut self, counter: &'static LargeCacheHitCounter) {
        self.large_cache_hits_sink = Some(counter);
    }

    /// TEST-ONLY (Phase 1 large-cache budget): return the `usable_size` of
    /// each large-cache slot as an array of `Option<usize>` (None = empty slot,
    /// Some(sz) = occupied with that many bytes). Lets tests verify the
    /// invariant `sum(Some values) == dbg_large_cache_used()` without exposing
    /// the private `CachedLarge` type.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    pub fn dbg_large_cache_slot_sizes(&self) -> [Option<usize>; LARGE_CACHE_SLOTS] {
        let mut out = [None; LARGE_CACHE_SLOTS];
        for (i, slot) in self.large_cache.iter().enumerate() {
            out[i] = slot.as_ref().map(|c| c.usable_size);
        }
        out
    }

    /// TEST-ONLY (Phase 1 large-cache budget): override the byte-budget at
    /// runtime. Allows a test to set a different budget after calling
    /// `AllocCore::new_with_config`, without constructing a new instance.
    /// Pass `None` for unbounded.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    pub fn dbg_set_large_cache_budget(&mut self, budget: Option<usize>) {
        self.large_cache_budget_bytes = budget;
        // An explicit budget is the caller's, not the adaptive policy's.
        #[cfg(feature = "large-cache-adaptive")]
        {
            self.decay_config.adaptive_budget = false;
        }
    }

    /// TEST-ONLY (R14-5, task #290): read back the CURRENTLY RESOLVED
    /// byte-budget (`None` = unbounded). Lets a test verify what
    /// `AllocCore::new()`/`new_with_config` actually resolved a config to —
    /// in particular, the `large-cache-extended` feature's own finite
    /// default (`DEFAULT_EXTENDED_BUDGET_BYTES`,
    /// `large_cache_config.rs`) — without needing to reconstruct the
    /// resolution logic in the test itself.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    pub fn dbg_large_cache_budget(&self) -> Option<usize> {
        self.large_cache_budget_bytes
    }

    /// P381 (task continuation) MEASUREMENT-ONLY: the byte budget a Large
    /// deposit is checked against right now; `None` = unbounded. Thin
    /// read-only delegation — no sidecar access, no mutation. Gated
    /// `internals` + `bench-internals` (no production caller → CLAUDE.md's
    /// benchmark-hook rule 2)
    /// + `alloc-decommit` (the underlying fn's gate).
    #[cfg(feature = "internals")]
    #[cfg(feature = "bench-internals")]
    #[cfg(feature = "alloc-decommit")]
    #[doc(hidden)]
    #[must_use]
    pub fn dbg_large_cache_effective_budget(&self) -> Option<usize> {
        self.large_cache_effective_budget()
    }

    // ── Phase 3 test seams ────────────────────────────────────────────────────

    /// TEST-ONLY: return the `LargeCacheMode` set at construction time via
    /// [`LargeCacheConfig::mode`]. Lets tests verify the mode stored in the
    /// shard without relying on implementation internals.
    ///
    /// Returns `LargeCacheMode::Lazy` when
    /// `LargeCacheConfig::new(CachedPayloadDecommit::Keep)` was
    /// used (or no `.mode()` call was made on the config).
    ///
    /// [`LargeCacheConfig::mode`]: crate::alloc_core::large_cache_config::LargeCacheConfig::mode
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    #[cfg(feature = "alloc-decommit")]
    pub fn dbg_large_cache_mode(&self) -> LargeCacheMode {
        self.large_cache_mode
    }
}
