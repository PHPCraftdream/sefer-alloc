//! P623: `decommit_cached_payload` is a mandatory explicit choice
//! (`CachedPayloadDecommit::{Keep, Release}`) — no `Default`, no fallback
//! constant, and every allocator/config constructor takes or forwards the
//! choice. These tests pin the resolution semantics, constructor plumbing,
//! registry first-config-wins behavior and the removal of the old defaults.
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals"
))]

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::registry::config_conflicts_total;
use sefer_alloc::{AllocCore, CachedPayloadDecommit, LargeCacheConfig, Profile, SeferAlloc};

const MIB: usize = 1024 * 1024;

#[test]
fn config_resolution_is_mandatory_and_explicit() {
    let keep = LargeCacheConfig::new(CachedPayloadDecommit::Keep);
    assert!(!keep.resolved_decommit_cached_payload());
    assert!(!keep.dbg_resolved_decommit_cached_payload());

    let release = LargeCacheConfig::new(CachedPayloadDecommit::Release);
    assert!(release.resolved_decommit_cached_payload());
    assert!(release.dbg_resolved_decommit_cached_payload());

    // The explicit setter overrides either constructor choice.
    let keep_overridden =
        LargeCacheConfig::new(CachedPayloadDecommit::Keep).decommit_cached_payload(true);
    assert!(keep_overridden.resolved_decommit_cached_payload());
    assert!(keep_overridden.dbg_resolved_decommit_cached_payload());

    let release_overridden =
        LargeCacheConfig::new(CachedPayloadDecommit::Release).decommit_cached_payload(false);
    assert!(!release_overridden.resolved_decommit_cached_payload());
    assert!(!release_overridden.dbg_resolved_decommit_cached_payload());

    // Preset constructor forwards the mandatory choice.
    let dense_keep = LargeCacheConfig::large_dense(CachedPayloadDecommit::Keep);
    assert!(!dense_keep.resolved_decommit_cached_payload());
    assert!(!dense_keep.dbg_resolved_decommit_cached_payload());

    let dense_release = LargeCacheConfig::large_dense(CachedPayloadDecommit::Release);
    assert!(dense_release.resolved_decommit_cached_payload());
    assert!(dense_release.dbg_resolved_decommit_cached_payload());

    // Profile -> config forwarding takes the same explicit choice.
    let profile_keep = LargeCacheConfig::for_profile(Profile::new(), CachedPayloadDecommit::Keep);
    assert!(!profile_keep.resolved_decommit_cached_payload());

    let profile_release =
        LargeCacheConfig::for_profile(Profile::new(), CachedPayloadDecommit::Release);
    assert!(profile_release.resolved_decommit_cached_payload());

    // Profile::to_config takes the same explicit choice.
    let to_config_keep = Profile::new().to_config(CachedPayloadDecommit::Keep);
    assert!(!to_config_keep.resolved_decommit_cached_payload());

    let to_config_release = Profile::new().to_config(CachedPayloadDecommit::Release);
    assert!(to_config_release.resolved_decommit_cached_payload());
}

#[test]
fn alloc_core_new_takes_the_choice() {
    let keep = AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial Keep");
    assert!(!keep.dbg_decommit_cached_payload());
    drop(keep);

    let release = AllocCore::new(CachedPayloadDecommit::Release).expect("primordial Release");
    assert!(release.dbg_decommit_cached_payload());
    drop(release);
}

/// Binds a fresh thread to `alloc`, performs an 8 MiB Large allocation, reads
/// the bound heap's resolved `decommit_cached_payload` flag, deallocates the
/// block and returns the flag.
fn probe_runtime_decommit_flag(alloc: SeferAlloc) -> bool {
    std::thread::spawn(move || {
        let layout = Layout::from_size_align(8 * MIB, 8).expect("8 MiB layout");
        // SAFETY: `alloc` is a valid GlobalAlloc face and the layout is nonzero.
        let p = unsafe { alloc.alloc(layout) };
        assert!(!p.is_null(), "8 MiB large allocation must succeed");
        // SAFETY: `p` is a live allocation of at least `layout.size()` bytes.
        unsafe {
            *p = 0x5A;
        }
        let flag = alloc
            .dbg_current_large_cache_runtime_config()
            .expect("bound")
            .decommit_cached_payload;
        // SAFETY: `p` came from the matching `alloc` call above.
        unsafe { alloc.dealloc(p, layout) };
        flag
    })
    .join()
    .expect("probe worker")
}

