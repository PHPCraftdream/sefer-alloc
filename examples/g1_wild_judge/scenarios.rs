//! Scenario helpers and workloads of the G1 wild judge, extracted verbatim
//! from `enabled.rs` (no behavior change for the existing scenarios), plus the
//! task-#353 scenarios `large_dense` and `vecgrow`.
//!
//! The private items of the parent module ([`super::Run`], [`super::GIB`],
//! [`super::WILD_CAP`], the `smaps`/`metrics` modules) are visible here
//! because this module is a child of `enabled`.

use std::time::Instant;

use super::arm::Arm;
use super::arm_alloc::ArmAlloc;
use super::{Blocks, Run, GIB, WILD_CAP};

/// One `WJ_SEGMODEL`/smaps sample point; shared by every scenario phase.
pub(super) fn sample_smaps(run: &mut Run) {
    // P613: publish the live bytes of the load at this EXISTING sampler
    // boundary (design SS2.3; a sampled maximum, published only on P613
    // records by `p613_stack::finish`). Gated on the ARM: non-P613 arms
    // keep zero new work here (one enum-predicate branch, never taken).
    if super::p613_stack::is_p613(run.arm) {
        super::p613_stack::observe_live(run.live);
    }
    if super::smaps::sample() {
        run.smaps_errors += 1;
    }
    // P404: consumes a pending boundary tag at EXACTLY this existing call
    // site (no new sampling points); a strict no-op unless the diagnostic
    // is active (large_dense + G1_TAIL_DIAG=1) and a tag was armed.
    super::tail_diag::on_boundary();
}

/// 4 KiB page step of `large_dense` and `vecgrow` (one deterministic byte per
/// page, folded into `checksum` identically on every arm).
const PAGE: usize = 4 << 10;

/// Write one deterministic byte (the low byte of the page index) at the start
/// of every 4 KiB page covering the byte range `[from, to)` of block `p`, and
/// fold each written value into `run.sum` (so the checksum includes the touch
/// pattern; the values are WRITTEN constants, never read-back memory, and are
/// therefore identical across arms). The tail start `from` must be a page
/// boundary or the offset one past the end of the previously touched prefix.
/// P422: also the payload-touch helper of the idle protocol's post-pause op
/// (called inside the op timer; see `idle_diag.rs`).
pub(super) fn touch_pages(run: &mut Run, p: *mut u8, from: usize, to: usize) {
    let first = from.div_ceil(PAGE);
    let last = to.div_ceil(PAGE);
    for j in first..last {
        let v = j as u8;
        // SAFETY: `j * PAGE < to` (loop bound), so the byte is inside the
        // live block of at least `to` bytes.
        unsafe {
            p.add(j * PAGE).write_volatile(v);
        }
        run.sum = run.sum.wrapping_add(u64::from(v));
    }
}

pub(super) struct Rng(pub(super) u64);

impl Rng {
    fn next(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.0 = x;
        x.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }
    pub(super) fn below(&mut self, n: usize) -> usize {
        (((self.next() >> 32) * n as u64) >> 32) as usize
    }
    /// Log-uniform in `[lo, hi]`.
    pub(super) fn log_size(&mut self, lo: usize, hi: usize) -> usize {
        let (a, b) = ((lo as f64).ln(), (hi as f64).ln());
        let u = (self.next() >> 11) as f64 / (1u64 << 53) as f64;
        ((a + (b - a) * u).exp() as usize).clamp(lo, hi)
    }
}

/// Heavy tail: 70 % 8..256 B, 20 % 256 B..32 KiB, 9 % 32 KiB..1 MiB, 1 % 1..4 MiB.
fn wild_size(r: &mut Rng) -> usize {
    match r.below(100) {
        0..=69 => r.log_size(8, 256),
        70..=89 => r.log_size(256, 32 << 10),
        90..=98 => r.log_size(32 << 10, 1 << 20),
        _ => r.log_size(1 << 20, 4 << 20),
    }
}

fn phase_size(r: &mut Rng, phase: usize) -> usize {
    match phase % 3 {
        0 => r.log_size(8, 64),
        1 => r.log_size(1 << 10, 16 << 10),
        _ => r.log_size(64 << 10, 1 << 20),
    }
}

