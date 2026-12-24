//! `ThpExtent` — which byte range of a fresh Large mapping the
//! transparent-huge-page hint covers (task #332 stage A).
//!
//! In either variant the advised range is rounded to 2 MiB huge-page
//! granules: `PayloadPrefix` rounds DOWN at the requested payload size and
//! never extends past it; `UsablePrefix` additionally covers the rounding
//! slack of the final huge page (code-derived from
//! `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs`).

/// Selects the byte range of a fresh Large mapping that the large-THP advice
/// covers. Part of the resolved `ThpTuple`; the default is
/// `PayloadPrefix`, which packs to zero in word 0.
///
/// Measured scope: the default `PayloadPrefix` extent is what the shipped
/// default tuple and most allowed-evidence arms use; `UsablePrefix` was
/// measured as P358's `usable8` arm (Always at the 8 MiB minimum): dense
/// `large_dense` time win but a per-cell RSS owner-rule violation on sparse
/// `large` in every run (P358 report, fixed-minimum references and
/// `p358_board.md`). P358 figures (Measured): `usable8/b` paired time
/// 0.8515 [0.8472; 0.8558] to 0.9410 [0.9176; 0.9650] on `large_dense`
/// (5.9-14.9% less time across the three runs) with peak RSS essentially
/// unchanged (1966.0 vs 1944.1 MiB); on sparse `large`, time
/// 1.2773-1.3390 with peak-RSS ratio 1.3776 and median delta
/// +199.29..+199.30 MiB — the guard is violated in every run. See the
/// "Large-THP handles" section in
/// `LargeCacheConfig` for the full picture.
#[derive(Copy, Clone, Debug, PartialEq, Eq, Default)]
#[non_exhaustive]
pub enum ThpExtent {
    /// Advise from the mapping base through `min(payload_end, usable span)`,
    /// then 2 MiB granule/budget clamps — not requested-size bytes from the
    /// base (the tail of the last huge page is left alone). The default.
    #[default]
    PayloadPrefix,
    /// Advise with the usable span as the upper bound (not guaranteed
    /// coverage), including any rounding slack of the final huge page.
    UsablePrefix,
}
