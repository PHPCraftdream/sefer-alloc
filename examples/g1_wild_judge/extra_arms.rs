//! `--cfg judge_extra_arms`: dummy arms, per-arm types and branches of the
//! shared `match`, to measure that adding arms does not move the others.

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig, SeferAlloc};

use super::arm_alloc::ArmAlloc;
use super::per_arm::global_arm;
use super::ALIGN;

macro_rules! extra_static {
    ($name:ident, $segments:expr) => {
        pub(super) static $name: SeferAlloc = SeferAlloc::with_config(
            LargeCacheConfig::new(CachedPayloadDecommit::Keep).huge_page_after_segments($segments),
        );
    };
}

extra_static!(EXTRA1, 2);
extra_static!(EXTRA2, 3);
extra_static!(EXTRA3, 4);
extra_static!(EXTRA4, 5);
global_arm!(Extra1Arm => EXTRA1);
global_arm!(Extra2Arm => EXTRA2);
global_arm!(Extra3Arm => EXTRA3);
global_arm!(Extra4Arm => EXTRA4);
