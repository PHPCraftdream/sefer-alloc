//! `impl AllocCore`: allocate and free the runs of the shared regions.

use super::super::alloc_core_large_cache::DECAY_SLICE_BYTES;
use super::large_region_set::{LargeRegionSet, MAX_REGIONS};
use super::RunMap;
use crate::alloc_core::alloc_core::{release_large_mapping, AllocCore};
use crate::alloc_core::dense_large_route::DenseLargeRoute;
use crate::alloc_core::fatal::fatal;
use crate::alloc_core::large::reservation_state::LargeReservationState;
use crate::alloc_core::large_cache_config::large_region::{LargeRegionMode, ResolvedLargeRegion};
use crate::alloc_core::large_cache_config::LargeCacheConfig;
use crate::alloc_core::node::Node;
use crate::alloc_core::segment_header::{SegmentHeader, SegmentMeta};

/// Offset of the payload from the run's root.
const HEADER_BYTES: usize = 4096;
/// Large allocations that wait after the system refused a region.
const MAP_WAIT: u32 = 64;

/// `(base, reservation, reservation length)` of a fresh region.
type Mapping = (*mut u8, *mut u8, usize);

/// Map one region. `None` = the system refused the memory.
#[cfg(not(feature = "numa-aware"))]
fn map_region(bytes: usize) -> Option<(Mapping, bool)> {
    let segment = crate::alloc_core::os::Segment::reserve(bytes)?;
    // Miri has no advice call.
    let advised = cfg!(miri) || segment.try_advise_huge_pages_range(0, bytes).is_ok();
    let mapping = (
        segment.as_ptr(),
        segment.reservation().as_ptr(),
        segment.reservation_len(),
    );
    core::mem::forget(segment);
    Some((mapping, advised))
}

/// Regions are off under `numa-aware`.
#[cfg(feature = "numa-aware")]
fn map_region(_bytes: usize) -> Option<(Mapping, bool)> {
    None
}

impl AllocCore {
    /// What `config` asks for, or `Off` where regions must not be used.
    pub(in crate::alloc_core) fn large_region_in_force(
        config: &LargeCacheConfig,
    ) -> ResolvedLargeRegion {
        let resolved = config.resolved_large_region();
        let platform = cfg!(all(target_os = "linux", target_pointer_width = "64"))
            && !cfg!(any(feature = "numa-aware", feature = "hardened"))
            && aligned_vmem::page_size() == HEADER_BYTES;
        // What `Auto` needs beyond this (THP `madvise`, no prefault, the
        // default tuple) is the gate's own eligibility: it then never opens.
        if !platform {
            return ResolvedLargeRegion::OFF;
        }
        resolved
    }

    /// A run for a Large block. `Err(check)`: the caller takes today's path,
    /// past the Large cache if `check`.
    #[inline]
    pub(in crate::alloc_core) fn region_alloc(
        &mut self,
        size: usize,
        align: usize,
    ) -> Result<*mut u8, bool> {
        // `Off` has a block limit of zero.
        if align > HEADER_BYTES || size > self.region.config.get().max_block_bytes() {
            return Err(false);
        }
        // `Auto` behind a closed gate: nothing below is inlined into the caller.
        if self.region.config.get().mode() == LargeRegionMode::Auto && self.dense_gate.region_idle()
        {
            return Err(false);
        }
        self.region_serve(size, align)
    }

    #[inline(never)]
    fn region_serve(&mut self, size: usize, align: usize) -> Result<*mut u8, bool> {
        if self.region.config.get().mode() == LargeRegionMode::Auto {
            return self.region_auto(size, align);
        }
        self.region_alloc_run(size, align).ok_or(false)
    }

