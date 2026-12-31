//! J14 (`large-cache-adaptive`): the Large cache learns the program's reuse
//! habit (`docs/perf/J14_ADAPTIVE_LARGE_CACHE_PREREG.md`).
//!
//! A *mistake* is a Large allocation that misses the cache while a span the
//! cache recently gave back to the OS (a *gone* span) would have served it. Its
//! *distance* is the bytes the cache gave back since that span left, the span
//! included: the extra retention that would have turned the miss into a hit.
//! Distances go into a decaying histogram of log2 buckets; the learned extra
//! is the smallest bucket bound whose cumulative weight (the integral) covers
//! `COVER_PCT` of all mistakes. Each decay interval forgets 1/16 of every
//! weight, a quiet one (no mistake, and hits that used under 1/8 of the learned
//! extra) half and moves every distance down one bucket (the extra halves),
//! while the decay releases 3/4 of the excess per step. The extra never
//! exceeds the heap's recent peak of live Large bytes above the headroom, so
//! the cache never holds more than the program itself recently had live. The
//! 8 base slots behave as in `production` (no byte budget unless the caller
//! sets one); extension slots open only while the learned target has room.
//!
//! Occupancy and histogram state live in the extension sidecar (`AdaptiveState`
//! inside `LargeCacheExtension`); the adaptive-gated booleans in the inline
//! `LargeCacheDecayConfig` are inline fields, whose size effect is covered by
//! the compile-time `HeapCore` size pin. Without the feature every hook is
//! an empty inline function.

#[cfg(feature = "peak-retention")]
use super::alloc_core_large_cache::{DECAY_CLOCK_CHECK_STRIDE, DECAY_SLICE_BYTES};
#[cfg(feature = "large-cache-adaptive")]
use super::large_cache_extended::{self, LARGE_CACHE_EXTENDED_SLOTS};
use crate::alloc_core::alloc_core::AllocCore;
#[cfg(feature = "peak-retention")]
use crate::alloc_core::alloc_core::LARGE_CACHE_OCC_WORDS;
#[cfg(feature = "large-cache-adaptive")]
use crate::alloc_core::alloc_core::{LARGE_CACHE_SIZE_FACTOR, LARGE_CACHE_SLOTS};
#[cfg(feature = "large-cache-adaptive")]
use crate::alloc_core::segment_header::{SegmentHeader, SegmentKind};
#[cfg(feature = "peak-retention")]
use crate::peak_share::PeakShare;

/// Charged bytes one decay step gives back at most.
#[cfg(feature = "peak-retention")]
pub(super) const PEAK_RETURN_BYTES: usize = 128 << 20;

/// Spans remembered after the cache gave them back to the OS under pressure.
#[cfg(feature = "large-cache-adaptive")]
pub(crate) const GONE_N: usize = 256;

/// Extension slots opened per growth step.
#[cfg(feature = "large-cache-adaptive")]
const SLOT_STEP: usize = 8;

/// log2 buckets of the distance histogram (bucket `b` holds `[2^b, 2^(b+1))`).
#[cfg(feature = "large-cache-adaptive")]
const BUCKETS: usize = 48;

/// Weight one mistake adds to its bucket (fixed point, so decay keeps resolution).
#[cfg(feature = "large-cache-adaptive")]
const UNIT: u32 = 1 << 8;

/// Share of the excess over the target the decay releases in a quiet interval, in basis points.
#[cfg(feature = "large-cache-adaptive")]
pub(in crate::alloc_core) const QUIET_RELEASE_BP: usize = 7_500;

/// Share of the mistake weight the learned extra must cover.
#[cfg(feature = "large-cache-adaptive")]
const COVER_PCT: u64 = 90;

