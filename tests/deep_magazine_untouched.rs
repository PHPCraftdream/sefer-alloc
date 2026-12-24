//! `small-lane-batch`: a new registry slot's heap leaves the pages of its empty
//! magazines unresident. One test per binary: the slot must be new.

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

/// Huge pages of any size handed out unasked would make neighbours resident.
fn huge_pages_always() -> bool {
    let root = std::path::Path::new("/sys/kernel/mm/transparent_hugepage");
    let always =
        |p: std::path::PathBuf| std::fs::read_to_string(p).is_ok_and(|s| s.contains("[always]"));
    let sized = std::fs::read_dir(root).into_iter().flatten().flatten();
    always(root.join("enabled")) || sized.into_iter().any(|e| always(e.path().join("enabled")))
}

/// Rejects: a heap creation or a depot binding that writes the empty magazines
/// (by value or class by class).
#[test]
fn creation_touches_no_page_of_the_magazine_slots() {
    if huge_pages_always() {
        eprintln!("skipped: transparent huge pages are `always`");
        return;
    }
    let _ = bootstrap::ensure();
    let mut lease = HeapRegistry::dbg_claim_lease(CachedPayloadDecommit::Keep).expect("claim");
    assert_eq!(lease.slot_index(), 0, "the first claim takes a new slot");
    let heap = lease.core();
    let page = aligned_vmem::page_size();
    let start = heap.dbg_tcache_class_addr(0).next_multiple_of(page);
    let end = heap.dbg_tcache_class_addr(AllocCore::dbg_small_class_count() - 1) & !(page - 1);
    let resident = || aligned_vmem::resident_pages(start, end - start).expect("mapped range");
    let (untouched, pages) = resident();
    assert!(pages > 0);
    assert_eq!(untouched, 0, "of {pages} pages");
    // Control: the first refill of a class whose slots lie in the range is seen.
    let layout = core::alloc::Layout::from_size_align(1024, 16).unwrap();
    assert!(!heap.alloc(layout).is_null());
    assert!(resident().0 > 0, "control: written slots are resident");
}
