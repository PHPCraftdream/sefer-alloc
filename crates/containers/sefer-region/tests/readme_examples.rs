//! The README examples as real tests, and the README text checked against them.

#[test]
fn readme_region_example() {
    use sefer_region::{Handle, Region};

    let mut region = Region::new();
    let h: Handle<String> = region.insert("hello".to_string());

    // I1: fresh handle resolves to the inserted value.
    assert_eq!(region.get(h).map(String::as_str), Some("hello"));

    let v = region.remove(h).unwrap();
    assert_eq!(v, "hello");

    // I2 + I3: stale handle resolves to None.
    assert!(region.get(h).is_none());
}

#[cfg(feature = "std")]
#[test]
fn readme_sync_region_example() {
    use sefer_region::SyncRegion;
    use std::sync::Arc;

    let sr: Arc<SyncRegion<u32>> = Arc::new(SyncRegion::new());
    let reader = Arc::clone(&sr); // give a clone to every thread that uses it

    // One-shot convenience: no guard needed for single operations.
    let h = sr.insert(42u32);
    assert_eq!(sr.get_cloned(h), Some(42u32));
    assert_eq!(sr.len(), 1);

    // Multi-op transaction: hold the write guard for interleaving isolation
    // (serializes the critical section). Panics mid-transaction do NOT roll
    // back already-applied changes — all-or-nothing rollback is not provided.
    {
        let mut w = sr.write();
        let _ = w.insert(1u32);
        let _ = w.insert(2u32);
    } // guard dropped, lock released

    assert_eq!(reader.len(), 3);
}

/// Rejects: a README example that differs from the tests above.
#[test]
fn readme_shows_the_tested_code() {
    let lines = |text: &str| -> Vec<String> {
        text.lines()
            .map(str::trim)
            .filter(|line| !line.is_empty() && !line.starts_with("use "))
            .map(str::to_owned)
            .collect()
    };
    let tested = lines(include_str!("readme_examples.rs"));
    let readme = include_str!("../README.md").replace("\r\n", "\n");
    let blocks: Vec<&str> = readme
        .split("```rust\n")
        .skip(1)
        .map(|rest| rest.split("```").next().unwrap())
        .collect();
    assert_eq!(blocks.len(), 2, "a new example needs a test");
    for block in blocks {
        let block = lines(block);
        assert!(
            tested.windows(block.len()).any(|part| part == block),
            "not tested as shown:\n{}",
            block.join("\n")
        );
    }
}