/// The learned habit of one heap. Owner-only, inside the extension sidecar.
/// Integers and flags only: it starts as all-zero bytes, written in place.
#[cfg(feature = "large-cache-adaptive")]
pub(crate) struct AdaptiveState {
    /// `(usable, gone)` of spans given back under slot or budget pressure:
    /// `gone` = `given_back` right after the span left; usable 0 = empty.
    gone: [(usize, u64); GONE_N],
    gone_next: usize,
    /// Bytes given back under pressure since the sidecar exists.
    given_back: u64,
    /// Decaying weights of mistake distances by log2 bucket.
    hist: [u32; BUCKETS],
    /// Learned retention above the decay headroom, in bytes.
    pub(in crate::alloc_core) extra: usize,
    /// Live cache-eligible Large bytes, seeded from registered spans when
    /// the adaptive extension is first materialised.
    pub(in crate::alloc_core) live: usize,
    /// Recent peak of `live`, decaying by 1/8 of its distance to `live` per interval.
    pub(in crate::alloc_core) peak: usize,
    mistakes: u32,
    /// The last interval was quiet (the retention went unused).
    pub(in crate::alloc_core) quiet: bool,
    /// Bytes served by cache hits in the current interval.
    hit_bytes: usize,
    /// Mistakes since the sidecar exists (diagnostics).
    pub(in crate::alloc_core) mistakes_total: u64,
    /// `peak-retention`: share of the process budget charged by this heap.
    #[cfg(feature = "peak-retention")]
    pub(in crate::alloc_core) peak_grant: PeakShare<usize>,
    /// Cached bytes admitted on the share, never above `peak_grant`.
    #[cfg(feature = "peak-retention")]
    pub(in crate::alloc_core) peak_held: usize,
    /// Combined-slot bits of the spans counted in `peak_held`.
    #[cfg(feature = "peak-retention")]
    peak_bits: [u64; LARGE_CACHE_OCC_WORDS],
}

#[cfg(feature = "large-cache-adaptive")]
impl AdaptiveState {
    /// Whether any mistake weight is left (the habit is still remembered).
    fn learning(&self) -> bool {
        self.hist.iter().any(|&w| w != 0)
    }

    /// The smallest bucket bound whose cumulative weight covers `COVER_PCT`
    /// of the total, capped at `cap`; 0 without mistakes.
    fn learned_extra(&self, cap: usize) -> usize {
        let total: u64 = self.hist.iter().map(|&w| u64::from(w)).sum();
        if total == 0 {
            return 0;
        }
        let mut acc = 0u64;
        for (b, &w) in self.hist.iter().enumerate() {
            acc += u64::from(w);
            if acc * 100 >= total * COVER_PCT {
                let bound = 1usize.checked_shl(b as u32 + 1).unwrap_or(usize::MAX);
                return bound.min(cap);
            }
        }
        cap
    }

    /// Whether the span in `slot` sits on the share.
    #[cfg(feature = "peak-retention")]
    pub(in crate::alloc_core) fn peak_charged(&self, slot: usize) -> bool {
        self.peak_bits[slot / 64] & (1u64 << (slot % 64)) != 0
    }

    /// The span of `usable` bytes left `slot`; the share is trimmed later,
    /// after the release.
    #[cfg(feature = "peak-retention")]
    pub(in crate::alloc_core) fn peak_forget(&mut self, slot: usize, usable: usize) {
        if self.peak_charged(slot) {
            self.peak_bits[slot / 64] &= !(1u64 << (slot % 64));
            self.peak_held -= usable;
        }
    }
}

