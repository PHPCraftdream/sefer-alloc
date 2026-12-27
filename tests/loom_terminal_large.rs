//! Actual-source loom model of the Large phase word: the production
//! `LargeReservationState` (`crates/core/sefer-segment/src/support/reservation_state.rs`) and
//! the production phase codec (`crates/core/sefer-segment/src/segment/segment_header/
//! segment_header_impl/terminal_words.rs`) compiled onto loom atomics. Replaces the earlier shadow
//! model, so a mutant in either production file reddens this test.
//! Run with `RUSTFLAGS="--cfg loom" cargo test --release --features
//! "alloc-core alloc-xthread alloc-decommit tagged-index-stack/loom"
//! --test loom_terminal_large` (audit 648 §N5: `alloc-decommit` compiles in
//! the reuse transitions the scenario below exercises).
//!
//! # Seams (import- and declaration-level; no production statement changed)
//! - The loom-bound copy of `reservation_state.rs` is mounted at the crate
//!   root (`mod modeled_state`); its `super` re-exports loom's
//!   `AtomicU64`/`Ordering`.
//! - The `alloc-decommit` reuse wrappers of `terminal_words.rs` are
//!   hard-wired to `crate::reservation_state` and CORE atomics, so under
//!   `alloc-decommit` a second, core-atomic copy of `reservation_state.rs`
//!   is mounted (`mod core_state`, re-exported as `crate::reservation_state`)
//!   purely for compilation; no test calls into it.
//! - `terminal_words.rs` needs `fatal`, `Node`, `SegmentHeader`, `SegmentMeta`
//!   and `align_up_const`: compile-only shims (the header-word accessors,
//!   including `Node::atomic_u32_at`, are never called). The codec
//!   (`pack_large_state`, `large_phase`, `large_generation`,
//!   `next_large_generation`) is real code.
//!
//! # Oracles
//! - Of two racing terminal publications of one LIVE generation exactly one
//!   wins; of the owner's racing claims exactly one consumes it.
//! - From CONSUMING, cache and release are exclusive.
//! - Ghost ledger: the production `large/pending` events (+1 per successful
//!   `publish_pending`, -1 per successful `claim_pending`) sum to zero once
//!   the word left PENDING, so every terminal publication is claimed exactly
//!   once.
#![cfg(loom)]

use loom::sync::Arc;
use loom::thread;

// Atomic seam: the included `reservation_state.rs` resolves these via `super`
// — loom's.
pub(crate) use loom::sync::atomic::{AtomicU64, Ordering};

// The included production file records `crate::ghost::ghost_event!`; cfg(loom)
// is a ghost build, so the events are recorded in every schedule.
#[allow(dead_code, unused_imports)]
#[path = "../crates/primitives/sefer-ghost/src/ghost/mod.rs"]
mod ghost;

#[allow(dead_code)]
mod alloc_core {
    pub(crate) mod fatal {
        pub fn fatal(msg: &'static [u8]) -> ! {
            panic!("fatal: {}", String::from_utf8_lossy(msg))
        }
    }
    // P2.1 path of the moved `terminal_words.rs` (`alloc_core::platform::fatal`).
    pub(crate) mod platform {
        pub(crate) mod fatal {
            pub(crate) use crate::alloc_core::fatal::fatal;
        }
    }

    // Compile-only: backs the header-word accessors of `terminal_words.rs`,
    // which no test calls.
    pub(crate) mod node {
        pub(crate) struct Node;
        impl Node {
            pub(crate) fn init_atomic_u32_at(_base: *mut u8, _off: usize, _value: u32) {
                unreachable!("compile-only shim")
            }
            pub(crate) fn init_atomic_u64_at(_base: *mut u8, _off: usize, _value: u64) {
                unreachable!("compile-only shim")
            }
            pub(crate) fn atomic_u64_at<'a>(
                _base: *mut u8,
                _off: usize,
            ) -> &'a core::sync::atomic::AtomicU64 {
                unreachable!("compile-only shim")
            }
            pub(crate) fn atomic_u32_at<'a>(
                _base: *mut u8,
                _off: usize,
            ) -> &'a core::sync::atomic::AtomicU32 {
                unreachable!("compile-only shim")
            }
        }
    }

    // Root-mounted production files (a `#[path]` inside a nested inline module
    // resolves through a `tests/<module>/` directory that does not exist).
    pub(crate) mod segment_header {
        pub(crate) use crate::terminal_words::{
            large_generation, large_phase, next_large_generation, pack_large_state, LargePhase,
        };
    }
}

