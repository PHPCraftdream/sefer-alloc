//! T723: an allocate and free pair at alignment 16 against a larger one, equal
//! size and equal size class. Only the route of the free differs.
//! usage: t723_align_free ir <case|size> <align> <pairs>  (for callgrind)
//!        t723_align_free time                       (one JSON line per sample)
#[cfg(feature = "production")]
mod probe {
    use sefer_alloc::{CachedPayloadDecommit, SeferAlloc, SegmentLayout};
    use std::alloc::{GlobalAlloc, Layout};
    use std::hint::black_box;
    use std::time::Instant;

    static A: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);
    /// (name, size, larger alignment, live blocks).
    const CASES: [(&str, usize, usize, usize); 6] = [
        ("64_a64_live1", 64, 64, 1),
        ("64_a64_live64", 64, 64, 64),
        ("256_a256_live64", 256, 256, 64),
        ("1024_a64_live64", 1024, 64, 64),
        ("4096_a4096_live1", 4096, 4096, 1),
        ("4096_a4096_live64", 4096, 4096, 64),
    ];

    /// Replaces the oldest of `ring.len()` live blocks, `pairs` times.
    #[inline(never)]
    fn pairs(ring: &mut [*mut u8], l: Layout, pairs: usize) {
        let mut i = 0;
        for _ in 0..pairs {
            // SAFETY: nonzero layout; every slot holds a live block of `l`.
            unsafe {
                A.dealloc(black_box(ring[i]), black_box(l));
                let p = A.alloc(black_box(l));
                assert!(!p.is_null());
                p.write(1);
                ring[i] = p;
            }
            i += 1;
            if i == ring.len() {
                i = 0;
            }
        }
    }

    fn ring(l: Layout, live: usize) -> Vec<*mut u8> {
        // SAFETY: nonzero layout.
        let mut r: Vec<_> = (0..live).map(|_| unsafe { A.alloc(l) }).collect();
        assert!(r.iter().all(|p| !p.is_null()));
        pairs(&mut r, l, 4096);
        r
    }

    fn drop_ring(r: Vec<*mut u8>, l: Layout) {
        for p in r {
            // SAFETY: live block of `l`, freed once.
            unsafe { A.dealloc(p, l) };
        }
    }

    pub fn main() {
        let args: Vec<String> = std::env::args().collect();
        for (name, size, align, _) in CASES {
            assert_eq!(
                SegmentLayout::class_for(size, 16),
                SegmentLayout::class_for(size, align),
                "{name}: classes differ"
            );
            assert!(SegmentLayout::class_for(size, align).is_some());
        }
        if args[1] == "ir" {
            // A number is a size of its own, with 64 live blocks.
            let case = CASES.iter().find(|c| c.0 == args[2]);
            let (size, live) = case.map_or_else(
                || (args[2].parse().expect("case or size"), 64),
                |c| (c.1, c.3),
            );
            let l = Layout::from_size_align(size, args[3].parse().unwrap()).unwrap();
            let mut r = ring(l, live);
            pairs(&mut r, l, args[4].parse().unwrap());
            drop_ring(r, l);
            return;
        }
        const N: usize = 200_000;
        for (name, size, align, live) in CASES {
            let ls = [16, 16, align].map(|a| Layout::from_size_align(size, a).unwrap());
            for round in 0..60 {
                let mut ns = [0f64; 3];
                for k in 0..3 {
                    let arm = (k + round) % 3;
                    let mut r = ring(ls[arm], live);
                    let t = Instant::now();
                    pairs(&mut r, ls[arm], N);
                    ns[arm] = t.elapsed().as_nanos() as f64 / N as f64;
                    drop_ring(r, ls[arm]);
                }
                println!(
                "{{\"case\":\"{name}\",\"round\":{round},\"base\":{:.4},\"again\":{:.4},\"aligned\":{:.4}}}",
                ns[0], ns[1], ns[2]
            );
            }
        }
    }
}

fn main() {
    #[cfg(feature = "production")]
    probe::main();
    #[cfg(not(feature = "production"))]
    eprintln!("t723_align_free requires production");
}
