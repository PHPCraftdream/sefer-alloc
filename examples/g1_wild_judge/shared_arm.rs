//! The one type of all other (historical) arms: the `match` of `dispatch.rs`
//! on an arm set once.

use std::sync::OnceLock;

use super::arm::Arm;
use super::arm_alloc::ArmAlloc;
use super::dispatch::{a_alloc, a_dealloc, a_realloc};

static ARM: OnceLock<Arm> = OnceLock::new();

pub(super) struct SharedArm;

impl SharedArm {
    pub(super) fn set(arm: Arm) {
        ARM.set(arm).expect("shared arm set twice");
    }

    #[inline]
    fn arm() -> Arm {
        *ARM.get().expect("shared arm not set")
    }
}

impl ArmAlloc for SharedArm {
    const DISPATCH: &'static str = "shared";

    #[inline]
    fn alloc(size: usize) -> *mut u8 {
        a_alloc(Self::arm(), size)
    }

    #[inline]
    fn dealloc(p: *mut u8, size: usize) {
        a_dealloc(Self::arm(), p, size)
    }

    #[inline]
    fn realloc(p: *mut u8, old: usize, new: usize) -> *mut u8 {
        a_realloc(Self::arm(), p, old, new)
    }
}
