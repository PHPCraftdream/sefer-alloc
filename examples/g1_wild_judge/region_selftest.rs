//! P646 stage 0: selftest of the throwaway region emulator against a naive
//! model (`g1_wild_judge region_selftest`; the workflow runs it). Linux only,
//! like its arms. Panics on the first violation.

use super::region_gate::{Gate, CHECK_PERIOD, CHECK_WINDOW};
use super::region_heap::{RegionHeap, HEADER_BYTES, MAX_REGIONS, REGION_ALIGN, REGION_BYTES};

pub(super) fn run_selftest() {
    if !cfg!(target_os = "linux") {
        eprintln!("g1_wild_judge: error: region_selftest requires Linux");
        std::process::exit(2);
    }
    region_runs_match_the_naive_model();
    purged_memory_is_zero_and_live_memory_is_kept();
    gate_opens_on_dense_blocks_only_and_closes_on_sparse_checks();
    println!("region selftest OK");
}

struct Rng(u64);

impl Rng {
    fn below(&mut self, n: usize) -> usize {
        self.0 ^= self.0 >> 12;
        self.0 ^= self.0 << 25;
        self.0 ^= self.0 >> 27;
        ((self.0.wrapping_mul(0x2545_F491_4F6C_DD1D) >> 32) % n as u64) as usize
    }

    fn size(&mut self) -> usize {
        let shift = 18 + self.below(5);
        (1 << shift) + self.below(1 << shift)
    }
}

struct Block {
    ptr: *mut u8,
    size: usize,
    tag: u8,
}

/// Every 4 KiB page of the payload and its last byte hold the block's tag.
fn offsets(size: usize) -> impl Iterator<Item = usize> {
    (0..size).step_by(4096).chain([size - 1])
}

fn fill(b: &Block, from: usize) {
    for o in offsets(b.size).filter(|&o| o >= from) {
        // SAFETY: `o < size` of a live block.
        unsafe { b.ptr.add(o).write(b.tag) };
    }
}

fn check(b: &Block, upto: usize) {
    for o in offsets(b.size).filter(|&o| o < upto) {
        // SAFETY: `o < size` of a live block.
        assert_eq!(unsafe { b.ptr.add(o).read() }, b.tag, "byte {o} damaged");
    }
}

/// The page marks below `upto`: a shrunk block has no mark in its new last byte.
fn check_pages(b: &Block, upto: usize) {
    for o in (0..upto).step_by(4096) {
        // SAFETY: `o < upto <= size` of a live block.
        assert_eq!(unsafe { b.ptr.add(o).read() }, b.tag, "page {o} damaged");
    }
}

/// Naive twin: one `bool` per unit, keyed by `(region base, unit)`.
#[derive(Default)]
struct Model {
    used: std::collections::HashSet<usize>,
}

impl Model {
    fn units(b: &Block, unit: usize) -> std::ops::Range<usize> {
        let root = b.ptr.addr() - HEADER_BYTES;
        assert_eq!(root % unit, 0, "root not unit aligned");
        if unit < REGION_ALIGN {
            assert_ne!(root % REGION_ALIGN, 0, "run starts on a 4 MiB boundary");
        }
        let first = root / unit;
        first..first + (b.size + HEADER_BYTES).div_ceil(unit)
    }

    fn add(&mut self, b: &Block, unit: usize) {
        for u in Self::units(b, unit) {
            assert!(self.used.insert(u), "runs overlap");
        }
    }

    /// Removes the run; whether it joins a free neighbour of the same region.
    fn remove(&mut self, b: &Block, unit: usize) -> bool {
        let r = Self::units(b, unit);
        for u in r.clone() {
            assert!(self.used.remove(&u));
        }
        let (first, last) = (r.start * unit, r.end * unit);
        // Regions are `REGION_BYTES` long; a neighbour outside one is no neighbour.
        let base = region_base(first);
        (first > base && !self.used.contains(&(r.start - 1)))
            || (last < base + REGION_BYTES && !self.used.contains(&r.end))
    }
}

thread_local! {
    static BASES: std::cell::RefCell<Vec<usize>> = const { std::cell::RefCell::new(Vec::new()) };
}

fn region_base(addr: usize) -> usize {
    BASES.with(|b| {
        *b.borrow()
            .iter()
            .find(|&&base| addr.wrapping_sub(base) < REGION_BYTES)
            .expect("block outside every region")
    })
}

/// The first block of a region is its lowest unit: slot 1 (or 0 for 4 MiB units).
fn note_base(heap: &RegionHeap, ptr: *mut u8, known: &mut u64) {
    if heap.stats.regions_created > *known {
        *known = heap.stats.regions_created;
        let root = ptr.addr() - HEADER_BYTES;
        let lead = if heap.unit() < REGION_ALIGN {
            heap.unit()
        } else {
            0
        };
        BASES.with(|b| b.borrow_mut().push(root - lead));
    }
}

