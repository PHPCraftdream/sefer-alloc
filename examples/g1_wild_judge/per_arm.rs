//! Arms with their own entry functions: each holds one allocator's code only,
//! so adding another arm does not change it. These are the arms that living
//! workflows and tools launch.

use std::alloc::{GlobalAlloc, Layout, System};

use super::arm_alloc::ArmAlloc;
use super::{region_arm, ALIGN};

/// An arm that is one `GlobalAlloc` static.
macro_rules! global_arm {
    ($(#[$m:meta])* $name:ident => $a:expr) => {
        $(#[$m])*
        pub(super) struct $name;

        $(#[$m])*
        impl ArmAlloc for $name {
            const DISPATCH: &'static str = "per_arm";

            #[inline(never)]
            fn alloc(size: usize) -> *mut u8 {
                // SAFETY: nonzero size, power-of-two align.
                unsafe { $a.alloc(Layout::from_size_align_unchecked(size, ALIGN)) }
            }

            #[inline(never)]
            fn dealloc(p: *mut u8, size: usize) {
                // SAFETY: `p` came from this arm with `size` bytes and is freed once.
                unsafe { $a.dealloc(p, Layout::from_size_align_unchecked(size, ALIGN)) }
            }

            #[inline(never)]
            fn realloc(p: *mut u8, old: usize, new: usize) -> *mut u8 {
                // SAFETY: `p` is a live block of `old` bytes from this arm; `new` > 0.
                unsafe { $a.realloc(p, Layout::from_size_align_unchecked(old, ALIGN), new) }
            }
        }
    };
}
#[cfg(judge_extra_arms)]
pub(super) use global_arm;

/// An emulator region arm of `region_arm.rs`.
macro_rules! region_kind_arm {
    ($name:ident => $kind:ident) => {
        pub(super) struct $name;

        impl ArmAlloc for $name {
            const DISPATCH: &'static str = "per_arm";

            #[inline(never)]
            fn alloc(size: usize) -> *mut u8 {
                // SAFETY: nonzero size, power-of-two align.
                let l = unsafe { Layout::from_size_align_unchecked(size, ALIGN) };
                region_arm::alloc(region_arm::Kind::$kind, l)
            }

            #[inline(never)]
            fn dealloc(p: *mut u8, size: usize) {
                // SAFETY: `p` came from this arm with `size` bytes and is freed once.
                unsafe {
                    let l = Layout::from_size_align_unchecked(size, ALIGN);
                    region_arm::dealloc(region_arm::Kind::$kind, p, l)
                }
            }

            #[inline(never)]
            fn realloc(p: *mut u8, old: usize, new: usize) -> *mut u8 {
                // SAFETY: `p` is a live block of `old` bytes from this arm; `new` > 0.
                unsafe {
                    let l = Layout::from_size_align_unchecked(old, ALIGN);
                    region_arm::realloc(region_arm::Kind::$kind, p, l, new)
                }
            }
        }
    };
}

global_arm!(SeferArm => super::SEFER);
global_arm!(SeferDefaultArm => super::SEFER_DEFAULT);
global_arm!(SeferFastAdvArm => region_arm::FAST_ADV);
global_arm!(
    #[cfg(feature = "large-region")]
    SeferRegionAlwaysArm => super::region_always::REGION_ALWAYS
);
global_arm!(SeferPoolArm => super::dispatch::SEFER_POOL);
global_arm!(
    #[cfg(feature = "carve-first")]
    SeferCarve1Arm => super::arm::SEFER_CARVE1
);
global_arm!(MiArm => super::MI);
global_arm!(SysArm => System);
region_kind_arm!(RegionR64Arm => R64);
region_kind_arm!(RegionR64gArm => R64g);
region_kind_arm!(RegionR4mArm => R4m);
