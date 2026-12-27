//! `try_reserve_aligned_prefer_64k_pages`: alignment, zeroed memory, partial
//! decommit and recommit, and which reservations are counted. One test per
//! binary: the counter is process-global.
#![cfg(all(feature = "windows-64k-pages", not(miri), not(aligned_vmem_mock)))]

use aligned_vmem::{
    reserve_aligned, try_reserve_aligned_prefer_64k_pages, windows_64k_page_reservations,
};

const SPAN: usize = 4 << 20;
const KIB: usize = 1024;
/// Whether the 64 KiB path exists in this build.
const NATIVE: u64 = cfg!(all(windows, target_pointer_width = "64")) as u64;

#[test]
fn sixty_four_k_reservation_behaves_like_a_plain_one() {
    #[cfg(all(windows, target_pointer_width = "64"))]
    assert!(pre_crt::OK.load(core::sync::atomic::Ordering::Relaxed));
    let start = windows_64k_page_reservations();
    let plain = reserve_aligned(SPAN, SPAN).expect("plain reserve");
    drop(plain);
    assert_eq!(windows_64k_page_reservations(), start, "plain path counted");

    // Not a multiple of 64 KiB, and alignment below 64 KiB: plain path.
    for (size, align) in [(SPAN + 16 * KIB, SPAN), (SPAN, 16 * KIB)] {
        let r = try_reserve_aligned_prefer_64k_pages(size, align).expect("fallback");
        assert_eq!(r.len(), size);
        assert_eq!(windows_64k_page_reservations(), start, "{size}/{align}");
    }

    let mut r = try_reserve_aligned_prefer_64k_pages(SPAN, SPAN).expect("reserve");
    assert_eq!(
        windows_64k_page_reservations(),
        start + NATIVE,
        "activation"
    );
    let base = r.as_ptr();
    assert_eq!(base.addr() % SPAN, 0);
    assert_eq!(r.len(), SPAN);
    if NATIVE == 1 {
        assert_eq!(r.reservation_ptr(), base);
        assert_eq!(r.reservation_len(), SPAN);
    }
    for offset in (0..SPAN).step_by(4 * KIB) {
        // SAFETY: `offset < SPAN`, committed and owned by `r`.
        unsafe {
            assert_eq!(base.add(offset).read(), 0, "fresh byte at {offset}");
            base.add(offset).write(0x5A);
        }
    }
    // A range inside one 64 KiB page, and a whole 64 KiB page. Both are
    // page-aligned on 4 KiB hosts; elsewhere the small one is skipped.
    for (start, len) in [(68 * KIB, 4 * KIB), (256 * KIB, 64 * KIB)] {
        if len % aligned_vmem::page_size() != 0 {
            continue;
        }
        r.decommit(start, start + len);
        assert!(r.recommit(start, start + len), "recommit {start}");
        // SAFETY: recommitted range and its committed neighbours.
        unsafe {
            if cfg!(windows) {
                assert_eq!(base.add(start).read(), 0, "recommitted reads zero");
                assert_eq!(base.add(start + len - 4 * KIB).read(), 0);
            }
            assert_eq!(base.add(start - 4 * KIB).read(), 0x5A, "left neighbour");
            assert_eq!(base.add(start + len).read(), 0x5A, "right neighbour");
            base.add(start).write(1);
        }
    }
    drop(r);
}

/// Loader-lock regression (audit finding O-13): a `.CRT$XLB` callback runs on
/// process attach, before `.CRT$XCU` startup. It proves the 64 KiB path can be
/// reserved pre-CRT while still reporting itself unactivated and unavailable —
/// red on a lazy `GetModuleHandleW` resolver, green after it moved to startup.
#[cfg(all(windows, target_pointer_width = "64"))]
mod pre_crt {
    use super::*;
    use core::{
        ffi::c_void,
        sync::atomic::{AtomicBool, Ordering},
    };
    pub(super) static OK: AtomicBool = AtomicBool::new(false);
    #[used]
    #[link_section = ".CRT$XLB"]
    static CALLBACK: extern "system" fn(*mut c_void, u32, *mut c_void) = attach;
    extern "system" fn attach(_: *mut c_void, reason: u32, _: *mut c_void) {
        if reason == 1 {
            let r = try_reserve_aligned_prefer_64k_pages(SPAN, SPAN);
            OK.store(
                r.is_ok()
                    && windows_64k_page_reservations() == 0
                    && !aligned_vmem::windows_64k_pages_available(),
                Ordering::Relaxed,
            );
        }
    }
}
