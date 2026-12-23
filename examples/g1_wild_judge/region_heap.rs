//! P646 stage 0, THROWAWAY: single-threaded region allocator for Large blocks.
//! 256 MiB mappings advised as a whole; units of 64 KiB (or 4 MiB); best fit
//! and merging; a header in the block; two registration tables (standing in
//! for the segment table and the route directory); idle limit and purge.
//! Not product code: no cross-thread free, no lifecycle words, no OOM retry.

use std::collections::HashMap;
use std::time::Instant;

use super::region_map::RunMap;

pub const REGION_BYTES: usize = 256 << 20;
pub const REGION_ALIGN: usize = 4 << 20;
pub const MAX_REGIONS: usize = 16;
/// The header page in front of every payload.
pub const HEADER_BYTES: usize = 4096;
/// Idle bytes kept without a share.
pub const IDLE_BASE: usize = 256 << 20;
/// Largest share of `PeakRetentionBudget` (its process budget).
pub const SHARE_CAP: usize = 768 << 20;
/// Purge works on whole huge pages (or whole units, if they are larger).
pub const HUGE: usize = 2 << 20;
const DECAY_MS: u128 = 1000;
/// Operations between two clock reads.
const CLOCK_STRIDE: u64 = 64;
const MAGIC: u64 = 0x5036_3436_5245_4731;
const WORDS: usize = super::region_map::MAX_UNITS / 64;

#[repr(C)]
struct Header {
    magic: u64,
    size: u64,
    start: u32,
    units: u32,
    _rest: [u64; 13],
}

#[derive(Clone, Copy)]
struct Entry {
    region: u32,
    start: u32,
    units: u32,
}

struct Region {
    vm: aligned_vmem::Reservation,
    base: usize,
    map: RunMap,
    /// Units written since the last purge of their chunk.
    dirty: [u64; WORDS],
    /// Per purge chunk: time (ms) of the last free that touched it.
    idle_since: Vec<u64>,
}

impl Region {
    fn is_dirty(&self, i: usize) -> bool {
        self.dirty[i / 64] & (1 << (i % 64)) != 0
    }

    fn set_dirty(&mut self, i: usize, on: bool) {
        let bit = 1 << (i % 64);
        if on {
            self.dirty[i / 64] |= bit;
        } else {
            self.dirty[i / 64] &= !bit;
        }
    }
}

#[derive(Default, Clone, Copy, Debug)]
pub struct Stats {
    pub regions_created: u64,
    pub regions_advised: u64,
    pub runs_carved: u64,
    pub runs_freed: u64,
    pub runs_merged: u64,
    pub grown_in_place: u64,
    pub shrunk_in_place: u64,
    pub refused: u64,
    pub purged_chunks: u64,
    pub purged_bytes: u64,
    pub peak_live_bytes: u64,
}

pub struct RegionHeap {
    unit: usize,
    idle_base: usize,
    share_cap: usize,
    regions: Vec<Region>,
    table: HashMap<usize, Entry>,
    routes: HashMap<usize, Entry>,
    live_bytes: usize,
    /// Recent peak of `live_bytes`; drives the share of the idle limit.
    recent_peak: usize,
    /// Free units that are still dirty, in bytes.
    idle_bytes: usize,
    ops: u64,
    now_ms: u64,
    start: Instant,
    pub stats: Stats,
}

impl RegionHeap {
    pub fn new(unit: usize, idle_base: usize, share_cap: usize) -> Self {
        assert!(unit.is_power_of_two() && (64 << 10..=REGION_ALIGN).contains(&unit));
        Self {
            unit,
            idle_base,
            share_cap,
            regions: Vec::with_capacity(MAX_REGIONS),
            table: HashMap::with_capacity(8192),
            routes: HashMap::with_capacity(8192),
            live_bytes: 0,
            recent_peak: 0,
            idle_bytes: 0,
            ops: 0,
            now_ms: 0,
            start: Instant::now(),
            stats: Stats::default(),
        }
    }

    pub fn unit(&self) -> usize {
        self.unit
    }

    pub fn idle_bytes(&self) -> usize {
        self.idle_bytes
    }

    pub fn live_bytes(&self) -> usize {
        self.live_bytes
    }

    pub fn idle_limit(&self) -> usize {
        self.idle_base + self.recent_peak.min(self.share_cap)
    }

    /// Whether every region is one free run again (test oracle of merging).
    pub fn all_free(&self) -> bool {
        let units = REGION_BYTES / self.unit;
        self.regions.iter().all(|r| r.map.all_free(0, units))
    }

