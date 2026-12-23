//! The `match`-on-the-arm entry points (`a_alloc`, `a_dealloc`, `a_realloc`):
//! the path of the shared (historical) arms, see `shared_arm.rs`. The timed
//! per-arm paths are in `per_arm.rs`.

use std::alloc::{GlobalAlloc, Layout, System};

#[cfg(all(feature = "internals", feature = "alloc-decommit"))]
use super::arm;
use super::arm::Arm;
#[cfg(feature = "carve-first")]
use super::arm::{SEFER_CARVE0, SEFER_CARVE1};
#[cfg(feature = "large-dense-levers")]
use super::arm::{SEFER_PREFAULT, SEFER_PREFER_PREFIX};
#[cfg(all(
    feature = "internals",
    feature = "alloc-decommit",
    not(feature = "numa-aware")
))]
use super::thp;
use super::{ALIGN, MI, SEFER, SEFER_DEFAULT};

/// Pool size of the `sefer_pool` arm in segments: `WJ_POOL=<n>` at build time
/// (CF-1 sweep), default 1024 (the WG-M0 ceiling). The byte cap is `n` x 4 MiB so
/// the cap resolves to `n` (both knobs move together). Split verbatim out of
/// `enabled.rs` (file-length limit).
pub(super) const POOL_N: usize = match option_env!("WJ_POOL") {
    Some(v) => parse_usize(v),
    None => 1024,
};

/// Huge-page threshold of the `sefer_pool` arm in small segments: `WJ_THP=<n>` at build time
/// (CF-3 sweep), default 1 (the shipped default; the first small-segment
/// reservation is hinted); 0 = never hint.
pub(super) const THP_N: usize = match option_env!("WJ_THP") {
    Some(v) => parse_usize(v),
    None => 1,
};

const fn parse_usize(v: &str) -> usize {
    let b = v.as_bytes();
    let mut i = 0;
    let mut n = 0;
    while i < b.len() {
        n = n * 10 + (b[i] - b'0') as usize;
        i += 1;
    }
    n
}

// WG-M0 diagnostic ceiling (default `WJ_POOL` = 1024): empty small segments are retained instead of released, so no release happens inside `free`; CF-1 sweeps the pool size through the same arm.
pub(super) static SEFER_POOL: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(
    // Fixed-ceiling diagnostic arm: explicit adaptive values equal to the resolved baseline cap
    // (POOL_N segments / POOL_N x 4 MiB bytes) keep the adaptive default ceiling of 64 from
    // re-capping the 1024-segment baseline pool now that `production` enables `small-pool-adaptive`.
    sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .pool({
            let pool = sefer_alloc::SmallSegmentPoolConfig::new()
                .pool_segments(POOL_N)
                .pool_byte_cap(POOL_N << 22);
            #[cfg(feature = "small-pool-adaptive")]
            let pool = pool
                .adaptive_pool_segments(POOL_N)
                .adaptive_pool_byte_cap(POOL_N << 22);
            pool
        })
        .huge_page_after_segments(THP_N),
);

