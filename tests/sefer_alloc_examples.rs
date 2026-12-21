//! Runnable versions of the `SeferAlloc` doc-comment examples (task T1b).
//!
//! Each test here is the real, executed counterpart of a snippet that used to
//! live as a `no_run` doctest in `src/lib.rs` / `src/global/sefer_alloc.rs`.
//! The crate now has zero compiled doctests (see `CLAUDE.md` "No doctests"):
//! the doc comments carry non-executed `text` illustrations and point readers
//! here (or to the feature-specific test files) for the runnable form.
//!
//! This file holds the front-page examples — the simple
//! `SeferAlloc::new(CachedPayloadDecommit::Keep)` global install and the
//! `stats()` monitoring snapshot. The `with_config`
//! install example lives in `tests/sefer_alloc_with_config.rs`; the
//! `Region` example is covered by `tests/region_invariants.rs`.

#![cfg(feature = "alloc-global")]

use sefer_alloc::SeferAlloc;

// Simple-form installation — mirrors the `SeferAlloc` type-level doc example:
//     #[global_allocator]
//     static GLOBAL: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);
//
// Each file in `tests/` is its own binary, so installing the global allocator
// here is isolated from the rest of the suite.
#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

fn report() {
    let stats = GLOBAL.stats();
    println!(
        "segments live ~= {}, tcache hits = {}, dropped/unroutable frees = {}",
        stats
            .segments_reserved_total
            .saturating_sub(stats.segments_released_total),
        stats.tcache_hits,
        stats.foreign_or_unroutable_frees,
    );
}

#[test]
fn stats_doc_example_matches_runnable_form() {
    let doc = include_str!("../src/global/sefer_alloc/diag.rs").replace("\r\n", "\n");
    let source = include_str!("sefer_alloc_examples.rs").replace("\r\n", "\n");
    assert!(doc.contains(
        "    /// static GLOBAL: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);"
    ));
    let doc_tail = doc
        .split_once("    /// fn report() {")
        .expect("stats doc example has report")
        .1;
    let doc_end = doc_tail.find("\n    /// }").expect("stats doc report ends");
    let doc_fn = format!(
        "fn report() {{\n{}\n}}",
        doc_tail[..doc_end]
            .lines()
            .skip(1)
            .map(|line| line.strip_prefix("    /// ").expect("doc example line"))
            .collect::<Vec<_>>()
            .join("\n")
    );
    let source_tail = source
        .split_once("fn report() {")
        .expect("runnable form has report")
        .1;
    let source_end = source_tail.find("\n}").expect("runnable report ends");
    let source_fn = format!("fn report() {{{}\n}}", &source_tail[..source_end]);
    assert_eq!(doc_fn, source_fn);
}

/// Allocations routed through the freshly installed global allocator succeed
/// and round-trip correctly (the `SeferAlloc::new(CachedPayloadDecommit::Keep)` install example).
#[test]
fn new_global_allocator_serves_allocs() {
    let b = Box::new(0xABCD_u64);
    assert_eq!(*b, 0xABCD);

    let mut v: Vec<u8> = Vec::with_capacity(1024);
    v.resize(1024, 0x5A);
    assert_eq!(v.len(), 1024);
    assert_eq!(v[0], 0x5A);
    assert_eq!(v[1023], 0x5A);
}

/// `stats()` returns a readable snapshot: the `segments_live` derivation and
/// the cache / cross-thread counters are all accessible, and the live-count
/// derivation is sound (`reserved >= released`). This is the executed form of
/// the `stats()` / process-wide monitoring doc examples.
#[test]
fn stats_snapshot_fields_are_readable() {
    report();
    // Touch the allocator so its counters are non-trivial.
    let mut v: Vec<u8> = Vec::with_capacity(256);
    v.resize(256, 0x11);
    drop(v);

    let stats = GLOBAL.stats();

    // The doc example's `segments_live` derivation — must not underflow and
    // must respect reserved >= released (a sound allocator never releases more
    // segments than it has reserved).
    let segments_live = stats
        .segments_reserved_total
        .saturating_sub(stats.segments_released_total);
    let _ = segments_live;
    assert!(
        stats.segments_reserved_total >= stats.segments_released_total,
        "reserved ({}) must be >= released ({})",
        stats.segments_reserved_total,
        stats.segments_released_total
    );

    // Process-wide monitoring contract: these fields exist and are readable
    // regardless of which feature flags populated them.
    let _ = stats.tcache_hits;
}
