//! Task #343 Stage B v1: the process-wide runtime huge-page policy setter /
//! versioned snapshot. The process-global policy scenarios are mutually
//! exclusive by target: Linux exercises the full runtime policy and positive
//! advice, Android exercises code-supported positive advice (unmeasured), and
//! other OSes exercise the unsupported-platform no-op. Physical huge-page
//! backing is never asserted — per-origin attempt/submitted-byte telemetry
//! (`dbg_fresh_advice_telemetry`) is the oracle, never `dbg_large_cache_hits`.

#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "numa-aware"),
    not(miri)
))]

#[cfg(not(miri))]
use std::alloc::Layout;

#[cfg(all(target_os = "linux", not(miri)))]
use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpTuple;
use sefer_alloc::{
    alloc_core::policy::large_thp_runtime::{ThpPolicyRuntime, ThpRuntime},
    AllocCore, HugePagePolicy, HugePagePolicyError, LargeThpMode,
};
#[cfg(all(target_os = "linux", not(miri)))]
use sefer_alloc::{HugePagePolicySnapshot, LargeThpGradient, ThpExtent, ThpOrigins};

const MIB: usize = 1024 * 1024;
#[cfg(all(target_os = "linux", not(miri)))]
fn extent_layout() -> Layout {
    let page = aligned_vmem::page_size();
    assert!(page.is_power_of_two() && page <= 2 * MIB && (2 * MIB).is_multiple_of(page));
    Layout::from_size_align(2 * MIB - 1, 2 * MIB).unwrap()
}

/// A fresh Large request above the 8 MiB advice minimum of the scenario's policies (alignment below the
/// segment size, so it takes the unbiased fresh-reservation path).
#[cfg(not(miri))]
fn big() -> Layout {
    Layout::from_size_align(16 * MIB, 8).unwrap()
}

fn policy(mode_off: bool, min: usize, budget: usize) -> HugePagePolicy {
    // Off/Always are switched through the builder; the platform default
    // (Always on supported Linux) is only relevant to the default policy.
    let base = HugePagePolicy::new().min_bytes(min).budget_bytes(budget);
    if mode_off {
        base.mode(LargeThpMode::Off)
    } else {
        base.mode(LargeThpMode::Always)
    }
}

fn advised_total() -> u64 {
    AllocCore::dbg_thp_advised_bytes_total()
}

fn charged_total() -> u64 {
    AllocCore::dbg_thp_charged_total()
}

fn ledger_used() -> u64 {
    AllocCore::dbg_thp_ledger_used() as u64
}

/// `[origin][field]` fresh-advice telemetry: attempts and submitted bytes
/// per origin. Index 0 = `Alloc`, 1 = `ReallocMove`.
fn fresh_telemetry() -> [[u64; 2]; 2] {
    ThpRuntime::dbg_fresh_advice_telemetry()
}

