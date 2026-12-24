//! `small-lane-batch`: the in-place constructors of [`HeapCore`].
//!
//! The magazine alone is about 25 KiB here, so these write the heap field by
//! field and the magazine class by class: no `HeapCore` or `Tcache` value is
//! built on the stack, in debug builds either. No by-value constructor is
//! compiled in this configuration.

use core::mem::MaybeUninit;
use core::ptr::addr_of_mut;

use crate::alloc_core::AllocCore;
use crate::registry::heap_core::state::tcache::Tcache;
use crate::registry::heap_core::HeapCore;

impl HeapCore {
    /// Build a heap bound to slot `id` in `dst`. Returns `false`, with nothing
    /// written, on primordial OOM.
    #[must_use]
    #[allow(unsafe_code)]
    pub(crate) fn init_in(
        id: u32,
        dst: &mut MaybeUninit<Self>,
        choice: crate::alloc_core::CachedPayloadDecommit,
    ) -> bool {
        // SAFETY: `Tcache::init_in` accepts any writable storage.
        unsafe { Self::build(id, dst, choice, Tcache::init_in) }
    }

    /// [`init_in`](Self::init_in) into a registry slot, leaving the empty
    /// magazine slots unwritten.
    ///
    /// # Safety
    ///
    /// Every byte of `dst` must be zero.
    #[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
    #[must_use]
    #[allow(unsafe_code)]
    pub(crate) unsafe fn init_slot(
        id: u32,
        dst: &mut MaybeUninit<Self>,
        choice: crate::alloc_core::CachedPayloadDecommit,
    ) -> bool {
        // SAFETY: the caller's zeroed `dst` is `init_zeroed_in`'s contract.
        unsafe { Self::build(id, dst, choice, Tcache::init_zeroed_in) }
    }

    /// # Safety
    ///
    /// `magazine`'s contract must hold for `dst`'s `tcache`.
    #[allow(unsafe_code)]
    unsafe fn build(
        id: u32,
        dst: &mut MaybeUninit<Self>,
        choice: crate::alloc_core::CachedPayloadDecommit,
        magazine: unsafe fn(*mut Tcache),
    ) -> bool {
        // SAFETY: `id` names a lease-held registry slot or the non-slot
        // `OWNER_ID_FALLBACK` sentinel, and the core is installed in that same
        // slot or static before any allocation is issued, per
        // `AllocCore::new_with_owner`'s contract.
        let Some(core) = (unsafe { AllocCore::new_with_owner(id, choice) }) else {
            return false;
        };
        #[cfg(feature = "alloc-decommit")]
        let depot_budget = crate::alloc_core::LargeCacheConfig::new(
            crate::alloc_core::CachedPayloadDecommit::Keep,
        )
        .resolved_depot_budget_bytes() as u32;
        #[cfg(not(feature = "alloc-decommit"))]
        let depot_budget = 0;
        // SAFETY: forwarded from the caller.
        unsafe { Self::write_fields(dst, id, core, depot_budget, magazine) };
        true
    }

    /// [`init_in`](Self::init_in) with the large-cache `config`.
    #[cfg(feature = "alloc-decommit")]
    #[must_use]
    #[allow(unsafe_code)]
    pub(crate) fn init_in_with_config(
        id: u32,
        dst: &mut MaybeUninit<Self>,
        config: crate::alloc_core::LargeCacheConfig,
    ) -> bool {
        // SAFETY: `Tcache::init_in` accepts any writable storage.
        unsafe { Self::build_with_config(id, dst, config, Tcache::init_in) }
    }

    /// [`init_slot`](Self::init_slot) with the large-cache `config`.
    ///
    /// # Safety
    ///
    /// Every byte of `dst` must be zero.
    #[cfg(all(
        feature = "alloc-decommit",
        feature = "small-lane-batch",
        not(feature = "hardened")
    ))]
    #[must_use]
    #[allow(unsafe_code)]
    pub(crate) unsafe fn init_slot_with_config(
        id: u32,
        dst: &mut MaybeUninit<Self>,
        config: crate::alloc_core::LargeCacheConfig,
    ) -> bool {
        // SAFETY: the caller's zeroed `dst` is `init_zeroed_in`'s contract.
        unsafe { Self::build_with_config(id, dst, config, Tcache::init_zeroed_in) }
    }

    /// # Safety
    ///
    /// `magazine`'s contract must hold for `dst`'s `tcache`.
    #[cfg(feature = "alloc-decommit")]
    #[allow(unsafe_code)]
    unsafe fn build_with_config(
        id: u32,
        dst: &mut MaybeUninit<Self>,
        config: crate::alloc_core::LargeCacheConfig,
        magazine: unsafe fn(*mut Tcache),
    ) -> bool {
        // Process-wide setting: the first config materialised wins.
        #[cfg(feature = "alloc-xthread")]
        let _ = sefer_segment::segment_route::route_pin_cache::publish_configured_slots(
            config.resolved_route_pin_cache_slots(),
        );
        // SAFETY: the owner-id protocol of `init_in`, per
        // `AllocCore::new_with_config_for_owner`'s contract.
        let Some(core) = (unsafe { AllocCore::new_with_config_for_owner(config, id) }) else {
            return false;
        };
        let depot_budget = config.resolved_depot_budget_bytes() as u32;
        // SAFETY: forwarded from the caller.
        unsafe { Self::write_fields(dst, id, core, depot_budget, magazine) };
        true
    }

    /// Initialise every field of `dst`, with an empty magazine.
    ///
    /// # Safety
    ///
    /// `magazine`'s contract must hold for `dst`'s `tcache`.
    #[allow(unsafe_code)]
    #[cfg_attr(not(feature = "alloc-decommit"), allow(unused_variables))]
    unsafe fn write_fields(
        dst: &mut MaybeUninit<Self>,
        id: u32,
        core: AllocCore,
        depot_budget: u32,
        magazine: unsafe fn(*mut Tcache),
    ) {
        let heap = dst.as_mut_ptr();
        // SAFETY: `heap` is `dst`'s storage: valid, aligned and exclusively
        // borrowed. Each place is a field of `*heap`, written without reading
        // it; the pattern below the `impl` pins that the list is complete.
        unsafe {
            addr_of_mut!((*heap).id).write(id);
            addr_of_mut!((*heap).core).write(core);
            #[cfg(feature = "alloc-xthread")]
            addr_of_mut!((*heap).background_cursor).write((0, 0));
            #[cfg(feature = "alloc-xthread")]
            addr_of_mut!((*heap).large_hot_cursor).write(0);
            magazine(addr_of_mut!((*heap).tcache));
            addr_of_mut!((*heap).depot).write(None);
            #[cfg(feature = "alloc-decommit")]
            addr_of_mut!((*heap).depot_budget).write(depot_budget);
            addr_of_mut!((*heap).tcache_hits).write(None);
        }
    }
}

// A field added to `HeapCore` must be written by `write_fields`.
const _: fn(&HeapCore) = |HeapCore {
                              id: _,
                              core: _,
                              #[cfg(feature = "alloc-xthread")]
                                  background_cursor: _,
                              #[cfg(feature = "alloc-xthread")]
                                  large_hot_cursor: _,
                              tcache: _,
                              depot: _,
                              #[cfg(feature = "alloc-decommit")]
                                  depot_budget: _,
                              tcache_hits: _,
                          }| {};
