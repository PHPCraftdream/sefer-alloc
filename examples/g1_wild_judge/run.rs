//! Per-run workload state (`Run`) and the `Blocks` handle list. The
//! pre-existing state and helpers were moved verbatim out of `enabled.rs`
//! for the 1000-line file-length limit (code transfer only, no behavior
//! change); every item is `pub(super)` so the sibling scenario/diagnostic
//! modules reach it through `super::` exactly as before. P429 additionally
//! added diagnostic-only gated state and instrumentation hooks (see `p429`
//! below), so the field set and methods are no longer unchanged.

use std::time::Instant;

use super::arm_alloc::ArmAlloc;
use super::p429_diag::Phases;
use super::{Arm, Prof, SegModel};

pub(super) struct Run {
    pub(super) arm: Arm,
    pub(super) ops: u64,
    pub(super) sum: u64,
    pub(super) live: usize,
    /// `WJ_SEGMODEL=1`: see [`SegModel`].
    pub(super) seg: Option<SegModel>,
    /// `WJ_SPLIT=1`: ns and count per (alloc|free) x (block <= 256 KiB | larger).
    pub(super) split: Option<[[(u64, u64); 2]; 2]>,
    /// `WJ_PROF=1`: see [`Prof`].
    pub(super) prof: Option<Prof>,
    /// Inside `free_all`: frees count towards `Prof::teardown` only.
    pub(super) teardown: bool,
    /// P316: number of sampler call sites whose capture-mode
    /// `/proc/self/smaps` read/parse failed (each such sampling point is
    /// skipped for BOTH the peak and the snapshot — no rollup fallback).
    pub(super) smaps_errors: u64,
    /// P429: per-phase alloc/write/free accumulators; `Some` only in the
    /// active diagnostic build for `large` / `large_dense`, installed
    /// immediately before the timer. The field exists ONLY in the exact
    /// diagnostic-build conjunction, so no other build carries it (or the
    /// per-operation timer gates that read it).
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-dense-levers"
    ))]
    pub(super) p429: Option<Phases>,
}

