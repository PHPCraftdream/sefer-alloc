//! `class-run-records` through the real carve paths: two runs of a page take no
//! leaf, a third one does, and a refused leaf spill leaves bump, live count,
//! free list and every class code unchanged; the retry succeeds. Red if the
//! leaf is promoted after the bump moves.
#![cfg(all(
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals",
    feature = "class-run-records"
))]

use sefer_alloc::registry::segment_route::{RouteRegistration, SmallSidecar};
use sefer_alloc::{AllocCore, SegmentLayout};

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
