//! AS-1: the own-thread small free fast lane accepts exactly what the chain's
//! guard accepts. Oracle: the magazine is LIFO, so an accepted free hands the
//! same block to the next allocation of its layout, and a rejected free must
//! not. Each case below is a free the lane has to hand back to the chain;
//! skipping the matching check in the lane would push the block and make it
//! re-issuable, which the oracle catches.
#![cfg(all(feature = "alloc-global", feature = "fastbin"))]
#![cfg_attr(not(feature = "misuse-checks"), allow(unused_imports, dead_code))]

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{SeferAlloc, SegmentLayout};

static A: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

const SEGMENT: usize = 4 * 1024 * 1024;

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 8).unwrap()
}

/// Allocate a block of `size` and a neighbour, so the block is not the
/// magazine's only entry; returns the block.
fn fresh(size: usize) -> *mut u8 {
    // SAFETY: nonzero size.
    let p = unsafe { A.alloc(layout(size)) };
    assert!(!p.is_null());
    p
}

/// The next allocation of `size` returns `p` iff `p` is on top of the magazine.
fn reissued(p: *mut u8, size: usize) -> bool {
    // SAFETY: nonzero size; the block is freed again before return.
    let q = unsafe { A.alloc(layout(size)) };
    let hit = q == p;
    // SAFETY: q was just allocated with this layout.
    unsafe { A.dealloc(q, layout(size)) };
    hit
}

#[test]
fn accepted_free_is_reissued() {
    let p = fresh(32);
    // SAFETY: p is live with this layout.
    unsafe { A.dealloc(p, layout(32)) };
    assert!(
        reissued(p, 32),
        "an accepted free must reach the magazine top"
    );
}

#[cfg(feature = "misuse-checks")]
#[test]
fn double_free_is_rejected() {
    let p = fresh(48);
    let keep = fresh(48);
    // SAFETY: first free is valid; the second is the double free under test.
    unsafe {
        A.dealloc(p, layout(48));
        A.dealloc(p, layout(48));
    }
    // SAFETY: nonzero size.
    let (a, b) = unsafe { (A.alloc(layout(48)), A.alloc(layout(48))) };
    assert_ne!(
        a, b,
        "a double free must not put the block in the magazine twice"
    );
    // SAFETY: all live with this layout.
    unsafe {
        A.dealloc(a, layout(48));
        A.dealloc(b, layout(48));
        A.dealloc(keep, layout(48));
    }
}

#[cfg(feature = "misuse-checks")]
#[test]
fn interior_and_misaligned_frees_are_rejected() {
    let p = fresh(64);
    // SAFETY: deliberately invalid frees of an interior granule and a
    // misaligned address inside a live block; the allocator must ignore them.
    unsafe {
        A.dealloc(p.add(16), layout(16));
        A.dealloc(p.add(8), layout(64));
    }
    assert!(
        !reissued(p.wrapping_add(16), 16),
        "interior granule must not be issued"
    );
    assert!(
        !reissued(p.wrapping_add(8), 64),
        "misaligned pointer must not be issued"
    );
    // SAFETY: p is still live.
    unsafe { A.dealloc(p, layout(64)) };
    assert!(reissued(p, 64));
}

#[cfg(feature = "misuse-checks")]
#[test]
fn wrong_layout_free_is_rejected() {
    let p = fresh(16);
    // SAFETY: deliberate wrong-layout free (class of 256 B for a 16 B block).
    unsafe { A.dealloc(p, layout(256)) };
    assert!(
        !reissued(p, 256),
        "wrong-class free must not reach the 256 B magazine"
    );
    assert!(!reissued(p, 16), "the block is still live in its own class");
    // SAFETY: p is still live with its real layout.
    unsafe { A.dealloc(p, layout(16)) };
    assert!(reissued(p, 16));
}

#[cfg(feature = "misuse-checks")]
#[test]
fn free_just_past_small_max_is_rejected() {
    // `size` in (SMALL_MAX, SMALL_MAX + MIN_BLOCK] maps to the last SIZE2CLASS
    // bucket, which `class_for` treats as out of the small range.
    // The last class parks one block, so its magazine must start empty: the
    // memo is primed by 16 B frees in the same segment, not by a neighbour of
    // the same class. The memo arms on the second lookup of a segment (the
    // first only fills `own_cache`), so two frees precede the one under test.
    let small = SegmentLayout::SMALL_MAX;
    let p = fresh(small);
    let s = [fresh(16), fresh(16)];
    for q in s {
        assert_eq!(p as usize & !(SEGMENT - 1), q as usize & !(SEGMENT - 1));
        // SAFETY: q is live with this layout.
        unsafe { A.dealloc(q, layout(16)) };
    }
    // SAFETY: deliberate wrong-layout free of a live block.
    unsafe { A.dealloc(p, layout(small + 1)) };
    assert!(
        !reissued(p, small),
        "a free larger than SMALL_MAX must not reach the small magazine"
    );
    // SAFETY: p is still live with its real layout.
    unsafe { A.dealloc(p, layout(small)) };
}

