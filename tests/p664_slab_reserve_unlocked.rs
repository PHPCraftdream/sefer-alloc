//! Task #664 regression: the Linux slab pools must never run the OS slab
//! reservation while holding their pool mutex.
//!
//! Three deterministic scenarios per pool (the leaf-chunk pool of
//! `support/facade/leaf_slab.rs` and the sidecar-span slab pool of
//! `route_state/small_sidecar_backing.rs`), driven through the doc-hidden
//! `alloc_core::pool_hooks` facade, with no timing dependence:
//!
//! 1. UNDER-LOCK ORACLE: every reserve-hook invocation asserts the pool's
//!    `try_lock` oracle first. A regression that reserves under the pool
//!    lock fails the assert immediately (the hook's own thread holds the
//!    lock) instead of hanging. The refusal scenario proves the hook really
//!    fires on the cold path: a skipped hook would make that take succeed
//!    and fail the `is_none` assert instead.
//! 2. TWO-THREAD RACE: the first candidate parks inside its post-mmap hook
//!    (it has already mapped a slab but published nothing); the second
//!    candidate then reserves, qualifies and publishes while the lock is
//!    free. When the gate opens, the first is served from the winner's
//!    slab and its own surplus reservation is released. Both takes return
//!    distinct storage inside the winner's 2 MiB slab, the documented cap is
//!    two concurrent reservations; only the winner's slab is published,
//!    the loser is released (unmapped) — no memory is lost.
//! 3. REFUSAL: an injected reserve refusal (`hook(None) == false`) returns
//!    no storage and publishes nothing, and is NOT sticky: the immediately
//!    following race take succeeds, so the pool serves again.
//!
//! THP-capable native Linux only (the same contract as the existing
//! sidecar slab tests): a failed sidecar discard probe or a refused
//! huge-page advice fails the test loudly, it is never silently skipped.
//! The whole file compiles out on other targets, without the features, and
//! under miri (thread parking plus mincore residency probes).
#![cfg(all(
    feature = "production",
    feature = "internals",
    feature = "bench-internals",
    target_os = "linux",
    not(miri)
))]

use std::cell::{Cell, RefCell};
use std::sync::mpsc::{channel, Receiver, Sender};
use std::thread;

use sefer_alloc::alloc_core::pool_hooks;

type Hook = fn(Option<usize>) -> bool;

/// 2 MiB slab size shared by both pools; only used for inert integer
/// range assertions on recorded addresses.
const SLAB_BYTES: usize = 2 * 1024 * 1024;

/// Per-thread hook phase. `Idle` keeps every hook stage inert. The race
/// phases are installed on the participating thread's own TLS right
/// before its take, so libtest's other tests on other threads are
/// unaffected (the pools themselves are process-global, which is why this
/// file keeps ONE test fn that drives both pools sequentially).
enum Phase {
    Idle,
    /// Injected reserve refusal: `false` on the pre-reserve stage.
    Refuse,
    /// Race, first candidate: announce the real aligned base once the
    /// mmap has happened (the hook runs with the pool lock released by
    /// construction), then park until the coordinator opens the gate.
    Park {
        announce: Sender<usize>,
        release: Receiver<()>,
    },
    /// Race, second candidate: record the aligned base, never block.
    Record {
        base: Cell<usize>,
    },
}

thread_local! {
    static PHASE: RefCell<Phase> = const { RefCell::new(Phase::Idle) };
    /// The per-pool `try_lock` oracle this thread's hook must consult.
    /// Defaults to "locked": an unconfigured hook fails the assert below,
    /// it can never silently pass.
    static UNLOCKED: Cell<fn() -> bool> = const { Cell::new(never_unlocked) };
}

/// Default oracle: always "locked", so an unstaged hook can never pass.
fn never_unlocked() -> bool {
    false
}

/// The one hook staged into either pool. Asserts the negative control on
/// EVERY stage before anything else (scenario 1).
fn reserve_hook(stage: Option<usize>) -> bool {
    let unlocked = UNLOCKED.with(Cell::get);
    assert!(
        unlocked(),
        "task #664: reserve hook ran while the pool lock was held"
    );
    PHASE.with(|p| match &*p.borrow() {
        Phase::Idle => true,
        Phase::Refuse => {
            assert!(
                stage.is_none(),
                "refusal staged but the mmap still happened"
            );
            false
        }
        Phase::Park { announce, release } => match stage {
            None => true,
            Some(base) => {
                announce
                    .send(base)
                    .expect("coordinator is waiting for the park");
                release.recv().expect("coordinator opened the gate");
                true
            }
        },
        Phase::Record { base } => {
            if let Some(b) = stage {
                base.set(b);
            }
            true
        }
    })
}

/// Opens the gate on drop — including during unwind — so a coordinator
/// panic can never leave the parked first candidate waiting forever.
struct Gate(Sender<()>);

impl Drop for Gate {
    fn drop(&mut self) {
        let _ = self.0.send(());
    }
}

fn leaf_count() -> usize {
    pool_hooks::leaf_pool_counts().0
}

fn sidecar_count() -> usize {
    pool_hooks::sidecar_pool_reserve_counts()
}

fn leaf_take() -> Option<pool_hooks::LeafPoolGuard> {
    pool_hooks::leaf_pool_take()
}

fn leaf_addr(guard: &pool_hooks::LeafPoolGuard) -> usize {
    guard.storage_address_for_test()
}

fn sidecar_take() -> Option<pool_hooks::SidecarPoolGuard> {
    pool_hooks::sidecar_pool_take()
}

fn sidecar_addr(guard: &pool_hooks::SidecarPoolGuard) -> usize {
    guard.storage_address_for_test()
}

