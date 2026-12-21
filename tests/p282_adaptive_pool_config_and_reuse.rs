//! Task #282 STEP 4 — adaptive small-pool config resolution and behavior.
//!
//! Complements `tests/small_pool_adaptive.rs` (which keeps the decay-reset
//! coverage: `controlled_idle_decay_returns_target_to_floor_on_empty_pool`
//! and `zero_adaptive_ceiling_remains_zero_after_empty_pool_decay` — cited,
//! not duplicated). This file covers:
//!
//! 1. Unset `adaptive_pool_segments` / `adaptive_pool_byte_cap` resolve to
//!    64 / 256 MiB; explicit `Some` values win independently; baseline
//!    defaults stay 4 / 16 MiB; the hard-ceiling formula is
//!    `min(adaptive segments, adaptive bytes / SEGMENT, MAX_SEGMENTS - 1)`
//!    and a zero baseline forces a zero adaptive ceiling.
//! 2. Either baseline zero knob (`.pool_segments(0)` or `.pool_byte_cap(0)`
//!    separately) yields `dbg_pool_cap() == 0` and zero adaptive ceiling/target.
//! 3. Same-thread >4-segment fill/free/refill: the adaptive pool retains more
//!    than the baseline 4 and the refill reuses pooled segments (reuse counter
//!    up, reservation counter flat), with a same-feature zero-cap control core
//!    that shows the opposite (no reuse, fresh reservations, pool stays empty).
//!
//! Counterfactuals are stated per test below. No OS-RSS assumptions anywhere:
//! all oracles are AllocCore counters and dbg hooks.
#![cfg(all(
    feature = "alloc-decommit",
    feature = "small-pool-adaptive",
    feature = "internals",
    feature = "bench-internals"
))]

use core::alloc::Layout;
use sefer_alloc::{AllocCore, LargeCacheConfig, SmallSegmentPoolConfig};

const SEGMENT: usize = 4 * 1024 * 1024;
// The ceiling formula's `MAX_SEGMENTS - 1` term refers to
// `crate::alloc_core::segment_table::MAX_SEGMENTS` = 4096 (not publicly
// exported): the adaptive ceiling clamps to `MAX_SEGMENTS - 1` = 4095
// (`lifecycle.rs`), asserted below against the literal 4095.

/// `dbg_segments_reserved_total` (and the other static counters) are
/// process-wide; tests in this file serialize on this local mutex because the
/// `SERIAL` mutex in `tests/small_pool_adaptive.rs` is private to that file.
/// Poison recovery keeps one panicking sibling from deadlocking the rest.
static SERIAL: std::sync::Mutex<()> = std::sync::Mutex::new(());

fn lock() -> std::sync::MutexGuard<'static, ()> {
    SERIAL
        .lock()
        .unwrap_or_else(|poisoned| poisoned.into_inner())
}

fn pool(
    segments: usize,
    bytes: usize,
    adaptive_segments: usize,
    adaptive_bytes: usize,
) -> LargeCacheConfig {
    LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
        SmallSegmentPoolConfig::new()
            .pool_segments(segments)
            .pool_byte_cap(bytes)
            .adaptive_pool_segments(adaptive_segments)
            .adaptive_pool_byte_cap(adaptive_bytes),
    )
}

fn core_with(config: LargeCacheConfig) -> AllocCore {
    AllocCore::new_with_config(config).expect("allocator init")
}

/// Deterministically fill with one fixed small size class (256 B, align 8) so
/// every allocation hits the same small free lists, and count distinct
/// non-primordial-carve segment bases the live blocks span. The primordial
/// segment is the first base ever seen; it stays the owner/current carve
/// segment for the core, so the distinct count includes it once.
fn spread(core: &mut AllocCore, layout: Layout, blocks: usize) -> (Vec<*mut u8>, usize) {
    let mut pointers = Vec::with_capacity(blocks);
    let mut segment_bases = std::collections::BTreeSet::new();
    for _ in 0..blocks {
        let ptr = core.alloc(layout);
        assert!(!ptr.is_null());
        segment_bases.insert((ptr as usize) & !(SEGMENT - 1));
        pointers.push(ptr);
    }
    (pointers, segment_bases.len())
}

