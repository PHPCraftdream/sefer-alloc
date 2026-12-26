//! P669/#674 (task): slow-path diagnostic counters under small-block churn.
//!
//! `p669_churn <cell> <stream>`; one headerless CSV line
//! `arm,cell,stream,workers,blocks,wall_ns,work_ns,claims,keeps`.
//! Cells: `short` (one worker, 1024 live small blocks, one wave),
//! `churn` (four workers per wave, 1024 live blocks each, 16 waves of fresh
//! workers), `control` and `pending` (one owner; 32 distinct Large blocks of
//! 5 MiB each taken on the owner and freed by a remote thread spawned before
//! the timed small loop for `pending`, after it for `control`). Streams 0/1/2
//! are three distinct deterministic size orders. `workers` is the count of
//! successful worker joins (asserted equal to the expected number); `blocks`
//! is `workers * per-worker blocks`; `work_ns` is the summed timed small
//! alloc/free time, `wall_ns` the whole spawn-through-join time across waves.
//!
//! Five process arms, one binary built five ways: `production`,
//! `production-fast`, `mi` (`RUSTFLAGS="--cfg rp2_mimalloc"`),
//! `diag-production` and `diag-production-fast` (add
//! `internals bench-internals`). On diagnostic builds `claims` is the
//! process-wide registry claim delta —
//! `HeapRegistry::dbg_registry_claim_sources().into_iter().sum::<u64>()
//! + HeapRegistry::dbg_registry_free_set_claims()` — bracketing all waves,
//! outside the timed small loop; `keeps` is the summed per-worker
//! `ingress_keep` pass delta (`GLOBAL.dbg_current_ingress_keep_passes()`
//! read before and after each worker's small loop). `short` and `churn`
//! assert `claims == workers`; `control`/`pending` report the actual claim
//! count without judging it. Clean builds report zeros: diagnostic builds
//! carry counter instrumentation, so their timings are not comparable and
//! they report zero `wall_ns`/`work_ns` instead.

use std::alloc::{GlobalAlloc, Layout};
use std::time::Instant;

#[cfg(not(rp2_mimalloc))]
#[global_allocator]
static GLOBAL: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
#[cfg(rp2_mimalloc)]
#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

const LIVE_SHORT: usize = 1024;
const LIVE_OWNER: usize = 16384;
const CHURN_WORKERS: usize = 4;
const WAVES_CHURN: usize = 16;
const LARGE: usize = 5 << 20;
const LARGE_COUNT: usize = 32;

/// Process-wide total successful registry claims on a diagnostic build;
/// clean builds read 0.
#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-global",
    not(rp2_mimalloc)
))]
fn claim_counter() -> u64 {
    use sefer_alloc::registry::HeapRegistry;
    HeapRegistry::dbg_registry_claim_sources()
        .into_iter()
        .sum::<u64>()
        + HeapRegistry::dbg_registry_free_set_claims()
}

#[cfg(not(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-global",
    not(rp2_mimalloc)
)))]
fn claim_counter() -> u64 {
    0
}

/// The calling worker's own heap `ingress_keep` pass count on a diagnostic
/// build; clean builds read 0.
#[cfg(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-global",
    not(rp2_mimalloc)
))]
fn ingress_keeps() -> u64 {
    // The caller owns a bound heap by the time this runs (blocks were taken).
    GLOBAL
        .dbg_current_ingress_keep_passes()
        .expect("bound owner heap")
}

#[cfg(not(all(
    feature = "bench-internals",
    feature = "internals",
    feature = "alloc-global",
    not(rp2_mimalloc)
)))]
fn ingress_keeps() -> u64 {
    0
}

fn arm() -> &'static str {
    if cfg!(rp2_mimalloc) {
        "mi"
    } else if cfg!(feature = "production-fast") {
        if cfg!(feature = "bench-internals") {
            "diag-production-fast"
        } else {
            "production-fast"
        }
    } else if cfg!(feature = "bench-internals") {
        "diag-production"
    } else {
        "production"
    }
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 8).expect("valid layout")
}

/// A live block; address 0 is an empty place.
type Block = (usize, usize);

