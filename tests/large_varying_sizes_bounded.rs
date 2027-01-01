//! Issue 1: one short-lived buffer per frame, each of another size between 278
//! and 435 KiB. In 0.2.1 a frame freed by another thread was never given back:
//! the 1024th was refused with 4 GiB committed.
#![cfg(feature = "alloc-global")]
#![cfg(feature = "alloc-xthread")]

use std::alloc::{GlobalAlloc, Layout};
use std::sync::mpsc::sync_channel;

use sefer_alloc::SeferAlloc;

static A: SeferAlloc = SeferAlloc::new();

/// More than the segments one heap can hold.
const FRAMES: usize = 2000;

fn frame(at: usize) -> Layout {
    let size = 278_000 + at * (167_000 / FRAMES) + at * 7919 % 4096;
    Layout::from_size_align(size, 4).unwrap()
}

fn fill(at: usize) -> usize {
    // SAFETY: nonzero size.
    let p = unsafe { A.alloc(frame(at)) };
    assert!(!p.is_null(), "frame {at}: refused");
    // SAFETY: a live block of this size.
    unsafe { p.write_bytes(at as u8, frame(at).size()) };
    p as usize
}

fn check_and_free(at: usize, address: usize) {
    let p = address as *mut u8;
    // SAFETY: the live block of frame `at`, freed once with its layout.
    unsafe {
        let ends = (p.read(), p.add(frame(at).size() - 1).read());
        assert_eq!(ends, (at as u8, at as u8));
        A.dealloc(p, frame(at));
    }
}

#[test]
fn frames_freed_by_their_own_thread() {
    for at in 0..FRAMES {
        check_and_free(at, fill(at));
    }
}

#[test]
fn frames_freed_by_another_thread() {
    let (send, receive) = sync_channel::<(usize, usize)>(0);
    std::thread::scope(|s| {
        s.spawn(move || {
            for (at, address) in receive {
                check_and_free(at, address);
            }
        });
        for at in 0..FRAMES {
            send.send((at, fill(at))).unwrap();
        }
        drop(send);
    });
}
