//! P675 (task #618): the G1 workloads in several independent threads, and the
//! memory that idle threads keep.
//!
//! `p675_mt_g1 wild|phase|large_dense <threads>`: every thread runs the workload
//! of `g1_wild_judge` with its own seed and its own blocks; reported is the wall
//! time of all threads together. `large_dense` holds 1 GiB over all threads.
//! `p675_mt_g1 idle <threads>`: every thread takes and frees 200 MiB of mixed
//! blocks and then only takes and frees one small block every 10 ms for 5 s;
//! reported is the resident size before and after that pause.
//! `--cfg rp2_mimalloc` builds the mimalloc arm.

use std::alloc::{GlobalAlloc, Layout};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Barrier;
use std::time::{Duration, Instant};

#[cfg(not(rp2_mimalloc))]
#[global_allocator]
static ALLOC: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
#[cfg(rp2_mimalloc)]
#[global_allocator]
static ALLOC: mimalloc::MiMalloc = mimalloc::MiMalloc;

const PAGE: usize = 4096;

struct Rng(u64);

impl Rng {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 >> 12;
        self.0 ^= self.0 << 25;
        self.0 ^= self.0 >> 27;
        self.0.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }
    fn below(&mut self, n: usize) -> usize {
        (((self.next() >> 32) * n as u64) >> 32) as usize
    }
    fn log_size(&mut self, lo: usize, hi: usize) -> usize {
        let (a, b) = ((lo as f64).ln(), (hi as f64).ln());
        let u = (self.next() >> 11) as f64 / (1u64 << 53) as f64;
        ((a + (b - a) * u).exp() as usize).clamp(lo, hi)
    }
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 8).unwrap()
}

/// A live block; address 0 is an empty place.
type Block = (usize, usize);

fn take(size: usize) -> Block {
    // SAFETY: nonzero size.
    let p = unsafe { ALLOC.alloc(layout(size)) };
    assert!(!p.is_null());
    // SAFETY: first and last byte of the new block.
    unsafe {
        p.write_volatile(1);
        p.add(size - 1).write_volatile(1);
    }
    (p.expose_provenance(), size)
}

fn give(b: Block) {
    let p = core::ptr::with_exposed_provenance_mut::<u8>(b.0);
    // SAFETY: a live block of this size, freed once.
    unsafe {
        let _ = p.read_volatile();
        ALLOC.dealloc(p, layout(b.1));
    }
}

fn resize(b: Block, size: usize) -> Block {
    let p = core::ptr::with_exposed_provenance_mut::<u8>(b.0);
    // SAFETY: a live block of this size; the old address is dropped.
    let q = unsafe { ALLOC.realloc(p, layout(b.1), size) };
    assert!(!q.is_null());
    // SAFETY: last byte of the block.
    unsafe { q.add(size - 1).write_volatile(1) };
    (q.expose_provenance(), size)
}

fn touch(b: Block) {
    let p = core::ptr::with_exposed_provenance_mut::<u8>(b.0);
    for at in (0..b.1).step_by(PAGE) {
        // SAFETY: inside the live block.
        unsafe { p.add(at).write_volatile(1) };
    }
}

fn size_of_op(r: &mut Rng, phase: Option<usize>) -> usize {
    match phase.map(|p| p % 3) {
        None => match r.below(100) {
            0..=69 => r.log_size(8, 256),
            70..=89 => r.log_size(256, 32 << 10),
            90..=98 => r.log_size(32 << 10, 1 << 20),
            _ => r.log_size(1 << 20, 4 << 20),
        },
        Some(0) => r.log_size(8, 64),
        Some(1) => r.log_size(1 << 10, 16 << 10),
        Some(_) => r.log_size(64 << 10, 1 << 20),
    }
}

