//! [`LargeRegionSet`]: the regions of one heap, their totals and counters. It
//! lives in its own zeroed sidecar and makes no OS call.

use super::large_region::LargeRegion;
use super::RunMap;
use crate::alloc_core::large_cache_config::large_region::ResolvedLargeRegion;
use crate::alloc_core::sidecar::AccountedSidecar;
use core::cell::Cell;

/// Most regions of one heap.
pub(in crate::alloc_core) const MAX_REGIONS: usize = ResolvedLargeRegion::MAX_REGIONS;
/// Bytes of one 2 MiB page.
pub(super) const PAGE_BYTES: usize = RunMap::PAGE_SLOTS * RunMap::SLOT_BYTES;
// A region the config allows must fit the run map: `RunMap::reset` would cut a
// larger one silently.
const _: () = assert!(
    RunMap::SLOT_BYTES == ResolvedLargeRegion::SLOT
        && PAGE_BYTES == ResolvedLargeRegion::CHUNK
        && RunMap::MAX_SLOTS * RunMap::SLOT_BYTES >= ResolvedLargeRegion::MAX_REGION_BYTES
);

/// Bytes of the handle that hold nothing.
const SPARE: usize = size_of::<Option<AccountedSidecar>>()
    - size_of::<*mut LargeRegionSet>()
    - size_of::<ResolvedLargeRegion>()
    - size_of::<Option<bool>>();

/// What the core keeps of its regions. It takes the place of the extension
/// sidecar's token (which moves into that sidecar), so no field of the core
/// moves.
#[repr(C)]
pub(in crate::alloc_core) struct LargeRegionHandle {
    /// Null until the first run.
    pub(in crate::alloc_core) set: *mut LargeRegionSet,
    /// The values in force. A `Cell`, to show no niche of its own.
    pub(in crate::alloc_core) config: Cell<ResolvedLargeRegion>,
    /// Always `None`: `rustc` orders equally aligned fields by their spare
    /// values, and this has as many as the token it replaces.
    like_token: Option<bool>,
    spare: [u8; SPARE],
}

const _: () = assert!(
    size_of::<LargeRegionHandle>() == size_of::<Option<AccountedSidecar>>()
        && align_of::<LargeRegionHandle>() == align_of::<Option<AccountedSidecar>>()
);

impl LargeRegionHandle {
    pub(in crate::alloc_core) const fn off() -> Self {
        Self {
            set: core::ptr::null_mut(),
            config: Cell::new(ResolvedLargeRegion::OFF),
            like_token: None,
            spare: [0; SPARE],
        }
    }
}

/// All-zero bytes are a valid empty set except `last_tick` and `token`.
pub(in crate::alloc_core) struct LargeRegionSet {
    pub(super) regions: [LargeRegion; MAX_REGIONS],
    /// Array slots ever mapped: the scan bound.
    pub(super) used: usize,
    pub(super) mapped: usize,
    /// Pages over all regions that are dirty and hold no live slot.
    pub(super) idle_pages: usize,
    pub(super) live_bytes: usize,
    /// Recent peak of `live_bytes`.
    pub(super) peak: usize,
    /// Bytes charged to the `peak-retention` budget.
    pub(super) grant: crate::peak_share::PeakShare<usize>,
    pub(super) calls: u32,
    /// Sequence number of the next free.
    pub(super) seq: u64,
    /// `seq` at the last decay step.
    pub(super) tick_seq: u64,
    /// P669: the stamp limit of a purge no call has finished; 0 = none.
    pub(super) purge_before: u64,
    pub(super) last_tick: Option<std::time::Instant>,
    /// Large allocations to skip before mapping again after an OS refusal.
    pub(super) map_wait: u32,
    /// The system refused the huge-page advice: no more runs on this heap.
    pub(super) disabled: bool,
    /// Idle pages at the last pass that freed nothing.
    pub(super) purge_floor: usize,
    /// `Auto`: the budget refused a share; new blocks take today's path until
    /// the next decay step.
    pub(super) share_blocked: bool,
    /// A block found no room since the last decay step: today's path keeps its
    /// cache.
    pub(super) overflow: bool,
    /// Test hook: treat every purge as refused.
    pub(super) refuse_purge: bool,
    pub(super) regions_created: u64,
    pub(super) regions_unmapped: u64,
    pub(super) runs_carved: u64,
    pub(super) runs_freed: u64,
    pub(super) purged_bytes: u64,
    pub(super) purge_refused: u64,
    pub(super) map_refused: u64,
    pub(super) share_refused: u64,
    /// Owns this sidecar.
    pub(super) token: Option<AccountedSidecar>,
}

