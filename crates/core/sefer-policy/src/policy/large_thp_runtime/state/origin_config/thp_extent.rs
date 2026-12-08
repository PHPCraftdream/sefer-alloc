//! `ThpExtent` — which byte range of a fresh Large mapping the
//! transparent-huge-page hint covers (task #332 stage A).

/// Selects the byte range of a fresh Large mapping that the large-THP advice
/// covers. Part of the resolved [`ThpTuple`](super::ThpTuple); the default is
/// `PayloadPrefix`, which packs to zero in word 0.
#[derive(Copy, Clone, Debug, PartialEq, Eq, Default)]
pub enum ThpExtent {
    /// Advise from the start of the mapping up to the requested payload size
    /// only (the tail of the last huge page is left alone). The default.
    #[default]
    PayloadPrefix,
    /// Advise the whole usable (rounded-up) prefix of the mapping, including
    /// any rounding slack of the final huge page.
    UsablePrefix,
}