impl Run {
    /// Construct the per-run state. The env-gated `WJ_*` diagnostics are
    /// exactly as before; the P429 accumulators are installed only in the
    /// exact diagnostic-build conjunction (the field does not exist
    /// elsewhere), so construction stays cfg-free at the `enabled.rs` call
    /// site.
    pub(super) fn new(arm: Arm) -> Self {
        Self {
            arm,
            ops: 0,
            sum: 0,
            live: 0,
            seg: std::env::var_os("WJ_SEGMODEL").map(|_| SegModel::new()),
            split: std::env::var_os("WJ_SPLIT").map(|_| [[(0, 0); 2]; 2]),
            prof: std::env::var_os("WJ_PROF").map(|_| Prof::default()),
            teardown: false,
            smaps_errors: 0,
            #[cfg(all(
                feature = "internals",
                feature = "bench-internals",
                feature = "alloc-decommit",
                feature = "large-dense-levers"
            ))]
            p429: None,
        }
    }
    pub(super) fn note(&mut self, op: usize, size: usize, t: Option<Instant>) {
        if let (Some(s), Some(t)) = (self.split.as_mut(), t) {
            let e = &mut s[op][usize::from(size > 256 << 10)];
            e.0 += t.elapsed().as_nanos() as u64;
            e.1 += 1;
        }
    }
    pub(super) fn alloc<A: ArmAlloc>(&mut self, size: usize) -> *mut u8 {
        let t = self.split.map(|_| Instant::now());
        let tp = (self.prof.is_some() && size > 256 << 10).then(Instant::now);
        #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-decommit",
            feature = "large-dense-levers"
        ))]
        let p429 = self.p429.is_some().then(Instant::now);
        let p = A::alloc(size);
        self.note(0, size, t);
        assert!(!p.is_null(), "allocation of {size} bytes failed");
        // SAFETY: `p` is a fresh block of `size` >= 1 bytes.
        unsafe {
            p.write(size as u8);
            p.add(size - 1).write(1);
        }
        #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-decommit",
            feature = "large-dense-levers"
        ))]
        if let (Some(a), Some(t)) = (self.p429.as_mut(), p429) {
            a.note_alloc(t, size);
        }
        if let (Some(f), Some(tp)) = (self.prof.as_mut(), tp) {
            f.large_alloc.0 += tp.elapsed().as_nanos() as u64;
            f.large_alloc.1 += 1;
        }
        self.ops += 1;
        self.live += size;
        self.sum = self.sum.wrapping_add(size as u64);
        p
    }
    pub(super) fn free<A: ArmAlloc>(&mut self, p: *mut u8, size: usize) {
        #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-decommit",
            feature = "large-dense-levers"
        ))]
        let p429 = self.p429.is_some().then(Instant::now);
        // SAFETY: `p` is a live block of `size` bytes written by `alloc`.
        self.sum = self.sum.wrapping_add(unsafe { p.read() } as u64);
        let t = self.split.map(|_| Instant::now());
        let tp = (self.prof.is_some() && !self.teardown && size > 256 << 10).then(Instant::now);
        if let Some(m) = self.seg.as_mut() {
            m.on_free(p, size);
        }
        A::dealloc(p, size);
        self.note(1, size, t);
        if let (Some(f), Some(tp)) = (self.prof.as_mut(), tp) {
            f.large_free.0 += tp.elapsed().as_nanos() as u64;
            f.large_free.1 += 1;
        }
        self.ops += 1;
        self.live -= size;
        #[cfg(all(
            feature = "internals",
            feature = "bench-internals",
            feature = "alloc-decommit",
            feature = "large-dense-levers"
        ))]
        if let (Some(a), Some(t)) = (self.p429.as_mut(), p429) {
            a.note_free(t, size);
        }
    }
    /// Take the P429 phase accumulators out of the run. Always present so
    /// `enabled.rs` stays cfg-free at the call site; the non-diagnostic
    /// build returns `None` without touching any field.
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-dense-levers"
    ))]
    pub(super) fn take_p429(&mut self) -> Option<Phases> {
        self.p429.take()
    }
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-dense-levers"
    )))]
    pub(super) fn take_p429(&mut self) -> Option<Phases> {
        let _ = self;
        None
    }
    /// Install the P429 phase accumulators immediately before the timer.
    /// Always present so `enabled.rs` stays cfg-free; the non-diagnostic
    /// build is a per-run no-op (no field, no scene work).
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-dense-levers"
    ))]
    pub(super) fn set_p429(&mut self, scenario: &str) {
        self.p429 = super::p429_diag::phases(scenario);
    }
    #[cfg(not(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-dense-levers"
    )))]
    pub(super) fn set_p429(&mut self, _scenario: &str) {
        let _ = self;
    }
    pub(super) fn realloc<A: ArmAlloc>(&mut self, p: *mut u8, old: usize, new: usize) -> *mut u8 {
        let tp = self.prof.is_some().then(Instant::now);
        let q = A::realloc(p, old, new);
        assert!(!q.is_null(), "reallocation to {new} bytes failed");
        // SAFETY: `q` holds `new` >= 1 bytes.
        unsafe { q.add(new - 1).write(2) };
        if let (Some(f), Some(tp)) = (self.prof.as_mut(), tp) {
            let e = if old.max(new) > 256 << 10 {
                &mut f.large_realloc
            } else {
                &mut f.small_realloc
            };
            e.0 += tp.elapsed().as_nanos() as u64;
            e.1 += 1;
            e.2 += u64::from(q != p);
        }
        self.ops += 1;
        self.live = self.live - old + new;
        q
    }
}

pub(super) type Blocks = Vec<(*mut u8, usize)>;
