#[derive(Clone, Copy)]
pub(super) enum Arm {
    Sefer,
    SeferPool,
    /// P316: `sefer` config + Large-THP Always @ 2 MiB.
    SeferThp2,
    /// P316: `sefer` config + Large-THP Always @ 4 MiB.
    SeferThp4,
    /// G1 RM1: `sefer` config + Always @ 1 MiB, PayloadPrefix, ReallocMoveOnly.
    SeferRm1,
    /// G1 RM4: `sefer` config + Always @ 4 MiB, PayloadPrefix, ReallocMoveOnly.
    SeferRm4,
    /// Task #353: `sefer` config + ONLY `huge_page_origins(ReallocMoveOnly)`
    /// (every other knob at the shipped default).
    SeferNoadv,
    /// Task #353: `sefer` config + ONLY `huge_page_mode(Off)`.
    SeferOff,
    /// Task #358: `sefer` config + `huge_page_mode(LargeThpMode::Auto)` and a
    /// 2 MiB minimum (extent PayloadPrefix, origins Both, CAUTIOUS gradient,
    /// unlimited budget — all shipped defaults).
    SeferAuto2,
    /// Task #358: the same Auto tuple as [`Arm::SeferAuto2`] at a 4 MiB minimum.
    SeferAuto4,
    /// Task #358: `sefer` config + `huge_page_mode(Always)` +
    /// `huge_page_extent(ThpExtent::UsablePrefix)`; the minimum stays the
    /// shipped 8 MiB default.
    SeferUsable8,
    Mi,
    Sys,
}
