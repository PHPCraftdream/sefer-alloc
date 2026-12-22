//! P504 (task #444): the opt-in compact small-segment prefix, TARGET arm.
//!
//! This file compiles only when the compact layout is actually selected: the
//! Cargo feature is present AND `misuse-checks`, `hardened`, debug assertions,
//! Miri and Kani are all absent (release profile in CI). Requesting the
//! feature in an incompatible profile selects the fallback full-StateByte
//! layout instead; `p504_compact_prefix_off.rs` asserts that fallback. This
//! file pins the three observable consequences of the actual compact layout:
//!
//! 1. the ordinary-Small payload starts at the safe page/header/table minimum
//!    (8 KiB), not after the 256 KiB per-granule StateByte region;
//! 2. no StateByte record exists, so the state-byte diagnostics answer
//!    "no record" instead of reading payload;
//! 3. alloc/free, the bump/carve path, the per-class refill path and the
//!    decommit/recommit lifecycle still work, the exact decommitted ordinary
//!    segment is recommitted and reissued with writable payload, and every
//!    issued block lies at or above the new payload start.
//!
//! The companion `p504_compact_prefix_off.rs` is the CONTROL/FALLBACK arm: it
//! pins the unchanged 264 KiB default both when the feature is absent and when
//! the feature is present in an incompatible (StateByte-using) configuration.
#![cfg(all(
    feature = "compact-segment-prefix",
    not(any(
        feature = "misuse-checks",
        feature = "hardened",
        debug_assertions,
        miri,
        kani
    )),
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "alloc-global",
    feature = "bench-internals",
    feature = "internals"
))]

use core::alloc::Layout;

use sefer_alloc::{AllocCore, SegmentLayout};

#[path = "support/p504_compact_capacity.rs"]
mod compact_capacity;

/// 4 MiB segments, 16 B granules: `SIDECAR_WORD_BYTES` is `16 B * 64 bits = 1024 B`.
const SIDECAR_WORD_BYTES: usize = 1024;
const SEGMENT: usize = 4 * 1024 * 1024;
/// `align_up(4096 (header) + 1024 (page map) + 2 * 196 (bin tables), 4096)`.
const COMPACT_PAYLOAD_START: usize = 8 * 1024;
/// The default (off) ordinary-Small payload start this feature removes.
const DEFAULT_PAYLOAD_START: usize = 264 * 1024;

// Public segment geometry pins (compile-time; no crate-private StateByte
// API and no local feature predicate re-derivation).
const _: () = assert!(SegmentLayout::SMALL_META_END == COMPACT_PAYLOAD_START);
const _: () = assert!(COMPACT_PAYLOAD_START == 8 * 1024);
const _: () = assert!(DEFAULT_PAYLOAD_START == 264 * 1024);
const _: () = assert!(COMPACT_PAYLOAD_START != DEFAULT_PAYLOAD_START);

fn base_of(p: *mut u8) -> usize {
    p as usize & !(SEGMENT - 1)
}

#[test]
fn payload_start_is_the_compact_minimum() {
    assert_eq!(
        SegmentLayout::SMALL_PAYLOAD_START_WORD * SIDECAR_WORD_BYTES,
        COMPACT_PAYLOAD_START,
        "compact small payload start must be the page/header/table minimum"
    );
    assert_eq!(
        AllocCore::dbg_small_payload_start(),
        SegmentLayout::SMALL_META_END,
        "the existing AllocCore hook must report the public compact geometry"
    );
    assert_eq!(
        AllocCore::dbg_small_payload_start(),
        COMPACT_PAYLOAD_START,
        "the associated payload-start hook must pin the 8 KiB compact layout"
    );
    assert_ne!(
        SegmentLayout::SMALL_META_END,
        DEFAULT_PAYLOAD_START,
        "the compact prefix must differ from the 264 KiB default"
    );
}

#[test]
fn issued_blocks_start_at_or_after_the_compact_payload() {
    let mut ac =
        AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial reservation");
    let layout = Layout::from_size_align(64, 16).unwrap();
    let mut ps = Vec::new();
    for _ in 0..4096 {
        let p = ac.alloc(layout);
        assert!(!p.is_null());
        let off = p as usize - base_of(p);
        assert!(
            off >= COMPACT_PAYLOAD_START,
            "block offset {off:#x} below the compact payload start"
        );
        assert_eq!(off % 16, 0);
        ps.push(p);
    }
    for p in ps {
        // SAFETY: `p` is a live 64 B block issued by `ac`.
        unsafe { ac.dealloc(p, layout) };
    }
}

