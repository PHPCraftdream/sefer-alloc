//! `windows-64k-pages`: the one setting of when small segments start to use
//! 64 KiB pages, with its default.

/// Default of
/// [`windows_64k_pages_after_segments`](field@crate::large_cache_config::LargeCacheConfig::windows_64k_pages_after_segments):
/// the first 32 ordinary small segments (128 MiB) keep 4 KiB pages.
pub const DEFAULT_WINDOWS_64K_PAGES_AFTER_SEGMENTS: usize = 33;

#[cfg(feature = "alloc-decommit")]
impl crate::large_cache_config::LargeCacheConfig {
    /// Set from which ordinary small segment on (4 MiB each) 64-bit Windows
    /// uses 64 KiB pages.
    ///
    /// The count is of reservations made by the whole process, not of live
    /// segments; the primordial segment is not counted. `1` uses 64 KiB
    /// pages from the first ordinary segment, `0` never does, values above
    /// `u32::MAX` act as `0`. Default: 33, so a program below 128 MiB of
    /// small segments pays nothing.
    ///
    /// The price of a 64 KiB segment: touching one byte brings in 64 KiB of
    /// resident memory instead of 4 KiB.
    ///
    /// Process-wide, first config wins: a later differing value is ignored.
    /// Threads reserving at the same moment may each see the same count, so
    /// the start can be late by a few segments. No effect off 64-bit
    /// Windows, with `numa-aware` or with `small-segment-lazy-commit`.
    #[must_use]
    #[inline]
    pub const fn windows_64k_pages_after_segments(mut self, segments: usize) -> Self {
        self.windows_64k_pages_after_segments = Some(segments);
        self
    }

    /// The threshold of this config: the default when unset, `0` for "never".
    #[must_use]
    #[inline]
    pub const fn resolved_windows_64k_pages_after_segments(&self) -> usize {
        let n = match self.windows_64k_pages_after_segments {
            Some(v) => v,
            None => DEFAULT_WINDOWS_64K_PAGES_AFTER_SEGMENTS,
        };
        if n > u32::MAX as usize {
            0
        } else {
            n
        }
    }
}
