// Fast lane removed in hardened; exact-object-proto changes invalid/free behavior; observer/thread expectations under miri.
// `free-lane-own-bank` takes precedence and has no memo-miss order to pin.
#![cfg(all(
    feature = "free-route-bank-first",
    not(feature = "free-lane-own-bank"),
    feature = "internals",
    feature = "bench-internals",
    not(feature = "hardened"),
    not(feature = "exact-object-proto"),
    not(miri)
))]

use std::alloc::{GlobalAlloc, Layout};
use std::collections::{BTreeMap, BTreeSet};
use std::sync::Mutex;

use sefer_alloc::{alloc_core::AllocCore, SeferAlloc};

static A: SeferAlloc = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
static SERIAL: Mutex<()> = Mutex::new(());
const SEGMENT: usize = 4 * 1024 * 1024;
const BLOCK: usize = 2048;

fn layout() -> Layout {
    Layout::from_size_align(BLOCK, 8).unwrap()
}

fn base(p: *mut u8) -> usize {
    p.addr() & !(SEGMENT - 1)
}

/// # Safety
/// `p` must be a currently-live allocation returned by `A.alloc(layout())`,
/// and must not have been deallocated previously.
unsafe fn free(p: *mut u8) {
    // SAFETY: required by this helper's contract.
    unsafe { A.dealloc(p, layout()) };
}

/// Establish an actual exact own-cache hit for `x` while the memo refers to
/// `y`, then free `x` again. Existing bank counters distinguish bank-first
/// from the old own-cache-first route.
#[test]
fn bank_first_precedes_an_exact_own_cache_hit() {
    let _guard = SERIAL.lock().unwrap();
    let mut all = Vec::new();
    let mut segments = BTreeMap::<usize, Vec<*mut u8>>::new();
    let pair = loop {
        // SAFETY: allocation uses a valid layout; each live result is retained in `all`.
        let p = unsafe { A.alloc(layout()) };
        assert!(!p.is_null());
        let key = base(p) / SEGMENT;
        all.push(p);
        segments.entry(key).or_default().push(p);
        let keys: Vec<_> = segments.keys().copied().collect();
        let found = keys.iter().enumerate().find_map(|(i, a)| {
            keys[i + 1..].iter().find_map(|b| {
                let cache_a = a & 31;
                let cache_b = b & 31;
                let bank_a = a & 511;
                let bank_b = b & 511;
                (cache_a != cache_b && bank_a != bank_b).then_some((*a, *b))
            })
        });
        if let Some(pair) = found.filter(|(a, b)| segments[a].len() >= 3 && segments[b].len() >= 2)
        {
            break pair;
        }
        assert!(all.len() < 180_000, "could not establish cache collision");
    };
    let (a_key, b_key) = pair;
    let x = &segments[&a_key];
    let y = &segments[&b_key];

    AllocCore::dbg_lookup_diag_disable();
    AllocCore::dbg_lookup_diag_reset();
    // SAFETY: each pointer is a distinct live allocation and is freed once.
    unsafe { free(x[0]) };
    // SAFETY: x[1] is distinct and live; this re-establishes x in own_cache.
    unsafe { free(x[1]) };
    // SAFETY: y[0] is distinct and live; this changes the memo to y.
    unsafe { free(y[0]) };
    // SAFETY: y[1] is distinct and live; memo remains y and cache remains exact y.
    unsafe { free(y[1]) };

    // Candidate belongs to x, while memo and own_cache are exact hits for y.
    AllocCore::dbg_lookup_diag_reset();
    AllocCore::dbg_lookup_diag_enable();
    // SAFETY: x[2] is a distinct live allocation and candidate for the route.
    assert_eq!(
        SeferAlloc::dbg_p496_route_observe(x[2].addr()),
        Some((false, true, true))
    );
    unsafe { free(x[2]) };
    let snap = AllocCore::dbg_lookup_diag_snapshot();
    AllocCore::dbg_lookup_diag_disable();
    assert!(
        snap.bank_chance > 0,
        "feature-on route must enter bank probe"
    );
    assert!(
        snap.bank_find_calls > 0,
        "bank lookup calls must be observed"
    );
    assert!(snap.bank_chance <= snap.bank_find_calls);
    assert!(snap.bank_find_hits <= snap.bank_find_calls);
    let route_hit_lower_bound = snap
        .bank_find_hits
        .saturating_sub(snap.bank_find_calls - snap.bank_chance);
    assert!(
        route_hit_lower_bound > 0,
        "candidate bank-hit evidence must exceed unrelated bank hits"
    );

    // Keep the returned block live; a second allocation must not alias it.
    // SAFETY: valid layout and allocator remains live.
    let held = unsafe { A.alloc(layout()) };
    assert_eq!(held, x[2], "bank hit should reissue the exact block");
    // SAFETY: valid allocation; held remains live until explicitly freed.
    let other = unsafe { A.alloc(layout()) };
    assert!(!other.is_null());
    assert_ne!(other, held);
    // SAFETY: `held` and `other` are distinct live allocations.
    unsafe { free(held) };
    // SAFETY: `other` is still live and distinct.
    unsafe { free(other) };
    for (segment, excluded) in [(x, &[0usize, 1, 2][..]), (y, &[0usize, 1][..])] {
        for (index, &p) in segment.iter().enumerate() {
            if !excluded.contains(&index) {
                // SAFETY: all remaining pointers in `all` remain live, and each is freed once.
                unsafe { free(p) };
            }
        }
    }
    for &p in &all {
        if !x.contains(&p) && !y.contains(&p) && p != held && p != other {
            // SAFETY: allocations outside the selected segments remain live and are freed once.
            unsafe { free(p) };
        }
    }
}

