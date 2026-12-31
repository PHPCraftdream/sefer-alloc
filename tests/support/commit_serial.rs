//! One lock per test binary: armed commit failures and the counters of commits
//! and released segments belong to the process, not to a test.

use std::sync::{Mutex, MutexGuard, PoisonError};

static SERIAL: Mutex<()> = Mutex::new(());

/// Held for a whole test. Leaves no armed failure behind, also after a panic.
pub struct CommitSerial(#[allow(dead_code)] MutexGuard<'static, ()>);

pub fn commit_serial() -> CommitSerial {
    CommitSerial(SERIAL.lock().unwrap_or_else(PoisonError::into_inner))
}

#[cfg(feature = "lazy-commit-fault-injection")]
impl Drop for CommitSerial {
    fn drop(&mut self) {
        aligned_vmem::fault_injection::arm_fail_next(0);
        aligned_vmem::fault_injection::arm_fail_at(0);
    }
}
