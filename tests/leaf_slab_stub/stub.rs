// Stand-in for `crate::alloc_core::leaf_slab` in the source-included harnesses: the process
// pool needs the OS layer, which a harness does not compile. Plain allocations of the one
// chunk size `leaf_classes` asks for.
#[allow(unsafe_code)]
pub(crate) mod leaf_slab {
    use core::sync::atomic::{AtomicUsize, Ordering};
    use std::alloc::{alloc, dealloc, Layout};

    static CHUNK_BYTES: AtomicUsize = AtomicUsize::new(0);

    fn layout(bytes: usize) -> Layout {
        Layout::from_size_align(bytes, 8).expect("chunk layout")
    }

    pub fn take(chunk_bytes: usize) -> *mut u8 {
        CHUNK_BYTES.store(chunk_bytes, Ordering::Relaxed);
        // SAFETY: the size is non-zero and the layout is valid.
        unsafe { alloc(layout(chunk_bytes)) }
    }

    /// # Safety
    /// `chunk` came from `take` and is not used afterwards.
    pub unsafe fn give(chunk: *mut u8) {
        // SAFETY: the layout equals the one `take` used for every chunk.
        unsafe { dealloc(chunk, layout(CHUNK_BYTES.load(Ordering::Relaxed))) }
    }
}
