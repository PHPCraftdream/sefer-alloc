//! A handed-off block must be freed by the instance that allocated it.
//! `PerInstance` keeps its own live set, so a foreign `dealloc` is counted
//! (and still served by `System`, so the test itself stays defined).

use malloc_bench_rs::{run, run_report, run_report_late_handoff_probe, Config, Workload};
use std::alloc::{GlobalAlloc, Layout, System};
use std::collections::HashSet;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Mutex;

static INSTANCES: AtomicUsize = AtomicUsize::new(0);
static FOREIGN: AtomicUsize = AtomicUsize::new(0);

struct PerInstance {
    live: Mutex<HashSet<usize>>,
}

fn make() -> PerInstance {
    INSTANCES.fetch_add(1, Ordering::Relaxed);
    PerInstance {
        live: Mutex::new(HashSet::new()),
    }
}

// SAFETY: every request is forwarded to `System` unchanged.
unsafe impl GlobalAlloc for PerInstance {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        // SAFETY: forwarded caller contract.
        let ptr = unsafe { System.alloc(layout) };
        if !ptr.is_null() {
            self.live.lock().unwrap().insert(ptr as usize);
        }
        ptr
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        if !self.live.lock().unwrap().remove(&(ptr as usize)) {
            FOREIGN.fetch_add(1, Ordering::Relaxed);
        }
        // SAFETY: forwarded caller contract.
        unsafe { System.dealloc(ptr, layout) }
    }
}

fn check(what: &str) {
    assert_eq!(
        INSTANCES.swap(0, Ordering::Relaxed),
        1,
        "{what}: the factory must be called once per run"
    );
    assert_eq!(
        FOREIGN.swap(0, Ordering::Relaxed),
        0,
        "{what}: a block was freed by another instance"
    );
}

// One test: the counters are process-wide.
#[test]
fn every_run_uses_one_instance() {
    let cfg = Config {
        threads: 2,
        steps_per_thread: 2_000,
        working_set: 32,
        mstress_blocks: 16,
    };
    for workload in [Workload::Larson, Workload::Mstress] {
        assert!(run(workload, &cfg, make) > 0.0);
        check("run");

        let report = run_report(workload, &cfg, make);
        assert!(report.handoff_sent > 0, "no block crossed threads");
        check("run_report");
    }

    let probe = Config {
        steps_per_thread: 0,
        working_set: 1,
        ..cfg
    };
    let report = run_report_late_handoff_probe(&probe, make, 1, 0);
    assert_eq!(report.received_after_join, 1);
    check("late handoff probe");
}
