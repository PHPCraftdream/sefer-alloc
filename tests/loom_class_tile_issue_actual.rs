//! Task #256 §6b item 1: ACTUAL-SOURCE loom model for the 1 KiB tile class
//! records on the REAL 4 MiB `SmallSidecar` geometry (loom atomics), per the
//! precedent in `tests/loom_b4_r1_pin_cache.rs` (`#[path]` source includes;
//! included files resolve `super::` atomics, and this root re-exports loom's,
//! so the production registration chain `RouteDirectory` → `issue_small` →
//! `SmallSidecar::issue` → `ClassLeaves::issue` → `issue_tile` and the
//! producer/cut chain `publish` → SeqCst RMW → owner `scan`/`next_cut`/`pop`
//! run VERBATIM on loom atomics). Full narrative:
//! `docs/research/256_implementation_notes.md`.
//!
//! Geometry: FULL production — `SEGMENT = 4 MiB` (const), `WORDS == 4096`,
//! `GRANULES == 262_144`, `TILES == 4096` loom `AtomicU16` records; asserted
//! by the harness; NO reduced-geometry fallback. Class table (shim):
//! `block_size = {16, 32, 1024, 4096}` — classes 2/3 tile-mode, 0/1
//! leaf-mode; `SMALL_CLASS_COUNT = 4 <= 63` keeps the 6-bit record bound.
//! Role separation (design §11): OWNER ops (`scan`/`next_cut`/`pop`, owner
//! `encoded` readback, `reset_class_codes`) go through the owner capability
//! `RouteRegistration::small_sidecar()`, never a lookup `RoutePin`;
//! producer/reader threads keep the lookup `RoutePin` for `publish` and their
//! concurrent `encoded` reads (allowed for the pinned producer/reader).
//!
//! Coverage: record init/read/write with the exact local-granule check;
//! leaf-side `issue_local`/`issue_in` batch transitions; tile issue racing
//! the reader and the cut; drain-then-reset vs reader (stale-overlaid-leaf
//! schedule); exact-start publisher-gate rejection; §6 item 7 same-tile
//! post-cut publisher schedule. Explicitly omitted (design §6b split):
//! the `RoutedIssueRun`/`IssueRun`/`RouteSlots` preflight branches — they
//! resolve the whole `segment_table::impl_group` owner stack (slot tables
//! over live `SegmentHeader`s/heap state) unmodelable under loom's
//! cooperative scheduler; their tile branches are covered by the step-3B
//! real integration routes in `tests/class_code_tile_records.rs`. No
//! reduced-geometry loom harness exists. Full schedules/counterfactuals:
//! `docs/research/256_implementation_notes.md`.
#![cfg(all(loom, feature = "internals"))]

// Crate-path alias for the source-included canonical `support/reservation_state.rs`
// (reads the codec through `crate::segment::segment_header`).
pub(crate) mod segment {
    pub(crate) mod segment_header {
        pub(crate) use crate::alloc_core::segment_header::*;
    }
}

// Atomic seam: `#[path]`-included production files resolve `super::` atomics; these ARE loom's.
pub(crate) use loom::sync::atomic::{
    fence, AtomicBool, AtomicPtr, AtomicU16, AtomicU64, AtomicU8, AtomicUsize, Ordering,
};

// Pass 9.1: the source-included `route_directory.rs` / `pin.rs` resolve
// `crate::large_payload_address_matches` — in production the sefer-segment
// crate-root pure helper (lib.rs); mirrored verbatim here.
pub(crate) fn large_payload_address_matches(
    address: usize,
    base: usize,
    payload_offset: usize,
) -> bool {
    base.checked_add(payload_offset) == Some(address)
}

mod alloc_core {
    pub(crate) fn process_exit_in_progress() -> bool {
        false
    }
    pub(crate) fn record_exit_lock_giveup() {}

    #[cfg(feature = "alloc-decommit")]
    pub(crate) use sefer_policy::large_cache_config;

