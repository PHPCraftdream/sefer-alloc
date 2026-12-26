mod align_up_addr;
mod decommit_kind;
#[cfg(miri)]
mod miri;
#[cfg(all(unix, not(miri)))]
#[path = "release/checked.rs"]
mod release_reservation_checked;
#[cfg(all(unix, not(miri)))]
mod unix;
// Strict-commit test backend (`--cfg aligned_vmem_strict_commit`, Linux).
#[cfg(all(
    target_os = "linux",
    not(miri),
    not(aligned_vmem_mock),
    aligned_vmem_strict_commit
))]
#[path = "release/strict_commit.rs"]
mod strict_commit;
#[cfg(all(windows, not(miri)))]
mod windows;

#[cfg(not(miri))]
pub(crate) use align_up_addr::align_up_addr;
pub(crate) use decommit_kind::DecommitKind;

#[cfg(all(miri, feature = "huge-pages"))]
pub(crate) use miri::reserve_aligned_huge_raw;
#[cfg(all(miri, feature = "lazy-commit", not(aligned_vmem_mock)))]
pub(crate) use miri::{commit_range_impl, reserve_aligned_lazy_raw};
#[cfg(all(miri, not(aligned_vmem_mock)))]
pub(crate) use miri::{decommit_pages_impl, recommit_pages_impl};
#[cfg(miri)]
pub(crate) use miri::{release_reservation, release_reservation_checked, reserve_aligned_raw};

#[cfg(all(unix, not(miri)))]
pub(crate) use release_reservation_checked::release_reservation_checked;
#[cfg(all(
    target_os = "linux",
    not(miri),
    not(aligned_vmem_mock),
    aligned_vmem_strict_commit,
    feature = "lazy-commit"
))]
pub(crate) use strict_commit::{commit_range_impl, reserve_aligned_lazy_raw};
#[cfg(all(
    target_os = "linux",
    not(miri),
    not(aligned_vmem_mock),
    aligned_vmem_strict_commit
))]
pub(crate) use strict_commit::{decommit_pages_impl, recommit_pages_impl};
#[cfg(all(
    unix,
    not(miri),
    not(aligned_vmem_mock),
    any(target_os = "linux", target_os = "android"),
    feature = "huge-pages"
))]
pub(crate) use unix::linux_huge_range_is_madvise_eligible;
#[cfg(all(
    any(target_os = "linux", target_os = "android"),
    not(miri),
    not(aligned_vmem_mock)
))]
pub(crate) use unix::madvise;
#[cfg(all(unix, not(miri), feature = "huge-pages"))]
pub(crate) use unix::reserve_aligned_huge_raw;
#[cfg(all(
    unix,
    not(miri),
    not(aligned_vmem_mock),
    not(all(target_os = "linux", aligned_vmem_strict_commit)),
    feature = "lazy-commit"
))]
pub(crate) use unix::{commit_range_impl, reserve_aligned_lazy_raw};
#[cfg(all(
    unix,
    not(miri),
    not(aligned_vmem_mock),
    not(all(target_os = "linux", aligned_vmem_strict_commit))
))]
pub(crate) use unix::{decommit_pages_impl, recommit_pages_impl};
#[cfg(all(unix, not(miri)))]
pub(crate) use unix::{release_reservation, reserve_aligned_raw, sysconf, _SC_PAGESIZE};

#[cfg(all(
    windows,
    target_pointer_width = "64",
    not(miri),
    not(aligned_vmem_mock),
    feature = "windows-64k-pages"
))]
pub(crate) use windows::pages_64k;
#[cfg(all(windows, not(miri), feature = "huge-pages"))]
pub(crate) use windows::reserve_aligned_huge_raw;
#[cfg(all(windows, not(miri), feature = "lazy-commit", not(aligned_vmem_mock)))]
pub(crate) use windows::{commit_range_impl, reserve_aligned_lazy_raw};
#[cfg(all(windows, not(miri), not(aligned_vmem_mock)))]
pub(crate) use windows::{decommit_pages_impl, recommit_pages_impl};
#[cfg(all(windows, not(miri)))]
pub(crate) use windows::{
    release_reservation, release_reservation_checked, reserve_aligned_raw, GetSystemInfo,
    SystemInfo, WIN_ALLOCATION_GRANULARITY,
};
