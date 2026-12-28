//! Task #698: `aligned-medium-classes` adds medium classes for alignments
//! above 16 on Windows and matches feature-off elsewhere. CI runs this target.

#![cfg(all(
    feature = "aligned-medium-classes",
    not(feature = "medium-classes"),
    feature = "alloc-global",
    feature = "alloc-decommit",
    feature = "internals"
))]

use std::alloc::{GlobalAlloc, Layout};
use std::collections::HashSet;

use sefer_alloc::{AllocCore, CachedPayloadDecommit, SeferAlloc, SegmentLayout};

const KIB: usize = 1024;
const SEGMENT: usize = 4 * 1024 * KIB;
/// Classes of a build without medium classes.
const BASE_CLASSES: usize = 49;
/// Kind byte of a Large segment header.
const KIND_LARGE: u8 = 2;

static ALLOC: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

fn layout(size: usize, align: usize) -> Layout {
    Layout::from_size_align(size, align).unwrap()
}

#[test]
fn small_align_selection_equals_a_build_without_medium_classes() {
    assert_eq!(
        SegmentLayout::SIZE_CLASS_TABLE.len(),
        if cfg!(target_os = "windows") {
            BASE_CLASSES + 6
        } else {
            BASE_CLASSES
        }
    );
    let base = &SegmentLayout::SIZE_CLASS_TABLE[..BASE_CLASSES];
    let top = base[BASE_CLASSES - 1];
    assert!(top < 256 * KIB);
    for align in [1usize, 2, 4, 8, 16] {
        let mut class = 0;
        for size in 1..=1024 * KIB + 64 {
            while class < BASE_CLASSES && base[class] < size.max(align) {
                class += 1;
            }
            let want = (class < BASE_CLASSES).then_some(class);
            assert_eq!(
                SegmentLayout::class_for(size, align),
                want,
                "size={size} align={align}"
            );
        }
        for size in [top, top + 1, 256 * KIB, 1024 * KIB] {
            assert_eq!(
                SegmentLayout::try_class_for(size, align).unwrap(),
                SegmentLayout::class_for(size, align),
                "size={size} align={align}"
            );
        }
    }
}

#[cfg(target_os = "windows")]
#[test]
fn over_aligned_medium_sizes_get_a_medium_class() {
    let table = SegmentLayout::SIZE_CLASS_TABLE;
    let mut align = 32;
    while align <= 64 * KIB {
        for size in [256 * KIB, 300 * KIB, 512 * KIB, 1024 * KIB] {
            let class = SegmentLayout::class_for(size, align)
                .unwrap_or_else(|| panic!("size={size} align={align} is Large"));
            assert!(class >= BASE_CLASSES);
            assert!(table[class] >= size);
            assert_eq!(table[class] % align, 0);
            assert_eq!(
                SegmentLayout::try_class_for(size, align).unwrap(),
                Some(class)
            );
        }
        align *= 2;
    }
}

/// 64 blocks of 256 KiB: the distinct segments and Large-kind blocks among them.
/// Nothing is written, so no dense-write gate opens.
fn segments_of_64_blocks(align: usize) -> (usize, usize) {
    let mut core = AllocCore::new(CachedPayloadDecommit::Keep).expect("AllocCore::new");
    let l = layout(256 * KIB, align);
    let blocks: Vec<*mut u8> = (0..64).map(|_| core.alloc(l)).collect();
    let mut segments = HashSet::new();
    let mut large = 0;
    for &p in &blocks {
        assert!(!p.is_null());
        assert_eq!(p.addr() % align, 0);
        segments.insert(p.addr() & !(SEGMENT - 1));
        large += usize::from(core.dbg_kind_byte_of(p) == KIND_LARGE);
    }
    for p in blocks {
        // SAFETY: allocated above with `l`, freed once.
        unsafe { core.dealloc(p, l) };
    }
    (segments.len(), large)
}

#[test]
fn over_aligned_blocks_share_segments_and_small_align_blocks_stay_large() {
    let (segments, large) = segments_of_64_blocks(64 * KIB);
    #[cfg(target_os = "windows")]
    {
        assert_eq!(large, 0);
        assert!(segments <= 8, "{segments} segments");
    }
    #[cfg(not(target_os = "windows"))]
    assert_eq!((segments, large), (64, 64));

    let (segments, large) = segments_of_64_blocks(8);
    assert_eq!(large, 64);
    assert_eq!(segments, 64);
}

fn fill(p: *mut u8, len: usize, seed: u8) {
    for i in (0..len).step_by(509).chain([len - 1]) {
        // SAFETY: `i < len`, and the caller owns `len` bytes at `p`.
        unsafe { p.add(i).write(seed.wrapping_add(i as u8)) };
    }
}

