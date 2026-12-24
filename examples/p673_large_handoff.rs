//! P673 (task #618): Large blocks allocated by one thread and freed by another.
//!
//! The owner holds `LIVE` blocks of 1 MiB, every page written. In each step it
//! hands a random one to a second thread, which frees it, and allocates its
//! replacement. Reported: time per step and the peak resident size over the
//! bytes that are live. `--cfg rp2_mimalloc` builds the mimalloc arm.

use std::alloc::{GlobalAlloc, Layout};
use std::sync::mpsc;
use std::time::Instant;

#[cfg(not(rp2_mimalloc))]
#[global_allocator]
static ALLOC: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
#[cfg(rp2_mimalloc)]
#[global_allocator]
static ALLOC: mimalloc::MiMalloc = mimalloc::MiMalloc;

const LIVE: usize = 1000;
const STEPS: usize = 20_000;
const SIZE: usize = 1 << 20;

fn block() -> usize {
    // SAFETY: nonzero layout.
    let p = unsafe { ALLOC.alloc(Layout::from_size_align(SIZE, 16).unwrap()) };
    assert!(!p.is_null());
    for at in (0..SIZE).step_by(4096) {
        // SAFETY: inside the live block.
        unsafe { p.add(at).write_volatile(1) };
    }
    p.expose_provenance()
}

fn main() {
    let (give, take) = mpsc::sync_channel::<usize>(64);
    let consumer = std::thread::spawn(move || {
        for p in take {
            // SAFETY: a live block of this size, handed over once.
            unsafe {
                ALLOC.dealloc(
                    core::ptr::with_exposed_provenance_mut(p),
                    Layout::from_size_align(SIZE, 16).unwrap(),
                );
            }
        }
    });
    let mut live: Vec<usize> = (0..LIVE).map(|_| block()).collect();
    let mut seed = 0x9e37_79b9_7f4a_7c15_u64;
    let mut peak = 0;
    let start = Instant::now();
    for step in 0..STEPS {
        seed ^= seed << 13;
        seed ^= seed >> 7;
        seed ^= seed << 17;
        let i = (seed % LIVE as u64) as usize;
        give.send(live[i]).unwrap();
        live[i] = block();
        if step % 100 == 0 {
            peak = peak.max(proc_memstat::snapshot().rss);
        }
    }
    let ns = start.elapsed().as_nanos() as usize / STEPS;
    drop(give);
    consumer.join().unwrap();
    println!(
        "{{\"arm\":\"{}\",\"ns_per_step\":{ns},\"peak_mib\":{},\"live_mib\":{}}}",
        if cfg!(rp2_mimalloc) {
            "mimalloc"
        } else {
            "sefer"
        },
        peak >> 20,
        (LIVE * SIZE) >> 20,
    );
}
