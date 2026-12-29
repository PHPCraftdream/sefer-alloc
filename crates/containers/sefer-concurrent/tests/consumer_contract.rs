//! What a user of the crate sees, without test features.
#![allow(deprecated)]

use sefer_concurrent::{LockFreeRegion, ShardedRegion};

/// Rejects: an insert that moves to another shard when its own is full, and a
/// remove from another thread that never gives the slot back.
#[test]
fn a_full_shard_refuses_until_another_thread_removes() {
    let region = ShardedRegion::with_shards(2, 1);
    assert!(region.bind_current_thread_to_shard(0));
    let first = region.insert(1_u32).unwrap();
    assert_eq!(region.insert(2), Err(2), "the other shard is free");
    assert_eq!(region.len(), 1);

    std::thread::scope(|s| {
        s.spawn(|| assert!(region.remove(first))).join().unwrap();
    });
    assert_eq!(region.get_cloned(first), None);
    let second = region.insert(3).unwrap();
    assert_eq!(region.get_cloned(second), Some(3));
    assert_eq!(region.get_cloned(first), None, "the old handle stays stale");
}

/// Rejects: a remove that frees a value a reader still holds.
#[test]
fn a_held_value_outlives_its_removal() {
    let region = LockFreeRegion::new();
    let handle = region.insert(String::from("kept"));
    let held = region.get(handle).unwrap();
    assert!(region.remove(handle).is_some());
    assert!(region.get(handle).is_none());
    assert_eq!(*held, "kept");
    assert_eq!(std::sync::Arc::strong_count(&held), 1);
}
