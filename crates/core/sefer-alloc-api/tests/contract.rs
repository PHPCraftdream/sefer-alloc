#![deny(unsafe_code)]

use std::alloc::{Allocator, Layout};
use std::mem::MaybeUninit;
#[cfg(unix)]
use std::os::unix::process::ExitStatusExt;
use std::process::Command;
use std::ptr::NonNull;
use std::thread;

use sefer_alloc::SeferAlloc;
use sefer_alloc_api::SeferAllocator;

fn allocator() -> SeferAllocator {
    SeferAllocator::new()
}

#[test]
#[allow(unsafe_code)]
fn alignment_zst_and_collection_lifetimes() {
    let a = allocator();
    let layout = Layout::from_size_align(73, 4096).unwrap();
    let block = a.allocate(layout).unwrap();
    assert_eq!(block.len(), layout.size());
    assert_eq!(block.as_ptr().cast::<u8>().addr() % 4096, 0);
    // SAFETY: allocated with this allocator and exact layout, freed once.
    unsafe { a.deallocate(block.cast::<u8>(), layout) };

    let zst = Layout::from_size_align(0, 4096).unwrap();
    let zero = a.allocate(zst).unwrap();
    assert_ne!(zero.cast::<u8>().as_ptr().addr(), 0);
    assert_eq!(zero.cast::<u8>().as_ptr().addr() % 4096, 0);

    let mut values = Vec::new_in(allocator());
    values.extend(0..32);
    assert_eq!(values[31], 31);
    drop(values);
    let values = Vec::<u64, _>::with_capacity_in(12, allocator());
    assert!(values.capacity() >= 12);
    drop(values);
    drop(Box::new_in(String::from("allocated"), allocator()));
    let zst_boxes: Vec<_, _> = (0..4).map(|_| Box::new_in((), allocator())).collect();
    drop(zst_boxes);
}

#[test]
#[allow(unsafe_code)]
fn zeroed_allocation_returns_aligned_empty_block() {
    let a = allocator();
    let layout = Layout::from_size_align(0, 4096).unwrap();
    let zeroed = a.allocate_zeroed(layout).unwrap();
    assert_eq!(zeroed.len(), 0);
    assert_ne!(zeroed.cast::<u8>().as_ptr().addr(), 0);
    assert_eq!(zeroed.cast::<u8>().as_ptr().addr() % layout.align(), 0);
    // SAFETY: zero-sized deallocation is a no-op; this is the returned pointer/layout pair.
    unsafe { a.deallocate(zeroed.cast::<u8>(), layout) };
}

#[test]
#[allow(unsafe_code)]
fn grow_from_zero_handles_same_and_changed_alignment() {
    let a = allocator();
    for (old_align, new_align) in [(16, 16), (8, 16)] {
        let old = Layout::from_size_align(0, old_align).unwrap();
        let new = Layout::from_size_align(96, new_align).unwrap();
        let source = a.allocate(old).unwrap();
        // SAFETY: source is the live zero-sized allocation and new is larger.
        let grown = unsafe { a.grow(source.cast::<u8>(), old, new) }.unwrap();
        assert_eq!(grown.len(), new.size());
        assert_eq!(grown.cast::<u8>().as_ptr().addr() % new.align(), 0);
        // SAFETY: grown is the live allocation returned with new layout.
        unsafe { a.deallocate(grown.cast::<u8>(), new) };
    }
}

