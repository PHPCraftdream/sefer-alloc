//! Task #651: a damaged Large header ends the process on free, before the
//! mapping is cached or given back to the OS. Valid blocks of every shape pass.
//!
//! Red without the fix: the child frees the damaged block and exits normally.
#![cfg(all(
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals",
    any(unix, windows),
    not(miri)
))]

#[path = "support/child_process.rs"]
mod child_process;

use std::alloc::Layout;

use sefer_alloc::registry::{bootstrap, HeapRegistry};
use sefer_alloc::CachedPayloadDecommit;

const CHILD: &str = "SEFER_651_CHILD";
const NAME: &str = "a_damaged_large_header_ends_the_process_on_free";

/// Free a Large block after damaging one geometry field of its header.
fn free_damaged(field: &str) {
    let _ = bootstrap::ensure();
    let mut lease = HeapRegistry::dbg_claim_lease(CachedPayloadDecommit::Keep).expect("claim");
    let heap = lease.core();
    let layout = Layout::from_size_align(8 << 20, 16).unwrap();
    let ptr = heap.alloc(layout);
    assert!(!ptr.is_null());
    // SAFETY: a live block of this heap.
    let (reservation, len, base) = unsafe { heap.dbg_reservation_for_test(ptr) }.expect("owned");
    // The header starts at `base` (the block's own mapping, same provenance).
    let words = ptr.wrapping_sub(ptr.addr() - base).cast::<usize>();
    // SAFETY: the header page is mapped and word-aligned.
    let at = (2..40)
        .find(|&i| unsafe { words.add(i).read() == reservation && words.add(i + 1).read() == len })
        .expect("reservation and length in the header");
    let (index, value) = match field {
        "none" => (at, reservation),
        "reservation" => (at, reservation.wrapping_sub(1 << 30)),
        "len_long" => (at + 1, len * 16),
        "len_short" => (at + 1, len / 2),
        "span_usable" => (at - 1, len * 16),
        "payload_offset" => (at - 2, ptr.addr() - base + 4096),
        other => panic!("unknown field {other}"),
    };
    // SAFETY: as above; a deliberate damage of one header word.
    unsafe { words.add(index).write(value) };
    // SAFETY: the live block under its layout, freed once.
    unsafe { heap.dealloc(ptr, layout) };
    // With misuse checks a moved payload looks like an interior pointer: the
    // free is rejected and the block stays registered.
    if field == "payload_offset" && cfg!(feature = "misuse-checks") {
        // SAFETY: a rejected free leaves the block live and mapped.
        let kept = unsafe { heap.dbg_reservation_for_test(ptr) };
        assert!(kept.is_some(), "the block was released");
    }
}

#[test]
fn a_damaged_large_header_ends_the_process_on_free() {
    if let Ok(field) = std::env::var(CHILD) {
        free_damaged(&field);
        return;
    }
    let run = |field: &str| {
        child_process::child_process()
            .args(["--exact", NAME, "--nocapture"])
            .env(CHILD, field)
            .output()
            .unwrap()
    };
    // The harness itself is sound: an untouched header frees.
    let control = run("none");
    assert!(control.status.success(), "{control:?}");
    for field in [
        "reservation",
        "len_long",
        "len_short",
        "span_usable",
        "payload_offset",
    ] {
        let out = run(field);
        let text = String::from_utf8_lossy(&out.stderr);
        let moved_payload = field == "payload_offset";
        if moved_payload && cfg!(feature = "misuse-checks") {
            assert!(out.status.success(), "{field}: {text}");
            continue;
        }
        assert!(!out.status.success(), "{field}: the free was accepted");
        // Debug builds stop at the interior-pointer check first.
        let expected = if moved_payload && cfg!(debug_assertions) {
            "rejected a Large free of an interior pointer"
        } else {
            "large: corrupted block header"
        };
        assert!(text.contains(expected), "{field}: {text}");
    }
}

#[test]
fn valid_large_blocks_of_every_shape_are_freed() {
    let _ = bootstrap::ensure();
    let mut lease = HeapRegistry::dbg_claim_lease(CachedPayloadDecommit::Keep).expect("claim");
    let heap = lease.core();
    let shapes = [
        (300 << 10, 16),
        (1 << 20, 4096),
        (5 << 20, 16),
        (8 << 20, 64 << 10),
        (64 << 10, 4 << 20),
        (5 << 20, 4 << 20),
        (64 << 10, 16 << 20),
    ];
    // The second round is served from the cache where the build has one.
    for _ in 0..2 {
        for (size, align) in shapes {
            let layout = Layout::from_size_align(size, align).unwrap();
            let ptr = heap.alloc(layout);
            assert!(!ptr.is_null(), "{size}/{align}");
            assert!(ptr.addr().is_multiple_of(align));
            // SAFETY: a live block of `layout`, freed once.
            unsafe { heap.dealloc(ptr, layout) };
        }
    }
    // Grown in place or moved, several times, then freed.
    let mut layout = Layout::from_size_align(5 << 20, 16).unwrap();
    let mut ptr = heap.alloc(layout);
    assert!(!ptr.is_null());
    for size in [(5 << 20) + 4096, 7 << 20, 12 << 20, 30 << 20] {
        // SAFETY: a live block of `layout`.
        ptr = unsafe { heap.realloc(ptr, layout, size) };
        assert!(!ptr.is_null());
        layout = Layout::from_size_align(size, 16).unwrap();
    }
    // SAFETY: the live block under its current layout, freed once.
    unsafe { heap.dealloc(ptr, layout) };
}
