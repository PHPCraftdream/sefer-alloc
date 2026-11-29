//! Shadow table for ghost events: a fixed open-addressing map
//! `(rule, key) -> i64` on `core` atomics (no allocation — ghost code may run
//! inside the global allocator — and invisible to loom's model).

// Unused until the first production call site (G2) outside the internals probe.
#![allow(dead_code)]

use core::sync::atomic::{AtomicI64, AtomicU64, AtomicU8, Ordering};

const SLOTS: usize = 1024;
/// Longest probe sequence: a key not found within it is dropped (counted in
/// `OVERFLOW`). The wait for any in-progress publisher is also bounded, so
/// `record` inspects at most `MAX_PROBE` slots and performs at most
/// `MAX_PROBE * MAX_WRITING_POLLS` Acquire polls before dropping an event.
const MAX_PROBE: usize = 64;
/// Maximum Acquire polls while waiting for a slot's publisher to finish. A
/// slot still marked `WRITING` after this many polls causes the event to drop.
const MAX_WRITING_POLLS: usize = 1024;
/// Ghost rule identifiers currently fit comfortably in 64 UTF-8 bytes. Longer
/// IDs are rejected (and recorded as overflow) rather than sharing identity.
const MAX_RULE_BYTES: usize = 64;
const EMPTY: u8 = 0;
const WRITING: u8 = 1;
const PUBLISHED: u8 = 2;

static STATES: [AtomicU8; SLOTS] = [const { AtomicU8::new(EMPTY) }; SLOTS];
static KEYS: [AtomicU64; SLOTS] = [const { AtomicU64::new(0) }; SLOTS];
static RULE_LENS: [AtomicU8; SLOTS] = [const { AtomicU8::new(0) }; SLOTS];
static RULE_BYTES: [[AtomicU8; MAX_RULE_BYTES]; SLOTS] =
    [const { [const { AtomicU8::new(0) }; MAX_RULE_BYTES] }; SLOTS];
static VALS: [AtomicI64; SLOTS] = [const { AtomicI64::new(0) }; SLOTS];
/// Events dropped because every slot was taken or a rule exceeds the bound.
static OVERFLOW: AtomicU64 = AtomicU64::new(0);

/// Panics naming the failed ghost rule.
#[cold]
#[inline(never)]
#[track_caller]
pub fn fail(rule: &'static str, msg: core::fmt::Arguments<'_>) -> ! {
    panic!("ghost check {rule} failed: {msg}")
}

#[inline]
fn hash_rule(rule: &str) -> u64 {
    // FNV-1a is only a probe-start heuristic; identity is checked byte-for-byte.
    let mut hash = 0xcbf2_9ce4_8422_2325u64;
    for &byte in rule.as_bytes() {
        hash = (hash ^ u64::from(byte)).wrapping_mul(0x0000_0100_0000_01b3);
    }
    hash
}

#[inline]
fn matches(i: usize, rule: &str, key: u64) -> bool {
    let bytes = rule.as_bytes();
    RULE_LENS[i].load(Ordering::Relaxed) as usize == bytes.len()
        && KEYS[i].load(Ordering::Relaxed) == key
        && bytes
            .iter()
            .enumerate()
            .all(|(j, byte)| RULE_BYTES[i][j].load(Ordering::Relaxed) == *byte)
}

#[inline]
fn probe_start(rule: &str, key: u64) -> usize {
    (hash_rule(rule) ^ key) as usize % SLOTS
}

/// Adds `delta` to the counter of `(rule, key)`.
pub fn record(rule: &'static str, key: u64, delta: i64) {
    // A zero delta changes no count; skipping it keeps per-word scan events
    // (`sidecar/cut-bits` of an empty word) from filling the table.
    if delta == 0 {
        return;
    }
    let bytes = rule.as_bytes();
    if bytes.len() > MAX_RULE_BYTES {
        OVERFLOW.fetch_add(1, Ordering::Relaxed);
        return;
    }
    let mut i = probe_start(rule, key);
    for _ in 0..MAX_PROBE {
        match STATES[i].compare_exchange(EMPTY, WRITING, Ordering::AcqRel, Ordering::Acquire) {
            Ok(_) => {
                KEYS[i].store(key, Ordering::Relaxed);
                for (j, byte) in bytes.iter().enumerate() {
                    RULE_BYTES[i][j].store(*byte, Ordering::Relaxed);
                }
                RULE_LENS[i].store(bytes.len() as u8, Ordering::Relaxed);
                VALS[i].fetch_add(delta, Ordering::Relaxed);
                STATES[i].store(PUBLISHED, Ordering::Release);
                return;
            }
            Err(WRITING) => {
                // Publication is a one-way state transition. Acquire pairs with
                // the writer's Release before any payload field is examined.
                let mut state = WRITING;
                for _ in 0..MAX_WRITING_POLLS {
                    state = STATES[i].load(Ordering::Acquire);
                    if state != WRITING {
                        break;
                    }
                    core::hint::spin_loop();
                }
                if state == WRITING {
                    // Do not skip this slot: it may be the same pair. Dropping
                    // avoids creating a duplicate identity if its writer stalls.
                    OVERFLOW.fetch_add(1, Ordering::Relaxed);
                    return;
                }
                if state == PUBLISHED && matches(i, rule, key) {
                    VALS[i].fetch_add(delta, Ordering::Relaxed);
                    return;
                }
                i = (i + 1) % SLOTS;
            }
            Err(PUBLISHED) if matches(i, rule, key) => {
                VALS[i].fetch_add(delta, Ordering::Relaxed);
                return;
            }
            Err(_) => i = (i + 1) % SLOTS,
        }
    }
    // A crowded table drops the event instead of failing an unrelated long run;
    // a harness that checks counts also checks `overflowed() == 0`.
    OVERFLOW.fetch_add(1, Ordering::Relaxed);
}

/// Events dropped on a full table since the last `reset`.
pub fn overflowed() -> u64 {
    OVERFLOW.load(Ordering::Relaxed)
}

/// Current counter of `(rule, key)`; 0 if never recorded.
pub fn count(rule: &'static str, key: u64) -> i64 {
    if rule.len() > MAX_RULE_BYTES {
        return 0;
    }
    let mut i = probe_start(rule, key);
    for _ in 0..MAX_PROBE {
        match STATES[i].load(Ordering::Acquire) {
            WRITING => i = (i + 1) % SLOTS,
            PUBLISHED if matches(i, rule, key) => return VALS[i].load(Ordering::Relaxed),
            EMPTY => return 0,
            _ => i = (i + 1) % SLOTS,
        }
    }
    0
}

/// Clears the table (a harness calls this at the start of each model iteration).
/// The caller must ensure quiescence: no concurrent `record`, `count`, or
/// `reset` calls may be in progress.
pub fn reset() {
    OVERFLOW.store(0, Ordering::Relaxed);
    for i in 0..SLOTS {
        STATES[i].store(EMPTY, Ordering::Relaxed);
        VALS[i].store(0, Ordering::Relaxed);
        KEYS[i].store(0, Ordering::Relaxed);
        RULE_LENS[i].store(0, Ordering::Relaxed);
        for byte in &RULE_BYTES[i] {
            byte.store(0, Ordering::Relaxed);
        }
    }
}