#[test]
#[allow(unsafe_code)]
fn grow_zeroed_from_zero_clears_entire_reused_allocation() {
    let a = allocator();
    for (old_align, new_align) in [(16, 16), (8, 16)] {
        let old = Layout::from_size_align(0, old_align).unwrap();
        let new = Layout::from_size_align(96, new_align).unwrap();
        let dirty = a.allocate(new).unwrap();
        let dirty_addr = dirty.cast::<u8>().as_ptr().addr();
        // SAFETY: dirty is a live allocation covering new.size() bytes.
        unsafe { dirty.cast::<u8>().as_ptr().write_bytes(0xCC, new.size()) };
        // SAFETY: dirty is freed with the exact layout used to allocate it.
        unsafe { a.deallocate(dirty.cast::<u8>(), new) };

        let source = a.allocate(old).unwrap();
        // SAFETY: source is the live zero-sized allocation and new is larger.
        let grown = unsafe { a.grow_zeroed(source.cast::<u8>(), old, new) }.unwrap();
        assert_eq!(grown.len(), new.size());
        assert_eq!(grown.cast::<u8>().as_ptr().addr() % new.align(), 0);
        assert_eq!(grown.cast::<u8>().as_ptr().addr(), dirty_addr);
        // SAFETY: grown covers all new.size() bytes.
        let bytes = unsafe { std::slice::from_raw_parts(grown.cast::<u8>().as_ptr(), new.size()) };
        assert!(bytes.iter().all(|byte| *byte == 0));
        // SAFETY: grown is the live allocation returned with new layout.
        unsafe { a.deallocate(grown.cast::<u8>(), new) };
    }
}

/// A byte that depends on its place, so moved or repeated parts are seen.
fn mark(seed: u8, at: usize) -> u8 {
    seed ^ (at % 251) as u8
}

/// # Safety
///
/// `p` is valid for writes of `len` bytes.
#[allow(unsafe_code)]
unsafe fn fill(p: NonNull<u8>, seed: u8, len: usize) {
    // SAFETY: the caller's contract; `MaybeUninit<u8>` needs no initial value.
    let bytes =
        unsafe { std::slice::from_raw_parts_mut(p.as_ptr().cast::<MaybeUninit<u8>>(), len) };
    for (at, byte) in bytes.iter_mut().enumerate() {
        byte.write(mark(seed, at));
    }
}

fn holds(bytes: &[u8], seed: u8) -> bool {
    bytes.iter().enumerate().all(|(at, b)| *b == mark(seed, at))
}

#[test]
#[allow(unsafe_code)]
fn grow_shrink_change_alignment_and_zero_tail() {
    let a = allocator();
    let old = Layout::from_size_align(96, 8).unwrap();
    let grown_layout = Layout::from_size_align(2048, 4096).unwrap();
    let initial = a.allocate(old).unwrap();
    let p = initial.cast::<u8>();
    // SAFETY: p denotes a live 96-byte block allocated by a with old layout.
    unsafe { fill(p, 0xA5, old.size()) };
    // SAFETY: p/old are the live allocation pair; replacement has greater size.
    let grown = unsafe { a.grow_zeroed(p, old, grown_layout) }.unwrap();
    assert_eq!(grown.len(), grown_layout.size());
    assert_eq!(grown.cast::<u8>().as_ptr().addr() % grown_layout.align(), 0);
    // SAFETY: returned slice covers the full allocation.
    let bytes = unsafe { std::slice::from_raw_parts(grown.cast::<u8>().as_ptr(), grown.len()) };
    assert!(holds(&bytes[..old.size()], 0xA5));
    assert!(bytes[old.size()..].iter().all(|b| *b == 0));

    let p = grown.cast::<u8>();
    let smaller = Layout::from_size_align(31, 64).unwrap();
    // SAFETY: p/grown_layout are the live allocation pair.
    let shrunk = unsafe { a.shrink(p, grown_layout, smaller) }.unwrap();
    assert_eq!(shrunk.cast::<u8>().as_ptr().addr() % smaller.align(), 0);
    // SAFETY: returned slice covers the live 31-byte allocation.
    let bytes = unsafe { std::slice::from_raw_parts(shrunk.cast::<u8>().as_ptr(), smaller.size()) };
    assert!(holds(bytes, 0xA5));
    // SAFETY: returned pointer and layout form the live allocation pair.
    unsafe { a.deallocate(shrunk.cast::<u8>(), smaller) };

    let old_zero = Layout::from_size_align(16, 16).unwrap();
    let old_block = a.allocate(old_zero).unwrap();
    let old_ptr = old_block.cast::<u8>();
    // SAFETY: old_ptr denotes this live allocation.
    unsafe { old_ptr.as_ptr().write_bytes(0x31, old_zero.size()) };
    // SAFETY: live old allocation and valid zero-sized destination layout.
    let empty =
        unsafe { a.shrink(old_ptr, old_zero, Layout::from_size_align(0, 64).unwrap()) }.unwrap();
    assert_eq!(empty.len(), 0);
    assert_eq!(empty.cast::<u8>().as_ptr().addr() % 64, 0);
}