/// Linux THP behavior and the complete process-global policy scenario live
/// only here, gated below. Android and unsupported OS behavior have their
/// own mutually exclusive scenarios so process-global state cannot collide.
#[cfg(all(target_os = "linux", not(miri)))]
#[test]
fn runtime_policy_versions_snapshot_budget_and_fresh_path() {
    // Stage-A first-config tuple: explicitly publish one through the
    // config-tuple runtime BEFORE the first setter publication (first
    // publication wins, no `thp_tuple_conflicts` entry is counted). The
    // public getter must report version 0 — the SETTER has not published —
    // but the EFFECTIVE policy: the published config tuple, converted via
    // `HugePagePolicy::from_tuple`, not the default tuple.
    let config_tuple = {
        let mut thp = ThpTuple::DEFAULT;
        thp.mode = LargeThpMode::Always;
        thp.min_bytes = 4 * MIB;
        thp.budget_bytes = 2 * MIB;
        thp.gradient = LargeThpGradient::EAGER;
        thp.extent = ThpExtent::PayloadPrefix;
        thp.origins = ThpOrigins::Both;
        thp.huge_page_realloc_min_bytes = None;
        thp
    };

    assert!(
        ThpRuntime::publish(&config_tuple),
        "the first-config tuple publishes without conflict"
    );
    let pre: HugePagePolicySnapshot = sefer_alloc::SeferAlloc::huge_page_policy();
    assert_eq!(pre.version(), 0, "the SETTER has not published yet");
    assert_eq!(ThpPolicyRuntime::current_version(), 0);
    assert_eq!(
        pre.policy(),
        HugePagePolicy::from_tuple(config_tuple),
        "getter version 0 reports the effective first-config tuple"
    );
    // Stage-A config-gradient rule: with no setter publication, a version-0
    // observation still resolves coherently to the unpublished snapshot —
    // the Auto training path keeps its own descriptor-0 semantics.
    let token = ThpPolicyRuntime::encode_observation_token(1, 0);
    let (token_version, legacy_token) = ThpPolicyRuntime::decode_observation_token(token);
    assert_eq!((token_version, legacy_token), (0, 1));
    assert!(ThpPolicyRuntime::observation_is_current(token_version));
    assert_eq!(ThpRuntime::current().gradient, LargeThpGradient::EAGER);
    assert_eq!(
        ThpPolicyRuntime::coherent_snapshot_for(0),
        Some(HugePagePolicySnapshot::unpublished()),
        "v0 with no publication is coherent and unpublished for Auto training"
    );

    // from_config resolution equals the builder form of the same knobs.
    let cfg = sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(LargeThpMode::Always)
        .huge_page_block_min_bytes(4 * MIB)
        .huge_page_budget_bytes(2 * MIB);
    assert_eq!(
        HugePagePolicy::from_config(cfg),
        HugePagePolicy::new()
            .mode(LargeThpMode::Always)
            .min_bytes(4 * MIB)
            .budget_bytes(2 * MIB)
    );

    // First publication: values round-trip through the snapshot.
    let pre_setter = sefer_alloc::SeferAlloc::huge_page_policy();
    let v1 = sefer_alloc::SeferAlloc::set_huge_page_policy(policy(true, 4 * MIB, 0))
        .expect("first publication");
    assert_eq!(v1, pre_setter.version() + 1);
    let s1 = sefer_alloc::SeferAlloc::huge_page_policy();
    assert_eq!(s1.version(), v1);
    assert_eq!(ThpPolicyRuntime::current_version(), v1);
    assert_eq!(s1.policy(), policy(true, 4 * MIB, 0));
    assert!(ThpPolicyRuntime::observation_is_current(v1));
    assert!(!ThpPolicyRuntime::observation_is_current(0));
    // After the setter, version 0 no longer resolves to a coherent policy;
    // the private owner consumer also checks currentness before learning. A
    // direct consumption call requires a live SegmentHeader-owned mapping,
    // so no Segment-less synthetic consumption is attempted here.

    // Second publication: strictly monotonic versions, new values visible.
    let v2 = sefer_alloc::SeferAlloc::set_huge_page_policy(policy(false, 8 * MIB, 8 * MIB))
        .expect("second publication");
    assert_eq!(v2, v1 + 1);
    let s2 = sefer_alloc::SeferAlloc::huge_page_policy();
    assert_eq!(s2.version(), v2);
    assert_eq!(s2.policy(), policy(false, 8 * MIB, 8 * MIB));

    // Fresh Large advice follows the runtime snapshot.
    // A knobless config publishes no first-config tuple; the fresh path
    // must use the RUNTIME snapshot (Always, min 8 MiB, budget 8 MiB).
    let mut core = AllocCore::new_with_config(sefer_alloc::LargeCacheConfig::new(
        sefer_alloc::CachedPayloadDecommit::Keep,
    ))
    .expect("primordial");
    // Disable the large cache for the whole scenario: with a zero byte
    // budget every deposit is budget-infeasible, so `dbg_large_cache_used()`
    // stays 0 and every later phase's request is a FRESH Large reservation,
    // never a Large-cache hit after earlier deallocations. The deliberate
    // cache-hit (in-place) checks below re-enable the cache around
    // themselves through this same API.
    core.dbg_set_large_cache_budget(Some(0));
    assert_eq!(core.dbg_large_cache_used(), 0, "the cache starts empty");
    // Telemetry oracle: exactly one fresh-advice ATTEMPT at the Alloc
    // origin (ReallocMove stays silent), with SUBMITTED bytes — requested
    // from the kernel, counted before the outcome is known — bounded by the
    // reservation snapshot's 8 MiB budget. The kernel is never required to
    // accept the advice, so accepted/kernel-actual bytes are never asserted.
    let reservation_budget = (8 * MIB) as u64;
    let before = fresh_telemetry();
    let before_advised = advised_total();
    let before_charged = charged_total();
    let before_ledger = ledger_used();
    let a = core.alloc(big());
    assert!(!a.is_null());
    assert!(
        advised_total() >= before_advised,
        "the cumulative advised-bytes counter never decreases"
    );
    // Linux positive-advice coverage for a matching Always fresh mapping:
    // one Alloc-origin attempt and positive submitted bytes, independent of
    // whether the kernel accepts or backs the advice.
    let t1 = fresh_telemetry();
    assert_eq!(t1[0][0], before[0][0] + 1, "one fresh-advice attempt");
    assert_eq!(t1[1][0], before[1][0], "the ReallocMove origin is silent");
    let submitted1 = t1[0][1] - before[0][1];
    assert!(
        submitted1 > 0,
        "the Always snapshot advises the fresh mapping"
    );
    assert!(
        submitted1 <= reservation_budget,
        "submitted bytes are bounded by the reservation snapshot's budget"
    );
    // Ledger usage and cumulative charges track the exact submitted-byte
    // reservation, in the same domain; neither asserts kernel acceptance.
    let ledger_delta = ledger_used() - before_ledger;
    let charge_delta = charged_total() - before_charged;
    assert_eq!(ledger_delta, charge_delta);
    assert_eq!(ledger_delta, submitted1);
    assert!(ledger_delta > 0 && ledger_delta <= reservation_budget);
    let held = ledger_used();
    let held_charged = charged_total();

    // Policy change: Off. Affects NEW fresh mappings only; the ledger
    // and the existing charge are preserved, never reset.
    let v3 = sefer_alloc::SeferAlloc::set_huge_page_policy(policy(true, 0, 0))
        .expect("third publication");
    assert!(v3 > v2);
    assert_eq!(ledger_used(), held, "the ledger is never reset");
    assert_eq!(
        charged_total(),
        held_charged,
        "existing charges are preserved"
    );

    let after_off = fresh_telemetry();
    assert_eq!(
        core.dbg_large_cache_used(),
        0,
        "no cached slot can serve b: it is a fresh reservation"
    );
    let b = core.alloc(big());
    assert!(!b.is_null());
    assert_eq!(
        fresh_telemetry(),
        after_off,
        "an Off snapshot never attempts advice"
    );

    // Cache-hit reuse is not re-advised: policy affects new mappings
    // only. (Both mappings stay live; only `a` is freed and reused.)
    // Re-enable the cache so the freed mapping is deposited, verify the
    // deposit via `dbg_large_cache_used`, then restore the zero budget.
    core.dbg_set_large_cache_budget(None);
    // SAFETY: `a` is live with its original layout.
    unsafe { core.dealloc(a, big()) };
    assert!(
        core.dbg_large_cache_used() > 0,
        "the freed mapping was deposited into the cache"
    );
    let before_reuse = fresh_telemetry();
    let a2 = core.alloc(big());
    assert_eq!(a2, a, "the cached mapping is reused");
    assert_eq!(
        fresh_telemetry(),
        before_reuse,
        "cache reuse is in-place: no new advice attempt, no submitted bytes"
    );
    core.dbg_set_large_cache_budget(Some(0));

    // Back to Always (version 4): only NEW mappings pick it up.
    let v4 = sefer_alloc::SeferAlloc::set_huge_page_policy(policy(false, 8 * MIB, 0))
        .expect("fourth publication");
    assert!(v4 > v3);
    let before4 = fresh_telemetry();
    assert_eq!(
        core.dbg_large_cache_used(),
        0,
        "no cached slot can serve c: it is a fresh reservation"
    );
    let c = core.alloc(big());
    assert!(!c.is_null());
    let t4 = fresh_telemetry();
    assert_eq!(
        t4[0][0],
        before4[0][0] + 1,
        "the new fresh mapping attempts advice"
    );
    assert!(
        t4[0][1] > before4[0][1],
        "the new fresh mapping submits positive advice bytes"
    );
    assert_eq!(ledger_used(), held, "unbudgeted advice adds no charge");

    // SAFETY: all live with their original layouts.
    unsafe {
        core.dealloc(a2, big());
        core.dealloc(b, big());
        core.dealloc(c, big());
    }
    // Returned charges: the ledger back to zero after the budgeted
    // mapping's terminal release, and the getter still reports version 4.
    assert_eq!(ledger_used(), 0);
    assert_eq!(
        charged_total(),
        held_charged,
        "cumulative charges remain historical"
    );

    // With 2 MiB alignment the production large-payload offset rounds to
    // 2 MiB. The request ends one byte below 4 MiB; exact-span usable rounds
    // up to 4 MiB, while PayloadPrefix's 2 MiB granule floor is 2 MiB.
    let extent_layout = extent_layout();
    assert_eq!(extent_layout.align(), 2 * MIB);
    assert!(
        extent_layout.align() < 4 * MIB,
        "2 MiB is below SEGMENT (4 MiB)"
    );
    let v5 = sefer_alloc::SeferAlloc::set_huge_page_policy(
        policy(false, 0, 0).extent(ThpExtent::UsablePrefix),
    )
    .expect("fifth publication");
    assert!(v5 > v4);
    assert_eq!(
        sefer_alloc::SeferAlloc::huge_page_policy()
            .policy()
            .extent_value(),
        ThpExtent::UsablePrefix
    );
    let (before_attempts, before_submitted) = {
        let t = fresh_telemetry();
        (t[0][0], t[0][1])
    };
    assert_eq!(
        core.dbg_large_cache_used(),
        0,
        "no cached slot can serve e: it is a fresh reservation"
    );
    let e = core.alloc(extent_layout);
    assert!(!e.is_null());
    let t5 = fresh_telemetry();
    assert_eq!(
        t5[0][0],
        before_attempts + 1,
        "exactly one fresh-advice attempt for the new fresh reservation"
    );
    // The checked setup has payload_end = 4 MiB - 1; exact-span usable
    // page-rounds to 4 MiB, while the PayloadPrefix granule floor stays 2 MiB.
    let payload_end = 2 * MIB + extent_layout.size();
    assert_eq!(payload_end, 4 * MIB - 1);
    let usable_bytes = payload_end.div_ceil(aligned_vmem::page_size()) * aligned_vmem::page_size();
    let usable_prefix_floor = usable_bytes / (2 * MIB) * (2 * MIB);
    let payload_prefix_floor = payload_end / (2 * MIB) * (2 * MIB);
    assert_eq!(payload_prefix_floor, 2 * MIB);
    assert_eq!(usable_prefix_floor, 4 * MIB);
    assert_eq!(
        t5[0][1] - before_submitted,
        usable_prefix_floor as u64,
        "UsablePrefix submits 4 MiB; the PayloadPrefix control geometry is 2 MiB"
    );
    // Reuse of the freed mapping is the in-place path: no attempt delta.
    // Re-enable the cache for the deposit, verify it, restore the budget.
    core.dbg_set_large_cache_budget(None);
    // SAFETY: `e` is live with its original layout.
    unsafe { core.dealloc(e, extent_layout) };
    assert!(
        core.dbg_large_cache_used() > 0,
        "the freed mapping was deposited into the cache"
    );
    let before_reuse5 = fresh_telemetry();
    let e2 = core.alloc(extent_layout);
    assert_eq!(e2, e, "the cached mapping is reused");
    assert_eq!(
        fresh_telemetry(),
        before_reuse5,
        "cache reuse performs no new advice attempt under any extent"
    );
    core.dbg_set_large_cache_budget(Some(0));
    // SAFETY: `e2` is live with its original layout.
    unsafe { core.dealloc(e2, extent_layout) };

    // ---- origins coverage (version 6): ReallocMoveOnly filters the Alloc
    // origin out BEFORE any branch that would touch the mapping, so a
    // fresh allocation attempts nothing (no counter delta at either
    // origin), and the getter round-trips the origin value.
    let v6 = sefer_alloc::SeferAlloc::set_huge_page_policy(
        policy(false, 8 * MIB, 0).origins(ThpOrigins::ReallocMoveOnly),
    )
    .expect("sixth publication");
    assert!(v6 > v5);
    assert_eq!(
        sefer_alloc::SeferAlloc::huge_page_policy()
            .policy()
            .origins_value(),
        ThpOrigins::ReallocMoveOnly
    );
    let before6 = fresh_telemetry();
    assert_eq!(
        core.dbg_large_cache_used(),
        0,
        "no cached slot can serve o: it is a fresh reservation"
    );
    let o = core.alloc(big());
    assert!(!o.is_null());
    assert_eq!(
        fresh_telemetry(),
        before6,
        "an Alloc-origin reservation never attempts under ReallocMoveOnly"
    );
    // Drive the actual Large realloc move leg by growing far beyond the
    // original reservation capacity. The destination must be advised only
    // at ReallocMove origin under this policy.
    let before_move = fresh_telemetry();
    // SAFETY: `o` is a live Large block with this exact layout and remains
    // uniquely owned by `core` for the realloc call. The zero cache budget
    // ensures the destination cannot be reused from the Large cache.
    let moved = unsafe { core.realloc(o, big(), 256 * MIB) };
    assert!(!moved.is_null());
    assert_ne!(moved, o, "growth beyond reserved capacity moves the block");
    let after_move = fresh_telemetry();
    // It must be attributed only to ReallocMove, exactly once, under the
    // active ReallocMoveOnly policy.
    assert_eq!(
        after_move[0][0], before_move[0][0],
        "no Alloc-origin attempt"
    );
    assert_eq!(
        after_move[1][0],
        before_move[1][0] + 1,
        "one ReallocMove attempt"
    );
    assert!(
        after_move[1][1] > before_move[1][1],
        "move submits positive advice bytes"
    );
    // SAFETY: `moved` is live with its new 256 MiB layout.
    unsafe { core.dealloc(moved, Layout::from_size_align(256 * MIB, 8).unwrap()) };
    // AllocOnly (version 7) admits the Alloc origin again; the ReallocMove
    // origin stays silent for a fresh allocation.
    let v7 = sefer_alloc::SeferAlloc::set_huge_page_policy(
        policy(false, 8 * MIB, 0).origins(ThpOrigins::AllocOnly),
    )
    .expect("seventh publication");
    assert!(v7 > v6);
    assert_eq!(
        sefer_alloc::SeferAlloc::huge_page_policy()
            .policy()
            .origins_value(),
        ThpOrigins::AllocOnly
    );
    let before7_alloc = fresh_telemetry()[0][0];
    assert_eq!(
        core.dbg_large_cache_used(),
        0,
        "no cached slot can serve o2: it is a fresh reservation"
    );
    let o2 = core.alloc(big());
    assert!(!o2.is_null());
    assert_eq!(
        fresh_telemetry()[0][0],
        before7_alloc + 1,
        "AllocOnly admits the Alloc origin"
    );
    // SAFETY: `o2` is live with its original layout.
    unsafe { core.dealloc(o2, big()) };

    // ---- gradient-source rule (version 8): the runtime publication can
    // carry a gradient different from the first-config tuple's. A token
    // for the published version resolves coherently to THAT gradient;
    // a version-0 token after a publication resolves to None (stale),
    // so the config gradient can never be applied to a runtime
    // observation or vice versa.
    let runtime_gradient = LargeThpGradient::CAUTIOUS;
    let v8 = sefer_alloc::SeferAlloc::set_huge_page_policy(
        policy(false, 8 * MIB, 0).gradient(runtime_gradient),
    )
    .expect("eighth publication");
    assert!(v8 > v7);
    let config_gradient = ThpRuntime::current().gradient;
    assert_ne!(
        config_gradient, runtime_gradient,
        "the scenario requires distinct configured/runtime gradients"
    );
    let coherent = ThpPolicyRuntime::coherent_snapshot_for(v8).expect("coherent for v8");
    assert_eq!(coherent.version(), v8);
    assert_eq!(
        ThpPolicyRuntime::observation_gradient(v8),
        Some(runtime_gradient),
        "a v8 token resolves its published gradient"
    );
    assert_eq!(
        ThpPolicyRuntime::observation_gradient(0),
        None,
        "a v0 token after a publication is stale: no config-gradient training"
    );
    assert!(
        !ThpPolicyRuntime::observation_is_current(0),
        "a version-0 Auto observation is stale after runtime publication"
    );
    assert_eq!(
        ThpPolicyRuntime::coherent_snapshot_for(v8 + 1),
        None,
        "a future-version token is stale"
    );
    assert_eq!(sefer_alloc::SeferAlloc::huge_page_policy().version(), v8);
}