    // Mirrors `alloc_core::state_byte::StateByte::shadow_reject`: under
    // `misuse-checks`/debug assertions a rejected misuse aborts in production,
    // but this model asserts the boolean `false` return; the no-op stub keeps
    // the guard non-aborting under loom's cooperative runner.
    #[allow(dead_code)]
    pub mod state_byte {
        pub struct StateByte;
        impl StateByte {
            pub fn shadow_reject(_site: &'static [u8]) {}
        }
    }
    // Mirrors `alloc_core::fatal` for the source-included primitives.
    pub(crate) mod fatal {
        pub fn fatal(msg: &'static [u8]) -> ! {
            use std::io::Write;
            let _ = std::io::stderr().write_all(msg);
            std::process::abort()
        }
    }
    // The leaf pool needs the OS layer; the harness allocates chunks directly.
    include!("leaf_slab_stub/stub.rs");
    // Full production geometry (see the header): 4096 pending words and tiles.
    pub(crate) mod os {
        pub const SEGMENT: usize = 4 * 1024 * 1024;
    }
    // Production MIN_BLOCK; the model's one seam is a TILE class table, so
    // `block_size(class) >= 1024` picks tile records for 2/3, leaves for 0/1.
    pub(crate) mod size_classes {
        pub const MIN_BLOCK: usize = 16;
        pub const SMALL_CLASS_COUNT: usize = 4;
        pub struct SizeClasses;
        impl SizeClasses {
            /// Classes 0/1: 16/32 B (leaf mode); 2/3: 1024/4096 B (tile mode).
            pub const fn block_size(idx: usize) -> usize {
                match idx {
                    0 => 16,
                    1 => 32,
                    2 => 1024,
                    3 => 4096,
                    _ => 0,
                }
            }
            #[cfg(feature = "class-run-records")]
            pub const fn divides(idx: usize, off: usize) -> bool {
                off.is_multiple_of(Self::block_size(idx))
            }
        }
    }
    pub(crate) mod segment_layout {
        pub const SIDECAR_WORD_BYTES: usize =
            crate::alloc_core::size_classes::MIN_BLOCK * u64::BITS as usize;
    }
    pub(crate) mod reservation_state {
        // The real wrapper, source-included at this crate's root.
        pub(crate) use crate::reservation_state::LargeReservationState;
    }
    pub(crate) mod remote_bitmap {
        pub(crate) use crate::bitmap_cut::BitmapCut;
        pub(crate) use crate::bitmap_scan::BitmapScan;
        pub(crate) use crate::sidecar_bitmap::{ClassLeaves, SidecarBitmap};
    }
    // COMPILE-ONLY shim of the Large phase-word codec (`segment_header/terminal_words.rs`); never executed.
    pub(crate) mod segment_header {
        pub(crate) const MAX_LARGE_GENERATION: u64 = u64::MAX >> 3;
        #[derive(Clone, Copy, Debug, Eq, PartialEq)]
        #[repr(u8)]
        pub(crate) enum LargePhase {
            Unused = 0,
            Initializing = 1,
            Live = 2,
            Pending = 3,
            Consuming = 4,
            Cached = 5,
            Released = 6,
        }
        pub(crate) fn pack_large_state(phase: LargePhase, generation: u64) -> u64 {
            (generation << 3) | phase as u64
        }
        pub(crate) const fn large_generation(word: u64) -> u64 {
            word >> 3
        }
        pub(crate) const fn large_phase(word: u64) -> Option<LargePhase> {
            match word & ((1 << 3) - 1) {
                0 => Some(LargePhase::Unused),
                1 => Some(LargePhase::Initializing),
                2 => Some(LargePhase::Live),
                3 => Some(LargePhase::Pending),
                4 => Some(LargePhase::Consuming),
                5 => Some(LargePhase::Cached),
                6 => Some(LargePhase::Released),
                _ => None,
            }
        }
        pub(crate) const fn next_large_generation(generation: u64) -> Option<u64> {
            if generation >= MAX_LARGE_GENERATION {
                None
            } else {
                Some(generation + 1)
            }
        }
    }
    // The source-included route files resolve RoutePin through the
    // production compatibility path; re-export the harness's included type.
    pub(crate) mod segment_route {
        pub(crate) use crate::pin::RoutePin;
    }
    // COMPILE-ONLY shim for the Large-span membership check; the model registers only Small routes.
    pub(crate) struct AllocCore;
    impl AllocCore {
        pub(crate) fn large_payload_address_matches(
            _addr: usize,
            _payload: usize,
            _len: usize,
        ) -> bool {
            false
        }
    }
}

// Locking-primitive seam ONLY: same API as the production spin lock, realized on a real
// CAS spin whose every retry yields via `loom::thread::yield_now()` so the cooperative
// explorer makes progress (loom atomics have no `const` constructors and
// `RouteDirectory::new` is a `const fn`). The body of `RouteDirectory::remove` (unlink +
// `linked.store(false, Release)` under the lock) executes verbatim through this wrapper.
mod shard_lock {
    use core::cell::UnsafeCell;
    use core::ops::{Deref, DerefMut};

    pub(crate) struct ShardLock<T> {
        locked: core::sync::atomic::AtomicBool,
        value: UnsafeCell<T>,
    }

    // SAFETY (same contract as production `ShardLock`): access to `value`
    // is serialized by the lock word; `T: Send` lets the guard hand `&mut T`
    // to whichever thread holds the lock.
    unsafe impl<T: Send> Sync for ShardLock<T> {}
    unsafe impl<T: Send> Send for ShardLock<T> {}

    pub(crate) struct ShardGuard<'a, T>(&'a ShardLock<T>);

