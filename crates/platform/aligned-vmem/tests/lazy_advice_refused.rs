//! A lazy-decommit advice refused with `EINVAL` is followed by the eager one.
#![cfg(all(
    any(target_os = "linux", target_os = "android"),
    feature = "fault-injection",
    not(miri),
    not(aligned_vmem_mock)
))]

use aligned_vmem::fault_injection::arm_fail_next_lazy_advice;
use aligned_vmem::{decommit_lazy, reserve_aligned};

/// Larger than, and aligned to, a huge page, so `huge-pages` builds take it too.
const SPAN: usize = 4 << 20;
const PART: usize = 2 << 20;

/// One test: the armed refusal is process-wide, a parallel caller would take it.
#[test]
fn refused_lazy_advice_falls_back_once() {
    let r = reserve_aligned(SPAN, SPAN).expect("reservation");
    let base = r.as_ptr();
    // SAFETY: the whole span is committed, writable and stays mapped; `[0, PART)`
    // lies inside it and its bytes are not needed.
    unsafe {
        // Ordinary path: the range stays writable after the lazy advice.
        base.write_bytes(0xAB, SPAN);
        decommit_lazy(base, 0, PART);
        base.write(0xCD);
        assert_eq!(base.read(), 0xCD);
        assert_eq!(base.add(PART).read(), 0xAB);

        base.write_bytes(0xAB, SPAN);
        arm_fail_next_lazy_advice(1);
        decommit_lazy(base, 0, PART);
        assert_eq!(base.read(), 0, "eager advice must have run");
        assert_eq!(base.add(PART - 1).read(), 0);
        assert_eq!(base.add(PART).read(), 0xAB, "outside the range");
    }
}
