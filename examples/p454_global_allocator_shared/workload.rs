//! Shared P454 workloads for the installed-`#[global_allocator]` judge.
//!
//! Every workload allocation goes through `std::alloc::{alloc, realloc,
//! dealloc}`, i.e. the process's installed `#[global_allocator]` entry point
//! (`__rust_alloc` / `__rust_realloc` / `__rust_dealloc`), never through a
//! named `SeferAlloc`/`GlobalAlloc` handle. The phase guard's slot table is
//! the only harness-owned allocation and is taken from `std::alloc::System`
//! (not the allocator under test), before the timed region starts.
//!
//! Scenario definitions:
//! - `realloc_x2_cold`: one timed x2 geometric realloc chain, 16 steps from
//!   64 B to 4 MiB, with the same P337 8-byte geometric rounding used by the
//!   P410 judge; no warm-up.
//! - `realloc_x2_warm`: the same timed chain, preceded by ONE untimed full x2
//!   warm-up chain 64 B -> 1 MiB (final block freed), performed by
//!   [`warmup`] BEFORE the timed region and BEFORE every counter/advice
//!   baseline.
//! - `realloc_x1p25`: one timed x1.25 chain, at most 32 steps starting at
//!   64 B; the chain ends at 96,256 B, below the 1 MiB realloc-move minimum.
//! - `phase`: a 50,000-slot phased mixed workload (1,000,000 operations at
//!   scale 1; the size family switches every 100,000 operations among tiny
//!   8..64 B, medium 1 KiB..16 KiB and big 64 KiB..1 MiB; replace/alloc/
//!   free/realloc/LIFO-burst mix; 256 MiB live cap at scale 1). No smaps or
//!   other sampling happens inside the timed region; the only harness
//!   allocation is the `System`-backed slot table, allocated before the
//!   timer starts. Teardown frees are timed.
//!
//! All writes/reads are deterministic byte patterns folded into `checksum`;
//! every arm of the same rep must therefore produce the same `ops` and
//! `checksum` (the slot validator enforces this).

#![allow(
    clippy::cast_possible_truncation,
    clippy::cast_precision_loss,
    clippy::cast_ptr_alignment,
    clippy::cast_sign_loss,
    clippy::too_many_lines
)]

use std::alloc::{GlobalAlloc, Layout, System};
use std::time::Instant;

const ALIGN: usize = 8;
const X2_STEPS: usize = 16;
const X1P25_STEPS: usize = 32;
const PHASE_SLOTS: usize = 50_000;
const PHASE_CAP_BYTES: f64 = 256.0 * (1 << 20) as f64;

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Scenario {
    ReallocX2Cold,
    ReallocX2Warm,
    ReallocX1p25,
    Phase,
}

impl Scenario {
    pub fn name(self) -> &'static str {
        match self {
            Self::ReallocX2Cold => "realloc_x2_cold",
            Self::ReallocX2Warm => "realloc_x2_warm",
            Self::ReallocX1p25 => "realloc_x1p25",
            Self::Phase => "phase",
        }
    }
}

pub fn parse_scenario(name: &str) -> Option<Scenario> {
    match name {
        "realloc_x2_cold" => Some(Scenario::ReallocX2Cold),
        "realloc_x2_warm" => Some(Scenario::ReallocX2Warm),
        "realloc_x1p25" => Some(Scenario::ReallocX1p25),
        "phase" => Some(Scenario::Phase),
        _ => None,
    }
}

#[derive(Clone, Copy)]
pub struct Timed {
    pub ops: u64,
    pub wall_ns: u64,
    pub checksum: u64,
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size.max(1), ALIGN).expect("valid workload layout")
}

fn alloc_raw(size: usize) -> *mut u8 {
    // SAFETY: `layout` is a valid nonzero layout with alignment 8.
    let ptr = unsafe { std::alloc::alloc(layout(size)) };
    if ptr.is_null() {
        eprintln!("p454 workload: global allocator returned null for {size} bytes");
        std::process::exit(2);
    }
    ptr
}

fn realloc_raw(ptr: *mut u8, old: usize, new: usize) -> *mut u8 {
    // SAFETY: `ptr` is live with `old` bytes from this allocator; `new` > 0.
    let next = unsafe { std::alloc::realloc(ptr, layout(old), new) };
    if next.is_null() {
        eprintln!("p454 workload: global realloc returned null for {new} bytes");
        std::process::exit(2);
    }
    next
}

fn dealloc_raw(ptr: *mut u8, size: usize) {
    // SAFETY: `ptr` is live with `size` bytes from this allocator.
    unsafe { std::alloc::dealloc(ptr, layout(size)) };
}

