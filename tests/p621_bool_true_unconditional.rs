#![cfg(all(
    feature = "carve-first",
    feature = "bench-internals",
    feature = "alloc-global",
    feature = "internals"
))]

//! S0 (P621) bool-compat pin: a legacy bool `carve_first(true)` publication
//! settles the process mode to `Some(CarveFirstMode::Unconditional)` — the
//! bool path is a FIRST-CLASS publisher (not just an Off-shaped projection).
//!
//! ONE `#[test]` per file: the mode cell is process-global and
//! first-config-wins, so this file must stay the ONLY settle in its test
//! process (separate binary, separate process).

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{CarveFirstMode, SeferAlloc, SeferConfig};

#[test]
fn p621_bool_true_settles_unconditional() {
    // Fresh process: nothing published yet.
    assert_eq!(
        SeferAlloc::dbg_carve_first_mode_readback(),
        None,
        "fresh process must start unset"
    );

    let uncond = SeferAlloc::with_sefer_config(
        SeferConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).carve_first(true),
    );
    let h = std::thread::spawn(move || {
        let layout = Layout::from_size_align(64, 8).unwrap();
        // SAFETY: `SeferAlloc` is a sound `GlobalAlloc` face.
        let p = unsafe { uncond.alloc(layout) };
        assert!(!p.is_null(), "cold-bind allocation must succeed");
        // SAFETY: freed with exactly the allocation layout.
        unsafe { uncond.dealloc(p, layout) };
    });
    h.join().expect("bind thread must not panic");

    assert_eq!(
        SeferAlloc::dbg_carve_first_mode_readback(),
        Some(CarveFirstMode::Unconditional),
        "the legacy bool(true) publication must settle the process mode to \
         Unconditional (bool -> mode projection is first-class)"
    );
}
