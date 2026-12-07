// Linux-only best-effort pinning via raw sched_(get|set)affinity syscalls.
use super::PinRec;

#[cfg(target_os = "linux")]
mod linux {
    use super::PinRec;

    const MASK_U64S: usize = 16; // 1024 CPUs, ample for hosted runners

    #[repr(C)]
    struct CpuSet([u64; MASK_U64S]);

    unsafe extern "C" {
        fn sched_getaffinity(pid: i32, cpusetsize: usize, mask: *mut CpuSet) -> i32;
        fn sched_setaffinity(pid: i32, cpusetsize: usize, mask: *const CpuSet) -> i32;
    }

    fn bits_of(m: &CpuSet) -> Vec<usize> {
        let mut v = Vec::new();
        for (i, w) in m.0.iter().enumerate() {
            for b in 0..64 {
                if w & (1 << b) != 0 {
                    v.push(i * 64 + b);
                }
            }
        }
        v
    }

    /// Best-effort pin of the CALLING thread to one CPU; records request +
    /// readback or an explicit unavailable reason.
    pub(in crate::enabled) fn pin_worker(worker: usize) -> PinRec {
        let unavailable = |reason: &str, want: Option<usize>, read: Option<Vec<usize>>| PinRec {
            requested: want,
            readback: read,
            reason: Some(reason.to_string()),
        };
        let mut cur = CpuSet([0; MASK_U64S]);
        // SAFETY: valid out-pointer of the declared size; pid 0 = this thread.
        if unsafe { sched_getaffinity(0, std::mem::size_of::<CpuSet>(), &mut cur) } != 0 {
            return unavailable("sched_getaffinity failed", None, None);
        }
        let bits = bits_of(&cur);
        let Some(&want) = bits.get(worker % bits.len().max(1)) else {
            return unavailable("empty affinity mask", None, None);
        };
        let mut set = CpuSet([0; MASK_U64S]);
        set.0[want / 64] = 1 << (want % 64);
        // SAFETY: valid mask pointer of the declared size; pid 0 = this thread.
        if unsafe { sched_setaffinity(0, std::mem::size_of::<CpuSet>(), &set) } != 0 {
            return unavailable("sched_setaffinity failed", Some(want), Some(bits));
        }
        let mut back = CpuSet([0; MASK_U64S]);
        // SAFETY: valid out-pointer of the declared size; pid 0 = this thread.
        if unsafe { sched_getaffinity(0, std::mem::size_of::<CpuSet>(), &mut back) } != 0 {
            return unavailable("readback sched_getaffinity failed", Some(want), None);
        }
        PinRec {
            requested: Some(want),
            readback: Some(bits_of(&back)),
            reason: None,
        }
    }
}

#[cfg(target_os = "linux")]
pub(super) use linux::pin_worker;

#[cfg(not(target_os = "linux"))]
pub(super) fn pin_worker(_worker: usize) -> PinRec {
    PinRec {
        requested: None,
        readback: None,
        reason: Some("pinning FFI implemented for Linux only on this target".to_string()),
    }
}