    impl<T> ShardLock<T> {
        pub(crate) const fn new(value: T) -> Self {
            Self {
                locked: core::sync::atomic::AtomicBool::new(false),
                value: UnsafeCell::new(value),
            }
        }
        pub(crate) fn lock_unless_exiting(
            &self,
            exiting: impl Fn() -> bool,
            _giveup: impl Fn(),
        ) -> Option<ShardGuard<'_, T>> {
            if exiting() {
                return None;
            }
            while self
                .locked
                .compare_exchange_weak(
                    false,
                    true,
                    core::sync::atomic::Ordering::Acquire,
                    core::sync::atomic::Ordering::Relaxed,
                )
                .is_err()
            {
                loom::thread::yield_now();
            }
            Some(ShardGuard(self))
        }
        #[allow(dead_code)] // production API parity; the model locks via lock_unless_exiting only
        pub(crate) fn lock(&self) -> ShardGuard<'_, T> {
            loop {
                if self
                    .locked
                    .compare_exchange_weak(
                        false,
                        true,
                        core::sync::atomic::Ordering::Acquire,
                        core::sync::atomic::Ordering::Relaxed,
                    )
                    .is_ok()
                {
                    return ShardGuard(self);
                }
                loom::thread::yield_now();
            }
        }
    }

    impl<T> Deref for ShardGuard<'_, T> {
        type Target = T;
        fn deref(&self) -> &T {
            // SAFETY: the guard holds the lock.
            unsafe { &*self.0.value.get() }
        }
    }
    impl<T> DerefMut for ShardGuard<'_, T> {
        fn deref_mut(&mut self) -> &mut T {
            // SAFETY: the guard holds the lock exclusively.
            unsafe { &mut *self.0.value.get() }
        }
    }
    impl<T> Drop for ShardGuard<'_, T> {
        fn drop(&mut self) {
            self.0
                .locked
                .store(false, core::sync::atomic::Ordering::Release);
        }
    }
}

// ---- source-included production files (verbatim) ----

// `#[allow(dead_code)]` is scoped to the model: the harness exercises a narrower surface than production.
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/remote_bitmap/bitmap_cut.rs"]
mod bitmap_cut;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/remote_bitmap/bitmap_record.rs"]
mod bitmap_record;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/remote_bitmap/bitmap_scan.rs"]
mod bitmap_scan;
#[allow(dead_code)]
// CANONICAL implementation (not the alloc-core facade shim): resolves `super::{AtomicU64, Ordering}` — loom's.
#[path = "../crates/core/sefer-segment/src/support/reservation_state.rs"]
mod reservation_state;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap.rs"]
mod sidecar_bitmap;

#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/segment_route/directory/mod.rs"]
mod directory;

// Ghost checks in the included production files (docs/GHOST_CHECKS_PLAN.md):
// cfg(loom) is a ghost build, so their assertions run inside every schedule.
#[path = "../crates/primitives/sefer-ghost/src/ghost/mod.rs"]
mod ghost;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/segment_route/route_protocol/large_state.rs"]
mod large_state;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/segment_route/route_state/pin.rs"]
mod pin;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/segment_route/route_state/registration.rs"]
mod registration;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/segment_route/route_protocol/route_cut.rs"]
mod route_cut;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/segment_route/route_protocol/error.rs"]
mod route_error;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/segment_route/route_protocol/kind.rs"]
mod route_kind;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/segment_route/route_state/route_pin_cache.rs"]
mod route_pin_cache;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/segment_route/route_protocol/route_record.rs"]
mod route_record;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/segment_route/route_protocol/route_scan.rs"]
mod route_scan;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar.rs"]
mod small_sidecar;
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs"]
mod small_sidecar_backing;

// The included files resolve their SIBLINGS through `super` (they sit in `segment_route` in
// production), so the root re-exports the surface those `use super::{...}` lines name.
use bitmap_cut::BitmapCut;
use bitmap_record::BitmapRecord;
use bitmap_scan::BitmapScan;
use large_state::LargeState;
use pin::RoutePin;
use registration::RouteRegistration;
use route_cut::RouteCut;
use route_error::RouteError;
use route_kind::RouteKind;
use route_record::RouteRecord;
use route_scan::RouteScan;
use sidecar_bitmap::SidecarBitmap;
use small_sidecar::SmallSidecar;

// Included production surfaces used by the harness.
#[allow(dead_code)]
use directory::RouteDirectory;

use alloc_core::os::SEGMENT;
use loom::sync::Arc;
use loom::thread;

/// One SEGMENT-sized, SEGMENT-aligned backing span (the model's only route),
/// from the independent System allocator; private model memory.
struct Span(*mut u8);

impl Span {
    fn new() -> Self {
        use std::alloc::{alloc, Layout};
        // SAFETY: the layout is non-zero with a power-of-two alignment
        // System honors; the pointer is released by `Span::drop`.
        unsafe { Self(alloc(Layout::from_size_align(SEGMENT, SEGMENT).unwrap())) }
    }
    fn ptr(&self) -> *mut u8 {
        self.0
    }
}

impl Drop for Span {
    fn drop(&mut self) {
        use std::alloc::{dealloc, Layout};
        // SAFETY: allocated in `Span::new` with exactly this layout.
        unsafe { dealloc(self.0, Layout::from_size_align(SEGMENT, SEGMENT).unwrap()) };
    }
}

