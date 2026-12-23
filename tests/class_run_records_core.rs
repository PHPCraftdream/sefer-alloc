//! `class-run-records` through the real carve paths: two runs of a page take no
//! leaf, a third one does, and a refused leaf spill leaves bump, live count,
//! free list and every class code unchanged; the retry succeeds. Red if the
//! leaf is promoted after the bump moves.
//!
//! The copy into leaf bytes: notified drains of a segment copy its run records;
//! owner-only drains and carving never do. Red if the copy never runs, and red
//! if drains are counted in the scan instead of at the notification.
#![cfg(all(
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals",
    feature = "class-run-records"
))]

use sefer_alloc::registry::segment_route::{RouteRegistration, SmallSidecar};
use sefer_alloc::{AllocCore, SegmentLayout};
#[cfg(all(feature = "alloc-xthread", not(feature = "numa-aware"), not(miri)))]
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};
#[cfg(all(feature = "alloc-xthread", not(feature = "numa-aware"), not(miri)))]
use std::alloc::{GlobalAlloc, Layout};

fn class_of(block: usize) -> usize {
    SegmentLayout::class_for(block, 16).expect("small class")
}

fn class_at(address: usize) -> Option<u8> {
    RouteRegistration::class_at_global_address_for_test(address)
}

#[test]
fn third_run_spill_refusal_changes_nothing_and_the_retry_succeeds() {
    for batch in [false, true] {
        let mut core = AllocCore::dbg_new_routed_for_test().expect("routed core");
        let (c16, c32, c64) = (class_of(16), class_of(32), class_of(64));
        let a = core.dbg_r11_scalar_carve_for_test(c16).expect("16 B run");
        let b = core.dbg_r11_scalar_carve_for_test(c32).expect("32 B run");
        assert_eq!(a.addr() % 4096, 0, "fixture starts a page");
        assert!(
            !SmallSidecar::leaf_prepared_for_test(a.addr()),
            "two runs of a page must take no leaf"
        );
        let third = a.addr() + 64;
        let before = core.dbg_r11_issue_state_for_test(c64);
        SmallSidecar::fail_next_spills_for_test(1);
        let mut out = [core::ptr::null_mut(); 2];
        if batch {
            assert_eq!(core.dbg_carve_batch(c64, &mut out), 0);
        } else {
            assert!(core.dbg_r11_scalar_carve_for_test(c64).is_none());
        }
        assert_eq!(SmallSidecar::spill_failures_remaining_for_test(), 0);
        assert_eq!(core.dbg_r11_issue_state_for_test(c64), before);
        assert!(!SmallSidecar::leaf_prepared_for_test(a.addr()));
        assert_eq!(class_at(a.addr()), Some(c16 as u8));
        assert_eq!(class_at(b.addr()), Some(c32 as u8));
        assert_eq!(class_at(third), None);

        if batch {
            assert_eq!(core.dbg_carve_batch(c64, &mut out), 2);
        } else {
            out[0] = core.dbg_r11_scalar_carve_for_test(c64).expect("retry");
        }
        assert_eq!(out[0].addr(), third, "the retry resumes at the same bump");
        assert!(SmallSidecar::leaf_prepared_for_test(third));
        assert_eq!(class_at(third), Some(c64 as u8));
        assert_eq!(class_at(a.addr()), Some(c16 as u8));
        assert_eq!(class_at(b.addr()), Some(c32 as u8));
    }
}

#[cfg(all(feature = "alloc-xthread", not(feature = "numa-aware"), not(miri)))]
#[test]
fn owner_only_drains_take_no_leaf() {
    let mut core = AllocCore::dbg_new_routed_for_test().expect("routed core");
    let class = SegmentLayout::class_for(64, 16).expect("small class");
    let before = SmallSidecar::dbg_leaf_copy_totals();
    let first = core.dbg_r11_scalar_carve_for_test(class).expect("carve");
    for _ in 0..32 {
        core.dbg_r11_scalar_carve_for_test(class).expect("carve");
        core.dbg_drain_sidecar_ingress();
    }
    assert!(!SmallSidecar::leaf_prepared_for_test(first.addr()));
    assert_eq!(SmallSidecar::dbg_leaf_copy_totals(), before);
}

#[cfg(all(feature = "alloc-xthread", not(feature = "numa-aware"), not(miri)))]
#[test]
fn repeated_foreign_rounds_copy_and_every_block_stays_intact() {
    const ROUNDS: usize = 24;
    const BLOCKS: usize = 3_000;
    let allocator = SeferAlloc::new(CachedPayloadDecommit::Keep);
    let layout = Layout::from_size_align(64, 16).expect("layout");
    let before = SmallSidecar::dbg_leaf_copy_totals();
    let mut kept: Vec<usize> = Vec::new();
    for round in 0..ROUNDS {
        let mut freed = Vec::new();
        for i in 0..BLOCKS {
            // SAFETY: valid non-zero layout.
            let ptr = unsafe { allocator.alloc(layout) };
            assert!(!ptr.is_null());
            // SAFETY: `ptr` is a fresh 64 B block.
            unsafe { ptr.write_bytes(round as u8 + 1, 64) };
            // Kept blocks keep the segment alive and make the bump grow.
            if i % 8 == 0 {
                kept.push(ptr as usize);
            } else {
                freed.push(ptr as usize);
            }
        }
        std::thread::spawn(move || {
            // This thread never allocates, so every free is a foreign one.
            let allocator = SeferAlloc::new(CachedPayloadDecommit::Keep);
            for address in freed {
                // SAFETY: a live block of this layout, freed once.
                unsafe { allocator.dealloc(address as *mut u8, layout) };
            }
        })
        .join()
        .expect("freeing thread");
    }
    let after = SmallSidecar::dbg_leaf_copy_totals();
    assert!(after.0 > before.0, "no segment copied its records");
    assert!(after.1 > before.1, "no record copied");
    let mut sorted = kept.clone();
    sorted.sort_unstable();
    assert!(
        sorted.windows(2).all(|w| w[0] + 64 <= w[1]),
        "blocks overlap"
    );
    for (i, address) in kept.into_iter().enumerate() {
        let want = (i / BLOCKS.div_ceil(8)) as u8 + 1;
        // SAFETY: a live 64 B block filled above.
        let bytes = unsafe { core::slice::from_raw_parts(address as *const u8, 64) };
        assert!(bytes.iter().all(|&b| b == want), "block overwritten");
        // SAFETY: a live block of this layout, freed once.
        unsafe { allocator.dealloc(address as *mut u8, layout) };
    }
}
