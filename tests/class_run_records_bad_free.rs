//! A foreign free of an address that was never issued inside a carved page: an
//! interior address of a run, the gap between two runs and the uncarved tail.
//! With `misuse-checks` the producer drops it. Debug builds without the feature
//! reject it at publish; release builds without the feature publish it, then
//! the owner drops the zero-class bit without reclaiming anything. Holds with
//! and without `class-run-records`; with it, red if the run lookup drops the
//! divisibility check or either bound.
#![cfg(all(
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals",
    not(miri)
))]

use sefer_alloc::registry::segment_route::RouteDirectory;
use sefer_alloc::{AllocCore, SegmentLayout};

const CHILD: &str = "P641_BAD_FREE_CHILD";
const TEST: &str = "bad_foreign_frees_are_dropped_or_abort";

fn class_of(block: usize) -> usize {
    SegmentLayout::class_for(block, 16).expect("small class")
}

fn child(case: &str) {
    let mut core = AllocCore::dbg_new_routed_for_test().expect("routed core");
    let mut carve = |block: usize| {
        core.dbg_r11_scalar_carve_for_test(class_of(block))
            .expect("carve")
    };
    let bad = match case {
        // Two 80 B blocks: +16 lies between their starts.
        "interior" => {
            let first = carve(80);
            carve(80);
            first.addr() + 16
        }
        // A 16 B block, then the 64 B one aligns up past +16..+48.
        "gap" => {
            let first = carve(16);
            let second = carve(64);
            assert_eq!(second.addr(), first.addr() + 64, "fixture leaves a gap");
            first.addr() + 32
        }
        "tail" => {
            let first = carve(16);
            carve(64);
            first.addr() + 144
        }
        other => panic!("unknown case {other}"),
    };
    let offset = (bad & (SegmentLayout::SEGMENT - 1)) as u32;
    let pin = RouteDirectory::global()
        .lookup(core::ptr::without_provenance_mut::<u8>(bad))
        .expect("routed segment");
    println!("P641_PUBLISHING");
    // SAFETY: a misuse on purpose; the address is never dereferenced, and the
    // child ends here or in the drain below.
    let published = unsafe { pin.publish_small(offset) };
    if cfg!(feature = "misuse-checks") {
        assert!(!published, "{case}: a never-issued address was published");
        assert_eq!(core.dbg_drain_sidecar_ingress(), 0);
        println!("P641_DROPPED");
    } else if cfg!(debug_assertions) {
        panic!("{case}: debug producer unexpectedly returned");
    } else {
        assert!(
            published,
            "{case}: release build must publish to owner drain"
        );
        assert_eq!(core.dbg_drain_sidecar_ingress(), 0);
        println!("P641_SURVIVED");
    }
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
fn bad_foreign_frees_are_dropped_or_abort() {
    if let Ok(case) = std::env::var(CHILD) {
        child(&case);
        return;
    }
    for case in ["interior", "gap", "tail"] {
        let output = run_child(case);
        let stdout = String::from_utf8_lossy(&output.stdout);
        let stderr = String::from_utf8_lossy(&output.stderr);
        assert!(
            stdout.contains("P641_PUBLISHING"),
            "{case}: {stdout}\n{stderr}"
        );
        if cfg!(feature = "misuse-checks") {
            assert!(output.status.success(), "{case}: {stdout}\n{stderr}");
            assert!(stdout.contains("P641_DROPPED"), "{case}: {stdout}");
        } else if cfg!(debug_assertions) {
            assert!(!output.status.success(), "{case} must abort: {stdout}");
            assert!(!stdout.contains("P641_SURVIVED"), "{case}: {stdout}");
            assert!(stderr.contains("unissued granule"), "{case}: {stderr}");
        } else {
            assert!(output.status.success(), "{case}: {stdout}\n{stderr}");
            assert!(stdout.contains("P641_SURVIVED"), "{case}: {stdout}");
        }
    }
}