impl LargeRegionSet {
    pub(super) fn idle_bytes(&self) -> usize {
        self.idle_pages * PAGE_BYTES
    }

    /// Region and slot of the live run whose root is at `addr`.
    pub(super) fn locate(&self, addr: usize, region_bytes: usize) -> Option<(usize, usize)> {
        let regions = &self.regions[..self.used];
        let index = regions
            .iter()
            .position(|r| r.is_mapped() && addr.wrapping_sub(r.base.addr()) < region_bytes)?;
        let offset = addr - regions[index].base.addr();
        let slot = offset / RunMap::SLOT_BYTES;
        (offset.is_multiple_of(RunMap::SLOT_BYTES) && regions[index].map.is_start(slot))
            .then_some((index, slot))
    }

    /// The shortest free run over all regions that holds `len` slots, the
    /// lowest address on a tie: `(region, slot)`.
    pub(super) fn best_fit(&self, len: usize) -> Option<(usize, usize)> {
        let mut best: Option<(usize, usize, usize, usize)> = None;
        for (index, region) in self.regions[..self.used].iter().enumerate() {
            if !region.is_mapped() {
                continue;
            }
            let Some((slot, free)) = region.map.best_fit(len) else {
                continue;
            };
            let base = region.base.addr();
            if best.is_none_or(|(f, b, _, _)| (free, base) < (f, b)) {
                best = Some((free, base, index, slot));
            }
        }
        best.map(|(_, _, index, slot)| (index, slot))
    }

    /// Make the slots live and return the run's root.
    pub(super) fn take(&mut self, index: usize, slot: usize, len: usize) -> Option<*mut u8> {
        let region = &mut self.regions[index];
        let pages = slot / RunMap::PAGE_SLOTS..(slot + len).div_ceil(RunMap::PAGE_SLOTS);
        let reused = pages.filter(|&p| region.map.page_purgeable(p)).count();
        region.map.take(slot, len)?;
        self.idle_pages -= reused;
        self.live_bytes += len * RunMap::SLOT_BYTES;
        self.peak = self.peak.max(self.live_bytes);
        self.runs_carved += 1;
        Some(region.base.wrapping_add(slot * RunMap::SLOT_BYTES))
    }

    /// Give the run at `slot` back; its length comes from the bitmaps.
    pub(super) fn give(&mut self, index: usize, slot: usize) {
        let region = &mut self.regions[index];
        let Some(len) = region.map.free(slot) else {
            return;
        };
        let seq = self.seq;
        for page in slot / RunMap::PAGE_SLOTS..(slot + len).div_ceil(RunMap::PAGE_SLOTS) {
            if !region.map.page_live(page) {
                region.stamp[page] = seq;
                self.idle_pages += 1;
            }
        }
        self.seq += 1;
        self.live_bytes -= len * RunMap::SLOT_BYTES;
        self.runs_freed += 1;
    }

    /// The purgeable page with the oldest stamp below `before`.
    pub(super) fn oldest_idle(&self, before: u64) -> Option<(usize, usize)> {
        let mut best: Option<(u64, usize, usize)> = None;
        for (index, region) in self.regions[..self.used].iter().enumerate() {
            if !region.is_mapped() {
                continue;
            }
            for page in 0..region.map.pages() {
                let stamp = region.stamp[page];
                if stamp < before
                    && best.is_none_or(|(s, _, _)| stamp < s)
                    && region.map.page_purgeable(page)
                {
                    best = Some((stamp, index, page));
                }
            }
        }
        best.map(|(_, index, page)| (index, page))
    }
}
