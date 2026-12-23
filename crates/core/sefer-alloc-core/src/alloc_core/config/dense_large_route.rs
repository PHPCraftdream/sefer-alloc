//! [`DenseLargeRoute`].

/// `large-region`, mode `Auto`: where the gate sends one Large block a region
/// could hold.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DenseLargeRoute {
    /// The gate is closed: today's path.
    Old,
    /// A due check: today's path, past the Large cache, so that the block is
    /// a fresh mapping on base pages that can be judged.
    Check,
    /// A run of a shared region.
    Region,
}
