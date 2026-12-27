//! `impl AllocCore`: the idle memory of the shared regions — limit, decay,
//! purge, trim and teardown. Memory always leaves before its share.

use super::large_region_set::{LargeRegionSet, PAGE_BYTES};
use crate::alloc_core::alloc_core::{release_large_mapping, AllocCore};
use crate::alloc_core::large_cache_config::large_region::LargeRegionMode;

/// Region calls between two clock reads.
const TICK_STRIDE: u32 = 64;

/// P669: the most one call purges of a decay step.
const PURGE_SLICE_BYTES: usize = 16 << 20;

impl AllocCore {
    /// The set, if this heap ever materialised one.
    ///
    /// # Safety
    /// The caller holds no other reference to the set while it uses this one.
    #[allow(unsafe_code)] // owner-only sidecar.
    unsafe fn region_set_mut<'a>(&self) -> Option<&'a mut LargeRegionSet> {
        // SAFETY: a non-null pointer is this core's live sidecar, released only
        // with the core; exclusivity is the caller's.
        unsafe { self.region.set.as_mut() }
    }

    /// Every [`TICK_STRIDE`]th region call looks at the clock.
    #[inline]
    #[allow(unsafe_code)]
    pub(super) fn region_tick(&mut self) {
        // SAFETY: no other reference is live here.
        let Some(set) = (unsafe { self.region_set_mut() }) else {
            return;
        };
        set.calls = set.calls.wrapping_add(1);
        if set.purge_before != 0 {
            self.region_purge_slice();
        } else if set.calls.is_multiple_of(TICK_STRIDE) {
            self.region_decay_step();
        }
    }

    /// Once per decay interval: the recent peak loses 1/8 of its distance to
    /// the live size, pages idle for a full interval above the base limit are
    /// purged and their share goes back.
    #[cold]
    #[allow(unsafe_code)]
    fn region_decay_step(&mut self) {
        let interval = self.decay_config.decay_interval;
        // SAFETY: no other reference is live here.
        let Some(set) = (unsafe { self.region_set_mut() }) else {
            return;
        };
        let now = std::time::Instant::now();
        let Some(last) = set.last_tick else {
            set.last_tick = Some(now);
            return;
        };
        if now.duration_since(last) < interval {
            return;
        }
        set.last_tick = Some(now);
        set.peak -= set.peak.saturating_sub(set.live_bytes) / 8;
        set.purge_floor = 0;
        (set.share_blocked, set.overflow) = (false, false);
        set.purge_before = set.tick_seq;
        set.tick_seq = set.seq;
        self.region_purge_slice();
    }

    /// The next slice of the purge a decay step started; the share goes back
    /// with every slice.
    #[cold]
    #[allow(unsafe_code)]
    fn region_purge_slice(&mut self) {
        let base = self.region_idle_base();
        // SAFETY: no other reference is live here.
        let Some(set) = (unsafe { self.region_set_mut() }) else {
            return;
        };
        let before = set.purge_before;
        let limit = base.max(set.idle_bytes().saturating_sub(PURGE_SLICE_BYTES));
        self.region_purge(limit, before);
        // SAFETY: the purge holds no reference on return.
        if let Some(set) = unsafe { self.region_set_mut() } {
            // Short of the slice: nothing purgeable is left.
            if limit == base || set.idle_bytes() > limit {
                set.purge_before = 0;
            }
        }
        self.region_return_share();
    }

    /// `Auto` behind a closed gate keeps nothing idle.
    #[inline]
    fn region_gate_closed(&self) -> bool {
        self.region.config.get().mode() == LargeRegionMode::Auto && !self.dense_gate.is_open()
    }

    /// The idle limit without the share.
    #[inline]
    fn region_idle_base(&self) -> usize {
        if self.region_gate_closed() {
            0
        } else {
            self.region.config.get().idle_bytes()
        }
    }

