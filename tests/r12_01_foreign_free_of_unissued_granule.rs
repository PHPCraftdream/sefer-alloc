//! With `misuse-checks`, the producer rejects metadata and tail addresses
//! before publication. Without that guard, the counter assertion below fails;
//! unchecked release behavior is covered by `class_run_records_bad_free`.

#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-stats",
    feature = "internals",
    feature = "bench-internals",
    feature = "misuse-checks"
))]

use sefer_alloc::{SeferAlloc, SegmentLayout};
use std::alloc::{GlobalAlloc, Layout};
use std::sync::mpsc;
use std::thread;

const CHILD: &str = "R12_01_ABORT_CHILD";
const TEST: &str = "foreign_free_of_unissued_granules_is_dropped_without_abort";

fn run_child(case: usize) {
    let layout = Layout::from_size_align(64, 16).expect("layout");
    let (ptr_tx, ptr_rx) = mpsc::channel();
    let (drain_tx, drain_rx) = mpsc::channel();
    let owner = thread::spawn(move || {
        let allocator = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
        // SAFETY: valid layout; the block stays live until after the drain.
        let live = unsafe { allocator.alloc(layout) };
        assert!(!live.is_null());
        let base = live.addr() & !(SegmentLayout::SEGMENT - 1);
        ptr_tx.send(base).expect("send");
        drain_rx.recv().expect("drain signal");
        // Owner-side drain of the cross-thread ingress: reaches `BitmapCut::pop`.
        allocator.trim_current_thread();
        // SAFETY: the only valid allocation of this thread.
        unsafe { allocator.dealloc(live, layout) };
    });
    let base = ptr_rx.recv().expect("owner allocation");
    let address = [base + 16, base + SegmentLayout::SEGMENT - 16][case];
    let before = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .stats()
        .foreign_or_unroutable_frees;
    // This thread never allocated, so `dealloc` resolves ForeignNoBind and goes
    // through GlobalAlloc -> publish_foreign -> route pin -> sidecar publish.
    let foreign = thread::spawn(move || {
        // SAFETY: malformed pointer on purpose — it must be rejected, never
        // dereferenced.
        unsafe {
            SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep)
                .dealloc(address as *mut u8, layout)
        };
    });
    foreign.join().expect("foreign free thread");
    drain_tx.send(()).expect("drain");
    owner.join().expect("owner thread");
    let after = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep)
        .stats()
        .foreign_or_unroutable_frees;
    assert!(
        after > before,
        "foreign_or_unroutable_frees did not grow: {before} -> {after}"
    );
    println!("R12_01_CHILD_OK case={case}");
}

#[test]
fn foreign_free_of_unissued_granules_is_dropped_without_abort() {
    if let Some(case) = std::env::var_os(CHILD) {
        run_child(case.to_str().expect("utf8").parse().expect("case index"));
        return;
    }
    for case in 0..2 {
        let output = std::process::Command::new(std::env::current_exe().expect("exe"))
            .arg(TEST)
            .arg("--exact")
            .arg("--nocapture")
            .env(CHILD, case.to_string())
            .output()
            .expect("spawn child");
        let stdout = String::from_utf8_lossy(&output.stdout);
        assert!(
            output.status.success(),
            "case {case} failed ({:?}):\n{stdout}\n{}",
            output.status.code(),
            String::from_utf8_lossy(&output.stderr)
        );
        assert!(
            stdout.contains(&format!("R12_01_CHILD_OK case={case}")),
            "case {case} omitted the success marker:\n{stdout}"
        );
    }
}
