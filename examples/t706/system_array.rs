use std::alloc::{GlobalAlloc, Layout, System};

// Fixed host storage outside the allocator under test.
pub(super) struct SystemArray {
    ptr: *mut usize,
    len: usize,
    pub(super) filled: usize,
    layout: Layout,
}

// SAFETY: moves transfer sole ownership of the System allocation.
unsafe impl Send for SystemArray {}

impl SystemArray {
    pub(super) fn new(len: usize) -> SystemArray {
        assert!(len > 0, "SystemArray: zero-length storage");
        let byte_len = len
            .checked_mul(core::mem::size_of::<usize>())
            .expect("SystemArray: host byte length overflow");
        let layout = Layout::from_size_align(byte_len, core::mem::align_of::<usize>())
            .expect("SystemArray: invalid host layout");
        // SAFETY: valid nonzero layout; System returns null on failure.
        let raw = unsafe { System.alloc(layout) };
        assert!(!raw.is_null(), "SystemArray: allocation failed");
        SystemArray {
            ptr: raw.cast::<usize>(),
            len,
            filled: 0,
            layout,
        }
    }

    pub(super) fn push(&mut self, value: usize) {
        assert!(self.filled < self.len, "SystemArray::push: over capacity");
        let index = self.filled;
        // SAFETY: the checked slot lies in the live allocation.
        unsafe { self.ptr.add(index).write(value) };
        self.filled = index + 1;
    }

    pub(super) fn get(&self, index: usize) -> usize {
        assert!(
            index < self.filled,
            "SystemArray::get: slot not initialized"
        );
        // SAFETY: index < filled <= len, slot inside the live allocation.
        unsafe { self.ptr.add(index).read() }
    }
}

impl Drop for SystemArray {
    fn drop(&mut self) {
        // SAFETY: the pointer and exact layout stored at construction.
        unsafe { System.dealloc(self.ptr.cast(), self.layout) };
    }
}
