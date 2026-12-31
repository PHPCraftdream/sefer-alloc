//! Refused memory: `AllocError`, and the old block stays valid and owned.
//! `refusal-test` turns on the allocator's `internals` hook that refuses
//! reservations; the counter is process-wide, so this file has one test.
#![deny(unsafe_code)]
#![cfg(feature = "refusal-test")]

use std::alloc::{AllocError, Allocator, Layout};
use std::ptr::NonNull;

use sefer_alloc::AllocCore;
use sefer_alloc_api::SeferAllocator;

const MIB: usize = 1 << 20;

/// Runs `f` while every reservation of the process is refused.
fn refused<R>(f: impl FnOnce() -> R) -> R {
    AllocCore::dbg_refuse_next_reserves(u32::MAX);
    let r = f();
    AllocCore::dbg_refuse_next_reserves(0);
    r
}

fn layout(size: usize, align: usize) -> Layout {
    Layout::from_size_align(size, align).unwrap()
}

#[test]
#[allow(unsafe_code)]
fn a_refusal_is_an_error_and_keeps_the_old_block() {
    let a = SeferAllocator::new();
    let large = layout(64 * MIB, 16);
    assert_eq!(refused(|| a.allocate(large)), Err(AllocError));
    assert_eq!(refused(|| a.allocate_zeroed(large)), Err(AllocError));

    type Resize = unsafe fn(
        &SeferAllocator,
        NonNull<u8>,
        Layout,
        Layout,
    ) -> Result<NonNull<[u8]>, AllocError>;
    // A shrink at an unchanged alignment stays in place and cannot be refused.
    let cases: [(&str, Resize, Layout, Layout); 5] = [
        ("grow", SeferAllocator::grow, layout(MIB, 16), large),
        (
            "grow, aligned",
            SeferAllocator::grow,
            layout(MIB, 16),
            layout(64 * MIB, 4096),
        ),
        (
            "grow_zeroed",
            SeferAllocator::grow_zeroed,
            layout(MIB, 16),
            large,
        ),
        (
            "grow_zeroed, aligned",
            SeferAllocator::grow_zeroed,
            layout(MIB, 16),
            layout(64 * MIB, 4096),
        ),
        (
            "shrink, aligned",
            SeferAllocator::shrink,
            layout(48 * MIB, 16),
            layout(32 * MIB, 4096),
        ),
    ];
    for (name, resize, old, new) in cases {
        let p = a.allocate(old).unwrap().cast::<u8>();
        // SAFETY: a live block of `old.size()` bytes.
        unsafe { p.write_bytes(0xA5, old.size()) };
        // SAFETY: a live block with its layout; the sizes fit the operation.
        let r = refused(|| unsafe { resize(&a, p, old, new) });
        assert_eq!(r, Err(AllocError), "{name}");
        // SAFETY: the refused resize left the block with its owner.
        let kept = unsafe { std::slice::from_raw_parts(p.as_ptr(), old.size()) };
        assert!(kept.iter().all(|&b| b == 0xA5), "{name}: contents");
        // SAFETY: as above; the same request now succeeds and consumes it.
        let q = unsafe { resize(&a, p, old, new) }.expect(name).cast::<u8>();
        let n = old.size().min(new.size());
        // SAFETY: a live block of `new.size()` bytes.
        let moved = unsafe { std::slice::from_raw_parts(q.as_ptr(), n) };
        assert!(moved.iter().all(|&b| b == 0xA5), "{name}: prefix");
        if name.starts_with("grow_zeroed") {
            // SAFETY: `grow_zeroed` initialised all `new.size()` bytes.
            let all = unsafe { std::slice::from_raw_parts(q.as_ptr(), new.size()) };
            assert!(all[n..].iter().all(|&b| b == 0), "{name}: tail");
        }
        // SAFETY: live block, its layout, freed once.
        unsafe { a.deallocate(q, new) };
    }
}
