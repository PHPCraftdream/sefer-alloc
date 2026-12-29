//! `windows-large-spans`: a Large span is the request rounded up to an eighth
//! of its power of two (twice the request for a `realloc` destination), never
//! above the 4 MiB rounding. The rounding tests run on every target.
#![cfg(all(
    feature = "alloc-core",
    feature = "windows-large-spans",
    feature = "internals",
    feature = "bench-internals"
))]

use proptest::prelude::*;
use sefer_alloc::{AllocCore, SegmentLayout};

const KIB: usize = 1024;
const SEGMENT: usize = SegmentLayout::SEGMENT;

fn span(needed: usize, realloc_move: bool) -> usize {
    AllocCore::dbg_windows_large_span(needed, realloc_move).expect("span")
}

/// Mutants: the 4 MiB rounding restored; the 64 KiB floor removed (274 KiB);
/// the cap at today's span removed (96 MiB, and the moves past it); the realloc
/// room removed or applied to a plain `alloc`.
#[test]
fn span_table() {
    // (needed, span of an alloc, span of a realloc destination), KiB.
    for (needed, alloc, moved) in [
        (274, 320, 576),
        (1028, 1152, 2304),
        (3076, 3328, 4096),
        (4100, 4608, 8192),
        (36 * 1024 + 4, 40 * 1024, 40 * 1024),
        (96 * 1024 + 4, 100 * 1024, 100 * 1024),
    ] {
        assert_eq!(span(needed * KIB, false), alloc * KIB, "alloc {needed}");
        assert_eq!(span(needed * KIB, true), moved * KIB, "move {needed}");
    }
    assert_eq!(AllocCore::dbg_windows_large_span(usize::MAX, false), None);
    assert_eq!(AllocCore::dbg_windows_large_span(usize::MAX, true), None);
}

proptest! {
    #![proptest_config(ProptestConfig::with_cases(64))]

    /// Mutants: the 4 MiB rounding restored (waste bound); the 64 KiB floor
    /// removed (multiple); the cap removed (today); the room removed.
    #[test]
    fn span_bounds(needed in 1usize..(1 << 30)) {
        let today = needed.next_multiple_of(SEGMENT);
        let alloc = span(needed, false);
        let moved = span(needed, true);
        for s in [alloc, moved] {
            prop_assert!(s >= needed && s <= today);
            prop_assert_eq!(s % (64 * KIB), 0);
        }
        prop_assert!(alloc < needed + (needed / 8).max(64 * KIB));
        prop_assert!(moved >= alloc && moved >= (2 * needed).min(today));
    }
}

#[cfg(all(
    windows,
    target_pointer_width = "64",
    not(miri),
    not(feature = "exact-span-large"),
    not(feature = "numa-aware"),
    not(feature = "medium-classes")
))]
mod native {
    use super::*;
    use core::alloc::Layout;
    use std::sync::{Mutex, MutexGuard};

    /// Commit charge and reservation counters are process-wide.
    static SERIAL: Mutex<()> = Mutex::new(());