/// Task #401: `#[inline(never)]` Callgrind toggle-collect marker wrapping
/// EXACTLY the `grow64` free interval — just after `mark_post_last_allocation`
/// through `mark_post_last_free` — for the targeted diagnostic builds only
/// (`slow_path_diag::callgrind_free_gate`, i.e. `WJ_PHASE_DIAG` AND
/// `bench-internals`; `grow1k` never routes here). The body contains ONLY the
/// existing interval workload and phase marks in the existing instruction
/// order (the AO-1 `WJ_ORDER` check, `sample_smaps`, the frees) — no counter
/// snapshot calls, so the Sefer and `mi`
/// profiled bodies are symmetric and the counters add no Callgrind Ir. The
/// P421 END boundary hook (`mark_post_last_free`) is NOT inside the marker:
/// the caller runs it as the FIRST action after the marker returns (outside
/// collection), BEFORE the post-marker counter snapshot in
/// `free_interval_end`, so the P421 `phase_deltas` window still closes at the
/// original boundary and the getrusage END mark is not charged with counter
/// snapshot work; see `grow_fixed` below. The
/// stable, unique symbol name is chosen for
/// `--toggle-collect='*callgrind_free_grow64_interval*'`.
#[inline(never)]
fn callgrind_free_grow64_interval<A: ArmAlloc>(
    run: &mut Run,
    v: &[*mut u8],
    size: usize,
    fold_on: bool,
) {
    // AO-1 path-activation oracle (`WJ_ORDER=1`, off in timed runs): the share of consecutive allocations whose address step is `+size`.
    if std::env::var_os("WJ_ORDER").is_some() {
        let up = v
            .windows(2)
            .filter(|w| w[1] as usize == w[0] as usize + size)
            .count();
        eprintln!(
            "order: {up} of {} steps are +{size} B",
            v.len().saturating_sub(1)
        );
    }
    // P428 (task #414): grow64 has NO shuffle stage — open the split with
    // `with_shuffle == false` (`shuffle_ns` stays null) and chain the sample
    // and free-only stage boundaries around the EXISTING body components;
    // no-op without `bench-internals`.
    #[cfg(feature = "bench-internals")]
    let _ = super::slow_path_diag::window_split_begin(false);
    #[cfg(feature = "bench-internals")]
    let p428_sample = super::slow_path_diag::window_split_sample_begin();
    // P316: unified sample at the grow/fill peak (live maximum of the phase); `smaps::sample` also updates `ANON_HUGE_PEAK` from the same observed value.
    sample_smaps(run);
    #[cfg(feature = "bench-internals")]
    super::slow_path_diag::window_split_sample_done(p428_sample);
    // P467 fix: the FRESH `p428_free` clock read now happens INSIDE each
    // branch, immediately before its loop, so the measured `free_only_ns`
    // window excludes the fold branch test itself; both branches keep the
    // SAME timing boundaries (fresh clock read before the loop,
    // `window_split_free_done` closes the stage identically below).
    #[cfg(feature = "bench-internals")]
    let p428_free = if fold_on {
        let t = super::slow_path_diag::window_split_free_begin();
        for &p in v {
            run.free::<A>(p, size);
            super::slow_path_diag::flush_diag_record_free_size(size);
        }
        t
    } else {
        let t = super::slow_path_diag::window_split_free_begin();
        for &p in v {
            run.free::<A>(p, size);
        }
        t
    };
    #[cfg(not(feature = "bench-internals"))]
    let _ = fold_on; // no fold code is compiled in this cfg; fold_on is false
    #[cfg(not(feature = "bench-internals"))]
    for &p in v {
        run.free::<A>(p, size);
    }
    #[cfg(feature = "bench-internals")]
    super::slow_path_diag::window_split_free_done(p428_free);
}