#[inline(never)]
pub(super) fn a_alloc(arm: Arm, size: usize) -> *mut u8 {
    // SAFETY: nonzero size, power-of-two align.
    let l = unsafe { Layout::from_size_align_unchecked(size, ALIGN) };
    // SAFETY: valid nonzero layout.
    unsafe {
        match arm {
            Arm::Sefer => SEFER.alloc(l),
            Arm::SeferDefault => SEFER_DEFAULT.alloc(l),
            Arm::SeferFastAdv => super::region_arm::FAST_ADV.alloc(l),
            #[cfg(feature = "large-region")]
            Arm::SeferRegionAlways => super::region_always::REGION_ALWAYS.alloc(l),
            Arm::Region(kind) => super::region_arm::alloc(kind, l),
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
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferStackA | Arm::SeferStackB | Arm::SeferStackC) => {
                super::p600_stack::allocator_for_diag(arm).alloc(l)
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferStackA | Arm::SeferStackB | Arm::SeferStackC => {
                unreachable!("P600 arm rejected before workload")
            }
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix) => {
                super::p601_stack::P601::allocator_for_diag(arm).alloc(l)
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix => {
                unreachable!("P601 arm rejected before workload")
            }
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferP606U2
            | Arm::SeferP606U1M
            | Arm::SeferP606U256K
            | Arm::SeferP606P256K) => {
                super::thp::p606_stack::P606::allocator_for_diag(arm).alloc(l)
            }
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferP607B1G
            | Arm::SeferP607B512M
            | Arm::SeferP607B256M
            | Arm::SeferP607H512M
            | Arm::SeferP607ThpCap
            | Arm::SeferP607B1GCap) => {
                super::thp::p607_stack::P607::allocator_for_diag(arm).alloc(l)
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferP607B1G
            | Arm::SeferP607B512M
            | Arm::SeferP607B256M
            | Arm::SeferP607H512M
            | Arm::SeferP607ThpCap
            | Arm::SeferP607B1GCap => {
                unreachable!("P607 arm rejected before workload")
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferP606U2 | Arm::SeferP606U1M | Arm::SeferP606U256K | Arm::SeferP606P256K => {
                unreachable!("P606 arm rejected before workload")
            }
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferLeanPool | Arm::SeferLeanLarge) => {
                super::p610_stack::allocator(arm).alloc(l)
            }
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferP615A | Arm::SeferP615B | Arm::SeferP615Ab) => {
                super::p615_stack::allocator(arm).alloc(l)
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferP615A | Arm::SeferP615B | Arm::SeferP615Ab => {
                unreachable!("P615 arm rejected before workload")
            }
            #[cfg(not(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferLeanPool | Arm::SeferLeanLarge => {
                unreachable!("P610 arm rejected before workload")
            }
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferCacheOff | Arm::SeferPoolOff | Arm::SeferFloor) => {
                super::p613_stack::allocator(arm).alloc(l)
            }
            #[cfg(not(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferCacheOff | Arm::SeferPoolOff | Arm::SeferFloor => {
                unreachable!("P613 arm rejected before workload")
            }
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ Arm::SeferDecommitOn => super::p619_stack::allocator(arm).alloc(l),
            #[cfg(not(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferDecommitOn => {
                unreachable!("P619 arm rejected before workload")
            }
            #[cfg(feature = "large-dense-levers")]
            Arm::SeferPrefault => SEFER_PREFAULT.alloc(l),
            #[cfg(feature = "large-dense-levers")]
            Arm::SeferPreferPrefix => SEFER_PREFER_PREFIX.alloc(l),
            #[cfg(not(feature = "large-dense-levers"))]
            Arm::SeferPrefault | Arm::SeferPreferPrefix => {
                unreachable!("P429 lever arm rejected before workload")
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
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                feature = "large-cache-idle-release",
                not(feature = "large-cache-adaptive"),
                not(feature = "numa-aware")
            ))]
            Arm::SeferIdle1 => super::arm::idle1_alloc(l),
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                feature = "large-cache-idle-release",
                not(feature = "large-cache-adaptive"),
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferCache1gIdle1 | Arm::SeferCache2gIdle1) => {
                super::arm::idle_cache_alloc(arm, l)
            }
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                not(feature = "large-cache-idle-release"),
                feature = "large-cache-adaptive",
                feature = "numa-aware"
            ))]
            Arm::SeferCache1gIdle1 | Arm::SeferCache2gIdle1 => {
                unreachable!("idle protocol arm rejected before workload")
            }
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                not(feature = "large-cache-idle-release"),
                feature = "large-cache-adaptive",
                feature = "numa-aware"
            ))]
            Arm::SeferIdle1 => {
                unreachable!("idle protocol arm rejected before workload")
            }
            #[cfg(judge_extra_arms)]
            Arm::Extra1 => super::extra_arms::EXTRA1.alloc(l),
            #[cfg(judge_extra_arms)]
            Arm::Extra2 => super::extra_arms::EXTRA2.alloc(l),
            #[cfg(judge_extra_arms)]
            Arm::Extra3 => super::extra_arms::EXTRA3.alloc(l),
            #[cfg(judge_extra_arms)]
            Arm::Extra4 => super::extra_arms::EXTRA4.alloc(l),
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
            Arm::SeferDefault => SEFER_DEFAULT.dealloc(p, l),
            Arm::SeferFastAdv => super::region_arm::FAST_ADV.dealloc(p, l),
            #[cfg(feature = "large-region")]
            Arm::SeferRegionAlways => super::region_always::REGION_ALWAYS.dealloc(p, l),
            Arm::Region(kind) => super::region_arm::dealloc(kind, p, l),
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
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferStackA | Arm::SeferStackB | Arm::SeferStackC) => {
                super::p600_stack::allocator_for_diag(arm).dealloc(p, l)
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferStackA | Arm::SeferStackB | Arm::SeferStackC => {
                unreachable!("P600 arm rejected before workload")
            }
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix) => {
                super::p601_stack::P601::allocator_for_diag(arm).dealloc(p, l)
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix => {
                unreachable!("P601 arm rejected before workload")
            }
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferP606U2
            | Arm::SeferP606U1M
            | Arm::SeferP606U256K
            | Arm::SeferP606P256K) => {
                super::thp::p606_stack::P606::allocator_for_diag(arm).dealloc(p, l)
            }
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferP607B1G
            | Arm::SeferP607B512M
            | Arm::SeferP607B256M
            | Arm::SeferP607H512M
            | Arm::SeferP607ThpCap
            | Arm::SeferP607B1GCap) => {
                super::thp::p607_stack::P607::allocator_for_diag(arm).dealloc(p, l)
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferP607B1G
            | Arm::SeferP607B512M
            | Arm::SeferP607B256M
            | Arm::SeferP607H512M
            | Arm::SeferP607ThpCap
            | Arm::SeferP607B1GCap => {
                unreachable!("P607 arm rejected before workload")
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferP606U2 | Arm::SeferP606U1M | Arm::SeferP606U256K | Arm::SeferP606P256K => {
                unreachable!("P606 arm rejected before workload")
            }
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferLeanPool | Arm::SeferLeanLarge) => {
                super::p610_stack::allocator(arm).dealloc(p, l)
            }
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferP615A | Arm::SeferP615B | Arm::SeferP615Ab) => {
                super::p615_stack::allocator(arm).dealloc(p, l)
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferP615A | Arm::SeferP615B | Arm::SeferP615Ab => {
                unreachable!("P615 arm rejected before workload")
            }
            #[cfg(not(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferLeanPool | Arm::SeferLeanLarge => {
                unreachable!("P610 arm rejected before workload")
            }
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferCacheOff | Arm::SeferPoolOff | Arm::SeferFloor) => {
                super::p613_stack::allocator(arm).dealloc(p, l)
            }
            #[cfg(not(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferCacheOff | Arm::SeferPoolOff | Arm::SeferFloor => {
                unreachable!("P613 arm rejected before workload")
            }
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ Arm::SeferDecommitOn => super::p619_stack::allocator(arm).dealloc(p, l),
            #[cfg(not(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferDecommitOn => {
                unreachable!("P619 arm rejected before workload")
            }
            #[cfg(feature = "large-dense-levers")]
            Arm::SeferPrefault => SEFER_PREFAULT.dealloc(p, l),
            #[cfg(feature = "large-dense-levers")]
            Arm::SeferPreferPrefix => SEFER_PREFER_PREFIX.dealloc(p, l),
            #[cfg(not(feature = "large-dense-levers"))]
            Arm::SeferPrefault | Arm::SeferPreferPrefix => {
                unreachable!("P429 lever arm rejected before workload")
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
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                feature = "large-cache-idle-release",
                not(feature = "large-cache-adaptive"),
                not(feature = "numa-aware")
            ))]
            Arm::SeferIdle1 => super::arm::idle1_dealloc(p, l),
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                feature = "large-cache-idle-release",
                not(feature = "large-cache-adaptive"),
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferCache1gIdle1 | Arm::SeferCache2gIdle1) => {
                super::arm::idle_cache_dealloc(arm, p, l)
            }
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                not(feature = "large-cache-idle-release"),
                feature = "large-cache-adaptive",
                feature = "numa-aware"
            ))]
            Arm::SeferCache1gIdle1 | Arm::SeferCache2gIdle1 => {
                unreachable!("idle protocol arm rejected before workload")
            }
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                not(feature = "large-cache-idle-release"),
                feature = "large-cache-adaptive",
                feature = "numa-aware"
            ))]
            Arm::SeferIdle1 => {
                unreachable!("idle protocol arm rejected before workload")
            }
            #[cfg(judge_extra_arms)]
            Arm::Extra1 => super::extra_arms::EXTRA1.dealloc(p, l),
            #[cfg(judge_extra_arms)]
            Arm::Extra2 => super::extra_arms::EXTRA2.dealloc(p, l),
            #[cfg(judge_extra_arms)]
            Arm::Extra3 => super::extra_arms::EXTRA3.dealloc(p, l),
            #[cfg(judge_extra_arms)]
            Arm::Extra4 => super::extra_arms::EXTRA4.dealloc(p, l),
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
            Arm::SeferDefault => SEFER_DEFAULT.realloc(p, l, new),
            Arm::SeferFastAdv => super::region_arm::FAST_ADV.realloc(p, l, new),
            #[cfg(feature = "large-region")]
            Arm::SeferRegionAlways => super::region_always::REGION_ALWAYS.realloc(p, l, new),
            Arm::Region(kind) => super::region_arm::realloc(kind, p, l, new),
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
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferStackA | Arm::SeferStackB | Arm::SeferStackC) => {
                super::p600_stack::allocator_for_diag(arm).realloc(p, l, new)
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferStackA | Arm::SeferStackB | Arm::SeferStackC => {
                unreachable!("P600 arm rejected before workload")
            }
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix) => {
                super::p601_stack::P601::allocator_for_diag(arm).realloc(p, l, new)
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferThp2Cache2g | Arm::SeferThp2Cache2gPrefix => {
                unreachable!("P601 arm rejected before workload")
            }
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferP606U2
            | Arm::SeferP606U1M
            | Arm::SeferP606U256K
            | Arm::SeferP606P256K) => {
                super::thp::p606_stack::P606::allocator_for_diag(arm).realloc(p, l, new)
            }
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferP607B1G
            | Arm::SeferP607B512M
            | Arm::SeferP607B256M
            | Arm::SeferP607H512M
            | Arm::SeferP607ThpCap
            | Arm::SeferP607B1GCap) => {
                super::thp::p607_stack::P607::allocator_for_diag(arm).realloc(p, l, new)
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferP607B1G
            | Arm::SeferP607B512M
            | Arm::SeferP607B256M
            | Arm::SeferP607H512M
            | Arm::SeferP607ThpCap
            | Arm::SeferP607B1GCap => {
                unreachable!("P607 arm rejected before workload")
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferP606U2 | Arm::SeferP606U1M | Arm::SeferP606U256K | Arm::SeferP606P256K => {
                unreachable!("P606 arm rejected before workload")
            }
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferLeanPool | Arm::SeferLeanLarge) => {
                super::p610_stack::allocator(arm).realloc(p, l, new)
            }
            #[cfg(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferP615A | Arm::SeferP615B | Arm::SeferP615Ab) => {
                super::p615_stack::allocator(arm).realloc(p, l, new)
            }
            #[cfg(not(all(
                feature = "large-dense-levers",
                feature = "internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferP615A | Arm::SeferP615B | Arm::SeferP615Ab => {
                unreachable!("P615 arm rejected before workload")
            }
            #[cfg(not(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferLeanPool | Arm::SeferLeanLarge => {
                unreachable!("P610 arm rejected before workload")
            }
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferCacheOff | Arm::SeferPoolOff | Arm::SeferFloor) => {
                super::p613_stack::allocator(arm).realloc(p, l, new)
            }
            #[cfg(not(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferCacheOff | Arm::SeferPoolOff | Arm::SeferFloor => {
                unreachable!("P613 arm rejected before workload")
            }
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            ))]
            arm @ Arm::SeferDecommitOn => super::p619_stack::allocator(arm).realloc(p, l, new),
            #[cfg(not(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                not(feature = "numa-aware")
            )))]
            Arm::SeferDecommitOn => {
                unreachable!("P619 arm rejected before workload")
            }
            #[cfg(feature = "large-dense-levers")]
            Arm::SeferPrefault => SEFER_PREFAULT.realloc(p, l, new),
            #[cfg(feature = "large-dense-levers")]
            Arm::SeferPreferPrefix => SEFER_PREFER_PREFIX.realloc(p, l, new),
            #[cfg(not(feature = "large-dense-levers"))]
            Arm::SeferPrefault | Arm::SeferPreferPrefix => {
                unreachable!("P429 lever arm rejected before workload")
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
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                feature = "large-cache-idle-release",
                not(feature = "large-cache-adaptive"),
                not(feature = "numa-aware")
            ))]
            Arm::SeferIdle1 => super::arm::idle1_realloc(p, l, new),
            #[cfg(all(
                feature = "internals",
                feature = "alloc-decommit",
                feature = "large-cache-idle-release",
                not(feature = "large-cache-adaptive"),
                not(feature = "numa-aware")
            ))]
            arm @ (Arm::SeferCache1gIdle1 | Arm::SeferCache2gIdle1) => {
                super::arm::idle_cache_realloc(arm, p, l, new)
            }
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                not(feature = "large-cache-idle-release"),
                feature = "large-cache-adaptive",
                feature = "numa-aware"
            ))]
            Arm::SeferCache1gIdle1 | Arm::SeferCache2gIdle1 => {
                unreachable!("idle protocol arm rejected before workload")
            }
            #[cfg(any(
                not(feature = "internals"),
                not(feature = "alloc-decommit"),
                not(feature = "large-cache-idle-release"),
                feature = "large-cache-adaptive",
                feature = "numa-aware"
            ))]
            Arm::SeferIdle1 => {
                unreachable!("idle protocol arm rejected before workload")
            }
            #[cfg(judge_extra_arms)]
            Arm::Extra1 => super::extra_arms::EXTRA1.realloc(p, l, new),
            #[cfg(judge_extra_arms)]
            Arm::Extra2 => super::extra_arms::EXTRA2.realloc(p, l, new),
            #[cfg(judge_extra_arms)]
            Arm::Extra3 => super::extra_arms::EXTRA3.realloc(p, l, new),
            #[cfg(judge_extra_arms)]
            Arm::Extra4 => super::extra_arms::EXTRA4.realloc(p, l, new),
            Arm::Mi => MI.realloc(p, l, new),
            Arm::Sys => System.realloc(p, l, new),
        }
    }
}
