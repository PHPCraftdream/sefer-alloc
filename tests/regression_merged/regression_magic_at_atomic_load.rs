//! R6-MS-5 regression — `SegmentHeader::magic_at` must be an ATOMIC load.
//!
//! `magic` is atomically zeroed (`AtomicU32::store(0, Release)`) when a Large
//! segment is recycled back to the OS-reservation cache
//! (`AllocCore::dealloc`'s Large-cache-deposit branch, and
//! `AllocCore::alloc_large`'s eviction branch — UBFIX-6). The cross-thread
//! dealloc-routing path validates a segment base with `magic_at` BEFORE
//! touching any further header state. Pre-R6-MS-5, `magic_at` was a PLAIN
//! (`Node::read_u32`) load — mixing a non-atomic read with the recycler's
//! atomic store on the same field from different threads is a data race under
//! Rust's memory model, independent of whether the current calling protocol
//! happens to serialize the two. The defensive-free contract exists precisely
//! to stay safe under caller misuse (a stale/duplicate remote free is exactly
//! the misuse that interleaves the recycler's zeroing store with this read),
//! so the validation route itself must not become a data-race source when that
//! misuse happens.
//!
//! ## What this test exercises
//!
//! The recycle-then-cross-thread-dealloc-routing interleaving the field
//! protects. The owner thread deallocates a batch of Large segments to the
//! cache (each dealloc = one atomic `magic = 0` Release store), CONCURRENTLY
//! with a remote thread that cross-thread-frees the SAME addresses (each free
//! = one `magic_at` load via `dealloc_routing`). The two access the `magic`
//! field of the same segments from different threads with no synchronisation
//! between store and load other than the field's own atomicity.
//!
//! This is a deliberate stale/duplicate-remote-free scenario — caller misuse
//! under the `unsafe fn` dealloc contract (R6-MS-1/2) — exercised concurrently
//! to provoke the access-kind mismatch. The assertions are the defensive
//! contract the crate guarantees on such misuse: no crash, and the heap
//! remains usable afterward. Under ThreadSanitizer this is the data-race
//! regression for the access-kind fix: pre-fix TSan reports a race on the
//! `magic` field (plain read vs atomic store); post-fix (atomic Acquire load
//! pairing the Release store) it is clean. The counterfactual was verified by
//! hand during development (revert `magic_at` to `Node::read_u32` → TSan
//! reports the race; restore → clean).
//!
//! ## Design note: why the owner does only deallocs (no alloc-reuse)
//!
//! The alloc-reuse (large-cache-hit) path rewrites the WHOLE header via a
//! non-atomic `Node::write_struct` — a separate, pre-existing §11 surface. To
//! keep THIS test focused on the `magic` access-kind mismatch (atomic
//! zero-store vs `magic_at` load) and not conflate it with that other race,
//! the owner here performs ONLY dealloc-to-cache (whose sole header effect is
//! the atomic `magic = 0` store, per UBFIX-6) — no concurrent alloc-reuse, so
//! no `write_struct` runs against the remote's reads.
//!
//! ## cfg gate: why this test also requires `alloc-decommit`
//!
//! The setup is a deliberate stale/duplicate cross-thread free of Large
//! segments (caller misuse under the `unsafe fn` dealloc contract — see the
//! per-call `SAFETY` notes in the body) CONCURRENT with the owner's own-thread
//! dealloc of those same segments. R6-MS-5's atomic-load fix makes the `magic`
//! field's ACCESS-KIND pair correctly under that race (atomic Acquire load ↔
//! atomic Release store). It does NOT, and cannot, keep the segment's PAYLOAD
//! PAGES mapped while the race runs — that is a property of the Large dealloc
//! backend, which is feature-dependent:
//!
//!   - WITH `alloc-decommit`: the owner's Large dealloc deposits the segment
//!     into the per-thread large cache, which KEEPS its pages committed/mapped
//!     and atomically zeroes `magic` (the very zeroing store this test races
//!     against, UBFIX-6). The remote's `magic_at` load therefore reads live,
//!     mapped memory — the access-kind mismatch is the only hazard in flight,
//!     and R6-MS-5 closes it.
//!   - WITHOUT `alloc-decommit`: the owner's Large dealloc calls
//!     `os::release_segment` (Windows `VirtualFree` with `MEM_RELEASE` / Unix
//!     `munmap`) on the spot — an actual unmap, not a decommit. The remote
//!     thread's subsequent `magic_at` load then races the unmap and touches
//!     unmapped VA → SIGSEGV on Unix / `STATUS_ACCESS_VIOLATION` (0xc0000005)
//!     on Windows. That is a DIFFERENT and strictly out-of-contract hazard
//!     than the access-kind mismatch R6-MS-5 targets: it is not a data race
//!     on a mapped field, it is a use-after-unmap of the segment header
//!     itself.
//!
//! The out-of-contract status of that read is documented at the production
//! routing site: `src/registry/heap_core_xthread/routing.rs:144-157` (case (b): "a
//! double-free of a released, unmapped segment is fundamentally UB (as with
//! any allocator) and is NOT fixed by this change — only guarded for the
//! live/mapped case, which is what M2 promises") and `:643-647` (the same
//! distinction restated for the `owner_thread_free` read). The sibling file
//! `tests/regression_xthread_double_free_residual.rs:71-89` records the
//! identical framing for a related test: a deliberate double-free setup like
//! this one is caller UB under the `unsafe fn` dealloc contract, NOT a
//! safe-code-reachable soundness bug, so a regression test for it is only
//! meaningful in a feature configuration where the misuse degrades benignly
//! rather than crashing the process. Requiring `alloc-decommit` here selects
//! exactly that configuration — the one where the segment stays mapped
//! through the race, so the only thing R6-MS-5 needs to defend (the atomicity
//! mismatch) is the only thing that can actually happen.
//!
//! Narrowing the gate does NOT weaken the test's assertions (no crash + heap
//! still usable afterward): those are unchanged, and they still run under
//! every feature set where this binary compiles at all. The test simply no
//! longer compiles into a binary in feature sets where its setup is
//! structurally a use-after-unmap rather than the atomicity race it exists to
//! exercise; in those sets it would crash for a reason R6-MS-5 does not own,
//! masking the regression it is here to catch. Empirically (this binary,
//! Windows): 40/40 runs under `alloc-global alloc-xthread` (no decommit)
//! crashed with `STATUS_ACCESS_VIOLATION`; 40/40 runs under `alloc-global
//! alloc-xthread alloc-decommit` passed.

