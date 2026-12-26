//! G6d (`docs/GHOST_CHECKS_PLAN.md`, P19): actual-source loom model of the
//! fallback heap's one-time init and its lock
//! (`crates/core/sefer-registry/src/fallback.rs`).
//! The real file takes its sync primitives from `super`; this root binds them
//! to loom and stands in for `HeapCore` with a loom cell every closure
//! writes, so a heap access not ordered by the READY publication or by the
//! lock is a loom causality violation.
//!
//! The production state lives in `static`s while loom objects live for one
//! execution, so each atomic stand-in holds the loom atomic of the current
//! execution and is re-created by `epoch()` at the start of every execution,
//! on the main thread, before any racing access (a warm-up execution
//! registers every static first). The statics are process-wide, so every
//! scenario runs inside the one test function below, sequentially.
//!
//! Proven on the production code: racing first callers run exactly one
//! initialiser (ghost `fallback/init-won` +1 per winner) and both reach the
//! one published heap; the lock serialises every closure and is released once
//! per acquire (ghost `fallback/held` returns to zero); `try_with_heap` never
//! reaches a heap that is not READY.
#![cfg(loom)]
#![allow(dead_code)]

use std::sync::atomic::{AtomicUsize as StdUsize, Ordering as StdOrdering};
use std::sync::Mutex;

pub(crate) use loom::sync::atomic::Ordering;

/// Current loom execution, bumped by `epoch()`.
static EPOCH: StdUsize = StdUsize::new(0);
/// Re-creation hooks of every stand-in touched so far.
type Hook = Box<dyn Fn() + Send>;
static REGISTRY: Mutex<Vec<Hook>> = Mutex::new(Vec::new());

/// Start of an execution: re-create every registered loom atomic here.
fn epoch() {
    EPOCH.fetch_add(1, StdOrdering::SeqCst);
    for hook in REGISTRY.lock().unwrap().iter() {
        hook();
    }
}

