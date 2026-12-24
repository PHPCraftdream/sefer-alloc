//! Windows x86-64: this thread's heap pointer in a slot of the thread block (TEB).
//!
//! A `thread_local!` costs three dependent loads there (TLS array, module block,
//! cell); a `TlsAlloc` slot costs two, and the first one (the slot's offset) does
//! not depend on the thread. The cell in `tls_heap` stays the truth: a slot that
//! holds nothing only sends the caller to it.
//!
//! `get` is `pure, readonly` asm: the slot changes only through the opaque call
//! `TlsSetValue`, so the compiler cannot carry a value across a bind or teardown.
//! The index is never freed once published.
//!
//! `unsafe`: the three TLS functions of the OS and one `gs:` load.
#![allow(unsafe_code)]

use sefer_registry::registry::HeapCore;

#[cfg(all(windows, target_arch = "x86_64", not(miri)))]
mod imp {
    use super::HeapCore;
    use core::sync::atomic::{AtomicU32, Ordering::Relaxed};

    extern "system" {
        fn TlsAlloc() -> u32;
        fn TlsFree(index: u32) -> i32;
        fn TlsSetValue(index: u32, value: *mut core::ffi::c_void) -> i32;
    }

    pub(crate) const ENABLED: bool = true;

    /// Slots the thread block itself holds: `TEB::TlsSlots`.
    const SLOTS: u32 = 64;
    const SLOTS_OFFSET: u32 = 0x1480;
    /// `TEB::Self`: the thread block's own address, an even number, which `get`
    /// reads as "no heap" until a slot exists.
    const SELF_OFFSET: u32 = 0x30;
    /// `TEB::ProcessEnvironmentBlock`, a page-aligned address: "no slot for
    /// this process", so later binds do not ask the OS again.
    const NO_SLOT: u32 = 0x60;

    /// Offset of our slot in the thread block.
    static OFFSET: AtomicU32 = AtomicU32::new(SELF_OFFSET);

    /// The heap of this thread, if the slot holds one. A heap is stored as its
    /// address plus one; every other value the load can give is even.
    #[inline(always)]
    pub(crate) fn get() -> Option<*mut HeapCore> {
        let offset = u64::from(OFFSET.load(Relaxed));
        let value: *mut u8;
        // SAFETY: `OFFSET` is an 8-byte field of the thread block, which every
        // thread has; the load changes nothing.
        unsafe {
            core::arch::asm!(
                "mov {value}, gs:[{offset}]",
                offset = in(reg) offset,
                value = out(reg) value,
                options(pure, readonly, nostack, preserves_flags),
            );
        }
        if value.addr() & 1 == 0 {
            return None;
        }
        Some(value.wrapping_sub(1).cast())
    }

    /// Store `heap` (null: none) for this thread. Without a slot it does nothing.
    pub(crate) fn set(heap: *mut HeapCore) {
        let mut offset = OFFSET.load(Relaxed);
        if offset == SELF_OFFSET {
            if heap.is_null() {
                return;
            }
            // SAFETY: no preconditions. The OS zeroes a new slot in every thread.
            let index = unsafe { TlsAlloc() };
            let new = if index < SLOTS {
                SLOTS_OFFSET + index * 8
            } else {
                // None left (`u32::MAX`), or one outside the thread block.
                if index != u32::MAX {
                    // SAFETY: `index` was just allocated and is not used.
                    unsafe { TlsFree(index) };
                }
                NO_SLOT
            };
            offset = match OFFSET.compare_exchange(SELF_OFFSET, new, Relaxed, Relaxed) {
                Ok(_) => new,
                Err(won) => {
                    if new != NO_SLOT {
                        // SAFETY: as above.
                        unsafe { TlsFree(index) };
                    }
                    won
                }
            };
        }
        if offset == NO_SLOT {
            return;
        }
        let value = if heap.is_null() {
            core::ptr::null_mut()
        } else {
            heap.cast::<u8>().wrapping_add(1)
        };
        // SAFETY: the index belongs to a slot this process allocated and never frees.
        unsafe { TlsSetValue((offset - SLOTS_OFFSET) / 8, value.cast()) };
    }
}

#[cfg(not(all(windows, target_arch = "x86_64", not(miri))))]
mod imp {
    use super::HeapCore;

    pub(crate) const ENABLED: bool = false;

    #[inline(always)]
    pub(crate) fn get() -> Option<*mut HeapCore> {
        None
    }

    #[inline(always)]
    pub(crate) fn set(_heap: *mut HeapCore) {}
}

pub(crate) use imp::{get, set, ENABLED};