/// Scenario 3: inject a refusal on the cold path, assert no storage and no
/// publication. Non-stickiness is proven by the immediately following
/// race take succeeding.
fn refusal_case<G>(unlocked: fn() -> bool, count: fn() -> usize, take: fn() -> Option<G>) {
    UNLOCKED.with(|c| c.set(unlocked));
    PHASE.with(|p| *p.borrow_mut() = Phase::Refuse);
    let before = count();
    assert!(
        take().is_none(),
        "task #664: injected reserve refusal must return no storage"
    );
    assert_eq!(
        count(),
        before,
        "task #664: the injected refusal must publish nothing"
    );
    PHASE.with(|p| *p.borrow_mut() = Phase::Idle);
}

/// Scenario 2: deterministic two-thread race. The first candidate parks
/// inside its post-mmap hook; the coordinator then takes as the second
/// candidate, keeps the winner's guard alive, opens the gate and joins.
fn race_case<G: 'static>(
    install: fn(Option<Hook>),
    unlocked: fn() -> bool,
    count: fn() -> usize,
    take: fn() -> Option<G>,
    addr: fn(&G) -> usize,
) {
    UNLOCKED.with(|c| c.set(unlocked));
    let before = count();
    let (announce, parked) = channel();
    let (open, release) = channel();
    let gate = Gate(open);

    let first = thread::Builder::new()
        .name("p664-first".into())
        .spawn(move || {
            // Hooks are per thread: the first candidate needs its own.
            install(Some(reserve_hook));
            UNLOCKED.with(|c| c.set(unlocked));
            PHASE.with(|p| {
                *p.borrow_mut() = Phase::Park { announce, release };
            });
            // Dropping the served guard inside the thread is fine: the
            // chunk/span lives in the pool-owned winner slab, and the loser
            // reservation was already released inside the take. The guard
            // is !Send, so only the address crosses the join boundary.
            let served =
                take().expect("task #664: first candidate must be served from the winner's slab");
            let at = addr(&served);
            drop(served);
            at
        })
        .expect("spawn the first candidate");

    // Deterministic: block until the first candidate has really mapped its
    // slab and parked — no sleeps, no timing.
    let first_base = parked
        .recv()
        .expect("task #664: first candidate never parked after its mmap");

    // Second candidate on this thread: reserves, qualifies, publishes and
    // is served while the first is parked. The guard stays alive until the
    // first has been served.
    PHASE.with(|p| {
        *p.borrow_mut() = Phase::Record { base: Cell::new(0) };
    });
    let second_guard =
        take().expect("task #664: second candidate must be served from its own slab");
    let second_served = addr(&second_guard);
    let second_base = PHASE.with(
        |p| match std::mem::replace(&mut *p.borrow_mut(), Phase::Idle) {
            Phase::Record { base } => base.get(),
            _ => unreachable!("record phase was installed"),
        },
    );

    // Bounded surplus, no lost memory: two candidates really mapped two
    // distinct slabs (asserted below), but only the winner's slab is
    // published — the loser's reservation is released, never leaked into
    // the pool.
    assert_eq!(
        count() - before,
        1,
        "task #664: exactly one slab may be published — the loser is released, not published"
    );
    assert_ne!(
        first_base, second_base,
        "the two candidates must have mapped distinct slabs"
    );
    assert!(
        second_served >= second_base && second_served < second_base + SLAB_BYTES,
        "the winner must be served from its own published slab"
    );

    // Open the gate; the first candidate resumes, is served from the
    // winner's slab and releases its own surplus reservation. join()
    // yields the address the first take was served from.
    drop(gate);
    let first_served = first.join().expect("task #664: first candidate panicked");

    assert!(
        first_served >= second_base && first_served < second_base + SLAB_BYTES,
        "the loser must be served from the winner's slab, not its own surplus"
    );
    assert_ne!(
        first_served, second_served,
        "the two takes must return distinct storage"
    );

    // No lost memory: the loser reservation is released (mincore reports
    // the range as unmapped), the winner stays mapped.
    let page = aligned_vmem::page_size();
    assert!(
        aligned_vmem::resident_pages(first_base, page).is_none(),
        "task #664: the losing candidate's reservation must be unmapped, not published"
    );
    assert!(
        aligned_vmem::resident_pages(second_base, page).is_some(),
        "task #664: the winner's published slab must stay mapped"
    );
    drop(second_guard);
    PHASE.with(|p| *p.borrow_mut() = Phase::Idle);
}

#[test]
fn p664_slab_reserve_contract() {
    // Leaf-chunk pool first (its refusal case is the pool's first take, so
    // the cold path really runs), then the sidecar-span slab pool.
    pool_hooks::set_leaf_reserve_hook_for_test(Some(reserve_hook));
    refusal_case(
        pool_hooks::leaf_pool_is_unlocked_for_test,
        leaf_count,
        leaf_take,
    );
    race_case(
        pool_hooks::set_leaf_reserve_hook_for_test,
        pool_hooks::leaf_pool_is_unlocked_for_test,
        leaf_count,
        leaf_take,
        leaf_addr,
    );
    pool_hooks::set_leaf_reserve_hook_for_test(None);

    pool_hooks::set_sidecar_reserve_hook_for_test(Some(reserve_hook));
    refusal_case(
        pool_hooks::sidecar_pool_is_unlocked_for_test,
        sidecar_count,
        sidecar_take,
    );
    race_case(
        pool_hooks::set_sidecar_reserve_hook_for_test,
        pool_hooks::sidecar_pool_is_unlocked_for_test,
        sidecar_count,
        sidecar_take,
        sidecar_addr,
    );
    pool_hooks::set_sidecar_reserve_hook_for_test(None);
    UNLOCKED.with(|c| c.set(never_unlocked));
}
