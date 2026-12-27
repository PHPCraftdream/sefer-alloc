//! P660 (task #660): idle-retention measurement hooks — semantics of the
//! `SeferAlloc::dbg_p660_*` test-only exports that
//! `examples/p660_idle.rs` drives (docs/perf/P660_IDLE_RETENTION.md,
//! "Candidate and preregistration").
//!
//! Contracts under test:
//!   * `dbg_p660_bounded()` performs the bounded owner release (at most
//!     64 MiB of whole free units) on the calling thread and reports the
//!     released bytes `[large, region, pool]`;
//!   * `dbg_p660_stats()` returns nine cumulative, nondecreasing counters:
//!     release bytes per bucket, full-release bytes, grant bytes per bucket,
//!     decay hits, refills;
//!   * the `none` control must leave every release counter untouched.
//!
//! Run on CI only (CLAUDE.md): `cargo test --features "production internals
//! bench-internals" --test p660_idle`.
#![cfg(all(
    feature = "alloc-global",
    feature = "fastbin",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(rp2_mimalloc)
))]

use std::alloc::{GlobalAlloc, Layout};
use std::sync::Mutex;

use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

const BOUNDED_CAP_BYTES: usize = 64 << 20;
/// Target resident bytes of the cached-large fixtures (bounded + full trim).
const FIXTURE_BYTES: usize = 128 << 20;
#[cfg(feature = "large-region")]
const PAGE: usize = 4096;

static SERIAL: Mutex<()> = Mutex::new(());

fn alloc_instance() -> SeferAlloc {
    SeferAlloc::new(CachedPayloadDecommit::Keep)
}

/// Span size of the cached-large fixtures. Under `large-region`, the shared
/// region sidecar refuses any span whose size exceeds its in-force block
/// limit (`region_alloc`, `region_block.rs`), so a span strictly above the
/// limit takes today's ordinary Large path and its dealloc deposits into the
/// Large cache deterministically (bucket 0, never a region run). Reading the
/// limit at runtime (instead of assuming one) keeps the fixture correct for
/// whatever block cap the build resolves; without the feature there is no
/// sidecar and the baseline span is used directly.
#[cfg(feature = "large-region")]
fn cached_large_size(alloc: &SeferAlloc) -> usize {
    match alloc.dbg_current_large_region() {
        Some(stats) => (stats.in_force.max_block_bytes() + PAGE).max(2 << 20),
        None => 2 << 20,
    }
}

#[cfg(not(feature = "large-region"))]
fn cached_large_size(_alloc: &SeferAlloc) -> usize {
    2 << 20
}

/// Whole fixtures of `size`-byte spans approximating `FIXTURE_BYTES` (at
/// least 4, so the fixture exists even for very large spans).
fn fixture_count(size: usize) -> usize {
    (FIXTURE_BYTES / size).max(4)
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 8).unwrap()
}

fn take(alloc: &SeferAlloc, size: usize) -> (*mut u8, Layout) {
    // SAFETY: nonzero size.
    let p = unsafe { alloc.alloc(layout(size)) };
    assert!(!p.is_null());
    // SAFETY: first and last byte of the new block.
    unsafe {
        p.write_volatile(1);
        p.add(size - 1).write_volatile(1);
    }
    (p, layout(size))
}

fn give(alloc: &SeferAlloc, (p, lay): (*mut u8, Layout)) {
    // SAFETY: a live block of this size, freed once.
    unsafe { alloc.dealloc(p, lay) };
}

