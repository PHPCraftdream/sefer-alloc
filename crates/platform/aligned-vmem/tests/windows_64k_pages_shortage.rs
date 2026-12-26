//! Which `VirtualAlloc2` errors switch the 64 KiB path off. Own binary: the
//! switch is permanent.
#![cfg(all(
    windows,
    target_pointer_width = "64",
    feature = "windows-64k-pages",
    feature = "fault-injection",
    not(miri),
    not(aligned_vmem_mock)
))]

use aligned_vmem::fault_injection::arm_refuse_64k_pages_with_error;
use aligned_vmem::{try_reserve_aligned_prefer_64k_pages, windows_64k_pages_available};

const SPAN: usize = 4 << 20;

fn reserve() {
    let r = try_reserve_aligned_prefer_64k_pages(SPAN, SPAN).expect("reservation");
    assert_eq!(r.as_ptr().addr() % SPAN, 0);
}

#[test]
fn only_a_non_shortage_refusal_latches() {
    assert!(windows_64k_pages_available(), "needs VirtualAlloc2");
    for code in [8, 14, 1450, 1451, 1452, 1453, 1454, 1455, 1816] {
        arm_refuse_64k_pages_with_error(code);
        reserve();
        assert!(windows_64k_pages_available(), "code {code} is a shortage");
    }
    // ERROR_INVALID_PARAMETER
    arm_refuse_64k_pages_with_error(87);
    reserve();
    assert!(!windows_64k_pages_available());
}
