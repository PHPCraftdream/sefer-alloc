//! J13b C1: `ThpTuple` six-word pack/unpack codec (format v2).
#![cfg(all(feature = "internals", feature = "alloc-decommit"))]

use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpTuple;
use sefer_alloc::{LargeThpCurve, LargeThpGradient, LargeThpMode, ThpExtent, ThpOrigins};

const MIB: usize = 1024 * 1024;

fn roundtrip(t: ThpTuple) {
    let w = t.pack();
    assert_ne!(w[0], 0);
    assert_eq!(ThpTuple::try_unpack(w), Some(t));
    assert_eq!(ThpTuple::unpack(w), t);
}

fn tuple(mode: LargeThpMode, min: usize, budget: usize, g: LargeThpGradient) -> ThpTuple {
    {
        let mut thp = ThpTuple::DEFAULT;
        thp.mode = mode;
        thp.min_bytes = min;
        thp.budget_bytes = budget;
        thp.gradient = g;
        thp.extent = ThpExtent::PayloadPrefix;
        thp.origins = ThpOrigins::Both;
        thp.huge_page_realloc_min_bytes = None;
        thp
    }
}

#[test]
fn default_tuple_roundtrips() {
    let d = ThpTuple::DEFAULT;
    assert_eq!(
        d.mode,
        if cfg!(all(
            target_os = "linux",
            feature = "alloc-decommit",
            not(feature = "numa-aware")
        )) {
            LargeThpMode::Always
        } else {
            LargeThpMode::Off
        }
    );
    assert_eq!(d.min_bytes, 8 * MIB);
    assert_eq!(d.budget_bytes, 0);
    assert_eq!(d.gradient, LargeThpGradient::CAUTIOUS);
    assert_eq!(d.huge_page_realloc_min_bytes, None);
    roundtrip(d);
    // Format v2: an unset knob packs with a zero presence flag and a zero w5.
    let w = d.pack();
    assert_eq!((w[0] >> 22) & 1, 0);
    assert_eq!(w[5], 0);
}

#[test]
fn always_min_zero_with_budget_roundtrips() {
    let t = tuple(
        LargeThpMode::Always,
        0,
        96 * MIB,
        LargeThpGradient::CAUTIOUS,
    );
    roundtrip(t);
    let w = t.pack();
    assert_eq!(w[3], 0);
    assert_eq!(w[4], (96 * MIB) as u64);
    assert_eq!(w[5], 0);
    // Some(0) is a valid zero minimum: presence flag set, value word zero,
    // full roundtrip with no validation error.
    let mut z = t;
    z.huge_page_realloc_min_bytes = Some(0);
    roundtrip(z);
    let wz = z.pack();
    assert_eq!((wz[0] >> 22) & 1, 1);
    assert_eq!(wz[5], 0);
    // A nonzero minimum roundtrips through the value word with the same
    // usize->u64/saturating conversion as min/budget.
    let mut s = t;
    s.huge_page_realloc_min_bytes = Some(4 * MIB);
    roundtrip(s);
    assert_eq!(s.pack()[5], (4 * MIB) as u64);
    let mut m = t;
    m.huge_page_realloc_min_bytes = Some(usize::MAX);
    roundtrip(m);
    assert_eq!(m.pack()[5], usize::MAX as u64);
}

#[test]
fn auto_with_each_named_gradient_roundtrips() {
    for g in [
        LargeThpGradient::CAUTIOUS,
        LargeThpGradient::EAGER,
        LargeThpGradient::STEADY,
    ] {
        roundtrip(tuple(LargeThpMode::Auto, 8 * MIB, 0, g));
    }
}

#[test]
fn extreme_custom_gradients_roundtrip() {
    for curve in [
        LargeThpCurve::Generous,
        LargeThpCurve::Linear,
        LargeThpCurve::Strict,
    ] {
        for g in [
            LargeThpGradient::custom(0, 0, 0, 0, 0, 0, 1, curve),
            LargeThpGradient::custom(
                u32::MAX,
                u32::MAX,
                u32::MAX,
                u32::MAX,
                u32::MAX,
                u32::MAX,
                u32::MAX,
                curve,
            ),
            LargeThpGradient::custom(31, 0, 31, 1 << 31, 1, u32::MAX, 0, curve),
        ] {
            for mode in [LargeThpMode::Off, LargeThpMode::Always, LargeThpMode::Auto] {
                roundtrip(tuple(mode, usize::MAX, usize::MAX, g));
                roundtrip(tuple(mode, 0, 0, g));
            }
        }
    }
}

#[test]
fn corrupted_tag_mode_curve_decode_to_default() {
    let t = tuple(LargeThpMode::Always, MIB, 4 * MIB, LargeThpGradient::EAGER);
    let w = t.pack();
    assert_ne!(t, ThpTuple::DEFAULT);

    let mut bad = w;
    bad[0] ^= 1 << 56;
    assert_eq!(ThpTuple::try_unpack(bad), None);
    assert_eq!(ThpTuple::unpack(bad), ThpTuple::DEFAULT);

    let mut bad = w;
    bad[0] |= 0b11;
    assert_eq!(ThpTuple::try_unpack(bad), None);
    assert_eq!(ThpTuple::unpack(bad), ThpTuple::DEFAULT);

    let mut bad = w;
    bad[0] |= 0b11 << 2;
    assert_eq!(ThpTuple::try_unpack(bad), None);
    assert_eq!(ThpTuple::unpack(bad), ThpTuple::DEFAULT);

    assert_eq!(ThpTuple::unpack([0; 6]), ThpTuple::DEFAULT);
    assert_eq!(ThpTuple::try_unpack([0; 6]), None);
    // A set presence flag without the strict-zero reserved bits intact still
    // decodes: flipping a bit ABOVE the policy fields (23..56) is rejected.
    let t = tuple(LargeThpMode::Always, MIB, 4 * MIB, LargeThpGradient::EAGER);
    let mut bad = t.pack();
    bad[0] |= 1 << 24;
    assert_eq!(ThpTuple::try_unpack(bad), None);
    assert_eq!(ThpTuple::unpack(bad), ThpTuple::DEFAULT);
}

#[test]
fn word_zero_is_never_zero() {
    for mode in [LargeThpMode::Off, LargeThpMode::Always, LargeThpMode::Auto] {
        for g in [
            LargeThpGradient::custom(0, 0, 0, 0, 0, 0, 1, LargeThpCurve::Generous),
            LargeThpGradient::CAUTIOUS,
        ] {
            assert_ne!(tuple(mode, 0, 0, g).pack()[0], 0);
        }
    }
}