pub(super) fn grow_fixed<A: ArmAlloc>(
    run: &mut Run,
    size: usize,
    target: f64,
    callgrind_free_interval: bool,
    mut ids: Option<&mut Vec<u32>>,
) {
    let n = (target / size as f64) as usize;
    let mut v = Vec::with_capacity(n);
    for i in 0..n {
        v.push(run.alloc::<A>(size));
        // P428 (task #414): stable sequential ID, allocated in the SAME order
        // as the block, in a separate `Vec<u32>` parallel to the target block
        // list (`Blocks` itself is untouched). ONLY the targeted diagnostic
        // `grow64` arm captures the ID vector (`grow1k` and every clean build
        // pass `None`: no allocation, no pushes, workload unchanged). At
        // scale 1 the ~16.8m existing blocks' ID array IS the required
        // 64 MiB (16,777,216 * 4 B), symmetric on every arm. Safe checked
        // conversion; a count exceeding the u32 ID space dies fail-closed.
        if let Some(ids) = ids.as_mut() {
            ids.push(u32::try_from(i).unwrap_or_else(|_| {
                super::thp_die("P428: grow64 block count exceeds the u32 ID space")
            }));
        }
    }
    // Task #389: phase boundary IMMEDIATELY after the LAST allocation
    // (compile-time gated by PHASE_DIAG, build-time `WJ_PHASE_DIAG`).
    if super::phase_diag::PHASE_DIAG {
        super::phase_diag::mark_post_last_allocation();
    }
    // Task #401: targeted free-window Callgrind diagnostic — `grow64` only
    // (`grow1k` passes `callgrind_free_interval == false` and keeps the exact
    // original tail below; the gate is false in every ordinary build, so
    // ordinary behavior is unchanged). Counter snapshots happen strictly
    // OUTSIDE the marker call; the marker body itself is counter-free.
    if callgrind_free_interval && super::slow_path_diag::callgrind_free_gate() {
        // P496/task #436: a SEPARATE diagnostic-only marker (the P428 path
        // below is never entered while this mode is active, so its decisive
        // metrics cannot read a P496 run). One `active()` read per marker,
        // before the timed region — no per-free overhead in ordinary mode.
        if super::p496_route_diag::active() {
            super::p496_route_diag::grow64_window::<A>(run, &v, size);
            if super::phase_diag::PHASE_DIAG {
                super::phase_diag::mark_post_last_free();
            }
            return;
        }
        // P428 (task #414): the logical-order digest is PRECOMPUTED here,
        // strictly OUTSIDE the timed marker — grow64 frees in allocation
        // order, so the digest is over the allocation-order IDs (0..n) as
        // stored; no digest arithmetic happens per free inside the window.
        #[cfg(feature = "bench-internals")]
        if let Some(ids) = ids.as_ref() {
            super::slow_path_diag::order_id_digest_set(super::slow_path_diag::order_id_digest_of(
                ids,
            ));
        }
        let pre = super::slow_path_diag::free_interval_begin(run.arm);
        // P461 (task #410): open the marker-window flush diagnostic and arm
        // the flush-ablation window strictly BEFORE the marker (the env
        // decision was resolved at judge startup, and the arm-time buffer
        // allocation + page touch happen here, outside the measured
        // interval); while armed, the marker's owner-magazine flushes are
        // diverted into the arm-time buffer and replayed post-timer (see
        // `enabled.rs`). Capacity: `v.len()` (every freed block can enter a
        // flush at most once — a flushed block lands in the substrate and
        // cannot be flushed again without a re-alloc) plus the fixed slack
        // for evictions of already-resident blocks.
        #[cfg(feature = "bench-internals")]
        let _ = super::slow_path_diag::flush_ablate_begin(
            run.arm,
            v.len() + super::slow_path_diag::FLUSH_ABLATE_CAP_SLACK,
        );
        // P467: fold decision read ONCE, OUTSIDE the marker and BEFORE the
        // `flush_ablate_time_start` timer, so the process-once env read never
        // lands in `free_window_ns`/`full_window_ns` or the marker's outer
        // boundaries.
        #[cfg(feature = "bench-internals")]
        let p467_fold_on = super::slow_path_diag::free_order_fold_enabled();
        #[cfg(not(feature = "bench-internals"))]
        let p467_fold_on = false;
        // P461: `free_window_ns` times ONLY the marker body — start
        // immediately before the call, stop immediately after it returns;
        // the P421 hook and counter snapshots below stay OUTSIDE.
        #[cfg(feature = "bench-internals")]
        let p461_t0 = super::slow_path_diag::flush_ablate_time_start();
        callgrind_free_grow64_interval::<A>(run, &v, size, p467_fold_on);
        #[cfg(feature = "bench-internals")]
        super::slow_path_diag::flush_ablate_time_stop(p461_t0);
        // P421 END boundary hook runs as the FIRST action after the marker
        // returns (outside Callgrind collection), BEFORE the post-marker
        // counter snapshot below — the boundary label is unchanged and the
        // P421 getrusage END mark is not charged with counter snapshot work.
        if super::phase_diag::PHASE_DIAG {
            super::phase_diag::mark_post_last_free();
        }
        // Post-marker counter snapshot (outside the marker; after the P421
        // END mark, which performs no allocator activity for the counters).
        super::slow_path_diag::free_interval_end(run.arm, &pre);
        // P461: `free_window_ns` was closed immediately after the marker
        // above; the diverted-flush REPLAY happens strictly post-timer in
        // `enabled.rs` (`flush_ablation_json`), never inside this interval.
        return;
    }
    // AO-1 path-activation oracle (`WJ_ORDER=1`, off in timed runs): the share of consecutive allocations whose address step is `+size`.
    if std::env::var_os("WJ_ORDER").is_some() {
        let up = v
            .windows(2)
            .filter(|w| w[1] as usize == w[0] as usize + size)
            .count();
        eprintln!(
            "order: {up} of {} steps are +{size} B",
            v.len().saturating_sub(1)
        );
    }
    // P316: unified sample at the grow/fill peak (live maximum of the phase); `smaps::sample` also updates `ANON_HUGE_PEAK` from the same observed value.
    sample_smaps(run);
    for p in v {
        run.free::<A>(p, size);
    }
    // Task #389: phase boundary IMMEDIATELY after the LAST free (compile-time
    // gated by PHASE_DIAG, build-time `WJ_PHASE_DIAG`).
    if super::phase_diag::PHASE_DIAG {
        super::phase_diag::mark_post_last_free();
    }
}

pub(super) fn shuffle<T>(r: &mut Rng, v: &mut [T]) {
    for i in (1..v.len()).rev() {
        v.swap(i, r.below(i + 1));
    }
}

/// Task #401: `#[inline(never)]` Callgrind toggle-collect marker wrapping
/// EXACTLY the `growmix` free interval — just after `mark_fill_complete`
/// (the shuffle, then the `free_all` workload teardown including its existing
/// sampler) — for the targeted diagnostic builds only
/// (`slow_path_diag::callgrind_free_gate`); every other scenario using
/// `shuffle`/`free_all` keeps its direct calls. The body contains ONLY the
/// existing interval workload — no counter snapshot calls and NO P421 END
/// boundary hook (`mark_free_complete` is run by the caller as the FIRST
/// action after the marker returns, outside collection and before the
/// post-marker counter snapshot; label unchanged).
/// The stable, unique symbol
/// name is chosen for
/// `--toggle-collect='*callgrind_free_growmix_interval*'`.
#[inline(never)]
pub(super) fn callgrind_free_growmix_interval<A: ArmAlloc>(
    run: &mut Run,
    r: &mut Rng,
    v: &mut Blocks,
    fold_on: bool,
) {
    // P428 (task #414): split stage 0 — shuffle start (chained boundaries;
    // the stop instant below becomes the `sample_smaps` start inside
    // `free_all_body`); no-op without `bench-internals`.
    #[cfg(feature = "bench-internals")]
    let p428_shuffle = super::slow_path_diag::window_split_begin(true);
    shuffle(r, v);
    #[cfg(feature = "bench-internals")]
    super::slow_path_diag::window_split_shuffle_done(p428_shuffle);
    // P467: `fold_on` was resolved ONCE outside the marker (enabled.rs) and
    // is forwarded into the body unchanged.
    free_all_body::<A>(run, core::mem::take(v), fold_on);
}

