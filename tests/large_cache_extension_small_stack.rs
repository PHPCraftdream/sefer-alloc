//! Task #610: the extension of the Large cache (about 16 KiB) is built in its
//! own mapping, not on the stack of the thread that frees the ninth span.
//!
//! Red without the fix in a debug build, where the value was copied through the
//! stack (48 KiB overflow on Linux and 64 KiB on Windows, probe run 51558896772).
//! Release builds were not affected: 8 KiB were enough before, too. Own binary:
//! the overflow ends the process.
#![cfg(all(
    feature = "large-cache-adaptive",
    feature = "internals",
    debug_assertions,
    not(miri)
))]

use std::alloc::Layout;

use sefer_alloc::{AllocCore, CachedPayloadDecommit};

const MIB: usize = 1 << 20;
/// Room for the free path itself (8 KiB are enough), not for the extension.
const STACK: usize = 32 * 1024;

#[test]
fn the_ninth_cached_span_needs_no_large_stack() {
    let layout = Layout::from_size_align(5 * MIB, 16).unwrap();
    let mut core = AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial");
    let blocks: Vec<usize> = (0..12).map(|_| core.alloc(layout) as usize).collect();
    assert!(blocks.iter().all(|&p| p != 0));
    let address = &raw mut core as usize;
    std::thread::Builder::new()
        .stack_size(STACK)
        .spawn(move || {
            // SAFETY: the main thread only waits; the core has one user.
            let core = unsafe { &mut *(address as *mut AllocCore) };
            for p in blocks {
                // SAFETY: a live block of `layout`, freed once.
                unsafe { core.dealloc(p as *mut u8, layout) };
            }
        })
        .unwrap()
        .join()
        .unwrap();
    assert!(
        core.dbg_large_cache_used() > 8 * 5 * MIB,
        "the ninth span is cached"
    );
}