#[cfg(feature = "large-cache-adaptive")]
impl AllocCore {
    /// The extension's adaptive state, `None` while the sidecar does not exist
    /// or adaptation is switched off for this heap.
    #[inline]
    #[allow(unsafe_code)] // J14: calls the `unsafe fn deref_large_cache_extension_mut` boundary right
                          // after `self.large_cache_extension` is proven non-null. Sound: the pointer
                          // was produced only by `reserve_large_cache_extension` (typed-initialised),
                          // `AllocCore`'s owner-only discipline (neither `Send` nor `Sync`) rules out a
                          // concurrent reader or writer, and the returned `&mut` is tied to this
                          // `&mut self` borrow, so no other reference to the sidecar is live.
    fn adaptive_ext(&mut self) -> Option<&mut large_cache_extended::LargeCacheExtension> {
        if self.large_cache_extension.is_null() || !self.decay_config.adaptive {
            return None;
        }
        let p = self.large_cache_extension;
        // SAFETY: see the `#[allow(unsafe_code)]` justification above this function.
        Some(unsafe { large_cache_extended::deref_large_cache_extension_mut(p, &*self) })
    }

    /// Read-only twin of [`Self::adaptive_ext`].
    #[inline]
    #[allow(unsafe_code)] // J14: calls the `unsafe fn deref_large_cache_extension` boundary right after
                          // `self.large_cache_extension` is proven non-null. Sound: the pointer was
                          // produced only by `reserve_large_cache_extension` (typed-initialised),
                          // `AllocCore`'s owner-only discipline rules out a concurrent writer, and the
                          // returned `&` is tied to this `&self` borrow.
    fn adaptive_ref(&self) -> Option<&large_cache_extended::LargeCacheExtension> {
        if self.large_cache_extension.is_null() || !self.decay_config.adaptive {
            return None;
        }
        // SAFETY: see the `#[allow(unsafe_code)]` justification above this function.
        Some(unsafe {
            large_cache_extended::deref_large_cache_extension(self.large_cache_extension, self)
        })
    }

    /// Bytes the cache keeps without decay: the headroom plus the learned extra.
    #[inline]
    pub(in crate::alloc_core) fn large_cache_retain_target(&self) -> usize {
        let headroom = self.decay_config.headroom_bytes;
        headroom.saturating_add(self.adaptive_ref().map_or(0, |e| e.adapt.extra))
    }

    /// Release rate of the decay step in basis points: [`QUIET_RELEASE_BP`] while the last interval was quiet,
    /// the configured rate otherwise.
    #[inline]
    pub(in crate::alloc_core) fn large_cache_decay_rate_bp(&self) -> usize {
        let rate = self.decay_config.decay_rate_bp as usize;
        if self.adaptive_ref().is_some_and(|e| e.adapt.quiet) {
            rate.max(QUIET_RELEASE_BP)
        } else {
            rate
        }
    }

    /// Whether quiet intervals still have learned retention to unlearn (the
    /// decay must keep ticking although the cache is under its target).
    #[inline]
    pub(in crate::alloc_core) fn large_cache_adaptive_pending(&self) -> bool {
        self.adaptive_ref().is_some_and(|e| e.adapt.learning())
    }

    /// A cache-eligible Large allocation of `usable` bytes was served by the cache.
    #[inline]
    pub(in crate::alloc_core) fn large_cache_note_hit(&mut self, usable: usize) {
        if let Some(e) = self.adaptive_ext() {
            let a = &mut e.adapt;
            a.hit_bytes = a.hit_bytes.saturating_add(usable);
            a.live = a.live.saturating_add(usable);
            a.peak = a.peak.max(a.live);
        }
    }

    /// A cache-eligible Large allocation of `usable` bytes missed the cache:
    /// if a gone span would have served it, that is a mistake; its distance
    /// enters the histogram.
    #[inline]
    pub(in crate::alloc_core) fn large_cache_note_miss(&mut self, usable: usize) {
        let headroom = self.decay_config.headroom_bytes;
        if let Some(e) = self.adaptive_ext() {
            let a = &mut e.adapt;
            a.live = a.live.saturating_add(usable);
            a.peak = a.peak.max(a.live);
            let hi = usable.saturating_mul(LARGE_CACHE_SIZE_FACTOR);
            let now = a.given_back;
            if let Some(g) = a.gone.iter_mut().find(|g| g.0 >= usable && g.0 <= hi) {
                // Bytes given back since this span left, the span included.
                let distance = (now - g.1).saturating_add(g.0 as u64).max(1);
                *g = (0, 0);
                let b = (63 - distance.leading_zeros() as usize).min(BUCKETS - 1);
                a.hist[b] = a.hist[b].saturating_add(UNIT);
                a.mistakes = a.mistakes.saturating_add(1);
                a.mistakes_total = a.mistakes_total.saturating_add(1);
                a.extra = a.learned_extra(a.peak.saturating_sub(headroom));
            }
        }
    }

