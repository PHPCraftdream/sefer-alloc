//! Task #610: `std::process::exit` from a panic hook or from a `Drop` during
//! unwinding runs the thread-local destructors while `panicking()` is true. The
//! lease guard must not turn that into an abort.
//!
//! Red without the fix: the child dies with "heap lease dropped while
//! panicking" instead of its exit code.
#![cfg(all(feature = "alloc-global", not(miri)))]

#[path = "support/child_process.rs"]
mod child_process;

use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

const CHILD: &str = "SEFER_610_EXIT_CHILD";
const CODE: i32 = 37;

struct ExitOnDrop;

impl Drop for ExitOnDrop {
    fn drop(&mut self) {
        std::process::exit(CODE);
    }
}

fn child(mode: &str) {
    // This thread owns a heap.
    let kept = vec![1u8; 4096];
    match mode {
        "hook" => {
            std::panic::set_hook(Box::new(|_| std::process::exit(CODE)));
            panic!("exit from the hook, {} bytes live", kept.len());
        }
        "unwind" => {
            let _exit = ExitOnDrop;
            panic!("exit from a drop, {} bytes live", kept.len());
        }
        _ => unreachable!(),
    }
}

fn run(mode: &str) {
    if let Ok(mode) = std::env::var(CHILD) {
        child(&mode);
    }
    let name = std::thread::current().name().unwrap().to_owned();
    let out = child_process::child_process()
        .args(["--exact", &name, "--nocapture"])
        .env(CHILD, mode)
        .output()
        .unwrap();
    assert_eq!(
        out.status.code(),
        Some(CODE),
        "{:?}: {}",
        out.status,
        String::from_utf8_lossy(&out.stderr)
    );
}

#[test]
fn exit_from_a_panic_hook_keeps_its_code() {
    run("hook");
}

#[test]
fn exit_from_a_drop_during_unwinding_keeps_its_code() {
    run("unwind");
}
