//! T703 — first-owner-call ingress sweep harness (Small remote frees).
//!
//! Measures the owner's FIRST allocating call after a foreign free wave
//! (`AllocCore::process_ingress`) plus the following timed owner calls —
//! 4096 allocations total, the first being the sweep call — one cell per
//! process through `#[global_allocator]`. Arms:
//! `production`, `production-fast`, `production{,-fast},internals,
//! bench-internals` (oracle), `production` + `--cfg t703_mimalloc`.
//!
//! argv `SEGMENTS WAVE POSITION SIZE`: SEGMENTS ∈ {4,16,64} freed
//! segments; WAVE dense (every block) / sparse (even stride,
//! `ceil(4096/SEGMENTS)` per segment); POSITION first/last/none = slot
//! order of the requested-class segment, established by FILL ORDER
//! (registration order — never by comparing virtual addresses); SIZE ∈
//! {64,1024}. Decoys hold a different class (256 B), so a drained decoy
//! slot never matches.
//!
//! Threads: the owner (fill, validation, timed calls) on a fresh
//! `thread::scope` thread; `main` is the FREER. All channels are
//! `sync_channel(1)`, pre-created on `main`; `SystemArray` ownership
//! moves through them (no raw-pointer handoff, no barriers). Senders
//! drop on ALL owner exit paths (Ok / validation Err / panic), so
//! failures disconnect instead of hanging; the owner spins on try_recv
//! for the release (a parking receive could allocate in the owner).
//!
//! Grouping (sefer arms): per class, sync to a refill via
//! `AllocCore::segments_reserved_total()` — single allocations kept live
//! UNRECORDED until the counter increments (a refill just happened),
//! then `REFILL_N - 1` more drain that refill; membership starts only
//! afterwards, in COMPLETE `REFILL_N` batches recorded AS ISSUED (pops
//! ASCEND within each carve run — MAG `reverse_slots`, so no
//! reversing; a mixed batch may revisit the previous base, which the
//! per-base accumulator coalesces). The unrecorded sync prefix makes
//! each class's FIRST observed base partial — it is skipped per class.
//! Bases are grouped GLOBALLY in first-appearance order, addresses never
//! sorted; selection takes per-class quota (exactly 1 requested unless
//! `none`, exactly `decoy_groups` decoys) among FULL PURE bases;
//! `fill_class` stops after a whole batch once distinct bases reach
//! want+2 (first + wanted + overshoot). NO `absorb_refill_bin` — only
//! the ingress sweep can serve the timed call. FULL = contiguous
//! stride-`size` blocks from the first recorded offset with < `size`
//! bytes left in the segment (header geometry not hard-coded).
//!
//! Pre-timing validation (no allocator-under-test allocation): actual
//! wave-pointer membership; exact per-base dense/sparse occupancy
//! (injective stride); class disjointness; placement by fill order.
//! Violations fail BEFORE timing. The oracle arm asserts the sweep
//! observers (`processed` == 1 first / SEGMENTS last+none, `found` == 1
//! first+last / 0 none; both diagnostic profiles); clean arms print the
//! fields BLANK. Output: one headerless CSV line `segments,wave,
//! position,size,longest_ns,p99_ns,p999_ns,cycle_ns,processed,found`;
//! no `format!` or statistics in timed regions. Measurement only.

use std::alloc::{GlobalAlloc, Layout, System};
use std::process::ExitCode;
use std::sync::mpsc::sync_channel;
use std::time::Instant;

#[cfg(not(t703_mimalloc))]
#[global_allocator]
static GLOBAL: sefer_alloc::SeferAlloc =
    sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
#[cfg(t703_mimalloc)]
#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

