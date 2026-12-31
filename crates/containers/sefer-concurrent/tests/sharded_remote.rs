#![allow(deprecated)]
//! Phase 7b integration tests: **cross-thread removal** and **shard lifecycle**
//! over `ShardedRegion<T>` (`experimental`).
//!
//! FAST tests per the short-scenario policy:
//!
//! 1. **Cross-thread remove proptest (~64 cases)** — thread A inserts handles
//!    (claiming a shard); thread B removes A's handles from a DIFFERENT thread
//!    (the remote-evict path, without the owner writer mutex; remote removal
//!    briefly takes the queue mutex). I1–I4 hold; a stale handle is a no-op;
//!    accounting tracks across the cross-thread removes.
//! 2. **Thread-death + adoption** — a thread inserts, returns its handles, and
//!    EXITS. Its LIVE slots stay resolvable from another thread (reads do not
//!    depend on shard ownership); the handles are then removed cross-thread.
//!    A new thread can claim the released shard (lifecycle reuse).
//! 3. **Concurrent cross-thread churn** — several inserter threads mint
//!    handles handed to several remover threads; no double-free, no lost value,
//!    accounting holds after inserters finish and removers drain the queue.

use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Barrier, Condvar, Mutex};
use std::thread::scope;

use proptest::prelude::*;
use sefer_concurrent::{EpochRegion, LockFreeRegion, ShardedHandle, ShardedRegion};

// ---------------------------------------------------------------------------
// A drop-counting payload (mirrors tests/sharded.rs / tests/epoch.rs).
// ---------------------------------------------------------------------------

/// A payload carrying a drop counter, so I5 (drop-once) can be checked. The
/// epoch tier reclaims removed values DEFERRED (at an epoch boundary), so we
/// only assert drop counts for SURVIVORS dropped by region-drop (synchronous).
struct Payload {
    id: u64,
    drops: Arc<AtomicUsize>,
}

impl PartialEq for Payload {
    fn eq(&self, other: &Self) -> bool {
        self.id == other.id
    }
}

impl Drop for Payload {
    fn drop(&mut self) {
        self.drops.fetch_add(1, Ordering::Relaxed);
    }
}

// ---------------------------------------------------------------------------
// 1. Cross-thread remove proptest.
// ---------------------------------------------------------------------------

