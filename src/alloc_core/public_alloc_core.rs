//! The crate-root `AllocCore` without `internals`: the engine's public
//! methods only.

use core::alloc::Layout;

#[cfg(feature = "alloc-decommit")]
use sefer_alloc_core::alloc_core::large_cache_config::LargeCacheConfig;
use sefer_alloc_core::alloc_core::CachedPayloadDecommit;

/// Single-threaded segment allocator, the engine under `SeferAlloc`.
///
/// One value owns its memory and returns it to the OS on drop; it is neither
/// `Send` nor `Sync`.
pub struct AllocCore(sefer_alloc_core::alloc_core::AllocCore);

impl AllocCore {
    /// New allocator with the default settings and the given `choice` for
    /// cached Large payloads. `None` if the OS refuses the first reservation.
    #[must_use]
    #[inline]
    pub fn new(choice: CachedPayloadDecommit) -> Option<Self> {
        sefer_alloc_core::alloc_core::AllocCore::new(choice).map(Self)
    }

    /// New allocator with explicit settings. `None` if the OS refuses the
    /// first reservation.
    #[cfg(feature = "alloc-decommit")]
    #[must_use]
    #[inline]
    pub fn new_with_config(config: LargeCacheConfig) -> Option<Self> {
        sefer_alloc_core::alloc_core::AllocCore::new_with_config(config).map(Self)
    }

    /// Allocate `layout`; null on failure. A zero size is rounded up to the
    /// smallest block.
    #[must_use]
    #[inline]
    pub fn alloc(&mut self, layout: Layout) -> *mut u8 {
        self.0.alloc(layout)
    }

    /// [`alloc`](Self::alloc) with the block's `layout.size()` bytes zeroed.
    #[must_use]
    #[inline]
    pub fn alloc_zeroed(&mut self, layout: Layout) -> *mut u8 {
        self.0.alloc_zeroed(layout)
    }

    /// Free a block. Null is ignored.
    ///
    /// # Safety
    ///
    /// A non-null `ptr` must be a block this value returned for `layout` and
    /// that has not been freed since.
    #[inline]
    #[allow(unsafe_code)] // the engine's caller-pointer contract, forwarded
    pub unsafe fn dealloc(&mut self, ptr: *mut u8, layout: Layout) {
        // SAFETY: the caller upholds the contract above, which is the engine's.
        unsafe { self.0.dealloc(ptr, layout) }
    }

    /// Resize a block to `new_size`; on null the old block is unchanged. A
    /// null `ptr` returns null.
    ///
    /// # Safety
    ///
    /// A non-null `ptr` must be a live block this value returned for
    /// `old_layout`, and `new_size` must be non-zero and, rounded up to the
    /// alignment, not exceed `isize::MAX`.
    #[must_use]
    #[inline]
    #[allow(unsafe_code)] // the engine's caller-pointer contract, forwarded
    pub unsafe fn realloc(&mut self, ptr: *mut u8, old_layout: Layout, new_size: usize) -> *mut u8 {
        // SAFETY: the caller upholds the contract above, which is the engine's.
        unsafe { self.0.realloc(ptr, old_layout, new_size) }
    }
}