/// Owner-side drain through the PRODUCTION scan primitive, on the OWNER
/// capability (`RouteRegistration::small_sidecar()`, design §11 — never a
/// producer `RoutePin`): every word's cut via `BitmapScan::next_cut`
/// (`swap(0, AcqRel)`), records detached as sorted `(offset, class)` pairs.
fn drain(sidecar: &SmallSidecar, high_water: usize) -> Vec<(u32, u8)> {
    let mut out = Vec::new();
    let mut scan = sidecar.scan(high_water).expect("in-bounds high water");
    while let Some(mut cut) = scan.next_cut() {
        while let Some(record) = cut.pop() {
            let RouteRecord { offset, class } = record;
            out.push((offset, class));
        }
    }
    out.sort();
    out
}

fn wait_eq(flag: &AtomicBool) {
    while !flag.load(Ordering::Acquire) {
        thread::yield_now();
    }
}

fn signal(flag: &AtomicBool) {
    flag.store(true, Ordering::Release);
}

/// Bounded model budget (same shape as `loom_sidecar_bitmap_actual.rs`):
/// `max_branches = 100_000` and `preemption_bound = Some(2)`. The 4 MiB
/// geometry's 4,096-slot reset walk is straight-line per slot (no branch
/// explosion), and the preemption bound caps reordering of the 2-thread
/// flag/atomic interleavings. The exact CI exploration count/runtime under
/// this budget is UNCONFIRMED (loom has not been run in this pass).
fn check(model: impl Fn() + Sync + Send + 'static) {
    let mut builder = loom::model::Builder::new();
    builder.max_branches = 100_000;
    builder.preemption_bound = Some(2);
    builder.check(model);
}

/// Scalar route (`RouteRegistration::issue_small` → `SmallSidecar::issue` →
/// `ClassLeaves::issue` → `issue_tile`) over the FULL 4 MiB geometry: exact
/// mid-tile readback, interior/cross-tile rejection, per-block-class record,
/// last-tile init proof, leaf controls, and the batch primitives' same-tile
/// transitions (`issue_local` performs NO tile clear on the
/// fresh-monotonic grouped path; `issue_in` never clears a
/// different start's record). Single-threaded schedule.
///
/// Counterfactuals (red on the pre-tile code and listed mutants): a tile-mode
/// issue that promoted a leaf or skipped the record; a record written without
/// the 6-bit/local encoding; a whole-tile clear on any smaller issue.
#[test]
fn loom_class_tile_scalar_issue_readback_full_geometry_and_same_tile_transitions() {
    check(|| {
        assert_eq!(
            SidecarBitmap::WORDS,
            4096,
            "full 4 MiB geometry: 4096 pending words"
        );
        assert_eq!(
            SidecarBitmap::GRANULES,
            262_144,
            "full 4 MiB geometry: 262,144 granules"
        );
        let span = Span::new();
        let ptr = span.ptr();
        let dir = RouteDirectory::new();
        let registration = dir
            .register_route(ptr, SEGMENT, ptr, 1, RouteKind::Small, u32::MAX)
            .expect("registration succeeds");
        // OWNER readback through the registration (design §11).
        let side = registration
            .small_sidecar()
            .expect("Small route has a sidecar");
        let classes = side.classes();

        // 1200 B mid-tile start: offset 1200 = granule 75 = tile 1, local 11.
        assert!(registration.issue_small(1200, 2), "scalar tile issue");
        assert_eq!(
            classes.encoded(75),
            3,
            "record hit: encoded = (class 2) + 1 at the exact local granule"
        );
        // Interior granules of the 1024 B block and both cross-tile
        // neighbours reject: the record names ONLY local 11.
        assert_eq!(classes.encoded(74), 0, "previous tile: no record, no leaf");
        assert_eq!(classes.encoded(76), 0, "interior granule: record miss");
        assert_eq!(classes.encoded(127), 0, "tile-1 interior: record miss");
        assert_eq!(classes.encoded(139), 0, "next tile, same local: no record");
        // The tile route never promotes a leaf (§4.2.4 bypass).
        assert!(
            !classes.prepared(75, 0),
            "tile-mode issue must not promote the leaf of granule 75"
        );

        // ≥ 4 KiB per-block tile class at a tile-base start: offset 8192 =
        // granule 512 = tile 8, local 0.
        assert!(registration.issue_small(8192, 3), "scalar 4 KiB tile issue");
        assert_eq!(classes.encoded(512), 4, "per-block class record hit");
        assert_eq!(
            classes.encoded(513),
            0,
            "interior granule of the 4 KiB block"
        );

        // Last tile (init proof for the tail of the record array):
        // granule 262_143 = tile 4095, local 63.
        let last = 262_143;
        assert!(
            registration.issue_small((last * 16) as u32, 2),
            "scalar tile issue in the LAST tile (init of tiles[4095])"
        );
        assert_eq!(classes.encoded(last), 3, "last-tile record hit");
        assert_eq!(classes.encoded(last - 1), 0, "local-mismatch neighbour");

        // Leaf control on the SAME hooks: class 0 promotes leaf 0.
        assert!(registration.issue_small(16, 0), "scalar leaf issue");
        assert_eq!(classes.encoded(1), 1, "leaf-byte hit");
        assert!(
            classes.prepared(1, 0),
            "leaf-mode issue promotes the leaf (opposite route pinned)"
        );

        // Batch issue primitive transitions (source-included leaf_classes.rs):
        // the grouped route's `issue_local` and the per-block route's `issue_in`.
        //
        // (i) Grouped `issue_local` performs NO tile-record load or clear
        // (grow64 fresh-monotonic bump path): a stale record naming the
        // reissued start SURVIVES the leaf-byte store. Stale record first:
        // granule 130 (offset 2080, tile 2, local 2).
        assert!(
            registration.issue_small(2080, 2),
            "stale tile record at 130"
        );
        assert_eq!(classes.encoded(130), 3);
        let cursor = classes
            .prepared_cursor(130)
            .expect("leaf 0 was promoted by the class-0 issue above");
        // SAFETY: granule_in_leaf 130 < LEAF_GRANULES and the cursor owns the
        // published leaf-0 backing (the production grouped batch contract).
        unsafe { classes.issue_local(&cursor, 130, 0) };
        assert_eq!(
            classes.encoded(130),
            3,
            "grouped issue_local does NOT clear the stale record: it survives \
             and shadows the leaf byte (tile-first encoded)"
        );
        assert_eq!(
            classes.encoded(75),
            3,
            "different tile's record untouched by the grouped issue"
        );

        // (ii) `issue_in` sharing a tile with a live large record never
        // clears it: granule 76 is tile 1, local 12; the record names local 11.
        // `issue_in` is a safe fn; the production per-block batch contract
        // supplies granule 76 in bounds.
        classes.issue_in(&cursor, 76, 0);
        assert_eq!(classes.encoded(76), 1, "leaf byte stored");
        assert_eq!(
            classes.encoded(75),
            3,
            "coexisting large record in the same tile is NOT cleared"
        );

        drop(registration);
    });
}

