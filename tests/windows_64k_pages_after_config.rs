//! `LargeCacheConfig::windows_64k_pages_after_segments`: resolution of the
//! threshold on every target.
#![cfg(all(
    feature = "alloc-decommit",
    feature = "windows-64k-pages",
    feature = "internals"
))]

use sefer_alloc::alloc_core::large_cache_config::DEFAULT_WINDOWS_64K_PAGES_AFTER_SEGMENTS;
use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig};

fn config() -> LargeCacheConfig {
    LargeCacheConfig::new(CachedPayloadDecommit::Keep)
}

fn resolved(segments: usize) -> usize {
    config()
        .windows_64k_pages_after_segments(segments)
        .resolved_windows_64k_pages_after_segments()
}

/// Mutant: another default, for example `1` or `32`.
#[test]
fn default_is_the_thirty_third_segment() {
    assert_eq!(DEFAULT_WINDOWS_64K_PAGES_AFTER_SEGMENTS, 33);
    assert_eq!(config().windows_64k_pages_after_segments, None);
    assert_eq!(config().resolved_windows_64k_pages_after_segments(), 33);
}

/// Mutant: the setter ignored, or `0` replaced by the default.
#[test]
fn explicit_values_and_zero_are_kept() {
    for n in [0usize, 1, 3, 33, 1 << 20, u32::MAX as usize] {
        assert_eq!(resolved(n), n, "threshold {n}");
    }
}

/// Mutant: no clamp, or a clamp to `u32::MAX` instead of "never".
#[test]
#[cfg(target_pointer_width = "64")]
fn above_u32_means_never() {
    assert_eq!(resolved(u32::MAX as usize + 1), 0);
    assert_eq!(resolved(usize::MAX), 0);
}