#[test]
fn state_byte_diagnostics_report_no_record() {
    let mut ac =
        AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial reservation");
    let layout = Layout::from_size_align(64, 16).unwrap();
    let p = ac.alloc(layout);
    assert!(!p.is_null());
    assert_eq!(
        ac.dbg_state_byte_state_for(p),
        None,
        "the compact layout has no StateByte record"
    );
    assert!(
        !ac.dbg_is_free_for(p),
        "no StateByte FREE state can be observed in the compact layout"
    );
    // SAFETY: `p` is a live 64 B block issued by `ac`.
    unsafe { ac.dealloc(p, layout) };
}

#[test]
fn mixed_classes_round_trip_and_reuse() {
    let mut ac =
        AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial reservation");
    let sizes = [16usize, 64, 256, 1024, 4096];
    for &size in &sizes {
        let layout = Layout::from_size_align(size, 8).unwrap();
        let p = ac.alloc(layout);
        assert!(!p.is_null(), "allocation of {size} failed");
        // SAFETY: `p` is a fresh live block of `size` bytes.
        unsafe {
            p.write(0xA5);
            p.add(size - 1).write(0x5A);
            ac.dealloc(p, layout);
        }
        let q = ac.alloc(layout);
        assert_eq!(q, p, "LIFO reuse of {size} B");
        // SAFETY: `q` is a live block of `size` bytes.
        unsafe { ac.dealloc(q, layout) };
    }
}

/// Structural reset-path oracle for the production pure clear-range helper.
/// The helper is also what decommit reset consumes. This proves the legacy
/// unconditional arithmetic would overlap a real payload block and that compact
/// layout selects no clear; it does not make claims about OS-decommit survival.
#[test]
fn compact_reset_clear_range_does_not_target_payload() {
    let payload_start = COMPACT_PAYLOAD_START;
    let old_bump = SEGMENT;
    let state_byte_off = 5512;
    assert_eq!(SegmentLayout::SMALL_META_END, payload_start);
    assert_eq!(
        sefer_alloc_core::alloc_core::state_byte::StateByte::FOOTPRINT,
        0,
        "effective compact geometry must have zero StateByte footprint"
    );
    assert_eq!(payload_start, 8 * 1024);

    // Independently reconstruct the old reset interval before the zero-
    // footprint gate: [state_byte_off + payload_start/16,
    // state_byte_off + old_bump/16). It overlaps the payload in compact
    // geometry; removing that unconditional interval is necessary.
    let old_clear = (
        state_byte_off + (payload_start >> 4),
        state_byte_off + (old_bump >> 4),
    );
    assert!(old_clear.0 < old_bump && payload_start < old_clear.1);

    // Allocate and mark a real payload sentinel, but do not decommit the
    // segment in this structural test. The legacy interval overlaps its
    // segment-relative address; the production range helper must return None.
    let mut allocator =
        AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial reservation");
    let layout = Layout::from_size_align(64, 16).expect("sentinel layout");
    let sentinel = allocator.alloc(layout);
    assert!(!sentinel.is_null(), "payload sentinel allocation failed");
    let sentinel_offset = (sentinel as usize) & (SEGMENT - 1);
    assert!(old_clear.0 <= sentinel_offset && sentinel_offset < old_clear.1);
    // SAFETY: sentinel is a live 64-byte allocation owned by allocator.
    unsafe { sentinel.write(0xA5) };
    let clear = sefer_alloc_core::alloc_core::state_byte::StateByte::clear_range(
        state_byte_off,
        payload_start,
        old_bump,
    );
    assert_eq!(
        clear, None,
        "zero StateByte footprint must skip range clear"
    );
    // The helper selects no range, so the production reset clear cannot touch
    // this live sentinel. No OS decommit is performed or tested here.
    if let Some((start, len)) = clear {
        let clear_end = start + len;
        if start <= sentinel_offset && sentinel_offset < clear_end {
            // SAFETY: sentinel remains live; this models a clear only if the
            // pure production range helper explicitly returned its address.
            unsafe { sentinel.write(0) };
        }
    }
    // SAFETY: no OS decommit occurred; sentinel is still a live allocation.
    assert_eq!(unsafe { sentinel.read() }, 0xA5);
    // SAFETY: release the live sentinel allocation.
    unsafe { allocator.dealloc(sentinel, layout) };
}