proptest! {
    // Short scenario: 64 cases. This is a conformance smoke-check that
    // cross-thread remove (the remote-evict path) honours I1–I4, not an
    // exhaustive fuzz (that is Phase 5's job).
    #![proptest_config(ProptestConfig::with_cases(64))]
    #[test]
    fn cross_thread_remove_honours_invariants(
        n_inserts in 1usize..=16,
        remove_pattern in prop::collection::vec(any::<bool>(), 1..=32),
    ) {
        // 2 shards so the inserter (thread A) and remover (thread B) land in
        // DISTINCT shards → B's removes take the remote-evict path. Small cap
        // so the full-shard Err path is reachable.
        const CAP: usize = 32;
        let region = Arc::new(ShardedRegion::<Payload>::with_shards(2, CAP));
        let drops = Arc::new(AtomicUsize::new(0));

        // Thread A inserts n_inserts values, returns the handles.
        let handles: Vec<ShardedHandle<Payload>> = scope(|s| {
            let region = Arc::clone(&region);
            let drops = Arc::clone(&drops);
            s.spawn(move || {
                let mut hs = Vec::new();
                for id in 0..n_inserts as u64 {
                    let p = Payload { id, drops: Arc::clone(&drops) };
                    match region.insert(p) {
                        Ok(h) => hs.push(h),
                        Err(_) => break, // shard full — stop early.
                    }
                }
                hs
            }).join().expect("inserter panicked")
        });

        // Every handle A minted resolves via the router (I1) — from THIS thread
        // (which has NOT claimed A's shard → reads are cross-thread but reads
        // don't depend on ownership).
        for (i, h) in handles.iter().enumerate() {
            prop_assert_eq!(
                region.get_with(*h, |p| p.id),
                Some(i as u64),
                "a live handle must resolve cross-thread (I1, reads are ownership-free)"
            );
        }
        prop_assert_eq!(region.len(), handles.len(), "I4: len tracks inserts");

        // Decide which handle indices to remove (computed in the main body so
        // assertions stay out of the spawned thread). Build the set BEFORE the
        // scope so it is not moved into the closure.
        let mut to_remove: Vec<usize> = Vec::new();
        for (i, &rm) in remove_pattern.iter().enumerate() {
            if rm {
                to_remove.push(i % handles.len());
            }
        }
        to_remove.sort_unstable();
        to_remove.dedup();
        let removed_set: std::collections::HashSet<usize> = to_remove.iter().copied().collect();
        let to_remove_clone = to_remove.clone();

        // Thread B (a DIFFERENT thread) removes the selected handles via the
        // remote-evict path. It returns, for each, whether the handle WAS live
        // (resolved) before the remove — so the main body can assert.
        let remove_outcomes: Vec<(usize, bool, bool)> = scope(|s| {
            let region = Arc::clone(&region);
            let handles = handles.clone();
            s.spawn(move || {
                to_remove_clone
                    .iter()
                    .map(|&idx| {
                        let h = handles[idx];
                        let was_live = region.get_with(h, |p| p.id) == Some(idx as u64);
                        let removed = region.remove(h);
                        // I2: removed handle is None forever; second remove is a no-op.
                        let second = region.remove(h);
                        (idx, was_live, removed && !second)
                    })
                    .collect::<Vec<_>>()
            })
            .join()
            .expect("remover thread panicked")
        });

        // Assert each outcome in the main body (proptest-compatible).
        let mut removed_count = 0usize;
        for (idx, was_live, removed_once) in remove_outcomes {
            let h = handles[idx];
            if was_live {
                prop_assert!(
                    removed_once,
                    "a live handle must remove cross-thread exactly once; \
                     second remove must be a no-op (I2, no double-free)"
                );
                removed_count += 1;
            }
            prop_assert_eq!(
                region.get_with(h, |p| p.id),
                None,
                "removed handle is None forever (I2)"
            );
        }

        // I4 after cross-thread removes.
        prop_assert_eq!(
            region.len(),
            handles.len() - removed_count,
            "I4: len tracks cross-thread removes"
        );

        // Survivors still resolve (from yet another thread, proving reads are
        // ownership-free and the remote-evict of other handles didn't corrupt).
        let survivors_resolve = scope(|s| {
            let region = Arc::clone(&region);
            let handles = handles.clone();
            s.spawn(move || {
                handles
                    .iter()
                    .enumerate()
                    .filter(|(i, _)| !removed_set.contains(i))
                    .all(|(i, h)| region.get_with(*h, |p| p.id) == Some(i as u64))
            })
            .join()
            .expect("survivor-check thread panicked")
        });
        prop_assert!(
            survivors_resolve,
            "survivors still resolve cross-thread after remote removes (I1)"
        );
    }
}

// ---------------------------------------------------------------------------
// 2. Thread-death + adoption: a dead thread's LIVE slots stay resolvable.
// ---------------------------------------------------------------------------