/// Segment base alignment (`segment_base_of_ptr`, sefer-platform).
const SEGMENT_BYTES: usize = 4 * 1024 * 1024;
/// Decoy class: a different small class than either requested size.
const DECOY_SIZE: usize = 256;
/// Timed owner allocations (sample 0 = the sweep call).
const TIMED_CALLS: usize = 4096;
/// Magazine refill depth of a class miss: `FREE_PARK_CAP[c] ==
/// clamp(REFILL_BYTE_BUDGET / block_size, 1, TCACHE_CAP)` (`state/
/// tcache.rs`): 16 in production, 64 in production-fast (`small-lane-
/// batch`: FREE_PARK_CAP 128/64 clamped by XFER_CAP = 64).
#[cfg(not(t703_mimalloc))]
#[cfg(all(feature = "small-lane-batch", not(feature = "hardened")))]
const REFILL_N: usize = 64;
#[cfg(not(t703_mimalloc))]
#[cfg(not(all(feature = "small-lane-batch", not(feature = "hardened"))))]
const REFILL_N: usize = 16;
/// Alignment of every workload layout.
const WORKLOAD_ALIGN: usize = 16;
/// Max sampled percentile (p99.9) in per-mille units (999 = 99.9%).
const P999_MILLI: u64 = 999;
/// P99 in per-mille units (990 = 99.0%).
const P99_MILLI: u64 = 990;
/// Max distinct bases tracked globally (asserted, not grown).
#[cfg(not(t703_mimalloc))]
const MAX_BASES: usize = 128;
/// `sefer_oracle` arm ONLY; others print blank fields.
const ORACLE: bool = cfg!(all(
    not(t703_mimalloc),
    feature = "internals",
    feature = "bench-internals"
));

#[derive(Clone, Copy, PartialEq, Eq)]
enum Wave {
    Dense,
    Sparse,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Position {
    First,
    Last,
    None,
}

impl Wave {
    fn parse(s: &str) -> Option<Wave> {
        match s {
            "dense" => Some(Wave::Dense),
            "sparse" => Some(Wave::Sparse),
            _ => None,
        }
    }
    fn name(self) -> &'static str {
        match self {
            Wave::Dense => "dense",
            Wave::Sparse => "sparse",
        }
    }
}

impl Position {
    fn parse(s: &str) -> Option<Position> {
        match s {
            "first" => Some(Position::First),
            "last" => Some(Position::Last),
            "none" => Some(Position::None),
            _ => None,
        }
    }
    fn name(self) -> &'static str {
        match self {
            Position::First => "first",
            Position::Last => "last",
            Position::None => "none",
        }
    }
}

/// Fixed-capacity `usize` array backed by `std::alloc::System` (never
/// the allocator under test). `&mut`-only writes; NO `Sync`: the value
/// MOVES between threads — one owning thread at every instant, each
/// move the happens-before edge.
struct SystemArray {
    ptr: *mut usize,
    len: usize,
    filled: usize,
    layout: Layout,
}

// SAFETY: live System memory owned exclusively by this value until Drop;
// the value only MOVES between threads (channel send/recv, join return),
// never shared by reference across a boundary, so each move transfers
// exclusive ownership and provides the happens-before edge. No `Sync`.
unsafe impl Send for SystemArray {}

impl SystemArray {
    fn new(len: usize) -> SystemArray {
        assert!(len > 0, "SystemArray: zero-length storage");
        let byte_len = len
            .checked_mul(core::mem::size_of::<usize>())
            .expect("SystemArray: host byte length overflow");
        let layout = Layout::from_size_align(byte_len, core::mem::align_of::<usize>())
            .expect("SystemArray: invalid host layout");
        // SAFETY: valid nonzero layout; System returns null on failure.
        let raw = unsafe { System.alloc(layout) };
        assert!(!raw.is_null(), "SystemArray: allocation failed");
        SystemArray {
            ptr: raw.cast::<usize>(),
            len,
            filled: 0,
            layout,
        }
    }

    /// Append one slot (sequential-fill asserted; only store path).
    fn push(&mut self, value: usize) {
        assert!(self.filled < self.len, "SystemArray::push: over capacity");
        let index = self.filled;
        // SAFETY: index is bounds-checked above and the slot is inside the
        // live System allocation; ptr::write does not read the slot.
        unsafe { self.ptr.add(index).write(value) };
        self.filled = index + 1;
    }

    /// Read an initialized slot (only post-ownership-transfer).
    fn get(&self, index: usize) -> usize {
        assert!(
            index < self.filled,
            "SystemArray::get: slot not initialized"
        );
        // SAFETY: index < filled <= len, slot inside the live allocation.
        unsafe { self.ptr.add(index).read() }
    }
}

impl Drop for SystemArray {
    fn drop(&mut self) {
        // SAFETY: the pointer and exact layout stored at construction.
        unsafe { System.dealloc(self.ptr.cast(), self.layout) };
    }
}

/// Wave handoff owner → freer: SystemArray OWNERSHIP via `sync_channel(1)`.
struct WaveHandoff {
    req: SystemArray,
    decoy: SystemArray,
}

