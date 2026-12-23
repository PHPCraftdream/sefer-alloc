//! `large-region` moves no field of `AllocCore` or `HeapCore`: the pinned
//! offsets are the same with and without the feature. `cargo check --tests`
//! enforces them. Rejects: any region field that changes the size or the order
//! of the core (an added field, or the handle losing the size, alignment or
//! place of the token it replaces).

// One exact layout: features that add or resize fields have other offsets.
#![cfg(all(
    target_arch = "x86_64",
    feature = "production-fast",
    feature = "internals",
    feature = "bench-internals",
    not(any(
        feature = "numa-aware",
        feature = "hardened",
        feature = "medium-classes",
        feature = "large-cache-idle-release",
        feature = "large-dense-levers",
        feature = "large-reserved-capacity",
        feature = "exact-span-large",
        feature = "alloc-stats",
        feature = "carve-first",
        feature = "experimental",
        feature = "pinning",
        feature = "batch-api"
    ))
))]

use sefer_alloc::alloc_core::AllocCore;
use sefer_alloc::registry::HeapCore;

const CORE: [usize; 28] = [
    0, 840, 1332, 848, 1232, 1240, 608, 1248, 1256, 624, 656, 1320, 1264, 1272, 1280, 1288, 1324,
    1328, 1430, 1432, 1434, 1296, 672, 1304, 784, 1436, 728, 1488,
];
/// `deep-magazine`: 64 more slots in each of the 49 classes before these fields.
const DEEP: usize = if cfg!(feature = "deep-magazine") {
    49 * 512
} else {
    0
};
const HEAP: [usize; 9] = [
    0,
    1488,
    1504,
    1512,
    26992 + DEEP,
    27012 + DEEP,
    27000 + DEEP,
    27008 + DEEP,
    27016 + DEEP,
];

const fn same(a: &[usize], b: &[usize]) -> bool {
    let mut i = 0;
    while i < a.len() {
        if a[i] != b[i] {
            return false;
        }
        i += 1;
    }
    a.len() == b.len()
}

const _: () = assert!(same(&AllocCore::DBG_LAYOUT, &CORE), "AllocCore moved");
const _: () = assert!(same(&HeapCore::DBG_LAYOUT, &HEAP), "HeapCore moved");

#[test]
fn layout_is_pinned() {
    assert_eq!(AllocCore::DBG_LAYOUT, CORE);
    assert_eq!(HeapCore::DBG_LAYOUT, HEAP);
}
