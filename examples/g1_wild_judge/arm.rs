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

/// Arm selection from the CLI argument (moved verbatim from `enabled.rs`,
/// no behavior change): unknown arms panic; THP-family arms die with exit
/// code 2 when the build lacks the THP availability conjunction
/// (`super::THP_ARMS_AVAILABLE`).
pub(super) fn select_arm(name: &str) -> Arm {
    match name {
        "sefer" => Arm::Sefer,
        "sefer_pool" => Arm::SeferPool,
        "mi" => Arm::Mi,
        "sys" => Arm::Sys,
        "sefer_rm1" | "sefer_rm4" if !super::THP_ARMS_AVAILABLE => super::thp_die(
            "arm sefer_rm1/sefer_rm4 requires internals + alloc-decommit and not numa-aware",
        ),
        "sefer_rm1" => Arm::SeferRm1,
        "sefer_rm4" => Arm::SeferRm4,
        "sefer_thp2" | "sefer_thp4" if !super::THP_ARMS_AVAILABLE => super::thp_die(
            "arm sefer_thp2/sefer_thp4 requires internals + alloc-decommit and not numa-aware",
        ),
        "sefer_thp2" => Arm::SeferThp2,
        "sefer_thp4" => Arm::SeferThp4,
        "sefer_noadv" | "sefer_off" if !super::THP_ARMS_AVAILABLE => super::thp_die(
            "arm sefer_noadv/sefer_off requires internals + alloc-decommit and not numa-aware",
        ),
        "sefer_noadv" => Arm::SeferNoadv,
        "sefer_off" => Arm::SeferOff,
        "sefer_auto2" | "sefer_auto4" | "sefer_usable8" if !super::THP_ARMS_AVAILABLE => {
            super::thp_die(
                "arm sefer_auto2/sefer_auto4/sefer_usable8 requires internals + alloc-decommit and not numa-aware",
            )
        }
        "sefer_auto2" => Arm::SeferAuto2,
        "sefer_auto4" => Arm::SeferAuto4,
        "sefer_usable8" => Arm::SeferUsable8,
        other => panic!("unknown arm {other}"),
    }
}