/// Drive the retain-decommit lifecycle on an ordinary (non-primordial) Small
/// segment and prove the exact retained segment is recommitted and reissued
/// with writable payload. This lifecycle test does not claim payload bytes
/// survive across the OS decommit.
#[test]
fn retain_decommit_reset_keeps_the_layout_usable() {
    let mut ac =
        AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep).expect("primordial reservation");
    let layout = Layout::from_size_align(64, 16).unwrap();
    // Enough blocks to materialise several ordinary Small segments (each holds
    // roughly 64 K 64 B blocks once the 8 KiB prefix is excluded).
    let mut initial = Vec::new();
    for _ in 0..200_000 {
        let p = ac.alloc(layout);
        assert!(!p.is_null());
        initial.push(p);
    }
    // Pick the segment of the LAST issued allocation. That segment is the
    // current carve target (`small_cur`), so emptying it does not hand it to
    // the pool: `dbg_force_decommit_retain_for` resets it in place, and the
    // very next carve must recommit that exact segment. A non-current empty
    // segment would not be reached by the ordinary free-list discovery path.
    let anchor = *initial
        .last()
        .expect("200_000 allocations must materialise a segment");
    let target = base_of(anchor);
    // SAFETY: `anchor` is a live block issued by `ac`; the hook reads only the
    // segment kind byte at its derived base.
    assert!(
        unsafe { ac.dbg_payload_start_for(anchor) } == COMPACT_PAYLOAD_START,
        "the last issued allocation must be in an ordinary Small segment"
    );
    assert!(
        !ac.dbg_is_decommitted_for(anchor).unwrap_or(true),
        "a fresh ordinary segment is committed"
    );

    // Keep the first target-segment payload allocation as the sentinel (not
    // the last allocation/anchor). Its saved offset and the later anchor prove
    // conservative overlap with the old reset clear interval without exposing
    // the private pre-reset bump: bump_before_reset >= anchor_offset + size.
    let sentinel = initial
        .iter()
        .copied()
        .find(|&p| base_of(p) == target)
        .expect("target segment has a payload allocation");
    let sentinel_offset = sentinel as usize - target;
    let anchor_offset = anchor as usize - target;
    let state_byte_off = 5512;
    let old_clear_start = state_byte_off + (COMPACT_PAYLOAD_START / 16);
    let conservative_old_clear_end = state_byte_off + ((anchor_offset + layout.size()) / 16);
    let initial_frontier = ac
        .dbg_committed_payload_end_for(anchor)
        .expect("fresh target must report its committed payload frontier");
    assert!(sentinel_offset >= old_clear_start);
    assert!(
        sentinel_offset + 16 < conservative_old_clear_end,
        "sentinel pattern byte must lie below the conservative old-clear end"
    );
    assert!(
        sentinel_offset + 17 <= initial_frontier,
        "sentinel must lie wholly below the initial committed lazy frontier"
    );
    // Write beyond the free-list link, which overwrites only the first pointer-
    // sized bytes. The retained initial lazy chunk remains committed; this
    // assertion does not claim survival for pages that are decommitted.
    const SENTINEL_PATTERN: u8 = 0xA7;
    // SAFETY: sentinel is a live 64-byte allocation in the target segment.
    unsafe { sentinel.add(16).write(SENTINEL_PATTERN) };

    // Empty the target segment, keeping every non-target allocation live so
    // the allocator cannot satisfy the retry loop from unrelated free space.
    let mut rest = Vec::new();
    for p in initial {
        if base_of(p) == target {
            // SAFETY: `p` is a live 64 B block issued by `ac`.
            unsafe { ac.dealloc(p, layout) };
        } else {
            rest.push(p);
        }
    }
    assert_eq!(ac.dbg_live_count_for(anchor), Some(0));

    // SAFETY: the target segment was emptied above and this `AllocCore`
    // exclusively owns it; the saved address still identifies its base.
    let retained = unsafe { ac.dbg_force_decommit_retain_for(anchor) };
    assert!(
        retained,
        "retain-decommit must accept an empty Small segment"
    );
    assert_eq!(ac.dbg_is_decommitted_for(anchor), Some(true));
    let retained_frontier = ac
        .dbg_committed_payload_end_for(anchor)
        .expect("target must remain a registered Small segment");
    assert!(
        retained_frontier >= sentinel_offset + 17,
        "initial retained lazy chunk must cover the sentinel bytes"
    );
    // Read before any recommit/reissue. The old unconditional clear interval
    // includes this still-committed byte and would zero it, making this fail.
    // SAFETY: the sentinel lies below the retained committed frontier and the
    // byte at +16 remains mapped; free only overwrote the initial link bytes.
    assert_eq!(
        unsafe { sentinel.add(16).read() },
        SENTINEL_PATTERN,
        "reset must preserve the sentinel in the initial retained lazy chunk"
    );

    // The exact decommitted segment must be recommitted and reissued. Keep
    // every retry allocation live until the target appears, so the allocator
    // must eventually recommit the retained segment rather than only serving
    // from the remaining segments.
    let capacity = (SEGMENT - COMPACT_PAYLOAD_START) / layout.size();
    let mut retry = Vec::new();
    let mut reissued = None;
    for _ in 0..(4 * capacity + 1024) {
        let p = ac.alloc(layout);
        assert!(!p.is_null());
        if base_of(p) == target {
            reissued = Some(p);
            break;
        }
        retry.push(p);
    }
    let p = reissued.expect(
        "decommitted target segment was not recommitted/reissued within the finite retry bound",
    );
    assert!(
        !ac.dbg_is_decommitted_for(p).unwrap_or(true),
        "the reissued block must belong to a recommitted segment"
    );
    // SAFETY: same live-issued-block contract as above.
    assert_eq!(
        unsafe { ac.dbg_payload_start_for(p) },
        COMPACT_PAYLOAD_START,
        "the reissued block must use the compact ordinary payload start"
    );
    assert_eq!(
        p as usize - target,
        COMPACT_PAYLOAD_START,
        "the reissued block must be the first block at the compact payload start"
    );

    // The recommitted payload must be writable at both ends of the 64 B block.
    // SAFETY: `p` is a fresh live 64 B block issued by `ac`; the writes and
    // reads stay within [p, p + 64).
    unsafe {
        p.write(0xA5);
        p.add(layout.size() - 1).write(0x5A);
        assert_eq!(p.read(), 0xA5, "first byte of the reissued block");
        assert_eq!(
            p.add(layout.size() - 1).read(),
            0x5A,
            "last byte of the reissued block"
        );
        // SAFETY: `p` is the live block allocated above.
        ac.dealloc(p, layout);
    }

    for p in retry {
        // SAFETY: `p` is a live 64 B block issued by `ac`.
        unsafe { ac.dealloc(p, layout) };
    }
    for p in rest {
        // SAFETY: `p` is a live 64 B block issued by `ac`.
        unsafe { ac.dealloc(p, layout) };
    }
}