    /// Whether `ptr` points into one of the regions.
    pub fn owns(&self, ptr: *mut u8) -> bool {
        self.region_of(ptr.addr()).is_some()
    }

    fn region_of(&self, addr: usize) -> Option<usize> {
        self.regions
            .iter()
            .position(|r| addr.wrapping_sub(r.base) < REGION_BYTES)
    }

    fn units_for(&self, size: usize) -> usize {
        size.saturating_add(HEADER_BYTES).div_ceil(self.unit)
    }

    fn map_region(&mut self) -> Option<usize> {
        if self.regions.len() == MAX_REGIONS {
            return None;
        }
        let vm = aligned_vmem::reserve_aligned(REGION_BYTES, REGION_ALIGN)?;
        let advised = vm.advise_huge_pages();
        let units = REGION_BYTES / self.unit;
        let skip = if self.unit < REGION_ALIGN {
            REGION_ALIGN / self.unit
        } else {
            0
        };
        let chunks = REGION_BYTES / self.unit.max(HUGE);
        self.regions.push(Region {
            base: vm.as_ptr().addr(),
            vm,
            map: RunMap::new(units, skip),
            dirty: [0; WORDS],
            idle_since: vec![0; chunks],
        });
        self.stats.regions_created += 1;
        self.stats.regions_advised += u64::from(advised);
        Some(self.regions.len() - 1)
    }

    fn tick(&mut self) {
        self.ops += 1;
        if !self.ops.is_multiple_of(CLOCK_STRIDE) {
            return;
        }
        let now = self.start.elapsed().as_millis() as u64;
        if u128::from(now - self.now_ms) < DECAY_MS {
            return;
        }
        self.now_ms = now;
        self.recent_peak -= self.recent_peak.saturating_sub(self.live_bytes) / 8;
        // The share goes back after a quiet second; the base stays.
        self.purge_to(self.idle_base, now.saturating_sub(DECAY_MS as u64));
    }

    /// Take `n` units at `start` of region `r`: occupancy, dirty and idle accounting.
    fn take(&mut self, r: usize, start: usize, n: usize) {
        let unit = self.unit;
        let region = &mut self.regions[r];
        region.map.mark(start, n);
        for i in start..start + n {
            if region.is_dirty(i) {
                self.idle_bytes -= unit;
            } else {
                region.set_dirty(i, true);
            }
        }
        self.live_bytes += n * unit;
        self.recent_peak = self.recent_peak.max(self.live_bytes);
        self.stats.peak_live_bytes = self.stats.peak_live_bytes.max(self.live_bytes as u64);
    }

    /// Give `n` units back; they stay dirty until purged.
    fn give(&mut self, r: usize, start: usize, n: usize) {
        let unit = self.unit;
        let per_chunk = unit.max(HUGE) / unit;
        let now = self.now_ms;
        let region = &mut self.regions[r];
        self.stats.runs_merged += u64::from(region.map.has_free_neighbour(start, n));
        region.map.clear(start, n);
        region.idle_since[start / per_chunk..=(start + n - 1) / per_chunk].fill(now);
        self.live_bytes -= n * unit;
        self.idle_bytes += n * unit;
    }

    fn write_header(&mut self, r: usize, start: usize, units: usize, size: usize) -> *mut u8 {
        // SAFETY: `start + units <= REGION_BYTES / unit` (map), so the root and
        // the header lie inside the region's mapping.
        let root = unsafe { self.regions[r].vm.as_ptr().add(start * self.unit) };
        let header = Header {
            magic: MAGIC,
            size: size as u64,
            start: start as u32,
            units: units as u32,
            _rest: [0; 13],
        };
        // SAFETY: the root is unit-aligned, the run is owned by this block and
        // holds at least `HEADER_BYTES` bytes.
        unsafe { root.cast::<Header>().write(header) };
        let entry = Entry {
            region: r as u32,
            start: start as u32,
            units: units as u32,
        };
        self.table.insert(root.addr(), entry);
        self.routes.insert(root.addr(), entry);
        // SAFETY: the payload starts inside the same run.
        unsafe { root.add(HEADER_BYTES) }
    }

    /// A block of `size` bytes aligned to at most a page, or `None` (the caller
    /// uses the old path).
    pub fn alloc(&mut self, size: usize) -> Option<*mut u8> {
        self.tick();
        let need = self.units_for(size);
        if need >= REGION_BYTES / self.unit {
            self.stats.refused += 1;
            return None;
        }
        let mut best: Option<(usize, usize, usize)> = None;
        for (r, region) in self.regions.iter().enumerate() {
            if let Some((start, len)) = region.map.best_fit(need) {
                if best.is_none_or(|b| len < b.2) {
                    best = Some((r, start, len));
                }
            }
        }
        let (r, start) = match best {
            Some((r, start, _)) => (r, start),
            None => {
                let Some(r) = self.map_region() else {
                    self.stats.refused += 1;
                    return None;
                };
                (r, self.regions[r].map.best_fit(need)?.0)
            }
        };
        self.take(r, start, need);
        self.stats.runs_carved += 1;
        Some(self.write_header(r, start, need, size))
    }

