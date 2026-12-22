//! P591 — the magazine flush resolves a run's candidate segment through the
//! bank before the open-addressing hash.
//!
//! `AllocCore::flush_class_internal` looks up each run's segment root with
//! `SegmentTable::canonical_base_of_flush` (memo, then the exact-base bank,
//! then the unchanged `canonical_base_of` chain). A scattered flush (the G1
//! `growmix` shape: eight blocks in eight segments) misses the memo and the
//! 32-entry `own_cache` on nearly every run, and the old lookup then paid a
//! full `hash_find` (64 KiB table, two dependent loads) per run.
//!
//! The change is a pure lookup shortcut: in every state `register` /
//! `unregister` can produce, the new lookup returns exactly what
//! `canonical_base_of` returns. These tests pin that equivalence (hit, miss,
//! direct-map collision, eviction) and, in the normal build, that the bank is
//! consulted before the hash:
//!
//! * `bank_hit_is_served_without_a_hash_probe` fills ONE bank slot and leaves
//!   the hash empty (a state `register` never produces — it is the test's
//!   probe that the bank is read): the flush lookup must return the bank's
//!   root while `canonical_base_of` (hash-only) finds nothing. Counterfactual:
//!   on the pre-P591 tree `canonical_flush` does not exist (compile error),
//!   and a `canonical_base_of_flush` that skips the bank step fails this
//!   assertion. It is compiled out under `bench-internals`, where the flush
//!   lookup deliberately IS `canonical_base_of` (so its per-lookup
//!   diagnostics keep classifying every call).
//!
//! The bank holds address-only synthetic roots; nothing is dereferenced.
//! Requires `alloc-core` + `internals`; compiled out otherwise.

#![cfg(all(feature = "alloc-core", feature = "internals"))]

use sefer_alloc::alloc_core::SegmentHashHarness;

/// Segment bases whose bank indices are pairwise distinct: `base_for_index(i)`
/// has low bits `(i ^ 1)` for `i < HASH_CAPACITY`, so the first 256 indices
/// map to 256 different direct-mapped bank slots.
fn key(i: usize) -> *mut u8 {
    SegmentHashHarness::base_for_index(i)
}

/// A key whose bank slot collides with `base`'s (same `(addr >> 22) & (slots - 1)`)
/// but whose address differs: one bank stride (512 segments of 4 MiB, 1024 under
/// `free-lane-own-bank`) away.
fn bank_collider(base: *mut u8) -> *mut u8 {
    let slots: usize = if cfg!(feature = "free-lane-own-bank") {
        1024
    } else {
        512
    };
    base.wrapping_add(slots << 22)
}

#[test]
fn flush_lookup_equals_canonical_lookup_in_every_registered_state() {
    let mut t = SegmentHashHarness::new();
    // Registered segments: half in hash + bank (what `register` does for an
    // exact-base Small segment), half in the hash only (Primordial / biased /
    // Large entries never enter the bank).
    for i in 0..64 {
        let k = key(i);
        // SAFETY: synthetic address-only key; the harness never dereferences it.
        unsafe { t.insert(k) };
        if i % 2 == 0 {
            t.bank_fill_for_test(k);
        }
    }
    for i in 0..64 {
        let k = key(i);
        assert_eq!(t.canonical_flush(k), Some(k), "registered key {i}");
        assert_eq!(t.canonical_flush(k), t.canonical(k), "key {i}");
    }
    // Unregistered keys resolve to nothing on both paths.
    for i in 64..128 {
        let k = key(i);
        assert_eq!(t.canonical_flush(k), None, "absent key {i}");
        assert_eq!(t.canonical_flush(k), t.canonical(k), "absent key {i}");
    }
}

#[test]
fn bank_direct_map_collision_never_returns_the_other_segments_root() {
    let mut t = SegmentHashHarness::new();
    let a = key(3);
    let b = bank_collider(a);
    assert_ne!(a, b);
    // SAFETY: synthetic address-only keys; the harness never dereferences them.
    unsafe { t.insert(a) };
    t.bank_fill_for_test(a);

    // `b` shares `a`'s bank slot but is not registered: the bank must NOT
    // answer with `a`'s root, and the fallback must find nothing.
    assert_eq!(t.canonical_flush(b), None);
    assert_eq!(t.canonical_flush(a), Some(a));

    // `b` registered in the hash only (its bank slot is held by `a`): the
    // bank misses, the fallback chain resolves `b`, and `a` still resolves.
    // SAFETY: as above.
    unsafe { t.insert(b) };
    assert_eq!(t.canonical_flush(b), Some(b));
    assert_eq!(t.canonical_flush(b), t.canonical(b));
    assert_eq!(t.canonical_flush(a), Some(a));
}

#[test]
fn evicted_segment_is_not_served_from_the_bank() {
    let mut t = SegmentHashHarness::new();
    let a = key(9);
    // SAFETY: synthetic address-only key; the harness never dereferences it.
    unsafe { t.insert(a) };
    t.bank_fill_for_test(a);
    assert_eq!(t.canonical_flush(a), Some(a));

    // `remove` is the unregister/recycle lockstep: hash entry, `own_cache`
    // entry and bank entry all go. A released segment must resolve to `None`
    // (a stale bank hit here would re-link blocks into unmapped memory).
    t.remove(a);
    assert_eq!(t.canonical_flush(a), None);
    assert_eq!(t.canonical(a), None);
}

#[cfg(not(feature = "bench-internals"))]
#[test]
fn bank_hit_is_served_without_a_hash_probe() {
    let mut t = SegmentHashHarness::new();
    let a = key(5);
    // Bank only: the hash is empty, so `canonical_base_of` (memo, own_cache,
    // hash) finds nothing, while the flush order answers from the bank.
    t.bank_fill_for_test(a);
    assert_eq!(
        t.canonical(a),
        None,
        "hash-only lookup must not see the bank"
    );
    assert_eq!(
        t.canonical_flush(a),
        Some(a),
        "the flush lookup must consult the bank before the hash"
    );
}
