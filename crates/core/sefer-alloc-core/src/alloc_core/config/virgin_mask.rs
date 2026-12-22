//! One bit per magazine slot: `u16` for the 16-slot magazine, `u64` for the
//! 64-slot magazine of `small-lane-batch`.

#[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
#[doc(hidden)]
pub type VirginMask = u16;

#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
#[doc(hidden)]
pub type VirginMask = u64;
