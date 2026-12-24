//! Write-prefetch hint for the cache line of a free block.

/// Ask for the line holding `p` in an exclusive state: `prefetchw` on x86_64,
/// `prfm pstl1keep` on aarch64, nothing elsewhere and under Miri / Kani.
/// Any address is accepted, including null and dangling ones.
///
/// Raw `asm!`: `_mm_prefetch` with the ET0 hint may lower to `prefetcht0`
/// without the `prfchw` target feature. No run-time CPU check: 64-bit NetBurst
/// (family 15) faults on `prefetchw`.
#[doc(hidden)]
#[inline(always)]
#[allow(unsafe_code)]
// `nomem` with a pointer operand: a hint reads and writes nothing through it.
#[allow(clippy::pointers_in_nomem_asm_block)]
pub fn prefetch_for_write(p: *mut u8) {
    #[cfg(all(target_arch = "x86_64", not(any(miri, kani))))]
    // SAFETY: a prefetch hint does not fault for any address and reads or
    // changes no memory, register or flag.
    unsafe {
        core::arch::asm!(
            "prefetchw byte ptr [{p}]",
            p = in(reg) p,
            options(nostack, preserves_flags, nomem)
        );
    }
    #[cfg(all(target_arch = "aarch64", not(any(miri, kani))))]
    // SAFETY: as above.
    unsafe {
        core::arch::asm!(
            "prfm pstl1keep, [{p}]",
            p = in(reg) p,
            options(nostack, preserves_flags, nomem)
        );
    }
    #[cfg(any(miri, kani, not(any(target_arch = "x86_64", target_arch = "aarch64"))))]
    let _ = p;
}
