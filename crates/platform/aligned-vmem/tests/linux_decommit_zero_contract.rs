//! Integration test: on Linux native, the PUBLIC eager-decommit path
//! (`Reservation::try_decommit`) discards the page contents on re-access,
//! on a runtime independently proven to support discard-on-decommit.
//!
//! Outcome vs. guarantee separation this file keeps:
//! - `Ok(DecommitOutcome::Advised)` from the public API means only that the
//!   selected backend accepted the request — never that memory was zeroed.
//! - The reclaim+zero guarantee for the ordinary eager path is answered by
//!   the compile-time query `Reservation::decommit_reclaims_and_zeroes()`.
//! - The runtime actually discarding (not merely accepting) is proven here
//!   by a TEST-LOCAL independent probe: a separate page reserved through the
//!   public `reserve_aligned`, dirtied with a volatile sentinel, discarded
//!   by a direct FFI `madvise(MADV_DONTNEED)` call made by THIS file, and
//!   volatile-read back. The probe never calls `try_decommit` or any
//!   `Reservation` decommit method, so it cannot share fate with the code
//!   under test.
//!
//! Counterfactual (explicit): if the public path ever stops zeroing after
//! the backend accepts on a runtime where the independent probe proved
//! discard support, the byte-level assertions below fail. Conversely, if the
//! host legitimately does not discard on `MADV_DONTNEED` (e.g. emulation or
//! an advisory kernel), the direct probe returns `false` and the test skips
//! — it does not report a false pass or a false failure.
#![cfg(all(target_os = "linux", not(aligned_vmem_mock)))]

use aligned_vmem::{page_size, reserve_aligned, DecommitOutcome, Reservation};

// Test-local direct FFI: `madvise(2)` only, no crate backend involvement.
extern "C" {
    fn madvise(
        addr: *mut core::ffi::c_void,
        length: usize,
        advice: core::ffi::c_int,
    ) -> core::ffi::c_int;
}

const MADV_DONTNEED: core::ffi::c_int = 4;
const SENTINEL: u8 = 0xA5;

/// Independent probe of the runtime's discard-on-decommit support, using a
/// page that the code under test never touches.
///
/// Returns `true` only if BOTH: the direct `madvise(MADV_DONTNEED)` syscall
/// succeeded AND a volatile read-back of the sentinel byte returned zero.
/// Any other outcome (syscall failure, nonzero residue) returns `false` and
/// the caller skips.
fn supports_eager_decommit_zero() -> bool {
    let ps = page_size();
    let Some(r) = reserve_aligned(ps, ps) else {
        return false;
    };
    let base = r.as_ptr();
    // SAFETY: `base` is the aligned, live, caller-owned base of a
    // `ps`-byte reservation; the write touches offset 0 only.
    unsafe {
        base.write_volatile(SENTINEL);
    }
    // SAFETY: FFI contract of `madvise(2)`: `base` is page-aligned
    // (`reserve_aligned` guarantees `ps`-alignment and `page_size()`
    // granularity), the length `ps` is a page multiple, and the range
    // stays inside the live reservation owned for the whole call.
    let rc = unsafe { madvise(base.cast(), ps, MADV_DONTNEED) };
    // SAFETY: same live reservation, offset 0, exclusive ownership.
    let zeroed = unsafe { base.read_volatile() == 0 };
    drop(r);
    rc == 0 && zeroed
}

#[test]
fn try_decommit_zeroes_page_after_backend_accepts_on_proven_runtime() {
    // Guard 1: synthetic-`Advised` backends answer `false` here; the mock
    // cfg is already compiled out by the file-level cfg. Skip if the
    // compile-time contract is not the ordinary native eager path.
    if !Reservation::decommit_reclaims_and_zeroes() {
        eprintln!("skip: decommit_reclaims_and_zeroes() is false in this build");
        return;
    }
    // Guard 2: the runtime must PROVE discard support through the
    // independent, code-under-test-free probe before we trust the public
    // path to zero. Acceptance without discard (emulation, advisory
    // kernels) skips rather than misreports.
    if !supports_eager_decommit_zero() {
        eprintln!("skip: independent direct-madvise probe found no discard support");
        return;
    }
    let ps = page_size();
    // A DIFFERENT span from the probe's — the code under test gets a page
    // the probe never wrote.
    let mut r = reserve_aligned(ps, ps).expect("reserve for public decommit path");
    let base = r.as_ptr();
    // SAFETY: byte writes at offsets `0..ps` of the live, exclusively
    // owned `ps`-byte reservation.
    unsafe {
        for i in 0..ps {
            base.add(i).write_volatile(0xFF);
        }
    }
    let outcome = r.try_decommit(0, ps);
    assert_eq!(
        outcome,
        Ok(DecommitOutcome::Advised),
        "public try_decommit on an ordinary Linux span must be accepted"
    );
    // Counterfactual: if the public path stops zeroing after backend
    // acceptance on this probe-proven runtime, every mismatching byte
    // fails this assertion.
    // SAFETY: byte reads at offsets `0..ps` of the still-live, exclusively
    // owned reservation.
    unsafe {
        for i in 0..ps {
            let byte = base.add(i).read_volatile();
            assert_eq!(byte, 0, "byte {i} not zero after public try_decommit");
        }
    }
}