    fn serial() -> MutexGuard<'static, ()> {
        SERIAL.lock().unwrap_or_else(|p| p.into_inner())
    }

    #[repr(C)]
    struct MemoryBasicInformation {
        base_address: usize,
        allocation_base: usize,
        allocation_protect: u32,
        partition_id: u16,
        region_size: usize,
        state: u32,
        protect: u32,
        kind: u32,
    }

    extern "system" {
        fn VirtualQuery(address: usize, info: *mut MemoryBasicInformation, len: usize) -> usize;
    }

    fn layout(bytes: usize) -> Layout {
        Layout::from_size_align(bytes, 16).expect("layout")
    }

    fn core() -> AllocCore {
        AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("core")
    }

    fn base_of(p: *mut u8) -> usize {
        p.addr() & !(SEGMENT - 1)
    }

    /// Mutants: the lazy or two-call constructor used; the span rounded up to
    /// 4 MiB at reservation (`Segment::reserve` kept).
    #[test]
    fn large_span_is_one_exact_region() {
        let _serial = serial();
        let mut ac = core();
        let size = 300 * KIB;
        let pairs = aligned_vmem::windows_reserve_commit_two_call_pairs();
        let p = ac.alloc(layout(size));
        assert!(!p.is_null());
        assert_eq!(aligned_vmem::windows_reserve_commit_two_call_pairs(), pairs);
        let usable = ac.dbg_span_usable_of(p);
        assert_eq!(usable, span(p.addr() - base_of(p) + size, false));
        assert!(usable < SEGMENT);
        // SAFETY: zeroed is a valid value of this plain struct.
        let mut info: MemoryBasicInformation = unsafe { core::mem::zeroed() };
        // SAFETY: `info` is a writable struct of the length passed.
        let got = unsafe { VirtualQuery(base_of(p), &mut info, size_of_val(&info)) };
        assert_ne!(got, 0);
        assert_eq!(info.allocation_base, base_of(p));
        assert_eq!(info.region_size, usable);
        // SAFETY: live block of this core and layout, freed once.
        unsafe { ac.dealloc(p, layout(size)) };
    }

    /// Mutant: the 4 MiB rounding restored (64 blocks then commit 256 MiB).
    #[test]
    fn live_large_blocks_commit_their_span_only() {
        let _serial = serial();
        let mut ac = core();
        // Keep this in Large for align=16 in both the base (~253 KiB) and
        // production-max (1 MiB medium classes, align > 16 only) configurations.
        let size = 260 * KIB;
        assert_eq!(SegmentLayout::class_for(size, 16), None);
        let commit = || {
            proc_memstat::try_snapshot()
                .expect("snapshot")
                .commit_charge
                .expect("commit charge")
        };
        let before = commit();
        let blocks: Vec<*mut u8> = (0..64).map(|_| ac.alloc(layout(size))).collect();
        let grown = commit().saturating_sub(before);
        for &p in &blocks {
            assert!(!p.is_null());
            assert_eq!(ac.dbg_span_usable_of(p), 320 * KIB);
        }
        assert!(grown < 64 * 1024 * KIB as u64, "committed {grown}");
        for p in blocks {
            // SAFETY: live block of this core and layout, freed once.
            unsafe { ac.dealloc(p, layout(size)) };
        }
    }

    /// Mutants: the origin ignored (4 moves, not 3); the cap removed (the
    /// 4 MiB step then spans more than today).
    #[test]
    fn doubling_chain_moves_three_times() {
        let _serial = serial();
        let mut ac = core();
        let mut size = 512 * KIB;
        let mut p = ac.alloc(layout(size));
        assert!(!p.is_null());
        assert_eq!(ac.dbg_span_usable_of(p), 576 * KIB);
        let mut moves = 0;
        for usable in [2304, 2304, 8 * 1024, 12 * 1024] {
            // SAFETY: `p` is a live block of `size` bytes.
            unsafe { p.write_bytes(0xA5, size) };
            // SAFETY: live block of this core; the old pointer is not used again.
            let q = unsafe { ac.realloc(p, layout(size), 2 * size) };
            assert!(!q.is_null());
            moves += usize::from(q != p);
            // SAFETY: `q` holds at least the `size` old bytes.
            let old = unsafe { core::slice::from_raw_parts(q, size) };
            assert!(old.iter().all(|&b| b == 0xA5), "contents at {size}");
            p = q;
            size *= 2;
            assert_eq!(ac.dbg_span_usable_of(p), usable * KIB, "at {size}");
            assert!(usable * KIB <= (p.addr() - base_of(p) + size).next_multiple_of(SEGMENT));
        }
        assert_eq!(moves, 3);
        // SAFETY: live block of this core and layout, freed once.
        unsafe { ac.dealloc(p, layout(size)) };
    }
}