fn check(p: *const u8, filled: usize, len: usize, seed: u8) {
    for i in (0..filled).step_by(509).chain([filled - 1]) {
        if i < len {
            // SAFETY: `i < len` initialised bytes of a live block.
            let got = unsafe { p.add(i).read() };
            assert_eq!(got, seed.wrapping_add(i as u8), "offset {i}");
        }
    }
}

/// Sizes on both sides of the base top and of `SMALL_MAX`, growing and shrinking.
const CHAIN: [usize; 10] = [
    100,
    200 * KIB,
    256 * KIB,
    300 * KIB,
    600 * KIB,
    2048 * KIB,
    512 * KIB,
    256 * KIB,
    200 * KIB,
    64,
];

#[test]
fn realloc_round_trips_across_the_boundary() {
    for align in [8usize, 16, 32, 64 * KIB] {
        let mut size = CHAIN[0];
        // SAFETY: non-zero size.
        let mut p = unsafe { ALLOC.alloc(layout(size, align)) };
        assert!(!p.is_null());
        for (step, &next) in CHAIN.iter().enumerate().skip(1) {
            fill(p, size, step as u8);
            // SAFETY: `p` is live with this layout; `next` is non-zero.
            p = unsafe { ALLOC.realloc(p, layout(size, align), next) };
            assert!(!p.is_null());
            assert_eq!(p.addr() % align, 0, "align={align} size={next}");
            check(p, size, next, step as u8);
            size = next;
        }
        // SAFETY: the live block of the last step.
        unsafe { ALLOC.dealloc(p, layout(size, align)) };
    }
}

#[test]
fn zeroed_blocks_are_zero_after_reuse() {
    for align in [8usize, 64 * KIB] {
        let l = layout(300 * KIB, align);
        for _ in 0..3 {
            // SAFETY: non-zero size; freed once below with the same layout.
            unsafe {
                let p = ALLOC.alloc_zeroed(l);
                assert!(!p.is_null());
                assert!(std::slice::from_raw_parts(p, l.size())
                    .iter()
                    .all(|&b| b == 0));
                p.write_bytes(0xA5, l.size());
                ALLOC.dealloc(p, l);
            }
        }
    }
}

#[test]
fn cross_thread_free_and_realloc() {
    for align in [8usize, 64 * KIB] {
        for size in [200 * KIB, 256 * KIB, 600 * KIB] {
            let l = layout(size, align);
            for round in 0..4u8 {
                let blocks: Vec<usize> = (0..12u8)
                    .map(|i| {
                        // SAFETY: non-zero size.
                        let p = unsafe { ALLOC.alloc(l) };
                        assert!(!p.is_null());
                        fill(p, size, round ^ i);
                        p.expose_provenance()
                    })
                    .collect();
                std::thread::spawn(move || {
                    for (i, addr) in blocks.into_iter().enumerate() {
                        let p = std::ptr::with_exposed_provenance_mut::<u8>(addr);
                        check(p, size, size, round ^ i as u8);
                        if i % 2 == 0 {
                            // SAFETY: live block of layout `l`, freed once.
                            unsafe { ALLOC.dealloc(p, l) };
                        } else {
                            let next = if i % 4 == 1 { 2048 * KIB } else { 100 };
                            // SAFETY: live block of layout `l`; non-zero size.
                            let q = unsafe { ALLOC.realloc(p, l, next) };
                            assert!(!q.is_null());
                            assert_eq!(q.addr() % align, 0);
                            check(q, size, next, round ^ i as u8);
                            // SAFETY: the block `realloc` returned.
                            unsafe { ALLOC.dealloc(q, layout(next, align)) };
                        }
                    }
                })
                .join()
                .unwrap();
            }
        }
    }
}

#[cfg(feature = "batch-api")]
#[test]
fn batch_round_trips_in_both_alignments() {
    for align in [8usize, 64 * KIB] {
        let l = layout(256 * KIB, align);
        for _ in 0..3 {
            let mut blocks = [std::ptr::null_mut::<u8>(); 20];
            // SAFETY: non-zero size.
            let got = unsafe { ALLOC.alloc_batch(l, &mut blocks) };
            assert_eq!(got, blocks.len());
            let distinct: HashSet<usize> = blocks.iter().map(|p| p.addr()).collect();
            assert_eq!(distinct.len(), blocks.len());
            for (i, &p) in blocks.iter().enumerate() {
                assert_eq!(p.addr() % align, 0);
                fill(p, l.size(), i as u8);
            }
            for (i, &p) in blocks.iter().enumerate() {
                check(p, l.size(), l.size(), i as u8);
            }
            // SAFETY: live blocks of layout `l`, each freed once.
            unsafe { ALLOC.dealloc_batch(l, &blocks) };
        }
    }
}
