//! Bounded residency sampling over an owning [`Reservation`](crate::Reservation)
//! (task #53, J13b VM-part): the region type, protocol bounds, the sampling
//! method and the Linux/Android `mincore(2)` FFI seam. In the same pure-move
//! split, the lazy-commit free functions moved to `api/lazy_commit/` —
//! public paths unchanged.

mod mincore;
mod mostly_resident;
mod region;
mod resident_pages;
mod sample;
mod thp_madvise_mode;

pub use mostly_resident::mostly_resident;
pub use region::ResidencyRegion;
pub use resident_pages::resident_pages;
pub use sample::ResidencySample;
pub use thp_madvise_mode::thp_madvise_mode;
