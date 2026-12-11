//! Per-arm allocator dispatch of the judge: the `#[inline(never)]` entry points `a_alloc`, `a_dealloc` and
//! `a_realloc`. Moved verbatim out of `enabled.rs` (file-length limit); no behavior change.

use std::alloc::{GlobalAlloc, Layout, System};

#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
use super::arm;
use super::arm::Arm;
#[cfg(feature = "carve-first")]
use super::arm::{SEFER_CARVE0, SEFER_CARVE1};
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
use super::thp;
use super::{ALIGN, MI, SEFER, SEFER_POOL};

#[inline(never)]
pub(super) fn a_alloc(arm: Arm, size: usize) -> *mut u8 {
    // SAFETY: nonzero size, power-of-two align.
    let l = unsafe { Layout::from_size_align_unchecked(size, ALIGN) };
    // SAFETY: valid nonzero layout.
    unsafe {
        match arm {
            Arm::Sefer => SEFER.alloc(l),
            Arm::SeferPool => SEFER_POOL.alloc(l),
            #[cfg(feature = "carve-first")]
            Arm::SeferCarve0 => SEFER_CARVE0.alloc(l),
            #[cfg(feature = "carve-first")]
            Arm::SeferCarve1 => SEFER_CARVE1.alloc(l),
            #[cfg(not(feature = "carve-first"))]
            Arm::SeferCarve0 | Arm::SeferCarve1 => {
                unreachable!("carve-first arm rejected before workload")
            }
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferThp2
            | Arm::SeferThp4
            | Arm::SeferRm1
            | Arm::SeferRm4
            | Arm::SeferRmmin1
            | Arm::SeferNoadv
            | Arm::SeferOff
            | Arm::SeferAuto2
            | Arm::SeferAuto4
            | Arm::SeferUsable8 => thp::alloc(arm, l),
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                feature = "numa-aware"
            ))]
            Arm::SeferThp2
            | Arm::SeferThp4
            | Arm::SeferRm1
            | Arm::SeferRm4
            | Arm::SeferRmmin1
            | Arm::SeferNoadv
            | Arm::SeferOff
            | Arm::SeferAuto2
            | Arm::SeferAuto4
            | Arm::SeferUsable8 => {
                unreachable!("thp arm rejected before workload")
            }
            #[cfg(all(feature = "internals", feature = "alloc-decommit"))]
            arm @ (Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g) => {
                arm::cache_alloc(arm, l)
            }
            #[cfg(any(not(feature = "internals"), not(feature = "alloc-decommit")))]
            Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g => {
                unreachable!("large-cache budget arm rejected before workload")
            }
            Arm::Mi => MI.alloc(l),
            Arm::Sys => System.alloc(l),
        }
    }
}

#[inline(never)]
pub(super) fn a_dealloc(arm: Arm, p: *mut u8, size: usize) {
    // SAFETY: `p` came from this arm with `size` bytes and is freed once.
    unsafe {
        let l = Layout::from_size_align_unchecked(size, ALIGN);
        match arm {
            Arm::Sefer => SEFER.dealloc(p, l),
            Arm::SeferPool => SEFER_POOL.dealloc(p, l),
            #[cfg(feature = "carve-first")]
            Arm::SeferCarve0 => SEFER_CARVE0.dealloc(p, l),
            #[cfg(feature = "carve-first")]
            Arm::SeferCarve1 => SEFER_CARVE1.dealloc(p, l),
            #[cfg(not(feature = "carve-first"))]
            Arm::SeferCarve0 | Arm::SeferCarve1 => {
                unreachable!("carve-first arm rejected before workload")
            }
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferThp2
            | Arm::SeferThp4
            | Arm::SeferRm1
            | Arm::SeferRm4
            | Arm::SeferRmmin1
            | Arm::SeferNoadv
            | Arm::SeferOff
            | Arm::SeferAuto2
            | Arm::SeferAuto4
            | Arm::SeferUsable8 => thp::dealloc(arm, p, l),
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                feature = "numa-aware"
            ))]
            Arm::SeferThp2
            | Arm::SeferThp4
            | Arm::SeferRm1
            | Arm::SeferRm4
            | Arm::SeferRmmin1
            | Arm::SeferNoadv
            | Arm::SeferOff
            | Arm::SeferAuto2
            | Arm::SeferAuto4
            | Arm::SeferUsable8 => {
                unreachable!("thp arm rejected before workload")
            }
            #[cfg(all(feature = "internals", feature = "alloc-decommit"))]
            arm @ (Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g) => {
                arm::cache_dealloc(arm, p, l)
            }
            #[cfg(any(not(feature = "internals"), not(feature = "alloc-decommit")))]
            Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g => {
                unreachable!("large-cache budget arm rejected before workload")
            }
            Arm::Mi => MI.dealloc(p, l),
            Arm::Sys => System.dealloc(p, l),
        }
    }
}

#[inline(never)]
pub(super) fn a_realloc(arm: Arm, p: *mut u8, old: usize, new: usize) -> *mut u8 {
    // SAFETY: `p` is a live block of `old` bytes from this arm; `new` > 0.
    unsafe {
        let l = Layout::from_size_align_unchecked(old, ALIGN);
        match arm {
            Arm::Sefer => SEFER.realloc(p, l, new),
            Arm::SeferPool => SEFER_POOL.realloc(p, l, new),
            #[cfg(feature = "carve-first")]
            Arm::SeferCarve0 => SEFER_CARVE0.realloc(p, l, new),
            #[cfg(feature = "carve-first")]
            Arm::SeferCarve1 => SEFER_CARVE1.realloc(p, l, new),
            #[cfg(not(feature = "carve-first"))]
            Arm::SeferCarve0 | Arm::SeferCarve1 => {
                unreachable!("carve-first arm rejected before workload")
            }
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            Arm::SeferThp2
            | Arm::SeferThp4
            | Arm::SeferRm1
            | Arm::SeferRm4
            | Arm::SeferRmmin1
            | Arm::SeferNoadv
            | Arm::SeferOff
            | Arm::SeferAuto2
            | Arm::SeferAuto4
            | Arm::SeferUsable8 => thp::realloc(arm, p, l, new),
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                feature = "numa-aware"
            ))]
            Arm::SeferThp2
            | Arm::SeferThp4
            | Arm::SeferRm1
            | Arm::SeferRm4
            | Arm::SeferRmmin1
            | Arm::SeferNoadv
            | Arm::SeferOff
            | Arm::SeferAuto2
            | Arm::SeferAuto4
            | Arm::SeferUsable8 => {
                unreachable!("thp arm rejected before workload")
            }
            #[cfg(all(feature = "internals", feature = "alloc-decommit"))]
            arm @ (Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g) => {
                arm::cache_realloc(arm, p, l, new)
            }
            #[cfg(any(not(feature = "internals"), not(feature = "alloc-decommit")))]
            Arm::SeferCache512m | Arm::SeferCache1g | Arm::SeferCache2g => {
                unreachable!("large-cache budget arm rejected before workload")
            }
            Arm::Mi => MI.realloc(p, l, new),
            Arm::Sys => System.realloc(p, l, new),
        }
    }
}
