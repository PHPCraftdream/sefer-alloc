// Several items here are consumed only by the root `sefer-alloc` crate
// (cross-crate re-exports), so the in-crate dead-code lint is a false positive.
#![allow(dead_code)]
#[cfg(feature = "free-lane-own-bank")]
use super::OWN_BANK_TAG;
use super::{SegmentTable, FREE_LIST_CAPACITY, HASH_CAPACITY, SEGMENT_SHIFT};
// The fetch_max sites that consume this static are `alloc-stats`-gated.
#[cfg(feature = "alloc-stats")]
use super::HASH_REMOVE_MAX_SCAN_STEPS;
const _: () = assert!(super::MAX_SEGMENTS < (1usize << SEGMENT_SHIFT));

impl SegmentTable {
    /// AS-1: the tier-1 memo `(key, root)` for the own-free fast lane. A
    /// key equal to the ptr's segment base means `root` is that base.
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        not(feature = "hardened")
    ))]
    #[inline(always)]
    pub fn memo(&self) -> (usize, *mut u8) {
        (self.last_key, self.last_root)
    }

    /// WILD-2: the own-free lane's second chance after a memo miss. An EXACT-base
    /// `own_cache` hit (`cached_root == key`) arms the memo, as
    /// `canonical_base_of_mut` does, and returns the stored root; anything else
    /// (empty slot, another key, a biased Large root) returns `None` and leaves
    /// the table untouched, so the chain re-derives it. No Tier-1 counter is
    /// bumped here: the lane counts an accepted free once, and a rejected one
    /// is counted by the chain's memo hit.
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        not(feature = "hardened")
    ))]
    #[inline(always)]
    pub fn probe_arm(&mut self, key: usize) -> Option<*mut u8> {
        let (cached_key, cached_root) = self.own_cache[Self::index_of(key)];
        if cached_key == key && cached_root.addr() == key {
            self.last_key = key;
            self.last_root = cached_root;
            Some(cached_root)
        } else {
            None
        }
    }

    /// P496 (task #436): PURE read-only exact-base `own_cache` probe. Same
    /// predicate `probe_arm` accepts (`cached_key == key` AND
    /// `cached_root.addr() == key`) but with NO write, no memo arming and no
    /// Tier-1 counters — the diagnostic observer must not perturb the state
    /// it reports. `bench-internals` only: this exists solely for the
    /// route-outcome observer.
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        feature = "bench-internals",
        not(feature = "hardened")
    ))]
    #[inline(always)]
    pub fn own_cache_exact_read(&self, key: usize) -> bool {
        let (cached_key, cached_root) = self.own_cache[Self::index_of(key)];
        cached_key == key && cached_root.addr() == key
    }

    /// Task #247: the own-free lane's third chance, after an `own_cache` miss. An exact
    /// bank hit enters `own_cache`, as a won hash probe does, so that the segment's next
    /// free is an `own_cache` hit again, arms the memo and returns the stored root;
    /// anything else returns `None` and leaves the table untouched. Kept apart from
    /// `probe_arm` so that the `own_cache` hit path of the lane compiles exactly as it
    /// did before the bank.
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        not(feature = "hardened")
    ))]
    #[inline(always)]
    pub fn bank_probe_arm(&mut self, key: usize) -> Option<*mut u8> {
        // Task #362 (bench-internals only): bank-chance lane activation.
        // No-op unless the per-thread bench diagnostic is active.
        #[cfg(feature = "bench-internals")]
        crate::support::counters_impl::lookup_diag::bump_bank_chance();
        let root = self.bank_find(key)?;
        self.own_cache[Self::index_of(key)] = (key, root);
        self.last_key = key;
        self.last_root = root;
        Some(root)
    }

    /// Bank slot index of a segment base address: direct-mapped over
    /// `OWN_BANK_SIZE` segments, like `index_of` over `OWN_CACHE_SIZE`.
    #[inline(always)]
    pub(super) const fn bank_index_of(addr: usize) -> usize {
        (addr >> SEGMENT_SHIFT) & (super::OWN_BANK_SIZE - 1)
    }

    /// Address of bank slot `i`: the bank follows the hash table in the primordial
    /// segment (`OWN_BANK_FOOTPRINT` bytes, zero until filled).
    #[cfg(not(feature = "free-lane-own-bank"))]
    #[inline(always)]
    fn bank_slot_ptr(&self, i: usize) -> *mut (usize, *mut u8) {
        crate::alloc_core::node::Node::offset(
            self.hash_slots as *mut u8,
            super::HASH_FOOTPRINT + i * core::mem::size_of::<(usize, *mut u8)>(),
        ) as *mut (usize, *mut u8)
    }

    /// Exact-base lookup in the bank. A slot stores `(!key, root)`, so the zero
    /// memory of an unfilled slot matches no key, null included.
    #[cfg(not(feature = "free-lane-own-bank"))]
    #[inline(always)]
    pub(super) fn bank_find(&self, key: usize) -> Option<*mut u8> {
        let (stored, root) = crate::alloc_core::node::Node::read_struct::<(usize, *mut u8)>(
            self.bank_slot_ptr(Self::bank_index_of(key)),
        );
        // Task #362 (bench-internals only): bank_find calls/hits, no-op
        // unless the per-thread bench diagnostic is active. Read-only.
        let hit = stored == !key && root.addr() == key;
        #[cfg(feature = "bench-internals")]
        crate::support::counters_impl::lookup_diag::bump_bank_call(hit);
        // Task #362: FLUSH-specific mirror (bank probe calls/hits inside the
        // flush candidate-lookup window; no-op unless the window is open AND
        // the diagnostic is active). Read-only.
        #[cfg(feature = "bench-internals")]
        crate::support::counters_impl::flush_lookup_diag::record_bank_call(hit);
        if hit {
            Some(root)
        } else {
            None
        }
    }

    /// P496 (task #436): PURE read-only exact-base bank probe. Identical
    /// predicate to `bank_find` (`stored == !key` AND `root.addr() == key`)
    /// but WITHOUT the Task #362 `bench-internals` call/hit bumps — a
    /// diagnostic observer must not add counter traffic to the path it
    /// measures. `bench-internals` only.
    #[cfg(all(
        feature = "alloc-global",
        feature = "fastbin",
        feature = "bench-internals",
        not(feature = "hardened"),
        not(feature = "free-lane-own-bank")
    ))]
    #[inline(always)]
    pub fn bank_exact_read(&self, key: usize) -> bool {
        let (stored, root) = crate::alloc_core::node::Node::read_struct::<(usize, *mut u8)>(
            self.bank_slot_ptr(Self::bank_index_of(key)),
        );
        stored == !key && root.addr() == key
    }

    /// Record a won exact-base probe (`root.addr() == key`) in the bank.
    #[cfg(not(feature = "free-lane-own-bank"))]
    #[inline(always)]
    pub(super) fn bank_fill(&mut self, key: usize, root: *mut u8) {
        crate::alloc_core::node::Node::write_struct::<(usize, *mut u8)>(
            self.bank_slot_ptr(Self::bank_index_of(key)),
            (!key, root),
        );
    }

    /// Evict the bank entry holding this canonical root (in lockstep with
    /// `hash_remove` and `own_cache_clear`).
    #[cfg(not(feature = "free-lane-own-bank"))]
    #[inline]
    pub(super) fn bank_clear(&mut self, base: *mut u8) {
        let slot = self.bank_slot_ptr(Self::bank_index_of(base.addr()));
        let (_, root) = crate::alloc_core::node::Node::read_struct::<(usize, *mut u8)>(slot);
        if root == base {
            crate::alloc_core::node::Node::write_struct::<(usize, *mut u8)>(
                slot,
                (0, core::ptr::null_mut()),
            );
        }
    }

    /// `free-lane-own-bank`: address of compact bank slot `i`, same base as above.
    #[cfg(feature = "free-lane-own-bank")]
    #[inline(always)]
    fn bank_slot_ptr(&self, i: usize) -> *mut *mut u8 {
        crate::alloc_core::node::Node::offset(
            self.hash_slots as *mut u8,
            super::HASH_FOOTPRINT + i * core::mem::size_of::<*mut u8>(),
        ) as *mut *mut u8
    }

    /// `free-lane-own-bank`: the root of the Small/Primordial segment at segment
    /// base address `key`, or `None`. A slot is that root advanced to the last
    /// byte of its segment, so one compare decides, an empty (null) slot matches
    /// nothing, and the root keeps the provenance it was registered with.
    #[cfg(feature = "free-lane-own-bank")]
    #[inline(always)]
    pub fn own_bank_root(&self, key: usize) -> Option<*mut u8> {
        let last = crate::alloc_core::node::Node::read_struct::<*mut u8>(
            self.bank_slot_ptr(Self::bank_index_of(key)),
        );
        if last.addr() != key | OWN_BANK_TAG {
            return None;
        }
        Some(last.wrapping_sub(OWN_BANK_TAG))
    }

    /// Exact-base lookup: `own_bank_root`, refusing a key that is not a base.
    #[cfg(feature = "free-lane-own-bank")]
    #[inline(always)]
    pub(super) fn bank_find(&self, key: usize) -> Option<*mut u8> {
        let found = self.own_bank_root(key).filter(|root| root.addr() == key);
        // The same bench-internals counters as the pair-encoded `bank_find`.
        #[cfg(feature = "bench-internals")]
        crate::support::counters_impl::lookup_diag::bump_bank_call(found.is_some());
        #[cfg(feature = "bench-internals")]
        crate::support::counters_impl::flush_lookup_diag::record_bank_call(found.is_some());
        found
    }

    /// Compact-bank form of the pure read-only exact-base probe.
    #[cfg(all(
        feature = "free-lane-own-bank",
        feature = "alloc-global",
        feature = "fastbin",
        feature = "bench-internals",
        not(feature = "hardened")
    ))]
    #[inline(always)]
    pub fn bank_exact_read(&self, key: usize) -> bool {
        self.own_bank_root(key)
            .is_some_and(|root| root.addr() == key)
    }

    /// Record a won exact-base probe (`root.addr() == key`) in the bank.
    #[cfg(feature = "free-lane-own-bank")]
    #[inline(always)]
    pub(super) fn bank_fill(&mut self, key: usize, root: *mut u8) {
        debug_assert_eq!(root.addr(), key);
        crate::alloc_core::node::Node::write_struct::<*mut u8>(
            self.bank_slot_ptr(Self::bank_index_of(key)),
            root.wrapping_add(OWN_BANK_TAG),
        );
    }

    /// Evict the bank entry holding this canonical root (in lockstep with
    /// `hash_remove` and `own_cache_clear`).
    #[cfg(feature = "free-lane-own-bank")]
    #[inline]
    pub(super) fn bank_clear(&mut self, base: *mut u8) {
        let slot = self.bank_slot_ptr(Self::bank_index_of(base.addr()));
        if crate::alloc_core::node::Node::read_struct::<*mut u8>(slot)
            == base.wrapping_add(OWN_BANK_TAG)
        {
            crate::alloc_core::node::Node::write_struct::<*mut u8>(slot, core::ptr::null_mut());
        }
    }

    /// Direct-mapped `own_cache` index of a segment base address (`cache_index` on
    /// a bare address: the own-free lane holds one, not a pointer).
    #[inline(always)]
    pub(super) const fn index_of(addr: usize) -> usize {
        (addr >> SEGMENT_SHIFT) & (super::OWN_CACHE_SIZE - 1)
    }

    // -------------------------------------------------------------------
    // OPT-B — open-addressing hash table helpers
    //
    // The hash table lives in the primordial segment immediately after the
    // slots array. Capacity = HASH_CAPACITY (a power of two). Two-state
    // encoding (backward-shift deletion — R4-8/N3 — never leaves tombstones):
    //   - null_mut()  → empty  (stops a probe chain)
    //   - other       → numeric payload key plus slot id+1 in low bits.
    //
    // All reads/writes go through the `node` seam, keeping this file
    // safe while meeting the crate's unsafe-confinement requirement.
    // -------------------------------------------------------------------

    /// Hash a segment base to an initial slot index.
    ///
    /// `base` is SEGMENT-aligned, so its low `SEGMENT_SHIFT` bits are zero.
    /// Right-shifting by `SEGMENT_SHIFT` gives a dense integer key (one key
    /// per segment in the virtual address space). We mask to `HASH_CAPACITY - 1`
    /// for a fast modulo (power-of-two capacity).
    #[inline(always)]
    fn hash_index(base: *mut u8) -> usize {
        let key = base.addr() >> SEGMENT_SHIFT;
        (key ^ (key >> 13) ^ (key >> 26)) & (HASH_CAPACITY - 1)
    }

    /// Address of hash slot `i`. Pure pointer arithmetic through the `node` seam.
    #[inline(always)]
    fn hash_slot_ptr(&self, i: usize) -> *mut *mut u8 {
        crate::alloc_core::node::Node::offset(
            self.hash_slots as *mut u8,
            i * core::mem::size_of::<*mut u8>(),
        ) as *mut *mut u8
    }

    /// Read the value stored at hash slot `i`.
    #[inline(always)]
    fn hash_slot_read(&self, i: usize) -> *mut u8 {
        crate::alloc_core::node::Node::read_struct::<*mut u8>(self.hash_slot_ptr(i))
    }

    /// Write `value` into hash slot `i`.
    #[inline]
    fn hash_slot_write(&mut self, i: usize, value: *mut u8) {
        crate::alloc_core::node::Node::write_struct::<*mut u8>(self.hash_slot_ptr(i), value);
    }

    /// Insert `base` into the hash table using linear probing.
    ///
    /// Scans forward from `hash_index(base)` (with wrap-around) until an empty
    /// slot is found, then writes `base` there.
    ///
    /// **Precondition:** the caller guarantees `base` is not already in the
    /// table AND at least one empty slot exists (load factor ≤ 50%).
    ///
    /// # Safety
    ///
    /// The inserted value becomes this table's canonical root for `base`'s
    /// address: safe lookups (`canonical_base_of`) return it verbatim, so it
    /// must either be a genuine segment base registered under the owner's
    /// `register`/`register_payload` contracts (valid provenance over the
    /// live segment) or a synthetic address key that NO safe sink ever
    /// dereferences.
    #[cfg_attr(not(feature = "internals"), allow(dead_code))]
    #[inline(always)]
    #[allow(unsafe_code)]
    pub unsafe fn hash_insert(&mut self, base: *mut u8) {
        // SAFETY: caller contract — see `# Safety` above.
        let start = Self::hash_index(base);
        let mut i = start;
        loop {
            let entry = self.hash_slot_read(i);
            if entry.is_null() {
                // Empty slot: this slot is available.
                self.hash_slot_write(i, base);
                return;
            }
            i = (i + 1) & (HASH_CAPACITY - 1);
            // Under the load-factor ≤ 50% guarantee we will always find a
            // free slot before wrapping all the way around. The loop must
            // terminate: at least HASH_CAPACITY/2 slots are empty.
            debug_assert!(i != start, "hash table full — load factor exceeded");
        }
    }
    /// One numeric payload key + slot id in one word; canonical pointers live
    /// only in owner slots. Low segment bits are available for id+1.
    pub(super) fn hash_insert_identity(&mut self, key: *mut u8, id: u32) {
        let encoded = core::ptr::without_provenance_mut(key.addr() | (id as usize + 1));
        let mut index = Self::hash_index(key);
        while !self.hash_slot_read(index).is_null() {
            index = (index + 1) & (HASH_CAPACITY - 1);
        }
        self.hash_slot_write(index, encoded);
    }

    /// Remove `base` from the hash table using **backward-shift deletion**
    /// (R4-8/N3). This is the classic technique for open-addressing linear-
    /// probing tables: deleting an entry by writing a tombstone would leave a
    /// hole that future `hash_contains` probes must skip, and without periodic
    /// rebuild those holes accumulate forever (the original W2 perf-metastable
    /// collapse). Backward-shift deletion instead REPAIRS the probe chain at
    /// delete time, leaving a clean empty slot — so no tombstones ever exist,
    /// and no rebuild is ever needed.
    ///
    /// The cost is bounded by the CURRENT cluster length (the run of live
    /// entries that probed past `i`), NOT by `HASH_CAPACITY` — and it is paid
    /// as a normal part of every delete, not as a periodic O(`HASH_CAPACITY`)
    /// spike concentrated on one unlucky call (the N3 tail-latency regression).
    ///
    /// ## The shift-eligibility condition (the correctness crux)
    ///
    /// After nulling the slot at index `i` (the removed entry), we walk forward
    /// from `i+1`. For each subsequent live entry `e` at index `j`, we must
    /// decide: can `e` be moved back to fill the hole at `hole`, or must it
    /// stay where it is? The rule is:
    ///
    /// **`e` is eligible to move back to `hole` iff `e` does NOT probe over
    /// `hole` on its way to `j`** — i.e., moving `e` to `hole` does not skip
    /// its own ideal bucket. Measure both distances FORWARD, mod `HASH_CAPACITY`
    /// (call it `C`): `dist_to_hole = (hole - home_e) mod C` and
    /// `dist_to_j = (j - home_e) mod C`. `e` is eligible iff
    /// `dist_to_hole <= dist_to_j` — i.e. `hole` is reached from `home_e` no
    /// later than `j` is. (Equality would imply `hole == j`, which never occurs
    /// — `hole` always trails `j` by ≥ 1 along the walk.) When eligible, we copy
    /// `e` to `hole`, and `j` becomes the new `hole`; we then continue scanning
    /// forward from `j+1` to fill the new hole. When NOT eligible, `e` stays and
    /// we scan forward from `j+1` (the hole at the OLD position is still open).
    ///
    /// Why this preserves `hash_contains` for EVERY key: a future probe for `e`
    /// starts at `home_e` and walks forward. Pre-shift it would pass through
    /// `hole` (then `hole+1..j`) to reach `e` at `j`. Post-shift `e` is at
    /// `hole`, which is strictly EARLIER in probe order than `j` and still at
    /// or after `home_e` (that is exactly the eligibility check), so the probe
    /// still finds `e` — and finds it sooner. A key `e'` that probed PAST `j`
    /// also probed past `hole` (since `hole` is before `j`), so moving the live
    /// entry at `j` to `hole` does not insert a gap into `e'`'s probe chain —
    /// the chain is contiguous live entries from `home_e'` to `e'`, and we only
    /// ever relocate an entry to an earlier-or-equal probe position within that
    /// same contiguous run. The final empty slot (where the shift ends) is the
    /// gap that was ALWAYS there at the end of the cluster — it just moved left.
    ///
    /// Only called under `alloc-decommit` or `alloc-xthread` (from `recycle`
    /// and `unregister`); the lint is suppressed for builds with neither, to
    /// keep the code uniform.
    #[cfg_attr(
        not(any(feature = "alloc-decommit", feature = "alloc-xthread")),
        allow(dead_code)
    )]
    pub(super) fn hash_remove(&mut self, base: *mut u8) {
        let start = Self::hash_index(base);
        let mask = HASH_CAPACITY - 1;
        let mut i = start;
        // R23-6 (task #375): count of probe/scan steps THIS call takes, both
        // phases (find + backward-shift) combined — the exact quantity the
        // "no single delete does O(HASH_CAPACITY) work" claim is about. Local
        // to this call; folded into the process-wide max at the end.
        #[cfg(feature = "alloc-stats")]
        let mut steps: u64 = 0;
        // 1. Find the slot currently holding `base`.
        loop {
            let entry = self.hash_slot_read(i);
            if entry.is_null() {
                // Empty slot: probe chain terminates; base is not present.
                // Defensive no-op (caller bug) — do not corrupt the table.
                return;
            }
            if entry.addr() & !((1 << SEGMENT_SHIFT) - 1) == base.addr() {
                break;
            }
            // A different live entry: skip and continue probing.
            i = (i + 1) & mask;
            #[cfg(feature = "alloc-stats")]
            {
                steps += 1;
            }
            debug_assert!(i != start, "hash_remove looped without finding base");
        }
        // 2. Backward-shift deletion: fill the hole at `i` by pulling later
        //    entries in the cluster back, preserving every probe chain. `hole`
        //    is the gap in the probe chain we are filling; physically slot
        //    `hole` may still hold a STALE value (the removed `base`, or a
        //    just-moved entry's old copy) until it is overwritten or nulled —
        //    it is never re-read as a candidate, because `j` only walks forward
        //    past it. `j` scans forward for a candidate to fill `hole`.
        let mut hole = i;
        let mut j = (i + 1) & mask;
        loop {
            let entry = self.hash_slot_read(j);
            if entry.is_null() {
                // End of the cluster — nothing more to shift. The slot at
                // `hole` stays empty, which is the correct terminal state.
                break;
            }
            // Eligibility: can `entry` (whose ideal slot is `home`) legally
            // occupy `hole`? `entry` is eligible iff `hole` lies in the closed
            // probe interval [home, j] (mod C) — i.e. moving it to `hole` does
            // not place it before its own ideal bucket. Measure both distances
            // FORWARD (mod C): `entry` is eligible iff the distance from `home`
            // to `hole` is <= the distance from `home` to `j`. (Equal only when
            // `hole == j`, which never occurs since `hole < j` along the walk.)
            let home = Self::hash_index(entry);
            let dist_hole = (hole.wrapping_sub(home)) & mask;
            let dist_j = (j.wrapping_sub(home)) & mask;
            let eligible = dist_hole <= dist_j;

            if eligible {
                // Move `entry` back to `hole`; the vacated slot `j` becomes
                // the new hole for the next iteration.
                self.hash_slot_write(hole, entry);
                hole = j;
            }
            j = (j + 1) & mask;
            #[cfg(feature = "alloc-stats")]
            {
                steps += 1;
            }
            debug_assert!(
                j != i,
                "hash_remove backward-shift looped — no empty slot found in cluster"
            );
        }
        // 3. The final hole is genuinely empty now (nothing shifted into it).
        self.hash_slot_write(hole, core::ptr::null_mut());
        // R23-6: fold this call's step count into the process-wide max (a
        // relaxed compare-exchange loop — `fetch_max` is not available pre-
        // 1.45-independent of MSRV concerns here, but the crate already uses
        // plain AtomicU64; use `fetch_max`, stable since Rust 1.45).
        #[cfg(feature = "alloc-stats")]
        {
            HASH_REMOVE_MAX_SCAN_STEPS.fetch_max(steps, core::sync::atomic::Ordering::Relaxed);
        }
    }

    /// Check whether `base` is present in the hash table (O(1) average).
    ///
    /// Scans forward from `hash_index(base)` until:
    /// - `base` is found → returns `true`
    /// - an empty slot (`null_mut()`) is reached → returns `false`
    ///
    /// Backward-shift deletion (R4-8/N3) guarantees every non-live slot is
    /// genuinely empty (no tombstones), so an empty slot unambiguously
    /// terminates the probe — a `false` result is always correct.
    // R6-T16: exercised via the internals hash harness and tests; production
    // lookups go through `canonical_base_of`.
    #[cfg_attr(not(feature = "internals"), allow(dead_code))]
    #[inline(always)]
    pub(super) fn hash_contains(&self, base: *mut u8) -> bool {
        self.hash_find(base).is_some()
    }

    /// Resolve a numeric payload key through its owner slot. The returned
    /// canonical pointer comes only from allocator-owned slot storage.
    #[inline(always)]
    pub(super) fn hash_find(&self, base: *mut u8) -> Option<*mut u8> {
        let start = Self::hash_index(base);
        let mut i = start;
        loop {
            let entry = self.hash_slot_read(i);
            if entry.is_null() {
                // Empty slot: the probe chain ends here; base is not present.
                return None;
            }
            if entry.addr() & !((1 << SEGMENT_SHIFT) - 1) == base.addr() {
                let id = entry.addr() & ((1 << SEGMENT_SHIFT) - 1);
                let root = if id == 0 { entry } else { self.base_at(id - 1) };
                // A stale identity with an empty slot is not live membership.
                return (!root.is_null()).then_some(root);
            }
            // A different live entry: skip and continue.
            i = (i + 1) & (HASH_CAPACITY - 1);
            if i == start {
                // Wrapped all the way around without finding base or an empty
                // slot. This can only happen if the table is completely full of
                // live entries. Under the guaranteed ≤ 50% load factor this
                // cannot occur, but handle it defensively.
                return None;
            }
        }
    }

    /// PERF-P2 (Э3): read-only membership test that NEVER touches the cache
    /// (no fill), for `&self` contexts (test-only `dbg_*` accessors, census).
    /// Same result as `contains_base` — it just skips the remember-proven
    /// fill. Kept separate so the read-only surface does not require `&mut`.
    // R6-T16: internals diag readers only.
    #[cfg_attr(not(feature = "internals"), allow(dead_code))]
    #[inline(always)]
    pub fn contains_base_ro(&self, base: *mut u8) -> bool {
        self.canonical_base_of(base).is_some()
    }

    /// P591: the magazine flush's per-run root lookup. A scattered flush (the
    /// G1 `growmix` shape: eight blocks in eight segments) misses the memo and
    /// the 32-entry `own_cache` on almost every run, and
    /// [`canonical_base_of`](Self::canonical_base_of) then pays a full
    /// open-addressing `hash_find` (a 64 KiB table, two dependent loads). A
    /// registered Small segment is entered in the bank (8 KiB of direct-mapped
    /// exact-base entries: 512, or 1024 under `free-lane-own-bank`) at
    /// registration and removed in lockstep with
    /// the hash entry, and the bank's stored root is the very pointer
    /// `register` wrote into the slot array that `hash_find` resolves to. So
    /// the bank answers first, after the one-compare memo, with the same
    /// canonical root; any bank miss (a direct-map collision, a Primordial or
    /// biased root) takes the unchanged `canonical_base_of` chain. Read-only
    /// (`&self`), no fill: the result is exactly `canonical_base_of(key)`.
    ///
    /// Under `bench-internals` it IS `canonical_base_of`, whose per-lookup
    /// diagnostics (memo / `own_cache` / bank classification) it must not
    /// bypass.
    #[inline(always)]
    pub fn canonical_base_of_flush(&self, key: *mut u8) -> Option<*mut u8> {
        #[cfg(feature = "bench-internals")]
        {
            self.canonical_base_of(key)
        }
        #[cfg(not(feature = "bench-internals"))]
        {
            if self.last_key == key.addr() {
                return Some(self.last_root);
            }
            if let Some(root) = self.bank_find(key.addr()) {
                return Some(root);
            }
            self.canonical_base_of_cold(key)
        }
    }

    /// The bank-miss tail of [`canonical_base_of_flush`](Self::canonical_base_of_flush):
    /// the unchanged `canonical_base_of` chain, out of line so the flush loop
    /// does not keep its table-field loads (the `own_cache` / hash / slot
    /// arrays) live across the hot memo-and-bank path.
    #[cfg(not(feature = "bench-internals"))]
    #[cold]
    #[inline(never)]
    fn canonical_base_of_cold(&self, key: *mut u8) -> Option<*mut u8> {
        self.canonical_base_of(key)
    }

    /// P611 C1 (`flush-mix`): exact-base root resolution for the batched overflow
    /// flush: memo -> exact-base bank -> hash only after the memo and the bank
    /// both missed. Available in every feature set (including `bench-internals`)
    /// so the diagnostic variant measures the production lookup order; read-only,
    /// result equals `canonical_base_of(key)`. Returns `(root, hash_used)` where
    /// `hash_used` is true iff the hash fallback ran.
    #[cfg(feature = "flush-mix")]
    #[inline(always)]
    pub fn canonical_base_of_mix(&self, key: *mut u8) -> (Option<*mut u8>, bool) {
        if self.last_key == key.addr() {
            return (Some(self.last_root), false);
        }
        if let Some(root) = self.bank_find_mix(key.addr()) {
            return (Some(root), false);
        }
        (self.hash_find(key), true)
    }

    /// P611 C1 (`flush-mix`): pure read-only exact-base bank probe. Identical
    /// predicate to `bank_find` (`stored == !key` AND `root.addr() == key`)
    /// but WITHOUT its `bench-internals` diagnostic bumps — the diagnostic
    /// variant must not add counter traffic to the path it measures.
    #[cfg(all(feature = "flush-mix", not(feature = "free-lane-own-bank")))]
    #[inline(always)]
    fn bank_find_mix(&self, key: usize) -> Option<*mut u8> {
        let (stored, root) = crate::alloc_core::node::Node::read_struct::<(usize, *mut u8)>(
            self.bank_slot_ptr(Self::bank_index_of(key)),
        );
        if stored == !key && root.addr() == key {
            Some(root)
        } else {
            None
        }
    }

    /// `bank_find_mix` over the compact bank of `free-lane-own-bank`.
    #[cfg(all(feature = "flush-mix", feature = "free-lane-own-bank"))]
    #[inline(always)]
    fn bank_find_mix(&self, key: usize) -> Option<*mut u8> {
        self.own_bank_root(key).filter(|root| root.addr() == key)
    }

    /// MEASUREMENT-ONLY (R23-3, task #372): call the Tier-2 open-addressing
    /// probe DIRECTLY, unconditionally skipping the Tier-1 `own_cache` check
    /// that `contains_base`/`contains_base_ro` always try first. This exists
    /// solely so `benches/perf_gate_iai.rs` can isolate Tier-2's own
    /// instruction cost, which `contains_base`'s existing Tier-1-hit-shaped
    /// benches (R22-17/R23-1) cannot show: this crate's benched workloads
    /// stay within `OWN_CACHE_SIZE` concurrently-hot segments, so every
    /// `contains_base` call after the first is a Tier-1 hit and Tier-2 never
    /// runs. `cache_index(base) = (base >> SEGMENT_SHIFT) & (OWN_CACHE_SIZE - 1)`
    /// depends only on the segment's OS-assigned virtual address
    /// (`mmap`/`VirtualAlloc` decide it, not this allocator), so a benchmark
    /// cannot portably force a Tier-2 hit just by touching more than
    /// `OWN_CACHE_SIZE` distinct segments — the OS
    /// might still lay them out so all their cache indices collide or spread
    /// favourably. Calling `hash_contains` directly sidesteps that
    /// non-determinism entirely: it measures Tier-2's real, unconditional
    /// cost on the exact same data the production probe would (a genuinely
    /// registered base), regardless of address layout.
    ///
    /// This is the SAME `hash_contains` production routine `contains_base`
    /// falls through to on a Tier-1 miss — not an alternate/reimplemented
    /// probe — just invoked without the Tier-1 guard in front of it. It
    /// takes `&self` (no cache fill), matching `contains_base_ro`'s
    /// resource-cheap surface — a bench does not need `&mut` to measure this.
    /// Unconditional (no feature gate), mirroring `contains_base`/
    /// `contains_base_ro` immediately above, which are themselves ungated.
    #[doc(hidden)]
    #[inline(always)]
    pub fn dbg_hash_contains_only(&self, base: *mut u8) -> bool {
        self.hash_contains(base)
    }
}