pub(super) fn grow_mix<A: ArmAlloc>(
    run: &mut Run,
    r: &mut Rng,
    target: f64,
    v: &mut Blocks,
    ids: &mut Option<&mut Vec<u32>>,
) {
    while (run.live as f64) < target {
        let s = r.log_size(16, 4096);
        v.push((run.alloc::<A>(s), s));
        // P428 (task #414): stable sequential ID in allocation order,
        // parallel to `v` (shared `Blocks` untouched). ONLY the targeted
        // diagnostic `growmix` arm captures the ID vector (`regrow` and every
        // clean build pass `None`: no allocation, no pushes, RNG draw order
        // and workload unchanged). Safe checked conversion; overflows of the
        // u32 ID space die fail-closed.
        // (`as_mut` reborrow through `&mut Option` — avoids moving the
        // caller's binding and clippy's `needless_option_as_deref`.)
        if let Some(ids) = ids.as_mut() {
            ids.push(u32::try_from(ids.len()).unwrap_or_else(|_| {
                super::thp_die("P428: growmix block count exceeds the u32 ID space")
            }));
        }
    }
    // Task #389: phase boundary at ACTUAL fill completion (compile-time gated
    // by PHASE_DIAG, build-time `WJ_PHASE_DIAG`); labelled
    // initial_fill/second_fill/fill_complete by
    // the diagnostic.
    if super::phase_diag::PHASE_DIAG {
        super::phase_diag::mark_fill_complete();
    }
}

/// The `free_all` workload body WITHOUT the P421 end boundary hook (task #401
/// split): the sampler, teardown timing and frees only.
fn free_all_body<A: ArmAlloc>(run: &mut Run, v: Blocks, fold_on: bool) {
    // P428 (task #414): the `free_all` prologue is hoisted BEFORE the sample
    // so nothing but the loop below can land in `free_only_ns`. SAFE: setting
    // `run.teardown` here is behavior-identical — the flag gates ONLY
    // `Run::free`, and no free runs between this point and the loop;
    // `sample_smaps` (the smaps reader + `tail_diag::on_boundary`) never
    // consults `teardown`; `n` is `v.len()` and unchanged. The teardown-prof
    // timer origin stays exactly at sample completion (immediately after
    // `sample_smaps`, as before), so the `run.prof` teardown interval is
    // unchanged.
    run.teardown = true;
    let n = v.len() as u64;
    // P428 (task #414): split stage — `sample_smaps` start (chained from the
    // growmix shuffle stop inside the targeted marker; a no-op returning
    // `None` for every non-marker `free_all` caller).
    #[cfg(feature = "bench-internals")]
    let p428_sample = super::slow_path_diag::window_split_sample_begin();
    // P316: unified sample at the live peak (before any free of the teardown); `smaps::sample` also updates `ANON_HUGE_PEAK`.
    sample_smaps(run);
    // P428 (task #414): sample stop — closes the sample stage at its
    // endpoint instant; the free-loop start below re-reads the clock fresh,
    // so the profiler-timer construction between the two boundaries is
    // charged to neither stage.
    #[cfg(feature = "bench-internals")]
    super::slow_path_diag::window_split_sample_done(p428_sample);
    // P428 (task #414): the teardown-prof timer origin stays exactly at
    // sample completion (immediately after `sample_smaps`, as before) — the
    // `run.prof` teardown interval is unchanged.
    let t = run.prof.is_some().then(Instant::now);
    // P428 (task #414): free-loop start — a FRESH clock read immediately
    // before the loop (NOT the sample-stop instant), so `free_only_ns`
    // excludes the profiler-timer construction above and covers ONLY the
    // loop below (`run.free` + the fold record).
    // P467 fix: the FRESH `p428_free` clock read now happens INSIDE each
    // branch, immediately before its loop, so the measured `free_only_ns`
    // window excludes the fold branch test itself; both branches keep the
    // SAME timing boundaries (fresh clock read before the loop,
    // `window_split_free_done` closes the stage identically below).
    #[cfg(feature = "bench-internals")]
    let p428_free = if fold_on {
        let t = super::slow_path_diag::window_split_free_begin();
        for (p, s) in v {
            run.free::<A>(p, s);
            super::slow_path_diag::flush_diag_record_free_size(s);
        }
        t
    } else {
        let t = super::slow_path_diag::window_split_free_begin();
        for (p, s) in v {
            run.free::<A>(p, s);
        }
        t
    };
    #[cfg(not(feature = "bench-internals"))]
    let _ = fold_on; // no fold code is compiled in this cfg; fold_on is false
    #[cfg(not(feature = "bench-internals"))]
    for (p, s) in v {
        run.free::<A>(p, s);
    }
    // P428 (task #414): free-only stage stop (chained boundaries close here).
    #[cfg(feature = "bench-internals")]
    super::slow_path_diag::window_split_free_done(p428_free);
    run.teardown = false;
    if let (Some(f), Some(t)) = (run.prof.as_mut(), t) {
        f.teardown.0 += t.elapsed().as_nanos() as u64;
        f.teardown.1 += n;
    }
}

/// Existing `free_all` wrapper: the workload body plus the P421 end boundary
/// hook (unchanged behavior for every existing caller).
pub(super) fn free_all<A: ArmAlloc>(run: &mut Run, v: Blocks) {
    // P467 fix: non-target `free_all` callers (regrow/large/large_dense/wild/
    // phase teardowns) NEVER enable the P461 fold — the fold loop is a
    // targeted growmix-only behavior, and the generic wrapper must not read
    // the fold-enabled decision (or any fold helper) at all, regardless of
    // the `WJ_FREE_ORDER_FOLD` default. The targeted marker calls
    // `free_all_body` directly with its resolved `fold_on`.
    free_all_body::<A>(run, v, false);
    // Task #389: phase boundary at ACTUAL free completion (compile-time gated
    // by PHASE_DIAG, build-time `WJ_PHASE_DIAG`); labelled
    // free_complete/final_free/final_free_all by the diagnostic.
    if super::phase_diag::PHASE_DIAG {
        super::phase_diag::mark_free_complete();
    }
}

