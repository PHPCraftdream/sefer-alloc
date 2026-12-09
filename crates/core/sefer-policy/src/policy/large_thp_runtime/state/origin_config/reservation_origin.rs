//! `ReservationOrigin` — which allocator path is producing a fresh Large
//! mapping, explicitly threaded into every fresh Large advice decision
//! (task #332 stage A). Doc-hidden internal cross-crate type: consumed by
//! `AllocCore::alloc_large` / `advise_fresh_large` (sefer-alloc-core) and
//! never inferred from size or pointer values.

/// The allocator path a fresh Large mapping came from.
///
/// Cache hits and in-place realloc growth never reach the fresh advice
/// path, so they carry no origin. Normal allocation (including
/// `alloc_zeroed`, batch, aligned and the debug test forwarder) is
/// [`ReservationOrigin::Alloc`]; a mapping born of a realloc move leg, a
/// foreign realloc move, or a Small/medium→Large promotion is
/// [`ReservationOrigin::ReallocMove`].
#[doc(hidden)]
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub enum ReservationOrigin {
    /// A fresh Large mapping from an ordinary allocation path.
    Alloc,
    /// A fresh Large mapping created as the destination of a realloc that
    /// moved (own move leg, foreign move leg, or promotion).
    ReallocMove,
}