    /// `Auto`: the density gate decides.
    #[inline]
    #[allow(unsafe_code)] // owner-only sidecar read.
    fn region_auto(&mut self, size: usize, align: usize) -> Result<*mut u8, bool> {
        // Nothing idle stays behind a closed gate; the next Large calls go on
        // with what one slice leaves.
        if self.dense_gate.take_closed() && !self.dense_gate.is_open() && !self.region_trim_slice()
        {
            self.dense_gate.repeat_closed();
        }
        let route = self.dense_gate.route(size);
        if route == DenseLargeRoute::Old || !huge_page_policy_untouched() {
            return Err(false);
        }
        if self.dense_gate.take_opened() && !self.flush_large_cache_for_regions() {
            self.dense_gate.repeat_opened();
        }
        if route == DenseLargeRoute::Check {
            if default_thp_tuple() {
                return Err(true);
            }
            // No mapping can be judged under another tuple.
            self.dense_gate.postpone_check();
        }
        // SAFETY: non-null is this core's live sidecar; only read here.
        if unsafe { self.region.set.as_ref() }.is_some_and(|set| set.share_blocked) {
            // The blocked calls still advance the clock that unblocks them.
            self.region_tick();
            // SAFETY: as above.
            if unsafe { self.region.set.as_ref() }.is_some_and(|set| set.share_blocked) {
                return Err(false);
            }
        }
        self.region_alloc_run(size, align).ok_or(false)
    }

    /// A due check skipped the Large cache.
    #[cold]
    #[inline(never)]
    pub(in crate::alloc_core) fn region_check_miss(&mut self, usable: usize) {
        self.large_cache_note_miss(usable);
    }

    /// The gate opened: the spans a region now replaces leave the Large cache,
    /// one slice per call. `true` once none is left.
    #[cold]
    fn flush_large_cache_for_regions(&mut self) -> bool {
        let replaced = self.region.config.get().max_block_bytes();
        let mut released = 0;
        while released < DECAY_SLICE_BYTES {
            let victim = self
                .large_cache_occupied_slots()
                .filter_map(|at| self.large_cache_slot_get(at).map(|c| (at, c)))
                .filter(|(_, c)| c.usable_size <= replaced)
                .min_by_key(|(_, c)| c.seq)
                .map(|(at, c)| (at, c.usable_size));
            let Some((at, bytes)) = victim else {
                self.trim_peak_large_share();
                return true;
            };
            if !self.evict_one_at(at) {
                return true;
            }
            released += bytes;
        }
        self.trim_peak_large_share();
        false
    }

    /// Whether a freed span of `usable` bytes must not enter the Large cache:
    /// while regions serve `Auto`, only spans above the block limit can be
    /// reused.
    #[inline]
    pub(in crate::alloc_core) fn region_refuses_cache(&self, usable: usize) -> bool {
        self.dense_gate.is_open() && self.region_replaces(usable)
    }

    #[inline(never)]
    #[allow(unsafe_code)] // owner-only sidecar read.
    fn region_replaces(&self, usable: usize) -> bool {
        self.region.config.get().mode() == LargeRegionMode::Auto
            && usable <= self.region.config.get().max_block_bytes()
            && huge_page_policy_untouched()
            // SAFETY: non-null is this core's live sidecar; only read here.
            && !unsafe { self.region.set.as_ref() }
                .is_some_and(|set| set.share_blocked || set.overflow || set.disabled)
    }