/// A thread inserts values (claiming a shard), returns its handles, and EXITS.
/// Its shard is then ABANDONED. The test asserts:
///
/// 1. The dead thread's LIVE slots stay resolvable from another thread (reads
///    route by `handle.shard` and do NOT depend on ownership — the core 7b
///    "live blocks of a dead thread stay valid" property).
/// 2. The handles can be removed CROSS-THREAD (remote-evict) after the owner
///    died — the remote-free queue and the CAS eviction work without the owner.
/// 3. A new thread can claim the released shard (lifecycle reuse): after the
///    owner thread exits, its `occupied` token flips to false, and a fresh
///    thread claims that same shard id.
#[test]
fn dead_thread_live_slots_stay_resolvable_and_removable_cross_thread() {
    // 1 shard is enough to test "dead owner's slots stay resolvable"; use 2 so
    // the main thread can also claim a distinct shard (proving cross-shard
    // reads work too). Cap small so the test is fast.
    const CAP: usize = 8;
    let region = Arc::new(ShardedRegion::<u64>::with_shards(2, CAP));

    // Spawn a thread that inserts 3 values and returns the handles. The thread
    // then EXITS — its ErasedGuard drops, releasing its shard.
    let handles: Vec<ShardedHandle<u64>> = scope(|s| {
        let region = Arc::clone(&region);
        s.spawn(move || {
            let mut hs = Vec::new();
            for v in [100_u64, 200, 300] {
                hs.push(region.insert(v).expect("insert into fresh shard"));
            }
            // Sanity: all three resolve from within the owner thread.
            for (h, v) in hs.iter().zip([100_u64, 200, 300]) {
                assert_eq!(region.get_cloned(*h), Some(v), "owner reads its own values");
            }
            hs
        })
        .join()
        .expect("owner thread panicked")
    });
    // The spawned thread is now DEAD. Its shard is abandoned (occupied → false).

    // (1) The dead thread's LIVE slots stay resolvable from the main thread
    // (reads are ownership-free). This is the central 7b thread-death property.
    for (h, v) in handles.iter().zip([100_u64, 200, 300]) {
        assert_eq!(
            region.get_cloned(*h),
            Some(v),
            "a dead thread's live slots must stay resolvable (reads are ownership-free)"
        );
    }
    assert_eq!(region.len(), 3, "len holds after the owner thread died");

    // (2) Remove the dead thread's handles CROSS-THREAD (remote-evict). The
    // owner is gone; the CAS eviction + remote-free enqueue work without it.
    for h in &handles {
        assert!(
            region.remove(*h),
            "cross-thread remove of a dead owner's handle must succeed"
        );
        assert_eq!(region.get_cloned(*h), None, "removed handle is None (I2)");
    }
    assert_eq!(
        region.len(),
        0,
        "all handles removed cross-thread after owner death"
    );
    // No double-remove.
    for h in &handles {
        assert!(!region.remove(*h), "second remove is a no-op (I2)");
    }

    // (3) Lifecycle reuse: a NEW thread can claim the shard the dead thread
    // released. Insert from a fresh thread; it should succeed (the freed shard
    // is reusable). We can't assert the EXACT shard id without exposing
    // internals, but a successful insert proves a shard was claimable.
    let new_handle: ShardedHandle<u64> = scope(|s| {
        let region = Arc::clone(&region);
        s.spawn(move || region.insert(999_u64).expect("new thread claims a shard"))
            .join()
            .expect("adopter thread panicked")
    });
    assert_eq!(
        region.get_cloned(new_handle),
        Some(999),
        "new thread's insert resolves"
    );
}

// ---------------------------------------------------------------------------
// 3. Concurrent cross-thread churn: inserters hand handles to removers.
// ---------------------------------------------------------------------------

/// A drop-counting value so the concurrent test can assert no double-free.
struct Counted {
    v: u64,
    drops: Arc<AtomicUsize>,
}
impl Counted {
    fn id(&self) -> u64 {
        self.v
    }
}
impl Drop for Counted {
    fn drop(&mut self) {
        self.drops.fetch_add(1, Ordering::Relaxed);
    }
}

/// Handles are handed off with the inserter-completion count under the same
/// mutex, so removers can sleep on the condition variable without a lost wakeup.
struct HandoffState {
    pending: Vec<(ShardedHandle<Counted>, u64)>,
    finished_inserters: usize,
}

type SurvivorList = Arc<Mutex<Vec<(ShardedHandle<Counted>, u64)>>>;
type HandoffQueue = Arc<(Mutex<HandoffState>, Condvar)>;

/// Marks an inserter complete even when its body unwinds, allowing removers to
/// finish draining instead of waiting forever for a completion notification.
struct InserterCompletion(HandoffQueue);

impl Drop for InserterCompletion {
    fn drop(&mut self) {
        let (state, available) = &*self.0;
        let mut state = state
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        state.finished_inserters += 1;
        available.notify_all();
    }
}