// `terminal_words.rs` resolves `super::{align_up_const, SegmentHeader,
// SegmentMeta}` here; compile-only shims for the header-word accessors.
pub(crate) struct SegmentHeader {
    _word: u64,
}
pub(crate) struct SegmentMeta {
    pub base: *mut u8,
}
pub(crate) const fn align_up_const(n: usize, a: usize) -> usize {
    (n + a - 1) & !(a - 1)
}

#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/terminal_words.rs"]
mod terminal_words;

// CANONICAL implementation (not the `crates/core/sefer-alloc-core/src/alloc_core/large/mod.rs` `reservation_state` facade
// shim): `reservation_state.rs` resolves `super::{AtomicU64, Ordering}` —
// loom's, above. The moved file reads the codec through the crate path
// `crate::segment::segment_header`; alias it to the harness shim below.
#[allow(dead_code)]
#[path = "../crates/core/sefer-segment/src/support/reservation_state.rs"]
mod modeled_state;

// CORE-atomic copy of `reservation_state.rs`, compiled in only under
// `alloc-decommit`: the reuse wrappers of the included `terminal_words.rs`
// reach their `LargeReservationState` through `crate::reservation_state` and
// are hard-wired to `core::sync::atomic::Ordering`, which no loom atomic
// accepts. Compile-only: the wrappers are never called (the header-word
// accessors behind them are shims); the racing transitions are loom-modeled
// on `mod modeled_state`, the identical shipping code. The `#[path = "."]`
// mount anchors the nested `#[path]` at the `tests/` directory; the extra
// `..` in the inner path climbs back to the repo root.
#[cfg(feature = "alloc-decommit")]
#[allow(dead_code)]
#[path = "."]
mod core_state {
    pub(crate) use core::sync::atomic::{AtomicU64, Ordering};
    #[path = "../crates/core/sefer-segment/src/support/reservation_state.rs"]
    pub(crate) mod reservation_state;
}
#[cfg(feature = "alloc-decommit")]
pub(crate) use core_state::reservation_state;

// Crate-path aliases for the source-included P2.1-moved files.
pub(crate) mod segment {
    pub(crate) mod segment_header {
        pub(crate) use crate::alloc_core::segment_header::*;
    }
}
pub(crate) mod node {
    pub(crate) use crate::alloc_core::node::*;
}

use alloc_core::segment_header::{pack_large_state, LargePhase};
use modeled_state::LargeReservationState;

const GENERATION: u64 = 11;

fn word(phase: LargePhase) -> u64 {
    pack_large_state(phase, GENERATION)
}

/// This execution's `large/pending` ledger for `state` (the ghost table is
/// process global, so the harness reads deltas from a per-execution snapshot).
fn ledger(state: &AtomicU64) -> i64 {
    ghost::count("large/pending", core::ptr::from_ref(state).addr() as u64)
}