fn alloc_block(size: usize, ops: &mut u64, live: &mut usize, checksum: &mut u64) -> *mut u8 {
    let ptr = alloc_raw(size);
    // SAFETY: `ptr` is a fresh block of `size` >= 1 bytes.
    unsafe {
        ptr.write(size as u8);
        ptr.add(size - 1).write(1);
    }
    *ops += 1;
    *live += size;
    *checksum = checksum.rotate_left(5) ^ (size as u64) ^ 0xA5;
    ptr
}

fn realloc_block(
    ptr: *mut u8,
    old: usize,
    new: usize,
    ops: &mut u64,
    live: &mut usize,
    checksum: &mut u64,
) -> *mut u8 {
    let next = realloc_raw(ptr, old, new);
    // SAFETY: `next` is a live block of `new` >= 1 bytes.
    unsafe { next.add(new - 1).write(2) };
    *ops += 1;
    *live = *live - old + new;
    *checksum = checksum.rotate_left(5) ^ (new as u64) ^ 0x5A;
    next
}

fn free_block(ptr: *mut u8, size: usize, ops: &mut u64, live: &mut usize, checksum: &mut u64) {
    // SAFETY: `ptr` is live with `size` >= 1 bytes and was written by us.
    let first = unsafe { ptr.read() };
    dealloc_raw(ptr, size);
    *ops += 1;
    *live -= size;
    *checksum = checksum.rotate_left(5) ^ u64::from(first) ^ (size as u64);
}

fn chain_sizes(
    start: usize,
    num: usize,
    den: usize,
    target: usize,
    max_steps: usize,
) -> ([usize; X1P25_STEPS], usize) {
    let mut sizes = [0usize; X1P25_STEPS];
    let mut cur = start;
    let mut n = 0usize;
    for slot in sizes.iter_mut().take(max_steps) {
        if cur >= target {
            break;
        }
        let mut next = cur
            .checked_mul(num)
            .expect("chain size overflow")
            .div_ceil(den);
        next = next.div_ceil(ALIGN) * ALIGN;
        if next <= cur {
            next = cur + ALIGN;
        }
        *slot = next;
        cur = next;
        n += 1;
    }
    (sizes, n)
}

fn run_chain(sizes: &[usize], seed: u64) -> Timed {
    let t0 = Instant::now();
    let mut ops = 0u64;
    let mut live = 0usize;
    let mut checksum = seed;
    let mut cur = 64usize;
    let mut ptr = alloc_block(cur, &mut ops, &mut live, &mut checksum);
    for &sz in sizes {
        ptr = realloc_block(ptr, cur, sz, &mut ops, &mut live, &mut checksum);
        cur = sz;
    }
    free_block(ptr, cur, &mut ops, &mut live, &mut checksum);
    Timed {
        ops,
        wall_ns: t0.elapsed().as_nanos() as u64,
        checksum,
    }
}

/// Untimed warm-up hook: runs the full P337 x2 warm-up chain 64 B -> 1 MiB
/// for `realloc_x2_warm` only; a no-op for every other scenario.
pub fn warmup(scenario: Scenario) {
    if scenario != Scenario::ReallocX2Warm {
        return;
    }
    let (sizes, n) = chain_sizes(64, 2, 1, 1 << 20, X2_STEPS);
    let mut cur = 64usize;
    let mut ptr = alloc_raw(cur);
    for &sz in &sizes[..n] {
        ptr = realloc_raw(ptr, cur, sz);
        cur = sz;
    }
    dealloc_raw(ptr, cur);
}

struct Rng(u64);

impl Rng {
    fn next(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.0 = x;
        x.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }

    fn below(&mut self, n: usize) -> usize {
        (((self.next() >> 32) * n as u64) >> 32) as usize
    }

    fn log_size(&mut self, lo: usize, hi: usize) -> usize {
        let (a, b) = ((lo as f64).ln(), (hi as f64).ln());
        let u = (self.next() >> 11) as f64 / (1u64 << 53) as f64;
        ((a + (b - a) * u).exp() as usize).clamp(lo, hi)
    }
}

fn phase_size(rng: &mut Rng, phase: usize) -> usize {
    match phase % 3 {
        0 => rng.log_size(8, 64),
        1 => rng.log_size(1 << 10, 16 << 10),
        _ => rng.log_size(64 << 10, 1 << 20),
    }
}

#[derive(Clone, Copy)]
struct Slot {
    ptr: *mut u8,
    size: usize,
}