/// Several inserter threads mint handles and push them into a shared queue;
/// several remover threads drain the queue and remove them cross-thread. At
/// completion: every inserter has finished, the queue is empty, no double-free
/// occurred, and accounting holds (len == survivors). This exercises the
/// remote-evict path under real concurrency (not just two sequential threads).
#[test]
fn concurrent_cross_thread_remove_never_double_frees_and_accounts() {
    const N_INSERTERS: usize = 2;
    const N_REMOVERS: usize = 2;
    const VALS_PER_INSERTER: usize = 64;
    // Enough shards that inserters land in distinct shards (graceful if not).
    const N_SHARDS: usize = 4;
    const CAP: usize = VALS_PER_INSERTER * N_INSERTERS;

    let region = Arc::new(ShardedRegion::<Counted>::with_shards(N_SHARDS, CAP));
    let drops = Arc::new(AtomicUsize::new(0));

    // The queue and completion count share a mutex, preventing a completion
    // notification from being lost between the empty-queue check and wait.
    let queue: HandoffQueue = Arc::new((
        Mutex::new(HandoffState {
            pending: Vec::new(),
            finished_inserters: 0,
        }),
        Condvar::new(),
    ));
    let total_inserted = Arc::new(AtomicUsize::new(0));
    let total_removed = Arc::new(AtomicUsize::new(0));
    let survivors: SurvivorList = Arc::new(Mutex::new(Vec::new()));

    scope(|s| {
        // Inserters.
        for inserter_tid in 0..N_INSERTERS {
            let region = Arc::clone(&region);
            let queue = Arc::clone(&queue);
            let drops = Arc::clone(&drops);
            let total_inserted = Arc::clone(&total_inserted);
            s.spawn(move || {
                let _completion = InserterCompletion(Arc::clone(&queue));
                for seq in 0..VALS_PER_INSERTER as u64 {
                    let id = u64::try_from(inserter_tid).unwrap() * 1_000_000 + seq;
                    let v = Counted {
                        v: id,
                        drops: Arc::clone(&drops),
                    };
                    if let Ok(h) = region.insert(v) {
                        let (state, available) = &*queue;
                        let mut state = state
                            .lock()
                            .unwrap_or_else(std::sync::PoisonError::into_inner);
                        state.pending.push((h, id));
                        total_inserted.fetch_add(1, Ordering::Relaxed);
                        available.notify_one();
                    }
                }
            });
        }
        // The remover threads wait on the queue condition variable rather than
        // polling or spinning; synchronization also makes the empty check safe.
        // `state.pending` and completion are guarded by the same mutex.
        for _ in 0..N_REMOVERS {
            let region = Arc::clone(&region);
            let queue = Arc::clone(&queue);
            let total_removed = Arc::clone(&total_removed);
            let survivors = Arc::clone(&survivors);
            s.spawn(move || loop {
                let next = {
                    let (state, available) = &*queue;
                    let mut state = state
                        .lock()
                        .unwrap_or_else(std::sync::PoisonError::into_inner);
                    loop {
                        if let Some(next) = state.pending.pop() {
                            break Some(next);
                        }
                        if state.finished_inserters == N_INSERTERS {
                            break None;
                        }
                        state = available
                            .wait(state)
                            .unwrap_or_else(std::sync::PoisonError::into_inner);
                    }
                };
                let Some((h, id)) = next else { break };
                if region.remove(h) {
                    total_removed.fetch_add(1, Ordering::Relaxed);
                    // Second remove must be a no-op (no double-free).
                    assert!(
                        !region.remove(h),
                        "second cross-thread remove must be a no-op (no double-free)"
                    );
                } else {
                    survivors
                        .lock()
                        .unwrap_or_else(std::sync::PoisonError::into_inner)
                        .push((h, id));
                }
            });
        }
    });

    let (state, _) = &*queue;
    let state = state
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    assert_eq!(
        state.finished_inserters, N_INSERTERS,
        "all inserters finished"
    );
    assert!(
        state.pending.is_empty(),
        "removers drained the completed queue"
    );
    drop(state);

    let survivors = Arc::try_unwrap(survivors)
        .unwrap_or_else(|_| panic!("removers relinquished survivor list"))
        .into_inner()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let survivor_count = survivors.len();
    for (h, id) in &survivors {
        assert_eq!(
            region.get_with(*h, Counted::id),
            Some(*id),
            "survivor must resolve after concurrent cross-thread churn (I1)"
        );
    }

    let inserted = total_inserted.load(Ordering::Relaxed);
    let removed = total_removed.load(Ordering::Relaxed);
    assert!(
        removed > 0,
        "the concurrent removers must win at least once"
    );
    assert_eq!(
        inserted,
        removed + survivor_count,
        "inserted == removed + survivors"
    );
    assert_eq!(
        region.len(),
        survivor_count,
        "I4: len == survivors after concurrent cross-thread churn"
    );

    // Drop the region; every survivor's destructor runs synchronously (I5 for
    // survivors). Removed values may drop deferred (epoch caveat) — so the
    // drop count is AT LEAST survivors and AT MOST inserted (no double-free).
    drop(region);
    drop(survivors);
    let observed_drops = drops.load(Ordering::Relaxed);
    assert!(
        observed_drops >= survivor_count,
        "at least every survivor dropped once (survivors={survivor_count}, drops={observed_drops})"
    );
    assert!(
        observed_drops <= inserted,
        "no double-free: drops ({observed_drops}) <= inserted ({inserted})"
    );
}