    /// Live registered cache-eligible Large bytes, used only to seed when the
    /// adaptive extension first appears; not walked on the ordinary hot path.
    #[allow(unsafe_code)] // owner-only scan of registered Large header metadata.
    fn other_live_large(&self) -> usize {
        let mut bytes = 0usize;
        for other in self.table.bases() {
            #[cfg(feature = "large-region")]
            if self.region_run_at(other).is_some() {
                continue;
            }
            // SAFETY: a registered base is a live mapping of this core.
            if matches!(unsafe { SegmentHeader::kind_at(other) }, SegmentKind::Large) {
                // SAFETY: the same live registered Large header.
                let header = unsafe { SegmentHeader::read_at(other) };
                if header.large_align < crate::alloc_core::os::SEGMENT {
                    bytes = bytes.saturating_add(header.span_usable);
                }
            }
        }
        bytes
    }

    /// Count the live bytes anew: once after extension publication, and when a
    /// test switches the policy back on. The just-freed block
    /// was unregistered first; the scan sees survivors and adds this block's
    /// pre-free bytes to the peak used by peak-retention admission.
    pub(in crate::alloc_core) fn large_cache_seed_live(&mut self, current_usable: usize) {
        let live = self.other_live_large();
        if let Some(e) = self.adaptive_ext() {
            e.adapt.live = live;
            e.adapt.peak = e.adapt.peak.max(live.saturating_add(current_usable));
        }
    }

    /// A live cache-eligible Large span of `usable` bytes was freed.
    #[inline]
    pub(in crate::alloc_core) fn large_cache_note_free(&mut self, usable: usize) {
        if let Some(e) = self.adaptive_ext() {
            e.adapt.live = e.adapt.live.saturating_sub(usable);
        }
    }

