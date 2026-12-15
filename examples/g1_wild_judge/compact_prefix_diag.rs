//! P504 (task #444): compact-prefix measurement support for the g1 judge.
//!
//! The compact small-segment prefix is a Cargo feature
//! (`compact-segment-prefix`, OFF by default and not in `production`), so one
//! binary contains exactly one layout. The b/on comparison is therefore two
//! BINARIES of the same judge: the baseline binary built without the feature
//! (264 KiB ordinary-Small payload start) and the compact binary built with the
//! feature in an effective (release, no StateByte-reading checks) profile
//! (8 KiB). A feature-on binary in an incompatible profile reports
//! `compact-fallback` and keeps the 264 KiB layout. Both use the EXISTING
//! `sefer` arm; nothing in `arm.rs` or `dispatch.rs` changes. The slot labels
//! the second baseline series `sefer_b2` in the captured JSON only (A/A on b).
//!
//! ## Path-activation oracle (R30-8 discipline)
//!
//! Before any workload allocation, [`activate`] reads the binary's ACTUAL
//! ordinary-Small payload start through the measurement-only
//! `AllocCore::dbg_small_payload_start()` associated function when the
//! `internals + bench-internals` gates are available. Builds without those
//! gates (the example's required-features do not include them) derive the same
//! pure geometry directly. The oracle hard-asserts the value equals the
//! effective layout: 8 KiB when the feature is effective, 264 KiB otherwise or
//! in fallback. A mismatch exits 2 before the timer. The captured value, the
//! binary mode, the feature/effective flags and the StateByte region size are
//! appended to every result record as
//! `compact_prefix`. THP coverage is already emitted per record by the existing
//! judge (`anon_huge_peak`, `anon_huge_end`, `thp_res`, `thp_hinted`); this
//! module additionally reports the small-segment THP hint threshold/count so
//! the reducer can check the coverage fields are present for every arm.
//!
//! No allocator state is read, no pointer is formed and nothing is mutated.

use core::sync::atomic::{AtomicU64, Ordering};

/// Sentinel: no fill-boundary snapshot recorded yet.
const UNSET: u64 = u64::MAX;
/// Scenario-appropriate segment reservation count captured at the fill/peak
/// boundary (for `regrow`, immediately after the first fill and before the
/// partial free; for `grow64`/`growmix`, after their fill phase, where the
/// free phase reserves nothing new). This is the field the reducer checks
/// against the #443 model expectations; the judge's lifetime `seg_reserved`
/// is not scenario-appropriate for `regrow`.
static FILL_SEG_RESERVED: AtomicU64 = AtomicU64::new(UNSET);

/// Record the fill/peak segment count once (first call wins).
pub(super) fn record_fill_boundary() {
    #[cfg(feature = "internals")]
    {
        let n = sefer_alloc::AllocCore::dbg_segments_reserved_total();
        let _ = FILL_SEG_RESERVED.compare_exchange(UNSET, n, Ordering::Relaxed, Ordering::Relaxed);
    }
}

fn fill_seg_reserved() -> Option<u64> {
    let v = FILL_SEG_RESERVED.load(Ordering::Relaxed);
    (v != UNSET).then_some(v)
}

/// Bytes covered by one `SegmentLayout::SMALL_PAYLOAD_START_WORD` word:
/// `u64::BITS` slots of `MIN_BLOCK` (16 B) each = 256 B. Fallback builds only:
/// the judge's normal rows call the internals+bench-internals hook instead.
#[cfg(not(all(feature = "internals", feature = "bench-internals")))]
const SIDECAR_WORD_BYTES: usize = 16 * 64;

/// Compact ordinary-Small payload start (page/header/table minimum).
pub(super) const ON_PAYLOAD_START: usize = 8 * 1024;
/// Default ordinary-Small payload start (after the StateByte region).
pub(super) const OFF_PAYLOAD_START: usize = 264 * 1024;