pub(super) fn wild<A: ArmAlloc>(run: &mut Run, r: &mut Rng, scale: f64, phased: bool) {
    let slots = 50_000usize;
    let ops = (1_000_000.0 * scale) as usize;
    let cap = (WILD_CAP * scale) as usize;
    let mut v: Blocks = vec![(core::ptr::null_mut(), 0); slots];
    for i in 0..ops {
        let phase = i / 100_000;
        // P316: sample at workload phase boundaries (every 100k ops) — a sampled AnonHugePages peak, never per-op (see the smaps module docs).
        // Task #389: the same 100k-op cadence closes a MIXED-operation
        // interval of the phase diagnostic (a real boundary: `phase`'s size
        // distribution changes here; compile-time gated by PHASE_DIAG,
        // build-time `WJ_PHASE_DIAG`). The mark
        // precedes the sampler, so the sampler's work falls into the
        // FOLLOWING interval; op 0 coincides with the baseline and is not
        // marked.
        if i % 100_000 == 0 {
            if i > 0 && super::phase_diag::PHASE_DIAG {
                super::phase_diag::mark_mixed_ops(i - 100_000, i);
            }
            sample_smaps(run);
        }
        let size = |r: &mut Rng| {
            if phased {
                phase_size(r, phase)
            } else {
                wild_size(r)
            }
        };
        let k = r.below(slots);
        let op = if run.live > cap { 70 } else { r.below(100) };
        match op {
            0..=44 => {
                if !v[k].0.is_null() {
                    run.free::<A>(v[k].0, v[k].1);
                }
                let s = size(r);
                v[k] = (run.alloc::<A>(s), s);
            }
            45..=64 => {
                if v[k].0.is_null() {
                    let s = size(r);
                    v[k] = (run.alloc::<A>(s), s);
                }
            }
            65..=84 => {
                if !v[k].0.is_null() {
                    run.free::<A>(v[k].0, v[k].1);
                    v[k] = (core::ptr::null_mut(), 0);
                }
            }
            85..=94 => {
                if !v[k].0.is_null() {
                    let s = size(r);
                    v[k] = (run.realloc::<A>(v[k].0, v[k].1, s), s);
                }
            }
            _ => burst::<A>(run, r),
        }
    }
    free_all::<A>(run, v.into_iter().filter(|b| !b.0.is_null()).collect());
}

/// One LIFO burst of `wild`: 1..1000 blocks of 8..128 B (log-uniform), allocated, then
/// freed in reverse. `WJ_PROF` times the two phases as units.
pub(super) fn burst<A: ArmAlloc>(run: &mut Run, r: &mut Rng) {
    let n = 1 + r.below(1000);
    let mut b = Vec::with_capacity(n);
    let t0 = run.prof.is_some().then(Instant::now);
    for _ in 0..n {
        let s = r.log_size(8, 128);
        b.push((run.alloc::<A>(s), s));
    }
    let t1 = run.prof.is_some().then(Instant::now);
    while let Some((p, s)) = b.pop() {
        run.free::<A>(p, s);
    }
    if let (Some(f), Some(t0), Some(t1)) = (run.prof.as_mut(), t0, t1) {
        f.burst_alloc.0 += (t1 - t0).as_nanos() as u64;
        f.burst_alloc.1 += n as u64;
        f.burst_free.0 += t1.elapsed().as_nanos() as u64;
        f.burst_free.1 += n as u64;
    }
}

/// The `large` scenario family: the pre-existing `large` workload and
/// task-#353 `large_dense`. The two are separate, self-contained function
/// bodies (no `dense` bool branch in the hot path of either): the SAME
/// sizes, replacement count and seed stream (`r` is consumed in exactly the
/// same order for both), the same alloc/free/replacement counts, the same
/// sampling points and the same `free_all` teardown. `large` is exactly the
/// pre-extraction `large` body (identical JSON, modulo time). `large_dense`
/// additionally touches ONE byte at the start of each fresh block's
/// 4 KiB pages ([`touch_pages`]). The touched values are
/// written constants (the low byte of the page index), and every
/// deterministic page write's value is folded into `checksum`; the results are
/// identical across arms. (No exact difference vs `large` is claimed: page 0's
/// byte value 0 is later overwritten/replaced by `Run::free`'s first-byte
/// checksum contribution, so the delta is not simply the sum of all page
/// bytes.) Page touches happen
/// INSIDE the timed region, exactly like the first/last-byte writes of
/// `Run::alloc`.
pub(super) fn large<A: ArmAlloc>(run: &mut Run, r: &mut Rng, scale: f64) {
    let mut v: Blocks = Vec::new();
    while (run.live as f64) < GIB * scale {
        let s = r.log_size(64 << 10, 32 << 20);
        let p = run.alloc::<A>(s);
        v.push((p, s));
    }
    sample_smaps(run);
    for k in 0..(5_000.0 * scale) as usize {
        // P316: sample every 1000 replacements of the large wave.
        if k % 1000 == 0 {
            sample_smaps(run);
        }
        let k2 = r.below(v.len());
        run.free::<A>(v[k2].0, v[k2].1);
        let s = r.log_size(64 << 10, 32 << 20);
        let p = run.alloc::<A>(s);
        v[k2] = (p, s);
    }
    free_all::<A>(run, v);
}

