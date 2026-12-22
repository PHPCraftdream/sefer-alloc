//! P422 — request-config/readback helpers split verbatim out of
//! `idle_diag.rs` (structure limit): the arm's REQUEST config lookup, the
//! resolved-mode JSON string, and the fail-closed requested-vs-resolved
//! read-back check. Gated by the EXACT same conjunction as their call sites
//! in `idle_diag.rs` (`internals` + `bench-internals` + `alloc-decommit` +
//! `large-cache-idle-release`, NOT `large-cache-adaptive`, NOT
//! `numa-aware`); pure move, behavior unchanged.

/// The arm's REQUEST config — the EXACT const config its static passes to
/// `SeferAlloc::with_config` (`arm.rs`), so expectations cannot drift from
/// the built allocator. `None` for the `mi` context arm. The `sefer`
/// control's static lives in `enabled.rs` (outside this chunk's scope); its
/// large-cache knobs are exactly `LargeCacheConfig::DEFAULT`'s (only pool
/// knobs differ, and no field verified here touches the pool), so DEFAULT
/// is the faithful request config for it.
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(super) fn expected_request_config(
    arm: super::arm::Arm,
) -> Option<sefer_alloc::LargeCacheConfig> {
    match arm {
        super::arm::Arm::Sefer => Some(sefer_alloc::LargeCacheConfig::new(
            sefer_alloc::CachedPayloadDecommit::Keep,
        )),
        super::arm::Arm::SeferCache1g => Some(super::arm::SEFER_CACHE1G_CONFIG),
        super::arm::Arm::SeferCache2g => Some(super::arm::SEFER_CACHE2G_CONFIG),
        super::arm::Arm::SeferIdle1 => Some(super::arm::SEFER_IDLE1_CONFIG),
        super::arm::Arm::SeferCache1gIdle1 => Some(super::arm::SEFER_CACHE1G_IDLE1_CONFIG),
        super::arm::Arm::SeferCache2gIdle1 => Some(super::arm::SEFER_CACHE2G_IDLE1_CONFIG),
        super::arm::Arm::Mi => None,
        _ => None,
    }
}

/// Resolved-mode read-back as a JSON string (variant names spelled out so a
/// future `#[non_exhaustive]` variant cannot silently pass).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(super) fn mode_str(mode: sefer_alloc::LargeCacheMode) -> &'static str {
    match mode {
        sefer_alloc::LargeCacheMode::Lazy => "Lazy",
        sefer_alloc::LargeCacheMode::IdleRelease => "IdleRelease",
        _ => "UnknownLargeCacheMode",
    }
}

/// EXACT requested-vs-resolved read-back check (fail-closed, run on
/// checkpoint 1 BEFORE any JSON): every sefer-heap protocol arm must report
/// the allocator's resolved policy — saved/effective budget, headroom,
/// decay interval/rate, fixed reuse factor AND the resolved operating mode —
/// equal to what the arm's config requests under THIS build matrix
/// (`large-cache-extended` ON, `large-cache-adaptive` OFF, so an unset
/// budget resolves to the finite 256 MiB extension default and effective
/// == saved; decay rate 10 % = 1000 bp, interval 1000 ms, reuse factor 2).
/// The `mi` arm has no sefer heap: its gauge fields are null/zero and its
/// mode read-back is null.
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-cache-idle-release",
    not(feature = "large-cache-adaptive"),
    not(feature = "numa-aware")
))]
pub(super) fn verify_config_readback(arm: super::arm::Arm, ck: &super::idle_diag::Ckpt) {
    // EXPECTED values are derived from the arm's REQUEST config via its own
    // RESOLVERS (`resolved_budget_bytes` / `resolved_headroom_bytes` /
    // `resolved_decay_*` / `resolved_mode`) — never hardcoded: this build's
    // `large-cache-extended` feature makes an unset budget resolve to the
    // finite 256 MiB extension default, and the idle conjunction excludes
    // `large-cache-adaptive`, so the effective budget equals the saved one
    // (the adaptive None-effective branch cannot exist here). The reuse
    // factor is the core's fixed constant, mirrored in `diag.rs`.
    let req = match expected_request_config(arm) {
        Some(c) => c,
        None => {
            // `mi`: no sefer heap — every readback field must be absent.
            if ck.saved_budget.is_some()
                || ck.effective_budget.is_some()
                || ck.mode_readback.is_some()
            {
                super::idle_diag::die(&format!(
                    "mi context arm unexpectedly exposed a sefer heap readback (saved {:?}, effective {:?}, mode {:?})",
                    ck.saved_budget, ck.effective_budget, ck.mode_readback
                ));
            }
            return;
        }
    };
    let exp_saved = req.resolved_budget_bytes();
    let exp_effective = exp_saved;
    let exp_headroom = req.resolved_headroom_bytes();
    let exp_interval_ms = req.resolved_decay_interval().as_millis() as u64;
    let exp_rate_bp = req.resolved_decay_rate_bp();
    let exp_reuse = super::diag::IDLE_REUSE_FACTOR_EXPECTED;
    let exp_mode: Option<&'static str> = Some(mode_str(req.resolved_mode()));
    // Requested RAW fields (published verbatim) and the resolved mode.
    if ck.raw_requested_budget != req.budget_bytes
        || ck.raw_requested_headroom != req.headroom_bytes
    {
        super::idle_diag::die(&format!(
            "raw requested budget/headroom ({:?}, {:?}) disagrees with the arm's request config ({:?}, {:?}) for arm {arm:?}",
            ck.raw_requested_budget, ck.raw_requested_headroom,
            req.budget_bytes, req.headroom_bytes
        ));
    }
    if ck.requested_mode != exp_mode || ck.mode_readback != exp_mode {
        super::idle_diag::die(&format!(
            "mode requested {:?} / readback {:?} disagrees with expected {exp_mode:?} for arm {arm:?} (Lazy control vs IdleRelease treatment)",
            ck.requested_mode, ck.mode_readback
        ));
    }
    if ck.saved_budget != exp_saved || ck.effective_budget != exp_effective {
        super::idle_diag::die(&format!(
            "resolved budget (saved {:?}, effective {:?}) disagrees with expected (saved {exp_saved:?}, effective {exp_effective:?}) for arm {arm:?}",
            ck.saved_budget, ck.effective_budget
        ));
    }
    if ck.headroom_bytes != exp_headroom
        || ck.decay_interval_ms != exp_interval_ms
        || ck.decay_rate_bp != exp_rate_bp
        || ck.reuse_factor != exp_reuse
    {
        super::idle_diag::die(&format!(
            "resolved headroom/decay/reuse ({}, {}, {}, {}) disagrees with expected ({exp_headroom}, {exp_interval_ms}, {exp_rate_bp}, {exp_reuse}) for arm {arm:?}",
            ck.headroom_bytes, ck.decay_interval_ms, ck.decay_rate_bp, ck.reuse_factor
        ));
    }
}
