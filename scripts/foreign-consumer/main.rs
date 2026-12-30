//! A program that knows `sefer-alloc` only from its packed crate and README.

use sefer_alloc::{Handle, Region};

#[cfg(feature = "allocator")]
mod installed {
    use sefer_alloc::{
        CachedPayloadDecommit, LargeCacheConfig, SeferAlloc, SmallSegmentPoolConfig,
    };

    const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
        .budget_bytes(64 << 20)
        .pool(SmallSegmentPoolConfig::new().adaptive_pool_segments(8));

    #[global_allocator]
    pub static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);
}

/// Small and Large blocks, a growing buffer, and frees on another thread.
fn work() {
    let handed_over: Vec<Vec<u8>> = (0..4)
        .flat_map(|n: u8| {
            std::thread::spawn(move || {
                let mut blocks: Vec<Vec<u8>> = (1..200).map(|len| vec![n; len * 37]).collect();
                blocks.push(vec![n; 10 << 20]);
                let mut growing = Vec::new();
                for i in 0..300_000_u32 {
                    growing.extend_from_slice(&i.to_le_bytes());
                }
                assert_eq!(growing[4 * 77..4 * 78], 77_u32.to_le_bytes());
                blocks
            })
            .join()
            .unwrap()
        })
        .collect();
    assert_eq!(handed_over.len(), 4 * 200);
    for (i, block) in handed_over.iter().enumerate() {
        assert!(block.iter().all(|&byte| usize::from(byte) == i / 200));
    }
    std::thread::spawn(move || drop(handed_over))
        .join()
        .unwrap();
}

fn main() {
    let mut region = Region::new();
    let handle: Handle<&str> = region.insert("alpha");
    assert_eq!(region.get(handle), Some(&"alpha"));
    assert_eq!(region.remove(handle), Some("alpha"));
    assert_eq!(region.get(handle), None);

    work();

    #[cfg(feature = "allocator")]
    {
        let stats = installed::GLOBAL.stats();
        assert!(
            stats.segments_reserved_total > 4,
            "not installed: {stats:?}"
        );
        assert_eq!(stats.foreign_or_unroutable_frees, 0);
        assert_eq!(
            installed::GLOBAL.current_retention_limits().unwrap().0,
            Some(64 << 20)
        );
    }
    println!("consumer: ok");
}