#[cfg(feature = "misuse-checks")]
#[test]
fn metadata_and_uncarved_frees_are_rejected() {
    let p = fresh(16);
    let base = (p as usize & !(SEGMENT - 1)) as *mut u8;
    // SAFETY: deliberately invalid frees of a metadata offset and of an
    // offset far past the carved region in the same (memo-hit) segment.
    unsafe {
        A.dealloc(base.wrapping_add(0x1000), layout(16));
        A.dealloc(base.wrapping_add(SEGMENT - 4096), layout(16));
    }
    assert!(!reissued(base.wrapping_add(0x1000), 16));
    assert!(!reissued(base.wrapping_add(SEGMENT - 4096), 16));
    // SAFETY: p is still live.
    unsafe { A.dealloc(p, layout(16)) };
    assert!(reissued(p, 16));
}

#[test]
fn large_and_overaligned_frees_remain_usable() {
    let big = Layout::from_size_align(1 << 20, 8).unwrap();
    let wide = Layout::from_size_align(64, 64).unwrap();
    // SAFETY: nonzero sizes; each block is freed once with its layout.
    unsafe {
        let l = A.alloc(big);
        let w = A.alloc(wide);
        assert!(!l.is_null() && !w.is_null());
        A.dealloc(l, big);
        A.dealloc(w, wide);
        let w2 = A.alloc(wide);
        assert!(!w2.is_null());
        A.dealloc(w2, wide);
    }
}

/// Mutant: the over-aligned lane must reject a second free of the same block.
/// Debug-only checks abort through `StateByte::shadow_reject`; with
/// `misuse-checks` the same rejection is a non-aborting no-op.
#[cfg(all(any(debug_assertions, feature = "misuse-checks"), not(miri)))]
#[test]
fn task723_mutant_overaligned_double_free_is_rejected() {
    const CHILD: &str = "TASK723_OVERALIGNED_DOUBLE_FREE_CHILD";
    const DIAGNOSTIC: &str =
        "sefer-alloc: misuse check rejected a free in safe mode (small_free_guard)\n";

    if cfg!(feature = "misuse-checks") || std::env::var_os(CHILD).is_some() {
        over_aligned_double_free_child();
        return;
    }

    let exe = std::env::current_exe().expect("test executable");
    // A cross build starts its child through the runner of the target, as
    // `class_run_records_bad_free` does.
    #[cfg(all(target_os = "linux", target_arch = "aarch64"))]
    let mut command =
        if let Ok(runner) = std::env::var("CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_RUNNER") {
            let mut words = runner.split_ascii_whitespace();
            let program = words.next().expect("nonempty aarch64 target runner");
            let mut command = std::process::Command::new(program);
            command.args(words).arg(&exe);
            command
        } else {
            std::process::Command::new(&exe)
        };
    #[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
    let mut command = std::process::Command::new(&exe);
    let output = command
        .args([
            "--exact",
            "task723_mutant_overaligned_double_free_is_rejected",
            "--nocapture",
        ])
        .env(CHILD, "1")
        .output()
        .expect("spawn over-aligned double-free child");
    let stdout = String::from_utf8_lossy(&output.stdout);
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        stdout.contains("ARMED"),
        "child did not reach double free: {stdout} {stderr}"
    );
    assert!(
        !output.status.success(),
        "debug-only double free did not abort: {stdout} {stderr}"
    );
    assert_ne!(
        output.status.code(),
        Some(101),
        "child panicked instead of aborting: {stderr}"
    );
    assert!(
        stderr.contains(DIAGNOSTIC),
        "missing exact state-byte rejection diagnostic: {stderr}"
    );
    #[cfg(unix)]
    {
        use std::os::unix::process::ExitStatusExt;
        assert_eq!(
            output.status.signal(),
            Some(6),
            "debug-only rejection did not terminate with SIGABRT: {stderr}"
        );
    }
    #[cfg(windows)]
    assert!(
        matches!(output.status.code(), Some(3) | Some(-1073740791)),
        "debug-only rejection did not use an abort status: {stderr}"
    );
}

#[cfg(all(any(debug_assertions, feature = "misuse-checks"), not(miri)))]
fn over_aligned_double_free_child() {
    let actual = Layout::from_size_align(64, 64).unwrap();
    // SAFETY: both allocations use a nonzero layout.
    let p = unsafe { A.alloc(actual) };
    // SAFETY: both allocations use a nonzero layout.
    let keep = unsafe { A.alloc(actual) };
    assert!(!p.is_null() && !keep.is_null());
    assert_eq!(p.addr() & (actual.align() - 1), 0);

    // SAFETY: first free is valid; the second is the deliberate double free.
    unsafe { A.dealloc(p, actual) };
    println!("ARMED");
    std::io::Write::flush(&mut std::io::stdout()).expect("flush child marker");
    // SAFETY: deliberate duplicate free of the same over-aligned allocation.
    unsafe { A.dealloc(p, actual) };

    // SAFETY: each nonzero allocation is checked while live, then freed below.
    let (a, b) = unsafe { (A.alloc(actual), A.alloc(actual)) };
    assert!(!a.is_null() && !b.is_null());
    assert_ne!(
        a, b,
        "double free must not issue an over-aligned block twice"
    );
    assert_eq!(
        usize::from(a == p) + usize::from(b == p),
        1,
        "the one valid free must issue the original block exactly once"
    );
    // SAFETY: a, b, and keep are distinct live blocks with this layout.
    unsafe {
        A.dealloc(a, actual);
        A.dealloc(b, actual);
        A.dealloc(keep, actual);
    }
}
