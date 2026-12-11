//! Per-run workload state (`Run`) and the `Blocks` handle list — moved
//! verbatim out of `enabled.rs` for the 1000-line file-length limit (code
//! transfer only, no behavior change). Every item is `pub(super)` so the
//! sibling scenario/diagnostic modules reach it through `super::` exactly as
//! before; the methods and field set are unchanged byte-for-byte.

use std::time::Instant;

use super::{a_alloc, a_dealloc, a_realloc, Arm, Prof, SegModel};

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
}

impl Run {
    pub(super) fn note(&mut self, op: usize, size: usize, t: Option<Instant>) {
        if let (Some(s), Some(t)) = (self.split.as_mut(), t) {
            let e = &mut s[op][usize::from(size > 256 << 10)];
            e.0 += t.elapsed().as_nanos() as u64;
            e.1 += 1;
        }
    }
    pub(super) fn alloc(&mut self, size: usize) -> *mut u8 {
        let t = self.split.map(|_| Instant::now());
        let tp = (self.prof.is_some() && size > 256 << 10).then(Instant::now);
        let p = a_alloc(self.arm, size);
        self.note(0, size, t);
        assert!(!p.is_null(), "allocation of {size} bytes failed");
        // SAFETY: `p` is a fresh block of `size` >= 1 bytes.
        unsafe {
            p.write(size as u8);
            p.add(size - 1).write(1);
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
    pub(super) fn free(&mut self, p: *mut u8, size: usize) {
        // SAFETY: `p` is a live block of `size` bytes written by `alloc`.
        self.sum = self.sum.wrapping_add(unsafe { p.read() } as u64);
        let t = self.split.map(|_| Instant::now());
        let tp = (self.prof.is_some() && !self.teardown && size > 256 << 10).then(Instant::now);
        if let Some(m) = self.seg.as_mut() {
            m.on_free(p, size);
        }
        a_dealloc(self.arm, p, size);
        self.note(1, size, t);
        if let (Some(f), Some(tp)) = (self.prof.as_mut(), tp) {
            f.large_free.0 += tp.elapsed().as_nanos() as u64;
            f.large_free.1 += 1;
        }
        self.ops += 1;
        self.live -= size;
    }
    pub(super) fn realloc(&mut self, p: *mut u8, old: usize, new: usize) -> *mut u8 {
        let tp = self.prof.is_some().then(Instant::now);
        let q = a_realloc(self.arm, p, old, new);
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
