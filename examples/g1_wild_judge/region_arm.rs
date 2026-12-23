//! P646 stage 0, THROWAWAY judge arms: `region_r64`, `region_r64g`,
//! `region_r4m` (Large blocks above `LARGE_MIN` from [`RegionHeap`], the rest
//! from `sefer_default`) and `sefer_fast_adv` (huge-page advice on every Large
//! block). Entry point: `SeferAlloc`'s `GlobalAlloc` methods, plus this
//! dispatch above them. Linux, `production-fast` only.

use std::alloc::{GlobalAlloc, Layout};
use std::cell::RefCell;
use std::collections::HashSet;

use super::region_gate::{is_dense, resident_pages, Gate};
use super::region_heap::{RegionHeap, IDLE_BASE, REGION_BYTES, SHARE_CAP};
use super::ALIGN;

/// The old path of the emulator arms: `sefer_default` without product regions,
/// which `large-region` would otherwise switch on in mode `Auto`.
#[cfg(feature = "large-region")]
static SEFER_DEFAULT: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(
    sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).large_region(
        sefer_alloc::LargeRegionConfig::new().mode(sefer_alloc::LargeRegionMode::Off),
    ),
);
#[cfg(not(feature = "large-region"))]
use super::SEFER_DEFAULT;

/// Requests above the small limit (253 KiB) are Large.
pub(super) const LARGE_MIN: usize = sefer_alloc::SegmentLayout::SMALL_MAX;
/// From this request size the shipped default advises huge pages, so an old-path
/// block is not on fresh 4 KiB pages.
const ADVISE_MIN: usize = 8 << 20;

#[derive(Clone, Copy, Debug)]
pub(super) enum Kind {
    R64,
    R64g,
    R4m,
}

/// Build and platform the arms are meant for.
pub(super) const AVAILABLE: bool = cfg!(all(
    target_os = "linux",
    feature = "peak-retention",
    feature = "small-lane-batch"
));

/// `sefer_fast_adv`: defaults plus advice on every Large block, whole span.
pub(super) const FAST_ADV_CONFIG: sefer_alloc::LargeCacheConfig =
    sefer_alloc::LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .huge_page_mode(sefer_alloc::LargeThpMode::Always)
        .huge_page_block_min_bytes(LARGE_MIN + 1)
        .huge_page_extent(sefer_alloc::ThpExtent::UsablePrefix);
pub(super) static FAST_ADV: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::with_config(FAST_ADV_CONFIG);

struct State {
    heap: RegionHeap,
    gate: Option<Gate>,
    /// Old-path block waiting to be judged: `(address, size)`.
    pending: Option<(*mut u8, usize)>,
    /// Old-path addresses seen: only a new one is surely fresh memory.
    seen: HashSet<usize>,
}

thread_local! {
    static STATE: RefCell<Option<State>> = const { RefCell::new(None) };
}

fn with<R>(kind: Kind, f: impl FnOnce(&mut State) -> R) -> R {
    STATE.with(|s| {
        let mut s = s.borrow_mut();
        let state = s.get_or_insert_with(|| {
            let unit = match kind {
                Kind::R64 | Kind::R64g => 64 << 10,
                Kind::R4m => 4 << 20,
            };
            State {
                heap: RegionHeap::new(unit, IDLE_BASE, SHARE_CAP),
                gate: matches!(kind, Kind::R64g).then(Gate::default),
                pending: None,
                seen: HashSet::with_capacity(8192),
            }
        });
        f(state)
    })
}

fn layout(size: usize) -> Layout {
    // SAFETY: nonzero judge size, power-of-two align.
    unsafe { Layout::from_size_align_unchecked(size, ALIGN) }
}

impl State {
    /// First thing of every Large call: judge the pending old-path block.
    fn settle(&mut self) {
        // Every Large call settles first, so the pending block is still live.
        if let (Some(gate), Some((p, size))) = (self.gate.as_mut(), self.pending.take()) {
            let (resident, pages) = resident_pages(p, size);
            gate.sample(is_dense(resident, pages));
        }
    }

    fn old_alloc(&mut self, size: usize) -> *mut u8 {
        // SAFETY: valid nonzero layout.
        let p = unsafe { SEFER_DEFAULT.alloc(layout(size)) };
        if self.gate.is_some() && !p.is_null() {
            let fresh = self.seen.insert(p.addr());
            if fresh && size < ADVISE_MIN {
                self.pending = Some((p, size));
            }
        }
        p
    }

    fn large_alloc(&mut self, size: usize) -> *mut u8 {
        let region = self.gate.as_mut().is_none_or(Gate::route_to_region);
        if region {
            if let Some(p) = self.heap.alloc(size) {
                return p;
            }
        }
        self.old_alloc(size)
    }
}

pub(super) fn alloc(kind: Kind, l: Layout) -> *mut u8 {
    if l.size() <= LARGE_MIN {
        // SAFETY: valid nonzero layout.
        return unsafe { SEFER_DEFAULT.alloc(l) };
    }
    with(kind, |s| {
        s.settle();
        s.large_alloc(l.size())
    })
}

