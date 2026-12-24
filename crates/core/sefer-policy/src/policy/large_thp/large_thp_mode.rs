//! `LargeThpMode` — how a fresh Large mapping is offered the transparent-huge-page hint.
//!
//! Platform scope: policy code supports the Linux and Android cfg paths;
//! Linux is the only measured platform and Android's default is `Off`;
//! every other target is a no-op, and `numa-aware` builds exclude the
//! mechanism.

/// Selects the large-allocation THP advice policy of a
/// `LargeCacheConfig` (see the "Large-THP handles" section in that type's
/// module docs for the mechanism, defaults and measured guidance).
///
/// Mechanism on supported Linux (fresh ordinary Large reservations), code
/// derived from
/// `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs`:
/// positive advice is `madvise(MADV_HUGEPAGE)`; Linux `Off` attempts
/// `madvise(MADV_NOHUGEPAGE)`; an otherwise-eligible fresh Large reservation
/// below the requested-size minimum gate is pinned with
/// `madvise(MADV_NOHUGEPAGE)` only when neither cache-compatible usable
/// geometry nor reserved capacity can serve it.
///
/// Process-wide (the first explicit config published wins whole). Effective on
/// Linux/Android only; a no-op elsewhere and excluded under `numa-aware`.
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum LargeThpMode {
    /// Never gives positive advice; on supported Linux eligible fresh Large
    /// reservations are instead pinned `madvise(MADV_NOHUGEPAGE)`. The
    /// default outside supported Linux. Measured (Linux, G1 harness, P353
    /// report, generated directional-verdict lines / `vecgrow` paragraph and
    /// `p353_board.md`): separate arms — `noadv` sparse `large`
    /// 0.1464–0.3569; `Off` sparse 0.3231–0.3784; `Off` dense 2.2764–2.3012
    /// against ctl 2.2685–2.2826 (thp slot 1.6354–2.1228); `vecgrow`
    /// realloc-chain loss (off/b 1.5620–1.7498).
    Off,
    /// Advises every eligible fresh Large range (`madvise(MADV_HUGEPAGE)`).
    /// The default only on supported Linux (Linux with `alloc-decommit`,
    /// without `numa-aware`), with the 8 MiB requested-size minimum and
    /// `PayloadPrefix` extent from `ThpTuple::DEFAULT`. Dense-touched Large
    /// working sets are where advice pays; sparse-touched ones are where it
    /// costs RSS and time (see `Off` and `Auto`) (P353 report and
    /// `p353_board.md`).
    Always,
    /// Advises a learned share of each request-size group, choosing clean
    /// owner-controlled no-THP controls as observations; the share is driven
    /// by the configured `LargeThpGradient` (default `CAUTIOUS`). Explicit
    /// opt-in, not the default. Measured with CAUTIOUS: sparse `large` win
    /// (auto2/b 0.7214–0.7795, auto4/b 0.7664–0.8479, wholly below 1 every
    /// run, peak RSS shrinking) and no dense `large_dense` gain (P358
    /// report, Auto headline sections and `p358_board.md`).
    Auto,
}