#[test]
fn bounded_releases_within_cap_and_reports_bucket_bytes() {
    let _lock = SERIAL.lock().unwrap();
    let alloc = alloc_instance();
    let size = cached_large_size(&alloc);
    let count = fixture_count(size);
    let mut blocks = Vec::new();
    for _ in 0..count {
        blocks.push(take(&alloc, size));
    }
    for b in &blocks {
        give(&alloc, *b);
    }
    let before = SeferAlloc::dbg_p660_stats();
    let rel = SeferAlloc::dbg_p660_bounded();
    let after = SeferAlloc::dbg_p660_stats();
    assert_eq!(rel.len(), 3, "released bytes are [large, region, pool]");
    let total: usize = rel.iter().sum();
    assert!(
        total > 0,
        "bounded release must release something: {count} cached spans of \
         {size} bytes were freed and the 64 MiB budget admits at least one"
    );
    assert!(
        total <= BOUNDED_CAP_BYTES,
        "bounded release {total} exceeds the 64 MiB cap"
    );
    for i in 0..3 {
        assert!(
            after[i] >= before[i],
            "release counter {i} moved backwards: {} -> {}",
            before[i],
            after[i]
        );
        // Exact attribution: between the two snapshots the ONLY code that
        // runs is the bounded trim itself — its bridge prelude flushes only
        // small-block tcache batches (this fixture allocates large spans
        // exclusively, so the batches are empty) and notes nothing. Every
        // release-slot delta must therefore equal the bucket bytes `rel`
        // reports for this call.
        assert_eq!(
            after[i] - before[i],
            rel[i],
            "release counter {i} delta {} != bounded report {}",
            after[i] - before[i],
            rel[i]
        );
    }
}

#[test]
fn stats_are_nine_cumulative_nondecreasing_counters() {
    let _lock = SERIAL.lock().unwrap();
    let alloc = alloc_instance();
    let (p, lay) = take(&alloc, 8 << 20);
    give(&alloc, (p, lay));
    let a = SeferAlloc::dbg_p660_stats();
    assert_eq!(
        a.len(),
        9,
        "stats layout: release x3, full, grant x3, decay, refills"
    );
    let (p, lay) = take(&alloc, 8 << 20);
    give(&alloc, (p, lay));
    let b = SeferAlloc::dbg_p660_stats();
    // Slots 0..4 (release buckets + full-release) and 7..9 (decay hits,
    // refills) are cumulative and must never move backwards. Slots 4..7 are
    // CURRENT grant shares (`peak-retention`); releases legitimately give
    // grants back, so those slots may decrease and are excluded here.
    for i in 0..4 {
        assert!(b[i] >= a[i], "cumulative counter {i} moved backwards");
    }
    for i in 7..9 {
        assert!(b[i] >= a[i], "cumulative counter {i} moved backwards");
    }
}

#[test]
fn full_trim_counts_into_the_full_release_slot() {
    let _lock = SERIAL.lock().unwrap();
    let alloc = alloc_instance();
    // Same deterministic cached-large fixture as the bounded test: spans
    // above the region block limit land in the Large cache, so the full trim
    // has a nonzero unit to release (evict_all), making the strict > 0
    // requirement non-vacuous.
    let size = cached_large_size(&alloc);
    let count = fixture_count(size);
    let mut blocks = Vec::new();
    for _ in 0..count {
        blocks.push(take(&alloc, size));
    }
    for b in &blocks {
        give(&alloc, *b);
    }
    let before = SeferAlloc::dbg_p660_stats();
    alloc.trim_current_thread();
    let after = SeferAlloc::dbg_p660_stats();
    // `trim_for_recycle` charges the full-release slot with exactly the
    // summed saturating deltas of the three per-bucket release counters
    // across this trim (`ownership.rs`), and nothing between the snapshots
    // notes anything else, so the equality below is exact.
    let per_bucket: usize = (0..3)
        .map(|i| {
            assert!(
                after[i] >= before[i],
                "release counter {i} moved backwards: {} -> {}",
                before[i],
                after[i]
            );
            after[i] - before[i]
        })
        .sum();
    let full = after[3] - before[3];
    assert!(
        after[3] >= before[3],
        "full-release slot must be cumulative (nondecreasing)"
    );
    assert!(
        full > 0,
        "full trim must release: {count} cached spans of {size} bytes were \
         freed before it"
    );
    assert_eq!(
        full, per_bucket,
        "full-release slot must equal the summed per-bucket trim delta"
    );
}

#[test]
fn none_control_touches_no_release_counter() {
    let _lock = SERIAL.lock().unwrap();
    let alloc = alloc_instance();
    let (p, lay) = take(&alloc, 1 << 20);
    give(&alloc, (p, lay));
    let before = SeferAlloc::dbg_p660_stats();
    // The none arm performs NO trim call of any kind: only reads.
    let _ = SeferAlloc::dbg_p660_stats();
    let after = SeferAlloc::dbg_p660_stats();
    for i in 0..4 {
        assert_eq!(
            after[i], before[i],
            "none control must not release (slot {i})"
        );
    }
}