#[test]
#[allow(unsafe_code)]
fn zeroed_allocation_clears_reused_requested_bytes() {
    let a = allocator();
    let layout = Layout::from_size_align(256, 16).unwrap();
    for _ in 0..32 {
        let dirty = a.allocate(layout).unwrap();
        // SAFETY: dirty block has requested layout and is exclusively held here.
        unsafe { dirty.cast::<u8>().as_ptr().write_bytes(0xCC, layout.size()) };
        let dirty_ptr = dirty.cast::<u8>();
        // SAFETY: this is the live allocation pair just created.
        unsafe { a.deallocate(dirty_ptr, layout) };
        let clean = a.allocate_zeroed(layout).unwrap();
        assert_eq!(clean.cast::<u8>(), dirty.cast::<u8>());
        // SAFETY: clean block is valid for the requested length.
        let bytes =
            unsafe { std::slice::from_raw_parts(clean.cast::<u8>().as_ptr(), layout.size()) };
        assert!(bytes.iter().all(|b| *b == 0));
        // SAFETY: clean is the live allocation with layout.
        unsafe { a.deallocate(clean.cast::<u8>(), layout) };
    }
}

#[test]
#[allow(unsafe_code)]
fn grow_zeroed_into_a_reused_block_keeps_prefix_and_clears_tail() {
    let a = allocator();
    let old = Layout::from_size_align(48, 16).unwrap();
    let new = Layout::from_size_align(96, 16).unwrap();
    let source = a.allocate(old).unwrap();
    let source_ptr = source.cast::<u8>();
    // SAFETY: source is a live allocation of exactly old.size() bytes.
    unsafe { fill(source_ptr, 0xA5, old.size()) };
    let dirty_target = a.allocate(new).unwrap();
    // SAFETY: dirty_target is a live allocation of exactly new.size() bytes.
    unsafe {
        dirty_target
            .cast::<u8>()
            .as_ptr()
            .write_bytes(0xCC, new.size())
    };
    let dirty_target_ptr = dirty_target.cast::<u8>();
    // SAFETY: dirty_target is freed while source remains live.
    unsafe { a.deallocate(dirty_target_ptr, new) };
    // SAFETY: source remains live and new is a valid larger layout.
    let grown = unsafe { a.grow_zeroed(source_ptr, old, new) }.unwrap();
    assert_eq!(grown.cast::<u8>(), dirty_target.cast::<u8>());
    // SAFETY: grown covers the full new allocation.
    let bytes = unsafe { std::slice::from_raw_parts(grown.cast::<u8>().as_ptr(), new.size()) };
    assert!(holds(&bytes[..old.size()], 0xA5));
    assert!(bytes[old.size()..].iter().all(|byte| *byte == 0));
    // SAFETY: grown is the live allocation returned with new layout.
    unsafe { a.deallocate(grown.cast::<u8>(), new) };
}

#[test]
#[allow(unsafe_code)]
fn grow_zeroed_in_place_clears_the_bytes_the_shrink_gave_up() {
    let a = allocator();
    // One 16-byte step of sizes, so one size class: the block must not move.
    let large = Layout::from_size_align(48, 16).unwrap();
    let small = Layout::from_size_align(33, 16).unwrap();
    let block = a.allocate(large).unwrap().cast::<u8>();
    // SAFETY: block is a live allocation of large.size() bytes.
    unsafe { fill(block, 0xA5, large.size()) };
    // SAFETY: block/large are the live pair and small is smaller.
    let shrunk = unsafe { a.shrink(block, large, small) }.unwrap();
    assert_eq!(shrunk.cast::<u8>(), block, "shrink moved the block");
    // SAFETY: shrunk/small are the live pair and large is larger.
    let grown = unsafe { a.grow_zeroed(shrunk.cast::<u8>(), small, large) }.unwrap();
    assert_eq!(grown.cast::<u8>(), block, "grow moved the block");
    assert_eq!(grown.len(), large.size());
    // SAFETY: grown covers the live allocation of large.size() bytes.
    let bytes = unsafe { std::slice::from_raw_parts(grown.cast::<u8>().as_ptr(), large.size()) };
    assert!(holds(&bytes[..small.size()], 0xA5));
    assert!(bytes[small.size()..].iter().all(|b| *b == 0));
    // SAFETY: grown/large are the live pair, freed once.
    unsafe { a.deallocate(grown.cast::<u8>(), large) };
}

