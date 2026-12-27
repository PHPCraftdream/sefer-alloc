//! Task #698: a refused aligned `VirtualAlloc2` falls back to the probe path,
//! still one exact region, and the next reservation uses the call again. One
//! test per binary: the counters and the fault hook are process-global.
#![cfg(all(
    windows,
    target_pointer_width = "64",
    not(miri),
    not(aligned_vmem_mock),
    feature = "fault-injection",
    feature = "bench-internals"
))]

use aligned_vmem::fault_injection::arm_refuse_next_aligned_reserve;
use aligned_vmem::{
    reserve_aligned, reset_bench_internals_counters, windows_reserve_commit_aligned_calls,
};

const SPAN: usize = 320 * 1024;
const ALIGN: usize = 4 << 20;

#[test]
fn a_refused_aligned_call_takes_the_probe_path() {
    reset_bench_internals_counters();
    arm_refuse_next_aligned_reserve(1);
    for expected_calls in [0, 1] {
        let r = reserve_aligned(SPAN, ALIGN).expect("reserve");
        let base = r.as_ptr();
        assert_eq!(base.addr() % ALIGN, 0);
        assert_eq!(r.reservation_ptr(), base);
        assert_eq!(r.reservation_len(), SPAN);
        // SAFETY: `base..base+SPAN` is the committed span of `r`.
        unsafe {
            base.add(SPAN - 1).write(0x5A);
            assert_eq!(base.add(SPAN - 1).read(), 0x5A);
        }
        assert_eq!(windows_reserve_commit_aligned_calls(), expected_calls);
    }
}
