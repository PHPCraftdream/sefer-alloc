//! `Mapped` for the p318 first-touch probe (FILE-PER-EXPORT: this file
//! exposes ONLY the `Mapped` public type; `Cell` lives in `cell.rs`).
//!
//! A prepared mapping: retained base+length of the ORIGINAL mmap range
//! (needed for `munmap`), plus the (page- or 2 MiB-aligned) region that
//! is advised and touched.
//!
//! Touch contract (task #318 review):
//! - small cells (`touch_pages`): one volatile single-byte write per
//!   4 KiB page — 143 writes.
//! - huge cells (`touch_once`): exactly ONE volatile single-byte write at
//!   a FIXED page-aligned offset inside the fresh 2 MiB MADV_HUGEPAGE
//!   region (we use the region start, offset 0).
//! - `pretouch` (controls, OUTSIDE the timer): one volatile write per
//!   page over the whole region — for `resident_huge1` this is all 512
//!   pages, which is what obtains the huge-page backing that the
//!   pre-timer activation oracle then verifies.

use super::cell::{Cell, HUGE, PAGE, SMALL_PAGES};
use super::ffi::{self, MAP_FAILED};

pub struct Mapped {
    pub base: *mut u8,
    pub map_len: usize,
    /// Aligned inner region start (== base for small cells).
    pub region: *mut u8,
    pub region_len: usize,
}

impl Mapped {
    /// Map and align per the cell; apply the cell's THP advice to the
    /// region. Panics on any failure (probe is a fail-loud harness).
    pub fn new(cell: Cell) -> Mapped {
        let (map_len, region_len) = match cell {
            Cell::Small143 | Cell::Resident143 => (SMALL_PAGES * PAGE, SMALL_PAGES * PAGE),
            Cell::Huge1 | Cell::ResidentHuge1 => (HUGE + HUGE, HUGE),
        };
        let base = ffi::mmap_anon(map_len);
        if std::ptr::eq(base, MAP_FAILED) {
            panic!("mmap failed");
        }
        let base_addr = base as usize;
        // For huge cells the inner region starts at the 2 MiB-rounded-up
        // base address; the mapping is 2 MiB over-sized so the rounded-up
        // start plus `region_len` always fits (round-up adds < HUGE).
        let region_addr = if cell.is_huge() {
            base_addr
                .checked_add(HUGE - 1)
                .and_then(|a| a.checked_add(1))
                .map(|a| a & !(HUGE - 1))
                .expect("mapping alignment arithmetic overflowed")
        } else {
            base_addr
        };
        // Always-on bound check before ANY pointer arithmetic below.
        assert!(
            region_addr.checked_add(region_len).map_or(false, |end| end
                <= base_addr.checked_add(map_len).expect("map_len overflow")),
            "aligned region does not fit in the mapping"
        );
        let aligned = region_addr as *mut u8;
        if !ffi::madvise(aligned, region_len, cell.advice()) {
            panic!("madvise failed");
        }
        Mapped {
            base,
            map_len,
            region: aligned,
            region_len,
        }
    }

    /// Pretouch the whole region (controls only, OUTSIDE the timer): one
    /// volatile byte write per page — for `resident_huge1` this faults in
    /// all 512 pages (possibly coalesced into THP huge pages) BEFORE the
    /// activation oracle and timer run.
    pub fn pretouch(&self) {
        for i in 0..self.region_len / PAGE {
            // SAFETY: `region..region+region_len` was bounds-checked (with
            // checked integer arithmetic) to lie inside the live mmap
            // range `base..base+map_len`; `i * PAGE + 1 <= region_len`.
            let p = unsafe { self.region.add(i * PAGE) };
            // SAFETY: `p` points at a mapped writable anonymous page per
            // the invariant above; volatile defeats dead-store elimination.
            unsafe { p.write_volatile(1u8) };
        }
    }

    /// Timed work for the SMALL cells: exactly one volatile single-byte
    /// write per 4 KiB page (143 writes total), nothing else. Called with
    /// the timer already running.
    pub fn touch_pages(&self) {
        for i in 0..self.region_len / PAGE {
            // SAFETY: same live-mapped, bounds-checked invariant as
            // `pretouch` (checked once in `Mapped::new`).
            let p = unsafe { self.region.add(i * PAGE) };
            // SAFETY: `p` points at a mapped writable anonymous page;
            // volatile single-byte write, ordering irrelevant (the probe
            // measures faults, not values).
            unsafe { p.write_volatile(1u8) };
        }
    }

    /// Timed work for the HUGE cells: exactly ONE volatile single-byte
    /// write, at a FIXED page-aligned offset inside the fresh 2 MiB
    /// MADV_HUGEPAGE region (offset 0 == region start). The region backing
    /// must already have been verified by the pre-timer activation oracle
    /// (`resident_huge1`) or be a genuine fresh first touch (`huge1`).
    /// Called with the timer already running.
    pub fn touch_once(&self) {
        // SAFETY: offset 0 stays within the bounds-checked live mmap range
        // (`region..region+region_len`, `region_len == HUGE > 0`).
        let p = self.region;
        // SAFETY: `p` points at a mapped writable anonymous page; a single
        // volatile byte write — THE first touch — nothing else happens
        // inside the timer.
        unsafe { p.write_volatile(1u8) };
    }

    /// Release the ORIGINAL mapping base + length (must outlive all use).
    pub fn unmap(self) {
        if !ffi::munmap(self.base, self.map_len) {
            panic!("munmap failed");
        }
    }
}
