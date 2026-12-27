mod bitmap_cut;
mod bitmap_record;
mod bitmap_scan;
// Source-include tests compile this module without the drain that uses it.
#[cfg(feature = "bench-internals")]
#[allow(dead_code)]
mod prf01_sidecar_oracle;
#[cfg(feature = "bench-internals")]
#[allow(unused_imports)]
#[doc(hidden)]
pub use prf01_sidecar_oracle::Prf01SidecarOracle;
mod sidecar_bitmap;
// Atomic seam: the included-source Loom harness (tests/loom_sidecar_bitmap_actual.rs)
// substitutes loom atomics by re-exporting these names from its shim module;
// `leaf_classes` consumes them one module down, through `sidecar_bitmap`.
pub(crate) use bitmap_cut::BitmapCut;
pub(crate) use bitmap_record::BitmapRecord;
pub(crate) use bitmap_scan::BitmapScan;
pub(crate) use core::sync::atomic::{AtomicPtr, AtomicU16, AtomicU64, AtomicU8, Ordering};
#[cfg(all(
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals",
    target_os = "linux"
))]
// Task #664 bench-hook input: real leaf-chunk geometry for
// `segment_route::pool_hooks`; NOT stable API.
// Unused where a test includes these sources without `pool_hooks`.
#[allow(unused_imports)]
pub(crate) use sidecar_bitmap::CHUNK_BYTES_FOR_POOL_HOOK;
#[cfg_attr(not(feature = "alloc-global"), allow(unused_imports))]
pub(crate) use sidecar_bitmap::*;