/// SAFETY: every pointer is a still-live allocation from `spread` with `layout`.
fn free_all(core: &mut AllocCore, pointers: Vec<*mut u8>, layout: Layout) {
    for ptr in pointers {
        // SAFETY: see fn doc.
        unsafe { core.dealloc(ptr, layout) };
    }
}

// ---------------------------------------------------------------------------
// 1. Defaults, explicit-wins, ceiling formula.
// ---------------------------------------------------------------------------

/// Counterfactual: if the new `adaptive_pool_*` defaults (64 / 256 MiB) or the
/// baseline defaults (4 / 16 MiB) regress — e.g. someone flips the `None`
/// fallback order, drops the adaptive fallback entirely, or the constructor
/// stops applying `resolved_pool()` — the live `dbg_pool_cap()` /
/// `dbg_adaptive_pool_ceiling()` assertions below fail, not just the constants.
#[test]
fn unset_adaptive_knobs_resolve_to_defaults_and_baselines_stay_4_16mib() {
    let _lock = lock();

    // Compile-time: the policy constants themselves.
    assert_eq!(SmallSegmentPoolConfig::DEFAULT_POOL_SEGMENTS, 4);
    assert_eq!(
        SmallSegmentPoolConfig::DEFAULT_POOL_BYTE_CAP,
        16 * 1024 * 1024
    );
    assert_eq!(SmallSegmentPoolConfig::DEFAULT_ADAPTIVE_POOL_SEGMENTS, 64);
    assert_eq!(
        SmallSegmentPoolConfig::DEFAULT_ADAPTIVE_POOL_BYTE_CAP,
        256 * 1024 * 1024
    );

    // Resolver observations (direct, no AllocCore): the config resolver
    // itself must return the adaptive defaults 64 / 256 MiB when unset.
    let resolver_default = SmallSegmentPoolConfig::new();
    assert_eq!(
        resolver_default.resolved_adaptive_pool_segments(),
        64,
        "resolver returns the 64-segment adaptive default when unset"
    );
    assert_eq!(
        resolver_default.resolved_adaptive_pool_byte_cap(),
        256 * 1024 * 1024,
        "resolver returns the 256 MiB adaptive byte default when unset"
    );

    // Behavior: an entirely default config resolves live to 4 baseline
    // segments and a 64-segment adaptive ceiling, with target pinned inside.
    let default_core = core_with(LargeCacheConfig::new(
        sefer_alloc::CachedPayloadDecommit::Keep,
    ));
    assert_eq!(
        default_core.dbg_pool_cap(),
        4,
        "baseline default is 4 segments"
    );
    assert_eq!(
        default_core.dbg_adaptive_pool_ceiling(),
        64,
        "unset adaptive knobs resolve to 64 segments (256 MiB / 4 MiB)"
    );
    assert!(default_core.dbg_adaptive_pool_target() <= default_core.dbg_adaptive_pool_ceiling());
    assert!(
        default_core.dbg_adaptive_pool_target() >= 1,
        "floor target is 1"
    );

    // A default `SmallSegmentPoolConfig` explicitly attached must resolve the
    // same (builder-vs-omission must not diverge).
    let explicit_default = core_with(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .pool(SmallSegmentPoolConfig::new()),
    );
    assert_eq!(explicit_default.dbg_pool_cap(), 4);
    assert_eq!(explicit_default.dbg_adaptive_pool_ceiling(), 64);
}

