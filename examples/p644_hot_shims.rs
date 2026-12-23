//! P644 S0 (measurement only, built for disassembly, not for running): the
//! judge's `a_alloc` / `a_dealloc` dispatch over every arm, so its hit path is
//! not readable there. These are the same calls for one arm each.

use std::alloc::{GlobalAlloc, Layout};
use std::hint::black_box;

static SEFER: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
static MI: mimalloc::MiMalloc = mimalloc::MiMalloc;

#[inline(never)]
fn p644_sefer_alloc(layout: Layout) -> *mut u8 {
    // SAFETY: the caller passes a nonzero-size layout.
    unsafe { SEFER.alloc(layout) }
}

#[inline(never)]
fn p644_sefer_free(ptr: *mut u8, layout: Layout) {
    // SAFETY: `ptr` came from `p644_sefer_alloc` with `layout`, freed once.
    unsafe { SEFER.dealloc(ptr, layout) }
}

#[inline(never)]
fn p644_mi_alloc(layout: Layout) -> *mut u8 {
    // SAFETY: the caller passes a nonzero-size layout.
    unsafe { MI.alloc(layout) }
}

#[inline(never)]
fn p644_mi_free(ptr: *mut u8, layout: Layout) {
    // SAFETY: `ptr` came from `p644_mi_alloc` with `layout`, freed once.
    unsafe { MI.dealloc(ptr, layout) }
}

fn main() {
    let size = black_box(std::env::args().count() * 16);
    let layout = Layout::from_size_align(size, 8).expect("layout");
    let p = black_box(p644_sefer_alloc(black_box(layout)));
    assert!(!p.is_null());
    p644_sefer_free(p, black_box(layout));
    let p = black_box(p644_mi_alloc(black_box(layout)));
    assert!(!p.is_null());
    p644_mi_free(p, black_box(layout));
}