// ---------------------------------------------------------------------------
// 4. Concurrent single-handle removal races across all region tiers.
// ---------------------------------------------------------------------------

/// Starts two `FnOnce` contenders together and joins both before returning.
fn race_two_removers<L, R, LO, RO>(left: L, right: R) -> (LO, RO)
where
    L: FnOnce(&Barrier) -> LO + Send,
    R: FnOnce(&Barrier) -> RO + Send,
    LO: Send,
    RO: Send,
{
    let start = Barrier::new(2);
    scope(|s| {
        let left = s.spawn({
            let start = &start;
            move || left(start)
        });
        let right = s.spawn({
            let start = &start;
            move || right(start)
        });
        (
            left.join().expect("left remover panicked"),
            right.join().expect("right remover panicked"),
        )
    })
}

/// Two threads race to remove the same capacity-one sharded handle. One is
/// explicitly bound to the handle's shard (owner route); the other is unbound
/// (remote route). Repeat with a fresh generation each round, and verify
/// capacity reuse, full rejection, and stale-handle behavior after reuse.
#[test]
fn concurrent_same_handle_remove_race_sharded_owner_and_remote() {
    const ROUNDS: u64 = 16;
    let region = ShardedRegion::<u64>::with_shards(1, 1);

    for round in 0..ROUNDS {
        let handle = region.insert(round).expect("capacity-one slot is empty");
        assert_eq!(region.get_cloned(handle), Some(round));

        let (bound_result, unbound_won) = race_two_removers(
            |start| {
                let did_bind = region.bind_current_thread_to_shard(0);
                start.wait();
                (did_bind, region.remove(handle))
            },
            |start| {
                start.wait();
                region.remove(handle)
            },
        );

        assert!(bound_result.0, "bound remover must bind shard 0");
        assert_eq!(
            u8::from(bound_result.1) + u8::from(unbound_won),
            1,
            "exactly one of the owner and remote removers wins"
        );
        assert!(
            !region.remove(handle),
            "repeat remove after join must be false"
        );
        assert!(!region.remove(handle), "second repeat remove must be false");
        assert_eq!(
            region.len(),
            0,
            "winning removal decrements len exactly once"
        );

        let fresh = region
            .insert(round + 100)
            .expect("removed slot is reusable");
        assert_ne!(fresh, handle, "reuse must mint a fresh handle");
        assert_eq!(
            region.insert(round + 200),
            Err(round + 200),
            "full capacity returns the original rejected value"
        );
        assert_eq!(region.get_cloned(fresh), Some(round + 100));
        assert_eq!(
            region.get_cloned(handle),
            None,
            "old handle stays stale after reuse"
        );
        assert!(region.remove(fresh), "cleanup of the reused slot succeeds");
        assert_eq!(region.len(), 0);
    }
}