/// # Safety
/// `p` is a live block of this arm with layout `l`, freed once.
pub(super) unsafe fn dealloc(kind: Kind, p: *mut u8, l: Layout) {
    // A region block is always larger than `LARGE_MIN`.
    if l.size() > LARGE_MIN {
        let done = with(kind, |s| {
            s.settle();
            let owned = s.heap.owns(p);
            if owned {
                s.heap.free(p);
            }
            owned
        });
        if done {
            return;
        }
    }
    // SAFETY: not a region block, so it came from `SEFER_DEFAULT` with `l`.
    unsafe { SEFER_DEFAULT.dealloc(p, l) }
}

/// # Safety
/// `p` is a live block of this arm with layout `l`; `new` is nonzero.
pub(super) unsafe fn realloc(kind: Kind, p: *mut u8, l: Layout, new: usize) -> *mut u8 {
    let old = l.size();
    if old <= LARGE_MIN && new <= LARGE_MIN {
        // SAFETY: a small block of `SEFER_DEFAULT` with `l`.
        return unsafe { SEFER_DEFAULT.realloc(p, l, new) };
    }
    with(kind, |s| {
        s.settle();
        let owned = old > LARGE_MIN && s.heap.owns(p);
        if owned && new > LARGE_MIN && s.heap.resize_in_place(p, new) {
            return p;
        }
        if !owned {
            let to_region = old <= LARGE_MIN && s.gate.as_mut().is_none_or(Gate::route_to_region);
            if !to_region {
                // SAFETY: an old-path block of `SEFER_DEFAULT` with `l`.
                return unsafe { SEFER_DEFAULT.realloc(p, l, new) };
            }
        }
        // A move across the two sources, or between region runs.
        let q = if new <= LARGE_MIN {
            // SAFETY: valid nonzero layout.
            unsafe { SEFER_DEFAULT.alloc(layout(new)) }
        } else if owned {
            s.large_alloc(new)
        } else {
            s.heap.alloc(new).unwrap_or_else(|| s.old_alloc(new))
        };
        if q.is_null() {
            return q;
        }
        // SAFETY: both blocks are live, distinct and hold `min(old, new)` bytes.
        unsafe { std::ptr::copy_nonoverlapping(p, q, old.min(new)) };
        if owned {
            s.heap.free(p);
        } else {
            // SAFETY: the old block came from `SEFER_DEFAULT` with `l`.
            unsafe { SEFER_DEFAULT.dealloc(p, l) };
        }
        q
    })
}

/// Times the gate of this thread's `r64g` arm has opened (selftest).
pub(super) fn gate_opened() -> u64 {
    with(Kind::R64g, |s| {
        s.settle();
        s.gate.as_ref().map_or(0, |g| g.opened)
    })
}

/// The `,"region":{…}` record suffix of a region arm.
pub(super) fn region_json(kind: Kind) -> String {
    with(kind, |s| {
        s.settle();
        let h = &s.heap;
        let t = h.stats;
        let gate = match s.gate.as_ref() {
            None => "null".to_string(),
            Some(g) => format!(
                "{{\"open_end\":{},\"opened\":{},\"closed\":{},\"checks\":{},\"period_end\":{},\"samples\":{},\"dense_samples\":{}}}",
                g.is_open(),
                g.opened,
                g.closed,
                g.checks,
                g.period(),
                g.samples,
                g.dense_samples
            ),
        };
        format!(
            ",\"region\":{{\"unit\":{},\"region_bytes\":{REGION_BYTES},\"large_min\":{LARGE_MIN},\
             \"idle_base\":{IDLE_BASE},\"share_cap\":{SHARE_CAP},\"regions_created\":{},\
             \"regions_advised\":{},\"runs_carved\":{},\"runs_freed\":{},\"runs_merged\":{},\
             \"grown_in_place\":{},\"shrunk_in_place\":{},\"refused\":{},\"purged_chunks\":{},\
             \"purged_bytes\":{},\"peak_live_bytes\":{},\"live_end\":{},\"idle_end\":{},\
             \"idle_limit_end\":{},\"gate\":{gate}}}",
            h.unit(),
            t.regions_created,
            t.regions_advised,
            t.runs_carved,
            t.runs_freed,
            t.runs_merged,
            t.grown_in_place,
            t.shrunk_in_place,
            t.refused,
            t.purged_chunks,
            t.purged_bytes,
            t.peak_live_bytes,
            h.live_bytes(),
            h.idle_bytes(),
            h.idle_limit()
        )
    })
}

/// The `,"fast_adv":{…}` record suffix: resolved settings and advice taken
/// (diagnostic build only, else empty).
pub(super) fn fast_adv_json() -> String {
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    ))]
    {
        use sefer_alloc::alloc_core::policy::large_thp_runtime::ThpRuntime;
        let r = FAST_ADV_CONFIG.dbg_resolved_thp_tuple();
        return format!(
            ",\"fast_adv\":{{\"mode\":\"{:?}\",\"min_bytes\":{},\"extent\":\"{:?}\",\
             \"process_matches\":{},\"tuple_conflicts\":{},\"advised_bytes\":{}}}",
            r.mode,
            r.min_bytes,
            r.extent,
            ThpRuntime::current() == r,
            ThpRuntime::conflicts(),
            ThpRuntime::advised_bytes_total()
        );
    }
    #[allow(unreachable_code)]
    String::new()
}