macro_rules! lazy_atomic {
    ($name:ident, $loom:ty, $value:ty) => {
        pub(crate) struct $name {
            init: $value,
            cell: Mutex<Option<(usize, &'static $loom)>>,
        }

        impl $name {
            pub(crate) const fn new(init: $value) -> Self {
                Self {
                    init,
                    cell: Mutex::new(None),
                }
            }
            /// This execution's loom atomic. Objects of earlier executions are
            /// leaked, never dropped outside the execution that made them.
            fn a(&'static self) -> &'static $loom {
                let epoch = EPOCH.load(StdOrdering::SeqCst);
                let mut cell = self.cell.lock().unwrap();
                if let Some((e, a)) = *cell {
                    if e == epoch {
                        return a;
                    }
                }
                let first = cell.is_none();
                let fresh: &'static $loom = Box::leak(Box::new(<$loom>::new(self.init)));
                *cell = Some((epoch, fresh));
                drop(cell);
                if first {
                    REGISTRY.lock().unwrap().push(Box::new(move || {
                        let _ = self.a();
                    }));
                }
                fresh
            }
            pub(crate) fn load(&'static self, order: Ordering) -> $value {
                self.a().load(order)
            }
            pub(crate) fn store(&'static self, value: $value, order: Ordering) {
                self.a().store(value, order)
            }
            pub(crate) fn compare_exchange(
                &'static self,
                current: $value,
                new: $value,
                success: Ordering,
                failure: Ordering,
            ) -> Result<$value, $value> {
                self.a().compare_exchange(current, new, success, failure)
            }
        }
    };
}

lazy_atomic!(AtomicU8, loom::sync::atomic::AtomicU8, u8);
lazy_atomic!(AtomicBool, loom::sync::atomic::AtomicBool, bool);
lazy_atomic!(AtomicU64, loom::sync::atomic::AtomicU64, u64);

impl AtomicU64 {
    pub(crate) fn fetch_add(&'static self, value: u64, order: Ordering) -> u64 {
        self.a().fetch_add(value, order)
    }
}

pub(crate) use loom::hint::spin_loop;
pub(crate) use loom::thread::yield_now;

#[allow(dead_code, unused_imports)]
#[path = "../crates/primitives/sefer-ghost/src/ghost/mod.rs"]
mod ghost;

/// The model never exits.
pub fn process_exit_in_progress() -> bool {
    false
}

static EXIT_LOCK_GIVEUPS: AtomicU64 = AtomicU64::new(0);

pub(crate) fn record_exit_lock_giveup() {
    EXIT_LOCK_GIVEUPS.fetch_add(1, Ordering::Relaxed);
}

#[cfg(feature = "bench-internals")]
#[doc(hidden)]
pub fn dbg_exit_lock_giveups() -> u64 {
    EXIT_LOCK_GIVEUPS.load(Ordering::Relaxed)
}

// The real type, so this stand-in cannot drift from production.
#[allow(dead_code)]
#[path = "../crates/core/sefer-policy/src/large_cache_config/cached_payload_decommit.rs"]
mod cached_payload_decommit;

mod alloc_core {
    #[cfg(feature = "bench-internals")]
    pub(crate) use crate::dbg_exit_lock_giveups;
    pub(crate) use crate::record_exit_lock_giveup;

    pub(crate) use crate::cached_payload_decommit::CachedPayloadDecommit;

    /// Minimal stand-in for the real builder type: opaque, const-built, only
    /// carried through the init path by the included source.
    #[cfg(feature = "alloc-decommit")]
    #[derive(Clone, Copy)]
    pub(crate) struct LargeCacheConfig;

    #[cfg(feature = "alloc-decommit")]
    impl LargeCacheConfig {
        pub(crate) const fn new() -> Self {
            Self
        }
    }

    pub(crate) mod segment_header {
        pub const OWNER_ID_FALLBACK: u32 = 0x7FFF_FFFE;
    }
}

/// `HeapCore::new` calls (harness bookkeeping, std atomics).
static INITS: StdUsize = StdUsize::new(0);

mod registry {
    pub(crate) mod fallback_hook {
        include!("../crates/core/sefer-registry/src/registry/fallback_hook.rs");
    }

    pub(crate) mod heap_registry {
        /// Stand-ins for the process-static fallback hit counters
        /// (`registry::heap_registry::FALLBACK_TCACHE_HITS` /
        /// `FALLBACK_LARGE_CACHE_HITS`): opaque stubs, never read here.
        #[cfg(feature = "fastbin")]
        pub(crate) static FALLBACK_TCACHE_HITS: () = ();
        #[cfg(feature = "alloc-decommit")]
        pub(crate) static FALLBACK_LARGE_CACHE_HITS: () = ();
    }

    /// Stand-in heap: one loom cell every closure writes.
    pub struct HeapCore {
        cell: loom::cell::UnsafeCell<u32>,
        /// Set by `bind_large_cache_hits` on the init path.
        #[cfg(feature = "alloc-decommit")]
        pub(crate) bound_large: bool,
        /// Set by `bind_tcache_hits` on the init path.
        #[cfg(feature = "fastbin")]
        pub(crate) bound_tcache: bool,
        /// Set by `init_in`: this heap was built straight into `FALLBACK`,
        /// not returned by value from `new` (the `small-lane-batch` branch).
        #[cfg(feature = "alloc-decommit")]
        in_place: bool,
    }

    impl HeapCore {
        pub fn new(owner: u32, decommit: crate::alloc_core::CachedPayloadDecommit) -> Option<Self> {
            assert_eq!(owner, crate::alloc_core::segment_header::OWNER_ID_FALLBACK);
            assert!(decommit == crate::alloc_core::CachedPayloadDecommit::Keep);
            crate::INITS.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
            Some(Self {
                cell: loom::cell::UnsafeCell::new(0),
                #[cfg(feature = "alloc-decommit")]
                bound_large: false,
                #[cfg(feature = "fastbin")]
                bound_tcache: false,
                #[cfg(feature = "alloc-decommit")]
                in_place: false,
            })
        }

        /// `alloc-decommit` twin of `new` taking the large-cache policy.
        #[cfg(feature = "alloc-decommit")]
        pub fn new_with_config(
            owner: u32,
            _config: crate::alloc_core::LargeCacheConfig,
        ) -> Option<Self> {
            Self::new(owner, crate::alloc_core::CachedPayloadDecommit::Keep)
        }

        /// One tracked write; returns how many closures touched this heap.
        pub fn touch(&mut self) -> u32 {
            // The `alloc-decommit` + `small-lane-batch` row compiles the
            // in-place branch, so every heap a closure reaches must carry the
            // marker.
            #[cfg(all(feature = "alloc-decommit", feature = "small-lane-batch"))]
            assert!(self.in_place, "heap was not built in place by init_in");
            // SAFETY: loom tracks the access; its exclusivity is the property
            // under test.
            self.cell.with_mut(|p| unsafe {
                *p += 1;
                *p
            })
        }

        /// In-place twin of `new` writing the heap straight into `dst`.
        #[cfg(feature = "alloc-decommit")]
        pub fn init_in(
            owner: u32,
            dst: &mut core::mem::MaybeUninit<Self>,
            decommit: crate::alloc_core::CachedPayloadDecommit,
        ) -> bool {
            assert_eq!(owner, crate::alloc_core::segment_header::OWNER_ID_FALLBACK);
            assert!(decommit == crate::alloc_core::CachedPayloadDecommit::Keep);
            let mut heap = Self::new(owner, decommit).expect("heap");
            heap.in_place = true;
            dst.write(heap);
            true
        }

        /// `init_in` carrying the requesting large-cache policy.
        #[cfg(feature = "alloc-decommit")]
        pub fn init_in_with_config(
            owner: u32,
            dst: &mut core::mem::MaybeUninit<Self>,
            _config: crate::alloc_core::LargeCacheConfig,
        ) -> bool {
            let keep = crate::alloc_core::CachedPayloadDecommit::Keep;
            Self::init_in(owner, dst, keep)
        }

        /// Plant the stub process-static hit-counter handle.
        #[cfg(feature = "alloc-decommit")]
        pub fn bind_large_cache_hits(&mut self, _counter: &'static ()) {
            self.bound_large = true;
        }

        /// `fastbin` twin of `bind_large_cache_hits`.
        #[cfg(feature = "fastbin")]
        pub fn bind_tcache_hits(&mut self, _counter: &'static ()) {
            self.bound_tcache = true;
        }

        /// First-wins policy match (the stand-in keeps every policy).
        #[cfg(feature = "alloc-decommit")]
        pub fn live_config_matches(&self, _config: &crate::alloc_core::LargeCacheConfig) -> bool {
            true
        }
    }
}

#[path = "../crates/core/sefer-registry/src/fallback.rs"]
mod fallback;

use loom::thread;

fn bounded(f: impl Fn() + Sync + Send + 'static) {
    let mut builder = loom::model::Builder::new();
    builder.preemption_bound = Some(2);
    builder.max_branches = 100_000;
    builder.check(f);
}

struct Ledger {
    held: i64,
    won: i64,
    inits: usize,
}

impl Ledger {
    fn now() -> Self {
        Self {
            held: ghost::count("fallback/held", 0),
            won: ghost::count("fallback/init-won", 0),
            inits: INITS.load(StdOrdering::SeqCst),
        }
    }
    fn since(&self) -> (i64, i64, usize) {
        let now = Self::now();
        (
            now.held - self.held,
            now.won - self.won,
            now.inits - self.inits,
        )
    }
}

/// Racing first callers: one initialiser, one heap, serialised closures.
fn racing_first_callers() {
    bounded(|| {
        epoch();
        let start = Ledger::now();
        let other = thread::spawn(|| fallback::with_heap(|heap| heap.touch()));
        let mine = fallback::with_heap(|heap| heap.touch());
        let theirs = other.join().unwrap();
        let mut seen = [mine.expect("heap"), theirs.expect("heap")];
        seen.sort_unstable();
        assert_eq!(
            seen,
            [1, 2],
            "both closures ran on the one heap, one after the other"
        );
        assert_eq!(
            start.since(),
            (0, 1, 1),
            "one initialiser, every acquire released"
        );
    });
}

/// `try_with_heap` racing the initialiser sees no heap or the published one.
fn try_racing_init() {
    bounded(|| {
        epoch();
        let start = Ledger::now();
        let init = thread::spawn(|| fallback::with_heap(|heap| heap.touch()));
        let tried = fallback::try_with_heap(|heap| heap.touch());
        let first = init.join().unwrap().expect("heap");
        match tried {
            None => assert_eq!(first, 1),
            Some(n) => {
                let mut seen = [n, first];
                seen.sort_unstable();
                assert_eq!(seen, [1, 2], "a READY try_with_heap shares the one heap");
            }
        }
        let (held, won, inits) = start.since();
        assert_eq!(
            (held, won, inits),
            (0, 1, 1),
            "one initialiser, every acquire released"
        );
    });
}

#[test]
fn fallback_init_and_lock_on_production_source() {
    // Warm-up: registers every static stand-in.
    loom::model(|| {
        epoch();
        let before_init = INITS.load(StdOrdering::SeqCst);
        let mut ran_before_init = false;
        assert!(!registry::fallback_hook::FallbackHook::global()
            .try_with_heap(&mut |_| ran_before_init = true));
        assert!(
            !ran_before_init,
            "unregistered hook must not invoke closure"
        );
        let mut fallback_ran_before_init = false;
        assert!(fallback::try_with_heap(|_| fallback_ran_before_init = true).is_none());
        assert!(
            !fallback_ran_before_init,
            "pre-init fallback try must not invoke closure"
        );
        assert_eq!(INITS.load(StdOrdering::SeqCst), before_init);

        // The first heap access, cfg-selected: under `alloc-decommit` the
        // winner builds the heap straight into `FALLBACK` carrying the
        // requested policy; otherwise plain `with_heap`. Same touch count.
        #[cfg(feature = "alloc-decommit")]
        let fallback_touched =
            fallback::with_heap_config(crate::alloc_core::LargeCacheConfig::new(), |heap| {
                heap.touch()
            })
            .expect("ready fallback");
        #[cfg(not(feature = "alloc-decommit"))]
        let fallback_touched = fallback::with_heap(|heap| heap.touch()).expect("ready fallback");
        assert_eq!(fallback_touched, 1);
        #[cfg(feature = "alloc-decommit")]
        assert_eq!(fallback::config_conflicts_total(), 0);
        #[cfg(feature = "alloc-decommit")]
        fallback::with_heap(|heap| {
            assert!(heap.bound_large, "large-cache hit counter bound at init");
        })
        .expect("ready fallback");
        #[cfg(feature = "fastbin")]
        fallback::with_heap(|heap| {
            assert!(heap.bound_tcache, "tcache hit counter bound at init");
        })
        .expect("ready fallback");
        let inits_after_ready = INITS.load(StdOrdering::SeqCst);
        let mut hook_touched = None;
        assert!(registry::fallback_hook::FallbackHook::global()
            .try_with_heap(&mut |heap| hook_touched = Some(heap.touch())));
        assert_eq!(
            INITS.load(StdOrdering::SeqCst),
            inits_after_ready,
            "registered hook must use the already-ready fallback"
        );
        assert_eq!(
            hook_touched,
            Some(fallback_touched + 1),
            "registered hook must access the same fallback heap as the direct witness"
        );
        let _ = fallback::lock_acquisitions();
        fallback::record_exit_lock_giveup();
    });
    racing_first_callers();
    try_racing_init();
}