/// Observer snapshot; `None` without observers.
#[cfg(not(t703_mimalloc))]
fn sweep_counters() -> Option<(u64, u64)> {
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    {
        Some(GLOBAL.dbg_ingress_sweep_counters())
    }
    #[cfg(not(all(feature = "internals", feature = "bench-internals")))]
    {
        None
    }
}

#[cfg(t703_mimalloc)]
fn sweep_counters() -> Option<(u64, u64)> {
    None
}

/// Actual aligned segment base (`segment_base_of_ptr`, sefer-platform).
#[cfg(not(t703_mimalloc))]
fn segment_base(addr: usize) -> usize {
    addr & !(SEGMENT_BYTES - 1)
}

/// Wave pointer count bound for the freed groups.
fn wave_capacity(size: usize, groups: usize, sparse_per: usize, wave: Wave) -> usize {
    match wave {
        Wave::Dense => groups * (SEGMENT_BYTES / size + 2),
        Wave::Sparse => groups * sparse_per,
    }
}

/// Fill host capacity: `groups` full segments + first partial base +
/// overshoot/crossing bases + sync batch, in whole-batch units.
#[cfg(not(t703_mimalloc))]
fn fill_capacity(size: usize, groups: usize) -> usize {
    (groups + 3) * (SEGMENT_BYTES / size + 2) + 4 * REFILL_N
}

/// Per-base accumulator for one class fill (stack-resident, bounded).
#[cfg(not(t703_mimalloc))]
struct BaseAcc {
    base: [usize; MAX_BASES],
    first_off: [usize; MAX_BASES],
    count: [usize; MAX_BASES],
    len: usize,
}

#[cfg(not(t703_mimalloc))]
impl BaseAcc {
    fn new() -> BaseAcc {
        BaseAcc {
            base: [0; MAX_BASES],
            first_off: [0; MAX_BASES],
            count: [0; MAX_BASES],
            len: 0,
        }
    }

    /// Record one block in issued order (ascending within a base).
    fn record(&mut self, p: usize, size: usize) {
        let b = segment_base(p);
        let off = p - b;
        let i = match (0..self.len).find(|&i| self.base[i] == b) {
            Some(i) => i,
            None => {
                assert!(self.len < MAX_BASES, "BaseAcc: base table exhausted");
                self.base[self.len] = b;
                self.first_off[self.len] = off;
                self.count[self.len] = 0;
                self.len += 1;
                self.len - 1
            }
        };
        // Contiguity: exactly one stride past the previous block.
        assert!(
            self.count[i] == 0 || self.first_off[i] + self.count[i] * size == off,
            "BaseAcc: non-contiguous block in base {b:#x}"
        );
        self.count[i] += 1;
    }
}

/// ONE complete `REFILL_N` batch recorded AS ISSUED: pops ASCEND within
/// each carve run (MAG `reverse_slots`), so issued order IS carve order
/// per base; revisits are coalesced by the accumulator.
#[cfg(not(t703_mimalloc))]
fn take_batch(layout: &Layout, records: &mut SystemArray, acc: &mut BaseAcc, size: usize) {
    let mut batch = [0usize; REFILL_N];
    for slot in batch.iter_mut() {
        // SAFETY: nonzero layout; blocks stay live or are freed once.
        let p = unsafe { GLOBAL.alloc(*layout) } as usize;
        assert!(p != 0, "take_batch: allocation failed");
        *slot = p;
    }
    for &p in batch.iter() {
        acc.record(p, size);
        records.push(p);
    }
}

/// Sync to a refill boundary: single allocations kept live UNRECORDED
/// until `AllocCore::segments_reserved_total()` increments (that alloc
/// triggered a refill), then `REFILL_N - 1` more drain the fresh batch —
/// whole batches align from here on. The unrecorded prefix is why each
/// class's first base is partial (skipped). Bounded; fails, not spins.
#[cfg(not(t703_mimalloc))]
fn sync_refill(layout: &Layout) -> Result<(), String> {
    let bound = (SEGMENT_BYTES / layout.size()).saturating_add(4 * REFILL_N);
    for _ in 0..bound {
        let before = sefer_alloc_core::alloc_core::AllocCore::segments_reserved_total();
        // SAFETY: nonzero layout; the block stays live at the owner
        // forever (never freed, never notified).
        let p = unsafe { GLOBAL.alloc(*layout) } as usize;
        assert!(p != 0, "sync_refill: allocation failed");
        if sefer_alloc_core::alloc_core::AllocCore::segments_reserved_total() != before {
            for _ in 1..REFILL_N {
                // SAFETY: as above; drains the fresh refill batch.
                let q = unsafe { GLOBAL.alloc(*layout) } as usize;
                assert!(q != 0, "sync_refill: refill drain failed");
            }
            return Ok(());
        }
    }
    Err("sync_refill: no segment reservation increment within bound".to_string())
}