fn take(size: usize) -> Block {
    // SAFETY: nonzero size.
    let p = unsafe { GLOBAL.alloc(layout(size)) };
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
        GLOBAL.dealloc(p, layout(b.1));
    }
}

/// Stream-deterministic small size in 1-2 KiB; the three streams order the
/// 129 distinct sizes differently.
fn size(i: usize, stream: usize) -> usize {
    let step = match stream {
        0 => i % 129,
        1 => 128 - (i % 129),
        _ => (i ^ (i >> 7).wrapping_mul(0x9E37_79B9)) % 129,
    };
    (1 << 10) + step * 8
}

/// One timed small-window run. For the owner cells a Large batch is taken
/// here and freed by a fresh remote thread — before the timed small loop for
/// `pending` (the Large batch ingress sits on this heap while the loop
/// churns), after it for `control`. Returns `(work_ns, keeps)`: the timed
/// small alloc/free time and the worker's own `ingress_keep` pass delta
/// across the loop.
fn worker(cell: &str, stream: usize) -> (u64, u64) {
    let count = if cell == "control" || cell == "pending" {
        LIVE_OWNER
    } else {
        LIVE_SHORT
    };
    let mut v: Vec<Block> = Vec::with_capacity(count);
    let large = if cell == "control" || cell == "pending" {
        Some(std::array::from_fn::<_, LARGE_COUNT, _>(|_| take(LARGE)))
    } else {
        None
    };
    if cell == "pending" {
        let large = large.expect("Large block");
        std::thread::spawn(move || large.into_iter().for_each(give))
            .join()
            .expect("remote thread");
    }
    let before = ingress_keeps();
    let start = Instant::now();
    for i in 0..count {
        v.push(take(size(i, stream)));
    }
    for b in v.drain(..) {
        give(b);
    }
    let work = start.elapsed().as_nanos() as u64;
    let keeps = ingress_keeps() - before;
    if cell == "control" {
        let large = large.expect("Large block");
        std::thread::spawn(move || large.into_iter().for_each(give))
            .join()
            .expect("remote thread");
    }
    (work, keeps)
}

fn main() {
    let mut args = std::env::args().skip(1);
    let cell = args.next().expect("cell: short|churn|control|pending");
    let stream: usize = args
        .next()
        .expect("stream: 0|1|2")
        .parse()
        .expect("a number");
    assert!(["short", "churn", "control", "pending"].contains(&cell.as_str()));
    assert!((0..3).contains(&stream));
    let (waves, per_wave, count) = if cell == "churn" {
        (WAVES_CHURN, CHURN_WORKERS, LIVE_SHORT)
    } else {
        (
            1,
            1,
            if cell == "short" {
                LIVE_SHORT
            } else {
                LIVE_OWNER
            },
        )
    };
    let expected_workers = (waves * per_wave) as u64;
    let claims_before = claim_counter();
    let (mut work, mut keeps, mut workers) = (0u64, 0u64, 0u64);
    let wall = Instant::now();
    for _ in 0..waves {
        std::thread::scope(|s| {
            let handles: Vec<_> = (0..per_wave)
                .map(|_| {
                    let cell = cell.as_str();
                    s.spawn(move || worker(cell, stream))
                })
                .collect();
            for h in handles {
                let (w, k) = h.join().expect("worker thread");
                workers += 1;
                work += w;
                keeps += k;
            }
        });
    }
    let mut wall_ns = wall.elapsed().as_nanos() as u64;
    let claims = claim_counter() - claims_before;
    assert_eq!(workers, expected_workers, "successful worker joins");
    // Diagnostic builds carry counter instrumentation; their timings are not
    // comparable, so they report zeros instead.
    if arm().starts_with("diag-") {
        wall_ns = 0;
        work = 0;
    }
    if arm().starts_with("diag-") && matches!(cell.as_str(), "short" | "churn") {
        // Every worker takes a fresh heap lease; no extra claims expected.
        // Timed (clean) rows report claims 0, so no assertion there.
        assert_eq!(claims, workers, "registry claims must match workers");
    }
    let blocks = workers * count as u64;
    println!(
        "{},{},{},{},{},{},{},{},{}",
        arm(),
        cell,
        stream,
        workers,
        blocks,
        wall_ns,
        work,
        claims,
        keeps,
    );
}
