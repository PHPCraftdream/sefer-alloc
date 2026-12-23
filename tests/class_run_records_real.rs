//! A legal program on the real allocator, in a child process: 16, 32 and 48 B
//! blocks interleaved, freed by another thread, drained by the owner and
//! allocated again. Every freed block must be classified from its own record:
//! no abort, no overlap, nothing lost. Red for a record kept only at a run's
//! first block. Meant for release builds, where the producer checks nothing.
#![cfg(all(feature = "alloc-global", not(miri)))]

use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};
use std::alloc::{GlobalAlloc, Layout};
use std::collections::HashSet;

const CHILD: &str = "P641_REAL_CHILD";
const TEST: &str = "cross_thread_frees_of_interleaved_runs_come_back_intact";
const SIZES: [usize; 3] = [16, 32, 48];
const ROUNDS: usize = 4_000;

fn layout(size: usize) -> Layout {
    Layout::from_size_align(size, 16).expect("layout")
}

fn allocate(allocator: &SeferAlloc) -> Vec<(usize, usize)> {
    let mut blocks = Vec::with_capacity(ROUNDS * SIZES.len());
    for _ in 0..ROUNDS {
        for size in SIZES {
            // SAFETY: valid non-zero layout.
            let ptr = unsafe { allocator.alloc(layout(size)) };
            assert!(!ptr.is_null());
            // SAFETY: `ptr` is a fresh block of `size` bytes.
            unsafe { ptr.write_bytes(size as u8, size) };
            blocks.push((ptr as usize, size));
        }
    }
    blocks
}

fn assert_intact(blocks: &[(usize, usize)]) {
    for &(address, size) in blocks {
        // SAFETY: every listed block is live and was filled by `allocate`.
        let bytes = unsafe { core::slice::from_raw_parts(address as *const u8, size) };
        assert!(bytes.iter().all(|&b| b == size as u8), "block overwritten");
    }
}

fn assert_disjoint(blocks: &[(usize, usize)]) {
    let mut sorted = blocks.to_vec();
    sorted.sort_unstable();
    assert!(
        sorted.windows(2).all(|w| w[0].0 + w[0].1 <= w[1].0),
        "live blocks overlap"
    );
}

fn child() {
    let allocator = SeferAlloc::new(CachedPayloadDecommit::Keep);
    let first = allocate(&allocator);
    assert_disjoint(&first);
    assert_intact(&first);
    let freed: HashSet<usize> = first.iter().map(|b| b.0).collect();
    std::thread::spawn(move || {
        // This thread never allocates, so every free is a foreign one.
        let allocator = SeferAlloc::new(CachedPayloadDecommit::Keep);
        for (address, size) in first {
            // SAFETY: the block is live, has this layout and is freed once.
            unsafe { allocator.dealloc(address as *mut u8, layout(size)) };
        }
    })
    .join()
    .expect("freeing thread");
    allocator.trim_current_thread();
    let second = allocate(&allocator);
    assert_disjoint(&second);
    assert_intact(&second);
    let reused = second.iter().filter(|b| freed.contains(&b.0)).count();
    // Blocks still parked in magazines are not among the freed ones.
    assert!(
        reused * 10 >= second.len() * 9,
        "freed blocks did not come back: {reused} of {}",
        second.len()
    );
    for (address, size) in second {
        // SAFETY: as above, freed once by the owner.
        unsafe { allocator.dealloc(address as *mut u8, layout(size)) };
    }
    println!("P641_REAL_CHILD_OK");
}

/// This binary again, running only `TEST` with `CHILD` set. Cargo applies
/// its target runner to the test binary, not to a subprocess it starts; Cross's
/// aarch64 image supplies the runner (as in `r1_04_alloc_core_drop_stack_pressure`).
fn run_child(case: &str) -> std::process::Output {
    let exe = std::env::current_exe().expect("test executable");
    #[cfg(all(target_os = "linux", target_arch = "aarch64"))]
    let mut command =
        if let Ok(runner) = std::env::var("CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_RUNNER") {
            let mut words = runner.split_ascii_whitespace();
            let program = words.next().expect("nonempty aarch64 target runner");
            let mut command = std::process::Command::new(program);
            command.args(words).arg(&exe);
            command
        } else {
            std::process::Command::new(&exe)
        };
    #[cfg(not(all(target_os = "linux", target_arch = "aarch64")))]
    let mut command = std::process::Command::new(&exe);
    command
        .args([TEST, "--exact", "--nocapture"])
        .env(CHILD, case)
        .output()
        .expect("spawn child")
}

#[test]
fn cross_thread_frees_of_interleaved_runs_come_back_intact() {
    if std::env::var_os(CHILD).is_some() {
        child();
        return;
    }
    let output = run_child("1");
    let stdout = String::from_utf8_lossy(&output.stdout);
    assert!(
        output.status.success() && stdout.contains("P641_REAL_CHILD_OK"),
        "child failed ({:?}):\n{stdout}\n{}",
        output.status.code(),
        String::from_utf8_lossy(&output.stderr)
    );
}
