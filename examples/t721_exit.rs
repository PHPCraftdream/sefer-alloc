//! T721: what the owner pays after the calls that T706, T714 and T715 time.
//! usage: t721_exit <segments> <calls> <early|late|idle>
//! Rules: docs/perf/T721_PREREG.md. Prints one JSON line.

#[cfg(all(feature = "production-fast", not(feature = "numa-aware")))]
#[path = "t706/system_array.rs"]
mod system_array;

#[cfg(all(feature = "production-fast", not(feature = "numa-aware")))]
mod probe {
    use super::system_array::SystemArray;
    use std::alloc::{GlobalAlloc, Layout};
    use std::sync::mpsc::sync_channel;
    use std::time::{Duration, Instant};

    #[global_allocator]
    static GLOBAL: sefer_alloc::SeferAlloc =
        sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);

    const SEGMENT: usize = 4 << 20;
    /// Freed by the other thread.
    const BLOCK: usize = 64;
    /// Requested by the owner afterwards: another class, so nothing is reused.
    const CALL: usize = 128;

    fn layout(size: usize) -> Layout {
        Layout::from_size_align(size, 16).unwrap()
    }

    /// Records reclaimed from other threads' frees so far; diagnostic builds only.
    fn reclaimed() -> Option<u64> {
        #[cfg(all(feature = "internals", feature = "bench-internals"))]
        {
            Some(sefer_alloc::AllocCore::dbg_ingress_records_reclaimed())
        }
        #[cfg(not(all(feature = "internals", feature = "bench-internals")))]
        {
            None
        }
    }

    fn rss() -> u64 {
        proc_memstat::try_snapshot().expect("snapshot").rss
    }

    /// `n` timed calls: (sum, longest), ns. The blocks stay allocated.
    fn calls(n: usize) -> (u64, u64) {
        let (mut sum, mut longest) = (0, 0);
        for _ in 0..n {
            let t = Instant::now();
            // SAFETY: nonzero layout.
            let p = unsafe { GLOBAL.alloc(layout(CALL)) };
            let ns = t.elapsed().as_nanos() as u64;
            assert!(!p.is_null());
            // SAFETY: inside the live block.
            unsafe { p.write_volatile(1) };
            sum += ns;
            longest = longest.max(ns);
        }
        (sum, longest)
    }

    /// Blocks of `segments` whole segments, each written once.
    fn fill(segments: usize, blocks: &mut SystemArray) {
        let (mut base, mut seen) = (0, 0);
        loop {
            // SAFETY: nonzero layout.
            let p = unsafe { GLOBAL.alloc(layout(BLOCK)) };
            assert!(!p.is_null());
            // SAFETY: inside the live block.
            unsafe { p.write_volatile(1) };
            let b = p.expose_provenance() & !(SEGMENT - 1);
            if b != base {
                (base, seen) = (b, seen + 1);
                if seen == segments + 2 {
                    return;
                }
            }
            // The first segment is shared with the thread's own start.
            if seen >= 2 {
                blocks.push(p.addr());
            }
        }
    }

    fn free(blocks: &SystemArray, from: usize, to: usize) -> u64 {
        let t = Instant::now();
        for i in from..to {
            let p = core::ptr::with_exposed_provenance_mut(blocks.get(i));
            // SAFETY: a live block handed over by the owner, freed once.
            unsafe { GLOBAL.dealloc(p, layout(BLOCK)) };
        }
        t.elapsed().as_nanos() as u64
    }

    pub fn main() {
        let a: Vec<String> = std::env::args().collect();
        let (segments, n): (usize, usize) = (a[1].parse().unwrap(), a[2].parse().unwrap());
        let mode = a[3].clone();
        assert!(["early", "late", "idle"].contains(&mode.as_str()));
        let idle = mode == "idle";
        let mut blocks = SystemArray::new((segments + 1) * (SEGMENT / BLOCK));
        let (give, take) = sync_channel(1);
        let (go, wait) = sync_channel::<()>(1);
        let owner = std::thread::spawn(move || {
            fill(segments, &mut blocks);
            give.send(blocks).unwrap();
            wait.recv().unwrap();
            let r0 = reclaimed();
            let w = calls(n);
            let r1 = reclaimed();
            let mut kept = 0;
            if idle {
                std::thread::sleep(Duration::from_millis(300));
                kept = rss();
            }
            (w, r0, r1, kept, Instant::now())
        });
        let blocks = take.recv().unwrap();
        let count = blocks.filled;
        // `late`: half of the blocks come back after the owner is gone.
        let first = if mode == "late" { count / 2 } else { count };
        let free_ns = free(&blocks, 0, first);
        go.send(()).unwrap();
        let ((window, longest), r0, r1, kept, left) = owner.join().unwrap();
        let exit = left.elapsed().as_nanos() as u64;
        let r2 = reclaimed();
        let late_ns = free(&blocks, first, count);
        // The next thread takes over the heap of the first one.
        let next = std::thread::spawn(move || {
            let w = calls(1024);
            (w, Instant::now())
        });
        let ((next_window, next_longest), left) = next.join().unwrap();
        let next_exit = left.elapsed().as_nanos() as u64;
        let r3 = reclaimed();
        let end = rss();
        drop(blocks);
        let d = |b: Option<u64>, a: Option<u64>| match (b, a) {
            (Some(b), Some(a)) => (b - a).to_string(),
            _ => "null".into(),
        };
        println!(
            "{{\"segments\":{segments},\"calls\":{n},\"mode\":\"{mode}\",\"bounded\":{},\"freed\":{first},\"late\":{},\"free_ns\":{free_ns},\"window_ns\":{window},\"longest_ns\":{longest},\"exit_ns\":{exit},\"late_ns\":{late_ns},\"next_window_ns\":{next_window},\"next_longest_ns\":{next_longest},\"next_exit_ns\":{next_exit},\"idle_rss\":{kept},\"end_rss\":{end},\"got_before\":{},\"got_window\":{},\"got_exit\":{},\"got_next\":{}}}",
            cfg!(feature = "bounded-ingress-sweep"),
            count - first,
            r0.map_or("null".into(), |v| v.to_string()),
            d(r1, r0),
            d(r2, r1),
            d(r3, r2),
        );
    }
}

fn main() {
    #[cfg(all(feature = "production-fast", not(feature = "numa-aware")))]
    probe::main();
    #[cfg(not(all(feature = "production-fast", not(feature = "numa-aware"))))]
    eprintln!("t721_exit requires production-fast and does not support numa-aware");
}
