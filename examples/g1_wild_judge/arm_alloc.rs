//! What the timed workload is generic over.

/// One arm's allocator entry points, called directly from the timed code.
pub(super) trait ArmAlloc {
    /// The record's `dispatch` value.
    const DISPATCH: &'static str;
    fn alloc(size: usize) -> *mut u8;
    /// `p` is a live block of `size` bytes from this arm, freed once.
    fn dealloc(p: *mut u8, size: usize);
    /// `p` is a live block of `old` bytes from this arm; `new` > 0.
    fn realloc(p: *mut u8, old: usize, new: usize) -> *mut u8;
}