struct Live {
    ptrs: BTreeMap<usize, *mut u8>,
}

impl Live {
    fn new() -> Self {
        Self {
            ptrs: BTreeMap::new(),
        }
    }

    fn alloc(&mut self) -> *mut u8 {
        // SAFETY: `layout()` is a valid nonzero layout; the returned block is
        // retained in this tracker until its single tracked free.
        let p = unsafe { A.alloc(layout()) };
        assert!(!p.is_null());
        assert!(
            self.ptrs.insert(p.addr(), p).is_none(),
            "a fresh allocation aliased a tracked live block"
        );
        p
    }

    fn free(&mut self, p: *mut u8) {
        assert_eq!(
            self.ptrs.remove(&p.addr()),
            Some(p),
            "free of a block that is not tracked as live"
        );
        // SAFETY: `p` was a live allocation produced by `Live::alloc` and the
        // tracker entry was just removed, so this is its one and only free.
        unsafe { free(p) };
    }

    fn release_all(&mut self) {
        while let Some((_, p)) = self.ptrs.pop_first() {
            // SAFETY: every remaining tracked pointer is live and has not been
            // freed by this tracker before.
            unsafe { free(p) };
        }
    }
}

struct Segments {
    live: Live,
    blocks: BTreeMap<usize, Vec<*mut u8>>,
    used: BTreeMap<usize, usize>,
    order: Vec<usize>,
}

impl Segments {
    fn new() -> Self {
        Self {
            live: Live::new(),
            blocks: BTreeMap::new(),
            used: BTreeMap::new(),
            order: Vec::new(),
        }
    }

    /// Allocate one tracked 2 KiB block and return its segment key.
    fn alloc_block(&mut self) -> usize {
        let p = self.live.alloc();
        let key = base(p) / SEGMENT;
        if !self.blocks.contains_key(&key) {
            self.order.push(key);
        }
        self.blocks.entry(key).or_default().push(p);
        key
    }

    /// Take the next unused live block from a segment without freeing it.
    fn take(&mut self, key: usize) -> *mut u8 {
        let i = *self.used.get(&key).unwrap_or(&0);
        let p = *self
            .blocks
            .get(&key)
            .and_then(|v| v.get(i))
            .expect("segment block reserve exhausted");
        self.used.insert(key, i + 1);
        p
    }

    fn free_taken(&mut self, key: usize) {
        let p = self.take(key);
        self.live.free(p);
    }

    fn free_ptr(&mut self, p: *mut u8) {
        self.live.free(p);
    }

    fn release_all(&mut self) {
        self.live.release_all();
    }
}

/// Segment keys whose exact bank slot currently holds that segment's root.
/// The observer is pure, so this only reads allocator state.
fn bank_holders(segs: &Segments) -> BTreeSet<usize> {
    let mut holders = BTreeSet::new();
    for &key in &segs.order {
        if let Some(p) = segs.blocks.get(&key).and_then(|v| v.first()) {
            if matches!(
                SeferAlloc::dbg_p496_route_observe(p.addr()),
                Some((_, _, true))
            ) {
                holders.insert(key);
            }
        }
    }
    holders
}