    /// The idle limit: the configured bytes, plus a share of the process
    /// budget up to the recent peak.
    #[inline]
    #[allow(unsafe_code)]
    pub(super) fn region_enforce_idle_limit(&mut self) {
        let closed = self.region_gate_closed();
        let base = self.region_idle_base();
        // SAFETY: no other reference is live here.
        let Some(set) = (unsafe { self.region_set_mut() }) else {
            return;
        };
        let idle = set.idle_bytes();
        let held = if closed {
            0
        } else {
            set.peak.min(set.grant.bytes())
        };
        if set.idle_pages <= set.purge_floor || idle <= base + held {
            return;
        }
        if self.region.config.get().uses_share() && !closed {
            let want = (idle - base).min(set.peak);
            if !set
                .grant
                .grow_unchecked(want, self.decay_config.peak_retention_bytes())
            {
                set.share_refused += 1;
                set.share_blocked = self.region.config.get().mode() == LargeRegionMode::Auto;
            }
        }
        let limit = base
            + if closed {
                0
            } else {
                set.peak.min(set.grant.bytes())
            };
        if idle <= limit {
            return;
        }
        // A limit that fell does not empty the regions in one call; two of the
        // largest blocks per free still catch up with the frees.
        let slice = PURGE_SLICE_BYTES.max(2 * self.region.config.get().max_block_bytes());
        let limit = limit.max(idle.saturating_sub(slice));
        let before = set.seq;
        let freed = self.region_purge(limit, before);
        // SAFETY: the purge holds no reference on return.
        if let Some(set) = unsafe { self.region_set_mut() } {
            // After a pass that freed nothing, wait for one more idle page.
            set.purge_floor = if freed == 0 { set.idle_pages } else { 0 };
        }
    }

    /// Purge whole idle pages stamped below `before`, oldest first, adjacent
    /// ones in one call, until at most `limit` bytes are idle. Returns the
    /// number of pages the system confirmed.
    #[cold]
    #[allow(unsafe_code)] // the decommit call on this core's own region.
    fn region_purge(&mut self, limit: usize, before: u64) -> usize {
        // SAFETY: no other reference is live here.
        let Some(set) = (unsafe { self.region_set_mut() }) else {
            return 0;
        };
        let mut freed = 0;
        // P660 (task #660): capture the idle-page count before the purge
        // loop so the accounting below measures only pages this call
        // confirmed purged.
        #[cfg(all(feature = "bench-internals", feature = "internals"))]
        let p660_before_idle_pages = set.idle_pages;
        while set.idle_bytes() > limit {
            let Some((index, first)) = set.oldest_idle(before) else {
                break;
            };
            let excess = set.idle_bytes() - limit;
            let region = &set.regions[index];
            let mut end = first + 1;
            while (end - first) * PAGE_BYTES < excess
                && region.map.page_purgeable(end)
                && region.stamp[end] < before
            {
                end += 1;
            }
            let pages = end - first;
            // SAFETY: the range is inside this core's mapped region and no slot
            // of these pages is live, so no reference into it exists.
            let outcome = unsafe {
                aligned_vmem::try_decommit(region.base, first * PAGE_BYTES, end * PAGE_BYTES)
            };
            let confirmed =
                !set.refuse_purge && matches!(outcome, Ok(aligned_vmem::DecommitOutcome::Advised));
            if confirmed {
                let region = &mut set.regions[index];
                for page in first..end {
                    region.map.clean_page(page);
                }
                set.idle_pages -= pages;
                set.purged_bytes += (pages * PAGE_BYTES) as u64;
                freed += pages;
            } else {
                // The pages stay dirty; a later pass may try them again.
                set.regions[index].stamp[first..end].fill(set.seq);
                set.purge_refused += 1;
            }
        }
        // P660 (task #660): bench-only per-heap cumulative region release
        // accounting — confirmed purged pages count once, whatever the
        // caller (decay slice, trim slice, full trim).
        #[cfg(all(feature = "bench-internals", feature = "internals"))]
        {
            let p660_purged = p660_before_idle_pages.saturating_sub(set.idle_pages);
            if p660_purged != 0 {
                self.p660_note_region_release(p660_purged * PAGE_BYTES);
            }
        }
        freed
    }

