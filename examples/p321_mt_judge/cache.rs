//! cache workload module split out of enabled.rs (behavior-preserving, #323).
use super::affinity::pin_worker;
use super::*;

#[allow(clippy::too_many_arguments)]
pub(super) fn cache_worker<const ORACLE: bool>(
    cli: &Cli,
    tables: &Tables,
    line: usize,
    ready: &Barrier,
    start: &Barrier,
    end: &Barrier,
    c: &mut Counters,
    worker: usize,
) {
    let bytes = cli
        .bytes
        .unwrap_or_else(|| die("internal: missing --bytes"));
    let (size, align) = layout_for(cli.variant, bytes, line);
    let pin = pin_worker(worker);
    tables.pin.lock().unwrap()[worker] = pin;
    if cli.case == Case::CacheScratch {
        // This worker's gift (allocated by the coordinator, ownership moved
        // exactly once via the gift table) is freed here through the measured
        // allocator as setup, BEFORE the ready barrier. Role-distinct frees
        // are counted AT this dealloc call site: both a free and the foreign
        // (remote) free; remote_free ⊆ free.
        let p = tables.gift[worker].swap(null_mut(), Ordering::Relaxed);
        assert!(!p.is_null(), "missing gift for worker {worker}");
        a_dealloc(cli.arm, p, size, align);
        if ORACLE {
            c.free += 1;
            c.remote_free += 1;
        }
    }
    let sweeps = (4096 / cli.threads).max(1) as u64;
    // All setup (incl. affinity pin and gift deallocation) is complete before
    // the ready barrier; the coordinator takes t1 after it and releases the
    // measured phase through `start`.
    ready.wait();
    start.wait();
    for r in 0..ROUNDS {
        let id = worker as u64 * ROUNDS + r;
        let ptr = a_alloc(cli.arm, size, align);
        assert!(!ptr.is_null(), "cache alloc failed");
        for _ in 0..sweeps {
            for b in 0..bytes {
                // SAFETY: byte `b` is inside the fresh `size >= bytes` block.
                unsafe {
                    ptr.add(b)
                        .write_volatile(pat_byte(cli.seed, id as usize, b))
                };
            }
        }
        // SAFETY: first and last bytes of the block just written above.
        let (first, last) = unsafe { (ptr.read_volatile(), ptr.add(bytes - 1).read_volatile()) };
        let v = fnv_word(fnv_word(FNV_OFFSET, u64::from(first)), u64::from(last));
        tables.value[id as usize].store(v, Ordering::Relaxed);
        a_dealloc(cli.arm, ptr, size, align);
        if ORACLE {
            c.alloc += 1;
            c.free += 1;
            c.write_ops += sweeps * bytes as u64;
            c.units += 1;
        }
    }
    end.wait();
}