/// Counterfactual: if explicit `Some` adaptive values stop winning over the
/// defaults (e.g. the builder drops the `Some`, or resolution re-defaults
/// instead of honoring configured values), or if the two adaptive dimensions
/// stop resolving independently, the ceiling assertions below fail.
#[test]
fn explicit_adaptive_values_win_independently_of_each_other_and_of_baseline() {
    let _lock = lock();

    // Resolver observations (direct, no AllocCore): explicit `Some` values
    // win in each dimension independently of the same resolver methods.
    assert_eq!(
        SmallSegmentPoolConfig::new()
            .adaptive_pool_segments(7)
            .resolved_adaptive_pool_segments(),
        7,
        "resolver honors explicit adaptive segment count over the 64 default"
    );
    assert_eq!(
        SmallSegmentPoolConfig::new()
            .adaptive_pool_segments(7)
            .resolved_adaptive_pool_byte_cap(),
        256 * 1024 * 1024,
        "resolver keeps the 256 MiB byte default when only segments are explicit"
    );
    assert_eq!(
        SmallSegmentPoolConfig::new()
            .adaptive_pool_byte_cap(9 * SEGMENT)
            .resolved_adaptive_pool_byte_cap(),
        9 * SEGMENT,
        "resolver honors explicit adaptive byte cap over the 256 MiB default"
    );
    assert_eq!(
        SmallSegmentPoolConfig::new()
            .adaptive_pool_byte_cap(9 * SEGMENT)
            .resolved_adaptive_pool_segments(),
        64,
        "resolver keeps the 64-segment default when only bytes are explicit"
    );
    assert_eq!(
        SmallSegmentPoolConfig::new()
            .adaptive_pool_segments(0)
            .resolved_adaptive_pool_segments(),
        0,
        "resolver honors explicit Some(0) segments verbatim (no re-defaulting)"
    );
    assert_eq!(
        SmallSegmentPoolConfig::new()
            .adaptive_pool_byte_cap(0)
            .resolved_adaptive_pool_byte_cap(),
        0,
        "resolver honors explicit Some(0) bytes verbatim (no re-defaulting)"
    );

    // Only the adaptive segment count is explicit (7); the byte knob stays at
    // its 256 MiB default. 7 < 64, so the count dimension binds alone.
    let count_only = core_with(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .pool(SmallSegmentPoolConfig::new().adaptive_pool_segments(7)),
    );
    assert_eq!(count_only.dbg_pool_cap(), 4, "baseline defaults untouched");
    assert_eq!(
        count_only.dbg_adaptive_pool_ceiling(),
        7,
        "explicit adaptive segment count wins over the 64 default"
    );

    // Only the adaptive byte cap is explicit (9 segments' worth); the segment
    // count stays at its 64 default. 9 < 64, so the byte dimension binds alone.
    let bytes_only = core_with(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
            .pool(SmallSegmentPoolConfig::new().adaptive_pool_byte_cap(9 * SEGMENT)),
    );
    assert_eq!(bytes_only.dbg_pool_cap(), 4);
    assert_eq!(
        bytes_only.dbg_adaptive_pool_ceiling(),
        9,
        "explicit adaptive byte cap wins over the 256 MiB default"
    );

    // Explicit `Some(0)` on both adaptive dimensions is a real configured
    // zero, not a "fall back to defaults": ceiling 0 despite the baseline
    // pool staying at 4.
    let zero_adaptive = core_with(pool(4, 4 * SEGMENT, 0, 0));
    assert_eq!(zero_adaptive.dbg_pool_cap(), 4);
    assert_eq!(zero_adaptive.dbg_adaptive_pool_ceiling(), 0);
    assert_eq!(zero_adaptive.dbg_adaptive_pool_target(), 0);
}