/// Whole `REFILL_N` batches for ONE class after `sync_refill`. Stops
/// after a WHOLE batch once `acc.len >= want_full + 2` bases (first +
/// wanted + overshoot; fullness re-verified at selection).
#[cfg(not(t703_mimalloc))]
fn fill_class(size: usize, want_full: usize, records: &mut SystemArray) -> Result<(), String> {
    let layout = Layout::from_size_align(size, WORKLOAD_ALIGN).expect("fill_class: layout");
    sync_refill(&layout)?;
    let mut acc = BaseAcc::new();
    let max_batches = ((want_full + 4) * (SEGMENT_BYTES / size)).div_ceil(REFILL_N) + 16;
    for _ in 0..max_batches {
        take_batch(&layout, records, &mut acc, size);
        if acc.len >= want_full + 2 {
            return Ok(());
        }
    }
    Err(format!(
        "fill_class: no convergence to {want_full}+2 bases ({size}B)"
    ))
}

/// Global base registry in first-appearance order; addresses never sorted.
#[cfg(not(t703_mimalloc))]
struct Registry {
    base: [usize; MAX_BASES],
    req_c: [usize; MAX_BASES],
    decoy_c: [usize; MAX_BASES],
    len: usize,
}

#[cfg(not(t703_mimalloc))]
impl Registry {
    fn new() -> Registry {
        Registry {
            base: [0; MAX_BASES],
            req_c: [0; MAX_BASES],
            decoy_c: [0; MAX_BASES],
            len: 0,
        }
    }

    fn add(&mut self, class_req: bool, records: &SystemArray) -> Result<(), String> {
        for i in 0..records.filled {
            let b = segment_base(records.get(i));
            let j = match (0..self.len).find(|&j| self.base[j] == b) {
                Some(j) => j,
                None => {
                    if self.len >= MAX_BASES {
                        return Err("registry: base table exhausted".to_string());
                    }
                    self.base[self.len] = b;
                    self.req_c[self.len] = 0;
                    self.decoy_c[self.len] = 0;
                    self.len += 1;
                    self.len - 1
                }
            };
            if class_req {
                self.req_c[j] += 1;
            } else {
                self.decoy_c[j] += 1;
            }
        }
        Ok(())
    }

    /// Exact occupancy: contiguous stride-`size` blocks, tail < `size`.
    fn base_full(&self, j: usize, class_req: bool, records: &SystemArray, size: usize) -> bool {
        let count = if class_req {
            self.req_c[j]
        } else {
            self.decoy_c[j]
        };
        if count == 0 || records.filled == 0 {
            return false;
        }
        let b = self.base[j];
        // Sync prefix ⇒ each class's FIRST base is partial: never select.
        if b == segment_base(records.get(0)) {
            return false;
        }
        let mut seen = 0usize;
        let mut next_off: Option<usize> = None;
        for i in 0..records.filled {
            let p = records.get(i);
            if segment_base(p) == b {
                let off = p - b;
                match next_off {
                    None => next_off = Some(off + size),
                    Some(want) if want == off => next_off = Some(off + size),
                    _ => return false,
                }
                seen += 1;
            }
        }
        seen == count
            && next_off.is_some_and(|end| end <= SEGMENT_BYTES && SEGMENT_BYTES - end < size)
    }
}

