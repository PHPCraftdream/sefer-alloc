//! SC-6 A-exact (P23) actual-source Loom model: the REAL
//! `crates/core/sefer-segment/src/segment/segment_route/directory/ingress.rs` (per-route ARMED /
//! NOTIFIED state and the per-heap notification cell) compiled on loom
//! atomics. A segment's pending word is one loom `AtomicU64`; the producer
//! publishes into it with the production terminal ordering (`fetch_or`
//! SeqCst, pinned by `sidecar/publish-acqrel`) and then runs the real
//! `after_publish`; the owner runs the real `take` / `arm` and then drains the
//! word (`swap(0, AcqRel)`, as the production cut).
//!
//! Oracle (P23 I1/I2): after both threads finish, every published bit is
//! either drained by the owner or still covered by an outstanding
//! notification (route NOTIFIED and its slot bit in the heap mask). A lost
//! bit would be a free block the owner trusts is absent.
#![cfg(loom)]

mod alloc_core {
    pub(crate) mod fatal {
        pub fn fatal(msg: &'static [u8]) -> ! {
            use std::io::Write;
            let _ = std::io::stderr().write_all(msg);
            std::process::abort()
        }
    }
}

// The included production file resolves `super::` atomics; these are loom's.
pub(crate) use loom::sync::atomic::{fence, AtomicU64, AtomicU8, Ordering};

#[path = "../crates/primitives/sefer-ghost/src/ghost/mod.rs"]
mod ghost;
#[path = "../crates/core/sefer-segment/src/segment/segment_route/directory/ingress.rs"]
mod ingress;

use ingress::{HeapIngress, SegmentIngress, Taken};
use loom::sync::Arc;
use loom::thread;

const SLOT: u32 = 7;

struct World {
    seg: SegmentIngress,
    heap: HeapIngress,
    pending: AtomicU64,
}

fn produce(w: &World, bit: u64) {
    w.pending.fetch_or(bit, Ordering::SeqCst);
    w.seg.after_publish(|| Some(&w.heap));
}

/// Owner miss: take notifications, re-arm the notified route, fully drain it.
fn owner_round(w: &World) -> u64 {
    let mut slots = Vec::new();
    w.heap.take(|s| {
        slots.push(s);
        Taken::Next
    });
    let mut drained = 0;
    for s in slots {
        assert_eq!(s, SLOT as usize, "only the one route notifies");
        w.seg.arm();
        drained |= w.pending.swap(0, Ordering::AcqRel);
    }
    drained
}

/// Outstanding notification: route NOTIFIED and its slot bit still in the cell.
fn outstanding(w: &World) -> bool {
    let mut taken = false;
    w.heap.take(|s| {
        taken |= s == SLOT as usize;
        Taken::Next
    });
    taken && w.seg.is_notified()
}

/// L1, store-buffering core: the route is NOTIFIED with its bit in the cell
/// (an earlier notification), the owner takes, re-arms and drains while a new
/// publication races with it.
#[test]
fn l1_publish_races_take_arm_drain() {
    loom::model(|| {
        let w = Arc::new(World {
            seg: SegmentIngress::new(SLOT, true),
            heap: HeapIngress::new(),
            pending: AtomicU64::new(0),
        });
        // Earlier notification: ARMED -> NOTIFIED with the slot bit set.
        w.seg.after_publish(|| Some(&w.heap));
        let p = {
            let w = w.clone();
            thread::spawn(move || produce(&w, 1))
        };
        let drained = owner_round(&w);
        p.join().unwrap();
        let rest = w.pending.load(Ordering::Relaxed);
        assert!(
            drained & 1 != 0 || (rest & 1 != 0 && outstanding(&w)),
            "lost publication: drained={drained:#x} rest={rest:#x}"
        );
    });
}

/// L2: a fresh ARMED route; the owner trusts its negative answer, so the
/// producer must leave a notification behind.
#[test]
fn l2_fresh_route_notifies() {
    loom::model(|| {
        let w = Arc::new(World {
            seg: SegmentIngress::new(SLOT, true),
            heap: HeapIngress::new(),
            pending: AtomicU64::new(0),
        });
        let p = {
            let w = w.clone();
            thread::spawn(move || produce(&w, 1))
        };
        let drained = owner_round(&w);
        p.join().unwrap();
        let rest = w.pending.load(Ordering::Relaxed);
        assert!(drained & 1 != 0 || (rest & 1 != 0 && outstanding(&w)));
    });
}

/// L3: two producers publish different bits against one owner round.
#[test]
fn l3_two_producers_one_owner_round() {
    loom::model(|| {
        let w = Arc::new(World {
            seg: SegmentIngress::new(SLOT, true),
            heap: HeapIngress::new(),
            pending: AtomicU64::new(0),
        });
        let ps: Vec<_> = [1u64, 2]
            .into_iter()
            .map(|bit| {
                let w = w.clone();
                thread::spawn(move || produce(&w, bit))
            })
            .collect();
        let drained = owner_round(&w);
        for p in ps {
            p.join().unwrap();
        }
        let rest = w.pending.load(Ordering::Relaxed);
        assert_eq!(drained | rest, 3, "every bit is drained or still pending");
        if rest != 0 {
            assert!(
                outstanding(&w),
                "pending bits {rest:#x} without a notification"
            );
        }
    });
}

