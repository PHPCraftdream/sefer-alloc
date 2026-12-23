//! `DenseLargeGateStats` — what one heap's dense-Large gate has done.

/// Counters and state of one heap's gate (feature `dense-large-huge`).
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct DenseLargeGateStats {
    /// The platform, the host's mode and the heap's configuration allow the
    /// gate. `false` until the first fresh Large reservation decides it.
    pub eligible: bool,
    /// Fresh Large mappings are being advised (Windows: 64 KiB pages).
    pub open: bool,
    /// Checks taken while open (a fresh mapping left unadvised to be judged).
    pub checks: u32,
    /// Blocks judged, and how many of them were dense.
    pub samples: u32,
    pub dense_samples: u32,
    pub opened: u32,
    pub closed: u32,
    /// Bytes the kernel accepted advice for because of the gate; on Windows,
    /// bytes of Large mappings reserved with 64 KiB pages.
    pub advised_bytes: u64,
}
