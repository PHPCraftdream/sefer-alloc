//! `getrusage(RUSAGE_SELF)` fault snapshot for the p318 first-touch probe.
//! Thin wrapper over the direct FFI in `ffi.rs`; off-Linux returns zeros
//! (the example dies before measuring off-Linux anyway).

/// One fault-count snapshot: process-wide (minflt, majflt).
#[derive(Clone, Copy)]
pub struct FaultSnap {
    pub minflt: u64,
    pub majflt: u64,
}

pub fn snapshot() -> FaultSnap {
    let (minflt, majflt) = super::ffi::faults();
    FaultSnap { minflt, majflt }
}

impl FaultSnap {
    /// Checked delta; a DECREASE of a monotonic kernel counter is a genuine
    /// anomaly and panics rather than wrapping into a plausible value.
    pub fn delta(&self, post: FaultSnap) -> (u64, u64) {
        (
            post.minflt
                .checked_sub(self.minflt)
                .expect("getrusage minflt decreased"),
            post.majflt
                .checked_sub(self.majflt)
                .expect("getrusage majflt decreased"),
        )
    }
}
