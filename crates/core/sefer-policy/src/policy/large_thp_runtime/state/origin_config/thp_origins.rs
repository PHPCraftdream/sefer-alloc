//! `ThpOrigins` — which allocator paths may publish large-THP advice for a
//! fresh Large mapping (task #332 stage A).
//!
//! The origin filter is applied before any advice, so a disallowed origin
//! never advises (code-derived from
//! `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs`).
//! Measured scope of the realloc-move origin: `ReallocMoveOnly` with
//! `PayloadPrefix` at a 1 MiB minimum reduced x2-chain time at the 4 MiB
//! endpoints (sefer-realloc-move/sefer 0.554–0.580 cold, 0.503–0.532 warm;
//! P337 report, Verdict section and `p337_board.md` timed-phase medians);
//! a separate slot recorded zero fresh-advice attempts in all 504
//! realloc-move records, with actual move count/sizes unknown (P350 report,
//! generated headline and `p350_board.md`). RSS side, P337 run1 cold x2
//! timed-phase medians (Measured): `sefer-realloc-move` RSS delta 4,432 KiB
//! versus `sefer` at 2,388 KiB (AnonHugePages delta 4,096 KiB versus 0 KiB for `sefer`) —
//! per-phase evidence, not a production memory guarantee.

/// Selects the allocator origins (paths) that apply large-THP advice.
/// Part of the resolved `ThpTuple`; the default is `Both`,
/// which packs to zero in word 0 (inverted-presence flags).
///
/// Measured scope of the realloc-move origin (`ReallocMoveOnly` with
/// `PayloadPrefix` at a 1 MiB minimum): reduced x2-chain time at the 4 MiB
/// endpoints (sefer-realloc-move/sefer 0.554–0.580 cold, 0.503–0.532 warm;
/// P337 report, Verdict section and `p337_board.md` timed-phase medians).
/// RSS: P337 run1 cold x2 timed-phase medians (Measured) —
/// `sefer-realloc-move` RSS delta 4,432 KiB versus `sefer` at 2,388 KiB
/// (AnonHugePages delta 4,096 KiB versus 0 KiB for `sefer`) — explicitly per-phase/instrumented
/// evidence, not a production memory guarantee. `P350` scope: actual move
/// count/sizes unknown.
#[derive(Copy, Clone, Debug, PartialEq, Eq, Default)]
#[non_exhaustive]
pub enum ThpOrigins {
    /// Both the fresh-allocation path and the realloc-move path may advise.
    /// The default.
    #[default]
    Both,
    /// Only the fresh-allocation path advises; a realloc that moves a Large
    /// mapping never does.
    AllocOnly,
    /// Only the realloc-move path advises; fresh allocations never do.
    ReallocMoveOnly,
}
