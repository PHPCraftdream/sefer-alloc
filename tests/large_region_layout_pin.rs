//! `large-region`, part of `production-fast`, moves no field of `AllocCore` or
//! `HeapCore`: the offsets were pinned before it joined. `cargo check --tests`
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
        all(feature = "aligned-medium-classes", target_os = "windows"),
        feature = "large-cache-idle-release",
        feature = "large-reserved-capacity",
        feature = "exact-span-large",
        feature = "alloc-stats",
        feature = "experimental",
        feature = "pinning",
        feature = "batch-api",
        feature = "virgin-zero-skip",
        feature = "bounded-ingress-sweep"
    ))
))]

use sefer_alloc::alloc_core::AllocCore;
use sefer_alloc::registry::HeapCore;

// Pinned again for P669: the decay counter became `u8` + `u8` + `u16`.
// Task #669: the `bench-internals` Large-notification counter joined `AllocCore`.
const CORE: [usize; 28] = [
    0, 840, 1392, 848, 1232, 1240, 608, 1248, 1256, 624, 656, 1499, 1264, 1272, 1280, 1288, 1384,
    1388, 1492, 1494, 1496, 1296, 672, 1304, 784, 1501, 728, 1552,
];
// Pinned again for P674: the magazine depths moved into one array.
// P682: the magazine heads array, 400 bytes.
// Task #660: the `bench-internals` release counters joined `AllocCore`.
const HEAP: [usize; 9] = [0, 1552, 1568, 1576, 52496, 52516, 52504, 52512, 52520];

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