    /// Return the share above the idle bytes that still need it.
    #[allow(unsafe_code)]
    fn region_return_share(&mut self) {
        let base = self.region_idle_base();
        // SAFETY: no other reference is live here.
        let Some(set) = (unsafe { self.region_set_mut() }) else {
            return;
        };
        let keep_floor = set.idle_bytes().saturating_sub(base);
        set.grant.trim(keep_floor);
    }

    /// One slice of [`region_trim`](Self::region_trim); `true` once all is done.
    #[cold]
    #[allow(unsafe_code)]
    pub(super) fn region_trim_slice(&mut self) -> bool {
        // SAFETY: no other reference is live here.
        let Some(set) = (unsafe { self.region_set_mut() }) else {
            return true;
        };
        let limit = set.idle_bytes().saturating_sub(PURGE_SLICE_BYTES);
        if limit != 0 {
            set.seq += 1;
            let before = set.seq;
            self.region_purge(limit, before);
            // SAFETY: the purge holds no reference on return.
            if unsafe { self.region_set_mut() }.is_some_and(|set| set.idle_bytes() <= limit) {
                self.region_return_share();
                return false;
            }
        }
        // The last slice, or the system refuses.
        self.region_trim();
        true
    }

    /// Return all free region memory and unmap the empty regions.
    #[inline(never)]
    #[allow(unsafe_code)]
    pub(in crate::alloc_core) fn region_trim(&mut self) {
        // SAFETY: no other reference is live here.
        let Some(set) = (unsafe { self.region_set_mut() }) else {
            return;
        };
        // Pages refused earlier carry an older number now, pages refused by
        // this pass the current one, so each is tried once.
        set.seq += 1;
        let before = set.seq;
        self.region_purge(0, before);
        // SAFETY: the purge holds no reference on return.
        let Some(set) = (unsafe { self.region_set_mut() }) else {
            return;
        };
        // P660: an unmapped region's still-idle pages left the process with
        // it (bench-only; accumulated under the live `set` borrow, noted
        // after it ends).
        #[cfg(all(feature = "bench-internals", feature = "internals"))]
        let mut p660_unmapped_total = 0usize;
        for region in &mut set.regions[..set.used] {
            if region.is_empty() {
                // Captured before the map reset below zeroes them.
                #[cfg(all(feature = "bench-internals", feature = "internals"))]
                {
                    p660_unmapped_total += region.map.idle_pages() * PAGE_BYTES;
                }
                set.idle_pages -= region.map.idle_pages();
                release_large_mapping(0, region.reservation, region.reservation_len);
                region.base = core::ptr::null_mut();
                region.map.reset(0);
                set.mapped -= 1;
                set.regions_unmapped += 1;
            }
        }
        set.peak = set.live_bytes;
        set.purge_floor = 0;
        set.purge_before = 0;
        self.region_return_share();
        #[cfg(all(feature = "bench-internals", feature = "internals"))]
        if p660_unmapped_total != 0 {
            self.p660_note_region_release(p660_unmapped_total);
        }
    }

    /// Whether an OS refusal has region memory to reclaim.
    #[allow(unsafe_code)]
    pub(in crate::alloc_core) fn region_has_reclaimable(&self) -> bool {
        // SAFETY: non-null is this core's live sidecar; only read here.
        unsafe { self.region.set.as_ref() }.is_some_and(|set| {
            set.idle_pages > 0 || set.regions[..set.used].iter().any(|r| r.is_empty())
        })
    }

    /// Teardown: unmap every region and hand the share to the caller, who
    /// returns it afterwards.
    #[allow(unsafe_code)]
    pub(in crate::alloc_core) fn release_regions_on_drop(&mut self) -> usize {
        // SAFETY: no other reference is live here.
        let Some(set) = (unsafe { self.region_set_mut() }) else {
            return 0;
        };
        for region in &mut set.regions[..set.used] {
            if region.is_mapped() {
                release_large_mapping(0, region.reservation, region.reservation_len);
                region.base = core::ptr::null_mut();
            }
        }
        set.used = 0;
        set.mapped = 0;
        let share = set.grant.take();
        // The set holds its own token: move it out, then unmap the set.
        let token = set.token.take();
        self.region.set = core::ptr::null_mut();
        drop(token);
        share
    }

