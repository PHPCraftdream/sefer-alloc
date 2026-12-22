//! P611 C1 (`flush-mix`): overflow-arm dispatch to
//! `AllocCore::flush_class_mix`. Gated at the `mod` declaration in
//! `free/mod.rs` (`alloc-global` + `fastbin` + `flush-mix`); no extra cfg
//! inside this file.

use crate::registry::heap_core::HeapCore;

impl HeapCore {
    /// P611 C1 (`flush-mix`): overflow-arm dispatch to
    /// `AllocCore::flush_class_mix`. Mirrors the production macro's
    /// `bench-internals` flush-ablation interception and `record_real_flush`
    /// call exactly, then passes the caller's proven `root` and the half batch.
    #[cold]
    #[inline(never)]
    #[allow(unsafe_code)] // Caller-pointer contract identical to the production overflow arm.
    pub(super) fn flush_overflow_mix(&mut self, c: usize, root: *mut u8) {
        use crate::registry::heap_core::state::tcache::FLUSH_N;
        #[cfg(feature = "bench-internals")]
        let flush_ablated = crate::registry::heap_core::diag::flush_ablate::ablate_active()
            && crate::registry::heap_core::diag::flush_ablate::divert(
                c,
                &self.tcache.classes[c].slots[..FLUSH_N],
                self,
            );
        #[cfg(feature = "bench-internals")]
        if !flush_ablated {
            crate::registry::heap_core::diag::flush_ablate::record_real_flush(c, FLUSH_N);
            // SAFETY (R6-MS-3): every slot in `slots[0..FLUSH_N]` is a valid
            // live small-class-`c` allocation owned by this core's magazine,
            // freed exactly once here; `root` is the canonical root of the
            // block being freed, derived by the caller's owner path.
            unsafe {
                self.core
                    .flush_class_mix(c, root, &self.tcache.classes[c].slots[..FLUSH_N]);
            }
        }
        #[cfg(not(feature = "bench-internals"))]
        {
            // SAFETY (R6-MS-3): every slot in `slots[0..FLUSH_N]` is a valid
            // live small-class-`c` allocation owned by this core's magazine,
            // freed exactly once here; `root` is the canonical root of the
            // block being freed, derived by the caller's owner path.
            unsafe {
                self.core
                    .flush_class_mix(c, root, &self.tcache.classes[c].slots[..FLUSH_N]);
            }
        }
    }
}