/// Android surface: the policy setter publishes and the fresh Large path
/// submits positive advice bytes. Kernel acceptance/backing is not asserted;
/// this code-supported platform remains unmeasured. Process-global state is
/// isolated by this target-specific test binary scenario.
#[cfg(all(target_os = "android", not(miri)))]
#[test]
fn runtime_policy_advises_fresh_large_on_android() {
    let mut core = AllocCore::new_with_config(sefer_alloc::LargeCacheConfig::new(
        sefer_alloc::CachedPayloadDecommit::Keep,
    ))
    .expect("primordial");
    let always = policy(false, 4 * MIB, 0);
    sefer_alloc::SeferAlloc::set_huge_page_policy(always).expect("publish Always policy");

    let before_reserved = AllocCore::dbg_segments_reserved_total();
    let before = fresh_telemetry();
    let ptr = core.alloc(big());
    assert!(!ptr.is_null());
    // SAFETY: `ptr` is a live allocation returned by this `AllocCore`.
    unsafe { ptr.write(0xA5) };
    let after = fresh_telemetry();
    assert!(AllocCore::dbg_segments_reserved_total() - before_reserved >= 1);
    assert_eq!(
        after[0][0],
        before[0][0] + 1,
        "one fresh Alloc advice attempt"
    );
    assert!(
        after[0][1] > before[0][1],
        "positive bytes submitted for advice"
    );
    // SAFETY: `ptr` is live with its original layout.
    unsafe { core.dealloc(ptr, big()) };
}

