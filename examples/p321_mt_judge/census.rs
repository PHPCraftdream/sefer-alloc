//! Census module split out of enabled.rs (behavior-preserving, #323).
use super::*;
#[derive(Default, Clone, Copy)]
pub(super) struct CensusTotals {
    pub(super) rounds: u64,
    pub(super) multiwriter_lines: u64,
    pub(super) max_writers: u64,
}

impl CensusTotals {
    fn note(&mut self, multi: u64, mx: u64) {
        self.multiwriter_lines += multi;
        self.max_writers = self.max_writers.max(mx);
        self.rounds += 1;
    }
}
/// Count lines covered by >= 2 distinct workers' live ranges, plus max writers.
fn census_once(ranges: &[(usize, usize); 4], n: usize, line: usize) -> (u64, u64) {
    let mut per_line: HashMap<usize, u64> = HashMap::new();
    for &(s, e) in &ranges[..n] {
        for l in s / line..=(e.saturating_sub(1).max(s)) / line {
            *per_line.entry(l).or_insert(0) += 1;
        }
    }
    let multi = per_line.values().filter(|v| **v >= 2).count() as u64;
    (multi, per_line.values().copied().max().unwrap_or(0))
}

/// Replica with the SELECTED allocator and layout (or forced line-isolated for
/// the negative control); coordinator censuses between barriers.
pub(super) fn census_replica(cli: &Cli, line: usize, isolated: bool) -> CensusTotals {
    let bytes = cli
        .bytes
        .unwrap_or_else(|| die("internal: missing --bytes"));
    let (size, align) = if isolated {
        (bytes.div_ceil(line) * line, line)
    } else {
        layout_for(cli.variant, bytes, line)
    };
    let ranges: Mutex<Vec<Vec<(usize, usize)>>> = Mutex::new(
        (0..cli.threads)
            .map(|_| Vec::with_capacity(CENSUS_ROUNDS))
            .collect(),
    );
    let barrier = Barrier::new(cli.threads + 1);
    thread::scope(|s| {
        let mut handles = Vec::new();
        for w in 0..cli.threads {
            let (ranges, barrier) = (&ranges, &barrier);
            handles.push(s.spawn(move || {
                for _ in 0..CENSUS_ROUNDS {
                    let ptr = a_alloc(cli.arm, size, align);
                    assert!(!ptr.is_null(), "census alloc failed");
                    for b in 0..bytes {
                        // SAFETY: byte `b` is inside the fresh block.
                        unsafe { ptr.add(b).write_volatile(0xA5) };
                    }
                    // SAFETY: read-back of the byte just written.
                    let _ = unsafe { ptr.read_volatile() };
                    ranges.lock().unwrap()[w].push((ptr as usize, ptr as usize + size));
                    barrier.wait();
                    barrier.wait();
                    a_dealloc(cli.arm, ptr, size, align);
                }
            }));
        }
        let mut tot = CensusTotals::default();
        let mut slot: [(usize, usize); 4] = [(0, 0); 4];
        for _ in 0..CENSUS_ROUNDS {
            barrier.wait();
            {
                let g = ranges.lock().unwrap();
                for (w, r) in g.iter().take(cli.threads).enumerate() {
                    slot[w] = r.last().copied().unwrap_or((0, 0));
                }
            }
            let (multi, mx) = census_once(&slot, cli.threads, line);
            tot.note(multi, mx);
            barrier.wait();
        }
        for h in handles {
            h.join().unwrap();
        }
        tot
    })
}

/// Packed-line POSITIVE control: T 8-byte slots in ONE System allocation.
pub(super) fn census_positive_control(cli: &Cli, line: usize) -> CensusTotals {
    let t = cli.threads;
    // One FULL cache line packed with 8-byte slots at the start: for every
    // supported line (power of two, >= 8) all T <= 4 slots share ONE line, so
    // the control cannot falsely fail on unlucky alignment.
    let ctl_layout = // line.max(8): power of two, full detected cache line
        Layout::from_size_align(line.max(8), line.max(8)).expect("positive control: bad line layout");
    // SAFETY: line.max(8) bytes at align line.max(8) (power of two) is a valid
    // non-zero layout; freed exactly once after all workers joined, same layout.
    let base = unsafe { System.alloc(ctl_layout) };
    assert!(!base.is_null(), "positive-control alloc failed");
    // The raw allocation pointer is shared with children via an `AtomicPtr<u8>`
    // on this (caller) stack frame: each child LOADS a provenance-preserving
    // copy of `base`, avoiding a `*mut u8` capture (not `Send`). No unsafe impls.
    let shared_base = AtomicPtr::new(base);
    let ranges: Mutex<Vec<(usize, usize)>> = Mutex::new(vec![(0, 0); t]);
    let barrier = Barrier::new(t + 1);
    let tot = thread::scope(|s| {
        let mut handles = Vec::new();
        for w in 0..t {
            let (ranges, barrier, shared_base) = (&ranges, &barrier, &shared_base);
            handles.push(s.spawn(move || {
                // SAFETY: `base` is the pointer the successful System.alloc of
                // line.max(8) bytes returned; loading it preserves provenance.
                // Worker `w` owns bytes [8w, 8w+8); 8*t <= 32 <= line.max(8),
                // so the slot is inside the allocation, disjoint from the others.
                let slot = unsafe { shared_base.load(Ordering::Relaxed).add(8 * w) };
                for _ in 0..4 {
                    // SAFETY: slot is within the control buffer.
                    unsafe { slot.write_volatile(0x5Au8) };
                    ranges.lock().unwrap()[w] = (slot as usize, slot as usize + 8);
                    barrier.wait();
                    barrier.wait();
                }
            }));
        }
        let mut tot = CensusTotals::default();
        let mut slot: [(usize, usize); 4] = [(0, 0); 4];
        for _ in 0..4 {
            barrier.wait();
            let g = ranges.lock().unwrap();
            for (w, r) in g.iter().enumerate() {
                slot[w] = *r;
            }
            let (multi, mx) = census_once(&slot, t, line);
            tot.note(multi, mx);
            barrier.wait();
        }
        for h in handles {
            h.join().unwrap();
        }
        tot
    });
    // SAFETY: the line.max(8)-byte control buffer is freed exactly once, after
    // all workers joined, with the exact allocation layout.
    unsafe { System.dealloc(base, ctl_layout) };
    tot
}