    /// A live cache-eligible Large span grew in place by `delta` bytes.
    /// `align` prevents an ineligible span from entering the ledger.
    #[cfg(all(
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        any(
            feature = "large-reserved-capacity",
            all(
                target_os = "linux",
                feature = "large-realloc-growth-room",
                not(feature = "large-reserved-capacity")
            )
        )
    ))]
    #[inline]
    pub(in crate::alloc_core) fn large_cache_note_grow(&mut self, align: usize, delta: usize) {
        if align >= crate::alloc_core::os::SEGMENT {
            return;
        }
        if let Some(e) = self.adaptive_ext() {
            let a = &mut e.adapt;
            a.live = a.live.saturating_add(delta);
            a.peak = a.peak.max(a.live);
        }
    }

    /// A span of `usable` bytes left the cache (or was refused) under slot or
    /// budget pressure: remember it.
    #[inline]
    pub(in crate::alloc_core) fn large_cache_note_gone(&mut self, usable: usize) {
        if let Some(e) = self.adaptive_ext() {
            let a = &mut e.adapt;
            a.given_back = a.given_back.saturating_add(usable as u64);
            a.gone[a.gone_next] = (usable, a.given_back);
            a.gone_next = (a.gone_next + 1) % GONE_N;
        }
    }

    /// Open more extension slots while mistakes are remembered and the learned
    /// target has room for a deposit of `usable` bytes on top of `used`.
    /// Returns whether it grew.
    #[inline]
    pub(in crate::alloc_core) fn large_cache_try_grow_slots(
        &mut self,
        used: usize,
        usable: usize,
    ) -> bool {
        let headroom = self.decay_config.headroom_bytes;
        let Some(e) = self.adaptive_ext() else {
            return false;
        };
        let target = headroom.saturating_add(e.adapt.extra);
        if !e.adapt.learning()
            || used.saturating_add(usable) > target
            || e.active >= LARGE_CACHE_EXTENDED_SLOTS
        {
            return false;
        }
        e.active = (e.active + SLOT_STEP).min(LARGE_CACHE_EXTENDED_SLOTS);
        true
    }

    /// One decay interval passed: forget 1/16 of every histogram weight (half
    /// if the interval was quiet: no mistake, hits under 1/8 of the extra),
    /// let the peak follow `live` down by 1/8 of the distance, recompute the
    /// extra, close slots the cache no longer needs.
    #[inline]
    pub(in crate::alloc_core) fn large_cache_adaptive_interval(&mut self) {
        let occupied_hi = self.large_cache_highest_occupied();
        let headroom = self.decay_config.headroom_bytes;
        if let Some(e) = self.adaptive_ext() {
            let a = &mut e.adapt;
            // Quiet: no mistake and the hits used under 1/8 of the learned extra.
            let quiet = a.mistakes == 0 && a.hit_bytes.saturating_mul(8) <= a.extra;
            for w in &mut a.hist {
                *w -= if quiet { w.div_ceil(2) } else { w.div_ceil(16) };
            }
            if quiet {
                // Unused retention: every distance moves down one bucket (the extra halves).
                a.hist[0] = a.hist[0].saturating_add(a.hist[1]);
                a.hist.copy_within(2.., 1);
                a.hist[BUCKETS - 1] = 0;
            }
            a.quiet = quiet;
            a.mistakes = 0;
            a.hit_bytes = 0;
            a.peak -= (a.peak - a.live.min(a.peak)) / 8;
            a.extra = a.learned_extra(a.peak.saturating_sub(headroom));
            if !a.learning() {
                // Back to the base slots once nothing above them is occupied.
                let floor = occupied_hi.map_or(0, |i| (i + 1).saturating_sub(LARGE_CACHE_SLOTS));
                e.active = e.active.min(floor.next_multiple_of(SLOT_STEP));
            }
        }
    }

    /// Diagnostics: `(extra, live, peak, mistakes_total, active extension slots)`.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    pub fn dbg_large_cache_adaptive(&self) -> Option<(usize, usize, usize, u64, usize)> {
        let e = self.adaptive_ref()?;
        Some((
            e.adapt.extra,
            e.adapt.live,
            e.adapt.peak,
            e.adapt.mistakes_total,
            e.active,
        ))
    }

    /// TEST-ONLY: switch the learned policy off (or back on) for this heap, for
    /// tests that pin the fixed 40-slot extension. Inert bookkeeping only.
    #[cfg(feature = "internals")]
    #[doc(hidden)]
    pub fn dbg_set_large_cache_adaptive(&mut self, on: bool) {
        let was_on = core::mem::replace(&mut self.decay_config.adaptive, on);
        if on && !was_on {
            // Nothing was counted while the policy was off.
            self.large_cache_seed_live(0);
        }
        // The fixed extension (policy off) has the extended default budget.
        if self.decay_config.adaptive_budget {
            self.large_cache_budget_bytes = (!on)
                .then_some(crate::alloc_core::large_cache_config::DEFAULT_EXTENDED_BUDGET_BYTES);
        }
    }
}