/// Other non-Linux targets keep the API surface but the fresh Large advice
/// path is an unsupported-platform no-op. This scenario still allocates and
/// releases a real fresh Large mapping to ensure that the no-op is not a blind
/// setter-only test.
#[cfg(all(not(any(target_os = "linux", target_os = "android")), not(miri)))]
#[test]
fn runtime_policy_apis_are_noops_on_unsupported_os() {
    let pre = sefer_alloc::SeferAlloc::huge_page_policy();
    assert_eq!(pre.version(), 0, "no setter has published yet");
    assert_eq!(pre.policy(), HugePagePolicy::new());
    let v1 = sefer_alloc::SeferAlloc::set_huge_page_policy(policy(false, 4 * MIB, 0))
        .expect("publish Always policy");
    assert!(v1 > pre.version());
    assert_eq!(
        sefer_alloc::SeferAlloc::huge_page_policy().policy(),
        policy(false, 4 * MIB, 0)
    );

    let mut core = AllocCore::new_with_config(sefer_alloc::LargeCacheConfig::new(
        sefer_alloc::CachedPayloadDecommit::Keep,
    ))
    .expect("primordial");

    let before_reserved = AllocCore::dbg_segments_reserved_total();
    let ptr = core.alloc(big());
    assert!(!ptr.is_null());
    // SAFETY: `ptr` is a live allocation returned by this `AllocCore`.
    unsafe { ptr.write(0xA5) };
    assert!(AllocCore::dbg_segments_reserved_total() - before_reserved >= 1);
    // SAFETY: `ptr` is live with its original layout.
    unsafe { core.dealloc(ptr, big()) };

    assert_eq!(advised_total(), 0);
    assert_eq!(charged_total(), 0);
    assert_eq!(ledger_used(), 0);
    assert_eq!(fresh_telemetry(), [[0, 0], [0, 0]]);
}

