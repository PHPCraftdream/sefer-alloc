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
        Self::write_fields(dst, id, core, depot_budget);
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
        Self::write_fields(dst, id, core, config.resolved_depot_budget_bytes() as u32);
        true
    }

    /// Initialise every field of `dst`, with an empty magazine.
    #[allow(unsafe_code)]
    #[cfg_attr(not(feature = "alloc-decommit"), allow(unused_variables))]
    fn write_fields(dst: &mut MaybeUninit<Self>, id: u32, core: AllocCore, depot_budget: u32) {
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
            Tcache::init_in(addr_of_mut!((*heap).tcache));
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
