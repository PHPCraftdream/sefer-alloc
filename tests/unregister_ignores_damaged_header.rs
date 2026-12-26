//! Task #651: removing a segment from the table takes the payload address from
//! the route slot, not from the header next to the user's bytes.
//!
//! Red without the fix: the hash entry is left behind, and the next segment in
//! the freed slot answers for the old address.
#![cfg(all(
    feature = "alloc-global",
    feature = "internals",
    feature = "bench-internals",
    not(miri)
))]

use std::alloc::Layout;

use sefer_alloc::{AllocCore, CachedPayloadDecommit};

/// `OWNER_ID_NONE`: a routed core outside the registry.
const STANDALONE: u32 = 0x7FFF_FFFF;

#[test]
fn unregister_with_a_damaged_payload_offset_removes_the_hash_entry() {
    // SAFETY: the standalone routed mode; the core stays on this thread.
    let mut core = unsafe { AllocCore::new_with_owner(STANDALONE, CachedPayloadDecommit::Keep) }
        .expect("core");
    let layout = Layout::from_size_align(8 << 20, 16).unwrap();
    let old = core.alloc(layout);
    assert!(!old.is_null());

    // An ordinary Large block: the header is at the 4 MiB boundary below it.
    let offset = old.addr() % (4 << 20);
    let words = old.wrapping_sub(offset).cast::<usize>();
    let usable = core.dbg_span_usable_of(old);
    // SAFETY: the header page is mapped and word-aligned.
    let at = (1..40)
        .find(|&i| unsafe { words.add(i).read() == offset && words.add(i + 1).read() == usable })
        .expect("payload_offset and span_usable in the header");
    // SAFETY: as above; a deliberate damage of one header word.
    unsafe { words.add(at).write(offset + (4 << 20)) };

    // SAFETY: a live block of this core; only its table entry is removed, and
    // the mapping is left for the process to reclaim.
    unsafe { core.dbg_unregister(old) };
    assert!(!core.dbg_contains_base(old));

    // The next registration reuses the freed slot.
    let new = core.alloc(layout);
    assert!(!new.is_null());
    assert!(
        !core.dbg_contains_base(old),
        "a stale hash entry answers for the removed segment"
    );
    // SAFETY: a live block of `layout`, freed once.
    unsafe { core.dealloc(new, layout) };
}