/// Append one freed base's wave pointers: MEMBERSHIP (every pointer's
/// base equals the selected base) + EXACT occupancy (dense = full
/// contiguous run; sparse = injective even stride).
#[cfg(not(t703_mimalloc))]
fn push_base_wave(
    wave_kind: Wave,
    base: usize,
    records: &SystemArray,
    size: usize,
    count: usize,
    sparse_per: usize,
    dst: &mut SystemArray,
) -> Result<usize, String> {
    match wave_kind {
        Wave::Dense => {
            let mut pushed = 0usize;
            for i in 0..records.filled {
                let p = records.get(i);
                if segment_base(p) == base {
                    dst.push(p);
                    pushed += 1;
                }
            }
            if pushed != count {
                return Err(format!(
                    "membership: dense base {base:#x} pushed {pushed}, registry {count}"
                ));
            }
            Ok(pushed)
        }
        Wave::Sparse => {
            assert!(
                count >= sparse_per,
                "push_base_wave: base {base:#x} holds {count} blocks below \
                 sparse stride {sparse_per}"
            );
            let mut seen = 0usize;
            let mut next = 0usize;
            let mut pushed = 0usize;
            let mut last_slot = None;
            for i in 0..records.filled {
                let p = records.get(i);
                if segment_base(p) != base {
                    continue;
                }
                let j = seen;
                seen += 1;
                if j == count * next / sparse_per {
                    let slot = (p - base) / size;
                    if last_slot.is_some_and(|prev| prev >= slot) {
                        return Err(format!(
                            "occupancy: sparse stride not injective at base {base:#x}"
                        ));
                    }
                    last_slot = Some(slot);
                    dst.push(p);
                    pushed += 1;
                    next += 1;
                }
            }
            if pushed != sparse_per {
                return Err(format!(
                    "occupancy: sparse base {base:#x} pushed {pushed}, want {sparse_per}"
                ));
            }
            Ok(pushed)
        }
    }
}

/// mimalloc fallback (RP2 convention); comparative baseline only.
#[cfg(t703_mimalloc)]
fn fill_wave_mimalloc(
    size: usize,
    fill_groups: usize,
    free_tail_groups: usize,
    sparse_per: usize,
    wave: Wave,
    dst: &mut SystemArray,
) {
    let layout = Layout::from_size_align(size, WORKLOAD_ALIGN).expect("fill_wave: layout");
    let per_segment = SEGMENT_BYTES * 9 / 10 / size;
    let first_freed = fill_groups - free_tail_groups;
    let stride = (per_segment / sparse_per.max(1)).max(1);
    assert!(
        per_segment >= sparse_per,
        "fill_wave: assumed segment below sparse stride"
    );
    for g in 0..fill_groups {
        let freed = g >= first_freed;
        let mut picked = 0usize;
        for i in 0..per_segment {
            // SAFETY: nonzero layout; wave blocks freed once by `main`,
            // the rest stay live forever.
            let p = unsafe { GLOBAL.alloc(layout) } as usize;
            assert!(p != 0, "fill_wave: allocation failed");
            if freed && (wave == Wave::Dense || (i % stride == 0 && picked < sparse_per)) {
                dst.push(p);
                picked += 1;
            }
        }
    }
}

fn nearest_rank(sorted: &[usize], milli: u64) -> usize {
    let n = u64::try_from(sorted.len()).expect("sample count fits u64");
    let rank = n
        .checked_mul(milli)
        .expect("rank fits u64")
        .div_ceil(1000)
        .max(1);
    sorted[rank.min(n) as usize - 1]
}

#[derive(Clone, Copy)]
struct Plan {
    segments: usize,
    wave: Wave,
    position: Position,
    size: usize,
}

impl Plan {
    fn expected_processed(&self) -> usize {
        match self.position {
            Position::First => 1,
            Position::Last | Position::None => self.segments,
        }
    }

    fn expected_found(&self) -> bool {
        self.position != Position::None
    }
}