#[test]
#[allow(unsafe_code)]
fn grow_zeroed_to_a_larger_alignment_clears_a_reused_target() {
    let a = allocator();
    let old = Layout::from_size_align(48, 8).unwrap();
    let new = Layout::from_size_align(192, 64).unwrap();
    let source = a.allocate(old).unwrap().cast::<u8>();
    // SAFETY: source is a live allocation of old.size() bytes.
    unsafe { fill(source, 0xA5, old.size()) };
    let target = a.allocate(new).unwrap().cast::<u8>();
    // SAFETY: target is a live allocation of new.size() bytes, freed once with its layout.
    unsafe {
        target.as_ptr().write_bytes(0xCC, new.size());
        a.deallocate(target, new);
    }
    // SAFETY: source/old are the live pair; new is larger.
    let grown = unsafe { a.grow_zeroed(source, old, new) }.unwrap();
    assert_eq!(grown.cast::<u8>(), target, "the dirty block was not reused");
    // SAFETY: grown covers the live allocation of new.size() bytes.
    let bytes = unsafe { std::slice::from_raw_parts(grown.cast::<u8>().as_ptr(), new.size()) };
    assert!(holds(&bytes[..old.size()], 0xA5));
    assert!(bytes[old.size()..].iter().all(|b| *b == 0));
    // SAFETY: grown/new are the live pair, freed once.
    unsafe { a.deallocate(grown.cast::<u8>(), new) };
}

#[test]
#[allow(unsafe_code)]
fn equal_alignment_resize_keeps_prefix_and_zeroes_only_the_grown_tail() {
    let a = allocator();
    for (small, large) in [
        (24usize, 40usize),
        (48, 96),
        (40, 4000),
        (200, 300_000),
        (3_000_000, 5_000_000),
    ] {
        let old = Layout::from_size_align(small, 16).unwrap();
        let new = Layout::from_size_align(large, 16).unwrap();
        let block = a.allocate(old).unwrap().cast::<u8>();
        // SAFETY: block is a live allocation of small bytes.
        unsafe { fill(block, 0x5A, small) };
        // SAFETY: block/old are the live pair and new is larger at the same alignment.
        let grown = unsafe { a.grow(block, old, new) }.unwrap();
        assert_eq!(grown.len(), large);
        // SAFETY: grown covers the live allocation of large bytes.
        let bytes = unsafe { std::slice::from_raw_parts(grown.cast::<u8>().as_ptr(), small) };
        assert!(holds(bytes, 0x5A), "grow lost the prefix at {small}");
        // Dirty the whole block, then shrink and grow it back: a resize in place leaves the old
        // bytes beyond the shrunk size, and grow_zeroed must clear them again.
        // SAFETY: grown is a live allocation of large bytes.
        unsafe { fill(grown.cast::<u8>(), 0xA5, large) };
        // SAFETY: grown/new are the live pair and old is smaller at the same alignment.
        let shrunk = unsafe { a.shrink(grown.cast::<u8>(), new, old) }.unwrap();
        assert_eq!(shrunk.len(), small);
        // SAFETY: shrunk covers the live allocation of small bytes.
        let bytes = unsafe { std::slice::from_raw_parts(shrunk.cast::<u8>().as_ptr(), small) };
        assert!(holds(bytes, 0xA5), "shrink lost the prefix at {small}");
        // SAFETY: shrunk/old are the live pair and new is larger at the same alignment.
        let regrown = unsafe { a.grow_zeroed(shrunk.cast::<u8>(), old, new) }.unwrap();
        assert_eq!(regrown.len(), large);
        // SAFETY: regrown covers the live allocation of large bytes.
        let bytes = unsafe { std::slice::from_raw_parts(regrown.cast::<u8>().as_ptr(), large) };
        assert!(
            holds(&bytes[..small], 0xA5),
            "grow_zeroed lost the prefix at {small}"
        );
        assert!(
            bytes[small..].iter().all(|b| *b == 0),
            "grow_zeroed left a dirty tail at {small}"
        );
        // SAFETY: regrown/new are the live pair, freed once.
        unsafe { a.deallocate(regrown.cast::<u8>(), new) };
    }
}

