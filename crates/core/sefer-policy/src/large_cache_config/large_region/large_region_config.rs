//! [`LargeRegionConfig`].

use super::LargeRegionMode;

/// The knobs of the shared Large regions; unset fields take the defaults.
/// Invalid values are rounded or clamped, never rejected.
///
/// Regions exist on 64-bit Linux with 4 KiB pages only.
#[non_exhaustive]
#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub struct LargeRegionConfig {
    /// Where Large blocks go. Default `Auto`, which waits until the program is
    /// seen to write its blocks densely; `Always` skips that and uses more
    /// memory if it does not.
    pub mode: Option<LargeRegionMode>,
    /// Size of one shared mapping: it costs address space at once and memory
    /// only where blocks are written. Default 256 MiB, 64 MiB to 1 GiB,
    /// rounded down to a power of two. A mapping the system refuses (address
    /// space, commit or lock limit) is not an error: the block gets its own
    /// mapping. Under `mlockall` a mapping is locked whole, so choose a small
    /// size or set [`max_bytes`](field@Self::max_bytes) to 0.
    pub region_bytes: Option<usize>,
    /// The most address space one heap may hold in regions. Blocks that do
    /// not fit get their own mapping, as without this feature. Default 4 GiB,
    /// whole regions, 1 to 64; `0` switches regions off.
    pub max_bytes: Option<usize>,
    /// Larger blocks keep their own mapping. Default 32 MiB, 1 MiB to half a
    /// region, rounded down to 64 KiB.
    pub max_block_bytes: Option<usize>,
    /// Free region memory one heap keeps resident, rounded down to 2 MiB;
    /// `0` returns free memory at once. Unset, it is `headroom_bytes` plus a
    /// share of the `peak-retention` budget up to the recent peak; a small
    /// explicit value makes a dense program slower than without regions.
    pub idle_bytes: Option<usize>,
}

impl LargeRegionConfig {
    /// Default of [`region_bytes`](field@Self::region_bytes).
    pub const DEFAULT_REGION_BYTES: usize = 256 << 20;
    /// Default of [`max_block_bytes`](field@Self::max_block_bytes).
    pub const DEFAULT_MAX_BLOCK_BYTES: usize = 32 << 20;

    /// Every knob unset.
    #[must_use]
    pub const fn new() -> Self {
        Self {
            mode: None,
            region_bytes: None,
            max_bytes: None,
            max_block_bytes: None,
            idle_bytes: None,
        }
    }

    /// Set [`mode`](field@Self::mode).
    #[must_use]
    pub const fn mode(mut self, mode: LargeRegionMode) -> Self {
        self.mode = Some(mode);
        self
    }

    /// Set [`region_bytes`](field@Self::region_bytes).
    #[must_use]
    pub const fn region_bytes(mut self, bytes: usize) -> Self {
        self.region_bytes = Some(bytes);
        self
    }

    /// Set [`max_bytes`](field@Self::max_bytes).
    #[must_use]
    pub const fn max_bytes(mut self, bytes: usize) -> Self {
        self.max_bytes = Some(bytes);
        self
    }

    /// Set [`max_block_bytes`](field@Self::max_block_bytes).
    #[must_use]
    pub const fn max_block_bytes(mut self, bytes: usize) -> Self {
        self.max_block_bytes = Some(bytes);
        self
    }

    /// Set [`idle_bytes`](field@Self::idle_bytes).
    #[must_use]
    pub const fn idle_bytes(mut self, bytes: usize) -> Self {
        self.idle_bytes = Some(bytes);
        self
    }
}