#[cfg(all(feature = "alloc-decommit", not(feature = "large-cache-adaptive")))]
impl AllocCore {
    #[inline(always)]
    pub(in crate::alloc_core) fn large_cache_note_hit(&mut self, _usable: usize) {}
    #[inline(always)]
    pub(in crate::alloc_core) fn large_cache_note_miss(&mut self, _usable: usize) {}
    #[inline(always)]
    pub(in crate::alloc_core) fn large_cache_note_free(&mut self, _usable: usize) {}
    /// No-op twin of the adaptive `large_cache_note_grow` (feature off).
    #[cfg(all(
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
        any(
            feature = "large-reserved-capacity",
            all(
                target_os = "linux",
                feature = "large-realloc-growth-room",
                not(feature = "large-reserved-capacity")
            )
        )
    ))]
    #[inline(always)]
    pub(in crate::alloc_core) fn large_cache_note_grow(&mut self, _align: usize, _delta: usize) {}
    #[inline(always)]
    pub(in crate::alloc_core) fn large_cache_note_gone(&mut self, _usable: usize) {}
    #[inline(always)]
    pub(in crate::alloc_core) fn large_cache_try_grow_slots(
        &mut self,
        _used: usize,
        _usable: usize,
    ) -> bool {
        false
    }
}

/// `peak-retention`: extension slots above the learned `active` count hold a
/// span only on a share of `PeakRetentionBudget`, up to the recent peak of
/// live Large bytes.
#[cfg(feature = "peak-retention")]
impl AllocCore {
    /// Explicit settings and `Release` switch the policy off, as does the
    /// adaptive policy being off.
    pub(in crate::alloc_core) fn peak_retention_on(&self) -> bool {
        self.decay_config.peak_retention_steps != 0
            && self.decay_config.adaptive
            && self.decay_config.adaptive_budget
    }

    /// Cached bytes the `production` decay rules apply to.
    pub(in crate::alloc_core) fn large_cache_policed_bytes(&self) -> usize {
        self.large_cache_used_bytes - self.peak_large_held()
    }

    fn peak_large_held(&self) -> usize {
        self.adaptive_ref().map_or(0, |e| e.adapt.peak_held)
    }

    /// Bytes of the process budget charged for cached Large spans.
    #[allow(unsafe_code)] // reads this core's own sidecar.
    pub(in crate::alloc_core) fn peak_large_share(&self) -> usize {
        // Not `adaptive_ref`: the share outlives a switched-off policy.
        if self.large_cache_extension.is_null() {
            return 0;
        }
        // SAFETY: non-null, produced by `reserve_large_cache_extension`,
        // owner-only, and the reference does not outlive this call.
        let e = unsafe {
            large_cache_extended::deref_large_cache_extension(self.large_cache_extension, self)
        };
        e.adapt.peak_grant.bytes()
    }

    pub(in crate::alloc_core) fn holds_peak_large(&self) -> bool {
        self.peak_large_share() != 0
    }

    /// May a span of `usable` bytes go into the free `slot`? Charges the share
    /// when the slot is above what `production` opens.
    pub(in crate::alloc_core) fn large_cache_peak_admits(
        &mut self,
        slot: usize,
        usable: usize,
    ) -> bool {
        if !self.peak_retention_on() {
            return true;
        }
        let used = self.large_cache_used_bytes;
        let opened = |e: &large_cache_extended::LargeCacheExtension| LARGE_CACHE_SLOTS + e.active;
        if slot < self.adaptive_ref().map_or(0, opened)
            || (self.large_cache_try_grow_slots(used, usable)
                && slot < self.adaptive_ref().map_or(0, opened))
        {
            return true;
        }
        let headroom = self.decay_config.headroom_bytes;
        let budget = self.decay_config.peak_retention_bytes();
        let Some(e) = self.adaptive_ext() else {
            return true;
        };
        let a = &mut e.adapt;
        let limit = headroom.saturating_add(a.extra).max(a.peak);
        if used.saturating_add(usable) > limit {
            return false;
        }
        let need = a.peak_held.saturating_add(usable);
        if !a.peak_grant.grow_checked(need, budget) {
            return false;
        }
        a.peak_held = need;
        a.peak_bits[slot / 64] |= 1u64 << (slot % 64);
        true
    }

