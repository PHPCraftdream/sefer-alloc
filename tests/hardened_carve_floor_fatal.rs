//! Task #653: under `hardened` a bump cursor damaged to below the segment
//! metadata ends the process instead of carving blocks over the header.
//!
//! Red without the fix: the child is handed the blocks and exits normally.
#![cfg(all(
    feature = "alloc-global",
    feature = "hardened",
    any(unix, windows),
    not(miri)
))]

#[path = "support/child_process.rs"]
mod child_process;

use std::alloc::{GlobalAlloc, Layout};

use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

static ALLOC: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

const CHILD: &str = "SEFER_653_CHILD";
const NAME: &str = "a_bump_cursor_below_the_metadata_ends_the_process";

#[test]
fn a_bump_cursor_below_the_metadata_ends_the_process() {
    let first = Layout::from_size_align(64, 16).unwrap();
    let next = Layout::from_size_align(4096, 16).unwrap();
    if std::env::var_os(CHILD).is_some() {
        // SAFETY: valid layouts; one header word of this thread's own segment
        // is damaged on purpose.
        unsafe {
            let p = ALLOC.alloc(first);
            assert!(!p.is_null());
            // `bump` is the first word of the header at the segment base.
            p.wrapping_sub(p.addr() % (4 << 20))
                .cast::<usize>()
                .write(0);
            // A class with an empty list: it has to carve.
            assert!(!ALLOC.alloc(next).is_null());
        }
        // No teardown over the damaged header.
        std::process::exit(0);
    }
    let out = child_process::child_process()
        .args(["--exact", NAME, "--nocapture"])
        .env(CHILD, "1")
        .output()
        .unwrap();
    let text = String::from_utf8_lossy(&out.stderr);
    assert!(!out.status.success(), "the carve was accepted");
    assert!(
        text.contains("bump cursor below the segment metadata"),
        "{text}"
    );
}
