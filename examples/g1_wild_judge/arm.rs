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
    Mi,
    Sys,
}