/// P504 gap (1): the compact prefix is not a one-off "first block fits"
/// claim. For each mandated class (64 B, 1024 B and a further class >= 1 KiB),
/// fill ordinary Small segments and prove the exact closed-form capacity
/// `(SEGMENT - payload_start) / class_size`, including the final-block boundary.
/// The primordial segment is excluded by the support oracle (`payload_start`
/// must equal the ordinary start), so its registry/metadata tail cannot pad a
/// count.
#[test]
fn ordinary_segments_fill_to_the_exact_compact_capacity() {
    // 2048 B is the second class >= 1 KiB. All three divide 8 KiB, so the
    // bump starts exactly at `payload_start` and the formula has no rounding
    // term that could mask a capacity regression.
    for &size in &[64usize, 1024, 2048] {
        let mut ac = AllocCore::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .expect("primordial reservation");
        let fill = compact_capacity::fill_two_ordinary(&mut ac, size, COMPACT_PAYLOAD_START);
        assert_eq!(
            fill.payload_start, COMPACT_PAYLOAD_START,
            "ordinary {size} B segments must start at the compact payload"
        );
        assert_eq!(fill.class_size, size, "class table drift for {size} B");
        assert_eq!(
            fill.capacity,
            (SEGMENT - COMPACT_PAYLOAD_START) / size,
            "capacity formula drift for {size} B"
        );
        assert_ne!(fill.bases[0], fill.bases[1], "two distinct ordinary bases");
        assert_ne!(fill.third_base, fill.bases[0]);
        assert_ne!(fill.third_base, fill.bases[1]);
        for i in 0..2 {
            assert_eq!(
                fill.count[i], fill.capacity,
                "{size} B ordinary segment {i}: full-segment capacity mismatch"
            );
            let base = fill.bases[i];
            let last_end = base + fill.max_offset[i] + fill.class_size;
            assert!(
                last_end <= base + SEGMENT,
                "{size} B ordinary segment {i}: last block ends past SEGMENT"
            );
            assert_eq!(
                last_end,
                base + SEGMENT,
                "{size} B ordinary segment {i}: last block must end at SEGMENT"
            );
            assert!(
                last_end + fill.class_size > base + SEGMENT,
                "{size} B ordinary segment {i}: the next block would overrun SEGMENT"
            );
        }
    }
}