    /// The registered block of `ptr`: `(root, entry)`; checks the header.
    fn lookup(&self, ptr: *mut u8) -> (usize, Entry) {
        let root = ptr.addr().wrapping_sub(HEADER_BYTES);
        let entry = *self.routes.get(&root).expect("free of an unknown block");
        // SAFETY: a registered root is the start of a live run of a region
        // that is mapped until the heap drops; its header was written at alloc.
        let header = unsafe { &*ptr.sub(HEADER_BYTES).cast::<Header>() };
        assert!(
            header.magic == MAGIC && header.start == entry.start && header.units == entry.units,
            "region block header damaged"
        );
        (root, entry)
    }

    /// Payload size recorded for the live block at `ptr`.
    pub fn size_of(&self, ptr: *mut u8) -> usize {
        self.lookup(ptr);
        // SAFETY: `lookup` proved `ptr` a live block of this heap.
        unsafe { (*ptr.sub(HEADER_BYTES).cast::<Header>()).size as usize }
    }

    pub fn free(&mut self, ptr: *mut u8) {
        self.tick();
        let (root, e) = self.lookup(ptr);
        self.table.remove(&root);
        self.routes.remove(&root);
        // SAFETY: the header of the block being freed; no reference is live.
        unsafe { ptr.sub(HEADER_BYTES).cast::<u64>().write(0) };
        self.give(e.region as usize, e.start as usize, e.units as usize);
        self.stats.runs_freed += 1;
        let limit = self.idle_limit();
        if self.idle_bytes > limit {
            self.purge_to(limit, u64::MAX);
        }
    }

    /// Resize without moving, if the run or its free right neighbour allows.
    pub fn resize_in_place(&mut self, ptr: *mut u8, size: usize) -> bool {
        self.tick();
        let (root, e) = self.lookup(ptr);
        let (r, start, cur) = (e.region as usize, e.start as usize, e.units as usize);
        let need = self.units_for(size);
        if need > cur {
            if !self.regions[r].map.all_free(start + cur, need - cur) {
                return false;
            }
            self.take(r, start + cur, need - cur);
            self.stats.grown_in_place += 1;
        } else if need < cur {
            self.give(r, start + need, cur - need);
            self.stats.shrunk_in_place += 1;
        }
        let entry = Entry {
            units: need as u32,
            ..e
        };
        self.table.insert(root, entry);
        self.routes.insert(root, entry);
        // SAFETY: the live block's own header; no reference is live.
        let header = unsafe { &mut *ptr.sub(HEADER_BYTES).cast::<Header>() };
        header.size = size as u64;
        header.units = need as u32;
        let limit = self.idle_limit();
        if self.idle_bytes > limit {
            self.purge_to(limit, u64::MAX);
        }
        true
    }

    /// Release whole chunks with no live unit, oldest first, among those idle
    /// since `before` or earlier, until the idle bytes are at most `target`.
    fn purge_to(&mut self, target: usize, before: u64) {
        if self.idle_bytes <= target {
            return;
        }
        let per_chunk = self.unit.max(HUGE) / self.unit;
        let mut victims: Vec<(u64, usize, usize, usize)> = Vec::new();
        for (r, region) in self.regions.iter().enumerate() {
            for (c, &since) in region.idle_since.iter().enumerate() {
                let first = c * per_chunk;
                if since <= before && region.map.all_free(first, per_chunk) {
                    let dirty = (first..first + per_chunk)
                        .filter(|&i| region.is_dirty(i))
                        .count();
                    if dirty != 0 {
                        victims.push((since, r, c, dirty));
                    }
                }
            }
        }
        victims.sort_unstable();
        let chunk = per_chunk * self.unit;
        for (_, r, c, dirty) in victims {
            if self.idle_bytes <= target {
                break;
            }
            let region = &mut self.regions[r];
            region.vm.decommit(c * chunk, (c + 1) * chunk);
            for i in c * per_chunk..(c + 1) * per_chunk {
                region.set_dirty(i, false);
            }
            self.idle_bytes -= dirty * self.unit;
            self.stats.purged_chunks += 1;
            self.stats.purged_bytes += (dirty * self.unit) as u64;
        }
    }
}