/// Sefer setup: whole-batch fills, global grouping, selection +
/// validation BEFORE the wave (stack/System bookkeeping only).
#[cfg(not(t703_mimalloc))]
fn sefer_fill_and_validate(
    plan: &Plan,
    sparse_per: usize,
    req_records: &mut SystemArray,
    decoy_records: &mut SystemArray,
    req_wave: &mut SystemArray,
    decoy_wave: &mut SystemArray,
) -> Result<(), String> {
    // Fill ORDER fixes slot placement; `none` primes without freeing.
    let req_groups = 1usize;
    let decoy_groups = match plan.position {
        Position::None => plan.segments,
        _ => plan.segments - 1,
    };

    if plan.position == Position::First {
        fill_class(plan.size, req_groups, req_records)?;
        fill_class(DECOY_SIZE, decoy_groups, decoy_records)?;
    } else {
        fill_class(DECOY_SIZE, decoy_groups, decoy_records)?;
        fill_class(plan.size, req_groups, req_records)?;
    }

    let mut reg = Registry::new();
    if plan.position == Position::First {
        reg.add(true, req_records)?;
        reg.add(false, decoy_records)?;
    } else {
        reg.add(false, decoy_records)?;
        reg.add(true, req_records)?;
    }
    if reg.len < 2 {
        return Err("validation: fewer than two distinct bases".to_string());
    }

    // Skip the FIRST base; per-class QUOTAS in registration order:
    // exactly 1 FULL pure requested base (`none`: zero), exactly
    // `decoy_groups` FULL pure decoy bases.
    let want_req = usize::from(plan.position != Position::None);
    let mut sel: [usize; MAX_BASES] = [0; MAX_BASES];
    let mut sel_len = 0usize;
    let mut req_sel: Option<usize> = None;
    let mut decoy_sel_len = 0usize;
    for j in 1..reg.len {
        let pure_req = reg.req_c[j] > 0 && reg.decoy_c[j] == 0;
        let pure_decoy = reg.decoy_c[j] > 0 && reg.req_c[j] == 0;
        let take = (pure_req
            && want_req == 1
            && req_sel.is_none()
            && reg.base_full(j, true, req_records, plan.size))
            || (pure_decoy
                && decoy_sel_len < decoy_groups
                && reg.base_full(j, false, decoy_records, DECOY_SIZE));
        if take {
            if pure_req {
                req_sel = Some(j);
            } else {
                decoy_sel_len += 1;
            }
            sel[sel_len] = j;
            sel_len += 1;
            if sel_len == plan.segments {
                break;
            }
        }
    }
    if sel_len != plan.segments {
        let rq = usize::from(req_sel.is_some());
        return Err(format!(
            "validation: {sel_len} of {} selected (req {rq}, decoy {decoy_sel_len})",
            plan.segments
        ));
    }
    if let Some(rj) = req_sel {
        // PLACEMENT BY FILL ORDER (registration index), never address;
        // class disjointness (registry bases are distinct, belt-and-
        // braces check).
        for &j in &sel[..sel_len] {
            let misplaced = match plan.position {
                Position::First => j < rj,
                Position::Last => j > rj,
                Position::None => false,
            };
            if misplaced {
                return Err(format!(
                    "validation: decoy reg index {j} violates {:?} placement (req {rj})",
                    plan.position
                ));
            }
            if j != rj && reg.base[j] == reg.base[rj] {
                return Err(format!(
                    "validation: base {:#x} selected for BOTH classes",
                    reg.base[rj]
                ));
            }
        }
    } else {
        // `none`: the primed class must have a FULL live base.
        let mut primed = false;
        for j in 1..reg.len {
            if reg.req_c[j] > 0
                && reg.decoy_c[j] == 0
                && reg.base_full(j, true, req_records, plan.size)
            {
                primed = true;
                break;
            }
        }
        if !primed {
            return Err("validation: none but requested class not primed".to_string());
        }
    }

    let mut req_pushed = 0usize;
    if let Some(rj) = req_sel {
        req_pushed = push_base_wave(
            plan.wave,
            reg.base[rj],
            req_records,
            plan.size,
            reg.req_c[rj],
            sparse_per,
            req_wave,
        )?;
    }
    let mut decoy_pushed = 0usize;
    for &j in &sel[..sel_len] {
        if Some(j) == req_sel {
            continue;
        }
        decoy_pushed += push_base_wave(
            plan.wave,
            reg.base[j],
            decoy_records,
            DECOY_SIZE,
            reg.decoy_c[j],
            sparse_per,
            decoy_wave,
        )?;
    }

    let req_want = match req_sel {
        None => 0,
        Some(rj) => match plan.wave {
            Wave::Dense => reg.req_c[rj],
            Wave::Sparse => sparse_per,
        },
    };
    let decoy_want = match plan.wave {
        Wave::Dense => {
            let mut s = 0usize;
            for &j in &sel[..sel_len] {
                if Some(j) != req_sel {
                    s += reg.decoy_c[j];
                }
            }
            s
        }
        Wave::Sparse => decoy_groups * sparse_per,
    };
    if req_pushed != req_want || decoy_pushed != decoy_want {
        return Err(format!(
            "validation: freed counts req={req_pushed} (want {req_want}) \
             decoy={decoy_pushed} (want {decoy_want})"
        ));
    }
    if req_wave.filled + decoy_wave.filled == 0 {
        return Err("validation: empty wave".to_string());
    }
    Ok(())
}