#![cfg(all(
    feature = "internals",
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-decommit"
))]

use std::alloc::Layout;
use std::sync::atomic::{AtomicBool, Ordering};
use std::thread;

use sefer_alloc::registry::{bootstrap, HeapRegistry};

// Serialise: the registry is a process-global static; concurrent test-fn
// execution against it would conflate this test's reclaims with another's.
static SERIAL: AtomicBool = AtomicBool::new(false);

struct SerialGuard;
impl SerialGuard {
    fn acquire() -> Self {
        while SERIAL
            .compare_exchange(false, true, Ordering::Acquire, Ordering::Relaxed)
            .is_err()
        {
            std::hint::spin_loop();
        }
        SerialGuard
    }
}
impl Drop for SerialGuard {
    fn drop(&mut self) {
        SERIAL.store(false, Ordering::Release);
    }
}

/// R6-MS-5: `magic_at` is an atomic Acquire load, so the cross-thread
/// dealloc-routing base validation does not race the recycler's atomic
/// `magic = 0` Release store when a stale/duplicate remote free interleaves
/// with a Large-segment recycle-to-cache.
#[test]
fn magic_at_atomic_load_survives_recycle_xthread_race() {
    let _g = SerialGuard::acquire();
    let _ = bootstrap::ensure();

    // 2 MiB — comfortably above `SMALL_MAX` in every feature combination
    // (even `medium-classes`, which raises it to 1 MiB), so every allocation
    // is unambiguously routed to the Large path (whose dealloc-to-cache
    // branch performs the atomic `magic = 0` Release store this test races
    // against).
    const SIZE: usize = 2 * 1024 * 1024;
    let layout = Layout::from_size_align(SIZE, 8).unwrap();

    // Modest batch — stays within the large cache's slot count so the owner's
    // deallocs DEPOSIT to cache (zeroing `magic`) rather than evicting to OS
    // release. Miri-shrink: the concurrent thread spawn is the cost under
    // miri; native keeps the batch + iteration count that reliably overlaps
    // the store and load windows.
    #[cfg(not(miri))]
    const M: usize = 4;
    #[cfg(not(miri))]
    const ITERS: usize = 200;
    #[cfg(miri)]
    const M: usize = 2;
    #[cfg(miri)]
    const ITERS: usize = 4;

    let mut owner_lease = HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
        .expect("HeapRegistry::claim returned None");
    let owner_heap = owner_lease.core();

    // ── Owner allocates M live Large segments (magic == SEGMENT_MAGIC). ─────
    let ptrs: Vec<*mut u8> = (0..M).map(|_| owner_heap.alloc(layout)).collect();
    for (i, &p) in ptrs.iter().enumerate() {
        assert!(!p.is_null(), "owner alloc[{i}] returned null");
    }
    // Ship the addresses (raw pointers are `!Send`) to the remote as `usize`.
    let addrs: Vec<usize> = ptrs.iter().map(|&p| p as usize).collect();

    // ── Remote thread: cross-thread-free the SAME addresses in a tight loop.
    // Each `dealloc` goes through `dealloc_routing` → `magic_at` (Acquire load
    // post-fix; plain load pre-fix) on the very segments the owner is
    // concurrently recycling below.
    let remote = thread::spawn(move || {
        let _ = bootstrap::ensure();
        let mut remote_lease =
            HeapRegistry::dbg_claim_lease(sefer_alloc::CachedPayloadDecommit::Keep)
                .expect("remote HeapRegistry::claim failed");
        let remote_heap = remote_lease.core();
        for _ in 0..ITERS {
            for &addr in &addrs {
                // SAFETY (R6-MS-1/2): `remote_heap` is the live heap this
                // remote thread claimed. `addr` is a stale address
                // the owner allocated and is concurrently recycling — a
                // deliberate duplicate/stale remote free (caller misuse under
                // the `unsafe fn` dealloc contract) exercised concurrently to
                // provoke the `magic_at`-vs-`magic = 0` access-kind mismatch.
                // The allocator's defensive routing degrades it to a no-op
                // (magic mismatch → foreign/no-op branch) or a guarded
                // deferred-free push (double-push CAS guard), never corrupting
                // the substrate.
                unsafe { remote_heap.dealloc(addr as *mut u8, layout) };
            }
        }
        drop(remote_lease);
    });

    // ── Owner: dealloc each segment to cache CONCURRENTLY with the remote's
    // reads. Each dealloc performs exactly ONE atomic `magic = 0` Release
    // store (UBFIX-6); no alloc-reuse runs here, so the only header write the
    // remote's `magic_at` load can race is this zeroing store. A brief spin
    // between deallocs spreads the stores across the remote's read window.
    for &p in &ptrs {
        for _ in 0..32 {
            std::hint::spin_loop();
        }
        // SAFETY (R6-MS-1/2): `owner_heap` is the live heap this thread
        // claimed; `p` is a live allocation it owns (allocated above). This
        // single own-thread free recycles the segment to the large cache
        // (magic → 0), the racing store.
        unsafe { owner_heap.dealloc(p, layout) };
    }

    remote.join().expect("remote cross-thread freer panicked");

    // ── Defensive contract: the concurrent stale/duplicate remote free +
    // recycle did not corrupt the substrate. The owner heap is still usable.
    let final_small = Layout::from_size_align(16, 8).unwrap();
    let p = owner_heap.alloc(final_small);
    assert!(!p.is_null(), "heap unusable after recycle+xthread race");
    // SAFETY: `p` is a live small allocation made above; the owner heap is
    // still live.
    unsafe { owner_heap.dealloc(p, final_small) };

    // Drop of the lease recycles the owner's slot (LIVE -> FREE, Release).
    drop(owner_lease);
}