#[test]
fn producer_owner_cut_and_duplicate_admission() {
    let mut builder = loom::model::Builder::new();
    builder.preemption_bound = Some(3);
    builder.check(|| {
        let state = Arc::new(AtomicU64::new(word(LargePhase::Live)));
        let at_start = ledger(&state);
        let first = Arc::clone(&state);
        let a =
            thread::spawn(move || LargeReservationState::new(&first).publish_pending(GENERATION));
        let second = Arc::clone(&state);
        let b =
            thread::spawn(move || LargeReservationState::new(&second).publish_pending(GENERATION));
        let owner = Arc::clone(&state);
        let c = thread::spawn(move || LargeReservationState::new(&owner).claim_pending());

        let admitted = usize::from(a.join().unwrap()) + usize::from(b.join().unwrap());
        let first_claim = c.join().unwrap();
        let late_claim = LargeReservationState::new(&state).claim_pending();
        assert_eq!(admitted, 1, "exactly one terminal publication wins");
        assert_eq!(
            usize::from(first_claim.is_some()) + usize::from(late_claim.is_some()),
            1,
            "exactly one owner claim consumes it"
        );
        assert_eq!(first_claim.or(late_claim), Some(GENERATION));
        assert_eq!(state.load(Ordering::Acquire), word(LargePhase::Consuming));
        assert_eq!(
            ledger(&state) - at_start,
            0,
            "every terminal publication is claimed exactly once"
        );
    });
}

/// Audit 648 §N5: the reuse scenario was compiled out while `alloc-decommit`
/// was absent from the `loom_terminal_large` row. The owner consumes the
/// terminal publication, caches the reservation and reissues it from the
/// cache (`Cached(g) -> Initializing(g+1) -> Live(g+1)`), while a producer
/// races a stale `publish_pending` for the OLD generation against the
/// pipeline. A mutant that compares phases without generations turns these
/// assertions red.
#[test]
#[cfg(feature = "alloc-decommit")]
fn cached_reissue_rejects_late_publication() {
    let mut builder = loom::model::Builder::new();
    builder.preemption_bound = Some(3);
    builder.check(|| {
        let state = Arc::new(AtomicU64::new(word(LargePhase::Live)));
        let at_start = ledger(&state);
        // The terminal publication the owner is about to consume.
        assert!(LargeReservationState::new(&state).publish_pending(GENERATION));
        let owner = Arc::clone(&state);
        let a = thread::spawn(move || {
            let state = LargeReservationState::new(&owner);
            state.claim_pending().is_some_and(|generation| {
                state.cache_consumed(generation)
                    && state.begin_reuse() == Some(GENERATION + 1)
                    && state.finish_reuse(GENERATION + 1)
            })
        });
        let late = Arc::clone(&state);
        let b =
            thread::spawn(move || LargeReservationState::new(&late).publish_pending(GENERATION));
        assert!(a.join().unwrap(), "owner consumes, caches and reissues");
        assert!(
            !b.join().unwrap(),
            "a stale old-generation publication must lose to the reissued word"
        );
        // The reissued word admits a fresh publication and claim at exactly
        // the next generation, leaving the ledger balanced.
        assert!(LargeReservationState::new(&state).publish_pending(GENERATION + 1));
        assert_eq!(
            LargeReservationState::new(&state).claim_pending(),
            Some(GENERATION + 1)
        );
        assert_eq!(
            ledger(&state) - at_start,
            0,
            "every terminal publication is claimed exactly once"
        );
    });
}

#[test]
fn owner_cache_or_release_is_exclusive() {
    loom::model(|| {
        let state = Arc::new(AtomicU64::new(word(LargePhase::Live)));
        let at_start = ledger(&state);
        assert!(LargeReservationState::new(&state).publish_pending(GENERATION));
        let owner = Arc::clone(&state);
        let a = thread::spawn(move || {
            let state = LargeReservationState::new(&owner);
            state
                .claim_pending()
                .is_some_and(|generation| state.cache_consumed(generation))
        });
        let duplicate = Arc::clone(&state);
        let b = thread::spawn(move || {
            let state = LargeReservationState::new(&duplicate);
            state
                .claim_pending()
                .is_some_and(|generation| state.release_consumed(generation))
        });
        assert_ne!(a.join().unwrap(), b.join().unwrap());
        let last = state.load(Ordering::Acquire);
        assert!(last == word(LargePhase::Cached) || last == word(LargePhase::Released));
        assert_eq!(
            ledger(&state) - at_start,
            0,
            "the publication is claimed exactly once"
        );
    });
}