    /// The oldest charged span.
    fn oldest_peak_slot(&self) -> Option<usize> {
        let e = self.adaptive_ref()?;
        self.large_cache_occupied_slots()
            .filter(|&i| e.adapt.peak_charged(i))
            .min_by_key(|&i| self.large_cache_slot_get(i).map_or(u64::MAX, |c| c.seq))
    }

    /// One part of a decay step: release one slice of charged spans, oldest
    /// first, then return the share they no longer need. Returns the bytes.
    pub(in crate::alloc_core) fn return_peak_large_slice(&mut self) -> usize {
        let mut released = 0usize;
        while released < DECAY_SLICE_BYTES && self.holds_peak_large() {
            let Some(slot) = self.oldest_peak_slot() else {
                break;
            };
            released += self.large_cache_slot_get(slot).map_or(0, |c| c.usable_size);
            if !self.evict_one_at(slot) {
                break;
            }
        }
        self.trim_peak_large_share();
        released
    }

    /// Release every charged span and the whole share.
    pub(in crate::alloc_core) fn release_peak_large(&mut self) {
        while let Some(slot) = self.oldest_peak_slot() {
            if !self.evict_one_at(slot) {
                break;
            }
        }
        self.trim_peak_large_share();
    }

    /// Return the share above the charged bytes. Callers release first.
    #[allow(unsafe_code)] // writes this core's own sidecar.
    pub(in crate::alloc_core) fn trim_peak_large_share(&mut self) {
        if self.large_cache_extension.is_null() {
            return;
        }
        // SAFETY: non-null, produced by `reserve_large_cache_extension`,
        // owner-only, and no other reference to the sidecar is live.
        let e = unsafe {
            large_cache_extended::deref_large_cache_extension_mut(
                self.large_cache_extension,
                &*self,
            )
        };
        e.adapt.peak_grant.trim(e.adapt.peak_held);
    }

    /// Teardown: hand the share to the caller, who returns it after every
    /// mapping it covers is released.
    #[allow(unsafe_code)] // writes this core's own sidecar.
    pub(in crate::alloc_core) fn take_peak_large_share(&mut self) -> usize {
        let share = self.peak_large_share();
        if share != 0 {
            // SAFETY: a non-zero share implies the materialised sidecar.
            let e = unsafe {
                large_cache_extended::deref_large_cache_extension_mut(
                    self.large_cache_extension,
                    &*self,
                )
            };
            e.adapt.peak_grant.take();
        }
        share
    }

    /// A small-path cold edge: Large shares must come back even when the
    /// program makes no more Large calls.
    pub(in crate::alloc_core) fn peak_large_tick_from_small(&mut self) {
        #[cfg(feature = "large-region")]
        self.region_tick_from_small();
        if self.holds_peak_large() {
            self.large_cache_decay_op_count = DECAY_CLOCK_CHECK_STRIDE - 1;
            self.maybe_decay_large_cache();
        }
    }
}

#[cfg(all(feature = "alloc-decommit", not(feature = "peak-retention")))]
impl AllocCore {
    #[inline(always)]
    pub(in crate::alloc_core) fn large_cache_policed_bytes(&self) -> usize {
        self.large_cache_used_bytes
    }
    #[cfg(feature = "large-cache-adaptive")]
    #[inline(always)]
    pub(in crate::alloc_core) fn holds_peak_large(&self) -> bool {
        false
    }
    #[inline(always)]
    pub(in crate::alloc_core) fn large_cache_peak_admits(
        &mut self,
        _slot: usize,
        _usable: usize,
    ) -> bool {
        true
    }
}

#[cfg(feature = "alloc-decommit")]
impl AllocCore {
    /// The byte budget a deposit is checked against; `None` = unbounded.
    #[inline(always)]
    pub(in crate::alloc_core) fn large_cache_effective_budget(&self) -> Option<usize> {
        self.large_cache_budget_bytes
    }
}