/// True iff this binary actually selects the compact layout. Derived from the
/// segment geometry itself (the same single source the allocator layout uses),
/// not from a local example feature cfg: effective compact means the ordinary
/// Small payload starts at the 8 KiB page/header/table minimum.
pub(super) const EFFECTIVE_COMPACT: bool =
    sefer_alloc::SegmentLayout::SMALL_META_END == ON_PAYLOAD_START;

/// True iff the Cargo feature was requested at all (including fallback builds).
pub(super) const FEATURE_ENABLED: bool = cfg!(feature = "compact-segment-prefix");

/// State-byte region size for this binary (`SEGMENT / MIN_BLOCK` when present,
/// zero when the compact prefix omits it).
pub(super) const STATE_BYTE_BYTES: usize = if EFFECTIVE_COMPACT { 0 } else { (4 << 20) / 16 };

/// The measured layout facts, captured before the workload.
#[derive(Clone, Copy)]
pub(super) struct Activation {
    pub(super) payload_start_bytes: usize,
    pub(super) expected_payload_start_bytes: usize,
}

fn die(msg: &str) -> ! {
    eprintln!("g1_wild_judge: error: {msg}");
    std::process::exit(2);
}

/// Path-activation oracle: read the ACTUAL payload start this binary was
/// compiled with and assert it matches the layout its feature declares. Any
/// other value is a hard failure (exit 2) before the timer.
pub(super) fn activate() -> Activation {
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    let actual = sefer_alloc::AllocCore::dbg_small_payload_start();
    // The example's required-features do not include internals/bench-internals
    // (older judge rows build without them); those non-measurement rows derive
    // the same pure geometry directly instead of requiring the hook.
    #[cfg(not(all(feature = "internals", feature = "bench-internals")))]
    let actual = sefer_alloc::SegmentLayout::SMALL_PAYLOAD_START_WORD * SIDECAR_WORD_BYTES;
    let expected = if EFFECTIVE_COMPACT {
        ON_PAYLOAD_START
    } else {
        OFF_PAYLOAD_START
    };
    if actual != expected {
        die(
            "compact-prefix path-activation oracle failed: the binary's actual small payload \
             start does not match the layout declared by its `compact-segment-prefix` feature",
        );
    }
    Activation {
        payload_start_bytes: actual,
        expected_payload_start_bytes: expected,
    }
}

/// Result-JSON fragment: binary mode, oracle bytes, StateByte region size and
/// the THP hint coverage of this build. Appended for every arm.
pub(super) fn telemetry_json(activation: Activation) -> String {
    let mode = if EFFECTIVE_COMPACT {
        "compact-on"
    } else if FEATURE_ENABLED {
        "compact-fallback"
    } else {
        "compact-off"
    };
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        not(feature = "numa-aware")
    ))]
    let thp = format!(
        "\"thp\":{{\"after_segments\":{},\"hinted_small_segments\":{},\"applies\":true}}",
        sefer_alloc::alloc_core::AllocCore::dbg_huge_page_after_segments(),
        sefer_alloc::alloc_core::AllocCore::dbg_thp_hinted_small_segments(),
    );
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        not(feature = "numa-aware")
    )))]
    let thp = "\"thp\":{\"after_segments\":null,\"hinted_small_segments\":null,\"applies\":false}";
    let fill = match fill_seg_reserved() {
        Some(n) => n.to_string(),
        None => "null".to_owned(),
    };
    format!(
        "\"compact_prefix\":{{\"binary_mode\":\"{mode}\",\"feature_enabled\":{FEATURE_ENABLED},\"effective_compact\":{EFFECTIVE_COMPACT},\"payload_start_bytes\":{},\"expected_payload_start_bytes\":{},\"state_byte_region_bytes\":{},\"seg_reserved_at_fill\":{fill},{thp}}}",
        activation.payload_start_bytes, activation.expected_payload_start_bytes, STATE_BYTE_BYTES
    )
}
