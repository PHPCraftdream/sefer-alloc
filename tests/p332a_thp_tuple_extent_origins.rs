//! Task #332 stage A chunk 1: `ThpExtent` / `ThpOrigins` policy types —
//! tuple default exact packed word, codec round-trips, config setter
//! resolution. No alloc-path behaviour (later chunks); pure policy surface.
#![cfg(all(
    feature = "alloc-core",
    feature = "alloc-decommit",
    feature = "internals"
))]

use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpTuple;
use sefer_alloc::{
    LargeCacheConfig, LargeThpCurve, LargeThpGradient, LargeThpMode, ThpExtent, ThpOrigins,
};

/// Inclusive-exclusive bit range 19..56 of word 0 that encodes the new policy.
const POLICY_MASK: u64 = ((1u64 << (56 - 19)) - 1) << 19;

#[test]
fn default_tuple_packed_word_has_zero_policy_bits() {
    let w0 = ThpTuple::DEFAULT.pack()[0];
    // Zero bits in 19..56 mean PayloadPrefix/Both — the defaults.
    assert_eq!(w0 & POLICY_MASK, 0);
    // Tag byte unchanged.
    assert_eq!(w0 >> 56, ThpTuple::FORMAT_TAG);
    // And the codec is exact on the default.
    assert_eq!(
        ThpTuple::try_unpack(ThpTuple::DEFAULT.pack()),
        Some(ThpTuple::DEFAULT)
    );
}

/// The pre-#332 core of the `ThpTuple::DEFAULT` encoding, derived
/// independently of `pack`: word-0 fields 0..19 (mode/curve/shifts) from the
/// cfg-resolved default mode and `LargeThpGradient::CAUTIOUS`, words 1..4
/// from the CAUTIOUS gradient raws and the default min/budget. The new
/// policy fields (bits 19..56) contribute nothing for the defaults.
#[test]
fn default_pack_is_byte_identical_to_legacy_pre332_encoding() {
    // Same cfg behaviour as the tuple's default-mode resolution.
    let mode_code: u64 = if cfg!(all(
        target_os = "linux",
        feature = "alloc-decommit",
        not(feature = "numa-aware"),
    )) {
        1 // LargeThpMode::Always
    } else {
        0 // LargeThpMode::Off
    };
    let g = LargeThpGradient::CAUTIOUS;
    // `LargeThpCurve` is `#[non_exhaustive]`, so instead of a match (which
    // needs a wildcard arm) assert the known default curve directly and
    // encode its legacy formula value independently.
    assert_eq!(g.curve(), LargeThpCurve::Linear);
    let curve_code = 1u64;
    let expected_w0 = (ThpTuple::FORMAT_TAG << 56)
        | mode_code
        | (curve_code << 2)
        | ((g.down_shift() as u64) << 4)
        | ((g.up_shift() as u64) << 9)
        | ((g.mean_shift() as u64) << 14);
    let expected_w1 = ((g.anchor_raw() as u64) << 32) | g.floor_raw() as u64;
    let expected_w2 = ((g.gain_num() as u64) << 32) | g.gain_den() as u64;
    let expected = [
        expected_w0,
        expected_w1,
        expected_w2,
        ThpTuple::DEFAULT_MIN_BYTES as u64,
        0, // unlimited budget
        0, // realloc-min knob absent (task #364): presence flag zero, w5 zero
    ];
    // Full six-word equality (word-0 bits 0..19 identical to the pre-#332
    // encoding; the default contributes no policy bits and no presence flag).
    assert_eq!(ThpTuple::DEFAULT.pack(), expected);
}

#[test]
fn default_types_are_payload_prefix_and_both() {
    assert_eq!(ThpExtent::default(), ThpExtent::PayloadPrefix);
    assert_eq!(ThpOrigins::default(), ThpOrigins::Both);
    assert_eq!(ThpTuple::DEFAULT.extent, ThpExtent::PayloadPrefix);
    assert_eq!(ThpTuple::DEFAULT.origins, ThpOrigins::Both);
}

#[test]
fn all_extent_origin_combinations_roundtrip() {
    for extent in [ThpExtent::PayloadPrefix, ThpExtent::UsablePrefix] {
        for origins in [
            ThpOrigins::Both,
            ThpOrigins::AllocOnly,
            ThpOrigins::ReallocMoveOnly,
        ] {
            let t = {
                let mut thp = ThpTuple::DEFAULT;
                thp.extent = extent;
                thp.origins = origins;
                thp
            };
            let w = t.pack();
            assert_eq!(ThpTuple::try_unpack(w), Some(t));
            assert_eq!(ThpTuple::unpack(w), t);
        }
    }
}