/// Find `(x, z, y)`: live segments `x` and `z` map to the same low-9 bank
/// index with distinct bases, `z` is the live bank holder (so `x`'s bank probe
/// misses), and `y` is a third segment with a different own_cache index.
fn find_low9_alias(segs: &Segments) -> Option<(usize, usize, usize)> {
    let holders = bank_holders(segs);
    for &z in &holders {
        if segs.blocks[&z].len() < 2 {
            continue;
        }
        let Some(x) = segs.order.iter().copied().find(|&k| {
            k != z && (k & 511) == (z & 511) && !holders.contains(&k) && segs.blocks[&k].len() >= 3
        }) else {
            continue;
        };
        let x_low = x & 31;
        if let Some(y) = segs
            .order
            .iter()
            .copied()
            .find(|&k| (k & 31) != x_low && segs.blocks[&k].len() >= 4)
        {
            return Some((x, z, y));
        }
    }
    None
}

/// Find `(x, z, y, reps)`: all 32 own_cache indices are represented; `x` is a
/// live bank holder, `z` shares `x`'s low-5 cache index but has a different
/// low-9 bank index, `y` is a third segment for the memo, and `reps` names the
/// segment used to prime each own_cache index (with `z` for `x`'s slot).
fn find_full_own_cache_config(segs: &Segments) -> Option<(usize, usize, usize, [usize; 32])> {
    let mut reps = BTreeMap::new();
    for &key in &segs.order {
        reps.entry(key & 31).or_insert(key);
    }
    if reps.len() != 32 {
        return None;
    }
    let holders = bank_holders(segs);
    for &x in &holders {
        let x_idx = x & 31;
        let Some(z) = segs.order.iter().copied().find(|&k| {
            k != x && (k & 31) == x_idx && (k & 511) != (x & 511) && segs.blocks[&k].len() >= 2
        }) else {
            continue;
        };
        let Some(y) = segs
            .order
            .iter()
            .copied()
            .find(|&k| (k & 31) != x_idx && segs.blocks[&k].len() >= 3)
        else {
            continue;
        };
        let mut rep_arr = [0usize; 32];
        for (idx, slot) in rep_arr.iter_mut().enumerate() {
            *slot = if idx == x_idx { z } else { reps[&idx] };
        }
        if rep_arr
            .iter()
            .any(|&k| segs.blocks[&k].len() < if k == y { 3 } else { 2 })
        {
            continue;
        }
        return Some((x, z, y, rep_arr));
    }
    None
}

/// Bank miss with a hit in own_cache falls back to the own_cache accept path;
/// a second target with both memo/own_cache/bank misses falls through the
/// unchanged routing chain (hash lookup and Tier-1 miss counter).
#[test]
fn bank_miss_falls_back_to_own_cache_and_both_miss_uses_legacy_chain() {
    let _guard = SERIAL.lock().unwrap();
    AllocCore::dbg_lookup_diag_disable();
    AllocCore::dbg_lookup_diag_reset();

    let mut segs = Segments::new();
    let mut alias = None;
    for n in 0..150_000 {
        segs.alloc_block();
        if (n + 1) % 512 == 0 {
            if let Some(found) = find_low9_alias(&segs) {
                alias = Some(found);
                break;
            }
        }
    }
    let Some((x, z, y)) = alias else {
        eprintln!(
            "no two live 2 KiB Small segments share a low-9 bank index with distinct bases \
             and sufficient blocks within 150000 allocations: skipped"
        );
        segs.release_all();
        return;
    };

    // Arm the memo on y (a third segment): the second free sees y in own_cache.
    segs.free_taken(y);
    segs.free_taken(y);

    // Fill own_cache[x] with x while the memo is y and the bank slot is z.
    segs.free_taken(x);
    let candidate = segs.take(x);
    assert_eq!(
        SeferAlloc::dbg_p496_route_observe(candidate.addr()),
        Some((false, true, false)),
        "expected memo miss with exact own_cache hit and bank miss for x"
    );

    let lane_before = AllocCore::dbg_lane_second_chance_hits();
    let misses_before = AllocCore::dbg_contains_base_tier1_misses();
    AllocCore::dbg_lookup_diag_reset();
    AllocCore::dbg_lookup_diag_enable();
    segs.free_ptr(candidate);
    let snap = AllocCore::dbg_lookup_diag_snapshot();
    AllocCore::dbg_lookup_diag_disable();
    assert_eq!(snap.bank_chance, 1, "bank-first probe must be attempted");
    assert_eq!(snap.bank_find_calls, 1, "one bank lookup must be observed");
    assert_eq!(snap.bank_find_hits, 0, "the bank slot holds z, not x");
    assert_eq!(
        AllocCore::dbg_lane_second_chance_hits() - lane_before,
        1,
        "the own_cache fallback must take the lane's second chance"
    );
    assert_eq!(
        AllocCore::dbg_contains_base_tier1_misses(),
        misses_before,
        "the own_cache hit must not fall through the legacy chain"
    );

    // The accepted block must be the magazine top and reissue exactly once.
    let held = segs.live.alloc();
    assert_eq!(
        held, candidate,
        "own_cache fallback must reissue the exact freed block"
    );
    segs.free_ptr(held);

    // Re-prime x's cache slot with z so the next x free misses own_cache too.
    segs.free_taken(z);
    // Re-arm the memo on y after z's free changed the memo away from y.
    segs.free_taken(y);
    segs.free_taken(y);

    let candidate = segs.take(x);
    assert_eq!(
        SeferAlloc::dbg_p496_route_observe(candidate.addr()),
        Some((false, false, false)),
        "expected memo, own_cache, and bank misses for x"
    );
    let lane_before = AllocCore::dbg_lane_second_chance_hits();
    let misses_before = AllocCore::dbg_contains_base_tier1_misses();
    AllocCore::dbg_lookup_diag_reset();
    AllocCore::dbg_lookup_diag_enable();
    segs.free_ptr(candidate);
    let snap = AllocCore::dbg_lookup_diag_snapshot();
    AllocCore::dbg_lookup_diag_disable();
    assert_eq!(snap.bank_chance, 1, "bank-first probe must be attempted");
    assert_eq!(snap.bank_find_calls, 1, "one bank lookup must be observed");
    assert_eq!(snap.bank_find_hits, 0, "the bank slot holds z, not x");
    assert_eq!(
        AllocCore::dbg_lane_second_chance_hits(),
        lane_before,
        "a both-miss free must not take the lane's second chance"
    );
    assert_eq!(
        AllocCore::dbg_contains_base_tier1_misses(),
        misses_before + 1,
        "the unchanged chain must perform one Tier-1 miss and hash lookup"
    );

    let held = segs.live.alloc();
    assert_eq!(
        held, candidate,
        "the legacy routing chain must still accept and reissue the block"
    );
    segs.free_ptr(held);
    segs.release_all();
}