fn model_run(unit: usize, seed: u64) {
    BASES.with(|b| b.borrow_mut().clear());
    // A small idle allowance, so that purges happen while blocks are live.
    let mut heap = RegionHeap::new(unit, 16 << 20, 16 << 20);
    let mut model = Model::default();
    let mut live: Vec<Block> = Vec::new();
    let mut r = Rng(seed);
    let (mut carved, mut freed, mut merged, mut regions) = (0, 0, 0, 0);
    for step in 0..1500 {
        let op = if live.len() > 120 { 9 } else { r.below(10) };
        match op {
            0..=4 => {
                let size = r.size();
                let ptr = heap.alloc(size).expect("region refused");
                note_base(&heap, ptr, &mut regions);
                let b = Block {
                    ptr,
                    size,
                    tag: step as u8 | 1,
                };
                model.add(&b, unit);
                fill(&b, 0);
                carved += 1;
                live.push(b);
            }
            5 | 6 if !live.is_empty() => {
                let k = r.below(live.len());
                let size = r.size();
                let b = &mut live[k];
                check(b, b.size);
                model.remove(b, unit);
                let kept = b.size.min(size);
                if heap.resize_in_place(b.ptr, size) {
                    b.size = size;
                    model.add(b, unit);
                    check_pages(b, kept);
                    fill(b, 0);
                } else {
                    model.add(b, unit);
                    let ptr = heap.alloc(size).expect("region refused");
                    note_base(&heap, ptr, &mut regions);
                    let new = Block {
                        ptr,
                        size,
                        tag: b.tag,
                    };
                    model.add(&new, unit);
                    // SAFETY: two live distinct blocks, `kept` bytes each.
                    unsafe { std::ptr::copy_nonoverlapping(b.ptr, new.ptr, kept) };
                    carved += 1;
                    freed += 1;
                    merged += u64::from(model.remove(b, unit));
                    heap.free(b.ptr);
                    fill(&new, kept);
                    live[k] = new;
                }
            }
            _ if !live.is_empty() => {
                let b = live.swap_remove(r.below(live.len()));
                check(&b, b.size);
                merged += u64::from(model.remove(&b, unit));
                assert!(heap.owns(b.ptr));
                assert_eq!(heap.size_of(b.ptr), b.size);
                heap.free(b.ptr);
                freed += 1;
                // Above the limit only chunks that a live block shares stay.
                let pinned = (live.len() + 1) * 2 * (4 << 20);
                assert!(heap.idle_bytes() <= heap.idle_limit() + pinned);
            }
            _ => {}
        }
        assert_eq!(heap.live_bytes(), model.used.len() * unit);
    }
    while let Some(b) = live.pop() {
        check(&b, b.size);
        merged += u64::from(model.remove(&b, unit));
        heap.free(b.ptr);
        freed += 1;
    }
    let s = heap.stats;
    assert_eq!((s.runs_carved, s.runs_freed), (carved, freed));
    // In-place shrinks give units back without counting a freed run.
    assert!(s.runs_merged >= merged, "{} < {merged}", s.runs_merged);
    assert!(s.runs_merged <= merged + s.shrunk_in_place);
    assert!(heap.all_free(), "free runs did not merge back");
    assert!(s.purged_chunks > 0 && s.regions_created as usize <= MAX_REGIONS);
}

fn region_runs_match_the_naive_model() {
    model_run(64 << 10, 1);
    model_run(64 << 10, 7);
    model_run(4 << 20, 3);
}

fn purged_memory_is_zero_and_live_memory_is_kept() {
    let mut heap = RegionHeap::new(64 << 10, 0, 0);
    let a = heap.alloc(5 << 20).unwrap();
    let keep = heap.alloc(1 << 20).unwrap();
    // SAFETY: both blocks are live and at least 1 MiB long.
    unsafe {
        a.add(1 << 20).write(7);
        keep.write_bytes(9, 1 << 20);
    }
    heap.free(a);
    assert!(heap.stats.purged_chunks > 0);
    let again = heap.alloc(5 << 20).unwrap();
    assert_eq!(again, a, "best fit reuses the hole");
    // SAFETY: live blocks.
    unsafe {
        assert_eq!(again.add(1 << 20).read(), 0);
        assert!(std::slice::from_raw_parts(keep, 1 << 20)
            .iter()
            .all(|&x| x == 9));
    }
}

fn gate_opens_on_dense_blocks_only_and_closes_on_sparse_checks() {
    let mut g = Gate::default();
    for _ in 0..100 {
        g.sample(1 << 20, 4 + 8);
    }
    assert!(!g.is_open() && !g.route_to_region());
    g.sample(1 << 20, 13);
    assert!(!g.is_open(), "one dense block is not enough");
    g.sample(1 << 20, 256);
    assert!(g.is_open());
    let old = (0..CHECK_PERIOD * 3)
        .filter(|_| !g.route_to_region())
        .count();
    assert_eq!(old, 3, "one call in {CHECK_PERIOD} takes the old path");
    for _ in 0..CHECK_WINDOW / 2 {
        g.sample(1 << 20, 256);
    }
    for _ in 0..CHECK_WINDOW / 2 {
        g.sample(1 << 20, 0);
    }
    assert!(g.is_open(), "half sparse is not a majority");
    g.sample(1 << 20, 0);
    assert!(!g.is_open());
    assert_eq!((g.opened, g.closed), (1, 1));
}