#[test]
fn sefer_alloc_constructors_resolve_expected_values() {
    // Step 1: fresh registry slot claimed by a Release profile chain.
    let c0 = config_conflicts_total();
    let flag = probe_runtime_decommit_flag(SeferAlloc::with_profile(
        Profile::new(),
        CachedPayloadDecommit::Release,
    ));
    assert!(flag, "with_profile(Release) must resolve Release");
    assert_eq!(
        config_conflicts_total(),
        c0,
        "first claim of with_profile(Release) must not count a conflict"
    );

    // Step 2: new(Release) resolves identically to the live Release heap.
    let c1 = config_conflicts_total();
    let flag = probe_runtime_decommit_flag(SeferAlloc::new(CachedPayloadDecommit::Release));
    assert!(flag, "new(Release) must resolve Release");
    assert_eq!(
        config_conflicts_total(),
        c1,
        "new(Release) must resolve identically to the live Release heap"
    );

    // Step 3: new(Keep) resolves differently from the live Release heap: the
    // recycled slot keeps first-claim-wins Release and the mismatch counts one.
    let c2 = config_conflicts_total();
    let flag = probe_runtime_decommit_flag(SeferAlloc::new(CachedPayloadDecommit::Keep));
    assert!(flag, "recycled slot keeps first-claim-wins Release");
    assert_eq!(
        config_conflicts_total(),
        c2 + 1,
        "new(Keep) must resolve differently from the live Release heap"
    );

    // Step 4: with_config(new(Release)) resolves identically again.
    let c3 = config_conflicts_total();
    let flag = probe_runtime_decommit_flag(SeferAlloc::with_config(LargeCacheConfig::new(
        CachedPayloadDecommit::Release,
    )));
    assert!(flag, "with_config(new(Release)) must resolve Release");
    assert_eq!(
        config_conflicts_total(),
        c3,
        "with_config(new(Release)) must resolve identically to the live Release heap"
    );
}

#[cfg(feature = "carve-first")]
#[test]
fn sefer_config_new_takes_choice() {
    use sefer_alloc::SeferConfig;
    assert!(!SeferConfig::new(CachedPayloadDecommit::Keep)
        .large_cache
        .resolved_decommit_cached_payload());
    assert!(SeferConfig::new(CachedPayloadDecommit::Release)
        .large_cache
        .resolved_decommit_cached_payload());
}

#[cfg(feature = "large-dense-levers")]
#[test]
fn sefer_dense_config_new_takes_choice() {
    use sefer_alloc::SeferDenseConfig;
    assert!(!SeferDenseConfig::new(CachedPayloadDecommit::Keep)
        .large_cache
        .resolved_decommit_cached_payload());
    assert!(SeferDenseConfig::new(CachedPayloadDecommit::Release)
        .large_cache
        .resolved_decommit_cached_payload());
}

#[test]
fn source_scan_removed_defaults_and_parameterized_construction() {
    let large_cache_config_src =
        include_str!("../crates/core/sefer-policy/src/large_cache_config.rs");
    let decommit_src =
        include_str!("../crates/core/sefer-policy/src/large_cache_config/decommit.rs");
    let cached_payload_decommit_src = include_str!(
        "../crates/core/sefer-policy/src/large_cache_config/cached_payload_decommit.rs"
    );
    let large_dense_src =
        include_str!("../crates/core/sefer-policy/src/large_cache_config/large_dense.rs");
    let p619_doc_src = include_str!(
        "../crates/core/sefer-policy/src/large_cache_config/docs/p619_decommit_cached_payload.md"
    );
    let profile_src = include_str!("../crates/core/sefer-policy/src/policy/profile.rs");

    for (name, source) in [
        ("large_cache_config.rs", large_cache_config_src),
        ("decommit.rs", decommit_src),
        ("cached_payload_decommit.rs", cached_payload_decommit_src),
        ("large_dense.rs", large_dense_src),
        ("p619_decommit_cached_payload.md", p619_doc_src),
        ("profile.rs", profile_src),
    ] {
        assert!(
            !source.contains("DEFAULT_DECOMMIT_CACHED_PAYLOAD"),
            "{name} must not reference the removed default-flag constant"
        );
    }

    // Ignore doc-comment prose ("`impl Default for LargeCacheConfig` ...
    // were removed") and check the actual code declarations.
    let large_cache_config_code = large_cache_config_src
        .lines()
        .filter(|line| !line.trim_start().starts_with("//"))
        .collect::<Vec<_>>()
        .join("\n");
    assert!(
        !large_cache_config_code.contains("impl Default for LargeCacheConfig"),
        "LargeCacheConfig must not implement Default"
    );
    // The file legitimately declares `DEFAULT_*` constants, so require that
    // no const is named exactly `DEFAULT` (the removed `LargeCacheConfig::DEFAULT`).
    assert!(
        !large_cache_config_code
            .split("pub const DEFAULT")
            .skip(1)
            .any(|rest| !matches!(
                rest.chars().next(),
                Some(c) if c.is_ascii_alphanumeric() || c == '_'
            )),
        "LargeCacheConfig::DEFAULT associated constant must be removed"
    );
    assert!(large_cache_config_code.contains("pub const fn new(choice: CachedPayloadDecommit)"));
    assert!(large_cache_config_code.contains("pub const fn for_profile("));

    assert!(!cached_payload_decommit_src.contains("impl Default"));
    let derive_line = cached_payload_decommit_src
        .lines()
        .find(|line| line.trim_start().starts_with("#[derive("))
        .expect("CachedPayloadDecommit derive line");
    assert!(
        !derive_line.contains("Default"),
        "CachedPayloadDecommit derive must not include Default: {derive_line}"
    );

    assert!(
        profile_src.contains("pub const fn to_config(self, choice: CachedPayloadDecommit)"),
        "Profile::to_config must take the mandatory choice"
    );
    assert!(
        large_dense_src.contains("pub const fn large_dense(choice: CachedPayloadDecommit)"),
        "LargeCacheConfig::large_dense must take the mandatory choice"
    );
}