/// Fill all 32 own_cache slots and replace the target's slot with a different
/// segment from the same cache index but another bank index; the bank must
/// still accept the target and reissue its exact block.
#[test]
fn full_own_cache_falls_back_to_bank_and_reissues_exact_block() {
    let _guard = SERIAL.lock().unwrap();
    AllocCore::dbg_lookup_diag_disable();
    AllocCore::dbg_lookup_diag_reset();

    let mut segs = Segments::new();
    let mut config = None;
    for n in 0..150_000 {
        segs.alloc_block();
        if (n + 1) % 512 == 0 {
            if let Some(found) = find_full_own_cache_config(&segs) {
                config = Some(found);
                break;
            }
        }
    }
    let Some((x, z, y, reps)) = config else {
        eprintln!(
            "could not establish 32 distinct own_cache indices plus a same-index \
             different-bank segment within 150000 allocations: skipped"
        );
        segs.release_all();
        return;
    };
    assert!(
        segs.order.len() >= 33,
        "need at least 33 live Small segments"
    );
    let x_idx = x & 31;

    // Prime all 32 own_cache indices, with z last so it occupies x's slot.
    for (idx, &rep) in reps.iter().enumerate() {
        if idx != x_idx {
            segs.free_taken(rep);
        }
    }
    segs.free_taken(z);

    // Arrange the memo on third segment y without touching x's cache slot.
    segs.free_taken(y);
    segs.free_taken(y);

    let candidate = segs.take(x);
    assert_eq!(
        SeferAlloc::dbg_p496_route_observe(candidate.addr()),
        Some((false, false, true)),
        "full own_cache must miss while the bank must hit x"
    );

    let lane_before = AllocCore::dbg_lane_second_chance_hits();
    let misses_before = AllocCore::dbg_contains_base_tier1_misses();
    AllocCore::dbg_lookup_diag_reset();
    AllocCore::dbg_lookup_diag_enable();
    segs.free_ptr(candidate);
    let snap = AllocCore::dbg_lookup_diag_snapshot();
    AllocCore::dbg_lookup_diag_disable();
    assert_eq!(snap.bank_chance, 1, "bank-first probe must be attempted");
    assert_eq!(snap.bank_find_calls, 1, "one bank lookup must be observed");
    assert_eq!(snap.bank_find_hits, 1, "the bank must hit the target");
    assert_eq!(
        AllocCore::dbg_lane_second_chance_hits() - lane_before,
        1,
        "the bank hit must accept through the lane's second chance"
    );
    assert_eq!(
        AllocCore::dbg_contains_base_tier1_misses(),
        misses_before,
        "the bank hit must not fall through the legacy chain"
    );

    let held = segs.live.alloc();
    assert_eq!(
        held, candidate,
        "the bank hit must reissue the exact freed block"
    );
    segs.free_ptr(held);
    segs.release_all();
}
