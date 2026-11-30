//! R15-01: every live slot must be visited despite destructor panics.
#![allow(deprecated)]

use std::marker::PhantomData;
use std::panic::{catch_unwind, panic_any, AssertUnwindSafe};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;

use sefer_concurrent::EpochRegion;

struct PanicPayload {
    slot: usize,
    drops: Arc<AtomicUsize>,
}

impl Drop for PanicPayload {
    fn drop(&mut self) {
        self.drops.fetch_add(1, Ordering::SeqCst);
    }
}

struct Probe {
    slot: usize,
    panics: bool,
    drops: Arc<AtomicUsize>,
    payload_drops: Arc<AtomicUsize>,
    sequence: Arc<AtomicUsize>,
    position: Arc<AtomicUsize>,
    // Send, but deliberately not UnwindSafe; the region must not add that bound.
    _not_unwind_safe: PhantomData<&'static mut ()>,
}

impl Drop for Probe {
    fn drop(&mut self) {
        self.drops.fetch_add(1, Ordering::SeqCst);
        self.position.store(
            self.sequence.fetch_add(1, Ordering::SeqCst),
            Ordering::SeqCst,
        );
        if self.panics {
            panic_any(PanicPayload {
                slot: self.slot,
                drops: Arc::clone(&self.payload_drops),
            });
        }
    }
}

fn check(first_panics: bool, last_panics: bool, outer_unwind: bool) {
    let drops = [Arc::new(AtomicUsize::new(0)), Arc::new(AtomicUsize::new(0))];
    let payload_drops = [Arc::new(AtomicUsize::new(0)), Arc::new(AtomicUsize::new(0))];
    let positions = [
        Arc::new(AtomicUsize::new(usize::MAX)),
        Arc::new(AtomicUsize::new(usize::MAX)),
    ];
    let sequence = Arc::new(AtomicUsize::new(0));
    let region = EpochRegion::with_capacity(2);
    // Free indices are popped: insertion 1 -> slot 1, insertion 2 -> slot 0.
    for slot in [1, 0] {
        let handle = region
            .insert(Probe {
                slot,
                panics: if slot == 0 { first_panics } else { last_panics },
                drops: Arc::clone(&drops[slot]),
                payload_drops: Arc::clone(&payload_drops[slot]),
                sequence: Arc::clone(&sequence),
                position: Arc::clone(&positions[slot]),
                _not_unwind_safe: PhantomData,
            })
            .unwrap_or_else(|_| panic!("two-slot insertion must succeed"));
        // Debug exposes the existing opaque handle's index without a new API.
        assert!(format!("{handle:?}").contains(&format!("index: {slot},")));
    }
    assert_eq!(region.len(), 2);
    let result = if outer_unwind {
        catch_unwind(AssertUnwindSafe(move || {
            let _region = region;
            panic!("outer unwind marker");
        }))
    } else {
        catch_unwind(AssertUnwindSafe(move || drop(region)))
    };
    let first_drops = drops[0].load(Ordering::SeqCst);
    let later_live_drops = drops[1].load(Ordering::SeqCst);
    println!(
        "first_panics={first_panics} last_panics={last_panics} outer_unwind={outer_unwind} caught={} first_drops={first_drops} later_live_drops={later_live_drops}",
        result.is_err()
    );
    assert_eq!(first_drops, 1);
    assert_eq!(later_live_drops, 1, "later live slot must not leak");
    assert_eq!(positions[0].load(Ordering::SeqCst), 0);
    assert_eq!(positions[1].load(Ordering::SeqCst), 1);
    match result {
        Ok(()) => assert!(!first_panics && !last_panics && !outer_unwind),
        Err(payload) if outer_unwind => {
            assert_eq!(payload.downcast_ref::<&str>(), Some(&"outer unwind marker"));
        }
        Err(payload) => {
            assert!(first_panics || last_panics);
            assert_eq!(
                payload
                    .downcast_ref::<PanicPayload>()
                    .map(|payload| payload.slot),
                Some(if first_panics { 0 } else { 1 }),
                "resume the first panic in actual slot traversal order"
            );
        }
    }
    // Payloads are owned by the catch_unwind caller unless the destructor runs
    // during an outer unwind, where the runtime forgets them (dropped once only
    // when the inner panic is the resumed one, i.e. slot 0's).
    let expected_payload_drops = if outer_unwind {
        [0, 0]
    } else if first_panics {
        [1, 0]
    } else if last_panics {
        [0, 1]
    } else {
        [0, 0]
    };
    for slot in 0..2 {
        assert_eq!(
            payload_drops[slot].load(Ordering::SeqCst),
            expected_payload_drops[slot],
            "unexpected panic payload destruction for slot {slot}"
        );
    }
}

#[test]
fn control_drops_both_once_in_slot_order() {
    check(false, false, false);
}

// Red with the old drop loop: later_live_drops=0.
#[test]
fn first_panic_still_drops_later_live_slot() {
    check(true, false, false);
}

#[test]
fn last_panic_preserves_earlier_cleanup_and_payload() {
    check(false, true, false);
}

#[test]
fn both_panic_drop_both_and_resume_first_without_abort() {
    check(true, true, false);
}

#[test]
fn destructor_panics_during_outer_unwind_are_forgotten() {
    check(true, true, true);
}