fn run_phase(seed: u64, scale: f64) -> Timed {
    let ops_n = (1_000_000.0 * scale) as usize;
    let cap = (PHASE_CAP_BYTES * scale) as usize;
    let table_layout = Layout::array::<Slot>(PHASE_SLOTS).expect("slot table layout");
    // SAFETY: `table_layout` is a valid array layout; System is the explicit
    // harness allocator, not the global allocator under test.
    let table = unsafe { System.alloc_zeroed(table_layout) }.cast::<Slot>();
    if table.is_null() {
        eprintln!("p454 workload: System slot table allocation failed");
        std::process::exit(2);
    }

    let t0 = Instant::now();
    let mut rng = Rng(seed | 1);
    let mut ops = 0u64;
    let mut live = 0usize;
    let mut checksum = seed;
    let mut scratch = [(std::ptr::null_mut::<u8>(), 0usize); 1024];

    for i in 0..ops_n {
        let phase = (i / 100_000) % 3;
        let k = rng.below(PHASE_SLOTS);
        let op = if live > cap { 70 } else { rng.below(100) };
        match op {
            0..=44 => {
                // SAFETY: `k < PHASE_SLOTS`, table has PHASE_SLOTS entries.
                let old = unsafe { *table.add(k) };
                if !old.ptr.is_null() {
                    free_block(old.ptr, old.size, &mut ops, &mut live, &mut checksum);
                }
                let size = phase_size(&mut rng, phase);
                let ptr = alloc_block(size, &mut ops, &mut live, &mut checksum);
                // SAFETY: as above.
                unsafe { *table.add(k) = Slot { ptr, size } };
            }
            45..=64 => {
                // SAFETY: `k < PHASE_SLOTS`.
                let slot = unsafe { *table.add(k) };
                if slot.ptr.is_null() {
                    let size = phase_size(&mut rng, phase);
                    let ptr = alloc_block(size, &mut ops, &mut live, &mut checksum);
                    // SAFETY: as above.
                    unsafe { *table.add(k) = Slot { ptr, size } };
                }
            }
            65..=84 => {
                // SAFETY: `k < PHASE_SLOTS`.
                let slot = unsafe { *table.add(k) };
                if !slot.ptr.is_null() {
                    free_block(slot.ptr, slot.size, &mut ops, &mut live, &mut checksum);
                    // SAFETY: as above.
                    unsafe {
                        *table.add(k) = Slot {
                            ptr: std::ptr::null_mut(),
                            size: 0,
                        };
                    }
                }
            }
            85..=94 => {
                // SAFETY: `k < PHASE_SLOTS`.
                let slot = unsafe { *table.add(k) };
                if !slot.ptr.is_null() {
                    let size = phase_size(&mut rng, phase);
                    let ptr = realloc_block(
                        slot.ptr,
                        slot.size,
                        size,
                        &mut ops,
                        &mut live,
                        &mut checksum,
                    );
                    // SAFETY: as above.
                    unsafe { *table.add(k) = Slot { ptr, size } };
                }
            }
            _ => {
                let n = 1 + rng.below(1000);
                let mut j = 0usize;
                while j < n {
                    let size = rng.log_size(8, 128);
                    let ptr = alloc_block(size, &mut ops, &mut live, &mut checksum);
                    scratch[j] = (ptr, size);
                    j += 1;
                }
                while j > 0 {
                    j -= 1;
                    let (ptr, size) = scratch[j];
                    free_block(ptr, size, &mut ops, &mut live, &mut checksum);
                }
            }
        }
    }

    for k in 0..PHASE_SLOTS {
        // SAFETY: `k < PHASE_SLOTS`.
        let slot = unsafe { *table.add(k) };
        if !slot.ptr.is_null() {
            free_block(slot.ptr, slot.size, &mut ops, &mut live, &mut checksum);
        }
    }
    let wall_ns = t0.elapsed().as_nanos() as u64;
    // SAFETY: `table` came from `System.alloc_zeroed(table_layout)`.
    unsafe { System.dealloc(table.cast::<u8>(), table_layout) };
    Timed {
        ops,
        wall_ns,
        checksum,
    }
}

/// Run the timed body of one P454 scenario through the installed global
/// allocator. The warm-up (for `realloc_x2_warm`) must already have been run
/// by [`warmup`], outside the timed region and outside every counter window.
pub fn run_timed(scenario: Scenario, seed: u64, scale: f64) -> Timed {
    match scenario {
        Scenario::ReallocX2Cold | Scenario::ReallocX2Warm => {
            let (sizes, n) = chain_sizes(64, 2, 1, 4 << 20, X2_STEPS);
            run_chain(&sizes[..n], seed)
        }
        Scenario::ReallocX1p25 => {
            let (sizes, n) = chain_sizes(64, 5, 4, 1 << 20, X1P25_STEPS);
            run_chain(&sizes[..n], seed)
        }
        Scenario::Phase => run_phase(seed, scale),
    }
}