#[test]
fn cross_thread_drop_after_owner_exit_reclaims_large_block() {
    if std::env::var_os("SEFER_ALLOC_API_XTHREAD_CHILD").is_some() {
        cross_thread_child();
        return;
    }
    let output = Command::new(std::env::current_exe().unwrap())
        .arg("--exact")
        .arg("cross_thread_drop_after_owner_exit_reclaims_large_block")
        .arg("--nocapture")
        .env("SEFER_ALLOC_API_XTHREAD_CHILD", "1")
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "child failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    assert!(
        String::from_utf8_lossy(&output.stdout).contains("SEFER_ALLOC_API_XTHREAD_RECLAIMED"),
        "child omitted reclamation marker (possibly zero tests selected): {}",
        String::from_utf8_lossy(&output.stdout)
    );
}

#[allow(unsafe_code)]
fn cross_thread_child() {
    let global = SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep);
    let before = global.stats().large_xthread_reclaimed;
    let (tx, rx) = std::sync::mpsc::channel();
    let producer = thread::spawn(move || {
        let mut values = Vec::with_capacity_in(1024 * 1024, allocator());
        values.resize(1024 * 1024, 7u8);
        tx.send(values.into_boxed_slice()).unwrap();
    });
    let block = rx.recv().unwrap();
    producer.join().unwrap();
    drop(block);
    let a = allocator();
    let drain_layout = Layout::from_size_align(1024 * 1024 + 1, 8).unwrap();
    let drain = a.allocate(drain_layout).unwrap();
    // SAFETY: drain was allocated by a with drain_layout.
    unsafe { a.deallocate(drain.cast::<u8>(), drain_layout) };
    assert!(
        global
            .stats()
            .large_xthread_reclaimed
            .saturating_sub(before)
            >= 1
    );
    println!("SEFER_ALLOC_API_XTHREAD_RECLAIMED");
}

#[cfg(all(feature = "panic-test", target_os = "linux"))]
#[test]
fn panic_boundary_child() {
    if std::env::var_os("SEFER_ALLOC_API_PANIC_CHILD").is_some() {
        eprintln!("panic-boundary-probe-entered");
        sefer_alloc_api::panic_boundary_probe();
    }
}

#[cfg(all(feature = "panic-test", target_os = "linux"))]
#[test]
fn panic_crossing_trampoline_aborts_child_process() {
    let output = Command::new(std::env::current_exe().unwrap())
        // `--exact` prevents libtest from selecting the parent test too; both
        // names start with `panic_`, so a prefix filter would recurse.
        .arg("--exact")
        .arg("panic_boundary_child")
        .arg("--nocapture")
        .env("SEFER_ALLOC_API_PANIC_CHILD", "1")
        .output()
        .unwrap();
    // Linux's public ABI assigns SIGABRT the value 6 (asm-generic and x86).
    const SIGABRT: i32 = 6;
    assert_eq!(output.status.signal(), Some(SIGABRT), "{output:?}");
    assert_eq!(output.status.code(), None, "{output:?}");
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(stderr.contains("panic-boundary-probe-entered"), "{stderr}");
    assert!(
        stderr.lines().any(|l| l == "probe") && stderr.contains("panicked at"),
        "{stderr}"
    );
    assert!(
        stderr.contains("panic in a function that cannot unwind"),
        "{stderr}"
    );
}
