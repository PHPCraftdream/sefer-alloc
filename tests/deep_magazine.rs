//! `small-lane-batch`: 128-slot magazine for 16..144 B, exchanging 64 blocks with
//! the depot. Every heap here has no depot overflow (budget 0), so a magazine
//! overflow parks into the one floor record or half-flushes.

#![cfg(all(
    feature = "small-lane-batch",
    feature = "alloc-decommit",
    feature = "internals",
    feature = "bench-internals",
    not(feature = "hardened")
))]

use proptest::prelude::*;
use sefer_alloc::registry::{bootstrap, dbg_magazine_exchanges, HeapCore, HeapLease, HeapRegistry};
use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig};
use std::alloc::Layout;
use std::collections::HashSet;
use std::sync::{Mutex, MutexGuard};

const DEPTH: usize = 128;
const XFER: usize = 64;
const FREE: u8 = 2;
const MAG: u8 = 1;

/// The exchange counters are process-wide.
static SERIAL: Mutex<()> = Mutex::new(());

fn serial() -> MutexGuard<'static, ()> {
    let guard = SERIAL
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let _ = bootstrap::ensure();
    guard
}

fn lease() -> HeapLease {
    let config = LargeCacheConfig::new(CachedPayloadDecommit::Keep).depot_budget_bytes(0);
    HeapRegistry::dbg_claim_lease_with_config(config).expect("claim heap")
}

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 8).unwrap()
}

fn class_of(heap: &HeapCore, size: usize) -> usize {
    heap.dbg_class_for(layout(size)).expect("small class")
}

/// `n` live blocks of `size`, with the magazine left empty.
fn take(heap: &mut HeapCore, size: usize, n: usize) -> Vec<*mut u8> {
    heap.dbg_flush_all();
    let v: Vec<_> = (0..n).map(|_| heap.alloc(layout(size))).collect();
    assert!(v.iter().all(|p| !p.is_null()));
    heap.dbg_flush_all();
    v
}

fn give(heap: &mut HeapCore, size: usize, blocks: &[*mut u8]) {
    for &p in blocks {
        // SAFETY: each caller passes distinct live blocks of `size`.
        unsafe { heap.dealloc(p, layout(size)) };
    }
}

/// Rejects: the 128-deep bound moved off 144 B (either way), a refill that
/// takes the full depth instead of 64, a park that keeps other than 64.
#[test]
fn capacity_and_exchange_size_per_class() {
    let _s = serial();
    let mut lease = lease();
    let heap = lease.core();
    for c in 0..=17 {
        let want = if c <= 6 { DEPTH } else { XFER };
        assert_eq!(heap.dbg_free_park_cap(c), Some(want), "class {c}");
    }
    assert_eq!(heap.dbg_free_park_cap(18), Some(16));
    for size in [16usize, 144, 192] {
        let c = class_of(heap, size);
        let depth = if size <= 144 { DEPTH } else { XFER };
        let blocks = take(heap, size, depth + 1);
        give(heap, size, &blocks[..depth]);
        assert_eq!(heap.dbg_tcache_count(c) as usize, depth, "size {size}");
        assert_eq!(heap.dbg_depot_len(c), 0, "size {size}");
        give(heap, size, &blocks[depth..]);
        // 144 B and below park 64; 192 B has no floor and half-flushes.
        let (count, parked) = if size <= 144 {
            (XFER + 1, 1)
        } else {
            (XFER / 2 + 1, 0)
        };
        assert_eq!(heap.dbg_tcache_count(c) as usize, count, "size {size}");
        assert_eq!(heap.dbg_depot_len(c), parked, "size {size}");
        heap.dbg_flush_all();
        let p = heap.alloc(layout(size));
        assert_eq!(heap.dbg_tcache_count(c) as usize, XFER - 1, "size {size}");
        give(heap, size, &[p]);
    }
}

/// Rejects: parking the newest half, a missing or wrong move of the kept half,
/// a reload that does not restore the parked order, an uncounted exchange.
#[test]
fn overflow_and_reload_issue_in_lifo_order() {
    let _s = serial();
    let mut lease = lease();
    let heap = lease.core();
    for size in [16usize, 64, 144] {
        let c = class_of(heap, size);
        let blocks = take(heap, size, DEPTH + 1);
        let before = dbg_magazine_exchanges();
        give(heap, size, &blocks);
        assert_eq!(heap.dbg_depot_len(c), 1);
        let issued: Vec<_> = (0..=DEPTH).map(|_| heap.alloc(layout(size))).collect();
        let lifo: Vec<_> = blocks.iter().rev().copied().collect();
        assert_eq!(issued, lifo, "size {size}");
        let after = dbg_magazine_exchanges();
        assert_eq!((after.0 - before.0, after.1 - before.1), (1, 1));
        give(heap, size, &issued);
        heap.dbg_flush_all();
    }
}

