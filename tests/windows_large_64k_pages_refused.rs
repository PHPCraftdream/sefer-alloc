//! `windows-large-64k-pages`: a refused 64 KiB call falls back to the plain
//! path. Own binary: the refusal is permanent for the process.
#![cfg(all(
    windows,
    target_pointer_width = "64",
    feature = "alloc-global",
    feature = "windows-large-64k-pages",
    feature = "internals",
    feature = "bench-internals",
    feature = "lazy-commit-fault-injection",
    not(miri),
    not(any(
        feature = "numa-aware",
        feature = "exact-span-large",
        feature = "large-reserved-capacity"
    ))
))]

use std::alloc::Layout;

use aligned_vmem::fault_injection::arm_refuse_next_64k_pages;
use sefer_alloc::{AllocCore, CachedPayloadDecommit};

const BLOCK: usize = 5 << 19;

/// Mutants: a refusal fails the allocation; it is counted as a wide mapping.
#[test]
fn a_refused_call_falls_back_and_counts_nothing() {
    arm_refuse_next_64k_pages(1);
    let mut core = AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial");
    let layout = Layout::from_size_align(BLOCK, 16).expect("layout");
    for i in 0..5 {
        let p = core.alloc(layout);
        assert!(!p.is_null(), "block {i}");
        // SAFETY: a live block of `BLOCK` bytes.
        unsafe { p.write_bytes(0xA5, BLOCK) };
    }
    let g = core.dbg_dense_large_gate();
    assert!(g.open && g.advised_bytes == 0, "{g:?}");
    assert_eq!(AllocCore::dbg_windows_64k_large_reservations(), 0);
}