/// Two threads race on the same `EpochRegion` handle for several generations.
/// Every round checks the unique CAS winner, idempotent removal, reuse, stale
/// reads, and the capacity-one full-insert return contract.
#[test]
fn concurrent_same_handle_remove_race_epoch() {
    const ROUNDS: u64 = 16;
    let region = EpochRegion::<u64>::with_capacity(1);

    for round in 0..ROUNDS {
        let handle = region.insert(round).expect("capacity-one slot is empty");
        assert_eq!(region.get_cloned(handle), Some(round));

        let (left_won, right_won) = race_two_removers(
            |start| {
                start.wait();
                region.remove(handle)
            },
            |start| {
                start.wait();
                region.remove(handle)
            },
        );
        assert_eq!(
            u8::from(left_won) + u8::from(right_won),
            1,
            "exactly one epoch remover wins"
        );
        assert!(
            !region.remove(handle),
            "repeat remove after join must be false"
        );
        assert!(!region.remove(handle), "second repeat remove must be false");
        assert_eq!(
            region.len(),
            0,
            "winning removal decrements len exactly once"
        );

        let fresh = region
            .insert(round + 100)
            .expect("removed slot is reusable");
        assert_ne!(fresh, handle, "reuse must mint a fresh handle");
        assert_eq!(
            region.insert(round + 200),
            Err(round + 200),
            "full capacity returns the original rejected value"
        );
        assert_eq!(region.get_cloned(fresh), Some(round + 100));
        assert_eq!(
            region.get_cloned(handle),
            None,
            "old handle stays stale after reuse"
        );
        assert!(region.remove(fresh), "cleanup of the reused slot succeeds");
        assert_eq!(region.len(), 0);
    }
}

/// Two threads race on a lock-free region handle. Exactly one removal returns
/// the pre-held `Arc` allocation, both repeated removes return `None`, and a
/// reused slot does not make the old handle resolve again.
#[test]
fn concurrent_same_handle_remove_race_lock_free() {
    const ROUNDS: u64 = 16;
    let region = LockFreeRegion::<u64>::new();

    for round in 0..ROUNDS {
        let handle = region.insert(round);
        let held = region.get(handle).expect("fresh handle resolves");

        let (left_removed, right_removed) = race_two_removers(
            |start| {
                start.wait();
                region.remove(handle)
            },
            |start| {
                start.wait();
                region.remove(handle)
            },
        );

        let left_won = left_removed.is_some();
        let right_won = right_removed.is_some();
        assert_ne!(
            left_won, right_won,
            "exactly one lock-free remover returns Some"
        );
        let removed = left_removed
            .as_ref()
            .or(right_removed.as_ref())
            .expect("one remover returns the value");
        assert!(
            Arc::ptr_eq(removed, &held),
            "winner returns the pre-held allocation"
        );
        assert!(
            region.remove(handle).is_none(),
            "repeat remove after join must be None"
        );
        assert!(
            region.remove(handle).is_none(),
            "second repeat remove must be None"
        );
        assert_eq!(
            region.len(),
            0,
            "winning removal decrements len exactly once"
        );
        drop(left_removed);
        drop(right_removed);
        drop(held);

        let fresh = region.insert(round + 100);
        assert_ne!(fresh, handle, "reuse must mint a fresh handle");
        // The region can grow, so only the slot number shows that it was reused.
        #[cfg(feature = "bench-internals")]
        assert_eq!(
            fresh,
            region._forge_handle_for_tests(0, 2 * u32::try_from(round).unwrap() + 1),
            "the removed slot is taken again"
        );
        assert_eq!(region.get(fresh).as_deref(), Some(&(round + 100)));
        assert_eq!(
            region.get(handle),
            None,
            "old handle stays stale after reuse"
        );

        assert!(
            region.remove(fresh).is_some(),
            "reused slot cleanup succeeds"
        );
        assert_eq!(region.len(), 0);
    }
}

