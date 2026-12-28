//! T704 sweep FILL/GROUPING/SELECTION helpers (task #704): the whole
//! sefer fill protocol (batch fills keyed to a magazine refill, global
//! base grouping in first-appearance order, selection and pre-timing
//! validation) and the mimalloc RP2 fallback fill. The measurement
//! contract lives in `examples/t703_ingress.rs` and
//! `docs/perf/T703_PREREG.md`; these helpers only implement it.

use super::*;

/// Actual aligned segment base (`segment_base_of_ptr`, sefer-platform).
#[cfg(not(t703_mimalloc))]
fn segment_base(addr: usize) -> usize {
    addr & !(SEGMENT_BYTES - 1)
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

/// TOUCHED: one byte into every freshly allocated fill block (owner
/// side, AT each `GLOBAL.alloc`); UNTOUCHED: allocated never written.
fn fill_touch(p: usize, touch: Touch) {
    if touch == Touch::Touched {
        // SAFETY: inside the freshly allocated, still-live block.
        unsafe { (p as *mut u8).write_volatile(1u8) };
    }
}

/// ONE complete `REFILL_N` batch recorded AS ISSUED: pops ASCEND within
/// each carve run (MAG `reverse_slots`), so issued order IS carve order
/// per base; revisits are coalesced by the accumulator.
#[cfg(not(t703_mimalloc))]
fn take_batch(
    layout: &Layout,
    records: &mut SystemArray,
    acc: &mut BaseAcc,
    size: usize,
    touch: Touch,
) {
    let mut batch = [0usize; REFILL_N];
    for slot in batch.iter_mut() {
        // SAFETY: nonzero layout; blocks stay live or are freed once.
        let p = unsafe { GLOBAL.alloc(*layout) } as usize;
        assert!(p != 0, "take_batch: allocation failed");
        fill_touch(p, touch);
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
fn sync_refill(layout: &Layout, touch: Touch) -> Result<(), String> {
    let bound = (SEGMENT_BYTES / layout.size()).saturating_add(4 * REFILL_N);
    for _ in 0..bound {
        let before = sefer_alloc_core::alloc_core::AllocCore::segments_reserved_total();
        // SAFETY: nonzero layout; the block stays live at the owner
        // forever (never freed, never notified).
        let p = unsafe { GLOBAL.alloc(*layout) } as usize;
        assert!(p != 0, "sync_refill: allocation failed");
        fill_touch(p, touch);
        if sefer_alloc_core::alloc_core::AllocCore::segments_reserved_total() != before {
            for _ in 1..REFILL_N {
                // SAFETY: as above; drains the fresh refill batch.
                let q = unsafe { GLOBAL.alloc(*layout) } as usize;
                assert!(q != 0, "sync_refill: refill drain failed");
                fill_touch(q, touch);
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
fn fill_class(
    size: usize,
    want_full: usize,
    records: &mut SystemArray,
    touch: Touch,
) -> Result<(), String> {
    let layout = Layout::from_size_align(size, WORKLOAD_ALIGN).expect("fill_class: layout");
    sync_refill(&layout, touch)?;
    let mut acc = BaseAcc::new();
    let max_batches = ((want_full + 4) * (SEGMENT_BYTES / size)).div_ceil(REFILL_N) + 16;
    for _ in 0..max_batches {
        take_batch(&layout, records, &mut acc, size, touch);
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
pub(super) fn fill_wave_mimalloc(
    size: usize,
    fill_groups: usize,
    free_tail_groups: usize,
    sparse_per: usize,
    wave: Wave,
    touch: Touch,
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
            fill_touch(p, touch);
            if freed && (wave == Wave::Dense || (i % stride == 0 && picked < sparse_per)) {
                dst.push(p);
                picked += 1;
            }
        }
    }
}

/// Sefer setup: whole-batch fills, global grouping, selection +
/// validation BEFORE the wave (stack/System bookkeeping only).
#[cfg(not(t703_mimalloc))]
pub(super) fn sefer_fill_and_validate(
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
        fill_class(plan.size, req_groups, req_records, plan.touch)?;
        fill_class(DECOY_SIZE, decoy_groups, decoy_records, plan.touch)?;
    } else {
        fill_class(DECOY_SIZE, decoy_groups, decoy_records, plan.touch)?;
        fill_class(plan.size, req_groups, req_records, plan.touch)?;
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