/// The scalar tile issue racing the unified `encoded` reader and the cut: a
/// concurrent reader observes ONLY the full record (3) or 0 — never a torn
/// or partial value — and the owner's cut resolves the LARGE class through
/// the tile record (`BitmapCut::pop` → `encoded` → record hit).
#[test]
fn loom_class_tile_issue_races_reader_and_cut_resolves_record_class() {
    check(move || {
        let span = Span::new();
        let ptr = span.ptr();
        let dir = Arc::new(RouteDirectory::new());
        let registration = dir
            .register_route(ptr, SEGMENT, ptr, 1, RouteKind::Small, u32::MAX)
            .expect("registration succeeds");
        let issued = Arc::new(AtomicBool::new(false));
        let observed = Arc::new(AtomicUsize::new(0)); // bitmask of observed encoded values (0..=3)

        // READER/PRODUCER: spin-read `encoded(75)` while the owner issues,
        // recording every observed value; after the Acquire `issued` edge the
        // record MUST read 3, and the producer's terminal publication of the
        // large start is accepted (the publish gate reads the record).
        let producer = {
            let dir = Arc::clone(&dir);
            let issued = Arc::clone(&issued);
            let observed = Arc::clone(&observed);
            thread::spawn(move || {
                let _pin = dir.lookup(ptr).expect("route is linked");
                let side = _pin
                    .entry
                    .small_sidecar()
                    .expect("Small route has a sidecar");
                let classes = side.classes();
                loop {
                    let v = classes.encoded(75);
                    let prev = observed.load(Ordering::Relaxed);
                    observed.store(prev | (1 << v), Ordering::Relaxed);
                    if issued.load(Ordering::Acquire) {
                        // The `v` read above is NOT ordered by this Acquire
                        // edge; only a NEW `encoded` load taken after the
                        // Acquire is guaranteed to happen-after the issue's
                        // Release record store. Assert on that fresh load
                        // (all observed values, including the unordered one,
                        // stay recorded in the mask).
                        let after = classes.encoded(75);
                        let prev = observed.load(Ordering::Relaxed);
                        observed.store(prev | (1 << after), Ordering::Relaxed);
                        assert_eq!(after, 3, "happens-after the issue: full record visible");
                        break;
                    }
                    thread::yield_now();
                }
                assert!(
                    side.publish(1200),
                    "producer publication of the issued tile start is accepted"
                );
            })
        };

        // OWNER: production scalar tile issue (Release record store), then
        // the cut; `pop` reads `encoded` through the record.
        assert!(registration.issue_small(1200, 2), "scalar tile issue");
        signal(&issued);
        producer.join().unwrap();

        let seen = observed.load(Ordering::Relaxed);
        assert_eq!(seen & !0b1111, 0, "no torn or out-of-range record value");
        assert_eq!(seen & 0b1000, 0b1000, "the full record was observed");

        // OWNER cut through the registration's sidecar (design §11), not a
        // `dir.lookup` pin.
        let side = registration
            .small_sidecar()
            .expect("Small route has a sidecar");
        assert_eq!(classes_interior(side), 0, "interior granule still rejects");
        let mut scan = side.scan(2048).expect("in-bounds high water");
        let mut records = Vec::new();
        while let Some(mut cut) = scan.next_cut() {
            while let Some(record) = cut.pop() {
                records.push((record.offset, record.class));
            }
        }
        assert_eq!(
            records,
            vec![(1200, 2)],
            "the cut resolves the LARGE class via the tile record"
        );
        assert!(
            drain(side, 2048).is_empty(),
            "second discovery finds nothing"
        );
        drop(registration);
    });
}