/// Counterfactual: if the effective ceiling formula drifts from
/// `min(adaptive segments, adaptive bytes / SEGMENT, MAX_SEGMENTS - 1)`
/// (e.g. one `min` term removed, byte cap not divided by `SEGMENT`, the
/// `MAX_SEGMENTS - 1` clamp dropped, or — the #282 regression this pins — the
/// `pool_cap == 0 ⇒ adaptive ceiling 0` forcing removed so a zero baseline
/// leaves an adaptive ceiling), the assertions below fail.
#[test]
fn ceiling_formula_binds_independently_and_baseline_zero_forces_zero() {
    let _lock = lock();

    // Byte cap binds independently: 4 baseline segments, adaptive count 16,
    // adaptive bytes only 6 segments' worth ⇒ ceiling 6.
    let byte_bound = core_with(pool(4, 4 * SEGMENT, 16, 6 * SEGMENT));
    assert_eq!(
        byte_bound.dbg_adaptive_pool_ceiling(),
        6,
        "adaptive byte cap / SEGMENT binds below adaptive segment count"
    );

    // Segment count binds independently: adaptive count 3, adaptive bytes 16
    // segments' worth ⇒ ceiling 3.
    let count_bound = core_with(pool(4, 4 * SEGMENT, 3, 16 * SEGMENT));
    assert_eq!(
        count_bound.dbg_adaptive_pool_ceiling(),
        3,
        "adaptive segment count binds below adaptive byte cap"
    );

    // Larger-than-default resolved values pass through (no silent clamp back
    // to the baseline 4): 100 adaptive segments / 400 MiB ⇒ ceiling 100.
    let generous = core_with(pool(4, 4 * SEGMENT, 100, 100 * SEGMENT));
    assert_eq!(generous.dbg_adaptive_pool_ceiling(), 100);

    // The `MAX_SEGMENTS - 1` clamp binds behaviorally: with adaptive
    // segments/bytes at `usize::MAX` (baseline positive so it is not forced
    // to zero), the live ceiling equals the structural maximum 4095
    // (`MAX_SEGMENTS` 4096 includes primordial slot 0).
    let clamped = core_with(pool(4, 4 * SEGMENT, usize::MAX, usize::MAX));
    assert_eq!(
        clamped.dbg_adaptive_pool_ceiling(),
        4095,
        "usize::MAX adaptive config clamps to MAX_SEGMENTS - 1 = 4095"
    );

    // see `lifecycle.rs` `new_with_config` and `live_config_matches`.

    // Baseline zero forces adaptive zero even with a generous adaptive
    // config: `pool_cap == 0 ⇒ adaptive_pool_ceiling = 0`.
    let forced_zero = core_with(pool(0, 0, 32, 32 * SEGMENT));
    assert_eq!(forced_zero.dbg_pool_cap(), 0);
    assert_eq!(
        forced_zero.dbg_adaptive_pool_ceiling(),
        0,
        "zero baseline pool must force the adaptive ceiling to zero"
    );
    assert_eq!(forced_zero.dbg_adaptive_pool_target(), 0);
}

/// Counterfactual: if the target can ever exceed the hard ceiling (e.g.
/// `update_adaptive_small_pool_target` loses its `.min(ceiling)`, or
/// `dbg_set_adaptive_target` stops clamping), the `usize::MAX` probe below
/// fails; if the forced-zero ceiling stops being honored by the sampler /
/// setter on a zero-baseline core, those probes fail too.
#[test]
fn target_never_exceeds_ceiling_including_zero_baseline() {
    let _lock = lock();

    let mut capped = core_with(pool(4, 4 * SEGMENT, 5, 5 * SEGMENT));
    assert_eq!(capped.dbg_adaptive_pool_ceiling(), 5);
    capped.dbg_set_adaptive_target(usize::MAX);
    assert!(
        capped.dbg_adaptive_pool_target() <= capped.dbg_adaptive_pool_ceiling(),
        "target is clamped to the hard ceiling"
    );
    assert_eq!(capped.dbg_adaptive_pool_target(), 5);

    let mut zero = core_with(pool(0, 0, 8, 8 * SEGMENT));
    assert_eq!(zero.dbg_adaptive_pool_ceiling(), 0);
    zero.dbg_set_adaptive_target(usize::MAX);
    assert_eq!(zero.dbg_adaptive_pool_target(), 0);
}