fn mixed(r: &mut Rng, phased: bool) {
    let mut v: Vec<Block> = vec![(0, 0); 50_000];
    let mut live = 0usize;
    for i in 0..1_000_000 {
        let phase = phased.then_some(i / 100_000);
        let k = r.below(v.len());
        let op = if live > 512 << 20 { 70 } else { r.below(100) };
        let full = v[k].0 != 0;
        let old = v[k].1;
        match op {
            0..=44 => {
                if full {
                    give(v[k]);
                }
                v[k] = take(size_of_op(r, phase));
            }
            45..=64 if !full => v[k] = take(size_of_op(r, phase)),
            65..=84 if full => {
                give(v[k]);
                v[k] = (0, 0);
            }
            85..=94 if full => v[k] = resize(v[k], size_of_op(r, phase)),
            95..=99 => {
                let n = 1 + r.below(1000);
                let mut b = Vec::with_capacity(n);
                for _ in 0..n {
                    b.push(take(r.log_size(8, 128)));
                }
                while let Some(x) = b.pop() {
                    give(x);
                }
            }
            _ => {}
        }
        live = live + v[k].1 - old;
    }
    v.into_iter().filter(|b| b.0 != 0).for_each(give);
}

fn large_dense(r: &mut Rng, threads: usize) {
    let mut v = Vec::new();
    let mut live = 0;
    while live < (1 << 30) / threads {
        let b = take(r.log_size(64 << 10, 32 << 20));
        touch(b);
        live += b.1;
        v.push(b);
    }
    for _ in 0..5000 / threads {
        let k = r.below(v.len());
        give(v[k]);
        v[k] = take(r.log_size(64 << 10, 32 << 20));
        touch(v[k]);
    }
    v.into_iter().for_each(give);
}

/// 200 MiB, half of it small, everything freed.
fn fill_and_free(r: &mut Rng) {
    let mut v = Vec::new();
    let mut left = 200usize << 20;
    while left > 0 {
        let small = v.len() % 64 != 0;
        let s = if small {
            r.log_size(16, 32 << 10)
        } else {
            r.log_size(64 << 10, 2 << 20)
        }
        .min(left)
        .max(16);
        let b = take(s);
        touch(b);
        v.push(b);
        left = left.saturating_sub(s);
    }
    v.into_iter().for_each(give);
}

fn rss_mib() -> usize {
    (proc_memstat::snapshot().rss >> 20) as usize
}

fn main() {
    let mut args = std::env::args().skip(1);
    let mode = args.next().expect("mode");
    let threads: usize = args.next().expect("threads").parse().expect("a number");
    assert!((1..=64).contains(&threads));
    assert!(["wild", "phase", "large_dense", "idle"].contains(&mode.as_str()));
    let go = Barrier::new(threads + 1);
    let done = AtomicBool::new(false);
    let (mut peak, mut before, mut after) = (0, 0, 0);
    let mut wall = Duration::ZERO;
    std::thread::scope(|s| {
        let workers: Vec<_> = (0..threads)
            .map(|t| {
                let (mode, go, done) = (mode.as_str(), &go, &done);
                s.spawn(move || {
                    let mut r = Rng(0x9E37_79B9_7F4A_7C15 ^ ((t as u64 + 1) << 32));
                    go.wait();
                    match mode {
                        "wild" => mixed(&mut r, false),
                        "phase" => mixed(&mut r, true),
                        "large_dense" => large_dense(&mut r, threads),
                        _ => {
                            fill_and_free(&mut r);
                            go.wait();
                            while !done.load(Ordering::Relaxed) {
                                give(take(64));
                                std::thread::sleep(Duration::from_millis(10));
                            }
                        }
                    }
                })
            })
            .collect();
        go.wait();
        let start = Instant::now();
        if mode == "idle" {
            go.wait();
            wall = start.elapsed();
            before = rss_mib();
            std::thread::sleep(Duration::from_secs(5));
            after = rss_mib();
            done.store(true, Ordering::Relaxed);
        } else {
            while !workers.iter().all(|w| w.is_finished()) {
                peak = peak.max(rss_mib());
                std::thread::sleep(Duration::from_millis(2));
            }
            wall = start.elapsed();
        }
    });
    println!(
        "{{\"mode\":\"{mode}\",\"threads\":{threads},\"wall_us\":{},\"peak_mib\":{peak},\"idle_start_mib\":{before},\"idle_end_mib\":{after}}}",
        wall.as_micros(),
    );
}
