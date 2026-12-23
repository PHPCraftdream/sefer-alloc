//! [`ResolvedLargeRegion`].

use super::LargeRegionMode;

/// The values a config resolves to. 8 bytes, comparable. Mode `Off` has every
/// other value zero, so two switched-off configs are equal.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ResolvedLargeRegion {
    mode: LargeRegionMode,
    /// `log2` of the region size, `26..=30`; `0` when off.
    region_shift: u8,
    /// `1..=64`.
    max_regions: u8,
    uses_share: bool,
    /// In 64 KiB slots.
    max_block_slots: u16,
    /// In 2 MiB pages.
    idle_chunks: u16,
}

const _: () = assert!(core::mem::size_of::<ResolvedLargeRegion>() == 8);

impl ResolvedLargeRegion {
    pub(super) const SLOT: usize = 64 << 10;
    pub(super) const CHUNK: usize = 2 << 20;

    /// Regions switched off.
    #[doc(hidden)]
    pub const OFF: Self = Self::new(LargeRegionMode::Off, 0, 0, false, 0, 0);

    pub(super) const fn new(
        mode: LargeRegionMode,
        region_shift: u8,
        max_regions: u8,
        uses_share: bool,
        max_block_slots: u16,
        idle_chunks: u16,
    ) -> Self {
        Self {
            mode,
            region_shift,
            max_regions,
            uses_share,
            max_block_slots,
            idle_chunks,
        }
    }

    /// The mode in force.
    #[must_use]
    pub const fn mode(&self) -> LargeRegionMode {
        self.mode
    }

    /// Size of one region.
    #[must_use]
    pub const fn region_bytes(&self) -> usize {
        match self.region_shift {
            0 => 0,
            shift => 1 << shift,
        }
    }

    /// Address space limit of one heap's regions.
    #[must_use]
    pub const fn max_bytes(&self) -> usize {
        self.region_bytes()
            .saturating_mul(self.max_regions as usize)
    }

    /// Largest block placed in a region.
    #[must_use]
    pub const fn max_block_bytes(&self) -> usize {
        self.max_block_slots as usize * Self::SLOT
    }

    /// Free region memory kept resident, without the share.
    #[must_use]
    pub const fn idle_bytes(&self) -> usize {
        (self.idle_chunks as usize).saturating_mul(Self::CHUNK)
    }

    /// Whether a share of the `peak-retention` budget adds to
    /// [`idle_bytes`](Self::idle_bytes).
    #[must_use]
    pub const fn uses_share(&self) -> bool {
        self.uses_share
    }
}