    #[inline(never)]
    #[allow(unsafe_code)] // the set sidecar, route registration and the run header.
    fn region_alloc_run(&mut self, size: usize, align: usize) -> Option<*mut u8> {
        if !region_policy_allows() || (self.region.set.is_null() && !self.create_region_set()) {
            return None;
        }
        // SAFETY: non-null, owner-only; the set is not touched through another
        // reference while `set` is used.
        let set = unsafe { &mut *self.region.set };
        if set.disabled {
            return None;
        }
        self.region_tick();
        let slots = (size + HEADER_BYTES).div_ceil(RunMap::SLOT_BYTES);
        // SAFETY: as above; `region_tick` holds no reference on return.
        let set = unsafe { &mut *self.region.set };
        let (index, slot) = match set.best_fit(slots) {
            Some(at) => at,
            None => {
                if !self.map_new_region() {
                    return None;
                }
                // SAFETY: as above.
                unsafe { &*self.region.set }.best_fit(slots)?
            }
        };
        // SAFETY: as above.
        let set = unsafe { &mut *self.region.set };
        let region_end = set.regions[index].base.addr() + self.region.config.get().region_bytes();
        // Strict-commit Linux test mode: a purge decommitted these slots, so
        // they must be recommitted before reuse (normal Linux reopens them
        // on touch; strict mode keeps decommitted pages inaccessible).
        #[cfg(all(target_os = "linux", aligned_vmem_strict_commit, not(miri)))]
        {
            // SAFETY: `best_fit` selected these free slots of this core's own
            // live region; `[slot, slot+slots) * SLOT_BYTES` (64 KiB multiples,
            // page-aligned) lies inside the region's reservation span, and
            // recommitted or already-committed pages are harmless.
            assert!(unsafe {
                aligned_vmem::commit_range(
                    set.regions[index].base,
                    slot * RunMap::SLOT_BYTES,
                    (slot + slots) * RunMap::SLOT_BYTES,
                )
            });
        }
        let root = set.take(index, slot, slots)?;
        let payload = Node::offset(root, HEADER_BYTES);
        // SAFETY: a 64 KiB aligned root off the 4 MiB boundaries, its slots
        // owned by this call inside a region that outlives the registration.
        let registered = unsafe {
            self.table
                .register_run(root, region_end - root.addr(), payload)
        };
        let Some(id) = registered else {
            set.give(index, slot);
            return None;
        };
        let usable = slots * RunMap::SLOT_BYTES;
        // A null reservation: no release through the header can unmap the region.
        let header = SegmentHeader::large(
            id,
            size,
            align,
            usable,
            usable,
            HEADER_BYTES + size,
            core::ptr::null_mut(),
            0,
        );
        Node::write_struct(root as *mut SegmentHeader, header);
        // SAFETY: the memory is recycled, but the route of the run that used it
        // was unlinked before its slots returned to the map, and no payload of
        // this run is issued yet: the words have no reader.
        unsafe { SegmentMeta::new(root).init_large_terminal() };
        Some(payload)
    }

    /// Materialise the sidecar of the set.
    #[allow(unsafe_code)] // in-place repair of the zeroed sidecar.
    fn create_region_set(&mut self) -> bool {
        // SAFETY: all-zero is a valid state of every field except `last_tick`
        // and `token`, which the fixup writes through raw pointers.
        let reserved = unsafe {
            crate::alloc_core::sidecar::reserve_zeroed_with::<LargeRegionSet>(
                crate::alloc_core::sidecar::SidecarKind::LargeRegions,
                |set| {
                    core::ptr::addr_of_mut!((*set).last_tick).write(None);
                    core::ptr::addr_of_mut!((*set).token).write(None);
                },
            )
        };
        let Some((set, token)) = reserved else {
            return false;
        };
        // SAFETY: the fresh sidecar, not yet shared.
        unsafe { (*set).token = Some(token) };
        self.region.set = set;
        true
    }

    /// Map and advise one more region, within the configured total.
    #[cold]
    #[allow(unsafe_code)] // owner-only sidecar access.
    fn map_new_region(&mut self) -> bool {
        let bytes = self.region.config.get().region_bytes();
        let limit = (self.region.config.get().max_bytes() / bytes).min(MAX_REGIONS);
        // SAFETY: the caller materialised the set; owner-only.
        let set = unsafe { &mut *self.region.set };
        if set.map_wait > 0 {
            set.map_wait -= 1;
            set.overflow = true;
            return false;
        }
        if set.mapped >= limit {
            set.overflow = true;
            return false;
        }
        #[cfg(feature = "internals")]
        let refused = crate::alloc_core::large::reservation_state::take_reserve_refusal();
        #[cfg(not(feature = "internals"))]
        let refused = false;
        // A region is optional: a refusal takes the ordinary path and never
        // costs the heap its retained memory.
        let mapping = if refused { None } else { map_region(bytes) };
        let Some(((base, reservation, reservation_len), advised)) = mapping else {
            set.map_refused += 1;
            set.map_wait = MAP_WAIT;
            set.overflow = true;
            return false;
        };
        let index = (0..set.used)
            .find(|&i| !set.regions[i].is_mapped())
            .unwrap_or(set.used);
        if !advised || index >= MAX_REGIONS {
            set.disabled |= !advised;
            release_large_mapping(0, reservation, reservation_len);
            return false;
        }
        let region = &mut set.regions[index];
        region.base = base;
        region.reservation = reservation;
        region.reservation_len = reservation_len;
        region.map.reset(bytes / RunMap::SLOT_BYTES);
        set.used = set.used.max(index + 1);
        set.mapped += 1;
        set.regions_created += 1;
        true
    }