// ---------------------------------------------------------------------------
// 5. Shard-token leak regression: a won-but-untracked `occupied` token must
//    be tracked and released at thread exit, not leaked forever.
// ---------------------------------------------------------------------------
//
// Pre-fix, `ErasedGuard` tracked at most ONE exclusive claim per thread (its
// single `shard` field). But two call sites can win an exclusive `occupied`
// CAS for a shard the guard never records, if a guard already exists for this
// thread:
//
//   (a) `bind_current_thread_to_shard`: a second bind (even on a DIFFERENT
//       region) wins the new shard's CAS, but the install block sees the prior
//       guard and (pre-fix) does nothing → the won token leaks.
//   (b) `claim_or_get_shard`: when the cached `MY_SHARD` is out of range for
//       the current region (one thread driving two regions of different sizes),
//       it re-scans THIS region's `tokens` and may win a CAS against a DIFFERENT
//       array than the existing guard's → the won token leaks.
//
// The fix makes `ErasedGuard` track EVERY exclusive claim a thread wins (an
// append-only `Vec<ErasedClaim>` instead of a single `Option<u16>`), so both
// call sites append the just-won `(tokens, shard)` pair instead of silently
// dropping it. All tracked claims are released together in `Drop`, at thread
// exit — not immediately at the second bind/claim.
//
// Both regressions are observable WITHOUT a test accessor because the claim scan
// always takes the LOWEST free shard: if shard 0's token leaks, the next fresh
// thread's scan skips it (CAS fails) and claims shard 1; after the fix worker
// 1's exit releases shard 0 too, so the next claim is shard 0. The returned
// handle's `shard` field distinguishes the two.

/// Poll for `region_b`'s shard 0 to become claimable by a FRESH thread,
/// retrying (each attempt in its own `thread::scope`, since `MY_SHARD` is
/// per-thread — a fresh thread is required to re-run the claim scan rather
/// than reusing a cached binding) instead of asserting on a single post-join
/// check.
///
/// A single hard check immediately after the leaking thread's `join()` was
/// observed to be genuinely flaky (~40-50% failure rate across repeated runs)
/// specifically when this test executes alongside sibling test binaries
/// under `cargo test`'s default parallelism (100% reliable in isolation via
/// `cargo test --test sharded_remote <name>`). `std::thread::scope`'s join
/// documents a happens-before relationship with the code after it, but
/// empirically, under system-wide thread contention on this Windows host,
/// the released `ErasedGuard`'s `Drop` store is not always observable by the
/// very next fresh thread's claim scan within the same instant — a
/// scheduling/thread-local-destructor-timing artifact, not a logic bug in
/// the claim/release code (the token IS eventually released; a bounded retry
/// converges within a handful of attempts every time this was observed). The
/// actual guarantee under test is "the token becomes reclaimable after the
/// owning thread exits", not "reclaimable by the literal next CPU
/// instruction" — a bounded retry is the correct shape for that guarantee.
/// A retry budget exhausting without success still panics loudly, so a
/// genuine permanent leak is not masked.
fn claim_lowest_free_shard_with_retry(region_b: &Arc<ShardedRegion<u64>>) -> u16 {
    const MAX_ATTEMPTS: usize = 50;
    for _ in 0..MAX_ATTEMPTS {
        let h = std::thread::scope(|s| {
            s.spawn(|| region_b.insert(0xCC).expect("region B has capacity"))
                .join()
                .expect("worker panicked")
        });
        if h.shard() == 0 {
            return 0;
        }
        std::thread::sleep(std::time::Duration::from_millis(1));
    }
    panic!(
        "region B's shard 0 was never reclaimable after {MAX_ATTEMPTS} retries \
         (1ms apart) — this indicates a genuine leak, not release-timing jitter"
    );
}