#[test]
fn new_policy_bits_use_only_range_19_56() {
    // UsablePrefix sets exactly bit 19.
    let usable = {
        let mut thp = ThpTuple::DEFAULT;
        thp.extent = ThpExtent::UsablePrefix;
        thp
    };
    assert_eq!(usable.pack()[0] ^ ThpTuple::DEFAULT.pack()[0], 1 << 19);
    // AllocOnly sets exactly bit 21 (inverted realloc-move presence flag).
    let alloc_only = {
        let mut thp = ThpTuple::DEFAULT;
        thp.origins = ThpOrigins::AllocOnly;
        thp
    };
    assert_eq!(alloc_only.pack()[0] ^ ThpTuple::DEFAULT.pack()[0], 1 << 21);
    // ReallocMoveOnly sets exactly bit 20 (inverted alloc presence flag).
    let realloc_only = {
        let mut thp = ThpTuple::DEFAULT;
        thp.origins = ThpOrigins::ReallocMoveOnly;
        thp
    };
    assert_eq!(
        realloc_only.pack()[0] ^ ThpTuple::DEFAULT.pack()[0],
        1 << 20
    );
}

#[test]
fn invalid_policy_codes_are_rejected() {
    let mut w = ThpTuple::DEFAULT.pack();
    // Unknown extent code (bit 19 must be 0 or 1; force 2 via bit 20 area is
    // origins, so use the strict reserved-band check and the invalid origin
    // flag 0b11 instead).
    w[0] |= 0b11 << 20; // both origins absent — invalid
    assert_eq!(ThpTuple::try_unpack(w), None);
    assert_eq!(ThpTuple::unpack(w), ThpTuple::DEFAULT);

    let mut w = ThpTuple::DEFAULT.pack();
    w[0] |= 1 << 23; // reserved policy band (23..56) must stay zero; bit 22
                     // is the task-#364 realloc-min presence flag and decodes as Some(0).
    assert_eq!(ThpTuple::try_unpack(w), None);

    let mut w = ThpTuple::DEFAULT.pack();
    w[0] |= 1 << 55; // top reserved policy bit
    assert_eq!(ThpTuple::try_unpack(w), None);
}

#[test]
fn extent_origin_setters_resolve_into_tuple() {
    let resolved = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_extent(ThpExtent::UsablePrefix)
        .huge_page_origins(ThpOrigins::AllocOnly)
        .resolved_thp_tuple();
    assert_eq!(resolved.extent, ThpExtent::UsablePrefix);
    assert_eq!(resolved.origins, ThpOrigins::AllocOnly);
    // Unset knobs fall back to the tuple defaults.
    let resolved =
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).resolved_thp_tuple();
    assert_eq!(resolved.extent, ThpExtent::PayloadPrefix);
    assert_eq!(resolved.origins, ThpOrigins::Both);
    // Setter resolution round-trips through the codec.
    let w = LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_origins(ThpOrigins::ReallocMoveOnly)
        .resolved_thp_tuple()
        .pack();
    assert_eq!(
        ThpTuple::try_unpack(w),
        Some({
            let mut thp = ThpTuple::DEFAULT;
            thp.origins = ThpOrigins::ReallocMoveOnly;
            thp
        })
    );
}

#[test]
fn new_knobs_count_as_explicit_thp_knob() {
    assert!(
        !LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).has_explicit_thp_knob()
    );
    assert!(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .huge_page_extent(ThpExtent::UsablePrefix)
            .has_explicit_thp_knob()
    );
    assert!(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .huge_page_origins(ThpOrigins::AllocOnly)
            .has_explicit_thp_knob()
    );
    // Task #364: the opt-in realloc-move minimum counts too, `Some(0)`
    // included (a valid zero minimum, distinct from unset).
    assert!(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .huge_page_realloc_min_bytes(0)
            .has_explicit_thp_knob()
    );
    // Sanity: the pre-existing knobs still count.
    assert!(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .huge_page_mode(LargeThpMode::Off)
            .has_explicit_thp_knob()
    );
}