/// Rejects: a half-flush that drops the newer half or flushes other than 64.
#[test]
fn full_depot_half_flushes_the_oldest_blocks() {
    let _s = serial();
    let mut lease = lease();
    let heap = lease.core();
    let blocks = take(heap, 16, DEPTH + XFER + 1);
    give(heap, 16, &blocks);
    assert_eq!(heap.dbg_depot_len(0), 1);
    assert_eq!(heap.dbg_tcache_count(0) as usize, XFER + 1);
    for (i, &p) in blocks.iter().enumerate() {
        let want = if (XFER..DEPTH).contains(&i) {
            FREE
        } else {
            MAG
        };
        // The compact layout of release builds has no state byte.
        if let Some(state) = heap.dbg_state_byte_state_for(p) {
            assert_eq!(state, want, "block {i}");
        }
        assert_eq!(heap.dbg_is_free_for(p), want == FREE, "block {i}");
    }
    heap.dbg_flush_all();
}

#[cfg(any(feature = "misuse-checks", debug_assertions))]
const CASE_VAR: &str = "SEFER_DEEP_MAGAZINE_CASE";

/// Where the doubly freed block rests: the block's index and how many frees
/// came first. 129 frees park blocks 0..64 and move 64..128 down.
#[cfg(any(feature = "misuse-checks", debug_assertions))]
const CASES: [(&str, usize, usize); 5] = [
    ("depot_record", 0, DEPTH + 1),
    ("moved_half", XFER, DEPTH + 1),
    ("newest", DEPTH, DEPTH + 1),
    ("lower_half_full", XFER, DEPTH + XFER),
    ("upper_half_full", DEPTH + XFER - 1, DEPTH + XFER),
];

/// Frees one block twice. With `misuse-checks` the second free is a no-op;
/// with debug assertions alone it aborts, so the parent runs this.
#[cfg(any(feature = "misuse-checks", debug_assertions))]
#[test]
fn double_free_child() {
    let Ok(case) = std::env::var(CASE_VAR) else {
        return;
    };
    let _s = serial();
    let (_, i, frees) = *CASES.iter().find(|c| c.0 == case).expect("case");
    let mut lease = lease();
    let heap = lease.core();
    let blocks = take(heap, 16, 2 * DEPTH);
    give(heap, 16, &blocks[..frees]);
    let count = heap.dbg_tcache_count(0);
    let live = heap.dbg_live_count_for(blocks[i]);
    assert_eq!(heap.dbg_state_byte_state_for(blocks[i]), Some(MAG));
    println!("ARMED");
    std::io::Write::flush(&mut std::io::stdout()).unwrap();
    give(heap, 16, &[blocks[i]]);
    println!("SURVIVED");
    assert_eq!(heap.dbg_tcache_count(0), count);
    assert_eq!(heap.dbg_live_count_for(blocks[i]), live);
    assert_eq!(heap.dbg_state_byte_state_for(blocks[i]), Some(MAG));
    heap.dbg_flush_all();
}

/// Rejects: a double free accepted for a block in the lower half, the upper
/// half, the moved half or the depot record.
#[cfg(any(feature = "misuse-checks", debug_assertions))]
#[test]
#[cfg_attr(miri, ignore)]
fn double_free_is_rejected_in_either_half() {
    for (case, ..) in CASES {
        let output = std::process::Command::new(std::env::current_exe().unwrap())
            .args(["--exact", "double_free_child", "--nocapture"])
            .env(CASE_VAR, case)
            .output()
            .unwrap();
        let stdout = String::from_utf8_lossy(&output.stdout);
        let stderr = String::from_utf8_lossy(&output.stderr);
        assert!(stdout.contains("ARMED"), "{case}: {stdout} {stderr}");
        let survives = cfg!(feature = "misuse-checks");
        assert_eq!(
            output.status.success(),
            survives,
            "{case}: {stdout} {stderr}"
        );
        assert_eq!(stdout.contains("SURVIVED"), survives, "{case}: {stdout}");
        if !survives {
            assert_ne!(output.status.code(), Some(101), "{case}: {stderr}");
            assert!(
                stderr.contains("misuse check rejected a free"),
                "{case}: {stderr}"
            );
        }
    }
}

/// Rejects: a teardown drain that leaves the upper half or the depot record.
#[test]
fn thread_exit_returns_both_halves_and_the_depot() {
    let _s = serial();
    std::thread::spawn(|| {
        let mut owner = lease();
        let slot = owner.slot_index();
        let heap = owner.core();
        let blocks = take(heap, 16, DEPTH + XFER);
        give(heap, 16, &blocks);
        assert_eq!(heap.dbg_tcache_count(0) as usize, DEPTH);
        assert_eq!(heap.dbg_depot_len(0), 1);
        drop(owner);
        let mut again = lease();
        assert_eq!(again.slot_index(), slot, "same slot must be reused");
        let heap = again.core();
        assert_eq!(heap.dbg_tcache_count(0), 0);
        assert_eq!(heap.dbg_depot_len(0), 0);
        for &p in &blocks {
            assert!(heap.dbg_is_free_for(p));
        }
    })
    .join()
    .unwrap();
}

