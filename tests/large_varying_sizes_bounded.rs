//! Issue 1 (0.2.1, Windows, `production`): one short-lived buffer per frame,
//! each of another size between 278 and 435 KiB, kept a 4 MiB segment for every
//! buffer ever made, and the process ran out of memory with one or two alive.
//! Measured with the same frames on 0.2.1: freed by another thread, frame 1023 was
//! refused with 4.0 GiB committed; freed by their own thread they were reused.
//! Uses the public API only, so that the builds users get run it too.
#![cfg(all(feature = "alloc-global", not(miri), not(loom), not(kani)))]

use std::alloc::{GlobalAlloc, Layout};
use std::sync::mpsc::sync_channel;
use std::sync::{Mutex, MutexGuard, PoisonError};

use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

static A: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

/// The counters belong to the process.
static SERIAL: Mutex<()> = Mutex::new(());

const FRAMES: usize = 2000;
/// The 256 places of the Large cache, live blocks and small segments; far below
/// `FRAMES`. With `exact-span-large` a cached span cannot serve a larger frame,
/// so many small ones stay cached; `MOST_COMMITTED` limits their bytes.
const MOST_SEGMENTS: u64 = 300;
/// What a cache may keep by default, twice.
const MOST_COMMITTED: u64 = 512 << 20;

/// Grows over the session and differs from frame to frame.
fn frame(at: usize) -> Layout {
    let size = 278_000 + at * (167_000 / FRAMES) + at * 7919 % 4096;
    Layout::from_size_align(size, 4).unwrap()
}

fn fill(at: usize) -> usize {
    let layout = frame(at);
    // SAFETY: nonzero size.
    let p = unsafe { A.alloc(layout) };
    assert!(!p.is_null(), "frame {at}: refused");
    // SAFETY: a live block of this size.
    unsafe { p.write_bytes(at as u8, layout.size()) };
    p.expose_provenance()
}

fn check_and_free(at: usize, address: usize) {
    let layout = frame(at);
    let p = std::ptr::with_exposed_provenance_mut::<u8>(address);
    // SAFETY: the live block of frame `at`, freed once with its layout.
    unsafe {
        assert_eq!(
            (p.read(), p.add(layout.size() - 1).read()),
            (at as u8, at as u8)
        );
        A.dealloc(p, layout);
    }
}

struct Footprint {
    segments: u64,
    committed: Option<u64>,
    _serial: MutexGuard<'static, ()>,
}

fn segments() -> u64 {
    let stats = A.stats();
    stats.segments_reserved_total - stats.segments_released_total
}

impl Footprint {
    fn start() -> Self {
        let _serial = SERIAL.lock().unwrap_or_else(PoisonError::into_inner);
        Self {
            segments: segments(),
            committed: proc_memstat::snapshot().commit_charge,
            _serial,
        }
    }

    fn assert_bounded(&self, at: usize) {
        let more = segments().saturating_sub(self.segments);
        assert!(more <= MOST_SEGMENTS, "frame {at}: {more} more segments");
    }

    fn finish(self) {
        self.assert_bounded(FRAMES);
        if let (Some(before), Some(now)) = (self.committed, proc_memstat::snapshot().commit_charge)
        {
            let more = now.saturating_sub(before);
            assert!(more <= MOST_COMMITTED, "{more} more bytes committed");
        }
    }
}

#[test]
fn frames_freed_by_their_own_thread() {
    let footprint = Footprint::start();
    for at in 0..FRAMES {
        check_and_free(at, fill(at));
        footprint.assert_bounded(at);
    }
    footprint.finish();
}

#[test]
fn the_next_frame_is_made_before_the_last_one_is_freed() {
    let footprint = Footprint::start();
    let mut last = fill(0);
    for at in 1..FRAMES {
        let next = fill(at);
        check_and_free(at - 1, last);
        last = next;
        footprint.assert_bounded(at);
    }
    check_and_free(FRAMES - 1, last);
    footprint.finish();
}

/// The frame goes to a render thread, which frees it.
#[test]
fn frames_freed_by_another_thread() {
    let footprint = Footprint::start();
    let (send, receive) = sync_channel::<(usize, usize)>(0);
    std::thread::scope(|s| {
        s.spawn(move || {
            for (at, address) in receive {
                check_and_free(at, address);
            }
        });
        for at in 0..FRAMES {
            send.send((at, fill(at))).unwrap();
            footprint.assert_bounded(at);
        }
        drop(send);
    });
    footprint.finish();
}