/// Fresh isolated owner: fill, validate, hand the wave to `main`, wait
/// for the release, time the calls. Senders drop on every exit path, so
/// `main`'s receives disconnect instead of hanging.
fn run(plan: &Plan) -> Result<(SystemArray, u64, usize, bool), String> {
    let req_layout =
        Layout::from_size_align(plan.size, WORKLOAD_ALIGN).expect("run: invalid requested layout");
    let decoy_layout =
        Layout::from_size_align(DECOY_SIZE, WORKLOAD_ALIGN).expect("run: invalid decoy layout");
    let sparse_per = TIMED_CALLS.div_ceil(plan.segments);

    let (req_fill_groups, decoy_groups) = match plan.position {
        Position::None => (1usize, plan.segments),
        _ => (1usize, plan.segments - 1),
    };

    // Host buffers + channels created on `main` BEFORE the spawn.
    let req_wave =
        SystemArray::new(wave_capacity(plan.size, req_fill_groups, sparse_per, plan.wave).max(1));
    let decoy_wave =
        SystemArray::new(wave_capacity(DECOY_SIZE, decoy_groups, sparse_per, plan.wave).max(1));
    let samples = SystemArray::new(TIMED_CALLS);
    #[cfg(not(t703_mimalloc))]
    let req_records = SystemArray::new(fill_capacity(plan.size, req_fill_groups).max(2 * REFILL_N));
    #[cfg(not(t703_mimalloc))]
    let decoy_records = SystemArray::new(fill_capacity(DECOY_SIZE, decoy_groups).max(2 * REFILL_N));

    let (wave_tx, wave_rx) = sync_channel(1);
    let (release_tx, release_rx) = sync_channel(1);

    // SAFETY (free_wave): each block is a live owner allocation whose
    // ownership moved through the channel; freed exactly once.
    fn free_wave(wave: SystemArray, layout: Layout) {
        for i in 0..wave.filled {
            let p = wave.get(i) as *mut u8;
            // SAFETY: allocated with `layout`; ownership moved here via
            // the channel (happens-before edge).
            unsafe { GLOBAL.dealloc(p, layout) };
        }
    }
    let freer = move || -> Result<(), String> {
        // main = freer: blocks until the owner hands off or disconnects.
        let hand: WaveHandoff = wave_rx
            .recv()
            .map_err(|_| "owner disconnected before wave handoff".to_string())?;
        free_wave(hand.req, req_layout);
        free_wave(hand.decoy, decoy_layout);
        let _ = release_tx.send(());
        Ok(())
    };

    std::thread::scope(|scope| -> Result<(SystemArray, u64, usize, bool), String> {
        // Owner: fresh thread; first allocator traffic is the fill.
        let owner = move || -> Result<(SystemArray, u64, usize, bool), String> {
            let (mut req_wave, mut decoy_wave, mut samples) = (req_wave, decoy_wave, samples);
            #[cfg(not(t703_mimalloc))]
            let (mut req_records, mut decoy_records) = (req_records, decoy_records);
            #[cfg(not(t703_mimalloc))]
            sefer_fill_and_validate(
                plan,
                sparse_per,
                &mut req_records,
                &mut decoy_records,
                &mut req_wave,
                &mut decoy_wave,
            )?;
            #[cfg(t703_mimalloc)]
            {
                // RP2 grouping fallback; no observers (fields print blank).
                if plan.position == Position::First {
                    fill_wave_mimalloc(plan.size, 1, 1, sparse_per, plan.wave, &mut req_wave);
                }
                fill_wave_mimalloc(
                    DECOY_SIZE,
                    decoy_groups,
                    decoy_groups,
                    sparse_per,
                    plan.wave,
                    &mut decoy_wave,
                );
                if plan.position != Position::First {
                    fill_wave_mimalloc(
                        plan.size,
                        1,
                        usize::from(plan.position != Position::None),
                        sparse_per,
                        plan.wave,
                        &mut req_wave,
                    );
                }
            }
            assert!(req_wave.filled + decoy_wave.filled > 0, "run: empty wave");

            // Cycle starts before the handoff; the send does NOT block
            // (pre-created capacity-1 channel, freer already receiving).
            let cycle_start = Instant::now();
            // Wave ownership moves to `main` (SystemArray by value).
            wave_tx
                .send(WaveHandoff {
                    req: req_wave,
                    decoy: decoy_wave,
                })
                .map_err(|_| "freer disconnected before handoff".to_string())?;
            // Spin on try_recv (parking recv may allocate in owner).
            loop {
                match release_rx.try_recv() {
                    Ok(()) => break,
                    Err(std::sync::mpsc::TryRecvError::Empty) => std::hint::spin_loop(),
                    Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                        return Err("freer disconnected before release".to_string());
                    }
                }
            }

            let pre = sweep_counters();
            let (mut violation, mut stored_processed, mut stored_found) = (None, 0usize, false);
            for call in 0..TIMED_CALLS {
                let t0 = Instant::now();
                // SAFETY: nonzero layout; the block stays live for the
                // process lifetime (nothing is freed after the wave).
                let timed = unsafe { GLOBAL.alloc(req_layout) } as usize;
                let elapsed = usize::try_from(t0.elapsed().as_nanos()).expect("ns fits usize");
                assert!(timed != 0, "run: timed allocation failed");
                // SAFETY: inside the live returned block.
                unsafe { (timed as *mut u8).write_volatile(1u8) };
                samples.push(elapsed);
                if call == 0 {
                    let (processed, found) = match (pre, sweep_counters()) {
                        (Some((pa, ph)), Some((pb, hh))) => (
                            usize::try_from(pb.saturating_sub(pa)).expect("delta fits usize"),
                            hh > ph,
                        ),
                        _ => (0, false),
                    };
                    if ORACLE
                        && (processed != plan.expected_processed()
                            || found != plan.expected_found())
                    {
                        violation = Some(format!(
                            "first timed call: sweep observers (processed={processed}, \
                             found={found}) do not match the scenario (expected processed={}, \
                             found={}); the wave failed to notify the owner, local capacity \
                             bypassed the sweep, or the background maintenance worker consumed \
                             a publication before the timed call",
                            plan.expected_processed(),
                            plan.expected_found()
                        ));
                    }
                    stored_processed = processed;
                    stored_found = found;
                }
            }
            let cycle_ns = u64::try_from(cycle_start.elapsed().as_nanos()).expect("cycle fits u64");
            #[cfg(not(t703_mimalloc))]
            drop((req_records, decoy_records));
            drop((wave_tx, release_rx));
            match violation {
                Some(msg) => Err(msg),
                None => Ok((samples, cycle_ns, stored_processed, stored_found)),
            }
        };
        let handle = scope.spawn(owner);
        // `main` (this thread) IS the freer while the owner runs.
        let freer_result = freer();
        match handle.join() {
            Err(_) => Err("owner thread panicked".to_string()),
            Ok(Err(msg)) => Err(msg),
            Ok(Ok(value)) => {
                freer_result?;
                Ok(value)
            }
        }
    })
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let usage = "usage: t703_ingress <SEGMENTS 4|16|64> <WAVE dense|sparse> \
                 <POSITION first|last|none> <SIZE 64|1024>";
    let bad = |usage: &str| -> ExitCode {
        eprintln!("{usage}");
        ExitCode::from(2)
    };
    if args.len() != 4 {
        return bad(usage);
    }
    let segments = match args[0].parse::<usize>() {
        Ok(s) if matches!(s, 4 | 16 | 64) => s,
        _ => return bad(usage),
    };
    let Some(wave) = Wave::parse(&args[1]) else {
        return bad(usage);
    };
    let Some(position) = Position::parse(&args[2]) else {
        return bad(usage);
    };
    let size = match args[3].parse::<usize>() {
        Ok(s) if matches!(s, 64 | 1024) => s,
        _ => return bad(usage),
    };
    let plan = Plan {
        segments,
        wave,
        position,
        size,
    };
    match run(&plan) {
        Ok((samples, cycle_ns, processed, found)) => {
            report(&plan, samples, cycle_ns, processed, found);
            ExitCode::SUCCESS
        }
        Err(msg) => {
            eprintln!("t703_ingress: {msg}");
            ExitCode::FAILURE
        }
    }
}

/// Emit the headerless CSV row (post-measurement only).
fn report(plan: &Plan, samples: SystemArray, cycle_ns: u64, processed: usize, found: bool) {
    let mut v: Vec<usize> = Vec::with_capacity(TIMED_CALLS);
    for i in 0..TIMED_CALLS {
        v.push(samples.get(i));
    }
    v.sort_unstable();
    let longest_ns = *v.last().expect("samples collected");
    let p99_ns = nearest_rank(&v, P99_MILLI);
    let p999_ns = nearest_rank(&v, P999_MILLI);
    // Observer fields blank on non-diagnostic arms (never zero stubs).
    let (processed_field, found_field) = if ORACLE {
        (processed.to_string(), u8::from(found).to_string())
    } else {
        (String::new(), String::new())
    };
    println!(
        "{},{},{},{},{},{},{},{},{},{}",
        plan.segments,
        plan.wave.name(),
        plan.position.name(),
        plan.size,
        longest_ns,
        p99_ns,
        p999_ns,
        cycle_ns,
        processed_field,
        found_field,
    );
}
