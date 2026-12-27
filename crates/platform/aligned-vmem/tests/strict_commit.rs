//! Task #682 (audit 648/N1): Linux x86_64 strict-commit gate. Under
//! `--cfg aligned_vmem_strict_commit` lazy reservations are `PROT_NONE` until committed.

#![cfg(aligned_vmem_strict_commit)]
#![cfg(feature = "lazy-commit")]
#![cfg(target_os = "linux")]
#![cfg(target_arch = "x86_64")]
#![cfg(not(miri))]
#![cfg(not(aligned_vmem_mock))]

use aligned_vmem::{
    page_size, try_commit_range, try_decommit, try_recommit, try_reserve_aligned_lazy,
    DecommitOutcome, LazyReservation,
};
use std::io::Write;
use std::os::unix::process::ExitStatusExt;
/// SAFETY: stores into a committed page; faulting calls run in a child expected to SIGSEGV.
#[inline(never)]
unsafe fn byte_store(p: *mut u8) {
    // SAFETY: `p` points into a committed page (or is a deliberate child probe).
    unsafe {
        core::arch::asm!(
            "mov byte ptr [{reg}], 1",
            reg = in(reg) core::hint::black_box(p),
            options(nostack),
        );
    }
}

fn strict_reservation() -> LazyReservation {
    let ps = page_size();
    let r = try_reserve_aligned_lazy(4 * ps, ps, ps).expect("strict lazy reservation");
    assert_eq!(r.len(), 4 * ps);
    assert_eq!(r.committed_len(), ps);
    assert!(r.as_ptr().addr().is_multiple_of(ps));
    r
}

#[test]
fn strict_commit_is_reported_as_honored() {
    assert!(aligned_vmem::lazy_commit_is_honored());
}

#[test]
fn strict_commit_initial_commit_is_writable() {
    let r = strict_reservation();
    // SAFETY: the first page is inside the initial commit.
    unsafe { byte_store(r.as_ptr()) };
}

#[test]
fn strict_commit_commit_range_makes_tail_writable() {
    let ps = page_size();
    let r = strict_reservation();
    // SAFETY: page-aligned tail inside the reservation.
    assert!(unsafe { try_commit_range(r.as_ptr(), ps, 4 * ps) }.is_ok());
    // SAFETY: the last page was committed by the call above.
    unsafe { byte_store(r.as_ptr().wrapping_add(3 * ps)) };
}

#[test]
fn strict_commit_decommit_then_recommit_is_writable() {
    let ps = page_size();
    let r = strict_reservation();
    // SAFETY: the first page is committed by the initial watermark.
    unsafe { byte_store(r.as_ptr()) };
    // SAFETY: first page of a live reservation.
    assert!(matches!(
        unsafe { try_decommit(r.as_ptr(), 0, ps) },
        Ok(DecommitOutcome::Advised)
    ));
    // SAFETY: recommits the page decommitted above.
    assert!(unsafe { try_recommit(r.as_ptr(), 0, ps) }.is_ok());
    // SAFETY: the first page is committed again.
    unsafe { byte_store(r.as_ptr()) };
}

fn expect_sigsegv(case: &str) {
    let out = std::process::Command::new(std::env::current_exe().unwrap())
        .args(["--exact", "strict_commit_child_crash_case", "--nocapture"])
        .env("SEFER_STRICT_COMMIT_CHILD", case)
        .output()
        .expect("spawn crash child");
    let stdout = String::from_utf8_lossy(&out.stdout);
    assert!(
        stdout.contains("STRICT_COMMIT_READY"),
        "no marker: {stdout}"
    );
    assert_eq!(out.status.signal(), Some(11), "case {case}: {out:?}");
}

// Negative controls: each re-exec's this binary as a child that must SIGSEGV.
#[test]
fn strict_commit_uncommitted_page_sigsegv() {
    expect_sigsegv("uncommitted");
}
#[test]
fn strict_commit_adjacent_page_sigsegv() {
    expect_sigsegv("adjacent");
}
#[test]
fn strict_commit_decommitted_page_sigsegv() {
    expect_sigsegv("decommitted");
}

/// Child entry: with the env set, libtest runs only this test and must SIGSEGV.
#[test]
fn strict_commit_child_crash_case() {
    let Some(case) = std::env::var("SEFER_STRICT_COMMIT_CHILD").ok() else {
        return;
    };
    let ps = page_size();
    let r = strict_reservation();
    let base = r.as_ptr();
    if case != "uncommitted" {
        // SAFETY: page-aligned middle range inside the reservation.
        assert!(unsafe { try_commit_range(base, ps, 2 * ps) }.is_ok());
    }
    let (committed, probed) = match case.as_str() {
        // SAFETY (stores below): positive control first, then a faulting probe.
        "uncommitted" => (0, ps),
        "adjacent" => (ps, 2 * ps),
        "decommitted" => {
            // SAFETY: page 1 of a live reservation.
            let dec = unsafe { try_decommit(base, ps, 2 * ps) };
            assert!(matches!(dec, Ok(DecommitOutcome::Advised)));
            (0, ps)
        }
        other => panic!("unknown crash case: {other}"),
    };
    // SAFETY: `committed` offset is committed (positive control).
    unsafe { byte_store(base.wrapping_add(committed)) };
    println!("STRICT_COMMIT_READY {case}");
    std::io::stdout().flush().expect("flush ready marker");
    // SAFETY: deliberately faulting probe in a disposable child.
    unsafe { byte_store(base.wrapping_add(probed)) };
    panic!("case {case}: probe store survived");
}
