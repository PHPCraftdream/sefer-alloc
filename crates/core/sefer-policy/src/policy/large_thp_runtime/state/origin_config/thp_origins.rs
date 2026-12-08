//! `ThpOrigins` — which allocator paths may publish large-THP advice for a
//! fresh Large mapping (task #332 stage A).

/// Selects the allocator origins (paths) that apply large-THP advice.
/// Part of the resolved [`ThpTuple`](super::ThpTuple); the default is `Both`,
/// which packs to zero in word 0 (inverted-presence flags).
#[derive(Copy, Clone, Debug, PartialEq, Eq, Default)]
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
