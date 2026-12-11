//! Pre-native diagnostic position and source class, not a mapping capability.
#![forbid(unsafe_code)]

#[derive(Clone, Copy, Debug)]
pub struct AdviceReleaseMarker {
    pub(crate) begin: u64,
    pub(crate) large: bool,
    /// P422/task #391: owner release-cause tag consumed from the pending
    /// thread-local at `release_begin` time (`0` = unspecified). Encoded into
    /// the RELEASED event at `release_end`; never affects release outcome.
    /// Idle feature OFF: these fields do not exist and the marker layout is
    /// the original version-1 two-field struct.
    #[cfg(feature = "large-cache-idle-release")]
    pub(crate) cause: u8,
    /// P422/task #391: owner-reported physical usable size consumed with the
    /// cause (`0` = unreported). Distinct from the captured mapping length.
    #[cfg(feature = "large-cache-idle-release")]
    pub(crate) usable_size: usize,
}