/// `large_dense` — task-#353 dense variant of [`large`]: a duplicated body
/// with an additional deterministic page touch ([`touch_pages`]) after each
/// fresh alloc; same RNG draw order/count and sample points as `large`.
pub(super) fn large_dense<A: ArmAlloc>(run: &mut Run, r: &mut Rng, scale: f64) {
    let mut v: Blocks = Vec::new();
    while (run.live as f64) < GIB * scale {
        let s = r.log_size(64 << 10, 32 << 20);
        let p = run.alloc::<A>(s);
        touch_pages(run, p, 0, s);
        v.push((p, s));
    }
    // P404: arm the `initial_wave` tag for the EXISTING post-fill sampler
    // call (no new sampling point).
    // Boundary snapshot precedes this sample; sampler work belongs to next interval.
    if super::p455_touch_diag::is_active() {
        super::p455_touch_diag::boundary("initial_wave_end");
    }
    super::tail_diag::tag_next_initial_wave();
    sample_smaps(run);
    for k in 0..(5_000.0 * scale) as usize {
        // P316: sample every 1000 replacements of the large wave. P404 arms
        // a `replacement_{k}` tag only for positive multiples of 1000 — the
        // k=0 sampler call consumes NO tag and NO diagnostic read happens
        // there (the P316 sample itself remains).
        if k % 1000 == 0 {
            if k > 0 {
                if super::p455_touch_diag::is_active() {
                    let event = match k {
                        1000 => "replacement_1000_end",
                        2000 => "replacement_2000_end",
                        3000 => "replacement_3000_end",
                        4000 => "replacement_4000_end",
                        5000 => "replacement_5000_end",
                        6000 => "replacement_6000_end",
                        7000 => "replacement_7000_end",
                        8000 => "replacement_8000_end",
                        9000 => "replacement_9000_end",
                        _ => "replacement_10000_end",
                    };
                    super::p455_touch_diag::boundary(event);
                }
                super::tail_diag::tag_next_replacement(k as u64);
            }
            sample_smaps(run);
        }
        let k2 = r.below(v.len());
        run.free::<A>(v[k2].0, v[k2].1);
        let s = r.log_size(64 << 10, 32 << 20);
        let p = run.alloc::<A>(s);
        touch_pages(run, p, 0, s);
        v[k2] = (p, s);
    }
    // Final replacement boundary follows the last replacement operation, before
    // free_all's live-peak sampler; record exactly once for either active scale.
    if super::p455_touch_diag::is_active() {
        super::p455_touch_diag::boundary(if scale == 1.0 {
            "replacement_5000_end"
        } else {
            "replacement_10000_end"
        });
    }
    super::tail_diag::tag_next_live_peak();
    free_all::<A>(run, v);
    if super::p455_touch_diag::is_active() {
        super::p455_touch_diag::boundary("final_free_end");
    }
}

/// `vecgrow` chain geometry: reallocs growing powers of two from 64 KiB to
/// 32 MiB (nine realloc growth steps per chain — ten size levels: 64 KiB,
/// 128 KiB, 256 KiB, 512 KiB, 1, 2, 4, 8, 16, 32 MiB), each newly added 4 KiB
/// page of the tail touched once ([`touch_pages`]), then the grown buffer is
/// freed. At most [`VECGROW_SIMULTANEOUS`] chains are live at once; the
/// oldest one is freed (in insertion order, deterministic) before a new chain
/// starts, so the peak live set is 8 x 32 MiB = 256 MiB.
///
/// Scale: 128 chains at scale 1 (`VECGROW_CHAINS * scale`). Work estimate
/// (NOT a timing claim): per chain the sum of old payloads copied across all
/// nine growth steps, if every step moves, is 64 KiB + 128 KiB + ... + 16 MiB
/// = 32 MiB - 64 KiB (< 32 MiB), so 128 chains copy under ~4 GiB worst case;
/// each chain touches its final 32 MiB once, so 128 chains touch 4 GiB of
/// page bytes total — around 1-3 s on a shared CI host, comfortably inside
/// the "seconds, not minutes" budget, with headroom for scale 2 (256 chains)
/// still under a handful of seconds.
///
/// This is the workload intended to provoke moving Large reallocs (and the
/// fresh move-origin reservations they need) under the `sefer_rm1` /
/// `sefer_rm4` arms. Each chain makes NINE realloc API calls, but a realloc
/// is only a MOVE when the growth does not fit the block's current Large
/// span: a call whose growth still fits its span may extend in place and
/// then neither frees the origin nor creates a fresh move-origin
/// reservation, so "nine API calls per chain" is a worst-case counting of
/// moving Large reallocs. Expected ReallocMoveOnly activation on Linux
/// (`advise_fresh_large`,
/// `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs`):
/// - the origin filter (lines ~99-106) admits ONLY `ReservationOrigin::ReallocMove`
///   when `huge_page_origins(ReallocMoveOnly)` is published — fresh-allocation
///   reservations get neither advice nor a `MADV_NOHUGEPAGE` pin;
/// - only fresh MOVE destinations are advised, and only when ELIGIBLE
///   (`ThpAdvice::eligible`,
///   `crates/core/sefer-policy/src/policy/large_thp_runtime/thp_advice.rs`,
///   lines ~52-57): the REQUESTED size of the destination must reach
///   `min_bytes` (1 MiB for rm1, 4 MiB for rm4); eligibility alone does not
///   mean every realloc call advises — calls that stay in place (growth
///   fitting the available span) create no fresh destination at all, and the
///   Large cache may satisfy a moving call from a reused mapping instead of
///   a fresh one;
/// - when a fresh eligible move destination IS advised, the advised prefix is
///   the 2 MiB-rounded-down prefix of its span (`ThpAdvice::extent`,
///   `GRANULE = 2 MiB`), so a destination advises only once its span covers
///   at least one whole huge page — from the 2 MiB step on rm1, from the
///   4 MiB step on rm4;
/// - the Large cache path feeding the advice is the fresh-Large reservation of
///   the large cache (`crates/core/sefer-alloc-core/src/alloc_core/large/`,
///   `advise_fresh_large` called from `alloc_core_large.rs`).
pub(super) fn vecgrow<A: ArmAlloc>(run: &mut Run, scale: f64) {
    const VECGROW_CHAINS: f64 = 128.0;
    const VECGROW_SIMULTANEOUS: usize = 8;
    const VECGROW_MIN: usize = 64 << 10;
    const VECGROW_MAX: usize = 32 << 20;
    // At least one chain at any accepted scale (a zero count would divide by zero in the per-op time).
    let chains = ((VECGROW_CHAINS * scale) as usize).max(1);
    let mut live: Blocks = Vec::with_capacity(VECGROW_SIMULTANEOUS);
    // P316: one unified sample per 16 chains (a sampled peak, never per-op).
    for c in 0..chains {
        if c % 16 == 0 {
            sample_smaps(run);
        }
        if live.len() == VECGROW_SIMULTANEOUS {
            let (p, s) = live.remove(0);
            run.free::<A>(p, s);
        }
        let mut p = run.alloc::<A>(VECGROW_MIN);
        let mut size = VECGROW_MIN;
        touch_pages(run, p, 0, size);
        while size < VECGROW_MAX {
            let next = size * 2;
            let q = run.realloc::<A>(p, size, next);
            // The tail [size, next): every whole 4 KiB page whose first byte
            // lies at or after `size` and before `next` gets one byte. `size`
            // is always a page multiple here (64 KiB..32 MiB are powers of
            // two >= PAGE), so the tail starts page-aligned.
            touch_pages(run, q, size, next);
            p = q;
            size = next;
        }
        live.push((p, size));
    }
    free_all::<A>(run, live);
}

