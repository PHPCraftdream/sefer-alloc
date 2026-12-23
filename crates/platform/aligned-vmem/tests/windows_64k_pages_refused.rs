//! A refused `MEM_64K_PAGES` call falls back to the plain path and switches the
//! 64 KiB path off for the process. Own binary: the switch is permanent.
#![cfg(all(
    windows,
    target_pointer_width = "64",
    feature = "windows-64k-pages",
    feature = "fault-injection",
    not(miri),
    not(aligned_vmem_mock)
))]

use aligned_vmem::fault_injection::arm_refuse_next_64k_pages;
use aligned_vmem::{try_reserve_aligned_prefer_64k_pages, windows_64k_page_reservations};

const SPAN: usize = 4 << 20;

#[test]
fn one_refusal_falls_back_and_latches() {
    arm_refuse_next_64k_pages(1);
    for attempt in 0..3 {
        let r = try_reserve_aligned_prefer_64k_pages(SPAN, SPAN).expect("plain fallback");
        assert_eq!(r.as_ptr().addr() % SPAN, 0, "attempt {attempt}");
        // SAFETY: first and last byte of the committed span.
        unsafe {
            r.as_ptr().write(1);
            r.as_ptr().add(SPAN - 1).write(1);
        }
        assert_eq!(windows_64k_page_reservations(), 0, "attempt {attempt}");
    }
}