/// Rejects: a set virgin bit surviving under a dirty block pushed past slot 64.
#[cfg(feature = "virgin-zero-skip")]
#[test]
fn zeroed_allocation_after_pushes_past_the_mask_width() {
    let _s = serial();
    let mut lease = lease();
    let heap = lease.core();
    let size = 48;
    let c = class_of(heap, size);
    let dirty: Vec<_> = (0..XFER + 1).map(|_| heap.alloc(layout(size))).collect();
    for &p in &dirty {
        // SAFETY: `p` is a live block of `size` bytes.
        unsafe { p.write_bytes(0xA5, size) };
    }
    let mut held = Vec::new();
    while heap.dbg_tcache_count(c) > 0 {
        held.push(heap.alloc(layout(size)));
    }
    held.push(heap.alloc_zeroed(layout(size)));
    assert_ne!(heap.dbg_tcache_virgin_mask(c), 0, "a virgin refill");
    let room = DEPTH - heap.dbg_tcache_count(c) as usize;
    assert!(room > 0 && room <= dirty.len());
    give(heap, size, &dirty[..room]);
    for _ in 0..DEPTH {
        let p = heap.alloc_zeroed(layout(size));
        assert!(!p.is_null());
        // SAFETY: `p` is a live block of `size` bytes.
        let bytes = unsafe { std::slice::from_raw_parts(p, size) };
        assert!(bytes.iter().all(|&b| b == 0));
        // SAFETY: as above.
        unsafe { p.write_bytes(0xA5, size) };
        held.push(p);
    }
    give(heap, size, &held);
    give(heap, size, &dirty[room..]);
    heap.dbg_flush_all();
}

#[derive(Debug, Clone)]
enum Op {
    Alloc(usize, usize),
    Free(usize, usize),
    Flush,
}

fn op() -> impl Strategy<Value = Op> {
    prop_oneof![
        6 => (0..3usize, 1..200usize).prop_map(|(c, n)| Op::Alloc(c, n)),
        6 => (0..3usize, 1..200usize).prop_map(|(c, n)| Op::Free(c, n)),
        1 => Just(Op::Flush),
    ]
}

/// One class's magazine as a stack; `None` is a block a refill put there.
#[derive(Default)]
struct Model {
    mag: Vec<Option<usize>>,
    depot: Option<Vec<Option<usize>>>,
}

const SIZES: [usize; 3] = [16, 144, 192];

proptest! {
    #![proptest_config(ProptestConfig::with_cases(if cfg!(miri) { 2 } else { 64 }))]

    /// Rejects: a block lost, duplicated or issued out of order by any mix of
    /// park, reload, half-flush and flush.
    #[test]
    fn random_operations_follow_the_model(ops in prop::collection::vec(op(), 1..30)) {
        let _s = serial();
        let mut lease = lease();
        let heap = lease.core();
        heap.dbg_flush_all();
        let classes: Vec<usize> = SIZES.iter().map(|&s| class_of(heap, s)).collect();
        let mut model: [Model; 3] = Default::default();
        let mut live: [Vec<*mut u8>; 3] = Default::default();
        let mut owned = HashSet::new();
        for op in ops {
            match op {
                Op::Alloc(k, n) => for _ in 0..n {
                    let m = &mut model[k];
                    if m.mag.is_empty() {
                        if let Some(parked) = m.depot.take() {
                            m.mag = parked;
                        }
                    }
                    let want = m.mag.pop();
                    let p = heap.alloc(layout(SIZES[k]));
                    prop_assert!(!p.is_null());
                    match want {
                        Some(Some(addr)) => prop_assert_eq!(p as usize, addr),
                        Some(None) => {}
                        None => {
                            let refilled = heap.dbg_tcache_count(classes[k]) as usize;
                            prop_assert!(refilled < XFER);
                            m.mag = vec![None; refilled];
                        }
                    }
                    prop_assert!(owned.insert(p as usize), "issued while live");
                    live[k].push(p);
                },
                Op::Free(k, n) => for _ in 0..n {
                    let Some(p) = live[k].pop() else { break };
                    let depth = if SIZES[k] <= 144 { DEPTH } else { XFER };
                    let m = &mut model[k];
                    if m.mag.len() == depth {
                        if SIZES[k] <= 144 && m.depot.is_none() {
                            m.depot = Some(m.mag.drain(..XFER).collect());
                        } else {
                            m.mag.drain(..depth / 2);
                        }
                    }
                    m.mag.push(Some(p as usize));
                    owned.remove(&(p as usize));
                    give(heap, SIZES[k], &[p]);
                },
                Op::Flush => {
                    heap.dbg_flush_all();
                    model = Default::default();
                }
            }
            for k in 0..3 {
                prop_assert_eq!(heap.dbg_tcache_count(classes[k]) as usize, model[k].mag.len());
                prop_assert_eq!(heap.dbg_depot_len(classes[k]), usize::from(model[k].depot.is_some()));
            }
        }
        for k in 0..3 {
            give(heap, SIZES[k], &live[k]);
        }
        heap.dbg_flush_all();
        for &p in live.iter().flatten() {
            prop_assert!(heap.dbg_is_free_for(p));
        }
    }
}