    /// Region and slot of the live run rooted at `root`. Decided from the
    /// region geometry and bitmaps, never from the header.
    #[inline]
    pub(in crate::alloc_core) fn region_run_at(&self, root: *mut u8) -> Option<(usize, usize)> {
        if self.region.set.is_null() {
            return None;
        }
        self.region_locate(root)
    }

    #[inline(never)]
    #[allow(unsafe_code)] // owner-only sidecar read.
    fn region_locate(&self, root: *mut u8) -> Option<(usize, usize)> {
        // SAFETY: non-null (checked by the caller), owner-only, no mutable
        // reference is live.
        unsafe { &*self.region.set }.locate(root.addr(), self.region.config.get().region_bytes())
    }

    /// The block of a run after a table miss.
    #[inline(never)]
    pub(in crate::alloc_core) fn region_block_of(
        &self,
        ptr: *mut u8,
    ) -> Option<(*mut u8, *mut u8)> {
        let root = self.region_root_of(ptr)?;
        Some((root, Node::offset(root, ptr.addr() - root.addr())))
    }

    /// The root of the run whose payload `ptr` is, after a table miss.
    #[cold]
    pub(in crate::alloc_core) fn region_root_of(&self, ptr: *mut u8) -> Option<*mut u8> {
        if ptr.addr() % RunMap::SLOT_BYTES != HEADER_BYTES {
            return None;
        }
        let root = ptr.wrapping_sub(HEADER_BYTES);
        let (index, slot) = self.region_run_at(root)?;
        #[allow(unsafe_code)] // owner-only sidecar read.
        // SAFETY: `region_run_at` found the region, so the set is materialised.
        let base = unsafe { &*self.region.set }.regions[index].base;
        Some(Node::offset(base, slot * RunMap::SLOT_BYTES))
    }

    /// Free a claimed run: unlink its route, finish its lifecycle, then give
    /// the slots back and apply the idle limit.
    #[inline(never)]
    #[allow(unsafe_code)] // table removal and owner-only sidecar access.
    pub(in crate::alloc_core) fn region_release_run(
        &mut self,
        root: *mut u8,
        (index, slot): (usize, usize),
        state: &LargeReservationState<'_>,
        generation: u64,
    ) {
        // SAFETY: `root` is a registered run of this core; its region is mapped.
        unsafe { self.table.unregister(root) };
        if !state.release_consumed(generation) {
            fatal(b"large: run release failed\n");
        }
        // SAFETY: a located run implies the set; owner-only.
        unsafe { &mut *self.region.set }.give(index, slot);
        self.region_tick();
        self.region_enforce_idle_limit();
    }
}

#[cfg(not(feature = "numa-aware"))]
fn prefault_on() -> bool {
    false
}

/// No run-time huge-page policy was ever published.
#[inline]
fn huge_page_policy_untouched() -> bool {
    #[cfg(not(feature = "numa-aware"))]
    {
        crate::alloc_core::policy::large_thp_runtime::ThpPolicyRuntime::current_version() == 0
    }
    #[cfg(feature = "numa-aware")]
    false
}

/// The process tuple is the default one, which the gate's sampling needs.
fn default_thp_tuple() -> bool {
    #[cfg(not(feature = "numa-aware"))]
    {
        use crate::alloc_core::policy::large_thp_runtime::{ThpRuntime, ThpTuple};
        !prefault_on() && ThpRuntime::current() == ThpTuple::DEFAULT
    }
    #[cfg(feature = "numa-aware")]
    false
}

/// A run-time huge-page policy that is `Off` or has a budget stops new runs.
#[inline]
fn region_policy_allows() -> bool {
    #[cfg(not(feature = "numa-aware"))]
    {
        use crate::alloc_core::policy::large_thp::LargeThpMode;
        use crate::alloc_core::policy::large_thp_runtime::{HugePagePolicyLoad, ThpPolicyRuntime};
        if ThpPolicyRuntime::current_version() != 0 {
            return matches!(
                ThpPolicyRuntime::fresh_load(),
                HugePagePolicyLoad::Runtime(tuple, _)
                    if tuple.mode != LargeThpMode::Off && tuple.budget_bytes == 0
            );
        }
    }
    true
}