    /// A small-path cold edge: a share must come back even when the program
    /// makes no more Large calls.
    #[allow(unsafe_code)]
    pub(in crate::alloc_core) fn region_tick_from_small(&mut self) {
        // SAFETY: non-null is this core's live sidecar; only read here.
        match unsafe { self.region.set.as_ref() } {
            Some(set) if set.purge_before != 0 => self.region_purge_slice(),
            Some(set) if !set.grant.is_empty() => self.region_decay_step(),
            _ => {}
        }
    }

    /// Values in force and counters of this heap's shared regions.
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    #[doc(hidden)]
    #[must_use]
    #[allow(unsafe_code)]
    pub fn dbg_large_region(&self) -> super::LargeRegionStats {
        // SAFETY: non-null is this core's live sidecar; only read here.
        let set = unsafe { self.region.set.as_ref() };
        super::LargeRegionStats {
            in_force: self.region.config.get(),
            regions: set.map_or(0, |s| s.mapped),
            regions_created: set.map_or(0, |s| s.regions_created),
            regions_unmapped: set.map_or(0, |s| s.regions_unmapped),
            runs_carved: set.map_or(0, |s| s.runs_carved),
            runs_freed: set.map_or(0, |s| s.runs_freed),
            live_bytes: set.map_or(0, |s| s.live_bytes),
            idle_bytes: set.map_or(0, LargeRegionSet::idle_bytes),
            share_bytes: set.map_or(0, |s| s.grant.bytes()),
            purged_bytes: set.map_or(0, |s| s.purged_bytes),
            purge_refused: set.map_or(0, |s| s.purge_refused),
            map_refused: set.map_or(0, |s| s.map_refused),
            share_refused: set.map_or(0, |s| s.share_refused),
            share_blocked: set.is_some_and(|s| s.share_blocked),
            gate: self.dense_gate.stats(),
            advice_refused: set.is_some_and(|s| s.disabled),
        }
    }

    /// TEST-ONLY: make every later purge count as refused by the system.
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    #[doc(hidden)]
    #[allow(unsafe_code)]
    pub fn dbg_refuse_region_purge(&mut self, refuse: bool) {
        // SAFETY: no other reference is live here.
        if let Some(set) = unsafe { self.region_set_mut() } {
            set.refuse_purge = refuse;
        }
    }
}

// P660 (task #660, bench-only): read/trim seams for the bounded owner trim
// (`crate::alloc_core::p660_diag`). Measurement-only: nothing here changes
// policy, and everything is compiled out without the gate below (the file
// itself only compiles under `large-region`, which the gate implies).
#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-decommit"
))]
impl crate::alloc_core::alloc_core::AllocCore {
    /// Currently idle (decommitable) region bytes, whole pages.
    #[doc(hidden)]
    #[must_use]
    #[allow(unsafe_code)] // reads this core's own region sidecar, owner-only.
    pub fn p660_region_idle_bytes(&self) -> usize {
        // SAFETY: non-null is this core's live sidecar; read-only here.
        unsafe { self.region.set.as_ref() }.map_or(0, LargeRegionSet::idle_bytes)
    }

    /// Current `peak-retention` region share (grant bytes).
    #[doc(hidden)]
    #[must_use]
    #[allow(unsafe_code)] // reads this core's own region sidecar, owner-only.
    pub fn p660_region_grant_bytes(&self) -> usize {
        // SAFETY: non-null is this core's live sidecar; read-only here.
        unsafe { self.region.set.as_ref() }.map_or(0, |set| set.grant.bytes())
    }

    /// Full region trim with a released-byte return value: exactly
    /// [`Self::region_trim`], plus the delta of idle bytes it consumed
    /// (purged pages + pages that left with unmapped empty regions).
    #[doc(hidden)]
    #[allow(unsafe_code)] // same owner-only sidecar access as `region_trim`.
    pub fn p660_region_trim_bytes(&mut self) -> usize {
        let before = self.p660_region_idle_bytes();
        self.region_trim();
        before.saturating_sub(self.p660_region_idle_bytes())
    }
}