/// P673 (`examples/p673_large_handoff.rs`) hand-off workload, judge-ported.
/// LIVE 1 MiB blocks, every page touched ([`touch_pages`]); each step hands a
/// judge-seed-selected block to a consumer thread (freed via [`ArmAlloc::dealloc`]
/// off-`Run`) and allocates the replacement. Timer covers ONLY the loop; ops
/// == steps, so `ns_per_op` == P673 `ns_per_step`. RSS peak sampled every 100
/// steps like P673. Restricted to the audited default arms.
pub(super) fn large_handoff<A: ArmAlloc>(run: &mut Run, r: &mut Rng, scale: f64) -> u128 {
    assert!(
        matches!(run.arm, Arm::SeferDefault | Arm::Mi),
        "large_handoff: arm not audited for cross-thread frees"
    );
    const LIVE: usize = 1000;
    const HANDOFF_SIZE: usize = 1 << 20;
    let steps = ((20_000.0 * scale) as usize).max(1);
    // Untimed fill, directly through the arm face (p337-warmup precedent).
    let mut live: Vec<*mut u8> = Vec::with_capacity(LIVE);
    for _ in 0..LIVE {
        let p = A::alloc(HANDOFF_SIZE);
        assert!(!p.is_null(), "large_handoff fill allocation failed");
        touch_pages(run, p, 0, HANDOFF_SIZE);
        live.push(p);
    }
    run.live = LIVE * HANDOFF_SIZE;
    let (give, take) = std::sync::mpsc::sync_channel::<usize>(64);
    let consumer = std::thread::spawn(move || {
        let mut freed = 0usize;
        for addr in take {
            // Exposed provenance of a live `HANDOFF_SIZE` block, freed once.
            A::dealloc(core::ptr::with_exposed_provenance_mut(addr), HANDOFF_SIZE);
            freed += 1;
        }
        freed
    });
    let mut peak = 0u64;
    let t = Instant::now();
    for _ in 0..steps {
        let i = r.below(LIVE);
        run.sum = run.sum.wrapping_add(i as u64);
        give.send(live[i].expose_provenance()).unwrap();
        let p = A::alloc(HANDOFF_SIZE);
        assert!(!p.is_null(), "large_handoff replacement allocation failed");
        touch_pages(run, p, 0, HANDOFF_SIZE);
        live[i] = p;
        // P673: RSS peak every 100 steps, after the replacement.
        if run.ops.is_multiple_of(100) {
            peak = peak.max(std::hint::black_box(proc_memstat::snapshot().rss));
        }
        run.ops += 1;
    }
    let loop_ns = t.elapsed().as_nanos();
    drop(give);
    let freed = consumer.join().unwrap();
    assert_eq!(
        freed, steps,
        "large_handoff: joined free count {freed} != {steps} steps"
    );
    std::hint::black_box(peak);
    // Post-timer cleanup of the remaining live set.
    for p in live {
        A::dealloc(p, HANDOFF_SIZE);
    }
    run.live = 0;
    loop_ns
}

