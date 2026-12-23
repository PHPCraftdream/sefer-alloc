mod internal;

mod advise_huge_pages;
mod decommit;
mod leak_zeroed_pages;
mod recommit;
mod release;
mod reserve;
#[cfg(feature = "huge-pages")]
mod reserve_aligned_huge;
mod residency;

mod lazy_commit;

pub(crate) use decommit::dispatch_try_decommit;
pub use decommit::{decommit, try_decommit};
pub use leak_zeroed_pages::leak_zeroed_pages;
pub use recommit::{recommit, try_recommit};
#[cfg(feature = "fault-injection")]
#[doc(hidden)]
pub use release::release_size_align_is_valid_for_test;
pub use release::{release, release_parts, try_release, try_release_parts};

pub use reserve::{reserve_aligned, try_reserve_aligned};
#[cfg(feature = "windows-64k-pages")]
pub use reserve::{
    try_reserve_aligned_prefer_64k_pages, windows_64k_page_reservations,
    windows_64k_pages_available,
};
pub use residency::{
    mostly_resident, resident_pages, thp_madvise_mode, ResidencyRegion, ResidencySample,
};

pub use lazy_commit::decommit_lazy;

#[cfg(feature = "lazy-commit")]
pub use lazy_commit::{
    commit_range, reserve_aligned_lazy, try_commit_range, try_reserve_aligned_lazy,
};

#[cfg(feature = "huge-pages")]
pub use reserve_aligned_huge::{reserve_aligned_huge, try_reserve_aligned_huge};