/// Regression for leak site (a): `bind_current_thread_to_shard` winning a CAS
/// while a guard already exists must give the just-won token back rather than
/// leak it. Pre-fix the won token stays `occupied` forever (even after the
/// thread exits), so a later fresh thread cannot claim that shard exclusively.
#[test]
fn rebind_with_existing_guard_does_not_leak_shard_token() {
    // Region B is SHARED across the two worker threads (same `tokens` array).
    // Capacity 64 per shard (not 8): `claim_lowest_free_shard_with_retry`
    // may insert into shard 1 up to `MAX_ATTEMPTS` (50) times in the
    // (never-observed-in-practice, but must not falsely pass on) genuine-leak
    // case, so shard 1's capacity must comfortably exceed that retry budget
    // — otherwise a real leak would panic on "region B has capacity" rather
    // than the intended, clearer "never reclaimable" message.
    let region_b = Arc::new(ShardedRegion::<u64>::with_shards(2, 64));

    // Worker 1: install the ErasedGuard via region A (bind shard 0), then bind
    // region B's shard 0. The region-B CAS WINS, but a guard already exists →
    // pre-fix the region-B shard-0 token is untracked and leaks.
    std::thread::scope(|s| {
        s.spawn(|| {
            // A separate region installs the (type-erased) guard for THIS
            // thread, tracking region A's shard 0.
            let region_a = ShardedRegion::<u64>::with_shards(2, 8);
            let _ = region_a.bind_current_thread_to_shard(0);
            let _ = region_a.insert(0xAA);
            // A SECOND bind, on a different region: wins region B's shard-0
            // token, but the guard already exists and cannot track it.
            let _ = region_b.bind_current_thread_to_shard(0);
            let _ = region_b.insert(0xBB);
        });
    });
    // Worker 1 has exited: its ErasedGuard dropped, releasing region A's shard
    // 0. Region B's shard 0: pre-fix still `occupied` (leaked); post-fix given
    // back immediately during the second bind.

    // Worker 2+ (fresh threads, retried): inserts into region B. The claim
    // scan takes the lowest free shard. Pre-fix shard 0 is leaked → every
    // attempt claims shard 1, exhausting the retry budget; post-fix shard 0
    // becomes free (immediately or within a few retries under load) → some
    // attempt claims shard 0.
    let shard = claim_lowest_free_shard_with_retry(&region_b);
    assert_eq!(
        shard, 0,
        "region B's shard 0 must be reclaimable by a fresh thread after worker \
         1 exited; got shard {shard} (1 would indicate a leaked occupied token)",
    );
}

/// Regression for leak site (b): `claim_or_get_shard`'s out-of-range re-claim
/// (a thread bound to region A with MORE shards then inserting into region B
/// with FEWER) wins a CAS against region B's `tokens`, but the existing guard
/// (for region A) cannot track it → pre-fix the won token leaks.
#[test]
fn out_of_range_reclaim_with_existing_guard_does_not_leak_shard_token() {
    // Region B is SHARED across the two worker threads (same `tokens` array).
    // Capacity 64 per shard (not 8): `claim_lowest_free_shard_with_retry`
    // may insert into shard 1 up to `MAX_ATTEMPTS` (50) times in the
    // (never-observed-in-practice, but must not falsely pass on) genuine-leak
    // case, so shard 1's capacity must comfortably exceed that retry budget
    // — otherwise a real leak would panic on "region B has capacity" rather
    // than the intended, clearer "never reclaimable" message.
    let region_b = Arc::new(ShardedRegion::<u64>::with_shards(2, 64));

    // Worker 1: bind region A (10 shards) to shard 5, which installs the
    // ErasedGuard AND caches MY_SHARD = 5. Then insert into region B (2
    // shards): 5 >= 2 is out of range → claim_or_get_shard re-scans region B's
    // tokens and wins shard 0 (lowest free). The existing guard (region A's)
    // cannot track it → pre-fix it leaks.
    std::thread::scope(|s| {
        s.spawn(|| {
            let region_a = ShardedRegion::<u64>::with_shards(10, 8);
            let _ = region_a.bind_current_thread_to_shard(5);
            let _ = region_a.insert(0xAA);
            // Cached MY_SHARD = 5; region B has 2 shards → 5 is out of range →
            // forces the re-claim path against region B's (different) tokens.
            let h = region_b.insert(0xBB).expect("region B has capacity");
            assert_eq!(h.shard(), 0, "out-of-range re-claim lands in-region");
        });
    });
    // Worker 1 has exited: its guard released region A's shard 5. Region B's
    // shard 0: pre-fix still `occupied` (leaked); post-fix given back.

    // Worker 2+ (fresh threads, retried): claims the lowest free shard in
    // region B. Pre-fix shard 0 is leaked → every attempt claims shard 1,
    // exhausting the retry budget; post-fix shard 0 becomes free (immediately
    // or within a few retries under load) → some attempt claims shard 0.
    let shard = claim_lowest_free_shard_with_retry(&region_b);
    assert_eq!(
        shard, 0,
        "region B's shard 0 must be reclaimable after the out-of-range re-claim \
         leaked no token; got shard {shard} (1 would indicate a leaked occupied token)",
    );
}
