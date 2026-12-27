//! Task #671: the opt-in aligned scenarios `aligned_128` and `aligned_64k`.
//!
//! Both allocate through an EXPLICIT `Layout` handed to the arm's allocator
//! static directly (`SEFER_DEFAULT` / `MI`, the exact P651 `base` and `mi`
//! statics), never through the shared arm face (which pins `ALIGN = 8`): the
//! identical explicit layout for both statics. `aligned_128` is the
//! representative small cell: 128 bytes at 128-byte alignment. `aligned_64k`
//! is a fixed 64 KiB ALIGNMENT — far above the 4 KiB base pages — with a
//! chosen PAYLOAD of 256 KiB (4 x 64 KiB) per block, so each block spans
//! multiple aligned units. This is an allocation-alignment probe, NOT a
//! claim about the Windows 64 KiB allocation granularity.
//!
//! Fail closed: unaudited arms are rejected at runtime (the `large_handoff`
//! precedent); `aligned_64k` additionally on any triple but Linux x86_64 and
//! Windows x86_64; every allocation is asserted non-null and aligned. The
//! batch is a bounded seeded slot set — at scale 1 exactly 256 allocations
//! (4 x 64 slots), a short synthetic cell, NOT a wall-clock workload — and
//! work/checksum fold from the loop index and written constants only, never
//! from addresses, so every arm performs identical work.

use std::alloc::{GlobalAlloc, Layout};

use super::arm::Arm;
use super::run::Run;
use super::scenarios::Rng;
use super::{MI, SEFER_DEFAULT};

/// `aligned_128`: 128-byte payload at 128-byte alignment (one exact cell).
pub(super) fn aligned_128(run: &mut Run, r: &mut Rng, scale: f64) {
    aligned_batch(run, r, scale, 128, 128, "aligned_128");
}

/// `aligned_64k`: 64 KiB alignment with a 256 KiB payload (4 aligned units).
pub(super) fn aligned_64k(run: &mut Run, r: &mut Rng, scale: f64) {
    const SUPPORTED: bool = (cfg!(target_os = "linux") && cfg!(target_arch = "x86_64"))
        || (cfg!(target_os = "windows") && cfg!(target_arch = "x86_64"));
    // The `thp_die` exit-2 gate precedent: fail closed BEFORE any allocation.
    if !SUPPORTED {
        super::thp_die("aligned_64k: unsupported host for a fixed 64 KiB alignment");
    }
    aligned_batch(run, r, scale, 256 << 10, 64 << 10, "aligned_64k");
}

/// The shared batch: a bounded seeded slot set of identical explicit-layout
/// allocations. At most `SLOTS` live blocks; when full, a seeded slot is
/// freed (its written byte folded back into the checksum) and replaced. One
/// final drain frees the rest; `run.ops` counts one per alloc and one per
/// free exactly like [`Run::alloc`]/[`Run::free`].
fn aligned_batch(
    run: &mut Run,
    r: &mut Rng,
    scale: f64,
    size: usize,
    align: usize,
    name: &'static str,
) {
    assert!(
        matches!(run.arm, Arm::SeferDefault | Arm::Mi),
        "{name}: arm not audited for explicit aligned layouts"
    );
    // The IDENTICAL explicit layout for both statics (const-validated).
    const fn layout(size: usize, align: usize) -> Layout {
        match Layout::from_size_align(size, align) {
            Ok(l) => l,
            Err(_) => panic!("aligned scenario: invalid layout"),
        }
    }
    let l = layout(size, align);
    let g: &dyn GlobalAlloc = match run.arm {
        Arm::SeferDefault => &SEFER_DEFAULT,
        _ => &MI,
    };
    const SLOTS: usize = 64;
    let steps = ((SLOTS as f64 * 4.0 * scale) as usize).max(1);
    let mut live: Vec<*mut u8> = Vec::with_capacity(SLOTS);
    for i in 0..steps {
        if live.len() == SLOTS {
            let p = live.swap_remove(r.below(live.len()));
            // SAFETY: `p` is a live block of `size` bytes written below.
            run.sum = run.sum.wrapping_add(u64::from(unsafe { p.read() }));
            // SAFETY: `p` came from `g` with the layout above; freed once.
            unsafe { g.dealloc(p, l) };
            run.ops += 1;
            run.live -= size;
        }
        // SAFETY: valid nonzero, power-of-two-align layout; freed exactly once.
        let p = unsafe { g.alloc(l) };
        assert!(!p.is_null(), "{name}: allocation of {size} bytes failed");
        // Address-only check; the integer is never dereferenced.
        assert!(
            p.addr().is_multiple_of(align),
            "{name}: allocation not {align}-byte aligned"
        );
        // The folded work value is a constant of the loop index only.
        let v = (i as u8) | 1;
        // SAFETY: `p` is a fresh block of at least `size` >= 1 bytes.
        unsafe { p.write(v) };
        run.ops += 1;
        run.sum = run.sum.wrapping_add(u64::from(v));
        run.live += size;
        live.push(p);
    }
    for p in live {
        // SAFETY: each `p` is a live block of `size` bytes written above.
        run.sum = run.sum.wrapping_add(u64::from(unsafe { p.read() }));
        // SAFETY: `p` came from `g` with the layout above; freed once.
        unsafe { g.dealloc(p, l) };
        run.ops += 1;
        run.live -= size;
    }
    assert_eq!(run.live, 0, "{name}: live bytes left after the drain");
}
