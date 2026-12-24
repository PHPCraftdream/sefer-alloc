//! P669 (task #611): the longest single call after a pause.
//!
//! `large`: a program that keeps asking for 128 blocks of 6 MiB frees them all,
//! pauses for nine decay intervals and goes on with one block at a time.
//! `pool`: the same with 400 MiB of 1 KiB blocks. Every call after the pause is
//! timed alone. `--cfg rp2_mimalloc` builds the mimalloc arm.
//!
//! usage: `p669_longest_call <large|pool>`; one JSON line.
#![allow(clippy::cast_precision_loss)]

use std::alloc::{GlobalAlloc, Layout};
use std::time::{Duration, Instant};

#[cfg(not(rp2_mimalloc))]
#[global_allocator]
static ALLOC: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
#[cfg(rp2_mimalloc)]
#[global_allocator]
static ALLOC: mimalloc::MiMalloc = mimalloc::MiMalloc;

const PAUSE: Duration = Duration::from_secs(9);

struct Longest {
    ns: Vec<u64>,
}

impl Longest {
    fn time<T>(&mut self, call: impl FnOnce() -> T) -> T {
        let start = Instant::now();
        let out = call();
        self.ns.push(start.elapsed().as_nanos() as u64);
        out
    }

    fn report(&self, mode: &str) {
        let total: u64 = self.ns.iter().sum();
        let (at, max) = self
            .ns
            .iter()
            .enumerate()
            .max_by_key(|(_, ns)| **ns)
            .expect("timed calls");
        let mut sorted = self.ns.clone();
        sorted.sort_unstable_by(|a, b| b.cmp(a));
        let over = self.ns.iter().filter(|&&ns| ns > 1_000_000).count();
        println!(
            "{{\"mode\":\"{mode}\",\"arm\":\"{}\",\"calls\":{},\"longest_ns\":{max},\
             \"longest_at\":{at},\"over_1ms\":{over},\"top5_ns\":{:?},\"total_ns\":{total}}}",
            if cfg!(rp2_mimalloc) {
                "mimalloc"
            } else {
                "sefer"
            },
            self.ns.len(),
            &sorted[..5],
        );
    }
}

fn alloc(layout: Layout) -> *mut u8 {
    // SAFETY: nonzero layout.
    let p = unsafe { ALLOC.alloc(layout) };
    assert!(!p.is_null());
    for at in (0..layout.size()).step_by(4096) {
        // SAFETY: inside the live block.
        unsafe { p.add(at).write_volatile(1) };
    }
    p
}

fn free(p: *mut u8, layout: Layout) {
    // SAFETY: a live block of this layout, freed once.
    unsafe { ALLOC.dealloc(p, layout) };
}

fn cycles(layout: Layout, count: usize, rounds: usize) {
    let mut blocks = Vec::with_capacity(count);
    for _ in 0..rounds {
        blocks.extend((0..count).map(|_| alloc(layout)));
        for p in blocks.drain(..) {
            free(p, layout);
        }
    }
}

fn main() {
    let mode = std::env::args().nth(1).unwrap_or_default();
    let mut longest = Longest {
        ns: Vec::with_capacity(1 << 20),
    };
    match mode.as_str() {
        "large" => {
            let layout = Layout::from_size_align(6 << 20, 16).unwrap();
            cycles(layout, 128, 6);
            std::thread::sleep(PAUSE);
            for _ in 0..2_000 {
                // SAFETY: nonzero layout; the block is freed below.
                let p = longest.time(|| unsafe { ALLOC.alloc(layout) });
                assert!(!p.is_null());
                longest.time(|| free(p, layout));
            }
        }
        "pool" => {
            let layout = Layout::from_size_align(1024, 16).unwrap();
            cycles(layout, 400 << 10, 4);
            std::thread::sleep(PAUSE);
            let mut blocks = Vec::with_capacity(20_000);
            for _ in 0..10 {
                for _ in 0..20_000 {
                    // SAFETY: nonzero layout; freed below.
                    let p = longest.time(|| unsafe { ALLOC.alloc(layout) });
                    assert!(!p.is_null());
                    blocks.push(p);
                }
                for p in blocks.drain(..) {
                    longest.time(|| free(p, layout));
                }
            }
        }
        _ => panic!("usage: p669_longest_call <large|pool>"),
    }
    longest.report(&mode);
}