/// Local helper: interior granule 76 of the 1200 B start must stay 0.
fn classes_interior(side: &SmallSidecar) -> u8 {
    side.classes().encoded(76)
}

/// §6 item 7 same-tile post-cut publisher schedule, EXACT (a)-(g) form, on
/// the production issue/publish/cut primitives. g2 := offset 16 (granule 1,
/// small leaf), g1 := offset 64 (granule 4, tile record) — same 1 KiB tile,
/// same pending word 0. Every edge is an Acquire/Release flag, so the
/// post-cut property holds in EVERY loom schedule: (a) issue small at g2,
/// producer publishes g2; (b) owner cut consumes the word (`pop` reads the
/// small class via the leaf); (c) owner issues the ≥ 1 KiB class at g1 —
/// record written at issue; (d) producer publishes g1 strictly AFTER the (b)
/// swap (Acquire `cut_done` edge) — the SeqCst RMW sets g1's bit into the
/// now-zeroed word, where it stays pending; (e) owner reissues small at g2
/// (its prior incarnation was cut in (b)); the record names g1 (local 4 !=
/// local 1), so the reissue writes ONLY the leaf byte at g2 and must NOT
/// touch the g1 record — assertions: encoded(g1) == 3, encoded(g2) == 1,
/// word's only pending bit is g1's; (f) producer publishes g2; (g) the next
/// cut holds BOTH bits: `pop` resolves g1 via the record (class 2) and g2
/// via the leaf (class 0).
///
/// Counterfactual: an unconditional same-tile clear on the smaller reissue
/// zeroes the g1 record and the (e)/(g) assertions go red; a lost post-cut
/// publication makes the (g) union incomplete and reds.
#[test]
fn loom_class_tile_same_tile_post_cut_publisher_schedule() {
    check(move || {
        let span = Span::new();
        let ptr = span.ptr();
        let dir = Arc::new(RouteDirectory::new());
        let registration = dir
            .register_route(ptr, SEGMENT, ptr, 1, RouteKind::Small, u32::MAX)
            .expect("registration succeeds");

        let go = Arc::new(AtomicBool::new(false));
        let ack = Arc::new(AtomicBool::new(false));
        let cut_done = Arc::new(AtomicBool::new(false));
        let pub1_done = Arc::new(AtomicBool::new(false));
        let reissued = Arc::new(AtomicBool::new(false));
        let pub2_done = Arc::new(AtomicBool::new(false));

        // PRODUCER: foreign publisher for both granules.
        let producer = {
            let dir = Arc::clone(&dir);
            let go = Arc::clone(&go);
            let ack = Arc::clone(&ack);
            let cut_done = Arc::clone(&cut_done);
            let pub1_done = Arc::clone(&pub1_done);
            let reissued = Arc::clone(&reissued);
            let pub2_done = Arc::clone(&pub2_done);
            thread::spawn(move || {
                let _pin = dir.lookup(ptr).expect("route is linked");
                let side = _pin
                    .entry
                    .small_sidecar()
                    .expect("Small route has a sidecar");
                // (a) publish g2 after the owner's issue edge.
                wait_eq(&go);
                assert!(side.publish(16), "(a) g2 publication accepted");
                signal(&ack);
                // (d) publish g1 strictly after the (b) cut (post-cut
                // publisher).
                wait_eq(&cut_done);
                assert!(side.publish(64), "(d) post-cut g1 publication accepted");
                signal(&pub1_done);
                // (f) new g2 incarnation after the owner's (e) reissue.
                wait_eq(&reissued);
                assert!(side.publish(16), "(f) g2 re-publication accepted");
                signal(&pub2_done);
            })
        };

        // OWNER (exclusive): (a) issue small g2 (promotes leaf 0).
        assert!(registration.issue_small(16, 0), "(a) small issue at g2");
        signal(&go);
        wait_eq(&ack);

        // (b) cut consumes the word; pop reads the small class via the leaf.
        // Owner drain through the registration sidecar (design §11).
        let b_side = registration
            .small_sidecar()
            .expect("Small route has a sidecar");
        assert_eq!(drain(b_side, 128), vec![(16, 0)], "(b) cut");

        // (c) owner issues the tile class at g1 (record written at issue).
        assert!(registration.issue_small(64, 2), "(c) tile issue at g1");
        signal(&cut_done);
        wait_eq(&pub1_done);

        // (e) assertion point: record hit for g1, leaf hit for g2, and the
        // word's only pending bit is g1's (the (b) cut took g2's bit).
        let e_side = registration
            .small_sidecar()
            .expect("Small route has a sidecar");
        assert_eq!(e_side.classes().encoded(4), 3, "(e) g1 record hit");
        assert_eq!(e_side.classes().encoded(1), 1, "(e) g2 leaf hit");
        assert_eq!(
            e_side.pending_word_for_test(0),
            1 << 4,
            "(e) only g1's bit is pending in the tile's word"
        );

        // (e) owner reissues small at g2: prior incarnation was cut, the
        // record names local 4 != local 1, so the clear must NOT touch it.
        assert!(registration.issue_small(16, 0), "(e) small reissue at g2");
        assert_eq!(
            e_side.classes().encoded(4),
            3,
            "(e) the g1 record survived the smaller same-tile reissue"
        );
        assert_eq!(
            e_side.classes().encoded(1),
            1,
            "(e) g2 leaf hit after reissue"
        );
        signal(&reissued);
        wait_eq(&pub2_done);

        // (g) the next cut holds BOTH bits; both classes resolve correctly.
        // Owner drain through the registration sidecar (design §11).
        let g_side = registration
            .small_sidecar()
            .expect("Small route has a sidecar");
        let records = drain(g_side, 128);
        assert_eq!(
            records,
            vec![(16, 0), (64, 2)],
            "(g) final cut resolves g1 via the record and g2 via the leaf"
        );
        assert!(
            drain(g_side, 128).is_empty(),
            "(g) drained empty afterwards"
        );
        producer.join().unwrap();
        drop(registration);
    });
}