// ---------------------------------------------------------------------------
// 2. Baseline zero controls, each knob separately.
// ---------------------------------------------------------------------------

/// Counterfactual: if either zero knob stops disabling the pool (e.g. the
/// `min(by_segments, by_bytes)` resolution gains a `max(1)` clamp, or
/// `.pool_byte_cap(0)` is divided away into "unbounded"), the live
/// `dbg_pool_cap() == 0` assertions below fail. The adaptive ceiling/target
/// being forced to zero is also asserted so a zero baseline cannot leave a
/// half-disabled adaptive pool behind.
#[test]
fn each_baseline_zero_knob_independently_disables_pool_and_adaptive() {
    let _lock = lock();

    let segments_zero = core_with(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
            SmallSegmentPoolConfig::new()
                .pool_segments(0)
                .adaptive_pool_segments(32)
                .adaptive_pool_byte_cap(32 * SEGMENT),
        ),
    );
    assert_eq!(
        segments_zero.dbg_pool_cap(),
        0,
        ".pool_segments(0) disables the pool"
    );
    assert_eq!(segments_zero.dbg_adaptive_pool_ceiling(), 0);
    assert_eq!(segments_zero.dbg_adaptive_pool_target(), 0);

    let bytes_zero = core_with(
        LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).pool(
            SmallSegmentPoolConfig::new()
                .pool_byte_cap(0)
                .adaptive_pool_segments(32)
                .adaptive_pool_byte_cap(32 * SEGMENT),
        ),
    );
    assert_eq!(
        bytes_zero.dbg_pool_cap(),
        0,
        ".pool_byte_cap(0) disables the pool"
    );
    assert_eq!(bytes_zero.dbg_adaptive_pool_ceiling(), 0);
    assert_eq!(bytes_zero.dbg_adaptive_pool_target(), 0);
}

// ---------------------------------------------------------------------------
// 3. Same-thread adaptive retention + reuse, with zero-cap control core.
// ---------------------------------------------------------------------------