// ── Task #366: P337 realloc-chain scenarios ────────────────────────────────
//
// Three scenarios mirroring the P337 realloc cells
// (`examples/p337_fault_probe.rs`, `docs/perf/p337/`): one geometric realloc
// chain per timed run, exactly the P337 step counts and 8-byte geometric
// rounding (`p337_fault_probe::geometric_sizes`):
// - `realloc_x2_cold` — x2 chain, 16 steps, 64 B → 4 MiB (P337
//   `realloc-x2-4mib-copied`), no warm-up;
// - `realloc_x2_warm` — the SAME timed chain, preceded by ONE FULL untimed
//   warm-up chain (P337 `*-warm` semantics: geometric x2 64 B → 1 MiB, no
//   canary writes, final block freed) run from [`realloc_prepare`], i.e.
//   OUTSIDE the timed region and OUTSIDE the realloc-counter and
//   fresh-advice windows, whose baselines are taken after the warm-up;
// - `realloc_x1p25`  — x1.25 chain, 32 steps, 64 B → 96,256 B. The endpoint
//   is 96,256 B (~94 KiB), NOT 1 MiB: the chain never reaches its 1 MiB
//   target inside the 32-step cap (the P337 `realloc-x1p25-1mib-copied`
//   geometry), so the whole chain stays BELOW the rm1 1 MiB advice minimum.
//
// The observability API (`SeferAlloc::dbg_realloc_counters`) is PASSIVE —
// there is no heap-bind accessor and none is used or needed; the counter and
// advice baselines are read around the timer in `enabled.rs`.

/// P337 chain step caps: x2 = 16 steps, x1.25 = 32 (`examples/p337_fault_probe.rs`).
const P337_X2_STEPS: usize = 16;
const P337_X1P25_STEPS: usize = 32;

/// P337 geometric chain: `max_steps` steps of `num/den` growth from `start`,
/// each step rounded up to the 8-byte alignment, stopping at `target`.
/// Identical arithmetic to `p337_fault_probe::geometric_sizes`.
fn p337_geometric_sizes(
    start: usize,
    num: usize,
    den: usize,
    target: usize,
    max_steps: usize,
) -> Vec<usize> {
    const ALIGN: usize = 8;
    let mut sizes = Vec::new();
    let mut cur = start;
    for _ in 0..max_steps {
        if cur >= target {
            break;
        }
        let mut next = cur
            .checked_mul(num)
            .expect("chain size overflow")
            .div_ceil(den);
        next = next.div_ceil(ALIGN) * ALIGN;
        if next <= cur {
            next = cur + ALIGN;
        }
        sizes.push(next);
        cur = next;
    }
    sizes
}

/// Untimed P337 warm-up chain (`realloc_x2_warm` only): ONE FULL geometric x2
/// chain 64 B → 1 MiB, no canary writes, final block freed. Allocated and
/// freed directly through the arm's face (NOT through [`Run`]), so the run's
/// ops/live/checksum accounting covers only the timed chain.
fn p337_warmup_chain<A: ArmAlloc>() {
    let sizes = p337_geometric_sizes(64, 2, 1, 1 << 20, P337_X2_STEPS);
    let mut ptr = A::alloc(64);
    let mut cur = 64;
    for &sz in &sizes {
        // SAFETY: `ptr` is a live block of `cur` bytes from this arm; each
        // realloc returns a live block of `sz` bytes.
        ptr = A::realloc(ptr, cur, sz);
        cur = sz;
    }
    // SAFETY: `ptr` is the live final block of `cur` bytes, freed exactly once.
    A::dealloc(ptr, cur);
}

/// Pre-timer preparation for the P337-chain scenarios: called by `enabled.rs`
/// BEFORE the timer and BEFORE both the realloc-counter baseline and the
/// fresh-advice baseline, so the warm-up chain sits outside the timed region
/// AND outside the counter/advice windows. No-op for every other scenario
/// (`realloc_x2_cold` and `realloc_x1p25` prepare nothing).
pub(super) fn realloc_prepare<A: ArmAlloc>(_run: &mut Run, scenario: &str) {
    if scenario == "realloc_x2_warm" {
        p337_warmup_chain::<A>();
    }
}

/// One timed P337 chain: a 64 B alloc, the chain's realloc steps through
/// [`Run::realloc`] (which asserts success and keeps the live accounting),
/// then the `free_all` teardown (which also samples smaps at the live peak).
fn p337_realloc_chain<A: ArmAlloc>(run: &mut Run, sizes: &[usize]) {
    let mut ptr = run.alloc::<A>(64);
    let mut cur = 64;
    for &sz in sizes {
        ptr = run.realloc::<A>(ptr, cur, sz);
        cur = sz;
    }
    free_all::<A>(run, vec![(ptr, cur)]);
}

/// `realloc_x2_cold` / `realloc_x2_warm` timed body: x2 chain, 16 steps,
/// 64 B → 4 MiB (P337 `realloc-x2-4mib-copied` geometry).
pub(super) fn realloc_chain_x2<A: ArmAlloc>(run: &mut Run) {
    p337_realloc_chain::<A>(run, &p337_geometric_sizes(64, 2, 1, 4 << 20, P337_X2_STEPS));
}

/// `realloc_x1p25` timed body: x1.25 chain, 32 steps, 64 B → 96,256 B
/// (P337 `realloc-x1p25-1mib-copied` geometry). Below the rm1 1 MiB advice
/// minimum end to end, so fresh THP advice is NOT applicable here: a zero
/// advice count is expected and is never evidence of activation or its
/// absence.
pub(super) fn realloc_chain_x1p25<A: ArmAlloc>(run: &mut Run) {
    p337_realloc_chain::<A>(
        run,
        &p337_geometric_sizes(64, 5, 4, 1 << 20, P337_X1P25_STEPS),
    );
}
