//! T724: what the reserve of `large-realloc-growth-room` does to later dense
//! blocks and to the address space. Rules: docs/perf/T724_PREREG.md.
//! usage: t724_room <dense|stopped>. Prints one JSON line. Linux.
use std::hint::black_box;
use std::time::Instant;

#[global_allocator]
static GLOBAL: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

const MIB: usize = 1 << 20;

/// (virtual size, resident size), bytes, and the number of mappings.
fn memory() -> (u64, u64, usize) {
    let m = proc_memstat::try_snapshot().expect("snapshot");
    let maps = std::fs::read_to_string("/proc/self/maps").map_or(0, |s| s.lines().count());
    (m.virtual_size.unwrap_or(0), m.rss, maps)
}

/// A buffer grown by doubling from 64 B; `full` writes every new byte.
fn grown(size: usize, full: bool) -> Vec<u8> {
    let mut v: Vec<u8> = Vec::with_capacity(64);
    v.resize(64, 1);
    while v.capacity() < size {
        let next = 2 * v.capacity();
        v.reserve_exact(next - v.len());
        assert_eq!(v.capacity(), next);
        if full {
            v.resize(v.capacity(), 1);
        } else {
            // One byte at the end, as the `realloc_x2` load does; the length
            // stays, so nothing unwritten is ever read.
            v.spare_capacity_mut().last_mut().expect("room").write(1);
        }
    }
    black_box(v)
}

fn main() {
    let mode = std::env::args().nth(1).expect("mode");
    let (chain, dense, before, after);
    if mode == "dense" {
        before = memory();
        let t = Instant::now();
        for _ in 0..4 {
            drop(grown(16 * MIB, true));
        }
        chain = t.elapsed().as_nanos() as u64;
        let t = Instant::now();
        for _ in 0..40 {
            let blocks: Vec<Vec<u8>> = (0..8).map(|i| vec![i as u8 + 1; 3 * MIB]).collect();
            drop(black_box(blocks));
        }
        dense = t.elapsed().as_nanos() as u64;
        after = memory();
    } else {
        assert_eq!(mode, "stopped");
        before = memory();
        let t = Instant::now();
        let kept: Vec<Vec<u8>> = (0..512).map(|_| grown(2 * MIB, false)).collect();
        chain = t.elapsed().as_nanos() as u64;
        dense = 0;
        after = memory();
        drop(black_box(kept));
    }
    println!(
        "{{\"mode\":\"{mode}\",\"room\":{},\"chain_ns\":{chain},\"dense_ns\":{dense},\"va\":{},\"rss\":{},\"maps\":{}}}",
        cfg!(feature = "large-realloc-growth-room"),
        after.0 - before.0,
        after.1,
        after.2
    );
}
