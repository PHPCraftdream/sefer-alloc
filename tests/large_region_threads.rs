//! `large-region` as shipped (task #614): `Auto` through `SeferAlloc`, blocks
//! of one 4 MiB window freed by several threads at once, and owners that exit
//! before their blocks are freed.
#![cfg(all(
    feature = "large-region",
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "hardened"),
    not(feature = "numa-aware"),
    target_os = "linux",
    target_pointer_width = "64",
    not(miri)
))]

use core::alloc::{GlobalAlloc, Layout};
use std::sync::mpsc::{sync_channel, Receiver, SyncSender};
use std::sync::{Arc, Barrier};

use sefer_alloc::{CachedPayloadDecommit, LargeRegionStats, SeferAlloc};

const MIB: usize = 1 << 20;
const OWNERS: usize = 4;
const ROUNDS: usize = 200;
/// Blocks each owner leaves behind.
const LEFT: usize = 6;

/// The default config.
static ALLOC: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

fn host_madvises() -> bool {
    let on = std::fs::read_to_string("/sys/kernel/mm/transparent_hugepage/enabled")
        .is_ok_and(|s| s.contains("[madvise]"));
    assert!(
        on || std::env::var_os("SEFER_REQUIRE_THP_MADVISE").is_none(),
        "the host must run THP `madvise`"
    );
    on
}

fn stats() -> LargeRegionStats {
    ALLOC.dbg_current_large_region().expect("a bound heap")
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 16).unwrap()
}

/// A block with its tag in every page; crosses threads.
struct Block {
    address: usize,
    size: usize,
    tag: u64,
}

impl Block {
    fn new(size: usize, tag: u64) -> Self {
        // SAFETY: nonzero size.
        let p = unsafe { ALLOC.alloc(layout(size)) };
        assert!(!p.is_null());
        for at in (0..size).step_by(4096) {
            // SAFETY: inside the live block; its size is a multiple of 4096.
            unsafe { p.add(at).cast::<u64>().write(tag ^ at as u64) };
        }
        Self {
            address: p.expose_provenance(),
            size,
            tag,
        }
    }

    fn free(self) {
        let p: *mut u8 = core::ptr::with_exposed_provenance_mut(self.address);
        for at in (0..self.size).step_by(4096) {
            // SAFETY: inside the live block this value owns.
            let word = unsafe { p.add(at).cast::<u64>().read() };
            assert_eq!(word, self.tag ^ at as u64, "damaged at {at}");
        }
        // SAFETY: live, freed once: `self` is consumed.
        unsafe { ALLOC.dealloc(p, layout(self.size)) };
    }
}

fn owner(
    id: usize,
    next: SyncSender<Block>,
    from: Receiver<Block>,
    start: &Barrier,
) -> (Vec<Block>, LargeRegionStats) {
    // Two dense blocks open the gate; the third is a run.
    let opening = [0, 1].map(|n| Block::new(2 * MIB + MIB / 2, n));
    start.wait();
    for round in 0..ROUNDS {
        // Three to a window or fewer; foreign frees meet the owner's calls.
        let size = MIB + (round % 4) * (MIB / 4);
        next.send(Block::new(size, (id * ROUNDS + round) as u64))
            .unwrap();
        from.recv().unwrap().free();
    }
    let left = (0..LEFT).map(|n| Block::new(MIB, n as u64)).collect();
    for block in opening {
        block.free();
    }
    // Nobody exits before every heap has its own slot and is quiet.
    start.wait();
    (left, stats())
}

/// Rejects: a run reissued before its foreign free is complete, and a region
/// that stays mapped after its owner has gone.
#[test]
fn foreign_frees_race_the_owner_and_outlive_it() {
    let start = Arc::new(Barrier::new(OWNERS));
    let (mut senders, receivers): (Vec<_>, Vec<_>) =
        (0..OWNERS).map(|_| sync_channel::<Block>(8)).unzip();
    senders.rotate_left(1);
    let threads: Vec<_> = senders
        .into_iter()
        .zip(receivers)
        .enumerate()
        .map(|(id, (next, from))| {
            let start = Arc::clone(&start);
            std::thread::spawn(move || owner(id, next, from, &start))
        })
        .collect();
    let done: Vec<_> = threads.into_iter().map(|t| t.join().unwrap()).collect();
    let carved: u64 = done.iter().map(|(_, s)| s.runs_carved).sum();
    if host_madvises() {
        for (_, s) in &done {
            assert!(s.gate.opened > 0 && s.runs_carved > 0, "{s:?}");
        }
    }
    let left: Vec<Block> = done.into_iter().flat_map(|(left, _)| left).collect();
    // Concurrent foreign frees of the same windows, their owners gone.
    let (even, odd): (Vec<_>, Vec<_>) = left.into_iter().enumerate().partition(|(n, _)| n % 2 == 0);
    let other = std::thread::spawn(move || odd.into_iter().for_each(|(_, b)| b.free()));
    even.into_iter().for_each(|(_, b)| b.free());
    other.join().unwrap();
    // The next claimants of those slots own the regions now.
    let start = Arc::new(Barrier::new(OWNERS + 1));
    let heirs: Vec<_> = (0..=OWNERS)
        .map(|_| {
            let start = Arc::clone(&start);
            std::thread::spawn(move || {
                // SAFETY: nonzero layout; freed once. Binds the thread.
                unsafe {
                    let p = ALLOC.alloc(layout(64));
                    ALLOC.dealloc(p, layout(64));
                }
                start.wait();
                ALLOC.trim_current_thread();
                stats()
            })
        })
        .collect();
    let heirs: Vec<_> = heirs.into_iter().map(|t| t.join().unwrap()).collect();
    assert_eq!(heirs.iter().map(|s| s.runs_carved).sum::<u64>(), carved);
    for s in heirs {
        assert_eq!((s.live_bytes, s.regions, s.share_bytes), (0, 0, 0), "{s:?}");
    }
}
