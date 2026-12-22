//! Production-feature SeferAlloc versus mimalloc Callgrind cells.
//!
//! Unlike `perf_gate_iai`, this target uses no diagnostic registry APIs or
//! measurement hooks: its required feature is the shipped `production` bundle.
//! Each benchmark performs the same cold 256 × 16-byte allocate/free cycle
//! through the two allocators. Linux-only; the non-Linux harness is empty.

#[cfg(not(target_os = "linux"))]
fn main() {}

#[cfg(target_os = "linux")]
mod gate {
    use iai_callgrind::{library_benchmark, library_benchmark_group, main};
    use mimalloc::MiMalloc;
    use sefer_alloc::SeferAlloc;
    use std::alloc::{GlobalAlloc, Layout};
    use std::hint::black_box;

    const COUNT: usize = 256;
    const LAYOUT: Layout = match Layout::from_size_align(16, 8) {
        Ok(layout) => layout,
        Err(_) => panic!("valid fixed layout"),
    };

    #[inline(never)]
    fn alloc_free<A: GlobalAlloc>(allocator: &A) {
        let mut blocks = [std::ptr::null_mut(); COUNT];
        for block in &mut blocks {
            // SAFETY: LAYOUT is nonzero and valid; each returned allocation
            // is retained until the matching deallocation below.
            *block = unsafe { allocator.alloc(LAYOUT) };
            assert!(!block.is_null(), "allocator returned null");
        }
        black_box(&blocks);
        for block in blocks {
            // SAFETY: each pointer was returned above and is freed once with
            // the exact same layout.
            unsafe { allocator.dealloc(block, LAYOUT) };
        }
    }

    #[library_benchmark]
    fn sefer_cold_alloc_free_256x16b() {
        alloc_free(&SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep));
    }

    #[library_benchmark]
    fn mimalloc_cold_alloc_free_256x16b() {
        alloc_free(&MiMalloc);
    }

    library_benchmark_group!(name = production_allocator_comparison; benchmarks =
        sefer_cold_alloc_free_256x16b,
        mimalloc_cold_alloc_free_256x16b,
    );
    main!(library_benchmark_groups = production_allocator_comparison);
    pub fn run() {
        main();
    }
}

#[cfg(target_os = "linux")]
fn main() {
    gate::run();
}