/// §4.7 owner reset (`ClassLeaves::reset_class_codes` via
/// `SmallSidecar::reset_class_codes`) vs the reader and the cut, on the
/// drain-then-reset schedule (the production `live_count == 0` exclusion:
/// every pending bit was cut and reclaimed BEFORE the reset, so no pop can
/// race the clear walk; that exclusion lives in the reset call chain, not the
/// atomics, and is not modelable here). STALE-OVERLAID-LEAF schedule
/// included: the owner first issues the small leaf class at g1, the
/// publication is cut, and the tile class is then issued at the SAME granule
/// — the tile-mode issue writes NO leaf byte, so the old small-class leaf
/// byte coexists under the live tile record. The concurrent reader makes ONE
/// anchored pre-reset read of the record and then a BOUNDED window of exactly
/// 4 `encoded(4)` reads synchronized around the owner's reset (no unbounded
/// spin), recording every value. Allowed values across the whole window are
/// ONLY the full record (3) or 0 — NEVER the old small class (1): the §4.7
/// leaf-first reset keeps the record shadowing every leaf byte while the leaf
/// clears run. (The forbidden tile-first order would let the reader see 1 the
/// moment the record cleared — the membership mask below is red on that
/// body.) Recorded LIMITATION, stated honestly: the bounded window may close
/// BEFORE the reset begins on some loom schedules — forcing guaranteed
/// overlap would need an unbounded spin, which this model forbids — so the
/// harness does NOT claim every schedule overlaps the reset. On schedules
/// where the window closes first, every window read observes the pre-reset
/// record (3) and the reset is proven by the anchored read plus the owner's
/// POST-RESET read of the same granule (asserted 0 after the join); the
/// overlap-exhaustiveness judgment belongs to CI's bounded exploration. After the reset the
/// tile slot is truly zeroed: a smaller leaf-mode reissue of the same start
/// takes the granule over through the leaf byte with the record path staying
/// dead.
///
/// Counterfactuals: a reset that skips the tile slots (or a Relaxed clear
/// losing the Release/Acquire pairing) leaves a stale record and the
/// post-reset reissue assertions go red; a TILE-FIRST reset (or any reset
/// that lets a stale overlaid leaf byte answer) makes the reader observe 1
/// and the membership mask go red.
#[test]
fn loom_class_tile_reset_vs_reader_and_cut_zeroed_intermediate() {
    check(move || {
        let span = Span::new();
        let ptr = span.ptr();
        let dir = Arc::new(RouteDirectory::new());
        let registration = dir
            .register_route(ptr, SEGMENT, ptr, 1, RouteKind::Small, u32::MAX)
            .expect("registration succeeds");

        let go = Arc::new(AtomicBool::new(false));
        let ack = Arc::new(AtomicBool::new(false));
        let overlay_done = Arc::new(AtomicBool::new(false));
        let spinning = Arc::new(AtomicBool::new(false));
        let reset_done = Arc::new(AtomicBool::new(false));
        let observed = Arc::new(AtomicUsize::new(0));

        // READER/PRODUCER: publish g1, then (after the overlay) read the
        // record once, tell the owner the read is anchored, and spin-read
        // `encoded(4)` across the owner's reset, recording every value.
        let producer = {
            let dir = Arc::clone(&dir);
            let go = Arc::clone(&go);
            let ack = Arc::clone(&ack);
            let overlay_done = Arc::clone(&overlay_done);
            let spinning = Arc::clone(&spinning);
            let reset_done = Arc::clone(&reset_done);
            let observed = Arc::clone(&observed);
            thread::spawn(move || {
                let _pin = dir.lookup(ptr).expect("route is linked");
                let side = _pin
                    .entry
                    .small_sidecar()
                    .expect("Small route has a sidecar");
                wait_eq(&go);
                assert!(
                    side.publish(64),
                    "g1 publication accepted (old small incarnation)"
                );
                signal(&ack);
                wait_eq(&overlay_done);
                // Post-cut publication of the tile incarnation (the publish
                // gate Acquire-reads the record: 3 — accepted).
                assert!(side.publish(64), "tile-incarnation publication accepted");
                // One anchored read of the record (still 3: the live record
                // shadows the stale leaf byte), so the owner's reset only
                // ever races reads that already observed the full record.
                let v = side.classes().encoded(4);
                let prev = observed.load(Ordering::Relaxed);
                observed.store(prev | (1 << v), Ordering::Relaxed);
                assert_eq!(
                    v, 3,
                    "anchored read sees the live record, not the stale leaf byte"
                );
                signal(&spinning);
                // BOUNDED reset-overlap window: exactly 4 recorded reads,
                // never an unbounded spin; loom explores every interleaving
                // of these reads with the owner's drain + leaf-first reset.
                for _ in 0..4 {
                    let v = side.classes().encoded(4);
                    let prev = observed.load(Ordering::Relaxed);
                    observed.store(prev | (1 << v), Ordering::Relaxed);
                    if reset_done.load(Ordering::Acquire) {
                        break;
                    }
                    thread::yield_now();
                }
            })
        };

        // OWNER: issue the SMALL leaf class at g1, take its publication with
        // the cut, then reissue the TILE class at the SAME granule — the
        // tile-mode issue writes only the record, leaving the old small-class
        // leaf byte overlaid under it (the prior incarnation was cut). Cut
        // again (drain-then-reset), THEN reset (owner-exclusive schedule).
        assert!(registration.issue_small(64, 0), "small leaf issue at g1");
        signal(&go);
        wait_eq(&ack);
        // Owner drain through the registration sidecar (design §11).
        let d_side = registration
            .small_sidecar()
            .expect("Small route has a sidecar");
        assert_eq!(
            drain(d_side, 128),
            vec![(64, 0)],
            "old small incarnation cut"
        );
        // The cut clears no class bytes, so the leaf byte at granule 4 is
        // still 1; the tile issue overlays the record (3) on top of it.
        assert!(
            registration.issue_small(64, 2),
            "tile issue at g1 (overlay)"
        );
        {
            let o_side = registration
                .small_sidecar()
                .expect("Small route has a sidecar");
            assert_eq!(
                o_side.classes().encoded(4),
                3,
                "the live tile record shadows the stale small leaf byte"
            );
            assert!(
                o_side.classes().prepared(4, 0),
                "the stale leaf backing is still promoted (overlay precondition)"
            );
        }
        signal(&overlay_done);
        wait_eq(&spinning);
        // Second cut: the tile incarnation's publication is taken before the
        // reset (live_count == 0 exclusion).
        assert_eq!(
            drain(d_side, 128),
            vec![(64, 2)],
            "tile incarnation cut before reset"
        );
        // Owner reset through the registration sidecar, NOT a RoutePin
        // (design §11); the producer's RoutePin concurrently reads `encoded`.
        // §4.7 leaf-first: while the promoted-leaf clears run, the record
        // still shadows every leaf byte; when the tile record clears, every
        // leaf byte is already gone.
        let side = registration
            .small_sidecar()
            .expect("Small route has a sidecar");
        side.reset_class_codes();
        signal(&reset_done);
        producer.join().unwrap();

        // No wrong class: the reader saw the full record and/or 0 only —
        // NEVER 1 (the stale overlaid old small class the tile-first order
        // would have exposed).
        let seen = observed.load(Ordering::Relaxed);
        assert_eq!(
            seen & !0b1001,
            0,
            "only 0 or the full record were observed; never the stale leaf class"
        );
        assert_eq!(
            seen & 0b1000,
            0b1000,
            "the full record was observed pre-reset"
        );

        // Zeroed intermediate: the record is gone and stays gone.
        assert_eq!(side.classes().encoded(4), 0, "reset zeroed the tile record");

        // A smaller leaf-mode reissue of the SAME start takes the granule
        // over the zeroed slot through the leaf path (the clear-on-match
        // store sees 0 and does nothing).
        assert!(registration.issue_small(64, 0), "small reissue at g1");
        assert_eq!(
            side.classes().encoded(4),
            1,
            "leaf byte took the start over"
        );
        assert!(
            side.classes().prepared(4, 0),
            "leaf-mode reissue promoted the leaf"
        );
        assert_eq!(side.classes().encoded(5), 0, "interior granule rejects");

        // Exact-start rejection at the PUBLISHER gate (design §3,
        // `SidecarBitmap::publish`): the interior granule encodes no class, so
        // the misuse guard must reject the publication (return `false`) instead
        // of setting a pending bit the owner's cut would only drop. Requires
        // `misuse-checks` (enabled by the loom feature strings for this target;
        // loom CI runs `--release`, so `debug_assertions` is off). The
        // shadow_reject stub is a no-op, so rejection is boolean `false`.
        assert!(!side.publish(80), "interior granule publication rejected");
        // No pending bit may have been set by the rejected publication.
        assert!(drain(side, 128).is_empty(), "rejection set no pending bit");

        drop(registration);
    });
}
