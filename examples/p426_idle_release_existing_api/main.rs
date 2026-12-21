//! Secondary broad-trim comparand for P426; never evidence for the proposed narrow API.
//!
//! Run one sample per fresh subprocess, passing: `<scenario> <rep> <arm> <ordinal> <seed>`.
//! Build with `production,internals,bench-internals` (recommended for cache/release diagnostics).
//! `dbg_current_large_cache_used_bytes()` requires alloc-decommit + internals + bench-internals
//! (`production` supplies alloc-decommit). JSON oracle fields are null unless the full cfg
//! conjunction production + alloc-decommit + internals + bench-internals holds. `segments_released_total`
//! is available from `production` stats, but this example gates both diagnostics together.

#[cfg(feature = "alloc-global")]
mod implementation {
    use sefer_alloc::SeferAlloc;
    use std::alloc::{GlobalAlloc, Layout};
    use std::env;
    use std::hint::black_box;
    use std::thread;
    use std::time::{Duration, Instant};

    const LARGE_BYTES: usize = 2 << 20;
    const IDLE: Duration = Duration::from_millis(100);

    fn rss_bytes() -> u64 {
        proc_memstat::try_snapshot()
            .expect("RSS snapshot unavailable")
            .rss
    }

    pub fn run() {
        let args: Vec<String> = env::args().collect();
        assert_eq!(args.len(), 6, "usage: scenario rep arm ordinal seed");
        let scenario = &args[1];
        assert!(
            !scenario.is_empty()
                && scenario
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-' | b'.')),
            "scenario must contain only ASCII letters, digits, _, -, ."
        );
        let rep: u32 = args[2].parse().expect("rep must be integer");
        let arm = &args[3];
        let ordinal: u32 = args[4].parse().expect("ordinal must be integer");
        let seed: u64 = args[5].parse().expect("seed must be integer");
        assert!(matches!(arm.as_str(), "treatment" | "control"));

        let allocator = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
        let layout = Layout::from_size_align(LARGE_BYTES, 8).unwrap();
        let mut checksum = seed;

        // Create a touched Large allocation, then free it into the owner cache.
        // SAFETY: layout is valid and the pointer is paired with exactly one dealloc.
        let cached = unsafe { GlobalAlloc::alloc(&allocator, layout) };
        assert!(!cached.is_null(), "Large setup allocation failed");
        for offset in (0..LARGE_BYTES).step_by(4096) {
            // SAFETY: each offset is within the live LARGE_BYTES allocation.
            unsafe {
                cached
                    .add(offset)
                    .write_volatile((seed as u8).wrapping_add(offset as u8))
            };
            checksum =
                checksum.rotate_left(5) ^ unsafe { cached.add(offset).read_volatile() } as u64;
        }
        // SAFETY: cached was returned for precisely this layout.
        unsafe { GlobalAlloc::dealloc(&allocator, cached, layout) };

        let (cache_before, released_before): (Option<u64>, Option<u64>) = {
            #[cfg(all(
                feature = "production",
                feature = "alloc-decommit",
                feature = "internals",
                feature = "bench-internals"
            ))]
            {
                (
                    Some(allocator.dbg_current_large_cache_used_bytes() as u64),
                    Some(allocator.stats().segments_released_total),
                )
            }
            #[cfg(not(all(
                feature = "production",
                feature = "alloc-decommit",
                feature = "internals",
                feature = "bench-internals"
            )))]
            {
                (None, None)
            }
        };

        thread::sleep(IDLE);
        let rss_before = rss_bytes();
        if arm == "treatment" {
            allocator.trim_current_thread();
        } // Control reaches the same boundary after the same idle interval, with no call.
        let rss_after = rss_bytes();

        let (cache_after, released_after): (Option<u64>, Option<u64>) = {
            #[cfg(all(
                feature = "production",
                feature = "alloc-decommit",
                feature = "internals",
                feature = "bench-internals"
            ))]
            {
                (
                    Some(allocator.dbg_current_large_cache_used_bytes() as u64),
                    Some(allocator.stats().segments_released_total),
                )
            }
            #[cfg(not(all(
                feature = "production",
                feature = "alloc-decommit",
                feature = "internals",
                feature = "bench-internals"
            )))]
            {
                (None, None)
            }
        };

        let start = Instant::now();
        // First post-intervention Large allocation and page touch are timed.
        // SAFETY: valid layout; deallocated exactly once below.
        let first = unsafe { GlobalAlloc::alloc(&allocator, layout) };
        assert!(
            !first.is_null(),
            "first post-intervention Large allocation failed"
        );
        // SAFETY: first is live for LARGE_BYTES; touching each page stays in bounds.
        for offset in (0..LARGE_BYTES).step_by(4096) {
            unsafe {
                first
                    .add(offset)
                    .write_volatile((checksum as u8).wrapping_add(offset as u8))
            };
            checksum ^= unsafe { first.add(offset).read_volatile() } as u64;
        }
        let first_large_op_ns = start.elapsed().as_nanos();
        black_box(checksum);
        // SAFETY: first was allocated for precisely this layout.
        unsafe { GlobalAlloc::dealloc(&allocator, first, layout) };

        let oracle_fields = match (cache_before, cache_after, released_before, released_after) {
            (Some(cb), Some(ca), Some(rb), Some(ra)) => format!(
                ",\"cache_bytes_before\":{cb},\"cache_bytes_after\":{ca},\"segments_released_before\":{rb},\"segments_released_after\":{ra}"
            ),
            _ => String::from(
                ",\"cache_bytes_before\":null,\"cache_bytes_after\":null,\"segments_released_before\":null,\"segments_released_after\":null"
            ),
        };
        println!(
            "{{\"schema_version\":1,\"scenario\":\"{}\",\"rep\":{},\"arm\":\"{}\",\"ordinal\":{},\"seed\":{},\"checksum\":{},\"intervention\":\"broad_trim_current_thread\",\"narrow_api_evidence\":false,\"rss_before_bytes\":{},\"rss_after_bytes\":{},\"first_large_op_ns\":{}{} }}",
            scenario, rep, arm, ordinal, seed, checksum, rss_before, rss_after,
            first_large_op_ns, oracle_fields
        );
    }
}

#[cfg(feature = "alloc-global")]
fn main() {
    implementation::run();
}

#[cfg(not(feature = "alloc-global"))]
fn main() {}