/// The version range is bounded, never wraps: the pure version planner
/// refuses the first version past `MAX_VERSION` (the setter reports
/// `VersionExhausted` instead of wrapping). No globals, no atomics.
#[test]
fn version_range_never_wraps() {
    use sefer_alloc::alloc_core::policy::large_thp_runtime::runtime_policy::ThpPolicyCell;
    assert_eq!(ThpPolicyCell::plan_version(0), Ok(1));
    assert_eq!(
        ThpPolicyCell::plan_version(u32::MAX as u64 - 1),
        Ok(u32::MAX as u64)
    );
    assert_eq!(ThpPolicyCell::plan_version(u32::MAX as u64), Err(()));
    // The setter maps the pure refusal onto the public error.
    assert_eq!(
        u64::from(ThpPolicyCell::MAX_VERSION == u32::MAX as u64),
        1,
        "the version bound matches the 32-bit Auto observation-token field"
    );
    let _ = HugePagePolicyError::VersionExhausted;
}

/// The Auto control-observation token codec round-trips and preserves the
/// pre-Stage-B raw encoding for version 0 (no setter publication).
#[test]
fn observation_token_codec_round_trips() {
    for legacy in [0u64, 1, 6, 9, 14] {
        assert_eq!(
            ThpPolicyRuntime::decode_observation_token(legacy),
            (0, legacy),
            "a raw pre-Stage-B token decodes to version 0 and itself"
        );
        let encoded = ThpPolicyRuntime::encode_observation_token(legacy, 7);
        assert_eq!(
            ThpPolicyRuntime::decode_observation_token(encoded),
            (7, legacy)
        );
    }
    // The setter's version bound keeps every publishable version encodable.
    let max = ThpPolicyRuntime::encode_observation_token(14, u32::MAX as u64);
    assert_eq!(
        ThpPolicyRuntime::decode_observation_token(max),
        (u32::MAX as u64, 14)
    );
}
