#![allow(deprecated)]
//! Issue #425: cold-path claim recovery in the `ShardedRegion` TLS router.
//!
//! With more live regions than `MAX_REMEMBERED_REGIONS` (8), the FIFO cache
//! evicts a region's binding while the thread's [`ErasedGuard`] still holds
//! that region's exclusive shard claim. The regression this file pins: a
//! cache-miss insert must RECOVER that guard claim (same shard, same single
//! claim record) instead of running the token CAS scan and claiming a SECOND
//! shard of the same region.
//!
//! Deterministic: bounded `sync_channel(1)` hand-offs and joins — no sleeps;
//! every parked worker exits when main drops the release sender, so a failed
//! assertion can never strand a parked worker (all asserts run after joins).
//! Requires `experimental internals` (the claim-count oracle).

#![cfg(feature = "internals")]

use std::sync::mpsc::sync_channel;
use std::sync::Arc;
use std::thread;

use sefer_concurrent::ShardedRegion;

const REGIONS: usize = 9; // > MAX_REMEMBERED_REGIONS (8)
const SHARDS: usize = 2;

fn shard_of(h: sefer_concurrent::ShardedHandle<u32>) -> u16 {
    ShardedRegion::<u32>::split_handle(h).0
}

#[test]
fn cache_miss_recovers_guard_claim_instead_of_second_shard() {
    let regions: Vec<Arc<ShardedRegion<u32>>> = (0..REGIONS)
        .map(|_| Arc::new(ShardedRegion::with_shards(SHARDS, 8)))
        .collect();

    let (parked_tx, parked_rx) = sync_channel::<()>(1);
    let (release_tx, release_rx) = sync_channel::<()>(1);

    // Worker 1: fresh thread, NO bind anywhere. Two full rounds of insert
    // then remove over all 9 regions. With 9 live regions the FIFO cache
    // (8 entries) evicts region 0's entry during each round, so round 2's
    // insert into region 0 is a cold cache miss that must hit guard-claim
    // recovery.
    let w1_regions = regions.clone();
    let w1 = thread::spawn(move || {
        for round in 0..2 {
            let mut handles = Vec::with_capacity(REGIONS);
            for (i, r) in w1_regions.iter().enumerate() {
                let h = r
                    .insert(u32::try_from(round * REGIONS + i).expect("id"))
                    .expect("shard capacity fits the round");
                assert_eq!(
                    shard_of(h),
                    0,
                    "every insert (recovered or first) must land on shard 0"
                );
                handles.push(h);
            }
            for (i, r) in w1_regions.iter().enumerate() {
                assert!(r.remove(handles[i]), "round {round}: remove region {i}");
            }
            assert_eq!(
                ShardedRegion::<u32>::_tls_claim_count_for_tests(),
                REGIONS,
                "round {round}: after the full insert/remove circle exactly one \
                 exclusive claim per region — recovery must not mint a second \
                 claim for region 0"
            );
        }
        parked_tx
            .send(())
            .expect("main is still waiting for the parked signal");
        let _ = release_rx.recv(); // Err = main released this thread
    });

    // Wait until worker 1 is parked holding its 9 claims — only then does
    // worker 2's cold claim deterministically scan past the occupied shard 0.
    parked_rx.recv().expect("worker 1 panicked before parking");

    // Worker 2: a FRESH thread sees both of region 0's shards — shard 0 is
    // occupied by parked worker 1, so its claim scan must win shard 1.
    let r0 = Arc::clone(&regions[0]);
    let (w2_tx, w2_rx) = sync_channel::<(u16, usize)>(1);
    let w2 = thread::spawn(move || {
        let h = r0.insert(900).expect("worker 2 insert");
        let shard = shard_of(h);
        let claims = ShardedRegion::<u32>::_tls_claim_count_for_tests();
        w2_tx
            .send((shard, claims))
            .expect("main is still waiting for worker 2's report");
    });

    // Sample worker 2 only after it reported; its join is unconditional, so
    // it can never be stranded by a later assertion failure.
    let (w2_shard, w2_claims) = w2_rx.recv().expect("worker 2 panicked early");
    w2.join().expect("worker 2 panicked");

    // Release worker 1 and join it BEFORE asserting, so a failure here
    // cannot leave a parked worker behind.
    drop(release_tx);
    w1.join().expect("worker 1 panicked");

    assert_eq!(
        w2_shard, 1,
        "worker 2 must claim the free shard 1; 0 means worker 1's token \
         release on exit was lost"
    );
    assert_eq!(w2_claims, 1, "worker 2 records exactly one exclusive claim");

    // Worker 1 has exited and released shard 0: a third fresh thread must
    // now recover shard 0 with exactly one claim of its own.
    let r0 = Arc::clone(&regions[0]);
    let (w3_tx, w3_rx) = sync_channel::<(u16, usize)>(1);
    let w3 = thread::spawn(move || {
        let h = r0.insert(901).expect("worker 3 insert");
        let shard = shard_of(h);
        let claims = ShardedRegion::<u32>::_tls_claim_count_for_tests();
        w3_tx
            .send((shard, claims))
            .expect("main is still waiting for worker 3's report");
    });
    let (w3_shard, w3_claims) = w3_rx.recv().expect("worker 3 panicked early");
    w3.join().expect("worker 3 panicked");

    assert_eq!(w3_shard, 0, "worker 3 must reclaim the released shard 0");
    assert_eq!(w3_claims, 1, "worker 3 records exactly one exclusive claim");
}