/// L4: the owner stops at the first of two notified routes, in one mask word or
/// in two, while a publication races with it. The route it did not see keeps
/// its notification.
///
/// Rejects: the rest dropped, its word returned without the summary bit, or
/// returned as a store that loses a racing notification.
#[test]
fn l4_a_stop_returns_the_rest() {
    for other in [SLOT + 1, SLOT + 64] {
        loom::model(move || {
            let seg = [SLOT, other].map(|s| SegmentIngress::new(s, true));
            let w = Arc::new((seg, HeapIngress::new(), AtomicU64::new(0)));
            // The other route was notified before.
            w.0[1].after_publish(|| Some(&w.1));
            let p = {
                let w = w.clone();
                thread::spawn(move || {
                    w.2.fetch_or(1, Ordering::SeqCst);
                    w.0[0].after_publish(|| Some(&w.1));
                })
            };
            let mut first = None;
            w.1.take(|s| {
                first = Some(s as u32);
                Taken::Stop
            });
            let mut drained = 0;
            if first == Some(SLOT) {
                w.0[0].arm();
                drained = w.2.swap(0, Ordering::AcqRel);
            }
            p.join().unwrap();
            let mut left = Vec::new();
            w.1.take(|s| {
                left.push(s as u32);
                Taken::Next
            });
            let seen = |s| usize::from(first == Some(s)) + left.iter().filter(|&&l| l == s).count();
            assert_eq!(seen(other), 1, "first {first:?}, left {left:?}");
            assert!(
                drained == 1 || left.contains(&SLOT),
                "lost: first {first:?}, left {left:?}"
            );
        });
    }
}

/// L6: a slot was recycled between two route incarnations. The OLD
/// `SegmentIngress` notified the heap cell before the recycle; the NEW
/// incarnation of the same slot is a distinct route object, freshly ARMED.
/// The stale notification must not suppress the live route's own
/// notification: every published bit of the live route is drained by the
/// owner or still covered by an outstanding notification of the NEW route.
#[test]
fn stale_slot_notification_preserves_live_route() {
    loom::model(|| {
        // The pre-recycle incarnation of the slot: a distinct object with the
        // same slot index.
        let old = SegmentIngress::new(SLOT, true);
        let w = Arc::new(World {
            seg: SegmentIngress::new(SLOT, true),
            heap: HeapIngress::new(),
            pending: AtomicU64::new(0),
        });
        // Stale notification: posted by the OLD incarnation before the slot
        // was reused, still sitting in the heap cell while the live route races.
        old.after_publish(|| Some(&w.heap));
        assert!(
            old.is_notified(),
            "precondition: the old incarnation holds the stale notification"
        );
        let p = {
            let w = w.clone();
            thread::spawn(move || produce(&w, 1))
        };
        let drained = owner_round(&w);
        p.join().unwrap();
        let second = owner_round(&w);
        assert_eq!(
            drained + second,
            1,
            "the producer's bit is drained exactly once: drained={drained:#x} second={second:#x}"
        );
    });
}

/// L5: a Large route is published once and never re-armed. The owner takes its
/// notification past the summary; what it sees there it must also find
/// published.
///
/// Rejects: a mask bit taken without `Acquire` (the owner
/// clears the only notification and reads the old state), and a Small take that
/// drops the bit.
#[test]
fn l5_a_large_publication_is_retired_or_stays_notified() {
    const WORD: usize = SLOT as usize / 64;
    const BIT: u64 = 1 << (SLOT % 64);
    loom::model(|| {
        let w = Arc::new(World {
            seg: SegmentIngress::new(SLOT, true),
            heap: HeapIngress::new(),
            pending: AtomicU64::new(0),
        });
        let p = {
            let w = w.clone();
            thread::spawn(move || {
                w.pending.store(1, Ordering::Release);
                w.seg.after_publish(|| Some(&w.heap));
            })
        };
        // A Small miss in between keeps the notification.
        w.heap.take(|s| {
            assert_eq!(s, SLOT as usize);
            Taken::Keep
        });
        let retire = |retired: &mut usize| {
            w.heap.take_among(
                1 << WORD,
                |_| BIT,
                4,
                |s| {
                    assert_eq!(s, SLOT as usize);
                    assert_eq!(w.pending.load(Ordering::Relaxed), 1, "taken too early");
                    *retired += 1;
                },
            );
        };
        let mut retired = 0;
        retire(&mut retired);
        p.join().unwrap();
        retire(&mut retired);
        assert_eq!(retired, 1);
    });
}