impl SegmentTable {
    // -------------------------------------------------------------------
    // Task #135 (Part 1) — O(1) free-list of recycled slot indices.
    //
    // A plain stack (LIFO) of `u32` slot indices, carved in the primordial
    // segment right after the hash table. Invariant: an index is on the
    // free-list IF AND ONLY IF the corresponding `slots[index]` is currently
    // NULL. `unregister`/`recycle` push (after NULLing the slot); `register`
    // pops (before writing the new base into the slot). Both call sites are
    // guarded so an index is pushed at most once per NULL transition (see
    // their `current == base` / `current != base` checks), so the free-list
    // never holds a duplicate entry and never holds an index whose slot is
    // actually live.
    // -------------------------------------------------------------------

    /// Address of free-list entry `i`. Pure pointer arithmetic through the
    /// `node` seam.
    #[inline(always)]
    pub(super) fn free_list_slot_ptr(&self, i: usize) -> *mut u32 {
        crate::alloc_core::node::Node::offset(
            self.free_list as *mut u8,
            i * core::mem::size_of::<u32>(),
        ) as *mut u32
    }

    /// Push `idx` onto the free-list stack. Caller's invariant: `idx`'s slot
    /// was just NULLed (transitioned live → recyclable) and is not already on
    /// the free-list — see the guarded call sites in `unregister`/`recycle`.
    #[inline]
    pub(super) fn free_list_push(&mut self, idx: u32) {
        let top = crate::alloc_core::node::Node::read_u32(self.free_top as *const u32);
        debug_assert!(
            (top as usize) < FREE_LIST_CAPACITY,
            "free-list overflow — more recycled slots than MAX_SEGMENTS"
        );
        let slot = self.free_list_slot_ptr(top as usize);
        crate::alloc_core::node::Node::write_u32(slot, idx);
        crate::alloc_core::node::Node::write_u32(self.free_top, top + 1);
    }

    /// SC-6: the slot `register` will fill: the next recycled index when the
    /// free-list is non-empty (`free_list_pop` returns it), else `count`.
    #[cfg(feature = "alloc-global")]
    pub(super) fn next_register_slot(&self, has_free: bool) -> u32 {
        if !has_free {
            return self.count();
        }
        let top = crate::alloc_core::node::Node::read_u32(self.free_top as *const u32);
        crate::alloc_core::node::Node::read_u32(self.free_list_slot_ptr(top as usize - 1))
    }

    /// Pop the most-recently-recycled index off the free-list, or `None` if
    /// it is empty. O(1).
    #[inline]
    pub(super) fn free_list_pop(&mut self) -> Option<u32> {
        let top = crate::alloc_core::node::Node::read_u32(self.free_top as *const u32);
        if top == 0 {
            return None;
        }
        let new_top = top - 1;
        let slot = self.free_list_slot_ptr(new_top as usize);
        let idx = crate::alloc_core::node::Node::read_u32(slot);
        crate::alloc_core::node::Node::write_u32(self.free_top, new_top);
        Some(idx)
    }
}
