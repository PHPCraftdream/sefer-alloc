//! `small-lane-batch`: a new registry slot's heap leaves the magazine pages it
//! does not write unresident. One test per binary: the slot must be new.

#![cfg(all(
    target_os = "linux",
    not(miri),
    feature = "small-lane-batch",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "hardened")
))]

use sefer_alloc::registry::{bootstrap, HeapRegistry};
use sefer_alloc::{AllocCore, CachedPayloadDecommit};

/// Classes below this have a depot; their headers are written at creation.
const DEPOT_CLASSES: usize = 18;

/// Huge pages of any size handed out unasked would make neighbours resident.
fn huge_pages_always() -> bool {
    let root = std::path::Path::new("/sys/kernel/mm/transparent_hugepage");
    let always =
        |p: std::path::PathBuf| std::fs::read_to_string(p).is_ok_and(|s| s.contains("[always]"));
    let sized = std::fs::read_dir(root).into_iter().flatten().flatten();
    always(root.join("enabled")) || sized.into_iter().any(|e| always(e.path().join("enabled")))
}

/// Rejects: a heap creation that writes the empty magazines (by value or class
/// by class), or a depot binding that writes every class.
#[test]
fn creation_touches_no_page_of_the_classes_without_a_depot() {
    if huge_pages_always() {
        eprintln!("skipped: transparent huge pages are `always`");
        return;
    }
    let _ = bootstrap::ensure();
    let mut lease = HeapRegistry::dbg_claim_lease(CachedPayloadDecommit::Keep).expect("claim");
    assert_eq!(lease.slot_index(), 0, "the first claim takes a new slot");
    let heap = lease.core();
    let page = aligned_vmem::page_size();
    let resident = |from: usize, to: usize| {
        let start = heap.dbg_tcache_class_addr(from).next_multiple_of(page);
        let end = heap.dbg_tcache_class_addr(to) & !(page - 1);
        aligned_vmem::resident_pages(start, end - start).expect("mapped range")
    };
    let (written, _) = resident(0, DEPOT_CLASSES);
    assert!(written > 0, "control: the written headers are resident");
    let (untouched, pages) = resident(DEPOT_CLASSES, AllocCore::dbg_small_class_count() - 1);
    assert!(pages > 0);
    assert_eq!(untouched, 0, "of {pages} pages");
}