/// Same-thread fill (one 256 B size class, owner-thread frees) spanning more
/// than four Small segments, then full free, then a smaller refill.
///
/// Adaptive arm: after the empty edge the pool must retain MORE than the
/// baseline 4 segments (`dbg_pooled_count() > 4` — retention proven by pool
/// occupancy, not by declaration), and the refill must serve from those pooled
/// segments: `dbg_small_pool_reuses()` (mechanism activation: pooled unlink on
/// regrow) strictly increases while `dbg_segments_reserved_total()` (fresh
/// reservations) does not move.
///
/// Counterfactual control (same feature ON, distinct core): the identical
/// fill/free/refill on a `.pool_segments(0).pool_byte_cap(0)` core must show
/// the OPPOSITE — `dbg_pooled_count()` stays 0, the reuse counter does not
/// increase, and the refill is forced to reserve fresh segments
/// (`dbg_segments_reserved_total()` increases). Failure scenario this test
/// catches: a regression that (a) stops retaining above the baseline 4, (b)
/// regrows via fresh reservations instead of pooled unlink (reuse counter
/// flat), or (c) makes the zero-cap control behave like the adaptive arm
/// (pooling despite zero knobs) — any of these flips exactly one side of the
/// assertions below.
#[test]
fn adaptive_pool_retains_above_baseline_and_refill_reuses_while_zero_cap_control_reserves_fresh() {
    let _lock = lock();
    let layout = Layout::from_size_align(256, 8).unwrap();
    let fill = 200_000; // ~13 distinct 4 MiB segments of 256 B blocks
    let refill = 140_000; // same size class, fewer blocks: covered by pooled + current

    // --- Adaptive arm ---
    let mut adaptive = core_with(pool(4, 4 * SEGMENT, 32, 32 * SEGMENT));
    assert_eq!(adaptive.dbg_pool_cap(), 4, "baseline cap stays fixed at 4");
    assert_eq!(adaptive.dbg_adaptive_pool_ceiling(), 32);

    let (pointers, segments) = spread(&mut adaptive, layout, fill);
    assert!(
        segments > 5,
        "setup must span well more than the 4 baseline segments"
    );

    let reserves_before_empty = AllocCore::dbg_segments_reserved_total();
    free_all(&mut adaptive, pointers, layout);

    let pooled = adaptive.dbg_pooled_count();
    assert!(
        pooled > 4,
        "adaptive pool retained {} segments — must exceed the baseline 4",
        pooled
    );
    assert!(
        pooled <= adaptive.dbg_adaptive_pool_ceiling(),
        "retention is bounded by the hard adaptive ceiling"
    );
    assert!(
        adaptive.dbg_adaptive_pool_target() <= adaptive.dbg_adaptive_pool_ceiling(),
        "target never exceeds the ceiling at the empty edge"
    );

    let reserves_before_refill = AllocCore::dbg_segments_reserved_total();
    let reuse_before = adaptive.dbg_small_pool_reuses();
    let (regrown, _) = spread(&mut adaptive, layout, refill);
    assert!(
        adaptive.dbg_small_pool_reuses() > reuse_before,
        "refill unlinks pooled segments (dbg_small_pool_reuses delta > 0: mechanism activation)"
    );
    assert_eq!(
        AllocCore::dbg_segments_reserved_total() - reserves_before_refill,
        0,
        "refill must be served from the pool without fresh segment reservations"
    );
    free_all(&mut adaptive, regrown, layout);
    assert!(
        AllocCore::dbg_segments_reserved_total() >= reserves_before_empty,
        "reservation total only ever moves forward; adaptive arm added none"
    );
    drop(adaptive);

    // --- Counterfactual control arm: same features, zero-cap core ---
    // The `keep` Vecs here live in the System allocator (the test harness's
    // process allocator); they never route through these AllocCore instances,
    // so they cannot perturb `dbg_small_pool_reuses` or
    // `dbg_segments_reserved_total`.
    let mut control = core_with(pool(0, 0, 32, 32 * SEGMENT));
    assert_eq!(control.dbg_pool_cap(), 0);
    assert_eq!(control.dbg_adaptive_pool_ceiling(), 0);

    let (control_ptrs, control_segments) = spread(&mut control, layout, fill);
    assert!(
        control_segments > 5,
        "control workload spans the same >4 segment geometry"
    );
    let control_reserves_before_empty = AllocCore::dbg_segments_reserved_total();
    free_all(&mut control, control_ptrs, layout);

    assert_eq!(
        control.dbg_pooled_count(),
        0,
        "zero-cap control retains nothing at the empty edge"
    );

    let control_reuse_before = control.dbg_small_pool_reuses();
    let control_reserves_before_refill = AllocCore::dbg_segments_reserved_total();
    let (control_regrown, _) = spread(&mut control, layout, refill);
    assert_eq!(
        control.dbg_pooled_count(),
        0,
        "zero-cap control still has no pool after refill"
    );
    assert_eq!(
        control.dbg_small_pool_reuses(),
        control_reuse_before,
        "control refill performs no pooled unlink (no reuse-counter movement)"
    );
    assert!(
        AllocCore::dbg_segments_reserved_total() > control_reserves_before_refill,
        "control refill must reserve fresh segments — the negative control for \
         the adaptive arm's flat-reservation assertion"
    );
    assert!(
        AllocCore::dbg_segments_reserved_total() > control_reserves_before_empty,
        "control core's total reservations grew across the whole cycle"
    );
    free_all(&mut control, control_regrown, layout);
}

// ---------------------------------------------------------------------------
// 4. Decay-reset coverage lives in tests/small_pool_adaptive.rs (cited):
//    - `controlled_idle_decay_returns_target_to_floor_on_empty_pool`
//    - `zero_adaptive_ceiling_remains_zero_after_empty_pool_decay`
//    Not duplicated here.
// ---------------------------------------------------------------------------
